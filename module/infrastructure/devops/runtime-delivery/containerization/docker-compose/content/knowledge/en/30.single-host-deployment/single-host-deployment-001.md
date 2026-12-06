# Evaluating Conditions for Using Compose for Services on a Single Host

Docker Compose can help a team deploy a multi-container application onto **a single host** using a consistent model: frontend, API, database, cache, queue, networks, volumes, environment variables, secrets, and healthchecks are all described in `compose.yaml`. Operating a small stack this way can be simpler than installing each service manually on the host: you know exactly which containers belong to the application, how they connect, and how to rebuild them when needed.

However, **"runs on a single host" does not mean "meets all production requirements."** If the host loses power, suffers a disk failure, or becomes isolated from the network, every container on that host can stop serving together. Increasing `--scale api=3` on the same host does not solve a full host outage. A healthcheck helps detect service state, but an `unhealthy` container is not automatically restarted solely because the healthcheck fails. Named volumes keep data across container recreations, but they are not backups and do not protect against losing the entire machine.

This lesson belongs to the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to evaluate **when Compose is appropriate**, when additional controls are needed, and when to choose a multi-host model or managed services. We will build a decision matrix based on availability, RTO/RPO, load, data, security, monitoring, updates, and operational capability; then practice with an **Nginx + Python API + PostgreSQL** stack on a single Docker Engine, featuring two networks, a secret file, a named volume, healthchecks, and a smoke test.

> **Scope:** The steps below are a lab on a single Docker host. The HTTP port is bound to `127.0.0.1`, with no TLS or user authentication, so it is **not a production configuration for direct exposure to the public Internet**. The RTO/RPO metrics and thresholds in the example table are illustrative criteria for team discussion, not guarantees provided by Docker Compose.

## 1. What Will You Be Able to Do After This Lesson?

1. Distinguish **Compose as a modeling/orchestration tool on a Docker Engine** from a platform that automatically maintains services across multiple hosts.
2. State the sufficient conditions for deploying a service **on a single host**: criticality, acceptable downtime, resources, data, backups, security, monitoring, and operational ownership.
3. Explain the concepts of **single point of failure (SPOF)**, **RTO**, **RPO**, availability, and failure domains.
4. Distinguish between restarting a container, recreating a container, failing over to another host, and restoring data from backup.
5. Evaluate which services can live on the same host and which services should use a managed database/storage or external HA service.
6. Design Compose so that only the frontend publishes a host port; the API and database communicate using **service DNS/internal ports** over appropriate networks.
7. Use `depends_on: condition: service_healthy`, `restart: unless-stopped`, and smoke tests for their intended purpose without mistakenly assuming they guarantee uptime.
8. Understand named volumes, file-based Compose secrets, off-host backups, restore drills, and limitations when upgrading PostgreSQL versions.
9. Design a controlled deployment: preflight → image verification → backup → `up` → health/smoke → observation → rollback.
10. Produce a **GO / CONDITIONAL GO / NO-GO decision** and document evidence, owner, remaining risks, and migration criteria to a more suitable architecture.

## 2. How Does Compose Operate on a Single Host?

A Compose application is a collection of **services** and resources. With:

```bash
docker compose -f compose.yaml up -d
```

Compose creates or updates containers, networks, and volumes **on the Docker Engine to which the CLI is currently connected**. Typically, the Docker Engine manages container lifecycles and enforces restart policies; the Compose CLI is used to apply the model and perform operational actions.

```mermaid
flowchart TD
    O["Operator / CI"] -->|"docker compose up -d"| E["Docker Engine on Host A"]
    E --> F["frontend"]
    E --> A["api"]
    E --> D["database"]
    E --> V[("named volume")]
    H["Host A experiences failure"] -.-> F
    H -.-> A
    H -.-> D
```

**Key distinctions:**

- Compose describes the application and controls the Docker Engine, but **does not turn a single host into multiple independent hosts**.
- A service can have multiple replicas on the same Engine, but **CPU, RAM, disk, kernel, and power still belong to the same host**.
- `docker compose up` is not an automatic failover tool to a new host when the current host dies.
- A named volume using the standard `local` driver resides within the data scope managed by the Docker Engine/host. **A volume with the same name on another host does not automatically contain the same data**.
- A Compose network only provides connectivity and DNS suited for container networking; it is not a full firewall or zero-trust platform.
- A Docker container restart policy handles certain process/daemon failures, **not the recovery of a lost host**.

### 2.1. Four Failure Levels That Should Not Be Lumped Together

| Failure Level | Example | What Can Compose/Engine Help With? | What Else Is Needed? |
| --- | --- | --- | --- |
| **Process** | API exits with non-zero exit code | `restart: unless-stopped` can restart the container according to policy | Logs, alerts, bug fixes, restart loop limits |
| **Container/config** | Container fails after an update | `up` can recreate based on image/config, operator rolls back reference | Smoke test, approved image, config/version control |
| **Dependency/data** | PostgreSQL data corruption or volume loss | Compose can restart the DB, but **cannot recreate lost data** | Backups, restore, migrations, integrity checks |
| **Host/zone** | Host loss, disk failure, broad network outage | Compose on that host has nowhere else to run | Standby host, off-host data/backups, failover/orchestrator if needed |

An answer of "`restart: always` is already configured" only addresses **part of a process failure**, not the other three levels.

## 3. RTO, RPO, and Acceptable Downtime

Before choosing a deployment tool, you must ask **what happens if the server is no longer operational**.

- **RTO (Recovery Time Objective):** the maximum time an organization targets to restore a service after an incident. For example, "can be down for a few hours" is completely different from "must serve again within a few minutes."
- **RPO (Recovery Point Objective):** the amount of data, measured in **time**, that an organization can accept losing during recovery. For example, daily backups may not satisfy a requirement to lose at most a few minutes of data.
- **Availability/SLO:** the expected service level for handling requests over a measurement period; must have clear monitoring and calculation methods.

**Important:** RTO/RPO are **targets that must be designed and tested**, not properties guaranteed simply by naming them in Compose YAML.

### 3.1. Why Does a Single Host Still Have an SPOF?

```mermaid
flowchart LR
    U["User"] --> H["Host A"]
    H --> F["frontend"]
    H --> A["api"]
    H --> D["db"]
    H --> V[("Local DB volume")]
    X["Host A goes down"] -. "entire stack unavailable" .-> H
```

If users can only reach Host A, when Host A goes down, all three API replicas on Host A **become unavailable together**. If the DB data volume also resides only on Host A without off-host backups, losing the host can simultaneously cause **downtime and data loss**.

**Takeaway:** multiple containers on one host help isolate processes and improve throughput in some scenarios, but they do not create **host-level failure domain independence**.

### 3.2. RTO/RPO Reasoning Examples

Suppose a team has an internal reporting tool:

- Planned maintenance downtime with advance notice is acceptable.
- A failed host can be reprovisioned and deployed from a repository/registry.
- Critical data is backed up to an independent system.
- The team has tested restore times, and the results match internal RTO/RPO targets.

