from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import Business, User
from .schemas import (
    BusinessCreate,
    BusinessResponse,
    BusinessUpdate,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from .security import (
    create_access_token,
    hash_password,
    verify_access_token,
    verify_password,
)

app = FastAPI(title="QueueWise API")
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise credentials_exception

    try:
        payload = verify_access_token(credentials.credentials)
        sub = payload.get("sub")
        if not isinstance(sub, str):
            raise credentials_exception
        user_id = int(sub)
    except (TypeError, ValueError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise credentials_exception

    return user


@app.get("/")
def read_root():
    return {"message": "Welcome to QueueWise API"}


@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    normalized_email = user_data.email.strip().lower()

    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    new_user = User(
        full_name=user_data.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(user_data.password),
    )

    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    db.refresh(new_user)
    return new_user


@app.post("/auth/login", response_model=TokenResponse)
def login_user(credentials: UserLogin, db: Session = Depends(get_db)):
    normalized_email = credentials.email.strip().lower()

    user = db.query(User).filter(User.email == normalized_email).first()
    if (
        not user
        or not user.is_active
        or not verify_password(credentials.password, user.hashed_password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(user.id)
    return TokenResponse(access_token=access_token, token_type="bearer")


@app.get("/auth/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


@app.post(
    "/businesses",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_business(
    business_data: BusinessCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    new_business = Business(
        owner_id=current_user.id,
        business_name=business_data.business_name.strip(),
        business_type=business_data.business_type.strip(),
        address=business_data.address.strip() if business_data.address else None,
        phone_number=(
            business_data.phone_number.strip()
            if business_data.phone_number
            else None
        ),
    )

    db.add(new_business)
    db.commit()
    db.refresh(new_business)
    return new_business


@app.get("/businesses/me", response_model=list[BusinessResponse])
def read_my_businesses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Business)
        .filter(Business.owner_id == current_user.id)
        .order_by(Business.id)
        .all()
    )


@app.get("/businesses", response_model=list[BusinessResponse])
def read_businesses(db: Session = Depends(get_db)):
    return (
        db.query(Business)
        .filter(Business.is_active.is_(True))
        .order_by(Business.id)
        .all()
    )


@app.get("/businesses/{business_id}", response_model=BusinessResponse)
def read_business(business_id: int, db: Session = Depends(get_db)):
    business = (
        db.query(Business)
        .filter(Business.id == business_id, Business.is_active.is_(True))
        .first()
    )
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )
    return business


@app.patch("/businesses/{business_id}", response_model=BusinessResponse)
def update_business(
    business_id: int,
    business_data: BusinessUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )

    if business.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this business",
        )

    update_fields = business_data.model_dump(exclude_unset=True)
    for field, value in update_fields.items():
        if field in ("business_name", "business_type"):
            if value is None or not value.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{field} cannot be null or empty",
                )
            value = value.strip()
        elif isinstance(value, str):
            value = value.strip() or None
        setattr(business, field, value)

    db.commit()
    db.refresh(business)
    return business


@app.delete("/businesses/{business_id}")
def delete_business(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )

    if business.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this business",
        )

    business.is_active = False
    db.commit()
    return {"message": "Business deactivated successfully"}
