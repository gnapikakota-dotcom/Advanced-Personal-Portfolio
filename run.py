from app import app, create_table
from waitress import serve

create_table()

serve(app, host="0.0.0.0", port=5000)