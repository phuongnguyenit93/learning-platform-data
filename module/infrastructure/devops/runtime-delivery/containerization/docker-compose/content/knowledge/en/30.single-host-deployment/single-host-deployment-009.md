# Identifying Single Points of Failure and Multi-Host Self-Healing Limits

A Docker Compose application running three containers—`gateway`, `api`, and `db`—on one machine can pass healthchecks, use `restart: unless-stopped`, and still **stop serving completely if that single machine loses power, suffers disk failure, or loses network connectivity**. Even scaling `api` to three replicas, as long as every replica runs on the same Docker Engine/host, they share the same risk from power, OS, Docker daemon, filesystem, network uplink, and host physical hardware. **Multiple containers do not equal multiple failure domains.**

In development and integration testing environments, single-host deployment with Docker Compose is very effective: easy to reproduce services, networks, volumes, environments, healthchecks, secrets, and dependencies. In real operations, that same simplicity defines clear limits: standalone Compose **cannot automatically move containers to another host** when the host running the Docker Engine stops working. Restart policies and healthchecks can aid recovery **within an active Engine**, yet cannot turn a stack into a multi-node HA cluster.

This lesson belongs to the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its goal is to identify **single points of failure (SPOFs)** across infrastructure and applications, build a self-recovery capability table by failure mode, practice on an **Nginx → Python API → PostgreSQL** stack with named volume and secret, verify behavior when stopping services or crashing processes, and determine when off-host backups, standby machines, or a multi-node orchestrator are needed instead of continuing to tune Compose.

> **Practice safety:** `stop`, `start`, and simulated crash commands must run only on disposable lab projects, **never on production or shared Docker daemons**. Passwords and addresses in this lesson are illustrative data only. These commands are guides for self-verification; do not run destructive runtime experiments or attempt to break real machines.

## 1. What Is a Single Point of Failure? Why Can Three Containers Stop Together?

A **single point of failure (SPOF)** is any component whose failure makes the required functionality unavailable because no fallback path meets the requirement. An SPOF does not have to be a container: it can be a physical host, power feed, data disk, lone reverse proxy, lone primary database, NIC/uplink, or an external dependency.

A single-host deployment structure looks like:

```text
                        Client
                          │
                       DNS/route
                          │
                  Host A: one machine
           ┌──────────────┴────────────────┐
           │    Docker Engine + kernel     │
           │                               │
           │  gateway :80                  │
           │      │   app network          │
           │      ▼                        │
           │     api                       │
           │      │   data network         │
           │      ▼                        │
           │  PostgreSQL db                │
           │      │                        │
           │      ▼                        │
           │  local named volume           │
           └──────────────┬────────────────┘
                          │
            power / RAM / CPU / disk /
              network / OS / Docker daemon
                          │
                 Shared Host A failure domain
```

An error inside `api` does not necessarily take down `db`. However, a **full host failure** takes down gateway, API, and database together. If the named volume resides only on Host A's drive, losing that drive can also destroy **the live data itself**, not just cause downtime.

### Two Assessment Axes: Functionality and Failure Domain

| Component | What Happens If It Fails? | Is There a Fallback? |
| --- | --- | --- |
| One API process | Requests hitting that replica fail | May restart or other replicas serve if proper routing is configured |
| Lone gateway | Clients lose the entry point even while API/DB run | No, without an alternate ingress/proxy |
| Lone PostgreSQL | Flows needing DB reads/writes fail | No, without replication/failover and app reconnect handling |
| Named volume on one SSD | Data becomes unreachable or lost if SSD fails | No, without independent backups/replicas |
| Host A | All containers stop serving together | No, without Host B and traffic/workload cutover |
| DNS or upstream network | Clients cannot reach the entry point | Only with tested alternate network/DNS/ingress paths |
| External payment/email/queue | Part of business workflow fails while local services stay healthy | Depends on fallback architecture, retries, and SLAs |

**Key takeaway:** Define which functions must be protected. A site might still return static pages when the DB is down while order checkout fails; never look only at "website returned HTTP 200" to conclude there is no SPOF.

## 2. Distinguishing Restarts, Healthchecks, Replicas, and Multi-Host Recovery

Docker Compose declares the model and drives operations on the targeted Docker Engine. Docker Engine enforces container restart policies. These two layers differ from a cluster scheduler capable of placing workloads onto **another host**.

| Mechanism | Primary Condition / Effect | What It Does **Not** Do Automatically |
| --- | --- | --- |
| `restart: on-failure` | Engine tries restarting container when main process exits non-zero per policy | Does not restart just for `unhealthy`; does not move across hosts |
| `restart: unless-stopped` | Engine auto-restarts per policy, respecting manual-stop state | Does not revive a powered-off host; does not create standby nodes |
| `healthcheck` | Runs a probe inside container to record `healthy`/`unhealthy` | Does not fix bugs, shift traffic, or restart containers solely for unhealthy |
| `depends_on.condition: service_healthy` | Compose waits for dependency health at start per model | Does not keep dependency alive after the app starts |
| `docker compose up --scale api=3` | Creates/reduces `api` container count on current daemon | Does not autoscale by CPU; does not distribute across multiple hosts |
| Backups | Creates data copies for planned recovery | Does not maintain HTTP availability or auto-fail over |
| Docker Swarm / Kubernetes | Can maintain desired workload counts and reschedule across multi-node clusters | Does not guarantee zero downtime, distributed data, or recovery if cluster lacks capacity |

### An `unhealthy` Container Can Stay `running`

If an API's healthcheck endpoint returns 503 while the Python process keeps running, Docker typically reports `State.Status=running` alongside `State.Health.Status=unhealthy`. The Docker Engine **does not automatically restart solely because of that health status**. Changing to `restart: always` will not turn a 503 probe into 200. Investigate dependencies, fix the probe/app, or build an external controller if health-driven container replacement is required.

### Restart Does Not Mean Reschedule

