# Completing In-Flight Transactions or Tasks Within the Allowed Window

In the **Processes and Graceful Shutdown** chapter, a Docker Compose service may be handling an HTTP request, writing to a database, consuming a queue message, or exporting a report right when an operator runs `docker compose stop`, `docker compose down`, or deploys a new version. If the application shuts down the instant a signal arrives, ongoing tasks can be interrupted; if it waits forever, Docker may eventually **forcibly terminate the process** once the stop deadline expires.

The goal of *graceful shutdown* is not "finish every task at all costs," but rather **stop accepting new work, allow a bounded window to complete or roll back active tasks, release resources, and exit on time**. For transactions, you must identify the **commit point**. For queue workers, you must understand when to **ack** a message so you never report success before data is actually persisted.

This lesson uses Docker Compose to control stop signals, `stop_grace_period`, PID 1 processes, and healthchecks. You will build a Python API that runs multi-second tasks, persists results to SQLite on a named volume, and demonstrates both cases: **stopping with enough time to commit** and **stopping too early so the task is not recorded**. This knowledge applies to reproducible development and integration-testing stacks, even when production runs PostgreSQL, Redis, message brokers, or another orchestrator.

## 1. The Problem: Active Work When a Container Must Stop

Consider a `worker` service that pulls an "invoice creation" message and performs three steps:

1. Read data and compute totals.
2. Write results to the database.
3. Acknowledge the message (**ack**).

If the container stops in the middle, different outcomes can occur:

| Moment Stopped | Possible State | Required Safeguard |
| --- | --- | --- |
| Before starting | Message not yet processed | Stop taking new work when shutdown begins. |
| Computing, not committed | Work abandoned mid-way | Allow safe cancellation/retry; avoid partial writes. |
| Inside an uncommitted DB transaction | Database can roll back the uncommitted transaction per DB semantics | Verify atomicity and retry behavior. |
| Committed, before message ack | Message may be redelivered | Use idempotency keys/deduplication; never treat retries as guaranteed new work. |
| Acked before commit, then stopped | Message risks being lost at the business level | Avoid acking before results are durable. |
| Returning HTTP response after commit | Client may be disconnected even though data was saved | Use request IDs and reconciliation/idempotency on client retries. |

**Key point:** graceful shutdown **reduces risk**, rather than guaranteeing *exactly-once* processing. When a process receives `SIGKILL`, loses power, gets OOM-killed by the kernel, or loses network connectivity, the app has no chance to run cleanup. Sound designs still require **transactions, idempotency, retries, and crash recovery**.

## 2. How Docker Stops Containers Using Signals and Deadlines

On standard Linux containers, during a controlled stop, Docker sends a stop signal (usually `SIGTERM` by default) to the container's main process/PID 1. The Engine then waits for a **grace period**. If the process has still not exited when the period expires, the Engine may send `SIGKILL` to force termination.

~~~mermaid
sequenceDiagram
    participant O as Operator / Compose
    participant D as Docker Engine
    participant P as Application Process
    participant W as In-flight Task
    O->>D: docker compose stop api
    D->>P: SIGTERM
    P->>P: Mark draining / stop new intake
    P->>W: Let finish within deadline
    alt Task finishes in time
        W-->>P: Safe commit/ack
        P-->>D: Process exit
        D-->>O: Stop complete
    else Exceeds grace period
        D->>P: SIGKILL
        Note over P,W: Cleanup is not guaranteed
        D-->>O: Container forcibly stopped
    end
~~~

| Concept | Meaning | Common Misconception |
| --- | --- | --- |
| `SIGTERM` | Requests orderly process termination | Does not force the app to drain requests/transactions by itself. |
| `SIGINT` | Interrupt signal, typically associated with Ctrl+C | Not always the signal Docker sends on stop. |
| `SIGKILL` | Forced termination without running signal handlers | Cannot use a handler to commit after being killed. |
| `stop_signal` | Signal Docker/Compose sends to request stop | Changes only the signal, does not implement cleanup. |
| `stop_grace_period` | Time Docker waits before forcing stop | Does not guarantee every task will finish. |
| `docker compose stop -t N` | Sets CLI stop timeout for a specific invocation | Can override configured deadline and cut draining short. |
| `restart` policy | Rules for restarting the container after process exit | Not a business-level retry mechanism or transaction protector. |

In Compose, you can declare:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

This example asks Docker to allow up to about **30 seconds** between the stop signal and forced termination during normal stops. Exact behavior and timing can vary with Compose/Engine versions and CLI timeouts. The app should enforce its **own deadline shorter than the grace period** so time remains to flush logs, close connections, and exit.

### `stop` and `kill` Are Not the Same

~~~bash
docker compose stop api
docker compose down
docker compose kill api
~~~

- `stop api` requests `api` to stop while keeping the stopped container object so it can be `start`ed again.
- `down` stops then removes project containers and networks per command scope; named volumes are usually **preserved** unless `--volumes` is passed.
- `kill api` sends the specified termination signal (usually `SIGKILL` by default) and is **not a way to test graceful shutdown**.

