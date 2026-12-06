# Tailoring Logs by Service, Time Window, and Line Count

## 1. The Problem: The System Is Failing, but the Log Screen Has Thousands of Lines

A Docker Compose application consisting of an API, worker, PostgreSQL, and Redis suddenly returns HTTP 503. While investigating, an operator runs:

```bash
docker compose logs
```

This command can print logs from multiple containers and services from the moment they started, mixing startup messages, heartbeats, queries, warnings, and stack traces. Only a handful of lines actually relate to the current incident.

A more effective investigation starts by asking **three questions before reading logs**:

1. **Which service?** Did the error appear in the gateway, API, database, or worker? Do two services need to be compared?
2. **Which time window?** Did the failure just happen in the last 5 minutes, or at a specific timestamp from an incident report?
3. **How many lines are needed?** Just the last 20 lines for orientation, 200 lines for an investigation window, or continuous streaming of new lines?

Docker Compose provides `docker compose logs` with `SERVICE...`, `--tail`, `--since`, `--until`, `--follow`, `--timestamps`, and `--index` to answer those questions.

This lesson belongs to the **Observability and Diagnostics** chapter in the **DEVOPS_DOCKER_COMPOSE** module. It focuses on **selecting the right log source, time window, and data volume**, then combining `docker compose ps`, healthchecks, Docker context, log rotation, and request IDs to investigate development or integration-testing stacks reproducibly.

> **Principle:** Start with **a small amount of logs in the right scope**, expanding gradually as evidence shows more is needed. `--tail` and `--since` limit what is displayed; they **do not recover** logs that were deleted or rotated away.

## 2. What Are Logs in Docker Compose?

### 2.1. Path of a Log Line

```mermaid
flowchart LR
    A["Application inside container"]
    STD["stdout / stderr"]
    D["Docker Engine<br/>logging driver"]
    L["docker compose logs<br/>by project/service"]
    O["Investigator / terminal"]
    A -->|"print, logger, console"| STD
    STD --> D
    D --> L
    L --> O
```

Under the standard model:

- The application writes messages to **stdout** (normal info) or **stderr** (warnings/errors); this is the most common way Docker collects logs.
- The **Docker Engine logging driver** receives these streams and manages where they are stored/forwarded and their retention policy.
- `docker compose logs` retrieves logs for **containers belonging to services in the selected Compose project** according to what the logging driver can read back.
- Depending on the driver and retention policy, older logs may have been rotated out or be unavailable to local read commands.

If an application writes only to `/var/log/myapp.log` inside the container **without writing to stdout/stderr**, `docker compose logs` may not see those lines. When designing images, prefer configuring applications to log to stdout/stderr or use an appropriate log collector; do not confuse a log file in a volume with the log stream collected by Docker Engine.

### 2.2. Three Different Sources of Information

| Source | Command / Inspection Point | What Does It Reveal? |
|---|---|---|
| **Application/service logs** | `docker compose logs [SERVICE...]` | Container process stdout/stderr collected by Docker |
| **Lifecycle status** | `docker compose ps -a` | Whether containers are Up, exited, restarting, ports, and health status if any |
| **Healthcheck metadata** | `docker inspect ... --format '{{json .State.Health}}'` | Probe results, recent exit codes/output, timestamps, and healthy/unhealthy state |
| **Actual container config** | `docker inspect` | Image, user, mounts, logging driver, environment metadata |
| **Docker daemon logs** | OS/Engine tools per host setup | Engine, network, container creation, storage, or logging infrastructure errors |

**Important:** Healthchecks executed by Docker Engine do not necessarily appear in application stdout/stderr. A service can be `unhealthy` while `docker compose logs api` shows no probe failure messages. In that case, also inspect `.State.Health.Log`.

### 2.3. Service vs. Container

A service `api` can have one or multiple containers. If scaled:

```bash
docker compose up -d --scale api=3
```

then `docker compose logs api` can read logs from **all three replicas**. In this case, do not equate "20 lines for the service" with "20 lines total," because `--tail` applies **per container**.

## 3. Basic Syntax: Read Only the Services You Need

### 3.1. Confirm the Right Project and Docker Engine First

From the directory containing `compose.yaml`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

- `docker context show` tells you which Engine the Docker CLI is connected to. Logs on a remote Docker Engine **are not the same** as logs on a local Engine even when the project name matches.
- `docker compose config --quiet` checks that the YAML model is valid; it does not confirm the app is running properly.
- `docker compose ps -a` shows stopped containers too; using default `ps` alone may hide an exited job from view.
- The project name can be determined by `-p`, `COMPOSE_PROJECT_NAME`, top-level `name`, or directory name according to Compose precedence rules.

If a project runs under another name, specify that exact name immediately when reading logs:

```bash
docker compose -p my-test-stack ps -a
docker compose -p my-test-stack logs --tail=30 api
```

`my-test-stack` is an illustrative name; replace it with your real project. Never guess by hostname or image name.

### 3.2. Filtering by Service

```bash
# All services with logs in the project:
docker compose logs

# Only API:
docker compose logs api

# Only Redis/cache:
docker compose logs cache

# Two related services together:
docker compose logs api cache
```

Main syntax:

```text
docker compose logs [OPTIONS] [SERVICE...]
```

If `SERVICE` is omitted, Compose pulls logs from all services/containers within the selected project scope that the CLI can retrieve. If one or more services are specified, logs are restricted to those service names.

**Do not use the image name instead of the service name.** If YAML declares:

```yaml
services:
  db:
    image: postgres:17-alpine
```

the right command is `docker compose logs db`, not `docker compose logs postgres`, unless there is genuinely a service named `postgres`.

To verify declared services:

```bash
docker compose config --services
```

Note: `profiles` and the `COMPOSE_PROFILES` environment variable can affect which services are selected; when in doubt, check `docker compose ps -a` and verify the active model/project.

### 3.3. When Should You Read Multiple Services?

| Symptom | Start With | Expand If Needed |
|---|---|---|
| HTTP 502 at the gateway | `edge`/`gateway` | `api`, network/upstream |
| API returns HTTP 503 | `api` | `db`, `cache` if API reports dependency errors |
| Job queue stalled | `worker` | `queue`/`cache`, DB |
| PostgreSQL refuses connections | `db` | `api` to see SQLSTATE/timeouts |
| Service restarts continuously | That service and `ps -a` | Healthcheck/Engine if app logs are empty |
| Migration failed | `migrate` | `db`, schema/version ledger |
| Only one replica fails | That service + `--index` | Compare with a healthy replica |

Reading multiple services helps correlate sequences of events, but **lines from different containers can interleave**. To infer causality, rely on timestamps and request/correlation IDs rather than screen line order alone.