When PID 1 dies while the Engine stays up, a restart policy brings the **same container** back on the **same daemon**. If Host A's kernel/machine dies, daemon A can no longer enforce any policy. `docker compose up -d` also will not silently connect to Host B to spin up replacement containers.

### Three Replicas on Host A Still Share Host A

```text
Host A
┌─────────────────────────────────┐
│ api-1   api-2   api-3           │
│      same Docker Engine         │
│      same CPU/RAM/power/network │
└─────────────────────────────────┘
              │
         Host A lost
              ▼
         All three lost
```

Additional replicas absorb capacity or **process** crashes, not **failure domains**. To survive losing a host, workloads must span multiple qualified nodes backed by resilient networking and traffic routing.

## 3. Classify Failure Modes Before Choosing Protections

Not every bug demands Kubernetes; and not every failure can be solved by `restart`.

| Failure | Typical Blast Radius | What Can Single-Host Compose/Engine Do? | What Is Still Missing? |
| --- | --- | --- | --- |
| API exits non-zero | One API container | Restart per policy if daemon stays up | App recovery, retries/idempotency, and monitoring |
| API deadlocks while PID stays alive | Potentially one endpoint/replica | Healthcheck detects it if probe is sound | No built-in controller replacing unhealthy containers |
| DB process crashes | DB-dependent flows interrupted | Can restart container on same host | DB recovery, data integrity checks, client reconnects |
| Nginx gateway stops | All clients routing via gateway lose entry point | Can start/restart gateway | Ingress redundancy and multi-node routing |
| Docker daemon restarts | Multiple containers impacted depending on config | Policies restart eligible containers once daemon returns | Helpless if host never returns; readiness checks still needed |
| Host OS/kernel/power down | Every service on the host | **Cannot execute anything when host is dead** | Another host + scheduler/failover + ingress |
| SSD full | App/log/DB writes fail | Inspect and clean resources carefully | Disk headroom, quotas, log rotation, alerts, spare storage |
| SSD fails / PGDATA lost | Database data lost or unreadable | Restarting cannot recreate old data | Off-host backups, rehearsed restores, or DB replication |
| Bad secret, failed schema migration | Service runs yet business logic fails | Logs/healthchecks reveal errors | Config management, rollbacks, and safe migrations |
| External DNS/uplink failure | Clients cannot reach the host | Containers may stay healthy internally | Alternate network/DNS/ingress paths and off-host monitoring |
| Unreachable registry | Deploying/pulling new images fails | Running containers can continue serving | Image caches / standby registry per recovery needs |

**Evaluate concrete scenarios**, such as "one process crash," "one unhealthy container," "complete host loss," "unrecoverable disk failure," or "service returned yet data is missing." Each scenario requires different safeguards and recovery targets.

## 4. Lab: Single Host Running Three Tiers with Data in a Named Volume

The lab uses a stack structured as:

```text
Host: http://127.0.0.1:18091
          │
          ▼
 gateway (Nginx:80)
     ├─ GET /health      → gateway responds 200 directly
     ├─ GET /ready       → proxies to API readiness
     └─ /api/visits      → proxies to Python API
                               │
                               ▼
                       db (PostgreSQL:5432)
                               │
                               ▼
                        named volume db_data
```

This exercise **intentionally distinguishes**:

- Gateway keeps returning `/health` even when API or DB fails.
- API exposes `/health/live` (process alive) and `/health/ready` (runs real DB query).
- POST writes a counter to PostgreSQL to test persistence across restarts/recreations without confusing "container up" with "business function works."
- Stopping API or DB breaks functionality even while remaining containers stay up.
- Killing the API process abnormally recovers **on the same host** via restart policy.

This is a minimal dev lab, **not a complete production reference**. The API uses Python's standard library and a broad bootstrap role to simplify setup; production requires least-privilege roles, TLS/auth, connection pooling, observability, backups, resource limits, and service-discovery-aware reverse proxies.

### 4.1. Files to Create

```text
single-host-spof-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── nginx/
│   └── default.conf
├── db/
│   └── 001-init.sql
└── secrets/
    └── db_password.txt
```

Inside a fresh **lab directory** on a test-only machine, Bash/Zsh/WSL2:

```bash
mkdir -p api nginx db secrets
printf 'only-for-single-host-lab\n' > secrets/db_password.txt
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\api', '.\nginx', '.\db', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'only-for-single-host-lab'
```

The password here is public for learning; **never use it on real servers**. If placing the lab in Git, exclude real secret files from version control; local Compose secret files still depend on host file permissions and are not encrypted at rest automatically.

### 4.2. Complete Compose File

Save `compose.yaml`:

```yaml
name: single-host-spof-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: lab_admin
    secrets:
      - db_password
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 5
      start_period: 10s

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/001-init.sql
        target: /docker-entrypoint-initdb.d/001-init.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - data_net
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Structure explanation:

1. Only `gateway` publishes `127.0.0.1:18091`; `api` and `db` open no host ports directly. Across Docker Desktop or remote contexts, verify loopback accessibility on the **target daemon host**.
2. `gateway` and `api` share `app_net`; `api` and `db` share `data_net`. Gateway has no direct network route to DB under these network settings. `internal: true` helps isolate the data network, though it does not replace firewalls or SQL grants.
3. `depends_on` orders startup: DB healthy → API healthy → gateway start. It does **not** shift traffic to another gateway or keep dependents healthy if DB fails later.
4. `restart: unless-stopped` tells the Engine to handle process exits per policy, yet **does not auto-restart manually stopped containers** and never moves workloads to Host B.
5. `db_data` is a **named volume** managed by the stack host's Docker Engine. When the host loses its disk, the volume is not automatically replicated elsewhere.
6. `db_password` is a secret file used for DB bootstrap and API connections. Editing the secret file **does not automatically alter existing role passwords in the PostgreSQL cluster**.
7. `001-init.sql` runs only during **first-time** cluster initialization; it does not re-run on container restarts or when the volume already contains data.
8. Gateway's `healthcheck` calls only Nginx itself; the app healthcheck executes real SQL, yet neither proves service continuity when **the host is no longer operational**.

### 4.3. Initialize the Table in `db/001-init.sql`

```sql
CREATE TABLE IF NOT EXISTS public.visit_count (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    total BIGINT NOT NULL CHECK (total >= 0)
);

