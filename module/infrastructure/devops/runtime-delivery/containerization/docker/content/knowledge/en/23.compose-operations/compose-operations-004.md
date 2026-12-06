# Monitoring Service State, Logs, and Events

## 1. Why Must Compose Operations Inspect State, Logs, and Events Together?

A Docker Compose system might consist of `web`, `api`, `db`, and `worker`. A `docker compose up -d` command returning successfully **does not mean** the entire application is ready to serve traffic or processing business logic correctly. One service may be `running` while constantly returning HTTP 500; another container may have `exited` after a configuration error; the database may still be initializing; or a healthcheck may mark a container `unhealthy` even though the main process is still alive.

To investigate, three complementary signals are required:

1. **State:** Is the service/container currently `running`, `exited`, `restarting`, `healthy`, or `unhealthy`? Which image created it, which project owns it, and what are its exit code and restart count?
2. **Logs:** What did the process/container write to stdout/stderr, when, and tied to which request or action? Are there startup, timeout, permission, or dependency errors?
3. **Events:** At what times did Docker Engine/Compose record state transitions such as `create`, `start`, `stop`, `die`, `destroy`, or health updates? Was there a recreation, restart, or OOM event related to the incident?

The three signals answer **different questions**. Seeing `ExitCode=137` alone is insufficient to conclude memory OOM; you must cross-check `OOMKilled`, events, logs, and resource telemetry. Similarly, a "server started" log line does not prove the service is still functioning 30 minutes later.

```mermaid
flowchart LR
    Project["Compose project\nweb, api, db"] --> State["Current state\ncompose ps / inspect"]
    Project --> Logs["Application log lines\ncompose logs"]
    Project --> Events["Lifecycle transitions\ncompose events"]
    State --> Timeline["Incident timeline"]
    Logs --> Timeline
    Events --> Timeline
    Timeline --> Decision["Root cause analysis\nand recovery verification"]
```

This lesson belongs to the **Compose Operations** chapter in `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, container lifecycle, networking, volumes, resource limits, Dockerfile/BuildKit, and Docker Compose into an **evidence-based workflow for observation, diagnosis, and remediation**.

After this lesson, you will be able to:

1. Use `docker compose ls`, `ps`, `logs`, and `events` to inspect the right Compose project and service.
2. Distinguish a **service** from a **container instance/replica**, avoiding stale container IDs after recreation.
3. Read `State.Status`, `State.ExitCode`, `State.OOMKilled`, `RestartCount`, and `State.Health` when a healthcheck is defined.
4. Stream new logs, filter by time, service, and line count; understand stdout/stderr, timestamps, logging drivers, and retention.
5. Watch event streams, filter events by project label, and correlate them into a timeline with logs and state.
6. Build a lab with an HTTP service, healthcheck, and structured logs; observe controlled `healthy → unhealthy → healthy` transitions.
7. Analyze restarts, recreations, crashes, and the difference between Docker events and application logs.
8. Create an incident troubleshooting runbook and safe monitoring checklist without carelessly deleting production volumes or containers.

> **Scope:** Illustrated commands use Docker Compose v2 (`docker compose`), Docker Engine for Linux containers, and POSIX terminals. Output formatting and extra flags may vary by Compose/Engine version. Run labs only on authorized Docker hosts; never use production services or sensitive data to simulate failures.

## 2. Getting the Context Right: Project, Service, and Container Instance

Docker Compose manages a **project** consisting of one or more **services**. A service is a logical configuration in `compose.yaml`, while a container is an **instance created** from that configuration. When Compose recreates or scales a service, actual container IDs and names can change.

### 2.1. Organizational Example

```yaml
name: checkout-lab

services:
  web:
    image: nginx:alpine

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
```

Here:

- `checkout-lab` is the Compose project name in the example.
- `web` and `worker` are **service names**.
- Compose can generate container names incorporating project/service/index, though applications should not hardcode them.
- When `web` has multiple replicas, **one service** corresponds to **multiple container IDs**.
- Updating a service's image/command can recreate it: the old container is replaced by a new one even though the service name remains `web`.

### 2.2. Confirm the Right Docker Context and Project First

```bash
docker context ls
docker compose version
docker compose ls
docker compose config --services
docker compose ps
```

Meaning:

| Command | Question Answered |
| --- | --- |
| `docker context ls` | Which local/remote daemon is the Docker CLI targeting? |
| `docker compose version` | Which version of the Compose CLI plugin is active? |
| `docker compose ls` | Which Compose projects are recognized on the daemon? |
| `docker compose config --services` | Which service names does the current Compose file declare? |
| `docker compose ps` | What state are the container instances of the **current project** in? |

A project name can come from `name:`, `-p`, environment variables, or the directory name per Compose precedence rules. **Two directories containing `compose.yaml` do not necessarily belong to the same project.**

If you pass options:

```bash
docker compose -f compose.yaml -p checkout-lab ps
```

you must use **the same file/project context** for `logs`, `events`, `exec`, and other actions. Do not accidentally investigate an identically named service from a different project.

### 2.3. Service Names Are More Stable Than Container IDs

```bash
docker compose ps -q web
docker compose ps --all
```

`docker compose ps -q web` returns container IDs for the `web` service in the current project; when scaled, there can be **multiple IDs**. Use actual IDs to inspect specific instances; never infer from the name `web` that there is always exactly one instance.

**Illustrative output** of `docker compose ps`:

```text
NAME                   IMAGE          SERVICE   STATUS
checkout-lab-web-1     nginx:alpine   web       Up 2 minutes
checkout-lab-worker-1  alpine:3.21    worker    Up 2 minutes
```

Columns and formatting vary by Compose version and terminal width. `Up` only describes process/container lifecycle; it does not confirm HTTP endpoints or business logic are succeeding.

### 2.4. Compose Labels Help Filter the Right Scope

Docker Compose attaches standard labels to containers, typically including:

```text
com.docker.compose.project=checkout-lab
com.docker.compose.service=web
```

These labels let you filter Docker events and containers by **project** instead of mixing every container on the host. You can inspect them via:

```bash
# Use an actual container name/ID, not a literal placeholder.
docker inspect --format '{{json .Config.Labels}}' YOUR_CONTAINER_ID
```

Do not manually alter labels on containers and expect Compose to treat them as properly managed services. Let Compose manage lifecycle and labels.

## 3. Observing Service State with `ps` and Docker Inspect

### 3.1. Common States

| State or Signal | Interpretation | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `created` | Container object has been created | Whether the process has started |
| `running` / `Up` | Main process/container is running | Whether app is ready or meeting SLOs |
| `exited` | Main process has terminated | Definitely an error; one-off jobs can exit 0 |
| `restarting` | Restart policy/runtime is attempting to restart | Whether failure will resolve or restart safely |
| `paused` | Process is paused | Whether app still answers requests |
| `dead` / `removing` | Abnormal lifecycle / deletion in progress | Whether logs remain readable after removal |
| `healthy` | Recent healthchecks succeeded per configured rules | Whether all endpoints/dependencies meet quality |
| `unhealthy` | Healthchecks failed enough times per policy | That the process has definitely died |
| `starting` (health) | Healthcheck is in its initial start period | Whether service is ready |

Docker's `State.Status` describes **lifecycle**; `State.Health.Status` (when present) describes the **healthcheck**. A container can simultaneously be `running` and `unhealthy`.

### 3.2. Including Exited Containers

```bash
docker compose ps
docker compose ps --all
docker compose ps -q web
```

Some default `ps` views focus on active containers; use `--all` to avoid missing `exited` services. `docker compose ps --format json` supports machine-readable output on modern Compose versions, though JSON fields/structure depend on the version.

Example:

```bash
docker compose ps --all --format json
```

**Do not guess** that a service crashed just because it isn't in the first table: check `ps --all`, `compose config --services`, and project/context.

### 3.3. Inspecting an Instance: Exit Code, OOM, Restart Count

Obtain an actual ID from `docker compose ps -q web`, then run:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  YOUR_CONTAINER_ID
```