## 4. Limiting Line Count with `--tail`

### 4.1. Viewing the Last 20 Lines Instead of Full History

```bash
docker compose logs --tail=20 api
```

Or the short form:

```bash
docker compose logs -n 20 api
```

Docker Compose provides `-n, --tail`. The default is `all`: without a limit, logs can be huge.

Common options:

| Command | Purpose |
|---|---|
| `docker compose logs --tail=10 api` | Read the last 10 lines of each API container |
| `docker compose logs --tail=50 api cache` | Read up to 50 lines of **each container** belonging to the two services |
| `docker compose logs --tail=200 db` | See more startup/error context for the database |
| `docker compose logs --tail=0 -f api` | Watch **new lines** from attach time without printing old backlog |
| `docker compose logs --tail=all api` | Request all currently available logs; can be large |

If a project has 3 `api` replicas and `--tail=20`, up to **60 lines** from the three replicas can be returned, plus formatting prefixes. With other selected services, total lines grow further.

**`--tail` is not sampling.** It selects the end of stored logs, so it can omit an earlier root cause. When needed info is missing, widen `--since` or intentionally increase line count.

### 4.2. Start with a Small Tail, Then Expand

A practical workflow:

```bash
docker compose logs --tail=20 api
docker compose logs --tail=100 api
docker compose logs --tail=100 api cache
```

You do not necessarily run all three commands; only expand when the previous output is insufficient. For example, if API logs show `cache_unavailable`, switch to `cache`; if API logs report SQL authentication failures, inspect DB and credential configuration instead of reading every service.

### 4.3. Tail Does Not Mean Longer Log Retention

`--tail=5000` will not make Docker Engine retain 5000 lines if the logging driver has already rotated them or the old container was removed. Likewise, `--tail=all` cannot restore lost history.

When investigating incidents from days earlier, you must know the retention policy of the logging driver or centralized logging system configured by your organization. `docker compose logs` is a tool to **view currently accessible logs**, not an archive system.

## 5. Streaming New Logs with `--follow` (`-f`)

### 5.1. Watching New Lines While Reproducing a Bug

```bash
docker compose logs --follow api
```

Or:

```bash
docker compose logs -f --tail=20 api cache
```

`-f, --follow` waits and prints new logs from watched containers. Combining with `--tail=20` displays **a bit of recent context** and then streams incoming events.

**To exit:** press `Ctrl+C` in the log viewer terminal. This stops **the log-viewing command**, and does not mean stopping the containers. Do not confuse this with pressing Ctrl+C while running `docker compose up` in attached mode, since `up` has its own lifecycle semantics.

### 5.2. Following Only New Lines

```bash
docker compose logs --follow --tail=0 api
```

This pattern works well when you are about to send a failing request and **do not want to scroll past hundreds of earlier lines**.

Sequence:

1. Open Terminal A with `logs -f --tail=0 api`.
2. Open Terminal B and send a failing HTTP request with a `request_id`.
3. Observe the new event appearing in Terminal A.
4. Stop the viewer with `Ctrl+C`; keep the stack running for further investigation.

If the app has not logged anything new, the terminal may sit **silent**. Silence alone does not prove the service is dead. Check `ps`, health, actual endpoints, and whether the app writes to stdout/stderr.

### 5.3. Follow Does Not Replace Long-Term Log Collection

A terminal running `logs -f` can lose SSH connectivity, be closed, or suffer network drops. It is not durable log storage. Production environments should have centralized log collection/retention, correlation IDs, and proper monitoring.

If a container is recreated while watching, whether the running command attaches to the new container can vary by CLI version and runtime state; after significant deployments, **re-check `ps -a` and re-run the logs command** for the new container set rather than assuming a watcher always follows every generation.

## 6. Choosing the Right Time Window with `--since` and `--until`

### 6.1. Relative Windows: 5 Minutes, 30 Minutes, 2 Hours

```bash
# Logs from the last 5 minutes:
docker compose logs --since=5m api

# Logs from the last 30 minutes:
docker compose logs --since=30m api cache

# Logs from the last 2 hours:
docker compose logs --since=2h db
```

`--since` accepts a timestamp or relative duration such as `5m`, `30m`, `2h`. This is convenient when an error **just happened** and the operator is investigating in real time.

For example, to view **the window from 30 minutes ago to 10 minutes ago**:

```bash
docker compose logs --since=30m --until=10m api
```

`--until` sets the end bound. In this command, both bounds are interpreted **relative to execution time**, so re-running 15 minutes later queries a different window.

**Do not confuse** `--since=10m` with "show 10 lines"; one filters **time**, the other limits **line count**.

### 6.2. Absolute Windows: Use RFC3339 with Timezone

To reproduce an incident report, record **absolute** start and end timestamps.

Illustrative example for a window from 02:00 to 02:15 **UTC** on November 30, 2026:

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:15:00Z" \
  --timestamps \
  api cache
```

The `Z` denotes UTC. These are **illustrative timestamps**; in practice, substitute the actual times present in your logs, otherwise the output may be empty.

Equivalent in UTC+07:00:

```bash
docker compose logs \
  --since="2026-11-30T09:00:00+07:00" \
  --until="2026-11-30T09:15:00+07:00" \
  --timestamps \
  api cache
