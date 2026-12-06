# Using `events` and Process Info to Analyze Container Lifecycle

## Goals and Context

In the **Observability and Diagnostics** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we use Docker Compose to declare, run, and troubleshoot multi-container applications: API services, databases, caches, networks, volumes, environment variables, healthchecks, and dependencies. When an API suddenly stops responding or a container disappears and reappears, looking at `docker compose ps` at a single instant is rarely enough to know **what actually happened**.

A deployment can involve several distinct kinds of transitions:

- A container is **created** and **started** for the first time.
- The main process receives `SIGTERM`, exits cleanly, and the container transitions to `exited`.
- The process fails with a non-zero exit code, and Docker Engine attempts a restart according to policy.
- The healthcheck transitions from `starting` to `healthy`, then to `unhealthy`, while the process remains **running**.
- Compose **recreates** a container after a model/image change: the old ID vanishes and a new ID appears.
- Docker Engine sends `SIGKILL`, or an OOM occurs at the kernel/cgroup level.
- A service has multiple replicas, each with an independent lifecycle.

To tell these cases apart, you need to correlate **time-ordered evidence** from event streams with **state and process snapshots**.

After this lesson, you will be able to:

1. Use `docker compose events` and `docker events` within their proper scope; understand the limits of event data sources.
2. Interpret `create`, `start`, `die`, `stop`, `restart`, `destroy`, `health_status`, and `oom` without over-inferring.
3. Use `docker compose top`, `docker compose ps --all`, `docker inspect`, and `docker compose logs` to cross-check processes, state, and logs.
4. Distinguish **restarting a process inside the same container** from **recreating into a new container ID**.
5. Identify PID 1, start/finish timestamps, exit code, restart count, and health status.
6. Explain why `unhealthy` does not automatically mean the container is restarted.
7. Never conclude OOM from exit code `137` alone; know how to check `OOMKilled`, `oom` events, and resource evidence.
8. Run a **Python API + Redis + fault worker** lab to observe real lifecycles across clean stop, `SIGKILL`, failing healthcheck, and automatic restart on failure.
9. Establish a safe, reproducible evidence-collection workflow thorough enough for postmortems.

**Principle:** `events` answers **"what state transitions happened, and when?"**; `ps`/`inspect` answers **"what is the current state?"**; `top` answers **"which processes are still alive?"**; `logs` answers **"what did the app and entrypoint print?"**. A single source rarely proves a root cause on its own.

## 1. Four Observation Layers to Combine

| Tool | Primary Data | Scope | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| `docker compose events` | Event stream of containers belonging to the Compose project | Selected project/services | Shows creation, start, stop, health, and restart sequences over time | Not a long-term audit/log archive |
| `docker events` | Docker Engine events by object type | Entire Engine, filterable | Covers containers, images, networks, volumes, and multiple projects | Easy to mix in events outside your project; bounded history |
| `docker compose ps --all` | List of containers with current state/health/exit | Project | Fast; can output JSON Lines | Does not show the full prior sequence of events |
| `docker compose top` | List of running processes | Running containers/services | Shows PID, PPID, command, identifying main/child processes | Snapshot only; cannot show exited processes |
| `docker inspect` | Detailed metadata of a container/object | Specific ID or name | State, exit code, OOMKilled, StartedAt, FinishedAt, RestartCount, health logs | Once a container is `destroyed`, the old ID cannot be inspected |
| `docker compose logs` | Application or entrypoint stdout/stderr | Project/service | Ties business logs to failure timestamps | Contains only what the process wrote; subject to logging driver and retention |
| `docker compose stats` / `docker stats` | Runtime CPU, RAM, I/O, PIDs | Active containers | Adds resource usage context | Cannot by itself explain why a process died |

~~~mermaid
flowchart TD
    Q["Incident: API unresponsive"] --> E["events<br/>Find state transition sequence"]
    Q --> P["ps / inspect<br/>State, ID, exit code, health"]
    Q --> T["top / proc<br/>PID 1 and actual processes"]
    Q --> L["logs<br/>Application messages"]
    Q --> M["stats / metrics<br/>CPU, RAM, PIDs"]
    E --> C["Correlate by container ID + timestamp"]
    P --> C
    T --> C
    L --> C
    M --> C
    C --> D["Root-cause hypothesis<br/>and further verification"]
~~~

Good investigation requires **correlating the exact container ID**. Service `api` might be recreated three times in an hour; if you record only the name `api` without the ID, you can easily attach logs from the new container to events from the old one.

## 2. Container Lifecycle and Common Events

Docker container state is not the same as application health state:

~~~mermaid
flowchart LR
    C["created"] --> S["running"]
    S -->|"process exits / stopped"| X["exited"]
    X -->|"started again"| S
    S -->|"restart policy after failure"| R["restarting"]
    R --> S
    X -->|"remove / down"| D["destroyed"]
    S -->|"recreate"| D
    D --> N["create new container ID"]
    N --> S2["start new ID"]
~~~

This diagram summarizes common paths. Docker also has `paused`, `removing`, `dead`, and other specific states; exact event timing and types depend on the operation and Engine.

| Event / Signal | Typical Meaning | What You Cannot Conclude Immediately |
| --- | --- | --- |
| `create` | New container object was created | That the app is ready to receive requests |
| `start` | Container process was launched | That healthcheck is healthy or dependencies are durably satisfied |
| `health_status: healthy` | Container healthcheck transitioned to healthy | That all business features or downstreams are fine |
| `health_status: unhealthy` | Healthcheck failed the configured number of times | That the process died or Docker auto-restarted it |
| `kill` with `signal=15` | A signal, typically `SIGTERM`, was sent to the container | That the process definitely exited; watch for `die` next |
| `kill` with `signal=9` | `SIGKILL` was sent | That the cause was OOM; an operator may have sent kill |
| `die` | Container main process exited | Why it exited from the event action alone |
| `stop` | Container completed its stop sequence | Whether it was intentionally stopped or failed earlier |
| `restart` | Docker reports a container restart action | That a new container ID was created; restart can keep the same ID |
| `destroy` | Container object was removed from Engine | That data volumes were also deleted |
| `oom` | Docker received an out-of-memory related event | That every exit 137 is OOM or that only this container caused pressure |
| `exec_create`, `exec_start`, `exec_die` | A command was exec'd into the container | That container PID 1 restarted |

**Ordering can vary** across Engines, action types, healthchecks, and concurrently created processes. Do not write a brittle parser expecting every lifecycle to emit the exact sequence `create → start → health_status → kill → die → stop → destroy`. A service without a healthcheck will not emit health events, and a self-exiting process may have no user-triggered stop signal.

## 3. `docker compose events`: Project-Scoped Observation

Official syntax:

~~~bash
docker compose events
docker compose events --json
docker compose events --since 10m --json
docker compose events app cache
~~~

This command receives events related to containers in the **Compose project**; specific services can be selected. With `--json`, each event is **one JSON object per line** (JSON Lines), not a JSON array.

Fields may look like:

~~~json
{
  "time": "2026-01-01T10:00:00.000000",
  "type": "container",
  "action": "start",
  "id": "container-id-example",
  "service": "app",
  "attributes": {
    "name": "project-app-1",
    "image": "python:3.12-alpine"
  }
}
~~~