INSERT INTO public.visit_count (id, total)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
```

Only one row `id=1` serves as the lab counter. `ON CONFLICT DO NOTHING` makes the INSERT idempotent if SQL must ever re-run in a separate migration. Remember the official PostgreSQL image runs init files **only when PGDATA has no cluster yet**, not on every Compose run.

### 4.4. API Image in `api/requirements.txt` and `api/Dockerfile`

```text
psycopg[binary]==3.2.3
```

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

USER 10001
EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

The API uses Python's HTTP server and Psycopg 3 to query PostgreSQL. Initial builds pull the base image and packages from appropriate registries/indexes. `USER 10001` runs non-root; ensure app files and secrets have readable permissions. Production should use an appropriate WSGI/ASGI server, worker management, signal handling, timeouts, connection pooling, CPU/memory limits, and security patching.

### 4.5. API: Separating Liveness, Readiness, and Data Writes

Save `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def connection():
    with open("/run/secrets/db_password", encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    )


def read_counter():
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT total FROM public.visit_count WHERE id = 1")
            row = cur.fetchone()
    if row is None:
        raise ValueError("visit_counter_missing")
    return row[0]


def increment_counter():
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE public.visit_count SET total = total + 1 "
                "WHERE id = 1 RETURNING total"
            )
            row = cur.fetchone()
    if row is None:
        raise ValueError("visit_counter_missing")
    return row[0]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.send_json(200, {"alive": True})

        if self.path in ("/health/ready", "/api/visits"):
            try:
                total = read_counter()
                return self.send_json(200, {"ready": True, "visits": total})
            except (psycopg.Error, OSError, ValueError) as exc:
                print("DB_READ_FAILED=" + type(exc).__name__, flush=True)
                return self.send_json(503, {"ready": False})

        return self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/visits":
            return self.send_json(404, {"error": "not_found"})

        try:
            total = increment_counter()
            return self.send_json(200, {"visits": total})
        except (psycopg.Error, OSError, ValueError) as exc:
            print("DB_WRITE_FAILED=" + type(exc).__name__, flush=True)
            return self.send_json(503, {"error": "db_unavailable"})


print("API_LISTENING_8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Key takeaways:

- `GET /health/live` does not query the database, proving only that the HTTP process responds.
- `GET /health/ready` runs a `SELECT` using the app's credentials and network, catching DB unreachability or missing tables.
- `GET /api/visits` returns real PostgreSQL data; `POST /api/visits` increments the counter via `UPDATE ... RETURNING`. Transactions commit upon clean exit from the connection context.
- The app keeps running while returning `503` if DB fails—better than conflating every DB error with "API container dead."
- HTTP probes do not replace full business testing. `POST` in the lab **lacks an idempotency key**; blind client retries after a timeout could double-increment if the first write committed.
- Logs print **exception class names** without printing passwords; real projects need structured logs, request IDs, metrics, and correlation tracing.

### 4.6. Gateway in `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "gateway-ok\n";
    }

    location = /ready {
        proxy_pass http://api:8080/health/ready;
        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }

    location /api/ {
        proxy_pass http://api:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }

    location / {
        return 404;
    }
}
```

`proxy_pass http://api:8080;` inside `/api/` preserves the `/api/visits` path matching Python's routes. `GET /health` returns `200` straight from Nginx **even when API/DB are down**; `GET /ready` calls the backend and tests part of the chain. Never call `/health` alone and declare end-to-end success.

**DNS/upstream limit:** Nginx in this lab config resolves `api` when loading configuration and caches the IP. If the API container is **recreated** with a new IP, the gateway may hold the stale upstream IP and return `502` even after the new API is healthy. In the lab, verify/reload Nginx or recreate the gateway deliberately. Production requires dynamic DNS/service discovery and health-aware routing; **never** treat this lab as an HA load balancer.

## 5. Run the Lab and Record Baseline State

### Step 1 — Preflight

From `single-host-spof-lab` holding the files above:

```bash
docker context show
docker compose version
docker compose -p single-host-spof-lab -f compose.yaml config --quiet
docker compose -p single-host-spof-lab -f compose.yaml config --services
```

Confirm the Docker context/daemon **belongs to your practice environment**, not production or a remote server holding real data. `config --quiet` validates only Compose syntax, **not** whether the daemon or target volume is safe. If port `18091` is occupied, change the host port mapping in the file and `curl` commands consistently.

### Step 2 — Bring Up the Stack

```bash
docker compose -p single-host-spof-lab -f compose.yaml up -d --build
docker compose -p single-host-spof-lab -f compose.yaml ps -a
```

Expected after startup settles:

| Service | Typical Status | Notes |
| --- | --- | --- |
| `db` | `Up (healthy)` | `pg_isready` proves server accepts connections, not API SQL grants |
| `api` | `Up (healthy)` | Healthcheck requires reading the counter from DB cleanly |
| `gateway` | `Up (healthy)` | Proves only that Nginx's own `/health` endpoint responds |

Inspect logs by tier:

```bash
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 db
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 api
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 gateway
```

With a fresh volume, PostgreSQL bootstraps and runs `db/001-init.sql`, inserting `total=0`. If reusing a prior volume, the counter **does not reset to 0** and the init file **does not re-run**. Never delete a volume solely because the counter value differs from expectations.

### Step 3 — Verify Through Gateway and Database

From the host running the local lab Docker daemon:

```bash
curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits

curl -i -X POST http://127.0.0.1:18091/api/visits
curl -i http://127.0.0.1:18091/api/visits
```

