# Modeling Frontend, API, Database, Cache, and Queue in Docker Compose

A web application can start from a single container, but when it needs to serve a user interface, process business logic, persist data, speed up queries, and execute background work, the architecture is typically split into multiple **tiers**. Docker Compose lets you express these tiers as **services**, connect them over **networks**, attach data to **volumes**, provide controlled configuration/secrets, and define startup conditions with **healthchecks**.

The most important part is not "putting five images into one YAML file", but **defining responsibility boundaries and communication flows**. A user's browser cannot resolve Compose hostnames like `api` or `db` on its own; the frontend needs a suitable HTTP entry point. The API should reach the database via its service name and internal port, without publishing the database port to the host unless necessary. A cache is not the source of truth. A queue stores messages awaiting processing, while a worker consumes jobs asynchronously. These differences determine how you place networks, healthchecks, volumes, and recovery mechanisms.

This lesson belongs to the **Multi-tier Applications** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will build a hands-on stack consisting of an **Nginx frontend, Python API, PostgreSQL, Redis, RabbitMQ, and a Python worker**. PostgreSQL serves as the source of truth, Redis acts as a TTL cache, RabbitMQ delivers background tasks, and the worker updates job status. The lesson covers design, runnable YAML, data verification, and troubleshooting.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of **frontend**, **API**, **database**, **cache**, **message queue**, and **worker**.
2. Diagram synchronous request flows and asynchronous job processing flows; identify which tier holds durable state.
3. Choose the right service names, internal ports, host ports, and networks in a Compose project.
4. Set up a single HTTP entry point using an Nginx reverse proxy so the browser calls the API on the **same origin**.
5. Use `depends_on: condition: service_healthy` to coordinate startup without mistaking it for continuous recovery.
6. Attach named volumes for PostgreSQL/RabbitMQ, keep the Redis cache rebuildable, and supply the PostgreSQL password via a file-based Compose secret.
7. Distinguish cache hit/miss, TTL, durable queues, message acknowledgement, idempotency, and consistency limits.
8. Verify the entire pipeline: create a job via HTTP → API writes to database → publishes message → worker processes it → API returns completed status.
9. Inspect, stop, recreate, and clean up a project **without accidentally deleting data**.

**Prerequisites:** Docker Engine/Docker Desktop and Docker Compose plugin v2, ability to pull images from a registry, and network access to build Python libraries. The lab uses host port `127.0.0.1:8080`; you need permissions to create containers, images, volumes, and networks on the Docker host. Use dummy data only on development/CI machines, and **do not deploy the lab configuration as-is to the Internet or production**.

## 2. Viewing the Architecture Through Responsibilities and Data Sources

| Tier / service | Role | Holds source data? | Primary communication path |
| --- | --- | --- | --- |
| **Frontend** `frontend` | Serves HTML/JS, reverse-proxies the `/api/` path | No; static assets can live in an image/bind mount | Browser → frontend:80 → API |
| **API** `api` | Validates input, handles HTTP, writes jobs, reads status, publishes messages | Container filesystem should not be treated as a data source | Frontend → api:8000 → db/cache/queue |
| **Database** `db` | Persists jobs and business state durably | **Yes**; PostgreSQL on a named volume | API/worker → db:5432 |
| **Cache** `cache` | Holds short-lived copies of query results | **No**; if cache is lost, data can be re-read from DB | API → cache:6379 |
| **Queue** `queue` | Receives and distributes asynchronous work | Has broker/message state that must be managed | API → queue:5672 → worker |
| **Worker** `worker` | Pulls jobs from queue, processes them, and updates DB | No; results are written to DB | Worker → queue and db |

**A cache is not a database:** using Redis to speed up reads does **not** mean data should only be stored in Redis. If the cache is empty after a restart, the application must be able to read the source data and rebuild the cache. Conversely, PostgreSQL stores business state that requires backups, migrations, and recovery mechanisms.

**A queue is not a worker:** RabbitMQ receives messages and provides delivery/receipt/ack mechanisms; the queue itself **does not execute work**. A worker is an independent process that can be scaled/restarted separately and must handle duplicate messages properly.

### 2.1. Inter-tier Communication Diagram

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP :8080 on host"| F["frontend / Nginx"]
    F -->|"HTTP api:8000"| A["api / Python"]
    A -->|"SQL db:5432"| D[("PostgreSQL\nsource of truth")]
    A -->|"cache:6379"| C[("Redis\nTTL cache")]
    A -->|"AMQP queue:5672"| Q[["RabbitMQ\nqueue"]]
    Q -->|"delivery + ack"| W["worker / Python"]
    W -->|"UPDATE jobs"| D
```

Arrows indicate **communication paths**, not that every service must publish a port to the host. In the lab, **only the frontend** has a host port. Docker networks automatically provide service DNS for containers connected to the corresponding shared network.

### 2.2. Synchronous Flow: browser → frontend → API

For example, when a user opens `http://127.0.0.1:8080/`:

1. The browser connects to **host port 8080** and receives HTML/JavaScript from Nginx.
2. JavaScript sends `GET /api/jobs` or `POST /api/jobs` to the **same origin** `127.0.0.1:8080`.
3. Nginx forwards the request to the Compose hostname `api` on **container port 8000**.
4. The API reads from PostgreSQL or Redis and returns JSON.
5. Nginx returns the response to the browser.

The browser **does not know** the internal DNS name `api`. Do not write `fetch("http://api:8000/jobs")` in JavaScript running on the user's machine: the name `api` is only resolved by Docker DNS **from containers on an appropriate network**, and is not resolved by an external browser by default.

### 2.3. Asynchronous Flow: Creating a Job and Updating Results

```mermaid
sequenceDiagram
    actor U as User
    participant F as Frontend
    participant A as API
    participant D as PostgreSQL
    participant Q as RabbitMQ
    participant W as Worker
    U->>F: Submit job
    F->>A: POST /jobs
    A->>D: INSERT job status=queued
    A->>Q: Publish {id}
    A-->>F: HTTP 202 Accepted + job id
    Q->>W: Deliver message
    W->>D: UPDATE job status=done
    W->>Q: ACK after DB update succeeds
    F->>A: GET /jobs
    A->>D: SELECT status
    A-->>F: queued / done
```

**HTTP 202 does not mean the job is finished.** It only means the API accepted the work according to the endpoint's contract. The frontend must poll for status afterward, or a real system may use WebSockets/SSE/push notifications.

**Important pitfall:** if the DB write succeeds and the RabbitMQ publish fails, a `queued` row may be left behind without a message. This lab explains that risk and does not claim to solve distributed consistency. Production systems should consider a **transactional outbox**, idempotent retries, publisher confirms, and reconciliation.

## 3. Designing Services, Networks, and Ports Before Writing YAML

