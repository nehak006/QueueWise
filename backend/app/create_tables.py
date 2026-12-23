from .database import Base, engine
from . import models  # noqa: F401 - registers User and Business on Base.metadata


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("Tables ensured:", ", ".join(sorted(Base.metadata.tables.keys())))


if __name__ == "__main__":
    create_tables()
