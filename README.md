# Ansible Infrastructure Automation Lab

A hands-on infrastructure automation lab using Docker, Ansible, Nginx and Python Flask. The project demonstrates configuration management, selective host targeting, idempotency, REST API integration and automated validation.

## Architecture

```text
Windows Laptop (Git Bash)
         |
     Docker exec
         |
 Ansible Controller
         |
   Docker Bridge Network
      /          \
   web01         db01
   Ubuntu        Ubuntu
   SSH/Python    SSH/Python
   Nginx :80
   Flask :5000
```

The controller runs Ansible inside a container. Managed nodes communicate with the controller over SSH, while HTTP requests can be sent directly over the Docker network. The local `ansible/` directory is bind-mounted at `/ansible` inside the controller.

## Technologies

- Docker and Docker Compose
- Ansible and YAML
- Ubuntu 24.04 and Python 3
- Nginx
- Flask REST API and JSON
- Git and GitHub

## Project structure

```text
ansible-learn/
├── compose.yaml
├── Dockerfile                    # Original lab Dockerfile; not used by current Compose configuration
├── controller/
│   └── Dockerfile
├── managed/
│   └── Dockerfile
├── ansible/
│   ├── inventory.example.ini     # Sanitized inventory, if included
│   ├── inventory.ini             # Local configuration; keep credentials out of Git
│   └── playbooks/
│       ├── install-nginx.yml
│       └── api-validation.yml
├── applications/
│   └── employee-api/
│       └── app.py
└── README.md
```

## 1. Prerequisites and lab setup

Install Docker Desktop and Git. Run the following from Git Bash in the project root.

```bash
git clone https://github.com/mhali922/ansible-infrastructure-automation.git
cd ansible-infrastructure-automation
docker compose up -d --build
docker compose ps
```

Create `ansible/inventory.ini` locally if it is not present. The following example assumes the lab SSH user is `ansible` and that SSH authentication has been configured separately.

```ini
[webservers]
web01

[dbservers]
db01

[all:vars]
ansible_user=ansible
ansible_python_interpreter=/usr/bin/python3
```

Configure the appropriate local SSH credentials and verify host keys before connecting. Do not commit real passwords or private keys. The original lab Dockerfiles use simplified authentication and passwordless sudo; this is not a production security design.

## 2. Controller and connectivity validation

```bash
docker exec -it ansible-controller bash
```

Inside the controller:

```bash
pwd
ansible --version
ansible all -i inventory.ini -m ping
ansible-inventory -i inventory.ini --graph
exit
```

Alternatively, run Ansible directly from Git Bash without entering the container:

```bash
docker exec ansible-controller ansible all -i inventory.ini -m ping
```

Expected: `SUCCESS` and `ping: pong` for both managed nodes.

## 3. Playbook validation and Nginx deployment

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/install-nginx.yml --syntax-check
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/install-nginx.yml --list-hosts
```

Optional dry run:

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/install-nginx.yml --check
```

On a fresh node, check mode may fail because `python3-apt` or the Nginx service does not yet exist. Check mode predicts changes but does not install Nginx for subsequent tasks. Install the Python dependency in the local lab if necessary:

```bash
docker exec web01 apt-get update
docker exec web01 apt-get install -y python3-apt
```

Execute the actual deployment:

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/install-nginx.yml
```

## 4. Verify Nginx installation and health

```bash
docker exec ansible-controller ansible webservers -i inventory.ini -m command -a "nginx -v"
docker exec ansible-controller ansible webservers -i inventory.ini -m command -a "service nginx status" -b
docker exec ansible-controller ansible webservers -i inventory.ini -m uri -a "url=http://localhost status_code=200"
```

Expected: Nginx version, running service and HTTP 200.

Verify selective targeting (expected failure if Nginx is not installed on db01):

```bash
docker exec ansible-controller ansible dbservers -i inventory.ini -m command -a "nginx -v"
```

To check HTTP connectivity from the controller, install curl if it is missing:

```bash
docker exec ansible-controller apt-get update
docker exec ansible-controller apt-get install -y curl
docker exec ansible-controller curl -i http://web01:80
```

## 5. Idempotency testing

Run the same deployment again:

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/install-nginx.yml
```

Observed result in the lab:

```text
web01 : ok=5 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

Ansible maintains the desired state without reinstalling an existing package or restarting an already running service. An apt cache refresh may report a change on subsequent runs.

## 6. Flask REST API setup

The API runs on web01 at port 5000. It uses fictional employee data stored in memory, not a persistent database.

From Git Bash, install Flask and copy the application into the container:

```bash
docker exec web01 apt-get update
docker exec web01 apt-get install -y python3-flask
docker exec web01 mkdir -p /opt/employee-api
docker cp applications/employee-api/app.py web01:/opt/employee-api/app.py
docker exec -it web01 python3 /opt/employee-api/app.py
```

Keep the Flask terminal open. Use another Git Bash terminal for the remaining tests.

| Method | Endpoint | Expected result |
| --- | --- | --- |
| GET | `/health` | HTTP 200, status UP |
| GET | `/employees` | HTTP 200, employee list |
| GET | `/employees/102` | HTTP 200, John / Middleware |
| GET | `/employees/999` | HTTP 404, employee not found |

## 7. REST API testing using curl

```bash
docker exec ansible-controller curl -i http://web01:5000/health
docker exec ansible-controller curl -i http://web01:5000/employees
docker exec ansible-controller curl -i -X GET http://web01:5000/employees/102
docker exec ansible-controller curl -i http://web01:5000/employees/999
```

Example successful response:

```json
{"department":"Middleware","id":102,"name":"John"}
```

Example negative response (HTTP 404):

```json
{"error":"Employee not found"}
```

## 8. REST API automation using Ansible URI

Positive test:

```bash
docker exec ansible-controller ansible localhost -i inventory.ini -c local -m uri -a "url=http://web01:5000/employees/102 method=GET return_content=yes status_code=200"
```

Negative test with expected HTTP 404:

```bash
docker exec ansible-controller ansible localhost -i inventory.ini -c local -m uri -a "url=http://web01:5000/employees/999 method=GET return_content=yes status_code=404"
```

Intentional status mismatch (expected Ansible failure):

```bash
docker exec ansible-controller ansible localhost -i inventory.ini -c local -m uri -a "url=http://web01:5000/employees/999 method=GET return_content=yes status_code=200"
```

Ansible evaluates the actual HTTP status against the expected status. An expected 404 is a successful negative test.

## 9. Variables, register, debug and extra variables

The API validation playbook uses input variables, captures the API response with `register`, and displays selected JSON fields using `debug` and Jinja2 expressions.

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/api-validation.yml --syntax-check
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/api-validation.yml
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/api-validation.yml -e "employee_id=101"
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/api-validation.yml -e "employee_id=103"
```

Intentional negative test (expected failure when the playbook expects HTTP 200):

```bash
docker exec ansible-controller ansible-playbook -i inventory.ini playbooks/api-validation.yml -e "employee_id=999"
```

Extra variables allow the same playbook to be reused without editing its source code. These commands are provided for practice; their results have not yet been confirmed in this session.

## 10. Stop and resume the lab

```bash
docker compose stop
docker compose start
```

After restarting, verify Nginx and restart Flask manually as needed. Container recreation removes manually installed packages and files in the writable container layer; bind-mounted playbooks and local application source remain on the laptop.

## 11. Git workflow

```bash
git status
git add README.md
git diff --cached
git commit -m "Document Ansible automation lab and API testing"
git push
```

Review staged changes for sensitive information before committing.

## Roadmap

- [x] Docker-based controller and managed nodes
- [x] Inventory, SSH connectivity and ad-hoc commands
- [x] Nginx deployment and health checks
- [x] Idempotency verification
- [x] Flask REST API and positive/negative testing
- [x] Ansible URI status validation
- [x] GitHub version control
- [ ] Execute and verify variable overrides and registered response handling
- [ ] Business-level API validation using assert and failed_when
- [ ] Configuration drift remediation
- [ ] Handlers, roles and Jinja2 templates
- [ ] Ansible Vault and secret management
- [ ] Error handling and rollback
- [ ] CI/CD pipeline and Ansible Automation Platform integration
- [ ] Terraform infrastructure provisioning

## Scope and limitations

This is a local learning lab, not a production deployment. Flask uses its development server and in-memory data. The Docker-based controller illustrates a containerized Ansible runtime, not a complete Ansible Automation Platform installation. Production deployments require secure credentials, TLS, access controls, persistent storage, monitoring and approved change procedures.