Never use `kill`, `docker kill`, or a "force stop" button to evaluate whether an application handles `SIGTERM` properly. With `SIGKILL`, handlers get zero chance to finish work.

## 3. Draining Flow: Stop Intake, Finish Old Work, Exit on Time

A solid shutdown flow typically has these phases:

~~~mermaid
flowchart TD
    R["App serving requests / consuming messages"]
    T["Receives SIGTERM"]
    G["Marks stopping and blocks new work"]
    A["Waits for in-flight tasks"]
    D{"App deadline expired?"}
    C["Commit / rollback, valid ack, close resources"]
    E["Exit before grace period"]
    F["Controlled exit with unfinished tasks"]
    K["Docker may SIGKILL if process fails to exit"]
    R --> T --> G --> A
    A --> D
    D -->|"Time left, finished"| C --> E
    D -->|"Internal deadline expired"| F --> E
    G -.-> K
~~~

Three core actions:

**One: accept no more work.** HTTP services should stop/reduce accepting new requests and update readiness appropriately; queue workers should stop polling/fetching/claiming new messages. If intake stays open, active tasks may never drop to 0.

**Two: track and handle in-flight work.** Count accepted requests/tasks, let them commit or roll back safely, and apply per-task timeouts plus an overall deadline. Do not simply call `sleep(10)` in a signal handler hoping everything finishes.

**Three: exit within limits.** Once the internal deadline expires, record enough state for safe retries or let the queue system redeliver unacked work; close listeners, connection pools, files, and child processes where possible. After the grace period, Docker may force termination even if the app is still running.

### Processing Time Must Fit the Budget

Suppose:

~~~text
Docker stop_grace_period = 20 s
Application drain deadline = 15 s
Margin for closing resources and exiting ≈ 5 s
Longest lab task = 12 s
~~~

If a task arrives right before the stop signal and takes at most 12 seconds, the app can finish within 15 seconds. In production, however, real latency includes DB I/O, networking, backlogs, log flushing, and transaction commits. Measure p95/p99, set sensible timeouts, and leave safety margin; **do not assume 20 seconds is enough merely because the average task takes 8 seconds**.

## 4. PID 1, `ENTRYPOINT`, and Signal Forwarding

Docker sends signals to the container's main process. If that process is a shell wrapper that fails to forward signals to the application, the app may never receive `SIGTERM` to drain.

Avoid without intentional forwarding:

~~~dockerfile
CMD python app.py
~~~

Shell form may execute via `/bin/sh -c`, making the shell the main process and the app a child. Signals sent to PID 1 may never reach the worker process. Replace with exec form:

~~~dockerfile
CMD ["python", "-u", "app.py"]
~~~

Or inside a shell entrypoint:

~~~sh
#!/bin/sh
set -e
# Minimal preparation if needed.
exec python -u app.py
~~~

`exec` replaces the shell with the application process so it receives signals directly. For images spawning multiple child processes, you must also reap zombies and forward signals to children.

### `init: true` in Compose

~~~yaml
services:
  api:
    image: example/api:1.0
    init: true
~~~

Where supported, Docker injects a small init process as PID 1 to forward signals and reap child processes. This is helpful, but **does not replace the application's signal handler**. Under `init: true`, Python may no longer hold numeric PID 1; stop signals are forwarded by init to the app process. Verify on your actual image and runtime.

### Applications Must Handle Signals Safely

Handlers should be fast—for example, setting an event or flag; draining, closing listeners, and waiting for tasks belong in the main control loop or a safe synchronization path. Particularly in Python, avoid complex I/O, arbitrary locks, or direct database transactions inside a signal handler.

Popular frameworks (Gunicorn/Uvicorn, Spring Boot, Node.js, .NET, Nginx, queue consumers) ship their own shutdown hooks. Use the framework's lifecycle APIs instead of catching signals yourself while bypassing its request/server/worker pools.

## 5. Healthchecks, Readiness, and Dependencies Are Three Separate Concerns

In a multi-service stack:

- **Healthcheck** defines a periodic check Docker runs, such as `/health`. It does not force the container to stop when unhealthy.
- **Readiness** indicates whether the service **should receive new work**. When draining, readiness should flip to "not ready" where load balancers or orchestrators actually respect it.
- **`depends_on`** helps Compose coordinate startup order and partial stop order, especially with `service_healthy`. It **does not make an API finish requests**, drain connection pools, or manage business transactions for the app.

For example:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 30s
~~~

This does not mean the API automatically stops taking requests when the DB reports unhealthy, nor that Compose keeps the DB up indefinitely until the API finishes every task. Multi-service shutdown plans still require clear ordering and timeouts, especially when draining tasks rely on a DB or queue.

**Watch out for HTTP keep-alive and proxies:** closing an API listener does not guarantee every load balancer has stopped sending requests. Production usually coordinates deregistration/draining at the proxy, readiness, and client timeouts. The lab demonstrates a single process without a load balancer.

## 6. Lab: An API Processing Tasks and Committing SQLite Before Stopping