Expected on a fresh database:

```text
GET  /health       → 200 "gateway-ok"
GET  /ready        → 200 {"ready":true,"visits":0}
GET  /api/visits   → 200 {"ready":true,"visits":0}
POST /api/visits   → 200 {"visits":1}
GET  /api/visits   → 200 {"ready":true,"visits":1}
```

If POST ran previously against the same project volume, the count will be higher; record the **actual baseline count** before issuing the next request. In PowerShell, use `curl.exe` when native `curl` flags are needed instead of aliases.

Cross-check PostgreSQL directly:

```bash
docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  psql -U lab_admin -d labdb \
  -c 'SELECT id, total FROM public.visit_count;'
```

Client responses and DB rows must match. Running SQL inside the DB container tests locally for the lab; it **does not** substitute for testing gateway → API → DB. The counter demonstrates persistent state; real systems must also protect transactions, backups, access rights, and sensitive data.

## 6. Service-Level Failure Tests: Losing Gateway, API, and DB

### Scenario A — Gateway Stops While API/DB Remain Alive

On an **isolated lab project**, run:

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop gateway
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/health
```

Expect `curl` to fail connecting or receive no HTTP response from gateway, while `api` and `db` stay `healthy`. This proves a **single gateway is an entry-point SPOF**. `restart: unless-stopped` does not immediately restart a container **manually stopped** with Compose.

Restore gateway:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start gateway
curl -i http://127.0.0.1:18091/health
```

**Do not conclude "because we set a restart policy, gateway recovers automatically from every failure."** Intentional `stop` differs from a process crash; the Engine applies distinct manual-stop semantics.

### Scenario B — API Stops While Gateway Still Returns Health 200

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop api
docker compose -p single-host-spof-lab -f compose.yaml ps -a

curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits
```

Expect Nginx `/health` to stay `200`, while `/ready` and `/api/visits` return `502 Bad Gateway` or upstream errors because the API is gone. Checking only gateway liveness without testing business paths gives **false confidence**.

Restore:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start api
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/ready
```

Wait for API readiness before concluding. If gateway still returns `502` after **recreating** the API, inspect Nginx DNS/upstream state:

```bash
docker compose -p single-host-spof-lab -f compose.yaml \
  exec -T gateway nginx -t
docker compose -p single-host-spof-lab -f compose.yaml \
  exec -T gateway nginx -s reload
```

Manual reload is only a lab diagnostic/remediation step; true HA needs proper upstream discovery and redundant entry points.

### Scenario C — Database Stops; API Process Lives Yet Is Not Ready

```bash
docker compose -p single-host-spof-lab -f compose.yaml stop db
docker compose -p single-host-spof-lab -f compose.yaml ps -a

curl -i http://127.0.0.1:18091/health
curl -i http://127.0.0.1:18091/ready
curl -i http://127.0.0.1:18091/api/visits
```

Expect gateway `/health` to remain `200`, while readiness/DB-backed API endpoints return `503`. After consecutive failed healthchecks, `api` transitions to `unhealthy` even as PID 1 keeps running. This is **not** a signal to delete the volume or re-initialize the database.

Restore DB:

```bash
docker compose -p single-host-spof-lab -f compose.yaml start db
docker compose -p single-host-spof-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18091/ready

docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  psql -U lab_admin -d labdb \
  -c 'SELECT id, total FROM public.visit_count;'
```

Once DB recovers and the API reconnects, the counter must **retain its pre-stop value**. The named volume persists yet still sits on the **same host and disk**; it is not an off-host copy and cannot recover from total host/disk loss.

### Takeaways from the Three Scenarios

| Failing Service | Gateway `/health` | Client `/api/visits` | Lab Recovery Action |
| --- | --- | --- | --- |
| `gateway` stopped | Unreachable | Unreachable | `start gateway` on same host |
| `api` stopped | Still `200` | Upstream error / `502` | `start api`; check/reload proxy if needed |
| `db` stopped | Still `200` | API usually returns `503` | `start db`, confirm DB/readiness and data |

These simulate **losing one service tier while the host stays alive**. They do not simulate power loss, disk failure, host networking loss, or daemon failure. Never claim these tests "proved multi-host auto-failover."

## 7. Simulate Abnormal Process Crash and Understand Restart Policies

The next experiment targets **only the lab project's API container**, affecting no other hosts. Once API and DB are back to `healthy`, grab the current container ID:

```bash
docker compose -p single-host-spof-lab -f compose.yaml ps -a -q api
```

To simulate an unexpected termination of the primary process, run **inside the API container**:

```bash
docker compose -p single-host-spof-lab -f compose.yaml exec -T api \
  python -c 'import os,signal; os.kill(1,signal.SIGKILL)'
```

This `exec` command itself may error or drop connection because PID 1 inside the container was killed—**that is intentional**. Since `api` sets `restart: unless-stopped` and the Engine remains running, the Engine will normally try restarting the container per policy. Wait a few seconds and inspect:

```bash
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=60 api
```

To check the Engine's restart count, replace `CONTAINER_ID` with the real API container ID:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} restarts={{.RestartCount}} exit={{.State.ExitCode}}'
```

`CONTAINER_ID` is a placeholder—**do not run it literally**. When restarted by the Engine, the ID usually stays the same; when **recreated** via Compose, the ID changes. `healthy` status should return once Python restarts and queries the DB cleanly.

**Distinguish three cases:**

1. **Process exit/crash:** restart policies can be enforced by the Engine on the same container/host.
2. **Process alive yet readiness failing:** healthcheck reports `unhealthy`, though restart policies do not trigger solely from health status by default.
3. **Entire host lost:** Docker Engine cannot run policies and has nowhere to restart containers **without another host and an independent orchestration layer**.

An application can recover its process while still losing in-flight requests, in-memory sessions, or active TCP connections. Therefore, graceful shutdown, retries/backoff, idempotency, and post-recovery data checks remain essential; "container Up" does not mean users saw zero errors.

## 8. Full Host Failure: Limits That Cannot Be Crossed with One Compose File

Imagine Host A loses power while the entire stack runs:

```text
                 BEFORE FAILURE

     ┌────────── Host A ──────────┐
     │ gateway  api  db           │
     │  ↓        ↓   ↓            │
     │ network / Engine / volume  │
     └────────────────────────────┘
                    │
             Host A loses power
                    ▼
                 AFTER FAILURE

     Host A cannot serve:
       gateway: unreachable
       api:     unreachable
       db:      unreachable
       volume:  inaccessible

     Host B? Does not exist in standalone Compose
     Scheduler? No multi-node controller