Where:

- `Status`: current lifecycle state.
- `ExitCode`: recorded exit code of the process run.
- `OOMKilled`: whether Docker Engine flagged the container as killed due to OOM when sufficient info is available.
- `RestartCount`: number of restarts recorded by the daemon for **this container instance**.

**Caution:** Exit code `137` usually relates to `SIGKILL` and **is not enough to prove memory OOM**; inspect `OOMKilled`, logs, and kernel/cgroup events. `RestartCount` on a new container after recreation does not reflect lifetime service history.

### 3.4. Healthchecks and State Transitions

If the image or Compose file defines `healthcheck`, inspect:

```bash
docker inspect --format \
  '{{json .State.Health}}' YOUR_CONTAINER_ID
```

When present, the health object normally includes `Status`, `FailingStreak`, and recent entries in `Log` with timestamps, exit codes, and probe output. Avoid healthchecks that **print credentials** into output, as those values appear in inspect data.

Healthchecks differ from:

- **Liveness:** Is the process/service still alive at a basic level?
- **Readiness:** Should the instance receive live traffic yet?
- **SLO:** Do latency, throughput, and error rates meet user expectations?

A simple Docker healthcheck **does not provide complete readiness routing** or fix dependency errors. An HTTP `/health` returning 200 does not prove a payment endpoint works correctly.

### 3.5. Restart Policy and Health Are Not the Same Thing

```yaml
services:
  web:
    image: nginx:alpine
    restart: on-failure
```

`restart: on-failure` tells the runtime to restart when the main process exits non-zero, subject to policy and environment. An `unhealthy` status **alone** does not make standalone Docker Engine automatically restart a container under any restart policy. Never confuse healthcheck failure with process exit.

For critical workloads, combine health telemetry, retries, alerting, and governed remediation rather than assuming adding `restart: always` cures an app returning HTTP 500.

## 4. Reading Logs with `docker compose logs`

### 4.1. Where Do Logs Come From?

In most common Docker setups, Docker captures a container process's **stdout/stderr** and forwards them to the daemon's logging driver. `docker compose logs` aggregates readable logs across containers in the Compose project/service, adding service/replica context for the operator.

```mermaid
flowchart LR
    App["Application\nstdout + stderr"] --> Runtime["Docker logging driver"]
    Runtime --> Compose["docker compose logs"]
    Runtime --> Collector["External log collector\nif configured"]
    Compose --> Human["Operator per service"]
    Collector --> Query["Search by timestamp,\nservice, request_id"]
```

Some images/apps **write logs only to files inside the container or volume** rather than stdout/stderr. In that case `docker compose logs` will not show those file lines; configure the app to forward logs or use a logging agent reading the proper source per policy.

### 4.2. Viewing Logs for the Whole Project or One Service

```bash
docker compose logs
docker compose logs web
docker compose logs web worker
```

- No service named: aggregates accessible logs across the **project**.
- Naming `web`: focuses on instances/replicas of service `web`.
- Multiple services can be named to correlate dependencies.
- Scaled containers can interleave log lines; rely on service/replica metadata to keep them distinct.

### 4.3. Streaming Live Logs and Limiting Lines

```bash
docker compose logs --follow web

docker compose logs --follow --tail=50 web

docker compose logs --tail=100 --timestamps web

docker compose logs --since=10m --timestamps web
```

`--follow` (or `-f`) keeps the stream open to watch **new logs**; pressing `Ctrl+C` normally stops only the CLI command, **not the service/container**.

`--tail` limits initial historical lines so millions of lines aren't dumped into your terminal. `--timestamps` adds collection timestamps; `--since` focuses on the window around an incident. Supported time-window/format flags depend on Compose version; check `docker compose logs --help` in your actual environment.

### 4.4. Using Timestamps and Markers to Correlate Incidents

Illustrative log example:

```text
web-1  | 2026-11-30T10:01:02.125Z {"event":"startup","port":8000}
web-1  | 2026-11-30T10:01:18.742Z {"event":"request","path":"/","status":200,"request_id":"a1"}
web-1  | 2026-11-30T10:02:05.004Z {"event":"request","path":"/fail","status":500,"request_id":"a2"}
```

Distinguish between:

- The **log driver** timestamp recorded when stdout/stderr was captured.
- The **application** timestamp inserted inside JSON if present.
- The **Docker event** time or a client timeout on another machine.

Clocks can skew across unsynchronized hosts; use UTC/timezone-aware timestamps and NTP/chrony per organizational policy. Do not correlate events solely because lines sit adjacent in a terminal—use timestamps and correlation IDs.

### 4.5. Logs Are Not Events or Metrics

| Source | Best Answers | Does Not Directly Answer |
| --- | --- | --- |
| `docker compose logs` | What errors/messages did the app print? | Who sent the request if unlogged; exact CPU throttling |
| `docker compose ps` | What state is the container/service in now? | Why an earlier request failed |
| `docker compose events` | When did Docker/Compose state transitions happen? | Every business error inside the app |
| `docker inspect` | Config/state of an **existing instance** | Full history if the container was already removed |
| `docker stats`/cgroup | CPU, RAM, I/O, PIDs, and resource pressure | Path of a specific request |
| Distributed tracing/app metrics | Request spans, p95/p99, error rates | Complete Docker lifecycle by default |

Root-cause analysis requires combining sources rather than substituting one for another.

### 4.6. Common Logging Mistakes

