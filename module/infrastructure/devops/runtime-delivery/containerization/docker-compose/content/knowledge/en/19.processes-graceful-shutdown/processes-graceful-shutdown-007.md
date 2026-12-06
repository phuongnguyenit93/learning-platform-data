# Distinguishing Graceful Shutdown from Forced Termination in Docker Compose

## Learning Objectives

In a Docker Compose stack, a container **stopping** is not enough to conclude that the application **shut down safely**. An HTTP server may be mid-response, a worker may be processing a message, a database may be committing a transaction, and a process may be writing a file to a named volume. If the application receives a stop signal and has enough time to finish work, the outcome differs sharply from terminating the process immediately.

This lesson belongs to the **Processes and Graceful Shutdown** chapter of the Docker Compose module. It focuses on distinguishing:

- **Graceful shutdown:** the process receives a catchable stop request, stops accepting new work, finishes or safely hands off active work, flushes necessary state, and exits on its own.
- **Forced termination:** the process is terminated before finishing its cleanup sequence; for example, the container receives `SIGKILL` directly or is sent `SIGKILL` after the stop timeout expires.

After this lesson, you will be able to:

1. Explain the `docker compose stop` sequence: send stop signal → wait for grace period → force termination when needed.
2. Distinguish `SIGTERM` from `SIGKILL`, `stop_signal`, `stop_grace_period`, and `docker compose stop -t`.
3. Understand the impact of PID 1, how `command`/`ENTRYPOINT` are written, and signal-forwarding rules with shell wrappers or `init: true`.
4. Design the shutdown flow for an HTTP API, queue worker, and database: stop intake, drain, flush/commit/ack, close connections, and return a proper exit code.
5. Build a lab Python HTTP server with long-running requests, a healthcheck, a network, and a named volume to contrast `stop -t 15`, `stop -t 2`, and `docker compose kill`.
6. Use `ps -a`, `logs`, `docker inspect`, real requests, and persisted files to verify outcomes rather than guessing from exit codes alone.
7. Distinguish stopping containers from removing containers, removing volumes, and restarting; handle persistent data and runtime secrets safely.
8. Build integration/CI tests and runbooks that never report success when an active job was cut off mid-flight.

> Examples target Docker Compose v2 on Docker Engine with Linux containers. Wait times, signals, and certain CLI flags can depend on version and platform. Check `docker compose version`, `docker compose stop --help`, and `docker compose config` in your actual environment. **Never run the practice lab's forced-termination commands against production workloads.**

## 1. An `exited` Container Does Not Mean the Application Stopped Safely

Imagine an API handling an order creation request:

~~~text
Client sends POST /orders
        │
        ▼
API receives and validates request
        │
        ▼
Writes data to the database
        │
        ▼
Publishes event to message broker
        │
        ▼
Returns HTTP response to client
~~~

If the container disappears between writing to the database and publishing the event, the system may retain the record without the event. If terminated while sending the response, the client may not know whether the server succeeded and may retry the request. For a worker, a job may be pulled from a queue without being acknowledged. For files on a volume, partial data may be written without the final step completing.

**Two separate questions must be kept distinct:**

- *Did the container stop?* — observe `exited`, `running`, or `restarting` status via Docker.
- *Did the application handle in-flight work safely?* — check shutdown logs, specific requests/jobs, transactions, data records, and dependent systems.

A successful `stop` command indicates Docker completed its stop procedure; **it does not prove** the app flushed all data or completed all requests.

### Graceful Shutdown Sequence

~~~mermaid
flowchart TD
    A["App serving traffic<br/>receiving requests and jobs"] --> B["Receives stop signal<br/>usually SIGTERM"]
    B --> C["Marks draining<br/>readiness may flip false"]
    C --> D["Stops accepting new work"]
    D --> E["Waits for active requests/jobs<br/>to finish or hand off safely"]
    E --> F["Flushes/commits/acks in order<br/>closes connections and files"]
    F --> G["Process exits cleanly<br/>container stopped"]
    B -.-> H["Grace period expires<br/>before process exits"]
    H --> I["Docker sends SIGKILL<br/>forced termination"]
~~~

A process can choose to return exit code `0` on a clean exit. However, an exit code alone does not prove the steps above were performed properly.

## 2. What Does `docker compose stop` Do?

The command:

~~~bash
docker compose stop app
~~~

tells Compose to stop the container for service `app` in the selected project **without removing the container**. On standard Linux containers, the path is:

1. Docker sends the configured stop signal to the container. The default is `SIGTERM`, unless the image sets `STOPSIGNAL` or Compose overrides it with `stop_signal`.
2. The runtime gives the process an opportunity to handle the signal and exit within the wait window.
3. If the process has not exited before the wait window expires, Docker uses `SIGKILL` to force termination.
4. Once stopped, `docker compose start app` can restart the same container with its existing configuration.

Common pitfall: **`docker compose stop` is a request for a controlled shutdown, not a guarantee that shutdown succeeded gracefully.** If the application ignores `SIGTERM` or draining exceeds the timeout, `stop` itself can still end in `SIGKILL`.

### Comparing Common Commands

| Command | Purpose | Opportunity for Graceful? | Container/Volume After Command |
|---|---|---|---|
| `docker compose stop app` | Stop a running service | Yes: sends stop signal and waits per timeout | Container stays in stopped state; volumes are not deleted. |
| `docker compose stop -t 20 app` | Stop with a CLI-specified wait timeout | Yes, up to the configured duration | Same as `stop`; may force kill if exceeded. |
| `docker compose down` | Stop and remove project containers/networks | Yes during the stop phase | Named volumes are normally kept unless `-v` is passed. |
| `docker compose down -t 20` | Stop/remove with timeout before force | Yes during the stop phase | Removes containers and networks; does not remove named volumes by default. |
| `docker compose kill app` | Send the default forced signal to the container | Does not follow `stop` graceful sequence; default is usually `SIGKILL` | Container terminates; does not delete volumes. |
| `docker compose kill -s SIGTERM app` | Only sends `SIGTERM` | App may handle it; this **does not** replace `stop`'s wait/force cycle | Outcome depends on the process's signal handling. |
| `docker compose restart app` | Stop then start the service | Stop phase applies matching wait mechanism | Does not recreate container with new environment if Compose file changed. |
| `docker compose down -v` | Stop/remove project and volumes scoped to `-v` | Stop phase can be graceful | **Risks losing named/anonymous volume data**; external volumes follow separate rules. |

Never substitute `kill` for `stop` in normal runbooks merely because it finishes faster. `kill` has a role in emergencies or unresponsive apps, but risks cutting off active work.

### Timeline View

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant C as Docker Compose
    participant P as Process in Container
    participant D as Data/Queue/DB
    O->>C: docker compose stop app
    C->>P: stop signal, usually SIGTERM
    P->>P: enter draining
    P->>D: finish requests, commit/ack, flush
    P-->>C: exit cleanly before timeout
    C-->>O: stop complete
    Note over C,P: If process fails to exit before timeout
    C-xP: SIGKILL
~~~

Do not compute exact stop times solely from healthcheck `interval` or default timeouts: host scheduling and real cleanup durations vary at shutdown time.