```

Both commands target the same time interval. Writing explicit timezone offsets prevents operators on machines with different local timezones from writing "09:00" while referring to different moments.

**Cross-platform note:** the `\` line continuations in the code blocks above are for Bash/Zsh. In PowerShell, write the command on **a single line** to avoid line-continuation syntax differences:

```powershell
docker compose logs --since="2026-11-30T02:00:00Z" --until="2026-11-30T02:15:00Z" --timestamps api cache
```

### 6.3. Combining Time Bounds and Tail Sensibly

```bash
docker compose logs --since=15m --tail=100 --timestamps api
```

Use this pattern when you want **recent logs with bounded output**. However, if your investigation needs **all** events within a defined window, omit `--tail` or set a large enough limit, because tail can truncate events inside that window.

A solid workflow:

1. Find the **time of the first error** from a request, alert, or ticket.
2. Set `--since` a few minutes before the error to see causes.
3. Set `--until` a reasonable interval after the error to see effects and recovery.
4. Add `--tail` only if the window still returns too many lines.
5. When reproducibility is needed, record **absolute** bounds instead of "10 minutes ago."

### 6.4. Timestamps on a Log Line Have Two Sources

When running:

```bash
docker compose logs --timestamps api
```

Docker prepends a timestamp tied to the **log record** stored by the Engine. The application may also print its own `ts` field inside JSON.

Illustrative example:

```text
api-1  | 2026-11-30T02:00:05.123456789Z {"ts":"2026-11-30T02:00:05Z","level":"ERROR","event":"cache_unavailable"}
```

- The timestamp after the `api-1 |` prefix is what Docker displays via `--timestamps`.
- The `ts` field inside JSON is what the application explicitly emitted, possibly with different precision.
- The two time sources can drift slightly due to buffering, scheduling, and system clocks.
- When services span multiple hosts/Engines, clock skew and timezones must be checked.

**Do not treat terminal line order as the sole proof of causality across multiple containers.** Combine timestamps, request IDs, events, and dependency states.

## 7. Selecting the Right Replica with `--index`

### 7.1. A Service with Multiple Containers

Suppose service `worker` is scaled:

```bash
docker compose up -d --scale worker=2
docker compose ps worker
```

Read logs from both:

```bash
docker compose logs --tail=10 worker
```

This can return up to 20 lines if each replica has at least 10 lines.

Read only the **second** replica:

```bash
docker compose logs --index=2 --tail=20 worker
```

`--index` specifies the container index of a multi-replica service where supported by the CLI. It is especially helpful when:

- Only one worker hits a Redis connection error.
- One API replica consistently returns 500 while others return 200.
- You need to compare startup logs of `worker-2` against `worker-1`.

**Do not treat `--index=2` as an immutable identity** across recreates or scale-downs. Container IDs, names, and indices can change over the lifecycle. For accurate evidence, record timestamp, project, container ID, and image version.

### 7.2. Distinguishing `logs --index` from `exec --index`

```bash
docker compose logs --index=2 --tail=20 worker
docker compose exec --index=2 worker sh -c 'id'
```

The first command **reads logs** of the replica. The second **starts an additional process** inside the replica, used only when necessary and when the image includes a suitable shell. You do not need `exec` just to read stdout/stderr already captured by Docker.

For production debugging, restrict broad `exec` privileges; `logs`/`ps` are far less invasive.

## 8. Output Formatting: Prefixes, Color, Timestamps, and Searching

### 8.1. Prefixes Identify Which Service/Container Emitted a Line

When reading multiple services:

```bash
docker compose logs --tail=20 api worker cache
```

Docker Compose typically prepends a container/service prefix before each line, for example:

```text
api-1     | {"level":"INFO","event":"request_completed"}
worker-1  | {"level":"INFO","event":"heartbeat"}
cache-1   | 1:M ... Ready to accept connections
```

Prefixes identify **which container** produced the line; this is especially important with multiple replicas.

### 8.2. When to Use `--no-log-prefix`

```bash
docker compose logs --no-log-prefix --tail=20 api
```

`--no-log-prefix` omits Compose's prefix. Use it only when:

- Reading **a single service/replica**, or when each JSON line already reliably carries `service`/`replica`.
- Piping logs into a **JSON Lines** analyzer where the Compose prefix breaks the parser.
- You do not need to distinguish multiple containers in the same output.

**Do not overuse** `--no-log-prefix` when combining multiple services without a correlation ID. Once prefixes are stripped, you may lose track of whether a line came from DB, API, or worker.

### 8.3. `--no-color` Helps Processing and Saving Results

```bash
docker compose logs --no-color --timestamps --tail=100 api
```

ANSI colors help readability in compatible terminals, but they make saved files or text filters harder to parse. `--no-color` produces plain monochrome output, suited for CI log artifacts and authorized sharing.

A command combining all three filters:

```bash
docker compose logs --no-color --timestamps --since=10m --tail=100 api
```

This is a practical template when you need **the right service, recent timeframe, and bounded line count**.

### 8.4. `grep` or `Select-String` Is Only an Extra Client-Side Filter

Suppose the application logs a `request_id` field on every event:

```bash
docker compose logs --no-color --tail=200 api | grep 'REQ-DEMO-42'
```

Bash/Zsh typically provide `grep`. On PowerShell:

```powershell
docker compose logs --no-color --tail=200 api | Select-String 'REQ-DEMO-42'
```

This is **terminal-side filtering**, not a server-side filter inside Docker Engine. The CLI first fetches the requested logs, then the text tool filters them. When log volume is large, **narrow `--since` and service first**, then grep.

**Do not use** `grep` as a security control: if command stdout has already been captured by CI or a log collector, unmatched lines may still flow through the pipeline or reside elsewhere. Keep secrets out of logs from the start.

### 8.5. One JSON Log per Line and Correlation IDs

A good diagnostic event looks like:

```json
{
  "ts": "2026-11-30T02:00:05Z",
  "level": "ERROR",
  "service": "api",
  "event": "cache_unavailable",
  "request_id": "REQ-DEMO-42",
  "status": 503,
  "error_type": "ConnectionRefusedError"
}
```

In practice, emit **one JSON object per line** so tools can parse each event; the example above is multi-line only for readability.

Useful fields:

| Field | Question Answered |
|---|---|
| `ts` | When did the application record the event? |
| `level` | INFO/WARN/ERROR or another severity? |
| `service` | Which component emitted the log? |
| `event` | What action or error category occurred? |
| `request_id`/`trace_id` | Which events belong to the same request? |
| `replica`/`hostname` | Which container/instance handled it? |
| `duration_ms` | How long did the operation take? |
| `status` | HTTP/exit/result code? |
| `error_type` | Error class, without printing sensitive payloads? |

Never log access tokens, cookies, passwords, private keys, connection URIs with credentials, or sensitive personal data. For client-supplied request IDs, restrict length and character sets to mitigate **log injection**.

## 9. Self-Contained Lab: Scoping Logs Across API, Worker, and Redis

The lab uses three services:

- **api:** Python HTTP server emitting each event as **a single JSON line** to stdout/stderr; exposes `/ok`, `/fail`, and `/ready`.
- **worker:** Python process emitting periodic heartbeats and probing Redis; can be scaled to two replicas to test `--index`.
- **cache:** Redis with a healthcheck and a named volume for persistence; stopping it triggers error logs in API and worker.

The lab needs no `pip install` or Dockerfile; Python uses only the standard library, and Redis uses built-in `redis-cli`. Selected images:

```text
python:3.12-alpine
redis:7.4-alpine
```

**Measurable goals:**

1. See only `api` logs when specifying `docker compose logs api`.
2. Limit output to **20 lines**, **10 minutes**, and follow new logs with `-f`.
3. Find matching `request_id` entries in JSON logs.
4. Scale `worker` to two replicas and read only `worker-2` via `--index=2`.
5. When Redis stops, observe errors in API/worker logs; when restarted, observe recovery logs.
6. Distinguish application logs from healthchecks and observe the effect of log rotation.

### 9.1. Directory Structure

Create an isolated practice workspace:

```text
compose-logs-lab/
├── compose.yaml
└── app/
    ├── api.py
    └── worker.py
