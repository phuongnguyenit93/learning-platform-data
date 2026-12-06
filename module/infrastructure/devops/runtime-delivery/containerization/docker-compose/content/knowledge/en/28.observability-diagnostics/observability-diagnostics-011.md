# Designing Rotating Logging to Prevent Filling Up the Host Disk

In the **Observability and Diagnostics** chapter, Docker Compose helps run multiple containers with networks, volumes, environments, secrets, and healthchecks. Even when every service is configured cleanly, a stack can still crash: **unbounded log growth fills up the filesystem of the Docker host or the Linux VM inside Docker Desktop**. A tight retry loop, failing database queries, or verbose HTTP access logs can generate gigabytes of data. Once disk runs out, containers fail to create, databases cannot write WAL, image pulls/builds fail, new logs stop saving, and debugging becomes far harder.

The goal of this lesson is designing **rotating logging (log rotation)** to cap disk consumption, preserve enough diagnostic context, and avoid harming persistent data. We must answer:

1. **Where does the app write logs?** Stdout/stderr, or application files inside the writable layer, bind mounts, or named volumes?
2. **How does Docker collect logs?** `json-file`, `local`, journal, or a remote logging driver?
3. **How is retention bounded?** `max-size`, `max-file`, compression, time-based retention, and log shipping.
4. **Is the config actually enforced?** How does `docker compose config` differ from `docker inspect`, `docker compose logs`, and real disk checks?
5. **What is safe when disk is nearly full?** Curb log storms, capture evidence, clean up the right storage type, and never delete PostgreSQL volumes.

The lesson includes a lab with **Python HTTP API + PostgreSQL + a one-shot log-generating service** sharing a logging policy with a tiny quota to observe rotation directly. The lab publishes only the API port on host loopback, uses Docker DNS `db:5432`, a named volume for DB data, a secret file for the password, and healthchecks to match the **DEVOPS_DOCKER_COMPOSE** module context.

**Guarantee scope:** rotation bounds only **logs managed by the corresponding logging driver**. It does not cap custom files written by the app itself, volume contents, image layers, build cache, or overall Docker host disk usage.

## 1. How Do Logs Flow from Process to Filesystem?

~~~mermaid
flowchart TD
    APP["Container process<br/>API / worker / database"]
    STD["stdout, stderr"]
    DRIVER["Docker logging driver"]
    LOCAL["Driver-managed storage<br/>rotation / retention"]
    CLI["docker compose logs<br/>docker logs"]
    REMOTE["Collector / log backend<br/>if configured"]
    FILE["Application file logging<br/>/var/log/app.log"]
    FS["Writable layer / bind / named volume"]
    HOST["Docker host / Docker Desktop VM disk"]
    APP --> STD --> DRIVER
    DRIVER --> LOCAL --> HOST
    DRIVER --> CLI
    DRIVER -.-> REMOTE
    APP --> FILE --> FS --> HOST
~~~

There are **two independent paths** frequently confused:

- **Stdout/stderr:** the container process prints logs to standard streams; the container's Docker logging driver captures those records. Compose's `logging` config applies to this path.
- **In-app file logging:** the process opens `/var/log/app.log` or `/logs/errors.jsonl` and writes directly. Files may sit in the writable layer, a bind mount, or a named volume. **`logging.options.max-size` never rotates those files.**

| Log Type | Example | Where Retention Must Be Configured |
| --- | --- | --- |
| HTTP/API writing `print(...)` or logger to stdout | Python, Node, Go container logs | Docker logging driver or stdout collector. |
| App writing to stderr | Main process stack traces / ERRORs | Docker logging driver or collector. |
| PostgreSQL writing to stderr | DB server logs per image config | `db` container's logging driver. |
| App writing `/var/log/app.log` | Custom file handler | Application rotation, logrotate/agent, or switch to stdout. |
| Database data/WAL | `/var/lib/postgresql/data` | Database/storage administration; **not the Docker log driver**. |
| Log files inside a named volume | `app_logs:/logs` | Separate file rotation and storage lifecycle. |

### Common False Assumptions

**Wrong:** "I see logs inside the container, so `docker compose logs` will show all of them." If the app logs to a file without forwarding to stdout, the log driver will not see that file.

**Wrong:** "I set `max-size` in Compose, so the whole container cannot exceed 10 MiB." Logging policies do not cap database data, writable layers, or RAM, nor files written directly by the app.

**Wrong:** "I ran `docker compose exec api echo hello`, so `hello` must show up in Docker logs." `exec` uses its own stream/TTY rather than the main process's standard streams. The lab uses a **one-shot container whose main process emits logs** so observations stay clean.

## 2. What Does Log Rotation Keep vs. Discard?

Size-based rotation generally works like this: once an active file reaches a threshold, the driver rotates to a new file, retains only a bounded number of recent files, and drops the oldest file when the limit is exceeded.

~~~text
Log stream → active log file
                 |
         reaches max-size
                 ↓
        rotate → new file
                 |
      exceeds retained max-file
                 ↓
          drop oldest file
~~~

Two common parameters:

- **`max-size`:** nominal capacity cap per driver-managed log file, e.g., `"10m"`.
- **`max-file`:** number of log files retained, e.g., `"5"`.

If a driver keeps 5 files of up to 10 MiB each, the nominal **retained log payload** budget is roughly 50 MiB **per container**, excluding metadata overhead, formatting, or compression. Never treat this multiplication as an exact byte-level filesystem guarantee.

### Size Retention Is Not Time Retention

- A quiet service can retain logs for many days.
- A log storm can rotate and purge records from just minutes earlier.
- `max-file` does not mean "keep 5 days."
- Logs evicted by the local driver cannot be recovered simply via `docker compose logs`.
- If audits or incidents demand 30–90 days of history, design **log shipping with time-based retention** in a central backend.

Additionally, local log files are tied to the container lifecycle; when a container is removed or recreated, older records may vanish from Docker Logs. **Local logs are not a long-term archive.**

## 3. `json-file`: Explicit Rotation Configuration

On many Docker Engines, `json-file` is the historical default logging driver. Without explicit limits, container logs using `json-file` can grow indefinitely.

Service example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
~~~

Here:

1. `driver: json-file` selects Docker's JSON record storage driver.
2. `max-size: "10m"` sets the rotation threshold.
3. `max-file: "5"` caps retained file count.
4. Values in `logging.options` should be written **as strings**. In Docker daemon JSON, log options must also be strings.

### Warning When Specifying Only `max-file`

~~~yaml
logging:
  driver: json-file
  options:
    max-file: "5"
~~~

For `json-file`, **do not assume rotation works without `max-size`**. Under typical mechanics, `max-file` takes effect only once a `max-size` threshold is set. Declare both for an auditable policy and verify with `docker inspect`.

### Why Not Read or Truncate Docker's JSON Log Files Directly?

Docker stores driver files inside its daemon-managed data root. Running `tail`, `truncate`, renaming, or deleting Docker log files directly while the daemon manages them can corrupt rotation state, lose data, or break log reading. **Use `docker logs`/`docker compose logs` to read, configure the driver to rotate, and recreate containers when updating policy.** Never point host logrotate blindly at Docker-managed raw log files.

If an external log agent reads raw Docker logs, that requires specialized integration built for exact formats, permissions, lifecycles, and version compatibility—not an ad-hoc default.

## 4. `local`: A Driver Designed for Bounded Local Logs

Docker Engine provides the `local` logging driver with built-in rotation and compression per defaults/options. Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
        compress: "true"
~~~

- `local` stores logs in **Docker's internal format**, not plain JSON files meant for text editors.
- On supporting Engines, `docker logs` and `docker compose logs` read retained records normally.
- Common `local` defaults in current Docker Engines are roughly **20 MiB per file and 5 files per container** with compression enabled; check your exact Engine version.
- For intentional operational policies, declare quotas explicitly rather than relying solely on defaults that may differ across environments.

| Criterion | `local` | `json-file` |
| --- | --- | --- |
| Primary design | Efficient Docker-managed local logs | Stores Docker logs as JSON records. |
| Common default rotation | Bounded by default | Can grow unbounded unless configured. |
| Common options | `max-size`, `max-file`, `compress` | `max-size`, `max-file`. |
| Readable via Docker CLI | Yes, on supporting Engines | Yes. |
| Raw files | Internal binary/proto format, not plain JSON | Never edit driver files directly. |
| Log collectors | Verify pipeline/driver compatibility | Verify pipeline/driver compatibility. |

This lab selects **`local`** for straightforward bounded local logging. If your organization uses `journald`, `syslog`, Fluentd, cloud logging, or driver plugins, **never copy these exact options across drivers without checking compatibility**.

## 5. Service-Level Policy in Compose vs. Docker Daemon Default

### 5.1. Service-Level Logging

~~~yaml
services:
  worker:
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "4"
~~~

Advantage: policy sits explicitly alongside the service definition, is easy to review in pull requests, and can be tuned per service. With multiple Compose files, inspect the **final merged model**; an override can overwrite or leave behind unwanted options.

### 5.2. Docker Daemon Default

Example daemon configuration when you have admin rights and platform support:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5"
  }
}
~~~

This is an **illustrative Docker daemon JSON snippet**, **not a file to create in the lab** and not part of `compose.yaml`. Config file locations vary across Linux Engine, rootless Docker, and Docker Desktop. Changing daemon logging defaults or restarting the Engine impacts all other workloads; follow change-management processes and never alter shared machines unilaterally.

**Lifecycle key:** changing daemon defaults affects **newly created containers** only, not pre-existing ones. A service declaring `logging` overrides the daemon default. Running:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

reports the **Engine's default logging driver**, not what every live container uses. To verify a service's real policy, inspect **`HostConfig.LogConfig`** on that container.

### 5.3. Comparing Scopes

| Config Location | Best Fit | What to Verify |
| --- | --- | --- |
| `services.api.logging` | Projects needing explicit, CI-testable policies | Rendered config, container inspect post-create/recreate. |
| Docker daemon default | Infra teams enforcing baseline caps across all new containers | Host-wide scope, runtime version, service overrides. |
| App rotating file handler | Apps forced to write files | Path, file descriptors, backup count, permissions. |
| Log agent / backend | Multi-host search, long retention, audit | Network/TLS/auth, buffering, drop/backpressure, access controls. |

## 6. Calculating Log Budgets by Container, Replica, and Stack

With `max-size: "10m"` and `max-file: "5"`, nominal local log payload budget is ~**50 MiB per container**. Scaling `api` to 4 replicas creates 4 containers, each carrying its own quota.

\[
B_{\mathrm{logs}} \approx
\sum_{s \in \mathrm{services}}
\left(\mathrm{replicas}_s \times \mathrm{maxFile}_s \times \mathrm{maxSize}_s\right)
\]

Example:

| Service | Replicas | Max-size | Max-file | Nominal Retention Budget |
| --- | ---: | ---: | ---: | ---: |
| API | 4 | 10 MiB | 5 | 200 MiB |
| Worker | 2 | 20 MiB | 5 | 200 MiB |
| PostgreSQL | 1 | 50 MiB | 3 | 150 MiB |
| **Total** | **7** | — | — | **550 MiB** |

**Never treat 550 MiB as total host disk usage.** You also have old containers, other projects, named volumes, PostgreSQL WAL/data, app file logs, writable layers, image layers, build cache, Engine metadata, and non-Docker host services. Compression, filesystem overhead, and driver mechanics also shift real byte counts from estimates.

### Per-Container Limits Are Not Host Admission Quotas

Local Docker Compose does not sum logging budgets across all projects to block creating containers when disk runs low. Measure **actual free space on the filesystem the Engine writes to**, configure alerts, and leave headroom for app/DB data. A stack with tiny log caps can still fill the host via volumes or images.

### Storage Size and Retention Duration Are Two Separate Axes

Keeping 5 days of logs cannot be deduced directly from 5 files. To preserve a specific time span, measure **log rate**, estimate peaks, and use a backend supporting time-based retention/archiving if strictly required. A single error storm can flush healthy baseline logs out of a size-bounded buffer within minutes even if logs previously lasted weeks.

## 7. Lab: API + PostgreSQL + Bounded Log Burst

We build three services:

- **`db`:** PostgreSQL 16 with named volume `db_data`, secret file for password, and healthcheck. DB logs follow the logging policy.
- **`api`:** Python HTTP API listening on container port 8000, publishing only `127.0.0.1:8080`, dialing DB as `db:5432`, emitting allowlisted JSON logs.
- **`log_burst`:** one-shot Python container under profile `demo` printing a finite number of lines to exceed a small rotation cap. Receives no database secret and needs no DB readiness.

All three share one `logging` mapping via a **YAML anchor** solely to avoid repeating configuration in the lab.

### 7.1. Directory Structure

~~~text
compose-log-rotation-lab/
├── compose.yaml
├── .env
├── api/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Requires Docker Engine/Docker Desktop running Linux containers, Docker Compose CLI v2, Engine support for the `local` logging driver, and pullable/cached `python:3.12-alpine` and `postgres:16-alpine`. Remote Engines and Docker Desktop differ in bind-mount paths and disk storage; check Docker context first on errors.

Create `secrets/db_password.txt` with a **lab-only, single-line, non-empty password**; never reuse production credentials or commit it to Git. Add `secrets/` to `.gitignore` per repo policy. Never print secret contents during diagnostics.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

This variable is for **Compose host port interpolation**, and is not automatically passed into containers' environments.

### 7.2. Python API Emitting Structured Logs to stdout/stderr

`api/server.py`:

~~~python
import json
import os
import socket
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def emit(level, event, **fields):
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "service": "api",
        "event": event,
        **fields,
    }
    target = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload, ensure_ascii=False),
          file=target, flush=True)


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Do not log raw default request lines, queries, or headers.
        pass

    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = db_tcp_reachable()
            self.respond(200 if ready else 503, {
                "status": "ok" if ready else "db_unreachable",
            })
            return

        if route == "/info":
            emit("INFO", "info_requested", path=route)
            self.respond(200, {
                "service": "api",
                "logging": "stdout-stderr",
                "db_tcp_reachable": db_tcp_reachable(),
            })
            return

        if route == "/demo-error":
            emit("ERROR", "synthetic_failure",
                 path=route, error_code="DEMO_UNAVAILABLE")
            self.respond(503, {"error": "demo_unavailable"})
            return

        emit("WARN", "unknown_route", path=route)
        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    emit("INFO", "api_starting", port=8000)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Intentional design:

- `python -u` runs unbuffered; every record flushes immediately.
- JSON carries clear keys `timestamp`, `level`, `service`, and `event`, easier to filter than unstructured text.
- `/health` omits logging on routine probes to avoid generating noise every 5 seconds.
- `/info` logs INFO; `/demo-error` logs a simulated ERROR, **not a real Docker fault**.
- API never logs request queries, bodies, headers, passwords, tokens, or full `os.environ`.
- API tests only **TCP** to DB, not SQL login; `db_tcp_reachable=true` does not prove password/schema correctness.
- Demo endpoints are for learning only and **must not be deployed publicly**.

### 7.3. Compose YAML with a YAML Anchor Reusing the Policy

`compose.yaml`:

~~~yaml
name: log-rotation-lab

x-log-policy: &bounded-logs
  driver: local
  options:
    max-size: "256k"
    max-file: "3"
    compress: "true"

services:
  db:
    image: postgres:16-alpine
    logging: *bounded-logs
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    logging: *bounded-logs
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/server.py:/app/server.py:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

  log_burst:
    image: python:3.12-alpine
    logging: *bounded-logs
    profiles:
      - demo
    command:
      - python
      - -u
      - -c
      - |
        import sys
        for i in range(2500):
            print(f"rotation-demo seq={i:05d} payload=" + ("x" * 500))
        print("LOG_BURST_COMPLETE", flush=True)
        sys.stdout.flush()
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**`x-log-policy`** is an extension field holding an anchor `&bounded-logs`, while `logging: *bounded-logs` reuses the mapping. This is a YAML feature, not a container environment variable. With multiple Compose files/overrides, **always inspect the merged model** to ensure the policy remains intact; never treat anchors as a security mechanism.

**Why `256k × 3`?** A tiny ~768 KiB nominal log payload quota per container makes rotation easy to observe. `log_burst` prints over 1 MiB of output, enough to exceed the cap under normal lab conditions. Production usually needs much larger caps depending on log rates and retention needs.

### 7.4. Service Roles and Data Lifecycle

| Service | Logging Driver | Log Source | Host Port | Other Data |
| --- | --- | --- | --- | --- |
| `api` | `local`, 256k/3 | Python stdout/stderr | `127.0.0.1:8080` → 8000 | Read-only source bind. |
| `db` | `local`, 256k/3 | PostgreSQL stderr/stdout | Unpublished | Secret and named volume `db_data`. |
| `log_burst` | `local`, 256k/3 | Finite script stdout | Unpublished | No secrets; belongs to `demo` profile. |

`log_burst` has no `depends_on` because testing the log driver needs no DB; running it should not depend on database initialization. PostgreSQL's named volume **is unaffected by logging policies**. At lab cleanup, `docker compose down` keeps DB volumes by default, whereas `down --volumes` can delete them.

## 8. Preflight: Verify Policy Before Creating Containers

From the lab directory:

~~~bash
test -f ./compose.yaml
test -f ./api/server.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile demo config -q
docker compose --profile demo config
~~~

In an interactive shell, each `test` sets an exit code without halting subsequent commands. In scripts/CI, fail fast or check exit codes explicitly; never start containers with missing sources or secrets.

In `docker compose config` output, look for:

- `logging.driver: local` on `db`, `api`, and `log_burst`.
- `options.max-size: "256k"`, `max-file: "3"`, and `compress: "true"`, or equivalent normalized representation.
- API host binding **`127.0.0.1`** with port from `WEB_PORT`; DB has no `ports`.
- `db` has secret, named volume, and healthcheck; API has `DB_HOST=db`, `DB_PORT=5432`.
- `log_burst` has profile `demo` and a finite one-shot command with no infinite loop.

`docker compose config -q` proves only CLI model validity; it **does not confirm the Engine actually attached those logging options to containers**. If your Docker Engine lacks `local` or specific option support, errors may only surface at container creation.

**Sharing safety:** `config` in real projects can include resolved environment variables or secret paths. Never post raw `config` into public CI logs or tickets; extract only reviewed non-sensitive logging blocks.