## 3. How Do `SIGTERM` and `SIGKILL` Differ?

Signal mechanics sit at the heart of graceful shutdown on Linux.

| Signal | Typical Role | Can App Catch/Handle It? | Key Outcomes |
|---|---|---|---|
| `SIGTERM` | Requests orderly process termination | **Yes**, if the app registers a handler | Can drain and exit cleanly; if unhandled, may exit immediately or ignore. |
| `SIGINT` | Interrupt signal, typical for terminal Ctrl+C | Yes | Common in development; do not assume every runtime treats it like `SIGTERM`. |
| `SIGQUIT` | Quit signal; behavior varies by app/language | Often yes | Do not change `stop_signal` to this without verifying app support. |
| `SIGKILL` | Forces the kernel to terminate the process | **Cannot be caught, ignored, or cleaned up in user space** | No chance to run handlers, flush buffers, or finish responses. |

`SIGTERM` **does not execute graceful logic on its own**. It is merely a signal. The application must run the right steps when it arrives.

Conversely, `SIGKILL` deprives the process of any chance to run cleanup code. Some storage engines and databases still rely on journals, WAL, or transaction recovery after crashes, but that is **storage/application crash recovery**, not graceful shutdown.

### Why Is `kill -9` Especially Dangerous?

On Linux, `kill -9 PID` sends `SIGKILL`. For a Compose-managed container, the closest equivalent in forced intent is:

~~~bash
docker compose kill -s SIGKILL app
~~~

Do not use this in normal workflows while requests or transactions are active. If you must terminate a wedged service, assess the impact on data, queues, file locks, and dependent services.

**Note:** System OOM kills, process crashes, host power loss, or daemon/runtime failures can also cause abnormal termination. Not every `exit 137` comes from an operator running `docker compose kill`; inspect OOM flags and runtime events too.

## 4. `stop_signal` and `stop_grace_period`: Two Distinct Parameters

Compose lets you configure them per service:

~~~yaml
services:
  app:
    image: example/app:dev
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

This is an illustrative snippet; `example/app:dev` is not a usable lab image verbatim.

- `stop_signal` chooses the signal Docker sends **first** during a normal stop. On Linux, the default is usually `SIGTERM`; an image may declare `STOPSIGNAL`. Specifying it on the service makes intent explicit.
- `stop_grace_period` is **how long the app is allowed to exit on its own** after the stop signal before the runtime may send `SIGKILL`. When omitted, Compose typically defaults to 10 seconds in standard Linux/Compose contexts.
- Duration syntax allows `15s`, `30s`, `1m`, or `1m30s` per the Compose Specification.
- It is a **wait window**, not a special signal and not a guarantee that every request will finish.

### Wait Times Must Match Real Workloads

Suppose an API's longest accepted request runs 12 seconds, plus 2 seconds to flush state and close connections. `stop_grace_period: 3s` is too short if the app waits for active requests before exiting. `stop_grace_period: 20s` makes more sense in that example, **though it must still be verified with real requests**.

Avoid setting `stop_grace_period: 2h` just to dodge investigating a shutdown bug. Overly long timeouts tie up resources, block deployments, and delay incident recovery if an app hangs forever. For long jobs, design checkpoints, acks, and safe retries rather than always waiting for every job to finish during one stop.

### What Does `docker compose stop -t` Do?

~~~bash
docker compose stop -t 20 app
~~~

`-t`/`--timeout` sets the number of seconds to wait for this stop operation. It is handy for testing or adjusting a specific operational run. To maintain consistent project behavior, declare `stop_grace_period` under the service and verify with `docker compose config`.

**Do not confuse stop wait time with healthcheck timeout:**

~~~yaml
healthcheck:
  timeout: 3s
stop_grace_period: 20s
~~~

- `healthcheck.timeout` bounds **a single health probe**.
- `stop_grace_period` bounds **waiting for the process to exit on stop**.

These two parameters measure unrelated things and do not adjust each other.

## 5. Why Do PID 1 and Container Command Syntax Affect Signals?

Docker normally sends the stop signal to the **container's main process** (PID 1 in its PID namespace). If PID 1 is merely a shell wrapper that does not forward signals to the application, the application may never receive `SIGTERM` as expected.

### Error-Prone Syntax

~~~dockerfile
# Illustrative Dockerfile: shell form inserts a shell layer
CMD python /app/server.py
~~~

Or in Compose:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["/bin/sh", "-c", "python /app/server.py"]
~~~

In these setups, the shell can become the main process while the app is a child process. Depending on the shell and image, the signal Docker sends to PID 1 may not be forwarded cleanly to the child. Once the timeout expires, the runtime forcibly terminates the container, cutting off the app.

### Prefer Exec Form

~~~dockerfile
CMD ["python", "-u", "/app/server.py"]
~~~

Or in Compose:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
~~~

Exec form invokes the app directly without an unnecessary shell layer in between. If the app runs as PID 1 and has a proper `SIGTERM` handler, it can initiate graceful shutdown.

If a shell is needed for environment setup:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command:
      - /bin/sh
      - -c
      - |
        echo "preparing application"
        exec python -u /app/server.py
~~~

`exec` replaces the shell with Python in the same process so the app receives signals more directly. Do not confuse the shell's `exec` builtin here with `docker compose exec` (which starts a new process inside a running container).

### What Does `init: true` Help With?

~~~yaml
services:
  app:
    image: example/app:dev
    init: true
~~~

Where supported, `init: true` places a small init process as PID 1 to **forward signals and reap zombie child processes**. This helps applications that spawn child processes, but:

- An init shim **does not write request-draining, database-commit, or queue-ack logic**.
- The application still must handle the signals forwarded to it.
- A shell wrapper that fails to forward signals, or complex child trees, still require checking the process tree and signal delivery.
- Shutdown behavior must be tested on the project's actual image and runtime.

**Do not turn `init: true` into a blanket promise that every container shuts down safely.** It solves part of process management, not business logic.

### PID 1 Has Special Linux Behavior

On Linux, PID 1 behaves differently with respect to signals whose default action is termination. An application without a registered handler may not respond the way it does when launched directly in a terminal. Never assume "sending `SIGTERM` means the process exits on time" without measuring on a real container.

## 6. Stopping New Intake Before Draining Active Work

A typical shutdown flow—often called **draining**—follows:

1. **Mark stopping**: the app logs the stop signal and transitions internal state to `stopping`.
2. **Stop accepting new work**: new requests can be rejected or routed to other replicas; workers stop pulling new messages from queues.
3. **Keep accepted work running**: active requests proceed to a consistent boundary, or are intentionally canceled/handed off.
4. **Complete write/ack ordering**: commit transactions and persist data before acknowledging completion if the model requires it.
5. **Close resources**: listeners/sockets, connection pools, file handles, telemetry buffers.
6. **Exit cleanly** before the grace period expires.

~~~mermaid
flowchart TD
    A["SIGTERM"] --> B["State = stopping"]
    B --> C["Stop new work intake"]
    C --> D{"Active requests/jobs remaining?"}
    D -->|Yes| E["Wait for completion/rollback/<br/>checkpoint and retry-safety"]
    E --> D
    D -->|No| F["Flush/commit, close connections"]
    F --> G["Controlled exit"]
    A -.-> H["Grace period expires"]
    H --> I["SIGKILL: cleanup aborted"]