**This is a structural illustration, not a real event captured from the lab.** Exact fields and attributes depend on Compose version and event type; do not assume every attribute always appears.

### 3.1. Start the Stream **Before** Triggering the Scenario

Use two terminals sharing the same Docker context and Compose directory:

**Terminal A — observe:**

~~~bash
docker compose events --json
~~~

**Terminal B — act:**

~~~bash
docker compose up -d
docker compose stop app
docker compose start app
~~~

Terminal A can receive `create`, `start`, `kill`, `die`, and `stop` events as actions happen. Stop the stream with **Ctrl+C** when finished observing.

A common mistake is running `docker compose events` **after** an incident has passed and expecting complete history. `--since` may retrieve recent events depending on source capability and version, but **Docker events should never be treated as a long-term forensic store**.

### 3.2. Always Use the Same Compose Context

Suppose a project runs via:

~~~bash
docker compose -p integration_lab -f compose.yaml -f compose.test.yaml up -d
~~~

To view events for that exact application:

~~~bash
docker compose -p integration_lab -f compose.yaml -f compose.test.yaml events --json
~~~

If you drop `-p`, switch directories, or pass a different `-f` list, the CLI may target a **different project** and the stream will miss the events you are looking for. If the deployment uses profiles, keep the same profile set when optional services need monitoring.

### 3.3. Events and Logs Are Two Separate Data Streams

`docker compose events` tells you **what the Engine observed happening to the container**. It does not carry Python stack traces, SQL errors, or HTTP request details.

To correlate logs:

~~~bash
docker compose logs --timestamps --since 10m --tail=100 app cache
~~~

`--timestamps` is valuable when an incident lasts only a few seconds. Standardize on UTC/timezones across observability tools and watch for clock drift between the CLI machine, Docker host, and application.

**Security:** Event attributes, labels, commands, logs, and `docker inspect` may contain image names, mount paths, hostnames, or sensitive config values. Never paste raw output directly into public issues or CI logs.

## 4. `docker events`: Docker Engine-Level Events

The command:

~~~bash
docker events
~~~

is equivalent to `docker system events` and pulls events from the **connected Docker Engine**. Its view is broader than a Compose project: containers, networks, volumes, images, and other objects.

To observe **only containers**:

~~~bash
docker events --filter type=container
~~~

To receive events only for a Compose project, filter using Compose-attached labels:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

To narrow down to the `app` service in that project:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab \
  --filter label=com.docker.compose.service=app
~~~

**Filter note:** Filters with different keys are normally combined with AND logic. Repeating the same filter key can be interpreted as OR. Check `docker events --help` when using advanced filters across Engine versions.

### 4.1. Filtering by Event Type

~~~bash
docker events \
  --since 10m \
  --filter type=container \
  --filter event=die \
  --filter label=com.docker.compose.project=events-process-lab
~~~

This is useful for finding recent container process exits. However, for a full timeline, do not filter only `die`: you also need `start`, `stop`, `restart`, `destroy`, `health_status`, and related events.

Another example:

~~~bash
docker events --since 10m \
  --filter type=container \
  --filter event=oom
~~~

Only use global filters on Docker Engines you are authorized to observe; avoid inadvertently collecting data from unrelated projects.

### 4.2. JSON Lines and Time Filters

~~~bash
docker events --since 10m --format json
~~~

Depending on the Engine version, `--format '{{json .}}'` also works to print each event as JSON. With `jq` for processing:

~~~bash
docker events --since 10m --format json |
  jq -c '{time: .time, type: .Type, action: .Action, id: .Actor.ID}'
~~~

This is an **optional `jq`** example; Engine JSON events may have capitalized fields and lowercase aliases depending on API version, so inspect a live line before locking in a parser.

Docker Docs note that the Engine retains only **a bounded amount of recent event history (described as 256 events)**. Therefore:

- `--since 24h` **does not promise** all events from the last 24 hours.
- When the Engine receives high event volume, older history drops off.
- Engine restarts, client disconnects, or switching Docker contexts can leave evidence gaps.
- Events are not an immutable audit system and do not replace SIEMs, log collectors, or metrics with retention.

For production incidents, configure a **streaming collector/alerting pipeline** with appropriate durability beforehand rather than waiting until after a failure to collect events.

### 4.3. Why Events from `docker events` Differ from `docker compose events`

- `docker compose events` is convenient for **containers belonging to a Compose project**, providing a readable `service` field and its own JSON format.
- `docker events` exposes Engine objects and network/volume operations, useful when checking **what the Docker daemon did** or why a container is outside the current model.
- Engine events can include labels like `com.docker.compose.project` and `com.docker.compose.service`; verify their presence on the object.
- Never assume the JSON schemas of **the two commands** match. Write separate collectors/parsers for each source.

## 5. `docker compose ps --all`: State Snapshot

After a service stops:

~~~bash
docker compose ps
docker compose ps --all
docker compose ps --all --format json
~~~

Per Docker Docs, `docker compose ps` defaults to running containers; `--all` includes stopped/exited containers. `--format json` prints **JSON Lines**, one object per container, typically including `ID`, `Name`, `Project`, `Service`, `State`, `Health`, `ExitCode`, and `Publishers`.

Conceptual example:

~~~json
{"Service":"app","State":"running","Health":"healthy","ExitCode":0}
{"Service":"fault_worker","State":"exited","Health":"","ExitCode":23}
~~~

These two lines are abbreviated illustrations, not the full schema or actual output.

### Reading State and Health as Two Axes

| Container State | Health (if configured) | Interpretation |
| --- | --- | --- |
| `running` | `starting` | Process is alive; healthcheck does not yet have enough results to confirm |
| `running` | `healthy` | Process is alive; current healthcheck passes |
| `running` | `unhealthy` | Process **is still alive** but healthcheck is failing |
| `running` | Empty / none | Service has no healthcheck or status has not been reported yet |
| `restarting` | May change | Restart policy is coordinating process restart after exit |
| `exited` | No meaningful current health | PID 1 exited; check exit code and logs |
| `created` | Not yet available | Container object created but not started |
| `dead` / `removing` | Not directly applicable | Special Engine states; inspect and check the daemon |

**Never interpret `healthy` as "the whole system is working."** A healthcheck calling `GET /healthz` can pass while Redis is disconnected and business endpoints return 503. You must know **what the healthcheck actually measures**.

## 6. `docker inspect`: Lifecycle Record of a Single Container

Get the container ID via Compose:

~~~bash
docker compose ps -q app
~~~

On a POSIX shell, set:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format '{{.Id}}' "$CID"
~~~

**Do not guess `docker inspect app`**: `app` is a service name, not necessarily the real container name. Use the ID returned by `docker compose ps -q app`.

Key fields in container inspect output:

| Field | Meaning |
| --- | --- |
| `.Id` | Specific ID, distinguishing recreates |
| `.Created` | Timestamp when the container object was created |
| `.State.Status` | `created`, `running`, `exited`, `restarting`, etc. |
| `.State.Running` | Boolean indicating if the main process is running |
| `.State.Pid` | PID of the container's init/main process **from the Docker host/daemon perspective** |
| `.State.StartedAt` | Timestamp of the most recent start |
| `.State.FinishedAt` | Timestamp of the most recent exit |
| `.State.ExitCode` | Recorded exit code |
| `.State.OOMKilled` | Whether Docker recorded that the container was OOM-killed |
| `.State.Error` | Runtime error details if any |
| `.RestartCount` | Number of restarts recorded by Docker for this container, useful for restart policy diagnostics |
| `.State.Health.Status` | `starting`, `healthy`, `unhealthy` when a healthcheck is configured |
| `.State.Health.Log` | Recent healthcheck results with exit codes and outputs |

