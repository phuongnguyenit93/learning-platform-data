# Coordinating Entrypoint, Command, and the Application for Proper Signal Forwarding in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Processes and Graceful Shutdown  
> **Lesson:** Coordinating Entrypoint, Command, and the Application for Proper Signal Forwarding

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `ENTRYPOINT` and `CMD` in a Dockerfile, `entrypoint` and `command` in Docker Compose, and how they interact when creating a process.
2. Distinguish **exec form**, **shell wrappers**, and cases where a shell is required; understand why `exec "$@"` matters when writing an entrypoint script.
3. Diagram the container process tree accurately and identify whether **PID 1 receiving signals from Docker** is the application, a shell, or an init process.
4. Describe the `docker compose stop` sequence: sending the stop signal, waiting for the grace period, and potentially forcing termination with `SIGKILL`.
5. Design an application to **stop accepting new work, finish in-flight work, close connections, and exit on time** after `SIGTERM`/`SIGINT`.
6. Distinguish how `init: true` assists with signal forwarding and zombie reaping versus the signal-forwarding responsibility of a custom shell wrapper.
7. Build a stack with a Python API, PostgreSQL, networks, volumes, secrets, and healthchecks to **verify that an in-flight HTTP request completes when the container stops**.
8. Diagnose timeouts expiring, truncated requests, exit code 137, or orphaned child processes; tune `stop_signal`/`stop_grace_period` based on evidence instead of blindly increasing timeouts.

## 1. Why Does a Container Receive a Stop Command Yet Fail to Shut Down Safely?

Suppose an API is handling a write request, a worker is processing a queue message, or PostgreSQL is flushing WAL. When deploying a new version, Compose must stop the old container to update the system.

Sometimes the application never receives `SIGTERM`, keeps working until the timeout expires, and is forcibly terminated. Possible consequences include:

- In-flight HTTP requests are dropped; clients see connection reset or timeout errors.
- Workers partially complete tasks without acknowledging them, causing duplicate execution.
- Files are partially written or export jobs remain incomplete.
- The database or queue stays up, while clients hold stale connections and have not reconnected.
- Every stop always takes roughly the full `stop_grace_period` even when actual work only needs a few seconds.

A common root cause lies not in Docker Compose itself, but in the **process tree**: Docker sends the signal to the main process/PID 1, but that process is a shell wrapper that does not forward the signal to the application.

### Examples of Two Process Trees

~~~text
Good design (exec):
PID 1  python -u /app/app.py
       └─ request-handling threads inside the Python process

Risky design (non-forwarding wrapper):
PID 1  /bin/sh /app/entrypoint.sh
       └─ PID 7  python -u /app/app.py
~~~

In the second tree, the shell may receive the signal while Python **never does** if the wrapper fails to forward it. `docker compose stop` does not automatically guarantee that every child process has completed its in-flight work.

**Quick rule of thumb:** Compose configures the command and signal; the entrypoint builds the process tree; **the application decides whether shutdown is truly graceful**.

## 2. Dockerfile `ENTRYPOINT` and `CMD` Serve Different Roles

A Dockerfile can declare:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py entrypoint.sh ./
RUN chmod 0755 /app/entrypoint.sh

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

Here:

- `ENTRYPOINT` defines the program **invoked first** when the container runs.
- `CMD` provides the **default command or arguments** used together with the entrypoint depending on how they are declared.
- When `entrypoint.sh` calls `exec "$@"`, it runs the arguments from `CMD`; the shell is **replaced** by the Python process.
- `python -u` runs Python with unbuffered stdout/stderr, which is usually desired when collecting container logs.

### 2.1. Image and Compose Combination Table

| Image Configuration | Compose Configuration | What Runs When Creating the Container |
| --- | --- | --- |
| `ENTRYPOINT ["/app/entrypoint.sh"]` | No `entrypoint` specified | Uses the image's entrypoint |
| `CMD ["python","-u","/app/app.py"]` | No `command` specified and entrypoint not overridden | Uses the image's default CMD |
| Image has a default CMD | `command: ["python","-u","/app/other.py"]` | Compose **overrides CMD** with the new command |
| Image has an ENTRYPOINT | `entrypoint: ["/app/alternate.sh"]` | Compose **overrides ENTRYPOINT** |
| Compose sets `entrypoint` to a non-`null` value | No `command` specified | Do not assume the image's default CMD still applies automatically; specify the command to run |
| Image has ENTRYPOINT and CMD | `entrypoint: ["/app/entrypoint.sh"]`, `command: ["python","-u","/app/app.py"]` | Both parts are explicitly supplied by Compose without relying on an omitted CMD |

Writing both `entrypoint` and `command` in Compose can feel redundant if the image already defines identical defaults. In **this lab**, doing so makes it easy to see clearly which part is the executable and which part is the arguments.

### 2.2. Distinguishing `null` from Empty

In Compose:

~~~yaml
services:
  app:
    image: example/app:tested
    entrypoint: null
    command: null
~~~

`null` means using the corresponding default from the image. By contrast:

~~~yaml
services:
  app:
    image: example/app:tested
    entrypoint: []
    command: []
~~~

uses an empty list to **clear** the corresponding default value. Similarly, an empty string can represent overriding to empty. The container may fail to start if, after overriding, no valid program remains to run.

Do not set `entrypoint: []`/`command: []` to "disable a wrapper" unless you have confirmed the replacement program and required arguments.

### 2.3. Inspecting the Effective Configuration

~~~bash
docker compose config
docker compose config --quiet
~~~

`config` shows how YAML has been normalized and interpolated by Compose. It **does not verify** that the application catches signals properly or drains requests. To verify runtime behavior, inspect the process tree and logs and test a real stop.

## 3. Exec Form, Shell Form, and Explicit Shell Invocation

### 3.1. Exec Form in a Dockerfile

Prefer:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
~~~

Here the Python executable runs directly; there is no unnecessary shell layer in front of the application.

When setup is required before launching the application:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