```

No healthcheck runs when the host is down, and its daemon cannot start containers. An external monitoring service can **detect** the host failure, yet **recovering** requires another host, infrastructure control rights, images, configs, secrets, and usable data on that host.

### Why Should You Not Test This by Shutting Down Your Active Machine?

Never run `shutdown`/`poweroff`, yank real networks, wipe Docker data-root, or fill up disks on your workstation or shared servers just to prove an SPOF. Doing so risks data loss, breaks other projects, and complicates recovery. When an organization needs host-failure drills, run them on **authorized test VMs/clusters** with snapshots/backups, bounded blast radius, a recovery plan, and accountable operators.

### What a Real Host-Failure Drill Looks Like

1. Stand up at least two **independent hosts** in a test environment with approved images/registries.
2. Place services on a cluster scheduler or an operator-run cutover path with health/readiness and proper ingress.
3. Ensure data has a recovery path outside Host A: replicated storage, database replication, or backup/restore.
4. Shut down or disconnect **one test VM** within approved bounds.
5. Measure client downtime, detection time, time until readiness on the surviving host, and any data recovery needed.
6. Post-drill, inspect data, queues/jobs, sessions, and whether the remaining node had sufficient capacity.

Merely provisioning a second Host B without scheduling/recovery automation gives you a **standby machine**, not **multi-host self-healing**.

## 9. Persistent Data Does Not Equal Backed-Up Data

In the lab, `db_data:/var/lib/postgresql/data` keeps data across container restarts/recreations and normal `docker compose down`. It does **not** copy the database onto Host B.

| Measure | What Does It Protect Against? | What Does It Fail to Protect Against? |
| --- | --- | --- |
| Docker named volume | Keeps data out of container writable layers | Host/disk failure or accidental volume deletion |
| `restart: unless-stopped` | Some process crashes while daemon runs | Host death, DB corruption, disk loss |
| `docker compose down` without `--volumes` | Preserves managed named volumes by default | Does not create backups or guarantee app availability |
| `pg_dump` saved on the same disk on the same host | Provides logical dump for some recoveries | Losing that disk/host can wipe the dump too |
| Off-host backup copy | Provides restore source when host/volume dies | Does not give zero downtime or transactions committed after backup |
| Cross-host PostgreSQL replication | Can lower RPO/RTO per sync mode and failover design | Does not replace backups; logical errors/accidental deletes replicate too |

### Logical Backup Example in the Lab

Once DB is healthy, from Bash/Zsh/WSL2 on the **machine running Docker CLI**:

```bash
mkdir -p backups
docker compose -p single-host-spof-lab -f compose.yaml exec -T db \
  pg_dump -U lab_admin -d labdb -Fc > backups/labdb.dump
```

`-T` avoids pseudo-TTY corruption when streaming binary bytes, while `>` is **redirection in the client shell**, creating the destination file on the CLI host. With a remote Docker context, that could be your laptop/CI rather than the daemon host. On older PowerShell versions, native command redirection can alter binary bytes; use a platform-appropriate binary-safe streaming/backup method rather than assuming the exact same command works across every shell.

This command generates **a logical dump of database `labdb`**, omitting server-level roles/globals or full cluster configs. A backup is useful only when paired with a **rehearsed restore procedure** in a separate environment keeping matching credentials, permissions, schemas, extensions, and versions.

### Why Must Backups Leave the Host Failure Domain?

If backups live on Host A's SSD and that SSD dies, **both primary data and backups are lost together**. To survive host loss, store copies independently: versioned/retention-managed object storage, a separate backup server, or an approved solution with encryption/access controls and periodic restore drills. Never treat another directory on the same drive or a second named volume on the same machine as an off-host copy.

### RPO and RTO Must Be Defined Up Front

- **RPO (Recovery Point Objective)**: maximum data loss measured in time acceptable upon recovery. Nightly backups risk losing transactions committed since the last backup; real figures depend on policy, last verified backup timestamp, and log archiving.
- **RTO (Recovery Time Objective)**: target time to restore service functionality after an incident. It encompasses detection, provisioning, fetching images/secrets, restoring the database, starting the app, and verifying business flows.
- **Replication** can reduce data loss and speed up failover, yet carries risks of lag, split-brain, corruption, or replicated accidental deletes; **backups** and **replication** mitigate different failure classes.

For systems tolerating downtime, a single Compose host plus off-host backups and manual recovery runbooks can meet targets. For ultra-low RTO or automatic node-loss survivability, multiple failure domains and more sophisticated orchestration/data layers are required.

## 10. Check for SPOFs Even with Multiple API Replicas

Suppose we scale one API to three replicas on the **same host**:

```bash
# Syntax example; DO NOT run on the current lab unless configured with
# multi-replica upstream discovery/load balancing.
docker compose -p example-app -f compose.yaml up -d --scale api=3
```

Having three `api` containers reduces reliance on **one API process**, and helps only if the proxy distributes traffic across healthy replicas. If Nginx resolves one upstream once or caches an old IP, clients can still see failures even while other replicas run.

Inspect the entire chain:

```text
                      One Host A
           ┌──────────────────────────┐
