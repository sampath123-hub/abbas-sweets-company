# Abbas Sweets Company – Website

Flask + SQLite backend that also serves the website (HTML/CSS/JavaScript, no build step).

## Run on Windows
1. Install Python 3.10+ from python.org (tick "Add Python to PATH").
2. Open Command Prompt in the `backend` folder.
3. `python -m venv venv` then `venv\Scripts\activate`
4. `pip install -r requirements.txt`
5. `copy .env.example .env`, open `.env` in Notepad, set SECRET_KEY, ADMIN_USERNAME and ADMIN_PASSWORD.
6. `python app.py`
7. Website: http://localhost:5000   Owner dashboard: http://localhost:5000/admin

The admin account is created on first start from `.env` (password stored hashed). To reset it, delete `abbas_sweets.db` and start again.

## First steps as owner
Log in, then set prices, quantities, timings and shop address (Business info). Prices show "not configured" and ordering is disabled until a price is set.

## Testing
Add a price, add to cart on the site, place an order, then check Orders in the dashboard. Ask the chatbot "price of Mysorepak" and "timings", then leave an enquiry and check Enquiries.

## Deployment
Use a host with Python (e.g. PythonAnywhere). Upload the folder, install requirements, set the .env values, point the WSGI app to `backend/app.py` (`app`), and use HTTPS. Keep `abbas_sweets.db` and `uploads/` backed up.