In that case, **the entrypoint script must be written properly**, especially the final line `exec "$@"`.

### 3.2. Shell Form in a Dockerfile

For example:

~~~dockerfile
ENTRYPOINT python -u /app/app.py
~~~

Shell form typically executes through a shell such as `/bin/sh -c` according to Dockerfile semantics. When the shell becomes PID 1, receiving and forwarding signals to the downstream program may not behave as expected.

This is why exec form is generally preferred for long-running services, especially when graceful shutdown is required.

### 3.3. A String `command` in Compose Does Not Automatically Imply a Shell Like Dockerfile `CMD` Shell Form

For example:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/app.py"]
~~~

List form explicitly separates the executable and arguments. If you need shell variable expansion, pipelines, or `&&` syntax, **invoke a shell explicitly**:

~~~yaml
services:
  app:
    image: alpine:3.21
    command:
      - /bin/sh
      - -c
      - 'echo "preparing"; exec sleep 3600'
~~~

`exec sleep 3600` replaces the shell with `sleep` once the setup step finishes. Without `exec`, depending on how the shell runs commands, an intermediate process may remain.

Do not rely on an assumption that "the shell will automatically optimize the last command into exec," because that behavior is not a reliable contract across shells and images.

### 3.4. Watch Out for the `$` Character in Compose

Compose interpolates `${VAR}` and `$VAR` expressions on the CLI side if they appear in YAML fields supporting interpolation. If you want **the shell inside the container** to expand the variable, use `$$` to retain a single `$`:

~~~yaml
services:
  app:
    image: alpine:3.21
    environment:
      APP_MODE: development
    command:
      - /bin/sh
      - -c
      - 'echo "APP_MODE=$$APP_MODE"; exec sleep 3600'
~~~

After Compose interpolation, the container shell receives `$APP_MODE`. This directly relates to **who performs variable substitution** and whether a shell wrapper exists at runtime.

## 4. Writing an Entrypoint Script So the Application Replaces the Shell

The best pattern for **a single main process**:

~~~sh
#!/bin/sh
set -eu

echo "entrypoint: validate configuration" >&2
test -n "${APP_CONFIG_READY:-ok}"

exec "$@"
~~~

Meaning:

1. `#!/bin/sh` specifies the interpreter explicitly.
2. `set -e` causes the script to exit when a command fails under shell rules; `-u` catches unset shell variables where applicable.
3. Setup/validation steps should be brief, fail clearly, and never print secrets.
4. `exec "$@"` replaces the shell process with the received executable and argument list, preserving argument boundaries even when arguments contain spaces.

The result after `exec` is that **no shell PID 1 remains in the middle**. Python or another application process receives stop signals directly (unless you intentionally enable an init process in front of it).

### Why Must `"$@"` Be Quoted?

In a POSIX shell, `"$@"` preserves each argument individually. If you use unquoted `exec $*` or `exec $@`, arguments containing spaces can split incorrectly, and dynamic parameters may undergo word splitting or alter how the program is invoked.

### What Should an Entrypoint Avoid?

- Omitting `exec` and starting the application as a child process without forwarding signals.
- Launching multiple background daemons with `&` without a supervision/reaping strategy.
- Printing the entire environment, tokens, or secret contents to stdout.
- Running `chown` over an entire host bind mount on every container startup.
- Waiting infinitely on dependencies in a startup script instead of letting the application manage retries.
- Using `tail -f /dev/null` just to keep the container alive after the service has actually died.

## 5. Where Do Signals Travel?

On Linux, Docker stops a container by sending the **configured stop signal** to the container's main process. By default this is usually `SIGTERM`, unless the image or service configuration specifies otherwise.

### 5.1. Basic Stop Sequence

~~~text
docker compose stop api
        │
        ▼
Docker Engine sends stop signal to PID 1
        │
        ▼
Application is notified to stop accepting new work
        │
        ▼
Application waits for in-flight work + closes resources
        │
        ├─ Exits before deadline → container stops normally
        │
        └─ Fails to exit in time → Engine may send SIGKILL
~~~

With Linux containers, `SIGKILL` cannot be caught, ignored, or handled by a shutdown hook. Therefore, after the grace period expires, you cannot rely on a `finally` block or handler to finish work.

### 5.2. Common Signals

| Signal | Common Purpose | Things to Note |
| --- | --- | --- |
| `SIGTERM` | Requests an orderly process termination | Application must register a handler or rely on appropriate runtime handling |
| `SIGINT` | Ctrl+C-style interrupt | Can be used as a stop signal if the application is designed for it |
| `SIGQUIT` | Used by some runtimes to stop or dump diagnostics | Exact meaning depends on the application |
| `SIGHUP` | Used by some daemons to reload configuration | Not a graceful stop by default |
| `SIGKILL` | Forces process termination | **Cannot be caught, cannot drain** |
| `SIGCHLD` | Notifies that a child process has exited | PID 1/supervisor must reap zombies when child processes exist |

Do not apply this signal table directly to Windows containers as an equivalent contract; signal and shutdown behavior on Windows runtimes differs from Linux.

### 5.3. PID 1 Peculiarities on Linux

PID 1 in a PID namespace has special responsibility for reaping child processes, and certain signals have a **default disposition** that does not terminate PID 1 the way it would a normal process if the application has not registered a handler. Thus, running an application as PID 1 **without handling `SIGTERM`** can also cause slow stops or kills after timeout.

Do both:

1. Ensure signals reach the application using exec form, `exec "$@"`, or a properly forwarding supervisor.
2. Ensure the application actually **handles the signal**, drains work, and exits.

A "clean" process tree is necessary, but **not sufficient**, for graceful shutdown.

## 6. `stop_signal` and `stop_grace_period` in Docker Compose

~~~yaml
services:
  api:
    image: example/api:tested
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