Compose on a single host **can be appropriate** if other conditions are also met.

Conversely, for a continuous transaction processing system:

- Service interruption when a host or disk fails is unacceptable.
- New data must be available almost immediately at a standby location.
- Automatic failover, zero-downtime deployments, and zone-level fault tolerance are required.

**A single Compose project on one host is usually insufficient.** You may need a multi-host platform, a managed database, replication, and an ingress/failover solution designed for those requirements. **Moving to Kubernetes or Swarm also does not automatically guarantee RTO/RPO** if the data plane and storage still have an SPOF.

## 4. Decision Matrix: GO, CONDITIONAL GO, or NO-GO?

Evaluate each dimension by the **consequences of losing the entire host**, not by whether the Compose file starts cleanly.

| Criterion | GO: Favorable for a Single Host | CONDITIONAL GO | NO-GO Without Architecture Change |
| --- | --- | --- | --- |
| Criticality | Internal tool, staging, small service that can stop for maintenance | Customer-facing service, but scheduled downtime windows are acceptable | System requires automatic host fault tolerance / cannot stop |
| RTO | Manual recovery time has been tested and meets target | Not yet rehearsed, but a plan and resources exist | RTO is shorter than realistic host provisioning / restore time |
| RPO | Data can be regenerated or off-host backups are frequent enough | Backups exist, but restore has not been tested | Host loss could cause unacceptable data loss |
| Load and growth | CPU/RAM/IOPS have headroom and are predictable | Seasonal load spikes or planned scaling needed | Must distribute across multiple hosts to meet throughput |
| Data persistence | Volumes/DB have ownership, backups, and upgrade procedures | Data resides in local volumes, backups not yet standardized | No backup/restore for critical data |
| Deployment/updates | Brief restarts and scheduled maintenance acceptable | Controlled downtime needed, rollback plan exists | Zero-downtime/rolling deploy across multiple failure domains required |
| Security | Firewall, TLS ingress, secrets/patching, and access control in place | Missing a few controls, but has an owner and remediation deadline | Requires isolation or compliance standards the current host cannot meet |
| Monitoring/response | Metrics, logs, alerts, and on-call owner in place | Logs exist, but lacks alerts/drills | Severe incidents have no owner or response procedure |
| Operational capability | Team can manage Engine, OS, backups, and restore | Single-person dependency, incomplete documentation | No owner for host, data, and incident response |
| External dependencies | Off-host services have SLAs and failure handling | DNS/TLS/email/registry managed manually | An external dependency breaks core requirements with no mitigation |

### 4.1. Do Not "Average Out" Critical Risks

If load is low and Compose is easy to operate, yet **losing transaction data is unacceptable while backups do not exist**, the assessment must still be **NO-GO** for a deployment holding that data. One severe blocking criterion cannot be offset by many easy ones.

Decision record template:

```text
Application: [system name]
Scope: production / internal / staging / CI
Decision: GO / CONDITIONAL GO / NO-GO
Target RTO: [target approved by system owner]
Target RPO: [target approved by data owner]
Single-host failure impact: [what happens when Host A dies]
Backup location: [system independent of the host]
Restore drill: [date, outcome, actual duration]
Security controls: [TLS, firewall, secrets, access, patching]
Deploy/rollback: [who operates, which checks are mandatory]
Owner: [responsible team]
Risks accepted: [risks, approver, review deadline]
Exit criteria: [when architecture migration becomes mandatory]
```

**Note:** Bracketed fields are placeholders for project-specific information, not verified data.

## 5. When Is Compose on a Single Host a Reasonable Choice?

Commonly suitable scenarios:

1. **Development and integration testing environments:** need a stack quickly reproducible from a repository, where containers can be deleted after tests complete and test data is clearly managed.
2. **Staging or internal demos:** limited users, acceptable downtime, no irreplaceable data.
3. **Small internal applications:** few services, a host with resource headroom, off-host backups, designated operators, and a recovery plan.
4. **Small web services with acceptable downtime limits:** HTTPS ingress, logging/metrics, image updates, backups, and rollback procedures in place; accepting that the host remains an SPOF.
5. **Single-site edge or on-premise:** the infrastructure inherently has only one machine; recovery policies and off-site data synchronization must be documented where possible.

A Compose configuration can serve production within an appropriate scope, but **reliability comes from the entire operational system**, not just the line `restart: unless-stopped`.

### 5.1. Mandatory Conditions to Complete Before GO

- Clearly identify which services must run and only publish ports that are genuinely needed.
- Separate configurations between dev/test and production; never commit secrets to Git.
- Source images and dependencies from evaluated origins, with scanning/patching and rollback procedures.
- Databases and applications use named volumes/mounts for their intended purposes; back up to a **location off the host**.
- Perform a **restore** drill and measure actual recovery time.
- Have healthchecks, smoke tests, log rotation, metrics/alerts, and a runbook for host loss.
- Have secure host access, an OS/Engine update plan, and awareness of which Docker context is in use.
- Agree on who is responsible for maintaining the machine, DNS, TLS certificates, firewall, data, and incident response.

## 6. Requirements That Make a Single Host Insufficient

| Requirement | Why Single-Host Compose Falls Short | Evaluation Direction |
| --- | --- | --- |
| Automatically continue serving when a host dies | No second host to shift workloads to | Multi-host orchestration, ingress failover, and replicated data |
| Survive a full zone/region failure | All services share the same failure domain | Multi-zone/multi-region deployment aligned with RTO/RPO |
| True zero downtime when replacing API image | Recreating a single container can cause interruption | Multiple replicas and a load balancer with an appropriate rollout strategy |
| Database HA | Local named volumes do not automatically replicate | Managed DB or product-specific replication/failover |
| Scale resources automatically across multiple hosts | `--scale` adds containers on the current host | Multi-host scheduler / managed platform |
| Multiple untrusted teams sharing one Docker Engine | Daemon access is very privileged; project name is not a security boundary | Dedicated runners/VMs/hosts and IAM |
| Strict SLA service without an operations team | Lack of response for host/datastore incidents | Managed service or investing in SRE/on-call |

You do not have to migrate the entire system at once when a requirement appears. You can move the **database and backups** to a managed service first, while frontend/API still run on single-host Compose if the downtime tolerance for frontend/API allows it.

## 7. Controlled Single-Host Design: Networks, Volumes, and Secrets

A common layout:

```mermaid
flowchart LR
    B["Browser or external reverse proxy"] -->|"HTTPS at appropriate entry point"| I["Ingress"]
    I -->|"Internal HTTP"| F["frontend / Nginx"]
    F -->|"app:8000 on edge"| A["Python API"]
    A -->|"db:5432 on backend"| D[("PostgreSQL")]
    D --> V[("named volume pg-data")]
    O["Backup job"] -. "scheduled snapshot/pg_dump" .-> D
    O --> R[("Off-host backup storage")]
```

The diagram includes **a TLS ingress component** reflecting a production target, while the lab will only bind the frontend to **loopback** to reduce risk. For a public system, ingress can be an HTTPS-configured reverse proxy on the host itself or an external load balancer; DNS, certificates, firewall, and HTTP/HTTPS redirects must be designed separately.