## 9. Start Up and Read Application Logs

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`--wait` waits for running/healthy state where supported; otherwise run `up -d db api` and inspect `ps`/`logs`. On first run, PostgreSQL initializes `PGDATA` and images may need pulling.

From host (with `WEB_PORT=8080`):

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/info
curl -i http://127.0.0.1:8080/demo-error
~~~

Expected:

- `/health` returns 200 when DB TCP is ready, or 503 if unreachable.
- `/info` returns JSON and logs an INFO `info_requested` event.
- `/demo-error` returns intentional HTTP 503 and logs an ERROR `synthetic_failure` event to stderr.
- Despite returning 503 on `/demo-error`, the API container **does not necessarily turn unhealthy** because its healthcheck probes `/health`.

Read the records:

~~~bash
docker compose logs --tail=30 api
docker compose logs --timestamps --tail=30 api
docker compose logs --since=10m --tail=100 api
docker compose logs -f --tail=20 api
~~~

Depending on CLI version, filter by time, tail, timestamps, and follow. Press **Ctrl+C** to stop following logs without stopping containers. Never assume app JSON timestamps match Docker logging driver timestamps down to the millisecond; verify clock sources and sync.

### Why Separate INFO and ERROR?

Structured logs let you filter by `level`, `event`, and `service`. Still, **severity is only as reliable as what the app assigns**: writing to stderr does not automatically mean a critical outage, and HTTP 200 does not prove every dependency is safe. In the lab, `/demo-error` is merely a simulated event carrying no sensitive data.

## 10. Inspecting the Logging Policy of an Existing Container

`docker compose config` shows the **intended configuration** for a deployment. To confirm Docker Engine actually applied the driver and options to a container, inspect runtime state.

### 10.1. Grab the Real Container ID

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Substitute the returned real ID for `<API_CONTAINER_ID>` below:

~~~bash
docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  <API_CONTAINER_ID>
~~~

In the lab, expect a JSON structure semantically matching:

~~~json
{
  "Type": "local",
  "Config": {
    "max-size": "256k",
    "max-file": "3",
    "compress": "true"
  }
}
~~~

Key order and formatting may vary by Engine; **read field meanings**, not exact string matching. Check just the driver name when options aren't needed:

~~~bash
docker container inspect --format \
  '{{.HostConfig.LogConfig.Type}}' \
  <API_CONTAINER_ID>
~~~

`--format` extracts a specific metadata slice; printing full `docker inspect` can inadvertently leak environments, secret names, mount sources, or internal infra details. `HostConfig.LogConfig` itself rarely carries passwords, yet should still be reviewed before sharing.

### 10.2. Three Evidence Types That Do Not Substitute for Each Other

| Tool | What It Tells You | What It **Does Not** Prove |
| --- | --- | --- |
| `docker compose config` | Which driver/options Compose computed after merge and interpolation | Whether existing containers were recreated with the new policy. |
| `inspect HostConfig.LogConfig` | Which logging config Engine attached to a specific container | Whether retained records suffice for long-term investigations. |
| `docker compose logs` | Records still accessible through the logging driver | Whether rotated/evicted records can be recovered locally. |
| `docker stats` | CPU/RAM/I/O/PID samples | Log rotation policy or full host disk usage. |
| Host/VM disk metrics | How much free space remains on the filesystem | Which service is filling it before categorizing storage. |

Never conclude rotation is active just because `config -q` exited 0. Conversely, never conclude rotation broke just because `logs --tail=20` omits older lines: **your query filtered the display**, not retention deleting them.

### 10.3. Why Editing `logging` and Running `restart` Is Not Enough

Suppose you change `api`'s `max-size` from `256k` to `1m` in `compose.yaml` and run:

~~~bash
docker compose restart api
~~~

`restart` restarts the **already created container**, whereas driver and options are locked in at **container creation time**. `LogConfig` can stay `256k`. To apply the new model:

~~~bash
docker compose config -q
docker compose up -d api
docker compose ps -q api
~~~

Once Compose detects a config diff, it recreates API with the new `LogConfig`. Compare IDs before/after and re-inspect. If behavior looks puzzling in the **lab**, you can run:

~~~bash
docker compose up -d --force-recreate api
~~~

**Warning:** recreating interrupts live requests and deletes the old container along with any unshipped local logs. Never run `--force-recreate` in production without draining, log preservation, rollout, and rollback plans.

### 10.4. Changing Daemon Defaults Does Not Alter Existing Containers

Similarly, an admin changing Docker Engine's default logging driver affects **new containers** only. A stack without explicit `logging` can end up with old containers on `json-file` and new containers on `local` on the exact same host. Always inspect **individual containers**, never rely solely on `docker info --format '{{.LoggingDriver}}'`.

## 11. Observing Live Rotation via One-Shot `log_burst`

Service `log_burst` emits exactly **2,500 lines** with ~500-character payloads each, prints a closing marker, and exits. Total output exceeds the lab's tiny log retention cap while remaining strictly finite in time and volume, avoiding dangerous unbounded log storms.

### 11.1. Start and Keep the Container After It Exits

~~~bash
docker compose --profile demo up -d --no-deps log_burst
docker compose --profile demo ps -a log_burst
docker compose --profile demo logs --tail=30 log_burst
~~~

`--no-deps` avoids touching dependencies when testing logging alone (`log_burst` has none anyway). `up -d` creates and starts the one-shot container; once the script ends, expect `Exited (0)`. Use `ps -a` because exited containers are hidden from running-only views.

Trailing logs should show:

~~~text
rotation-demo seq=02498 payload=xxxxxxxx...
rotation-demo seq=02499 payload=xxxxxxxx...
LOG_BURST_COMPLETE
~~~

The `LOG_BURST_COMPLETE` marker confirms the script reached the end. Actual output may include service prefixes and different timestamps depending on flags.

### 11.2. Separating Rotated Logs from Filtered Logs

Earlier you passed `--tail=30`, so omitting `seq=00000` was expected. To inspect retention:

~~~bash
docker compose --profile demo logs log_burst
~~~

This drops the small tail cap. If Docker `local` rotated and evicted older chunks, early sequences will be absent. Check:

- Did `log_burst` exit with code 0?
- Does the final marker appear?
- Does the active driver policy show `256k`/`3`?
- Are early records genuinely unavailable via the driver, or merely hidden by `--tail`/`--since`?
- Do compression, record format, and chunk boundaries on your Engine affect exact retained lines?