- `stop_signal`: the signal Compose specifies to request the container to stop, if supported by the runtime.
- `stop_grace_period`: the time allowed for the container to handle the stop request before forced termination.
- `20s` is an example that must be chosen based on **request processing time and operational goals**, not as a universal optimal default.
- If omitted, Compose typically uses a default grace period of around **10 seconds** in standard Linux environments; exact behavior and defaults should be checked against your CLI/Engine version.

A Dockerfile can include a `STOPSIGNAL` instruction; Compose `stop_signal` configures it at the service level when an override is needed. Do not switch to `SIGKILL` to "stop fast," because that bypasses graceful shutdown altogether.

### 6.1. Stop Command and Timeout

~~~bash
docker compose stop api
docker compose stop -t 20 api
~~~

`-t`/`--timeout` provides a wait duration for the stop operation as supported by the Compose CLI. Use it to test with explicit limits, but do not treat increasing the timeout as a fix for broken signal forwarding.

### 6.2. Easily Confused Commands

| Command | Core Behavior | Relation to Graceful Shutdown |
| --- | --- | --- |
| `docker compose stop api` | Requests stopping the service container without removing it | Sends stop signal and waits for grace period |
| `docker compose start api` | Starts a stopped container again | Does not replace applying a new image configuration |
| `docker compose restart api` | Stops then starts the existing container | Has a stop phase; does not guarantee applying YAML edits |
| `docker compose up -d` | Creates/starts/recreates when config or image changes | May stop the old container before recreating |
| `docker compose up -d --force-recreate` | Forces container replacement | Requires graceful shutdown to minimize disruption |
| `docker compose down` | Stops then removes project-managed containers/networks | Has a stop phase; named volumes are usually kept |
| `docker compose kill api` | Sends a forced signal (usually SIGKILL by default) | **Do not use expecting the app to drain** |

`docker compose kill` is suitable for certain emergencies or intentional diagnostics, not as a replacement for `stop` in safe deployment workflows.

### 6.3. `restart` Does Not Fix a Broken Signal Path

~~~yaml
restart: unless-stopped
~~~

A restart policy helps Docker decide whether to restart a container after its process exits. It **does not make a shell wrapper forward `SIGTERM`**, does not guarantee in-flight requests finish, and does not fix a hung shutdown handler.

Similarly, `healthcheck.retries` and `depends_on.condition: service_healthy` address health checking and startup ordering, **not** the delivery path of `SIGTERM` during shutdown.

## 7. What Must an Application Do to Shut Down Safely?

A proper shutdown usually has these phases:

~~~text
RUNNING (accepting new requests/jobs)
       │ receives SIGTERM
       ▼
DRAINING (no new work; continue accepted work)
       │
       ▼
CLEANUP (flush/commit, release leases, close connections)
       │
       ▼
EXIT (before stop_grace_period)
~~~

### 7.1. HTTP API

- Mark the service as **no longer ready to accept new requests** via the application/proxy mechanism.
- Stop accepting connections or reject new work with an appropriate status.
- Wait for in-flight requests to finish up to a **deadline**.
- Flush logs/traces and close connection pools where appropriate.
- Exit with a code reflecting the outcome without relying on SIGKILL.

Long-running requests need a dedicated policy: controlled cancellation, returning a retryable response, or offloading work to an idempotent job. You cannot guarantee completing unbounded requests inside a finite shutdown window.

### 7.2. Queue Worker

- Stop **fetching/claiming** new messages.
- Complete or checkpoint already-claimed tasks if time remains.
- Acknowledge (ack) the message **after** business changes have committed successfully per queue semantics.
- If unable to finish, let lease/visibility timeouts or retries handle redelivery; ensure idempotency to avoid duplicate side effects.
- Close consumers/connections after handling current obligations.

If a worker is killed mid-processing, the task may be redelivered. Thus **graceful shutdown reduces risk, while idempotency remains mandatory** under at-least-once delivery.

### 7.3. Database

PostgreSQL has its own shutdown sequence and data consistency mechanisms. Never terminate a database with `SIGKILL` simply to deploy faster. In environments with important data:

- Use supported images/binaries and mount the data directory properly.
- Grant sufficient stop grace time for workload needs and inspect logs.
- Ensure backup/restore and migration procedures before upgrading versions.
- Do not remove named volumes with `down -v` when you only intend to restart services.

### 7.4. Waiting on Dependencies at Shutdown Time

An API may need to write final state to the DB. In Compose, `depends_on` helps order creation and teardown along the dependency graph, but **does not replace** application-level coordination between services, especially if the DB has already disconnected or another project manages the dependency.

Good designs tolerate downstream/upstream disconnects at any time, not only during a carefully orchestrated `docker compose down`.

## 8. Complex Shell Wrappers and the Role of `init: true`

### 8.1. Anti-pattern: Shell Runs Child and Waits Without Forwarding

~~~sh
#!/bin/sh
python -u /app/app.py &
wait
~~~

The resulting process tree may look like:

~~~text
PID 1 /bin/sh /app/bad-entrypoint.sh
  └─ PID 7 python -u /app/app.py
~~~

When Docker sends `SIGTERM` to PID 1, the shell has no handler to actively forward that signal to Python. Depending on the shell and runtime, Python may keep running until Docker forcibly kills the process group.

**Missing `exec` is a red flag worth inspecting**, though you should not conclude that every non-`exec` wrapper is broken: a wrapper can be written correctly with signal traps, forwarding, waiting, and reaping.

### 8.2. When You Must Manage a Child Process

A minimal illustration of explicit signal forwarding:

~~~sh
#!/bin/sh

python -u /app/app.py &
child=$!

forward_term() {
    trap - TERM INT
    kill -TERM "$child" 2>/dev/null || true
}

trap forward_term TERM INT

wait "$child"
status=$?

# If wait is interrupted by a signal, wait for the child to stop before the shell exits.
wait "$child" 2>/dev/null || true
exit "$status"
~~~

This pattern illustrates that **the wrapper has explicit responsibility for its child**, not a complete production supervisor. It does not handle every scenario involving multiple grandchildren, process groups, drain deadlines, races, or other signal-forwarding requirements. When there is only one main process, `exec "$@"` is usually **simpler and safer**.