### 7.1. Two Docker Networks with Different Roles

- **`edge`:** shared by frontend and API so Nginx can proxy HTTP requests.
- **`backend`:** shared by API and PostgreSQL for database calls; the database does not need to belong to the `edge` network.

The API bridges both networks, while external browsers **cannot directly resolve** service DNS `app` or `db`. Browsers only call the host/ingress; Nginx is what calls `http://app:8000`.

### 7.2. Only the Frontend Publishes a Host Port

```yaml
ports:
  - "127.0.0.1:8080:80"
```

This maps host port **8080** on loopback to container port **80**, suitable for the lab. If you use `"8080:80"` in some configurations, Docker may publish on more host interfaces than intended. To serve external users, you must intentionally design a **TLS entry point and firewall**, not merely change `127.0.0.1` to `0.0.0.0` and call it production-ready.

PostgreSQL in the lab **does not declare `ports`**. The API uses `db:5432` on the `backend` network without exposing the database port on the host.

### 7.3. Named Volumes Are Not Backups

```yaml
services:
  db:
    volumes:
      - pg-data:/var/lib/postgresql/data

volumes:
  pg-data:
```

Volumes keep PostgreSQL data across **container recreations** or normal `docker compose down`. However, a volume can still be lost due to disk/host failure, accidental deletion, operator error, or ransomware. To reduce data loss, you need **proper backup/replication**, ideally stored on a system independent of the host along with a tested restore procedure.

### 7.4. File-Based Compose Secrets Have Limits

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
```

File-based secrets avoid writing passwords directly into the application's `environment`. With **local Docker Compose**, the source data still resides in a host file mounted by Compose into the container; it **does not automatically encrypt all secrets on disk**, does not replace a secret manager, and does not automatically rotate credentials in PostgreSQL.

If the database has already initialized its volume with a password, **editing only the secret file does not automatically change the role password** inside the database. Rotation requires executing changes against the database and updating clients according to a procedure—not deleting the volume to "reload the password."

## 8. Full Lab: Deploying Nginx + Python API + PostgreSQL on a Single Host

Lab goals:

- Deploy exactly **one Compose project** containing frontend, API, and database.
- Expose HTTP only on `127.0.0.1:8080`; keep the database on an internal backend network.
- Use a secret file to provide the PostgreSQL password to the DB and API.
- Use healthchecks and `depends_on` to verify startup conditions.
- Build an API with endpoints to read and increment a counter stored in PostgreSQL; data must persist across `down` and `up` with the **same project name**.
- Use a one-shot smoke test container, without confusing `healthy` with an end-to-end test.
- Practice handling a paused DB, recreating the API, and observing the consequences of single-host dependency.

**Note:** This lab does not expose services to the Internet and does not provide an automated production backup solution. Those steps require separate organizational decisions.

### 8.1. Create the Directory Structure

Inside an empty directory named `single-host-lab`:

```text
single-host-lab/
├── compose.yaml
├── .gitignore
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init.sql
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
└── secrets/
    └── db_password.txt
```

The lab uses relative paths from the directory containing `compose.yaml`. Do not create an empty file named `app.py` in the wrong location and try fixing it with `down -v`; verify the structure before running.

Create `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
*.pyc
```

Create `secrets/db_password.txt` with a **lab-only password**:

```text
single-host-lab-password-not-real
```

On a POSIX shell, you can run:

```bash
mkdir -p app db nginx site secrets
printf 'single-host-lab-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

On Windows, create the file with an editor and manage access permissions appropriately. **Do not commit this file**. `.gitignore` does not revoke a secret if it was ever committed; Git history cleanup and credential rotation must follow organizational procedures.

### 8.2. Initialize the PostgreSQL Table

Create `db/init.sql`:

```sql
CREATE TABLE IF NOT EXISTS counters (
    name  TEXT PRIMARY KEY,
    value BIGINT NOT NULL DEFAULT 0
);

INSERT INTO counters (name, value)
VALUES ('visits', 0)
ON CONFLICT (name) DO NOTHING;
```

The counter is used to prove that data is stored in the **PostgreSQL named volume**. The later `UPDATE ... SET value=value+1` statement uses an atomic update managed by the DB, avoiding lost updates common in unlocked text-file read/write examples.

**Important:** Files in `/docker-entrypoint-initdb.d/` of the PostgreSQL image only run during **initialization of a new cluster on an empty data directory**. Once the volume already contains data, editing `init.sql` does not automatically apply migrations. In real environments, use a versioned migration tool with a backup/rollback plan.

### 8.3. Create the Python API Application

Create `app/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
```

This version range is convenient for the lab, though **it does not pin exact dependencies**. For reproducible and secure releases, use lock files/immutable artifacts, CVE scanning, and controlled updates.

Create `app/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

RUN useradd --create-home --uid 10001 appuser
USER appuser

CMD ["python", "-u", "/app/app.py"]
```

The Dockerfile creates a non-root user for the application. Images still require source evaluation, digest pinning, and dependency scanning for serious deployments. The lab does not grant root or privileged mode to the API.

Create `app/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg


def open_db():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/health":
                # Check both DB connection and business table.
                with open_db() as db:
                    db.execute("SELECT value FROM counters WHERE name = 'visits'")
                self.send_json(200, {"status": "ready"})
                return

            if self.path == "/visits":
                with open_db() as db:
                    row = db.execute(
                        "SELECT value FROM counters WHERE name = 'visits'"
                    ).fetchone()
                if row is None:
                    self.send_json(503, {"error": "missing_counter"})
                    return
                self.send_json(200, {"visits": row[0]})
                return

            self.send_json(404, {"error": "not_found"})
        except Exception as error:
            print("get-failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/visits":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            # UPDATE is a write operation coordinated by PostgreSQL.
            with open_db() as db:
                row = db.execute(
                    "UPDATE counters SET value = value + 1 "
                    "WHERE name = 'visits' RETURNING value"
                ).fetchone()
            if row is None:
                self.send_json(503, {"error": "missing_counter"})
                return
            self.send_json(200, {"visits": row[0]})
        except Exception as error:
            print("post-failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Do not print HTTP headers, secrets, or sensitive content.
        print("request-handled", flush=True)


print("api-listening-on-8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Reading the endpoints:**

| API Endpoint | Method | Meaning |
| --- | --- | --- |
| `/health` | GET | Checks DB connection and `counters` table, returns 200/503 |
| `/visits` | GET | Reads the current value stored in PostgreSQL |
| `/visits` | POST | Increments the counter using an atomic SQL operation |
| Other paths | GET/POST | Returns 404 |

**GET does not mutate data.** We use POST for incrementing the counter to avoid API patterns that cause unintended side effects whenever a browser, crawler, or healthcheck reads the page.

**Safety limitation:** The POST endpoint is unauthenticated because it serves a loopback lab. Do not expose it directly to a public network. Production requires authentication, rate limiting, request limits, TLS, and proper application monitoring.

### 8.4. Nginx Frontend as a Reverse Proxy

Create `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://app:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