A compact inspect command to keep alongside event timelines:

~~~bash
docker inspect --format 'id={{.Id}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$CID"
~~~

Check health conditionally so containers without a healthcheck do not error:

~~~bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$CID"
~~~

To read probe logs in a **secret-free lab**:

~~~bash
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$CID"
~~~

**Security:** Full `docker inspect` output can expose environment variables, commands, labels, mount paths, and configuration data. In real incidents, extract only needed fields; never post full JSON to public channels.

### 6.1. Restarting the Same Container vs. Recreating a Container

| Action | Container ID | Process/PID | State Timestamps | Volume Data |
| --- | --- | --- | --- | --- |
| `docker compose stop app` | Kept | PID 1 ends | `FinishedAt` changes | Volumes persist |
| `docker compose start app` | **Same ID** | New process runs | `StartedAt` updates | Volumes persist |
| `docker compose restart app` | **Usually keeps ID** | PID 1 is stopped/started | `StartedAt` updates | Volumes persist |
| Process exits and Engine restarts per policy | **Same ID** | Process is restarted | Restart count/timestamps update | Volumes persist |
| `up --force-recreate app` | **New ID** | New process | New container `.Created` | Named volumes re-attach if config stays the same |
| `docker compose down` | Object removed | No process left | Removed ID can no longer be inspected | Named volumes persist by default |
| `down --volumes` | Object removed | None | Container metadata gone | **Can delete named volumes**; data-loss risk |

`docker compose restart` **does not apply Compose YAML changes** such as new environment variables, mounts, or commands. Per Docker Docs, changing configuration requires `docker compose up` with the updated model to recreate when needed.

## 7. `docker compose top`: Viewing Active Processes

~~~bash
docker compose top
docker compose top app
docker compose top app cache
~~~

`docker compose top` prints running processes inside containers of the selected services, with fields like `UID`, `PID`, `PPID`, `TIME`, `CMD` depending on host/runtime.

Common pitfalls:

- PIDs shown by `docker compose top` may be **PIDs seen from the Docker host**, differing from PIDs inside the container's PID namespace.
- Inside a typical Linux container, the main process is usually **PID 1**.
- `docker inspect --format '{{.State.Pid}}'` returns the host PID of the container's main process according to the Engine.
- `docker compose exec app ps` starts a new command; that process gets its own PID, and minimal images may **not even have** the `ps` utility.
- `docker compose top` shows only processes **running at the moment of inspection**, not processes that already exited.

With the Alpine Python image in the lab, you can read `/proc` without needing `ps`:

~~~bash
docker compose exec app sh -c 'tr "\000" " " </proc/1/cmdline; echo'
docker compose exec app sh -c 'grep -E "^(Name|Pid|PPid|Threads|State):" /proc/1/status'
~~~

This verifies which program is running as PID 1, thread count, and Linux process state. `ThreadingHTTPServer` uses threads when handling requests; **threads are not necessarily listed as separate processes the way users might expect from `top`**.

### 7.1. PID 1 and Unix Signals

A container has a main process PID 1. When Docker stops a container, it typically sends `SIGTERM`, waits for a timeout, and then sends `SIGKILL` if the process has not exited.

If an image uses shell-form `ENTRYPOINT` or `CMD` like `/bin/sh -c ...` without `exec`, signals may **not be forwarded properly** to the child application. Consequences can include:

- The app does not receive `SIGTERM` as expected.
- The container gets `SIGKILL` after the grace timeout.
- In-flight requests, flushes, or cleanup do not finish.
- Logs lack application shutdown confirmation lines.

A cleaner pattern:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    stop_grace_period: 15s
~~~

Use the exec-form array so the Python process becomes the main process. **Even then, the application still needs to handle signals** for controlled shutdown. `init: true` can provide a lightweight init process for signal handling and child reaping, but it cannot automatically fix all application lifecycle bugs.

### 7.2. Do Not Look Only at `top` and Conclude "Service Healthy"

A running process is necessary, **not sufficient**:

- Python may be running yet deadlocked.
- The HTTP listener may have failed to bind a port.
- A worker may be alive yet unable to pull jobs from a queue.
- PostgreSQL process may be running yet the database is not ready.
- The healthcheck may report unhealthy after repeated timeouts.

Combine `top` with health status, `logs`, network checks, and real endpoint/SQL probes.

## 8. Exit Codes and OOM: Avoiding False Conclusions

Exit codes indicate **how a process ended**, but not every root cause is encoded in a single number.

| Exit Code / Signal | Common Reading | What Must Be Verified |
| --- | --- | --- |
| `0` | Process exited cleanly | Did a long-running service stop unexpectedly? |
| `1` or non-zero | Application/entrypoint reported an error | App logs, config, dependencies, tracebacks |
| `23` in lab | Worker intentionally ran `SystemExit(23)` | `die` event and `RestartCount` |
| `137` | Often corresponds to `SIGKILL` (128 + 9) | **Is `OOMKilled=true`/`oom` present? Or was it `docker kill`?** |
| `143` | Often corresponds to `SIGTERM` (128 + 15) | Did the app install a signal handler exiting `0` instead of 143? |
| `OOMKilled=true` | Docker recorded an OOM kill | Memory limit, cgroup/host events, `docker stats`, logs |
| `health_status: unhealthy` | Probe failed | Process may still be running; check probe and HTTP |

**Never claim "exit 137 is definitely out of RAM."** Running `docker compose kill app` sends `SIGKILL` and can produce `ExitCode=137` with `OOMKilled=false`. Conversely, if `OOMKilled=true`, investigate actual memory conditions and cgroup/Engine scope.

Do not intentionally trigger OOM on shared hosts just to practice. This lab uses **deliberate `SIGKILL` inside an isolated project** to demonstrate why 137 alone does not prove OOM.

## 9. Healthchecks Are Not Restart Policies

Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    healthcheck:
      test: ["CMD", "some-probe"]
      interval: 5s
      retries: 3
    restart: unless-stopped
~~~

Two independent mechanisms:

- **Healthcheck:** Docker executes the probe and updates `starting`/`healthy`/`unhealthy`. A container can be `running` and `unhealthy` at the same time.
- **Restart policy:** Docker Engine evaluates **process/container exits** under `no`, `on-failure`, `always`, or `unless-stopped`; it **does not automatically restart just because a container becomes unhealthy** in standard local Compose.

`depends_on: {db: {condition: service_healthy}}` coordinates startup of dependent services; it **does not** turn Compose into a continuous controller that detects unhealthy dependencies and restarts the whole application.

### Restart Policies to Know