~~~

### Liveness and Readiness During Drain

Readiness should generally flip to **not ready for new work** when shutdown starts. Liveness may continue returning `200` while the process drains. The two probes answer different questions:

- Liveness: is the process minimally functional?
- Readiness: should new work still be routed to this instance?

Local Docker Compose does not provide a readiness-aware router out of the box like a dedicated orchestrator. Returning 503 on readiness **does not guarantee** every client or reverse proxy stops sending requests to the container. The application itself must still reject new work or shed load appropriately.

### Not Every Job Should Wait Until Completion

For multi-hour jobs, waiting for full completion inside a grace period is impractical. Use checkpoints, leases/visibility timeouts, idempotency keys, persisted progress state, and recovery when another worker picks up the job. The aim is **safe exit or safe handoff**, not keeping an old process alive indefinitely at any cost.

## 7. Self-Contained Lab: Proving Graceful Stop vs. Forced Stop with a Data File

This lab can be built directly with Docker Compose to compare the two stop paths. A Python HTTP server handles long requests and writes `BEGIN`/`DONE` markers to a named volume. On `SIGTERM`, the app stops accepting new requests, waits for active requests to finish, writes `CLEAN_STOP`, and exits cleanly.

When hit with `SIGKILL` before the request completes, you typically see `BEGIN` **without a matching `DONE`** for that job, and the app fails to write `CLEAN_STOP` for that stop.

### 7.1. Components

- `app`: Python HTTP server listening on `8000` inside the container and published to `127.0.0.1:8080` on the host.
- `probe`: one-off container testing the API via service name `app` on network `backend`.
- `work_data`: named volume persisting `/state/events.log` across container stops and recreations.
- Healthcheck: probes `/health/ready`; once the app receives a stop signal, readiness flips false.
- `restart: "no"`: intentionally disables auto-restart so process state stays visible after each test. Restart policies are contrasted later.

Structure:

~~~text
graceful-stop-lab/
├── compose.yaml
├── app.py
└── .env
~~~

### 7.2. Source Code `app.py`

~~~python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import os
import signal
import threading
import time

STATE_DIR = Path("/state")
EVENTS = STATE_DIR / "events.log"
STATE_DIR.mkdir(parents=True, exist_ok=True)

stopping = threading.Event()
write_lock = threading.Lock()


def event(message: str) -> None:
    """Write event to the named volume for inspection after process exit."""
    with write_lock:
        with EVENTS.open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    now = datetime.now(timezone.utc).isoformat()
    print(f"{now} {message}", flush=True)


class DrainingHTTPServer(ThreadingHTTPServer):
    # ThreadingHTTPServer may use daemon worker threads by default.
    # Choose non-daemon and block on close so accepted requests are not cut off.
    daemon_threads = False
    block_on_close = True


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            print("client disconnected before response completed", flush=True)

    def do_GET(self) -> None:
        url = urlsplit(self.path)

        if url.path == "/health/live":
            self.reply(200, "alive\n")
            return

        if url.path == "/health/ready":
            status = 503 if stopping.is_set() else 200
            self.reply(status, "stopping\n" if stopping.is_set() else "ready\n")
            return

        if url.path != "/work":
            self.reply(404, "not found\n")
            return

        if stopping.is_set():
            self.reply(503, "server is draining; no new work\n")
            return

        query = parse_qs(url.query)
        job = query.get("job", ["demo"])[0]
        raw_seconds = query.get("seconds", ["8"])[0]

        # Input limits for lab purposes to avoid overly long jobs.
        if not job or len(job) > 40 or not all(
            ch.isalnum() or ch in "-_" for ch in job
        ):
            self.reply(400, "invalid job id\n")
            return

        try:
            seconds = int(raw_seconds)
        except ValueError:
            self.reply(400, "invalid seconds\n")
            return

        if not 1 <= seconds <= 25:
            self.reply(400, "seconds must be in [1, 25]\n")
            return

        event(f"BEGIN {job}")
        time.sleep(seconds)
        event(f"DONE {job}")
        self.reply(200, f"completed {job}\n")

    def log_message(self, fmt: str, *args) -> None:
        print(f"http {self.client_address[0]}: {fmt % args}", flush=True)


server = DrainingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_termination(signum, _frame) -> None:
    if stopping.is_set():
        return
    stopping.set()
    print(f"received {signal.Signals(signum).name}; draining", flush=True)
    # shutdown() must run from a different thread than serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_termination)

event("APP_START")
print("listening on 0.0.0.0:8000", flush=True)
server.serve_forever(poll_interval=0.1)

# Wait for accepted non-daemon request threads to finish.
server.server_close()
event("CLEAN_STOP")
~~~

**Important details explained:**

- `signal.signal(SIGTERM, ...)` registers the stop signal handler. When the signal arrives, the app sets `stopping`.
- `server.shutdown()` runs in **another thread** to prevent deadlock while stopping `serve_forever()`. This is a Python server API requirement; never call `shutdown()` directly on the thread running `serve_forever()`.
- `DrainingHTTPServer` sets `daemon_threads = False` and `block_on_close = True`; `server_close()` waits for non-daemon worker threads to finish. Leaving workers as unawaited daemons allows the process to exit while requests are still sleeping.
- Already-accepted `/work` requests continue executing; requests arriving after `stopping` is set are rejected or never accepted by the listener.
- `event()` writes `BEGIN`/`DONE`/`CLEAN_STOP` to a file on the named volume using `flush` and `os.fsync` to reduce cases where data remains only in process buffers; this is a teaching aid and **does not replace database transactions, backups, or absolute hardware durability**.
- The server is not a production framework: it does not implement TLS, auth, concurrency limits, reverse proxy draining, or distributed idempotency. Do not expose this prototype to the Internet.

### 7.3. File `compose.yaml`

~~~yaml
name: graceful-stop-lab

services:
  app:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
      - work_data:/state
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
    networks:
      - backend
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    networks:
      - backend
    depends_on:
      app:
        condition: service_healthy
    command:
      - python
      - -c
      - "import urllib.request; print(urllib.request.urlopen('http://app:8000/health/ready', timeout=3).status)"

networks:
  backend:

volumes:
  work_data:
~~~

File `.env`:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

No real credentials exist in this lab. If a multi-service app requires MariaDB/Redis credentials or API tokens, use `secrets`—never embed tokens in `/work` URLs, logs, or `events.log`.

Configuration highlights:

- `app` runs Python directly in exec form so signals can reach Python's handler.
- `stop_grace_period: 15s` gives an `8s` request enough drain time when `stop` runs after the request starts.
- `work_data` sits **outside the container's temporary writable layer**, allowing data comparison across container stops and recreations.
- `probe` sits on network `backend` and calls `app:8000` without needing a host port.
- The healthcheck uses loopback `127.0.0.1:8000` **inside the `app` container**, not host port `8080`.
- `restart: "no"` preserves stop/kill outcomes for inspection instead of an auto-restart policy masking `exited` state.
- `stop_signal: SIGTERM` is declared explicitly even though it is usually the default, making the Compose-to-app stop contract visible.