With `location /api/` and `proxy_pass http://app:8000/;`, Nginx translates `/api/visits` requests to `/visits` at the API. The browser calls the **same origin** `127.0.0.1:8080`, while the Compose hostname `app` is resolved only by Nginx inside the Docker network.

Create `site/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Single-host Compose lab</title>
</head>
<body>
  <h1>Single-host Compose lab</h1>
  <button id="read" type="button">Read counter</button>
  <button id="add" type="button">Increment counter</button>
  <p id="result">Data not read yet.</p>

  <script>
    const output = document.getElementById("result");

    async function call(method) {
      try {
        const response = await fetch("/api/visits", {method});
        if (!response.ok) throw new Error("HTTP " + response.status);
        const result = await response.json();
        output.textContent = "Value: " + result.visits;
      } catch (error) {
        output.textContent = "Error: " + error.message;
      }
    }

    document.getElementById("read").onclick = () => call("GET");
    document.getElementById("add").onclick = () => call("POST");
    call("GET");
  </script>
</body>
</html>
```

JavaScript uses `textContent` rather than injecting HTML from responses and does not hard-code the API host IP. Real applications also need a Content Security Policy, authentication, and CSRF protection depending on session design.

### 8.5. Complete compose.yaml File

Create `compose.yaml` in the lab root directory:

```yaml
name: single-host-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/01-init.sql:ro
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: unless-stopped
    stop_grace_period: 30s
    mem_limit: 512m

  app:
    build:
      context: ./app
    image: single-host-lab-api:local
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
    secrets:
      - db_password
    networks:
      - edge
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 10s
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    restart: unless-stopped
    mem_limit: 256m
    pids_limit: 128

  frontend:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - edge
    depends_on:
      app:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10
    restart: unless-stopped
    mem_limit: 128m

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - edge
    depends_on:
      frontend:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import Request, urlopen

        base = "http://frontend:80"

        def request(path, method="GET"):
            data = b"" if method == "POST" else None
            with urlopen(
                Request(base + path, data=data, method=method),
                timeout=5
            ) as response:
                assert response.status == 200
                return json.load(response)

        assert request("/api/health")["status"] == "ready"
        before = request("/api/visits")["visits"]
        after = request("/api/visits", "POST")["visits"]
        observed = request("/api/visits")["visits"]

        assert after == before + 1, (before, after)
        assert observed == after, (observed, after)
        print("single-host-smoke: PASS", flush=True)

networks:
  edge:
  backend:
    internal: true

volumes:
  pg-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 8.6. How Declarations Relate to Single-Host Decisions

| Configuration | Meaning | What It Does Not Guarantee |
| --- | --- | --- |
| `name: single-host-lab` | Identifies the Compose resource group | Does not isolate security permissions across multiple tenants |
| `frontend.ports` loopback bind | Exposes lab HTTP only to the local host | Does not configure public HTTPS/ingress |
| `edge` and `backend` | Restricts connectivity by Compose network | Does not replace authorization/TLS |
| `backend.internal: true` | Backend network restricts external connections per Docker | API still connects to `edge`; not zero-trust |
| `pg-data:/var/lib/postgresql/data` | Preserves DB cluster across recreate/down | Does not protect against host/volume failure |
| `secrets.db_password` | Provides password as a file inside container | Does not encrypt host file or rotate DB password |
| `depends_on: service_healthy` | Waits for dependency at startup | Does not fail over if DB loses connection later |
| `restart: unless-stopped` | Container restart policy under qualifying conditions | Does not fix `unhealthy` while PID 1 lives; cannot save a dead host |
| `read_only` + `tmpfs` on app | Restricts root filesystem writes, provides `/tmp` | Does not replace image scanning, auth, or DB durability |
| `mem_limit`, `pids_limit` | Resource limits per container per Engine capabilities | Does not add RAM/CPU to the host |
| `smoke` in `test` profile | Runs integration test on demand | Not a 24/7 monitoring/alerting system |

**Note:** `image: single-host-lab-api:local` is a convenient tag for the lab, **not an immutable release identifier**. On a host running multiple projects or CI jobs, mutable tags can be overwritten. For real deployments, publish scanned images under managed digests or immutable references.

### 8.7. Check Configuration and Docker Context

Before creating containers:

```bash
docker version
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Verify that the Docker Engine is running and the Compose model is valid.

**Checking the Docker context is critical:** a terminal may be pointing to a **different** Docker daemon (a remote host or another Docker Desktop context). Running `down -v` or `up` against the wrong daemon can have serious consequences. On real hosts, verify the **hostname/server**, project ID, and credentials before deploying.

If `config --quiet` fails due to a missing secret file or mount, **create the exact expected input file**. Do not change `volumes` or delete DB data to mask the error.

### 8.8. Build and Start While Waiting for Health

```bash
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

- `--build` builds the API from `app/Dockerfile`.
- `-d` runs in detached mode.
- `--wait` waits for running/healthy status per Compose mechanics.
- `--wait-timeout 180` is a CLI wait limit, **not a guarantee** of a maximum 180-second startup on every machine.

If an older Compose plugin does not support `--wait`, run `up -d --build` and observe `ps` alongside the smoke test. Do not use a fixed `sleep` as a full substitute for readiness.

Expected:

```text
db          running (healthy)
app         running (healthy)
frontend    running (healthy)
```

Actual output may vary in format, names, or ports. `smoke` is not started by default because it belongs to the `test` profile.

### 8.9. Verify HTTP from Host and Service-to-Service

From the host:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS http://127.0.0.1:8080/api/visits
```

In PowerShell, use `curl.exe` if `curl` is an alias. Expected health response:

```json
{"status": "ready"}
```

Initially, the counter is typically:

```json
{"visits": 0}
```

Increment the counter:

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/visits
curl -fsS http://127.0.0.1:8080/api/visits
```

Illustrative result:

```json
{"visits": 1}
```

The actual value depends on how many times you ran POST. This proves the **host → Nginx → app → PostgreSQL** path is working.

To inspect PostgreSQL internally without publishing port 5432:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters;"
```

In PowerShell, put the command on a single line if not using compatible line-continuation syntax.

### 8.10. Run the Standalone Smoke Test Container

```bash
docker compose run --rm smoke
```

Expected output:

```text
single-host-smoke: PASS
```

The test calls the frontend via Compose hostname `frontend:80` on the `edge` network, then verifies the API + database via GET/POST. The smoke container is removed after succeeding. If another user is incrementing the counter concurrently, the exact `observed == after` assertion can be affected; the lab assumes an **isolated environment with no competing traffic**.

**Distinctions:**

- `frontend healthy` only confirms Nginx serves HTTP per its probe.
- `app healthy` checks the app and DB via the app's endpoint.
- The smoke test verifies the **full functional chain** with read/write data.
- None of these tests proves that the host will fail over automatically to another machine on power loss.

### 8.11. Verify Data Persistence Across down/up

After incrementing the counter, record the value:

```bash
docker compose exec db psql -U app -d appdb \
  -At -c "SELECT value FROM counters WHERE name = 'visits';"
```

Tear down containers and networks **while preserving the named volume**:

```bash
docker compose down
```

Bring it back up:

```bash
docker compose up -d --build --wait
docker compose exec db psql -U app -d appdb \
  -At -c "SELECT value FROM counters WHERE name = 'visits';"
```

**Expected:** the counter still holds the value from before `down`, provided the same project/Engine is used, the volume still exists, and the database stopped/flushed normally.

Do not use `docker compose down -v` for this test. `-v` can delete the `pg-data` named volume; that is a **data reset** operation, not a container update.

### 8.12. Test Dependency Failure Behavior

Only on a **disposable lab project**:

```bash
docker compose stop db
docker compose ps -a
curl -i http://127.0.0.1:8080/api/health
```

When PostgreSQL is stopped, the API may return **503** (or fail depending on state). Even though the `frontend` container is still running, the application no longer functions end-to-end.

Start the DB again:

```bash
docker compose start db
docker compose ps
docker compose run --rm smoke
```

If smoke fails immediately after start, check whether the DB is healthy and the application has recovered its connection. This tests **dependency fault handling**, not host-level HA. Do not run this test in production without a maintenance window and approval.

### 8.13. Clean Up the Lab Properly

If you want to keep test data for next time:

```bash
docker compose down
```

Only when **certain this is a lab volume with no data to preserve**:

```bash
# WARNING: use only when you intentionally want to delete the lab database.
docker compose down -v
```

`down -v` can delete `pg-data` and all data inside it. It is not a backup, rollback, or migration strategy, and should not be put into default production cleanup scripts.

## 9. From Lab to Real Host: Mandatory Conditions

Running the lab successfully only proves that the **service model works under normal conditions**. On a user-facing server, additional infrastructure and processes must be standardized.

### 9.1. Host and Docker Engine

- Operating system is still supported with a security patching plan.
- Docker Engine/Compose plugin versions are managed; updates have maintenance windows and rollback plans.
- Docker service starts with the OS as appropriate; clear ownership of post-reboot restarts.
- Disk space, inodes, RAM/CPU, IOPS, and network are monitored with alert thresholds.
- Multiple untrusted groups do not share access to the Docker socket/daemon.
- SSH is restricted, MFA enforced per organizational capability, sudo privileges, firewall, and audit logs are configured.
- Deploy/config/secrets directories have properly scoped permissions and backups.

**The `docker` group and Docker socket carry very broad privileges.** Do not grant daemon access to an account just because it needs to "view logs" when narrower operational access is possible.

### 9.2. Ingress and TLS

The lab binds only to `127.0.0.1:8080`. When a service has users off-host:

1. Configure a domain and DNS pointing to the appropriate ingress.
2. Provision and renew TLS certificates automatically/monitored.
3. Decide whether TLS terminates at an external load balancer or a reverse proxy on the host.
4. Publish only necessary ports such as 443; handle port 80 / redirects per policy.
5. Configure firewalls/allowlists/rate limits and application authentication.
6. Document who owns certificates and how to respond when certificates expire.

**Do not treat HTTP 200 on loopback as proof that an Internet endpoint is safe.** An unauthenticated service like the lab API must only run in a controlled environment.

### 9.3. Secrets and Environment Configuration

- Separate non-sensitive config from secrets; do not commit passwords to Compose YAML or `.env`.
- With local file-based Compose secrets, protect the source files on the host and restrict Docker daemon access.
- Use a secret manager if the organization requires provisioning, auditing, rotation, and revocation.
- Do not print full `docker compose config` output into CI logs if sensitive values are interpolated.
- Do not bake private keys into image layers, Dockerfile `ARG`, or stdout.
- Changing a secret file may require recreating containers and **rotating credentials at the authority**; restarting a container does not change the password inside the database.

### 9.4. Images and Builds

- Use images from verified publishers; consider digest pinning, SBOMs, CVE scanning, and update policies.
- Separate build from deploy when reproducibility is needed: CI builds/scans/tests and publishes immutable artifacts.
- A production host should generally not run `docker compose up --build` from arbitrary source; it should typically use pre-verified images.
- Retain previous images/digests for rollback; do not rely solely on mutable `latest`.
- Track PostgreSQL major/minor maintenance, extensions, and data directory compatibility before upgrading.

### 9.5. Data and Disk

- Named volumes have clear ownership paths and are inventoried.
- Off-host backups exist with retention, access protection, and encryption per policy.
- Restore drills have been rehearsed and application-level data verified—not just checking "backup file exists."
- Have a plan for host disk full, filesystem errors, or accidental volume deletion.
- Do not run `docker volume prune` or `docker system prune` on a scheduled basis without scope controls.
- For databases, use database-consistent backup mechanisms; **do not simply copy a directory while PostgreSQL is actively writing to it** and assume it is a usable backup.

## 10. Designing Backups, Restores, and Data Targets

### 10.1. Backups Must Live Outside the Host's Failure Domain

```mermaid
flowchart LR
    H["Host A"] --> D[("PostgreSQL + local volume")]
    D --> P["pg_dump / backup job"]
    P --> R[("Independent backup storage")]
    R --> N["Recovery Host B"]
    N --> T["Restore test + application verification"]
```

**Common mistake:** saving `backup.sql` to another folder **on the same disk on Host A** and calling it a DR plan. If Host A loses its disk, both data and backup files can be lost simultaneously.

Off-host backups require:
- A schedule aligned with the RPO target.
- Read/write/delete access controls, encryption, and immutability/locks.
- Retention/versioning and alerts on backup failures.
- Periodic restore checks in an **independent environment**.
- Documentation of actual recovery time compared against RTO.
- Post-restore application verification procedures (schema, row counts, critical functions).

### 10.2. PostgreSQL Logical Backup Example for the Lab

On a **POSIX shell** in the lab directory while the DB is healthy:

```bash
mkdir -p backups
docker compose exec -T db pg_dump -U app -d appdb --format=custom \
  > backups/appdb-test.dump
```

`pg_dump` creates a custom-format logical backup. The command uses POSIX shell **binary** redirection; in **Windows PowerShell 5.1**, redirection can alter encoding/bytes, so do not copy this binary redirection command and assume bytes remain intact. On Windows, use a tested binary-safe file export/write method or run in an appropriate shell.

**Warnings:**

- This is only a **one-time example**, not an automated backup, retention, or point-in-time recovery plan.
- `backups/appdb-test.dump` **still resides on the lab host**. In production, transfer it to secure, independent backup storage.
- Backup files can contain sensitive data; do not upload them to public CI artifacts.
- Having a backup file does not prove RPO/RTO is met. A **restore drill** using `pg_restore` against a **separate/staging database** is required, without overwriting production.
- Do not run `docker compose down -v` assuming you can restore when the backup has not been verified.

### 10.3. Restore Drill: Mandatory Questions

A drill must verify:

1. Can a new target Docker host or managed DB be provisioned?
2. Can backups and decryption keys be retrieved when the original host is gone?
3. Are the image, PostgreSQL version, and extensions compatible?
4. Are schemas, tables, constraints, and critical data intact?
5. Does the API connect and pass smoke tests after restore?
6. Can DNS/certificates/firewalls route users to the restored service?
7. How long did the entire process take, and up to what point in time was data lost?
8. Do the results meet the RTO/RPO approved by the owner?

A procedure that simply says "can run `up -d` on a new machine" **is not a DR plan**, because images can be recreated, whereas **business data does not reappear on its own**.

## 11. Restart, Healthcheck, depends_on, and Recovery Limits

### 11.1. Restart Policies Do Not Replace Healthchecks

```yaml
restart: unless-stopped
```

The Docker Engine can restart a container when the main process exits according to policy. However, if the process remains running and the healthcheck returns a non-zero exit code, the container can stay in an **unhealthy** state without automatically restarting solely due to the healthcheck.

Therefore, you need:

- Logs and alerts if a service becomes unhealthy.
- Monitoring of process/restart counts.
- Root-cause fixes: dependencies, deadlocks, resource exhaustion, configs, credentials.
- Controlled recovery mechanisms. Do not use endless restart loops to mask data errors.

### 11.2. depends_on Does Not Keep Dependencies Healthy Forever

```yaml
depends_on:
  db:
    condition: service_healthy
```

This condition helps Compose **initialize** the app after the DB passes its healthcheck. However, if the DB dies 30 minutes later, the application must still handle timeouts, reconnects, and retries itself, and may return 503 while the dependency is down.

**Do not use `depends_on` as a substitute for connection handling in code.** Nor should you confuse DB healthcheck `pg_isready` with verifying SQL permissions or business schemas.

### 11.3. Host Reboots and Startup Management

On a properly configured host, the Docker Engine can restart containers per restart policies when the daemon/OS restarts. However, you must verify in practice:

- Is the Docker service enabled?
- Are volumes and bind/secret paths available when containers start back up?
- Are networks, firewalls, DNS, and certificates ready?
- Does the application retry DB connections at startup?
- Is `unless-stopped` appropriate for services that operators may stop intentionally?
- Who checks frontend/API/DB and receives alerts after a reboot?

If using a systemd unit to invoke Compose, clearly separate responsibilities between **systemd managing the CLI/stack** and **Docker restart policies managing containers**; avoid competing auto-restart loops or units with an `ExecStop` that tears down containers/volumes unintentionally. Unit configurations depend on per-host Docker/Compose/project paths, so there is no universal copy-paste snippet for every machine.

## 12. Controlled Rollout of Updates

An image update is not simply "SSH onto the machine and type `pull`."

### 12.1. Pre-Update Runbook

1. **Confirm owner and timing:** which services are affected, and is there a maintenance window or user notice?
2. **Verify target:** SSH/Docker context/project name, avoiding actions on the wrong host.
3. **Record current state:** `docker compose ps`, logs, image refs/digests, volume state.
4. **Review changes:** Compose diff/PR, image release notes, configs, migrations.
5. **Backup/restore:** back up data appropriately and verify recovery capability if the update risks affecting the DB.
6. **Scan/approve artifacts:** use images from trusted sources, scan them, and pin digests/immutable releases.
7. **Validate model:** `docker compose config --quiet` with the exact files/profiles/env.
8. **Verify rollback path:** previous digest, previous config, whether DB migrations are compatible or require restore.

### 12.2. Apply and Verify

With an approved image, depending on how the project manages artifacts:

```bash
docker compose config --quiet
docker compose pull frontend db
docker compose up -d --wait
docker compose ps
docker compose run --rm smoke
```

**The commands above illustrate workflow structure**, not a suggestion to always update the database on every deployment. For a stack where `app` uses `build:`, if the image is not published to a registry, `pull app` does not replace building. Production should typically use **API artifacts built and scanned in CI** rather than ad-hoc builds on the host.

A local source/build change in the lab:

```bash
docker compose up -d --build app
docker compose ps
docker compose run --rm smoke
```

This lab step does not guarantee zero downtime. Nginx can cache upstream addresses resolved at startup, so if `app` is recreated and changes IP, monitor the proxy; with a minimal Nginx config, you may need to reload or recreate the frontend. Real systems require proper DNS/routing/rollout design to minimize disruption.

### 12.3. Rollback Is Not "down -v"

If the new API fails:

- Point back to the **previously approved image digest/config**, recreate the service, and run smoke tests.
- If a DB migration changed the schema incompatibly, evaluate a separate migration rollback/restore plan.
- Keep the named volume if data is still usable; **do not delete the database** just to run the old binary.
- Document the root cause, timestamp, decision maker, and verification results.

Switching an image can be fast; **recovering data** after an incompatible migration is usually much more complex. A GO decision for single-host must also carefully evaluate DB rollback capability.

### 12.4. Do Not Assume Zero Downtime with a Single Instance

If there is only **one** API or proxy container, recreation can briefly interrupt requests. Adding two API replicas on the **same host** can assist with load balancing, but:

- It does not solve losing the entire host.
- It requires a reverse proxy/load balancer and reliable routing/reload mechanisms.
- You cannot publish the same fixed host port across all replicas.
- State/sessions/filesystems must use appropriate shared mechanisms to avoid lost updates.
- Compose rollout procedures still require verification and do not inherently provide rolling deployment guarantees like a dedicated orchestrator.

If a product requires zero downtime, that is a strong signal to evaluate multi-instance architectures across **truly independent** failure domains.

## 13. Observation and Operations After GO

A host running fine today can still fail tomorrow. Minimum checks:

| Area | Signals to Monitor | Why |
| --- | --- | --- |
| Host | CPU, RAM, swap, disk, inodes, I/O, network, thermals/power if available | Host resource exhaustion affects every container |
| Docker daemon | Engine active, events, container restarts, image/volume disk usage | A failing daemon affects the entire stack |
| Containers | `ps -a`, exit codes, restart counts, health state | Distinguish crashes from unhealthy states |
| Frontend | HTTP status, latency, TLS certificate expiry | Users must be able to reach the entry point |
| API | Error rate, request latency, dependency failures | HTTP 200 healthcheck does not measure performance |
| Database | Disk usage, connections, locks, backup status, replication if any | Avoid discovering data loss too late |
| Logs | Contextual errors, retention, no leaked secrets | Aids diagnostics and incident handling |
| Backups | Job result, latest snapshot, restore drill | Cannot rely merely on backup file existence |
| Security | Image CVEs, OS patches, auth failures, access audits | Reduces long-term exposure |

Diagnostic commands:

```bash
docker compose ps -a
docker compose logs --tail=100 frontend app db
docker stats --no-stream
docker compose config --quiet
docker volume ls
```

**Do not print full `docker compose config` or `docker inspect` output to public logs** if it contains sensitive environment variables or metadata. Healthchecks must also never print tokens or passwords to output.

### 13.1. Log Rotation