- Reading `docker compose logs web` in the **wrong project** and concluding there is no traffic.
- Reading only the last 10 lines and missing errors from 20 minutes earlier.
- Running `logs --follow` and waiting for it to "finish on its own"; it is a **streaming command** you must stop manually.
- Pasting logs containing tokens, cookies, or request bodies into public tickets.
- Running `docker logs YOUR_CONTAINER_ID` for a **recreated/removed container**; old logs may no longer exist in the daemon.
- Assuming "no error logs" means the service is healthy. An app can die before flushing logs or fail to log exceptions to stdout/stderr.
- Configuring the `none` logging driver or a remote driver that `docker logs` cannot read as expected and assuming the app emits no logs.

## 5. Watching Compose and Docker Engine Events

An **event** is a notification of **a change**, distinct from a current-state snapshot. When you run `docker compose ps`, `running` may have lasted for 30 minutes; the event stream shows **when** a container ran `start`, `die`, or changed health status.

### 5.1. Watching Events for a Compose Project

Inside the directory holding the project's `compose.yaml`:

```bash
docker compose events
```

This stream stays open to print new events. Use a separate terminal while executing `docker compose up`/`restart`/`stop` from a second terminal to observe. Stop watching with `Ctrl+C`; this does not stop containers.

If you want a format suited for ingestion/analysis:

```bash
docker compose events --json
```

Fields such as timestamp, service, container, and action/attributes vary across Compose versions. Never write a production parser against an assumed output schema without testing `docker compose events --help` and real output.

### 5.2. Docker Engine Events for a Host-Level View

```bash
docker events --filter type=container
```

This views events across **many containers on the daemon**, not just your Compose project. On shared hosts, filter by Compose project label:

```bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=checkout-lab
```

`checkout-lab` is an example project name. Substitute the project you own; do not use broad filters or pull sensitive logs/events from other projects without authorization.

Filter by time window for recent investigations:

```bash
docker events \
  --since 10m \
  --filter type=container \
  --filter label=com.docker.compose.project=checkout-lab
```

`--since 10m` illustrates a recent time window on Docker Engines supporting duration syntax. Docker's event stream **is not an infinite durable audit log**: the daemon keeps bounded history, and events can be lost on restart, disconnect, or buffer wraparound. For long-term incident investigation, forward events to a dedicated observability store.

### 5.3. Meaningful Event Types

| Event/Action | Suggested Interpretation |
| --- | --- |
| `create` | Container object created |
| `start` | Process/container started |
| `die` | Main process exited |
| `stop` / `kill` | Container requested to stop or sent a signal |
| `destroy` | Container object removed |
| `restart` | Runtime recorded a restart action under applicable conditions |
| `health_status: healthy` | Probe/health state became healthy where supported |
| `health_status: unhealthy` | Probe/health state became unhealthy where supported |
| `oom` | OOM event detected by the daemon under supported conditions |

Action names, attributes, and support depend on Docker Engine version and object type. **Do not assume** every `die` event means OOM or every `health_status: unhealthy` event restarts the container.

### 5.4. What Do Events Lack?

- Do not contain application stack traces.
- Do not capture internal state changes of queues or databases.
- Do not guarantee full retention like log stores or audit systems.
- Do not replace `docker inspect` for reading an existing container's configuration.
- Do not replace telemetry for CPU throttling, GC pauses, or request latency.
- Do not verify who changed deployment config unless backed by CI/CD or orchestrator audit trails.

### 5.5. Correlating State + Logs + Events on a Timeline

Illustrative example:

```text
10:00:00  Event start: web-1
10:00:02  Log: server listening on :8000
10:00:05  Event health_status: healthy
10:05:12  Log: database timeout on request R123
10:05:18  Event health_status: unhealthy
10:05:20  PS: web-1 running (unhealthy)
10:06:00  Operator fixes upstream config and recreates web
10:06:01  Event die/destroy (old instance), create/start (new instance)
10:06:09  Event health_status: healthy
```

From this timeline, you can conclude: the service lost health **while the process kept running**, then was recreated and recovered. However, that **is not enough** to claim database timeout was the root cause without inspecting DB logs/traces and networking. Every conclusion needs supporting evidence.

## 6. Lab Setup: Compose Service with Healthcheck, Stdout Logs, and HTTP Endpoints

This lab creates **a new Compose project** with a Python HTTP server emitting **structured logs** to stdout and a healthcheck. You can deliberately fail the healthcheck by creating a marker file **inside the lab container**, then restore it—no crashing processes or touching production required.

**Prerequisites:** Docker Compose v2, Docker Engine running Linux containers, permission to pull `python:3.12-alpine`, and host port `18096` unused. Use an authorized dev Docker host/Desktop; never simulate failures on production servers. With remote Docker contexts, source paths must be valid for the daemon and `127.0.0.1` on your laptop will not automatically point to the remote host.

### 6.1. Create the Lab Directory and Two Files

```text
compose-observe-lab/
├── compose.yaml
└── server.py
```

In a POSIX terminal, if the directory doesn't exist yet:

```bash
mkdir compose-observe-lab
cd compose-observe-lab
```

If a directory with that name exists, choose a **new** directory to avoid overwriting. These files only need to be created **in the learner's lab directory**, not inside any module repo files.

### 6.2. `server.py`: Serving HTTP and Writing JSON Logs

```python
import json
import os
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SERVICE = os.environ.get("SERVICE_LABEL", "web")
UNHEALTHY_FLAG = Path("/tmp/force_unhealthy")

def emit(event, **fields):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": SERVICE,
        "event": event,
        **fields,
    }
    print(json.dumps(record, ensure_ascii=False), flush=True)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Avoid duplicating default access logs; use structured emit().
        pass

    def respond(self, status, body, request_id):
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Request-ID", request_id)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)
        emit(
            "http_request",
            request_id=request_id,
            path=self.path,
            http_status=status,
        )

    def do_GET(self):
        request_id = uuid.uuid4().hex[:12]

        if self.path == "/health":
            if UNHEALTHY_FLAG.exists():
                self.respond(503, {"status": "unhealthy"}, request_id)
            else:
                self.respond(200, {"status": "healthy"}, request_id)
        elif self.path == "/fail":
            self.respond(500, {"error": "simulated failure"}, request_id)
        elif self.path == "/":
            self.respond(200, {"message": "compose observer lab"}, request_id)
        else:
            self.respond(404, {"error": "not found"}, request_id)

if __name__ == "__main__":
    emit("startup", pid=os.getpid(), port=8000)
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Three endpoints to observe:

- `GET /`: normal request, returns HTTP 200 and an `X-Request-ID`.
- `GET /fail`: **intentionally returns HTTP 500** to inspect application logs **without killing the container**.
- `GET /health`: normally returns 200; if `/tmp/force_unhealthy` exists, returns 503. Docker's healthcheck hits this endpoint.

Note: every request, including healthchecks, emits a JSON log line. In production, logging every health probe can cause noise and bloat log volume; apply appropriate sampling/log-level policies. This sample server is single-process without TLS/auth, rate limiting, or full graceful shutdown; use only in a local lab.

### 6.3. `compose.yaml`

```yaml
name: compose-observe-lab