### 7.4. Validate Configuration Before Running

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

Check the effective fields carefully:

| Field | Expected Value |
|---|---|
| `services.app.command` | Python exec form, no intermediate `sh -c`. |
| `services.app.stop_signal` | `SIGTERM`. |
| `services.app.stop_grace_period` | `15s`. |
| `services.app.restart` | `"no"`. |
| `services.app.healthcheck` | HTTP probe to `/health/ready` on container port 8000. |
| `services.app.volumes` | Read-only `app.py` and named volume `work_data` mounted at `/state`. |
| `services.probe.depends_on.app` | `condition: service_healthy`. |
| `networks.backend` | Both services communicate internally using service name `app`. |

`docker compose config -q` only validates syntax/config; it does not prove requests drain or Docker has permissions to bind-mount `app.py`. Runtime testing is required.

### 7.5. Start Up and Test a Short Request

~~~bash
docker compose up -d app
docker compose ps -a
docker compose port app 8000
docker compose logs --tail=50 app
~~~

If `WEB_PORT` is unchanged, test:

~~~bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i "http://127.0.0.1:8080/work?job=baseline&seconds=1"
~~~

Expected: both health endpoints return HTTP `200`; `/work` returns `completed baseline` after about one second.

Check volume state while running:

~~~bash
docker compose exec -T app cat /state/events.log
~~~

Key lines:

~~~text
APP_START
BEGIN baseline
DONE baseline
~~~

Application logs also record corresponding events. `APP_START` marks the start of each app startup, helping separate trials once the volume file accumulates earlier entries.

Test from a container on the same network:

~~~bash
docker compose --profile tools run --rm -T probe
~~~

Expected output: `200`. This test verifies service discovery and readiness **at that moment**, not graceful shutdown.

## 8. Experiment A: Graceful Stop While a Request Is Running

Goal: get an `8s` request running, call `stop -t 15`, and confirm the request finishes **before the process exits**.

### 8.1. Terminal A: Start a Slow Request

Open a terminal in `graceful-stop-lab`:

~~~bash
curl -i "http://127.0.0.1:8080/work?job=grace-1&seconds=8"
~~~

`curl` holds the connection open while the app simulates work. **Do not proceed to stop before `BEGIN grace-1` is written**; without an in-flight request, you will not test draining.

### 8.2. Terminal B: Verify Request Started, Then Stop

In a second terminal in the same project directory:

~~~bash
docker compose exec -T app tail -n 10 /state/events.log
~~~

Confirm you see:

~~~text
BEGIN grace-1
~~~

Only then run:

~~~bash
docker compose stop -t 15 app
docker compose ps -a
~~~

`stop` sends `SIGTERM` and waits up to 15 seconds. The app catches the signal, begins shutting down the listener, and waits for the accepted request thread; the `8s` request gets time to finish, then Python writes `CLEAN_STOP` and exits cleanly.

### 8.3. Observe Results

In Terminal A, the HTTP response should contain:

~~~text
completed grace-1
~~~

In Terminal B, the container is stopped so `docker compose exec app ...` no longer works. Read the volume using a **one-off** container sharing the service config without starting dependencies:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 20 /state/events.log'
~~~

`run` **executes `tail` instead of the app command** in a temporary container mounting the same named volume. It publishes no host ports and does not remove the volume when `--rm` removes the temporary container.

Expected sequence:

~~~text
APP_START
BEGIN baseline
DONE baseline
BEGIN grace-1
DONE grace-1
CLEAN_STOP
~~~

You may also see events from earlier runs; match specifically against `job=grace-1`. The decisive evidence is that **`DONE grace-1` was written before the process exited** and the client received a successful response.

**Never conclude graceful shutdown succeeded solely because `ps -a` shows `Exited (0)`.** An app can exit `0` without flushing durably or acking properly; inspect actual job outcomes.

## 9. Experiment B: Too Short a Timeout Turns `stop` Into Forced Termination

Now we use the exact same `stop` command, but deliberately set a timeout shorter than the active job to observe `SIGTERM → wait → SIGKILL`.

### 9.1. Start the Service Again

~~~bash
docker compose start app
docker compose ps -a
~~~

`start` restarts the stopped container with its existing volume and configuration. Wait for readiness via healthcheck or probe:

~~~bash
curl -fsS http://127.0.0.1:8080/health/ready
~~~

### 9.2. Terminal A: Request Longer Than Grace Period

~~~bash
curl -i "http://127.0.0.1:8080/work?job=forced-1&seconds=12"
~~~

Wait for the app to record `BEGIN forced-1`. In Terminal B:

~~~bash
docker compose exec -T app tail -n 10 /state/events.log
~~~

Once the `BEGIN` marker appears, run:

~~~bash
docker compose stop -t 2 app
docker compose ps -a
~~~

The `2s` timeout is **shorter than** the `12s` request. Python receives `SIGTERM` and begins draining, yet has not finished the job. When the wait expires, Docker can send `SIGKILL` to force the container down.

### 9.3. Inspect Evidence

Terminal A will likely see an error such as `Empty reply from server`, `connection reset`, or a dropped connection instead of `completed forced-1`. The exact error depends on when termination hits.

Check the file after the container stops:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 25 /state/events.log'
~~~

For this trial, you typically see:

~~~text
APP_START
BEGIN forced-1
~~~

with **no** `DONE forced-1` line, and no `CLEAN_STOP` **for that forced stop**. The file may still contain `CLEAN_STOP` from the earlier graceful test, so **never** match any `CLEAN_STOP` anywhere in the file and assume the forced run stopped cleanly.

Check exit code and OOM flag on the actual container:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.Status}} / exit={{.State.ExitCode}} / oom={{.State.OOMKilled}}' "$cid"
~~~

A common outcome after `SIGKILL` is `exit=137`, matching `128 + 9` for signal 9. **This is not a sufficient rule by itself to identify the cause**: OOM kills or other `SIGKILL` sources also yield 137. `.State.OOMKilled` and Engine logs/events help separate hypotheses.

**Key takeaway:** `docker compose stop` does not always result in graceful shutdown. It grants an opportunity for controlled shutdown, then forces termination if the process fails to exit within the timeout.

## 10. Experiment C: `docker compose kill` Skips the Graceful Window

Start the app again:

~~~bash
docker compose start app
docker compose ps -a
~~~

Terminal A:

~~~bash
curl -i "http://127.0.0.1:8080/work?job=kill-1&seconds=12"
~~~

Once Terminal B confirms `BEGIN kill-1` is in the file:

~~~bash
docker compose kill app
docker compose ps -a
~~~

Normally, `docker compose kill` defaults to `SIGKILL`. The app never runs `handle_termination` or waits on `server_close()`, so the request typically disconnects and the log file contains `BEGIN kill-1` without `DONE kill-1`.

You can pass the signal explicitly to avoid ambiguity:

~~~bash
docker compose kill -s SIGKILL app
~~~

This command only illustrates forced termination; **no need to run it again if the container was already killed**. Never test this on services holding real data or serving live users.

### Is `docker compose kill -s SIGTERM` Equivalent to `stop`?

Do not treat the two commands as equivalent.

~~~bash
docker compose kill -s SIGTERM app
~~~