| Policy | When Does It Typically Restart? | Notes |
| --- | --- | --- |
| `"no"` | No automatic restart after exit | Easy to verify exit states in the lab |
| `on-failure` | When the process exits non-zero | Does not restart processes exiting `0` |
| `"on-failure:2"` | Caps failure restart attempts | Policy syntax with max retries; observe actual start count |
| `always` | After process exits per Engine semantics | Manual stops follow specific rules; not a health controller |
| `unless-stopped` | Like `always`, but respects intentional stop across daemon restarts | Check Engine policy details |

Docker Docs state that restart policies only take effect after a container **has successfully started and run long enough** (described as around **10 seconds**). Therefore, in the lab, `fault_worker` runs for over 10 seconds before intentionally exiting, avoiding confusion between a process that never started cleanly and a monitored restart loop.

Do not guess restart counts from log line counts when attempts were interrupted; verify `RestartCount` and real events.

## 10. Complete Lab: API + Redis + Fault Worker

This lab separates **four phenomena**:

1. `app` runs, turns healthy, and stops cleanly upon `SIGTERM`.
2. `app` stays running while its healthcheck transitions to **unhealthy**.
3. `app` receives `SIGKILL`, yielding exit 137 **without OOM**.
4. `fault_worker` self-exits with code 23 and is restarted by Docker under a capped policy.
5. `app` is **recreated**, getting a different ID while retaining the service name `app`.

Services:

- **`cache`**: Redis with `PING` healthcheck and `redis_data` named volume keeping AOF data across normal `down`.
- **`app`**: Python HTTP server with `/healthz`, `/readyz`, `/`; handles `SIGTERM` gracefully; `restart: "no"` so post-kill exit state stays observable.
- **`fault_worker`**: Python process under the `fault` profile, runs ~11 seconds then exits 23, `restart: "on-failure:2"`. Do not use this service in production.

No Redis port is published to the host; API publishes only `127.0.0.1:18343:8000` for the Docker host. **Do not use production credentials or data in the lab.**

### Step 1: Prepare and Verify Access

Requires Docker Engine/Desktop running **Linux containers**, Docker Compose V2, ability to pull `python:3.12-alpine` and `redis:7-alpine`, and host TCP port 18343 available.

Create directory:

~~~text
events-process-lab/
├── compose.yaml
└── app.py
~~~

Use an isolated directory; do not run kill/down commands inside projects holding important data. Examples work on Linux/macOS/WSL; in PowerShell, mind differences in shell variable syntax and quoting.

### Step 2: Create Python API `app.py`

~~~python
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UNHEALTHY_FLAG = Path("/tmp/force-unhealthy")


def redis_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as connection:
            connection.settimeout(2)
            connection.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = connection.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not print cookies, headers, tokens, or full request bodies.
        pass

    def send_text(self, status, body):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            if UNHEALTHY_FLAG.exists():
                self.send_text(503, "forced-unhealthy\n")
            else:
                self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            if redis_ready():
                self.send_text(200, "ready\n")
            else:
                self.send_text(503, "cache-unavailable\n")
            return

        if self.path == "/":
            self.send_text(
                200,
                f"app-running pid={os.getpid()}\n"
                f"cache-ready={redis_ready()}\n"
            )
            return

        self.send_text(404, "not-found\n")


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_term(signum, frame):
    print("app: SIGTERM received", flush=True)
    # shutdown() must be called from a different thread than serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_term)
print(f"app: started pid={os.getpid()}", flush=True)
server.serve_forever(poll_interval=0.2)
server.server_close()
print("app: gracefully stopped", flush=True)
~~~

What was intentionally designed?

- Python is the container's main process thanks to the exec-form array `["python","-u","/opt/demo/app.py"]`.
- `/healthz` is independent of Redis and returns 503 only when `/tmp/force-unhealthy` exists.
- `/readyz` probes Redis over the Docker network and returns 503 if cache is unresponsive.
- On `SIGTERM`, the app logs, shuts down the HTTP server, and exits cleanly.
- On `SIGKILL`, the code **cannot trap** the signal to print a shutdown line; expect exit 137.
- Uses no process manager, logs no secrets, and stores no business data in the container filesystem.

**Limitation:** This is a demo server without authentication/TLS/rate limiting, not an Internet-facing app. Health probe `/healthz` is lightweight; `/readyz` is what checks Redis.

### Step 3: Create `compose.yaml`

~~~yaml
name: events-process-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    restart: "no"

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    ports:
      - "127.0.0.1:18343:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 2
      start_period: 5s
    restart: "no"
    stop_grace_period: 10s

  fault_worker:
    image: python:3.12-alpine
    profiles: [fault]
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("fault_worker: start pid=" + str(os.getpid()), flush=True)
        time.sleep(11)
        print("fault_worker: intentional exit 23", flush=True)
        raise SystemExit(23)
    restart: "on-failure:2"

volumes:
  redis_data:
~~~

Notes:

- `cache` and `app` have no profile and are always in the default model.
- `fault_worker` is selected only when the `fault` profile is enabled or targeted directly.
- `restart: "no"` keeps `app` in the `exited` state after `SIGKILL`, preventing auto-revival from erasing immediate diagnostic traces.
- `fault_worker` intentionally exits with code 23 **after 11 seconds**, enough to simulate failure after a stable start.
- `redis_data` is a named volume; **do not use `down --volumes` if you want to preserve Redis data**.
- `health_status` events may appear only after multiple probes rather than immediately at `start`.

### Step 4: Validate the Model Before Triggering Events

In the lab directory:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Expected: `app` and `cache` in core; `fault` profile present; healthchecks on both services, 10s app stop grace period, loopback port 18343, and `fault_worker.restart` set to `on-failure:2`.

**Do not run `docker compose --profile fault up -d` at this step** unless you are ready to observe the intentional restart loop. `config` only validates configuration and creates no containers.

### Step 5: Open Two Terminals to Track the Timeline Visually

**Terminal A**, in the same directory:

~~~bash
docker compose events --json
~~~

To see Docker Engine events rather than project-only events, you can use an **alternative observation terminal**:

~~~bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

**Terminal B** runs the operations in the next steps. Record the timestamp when you start each scenario. If you want a persistent timeline for the lab, redirect the stream to a file in the isolated lab directory, minding access permissions and retention; never save logs containing real secrets.

If you cannot open two terminals, after running an operation:

~~~bash
docker compose events --since 10m --json
~~~

Retrospective results depend on Engine event retention and Compose version; prefer a pre-started live stream to avoid missing events.

### Step 6: Start App and Cache; Watch `create`/`start`/`health`

**Terminal B:**

~~~bash
docker compose up -d
docker compose ps --all
docker compose top app cache
docker compose logs --timestamps --tail=30 app cache
~~~

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/readyz
curl -i http://127.0.0.1:18343/
~~~

Once cache is ready, expect HTTP 200 with `alive`, `ready`, and body `app-running pid=1` (PID may differ if execution changes).

In the event stream, you typically see events such as:

~~~text
cache: create → start → health_status: healthy
app:   create → start → health_status: healthy
~~~

This is an **expected diagram**, not a strict guarantee of event order between the two containers: Compose can create objects concurrently, and health events fire asynchronously. Redis being healthy gates Compose starting `app` via `depends_on`, yet `app`'s `create` event may appear before `cache` turns healthy depending on container creation flow.

### Step 7: Inspect PID 1, Process Tree, and Metadata

~~~bash
docker compose top app cache
docker compose ps -q app
~~~

