from flask import Flask, jsonify

app = Flask(__name__)

employees = [
    {"id": 101, "name": "Ahmed", "department": "DevOps"},
    {"id": 102, "name": "John", "department": "Middleware"},
    {"id": 103, "name": "Sara", "department": "Database"}
]

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "UP"}), 200

@app.route('/employees', methods=['GET'])
def get_employees():
    return jsonify(employees), 200

@app.route('/employees/<int:emp_id>', methods=['GET'])
def get_employee(emp_id):
    for employee in employees:
        if employee["id"] == emp_id:
            return jsonify(employee), 200

    return jsonify({"error": "Employee not found"}), 404

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