This sends a `SIGTERM` signal; the app **may** catch it and exit cleanly. However, `kill -s SIGTERM` does not implement `stop`'s wait timeout and forced-termination fallback if the process does not exit within the window.

In normal operations, when you want to **stop** a service with clear wait/timeout behavior, use `docker compose stop` or `down` with an appropriate grace period.

## 11. Observable Signals: Exit Codes 0, 143, 137, and OOM

Exit codes are helpful, yet **they are not a certificate of data integrity**.

| Observation | Common Meaning | What Else to Verify |
|---|---|---|
| `Exited (0)` | Process exited on its own reporting success. | Are `DONE`/`CLEAN_STOP` or commits/acks present? Does the app mask failures with `exit 0`? |
| `Exited (143)` | Commonly corresponds to termination by `SIGTERM` (128 + 15) in shell/runtime convention. | Was there a graceful handler, or did the process die directly? Exit 143 alone does not prove draining. |
| `Exited (137)` | Commonly corresponds to termination by `SIGKILL` (128 + 9). | Caused by stop timeout, `kill`, OOM, or another fault? Check `OOMKilled` and logs. |
| `running` after stop signal | Process has not handled it, is still draining, or is hung. | Check handler, in-flight work, grace period, and command/PID 1. |
| `unhealthy` while `running` | Healthcheck failed while process stayed alive. | Healthcheck is not a stop signal; do not infer forced termination. |

In the lab, Python handles `SIGTERM` and exits normally after `server_close()`, so exit code `0` typically appears when given sufficient time. For a program that **does not** handle `SIGTERM` and terminates via default signal disposition, the exit code can be 143.

Check:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 app
~~~

While the container still exists:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.ExitCode}}' "$cid"
docker inspect --format '{{.State.OOMKilled}}' "$cid"
docker inspect --format '{{.State.FinishedAt}}' "$cid"
~~~

If you just ran `docker compose down`, the container has likely been **removed** and can no longer be inspected. Collect evidence before removing containers or ship logs/events centrally per organizational observability policy.

**Never declare "OOM" from 137 alone.** Conversely, if `OOMKilled=true`, investigate memory usage, container limits, and system pressure rather than merely increasing stop timeouts.

## 12. Graceful Stop Does Not Mean Deleting Data or Updating Config

Stopping, removing containers, and removing volumes are three distinct operations.

### 12.1. `stop` and `start` Keep the Container

~~~bash
docker compose stop app
docker compose start app
~~~

`stop` does not remove the container. `start` starts the existing container again; its environment and mounts remain those from when the container was originally created. If you edit `compose.yaml` or `.env`, running `stop` then `start` may not apply the updated model; use `docker compose up -d` so Compose reconciles and recreates when needed.

### 12.2. `down` Removes Containers While Typically Preserving Named Volumes

~~~bash
docker compose down
~~~

Compose stops and removes project containers and networks, **without removing named volumes by default**. In the lab, `work_data` keeps `BEGIN`/`DONE` lines unless deleted with another flag or command.

You can inspect the volume by its generated project-prefixed name:

~~~bash
docker volume inspect graceful-stop-lab_work_data
~~~

If you override the project name with `-p` or configure an explicit volume name, use the actual Engine volume name instead of assuming the prefix above.

### 12.3. `down -v` Can Delete Data Even After a Spotless Shutdown

~~~bash
docker compose down -v
~~~

This flag instructs Compose to delete Compose-declared named volumes and associated anonymous volumes per Compose rules. Therefore, **graceful shutdown does not protect data from an explicit volume-removal command**.

For applications with MariaDB or PostgreSQL, never pass `down -v` when data must be kept. External volumes properly marked `external: true` are not deleted by `down -v`, though operators remain responsible for `docker volume rm`, pruning, retention, and backups.

### 12.4. Having a Volume Does Not Make In-Progress Writes Safe Under `SIGKILL`

Named volumes protect data from losing the container's writable layer; they **do not protect an incomplete write**. On `SIGKILL`, unflushed user-space buffers or uncommitted transactions can be lost or rolled back. A file may exist while missing its trailing data.

In the lab, each event uses `flush` and `fsync`, so `BEGIN` usually remains on the volume after a kill while `DONE` is missing. That is evidence of an interrupted job, **not a corrupt volume**. Real databases must rely on transactions and their native recovery and backup mechanisms.

## 13. For HTTP APIs: Stop Intake, Finish In-Flight Work, Stop Receiving Routed Traffic

When an HTTP API receives `SIGTERM`, a sound sequence is:

1. Mark the instance not ready.
2. Notify or update traffic routing so no new traffic arrives, if supported by the platform.
3. Stop accepting new requests or return controlled errors to new requests.
4. Let active requests complete within a time limit, or cancel safely.
5. Flush logs/metrics, close DB/queue client connections, and release resources.
6. Exit before `stop_grace_period` expires.

### When Behind a Reverse Proxy

With an Nginx `gateway` in front of `api`:

~~~text
Client -> gateway -> api -> database
~~~

`api` may flip readiness to false before `gateway` **learns of it** or updates its upstream pool; some new requests may still reach the API. Local Compose lacks full integrated load-balancer traffic draining. Coordinate readiness, proxy/service-discovery settings, and API-side rejection of new requests.

### When Clients Time Out While the Server Is Still Processing

Another issue: a client may cancel its request after waiting too long, even though the server already committed the result. If the client retries, duplicate records can occur. Graceful shutdown lowers the probability of cutoffs, yet **does not prevent duplicate transactions**. Use idempotency keys or proper transactional safeguards for payments and orders.

### Observing Real Request Draining

A solid test does more than wait for process exit:

- Start a request with a unique ID.
- Confirm the server accepted the request before sending the stop signal.
- Stop the service with a sufficient grace period.
- Confirm the client receives the response or defined cancellation.
- Confirm the matching data/transaction committed or rolled back properly.
- Confirm new requests are rejected once draining starts, per design.

The lab's `grace-1` and `forced-1` cases are a scaled-down version of this test loop.

## 14. For Workers/Queues: Prevent Lost or Duplicate Work

A worker typically loops:

~~~text
Receive message -> process -> write result -> send ACK
~~~

On `SIGTERM`, the safe choice depends on queue semantics:

- Stop fetching new messages.
- Finish active messages within the grace period, **ACKing only after side effects are committed** if the queue model requires it.
- If unable to finish, do not ACK prematurely; rely on visibility timeouts/leases, NACK, or requeue so the job is retried.
- Make jobs idempotent so redelivery does not corrupt data.
- Close queue connections after completing or handing back messages.

### Two Classic Mistakes

| Wrong Order | Risk |
|---|---|
| ACK message first, then write DB | `SIGKILL` between steps leaves the message removed from the queue while data went unwritten → **lost work**. |
| Write DB first, process dies before ACK | Message gets redelivered → **duplicate processing** without idempotency/deduplication. |

No simple ordering guarantees "exactly once" in every distributed system. Graceful shutdown is one part of the strategy, while transactions, outboxes, and idempotency preserve consistency when failures still strike.

### When Jobs Outlast the Shutdown Window