**Never count remaining lines to assert an absolute retained line number.** Drivers differ in framing overhead, compression ratios, and file-cut boundaries. The meaningful proof is that **the policy is enforced, log output is bounded, and retained records stay within the retention window**.

### 11.3. Inspect `LogConfig` of the Exited Container

Grab its ID:

~~~bash
docker compose --profile demo ps -a -q log_burst
~~~

Then:

~~~bash
docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  <LOG_BURST_CONTAINER_ID>
~~~

`<LOG_BURST_CONTAINER_ID>` is a placeholder; insert the real ID. Once a container is deleted, `inspect` has nothing left to query. For one-shot services, this shows why **`docker compose run --rm log_burst` is inconvenient for testing log drivers post-exit**: `--rm` deletes the one-off container and its local logs immediately.

### 11.4. Re-Running Intentionally

To test again with an updated policy:

~~~bash
docker compose --profile demo up -d --no-deps --force-recreate log_burst
docker compose --profile demo ps -a log_burst
docker compose --profile demo logs --tail=30 log_burst
~~~

Recreating discards the old container and its local logs. In real incidents, **collect evidence before recreating**. Never bump the script to millions of lines or infinite loops just to test rotation.

## 12. When `logging` Does Not Cap What Fills the Disk: App Files

Consider a configuration **different** from the main lab:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
    volumes:
      - app_logs:/var/log/app

volumes:
  app_logs: {}
~~~

If the app writes `/var/log/app/worker.log` into named volume `app_logs`, that file can still grow without limit even with Docker driver quotas set. At least three storage layers exist:

1. **Stdout/stderr logs:** managed by Docker's driver; `max-size`/`max-file` apply here.
2. **`/var/log/app/worker.log` files:** managed by the app or an agent; volumes have their own lifecycle, untouched by Docker log driver limits.
3. **Database data/logs:** PostgreSQL data directory, WAL, and any configured logging collector; requires database/storage administration.

### Right Options for File Logging

| Approach | When to Use | Risks to Control |
| --- | --- | --- |
| Redirect app logs to stdout/stderr | Containerized apps needing no dedicated log files | Retention depends on Docker driver/collector. |
| In-app rotating file handler | Frameworks forced to write files | Size/count/time limits and paths/permissions. |
| Logrotate or file-managing agent | Shared log files / legacy apps | File descriptor reopen, copy/truncate races, permissions. |
| Ship file logs to a backend | Multi-host search needed | Offsets, buffering, retries, backend & local disk caps. |
| Platform storage/volume quotas | File logging cannot be altered | Platform support varies; alerts and full-disk impact. |

### Why File Descriptors Matter

A process holding an open file descriptor to `app.log` keeps writing to **that old inode** even after an external tool renames the file to `app.log.1`. Without signaling the app to reopen descriptors, new logs never land in a fresh `app.log`, while the unlinked/renamed file keeps growing. `copytruncate` works around some legacy apps yet introduces a race window that can drop or duplicate lines. Never apply a truncate script across apps without understanding their logger mechanics.

Log files written into the **container's writable layer** also threaten to fill Docker's data root; they are not magically governed by the logging driver. When images write to `/tmp`, `/var/log`, or custom paths, inspect image/runtime mounts and logger settings—not just Compose's `logging` stanza.

## 13. Diagnosing Low Disk Without Destroying Data

A classic incident: API/DB stutter, Docker Engine reports `no space left on device`, and an operator wants to run `docker system prune -a --volumes`. That knee-jerk reaction can **wipe critical data** before identifying what actually filled the disk.

### Step 1 — Identify the Real Docker Engine and Filesystem

~~~bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker system df
docker compose ps -a
~~~

`docker info --format '{{.DockerRootDir}}'` prints the selected Engine's data root. On **Docker Desktop**, that path lives inside the Linux VM/disk image; on a **remote Engine**, it lives on the remote host. Running `df -h` on your laptop does not necessarily reflect free space on the filesystem where the daemon writes logs.

`docker system df` summarizes Engine-tracked images, containers, volumes, and build cache, yet **should not be treated as a full audit of every raw log file, bind mount, and host file**. Combine host/VM disk metrics, alerts, and authorized filesystem tools to locate the exact partition, source, and growth driver.

### Step 2 — Compare Logging Config Against Emission Sources

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
~~~

Next inspect `HostConfig.LogConfig` on suspect containers, check runtime mounts, and determine whether apps write custom files. If a log storm is underway, fix the retry loop, connection failure, log level, or request flood before merely bumping log quotas.

### Step 3 — Capture Evidence Then Clean Up Within Scope

- Save useful logs in a secure channel after **redacting** credentials and PII.
- Identify stopped containers eligible for removal and verify which projects you own.
- Run `docker compose down` to remove **containers and networks of a retired project**, never as a substitute for fixing a noisy logger.
- PostgreSQL named volumes **normally survive `down`**. Never add `--volumes` if data must be preserved.
- Before removing images or build cache, confirm unused status, impact on sibling projects/CI jobs, and operational policy.
- After updating driver/options, recreate containers cleanly and watch disk metrics/alerts for recurrence.

### Reflexive Actions to Avoid

| Action | Why It Is Risky | Do Instead |
| --- | --- | --- |
| `docker compose down --volumes` | Can delete named volumes holding PostgreSQL data. | Plain `down` and separate volume management. |
| `docker system prune -a --volumes` | Can wipe unintended resources on shared hosts. | List/inspect specific objects and prune per policy. |
| Deleting/truncating raw Docker log files | Corrupts active daemon-managed driver state/rotation. | Configure driver options and recreate cleanly. |
| `logging.driver: none` to silence logs | Eliminates diagnostic visibility without another pipeline. | Cap retention, reduce noise, use an appropriate collector. |
| Raising `max-file` hugely | Only postpones disk exhaustion and raises costs. | Measure log rates, budget disk, curb storms, ship logs. |
| Disabling healthchecks | Hides symptoms without fixing log volume. | Suppress healthcheck access-log noise or sample. |