Client ────┤ gateway (1)              │
           │   ├─ api-1               │
           │   ├─ api-2               │
           │   └─ api-3               │
           │         │                │
           │        db (1)            │
           │         │                │
           │      volume (1 disk)     │
           └──────────────────────────┘
```

Remaining SPOFs: **host**, **gateway**, **database**, **storage**, and **uplink**. Adding API replicas can also **increase** pressure on DB connection pools, host CPU/RAM, and log volume. Adding containers never creates extra physical hardware.

### Pitfalls to Avoid When Scaling Replicas

- Fixed `container_name` prevents standard scaling.
- Publishing the same **fixed host port** on every replica causes port collisions.
- In-memory sessions/caches inside one replica lose state when requests hit another replica.
- Cron/scheduled jobs running inside every replica execute tasks multiple times.
- A stateful DB never becomes a replication cluster via `--scale db=3`; **never let multiple independent PostgreSQL instances share one PGDATA carelessly**.
- Scaling down while handling requests requires draining, graceful shutdown, and idempotency.

**Section takeaway:** Scaling addresses capacity/process resilience, **not the host's shared failure domain**.

## 11. When to Move from a Single Host to Multi-Host Self-Healing?

Three deployment tiers are easily confused:

| Tier | Mechanism | Fault Tolerance |
| --- | --- | --- |
| **Single host + Compose** | `up`/`down`, restart policies, healthchecks, local volumes | Some process/container failures; depends on host staying alive |
| **Multi-host, manual recovery** | Standby hosts, backup/restore, runbooks, manual DNS/ingress shift | Can recover from host loss, limited by manual execution speed |
| **Cluster with scheduler / desired state** | Docker Swarm/Kubernetes or equivalent across multiple nodes | Can detect missing workloads and reschedule when infra capacity permits |

**Docker Swarm:** Services maintain desired replica counts, and managers/schedulers place tasks onto other nodes if the cluster has capacity. Yet **manager/quorum** loss or insufficient nodes still causes failures; Swarm does not autoscale by CPU like Kubernetes HPA by default, and stateful storage needs separate design.

**Kubernetes:** Deployments/ReplicaSets maintain desired pod counts and the scheduler selects available nodes; probes handle workload liveness/readiness; Services/Ingress route traffic to ready endpoints. **HPA** scales replicas by metrics when configured; node autoscaling is a separate layer. Kubernetes does not replicate local PGDATA automatically, cannot add nodes out of thin air without infrastructure autoscalers, and does not guarantee zero-interruption requests by default.

### Multi-Host Architectures Can Still Retain SPOFs

```text
                 Client
                   │
             [lone gateway]      ← still an SPOF
                   │
             Load balancing
                /       \
             Host A     Host B
               api-1     api-2
                \         /
              [lone primary DB]  ← still an SPOF
                      │
                [local disk]     ← still an SPOF
```

True HA requires examining **ingress redundancy, node placement across failure domains, networking, control-plane/quorum, database failover, storage, secrets, registries, observability, and DNS**. Multiple hosts solve only one slice if remaining tiers stay centralized.

### Questions to Decide Whether Multi-Node HA Is Needed

1. **What are target RTO/RPO?** Can manual recovery from backups meet them?
2. **If an entire host disappears, what/who recreates workloads and where?** Manual runbook or automated scheduler?
3. **Where does data live?** Local volume, shared storage, managed database, or multi-node replication?
4. **If gateway/DB fails, do clients have an alternate entry point?** Who shifts traffic and verifies readiness?
5. **If one node dies, do surviving nodes have enough CPU/RAM/disk to absorb the load?**
6. **Have node failures and restores actually been rehearsed?** HA diagrams on paper are not operational proof.

Do not jump to Kubernetes merely for three small services on one host. If downtime tolerance permits and you have monitoring, off-host backups, restore tests, and runbooks, single-host Compose can be entirely reasonable. What matters is **stating limits clearly** rather than claiming multi-host self-healing where none exists.

## 12. Off-Host Monitoring and Spotting "False Green" Signals

A monitoring system **running on Host A itself** goes down alongside Host A. Detecting host failures requires at least one independent check outside that failure domain—such as an external HTTP/TCP probe, uptime monitor, cloud instance health check, or agent monitored from a separate control plane.

### Signals Needed at Each Layer

| Scope | Signal | Purpose |
| --- | --- | --- |
| Host | CPU, RAM, free disk/inodes, network uplink, Docker daemon reachability | Detects host overload, low space, or unresponsiveness |
| Container | `ps -a`, exit codes, `RestartCount`, `OOMKilled` | Separates crashes, restarts, and OOMs |
| Healthcheck | `State.Health.Status` and `.State.Health.Log` | Detects failing probes without confusing them with lifecycle state |
| Gateway | HTTP `/health` and upstream `/ready` | Separates live Nginx from ready API/DB |
| API/DB | SQL errors, latency, connection usage, transactions | Catches dependency bottlenecks |
| External client | Probes from off-host hitting the true entry point | Catches route/DNS/host losses missed by internal probes |
| Backup/restore | Last successful backup, copy age, restore drill outcomes | Proves data recovery readiness when the host dies |

Never log passwords, secret file contents, or full `docker inspect .Config.Env` to public pipelines. Logs need timestamps, service names, request IDs where suitable, error reasons, and proper access/retention controls.

### Commands to Capture Evidence While Host Is Still Up

```bash
docker context show
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker compose -p single-host-spof-lab -f compose.yaml logs --tail=100
docker compose -p single-host-spof-lab -f compose.yaml ps -a -q api
```

Using the real container ID:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

These commands **cannot run once the Docker daemon/host is dead**. At that point, rely on off-host monitoring/logs and dedicated recovery plans—never blame Compose CLI output absence as the root failure.

## 13. Container Lifecycle, Named Volumes, and Safe Recovery Actions

| Action | Typical Effect | Limits/Risks |
| --- | --- | --- |
| `docker compose restart api` | Restarts existing container | Ignores edited YAML/env/mounts; never changes hosts |
| `docker compose up -d api` | Reconciles service and recreates if config changed | Never moves workloads to another daemon |
| `docker compose up -d --force-recreate api` | Creates fresh API container on current daemon | IP may change; proxy upstream may cache stale IP |
| `docker compose stop db` | Intentionally stops DB container | Restart policy does not automatically revive it; app may 503 |
| `docker compose down` | Stops/removes project containers/networks | Keeps named volumes normally, yet takes the whole stack down |
| `docker compose down --volumes` | Also removes project-managed named/anonymous volumes | **Can delete PostgreSQL data** |
| `docker volume prune` | Deletes unused volumes across daemon/version scope | May wipe other projects; never cures SPOFs |
| Restore to new host | Provisions resources then restores data from backup/replica | Needs target, secrets, schema, version, and independent testing |

### Data Persistence Across `down/up` in the Lab

After executing at least one `POST /api/visits` and recording `total`:

```bash
docker compose -p single-host-spof-lab -f compose.yaml down
docker volume inspect single-host-spof-lab_db_data
docker compose -p single-host-spof-lab -f compose.yaml up -d