services:
  web:
    image: python:3.12-alpine
    command: ["python", "-u", "/server.py"]
    environment:
      SERVICE_LABEL: "web"

    # No custom image build needed; mount one lab file read-only.
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false

    # Expose only on local Docker host for the lesson.
    ports:
      - "127.0.0.1:18096:8000"

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 5s
```

Design notes:

- `command` runs Python unbuffered so logs appear promptly.
- `environment` supplies the service name for structured logs.
- The bind mount lets the app read `server.py` without writing back through the mount.
- `ports` publishes only on the **Docker host** IPv4 loopback; inside the container the app listens on `0.0.0.0:8000`.
- The healthcheck runs **inside the container** via `127.0.0.1:8000/health`, independent of the host-published port.
- `restart` is omitted so the lab cleanly distinguishes **unhealthy** from **process exit**.

On Compose versions that don't support `bind.create_host_path: false`, check your version; ensure `./server.py` is an **actual existing file** before running `up`.

### 6.4. Validate and Launch

```bash
docker context ls
docker compose version
docker compose config
docker compose up -d
docker compose ps
```

Wait until the healthcheck produces a result, then:

```bash
docker compose ps --all
docker compose logs --tail=20 --timestamps web
```

Initial observations to verify:

- Container `web` is `running`.
- Health status typically transitions `starting → healthy`.
- Logs show the `startup` event and `http_request` lines from `/health`.
- Host port 18096 is published to container port 8000/TCP.

If port 18096 is occupied, pick another **unused lab port** and substitute it consistently across URLs/commands below. Do not stop containers or services outside your project to "free" the port.

## 7. Lab: Watching Logs, State, and Event Streams Simultaneously

### 7.1. Prepare Three Terminals

Still in `compose-observe-lab`, open three terminals (or equivalent sessions) targeting **the same Docker context and Compose project**.

**Terminal A — stream logs continuously:**

```bash
docker compose logs --follow --tail=10 --timestamps web
```

**Terminal B — stream events continuously:**

```bash
docker compose events --json
```

**Terminal C — send requests and check state:**

```bash
docker compose ps
docker compose port web 8000
```

If you start the event stream **after** the container is already `up`, initial `create/start` events have already fired and won't appear in the new stream. That is not an error; trigger an intentional change in the steps below to emit new events.

### 7.2. Send a Successful Request

From the appropriate Docker host:

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/
```

Response normally includes `HTTP/1.0 200 OK`, an `X-Request-ID` header, and a JSON message. Terminal A prints an `http_request` line with `http_status: 200` and `path: "/"`; Terminal B **does not necessarily emit a new Docker event**, because a normal HTTP request is not a container lifecycle event.

This is direct proof that:

> **Application request logs** and **Docker lifecycle events** are two separate sources. Having no new event after a request **does not mean** the application received no request.

### 7.3. Trigger an HTTP 500 While the Container Stays Alive

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/fail

docker compose ps
```

`curl -i` lets you clearly inspect HTTP 500; omit `--fail` here so you don't confuse curl's exit code with the container's exit code.

Expected:

- App logs show `path: "/fail"` and `http_status: 500`.
- Container remains `running`, and the `/health` check can remain `healthy`.
- No `die`, `restart`, or `health_status: unhealthy` event is needed.

**Lesson:** A healthy container can still return HTTP 500 on business endpoints. Monitor error rates, traces, and SLOs alongside healthchecks.

### 7.4. Observe Events from a Restart

```bash
docker compose restart web
docker compose ps
docker compose logs --tail=20 --timestamps web
```

On restart, Terminal B typically receives lifecycle actions related to stop/start/restart depending on the Engine. Terminal A shows a new `startup` log. In `ps`, status returns to `running` and health is re-evaluated.

**Do not conclude** that a normal startup guarantees one fixed `restart` event name across every Engine; exact event sequences and output depend on runtime/Compose version. Rely on actually observed container IDs, timestamps, and health states.

### 7.5. Stop the Watchers Without Stopping the Service

In Terminals A and B, press `Ctrl+C` to stop `logs --follow` / `compose events`. These commands only **read data**; they are not the `web` process.

Verify:

```bash
docker compose ps
```

If `web` is still `running`, stopping the log/event streams did not stop the application. **Do not run `docker compose down`** when you merely want to exit a watch command.

## 8. Lab: Health Transition `healthy → unhealthy → healthy`

Healthchecks clearly illustrate the difference between **process still alive** and **probe failing**.

### 8.1. Create the Failure Flag Only Inside the Lab Container

While `web` is running:

```bash
docker compose exec web \
  sh -c 'touch /tmp/force_unhealthy'
```

The app sees `/tmp/force_unhealthy` and begins returning HTTP 503 on `/health`, while still serving `GET /` normally. This file lives in the **writable container filesystem**, not in the host bind source, and holds no data needing preservation.

Watch via:

```bash
docker compose logs --follow --tail=10 web
```

In another terminal:

```bash
docker compose ps
```

After consecutive failing checks per `interval`/`retries`, health transitions to `unhealthy`. Watch the event stream in another terminal if you want to catch the transition live:

```bash
docker compose events --json
```

If you start the event watcher **after** the transition has occurred, you might miss that event. Rely on `ps` and `inspect` as well.

### 8.2. Read Docker Engine Health Evidence

Get the current `web` ID:

```bash
docker compose ps -q web
```

Then:

```bash
docker inspect --format '{{json .State.Health}}' YOUR_CONTAINER_ID
```

Inside `State.Health`, look for:

- `Status: unhealthy` (or the latest corresponding status).
- `FailingStreak` incrementing across failed probes (per Engine semantics).
- Recent `Log` entries with non-zero exit codes and HTTP 503 error output.

Do not read `.State.Health.Log` if the container lacks a healthcheck or was already removed. Docker bounds the scope/length of health log history; it is not an infinite trace from the beginning of time.

### 8.3. Confirm the App Still Serves When Unhealthy

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/

curl --silent --show-error -i \
  http://127.0.0.1:18096/health

docker compose ps
```

You will see `GET /` returning 200 and `GET /health` returning 503 while the container remains `running`. This is **the point of the experiment**, not a Docker bug.

Important: standalone Docker Engine normally **does not automatically restart a container solely for being `unhealthy`** if the main process is still running. An orchestrator or external automation might apply its own remediation policy. Never use a health status alone to claim a restart occurred if events/inspect do not corroborate it.

### 8.4. Restore Normal Health

```bash
docker compose exec web \
  sh -c 'rm -f /tmp/force_unhealthy'

docker compose ps
```

After subsequent probes, health normally returns to `healthy`; logs show `/health` returning 200, and the event stream may emit `health_status: healthy`. You do not need to delete containers/volumes or change images to recover this lab.