To observe with concrete evidence, we build a Python API exposing these endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Returns 200 when not stopping; used for healthchecks. |
| `GET /state` | Shows active in-flight task count and draining flag while the listener is open. |
| `GET /jobs` | Reads jobs **committed** to SQLite. |
| `POST /task?id=job-001&seconds=8` | Simulates an 8-second task, writes a record to SQLite, and returns an HTTP response. |

In the lab, the `seconds` sleep simulates computation/I/O; **it does not hold a database transaction open for the entire wait**. Afterward the API performs a brief insert/commit. This demonstrates "working" versus the "durability point" without intentionally holding DB locks open.

Structure:

~~~text
compose-graceful-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Compose services:

- `prepare`: one-off task to set ownership permissions on named volume `jobs_data`.
- `api`: runs as UID `10001`, receives `SIGTERM`, drains requests, and writes SQLite records.
- `probe`: optional curl utility on the same network to test the API without publishing ports.

The lab runs on **Linux containers** via Docker Engine/Docker Desktop and Docker Compose CLI v2. Neither PostgreSQL nor external Python packages are needed; `sqlite3` and the HTTP server come from Python's standard library.

### 6.1. Dockerfile

Contents of `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

Exec-form `CMD ["python", "-u", "app.py"]` avoids a shell layer that might drop signals. `-u` flushes Python logs sooner, which helps when observing shutdown.

### 6.2. Python Application with a Drain Deadline

Contents of `api/app.py`:

~~~python
import json
import os
import re
import signal
import socketserver
import sqlite3
import sys
import threading
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


DB_PATH = os.environ.get("DB_PATH", "/data/jobs.sqlite3")
GRACE_SECONDS = float(os.environ.get("GRACE_SECONDS", "15"))

if not 0 < GRACE_SECONDS <= 300:
    raise SystemExit("GRACE_SECONDS must be in (0, 300]")

stopping = threading.Event()
condition = threading.Condition()
active_jobs = 0


def initialize_database():
    with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS finished_jobs ("
                "id TEXT PRIMARY KEY, finished_at TEXT NOT NULL)"
            )


def on_signal(signum, frame):
    # Handler only sets a flag; do not commit DB or hold locks in handler.
    stopping.set()


class TaskServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # Client may have disconnected; DB commit should not be undone.
            pass

    def do_GET(self):
        if self.path == "/health":
            ready = not stopping.is_set()
            self.respond(200 if ready else 503, {"ready": ready})
            return

        if self.path == "/state":
            with condition:
                count = active_jobs
            self.respond(200, {"active_jobs": count,
                               "draining": stopping.is_set()})
            return

        if self.path == "/jobs":
            try:
                with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
                    rows = db.execute(
                        "SELECT id, finished_at FROM finished_jobs "
                        "ORDER BY finished_at, id"
                    ).fetchall()
                self.respond(200, {"finished_jobs": [
                    {"id": job_id, "finished_at": timestamp}
                    for job_id, timestamp in rows
                ]})
            except sqlite3.Error:
                self.respond(500, {"error": "database unavailable"})
            return

        self.respond(404, {"error": "unknown endpoint"})

    def do_POST(self):
        global active_jobs

        path = urlsplit(self.path)
        if path.path != "/task":
            self.respond(404, {"error": "unknown endpoint"})
            return

        query = parse_qs(path.query)
        job_id = query.get("id", [""])[0]

        try:
            seconds = int(query.get("seconds", ["8"])[0])
        except ValueError:
            self.respond(400, {"error": "seconds must be integer"})
            return

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", job_id):
            self.respond(400, {"error": "invalid job id"})
            return

        if not 1 <= seconds <= 12:
            self.respond(400, {"error": "seconds must be 1..12"})
            return

        with condition:
            accepted = not stopping.is_set()
            if accepted:
                active_jobs += 1

        if not accepted:
            self.respond(503, {"error": "service draining"})
            return

        try:
            print(f"job={job_id} accepted seconds={seconds}", flush=True)
            time.sleep(seconds)

            # Open transaction only when ready to write; INSERT OR IGNORE
            # ensures the same job id does not create duplicate records.
            with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
                with db:
                    db.execute(
                        "INSERT OR IGNORE INTO finished_jobs "
                        "(id, finished_at) VALUES "
                        "(?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                        (job_id,),
                    )

            print(f"job={job_id} committed", flush=True)
            self.respond(200, {"id": job_id, "status": "committed"})
        except (sqlite3.Error, OSError) as exc:
            print(f"job={job_id} failed type={type(exc).__name__}",
                  file=sys.stderr, flush=True)
            self.respond(500, {"id": job_id, "status": "failed"})
        finally:
            with condition:
                active_jobs -= 1
                condition.notify_all()


if __name__ == "__main__":
    initialize_database()
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    server = TaskServer(("0.0.0.0", 8000), Handler)
    server.timeout = 0.25

    print("API ready on port 8000", flush=True)
    while not stopping.is_set():
        server.handle_request()

    # Stop accepting new connections while keeping accepted handlers alive.
    server.server_close()
    deadline = time.monotonic() + GRACE_SECONDS
    print("SIGTERM received: draining active jobs", flush=True)

    with condition:
        while active_jobs > 0:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            condition.wait(timeout=remaining)
        unfinished = active_jobs

    if unfinished:
        print(f"drain timed out: unfinished={unfinished}",
              file=sys.stderr, flush=True)
        sys.exit(1)

    print("all active jobs finished: graceful exit", flush=True)
~~~

### 6.3. Analyzing the Code Mechanism

**Signals do not commit data by themselves.** `on_signal` simply calls `stopping.set()`. The main loop sees the flag, stops accepting new connections, closes the listener, and waits for active in-flight tasks to reach 0.

**Accepted tasks are counted.** When `POST /task` is valid and not stopping, `active_jobs` increments; inside `finally`, after DB write/response completes, it decrements and wakes the main thread via `condition.notify_all()`. This prevents main from exiting early while tasks remain active.

**Commits occur at a discrete point.** `time.sleep(seconds)` simulates long processing; SQLite operations begin only afterward. If the process is killed before `INSERT`/commit, the job **does not appear** in `/jobs`. If the commit succeeds yet the HTTP client disconnects, the client may miss the response even though the record exists.

**Lab-level data idempotency.** `id` is the primary key, and `INSERT OR IGNORE` prevents duplicate rows for the same ID. It **does not guarantee all computation runs only once**. Real applications must design idempotency and handle concurrent claims/retries per business semantics.

**Bounded deadline.** The app waits up to `GRACE_SECONDS=15`. Upon expiration, the main process exits non-zero and unfinished daemon handlers terminate as the interpreter shuts down. This illustrates a time limit; real systems need cooperative task cancellation and rollback so background threads do not continue causing side effects after a task has been abandoned.

**Lab limitations:** `ThreadingHTTPServer` and SQLite are used for demonstration; there is no load balancer, queue broker, distributed worker pool, or transactional outbox. HTTP requests run on threads, and `GET /state` is reachable only **while the listener remains open**. Once `SIGTERM` arrives, a new request may see connection refused instead of HTTP 503 depending on timing; **do not treat the post-signal response status as an absolute invariant**.

## 7. Compose YAML: Giving the App Enough Time to Drain

Contents of `.env`:

~~~dotenv
APP_PORT=8080
~~~

Contents of `compose.yaml`:

~~~yaml
name: graceful-lab

services:
  prepare:
    image: alpine:3.20
    user: "0:0"
    command:
      - sh
      - -ec
      - |
        mkdir -p /data
        chown 10001:10001 /data
        chmod 0750 /data
        echo "data directory prepared"
    volumes:
      - jobs_data:/data
    restart: "no"

  api:
    image: graceful-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    init: true
    user: "10001:10001"
    environment:
      DB_PATH: "/data/jobs.sqlite3"
      GRACE_SECONDS: "15"
    depends_on:
      prepare:
        condition: service_completed_successfully
    volumes:
      - jobs_data:/data
    ports:
      - "127.0.0.1:${APP_PORT:-8080}:8000"
    networks:
      - backend
    stop_signal: SIGTERM
    stop_grace_period: 20s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend

networks:
  backend: {}

volumes:
  jobs_data: {}
~~~

Notable fields explained:

| Field | Intent |
| --- | --- |
| `prepare` + `jobs_data` | Permission init step letting UID `10001` write SQLite into the named volume. |
| `depends_on: service_completed_successfully` | Waits for `prepare` to finish cleanly before starting `api`. |
| `api.init: true` | Uses a tiny init to forward signals and reap children where supported. |
| `api.user: "10001:10001"` | Runs API unprivileged without auto-chowning data. |
| `DB_PATH` | SQLite file on the named volume, persisting across container recreations. |
| `GRACE_SECONDS: "15"` | App waits at most ~15 seconds for in-flight work **after receiving the signal**. |
| `stop_grace_period: 20s` | Docker allows ~20 seconds for the app to stop before forced kill. |
| `stop_signal: SIGTERM` | Requests controlled shutdown; does not send `SIGKILL` directly. |
| `ports` | Host loopback `8080` to API port `8000`; does not expose app to host public networks. |
| `probe` + `backend` | Reach `api:8000` by service name from a probe container on the shared network if desired. |
| `healthcheck` | Probes HTTP endpoint while serving; **does not drain for the app**. |

**Volume permissions note:** `prepare` only chowns **the root directory of the volume**. For a fresh lab, the SQLite file created by UID `10001` is owned by that UID. If you change `user` or reuse a volume with files owned by another user, chowning the directory alone does not fix ownership of existing files; inspect `id`, `ls -ln`, and actual permissions before modifying.

## 8. Running the Baseline: Healthy API and Database File

From inside `compose-graceful-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --build --wait api
docker compose ps -a
docker compose logs --tail=50 prepare
docker compose logs --tail=50 api
~~~