If a job takes 30 minutes while the grace period is 30 seconds, do not blindly raise the timeout to 30 minutes. Design checkpoints, persisted progress, bounded leases, and safe retries. When full completion is genuinely required, weigh deployment speed, infrastructure load, and hang risk.

## 15. For Databases: Transactions, WAL, and Volumes Do Not Replace Signal Handlers

Databases like MariaDB or PostgreSQL include crash recovery, yet that is **no excuse** for routinely sending `SIGKILL` during normal deployments.

Consider:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    stop_grace_period: 1m
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **illustrative snippet**; before running, create the two secret files securely, verify valid DB settings, and check image/driver requirements. It highlights:

- `stop_grace_period: 1m` gives the database controlled shutdown time matching the DB engine's workflow and real state. Do not treat one minute as a universal standard for every database.
- `db_data` preserves data files across container recreations, but does not guarantee in-progress transactions committed right at `SIGKILL`.
- `healthcheck` measures readiness/connectivity using the image's script; it neither recovers from crashes nor guarantees backups.
- `MARIADB_*_FILE` lets the image read passwords from secret mounts rather than plaintext in Compose. Once DB data is initialized, changing a secret file does not automatically alter existing DB accounts/passwords.
- If DB workloads are active during shutdown, upstream apps must handle timeouts, retries, and rollbacks instead of assuming connections stay usable.

**For production, maintain tested backups/restores, monitor disk space, plan upgrades, and follow the DB engine's shutdown runbook.** A large stop timeout never replaces a recovery policy.

## 16. `depends_on` and Shutdown Ordering Across Multiple Services

A multi-service stack may define:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine
    depends_on:
      api:
        condition: service_healthy

  api:
    image: example/api:dev
    depends_on:
      db:
        condition: service_healthy

  db:
    image: mariadb:11.4
~~~

This snippet illustrates dependency relationships only; it omits full database and API config.

When bringing up the stack, Compose orders startup by dependency: `db` before `api`, then `gateway`. When stopping or tearing down the stack along the dependency graph, Compose generally handles dependent services before their dependencies: gateway before API, API before DB.

The intent is to reduce the chance that a service still needs the DB after the DB stops. However:

- `depends_on` does not create networks, provision secrets, or copy environment variables.
- `depends_on.condition: service_healthy` mainly coordinates startup conditions; it **does not watch and restart** the API if the DB disconnects later.
- Stop ordering does not guarantee requests finish draining if the API's timeout is too short.
- The API may still run background jobs after the gateway stops; the API itself must handle unfinished jobs.
- Stopping a single service—such as `docker compose stop db`—can break connections for a running API; never mistake a dependency graph for transaction management.

### Prioritizing Stop Durations by Role

Think in sequence:

1. Cut off new request/job intake at the front.
2. Wait for services to finish in-flight work.
3. Stop workers/APIs once work is completed or handed off.
4. Give databases/queues sufficient time to stop safely.
5. Only then clean up containers/networks or roll out new versions.

Per-service `stop_grace_period` settings accommodate differing needs. Avoid giving the gateway, API, worker, and database identical timeouts when their work cycles differ.

## 17. `restart`, `stop`, `kill`, and Healthchecks Cannot Substitute for One Another

In Compose, each mechanism answers a distinct question:

| Mechanism | Question It Solves | Limitation |
|---|---|---|
| `stop_signal` | Which signal **asks** the process to stop? | App must recognize and handle it properly. |
| `stop_grace_period` | How long at most to wait before forcing termination? | Does not drain or commit data by itself. |
| `services.app.restart` | When the process/container exits, should the runtime try restarting it? | Does not restart solely for `unhealthy` or repair partial writes. |
| `healthcheck` | Does the probe indicate healthy or unhealthy? | Does not stop or force-kill the container by itself. |
| `depends_on` | Which service starts first and under what condition? | Does not replace shutdown handlers or runtime retries after startup. |
| `docker compose kill` | Need to send an immediate signal to a container? | Defaults can abort cleanup; not a graceful stop. |
| `docker compose down` | Need to stop and remove project containers/networks? | Does not guarantee data consistency if apps shut down poorly. |

### Restart Policies vs. Intentional Stops

A service may declare:

~~~yaml
services:
  worker:
    image: example/worker:dev
    restart: unless-stopped
~~~

`unless-stopped` aims to keep services up after unexpected exits, yet **operator-requested stops** are handled differently from crashes. Never use a restart policy to justify killing a process mid-transaction: even if the worker comes back up, interrupted work still requires idempotency, replay, and verification.

In the lab, `restart: "no"` makes the difference obvious without auto-restarts turning the container right back to `running` after a kill.

### `docker compose restart` Does Not Apply New Environment Config Like an `up` Recreate

After editing `.env` or `compose.yaml`, running:

~~~bash
docker compose restart app
~~~

stops and restarts the existing container per Compose rules without creating a new container with the updated environment. To apply new configuration, check `docker compose config` and run `docker compose up -d` so Compose determines whether recreation is needed. Both approaches still require adequate stop time if requests are in flight.

## 18. Diagnosing Unsafe Shutdowns

### 18.1. Investigation Flow

~~~mermaid
flowchart TD
    A["Container stopped yet data/<br/>requests are incomplete"] --> B["Check stop command:<br/>stop, down, restart, or kill?"]
    B --> C["Check stop_signal,<br/>stop_grace_period/-t"]
    C --> D["Check PID 1 and<br/>actual SIGTERM handler"]
    D --> E{"Drain-start log present?"}
    E -->|No| F["Shell wrapper, wrong signal,<br/>crash, or missing logs"]
    E -->|Yes| G{"Job completion/commit<br/>and CLEAN_STOP logged?"}
    G -->|No| H["Timeout too short, hung job,<br/>SIGKILL, OOM, or app error"]
    G -->|Yes| I["Verify client outcome,<br/>database/queue/real files"]
    I --> J["Assess safety by<br/>business outcome"]
~~~

### 18.2. Common Failures Table

| Symptom | Possible Cause | Investigation/Fix |
|---|---|---|
| `stop` waits the full timeout then exits 137 | App missed deadline; Docker sent `SIGKILL`. | Inspect drain logs, active requests, `stop_grace_period`, and handler. |
| `kill` loses cleanup logs | `SIGKILL` skips handlers; buffers may remain unflushed. | Use `stop` routinely; inspect data/queues after forced stops. |
| Sent `SIGTERM` yet app logs no stop message | PID 1 is a non-forwarding shell, app lacks handler, or wrong signal. | Check `command`/`ENTRYPOINT`, `exec`, `init: true`, and `stop_signal`. |
| App still accepts new requests during shutdown | Missing draining state or proxy keeps routing. | Flip readiness, reject new work, coordinate routing. |
| App exits 0 yet requests failed to complete | Handler exited early, daemon worker threads cut off, or code masks errors. | Check request IDs, file/DB markers, worker threads, and client status. |
| `Exited (143)` after stop | Process terminated on `SIGTERM` via default handling. | Never assume graceful automatically; verify cleanup evidence. |
| `Exited (137)` yet nobody ran `kill` | Stop timeout, OOM, or another `SIGKILL` source. | `docker inspect .State.OOMKilled`, Engine events/logs, and command history. |
| Named volume intact yet file lacks `DONE` | Job interrupted before write, not necessarily volume loss. | Check `BEGIN`, kill cause, and transaction/checkpoint design. |
| App does not restart after `docker compose stop` | Intentional stop is treated differently from crashes by runtime. | Use `docker compose start` or `up -d` as appropriate. |
| App comes back after crash | Restart policy active; prior state masked by restart. | Check logs and restart count; preserve exit codes/history where possible. |
| Can no longer inspect container after `docker compose down` | `down` removed the container object. | Capture `ps`/`inspect` before `down` or ship logs/events centrally. |
| `down -v` wiped DB data | `-v` removes managed named/anonymous volumes. | Restore from backup; omit `-v` where data must survive. |
| Worker processes same job twice after restart | Message redelivered after crash without idempotency. | ACK after commit, deduplicate, use transaction/outbox/checkpoints. |
| Raised grace period yet app still hangs | Process ignores `SIGTERM` or holds long locks/deadlocks. | Fix code/handler, instrument shutdown, enforce bounded timeouts. |
| Healthcheck flips unhealthy while draining | Readiness turned false, likely as designed. | Cross-check `SIGTERM` logs and draining requests; do not blame healthcheck for kills. |
| CI reports PASS despite reset requests | Script ignored `curl` exit code or checked only `stop` exit code. | Verify client status/response and markers/transactions; preserve test exit codes. |