On a POSIX shell:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format 'id={{.Id}} status={{.State.Status}} pid={{.State.Pid}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CID"
~~~

Compare with processes inside the container:

~~~bash
docker compose exec app sh -c 'tr "\000" " " </proc/1/cmdline; echo'
docker compose exec app sh -c 'grep -E "^(Name|Pid|PPid|Threads|State):" /proc/1/status'
~~~

Distinguish:

- `.State.Pid` and `docker compose top` may display host-perspective PIDs.
- `/proc/1/status` viewed from the container's PID namespace can show PID 1.
- `.State.StartedAt` is when the container's process was last started; `.Created` is when the container object was created.
- Health state is computed from interval probes, not from the PID.

Save `CID` to compare against restart and recreate steps.

### Step 8: Intentional Stop with `SIGTERM`

~~~bash
docker compose stop app
docker compose ps --all
docker compose logs --timestamps --tail=20 app
~~~

With the lab's Python signal handler, the app is expected to log:

~~~text
app: SIGTERM received
app: gracefully stopped
~~~

and exit with **exit code 0**. On the event stream you may see `kill(signal=15)`, `die(exitCode=0)`, `stop`. Exact event lines and attributes can vary by Engine.

Check `inspect`:

~~~bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' "$CID"
~~~

**Lesson:** Docker sent `SIGTERM`, yet the exit code is `0` because the application **actively caught the signal and exited cleanly**. Not every stop leads to exit 143.

### Step 9: Start Again and Prove the **ID Stays the Same**

~~~bash
docker compose start app
docker compose ps --all
docker compose ps -q app
~~~

Compare the newly printed ID against the saved `CID`: it **must be the exact same container object** as long as you did not `down`, remove, or recreate the container in between.

~~~bash
docker inspect --format 'created={{.Created}} started={{.State.StartedAt}} pid={{.State.Pid}}' "$CID"
~~~

`.Created` stays unchanged, while `.State.StartedAt` and the process PID may change. A new `start` event appears without a new `create`.

**Distinction:** `docker compose restart app` also stops and starts the service container again, yet **does not apply YAML changes**. Run:

~~~bash
docker compose restart app
docker compose ps --all
~~~

and examine events/logs/inspect to compare another restart cycle on the same object.

### Step 10: Make the Healthcheck Fail While Keeping the Process Running

Service `app` checks a test flag in `/tmp`. While running:

~~~bash
docker compose exec app sh -c 'touch /tmp/force-unhealthy'
docker compose ps --all
~~~

Wait for enough `interval: 4s` and `retries: 2` cycles, then inspect:

~~~bash
docker compose ps --all
docker compose top app
docker compose logs --timestamps --tail=20 app
~~~

Expected:

- `app` still has its **Python process running**.
- `/healthz` returns HTTP 503.
- Docker health state transitions to **`unhealthy`** and can emit `health_status: unhealthy`.
- `restart: "no"` and even many common restart policies **do not auto-restart** the container just because the healthcheck is unhealthy.

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/
~~~

`GET /` still returns HTTP 200 per the demo code, demonstrating that **healthcheck is a probe verdict**, not an automatic process kill switch.

With the current ID:

~~~bash
CID="$(docker compose ps -q app)"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CID"
docker inspect --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$CID"
~~~

Health logs may show Python `urllib` receiving HTTP 503 and the probe exiting non-zero. Never put real tokens or passwords in healthcheck commands or responses, because output can land in `inspect`.

**Recover:**

~~~bash
docker compose exec app sh -c 'rm /tmp/force-unhealthy'
docker compose ps --all
~~~

After subsequent probes, health returns to `healthy` without needing a restart or recreate. Watch the events and verify:

~~~bash
curl -i http://127.0.0.1:18343/healthz
docker compose ps --all
~~~

This illustrates a **health transition with the same container ID and a continuously alive process**.

### Step 11: Unavailable Dependency Differs from a Dead App Container

Stop only Redis:

~~~bash
docker compose stop cache
docker compose ps --all
~~~

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18343/healthz
curl -i http://127.0.0.1:18343/readyz
~~~

Expected:

- `/healthz` remains HTTP 200: Python API is alive.
- `/readyz` returns HTTP 503: Redis does not reply to `PING`.
- Because the lab app's healthcheck **calls only `/healthz`**, `app` can remain `healthy` even without its business dependency.

Start `cache` again:

~~~bash
docker compose start cache
docker compose ps --all
curl -i http://127.0.0.1:18343/readyz
~~~

Once Redis is healthy again, `/readyz` returns to 200. Do not conclude "DNS broke" from `readyz` 503 alone; check `cache` state, networks, and the event timeline.

### Step 12: Deliberate `SIGKILL` — **Not OOM**

**Only in the isolated lab**, once `app` is healthy:

~~~bash
docker compose kill app
docker compose ps --all
~~~

`docker compose kill` defaults to sending `SIGKILL`. The Python signal handler **cannot execute** for this signal, so logs typically lack `app: gracefully stopped`.

Using the previously saved container ID (since `ps -q` may only list running containers depending on context, reuse `CID`):

~~~bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} finished={{.State.FinishedAt}}' "$CID"
~~~

Expected in the lab:

~~~text
exit=137 oom=false finished=...
~~~

Exit code 137 reflects a process killed by `SIGKILL`, **not proof of OOM**. To verify it was deliberate, correlate the `kill` event with signal 9 and the command invocation time.

Recover:

~~~bash
docker compose start app
docker compose ps --all
~~~

**Never run `docker compose kill` on services handling active transactions or unflushed data**; `SIGKILL` denies the process any normal cleanup.

### Step 13: Recreate and Identify the **New Container ID**

Record the ID beforehand:

~~~bash
BEFORE="$(docker compose ps -q app)"
printf 'before=%s\n' "$BEFORE"
~~~

Recreate **only `app`**, without recreating Redis:

~~~bash
docker compose up -d --no-deps --force-recreate app
~~~

Read the new ID:

~~~bash
AFTER="$(docker compose ps -q app)"
printf 'after=%s\n' "$AFTER"
docker compose ps --all
~~~

Expect `BEFORE` and `AFTER` to **differ**. In the event stream, you may see stop/removal of the old container alongside `create`/`start` of the new ID. Do not assume identical event ordering across all Compose versions.

Compare:

~~~bash
docker inspect --format 'new-id={{.Id}} created={{.Created}} started={{.State.StartedAt}}' "$AFTER"
~~~

**Postmortem trap:** After `destroy`, `docker inspect "$BEFORE"` may fail with "No such object" because the old container no longer exists. If you need old metadata, **collect it before recreating** or maintain external event and container lifecycle records.

The Redis named volume persists because only `app` was recreated. Never infer that `destroy` of a container means deleting volumes.

### Step 14: Trigger a Process Failure and Observe the Restart Policy

Enable the `fault` profile and run only `fault_worker`:

~~~bash
docker compose --profile fault up -d fault_worker
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=30 fault_worker
~~~

The worker:

1. Prints `fault_worker: start pid=...`.
2. Runs for ~11 seconds.
3. Prints `intentional exit 23`.
4. Exits with code 23.
5. Docker Engine applies `restart: "on-failure:2"`, potentially restarting up to the configured retry limit.

To see the full sequence, watch **Terminal A** beforehand or run:

~~~bash
docker compose --profile fault events --json
~~~

in a separate terminal and replay the scenario when safe to reset the fault container in the lab.

Check status after runs complete:

~~~bash
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=50 fault_worker
docker compose --profile fault ps -q --all fault_worker
~~~

On a POSIX shell, get the ID (using `ps --all -q` since the container has exited):

~~~bash
FAULT_CID="$(docker compose --profile fault ps --all -q fault_worker)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$FAULT_CID"
~~~

Expected with a newly created container and Engine-enforced policy: `die(exitCode=23)` events interleaved with `restart`/`start`; retries capped at the limit. If not yet finished, the worker may **still be in its 11-second wait** or mid-retry; inspect current logs and events.

**Never read `RestartCount` alone and infer the whole cause**: combine `die` exit codes with application logs. If your Docker Engine/runtime enforces a different policy or the container did not run long enough for policy monitoring, results may differ.

### Step 15: Assemble Evidence Pieces into a Timeline

Illustrative postmortem record (timestamps and IDs are examples):

| Relative Time | Service / Container ID | Event or Snapshot | Verified Interpretation |
| --- | --- | --- | --- |
| T+0 | cache / ID-A | `create` and `start` | Redis container created/started |
| T+5s | cache / ID-A | `health_status: healthy` | Redis probe passed |
| T+6s | app / ID-B | `start` | Python app launched |
| T+10s | app / ID-B | `health_status: healthy` | HTTP health probe passed |
| T+20s | app / ID-B | `kill signal=15`, `die exit=0` | Stop command; app has SIGTERM handler |
| T+25s | app / ID-B | `start` with same ID | Restarted, **not recreated** |
| T+35s | app / ID-B | `health_status: unhealthy` | Test flag caused 503 probe; process alive |
| T+50s | app / ID-B | `health_status: healthy` | Flag removed, no restart |
| T+60s | app / ID-B | `kill signal=9`, `die exit=137` | `docker compose kill`, `OOMKilled=false` |
| T+70s | app / ID-C | `create`, `start` | Force-recreate created new ID |
| T+80s | fault_worker / ID-D | `die exit=23`, `restart` | App exited with error; Engine attempted restart |

**Do not treat this table as an actual event log.** It illustrates the correlation method: **timestamp + project/service + container ID + action + state + process/log evidence**.

### Step 16: Clean Up the Right Profile and Protect Volumes

Once done observing, stop Terminal A's stream with **Ctrl+C**, then in Terminal B:

~~~bash
docker compose --profile fault down
~~~

Include `--profile fault` during cleanup so the scope covers the created worker too. **The `redis_data` named volume is kept by default.**

Only when you have confirmed the lab Redis data may be deleted:

~~~bash
docker compose --profile fault down --volumes
~~~

`--volumes` can delete the Redis named volume and stored data. Never use it to fix event, process, or health issues. After `down`, removed containers are no longer visible in project `docker compose top`/`inspect`; capture evidence **before** removing them to preserve timelines.

## 11. Systematic Diagnostic Scenarios

### Scenario A: "The Container Disappeared and Came Back"

Main hypotheses:

- Process exited non-zero and restart policy restarted it.
- An operator or automation ran `docker compose restart`.
- A new `docker compose up` detected a config change and recreated it.
- Docker Engine or the host restarted.
- An external scheduler/orchestrator outside Compose manages the container.

Diagnostic sequence:

~~~bash
docker compose ps --all
docker compose events --since 10m --json
docker compose logs --timestamps --since 10m --tail=100 app
docker compose ps -q app
~~~

If the ID matches the previous one and `RestartCount` increased, lean toward **process restart inside the same container**. If the container ID changed with `destroy/create`, lean toward **recreate**. Check deployment actions, config changes, and Docker host events to identify the real actor.

**Do not claim "Docker auto-restarted it" just from seeing a `start` event.** An operator running `docker compose start` also emits a `start` event.

### Scenario B: "Container Running but Not Taking Traffic"

Cross-check:

1. `docker compose ps --all`: running, healthy, or unhealthy?
2. `docker compose top`: which main process is running?
3. `docker inspect .State.Health.Log`: where is the probe failing?
4. `docker compose logs --timestamps`: did the app bind the port, hit a config error, or raise an exception?
5. Access inside the container via `localhost:<container-port>`, then via service name from another container.
6. `docker compose config`: are `ports`, `networks`, `depends_on`, and hostnames right?

**A healthcheck might probe only `/healthz`**, while `/readyz` depends on database/cache. Separate liveness from readiness.

### Scenario C: "Exit 137 — Out of RAM?"

Do not immediately raise the memory limit. Proceed in order:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail=100 app
~~~

While the container ID still exists:

~~~bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' <CONTAINER_ID>
~~~

Then search for `oom`/signal events and examine metrics/host logs/cgroups. If `OOMKilled=true`, check cgroup memory limits, memory peaks, leaks, process counts, kernel events, and sibling containers. If `OOMKilled=false` and there is a `kill signal=9` event from an admin action, **do not** label it an OOM.

Exit 137 can have multiple contexts; Docker events are only one piece of evidence.

### Scenario D: "Health Turned Unhealthy Yet Container Never Restarted"

That can be **normal behavior**. Local Docker Compose has no default health controller that restarts every unhealthy container. Check:

- Is the healthcheck command too heavy or timing out?
- Is the probe running inside the container with the right binary and port?
- Is HTTP 503 a dependency failure or a main process failure?
- What is the current restart policy?
- Does the application need an external self-healing mechanism outside Compose?

Do not set `restart: always` expecting every health failure to self-heal. A container whose main process stays running is usually not restarted by the Engine solely because of health status.

### Scenario E: "PID Changed but Container ID Did Not"

That fits a restart or stop/start of the same container object. Check:

~~~bash
docker inspect --format 'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

Correlate `start`/`die` by timestamp. `RestartCount` is helpful when the Engine retries automatically; do not expect every PID change to increment it under the same rule.

### Scenario F: "`ps` Doesn't Show the Old Container"

Possible reasons:

- Default `docker compose ps` hides stopped containers; try `--all`.
- The container was removed via `down`, `rm`, or `force-recreate`.
- The CLI is using a different **project name** or Docker context.
- A different profile or `-f` list means you are viewing the wrong project.
- A process or automation removed the container.

Before concluding:

~~~bash
docker context show
docker compose ls --all
docker compose ps --all
docker ps -a --filter label=com.docker.compose.project=events-process-lab
~~~

If the container truly hit `destroy`, old inspect metadata is gone; check previously saved logs/events or external observability systems.

## 12. How to Collect Reproducible Evidence

An incident report should record at least:

| Evidence Type | What to Record |
| --- | --- |
| Environment | Docker context/host, Compose version, Engine version, project name |
| Model | `-f` list, `--profile`, image/tag/digest, restart policy, healthcheck |
| Container identity | Service, container ID, image ID, replica index if applicable |
| Timing | UTC/RFC3339 where possible, deploy/stop/restart times, timezone |
| Event timeline | Relevant action/type/ID/attributes in chronological order |
| State | `Status`, `ExitCode`, `OOMKilled`, `RestartCount`, `StartedAt`, `FinishedAt` |
| Process | Main PID, command, UID, child processes, thread status |
| Logs | A window before/during/after the incident, scrubbed of secrets |
| Health | Probe command, interval/timeout/retries, status, and recent output |
| Resources | RAM/CPU/PIDs, memory limit, volume usage, OOM/cgroup events |
| Impact | Which endpoints/DB/jobs failed, whether data was lost |
| Actions | Operator commands or automation that could have triggered events |
| Hypotheses | Each claim backed by evidence; what remains unverified |

