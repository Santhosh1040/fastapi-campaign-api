from fastapi import FastAPI, HTTPException, Response
from datetime import datetime, timezone
from typing import Any
from sqlmodel import SQLModel, Session, create_engine, select, Field
from fastapi import Depends
from typing import Annotated, Generic, TypeVar
from contextlib import asynccontextmanager
from pydantic import BaseModel


class Campaign(SQLModel, table=True):
    campaign_id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    due_date: datetime | None = Field(default=None)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        index=True
    )

class Campaign_create(SQLModel):
    name:str
    due_date:datetime | None = None


#DB
sqlite_file_name = "database.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"  #Creates connection string for SQLite.

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)  #The engine connects your app to the database.

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)  #Creates database tables based on your models.

def get_session():
    with Session(engine) as session:
        yield session  #yield is used in FastAPI dependencies so the session can be created and cleaned up automatically
    
SessionDep = Annotated[Session, Depends(get_session)]

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        if not session.exec(select(Campaign)).first():
            session.add_all([
                Campaign(name="Summer launch", due_date=datetime.now(timezone.utc)),
                Campaign(name="winter launch", due_date=datetime.now(timezone.utc))
            ])
            session.commit()
    yield

app = FastAPI(root_path="/api/v1", lifespan=lifespan)

@app.get("/")
def home():
    return {"message": "Hello FastAPI"}


T = TypeVar("T")

class Response(BaseModel, Generic[T]):
    data: T  

#GET ALL
@app.get("/campaigns", response_model=Response[list[Campaign]])
async def read_campaigns(session: SessionDep):
    data = session.exec(select(Campaign)).all()
    return {"data": data}

#GET By ID
@app.get("/campaigns/{id}", response_model=Response[Campaign])
async def read_campaign(id: int, session: SessionDep):
    data = session.get(Campaign, id)

    if not data:
        raise HTTPException(status_code=404, detail="Campaign not found")

    return {"data": data}

#POST
@app.post("/campaigns", status_code=201, response_model=Response[Campaign])
async def create_campaigns(campaign: Campaign_create, session: SessionDep):
    db_campaign = Campaign.model_validate(campaign)
    session.add(db_campaign)
    session.commit()
    session.refresh(db_campaign) 
    return {"data": db_campaign}


#PUT
@app.put("/campaigns/{id}", response_model=Response[Campaign])
async def update_campaign(id: int, campaign: Campaign_create, session: SessionDep):

    data = session.get(Campaign, id)

    if not data:
        raise HTTPException(status_code=404, detail="Campaign not found")

    data.name = campaign.name
    data.due_date = campaign.due_date

    session.add(data)
    session.commit()
    session.refresh(data)

    return {"data": data}

# #delete
@app.delete("/campaigns/{id}", status_code=204)
async def delete_campaign(id: int, session: SessionDep):
    data = session.get(Campaign, id)

    if not data:
        raise HTTPException(status_code=404, detail="Campaign not found")

    session.delete(data)
    session.commit()