If health does not recover, check `docker compose logs` and `docker inspect .State.Health`; the app might have failed for another reason or the source file might differ.

### 8.5. Comparing Health Failure vs. Process Exit

| Scenario | `docker compose ps` | App Logs | Docker Events |
| --- | --- | --- | --- |
| `GET /fail` returns 500 | `running`, possibly `healthy` | HTTP status 500 | No lifecycle event required |
| `force_unhealthy` file exists | `running (unhealthy)` depending on version | HTTP `/health` 503 | Can emit health status transition |
| `docker compose restart web` | Restart/starting/running | New `startup` log | Stop/start or equivalent events |
| Main process exits | `exited` or restart policy triggers | Possible error/exit message | Typically emits `die` |
| `docker compose up --force-recreate` | New instance `running` | Logs tied to new instance | Create/start and destroy of corresponding instances |

Exits due to killed processes, configuration errors, or OOM require dedicated evidence; **do not** deliberately trigger OOM on a shared machine just to demonstrate monitoring.

## 9. Lab: Restart, Recreate, and Old vs. New Logs

### 9.1. Restarting an Existing Container

```bash
docker compose ps -q web

docker compose restart web

docker compose ps -q web
```

Normally `restart` preserves the **container object/ID** and restarts the process inside it, so logs can remain tied to the current instance depending on logging driver/retention. Do not assume all state survives a restart; files in the container layer remain if the container isn't removed, whereas process memory is lost.

### 9.2. Forcing Compose to Create a Different Container

```bash
docker compose ps -q web

docker compose up -d --force-recreate

docker compose ps -q web
docker compose ps --all
```

This replaces the container object with a **new ID**. Without external log aggregation, logs from the old container may no longer be accessible via `docker compose logs` once the old object is destroyed, even if `docker events` showed `die/destroy`.

This is why post-deployment incidents require **collecting logs/events before removing/recreating where possible**, or relying on durable centralized logging. Do not run `--force-recreate` in production just to "see events," as it can cause disruption.

### 9.3. Flag Files in the Writable Layer Disappear After Recreation

In the lab, `/tmp/force_unhealthy` lives in the container filesystem. If that file exists when you run `--force-recreate`, it normally **does not carry over to the new container** because it isn't in a named volume or bind mount.

Thus, health can return to `healthy` after recreation **not** because a reload fixed the bug in the old container, but simply because the new container lacks the flag file. This shows why you must distinguish **runtime instance state** from **persistent state** during investigations.

### 9.4. `stop`/`start` vs. `down`/`up`

```bash
docker compose stop
docker compose ps --all

docker compose start
docker compose ps
```

`stop` keeps container objects, and `start` restarts them. `down` differs from `stop`: it normally **removes Compose-managed containers/networks** and can make old local Docker logs inaccessible.

When finished with the lab, after saving any needed results and stopping watchers:

```bash
docker compose down
```

Run this only inside **the exact `compose-observe-lab` project**. Never use `down -v` or `docker system prune` to clean up a lab; this lab creates no named volumes, yet broad volume-deletion habits are dangerous on other projects. `server.py` and `compose.yaml` on the host remain intact.

## 10. Observing Multiple Services and Cascading Dependency Errors

A Compose project can include `web`, `api`, `db`, and `worker`. A database outage can cause API timeouts, `web` returning HTTP 502, and `worker` retrying endlessly. Inspecting only `web`'s logs tells the operator that upstream failed, not why.

```mermaid
flowchart TD
    Client["Users"] --> Web["web"]
    Web --> API["api"]
    API --> DB["db"]
    API --> Queue["queue"]
    Worker["worker"] --> Queue
    Worker --> DB
    State["ps / inspect"] --> Timeline["Investigation timeline"]
    Logs["logs"] --> Timeline
    Events["events"] --> Timeline
    Metrics["metrics / traces"] --> Timeline
```

### 10.1. Correlating Logs Across Multiple Services

```bash
docker compose ps --all
docker compose logs --timestamps --since=15m --tail=200 web api db
```

**Illustrative timeline:**

```text
10:11:24  Docker event: db container started
10:11:25  db log: database recovery in progress
10:11:29  api log: request_id=R-123 db connection timeout
10:11:30  web log: request_id=R-123 status=502
10:12:10  Docker event: db health_status healthy
```

One hypothesis is that the API called the database before the database was ready. To confirm, check health history, app retries, migrations, networking, and real timestamps. Adjacent log lines **do not automatically prove causality**.

### 10.2. Replicas and Container IDs

A Compose service can have multiple replicas with **different container IDs**. If only one replica fails, `docker compose ps --all` can show healthy and unhealthy instances simultaneously. `docker compose logs api` can interleave logs across service instances.

Retrieve actual IDs via `docker compose ps -q api` and inspect the anomalous instance individually. Compose's replica/index filter flags can help where supported by your version, though never build an entire investigation workflow around a flag unverified with `--help`.

### 10.3. Startup Order Is Not Readiness

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER"]
      interval: 5s
      timeout: 3s
      retries: 10
```

This is a **structural template, not a verbatim runnable project**: the API image is a placeholder, the database needs init credentials/secrets/volumes, and the app needs proper retry/backoff. `depends_on` with `service_healthy` helps coordinate startup, yet **does not guarantee API recovery** if the DB drops later.

Combine Docker health transitions with application errors: `web` can be healthy while `api` returns 500, and `db` can be running before schema migrations finish.

### 10.4. Do Not Publish Ports Just for Internal Debugging

Two services on the same user-defined network can call each other by service name and container port **without publishing `ports`** to the Docker host. When diagnosing why `api` cannot reach `db`, inspect networks, DNS, listeners, credentials, and dependency logs instead of publishing `5432:5432` and risking exposing the database.

If testing from inside the network is needed, use an approved debug container/service with proper permissions rather than opening a public host endpoint just to check status.

## 11. Evidence-Based Compose Incident Runbook

An operational runbook should minimize recovery time while preserving traces and data. Start from **the right project/context**, rather than running `docker compose down` and hoping things come back working.

### 11.1. Step 1 — Identify Scope and Start Time

Record affected services, severity, start time with timezone, impacted customers/APIs/jobs, timeout/5xx symptoms, and whether any deployments or host restarts happened near that time.

```bash
docker context ls
docker compose version
docker compose ls
docker compose config --services
docker compose ps --all
```

Do not post full `docker compose config` output into public channels if YAML interpolates credentials into environment variables. Verify `-f`, `-p`, and the project directory when acting.

### 11.2. Step 2 — Capture State Before Recreation

```bash
docker compose ps --all
docker compose ps -q api

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  YOUR_CONTAINER_ID

docker inspect --format \
  '{{json .State.Health}}' YOUR_CONTAINER_ID