### 18.3. Core Observation Commands

While the container is running:

~~~bash
docker compose ps -a
docker compose config
docker compose logs --timestamps --tail=100 app
docker compose port app 8000
~~~

While the container ID still exists:

~~~bash
cid="$(docker compose ps -a -q app)"
docker inspect --format '{{.State.Status}} / {{.State.ExitCode}} / {{.State.OOMKilled}}' "$cid"
~~~

Once the container has stopped while the volume remains:

~~~bash
docker compose run --rm -T --no-deps app \
  sh -c 'tail -n 30 /state/events.log'
~~~

**Never paste full `docker inspect`, `printenv`, or health logs onto public issues** if they contain sensitive data. In real systems, extract only needed fields and never log secrets during shutdown.

## 19. Testing Shutdown in CI: Prove Outcomes, Not Just Elapsed Time

If an integration workflow merely does:

~~~bash
docker compose up -d
docker compose stop
echo "shutdown passed"
~~~

it never checked whether active requests finished before the container stopped. `stop` might well have resorted to `SIGKILL`. You need **evidence from both the client side and the data side**.

### 19.1. Recommended CI Workflow

1. Run `docker compose config -q`.
2. Start the app and wait for readiness/healthchecks.
3. Start a request with a unique ID, creating incomplete in-flight work.
4. **Verify the server logged/wrote `BEGIN`** before sending the stop signal.
5. Run `docker compose stop -t` with a timeout matching your shutdown SLA.
6. Wait for the client to finish and verify exit code/status/response.
7. Inspect the volume or DB/queue to confirm the matching marker/transaction.
8. Collect logs/`ps -a`/exit codes on failure and preserve the test's non-zero exit status.
9. Clean up the project stack via `down` without deleting data volumes needed for debugging.

### 19.2. Bash Example Testing a Slow Request

The example below is for **the lab**, executed from the directory holding `compose.yaml` and `app.py`. Run only on a test project:

~~~bash
#!/usr/bin/env bash
set -u

rc=0
docker compose config -q || rc=$?
if [ "$rc" -eq 0 ]; then
  docker compose up -d app || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  # Wait for app readiness with bounded retries; up -d does not guarantee readiness.
  ready=0
  for ((i=0; i<60; i++)); do
    if curl -fsS http://127.0.0.1:8080/health/ready >/dev/null 2>&1; then
      ready=1
      break
    fi
    sleep 0.2
  done
  if [ "$ready" -ne 1 ]; then
    echo "Application never became ready" >&2
    rc=1
  fi
fi

if [ "$rc" -eq 0 ]; then
  # Use a unique ID so stale markers on the volume are not misread.
  job_id="ci-grace-${RANDOM}-$$"
  curl -fsS "http://127.0.0.1:8080/work?job=${job_id}&seconds=8" &
  request_pid=$!

  # Send stop only after confirming the server accepted the request.
  started=0
  for ((i=0; i<60; i++)); do
    if docker compose exec -T app grep -Fqx "BEGIN ${job_id}" \
        /state/events.log 2>/dev/null; then
      started=1
      break
    fi
    sleep 0.2
  done

  if [ "$started" -eq 0 ]; then
    echo "Server did not confirm BEGIN" >&2
    rc=1
  else
    docker compose stop -t 15 app || rc=$?
  fi

  wait "$request_pid" || rc=$?

  # Inspect volume after stop with a one-off container without leaving app running.
  docker compose run --rm -T --no-deps app \
    grep -Fqx "DONE ${job_id}" /state/events.log || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=100 app
fi

docker compose down || true
exit "$rc"
~~~

**Script limitations and notes:**

- This uses Bash/Linux/macOS/WSL syntax, not PowerShell. `curl -fsS` exits non-zero on standard HTTP or connection errors. Real APIs also need assertions on payloads and transactions.
- The script uses bounded readiness polling. If the host port differs from 8080, query the actual port with `docker compose port app 8000`; the example assumes `.env` uses `WEB_PORT=8080`.
- Bounded `BEGIN` polling prevents stopping before acceptance while avoiding infinite waits.
- `rc` preserves critical exit codes; log collection and `down` must not turn a failing test into a pass.
- A `DONE` marker for a unique job ID confirms lab logic ran to completion, while real apps must assert committed database state and client outcomes.
- Parallel CI runs must use distinct project names, non-overlapping host ports, and isolated data volumes; never let concurrent test jobs write into one shared external volume.

### 19.3. Testing the Forced Path in CI

You can adapt the test above to verify **expected interruption** by using `seconds=12` and `docker compose stop -t 2 app`, then asserting:

- `BEGIN` marker exists for the job.
- **No `DONE` marker** exists for that job.
- Client does not report request completion.
- Container stopped and reason/exit code were recorded.
- App is designed to retry, roll back, or hand off incomplete work on restart.

For production systems, tests should verify **recovery** after forced shutdown rather than stopping at "the server got killed as expected." Reliable systems must recover or resolve interrupted tasks.

## 20. Safe Operational Runbook When Stopping a Stack

Before maintenance or an image rollout, operators should check:

| Question | Reason |
|---|---|
| What request/job types is the service handling and what is their max duration? | Pick an appropriate grace period or handoff design. |
| Can new traffic be stopped at the gateway/load balancer first? | Reduce new arrivals during shutdown. |
| Does the app have a `SIGTERM` handler and drain logic? | Without it, simply raising timeouts solves nothing. |
| Do `command`/`ENTRYPOINT` deliver signals to the app cleanly? | Avoid shell wrappers swallowing signals. |
| Do databases/queues have proper timeouts, ACKs, and transactions? | Protect consistency when unavoidable failures occur. |
| Is critical data in named/external volumes with tested backups? | Graceful shutdown does not replace backups and retention. |
| Do dependent services follow a sound shutdown order? | Avoid dropping the DB while the API is still finishing work where avoidable. |
| Can logs, exit codes, OOM flags, and request IDs be observed? | Distinguish true graceful shutdown from post-timeout kills. |
| When forced shutdown cannot be avoided, what is the recovery plan? | Handle message replay, transaction rollback, migrations, and partial files. |
| Is anyone planning to run `down -v` or prune? | Prevent deleting data unrelated to the stop task. |