Docker logs can consume substantial host disk space if left at driver defaults. Example log limits for a service:

```yaml
services:
  app:
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

This is an **illustrative configuration snippet**, not a complete Compose file. When applying it, verify driver support in your Docker Engine and central log collection setup. Do not randomly delete logs during an incident investigation. Log rotation does not replace alerts or organizational retention/audit policies.

### 13.2. Alerts Must Leave the Host

If the entire host goes down, a monitoring program **running only on that same host** can also go down, leaving no one alerted. You should have off-host checks, such as external HTTP probes, cloud/VM monitoring alerts, or an external observability system.

GO conditions should include: **who receives alerts, who is authorized to act, and how to recover when the original host is unreachable**.

## 14. Three Architectural Options to Compare

| Option | Strengths | Limitations and Costs |
| --- | --- | --- |
| **Single-host Compose**, local DB/volumes | Easy to understand, few components, convenient deploy/recreate | Host SPOF, team owns backup/restore, updates can cause interruption |
| **Single-host Compose + external managed DB/backups** | Reduces risk of losing data with host; DB HA can be provider-managed | Frontend/API still SPOF; incurs cost and network/provider dependency |
| **Multi-host orchestrator + HA DB/storage** | Can recover workloads on node loss; stronger load distribution and rollouts | Operational complexity, networking/ingress/monitoring/storage/cost; HA is not automatic if misconfigured |
| **Managed app/PaaS + managed data** | Provider operates much of the infrastructure | Less customization, cost, service limits, lock-in/SLA evaluation needed |

**No single option wins for every application.** Decisions must follow the consequences of downtime/data loss and operational capability. A small internal app may prioritize simplicity; a system that must survive full host loss cannot achieve that simply by setting `restart: unless-stopped`.

### 14.1. A Reasonable Transition Path

If starting with single-host Compose, you can from the beginning:

1. Keep the API **stateless** as much as possible; do not store critical state in container filesystems.
2. Isolate data into DBs/services with clear APIs; do not let multiple replicas arbitrarily write to shared files.
3. Never hard-code container IPs or host disk paths in source code.
4. Use managed environments and secrets.
5. Implement healthchecks, graceful shutdown, and bounded retries.
6. Run images through CI scans/tests and use immutable references.
7. Store backups off-host and document restore procedures.
8. Monitor when traffic, uptime, or compliance outgrow single-host capabilities.

These principles reduce the cost of moving to managed services or orchestrators when needed, without forcing premature architectural complexity.

## 15. Single-Host Troubleshooting: Identifying the Right Layer

| Symptom | Likely Failing Layer | Appropriate Action |
| --- | --- | --- |
| SSH and all services unreachable | Host/network/VM | Check provider/console/network, bring up standby host or execute DR |
| Docker CLI reports cannot connect to daemon | Docker Engine or context/permission | Check Docker service/context before editing Compose |
| Nginx 502 | API down, upstream IP changed, wrong network | `ps`, `logs frontend app`, proxy DNS/routing |
| API returns 503 | DB down / wrong secret / missing schema | `logs app db`, `pg_isready`, database probe |
| `db` healthy but API returns 503 | `pg_isready` does not prove SQL permissions/business schema | Check connection string, secret, init/migration tables |
| API unhealthy while process is running | Probe failing, dependency error, or deadlock | Investigate healthcheck/logs; restart policy does not trigger on unhealthy |
| Container restarting continuously | PID 1 crash, config error, OOM | `ps -a`, logs, host resources, configuration |
| Host port 8080 already in use | Published port conflict on host | Check ports and Compose model, intentionally change lab port |
| Data "missing" after deploy | Project name changed, different mount source, volume deleted | Check actual volume/project names; **do not run `down -v`** |
| Secret password changed but DB rejects it | Role password does not update from host file | Rotate credentials in DB + client per procedure |
| `docker compose pull` done, app still old | Container not recreated yet | `up -d` on service, verify container image ID |
| Update drops a few frontend/API requests | Single-instance recreation | Announce maintenance or upgrade rollout architecture |
| Host disk full | Logs, images, volumes, DB WAL/cache | Identify growth source, handle per ownership; do not prune blindly |
| Backup exists, restore fails | Never tested restore, version/permission mismatch | Run restore drill in separate environment and fix procedure |
| Host dies and whole stack stops | Host-level SPOF | Execute DR/failover; do not expect Compose to move workloads to another host |

### 15.1. Short Inspection Commands

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 frontend app db
docker compose exec db pg_isready -U app -d appdb
docker stats --no-stream
```

If the DB service is not running, `docker compose exec db ...` will fail; that indicates the container is not ready, not that the schema is wrong. Check status first.

### 15.2. When the Host Is No Longer Operational

A minimal DR runbook must specify:

1. Who confirms the host has failed and declares an incident?
2. How are a new host/VM, network, DNS, and firewall provisioned?
3. Where are images and Compose configs fetched from if Git/registry also has issues?
4. How are backup credentials/secrets restored and permissioned?
5. Where is the latest off-host backup located, and does it meet RPO?
6. Which version runs the database restore, and how is data verified?
7. How are smoke/API tests executed and traffic routed to the new host?
8. Who closes the incident, measures actual RTO, and documents post-incident lessons?

Without answers to these questions, **a single-host Compose setup may be easy to deploy but hard to recover**.

## 16. Scenario Exercises and Solutions

**Q1.** An internal application can tolerate maintenance downtime, has off-host DB backups, and the team has tested restores meeting targets. Is single-host Compose always wrong?

**Answer:** No. It can be a reasonable choice if criticality, load, security, RTO/RPO, and operational capability all align. Remaining SPOFs must be clearly documented.

**Q2.** A website must continue serving even if the physical server dies. Does increasing `--scale api=3` on the same host solve this?

**Answer:** No. All three replicas share the host's failure domain; you need another place capable of serving, a traffic routing path, and a sufficiently HA data plane.

**Q3.** Why is `restart: unless-stopped` not failover?

**Answer:** It can restart a container when its process exits on a running Docker Engine; it does not provide another host or move data when the host dies.

**Q4.** A healthcheck returns unhealthy while PID 1 is still running. Will Docker definitely restart the container?

**Answer:** No. Standard restart policies rely on container/process lifecycle, not automatically restarting due to an unhealthy status.

**Q5.** Does `depends_on: service_healthy` guarantee the database remains available after the app runs for an hour?

**Answer:** No. It orchestrates startup. The application must handle bounded timeouts/reconnects/retries and report errors appropriately afterward.

**Q6.** PostgreSQL has a named volume on the host; does that mean backups exist?

**Answer:** Not yet. Volumes preserve data across recreations, but can still be lost along with the host/disk. Off-host backups and restore drills are required.

**Q7.** If backups are stored on the same disk as the database, what happens when the disk fails?

**Answer:** Both data and backups can be lost. Backups must reside in an independent failure domain aligned with RPO/risk policy.

**Q8.** Why does merely saving a `pg_dump` file not prove RTO is met?