**Disk exhaustion directly impacts databases**, so treat PostgreSQL logs, WAL, and active transactions carefully. Named volumes survive recreates yet never replace backups, transaction recovery, or disk headroom.

## 14. High-Quality Logging Is About More Than Retention

A system retaining millions of lines remains painful to debug without structure, timestamps, correlation IDs, or clean error signals.

### 14.1. Pick Log Levels by Context

| Level | Use For | Avoid |
| --- | --- | --- |
| DEBUG | Short-term, targeted technical investigation | Leaving enabled long-term for all requests/queries in production. |
| INFO | Startup, state transitions, essential request summaries | Logging every health probe or dumping giant payloads. |
| WARN | Retries, recoverable anomalies | Repeating thousands of times per second without backoff/sampling. |
| ERROR | Actionable failures with controlled context | Passwords, tokens, session cookies, raw DSNs, PII. |

An API call can fail due to a dependency, yet not every retry warrants a massive stack trace. Use **exponential backoff with jitter**, rate-limit/sample repetitive logs, and emit a summary on prolonged outages or recovery.

### 14.2. Structured Logs and Request Correlation

JSON example:

~~~json
{
  "timestamp": "2026-11-30T12:00:00Z",
  "level": "ERROR",
  "service": "api",
  "event": "database_timeout",
  "request_id": "req-demo-42",
  "duration_ms": 2000,
  "retryable": true
}
~~~

This is an **illustrative record**, not a real incident. In multi-service stacks, include `trace_id`, `span_id`, `instance_id`, service version, or release label to stitch events across API, worker, and database. Never stuff access tokens or personal data into request IDs.

### 14.3. Never Log Every Healthcheck Unconditionally

Suppose a healthcheck runs every 5 seconds, emitting a 2 KiB record each time. One container generates ~12 records/minute (~24 KiB/minute) purely for "healthy" ticks. Over a day, that noise reaches megabytes per container—multiplying dramatically across dozens of replicas with minimal diagnostic value.

Instead, **suppress INFO logs on healthy checks**, logging only on state transitions, failures, or sampled intervals. Never drop healthchecks just because logs grew noisy; fix the **health route's logging policy**.

### 14.4. Logging Secrets and Sensitive Data

Never log:

- Passwords, tokens, API keys, session cookies, authorization headers.
- Full `process.env`/`os.environ` or `docker inspect Config.Env`.
- Raw request/response bodies containing PII, payment cards, or customer records.
- Unredacted connection URIs containing credentials.
- Secret sources/targets or internal infra paths outside authorized sharing boundaries.

**Rotation does not securely erase copies elsewhere.** Once logs have shipped to collectors, CI artifacts, backups, or teammates, old copies persist even after the local driver rotates/deletes them. On credential leaks, trigger incident response and credential rotation/revocation rather than waiting for logs to roll over.

## 15. Remote Drivers, Log Collectors, and Trade-offs

Production stacks often need log search across **multiple hosts**, trace correlation, and retention beyond local quotas. Options include drivers for `journald`, `syslog`, Fluentd, GELF, cloud logging services, or stdout/file agents.

Whenever switching drivers or shipping logs, verify separately:

| Question | Consequence If Overlooked |
| --- | --- |
| Does `docker compose logs` still read logs with this driver? | Loses familiar host-level troubleshooting. |
| If the collector disconnects, does the app block/backpressure? | Spikes latency, stalls processes, or degrades throughput. |
| Is a non-blocking buffer set? Does overflow drop records? | Missing logs at the exact moment of an incident. |
| Are local retry/buffers bounded? | Buffered logs can still fill the host disk. |
| Does the backend enforce time-based retention and ACLs? | Fails audit/investigation needs or retains sensitive logs too long. |
| Are logs shipped over TLS with auth? | Exposes internal metadata in transit. |
| Are there metrics for dropped logs and collector health? | Blind to silent pipeline data loss. |

### Blocking vs. Non-Blocking

Some Docker logging configurations support `mode: "non-blocking"` and buffer sizing options. Non-blocking prevents slow drivers from stalling the application, yet **can drop logs when the buffer fills**. Never claim non-blocking guarantees both zero log loss and low latency.

This lab **leaves non-blocking unset** to focus on local rotation. When production needs non-blocking, test with a disconnected collector, measuring dropped logs, app latency, and recovery.

### Audit Logs Need Dedicated Policies

If compliance requires 90-day audit retention or tamper resistance, size-rotated local drivers **are insufficient**. You need a storage backend with time-based retention, immutability/integrity controls where required, access controls, audit access logs, and backup/archiving. Local rotation is strictly a short-term buffer.

## 16. CI, Integration Tests, and Log Lifecycles

On CI runners, short-lived jobs spin up hundreds of containers; logs, images, caches, and volumes contend for disk. Every job should use a **unique project name**, bounded log budgets, and intentional cleanup.

### Pattern Sequence

~~~text
Preflight config → Up dependencies → Run tests
→ Capture exit status → Collect/redact logs
→ Down project resources → Report original test result
~~~

Illustrative POSIX shell example:

~~~sh
#!/bin/sh
set -u

PROJECT="ci_log_demo_123"

if ! docker compose -p "$PROJECT" config -q; then
  echo "Compose configuration invalid" >&2
  exit 2
fi

if docker compose -p "$PROJECT" up -d --wait db api; then
  setup_status=0
else
  setup_status=$?
fi

if [ "$setup_status" -eq 0 ]; then
  if docker compose -p "$PROJECT" exec -T api \
     python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/info', timeout=5)"
  then
    test_status=0
  else
    test_status=$?
  fi
else
  test_status="$setup_status"
fi

# Collect and redact logs per runner policy before cleanup.
docker compose -p "$PROJECT" logs --tail=100 api
docker compose -p "$PROJECT" logs --tail=100 db

docker compose -p "$PROJECT" down
cleanup_status=$?

if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi
exit "$cleanup_status"
~~~

This is a **learning skeleton**, not a production pipeline: real setups require unique per-job project names, secure secret provisioning, retries/timeouts, cleanup in `finally`/traps (noting limits if the runner is killed), artifact retention, and redaction. On test failures, **preserve the test exit code before running `down`** so cleanup exit status never masks a test failure.

`docker compose run --rm tests` removes the one-off container on exit; capture logs via CI console, collector, or artifacts **before removal**. Under the `local` logging driver, removing old containers wipes local logs; never rely on it as long-term test artifact storage.