When you genuinely have multiple processes, use an init/supervisor designed for signal forwarding and zombie reaping; do not chain multiple background jobs with `&` hoping `wait` covers all cases.

### 8.3. `init: true` in Compose

~~~yaml
services:
  app:
    image: example/app:tested
    init: true
~~~

Where supported by Docker Engine/Compose, `init: true` inserts a minimal init process ahead of the main program to **forward signals and reap child processes**. This helps when an application spawns multiple child processes or runs tools that fork subprocesses.

However:

- The init process can only forward signals along the processes/mechanisms it manages.
- If the program immediately beneath init is a shell wrapper that fails to **forward** `SIGTERM` to its child Python process, adding init does not automatically ensure Python is notified.
- Init does not implement HTTP draining, queue acking, or connection-pool closing; the application must still handle those.
- Do not confuse `init: true` with a security setting or network segmentation.

**Recommended order:** avoid unnecessary wrappers → use exec form/`exec "$@"` → install signal handlers in the application → add `init: true` only when process-tree/reaping needs warrant it.

## 9. Practice: A Stack with a Signal-Handling Python API and PostgreSQL

This lab is designed to be verified using **an in-flight HTTP request** rather than observing only container exit codes.

- `api`: Python HTTP server using the standard library, with `/live`, `/ready`, and `/work`.
- `db`: PostgreSQL with a healthcheck, named volume, internal network, and password from a secret file.
- `api/entrypoint.sh`: basic startup step followed by `exec "$@"`.
- `stop_grace_period: 20s`: allows the 8-second demo request to finish upon receiving `SIGTERM`.

Environment: Docker Engine running Linux containers, Docker Compose plugin. Shell commands should be adapted to Bash/Zsh or PowerShell syntax; do not run the demo verbatim on Windows containers.

### 9.1. Directory Structure

~~~text
graceful-shutdown-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── entrypoint.sh
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Create directories on Bash/Zsh:

~~~bash
mkdir -p graceful-shutdown-lab/api graceful-shutdown-lab/secrets
cd graceful-shutdown-lab
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force graceful-shutdown-lab\api | Out-Null
New-Item -ItemType Directory -Force graceful-shutdown-lab\secrets | Out-Null
Set-Location graceful-shutdown-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore`:

~~~gitignore
secrets/
.env
~~~

The password is only for local lab use. Never place real secrets in repositories, logs, or image build contexts.

### 9.2. `api/entrypoint.sh`

~~~sh
#!/bin/sh
set -eu

echo "entrypoint: starting application" >&2
exec "$@"
~~~

Save the file with **LF line endings**. In Windows editors, saving shell scripts with CRLF can cause `/bin/sh^M: bad interpreter` or broken execution if the shebang is affected. The Dockerfile in the next step sets the executable bit.

### 9.3. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py entrypoint.sh ./
RUN chmod 0755 /app/entrypoint.sh

USER 10001:10001
EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

Points to verify:

- `ENTRYPOINT` is in exec form.
- `CMD` passes the default program/arguments without accidentally placing a shell in between.
- `entrypoint.sh` runs `exec "$@"`, so once startup finishes, Python replaces the shell and becomes the container's main process.
- `USER 10001:10001` runs without root. The lab does not write into the code directory, so the numeric user does not need to `chown` a bind mount.

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

### 9.4. `api/app.py` — Catching `SIGTERM`, Stopping New Work, and Waiting for In-Flight Requests

~~~python
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
WORK_SECONDS = float(os.getenv("WORK_SECONDS", "8"))

stopping = threading.Event()
received = {"signal": None}


def on_signal(signum, _frame):
    received["signal"] = signal.Signals(signum).name
    stopping.set()


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.0):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.reply(200 if not stopping.is_set() else 503, "live")
        elif self.path == "/ready":
            ready = not stopping.is_set() and db_tcp_ready()
            self.reply(200 if ready else 503, f"ready={ready}")
        elif self.path == "/work":
            if stopping.is_set():
                self.reply(503, "shutting down: no new work")
                return
            print("work: started", flush=True)
            time.sleep(WORK_SECONDS)
            self.reply(200, "work: finished")
            print("work: completed", flush=True)
        else:
            self.reply(404, "not found")


class GracefulServer(ThreadingHTTPServer):
    # Track and wait for request threads when server_close() is called.
    daemon_threads = False
    block_on_close = True


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    server = GracefulServer(("0.0.0.0", 8000), Handler)
    serving = threading.Thread(
        target=server.serve_forever,
        name="http-serving",
        daemon=True,
    )
    serving.start()
    print(f"api: ready pid={os.getpid()}", flush=True)

    stopping.wait()
    print(f"api: received {received['signal']}; draining", flush=True)

    # shutdown() is called from a different thread than serve_forever().
    server.shutdown()
    # Wait for running non-daemon request threads to finish.
    server.server_close()
    serving.join(timeout=2)
    print("api: graceful shutdown complete", flush=True)
~~~

**How it works:**

1. Python registers `SIGTERM` and `SIGINT` handlers on the main thread.
2. The HTTP server runs `serve_forever` in a separate thread.
3. When a signal arrives, the handler simply sets an event; the main thread begins shutdown.
4. `/work` rejects new work if the stop flag is set, while already-running requests continue executing in their request threads.
5. `server.shutdown()` stops the accept loop; `server.server_close()` waits for non-daemon request threads to finish per `ThreadingMixIn` settings.
6. After requests finish, the process prints `graceful shutdown complete` and exits.

**Important technical detail:** calling `server.shutdown()` from **the same thread running `serve_forever()`** can deadlock. The example separates the two threads to avoid that situation.

**Demo limitation:** `/work` only sleeps to simulate ongoing work and does not write to the database. The demo proves signal delivery and waiting on an in-flight HTTP request, not SQL transaction durability, distributed transactions, or queue persistence.

### 9.5. `compose.yaml`

~~~yaml
name: graceful_shutdown_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    stop_grace_period: 30s
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: graceful-shutdown-api:dev
    entrypoint: ["/app/entrypoint.sh"]
    command: ["python", "-u", "/app/app.py"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      WORK_SECONDS: "8"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    ports:
      - "127.0.0.1:${API_PORT:-8086}:8000"
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

networks:
  backend: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Why does this file specify both `entrypoint` and `command`?** The Dockerfile already sets matching defaults, but here we write them explicitly in Compose to study how they interact and how Compose overrides them. In real production stacks, you can omit those two lines and rely on the image defaults if no changes are needed.

### 9.6. Inspect Configuration and Start Up

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

Wait for DB/API to become healthy. If your CLI supports `--wait`:

~~~bash
docker compose up -d --wait
~~~

Otherwise, check `docker compose ps` and logs until the probes succeed. `up -d` alone does not guarantee everything is ready the instant the command returns.

From the host machine:

~~~bash
curl -fsS http://127.0.0.1:8086/live
curl -fsS http://127.0.0.1:8086/ready
~~~

In PowerShell you can run:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/live
Invoke-RestMethod http://127.0.0.1:8086/ready
~~~

If using a different `API_PORT` than 8086, substitute the corresponding port. `/ready` only performs a TCP check to PostgreSQL; it does not test DB authentication or SQL execution.

### 9.7. Inspect the Actual PID 1

~~~bash
docker compose top api
docker compose ps -q api
~~~

Depending on the Engine and `top` formatting, you will see the API's Python process. To read PID 1's command line directly inside the Linux container:

~~~bash
docker compose exec api sh -c 'tr "\000" " " < /proc/1/cmdline; echo'
~~~

Expected output looks like `python -u /app/app.py`, not a `/bin/sh /app/entrypoint.sh` shell sitting in front of the application. Cross-check the container creation config:

~~~bash
docker compose ps -q api
~~~

Replace `API_CID` with the actual ID:

~~~bash
docker inspect API_CID --format '{{json .Config.Entrypoint}}'
docker inspect API_CID --format '{{json .Config.Cmd}}'
docker inspect API_CID --format '{{.State.Pid}}'
~~~

`.State.Pid` is the PID observed by Docker Engine in the host/runtime namespace, not necessarily the PID displayed **inside the container**.

## 10. Main Test: Stopping the Container While an HTTP Request Is Running

Goal: trigger an ~**8-second** `/work` request, ask Compose to stop the API after **2 seconds**, and verify that:

- The API receives `SIGTERM`.
- The API does not start processing new work after draining begins.
- The in-flight request still returns its response.
- The API finishes shutting down **before the 20-second deadline**.

### 10.1. Bash/Zsh — Run Request in Background Then Call `stop`

Open a terminal in the lab directory with the API running. Run:

~~~bash
curl -fsS http://127.0.0.1:8086/work > /tmp/graceful-response.txt &
curl_pid=$!

sleep 2
docker compose stop -t 20 api

wait "$curl_pid"
curl_rc=$?
printf "curl exit=%s\n" "$curl_rc"
cat /tmp/graceful-response.txt

docker compose logs --timestamps --tail=60 api
~~~

Explanation:

1. `curl` sends a request to the API and waits for the result in the background.
2. `sleep 2` gives the request time to start; usually sufficient in a local lab, though not a strict synchronization mechanism.
3. `docker compose stop -t 20 api` requests shutdown while the request is still being processed.
4. `wait` reads `curl`'s exit status; if the full response was received, expect exit 0.
5. API logs confirm the sequence `work: started` → signal received → `work: completed` → `graceful shutdown complete`.

If `curl` did not connect before `stop` or the network was delayed, the test timing may miss. Repeat and check the `work: started` log line to confirm the request actually entered the application before stopping.

### 10.2. PowerShell — Two Terminals for Observation

In **Terminal 1**:

~~~powershell
Invoke-WebRequest http://127.0.0.1:8086/work
~~~

As soon as the request has started, in **Terminal 2** (inside the lab directory):

~~~powershell
docker compose stop -t 20 api
docker compose logs --timestamps --tail=60 api
~~~

If run early enough, Terminal 1 receives the `work: finished` response even though the API has already received the stop request. Using two terminals avoids relying on background job syntax and output path differences across shells.

### 10.3. Expected Logs

Example sequence (exact timestamps vary by machine):

~~~text
api: ready pid=1
work: started
api: received SIGTERM; draining
work: completed
api: graceful shutdown complete
~~~

Not every line will be adjacent in time. The critical milestone is that **the signal arrived before the request completed, and the request completed before the application exited**.

### 10.4. Inspect the Stopped Container

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=100 api
~~~

Be careful not to look only at the exit code. `docker compose stop` can show the container stopped even if the application was **terminated by `SIGKILL` after the grace period**. To confirm graceful shutdown, look for completion logs, a successful request, and appropriate stop timing.

To start the API again after the test:

~~~bash
docker compose start api
docker compose ps
~~~

`start` reuses the existing container; if you **edited YAML or the Dockerfile**, you must use `up -d --build` or an appropriate update workflow to apply the new configuration or image.

## 11. Intentionally Creating a Broken Wrapper and Observing Symptoms

Perform this experiment only in the lab, never in an environment handling real requests or real data.

### 11.1. Override File `compose.bad.yaml`

Create a separate file in the lab directory:

~~~yaml
services:
  api:
    entrypoint:
      - /bin/sh
      - -c
      - "python -u /app/app.py & wait"
    command: []
~~~

Here PID 1 is a shell running Python in the background and waiting, **with no logic to forward `SIGTERM` to the child**. Setting `command: []` prevents the service's default command from altering the expected arguments in the experiment.

Start the container using both files explicitly:

~~~bash
docker compose -f compose.yaml -f compose.bad.yaml config --quiet
docker compose -f compose.yaml -f compose.bad.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad.yaml top api
~~~

### 11.2. Test Stopping with a Short Timeout

While the API is running, run:

~~~bash
docker compose -f compose.yaml -f compose.bad.yaml stop -t 5 api
docker compose -f compose.yaml -f compose.bad.yaml logs --timestamps --tail=60 api
~~~

A common outcome is that the Python application **does not print `api: received SIGTERM`**, the shell stays up or fails to forward, and Docker has to terminate it when the timeout expires. Specifics can vary by shell and Engine; **do not rely on stop duration alone** as proof—compare PID/process tree and logs instead.

### 11.3. Restore the Proper Entrypoint

Use only the main Compose file, without the override:

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml top api
docker compose -f compose.yaml stop -t 20 api
docker compose -f compose.yaml logs --timestamps --tail=60 api
~~~

The effective configuration restores `/app/entrypoint.sh` and `exec "$@"`. Python should now receive `SIGTERM` and log shutdown completion.

**Do not conclude "Compose is buggy"** during the broken-wrapper demo: Compose invoked the exact entrypoint you configured; the wrapper itself failed to deliver the signal to its child.

## 12. When the Grace Period Is Shorter Than In-Flight Work

Suppose `/work` takes 8 seconds, yet you stop with:

~~~bash
docker compose stop -t 2 api
~~~

If a request is in flight, the API may be forcibly terminated before completion; `curl` may error or receive an incomplete body, and `graceful shutdown complete` may never appear in the logs.

This proves another principle: **delivering the signal properly is not enough; the application also needs a feasible deadline**.

### 12.1. Choosing Stop Durations Based on Data

Suppose a web application has:

- p99 request latency around 3 seconds.
- Some jobs lasting 8–12 seconds.
- Connection closing taking around 1 second.
- Real-environment variance in signal/drain latency.

A 20-second grace period **might** be reasonable for a demo, but production requires measurements under real load, a strategy to stop accepting new requests, and an appropriate safety margin. Never raise it to 300 seconds simply because a broken signal-forwarding bug exists.

If tasks can run for hours, the container should not wait indefinitely: move to a queue/job design with checkpoints and idempotency, pause/drain mechanisms, and appropriate orchestration.

### 12.2. Why Exit Code 137 Does Not Always Prove OOM

On Linux, exit code 137 is commonly associated with a process killed by `SIGKILL`. However, `SIGKILL` can come from **exceeding the stop timeout**, an explicit kill command, or the OOM killer.

When encountering code 137, also check:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
~~~

And inspect the container by ID:

~~~bash
docker inspect API_CID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} status={{.State.Status}}'
~~~

`OOMKilled=true` is a signal to investigate memory pressure. `ExitCode=137` **by itself** is not enough to blame OOM.

### 12.3. Do Not Use `SIGKILL` to Measure Graceful Shutdown

`docker compose kill api` and `docker compose stop api` are not equivalent. If you deliberately send `SIGKILL`, the application gets no chance to run its signal handler. A test showing "the app didn't log shutdown when I sent `SIGKILL`" **does not prove the entrypoint is broken**.

## 13. Healthchecks and Readiness During the Stop Window

A healthcheck answers whether the service passes probes; **it does not turn a container into a reverse proxy that stops accepting new connections**.

In the lab:

- `/live` returns 200 while the app is running; after receiving the signal, it returns 503 if a new request arrives before the server closes its listener.
- `/ready` returns 200 when not shutting down and a TCP connection to PostgreSQL succeeds; if draining or the DB is temporarily unreachable, it returns 503.
- The API's `healthcheck` calls `/live`. During shutdown, health status may flip or not update in time depending on timing; Docker does not use it in place of signal forwarding.

### 13.1. `depends_on` Helps Startup, Not Signal Handling

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

This declaration tells Compose to wait for the DB to pass its healthcheck when starting the API. If PostgreSQL stops at runtime, the API remains responsible for handling lost connections.

Likewise, during shutdown, do not assume `depends_on` automatically drains HTTP requests or acks queues. A service may depend on the DB to finish a request, so shutdown planning must account for **both dependency availability** and the application's ability to finish work.

### 13.2. When Deployed Behind a Proxy/Load Balancer

In systems with a proxy or another orchestrator, a safe workflow typically includes:

1. Marking the instance not ready.
2. Stopping new requests from routing to the instance.
3. Letting in-flight requests complete within the grace window.
4. Sending/leveraging the stop signal and waiting for the process to exit.
5. Forcing termination if the deadline passes, while recording work that must be recovered.

Local Docker Compose does not provide full load-balancer traffic draining out of the box. Do not treat a healthcheck as a substitute for properly configuring a proxy or ingress.

## 14. Symptom-Based Troubleshooting: Command, PID 1, or Handler?

| Symptom | Causes to Check | How to Verify |
| --- | --- | --- |
| API does not receive `SIGTERM` | Shell wrapper missing `exec` or forwarding | `docker compose top`, `/proc/1/cmdline`, entrypoint script |
| Stop always takes roughly the full grace period | PID 1 ignores signals or handler hangs | Log timeline and signal test in lab |
| Requests dropped on stop | Grace period too short, app does not drain, or proxy keeps routing | Request start/finish logs, HTTP status, timeouts |
| `entrypoint: [...]` runs differently from image default | Compose overrides ENTRYPOINT; image default CMD may be ignored | `docker compose config`, `docker inspect .Config.Entrypoint/.Config.Cmd` |
| `command` contains `&&` and does not run as expected | Shell not invoked explicitly in Compose | Use `["/bin/sh","-c","..."]`, with `exec` on the last command where appropriate |
| `exec: not found` or `permission denied` | Script not executable, wrong shebang/CRLF | Dockerfile `chmod`, LF line endings, path, and interpreter |
| Python prints `SIGTERM` but does not exit | Shutdown deadlock, child threads, or blocking I/O | Thread dumps/logs, timeouts, `server.shutdown` on a separate thread |
| Shutdown log present, unexpected exit code | Unhandled exception during cleanup or child failure | Logs and `ExitCode` |
| PID 1 is right yet requests still drop | App fails to stop accepting new work or does not wait for in-flight | Trace request lifecycle |
| Zombie processes appear | PID 1 does not reap children or complex process tree | `docker compose top`, consider `init: true`/supervisor |
| Added `init: true` yet Python still misses signal | Init forwards to shell, shell fails to forward to child | Inspect chain and fix wrapper |
| Container killed, exit 137 | Grace window expired, manual kill, or OOM | Stop timeline, `OOMKilled`, memory metrics |
| Healthcheck healthy yet graceful stop fails | Healthcheck does not test signal/drain behavior | Run real in-flight + stop test |
| `docker compose restart` ignores YAML edits | Restarts existing container instead of recreating with new config | Use `up -d` or `up --force-recreate` intentionally |
| DB data vanishes after cleanup | Used `down -v` or changed volume/project | `docker volume ls/inspect`, project name |
| Signals work locally but fail in CI | Different base image/shell, PID 1, platform, or CI timeout | Record Compose/Engine versions, inspect process tree, logs |

### Recommended Diagnostic Order

~~~text
1. Confirm the Docker context and target service/container
                         │
                         ▼
2. docker compose config + inspect ENTRYPOINT/CMD
                         │
                         ▼
3. docker compose top + /proc/1/cmdline
                         │
                         ▼
4. Trigger stop via Compose, inspect timestamped logs
                         │
                         ▼
5. If signal not received: check shell/exec/init chain
                         │
                         ▼
6. If received: inspect draining, child threads, timeouts, cleanup
                         │
                         ▼
7. If SIGKILLed: compare grace period, exit code, OOM
                         │
                         ▼
8. Fix root cause, retest with active request and clear deadline
~~~

Change one variable at a time. Changing entrypoint, command, grace period, and runtime version simultaneously makes it hard to tell what actually fixed the issue.

## 15. Architectural Mistakes That Undermine Graceful Shutdown

### 15.1. Running Multiple Daemons in One Container

For instance, a shell launching a web server, scheduler, and queue consumer with `&`. At shutdown, who will:

- Forward `SIGTERM` to all three?
- Wait in the proper order?
- Stop the scheduler from spawning new jobs?
- Reap children and collect exit codes?
- Ensure no child process outlives the container?

Whenever possible, split them into **separate Compose services** for API, worker, and scheduler; each service gets a clear main process and its own policies, healthcheck, and stop grace period. If multiple processes in one container are unavoidable, use a proper supervisor.

### 15.2. Stopping HTTP Requests While Still Pulling Queue Work

A worker might catch `SIGTERM` and stop HTTP endpoints while still consuming messages from a queue. When the deadline hits, new tasks are killed mid-flight. Shutdown must **close new-work intake at every real source** (consumers, pollers, schedulers), not just toggle an unused flag.

### 15.3. Calling External APIs During Shutdown Without Timeouts

A cleanup handler making an unbounded network call to report final status can hang. When the grace period expires, Docker sends `SIGKILL`, aborting the rest of cleanup. Set per-I/O timeouts and an overall deadline.

### 15.4. Non-Idempotent Writes

When a client disconnects during shutdown, it may retry the request. If the server already committed before the response reached the client, retries can create duplicate records. Beyond graceful stop, applications need transactions, idempotency keys, and reconciliation.

### 15.5. Tuning Timeouts Instead of Fixing the Signal Chain

An app needs only 3 seconds to close resources, yet `docker compose stop` always waits the full 20 seconds. Raising `stop_grace_period` to 120 seconds only slows down deployments. First verify **whether Python/Node/Java actually receives `SIGTERM`**, whether wrappers use `exec`, and whether handlers deadlock.

## 16. Reproducing in CI and Integration Testing

A pipeline can test graceful shutdown as an application **contract**, rather than only checking that `docker compose up` succeeds.

### 16.1. Recommended Test Suite

1. Build the target image/architecture and validate Compose config.
2. Start PostgreSQL and the API, waiting for healthchecks.
3. Trigger `/work` in the background and confirm the request has started.
4. Send `docker compose stop -t ... api`.
5. Confirm the request succeeds and `graceful shutdown complete` appears in logs.
6. Confirm the container stopped before the deadline without unexpected kills.
7. Start the API again and verify `/ready` and serving capability.
8. If testing anti-patterns, run them in an isolated project/job so other tests are unaffected.
9. Collect logs and sanitized configuration on failure.
10. Tear down project containers/networks without **deleting important data named volumes**.

### 16.2. Avoid Sharing Host Ports Across Jobs

If multiple jobs run on the same Docker Engine, give each project a unique name (for example `-p graceful_ci_42`) and non-overlapping host ports. Different project names **do not automatically isolate host port 8086**.

An alternative is running the test client inside the same Compose network and calling `http://api:8000` over Docker DNS without publishing a host port when unnecessary. That keeps CI jobs better isolated and less dependent on firewall or host networking behavior.