```

`YOUR_CONTAINER_ID` must be replaced with an actual ID. Once a container is deleted, `inspect` no longer has that instance's data. Record the snapshot timestamp so current state isn't confused with the past outage window.

### 11.3. Step 3 — Correlate Logs and Events

```bash
docker compose logs --timestamps --since=30m --tail=300 api db

docker events \
  --since 30m \
  --filter type=container \
  --filter label=com.docker.compose.project=YOUR_PROJECT
```

Replace `YOUR_PROJECT` with the real project. Docker events retain **bounded** history, and old container logs can disappear after destruction and logging-driver retention; empty results do not prove no incident occurred. For older incidents, query your persistent log/event collector.

### 11.4. Step 4 — Gather Metrics and Business Signals

```bash
docker stats --no-stream YOUR_CONTAINER_ID
```

Also cross-reference: request p50/p95/p99, error rate, throughput, retry counts; CPU quota/throttling, memory/OOM, PIDs, disk/volume, network/DNS, queue depth, and dependency latency.

**Example:** Exit 137 can result from a non-memory `SIGKILL`; verify `OOMKilled`, memory events, and runtime logs. Low CPU% with request timeouts can point to database/network I/O. Health `unhealthy` does not imply Docker Engine restarted the container.

### 11.5. Step 5 — Remediate Based on Supported Root Cause

| Cause | Controlled Action |
| --- | --- |
| Wrong config/command/env | Fix Compose, run `config`, apply `up -d`, and verify new config |
| DB not ready | Check health, startup dependencies, and app retry/backoff |
| Process crash due to code | Analyze logs/exit, roll back image/config per workflow |
| Memory OOM | Inspect peak memory/leaks, adjust limits/capacity with testing |
| DNS/network mismatch | Check network membership, service names, and listeners |
| Disk/volume full | Check storage owner/backups, manage retention per policy |
| Missing logs | Check stdout/stderr, log driver, retention, and collector |
| Misconfigured health probe | Adjust endpoint, timeout, retries based on empirical behavior |

Never restart/recreate production just to "generate an event to see what happens." Before any change, evaluate downtime, persistent data, authorization, rollback, and recovery verification.

### 11.6. Step 6 — Verify Recovery and Write Incident Report

After remediation, check `docker compose ps`, fresh logs, health, business HTTP endpoints, and p95/error/backlog metrics. `healthy` **does not automatically mean** user experience has fully recovered.

An incident report should capture:

| Field | Information to Record |
| --- | --- |
| Identity | Compose project, Docker context, before/after service/container IDs |
| Timeframe | Start, detect, mitigate, recover in UTC/timezone |
| Artifact | Image tag/digest, configuration, and source commit |
| State | Running/exited, health, OOMKilled, restart count |
| Logs & events | Redacted excerpts, timestamps, request IDs, event actions |
| Metrics | Error rate, latency, CPU/memory/dependency indicators |
| Conclusion | Evidence-backed root cause, remaining unknowns |
| Actions | Remediation, rollback, owner, and recurrence prevention |

If root cause isn't established, mark it **inconclusive** alongside hypotheses to verify. Never deduce root cause from a single error message.

## 12. Logging Drivers, Rotation, and Long-Term Observability

`docker compose logs` suits near-real-time troubleshooting, yet **is not a durable audit storage system**. After recreation/`down`, an old container's logs may no longer reside in the Docker daemon; Docker events also retain bounded history and can be lost on daemon/collector failure.

### 12.1. Long-Term Observability Pipeline

```mermaid
flowchart LR
    App["Service stdout/stderr"] --> Driver["Docker logging driver"]
    Driver --> Agent["Collector"]
    Agent --> Store["Central log store\nretention + access"]
    Docker["Docker Engine events"] --> EventAgent["Event collector"]
    EventAgent --> Store
    Metrics["App metrics/traces"] --> Monitor["Monitoring backend"]
    Store --> Alert["Incident lookup"]
    Monitor --> Alert
```

Depending on your organization, use an approved logging/telemetry collector; secure access to the Docker API and never grant full Docker socket access to an app just to read its own logs.

### 12.2. Log Rotation in Compose

Example of a service using Docker's `local` logging driver on a supporting Engine:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

`example/api:1.0` is a placeholder image. The `local` driver normally supports log rotation and `docker logs`/`docker compose logs`. Drivers like `json-file`, `journald`, `syslog`, remote logging, or `none` have different read/retention semantics.

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect --format \
  '{{json .HostConfig.LogConfig}}' YOUR_CONTAINER_ID
```

The daemon's default driver may differ from a Compose override. **Changing `logging` usually requires recreating the container**, not just `docker compose restart`. Check `docker compose config` and `docker inspect` before assuming the new logging config is active.

### 12.3. Retention and Disk Pressure

If an application writes continuously to stdout/stderr without daemon-side local log caps, the host disk can fill up and disrupt multiple containers. Conversely, rotating too aggressively can drop critical logs before on-call inspects them.

Define:

- Peak bytes/sec, max capacity, retention window, and log queryability after container removal.
- Log access permissions, token/PII masking, encryption, and access auditing where required.
- Correlation IDs, service/project names, container IDs, and timezone-aware timestamps.
- Collector reconnect and backpressure mechanisms.
- Storage independence so logs outlive restarts/recreations of the source service.

Local rotation is not backup, and Docker events do not replace deployment audit history.

### 12.4. Structured Logging and Correlation IDs

Sample JSON log line:

```json
{"timestamp":"2026-11-30T10:30:00Z","level":"ERROR","service":"api","event":"upstream_timeout","request_id":"req-482","upstream":"db","duration_ms":1500}
```

This is **illustrative data only**. Emit structured logs, propagate request IDs or trace IDs across services, and allow filtering by environment/instance. Never use correlation IDs as credentials. Avoid printing request bodies, `Authorization` headers, or sensitive environment variables.

### 12.5. Event Streams Can Miss or Duplicate Events

An event collector must handle reconnects, network drops, duplicate observations, and missing history across daemon restarts. Never rely on exactly-once delivery from `docker events` without collection-layer guarantees. When strong auditing is required, combine deployment records, host security logs, and authoritative audit sources rather than storing Docker lifecycle actions alone.

## 13. Security When Reading Logs, Inspect, and Events

### 13.1. Read-Only Observability Access Can Still Be Powerful

The Docker API grants extensive control over host and containers. Permission to call `docker logs`, `docker inspect`, or `docker events` in some setups comes bundled with broader administrative privileges than pure read-only. Avoid mounting `/var/run/docker.sock` into untrusted containers just to "watch Docker events."

Enforce least privilege, authentication/authorization on the logging system, and protect both the data plane and audit trail.

### 13.2. Data That Should Never Enter Logs