```

On Bash/Zsh:

```bash
mkdir -p app
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path app
```

Do not place these lab files inside the lesson Markdown path. The snippets below are for **the learner to create in a separate workspace**.

### 9.2. File `app/api.py`

```python
import json
import os
import re
import socket
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    ).replace("+00:00", "Z")


def emit(level, event, **details):
    payload = {
        "ts": utc_now(),
        "level": level,
        "service": "api",
        "event": event,
        **details,
    }
    output = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload, ensure_ascii=False), file=output, flush=True)


def cache_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("unexpected cache response")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Lab uses JSON events; avoid default HTTP access logs
        # and do not print raw caller query strings.
        pass

    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)
        request_id = parse_qs(parsed.query).get(
            "request_id", ["no-id"]
        )[0]
        # Prevent client-supplied strings from injecting new log lines.
        request_id = re.sub(
            r"[^A-Za-z0-9_.-]", "_", request_id
        )[:48]

        if parsed.path == "/ready":
            try:
                cache_ping()
                self.respond(200, {"ready": True})
            except (OSError, RuntimeError):
                self.respond(503, {"ready": False})
            return

        if parsed.path == "/fail":
            emit(
                "ERROR",
                "synthetic_failure",
                request_id=request_id,
                status=500,
            )
            self.respond(500, {"error": "synthetic_failure"})
            return

        if parsed.path == "/ok":
            try:
                cache_ping()
            except (OSError, RuntimeError) as exc:
                emit(
                    "ERROR",
                    "cache_unavailable",
                    request_id=request_id,
                    status=503,
                    error_type=type(exc).__name__,
                )
                self.respond(503, {"error": "cache_unavailable"})
                return

            emit(
                "INFO",
                "request_completed",
                request_id=request_id,
                status=200,
            )
            self.respond(200, {"status": "ok"})
            return

        emit(
            "WARN",
            "unknown_path",
            request_id=request_id,
            status=404,
        )
        self.respond(404, {"error": "not_found"})


emit("INFO", "server_started", pid=os.getpid(), port=8000)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Key points of the demo API:**

- `emit` creates a JSON record with `ts`, `level`, `service`, and `event`.
- `print(..., flush=True)` together with `python -u` reduces stdout/stderr buffering delay.
- Errors are written to `stderr`, while Docker collects both stdout and stderr for `compose logs`.
- `request_id` allows only a restricted character set and up to 48 characters, preventing raw newlines or arbitrary query data from entering logs.
- `/ready` performs a lightweight Redis check and **does not emit an event every few seconds**, avoiding healthcheck log spam.
- `/fail` intentionally returns HTTP 500 for practice without affecting Redis.
- `/ok` probes Redis PING and logs either completion or `cache_unavailable`.
- Full request bodies/headers and secrets are not logged; stored logs still require appropriate access policies.

This is a demonstrative server and does not replace a production HTTP stack, authentication, rate limiting, or telemetry collector.

### 9.3. File `app/worker.py`

```python
import json
import signal
import socket
import sys
import time
from datetime import datetime, timezone


stopping = False
replica = socket.gethostname()


def emit(level, event, **details):
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ).replace("+00:00", "Z"),
        "level": level,
        "service": "worker",
        "replica": replica,
        "event": event,
        **details,
    }
    output = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload), file=output, flush=True)


def stop(signum, frame):
    global stopping
    stopping = True


def cache_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("unexpected cache response")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

emit("INFO", "worker_started")

while not stopping:
    try:
        cache_ping()
        emit("INFO", "heartbeat", cache="PONG")
    except (OSError, RuntimeError) as exc:
        emit(
            "ERROR",
            "cache_unreachable",
            error_type=type(exc).__name__,
        )

    # Sleep in small steps to react faster to SIGTERM.
    for _ in range(30):
        if stopping:
            break
        time.sleep(0.1)

emit("INFO", "worker_stopped")
```

This worker does not process real messages: it uses Redis PING as a connectivity indicator and logs a heartbeat roughly every three seconds. When scaled to two replicas, the `replica` field distinguishes events by hostname. Once Redis is stopped, the worker logs `cache_unreachable`; once Redis recovers, `PONG` heartbeats resume.

### 9.4. Complete `compose.yaml`

```yaml
name: compose-logs-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/api.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  worker:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

volumes:
  cache_data: {}
```

**Configuration analysis:**

| Service | Primary Logs | Healthcheck | Host Port | Data Persistence |
|---|---|---|---|---|
| `api` | JSON request events by `request_id` | Python GET `/ready` on 8000 | `127.0.0.1:18080` | No persistent data written |
| `worker` | JSON heartbeats and cache errors | None declared | None published | No persistent data written |
| `cache` | Redis server logs | `redis-cli ping` | None published | Named volume `cache_data` |

- `logging.driver: local` tells Docker Engine to use the `local` driver, which includes log rotation. The pair `max-size: "5m"` and `max-file: "3"` bounds **per-container** log storage for the lab; it does not limit Redis data inside the named volume.
- Values under `logging.options` are written **as strings**, as expected by Docker Engine log options.
- `api` publishes its host port on loopback only; `worker` and `cache` communicate by service name on the Docker network.
- `depends_on: service_healthy` makes API/worker wait for Redis readiness **at startup**, without preventing runtime failures if Redis stops later.
- Contains no secrets; in a real stack, never print DB/Redis passwords or tokens into logs for diagnostics.

### 9.5. Start the Stack and Verify

From the `compose-logs-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps -a
```

Wait for Redis and API to become ready. If your Compose version supports `--wait`, you can use:

```bash
docker compose up -d --wait --wait-timeout 90
```

Test the API from the local Docker host:

```bash
curl -i http://127.0.0.1:18080/ready
```

Expect HTTP 200 and `{"ready":true}`. If your Docker context points to a remote Engine, `127.0.0.1:18080` is loopback on the **Docker host**; use an authorized access path or test internally:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).read().decode())"
```

### 9.6. Step 1 — Read Few Lines from the Right Service

```bash
docker compose logs --tail=5 api
docker compose logs --tail=10 worker
docker compose logs --tail=10 cache
```

You should see:

- `api`: the `server_started` event.
- `worker`: `worker_started` and several `heartbeat` events.
- `cache`: Redis startup lines.

To compare **two related services**:

```bash
docker compose logs --tail=10 --timestamps api worker
```

Do not read the full history from the start. The number of lines shown depends on elapsed time since startup and heartbeat count.

### 9.7. Step 2 — Attach a Request ID and Search for Errors

On the local Docker host:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-DEMO-42'
curl -i 'http://127.0.0.1:18080/fail?request_id=REQ-DEMO-42'
```