### Brief Procedure

~~~bash
# 1. Inspect actual config and containers.
docker compose config
docker compose ps -a

# 2. Request controlled shutdown.
docker compose stop -t 30 app

# 3. Check progress and exit code.
docker compose ps -a
docker compose logs --timestamps --tail=100 app

# 4. Proceed to the next step only after verifying data.
# docker compose down
~~~

Do not treat 30 seconds as a universal constant; substitute a measured timeout grounded in business requirements. If `stop` returns yet evidence shows a job failed to complete, investigate and run recovery instead of treating step 2 as a business success.

## 21. Practice Exercises

### Exercise A — Reading the `stop` Sequence Exactly

A service defines:

~~~yaml
services:
  app:
    image: example/app:dev
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

Answer:

1. Which signal does Docker send first on `stop`?
2. If the process exits cleanly after 5 seconds, does Docker need `SIGKILL`?
3. If the process has not exited after 20 seconds, what can happen?
4. Why does `docker compose stop` succeeding not guarantee the app committed every transaction?

**Success criterion:** Distinguish the `stop` command creating a graceful window from the actual behavior implemented by the app.

### Exercise B — Proving Graceful Shutdown with an In-Flight Request

In `graceful-stop-lab`:

~~~bash
docker compose up -d app
~~~

Terminal A calls `/work?job=grace-a&seconds=8`; Terminal B waits for `BEGIN grace-a` and runs:

~~~bash
docker compose stop -t 15 app
~~~

Inspect `/state/events.log` using a one-off container as in Section 8.

**Success criterion:** `BEGIN grace-a`, `DONE grace-a`, and `CLEAN_STOP` appear for this stop, and the client receives a successful response. Explain why checking `Exited (0)` alone is insufficient.

### Exercise C — Proving Too Short a Timeout Turns `stop` Into Forced Stop

Start the app again and trigger job `forced-a` lasting 12 seconds. After seeing `BEGIN`:

~~~bash
docker compose stop -t 2 app
~~~

**Success criterion:** Observe the dropped request, missing `DONE forced-a`, and likely exit 137; explain why running `stop` does not guarantee graceful shutdown when the timeout is too short.

### Exercise D — Comparing `kill` and `stop`

Explain the differences among:

~~~bash
docker compose stop -t 20 app
docker compose kill -s SIGKILL app
docker compose kill -s SIGTERM app
~~~

**Success criterion:** Describe `stop`'s wait/force path, the uncatchable nature of `SIGKILL`, and why `kill -s SIGTERM` only sends the signal without enforcing stop grace policy.

### Exercise E — Fixing a Signal-Swallowing Shell Wrapper

Suppose a service runs:

~~~yaml
command: ["/bin/sh", "-c", "python /app/server.py"]
~~~

Rewrite it in exec form or using a shell with `exec`. Then describe how to verify the app receives `SIGTERM` via handler logs and a slow-request test. Explain what `init: true` helps with, and why it cannot drain requests itself.

### Exercise F — Queue Worker and ACK

A worker pulls message `order-42`, updates the DB, and ACKs the queue. Analyze two `SIGKILL` failure points: before DB commit, and after DB commit but before ACK. Propose how transactions, idempotency keys, and redelivery prevent lost or duplicate orders.

**Success criterion:** Do not claim merely increasing `stop_grace_period` solves all distributed failure modes.

### Exercise G — Identifying the Cause of `exit 137`

A container exits 137. Build a checklist: recent operator commands, `stop_grace_period`, drain duration, `.State.OOMKilled`, logs, and Docker events. Explain why you cannot conclude "killed by `SIGKILL` due to timeout" from the number 137 alone.

### Exercise H — Volume Data and Forced Termination

In the lab, after a job is force-killed, start the container again and read `events.log`. Explain why `BEGIN` can exist without `DONE` even though the named volume survived. Distinguish durability of **already-written** data from atomicity of **in-progress work**.

### Exercise I — CI Preserving Failure Codes and Collecting Evidence

Write a test that triggers a slow request, waits for `BEGIN`, calls `stop`, and verifies the response plus `DONE` marker. If `DONE` is missing, the script must exit non-zero and print `ps -a`/`logs` before tearing down the project.

**Success criterion:** Never write `docker compose stop; echo PASS` without business-level verification.

### Exercise J — Reviewing a Multi-Service Maintenance Plan

A stack has `gateway` → `api` → `db`, plus a `worker` reading a queue and writing to the DB. Propose the sequence for pausing traffic, draining requests/jobs, stopping services, and finally stopping the DB. Note where secrets, networks, healthchecks, volumes, backups, and recovery tests fit.

**Success criterion:** Distinguish ordering assisted by Compose from steps the application or operator must handle explicitly.

## 22. Review Questions

1. How do stopping a container and stopping an application safely differ?
2. What sequence does Docker Compose typically follow when `docker compose stop` is invoked?
3. Why is `SIGTERM` only a stop request rather than a guarantee of graceful shutdown?
4. Why cannot `SIGKILL` be used to run cleanup handlers?
5. How does `stop_signal` differ from `stop_grace_period`?
6. What happens if the process has not exited before `stop_grace_period` ends?
7. Why can a shell wrapper without `exec` prevent an application from receiving signals properly?
8. How does `init: true` assist with signals and zombie processes? Does it commit transactions automatically?
9. Why should a server stop accepting new requests before waiting on in-flight requests?
10. Why can readiness return `503` while the app is still alive and draining?
11. Is `docker compose kill -s SIGTERM` completely equivalent to `docker compose stop`?
12. Which signal is exit code `143` commonly associated with? Is it sufficient proof of safe shutdown?
13. Why must exit code `137` be cross-checked against `OOMKilled` and logs?
14. If a named volume still exists, why can a `SIGKILL`ed job still lack its final result?
15. Why can `docker compose down -v` cause data loss even when applications shut down cleanly?
16. For queue workers, why do both ACK-before-commit and commit-before-ACK carry risks under different crash timings?
17. How does `depends_on` assist stop ordering, and what does it not guarantee?
18. Why are `docker compose ps -a` or exit code `0` alone insufficient to verify transaction correctness?
19. When should you increase the stop timeout versus designing checkpoints and idempotency?
20. What minimum evidence should a graceful shutdown test observe across the client, process, and data layers?

**Takeaway:** **Graceful shutdown** means the application catches a handleable signal, stops taking new work, finishes or hands off active work, flushes/commits properly, and exits before the deadline. **Forced termination** cuts off that opportunity, even though the container ends up `exited` either way. In Docker Compose, `stop_signal` and `stop_grace_period` **create the window for graceful shutdown**, whereas `docker compose kill` or an overly short timeout can end in `SIGKILL`. Always verify real requests, transactions, queues, and data; volumes, healthchecks, networks, secrets, restart policies, and dependency ordering each serve distinct roles and never replace safe application shutdown logic.