**Answer:** You must prove you can provision an environment, fetch/decrypt the backup, restore the correct version/schema, run smoke tests, and switch traffic within the actual time limit.

**Q9.** Does `ports: ["127.0.0.1:8080:80"]` mean the service automatically has HTTPS or is accessible to Internet users?

**Answer:** No. That binds HTTP to the host loopback. Public access requires TLS ingress, firewall, DNS, authentication, and clear policies.

**Q10.** Why does the API in the lab not publish `8000` to the host and the DB not publish `5432`?

**Answer:** Frontend and API communicate over the `edge` network via service DNS; API and DB communicate over `backend`. Not publishing ports reduces unintended exposure.

**Q11.** If you change `secrets/db_password.txt` after the DB has been initialized, does the role password change automatically?

**Answer:** No. The file is provided at runtime/initialization, but the cluster already exists; credentials must be rotated in PostgreSQL and consumers updated via a rotation procedure.

**Q12.** Why is `docker compose down -v` not considered a "clean upgrade" method for the API?

**Answer:** It can delete the named volume containing PostgreSQL data. Images/configs and data have different lifecycles.

**Q13.** Why does a healthy `frontend` container not mean the business functionality works?

**Answer:** The Nginx probe may only check that static HTML returns 200 while the API/DB are failing. A multi-layer smoke test is required.

**Q14.** If users demand zero downtime during API updates while there is only one API instance, what should you conclude?

**Answer:** Recreating a single instance can cause interruption; you must either adjust requirements/maintenance windows or design multiple instances with proper routing/rollouts—considering multi-host if host fault tolerance is required.

**Q15.** Why is `docker compose pull` insufficient to deploy an image patch?

**Answer:** Pull only downloads the new image to the Docker Engine. Running containers continue using the old image until `up`/recreation occurs.

**Q16.** If you change the Compose project name, can the DB appear to lose data even though the old volume still exists?

**Answer:** Yes. Default named volumes are prefixed by the project name, so a new project can create/use a different volume. Inspect actual volumes before deleting anything.

**Q17.** Does running three PostgreSQL containers attached to the same PGDATA named volume create HA?

**Answer:** No. A single database server cannot be scaled into multiple servers concurrently writing to the same data directory. HA requires PostgreSQL-designed replication/failover and separate storage.

**Q18.** A single host has plenty of CPU/RAM, but disk I/O is saturated. Should you increase worker replicas to "scale"?

**Answer:** Not necessarily. Adding replicas can worsen I/O contention. Measure workload, quotas, disk, and bottlenecks before deciding.

**Q19.** When a system already uses an external managed database, while frontend/API remain on a single host, what SPOF remains?

**Answer:** The host-bound frontend/API and ingress remain SPOFs. Data may be safer, but application availability does not automatically satisfy host fault tolerance.

**Q20.** What must a CONDITIONAL GO decision record?

**Answer:** Missing controls, remaining risks, owner, remediation deadline, target RTO/RPO, test/drill results, and exit criteria that trigger re-evaluation or architectural migration.

## 17. Single-Host Deployment Evaluation Checklist

### Needs and Risks

- [ ] Application is classified as internal/staging/production with clear impact levels.
- [ ] RTO and RPO are approved by system and data owners.
- [ ] Evidence exists showing which services are affected by host loss and for how long.
- [ ] If host fault tolerance is required, a second host/managed service plan exists instead of adding replicas on the same host.
- [ ] Traffic, CPU/RAM, IOPS, disk growth, and headroom have been estimated/measured.
- [ ] Zero-downtime/rolling deploy has been realistically evaluated; no promises beyond single-instance capability.

### Compose and Images

- [ ] Target Docker Engine, Compose plugin, and Docker context are accurate and version-managed.
- [ ] Images come from trusted sources with patching/scanning and proper pinning/rollback references.
- [ ] All services are placed on appropriate networks and internal ports, with no hard-coded container IPs.
- [ ] Only strictly necessary endpoints publish host ports.
- [ ] Meaningful healthchecks and end-to-end smoke tests are in place.
- [ ] `restart` and `depends_on` are properly understood, not used in place of failover/retries.
- [ ] Resource limits/monitoring exist, and DBs are not scaled by sharing a single data directory.
- [ ] Plans exist for reboots, OS patches, Docker Engine restarts, and post-reboot checks.

### Data, Secrets, and Security

- [ ] Business data resides in properly owned DBs/volumes, not solely in container writable layers.
- [ ] Backups are stored off-host with appropriate encryption, permissions, and retention.
- [ ] Restore drills have been rehearsed and actual times measured against RTO/RPO.
- [ ] `down -v` is never used as default cleanup or deployment on data that must be kept.
- [ ] Secrets are never committed, passwords are never printed in logs/configs, and rotation processes exist.
- [ ] Host SSH, Docker socket, firewall, DNS, and TLS are clearly managed.
- [ ] Authentication/authorization and access restrictions exist when services are exposed off-host.

### Operations and Decisions

- [ ] Off-host alerting exists rather than relying solely on monitoring placed on the host itself.
- [ ] Logs have rotation/retention and provide sufficient diagnostic detail without leaking secrets.
- [ ] Preflight/deploy/smoke/rollback/DR runbooks exist alongside designated on-call contacts.
- [ ] CI/project/volume ownership is verified to avoid accidental cleanup.
- [ ] GO / CONDITIONAL GO / NO-GO decision has supporting evidence and an approver.
- [ ] Thresholds for scaling or migrating to multi-host or managed services are defined.

## 18. Summary

- **Docker Compose fits multiple services on a single host** when the organization accepts the host's failure scope and has matching operational capability.
- **One host is one failure domain.** Multiple containers/replicas and restart policies do not automatically create host-level HA.
- **GO/NO-GO must be based on RTO, RPO, criticality, load, data, security, and operations**, not just whether `docker compose up -d` succeeds.
- **Healthchecks, `depends_on`, and restart policies serve different roles.** They help startup, observation, and some process failures—not fixing every error or shifting workloads to another host.
- **Named volumes preserve data across recreate/down-up, not as backups.** Backups require independent storage and restore drills.
- **Publish only necessary ports**; data services should communicate via service DNS on appropriate networks without exposing DBs on the host unnecessarily.
- **Protecting images, secrets, Docker daemon, and TLS ingress** is a mandatory part of the deployment decision, not an optional final optimization.
- **Updates require preflight, approved artifacts, health/smoke checks, logs, backups, and rollback**, especially when schema/databases are affected.
- **An application can transition incrementally:** keep Compose for frontend/API while moving data/backups off-host; however, availability for components remaining on the host still has an SPOF.
- **The best decision is a verifiable one:** measure and rehearse on realistic workloads, record owners/risks, and re-evaluate when business requirements change.

### Official References

- [Docker Docs — Use Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Container logging](https://docs.docker.com/engine/logging/configure/)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html)

Choosing Compose for a single host can be highly effective when you know **what risks you are accepting and what preparations are in place when an incident occurs**. The goal is not to spin up the most containers, but to operate a service that is sufficiently secure, available, and recoverable within limits accepted by users and the organization.