Expected:

- `/ok` returns HTTP **200** while Redis is running.
- `/fail` returns HTTP **500** by design, even though Redis is healthy.

Find both events sharing the same request ID:

```bash
docker compose logs --no-color --tail=50 api | grep 'REQ-DEMO-42'
```

On PowerShell:

```powershell
docker compose logs --no-color --tail=50 api | Select-String 'REQ-DEMO-42'
```

Illustrative output:

```json
{"ts":"2026-11-30T02:00:05Z","level":"INFO","service":"api","event":"request_completed","request_id":"REQ-DEMO-42","status":200}
{"ts":"2026-11-30T02:00:06Z","level":"ERROR","service":"api","event":"synthetic_failure","request_id":"REQ-DEMO-42","status":500}
```

Timestamps are illustrative; actual runtime uses the current clock. Default `docker compose logs` output also includes the **container prefix**, so displayed lines may not begin directly with `{`.

To get clean JSON lines for a parser, for **only the API service**:

```bash
docker compose logs --no-log-prefix --no-color --tail=50 api
```

Do not add `--timestamps` to this command when the parser requires lines starting with `{`, as Docker's timestamp would also be prepended. The `ts` field inside JSON already provides the application timestamp.

### 9.8. Step 3 — Follow New Lines While Sending Requests

Open **Terminal A**:

```bash
docker compose logs --follow --tail=0 --timestamps api
```

In **Terminal B**:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-FOLLOW-1'
curl -i 'http://127.0.0.1:18080/fail?request_id=REQ-FOLLOW-2'
```

Terminal A should print the corresponding `request_completed` and `synthetic_failure` events. Press `Ctrl+C` in Terminal A to stop watching; the API keeps running.

If no events appear:

1. Check whether the request actually reached the right host/context.
2. Check `docker compose ps api` and initial API logs.
3. Ensure Terminal A is targeting **the same project**.
4. Check whether the app writes to stdout/stderr.
5. Do not increase `--tail` to fix requests never reaching the API.

### 9.9. Step 4 — Filter by Time Window

For example, get API and worker logs from the last 10 minutes:

```bash
docker compose logs --since=10m --timestamps api worker
```

If verbose, limit further:

```bash
docker compose logs --since=10m --tail=30 --timestamps api worker
```

To observe a **window prior to now**, e.g., from 10 minutes ago to 2 minutes ago:

```bash
docker compose logs --since=10m --until=2m --timestamps api
```

For a reproducible incident report, take actual timestamps from `--timestamps` output and convert them to **absolute** `--since`/`--until` pairs. Do not copy the sample dates in Section 6 if they do not match the times present in your logs.

### 9.10. Step 5 — Scale Worker and Select the Second Replica

`worker` does not publish a fixed host port, so it can be scaled:

```bash
docker compose up -d --scale worker=2
docker compose ps worker
```

Wait for each worker to emit a few heartbeats, then run:

```bash
docker compose logs --tail=5 worker
docker compose logs --index=2 --tail=10 worker
```

The first command can display **5 lines per replica**; the second reads logs only from the replica at index 2.

To verify which hostname in logs corresponds to which container:

```bash
docker compose exec --index=2 worker python -c "import socket; print(socket.gethostname())"
```

The `replica` field in worker JSON is the hostname printed at startup. Do not use container hostnames or indices as user identifiers or durable data keys.

### 9.11. Step 6 — Inject a Redis Failure for Cross-Service Logs

Run only in the **lab**, never on production Redis:

```bash
docker compose stop cache
```

Wait for the worker to run a couple of cache check cycles. Send a dependency-failing request:

```bash
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-CACHE-DOWN'
```

Expect HTTP **503** because the API cannot connect to Redis, along with a `cache_unavailable` event.

Read with scope:

```bash
docker compose logs --since=5m --tail=50 --timestamps api worker cache
```

Findings to look for:

- `cache`: server shutdown logs.
- `api`: a `cache_unavailable` event with `REQ-CACHE-DOWN`.
- `worker`: one or more `cache_unreachable` events per `replica`.

Retry the API and observe logs after recovery:

```bash
docker compose start cache
curl -i 'http://127.0.0.1:18080/ok?request_id=REQ-CACHE-UP'
docker compose logs --since=5m --tail=60 --timestamps api worker cache
```

You may need to wait for Redis to finish starting up before `/ok` returns HTTP 200. Once cache recovers, the worker resumes `heartbeat` events with `cache=PONG`. This is an exercise in **correlating timestamps and log sources**, not a promise that a request sent mid-restart will always succeed.

### 9.12. Step 7 — Compare Application Logs and Health Logs

While Redis is stopped or just restarted, inspect:

```bash
docker compose ps -a
docker compose logs --tail=30 api
```

Then inspect health metadata:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

With PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format '{{json .State.Health}}'
```

Health state may become `unhealthy` after repeated probe failures; the API can still be running, and `docker compose logs api` only prints events tied to real requests. Because `/ready` intentionally avoids logging every probe, **seeing no healthcheck error logs in API output is normal behavior**.

If the container was not created or `docker compose ps -q api` is empty, there is no ID to inspect; check `up`/`ps -a` errors first.

### 9.13. Step 8 — Return to One Worker and Clean Up Safely

```bash
docker compose up -d --scale worker=1
docker compose ps -a
docker compose down
```

Normal `down` stops and removes the project's containers and networks while **preserving the `cache_data` named volume**.

**Do not use:**

```bash
docker compose down -v
```

unless you intentionally want to wipe data inside the lab's named volume. Also note: when containers are removed by `down` or scaling down, local logs tied to removed containers may **no longer be retrievable via `docker compose logs`**. When incident evidence is needed, collect it within authorized bounds **before cleaning up containers**, or rely on preconfigured log aggregation/retention.

## 10. Logging Drivers and Retention: `--tail` Does Not Solve Disk Usage

### 10.1. Check Which Driver Is in Use

On Docker Engine:

```bash
docker info --format '{{.LoggingDriver}}'
```

This is the **default logging driver for new containers**; it does not guarantee every existing container uses the same driver.