`up -d --build --wait api` starts `api` and its required dependencies; Compose waits until it is running/healthy per healthcheck. If your Compose version lacks `--wait`, use `up -d --build api` and check `ps`/`logs`.

Test endpoints from the host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/state
curl http://127.0.0.1:8080/jobs
~~~

With no jobs run yet, responses resemble:

~~~json
{"ready": true}
~~~

~~~json
{"active_jobs": 0, "draining": false}
~~~

~~~json
{"finished_jobs": []}
~~~

If the host port differs from `8080` due to `APP_PORT`, run `docker compose port api 8000` to verify the published port. The `curl` commands use Bash syntax; on PowerShell use `curl.exe` or `Invoke-RestMethod -Uri "http://127.0.0.1:8080/state"`.

### Inspecting Processes and Volume

~~~bash
docker compose exec api sh -c 'id; ps'
docker compose exec api sh -c 'ls -ldn /data; ls -ln /data'
docker compose ps -q api
docker volume ls --filter "label=com.docker.compose.project=graceful-lab"
~~~

You will see the app running under numeric UID/GID `10001`. With `init: true`, the process tree can show the init process as PID 1 and Python as its child. What matters is that the stop signal reaches Python and logs print `SIGTERM received`, **not** that Python always holds PID 1.

Named volume `graceful-lab_jobs_data` stores `jobs.sqlite3`. On Docker Desktop, the volume lives inside the Engine/VM environment; there is no need to access the host path directly to verify transactions.