- Passwords, session cookies, Bearer tokens, private keys, and database credentials.
- Full request/response bodies containing PII or customer data.
- Unredacted `docker inspect .Config.Env` or `docker compose config` output when secrets are present.
- Healthcheck outputs containing passwords or CLI flags leaking tokens.
- Unsanitized raw user input that can cause log injection or break JSON lines.

Never turn your log aggregator into a secret store. Redact at the source, minimize retention to what is needed, and restrict viewer permissions.

### 13.3. Monitoring Must Not Worsen an Incident

`logs --follow` and `events` are observational commands, yet pulling huge log volumes from an overloaded Docker host still consumes CPU, network, and disk. Bound `--tail`/`--since`, scope by service/project, and avoid redundant duplicate collectors.

Do not infinitely auto-restart `unhealthy` containers without diagnosing root cause; it can cause restart storms, erase old container log context, and overload the DB. Establish clear alerting, triage, and remediation policies.

### 13.4. Preserve Data Before Cleanup

`docker compose down` removes project containers/networks and can cut off access to old container logs. `docker compose down -v` also deletes project-scoped named and anonymous volumes, risking business data loss.

Before post-incident cleanup: confirm project/context, collect needed logs/state/events, check backups/volume identity, agree on downtime/rollback, and act only with authorization. Never run `docker system prune` or `docker volume prune` to "fix" a failing healthcheck.

## 14. Common Troubleshooting Table for Compose Monitoring

| Symptom | Possible Cause | Appropriate Verification Step |
| --- | --- | --- |
| `docker compose ps` misses expected service | Wrong project, wrong Docker context, or container exited | `docker context ls`, `compose ls`, `config --services`, `ps --all` |
| `ps` shows `Up` yet HTTP returns 500 | Process alive, business/dependency error inside app | `compose logs`, HTTP error metrics/traces, request ID |
| `running (unhealthy)` | Probe failing while PID 1 hasn't exited | `inspect .State.Health`, probe output, HTTP endpoint |
| `unhealthy` yet container doesn't auto-restart | Standalone Engine doesn't restart solely on health fail | Check restart policy/process exit; not a Compose bug |
| Container `restarting` continuously | Crash, bad command, permissions, OOM, or restart policy | `logs`, `inspect .State`, exit/OOM, runtime config |
| `ExitCode=137` | Process received SIGKILL; OOM or external source | `OOMKilled`, cgroup memory events, kernel logs, operator actions |
| `docker compose logs web` empty | App logs to file, unsupported log driver, no output yet, wrong project | `logs`, `HostConfig.LogConfig`, app log config, `ps --all` |
| `logs --follow` never exits | Streaming mode by design | Press `Ctrl+C` to stop watching; don't run `down` |
| Logs have timestamps yet order is confusing | Clock skew, buffering, multi-service/replica logs, collector lag | Sync UTC, attach IDs, compare timestamps/correlation |
| No `start` event after opening watcher | Start happened before subscription | Trigger a new lab event; `docker events --since` if history remains |
| Too many Docker events from other services | Missing project/container filters | `--filter type=container` + `label=com.docker.compose.project=...` |
| `docker compose events --json` fails parser expectations | Different Compose version/format | `compose events --help`, inspect real output, versioned parser |
| `die` event with no error logs | Process killed, buffered logs unflushed, driver/retention limits | `inspect` while object exists, cgroup, daemon logs, external collector |
| Old logs lost after `up --force-recreate` or `down` | Old container destroyed; local logs unreadable | Central log collection; collect evidence before recreate |
| Health stays `starting` for long time | Slow app startup or misconfigured healthcheck/timeout | Health logs, startup logs, `start_period`, dependencies |
| Changed healthcheck in Compose yet status unchanged | Old container not updated/recreated | `compose config`, `up -d` in right project, new `inspect` |
| `docker compose restart` didn't apply new ENV | Restarts process inside existing object | Apply Compose config via recreate, re-inspect |
| One replica healthy, another unhealthy | Instance-level issue, uneven workload distribution | `ps --all`, IDs, individual `State.Health`, per-replica logs |
| Container logs grow huge, host disk full | Missing log rotation/retention | Logging driver/options, disk metrics, external collection |
| Docker `oom` event yet app logged no exception | Kernel killed process before app could log | Memory events, `OOMKilled`, runtime logs; fix memory usage |
| `unhealthy` alerts flapping | Overly sensitive probe, slow dependency, resource throttling | Probe history, latency, retries/interval/timeout, SLO |
| `compose logs` shows errors while `events` is silent | Application error didn't alter Docker lifecycle | Expected observability model; use app logs/metrics |
| Docker CLI talking to remote host | `localhost`/project/paths differ from expected host | `docker context ls`, host endpoint, and permissions |
| Event collector lost events after restart | Docker event stream isn't infinitely durable | Use collector with reconnect/retention and other audit sources |

### 14.1. Diagnose in Order Rather Than Guessing from One Signal

**Short workflow:**

1. Identify **daemon + project + service**.
2. Read `docker compose ps --all` for states and container IDs.
3. Read `docker compose logs --timestamps --since ...` for the service and dependencies.
4. If healthcheck exists, inspect `.State.Health`; if exited, inspect `ExitCode/OOMKilled/RestartCount`.
5. Check project-scoped Docker/Compose events for state transitions.
6. Correlate logs with request metrics, deployment timeline, and resource telemetry.
7. Propose/apply config changes only after stating **hypothesis, evidence, impact scope, and verification plan**.

### 14.2. When Must You Look Beyond Docker Compose?

If `ps`, logs, and events look clean yet users still see timeouts or wrong data, also investigate:

- DNS/network routes and published ports/ingress outside the Docker host.
- External databases, caches, queues, or SaaS dependencies outside the Compose project.
- TLS/certificates, HTTP 4xx/5xx, authentication/authorization.
- Storage/volume permissions, I/O latency, disk pressure.
- Host CPU/memory cgroups, Docker daemon, kernel, networking/firewall.
- p95/p99 metrics, distributed traces, and payload validation.
- Client retries, DNS caching, stale connections, or load balancer behavior.

**Compose monitoring is one observability layer**, not a complete guarantee of system quality or security.

## 15. Case Studies, Questions, and Monitoring Checklist

### 15.1. Scenario A — `running` Yet Customers Report Errors

`docker compose ps` shows `api` is `running (healthy)`. Over the past 5 minutes HTTP 500s spiked, and logs show `database connection refused`.

**Task:** Explain why `healthy` does not prove the API meets SLOs. Pick commands to inspect `api` and `db` logs over the same time window, verify network/service names, DB state/health, and correlation IDs.

### 15.2. Scenario B — HTTP 503 on Healthcheck Without Restart

In the Section 8 lab, `/tmp/force_unhealthy` exists. `docker compose ps` shows `unhealthy` after probes, yet the container stays `running` and `GET /` still returns 200.