### 12.1. Use Appropriate Timestamps

Example narrowing a log window:

~~~bash
docker compose logs --timestamps --since 15m --tail=200 app cache
~~~

Engine events:

~~~bash
docker events --since 15m \
  --filter type=container \
  --filter label=com.docker.compose.project=events-process-lab
~~~

**Clock warning:** App logs, Engine events, API clients, and monitoring tools can use different timezones. Even a few seconds of skew can trick you into thinking the app failed before Redis stopped. Normalize timestamps and avoid inferring causality solely from display order across asynchronous sources.

### 12.2. Do Not Destroy Evidence with "Quick Fixes"

When an incident happens:

- **Do not immediately run `down`** before capturing `ps --all`, `inspect`, and needed logs; `down` deletes container objects.
- **Do not run `down --volumes`** to fix a process issue; it can destroy databases.
- **Do not run `docker system prune`** on a shared Engine during an investigation.
- **Do not restart repeatedly** just to "see it running," as that overwrites `StartedAt` and muddies timelines.
- **Do not print full `docker inspect`** to public chats when env/secrets are sensitive.
- **Do not overlook multiple replicas**: an `api` service may have container 1 healthy and container 2 unhealthy.

When urgent service recovery is required, prioritize service safety while still grabbing a minimal snapshot before destructive steps; if time did not allow, note the evidence gap in the report.

## 13. Observing Multiple Replicas and Child Processes

A Compose service `worker` can be scaled:

~~~bash
docker compose up -d --scale worker=3
docker compose ps --all worker
docker compose top worker
docker compose logs --timestamps --tail=100 worker
~~~

Replicas share the **same service name** yet have distinct container IDs and PIDs. Events on replica 2 do not necessarily affect replica 1.

When supported by your CLI:

~~~bash
docker compose logs --index 2 --timestamps --tail=50 worker
docker compose exec --index 2 worker sh
~~~

**Do not set a fixed `container_name`** on services meant to scale >1, because Docker Compose cannot scale beyond one container when a unique container name is declared.

Why is a process view also necessary?

- A container might have a shell wrapper as PID 1 and an app child; if the shell fails to forward signals, the app misses `SIGTERM`.
- A worker might spawn child processes that crash while PID 1 stays running, producing no container `die` event.
- A multi-threaded server may not appear as separate entries per thread in `top`/process lists.
- Zombie processes can accumulate if PID 1 fails to reap children; consider `init: true` and proper process management.
- With a `pids_limit` resource cap, hitting the limit can prevent spawning processes/threads even while PID 1 stays alive.

**Practical conclusion:** Container events track the lifecycle of **PID 1/the container object**, whereas child process failures may appear only in application logs or process metrics. Not every application failure generates a `die` event.

## 14. Automation and Security Limits

When using `events` for automation:

- **Filter early** by project/service and object type to cut noise.
- **Treat the stream as potentially lossy**, not an exactly-once transaction log.
- If the client/collector disconnects, include a resync mechanism via `ps`/`inspect` and track event gaps.
- Use container ID as the correlation key; do not rely on reused temporary names.
- Never auto-restart or delete containers on `unhealthy` without considering workload type and data impact.
- Restrict access to the Docker socket/Engine API for collectors; credentials able to control the daemon carry high privilege.
- Enforce proper retention and redaction for logs, labels, commands, env vars, and mount paths.
- Alert distinctly on `OOMKilled`, `health_status: unhealthy`, `die`, and `recreate` rather than lumping them into an ambiguous "container down."
- Collect long-term metrics to analyze memory/CPU peaks; `docker stats --no-stream` is only an instantaneous snapshot.

Commonly used commands:

~~~bash
# Resource snapshot, not long-term historical metrics.
docker stats --no-stream

# View logs with timestamps and bounded line counts.
docker compose logs --timestamps --since 10m --tail=100

# View filtered Engine-level events.
docker events --since 10m --filter type=container

# View current status by service.
docker compose ps --all --format json

# View currently running processes.
docker compose top
~~~

## 15. Quick Diagnostic Table

| Symptom | What Might It Be? | Evidence to Collect |
| --- | --- | --- |
| Service missing from `ps` | Container stopped or removed | `ps --all`, `docker ps -a`, `stop/destroy` events |
| `running` yet client fails | Process alive, app/network/dependency not ready | `top`, logs, health, `readyz`, DNS |
| `unhealthy` yet PID exists | Healthcheck failing, process still running | `State.Health.Log`, `top`, endpoint probe |
| `die exit=0` | Clean process exit, possibly intentional stop | `kill signal=15`, SIGTERM logs, operator action |
| `die exit=23` on fault worker | Application intentionally returned error | Worker logs, `on-failure` policy, restart events |
| `die exit=137` | SIGKILL or OOM in some cases | `OOMKilled`, `oom`, signal events, kernel/host metrics |
| `restart` yet ID unchanged | Engine restarted process inside same container | `RestartCount`, `StartedAt`, event timeline |
| New ID appeared after deploy | Container was recreated | `destroy/create`, config/image change, deployment logs |
| `docker compose restart` did not apply new env | Restart does not recreate with new config | `docker compose config`, `up -d` with right config |
| Child process died yet service stays running | PID 1 still alive | `top`, logs, process supervisor, app metrics |
| API `readyz` fails when cache is stopped | Dependency not ready | `ps cache`, Redis `PING`, network and logs |
| No healthcheck events | Service has no probe, stream started late, or history truncated | `config`, `inspect .State.Health`, check observer |
| `events` stream empty | Wrong project/context, no new events, different profile | `docker context show`, `compose ps`, matching `-p`/`-f` |
| `docker events --since 24h` missing data | Bounded Engine event retention/history buffer | Long-term collector, centralized logs/metrics |
| `top` PID does not match `/proc/1` | PID namespace differs from host PID | `inspect .State.Pid`, container `/proc/1/status` |
| `inspect` says No such object | Container was removed/recreated | Event archive/previous ID, collect before `down` |
| `RestartCount` did not rise as expected | Manual start/recreate differs from automatic restart | Distinguish IDs, policy, `restart/start` events |
| `OOMKilled=false` yet app exited 137 | Possible SIGKILL from operator/automation | `docker compose kill` event, signal 9, audit actions |
| Redis data survived app recreate | Redis volume/service is separate | `docker compose config --volumes`, Redis GET, mounts |
| `down --volumes` lost database | Named volumes were deleted | Backup/restore, avoid destructive cleanup |
| Logs missing shutdown line | SIGKILL, shell not forwarding signals, or unflushed buffer | PID 1, exec form, signal events, `stop_grace_period` |
| Multiple API replicas behave differently | Containers/processes/health out of sync | `ps --all`, `logs --index`, `top`, per-container IDs |

## 16. Field Investigation Checklist