For an existing API container:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .HostConfig.LogConfig}}'
```

If a Compose service declares `logging:`, that container may use its own driver/options, overriding the Engine default.

### 10.2. Common Drivers

| Driver | Operational Meaning | What to Remember When Reading Compose Logs |
|---|---|---|
| `json-file` | Stores logs as Docker-managed JSON files; longstanding default | Can consume significant disk if rotation is not configured |
| `local` | Stores local logs in an optimized format with default rotation | Fits many Docker Engine environments; keeps bounded history |
| `journald` | Writes to systemd journal on compatible hosts | Retention and read permissions depend on journald |
| `none` | No logs recorded by a driver | `docker compose logs` has no historical stdout/stderr from this driver |
| Remote drivers | Ships logs to a centralized system | Local readability depends on the driver and dual-logging/cache support |

Docker Engine can use **dual logging** to keep a local cache when a remote driver does not support log reads. However, this cache is bounded, can be disabled, and does not guarantee every line is kept. **Do not rely on `docker compose logs` as an immutable evidence store.**

### 10.3. Per-Container Rotation in Compose

Example with `local`:

```yaml
services:
  api:
    image: your-api-image:approved
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

`max-size` is the size of each log file before rotation; `max-file` is the number of retained log files per driver policy. These values apply **per container** and do not limit data stored inside application volumes.

With `json-file`:

```yaml
services:
  api:
    image: your-api-image:approved
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

Most environments should configure a sensible retention policy rather than letting `json-file` grow unbounded. Setting limits too low, however, can discard logs needed for investigation before they are collected.

**Important:** Changing the logging driver or options of a running container usually requires **recreating the container** for the new configuration to take effect. Plain `docker compose restart` does not change attributes recorded by the Engine when the container was created. Recreation can also interrupt active requests, so follow an appropriate rollout process.

### 10.4. Do Not Manually Edit Docker Daemon Log Files

Files managed by `json-file` or `local` on the host are internal Docker Engine data. **Do not use `truncate`, manual deletion, JSON edits, or direct `tail` on internal paths** as a routine rotation mechanism. Doing so can corrupt Docker logging behavior or make it unpredictable.

Configure the driver and retention policy via Docker/Compose, or collect logs through a supported centralized logging system.

## 11. Limits to Understand During Incident Investigation

### 11.1. Do Logs Persist or Disappear After `stop`, `restart`, `recreate`, and `down`?

| Action | Container | Logs from That Container |
|---|---|---|
| `docker compose stop api` | Container is stopped but normally still exists | Logs remain viewable if retained and readable by the driver |
| `docker compose start api` | Starts the existing container again | New logs continue writing under the logging driver |
| `docker compose restart api` | Restarts the existing container | Does not automatically change logging config; old logs remain readable per retention |
| `docker compose up -d` triggering recreate | Old container may be replaced/removed | Local logs of the old container may disappear from `compose logs` scope |
| `docker compose down` | Stops and removes project containers/networks | Do not expect to read logs of removed containers via `compose logs` |
| `docker compose run --rm job` | Removes the one-off container upon exit | One-off logs should be captured while running if retention is needed |
| Driver-based rotation | Container may remain alive | Older logs rotated past retention cannot be recovered locally |

`docker compose logs` is not a time-travel tool. Even while the service name stays in YAML, an old container generation that has been removed is no longer a reliable local log source.

### 11.2. "No Logs" Has Multiple Causes

When:

```bash
docker compose logs --tail=50 api
```

returns no lines, you cannot conclude "the application had no errors." Possibilities include:

- Wrong Docker context, project, or service.
- Container was never created due to YAML, build, image pull, or port conflict errors.
- Container was already removed.
- App does not write to stdout/stderr, or stdout is buffered.
- App writes only to an internal file without forwarding to stdout/stderr.
- Logging driver is `none` or local readback is unavailable.
- `--since`/`--until` selected the wrong time window.
- `--index` selected a different replica.
- Driver rotation evicted old logs.
- The event has not happened yet; `-f` is waiting for new lines.

The first diagnostic sequence should be:

```bash
docker context show
docker compose ps -a
docker compose config --services
docker compose logs --tail=20 api
```

Only then inspect container metadata, application logging configuration, or the logging driver.

### 11.3. Logs Contain stdout/stderr, Not Automatically Health Probes

If a healthcheck fails:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

This helps distinguish:

- App returning 200 on business requests while the healthcheck hits the wrong port.
- Healthcheck calling a missing binary (`curl` absent from the image).
- API returning 503 due to Redis/DB disconnection.
- Container in `starting` state, not yet past the failure threshold to become unhealthy.

Do not alter log formatting when the real issue is a broken healthcheck command; and do not alter the healthcheck when the app genuinely has a DB failure.

### 11.4. An ERROR Log Is Not Always the Root Cause

A Redis connection error in the API can be a **consequence** of Redis having stopped 10 seconds earlier. Reading only API logs shows the API error without the triggering event in `cache`. Open the time window prior to the API failure and compare related services.

Conversely, reading all logs unbounded causes information overload. Expand only along hypotheses supported by evidence.

## 12. Three-Dimensional Diagnostic Workflow: Service, Time, Lines

### 12.1. Starting from a Specific Symptom

Suppose a user reports: "`/ok` returned 503 around 09:02 UTC+07:00, request ID `REQ-731`."

A concise workflow:

```mermaid
flowchart TD
    Inc["Error report: 503, request ID, time"]
    Context["Verify project / Engine<br/>docker compose ps -a"]
    API["API logs: --since, --until<br/>--tail, --timestamps"]
    Related{"Did API report dependency?"}
    Cache["Read cache/DB<br/>same time window"]
    App["If code/request error:<br/>inspect events with same request_id"]
    Health["Cross-check healthcheck<br/>and container state"]
    Act["Conclude + verify fix<br/>do not delete volumes"]
    Inc --> Context --> API --> Related
    Related -->|"Yes"| Cache --> Health
    Related -->|"No"| App --> Health
    Health --> Act
```

In this example, the window around 09:00–09:05 UTC+07:00 corresponds to 02:00–02:05 UTC. The investigator can run (adjusting the date to the actual incident):

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:05:00Z" \
  --timestamps --no-color \
  api
```

If API logged `cache_unavailable`, expand to Redis within **the same window**:

```bash
docker compose logs \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:05:00Z" \
  --timestamps --no-color \
  api cache
```

To grep a request ID:

```bash
docker compose logs --since=30m --tail=500 --no-color api \
  | grep 'REQ-731'
```

**Do not rely on request ID alone as a time filter:** if logs rolled past retention or were truncated by too small a `--tail`, grep finding nothing does not mean the request never occurred.

### 12.2. Incremental Collection Levels