### Concurrent CI Jobs

Suppose 5 CI jobs share an Engine, each launching 3 containers configured at 10 MiB × 5 files. Nominal log budget reaches **5 × 3 × 50 MiB = 750 MiB**, before counting images, cache, and DB volumes. A pipeline checking only per-container quotas without summing across concurrent jobs can still fill the runner.

## 17. Budgeting Across Scaled Replicas and Multi-File Deploys

### 17.1. One Service, Many Containers

Service-level `logging` applies **per container created from that service**. Scaling API to multiple replicas does not create one shared log pool under a single quota; each replica has its own driver instance, ID, file retention, and lifecycle. Total budget scales linearly with replica count.

When multiple replicas emit logs, use `service`, `instance`, `request_id`, and timestamps to stitch events together. Docker Compose `logs` adds service/container prefixes, yet distributed request tracing works far better with structured logs and a central collector/tracing system.

### 17.2. When Compose Files Are Merged

Suppose the base file sets:

~~~yaml
services:
  api:
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
~~~

And a debug file sets:

~~~yaml
services:
  api:
    logging:
      driver: json-file
~~~

Never guess the final policy from the debug file alone; mappings can merge and retain older options, or produce an invalid combination for the new driver depending on Compose version/normalization. **Inspect the final config:**

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config -q
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

Post-deploy, also inspect `LogConfig` on the live container. When swapping drivers in an override, specify **the complete compatible `logging.options`** for the new driver or keep the base minimal; never assume omitting a key in an override deletes the old option.

Deploy, inspect, and cleanup commands must pass the **same `-f`, `-p`, profiles, env sources, and Docker context**. If `config` and `up` target different files or projects, concluding "Compose applied the wrong logging driver" may simply mean you inspected the wrong container.

## 18. Troubleshooting by Symptom

| Symptom | Common Cause | Check Step |
| --- | --- | --- |
| Docker log files grow continuously | `json-file` lacks `max-size`, or quota not applied | `config`, inspect `LogConfig`, Engine support. |
| `max-file` set yet no rotation happens | `json-file` missing `max-size` | Set both; recreate and re-check. |
| `config` updated yet `inspect` keeps old policy | Container only restarted, not recreated | Check ID, run `up -d` with right project/files. |
| `docker compose logs` empty | App writes to custom file or driver lacks local readback | Check app logger, `LogConfig`, mounts. |
| Earliest logs missing with `--tail=20` | You filtered the last 20 lines yourself | Read without `--tail` before blaming retention. |
| `log_burst` vanished from `ps` | One-shot exited; default `ps` hides exited containers | Run `ps -a` and inspect container. |
| Cannot inspect logs after `run --rm` | Container was removed | Capture logs before cleanup or use `up -d` in labs. |
| `local` returns logs yet raw data-root files aren't JSON | `local` uses an internal format | Read via Docker CLI, not raw file editors. |
| Host still fills despite log driver limits | DB volumes, app file logs, images, cache, other projects | Measure filesystems, categorize storage. |
| `docker system df` low yet disk almost full | Tool misses external logs, bind mounts, and host storage | Inspect host/VM disk metrics and non-Engine files. |
| API log storm when DB disconnects | Unthrottled retries logging every failure | Cut noise, bound retries, fix DB/network. |
| PostgreSQL logs huge | Repeating query/connection errors or file collector | Read logs safely, check DB logging config and volume. |
| Exit 137 under load | Likely OOM or `SIGKILL`, not automatically disk | Inspect `OOMKilled`, kernel/events, logs, disk metrics. |
| `docker compose logs` drops records under non-blocking | Buffer filled and dropped messages | Monitor drop metrics, collector health, throughput. |
| Old logs vanish after recreate | Local container logs removed with old container | Ship or collect logs prior to recreate. |
| `docker info` shows different driver than service | Service override, stale container, or wrong Engine | `docker context show`, inspect `LogConfig` per container. |
| Docker Desktop disk image bloated | Docker VM holds old images, volumes, logs, metadata | Use Desktop/Engine storage diagnostics, scoped cleanup. |
| Logs contain tokens/passwords | App/collector accidentally logged secrets | Stop logging it, revoke/rotate creds, audit copies. |
| New containers fail with `no space left on device` | Engine filesystem out of space | Identify source, clean up cleanly, expand if needed. |

### A Simple Decision Tree

~~~mermaid
flowchart TD
    A["Disk nearly full or logs missing?"]
    B["docker compose config<br/>logging policy"]
    C{"Is the model right?"}
    D["Fix driver / max-size / max-file<br/>and file merging"]
    E["Inspect HostConfig.LogConfig<br/>on live container ID"]
    F{"Is runtime right?"}
    G["Planned up -d/recreate<br/>collect old logs first"]
    H["Check log source:<br/>stdout/stderr vs. file/volume?"]
    I{"Managed by driver?"}
    J["Monitor rotation, log rate,<br/>and disk metrics"]
    K["Design app file rotation<br/>or switch to stdout/collector"]
    L["Alerts, retention, headroom,<br/>and re-verification"]
    A --> B --> C
    C -->|"No"| D --> B
    C -->|"Yes"| E --> F
    F -->|"No"| G --> E
    F -->|"Yes"| H --> I
    I -->|"Yes"| J --> L
    I -->|"No"| K --> L
~~~

**Never apply one blanket conclusion to every incident.** If the log driver is already capped yet a database volume grows via WAL, tweaking logging policy solves nothing. If old logs rolled off due to rotation, raising disk quotas cannot bring evicted records back; set up log shipping and proper retention going forward.

## 19. Pre-Deployment and CI Review Checklist