curl -i http://127.0.0.1:18091/api/visits
```

Once the stack returns ready, the count persists because the named volume stayed intact. This proves **persistence across container lifecycles on the same host**, not host-failure tolerance. Never run `down --volumes` to reset environments holding data you want to keep.

If the database ever seems "lost" after changing project names, Docker contexts, volume sources, or mount targets, halt writes/deletions and check:

```bash
docker context show
docker compose -p single-host-spof-lab -f compose.yaml config --quiet
docker compose -p single-host-spof-lab -f compose.yaml ps -a
docker volume inspect single-host-spof-lab_db_data
```

Compose project names prefix default resource names; `single-host-spof-lab_db_data` is expected only when un-overridden. A Docker context pointing to a different daemon can hold a identically named volume with completely different data.

## 14. Diagnostic Matrix When a Single-Host Stack Stops Serving

| Symptom | Suspected Failure Point | Verification and Next Steps |
| --- | --- | --- |
| Cannot SSH, Docker API unresponsive, external monitor reports down | Host/network/power/kernel | Check infra from off-host per runbook; never prune or reset data blindly |
| Host pings yet Docker daemon unreachable | Docker Engine/socket/daemon or permissions | Check daemon via admin access, logs/service manager; don't assume host dead |
| `gateway` unhealthy while API/DB healthy | Nginx config, host port, health probe | `ps -a`, gateway logs, `nginx -t`, probe `/health` from right source |
| `/health` 200, `/ready` 502 | Gateway up yet API upstream unreachable | API state, networks, stale DNS/upstream after recreate |
| `/health` 200, `/ready` 503 | API reachable yet DB/schema unready | App logs, DB health, secrets, SQL/queries from app |
| API running yet unhealthy | Readiness probe failing, likely DB issue | Inspect `Health.Log`, test SQL/TCP; don't confuse running PID with healthy |
| API crashes and `RestartCount` climbs | Engine restart policy acting | Investigate crash root cause, failed requests, readiness; loop ≠ recovery |
| DB restarts yet data persists | Volume intact, PostgreSQL recovered cleanly | Check tables, transactions, recovery logs, app reconnects |
| DB fails to start due to disk full | Exhausted disk/inodes, WAL/logs, storage issue | Protect data, check usage/alerts, expand/clean safely; never delete PGDATA |
| After `down/up` database appears empty | Wrong project/daemon/volume/mount/PGDATA | Compare Docker context and mounts; locate old volume before writes |
| Three API replicas die together | Shared host/daemon or shared dependency | Evaluate failure domains, capacity, multi-node design |
| New host runs app yet data is empty | Restore skipped, wrong backup/volume, missing secret/DB | Execute controlled restore; verify RPO, schemas, GRANTs, and data |
| Backup file sits on the dead host | Backup shared failure domain | Implement off-host backups, retention, and restore drills |
| CI green while clients fail connecting | Tested only `ps` or gateway `/health` | Add external/synthetic E2E checks asserting DB state |
| Scaled backend yet all traffic hits one IP | Proxy caches upstream without dynamic discovery/LB | Fix DNS/reloads and design dynamic routing |

### Scoping Triage Workflow

```text
External client cannot reach app?
   │
   ├─ Host/daemon both unreachable
   │    └─ Infra, network, backup/failover/runbook
   │
   └─ Host/daemon reachable
        │
        ├─ Gateway broken
        │    └─ ports, Nginx, TLS, routing
        │
        ├─ API broken or unhealthy
        │    └─ PID 1, health logs, DB dependency, code
        │
        └─ API healthy yet business flow fails
             └─ schema, credentials, transactions,
                data, queues/external dependencies