### 16.3. Limitations of the Demo Test

- Running `curl` from the host can be affected by runner load or networking; log `work: started` to be sure the request entered the app.
- An 8-second test with a 20-second grace period verifies only that scenario; it does not prove all production requests drain cleanly.
- Healthcheck and `depends_on` outcomes show only check results; they do not replace real integration tests.
- If CI's overall timeout is shorter than the stop test window, CI may kill the job before Docker does; account for **deadlines across all layers**.
- On Windows containers or non-Linux runtimes, design signal/shutdown tests according to platform mechanics.

## 17. Pre-Deployment Review Checklist

| Question | Evidence Required |
| --- | --- |
| What is ENTRYPOINT? | Dockerfile and `docker inspect .Config.Entrypoint` |
| What arguments does CMD/command pass? | Compose `command`, inspect `.Config.Cmd` |
| Is there a shell wrapper? | `docker compose top`, `/proc/1/cmdline` |
| If there is a wrapper, does it use `exec "$@"` or forward properly? | Script contents, signal reception test |
| Does PID 1 reap children? | Process tree, init/supervisor if needed |
| Which signals does the application catch? | Signal handlers in code/runtime |
| Does `stop_signal` match? | Compose config and logs |
| Is `stop_grace_period` sufficient for the workload? | p95/p99 request/job durations + cleanup |
| On SIGTERM, does the app stop accepting new work? | Request/queue test inside the draining window |
| Does the app wait for in-flight work and close resources? | Request-finish and shutdown-complete logs |
| What happens when the deadline expires? | Bounded test and recovery scenario |
| Does the healthcheck reflect readiness properly? | Health endpoint and dependency test |
| Are client/worker retries safe? | Timeouts, backoff, idempotency |
| Are named volumes/secrets preserved safely? | Mounts, volume ownership, avoiding reckless `down -v` |
| Are emergency stop procedures documented? | Difference between `stop` and `kill` |
| Does CI test real shutdown behavior? | Timestamped logs, request results, deadlines |
| Can failures be traced without leaking secrets? | Selective logging, secret masking |

