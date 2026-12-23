
from pydantic import BaseModel, EmailStr, ConfigDict


# User Registration Schema
class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str


# User Response Schema
class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# User Login Schema
class UserLogin(BaseModel):
    email: EmailStr
    password: str


# Token Response Schema
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Business Creation Schema
class BusinessCreate(BaseModel):
    business_name: str
    business_type: str
    address: str | None = None
    phone_number: str | None = None


# Business Update Schema
class BusinessUpdate(BaseModel):
    business_name: str | None = None
    business_type: str | None = None
    address: str | None = None
    phone_number: str | None = None


# Business Response Schema
class BusinessResponse(BaseModel):
    id: int
    owner_id: int
    business_name: str
    business_type: str
    address: str | None
    phone_number: str | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