```

Never open with `docker compose down -v` or `docker system prune`. Pinpoint **which host, daemon, project, service, container, volume, and data are actually impacted** before choosing remediation.

## 15. Testing and Operating a Single Host with Documented Limits

A reliable single-host Compose deployment can apply these practical controls even without a cluster:

1. **Clear inventory:** Docker context/daemon, host address, data paths, project name, host-published ports, image versions, and owners.
2. **Access restrictions:** never publish DB to the Internet; expose only gateway as needed behind TLS and appropriate auth; keep secrets/SSH keys out of Git.
3. **Resource limits and disk monitoring:** cap CPU/RAM/PIDs appropriately, enforce log rotation, and alert on low disk/inodes.
4. **Meaningful healthchecks and readiness:** test gateway, app, and DB connectivity without executing mutating writes in healthchecks.
5. **Informed restart policies:** handle process exits appropriately without letting restart loops hide bugs; alert on rising restart counts.
6. **Off-host backups and restore drills:** verify backup frequency, retention, encryption, permissions, checksums, and real restore execution.
7. **Host recovery runbook:** on-call contacts, alert channels, provisioning new VMs, registries, secrets, restore steps, DNS/ingress cutover, and data acceptance checks.
8. **Tier-loss and recovery tests:** stop individual services **in test environments** to verify behavior; never break real hosts without approved drills.
9. **Off-host monitoring:** internal healthchecks cannot detect full host power/network outages.
10. **Published RTO/RPO:** use them to decide when multiple hosts, replication, and orchestrators are needed instead of adding local replicas.

### Separate CI Tests into Distinct Tiers

| Tier | Check | Avoid Overclaiming |
| --- | --- | --- |
| Compose model | `docker compose config --quiet` | Valid YAML does not mean HA infrastructure |
| Runtime/health | `ps -a`, health, exit codes | Healthy containers do not mean business logic is sound |
| E2E | `GET /ready`, `POST`/`GET` counter, DB query | Passing once does not prove host-loss resilience |
| Persistence | `down/up` retains named volume and data | Does not prove disk-loss protection |
| Process recovery | Crash API in disposable project, inspect restart count | Does not prove multi-node failover |
| Restore drill | Restore backup onto a separate test host | Does not guarantee RTO/RPO until durations and backup lag are measured |
| Multi-node HA test | Node failure in cluster test, rescheduling and data check | Cannot be substituted by killing a local container |

Side-effecting tests need **isolated test Docker daemons/projects/volumes**, non-production credentials, and scoped cleanup. When CI runs concurrent jobs on one host, assign unique project names and avoid fixed host-port collisions; never run `down --volumes` on a shared daemon just to leave tests "clean."

## 16. Checklist and Self-Check Questions

- [ ] Understand **SPOFs** can exist at host, power, disk, gateway, DB, network, or external dependencies.
- [ ] Understand multiple containers/replicas on **one host** still share that host's failure domain.
- [ ] Distinguish `restart` policies from healthchecks: `unhealthy` does not trigger Engine restarts by default.
- [ ] Understand `depends_on.service_healthy` helps startup, not full-lifecycle management or cross-host failover.
- [ ] Never confuse `docker compose up --scale api=3` with autoscaling or multi-node self-healing.
- [ ] Identify a lone gateway and lone database as SPOFs along their respective request paths.
- [ ] Know gateway `/health` `200` can still return even when API/DB are dead.
- [ ] Able to stop/start individual services **in the lab** and correlate HTTP responses, container states, and SQL.
- [ ] Able to read `docker inspect` for health, exit code, `RestartCount`, and `OOMKilled`.
- [ ] Distinguish data surviving `down/up` from off-host backups and disk-failure recovery.
- [ ] Understand `down --volumes`/prune can wipe data; never use as casual troubleshooting.
- [ ] Know RTO and RPO must be defined, measured, and validated through restore/failover drills.
- [ ] When host-loss survivability is needed, design standby hosts, ingress routing, schedulers, and suitable storage/DBs.
- [ ] Know Swarm/Kubernetes reschedule workloads yet do not automatically guarantee HA, data replication, or zero downtime.
- [ ] Have independent **off-host** monitoring to detect failures of the host itself.
- [ ] Never cut power, delete data-root, kill Docker hosts, or break production networks to "demonstrate" an SPOF.

**Question 1:** A stack has `gateway`, `api`, and `db` all healthy. When the host loses power, does Compose automatically run those containers on another host? **No.** Standalone Docker Compose controls only the targeted daemon; it has no multi-node scheduler.

**Question 2:** The API has three replicas on Host A. If Host A suffers a kernel panic, do the replicas keep serving? **No.** All three share Host A's failure domain; distribute across independent hosts behind failover-capable ingress.

**Question 3:** Does `restart: unless-stopped` restart a container when its healthcheck marks it `unhealthy` while PID 1 keeps running? **Not by default.** Engine restart policies react to lifecycle/process exits, not unhealthy labels alone.

**Question 4:** Gateway `GET /health` returns `200`, while `GET /api/visits` returns `503`. Is that a contradiction? **No.** The gateway is alive while the API cannot reach the DB; probing one layer does not verify the whole flow.

**Question 5:** The PostgreSQL named volume survived `docker compose down`. Does that prove data survives Host SSD failure? **No.** The volume still resides on that host's storage; tested off-host backups/replication are needed.

**Question 6:** Host B exists, yet lacks a scheduler, restored database, and updated ingress. Is that multi-host self-healing? **No.** A standby host alone is not enough; you need verified automated or manual recovery plus data and traffic cutover paths to Host B.

**Question 7:** When the Docker daemon dies completely, `docker compose ps` cannot run. What do you rely on to detect the outage? **External monitoring, infrastructure alerts, network checks, and off-host logs**, then execute the recovery runbook.

**Question 8:** Why can scaling API from one to five replicas slow the database down? **Each replica opens its own connection pool and concurrent queries**, potentially overloading DB limits; scaling backends never increases DB CPU or connection capacity.

**Question 9:** Should every project adopt Kubernetes just because Compose has a host SPOF? **No.** Choose platforms by RTO/RPO, cost, operational capacity, and risk; where downtime is acceptable, Compose + off-host backups + runbooks + monitoring can fit well.

**Question 10:** What remains unproven when an API crash test shows `RestartCount` incrementing? **Host-loss and disk-loss recovery remain unproven**, as do zero data loss and zero client errors; it only proves restart behavior inside the live daemon.

**Conclusion:** Docker Compose excels at deploying and operating multi-container apps **on a single host**, yet the self-healing of restart policies and healthchecks acts primarily **within a running Docker Engine**. A single gateway, single database, local volume, network uplink, and especially **the entire host** remain single points of failure. Identify failure domains, test failures across layers, protect data with off-host backups and restore drills, and use RTO/RPO to decide when multiple machines, schedulers, and database failover are warranted. **Never treat extra local replicas or healthy containers as proof of multi-host self-healing.**