1. **Verify the right Docker context and project name**, especially with multiple stacks on one Engine.
2. **Record the investigation start time** and timezone; align logs and events to the same time window.
3. **Run `docker compose ps --all`** before altering any container.
4. **Record container IDs and images** for each relevant service/replica.
5. **Filter `events` and `docker events`**, avoiding cross-project noise.
6. **Inspect `State`**: Status, Running, ExitCode, OOMKilled, StartedAt, FinishedAt, RestartCount.
7. **Read `Health.Status` and `Health.Log`** if probed; distinguish liveness from readiness.
8. **Use `top`/`/proc`** to verify PID 1, process tree, and signal forwarding.
9. **Read timestamped logs**, checking lines before and after `die`/health transitions.
10. **Never assume 137 = OOM**, nor running = ready.
11. **Distinguish stop/start, restart, and recreate** via container IDs and event sequences.
12. **Verify the restart policy** and avoid confusing it with unhealthy auto-recovery.
13. **Check dependencies** via service DNS, networks, and healthchecks rather than host published ports alone.
14. **Do not destroy evidence** with `down`/`prune` before collecting diagnostics.
15. **Never print secrets** from environment/inspect/healthcheck outputs into public logs.
16. **Preserve named volumes** during service recovery; use `down --volumes` only when data deletion is authorized.
17. **Separate runtime tests from model validation**: `config --quiet` neither generates events nor proves processes run.
18. **Write evidence-based reports**, stating which hypotheses are confirmed and where historical events may be missing.

## 17. Knowledge Self-Check

**Question 1.** What is the main difference between `docker compose events` and `docker events`?  
**Answer:** Compose events focus on containers belonging to a Compose project; Docker events cover the entire Engine and can filter by object type/label.

**Question 2.** Does `docker compose events --json` output a single JSON array or multiple line-delimited JSON objects?  
**Answer:** Multiple JSON objects, one event per line (JSON Lines).

**Question 3.** Why should you start the event stream before starting or stopping a service?  
**Answer:** To capture transitions in real time; Engine event history is bounded and not a durable audit store.

**Question 4.** `docker compose ps` does not show an exited fault worker; which flag do you use?  
**Answer:** `--all` or `-a` to include stopped/exited containers.

**Question 5.** What does `docker compose top` help verify?  
**Answer:** Currently running processes, PID/PPID/commands at inspection time; it does not provide full prior process history.

**Question 6.** Is a mismatch between a PID in `docker compose top` and PID 1 inside the container necessarily an error?  
**Answer:** No. PID namespaces can cause host-visible PIDs to differ from PIDs inside the container.

**Question 7.** Can a container be `running` and `unhealthy` at the same time?  
**Answer:** Yes. Healthcheck failures do not automatically terminate PID 1.

**Question 8.** When `app` returns to `healthy` after removing the test flag, does Docker have to recreate the container?  
**Answer:** No. Health status can transition on the same container and process.

**Question 9.** Is a `die` event enough to prove OOM?  
**Answer:** No. You need exit code, `OOMKilled`, `oom` events, resource metrics, and logs.

**Question 10.** What action other than OOM can produce exit 137?  
**Answer:** `SIGKILL` from `docker compose kill`, an operator, or automation; check signal events and `OOMKilled`.

**Question 11.** Why can `docker compose stop app` in the lab exit with code 0 instead of 143?  
**Answer:** The Python app handles `SIGTERM`, shuts down gracefully, and exits 0 itself.

**Question 12.** Does `docker compose start app` after `stop` create a new container ID?  
**Answer:** No, if the container object still exists; it starts a process inside the same ID.

**Question 13.** Which lab action intentionally creates a new container ID?  
**Answer:** `docker compose up -d --no-deps --force-recreate app`.

**Question 14.** Why can `docker inspect` on the old ID fail after force-recreate?  
**Answer:** The old container object was destroyed; metadata must be collected beforehand or retrieved from an event archive.

**Question 15.** Does `restart: on-failure` automatically restart a container that is `unhealthy` while PID 1 is still alive?  
**Answer:** Typically no. Restart policies react to process/container exits, separate from health status.

**Question 16.** Why is `restart: "on-failure:2"` used in the lab's fault worker?  
**Answer:** To cap how many times the Engine retries restarting after non-zero exits; the worker intentionally exits 23 so it can be observed.

**Question 17.** Does `docker compose restart` apply new environment/mount settings after editing YAML?  
**Answer:** No. You need `docker compose up` with the updated model to recreate when necessary.

**Question 18.** Is `/healthz` returning 200 while `/readyz` returns 503 after stopping Redis contradictory?  
**Answer:** No. App liveness can succeed while the Redis dependency is unavailable.

**Question 19.** Does `docker events --since 24h` guarantee returning every event from the past 24 hours?  
**Answer:** No. The Engine keeps bounded history; a durable collector is needed for long-term retention.

**Question 20.** Why use `docker compose logs --timestamps`?  
**Answer:** To align application/entrypoint messages with `die`, `start`, health events, and operator action times.

**Question 21.** Why doesn't `docker compose top` show every child process failure?  
**Answer:** It is a snapshot; a child process may have exited while PID 1 stayed running without emitting a container `die` event.

**Question 22.** What correlation keys are needed when investigating a service with three replicas?  
**Answer:** Each replica's container ID, service/project labels, timestamps, and index when needed.

**Question 23.** Why shouldn't you run `docker compose down` before running `inspect` on a failed container?  
**Answer:** `down` can remove the container object and the metadata needed for investigation.

**Question 24.** Is `docker compose down --volumes` a fix for a missing event stream?  
**Answer:** No. It can delete persistent data and does not restore event history.

**Remember:** Container lifecycle analysis means **correlating event timelines with current state, processes, logs, and resources**. Always distinguish **container ID** from **service name**, **running** from **healthy**, **stop/start** from **recreate**, and **SIGKILL** from **OOM**. Gather evidence before fixing, and never let cleanup commands destroy data or incident traces.

## References

- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/): project-scoped event stream, `--json`, `--since`, `--until`, and event format.
- Docker Docs — [`docker system events` / `docker events`](https://docs.docker.com/reference/cli/docker/system/events/): object events, filters, JSON, and history limits.
- Docker Docs — [`docker compose top`](https://docs.docker.com/reference/cli/docker/compose/top/): viewing running processes in service containers.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): `--all`, `--format json`, state, and health.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): retrieving metadata and `--format`.
- Docker Engine API — [ContainerState](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ContainerState/): `ExitCode`, `FinishedAt`, `StartedAt`, `OOMKilled`, `Health`.
- Docker Docs — [`docker compose logs`](https://docs.docker.com/reference/cli/docker/compose/logs/): `--timestamps`, `--since`, `--tail`, `--follow`.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): restart does not apply new Compose configuration.
- Docker Docs — [Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): `on-failure`, `always`, `unless-stopped`, and applicability conditions.
- Docker Docs — [`docker compose kill`](https://docs.docker.com/reference/cli/docker/compose/kill/): default `SIGKILL` signal.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): recreate, `--no-deps`, and `--force-recreate`.
- Docker Docs — [Startup order with healthchecks](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy`.
- Docker Docs — [`docker stats`](https://docs.docker.com/reference/cli/docker/container/stats/): resource usage snapshot/stream.