| Investigation Pass | Scope | Purpose |
|---|---|---|
| 1 | `--tail=20 api` | See what the API reported most recently |
| 2 | `--since=10m --tail=100 api` | Narrow down the failure timeframe |
| 3 | `--since=10m --tail=100 api cache` | Compare API with its dependency |
| 4 | `--timestamps --since=... --until=...` | Reconstruct event order using absolute bounds |
| 5 | `--index=2 worker` or specific container ID | Isolate an error affecting only one replica |
| 6 | `docker inspect .State.Health` and live DB/Redis probes | Check health and service readiness outside app logs |
| 7 | Long-retention central log collector | Investigate history beyond current container lifespan |

This is a **guide**, not a requirement to run all seven passes for a minor error. If `up` output already states `port is already allocated`, there is no need to read thousands of DB log lines to explain it.

## 13. Saving and Sharing Logs as Incident Evidence

### 13.1. Capturing a Window as an Artifact

Example on Bash/Zsh:

```bash
docker compose logs --no-color --timestamps \
  --since="2026-11-30T02:00:00Z" \
  --until="2026-11-30T02:10:00Z" \
  api cache > incident-api-cache.log
```

The file `incident-api-cache.log` is created **in the directory where the learner executes the command**. This is only an example; replace timestamps and services for real incidents.

On PowerShell:

```powershell
docker compose logs --no-color --timestamps --since="2026-11-30T02:00:00Z" --until="2026-11-30T02:10:00Z" api cache | Out-File -FilePath incident-api-cache.log -Encoding utf8
```

**Security:** Before saving, sharing, or uploading logs, enforce data protection policies, scan for secrets/PII, and grant read access only to authorized personnel. `--no-color` only strips ANSI color codes; **it does not perform redaction**.

### 13.2. Include Minimal Metadata

A good incident note template:

```text
Project: compose-logs-lab
Docker context / Engine: <verified name>
Services: api, cache
Window: 2026-11-30T02:00:00Z..02:10:00Z
Command: docker compose logs --no-color --timestamps --since=... --until=... api cache
Symptom: HTTP 503 /ok
Request ID: REQ-DEMO-42
Container IDs / image tags: <verified values>
Health status: <read from compose ps and inspect>
Notes: logs subject to rotation; no secrets attached
```

Angle-bracketed `<...>` items are **placeholders to replace**, not literal values to execute. When multiple responders analyze an incident, this metadata prevents confusion over Engine, project, timestamps, and container versions.

### 13.3. Do Not Turn Logs into a Leak Vector

- Never log plaintext passwords, access tokens, session cookies, private keys, or connection strings containing passwords.
- Never log full HTTP headers or bodies by default.
- Log request IDs/trace IDs, error codes, exception classes, and timestamps instead of dumping sensitive payloads.
- Restrict retention duration, access permissions, transfer channels, and sharing scope.
- Do not leave unbounded DEBUG logging enabled on systems with real data without evaluating cost, security, and retention.
- For long-term investigations, use proper centralized log collection/storage with clear audit and rotation policies.

## 14. Common Errors and Troubleshooting

| Symptom | Likely Cause | How to Check |
|---|---|---|
| `docker compose logs api` produces no lines | Wrong project/Engine, app not writing to stdout, container not created | `context show`, `ps -a`, `up` output, logging driver |
| Only Redis shows up, not API | Wrong service selected or API never started | `config --services`, `ps -a`, API logs |
| Too many logs make the terminal unusable | Tail/service/time not restricted | Start with `--tail=20 api`, then `--since=10m` |
| `--tail=10` still prints 30 lines | API has 3 replicas | `--tail` applies **per container** |
| `--since=5m` returns empty | No new logs, timezone/clock mismatch, or container replaced | Check `--timestamps`/`ps -a`/retention; widen bounds deliberately |
| `--until` hides logs that just appeared | End bound precedes current time | Check end bound and UTC offset |
| Filtering by request ID finds nothing | App did not log ID, tail too small, or wrong service | Check raw logs, correlation propagation, time window |
| `logs -f` stays silent | No new events, app buffering, or viewer on wrong project | Send a lab request, check `python -u`/flush, `ps` |
| Only replica 2 fails but logs are mixed | Specific index/container not selected | `logs --index=2 worker`, compare container IDs |
| JSON parser fails | Compose prefix or timestamp prepended before JSON | `--no-log-prefix --no-color` for a single JSON Lines source |
| API unhealthy yet logs are clean | Health probe failures do not automatically go to app stdout | `docker inspect .State.Health` |
| Cannot view old logs after `down` | Containers were removed; local logs are gone | Collector/retention/artifacts saved before cleanup |
| Host log files grow huge | `json-file` lacks rotation configuration | Configure `logging.options`/daemon policy, recreate thoughtfully |
| `docker compose logs` cannot read remote logs | Driver/plugin/cache unsupported or retention expired | Inspect LogConfig; check remote logging backend per policy |
| `port already allocated` yet app logs empty | Container failed to start | Read `up` stderr, `ps -a`, and Engine events |
| Worker fails while API looks normal | Confusing two separate execution flows | Read `worker` by index/time and queue dependencies |
| Sharing logs exposed credentials | App logged raw headers/queries/URIs without redaction | Fix logging code, restrict access, rotate exposed secrets |
| Increasing `--tail` still misses history | Logs rotated out or old container removed | Use retention/collector; tail cannot restore deleted logs |
| New logging config did not take effect | Only restarted container without recreating | Inspect `HostConfig.LogConfig`, deploy/recreate cleanly |
| Redis data lost after cleanup | Mistakenly ran `down -v` | Check backups; never pass `-v` when only removing containers |

### 14.1. Quick, Low-Risk Inspection Commands

```bash
docker context show
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=20 api
docker compose logs --since=10m --tail=100 --timestamps api cache
docker info --format '{{.LoggingDriver}}'
```

Do not run `docker compose down`, `down -v`, `docker system prune`, or delete volumes just to deal with noisy terminal logs. Instead, bound your log queries and configure retention in the right place.

## 15. Log Monitoring Checklist for Docker Compose Stacks