## 18. Self-Check Questions and Exercises

**Exercise 1 — Reading a Dockerfile.** With `ENTRYPOINT ["/app/entrypoint.sh"]` and `CMD ["python","-u","/app/app.py"]`, what arguments does the entrypoint script receive? Which line turns Python into the main process?

**Exercise 2 — Compose Override.** An image has a default CMD, yet Compose declares `entrypoint: ["/app/other.sh"]` without specifying `command`. Why should you not assume the image's default CMD still runs? Write an explicit `command` declaration.

**Exercise 3 — Exec vs. Shell.** Compare `ENTRYPOINT ["python", "app.py"]` with `ENTRYPOINT python app.py`. Which case adds a shell, and how does it affect signal forwarding?

**Exercise 4 — PID 1.** A container has `/bin/sh` as PID 1 and Python as its child. Whom does `docker compose stop` signal first? What must the shell do so Python knows to stop?

**Exercise 5 — Comparing Commands.** Compare `stop`, `restart`, `down`, and `kill`. Which command is appropriate for testing graceful shutdown? Which denies the app a chance to handle `SIGKILL`?

**Exercise 6 — Time Budget.** An API has an 8-second request in flight and receives `SIGTERM` after 2 seconds. With a 20-second stop grace period, what outcome is expected? With only 2 seconds, what can happen?