**Task:** Distinguish process state from health state. Must a `die` event appear? Does `restart: on-failure` handle every healthcheck failure? What is the minimal-scope recovery in the lab?

### 15.3. Scenario C — Cannot Find Logs After Deployment

After `docker compose up -d --force-recreate`, `web` has a new ID. The operator needs error logs from the old container, yet `docker compose logs web` only shows new logs.

**Task:** Explain the difference between service identity and container instance, and the impact of destruction/retention on logs. Propose a log collector/central store and recording image digests, container IDs, and timestamps for long-term investigation.

### 15.4. Scenario D — Exit 137 Under Rising Load

A worker exits with 137 and restarts. The Docker host recorded lifecycle events; there is no application stack trace.

**Task:** Can OOM be confirmed from 137 alone? What should you inspect across `.State.OOMKilled`, memory cgroup events, daemon/kernel telemetry, and deployment actions? Why doesn't a restart policy replace fixing a memory leak?

### 15.5. Scenario E — Missing Events Due to Late Subscription

An operator runs `docker compose events --json` **after** an incident ends and sees no `start` event for the old container.

**Task:** Why doesn't a live event stream contain full history? What does `docker events --since` help with and what are its limits? Which systems should retain long-term evidence?

### 15.6. Scenario F — Interleaved Logs Across Multiple Replicas

Service `api` has three replicas. `docker compose logs api` shows both HTTP 200 and bursts of HTTP 500, yet only one replica shows `unhealthy`.

**Task:** Why can't the whole service be treated as uniform? How do you list container IDs with `ps -q`, inspect each instance, and correlate request IDs in logs to isolate the failing replica?

### 15.7. Scenario G — Excessive Logs Filling Disk

An image logs every request body to stdout. The Docker daemon uses a logging driver with unsuitable local retention, filling the host disk over time.

**Task:** What needs changing in logging policy, redaction, sampling, and rotation? Why aren't deleting all volumes or running `docker system prune` valid fixes for log explosions? What data protection does the log collector require?

### 15.8. Self-Check Questions

1. What two different questions do `docker compose ls` and `docker compose ps` answer?
2. Does a service name imply a permanent container ID?
3. Why check `docker context ls` before acting?
4. Why doesn't `running` prove an app is ready or meeting SLOs?
5. How does `State.Status` differ from `State.Health.Status`?
6. Is `ExitCode=137` enough to prove a container hit OOM?
7. Does one container's `RestartCount` include all service recreations?
8. Which states does `docker compose ps --all` prevent missing?
9. Does `docker compose logs --follow` exit automatically after printing current logs?
10. What problems do `--tail` and `--since` mitigate when reading logs?
11. Why do UTC/timezones and request IDs matter when correlating logs across services?
12. Must an ordinary HTTP 500 emit a Docker lifecycle event?
13. How does `docker compose events --json` differ from `docker compose logs` in data type?
14. How does `docker events --filter label=com.docker.compose.project=...` narrow scope?
15. Why isn't the event stream a durable audit database?
16. When `unhealthy`, does standalone Docker Engine always auto-restart?
17. Does an HTTP `/health` check prove business endpoints are healthy?
18. Why might old container logs disappear after recreate/`down`?
19. How do `docker compose restart` and `docker compose up --force-recreate` differ on instance identity?
20. How do you check a container's actual logging driver via `docker inspect`?
21. Is log rotation the same as backup/log archival?
22. Why must tokens and passwords never be written to stdout/stderr?
23. How does a `request_id` help trace errors across web/API/database?
24. When should you inspect cgroups/`docker stats` rather than logs alone?
25. Why is `docker compose down -v` dangerous while investigating a production service?
26. Which workflow ensures configuration changes were applied and the service recovered?
27. Why can multiple replicas of the same service show different health and logs?
28. Which failure types require looking outside Docker Compose monitoring?

### 15.9. Checklist Before Operating a Compose Project

- [ ] Docker context, project name, `-f`/`-p`, and service names confirmed.
- [ ] Know `docker compose ps --all` and how to retrieve per-replica container IDs.
- [ ] Meaningful healthcheck exists; readiness/liveness/SLO distinguished.
- [ ] Stdout/stderr logging enabled with consistent format/timezone and request/trace IDs.
- [ ] Can inspect logs by `service`, `--tail`, `--since`, and `--timestamps`.
- [ ] Aware `logs --follow`/`events` are streams; know how to stop watching without stopping services.
- [ ] Know how to inspect `.State.Health`, `ExitCode`, `OOMKilled`, and `RestartCount`.
- [ ] Know how to filter Docker Engine events by project label on multi-project hosts.
- [ ] Collector/retention exists for logs/events that must survive container recreation.
- [ ] Logging driver, rotation, and disk caps reviewed.
- [ ] Logs avoid leaking passwords/tokens/private keys/PII; read permissions controlled.
- [ ] Application metrics track request error rate, p95/p99, throughput, retries, and backlog.
- [ ] Resource telemetry covers CPU/memory/PIDs/I/O with alerts for restarts/OOM/disk pressure.
- [ ] Incident runbook collects evidence before fixing/recreating where feasible.
- [ ] All changes and rollbacks tested against **actual application outcomes**.
- [ ] Never run `down -v`, `prune`, or delete volumes to "fix" an uninvestigated incident.
- [ ] Alert recipients and environment permissions clearly assigned.

### 15.10. Quick Tool Selection Table

| What You Need to Know | Starting Tool | Additional Verification |
| --- | --- | --- |
| Which projects/services are running? | `docker compose ls`, `ps --all` | `docker context ls`, `config --services` |
| What recent app errors were logged? | `docker compose logs --since=10m --tail=100 SERVICE` | Correlation ID, dependency logs |
| Is the container healthy? | `docker compose ps` | `docker inspect .State.Health` |
| Why did the container exit? | `docker compose ps --all` | `ExitCode`, `OOMKilled`, kernel/cgroup logs |
| When did the container start/stop/recreate? | `docker compose events` | `docker events --since`, deployment records |
| How are CPU/RAM/PIDs doing? | `docker stats` | Cgroup counters, application metrics |
| Where are old logs after deployment? | Central log store if configured | Retention/collector/container lifecycle |
| Is recovery sufficient? | `ps` + health + logs | Client smoke test, error rate, latency, and SLO |

**Key Takeaway:** Operating Compose requires inspecting **state** with `docker compose ps`/`docker inspect`, **logs** with `docker compose logs`, and **lifecycle events** with `docker compose events` or project-filtered `docker events`. These three sources do not replace one another: `running` does not guarantee `healthy`, `healthy` does not guarantee error-free requests, and the event stream does not store full logs or infinite history. Correlate timestamps, container IDs, service names, and request IDs for evidence-based diagnosis; combine with metrics/health/SLOs, protect sensitive data, and preserve logs before recreating or cleaning up when needed.