## 9. Experiment A: Letting a Task Finish Within the 20-Second Grace Period

This is the core experiment. You need **two terminals** inside the same Compose project directory.

**Terminal A — start an 8-second request:**

~~~bash
curl -sS -X POST "http://127.0.0.1:8080/task?id=good-001&seconds=8"
~~~

**Terminal B — confirm the request was accepted:**

~~~bash
curl -sS http://127.0.0.1:8080/state
docker compose logs --tail=30 api
~~~

Stop only after `active_jobs` is `1` or the logs show `job=good-001 accepted`. If the task finished too quickly, retry with a different ID.

**Terminal B — trigger controlled stop before 8 seconds elapse:**

~~~bash
docker compose stop api
~~~

Expected:

1. Engine sends `SIGTERM` (via the init process if enabled).
2. Python stops accepting new tasks.
3. The running request continues through writing to SQLite.
4. Logs show `job=good-001 committed` before the app exits.
5. Once `active_jobs` reaches `0`, the app prints `all active jobs finished: graceful exit` and `docker compose stop` finishes before the deadline.
6. Terminal A typically receives success JSON if the connection remained open until the response:

~~~json
{"id": "good-001", "status": "committed"}
~~~

Check logs after stop:

~~~bash
docker compose ps -a
docker compose logs --tail=80 api
~~~

**Never treat the HTTP response as the sole proof.** If the client disconnected after commit, the data may still reside in the named volume even if Terminal A reported an error. Verify the committed record after restarting.

### Restart and Verify Committed Data

~~~bash
docker compose start api
docker compose ps -a
curl -sS http://127.0.0.1:8080/jobs
~~~

`/jobs` should include `good-001` with a timestamp, for example:

~~~json
{
  "finished_jobs": [
    {
      "id": "good-001",
      "finished_at": "2026-11-30T00:00:00.000Z"
    }
  ]
}
~~~

The timestamp above illustrates only the format, **not an exact time to match**. The record survives `stop`/`start` because SQLite committed to the named volume. In real operations, you still need to evaluate durability settings, filesystems, backups, and host power-loss behavior; this demo does not replace data-safety testing.

**Test from another container on the same network:** if you want to check via `probe`, run:

~~~bash
docker compose run --rm probe -fsS http://api:8000/jobs
~~~

Here `api:8000` is the **internal** service hostname and port on network `backend`; do not use `localhost:8080` inside `probe`.

## 10. Experiment B: Too Short a Timeout Drops Uncommitted Work

Perform this experiment only on lab data, **never as a production practice**. Start a 12-second request while deliberately limiting stop to just 2 seconds.

Ensure the app is running:

~~~bash
docker compose up -d api
~~~

**Terminal A — start a slow task:**

~~~bash
curl -sS -X POST "http://127.0.0.1:8080/task?id=short-timeout-001&seconds=12"
~~~

**Terminal B — confirm the task is genuinely in flight:**

~~~bash
curl -sS http://127.0.0.1:8080/state
docker compose logs --tail=20 api
~~~

Wait for `active_jobs=1` or `job=short-timeout-001 accepted`, then immediately run:

~~~bash
docker compose stop -t 2 api
~~~

`-t 2` is the CLI timeout for this stop operation, used to demonstrate a timeout **shorter than** `stop_grace_period: 20s` and `GRACE_SECONDS=15`. Python receives `SIGTERM`, stops accepting new work, and waits for in-flight tasks, but the Engine allows only ~2 seconds before potentially sending `SIGKILL`. Since the job still has many seconds left before commit, the record is usually **not written**.

Check after starting again:

~~~bash
docker compose start api
curl -sS http://127.0.0.1:8080/jobs
docker compose logs --tail=80 api
~~~

The list should still contain `good-001`, **not** `short-timeout-001`. Terminal A may report `Empty reply from server`, `Connection reset`, or an equivalent error. If `stop` ran **after the job already finished**, results will differ; retry with a new ID and ensure stop runs before the commit step.

**Key lesson:** having a signal handler is necessary but **not sufficient**. The Engine's grace period must align with the application deadline and task duration. And even with a generous grace period, systems still need crash recovery for unexpected kills or timeouts.