The model has two Docker networks:

- **`edge`:** connects `frontend` and `api`. Only `frontend` publishes a port on host loopback.
- **`private`:** connects `api`, `worker`, `db`, `cache`, and `queue`. Data services do not publish ports to the host.

```mermaid
flowchart TB
    subgraph E["edge network"]
      F["frontend"]
      A["api"]
    end
    subgraph P["private network"]
      A2["api (same container)"]
      W["worker"]
      D["db"]
      C["cache"]
      Q["queue"]
    end
    A --- A2
    F --> A
    A2 --> D
    A2 --> C
    A2 --> Q
    W --> D
    W --> Q
```

In Compose, **a single service can join multiple networks**. `api` connects to both `edge` and `private`. The two `api` boxes in the diagram represent **one logical container**, drawn twice to show both network sides.

### 3.1. Address and Port Table

| From | To | Address used | Needs `ports` on target service? |
| --- | --- | --- | --- |
| Browser on host | Frontend | `http://127.0.0.1:8080/` | **Yes**, on frontend |
| Nginx inside frontend | API | `http://api:8000/` | **No**, shares `edge` |
| API inside container | PostgreSQL | `db:5432` | **No**, shares `private` |
| API inside container | Redis | `cache:6379` | **No**, shares `private` |
| API/worker | RabbitMQ | `queue:5672` | **No**, shares `private` |
| Worker | PostgreSQL | `db:5432` | **No**, shares `private` |

**Do not hard-code container IPs.** After `docker compose up`, container recreation, or network changes, a container's IP can change. Docker DNS allows addressing by **service name** whenever both sides share an appropriate network.

### 3.2. Networks Do Not Replace Authentication

Not publishing DB/queue/Redis ports to the host is one layer that reduces the attack surface, but it is **not full identity access control**. Containers permitted on the same network can still open connections to the service. Production requires authentication, least-privilege permissions, TLS where appropriate, a secrets manager, egress policies, and Docker daemon controls.

In this lab, Redis has auth disabled and RabbitMQ uses **dummy credentials fixed in YAML**. These choices make the exercise easy to run **in an isolated learning environment**, and are not a secure configuration for real-world deployments.

## 4. Hands-on Project Structure

Create a dedicated empty directory, for example `multi-tier-lab`, with this structure:

```text
multi-tier-lab/
├── compose.yaml
├── .gitignore
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── api.py
│   └── worker.py
├── db/
│   └── init.sql
├── frontend/
│   ├── nginx.conf
│   └── index.html
└── secrets/
    └── db_password.txt
```

**Do not commit** `secrets/db_password.txt` to Git. Use a demo password that has no real access value. Run all `docker compose` commands in this lesson from the **`multi-tier-lab` directory** so relative paths resolve properly.

The `.gitignore` file:

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
*.pyc
```

Create `secrets/db_password.txt` with **one line of test content**:

```text
training-db-password-not-real
```

On a POSIX shell you can create the directories/files with:

```bash
mkdir -p backend db frontend secrets
printf 'training-db-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

On Windows, you can create the file using an editor, keep dummy content, and avoid typing real credentials in the terminal. How file permissions are applied depends on the OS/mount driver; real environments require proper secrets provisioning and permissions.

**Note:** `.gitignore` does not remove previously committed data from Git history. If a real credential is leaked, you must **revoke/rotate it in the authentication system**, not merely add an ignore rule.

## 5. Database: The `jobs` Table as the Source of Business State

Create `db/init.sql`:

```sql
CREATE TABLE IF NOT EXISTS jobs (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'queued',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);
```

Column roles:

- `id` is the job identifier key, supporting simple **idempotency** in the worker.
- `title` is demo data; input values must not be interpolated directly into a SQL string.
- `status` transitions from `queued` to `done`.
- `created_at` and `completed_at` are used to observe workflow progress.

The SQL file is mounted into `/docker-entrypoint-initdb.d/001-init.sql` of the PostgreSQL image. **Init scripts only run when PostgreSQL initializes a new/empty data directory.** Once the named volume already contains a cluster, editing `init.sql` and running `up` **will not automatically re-run migrations**.

In a real project, use a versioned migration tool (Alembic, Flyway, Liquibase, or an appropriate alternative) with a rollback/backup plan. **Never run `down -v` just to apply a migration**, as that can wipe all database data.

## 6. Shared Backend Image Libraries for API and Worker

Create `backend/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
redis>=5,<7
pika>=1.3,<2
```

These three libraries connect to PostgreSQL, Redis, and RabbitMQ/AMQP respectively. Version ranges make the lab easy to install in a learning environment, but **do not pin exact dependencies**; CI/production requires lock files, pinned image digests, vulnerability scanning, and controlled upgrade policies.

Create `backend/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api.py worker.py /app/
```

The API and worker share the same **codebase/libraries**, but **run as two separate services** with different commands. In the lab, Compose can build the same Dockerfile into two separate image tags; this is clearer when introducing the concepts for the first time, even though it builds overlapping layers. When optimizing a real project, consider building/publishing a single image with a deterministic digest shared by both API and worker.

**Do not copy secrets into the Dockerfile or build context.** The `./backend` build directory does not contain `secrets/`, and the database secret is only supplied to containers at runtime. In production, you should also add a non-privileged user, image controls, and dependency pinning.

## 7. API: Accepting Requests, Saving to DB, Using Cache, and Publishing Jobs

Create `backend/api.py`:

```python
import json
import os
import socket
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pika
import psycopg
import redis


def db_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


def cache_client():
    return redis.Redis(
        host=os.environ["CACHE_HOST"],
        port=6379,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def rabbit_connection():
    credentials = pika.PlainCredentials(
        os.environ["MQ_USER"], os.environ["MQ_PASSWORD"]
    )
    return pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.environ["MQ_HOST"],
            port=5672,
            credentials=credentials,
            blocked_connection_timeout=5,
            connection_attempts=3,
            retry_delay=1,
        )
    )


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, document):
        payload = json.dumps(document, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        try:
            if self.path == "/health":
                with db_connection() as db:
                    db.execute("SELECT 1 FROM jobs LIMIT 1")
                cache_client().ping()
                with socket.create_connection(
                    (os.environ["MQ_HOST"], 5672), timeout=2
                ):
                    pass
                self.reply(200, {"status": "ready"})
                return

            if self.path == "/jobs":
                with db_connection() as db:
                    rows = db.execute(
                        "SELECT id, title, status FROM jobs "
                        "ORDER BY created_at DESC LIMIT 20"
                    ).fetchall()
                self.reply(
                    200,
                    {
                        "jobs": [
                            {"id": row[0], "title": row[1], "status": row[2]}
                            for row in rows
                        ]
                    },
                )
                return

            if self.path == "/stats":
                cache = cache_client()
                cached = cache.get("stats:jobs")
                if cached is not None:
                    self.reply(200, json.loads(cached))
                    return
                with db_connection() as db:
                    queued, done = db.execute(
                        "SELECT "
                        "count(*) FILTER (WHERE status = 'queued'), "
                        "count(*) FILTER (WHERE status = 'done') "
                        "FROM jobs"
                    ).fetchone()
                result = {"queued": queued, "done": done}
                cache.setex("stats:jobs", 5, json.dumps(result))
                self.reply(200, result)
                return

            self.reply(404, {"error": "not_found"})
        except Exception as error:
            print("get-failed", type(error).__name__, flush=True)
            self.reply(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/jobs":
            self.reply(404, {"error": "not_found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 4096:
                self.reply(400, {"error": "invalid_body_size"})
                return

            document = json.loads(self.rfile.read(length))
            title = document.get("title")
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
                self.reply(400, {"error": "invalid_title"})
                return

            job_id = uuid.uuid4().hex
            with db_connection() as db:
                db.execute(
                    "INSERT INTO jobs (id, title, status) "
                    "VALUES (%s, %s, 'queued')",
                    (job_id, title.strip()),
                )

            # Lab: DB commit happens before publish; risk of
            # orphaned queued row if publish fails.
            connection = rabbit_connection()
            try:
                channel = connection.channel()
                channel.queue_declare(queue="jobs", durable=True)
                channel.confirm_delivery()
                channel.basic_publish(
                    exchange="",
                    routing_key="jobs",
                    body=json.dumps({"id": job_id}).encode("utf-8"),
                    properties=pika.BasicProperties(delivery_mode=2),
                    mandatory=True,
                )
            finally:
                if not connection.is_closed:
                    connection.close()

            self.reply(202, {"id": job_id, "status": "queued"})
        except (ValueError, json.JSONDecodeError, AttributeError):
            self.reply(400, {"error": "invalid_json"})
        except Exception as error:
            print("post-failed", type(error).__name__, flush=True)
            self.reply(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Do not print HTTP Authorization, bodies, or connection strings.
        print("http-request", flush=True)


print("api-listening-8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 7.1. Reading the Path of Each Endpoint

| Internal API endpoint | Task | Dependencies |
| --- | --- | --- |
| `GET /health` | Tests DB, Redis, and TCP reachability to the broker | DB + Redis + RabbitMQ |
| `GET /jobs` | Reads the 20 most recent jobs | PostgreSQL |
| `GET /stats` | Prefers Redis cache; on miss, reads DB and caches for 5 seconds | Redis + PostgreSQL on miss |
| `POST /jobs` | Validates, INSERTs job, publishes to RabbitMQ | PostgreSQL + RabbitMQ |

**Readiness limitation:** opening a TCP socket to RabbitMQ in `/health` only confirms the broker port is open; it **does not prove AMQP login/publish succeeds**. Compose also has a separate RabbitMQ healthcheck. Production systems should design appropriate readiness checks without sending heavy probes or transactions with side effects too frequently.

### 7.2. Why Use Parameterized Queries?

In `POST /jobs`:

```python
db.execute(
    "INSERT INTO jobs (id, title, status) VALUES (%s, %s, 'queued')",
    (job_id, title.strip()),
)
```

The `title` data is passed **as a parameter**, not concatenated directly into the SQL string; this reduces SQL injection risk. Production applications also need authentication, rate limiting, business validation, clear transaction boundaries, and duplicate submission protection.

### 7.3. Redis Cache Is Ephemeral

`GET /stats` fetches data according to this rule:

```text
GET stats:jobs in Redis
    ├─ hit  → return JSON from cache
    └─ miss → SELECT COUNT from PostgreSQL
                → SETEX stats:jobs TTL=5 seconds
                → return JSON
```

Because of the TTL, the `queued/done` counts **can lag behind the DB by up to roughly one cache cycle**. In this lesson, `GET /jobs` reads directly from PostgreSQL to show the latest status. The cache is a **rebuildable copy**, not the sole storage for jobs.

Production may require invalidation when the worker updates the DB, TTLs chosen according to SLA, cache stampede protection, and fallback policies when the cache goes down. Do not assume "cached in Redis" means data is always immediately accurate.

## 8. Worker: Process Message First, Then ACK

Create `backend/worker.py`:

```python
import json
import os
import time
from pathlib import Path

import pika
import psycopg


def db_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


def rabbit_connection():
    credentials = pika.PlainCredentials(
        os.environ["MQ_USER"], os.environ["MQ_PASSWORD"]
    )
    return pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.environ["MQ_HOST"],
            port=5672,
            credentials=credentials,
            blocked_connection_timeout=5,
        )
    )


def handle_message(channel, delivery, properties, body):
    try:
        document = json.loads(body)
        job_id = document["id"]

        # Simulate brief job processing in the lab.
        time.sleep(1)

        with db_connection() as db:
            db.execute(
                "UPDATE jobs SET status = 'done', "
                "completed_at = now() WHERE id = %s",
                (job_id,),
            )

        # Only ACK after the database transaction has committed.
        channel.basic_ack(delivery_tag=delivery.delivery_tag)
        print("job-processed", str(job_id)[:8], flush=True)
    except Exception as error:
        # Raise error so the connection closes and unacked message
        # can be redelivered by the broker. Lab has no DLQ/retry limit yet.
        print("worker-processing-error", type(error).__name__, flush=True)
        raise


while True:
    connection = None
    try:
        connection = rabbit_connection()
        channel = connection.channel()
        channel.queue_declare(queue="jobs", durable=True)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(
            queue="jobs",
            on_message_callback=handle_message,
            auto_ack=False,
        )
        print("worker-consuming", flush=True)
        channel.start_consuming()
    except Exception as error:
        print("worker-reconnecting", type(error).__name__, flush=True)
        time.sleep(3)
    finally:
        if connection is not None and not connection.is_closed:
            try:
                connection.close()
            except Exception:
                pass
```

Explanation:

- `queue_declare(..., durable=True)` declares the queue as durable; the API and worker must **agree on the same queue name and properties**.
- The API publishes with `delivery_mode=2` and enables publisher confirms for illustration.
- `auto_ack=False` requires the **worker to explicitly ACK** after processing completes.
- `basic_qos(prefetch_count=1)` limits how many unacknowledged messages one worker receives at a time.
- The `UPDATE jobs ... WHERE id = %s` statement can be re-run for the same ID without creating a new row. This is **minimal idempotency**, and does not cover side effects outside the database.
- If the worker crashes after the DB commit but before the ACK, the broker may redeliver the message: this is **at-least-once** behavior, not a random bug.

**Do not treat the lab as a complete retry system.** A permanently malformed message can be redelivered continuously as the worker reconnects. Production needs a **dead-letter queue (DLQ)**, bounded retries/backoff, payload limits, idempotency keys, and observability into lag/message failures.

## 9. Frontend: One Origin for HTML and API

Create `frontend/nginx.conf`:

```nginx
events {}