**Exercise 7 — Main Lab.** Build the stack from Section 9, observe PID 1, trigger `/work`, run `docker compose stop -t 20 api`, and trace the logs showing `SIGTERM` received, request completion, and shutdown completion in order.

**Exercise 8 — Broken Wrapper.** Apply the `compose.bad.yaml` override from Section 11. Compare its process tree and shutdown logs against an entrypoint using `exec "$@"`. Why does increasing the grace period not fix the root cause?

**Exercise 9 — `init: true`.** Why is an init process useful when a container spawns multiple child processes? Why does simply setting `init: true` not make a non-forwarding shell wrapper forward signals to Python?

**Exercise 10 — Graceful HTTP.** Outline the four steps an application must perform upon receiving `SIGTERM`: stop accepting new requests, wait for in-flight work, release resources, and exit. Which of these cannot be written automatically by Compose?

**Exercise 11 — Queue Consumer.** A worker is stopped while processing a message. Why should you not ack before committing? Why is idempotency still required even with graceful shutdown?

**Exercise 12 — SQL and Secrets.** A DB uses `POSTGRES_PASSWORD_FILE` and a named volume. Does graceful API shutdown guarantee a distributed transaction always completes? What mechanisms are needed at the data layer?

**Exercise 13 — Exit 137.** A container reports `ExitCode=137` after deployment. Name at least three hypotheses and the evidence needed to distinguish stop grace expiration, manual kill, and OOM.

**Exercise 14 — Shell Variables.** In Compose, why must you write `$$APP_MODE` if you want the container shell to expand the variable? Write an example `command` using `/bin/sh -c` and `exec` in the right place.

**Exercise 15 — Deadlock.** In a Python HTTP server, why should you not call `server.shutdown()` from the same thread running `serve_forever()`? How does the lab separate the threads?

**Exercise 16 — Optimizing Deployment.** An API needs up to 30 seconds to drain, while CI has a 10-second stop timeout. Identify the timeout layers that need adjustment and how to verify against real requests rather than changing one number blindly.

**Exercise 17 — Process Tree Review.** A container launches a web server, scheduler, and queue worker using three `&` commands in its entrypoint. Propose how to split services or use a supervisor; list risks regarding zombies, signal forwarding, and shutdown ordering.

**Exercise 18 — Diagnostics.** When `docker compose stop` takes the full 20 seconds and logs no "received SIGTERM" line, outline an investigation plan starting from `config`, `inspect Entrypoint/Cmd`, `top`, and `/proc/1/cmdline` down to the wrapper and application.

**Completion criteria:** You can accurately explain `ENTRYPOINT`/`CMD` and Compose overrides, identify the process receiving signals, write an entrypoint with `exec "$@"`, implement signal handlers and draining in the application, and **prove via logs and live requests** that `stop` completes within the grace period without requiring `SIGKILL`.

## Conclusion

For Docker Compose to stop services safely, three layers must align: **Compose selects `entrypoint`/`command` and emits the stop signal**, **the entrypoint/script structures the process tree and delivers signals properly**, and **the application performs draining, cleanup, and exits before the deadline**. For a single main process, exec form paired with `exec "$@"` eliminates the risk of a shell holding PID 1 without forwarding. `stop_signal` and `stop_grace_period` give the application a chance to stop cleanly, but cannot rescue a hung handler or finish in-flight requests if the window is too short. In multi-container stacks with databases, volumes, secrets, networks, and healthchecks, **verify PID 1, timestamped logs, in-flight request status, and exit codes** before tuning timeouts or restart policies. Doing so makes deployments, integration tests, and troubleshooting observable, bounded, and reproducible.