### Consequences of Retries

If a task is cut off before commit, the client/queue may resend the same `id` to complete it. If it committed yet the client lost the response, a retry with the same ID can also happen. The lab uses a primary key to avoid creating **two duplicate rows**; production must ensure external side effects (sending emails, transferring funds, calling third-party APIs) are likewise idempotent or coordinated via an outbox/saga pattern.

## 11. Experiment C: Internal Deadline Shorter Than the Task

To distinguish **the app exiting on its own deadline** from **Docker forcibly killing it**, change `GRACE_SECONDS` to `"3"` in `compose.yaml` while keeping `stop_grace_period: 20s`. This is an **optional lab variant** to try if you want further verification.

Apply configuration:

~~~bash
docker compose up -d --force-recreate api
~~~

Start a 10-second request, verify `active_jobs=1`, then:

~~~bash
docker compose stop api
docker compose logs --tail=80 api
~~~

The app is programmed to wait at most 3 seconds, then log `drain timed out: unfinished=1` and exit non-zero **before** Docker's 20 seconds expire. Since the handler never reached commit, the test job's record should be absent. This is a failure **detected and reported by the app**, distinct from Docker sending `SIGKILL` before the process chooses to exit.

**Do not assume a main-process exit code of 1 rolls back the entire world.** If a task already called an external API before stopping, that side effect may have occurred. Real applications need cooperative task cancellation alongside proper checkpoints, transactions, and retries.

Revert after the experiment:

~~~yaml
environment:
  DB_PATH: "/data/jobs.sqlite3"
  GRACE_SECONDS: "15"
~~~

Then run `docker compose up -d api` to reapply. `docker compose restart api` does not apply updated service environment values unless the old container is recreated.

## 12. Strategies for Handling Long-Running Tasks

Not every task should wait to finish inside a single grace period. Choose a strategy matching business semantics and shutdown deadlines.

| Work Type | Sensible Shutdown Approach | Prerequisites for Safety |
| --- | --- | --- |
| Short HTTP request | Stop new requests; let in-flight finish | Deadlines, timeouts, and error/retry support. |
| Short DB write | Let transaction commit or roll back before exit | DB ACID semantics, small transaction scope. |
| Message consumer | Stop fetching/claiming; process and ack in order | Ack only after durable outcome; retry/idempotency. |
| Multi-minute/hour batch | Save checkpoint and yield back to queue/scheduler | Durable checkpoints, resume, duplicate protection. |
| Large upload | Support resume or object storage multipart upload | Upload IDs, offsets/chunks, safe cleanup. |
| Non-critical background timer | Cancel rather than wait | Cancellation leaves no dangerous side effects. |
| Long stream/WebSocket | Proactively close/drain with notice; client reconnects | Protocol-level close, reconnect, state handoff. |
| Distributed transaction | Coordinated protocol / compensation | Never assume one container's signal governs an entire distributed transaction. |

**Avoid holding a database transaction open across slow network waits.** Doing so holds locks, slows rollbacks, and increases deadlock/timeout risk. The lab simulates work first and commits briefly afterward. In real systems, break work into small steps and verify atomicity and consistency per step.

### Queue Workers: Ack After Commit, Never Ack at Start

A broker-backed worker normally follows:

~~~text
receive message → validate → process → DB commit → ack message
~~~

Upon receiving `SIGTERM`, it should stop claiming new messages, wait for claimed messages to reach an ackable point, or let unacked messages be redelivered according to broker mechanics (visibility timeouts, consumer groups, leases, etc.). Know **your broker's exact semantics**: not all brokers redeliver identically. If a crash occurs after commit but before ack, the message may arrive again, so deduplicate using durable IDs.

### HTTP Requests: Committed Yet Client Disconnects

An HTTP request can commit successfully while the client times out before receiving the response. If the client retries with a brand-new ID, business work can happen twice. Use a client-supplied **idempotency key** and store state and response/commit records appropriately. The lab's `job_id` illustrates the concept, not a complete production implementation.

## 13. Stopping the Full Stack and Dependency Order

If an API service is still committing to PostgreSQL, **stopping the database too early** can cause draining to fail. Compose can use `depends_on` to coordinate creation/stop ordering where supported, but it cannot know how long an active transaction needs.

Reference model:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 30s
~~~

This snippet only illustrates dependencies and is **not a runnable production stack** because the DB also needs credentials, volumes, networks, and app settings. In real deployments:

- Identify services with **shutdown dependencies**: APIs/workers need DBs/brokers alive long enough to finish active work.
- Set per-service grace periods and app deadlines.
- Avoid `down -t 2` on the entire stack when tasks need 20 seconds to commit.
- On orchestrators/rolling deploys, **remove from traffic / stop intake before stopping** per platform mechanics.
- Ensure databases/brokers have independent durability and recovery; API exit does not directly guarantee durability in external dependencies.
- Test stopping multiple services simultaneously and individually in staging rather than inferring everything from YAML.

Never treat `depends_on` as a substitute for **application readiness, retries, migrations, and distributed transaction protocols**.