1. **Right Docker Engine?** Check `docker context show` and Engine name.
2. **Right project?** Verify `-p`/`COMPOSE_PROJECT_NAME`/Compose `name`.
3. **Which service is involved?** Start with `api` or the symptomatic service, expanding along dependencies.
4. **Was the container created?** Use `docker compose ps -a`, not default `ps`.
5. **How many lines are needed?** Start with `--tail=20` or `50`, then increase intentionally.
6. **When did the failure happen?** Use `--since`/`--until`, preferring RFC3339 with offsets when sharing investigations.
7. **Need live observation?** Use `--follow --tail=0` when about to reproduce a bug.
8. **Are there multiple replicas?** Remember `--tail` is per container and `--index` selects a specific one.
9. **Need to compare containers?** Keep prefixes and enable `--timestamps`.
10. **Need to parse JSON Lines?** Choose `--no-color --no-log-prefix` when appropriate.
11. **Do you have a request ID/trace ID?** Avoid inferring causality solely from line order.
12. **Does the app really write to stdout/stderr?** Check buffering and internal log files.
13. **Was the healthcheck read separately?** `docker inspect .State.Health` is separate from app logs.
14. **What are the logging driver and retention?** Check the container's live config; never assume logs stay forever.
15. **Do not remove containers before grabbing log evidence**, especially `--rm` one-off jobs.
16. **Protect secrets and personal data** when writing, saving, and sharing logs.
17. **Never edit Docker internal log files by hand**; use supported driver/collector settings.
18. **Conclude using both logs and real probes**, not just an INFO "started" line.
19. **For CI/tests**, save bounded logs, exit codes, and version metadata when tests fail.
20. **Never sacrifice named volumes** just to resolve an observability/diagnostics issue.

## 16. Self-Check Exercises

### Question 1 — Filtering a Single Service

A project has `edge`, `api`, `db`, and `cache`. You want to view only the last 30 lines from API. Which command fits?

**Answer:** `docker compose logs --tail=30 api`. Specify the service first rather than printing logs for the entire stack.

### Question 2 — Tail Across Multiple Replicas

Service `worker` has 4 containers. You run `docker compose logs --tail=10 worker`. Up to how many log lines can be returned?

**Answer:** Up to **40 log lines** if all 4 containers have at least 10 lines, excluding formatting headers. `--tail` applies per container.

### Question 3 — Watching Only New Lines

You are about to reproduce an HTTP bug and want to see only the new events from API. Which command helps?

**Answer:** `docker compose logs -f --tail=0 api`. When done, press `Ctrl+C` to exit the viewer without stopping the container.

### Question 4 — How `--since` Differs from `--tail`

Do `--since=10m` and `--tail=10` mean the same thing?

**Answer:** No. `--since=10m` selects logs from **the last 10 minutes**; `--tail=10` selects **the last 10 lines per container**. They can be combined to bound both time and line count.

### Question 5 — Filtering a Historical Window

An incident occurred between 02:00 and 02:15 UTC. You want a command that stays reproducible a week later. Should you use `--since=15m` or absolute timestamps?

**Answer:** Use `--since="...T02:00:00Z" --until="...T02:15:00Z"` with the specific date. Relative intervals shift whenever the command is re-run.

### Question 6 — UTC and UTC+7

Do `2026-11-30T02:00:00Z` and `2026-11-30T09:00:00+07:00` represent the same moment in time?

**Answer:** Yes. 02:00 UTC equals 09:00 in UTC+07:00; always include offsets to avoid confusion.

### Question 7 — Selecting the Second Replica

`worker` is scaled to three replicas, and only the second replica reports errors. Which command restricts logs to that container?

**Answer:** `docker compose logs --index=2 --tail=100 worker`, after verifying replica count and the right project.

### Question 8 — Why Did the JSON Parser Fail?

The app emits one JSON object per line, yet the parser complains the first character is not `{`. You ran `docker compose logs api`. What is the likely cause?

**Answer:** The container prefix prepended by Compose before each line. Use `docker compose logs --no-log-prefix --no-color api` for a single JSON Lines source, and omit `--timestamps` if the parser requires lines to begin directly with `{`.

### Question 9 — Unhealthy Container with Clean Logs

API has a failing healthcheck, yet `docker compose logs --tail=100 api` shows no probe output. Where should you look?

**Answer:** `docker inspect <container-id> --format '{{json .State.Health}}'`. Healthcheck metadata is not automatically forwarded into application logs.

### Question 10 — Logs Lost After `down`

You ran `docker compose down` and now want to inspect logs from 2 hours ago for the removed containers. Will increasing `--tail=all` help?

**Answer:** Not guaranteed, and usually no. Old container/log history may no longer be readable through Compose. Capture logs before cleanup or use a log aggregation/retention system.

### Question 11 — Logging Driver `none`

A service declares `logging: {driver: none}`. Will `docker compose logs api` retrieve historical stdout/stderr from the Docker logging driver?

**Answer:** No. The `none` driver does not retain stdout/stderr logs for this local Docker log reader. To observe logs, update the logging policy and recreate the container appropriately.

### Question 12 — Rotation and `--tail`

The API logs heavily; the driver retains only a few rotated files. You run `--tail=10000` to find an error from last week. Is that guaranteed to work?

**Answer:** No. `--tail` cannot bypass retention or recover rotated-out logs. Use an existing log collector/backup when long history is required.

### Question 13 — Wrong Docker Context

One developer runs `docker compose logs api` on a laptop and sees no errors; someone else using a remote Engine sees the API returning 503. What could explain this?

**Answer:** They are inspecting **different Docker contexts/Engines**, even with the same project name. Check `docker context show`, Engine name, and project.

### Question 14 — Logs Show Cache Errors; Restart API Immediately?

API logs `cache_unavailable` while Redis is stopped, even though API is still Up. Should you immediately run `docker compose restart api` without checking Redis?

**Answer:** No. First inspect `cache` logs/status and connectivity checks; fix the dependency itself. Restarting the API can cause unnecessary disruption without fixing a stopped Redis instance.

### Question 15 — Are Colorless Logs Safe to Share?

You ran `docker compose logs --no-color api > report.log` and plan to send the file externally. Did `--no-color` automatically strip secrets/PII?

**Answer:** No. It only removes ANSI color codes. Avoid logging sensitive data in the first place, review/redact per policy, and share only with authorized recipients.

---

## References

- [Docker Docs — docker compose logs: service, --follow, --tail, --since, --until, --timestamps, --index](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose ps and --all](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/)
- [Docker Docs — Local logging driver and log rotation](https://docs.docker.com/engine/logging/drivers/local/)
- [Docker Docs — JSON-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/)
- [Docker Docs — Dual logging for remote drivers](https://docs.docker.com/engine/logging/dual-logging/)
- [Docker Docs — Inspect container health state](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Compose services: logging and healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Remember:** To follow logs of a multi-container stack without noise, verify the **right Docker Engine/project**, select the **right service**, bound **line count with `--tail`**, narrow **time with `--since`/`--until`**, and use **`--follow`** when watching new events. With multi-replica services, `--tail` applies **per container** and `--index` targets a specific replica. Keep prefixes and timestamps to compare sources, use request IDs to link events, inspect healthchecks separately, and understand the limits of logging drivers and rotation. Logs are only useful when the application actually writes to stdout/stderr **without leaking sensitive data**, and they are never a reason to stop or wipe a stack's data.