http {
    server {
        listen 80;
        server_name _;

        root /usr/share/nginx/html;
        index index.html;

        location / {
            try_files $uri $uri/ /index.html;
        }

        location /api/ {
            proxy_pass http://api:8000/;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
```

**The trailing slash in `proxy_pass http://api:8000/;` matters**: with this `location /api/` block, Nginx rewrites `/api/jobs` to `/jobs` when forwarding to the Python API. If you change how `proxy_pass` is written, verify path-rewriting rules so the API does not receive `/api/jobs` by mistake and return 404.

Create `frontend/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Multi-tier Compose Lab</title>
</head>
<body>
  <h1>Multi-tier Compose Lab</h1>
  <form id="form">
    <label>
      Job:
      <input id="title" maxlength="100" value="Check queue">
    </label>
    <button type="submit">Submit job</button>
  </form>
  <p id="message">Ready</p>
  <p id="stats"></p>
  <ul id="jobs"></ul>
  <button id="refresh" type="button">Refresh status</button>

  <script>
    const form = document.getElementById("form");
    const message = document.getElementById("message");
    const jobs = document.getElementById("jobs");
    const stats = document.getElementById("stats");

    async function refresh() {
      const response = await fetch("/api/jobs");
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      jobs.replaceChildren();
      for (const job of data.jobs) {
        const li = document.createElement("li");
        // textContent avoids injecting raw HTML from user-supplied titles.
        li.textContent = job.id.slice(0, 8) + " — " +
          job.title + " — " + job.status;
        jobs.appendChild(li);
      }

      const summaryResponse = await fetch("/api/stats");
      if (!summaryResponse.ok) {
        stats.textContent = "Failed to load stats";
      } else {
        const summary = await summaryResponse.json();
        stats.textContent = "Queued: " + summary.queued +
          " / Done: " + summary.done + " (cache TTL 5s)";
      }
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const title = document.getElementById("title").value;
        const response = await fetch("/api/jobs", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({title}),
        });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const result = await response.json();
        message.textContent = "Accepted job " + result.id.slice(0, 8);
        await refresh();
      } catch (error) {
        message.textContent = "Error: " + error.message;
      }
    });

    document.getElementById("refresh").addEventListener("click", async () => {
      try {
        await refresh();
      } catch (error) {
        message.textContent = "Error: " + error.message;
      }
    });

    refresh().catch((error) => {
      message.textContent = "Could not reach API: " + error.message;
    });
  </script>
</body>
</html>
```

In the browser, `fetch("/api/jobs")` uses the **same origin** as the HTML page. Thanks to the Nginx reverse proxy, you do not need to hard-code Compose hostnames in JavaScript or enable CORS just to run this lab.

**Note on proxying when the API is recreated:** with the minimal Nginx configuration above, Nginx can cache the upstream IP resolved at startup. If the API is recreated and gets a new IP while the frontend stays running, the proxy may need a **reload/recreate** to re-resolve `api`. Production should consider dynamic resolver configuration or a stable service entry point compatible with Docker DNS and your deployment strategy.

## 10. `compose.yaml`: Wiring All Six Services and Two Networks

Create `compose.yaml` in the lab root directory:

```yaml
name: multi-tier-lab

x-backend-env: &backend-env
  DB_HOST: db
  DB_NAME: appdb
  DB_USER: app
  CACHE_HOST: cache
  MQ_HOST: queue
  MQ_USER: labuser
  MQ_PASSWORD: training-queue-pass-not-real

services:
  frontend:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - edge
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./backend
    image: multi-tier-lab-api:local
    command: ["python", "-u", "api.py"]
    environment:
      <<: *backend-env
    secrets:
      - db_password
    networks:
      - edge
      - private
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
      queue:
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
      start_period: 15s

  worker:
    build:
      context: ./backend
    image: multi-tier-lab-worker:local
    command: ["python", "-u", "worker.py"]
    environment:
      <<: *backend-env
    secrets:
      - db_password
    networks:
      - private
    depends_on:
      db:
        condition: service_healthy
      queue:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/001-init.sql:ro
    networks:
      - private
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - private
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  queue:
    image: rabbitmq:4-alpine
    hostname: queue
    environment:
      RABBITMQ_NODENAME: rabbit@queue
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: training-queue-pass-not-real
    volumes:
      - mq-data:/var/lib/rabbitmq
    networks:
      - private
    healthcheck:
      test: ["CMD-SHELL", "rabbitmq-diagnostics -q check_running"]
      interval: 10s
      timeout: 5s
      retries: 15
      start_period: 20s

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import urllib.request
        with urllib.request.urlopen(
            "http://api:8000/health", timeout=5
        ) as response:
            assert response.status == 200
        print("smoke-PASS", flush=True)
    networks:
      - edge
    depends_on:
      api:
        condition: service_healthy

networks:
  edge:
  private:
    internal: true

volumes:
  pg-data:
  mq-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 10.1. Reading the File by Responsibility Group

| Compose element | Why it is declared |
| --- | --- |
| `services.frontend.ports` | Only `frontend` is reachable from the host; binds `127.0.0.1` to avoid exposing all interfaces |
| `services.api.networks` | `api` bridges both the frontend-facing network and the data network |
| `services.db/cache/queue.networks` | DB/cache/queue do not join `edge` and do not publish host ports |
| `services.worker.networks` | `worker` only uses `private` and does not need to receive HTTP from browsers |
| `networks.private.internal: true` | Reduces external routing from the internal network via Docker's mechanism, does not replace auth |
| `depends_on: service_healthy` | Waits for selected dependencies to pass healthcheck during startup |
| `pg-data:/var/lib/postgresql/data` | Preserves the database cluster across recreate and down/up |
| `mq-data:/var/lib/rabbitmq` | Preserves broker state on a volume; a stable hostname/nodename keeps node identity consistent across recreates |
| `db_password` | Supplies the DB password as a file to db/api/worker instead of putting the secret directly in env vars |
| `cache` without volume | Cache is a rebuildable copy; cached data is lost when the container is removed |
| `smoke.profiles: [test]` | One-off test that does not start by default with the stack |

**Note on the name `private`:** that is just a network name we chose. `internal: true` does not turn Compose into a complete production security isolation system; the `api` service has a foot in both networks, so application logic remains a critical boundary to protect.

### 10.2. Why Are the Healthchecks Different?

- PostgreSQL uses `pg_isready` to check connection readiness, though this **does not verify full schema or business permissions**.
- Redis uses `redis-cli ping`, which is lightweight enough to detect Redis responsiveness in the lab.
- RabbitMQ uses `rabbitmq-diagnostics -q check_running` to verify the broker app on the node, not an end-to-end message.
- The API uses HTTP GET `/health`, which checks DB, Redis, and TCP socket reachability to the broker.
- Frontend uses an HTTP GET to Nginx itself; this healthcheck **does not prove the API can complete all tasks**, so smoke/integration tests are still required.
- The worker is a **background** message consumer. Seeing the worker container `running` does not prove messages are being processed. You must exercise the end-to-end path and inspect logs/DB.

**Healthchecks do not automatically restart unhealthy containers.** `restart:` acts on PID 1 lifecycle according to Engine policy; there is no default automatic restart simply because a healthcheck turns `unhealthy`.

### 10.3. Notes on Data and Password Policies

- PostgreSQL receives its password from a secret file during initialization. Once `pg-data` already holds a cluster, **changing the secret file does not automatically change the DB password stored in the cluster**. Rotation requires updating the password in the database and updating clients.
- RabbitMQ in the lab uses **dummy** username/password strings in `environment` for ease of practice. Production must use proper secret provisioning, access controls, and TLS; never leave static passwords in Compose.
- Redis runs without authentication, attached only to the private network and with no published ports. Use this only in an isolated learning environment; enable ACL/auth/TLS when deploying appropriately.
- Volume resources remain on the host/Engine after `down`, so backups are required for important data.

## 11. Bringing Up the Stack and Verifying Each Tier

### 11.1. Verifying Input Files

In the `multi-tier-lab` directory, ensure every file in the directory tree has been created and `secrets/db_password.txt` exists.

Run:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Expected service list includes `frontend`, `api`, `worker`, `db`, `cache`, and `queue`; `smoke` is assigned to profile `test` so it does not run during default startup.

In real environments, avoid printing the full `docker compose config` into uncontrolled logs because environment variables/metadata may expose sensitive data. `config --quiet` is appropriate for validating syntax and the model before startup.

### 11.2. Building and Starting with Wait for Healthy

```bash
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

- `--build` builds the API/worker images from `backend/Dockerfile` before starting.
- `-d` runs detached.
- `--wait` waits for running/healthy status per Compose rules, with a 180-second timeout in this example.
- If your Compose version does not support `--wait` or `--wait-timeout`, run `up -d --build` and then check `ps`/health/logs manually.

**This is the command's maximum wait time**, not a guarantee that every machine will finish within that window. Pulling PostgreSQL/RabbitMQ or installing Python libraries for the first time can be slow due to network speed; build/download and runtime readiness are two distinct phases.

Expected state:

- `db`, `cache`, `queue` report healthy.
- `api`, `frontend` report healthy.
- `worker` is running and its logs show `worker-consuming`.
- `smoke` does not start by default because it belongs to profile `test`.

Inspect logs selectively:

```bash
docker compose logs --tail=50 db cache queue
docker compose logs --tail=50 api worker frontend
```

If the API waits for a very long time, check **DB init SQL**, RabbitMQ credentials, Docker networks, or the secret file; do not rush to run `down -v`.

### 11.3. Checking HTTP and the Reverse Proxy

From the **host machine**:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS http://127.0.0.1:8080/api/stats
```

- `/` returns the UI HTML.
- `/api/health` is rewritten by Nginx to `/health` on the API, expected JSON `{"status":"ready"}`.
- `/api/stats` returns JSON counts of queued/done jobs, initially `0/0`.

On PowerShell, if `curl` is an alias, use `curl.exe`. From a browser, open `http://127.0.0.1:8080/` to view the UI.

**Do not try `http://api:8000/` from the browser on the host.** The service name `api` is only resolved by Docker DNS from containers on a shared network. Successful proxying through `frontend` proves the internal HTTP tier is connected properly.

### 11.4. Submitting a Job via the API

From the host:

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/jobs \
  -H "Content-Type: application/json" \
  -d '{"title":"kiem-tra-hang-doi"}'
```

On PowerShell, you can write it as a single line to avoid line-continuation syntax differences:

```powershell
curl.exe -fsS -X POST http://127.0.0.1:8080/api/jobs -H "Content-Type: application/json" -d '{"title":"kiem-tra-hang-doi"}'
```

**Illustrative** output:

```json
{"id":"0af13d45c6ea40fab4239c02d44f1447","status":"queued"}
```

The `id` value is generated fresh each time and is not fixed. A 202 response means the job was accepted and the message was published in the demo flow, **not that processing has finished**.

After a short moment, read the list:

```bash
curl -fsS http://127.0.0.1:8080/api/jobs
curl -fsS http://127.0.0.1:8080/api/stats
```

You will see the job transition from `queued` to `done` if the worker is processing normally. Cached stats may lag by a few seconds due to the TTL.

### 11.5. Inspecting Database, Cache, and Queue from Their Respective Containers

You do not need to publish management ports for PostgreSQL/Redis/RabbitMQ to the host. Use `docker compose exec`:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT id, title, status FROM jobs ORDER BY created_at DESC LIMIT 5;"

docker compose exec cache redis-cli PING
docker compose exec cache redis-cli GET stats:jobs

docker compose exec queue rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
```

When running on PowerShell, place each command on **one line** unless using proper PowerShell line continuation.

**Expected:**

- PostgreSQL displays the job row with status `done`.
- Redis PING returns `PONG`. The `stats:jobs` key may return `(nil)` if the 5-second TTL has expired, which is **not an error**.
- RabbitMQ may show the `jobs` queue with `messages_ready=0` once the worker consumes and ACKs all work. The unacknowledged column is typically `0` once the worker finishes.

An empty queue **does not by itself prove work succeeded**: a message might never have been published, may have been ACKed, dropped, or left in another state. Combine worker logs and PostgreSQL rows to verify end-to-end.

### 11.6. Running the Optional Smoke Test Container

```bash
docker compose run --rm smoke
```

Expected output:

```text
smoke-PASS
```

The `smoke` service belongs to profile `test`. `run --rm smoke` invokes that test runner once and removes the container afterward; there is no need to enable the whole profile or publish a port for `smoke`. It tests the API from the **`edge` network**, without relying on cURL on the host.

This is a **simple smoke test**, not a replacement for the job creation and worker completion verification above.

## 12. Observing Each Tier When a Service Fails

A multi-tier architecture requires **fault isolation**. When a browser request fails, do not immediately restart all services or delete volumes.

### 12.1. If Frontend Returns 502 Bad Gateway

Nginx may be unable to reach the API. Check:

```bash
docker compose ps
docker compose logs --tail=100 frontend api
docker compose exec frontend nginx -t
```

Questions to ask:

- Is the API running and healthy?
- Is Nginx proxying `api:8000` or mistakenly using `localhost:8000`?
- Do `frontend` and `api` share the `edge` network?
- Was `api` just recreated with a new IP that Nginx has not re-resolved yet?

In the lab, you can recreate `frontend` when `api` changes containers:

```bash
docker compose up -d --force-recreate frontend
```

This is a lab workaround, not a high-availability strategy. Real systems need appropriate DNS resolvers/routing and rollout mechanisms.

### 12.2. If API Returns 503 on `/health`

Check dependencies in order:

```bash
docker compose ps
docker compose logs --tail=100 api db cache queue
docker compose exec db pg_isready -U app -d appdb
docker compose exec cache redis-cli PING
docker compose exec queue rabbitmq-diagnostics -q check_running
```

- If DB fails: inspect init SQL, secret file, data volume, and readiness.
- If Redis fails: the cache can be rebuilt, though the demo API treats Redis as a readiness dependency.
- If RabbitMQ fails: the API cannot publish jobs; the frontend must not report job completion.
- If the healthcheck hits the wrong port: inside the container it uses port **8000**, not host port 8080.

`depends_on: condition: service_healthy` orders **startup**, and does not guarantee dependencies remain up afterward. Applications still need retries/timeouts/reconnection if a service dies at runtime.

### 12.3. If `POST /jobs` Returns 202 but the Job Never Becomes `done`

Check:

```bash
docker compose logs --tail=100 worker
docker compose exec queue rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
docker compose exec db psql -U app -d appdb \
  -c "SELECT id, status FROM jobs ORDER BY created_at DESC LIMIT 10;"
```

Possibilities:

1. The worker is not running or cannot authenticate to RabbitMQ.
2. The worker received the message but failed to connect to the DB before ACKing.
3. The message was redelivered after a crash; the SQL update by ID provides partial idempotency.
4. The API inserted the DB row but failed to publish; this is the demo's consistency gap, requiring an outbox/reconciliation in real deployments.
5. The job is already `done`, but `/stats` is serving cached data for a few seconds.

**Do not use the broker's `healthy` state as proof that the worker processed jobs.** Broker healthchecks are separate from worker business logic.

### 12.4. If the Database "Loses" Rows After Recreate

Check the project name, named volume name, and DB mount. `pg-data:/var/lib/postgresql/data` retains data across recreate and down/up on the same Docker Engine **as long as the volume has not been deleted**. Changing the project name can create a new volume, making the DB look freshly initialized.

Do not run `docker compose down -v` to fix errors: that command can delete the very volume containing the data you want. Prefer:

```bash
docker compose config --volumes
docker volume ls
docker compose ps -a
docker compose logs --tail=100 db
```

Verify data at the source before changing configuration, and especially before upgrading PostgreSQL versions.

## 13. Lifecycle Experiments: Stop, Recreate, Down, and Persistent Data

### 13.1. Stopping the Worker While Keeping the API Running

```bash
docker compose stop worker
```

Submit more jobs from the frontend or cURL. The API can still write rows to PostgreSQL and publish messages to RabbitMQ, but with **no worker consuming**, jobs wait in the queue.

Observe:

```bash
docker compose exec queue rabbitmqctl list_queues name messages_ready
curl -fsS http://127.0.0.1:8080/api/jobs
```

Then:

```bash
docker compose start worker
docker compose logs --tail=50 worker
```

Eligible messages are delivered and job statuses transition to `done`. **Durable queues + persistent messages** increase the likelihood that messages survive a controlled broker restart, though they are not a guarantee against every failure; production requires replication/quorum queues, backups, and official RabbitMQ best practices.

### 13.2. Recreating the API Does Not Mean Deleting the DB

When modifying `backend/api.py`, because the lab **COPYs code into the image at build time**, you must rebuild and recreate the API:

```bash
docker compose up -d --build --force-recreate api
docker compose ps
```

If the frontend still holds the old upstream IP after the API is recreated, recreate the frontend as described earlier. The PostgreSQL volume and RabbitMQ volume do not need to be deleted just because API code changed.

Unlike bind-mounting source code in dev, a built image **does not automatically see new code on the host** until rebuilt.

### 13.3. Down Then Up: DB/Queue Keep Data, Cache May Be Empty

```bash
docker compose down
docker compose up -d --build --wait --wait-timeout 180
curl -fsS http://127.0.0.1:8080/api/jobs
```

Comparison:

| Component | Default across `down` then `up` | What to understand |
| --- | --- | --- |
| PostgreSQL `pg-data` | **Retains data** | Same project name and volume not deleted |
| RabbitMQ `mq-data` | **Retains broker state** per volume/nodename config | Does not replace HA/backup strategies |
| Redis cache without volume | **Loses cache data** when container is recreated | API can rebuild cache from DB |
| API/worker containers | Recreated | Code/config determined by image and Compose |
| Frontend container | Recreated | Static files mounted from host remain |

In the lab, `GET /jobs` still returns rows stored in PostgreSQL, while `GET /stats` needs to re-populate the result in Redis.

### 13.4. Cleaning Up the Lab and Data-Deletion Warnings

Remove containers/networks while **keeping named volumes**:

```bash
docker compose down
```

This is the recommended default cleanup when you want to keep data.

Only when you **intentionally want to delete demo data** and have verified the right project:

```bash
# LAB ONLY, DO NOT USE ON IMPORTANT DATA:
docker compose down -v
```

The `-v` flag deletes `pg-data` and `mq-data` belonging to the project. **Do not** use it to "re-run migrations", "fix healthchecks", "reload new secrets", or "restart the API". If a volume contains data that may need recovery, back it up first.

## 14. What to Add When Moving from Lab to Production

Compose is very useful for development, integration testing, and certain controlled deployments. However, a working lab **does not mean the architecture is production-ready**.

| Aspect | Lab illustration | Upgrades to consider |
| --- | --- | --- |
| **Frontend** | Nginx HTTP on host loopback | TLS, public reverse proxy with auth, rate limiting, versioned static assets |
| **API** | Python stdlib server, no auth | Production framework/server, authentication, request validation, tracing, quotas |
| **Database** | Single PostgreSQL instance, named volume | Backup/restore, migrations, HA, monitoring, separated role privileges, encryption |
| **Cache** | Unauthenticated Redis, 5s TTL | ACL/TLS, eviction policy, cache miss/invalidation strategy, HA if needed |
| **Queue** | Single-node RabbitMQ, durable queue | Quorum queues, DLQ, retry/backoff, publisher confirms, capacity planning |
| **Worker** | Single consumer, ACK after DB commit | Full idempotency, poison message handling, bounded concurrency, metrics |
| **Secrets** | DB password from file, dummy Rabbit credentials in YAML | Secret manager, rotation, least privilege, no hard-coded credentials |
| **Networking** | Two Docker networks, only frontend published | Firewalls, zero-trust/service auth if needed, inter-service TLS |
| **Healthcheck** | Per-service probes | Separate liveness/readiness, avoid heavy probes, alerting |
| **Image/build** | Version ranges for pip and image tags | Lock dependencies, pin digests, SBOM, CVE scanning, controlled updates |
| **Deployment** | `docker compose up -d` | Rollout/rollback, monitoring controller, multi-host orchestration if needed |

### 14.1. Consistency Between Database and Broker

In the demo API, two operations **are not in the same transaction**:

1. INSERT job row in PostgreSQL.
2. Publish message to RabbitMQ.

If step 1 succeeds and step 2 fails, the row can stay stuck in `queued`. Retrying `POST` without an idempotency key can create **two distinct jobs**.

A production architecture typically considers:

- **Transactional outbox:** write the job row and event to publish **in the same DB transaction**; a separate publisher forwards the outbox to RabbitMQ.
- **Publisher confirms:** confirm at the protocol level that the broker received the message, while still handling retries/duplicates.
- **Consumer idempotency:** job IDs are tracked and all side effects tolerate repeated execution.
- **Reconciliation:** periodically check rows stuck in `queued` too long or failed messages and handle appropriately.
- **Dead-letter queue:** repeatedly failing messages are quarantined rather than looping forever.

### 14.2. Cache Consistency and "Data Correctness"

Caching reduces DB load, but you must always state **how stale data can be**. With `GET /stats` having a 5-second TTL, the UI may display `queued=1` even after the DB already shows `done`. That is a cache consistency tradeoff, not necessarily a worker bug.

The business tier must decide which endpoints allow eventual consistency and which must read from the source of truth. Never use a cache as the sole source for money, access rights, or critical transactions without an appropriate consistency model.

### 14.3. Healthchecks and `depends_on` Do Not Replace Retries

`depends_on: condition: service_healthy` makes Compose wait for dependencies at startup, but if PostgreSQL or RabbitMQ drops connections **later**, Compose will not repair the API's connection pool. The backend needs timeouts, reconnection, and **bounded** retries—never blindly repeating every operation in a way that duplicates messages or SQL writes.

An `unhealthy` healthcheck also **does not trigger the restart policy by default** while PID 1 is still running. Production requires monitoring and self-healing mechanisms designed beyond health state alone.

## 15. Layered Troubleshooting Workflow

| Symptom | Likely causes | First things to check |
| --- | --- | --- |
| Browser cannot open `127.0.0.1:8080` | Frontend not running, host port in use | `docker compose ps`, frontend logs, `ports` |
| Frontend returns 502 | API down/unhealthy, wrong proxy hostname/port, Nginx holding old IP | `logs frontend api`, shared `edge`, recreate/reload proxy |
| `GET /api/health` returns 503 | DB/cache/queue not ready | Healthchecks, logs, and service DNS on `private` |
| Browser calls `http://api:8000` and gets DNS error | Browser is not on Docker DNS | Call `/api/...` via same-origin frontend |
| API DB connection refused | DB not ready, wrong hostname/port/network | `pg_isready`, `private` network, DB logs |
| API gets password error despite changing secret file | Existing DB cluster does not auto-update role password | Check role, DB rotation procedure, avoid deleting volume |
| Redis `GET stats:jobs` returns nil | TTL expired or Redis restarted | Call `/api/stats` to repopulate cache |
| API POST returns 503 but DB has `queued` row | DB insert succeeded, publish failed | Broker logs, transactional outbox/reconciliation |
| Job stays `queued` though RabbitMQ is healthy | Worker stopped, auth error, or message processing error | `logs worker`, queue depth, DB row |
| Worker processes the same ID again | Message was unacked, broker redelivered | Ensure idempotency, audit side effects |
| Queue `messages_ready` keeps growing | Worker not consuming fast enough | Worker status/logs, prefetch, capacity |
| Queue shows 0 while DB is not `done` | Message never published, wrongly ACKed, or lost | Check DB, broker publish/ack, logs |
| DB "empty" after `down/up` | Project/volume changed, wrong mount, volume deleted | `config --volumes`, `docker volume ls`, inspect mount |
| API code edited but changes not visible | Image uses `COPY`, not rebuilt | `up -d --build --force-recreate api` |
| Frontend 502 after API recreate | Nginx needs updated upstream DNS | Reload/recreate frontend or configure dynamic resolver |
| Tests pass on laptop but CI hits port conflict | Both bind 8080 on the same Engine | Do not publish in CI or assign unique host ports |
| Full `docker compose config` leaks credentials | Environment holds sensitive values | Do not print configs containing secrets; use secret manager, rotate if leaked |

### 15.1. Ordered Diagnostics Instead of Changing Everything at Once

1. **Tooling:** `docker compose version`, `docker info` to confirm Engine/Compose work.
2. **Configuration:** `docker compose config --quiet` to validate YAML, networks, volumes, and secret file paths.
3. **Status:** `docker compose ps -a` to find `exited`/`unhealthy` services.
4. **Logs:** `docker compose logs --tail=100 frontend api worker db cache queue`, without printing secrets.
5. **HTTP:** `curl -fsS http://127.0.0.1:8080/api/health` to separate frontend/proxy/API.
6. **Backend:** use `exec` to check DB SQL, Redis PING, and RabbitMQ queues.
7. **Pipeline:** submit a new job and watch the 202 response, queue depth, worker logs, and DB status.
8. **Data:** if state differs after a restart, verify project name/named volume before considering any reset.

Do not rely on a single state like `running` or queue depth 0 to conclude the entire pipeline succeeded.

## 16. Practice Exercises and Self-Check Questions

**Question 1.** Why does a browser calling `http://api:8000/jobs` usually fail in the lab even though Nginx can call it?

**Answer:** The hostname `api` is resolved by Docker DNS inside Compose networks. The host browser is not on that network. Calling `/api/jobs` hits Nginx on the same origin, and Nginx proxies to `api:8000`.

**Question 2.** Which service needs to publish a host port, and which ones do not?

**Answer:** In the lab, only `frontend` publishes `127.0.0.1:8080:80`. API, PostgreSQL, Redis, RabbitMQ, and worker communicate over Docker networks using service names and internal ports without publishing host ports.

**Question 3.** Why does `api` join both `edge` and `private` while `worker` only joins `private`?

**Answer:** The API receives traffic from the frontend and connects to data services. The worker only needs RabbitMQ and PostgreSQL and does not need direct HTTP requests from browsers.

**Question 4.** If the Redis cache is lost after `down/up`, does that mean the job list is lost?

**Answer:** No. The source of truth for jobs is in PostgreSQL `pg-data`. Redis only holds a TTL-bounded copy of stats; the API can rebuild the cache from the DB.

**Question 5.** Why do PostgreSQL and RabbitMQ have named volumes while the lab's Redis does not?

**Answer:** The DB holds the business data source; the broker has state/messages to manage, whereas the cache can be rebuilt. Actual durability still depends on backups/HA and each system's configuration.

**Question 6.** Does HTTP 202 from `POST /jobs` prove the worker finished processing?

**Answer:** No. It proves the request was accepted per the endpoint contract. You must read the status in DB/API to know the job is `done`.

**Question 7.** If the worker updates the DB and crashes before ACKing, what can happen?

**Answer:** RabbitMQ can redeliver the unacked message. The worker must support repeated processing by job ID while controlling side effects.

**Question 8.** Why can the API leave a job in `queued` if message publishing fails?

**Answer:** DB INSERT and RabbitMQ publish are two separate operations with no shared distributed transaction. Production can use a transactional outbox/reconciliation.

**Question 9.** Does `depends_on: service_healthy` guarantee DB connections will never drop afterward?

**Answer:** No. It coordinates startup; API/worker still need timeouts, retries, reconnection, and runtime error handling.

**Question 10.** Why is running `docker compose down -v` to fix an API bug dangerous?

**Answer:** It can delete the `pg-data` and `mq-data` named volumes, causing data loss. Fixing code/images/config does not require deleting volumes.

**Question 11.** After editing `backend/api.py`, why might `docker compose restart api` not be enough?

**Answer:** The Dockerfile uses `COPY`, so the old code is baked into the existing image. You must rebuild the image and recreate the container, e.g. `docker compose up -d --build --force-recreate api`.

**Question 12.** Why can `GET /api/stats` still show `queued` for a few seconds after a job is already `done`?

**Answer:** The stats result is cached in Redis with a 5-second TTL; this demonstrates eventual consistency from caching in the demo.

**Question 13.** Is an unauthenticated Redis attached only to an internal network secure enough for production?

**Answer:** No. Network isolation reduces exposure but does not replace Redis ACL/auth/TLS, container/daemon privileges, firewalls, and operational access controls.

**Question 14.** If you change `secrets/db_password.txt` after the DB already has a named volume, does the PostgreSQL role password change automatically?

**Answer:** No. Initialization scripts/input passwords usually only take effect when creating a new cluster. Rotation must update the password in the database and then update consumers via a controlled procedure.

**Question 15.** If API/worker require a message broker, what happens to jobs when Compose runs only the queue without a worker?

**Answer:** The API can publish messages to the broker; jobs wait to be consumed. The broker itself does not execute worker business logic.

### 16.1. Guided Extension Exercises

1. **Worker outage:** stop `worker`, submit two jobs, inspect `messages_ready`, then start `worker`. Record job statuses before/after; explain why the broker holds messages.
2. **Cache miss:** call `/api/stats`, wait past the TTL, inspect Redis again, and call `/api/stats` once more. Explain why DB data is not lost.
3. **API recreate:** build/recreate `api`, check whether Nginx still proxies properly. If 502 occurs, inspect upstream DNS and reload/recreate `frontend`.
4. **Data persistence:** create a job, run `down`, `up`, and verify the job remains in PostgreSQL. Never use `down -v` when proving data retention.
5. **Production design:** sketch an outbox publisher, DLQ, and monitoring; pinpoint the transactional boundary and where stuck jobs are detected.

## 17. Design Checklist Before Moving to CI or Other Environments

- [ ] Clearly separated responsibilities for frontend, API, database, cache, queue, and worker.
- [ ] Browsers only access published endpoints; no Docker service DNS hard-coded in browser JavaScript.
- [ ] Only truly necessary services publish host ports; data ports are not exposed unnecessarily.
- [ ] Services communicate via Compose service names and proper container ports.
- [ ] DB uses named volumes, backups, and a proper schema migration strategy.
- [ ] Cache has clear TTL/eviction/invalidation policies and is never treated as the source of truth.
- [ ] Queue has durability, ACK, retry, DLQ, idempotency, and lag monitoring policies for real environments.
- [ ] API uses timeouts when calling DB/cache/queue and handles runtime errors instead of relying solely on `depends_on`.
- [ ] Healthchecks measure meaningful signals; `unhealthy` is not mistaken for automatic restart.
- [ ] Secret files are not committed; credentials are never logged in config/env/logs/health output.
- [ ] Tested from the host through frontend, from containers via service DNS, and through the create-job → worker → DB flow.
- [ ] Verified what survives `stop` and `down`, and what can be destroyed by `down -v`.
- [ ] CI uses isolated project names, avoids host port collisions, and cleans up within scope.
- [ ] Image tags/dependencies are controlled; lab passwords are never used in production.

## 18. Summary

- **Frontend** serves the UI and acts as the HTTP gateway; **API** handles requests and coordinates business logic; **PostgreSQL** is the source of truth; **Redis** is a rebuildable cache; **RabbitMQ** transports messages; **worker** processes asynchronous tasks.
- **A Compose service is an operational boundary**, not necessarily a separate physical server tier. Multiple services can run on the same Docker Engine while keeping processes, networks, and data lifecycles isolated.
- **Browsers and containers have different DNS spaces.** Browsers call the frontend; Nginx proxies to `api:8000` inside the Docker network.
- **Do not publish DB/cache/queue** if they only serve internal containers. Multiple networks can limit communication paths, but authentication and authorization are still needed.
- **Healthchecks and `depends_on`** coordinate startup; applications still need retries/reconnection and end-to-end testing.
- **Databases, caches, and queues have different data semantics.** Named volumes for DB/broker do not replace backups; cache TTLs are not business commits; durable queues do not imply exactly-once delivery.
- **Post-processing ACKs and idempotency** handle message redelivery. To prevent orphaned `queued` rows on publish failure, consider outbox/reconciliation patterns.
- **Recreating containers does not mean deleting data.** Regular `docker compose down` preserves named volumes; `down -v` can delete them.
- **A working lab is only the first step.** Real deployments require a secrets manager, auth/TLS, migrations/backups, HA, observability, and version control.

### Official Docker and Technology Documentation for Further Reading

- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [PostgreSQL — Documentation](https://www.postgresql.org/docs/)
- [Redis — Documentation](https://redis.io/docs/latest/)
- [RabbitMQ — Publisher confirms and consumer acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [NGINX — Reverse Proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)

When you view a multi-tier stack through **data flows, entry points, dependencies, and state lifecycles**, you know **which service should connect to which, what data must be preserved, and at which tier an error should be investigated**. Docker Compose helps model and practice those boundaries in a reproducible configuration, though ultimate security and reliability still depend on application design and operational practices.