~~~text
[ ] Identified all stdout/stderr logs and any custom file logging inside images.
[ ] Required services declare supported logging drivers and clear policies.
[ ] json-file sets both max-size and max-file whenever rotation is expected.
[ ] local uses explicit quotas, accounting for Engine defaults/versions.
[ ] Logging options are formatted as strings where required.
[ ] Total disk budget accounts for replica counts and concurrent CI jobs.
[ ] Headroom reserved for volumes, DB WAL, images/cache, and OS/VM.
[ ] Size-based rotation is never assumed to guarantee day-based retention.
[ ] Log shipping configured when multi-day retention, multi-host search, or audits are needed.
[ ] Disk alerts enabled on host/VM plus collector/drop metrics where applicable.
[ ] Request bodies, headers, secrets, and full environments are excluded from logs.
[ ] Noisy healthcheck, retry loop, and excessive debug logs trimmed.
[ ] Ran docker compose config with exact -f, -p, profiles, and env sources.
[ ] Verified HostConfig.LogConfig on live containers.
[ ] Tested finite log_burst and confirmed log reading and retention behavior.
[ ] Understood restart does not update logging policy and recreate drops old local logs.
[ ] Cleanup captures needed evidence before removing containers.
[ ] Never delete DB named volumes or manually edit Docker Engine log files to free disk.
[ ] Runbook covers disk-full response, daemon ownership, and rollback.
~~~

A CI policy can parse JSON from `docker compose config --format json` on supporting CLIs to enforce allowlisted `logging.driver` and `logging.options`. Still, **config validation is only one layer**; the target Engine and live containers confirm drivers/options actually take effect. On shared hosts, never modify daemon defaults without authorization.

## 20. Practice Exercises

**Exercise 1 — Trace the paths.** Diagram two log paths: stdout/stderr through the Docker logging driver, and `/var/log/app.log` inside a named volume. Which path does service-level `max-size` directly govern?

**Exercise 2 — Compare drivers.** Contrast `json-file` and `local` in format, default rotation, and readability via `docker compose logs`. Why must you never edit raw Docker log files?

**Exercise 3 — Write a policy.** Declare `logging.driver: local`, `max-size: "10m"`, `max-file: "5"`. Why should option values be strings?

**Exercise 4 — Daemon vs. service.** Daemon default is `json-file`, while a new API service declares `local`. Which driver do you expect? Which command verifies runtime reality?

**Exercise 5 — Build the lab.** Create `compose.yaml`, `api/server.py`, `.env`, and the secret; run `config -q`, `up -d --wait db api`. Call `/info` and `/demo-error`, comparing INFO and ERROR logs.

**Exercise 6 — Inspect policy.** Grab the API container ID and inspect `HostConfig.LogConfig`. Cross-check `max-size`/`max-file` with `docker compose config`.

**Exercise 7 — Bounded rotation.** Run `log_burst` under profile `demo` via `up -d --no-deps`. Read logs with and without `--tail`. Demonstrate the difference between display-filtered lines and records evicted by rotation.

**Exercise 8 — One-shot lifecycle.** Why can `run --rm` leave no container or logs to inspect post-test? How should real CI pipelines capture logs and artifacts?

**Exercise 9 — Restart vs. recreate.** Change API `max-size` from `256k` to `1m`, run `restart`, and inspect. Then run `up -d api` and inspect again. Explain the difference.

**Exercise 10 — Calculate budget.** 4 API replicas at 10 MiB × 5 files, plus 2 worker replicas at 20 MiB × 5 files. Compute the nominal budget and list disk consumers omitted from that sum.

**Exercise 11 — Retain logs by days.** A system requires 90-day retention. Why does `max-file: "90"` not mean 90 days? Propose an appropriate backend/archiving design.

**Exercise 12 — File logs in a volume.** A worker writes custom files into `app_logs` even though driver `local` has quotas. Explain why the host still fills up and propose application-level rotation.

**Exercise 13 — Prevent log storms.** A DB timeout causes API to log thousands of errors per second. Name three ways to curb noise while keeping diagnostic signal.

**Exercise 14 — Healthchecks.** HTTP healthcheck runs every 5 seconds while the server logs a 2 KiB access record per request. Why does disk fill continuously? How do you sample or suppress it?

**Exercise 15 — Leaked secret in logs.** A token appears in API logs. Is local rotation enough to scrub every copy? How must log shipping, CI artifacts, and credential rotation be handled?

**Exercise 16 — Full disk on Desktop.** Why does `df -h` on the host not necessarily reflect the Docker Desktop VM filesystem? Which tools inspect the right disk?

**Exercise 17 — Non-blocking.** Contrast blocking delivery backpressure against dropped records when a non-blocking buffer overflows. Which metrics should be monitored?

**Exercise 18 — Multi-file Compose merge.** Base uses `local`, while debug override switches to `json-file` keeping old options. How do you verify both the merged model and the live container's driver?

**Exercise 19 — CI cleanup.** Write a pipeline preserving test exit codes, collecting scrubbed logs, and running `down`. Why never use `down --volumes` as default cleanup with a PostgreSQL data volume?

**Exercise 20 — Exit 137 container.** During a log storm, a container exits 137. What extra evidence do you need before blaming disk vs. OOM?

**Exercise 21 — Incident runbook.** Host is almost out of space yet `docker system df` looks low. Outline how to separate raw logs, bind-mounted app file logs, DB named volumes, images/cache, and host filesystems.

**Exercise 22 — Production design.** A stack has 8 API replicas, 4 workers, and 1 DB. Propose log quotas, log rates/sampling, shipping, retention, disk alerts, security controls, and a rollout plan that preserves incident evidence.

**Completion criteria:** You understand Docker logging drivers manage stdout/stderr rather than custom app log files; know how to configure `local`/`json-file` with `max-size`/`max-file`, calculate per-replica budgets, distinguish `config` from container `LogConfig`, verify rotation with bounded tests, avoid touching raw driver files or deleting DB volumes to reclaim disk, and design safe retention/log shipping when needed.

## Remember

**Preventing host disk exhaustion from logs in Docker Compose requires controlling log emission, logging drivers, retention, and container lifecycles together.** Prefer stdout/stderr so drivers capture logs; use `local` or `json-file` with explicit rotation (`max-size`/`max-file`) and verify via **`docker compose config` → `docker inspect HostConfig.LogConfig` → `docker compose logs` → disk metrics**. `restart` never updates logging options on old containers; use `up`/recreate after capturing logs. Size-based rotation neither bounds custom app files inside volumes nor guarantees day-based audit retention. Always budget across services, replicas, and CI jobs; curb repetitive logs; protect secrets; alert on disk space; and clean up only verified targets—**never deleting PostgreSQL named volumes or editing Docker Engine-managed log files** just to free disk space.