## 14. Restart Policies, Unhealthy States, and OOM Kills

Many engineers confuse `restart: always` or `restart: unless-stopped` with graceful shutdown. In reality, those are **container restart policies** triggered under specific exit conditions, not ways to keep in-flight requests alive when a process terminates.

~~~yaml
services:
  api:
    restart: unless-stopped
    stop_grace_period: 20s
~~~

Distinguish clearly:

- **Intentional stop**: Docker sends the signal and waits for the grace period; the app gets a chance to drain.
- **Process crash**: the app dies suddenly without full cleanup; a restart policy may relaunch it.
- **Unhealthy container**: failed healthchecks **do not make Docker Compose automatically restart a container** solely because a restart policy is set.
- **OOM kill**: the process may be killed abruptly when exceeding memory limits, with no guaranteed drain opportunity.
- **Docker daemon/host reboot**: lifecycle/recovery depends on platform, restart policy, and prior stop state; never equate it with a clean `SIGTERM`.
- **Compose `restart`**: restarts the container; does not recreate it with updated environment values when configuration changed.

Therefore, graceful shutdown must pair with **crash recovery**. Named volumes keep data already committed by a DB, yet in-memory tasks inside a killed process **are not automatically recovered** just because a volume or restart policy exists.

## 15. Observing, Verifying, and Troubleshooting Shutdown Failures

When graceful shutdown fails, inspect in order: **signal → intake → in-flight → commit/ack → process exit → Docker timeout**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose port api 8000
docker compose exec api sh -c 'ps; id'
docker compose ps -q api
~~~

To check actual Engine settings, grab the real ID from `docker compose ps -q api` and run:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Check `Config.StopSignal`, `HostConfig.StopTimeout`, or Engine-equivalent fields; compare `State.ExitCode`, `State.OOMKilled`, and start/finish timestamps. Exact JSON details can vary by Engine version and container state. `<API_CONTAINER_ID>` is a placeholder—substitute the actual ID rather than running literally.

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `docker compose stop` returns immediately, job uncommitted | App does not catch `SIGTERM` or main process exits right away | Check PID 1, shell wrapper, signal handler, and drain logs. |
| No `SIGTERM received` in logs | Signal missed app, app got `SIGKILL`, or logs unbuffered/unflushed | Check exec-form `CMD`, `init`, stop method; use unbuffered logs. |
| Stop hangs until timeout expires | App still accepts work, forgot to decrement active count, or unbounded I/O | Enforce stopping flag, per-task timeouts, deadline, and proper `finally`. |
| Logs show `drain timed out` | App deadline too short or task cannot finish | Split long tasks/checkpoint, size budget from measurements. |
| Job missing after short stop | Hit `SIGKILL` before commit | Check logs and `/jobs`; ensure retries/idempotency. |
| Job present in DB yet HTTP client errored | Commit succeeded before response disconnected | Reconcile by job ID; prevent duplicate side effects on retry. |
| Old data still visible after API restart | Named volume retains SQLite | Expected behavior; do not confuse volumes with process RAM. |
| Healthcheck healthy yet requests dropped | Healthcheck ignores drain/commit state | Inspect in-flight work and logs; healthchecks do not drain. |
| Worker acked yet DB lacks record | Ack sent before commit | Reverse ack/commit order; implement retry/recovery. |
| Task runs twice after crash | Message redelivered or client resent | Idempotency keys, unique constraints, side-effect reconciliation. |
| `stop_grace_period: 20s` yet killed after 2s | `stop -t 2`/`down -t 2` overrode timeout or environment differed | Inspect exact command, runtime policies, and Compose config. |
| DB stopped while API was committing | Shutdown dependencies uncoordinated | Review `depends_on`, order, and dependent service deadlines. |
| Process OOM-killed without cleanup | OOM kill is not graceful `SIGTERM` | Check memory limits, batch sizes, and crash recovery. |
| Stop run when container was never created | Build/startup failure or nonexistent service | Inspect `config`/`ps -a`; distinguish shutdown from startup failure. |

### How to Measure Stop Timing

In the lab, record:

- Timestamp when `docker compose stop api` ran.
- Timestamp of `SIGTERM received: draining active jobs`.
- Timestamp when the job logged `committed`.
- Timestamp of `all active jobs finished`.
- Timestamp when the `stop` command returned.

The interval from signal to exit must fit inside `stop_grace_period` under normal operation. From those measurements, set the **app deadline** smaller than **Engine grace**, adding margin for resource closing and unpredictable jitter. In production, track metrics for **in-flight count at signal receipt, completions, cancellations, drain duration, and timeout/OOM restart rates**.

## 16. Protecting Persistent Data While Testing Graceful Shutdown

The lab uses named volume `jobs_data`:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=graceful-lab"
docker compose up -d --build --wait api
curl -sS http://127.0.0.1:8080/jobs
~~~

`down` keeps named volumes by default so committed records survive bringing the project back up. **Never run `docker compose down --volumes` to test graceful shutdown**, as it deletes the volume and erases evidence of committed transactions.

Compare:

| Action | Process | SQLite Data in Named Volume |
| --- | --- | --- |
| `docker compose stop api` | Stops with signal and grace period | Committed records are typically preserved. |
| `docker compose start api` | Starts the stopped container | Reattaches the existing volume. |
| `docker compose restart api` | Stops then restarts | Does not delete named volume, though process RAM state resets. |
| `docker compose up -d --force-recreate api` | May replace container | Reattaches existing volume if volume name/config is unchanged. |
| `docker compose down` | Stops/removes project containers and networks | Named volumes normally remain. |
| `docker compose down --volumes` | Stops/removes and deletes command-scoped volumes | **Can delete all committed records.** |

Persistence does not depend solely on Compose volumes; it also depends on DB transactions, filesystems, flushing, and backups. For real PostgreSQL/Redis deployments, do not copy the lab's SQLite or permission-init setup mechanically.

## 17. Practice Exercises

**Exercise 1 — Distinguishing Stop Mechanisms.** Explain `SIGTERM`, `SIGKILL`, `stop_signal`, `stop_grace_period`, `docker compose stop`, and `docker compose kill`. Why is `kill` not a valid test for verifying graceful shutdown?

**Exercise 2 — Budget Prediction.** The app waits at most 15 seconds, Docker waits 20 seconds, and a task lasts 8 seconds. If `SIGTERM` arrives 2 seconds into the task, roughly how much time remains? What can happen if an additional 10-second network timeout occurs?

**Exercise 3 — Successful Lab Run.** Stand up `graceful-lab`, trigger `POST /task?id=good-002&seconds=8`, confirm `active_jobs=1`, and run `docker compose stop api`. Inspect logs and `/jobs` after restarting. Prove the record was durably committed.

**Exercise 4 — Stopping Too Fast.** Start a 12-second task, confirm it was accepted, then run `docker compose stop -t 2 api`. Compare with Exercise 3. Why can the container receive `SIGKILL` even though Python has a signal handler?

**Exercise 5 — Application Deadline.** Lower `GRACE_SECONDS` to 3 seconds while keeping Docker grace at 20 seconds. Repeat with a 10-second task. Which log line shows the app exited due to its own timeout? How does this differ from Docker forcing a kill?

**Exercise 6 — PID 1 and Shell Wrappers.** Compare `CMD python app.py` with `CMD ["python", "-u", "app.py"]`. Why is exec form usually preferred? What does `init: true` assist with, and what does it leave unhandled?

**Exercise 7 — Commits and HTTP Retries.** A request wrote to the DB successfully, yet the client reset before receiving HTTP 200. If the client retries, what could be duplicated? Explain the role of job IDs, unique constraints, and idempotency keys.

**Exercise 8 — Message Queues.** A worker claims a job, commits to the DB, and gets killed before acking. What can the broker do? Why must ack happen after commit, and why is deduplication still required upon redelivery?

**Exercise 9 — Health vs. Readiness.** A service's `/health` stays 200 while tasks are waiting even after receiving `SIGTERM`. When should readiness change state? Why does Docker Compose's healthcheck not automatically remove the service from every load balancer?

**Exercise 10 — Multi-Service Dependencies.** An API depends on PostgreSQL to commit. Design the shutdown sequence and grace periods for API, worker, and DB on `down`. What happens if the DB stops before in-flight API requests commit?

**Exercise 11 — Long-Running Batch.** A file-processing job takes 2 hours and cannot finish inside a 30-second grace period. Propose checkpointing, cancel/resume, retries, and idempotency so it can stop safely without a 2-hour grace period.

**Exercise 12 — Crash Recovery.** Distinguish an app exiting on `SIGTERM` from an OOM kill. What does a named volume help with, and what does it **not** help with? When is a durable queue or status table required instead of keeping active tasks only in RAM?

**Exercise 13 — Diagnostics.** Logs show no `SIGTERM received`, yet the container stopped. Check `stop_signal`, PID 1, shell wrappers, `init`, CLI timeouts, and whether Docker sent `SIGKILL` in logical order.

**Exercise 14 — Release Review.** Write a minimal CI or staging checklist: create an in-flight task, trigger stop, measure drain time, verify commit/rollback, test a short timeout, verify idempotent retries, verify restarts/volumes, and avoid deleting real data.

**Success criteria:** you understand stop signals and deadlines, implement a stop-accept/drain/exit flow, verify committed records, keep healthchecks distinct from draining, handle kills and client retries, distinguish restart policies from graceful shutdown, and never resort to deleting volumes to fix interrupted transactions.

## Key Takeaways

**Completing active tasks on container shutdown must be designed at the application layer, not only in `compose.yaml`.** Docker Compose can send `SIGTERM` and wait for `stop_grace_period`, but the application must **stop taking new work, count in-flight tasks, commit or roll back safely, close resources, and exit before the deadline**. Keep the app's internal deadline shorter than Docker's grace period, use exec form/`init: true` so signals reach the intended process, and test both normal stops and forced timeouts. For HTTP requests and queue workers, you still need idempotency, retries, checkpoints, and durable storage: `SIGKILL`, OOM kills, and disconnects can always happen outside normal graceful stops.
