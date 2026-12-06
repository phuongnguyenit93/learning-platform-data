# A `running` container state is different from a ready service

## Objectives and context

In the **Healthchecks and startup** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, learners need to distinguish between a container started by Docker Engine and a **service capable of handling requests successfully**. This seemingly small difference is often the root cause of deployment incidents: a container is `Up` but the API returns HTTP 503, the database has not finished applying migrations, the application has opened its socket but has not loaded its cache yet, or a reverse proxy sends traffic too early.

Dockerfile, BuildKit, Compose, and Docker operational mechanisms provide tools to express and observe this difference. **`HEALTHCHECK`** generates a health signal for a container; Compose can use the `service_healthy` condition to wait for a dependency during startup. However, a Docker healthcheck is not a system that guarantees every transaction succeeds, nor does it automatically replace retry mechanisms, load balancing, orchestration, or monitoring.

After this lesson, you will be able to:

1. Distinguish container lifecycle states (**created, running, exited, restarting**) from healthcheck states (**starting, healthy, unhealthy**).
2. Explain why `docker run -d`, `docker ps`, a published port, and an alive PID 1 process are **not sufficient proof** of readiness.
3. Identify the distinct purposes of a **startup check, liveness check, and readiness check**; recognize that Docker Engine provides a single health status rather than three separate probe types like some orchestrators.
4. Define `HEALTHCHECK` in a Dockerfile using `CMD`/`CMD-SHELL`, choosing `interval`, `timeout`, `retries`, `start_period`, and the optional `start_interval` depending on supported versions.
5. Inspect `.State.Health.Status`, `.State.Health.FailingStreak`, `.State.Health.Log`, Docker events, and application logs to explain the actual runtime state.
6. Build and run an HTTP server demonstrating **`/live` returning 200 while `/ready` returns 503 during warm-up**, and verify `running` and `unhealthy/healthy` behavior.
7. Use Compose `healthcheck`, `depends_on.condition: service_healthy`, and `docker compose up --wait` with accurate expectations.
8. Explain why a restart policy does not mean auto-restarting on `unhealthy`, and how to implement applications resilient to temporarily unavailable dependencies.
9. Design least-privilege probes with bounded timeouts that do not leak secrets or cause resource overload.
10. Diagnose startup failures by layer: process, listener, readiness logic, dependency, DNS/network, volume/permission, and resource pressure.

> **Key takeaway:** `running` means Docker sees that the container's main process is still active. `ready` means the application meets the readiness criteria **that you have defined and verified**. There is no automatic inference from one state to the other.

## 1. Docker manages processes, not your application's business logic

Docker Engine creates a container from an image and tracks the main process configured via `ENTRYPOINT`/`CMD`. While that process exists, the container is usually in the `running` state; when it exits, the container transitions to `exited` or may enter a `restarting` loop depending on the restart policy. Docker Engine **cannot know** from PID 1 alone whether the application has connected to the database, finished loading an ML model, completed migrations, or started accepting HTTP requests.

Example of a Java application:

```text
00:00  docker run -d ...                 Docker returns container ID
00:01  JVM starts running                Container: running
00:02  HTTP server opens socket :8080    Can accept TCP connections
00:04  Warming up JIT and caches         Some requests still fail
00:08  DB connections/migrations done    Readiness begins
00:09  Load balancer can send traffic    If routing system uses readiness
```

These timestamps are illustrative only. Startup timing depends on the machine, image, resources, data, network, storage, and dependencies. The goal is not to hardcode `sleep 9` and assume the system is always ready, but to **define a verifiable signal**.

### 1.1. States that must be separated

| Concept | State source | What it tells you | What it does **not** prove |
| --- | --- | --- | --- |
| `created` | Docker container lifecycle | Container has been created | Process has started |
| `running` | Docker `.State.Running` / `Status` | Container main process is still running | Service is accepting requests successfully |
| `exited` | Docker `.State.Status` | Main process has terminated | Why the app died, or whether data is safe |
| `restarting` | Docker lifecycle/restart policy | Docker is attempting to restart it | Service will be ready after restart |
| `starting` | `.State.Health.Status` | Healthcheck is in the pre-conclusion phase | Application is definitely broken |
| `healthy` | `.State.Health.Status` | Recent probe passed the check criteria | Every request, endpoint, and dependency is working |
| `unhealthy` | `.State.Health.Status` | Enough consecutive probe failures occurred per config | Main process exited or container was restarted |
| No health status | Image/container has no probe configured | Docker does not evaluate healthcheck | Service is healthy or unhealthy |

`running` and health status **coexist**. You can encounter `running + starting`, `running + healthy`, or `running + unhealthy`. A container without a healthcheck normally shows only `Up ...`, without `healthy`; do not infer "no probe means healthy by default."

### 1.2. Observing via Docker CLI

```bash
docker ps
docker ps -a

# Read lifecycle state and running status:
docker inspect <container-name> \
  --format 'Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}}'

# When the container has a healthcheck:
docker inspect <container-name> \
  --format '{{if .State.Health}}Health={{.State.Health.Status}}{{else}}Health=not-configured{{end}}'
```

`<container-name>` is a placeholder; replace it with the real name/ID. If `docker ps` prints `Up 25 seconds (unhealthy)`, it means **the container is still up** while the health probe is failing. If you do not see `(...healthy)` in the `STATUS` column, the image may simply lack a healthcheck definition rather than having a formatting error.

Some CLI versions support the `HealthStatus` field in `docker ps --format`. However, `.State.Health` via `docker inspect` is the detailed inspection method, including probe log entries if recorded.

## 2. Startup, liveness, and readiness answer three different questions

Many orchestration platforms distinguish between **startup probes**, **liveness probes**, and **readiness probes**. In standard Docker Engine, `HEALTHCHECK` is **a single general-purpose probe** that produces one health status, so you must choose a check target suited to how the system consumes the result.

| Check type | Business/operational question | Example | Action on failure (depends on orchestrator/policy) |
| --- | --- | --- | --- |
| Startup | Has the long initialization phase finished? | Migration/schema/model load/ready flag | Temporarily avoid counting liveness failures during startup |
| Liveness | Can the process still make progress without being stuck? | Responsive event loop, non-deadlocked worker | May restart an instance that truly cannot recover |
| Readiness | Should **new traffic be sent** to this instance? | HTTP `/ready` checking essential components | Remove from traffic rotation until recovered |

**Dockerfile `HEALTHCHECK` does not independently define these three probes.** You can use `/ready` as the health command when Compose needs to wait on a dependency. With Kubernetes or another orchestrator, you can declare separate liveness/readiness/startup probes according to that platform's model. Do not equate a Docker healthcheck with Kubernetes probes.

### 2.1. `live` does not equal `ready`

Suppose an HTTP server is already listening on port 8080:

```text
GET /live  → HTTP 200  { "alive": true }
GET /ready → HTTP 503  { "ready": false, "reason": "warming-up" }
```

The server **is alive** and capable of returning HTTP responses, yet it still declines to report itself as ready. A live API that cannot reach a critical database may also be not ready. Conversely, a secondary dependency not required for every request does not necessarily have to fail readiness for the entire service: the criteria must match the actual ability to serve users.

### 2.2. Why checking only a TCP port is not enough

```text
TCP connect :8080  → succeeds
GET /ready         → HTTP 503
POST /payments     → fails if DB is not ready
```

An open port only proves that the kernel/application is accepting connections on that endpoint; it does not guarantee application state or transactions. Choose an HTTP readiness endpoint or a check that is meaningful for the workload, while avoiding heavy read/write requests on every healthcheck.

### 2.3. Why `/live` should not depend on every dependency

If `/live` fails solely because a database temporarily loses connectivity, an orchestrator with a liveness-based restart policy could continuously restart **every API instance**, increasing load on the DB and prolonging the outage. Liveness should reflect **the process's ability to self-recover**; readiness can mark the instance as "do not receive traffic" when a required dependency is unavailable. In standalone Docker Engine, operators still need to design clearly which consumer will act on the healthcheck.

### 2.4. State diagram during startup

```mermaid
flowchart LR
    C["Container created"] --> R["Process started<br/>State: running"]
    R --> S["Health: starting"]
    S -->|"Probe passes"| H["Health: healthy"]
    S -->|"Enough consecutive failures<br/>outside grace period"| U["Health: unhealthy"]
    H -->|"Enough consecutive failures"| U
    U -->|"Probe succeeds"| H
    R -->|"PID 1 exits"| E["State: exited/restarting<br/>per restart policy"]
```

Key point to remember: a passing probe can transition the health status to `healthy`; after a configured number of consecutive failures, it can transition to `unhealthy`; **the container's state remains `running` throughout these health transitions** as long as PID 1 has not exited.

## 3. Dockerfile `HEALTHCHECK`: declaring a meaningful check

A Dockerfile provides the `HEALTHCHECK` instruction so Docker Engine runs a periodic probe command inside the container. That command exits with a status code:

- **`0`**: check passed.
- **`1`**: check failed.
- **`2`**: reserved value; should not be intentionally used as an exit status in healthchecks.

Example:

```dockerfile
FROM alpine:3.22
RUN apk add --no-cache curl
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:8080/ready || exit 1
```

This is **only an illustrative snippet** for healthchecks, without an actual application running on port 8080; a complete Dockerfile will be built in the lab below. `curl --fail` returns an error on HTTP 4xx/5xx (which does not mean it captures every HTTP error or overload condition). Using `--max-time` and `--timeout` prevents a hung probe from consuming resources indefinitely.

### 3.1. Parameters and default values

| Option | Meaning | Default per Dockerfile reference |
| --- | --- | --- |
| `--interval=30s` | Interval between normal periodic checks | `30s` |
| `--timeout=30s` | Maximum duration for **a single** probe run | `30s` |
| `--retries=3` | Number of consecutive failures required to mark unhealthy | `3` |
| `--start-period=0s` | Initialization window where failures are excluded from the streak | `0s` |
| `--start-interval=5s` | Probe interval **during the start period** | `5s` |

Per the current Dockerfile reference, `--start-interval` requires **Docker Engine 25.0+**; Compose also requires a version supporting the corresponding field. Check `docker version` and `docker compose version` before using it in a pipeline that must run on older Engines.

Docker schedules probes at appropriate intervals after container start and between completed probes; the timing is not an exact wall-clock guarantee. For probes that run close to their timeout, the total time to reach `unhealthy` can be longer than a simple `interval × retries` multiplication.

### 3.2. `start_period` does not mean "wait until finished before probing"

`start_period` gives the application time to initialize where **failed probes are not yet counted toward the `retries` threshold** during the grace period. Docker can still execute probes during that period, according to `start_interval` or the supported version's behavior.

An easily overlooked detail: **if a healthcheck succeeds during `start_period`, Docker considers the container successfully started**; subsequent failures can be counted toward the streak normally even if the full grace period has not elapsed. Therefore, do not write a probe that "returns 200 early just to pass" and expect Docker to keep ignoring later failures.

```text
20-second start period (example):

t=0      container running; health: starting
t=5      probe fails → not counted (within grace period)
t=10     probe fails → not counted
t=15     probe succeeds → health: healthy, ends grace protection
t=18...  probe fails → begins counting per normal rules
```

These timestamps illustrate the sequence only and do not guarantee exact Engine probe scheduling. To allow sufficient startup time, measure actual p95/p99 startup duration and choose a grace period with a safety margin, without hiding failures indefinitely.

### 3.3. `CMD` and `CMD-SHELL`: does a shell actually exist?

Two common forms:

```dockerfile
# Exec form: invokes executable directly, no shell expansion.
HEALTHCHECK --interval=30s --timeout=3s \
  CMD ["curl", "--fail", "--silent", "--max-time", "2", "http://127.0.0.1:8080/ready"]

# Shell form: can use ||, pipes, env expansion if a shell exists.
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl --fail --silent http://127.0.0.1:8080/ready || exit 1
```

In a Dockerfile, `HEALTHCHECK CMD` in shell form runs through the default shell inside the corresponding image. In minimal images such as `scratch`/distroless, **`/bin/sh`, `curl`, and `wget` may be absent**, so a `CMD-SHELL` probe can fail even though the application runs fine. You can use a small HTTP client binary included in the image, a dedicated check executable, or an exec-form probe using the appropriate runtime/tool; do not install a shell and bulky utilities just to run probes without evaluating image security.

### 3.4. An image has only one effective HEALTHCHECK

A Dockerfile can contain multiple `HEALTHCHECK` instructions across stages or from base images, but **in a final image/stage only the last healthcheck takes effect**. `HEALTHCHECK NONE` disables an inherited healthcheck when there is an approved reason.

```dockerfile
FROM example/base-with-healthcheck:1.0
HEALTHCHECK NONE
```

This example shows syntax only; do not disable a useful probe in production simply to avoid seeing `unhealthy` in `docker ps`. Fix the probe itself or the underlying issue it reflects.

### 3.5. What a healthcheck does not do automatically

`HEALTHCHECK` **does not automatically**:

- Publish ports to the host.
- Guarantee the application receives requests from external networks.
- Enable/disable load balancer routing in standalone Docker Engine.
- Restart the container when its status becomes `unhealthy`.
- Fix dependencies/databases or execute migrations.
- Guarantee that all endpoints/APIs/transactions succeed.

It is an **observability signal**; acting on that signal requires a consumer or orchestrator with explicit rules. Docker Compose, Swarm, Kubernetes, and external monitoring behave differently; do not assume one mechanism behaves like another.

## 4. Docker restart policy does not self-heal `unhealthy`

Docker provides restart policies such as `no` (default), `on-failure`, `always`, and `unless-stopped`. These primarily govern the **container process lifecycle**: process exit or daemon/container restarts according to configured rules. Healthcheck is a mechanism for checking **while the container is running**.

| Scenario | Docker container state | Docker health | Effect of restart policy on standalone Docker Engine |
| --- | --- | --- | --- |
| PID 1 still running; probe fails `retries` times | `running` | `unhealthy` | **Does not auto-restart** solely for being unhealthy |
| PID 1 exits with exit code 1 | `exited`/`restarting` | No active running-process health | `on-failure`, `always`, `unless-stopped` may restart per policy |
| PID 1 exits with exit code 0 | `exited`/`restarting` | No longer ready | `on-failure` normally does not restart; `always`/`unless-stopped` may |
| Container manually stopped by operator | `exited` | Health probes stop running | Restart policies have specific rules for manual stops |
| HTTP endpoint returns 503, PID 1 still alive | `running` | May become `unhealthy` | Does not recover app unless an external system acts on health status |

Example:

```bash
docker run -d --name my-api --restart unless-stopped \
  --health-cmd 'exit 1' \
  --health-interval 5s --health-retries 2 \
  example/my-api:1.0
```

`example/my-api:1.0` is a placeholder; this is **not** a runnable lab. If the main process keeps running, the `exit 1` healthcheck can mark it `unhealthy`, yet **the restart policy will not restart it due to healthcheck failures**. You must fix the demo probe or the application rather than expecting Docker to loop-restart it.

### 4.1. Avoiding harmful restart loops

Sometimes operators want to "kill/restart any unhealthy container." While useful for unrecoverable errors, applying this mechanically is dangerous: a slow DB, transient DNS disruption, or temporarily degraded upstream can cause all application containers to restart simultaneously, triggering a **restart storm**.

For workloads with external dependencies, prefer:

- Retries with **exponential backoff + jitter** for retryable transient errors.
- Bounded timeouts, connection pools, and connection limits.
- Separating liveness from readiness so recoverable processes are not restarted.
- Keeping state/transaction data in durable storage so data is not lost on instance restart.
- If using an orchestrator with health-based replacement policies, configure them carefully and measure actual impact.

### 4.2. Restarts cannot fix broken images or configuration

For example, the application binds `127.0.0.1` by mistake, lacks a CA certificate, lacks permissions to read a mounted secret, or has a wrong database URL environment variable. Repeated restarts will simply repeat the failure. Check `docker logs`, `docker inspect`, the app listener, and health logs; fix the configuration in the image/Compose and recreate through a versioned workflow.

## 5. Checking health status with `docker inspect`, `docker ps`, and `events`

### 5.1. Reading status and failing streak

```bash
docker ps
docker ps --format 'table {{.Names}}\t{{.State}}\t{{.Status}}'

docker inspect <container> \
  --format 'Process={{.State.Status}} Running={{.State.Running}}'

docker inspect <container> \
  --format '{{if .State.Health}}Health={{.State.Health.Status}} FailingStreak={{.State.Health.FailingStreak}}{{else}}Health=not-configured{{end}}'
```

`FailingStreak` is the number of consecutive probe failures tracked by Docker to decide when to transition to `unhealthy`; do not interpret it as the total error count since container creation. Failures during `start_period` follow separate counting rules, and a single success can return health to `healthy`.

### 5.2. Reading probe history

```bash
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no healthcheck{{end}}'

# Read the effective healthcheck configuration:
docker inspect <container> \
  --format '{{json .Config.Healthcheck}}'
```

`Health.Log` typically includes `Start`, `End`, `ExitCode`, and `Output` for a limited number of recent probes; it is **not an unlimited full audit history**. The Dockerfile reference notes that probe output is length-limited (currently usually keeping up to roughly the first 4 KB). Never output API tokens, connection strings, private headers, or full response bodies to stdout/stderr of health commands, as that data can be stored in Docker inspect and scraped by observability systems.

### 5.3. Health events

Docker emits `health_status` events when the health status changes. You can monitor them with:

```bash
# Run in a separate terminal, stop with Ctrl+C.
docker events --filter type=container --filter container=<container>
```

When the container transitions, events may appear such as `health_status: healthy` or `health_status: unhealthy`. Do not treat the event stream as long-term storage; for production investigations, forward events/metrics/logs to a proper observability system with controlled retention.

### 5.4. `docker logs` and health logs are two separate sources

```bash
# stdout/stderr of the container's main process:
docker logs --tail 100 <container>

# stdout/stderr of recent health commands:
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

If the application returns 503 on `/ready`, some web frameworks may log that request, but there is **no guarantee** every health probe appears in `docker logs`. Docker stores health probe output in `.State.Health.Log` independently of the main process's stdout/stderr. If a probe fails due to a missing executable or timeout, the root cause may be in the health log without the application ever knowing.

### 5.5. Inspecting an image's Healthcheck before running

```bash
docker image inspect <image:tag> \
  --format '{{json .Config.Healthcheck}}'
```

This shows whether the image inherits a healthcheck from its base image. When running via CLI or Compose, runtime settings can **override** the image's healthcheck, so after creating a container always inspect the **container** before concluding which configuration is actually in effect.

## 6. Lab: a service that is `running` but not yet `ready`

This lab builds **a pure Python standard-library web server**, requiring no database, no `curl` in the image, and no external packages. The server opens its HTTP socket immediately, always returns HTTP 200 for `/live`, but returns HTTP 503 for `/ready` during a configurable warm-up period. The Dockerfile defines a `HEALTHCHECK` calling `/ready`, allowing you to directly observe the difference between `running` and `healthy`.

**Prerequisites:** Docker Engine running Linux containers; compatible Docker CLI and Buildx/BuildKit; ability to pull `python:3.13-alpine`; a Bash shell on the host for the examples; host port `18081` available. Do not use a production daemon; the names `hc01-app`, `local/hc01-ready:1.0`, and the lab directory must be yours to manage.

### 6.1. Check the environment

```bash
docker context show
docker version
docker buildx version
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

If the name `hc01-app` or host port `18081` is already in use, do **not** delete someone else's process/container to free them. Use a different lab name/port and update the commands below consistently.

### 6.2. Create `app.py` in the lab directory

Create a dedicated directory `hc01-lab/` and place `app.py` inside it as follows:

```python
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED_AT = time.monotonic()
STARTUP_DELAY_SECONDS = float(os.getenv("STARTUP_DELAY_SECONDS", "18"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        elapsed = time.monotonic() - STARTED_AT
        ready = elapsed >= STARTUP_DELAY_SECONDS

        if self.path == "/live":
            status = 200
            payload = {"alive": True, "uptime_seconds": round(elapsed, 1)}
        elif self.path == "/ready":
            status = 200 if ready else 503
            payload = {
                "ready": ready,
                "uptime_seconds": round(elapsed, 1),
                "reason": "ready" if ready else "warming-up",
            }
        elif self.path == "/":
            status = 200
            payload = {"service": "hc01-demo", "ready": ready}
        else:
            status = 404
            payload = {"error": "not-found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    # Non-privileged container port; listener reachable via container interface.
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"Listening on :8080; startup delay={STARTUP_DELAY_SECONDS}s", flush=True)
    server.serve_forever()
```

Here, "warm-up" is simulated using `time.monotonic()`; the program does not sleep before opening the socket. This accurately demonstrates the scenario where **the listener exists and HTTP `/live` returns 200, yet readiness has not been achieved**. In a real application, readiness checks actual initialization state rather than just counting seconds.

### 6.3. Create the Dockerfile

In the same `hc01-lab/` directory, create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py /app/app.py

# No root needed: uses port > 1024 and Python standard library.
USER 10001:10001
EXPOSE 8080/tcp

# HTTP probe directly inside the container, no curl needed in the image.
HEALTHCHECK --interval=3s --timeout=2s --start-period=5s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).read()"]

CMD ["python", "-u", "/app/app.py"]
```

Design choices explained:

- `python:3.13-alpine` includes Python for both running the server and the health command; no need to install `curl` just for probing.
- `USER 10001:10001` runs the process unprivileged; the source file has standard read permissions so Python can open it. Avoid relying on named accounts that may not exist.
- `EXPOSE` only documents the container port, while the host port is published at runtime.
- The probe uses `urllib.request.urlopen`; when HTTP `/ready` returns **503**, Python raises `HTTPError` and `python -c` exits non-zero. When it returns 200, the command exits cleanly.
- `--timeout=2s` in Docker and `timeout=1` in the HTTP client bound hung probes.
- `--start-period=5s` is shorter than the 18-second warm-up so learners **can observe `unhealthy` even while the container keeps running**, before the probe transitions to `healthy`. Exact transition timing is not guaranteed due to probe scheduling.

Do not hardcode `STARTUP_DELAY_SECONDS` inside `HEALTHCHECK`; the same image can be launched with different warm-up durations via runtime environment variables.

### 6.4. Build the image once

From the parent directory of `hc01-lab/`:

```bash
docker build -t local/hc01-ready:1.0 ./hc01-lab
docker image inspect local/hc01-ready:1.0 \
  --format '{{json .Config.Healthcheck}}'
```

Docker CLI must connect to the intended Engine and a builder capable of exporting the image into the Docker image store. With the `docker-container` Buildx driver, if you use `docker buildx build` instead of `docker build`, you may need `--load` for a single-platform build:

```bash
docker buildx build --load -t local/hc01-ready:1.0 ./hc01-lab
```

You do not need to run **both** build commands; choose one matching your environment. Check `docker image inspect` before proceeding; a build remaining only in BuildKit cache may not yet exist in the local image store.

### 6.5. Run the container and publish a loopback port

```bash
docker run -d --name hc01-app \
  --publish 127.0.0.1:18081:8080 \
  --env STARTUP_DELAY_SECONDS=18 \
  local/hc01-ready:1.0

docker ps --filter name=hc01-app
docker port hc01-app
```

We do **not** publish `0.0.0.0:18081` because the lab only needs host-local HTTP testing. Actual loopback isolation still depends on Docker Engine/host networking; do not use this lab as a production service.

### 6.6. Compare both endpoints right after startup

Run promptly after `docker run` to catch the warm-up window:

```bash
# Both requests hit the host endpoint.
curl -i --max-time 3 http://127.0.0.1:18081/live
curl -i --max-time 3 http://127.0.0.1:18081/ready

docker ps --filter name=hc01-app
docker inspect hc01-app \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Streak={{.State.Health.FailingStreak}}'
```

Expect `/live` to return HTTP 200 and `/ready` to **initially return 503**, while the container remains `running`. `.State.Health.Status` may be `starting` or `unhealthy` depending on when you run the command. If you type slower than the warm-up period, `/ready` will already return 200/`healthy`; you can recreate the demo container to observe it again without changing the Dockerfile.

### 6.7. Read health logs and check after warm-up

```bash
docker inspect hc01-app \
  --format '{{json .State.Health.Log}}'

docker logs --tail 50 hc01-app

# Run after warm-up elapses or observe until ready.
curl -i --max-time 3 http://127.0.0.1:18081/ready
docker inspect hc01-app \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'
```

Once elapsed time exceeds `STARTUP_DELAY_SECONDS=18`, `/ready` returns HTTP 200; the next probe succeeds and health status transitions to `healthy` even if it was previously `unhealthy`. **Note:** an immediate HTTP 200 from `curl` does not mean Docker's health status has already updated; wait until the next healthcheck cycle.

### 6.8. Record status over time

If using Bash, you can observe multiple polls:

```bash
for i in 1 2 3 4 5 6; do
  docker inspect hc01-app \
    --format 'Process={{.State.Status}} Health={{.State.Health.Status}} Streak={{.State.Health.FailingStreak}}'
  sleep 3
done
```

Observation timing depends on host performance; output may skip a brief state, such as missing `unhealthy` if checks already recovered. What matters is recognizing that **`Process=running` does not necessarily match `Health=healthy`**. For long-term charting, use proper monitoring rather than a shell loop in production.

### 6.9. Test a failing probe while the application is ready

To see that the health command is independent of the app, create a **second lab container** from the same image without publishing a host port to avoid conflicts:

```bash
docker run -d --name hc01-badcheck \
  --restart unless-stopped \
  --env STARTUP_DELAY_SECONDS=0 \
  --health-cmd 'exit 1' \
  --health-interval 3s \
  --health-retries 2 \
  --health-start-period 0s \
  local/hc01-ready:1.0

docker inspect hc01-badcheck \
  --format '{{json .Config.Healthcheck}}'
```

Here Docker CLI **overrides** the image's probe with a command that intentionally fails. After scheduled failures, Docker can display:

```text
State.Status = running
State.Health.Status = unhealthy
```

Yet the Python server is still running; to verify the app directly, run:

```bash
# /ready can return 200 since STARTUP_DELAY_SECONDS=0,
# yet health command 'exit 1' still makes health=unhealthy.
docker exec hc01-badcheck python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).status)"

docker inspect hc01-badcheck \
  --format 'Process={{.State.Status}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}'
```

Expected result: HTTP 200 from `/ready` while `Health=unhealthy` once `exit 1` fails enough times; `RestartCount` does not increment **solely** because the healthcheck failed. This is an example of a **false negative**: a poorly written probe can report failure even while the service is serving normally.

If enough time has not passed for health to transition, check `.State.Health.Log` and wait a few cycles. Before finishing the lab, remove your own container:

```bash
docker rm -f hc01-badcheck
```

### 6.10. Clean up the main lab

After collecting status and logs:

```bash
docker ps -a --filter name=hc01

# Only after confirming the lab container you created:
docker rm -f hc01-app

# Only when no containers/Compose services still use this image:
docker image rm local/hc01-ready:1.0
```

**If you plan to continue with the Compose section in Section 7, keep `local/hc01-ready:1.0` until after finishing Compose.** Do not delete pre-existing containers/images with similar names. Do not run `docker system prune`/`docker volume prune` just to clean up an exercise.

## 7. Compose: a `running` dependency differs from a `healthy` dependency

A very common mistake when running multiple services:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - database
  database:
    image: example/db:1.0
```

This is a topology example, not a stack to deploy verbatim. Short-syntax list `depends_on` tells Compose to **start dependencies in order**, but **does not wait for the database to be ready to handle queries** just because its container transitioned to `running`. A database may need time to initialize its data directory, replay WAL, run migrations, or complete leader election.

### 7.1. Using `condition: service_healthy`

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: example/db:1.0
    healthcheck:
      test: ["CMD-SHELL", "db-health-command --ready || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
```

`db-health-command` is a **placeholder** that must be replaced with an appropriate check command **already present inside the database image**. Per Docker Docs, Compose waits for a dependency with `condition: service_healthy` to report healthy before creating/starting the dependent service. This solves **startup ordering**, not keeping an unstable database healthy forever.

If the dependency turns `unhealthy` **after the API has started**, Docker Compose does not automatically pause the API, detach networks, or restart all dependent services just because health status changed. The API still needs retries, connection-loss handling, and its own readiness logic.

### 7.2. Other `depends_on` conditions

| Condition | When is the dependency considered satisfied? | Suited for |
| --- | --- | --- |
| `service_started` | Dependency has been started per Compose semantics | Services with loose readiness coupling or built-in retry |
| `service_healthy` | Dependency healthcheck reports `healthy` | APIs depending on DB/cache that need initial readiness waiting |
| `service_completed_successfully` | A one-shot dependency finished successfully | Migration/init jobs that must run to completion |

Do not confuse a **migration job exiting 0** with a long-running service reporting `healthy`: they have different semantics. With `service_completed_successfully`, the dependency can **exit successfully**, and that exit is the desired condition.

### 7.3. Runnable Compose exercise reusing the lab image

While `local/hc01-ready:1.0` still exists, create `compose.yaml` in a **dedicated lab directory** (do not place it inside a production Compose project):

```yaml
services:
  dependency:
    image: local/hc01-ready:1.0
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).read()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 15s

  consumer:
    image: local/hc01-ready:1.0
    environment:
      STARTUP_DELAY_SECONDS: "0"
    depends_on:
      dependency:
        condition: service_healthy
    ports:
      - "127.0.0.1:18082:8080"
```

Both services here are **mock HTTP servers**, not a real consumer querying a database. `dependency` has a warm-up period, while `consumer` uses the same image to demonstrate **being started by Compose after the dependency becomes healthy**; the exercise does not prove real data-query logic.

Run when port 18082 is free:

```bash
docker compose config
docker compose up -d --wait --wait-timeout 90
docker compose ps
docker compose logs --timestamps dependency consumer

curl --max-time 3 -i http://127.0.0.1:18082/ready
```

`docker compose up --wait` (on supported Compose versions) waits for services to reach **running or healthy**, with services defining healthchecks evaluated by health status. It **does not replace an end-to-end check** of full business logic. `--wait-timeout 90` is a wait limit for this demo command; in practice, choose it according to your startup budget and CI timeout.

Thanks to `depends_on: condition: service_healthy`, Compose waits for `dependency` to satisfy the condition before starting `consumer`. When checking logs/timestamps, startup delay depends on scheduling; do not expect an exact 12.0-second boundary.

If you run `docker compose up -d` **without** `--wait`, Compose still enforces dependency conditions when creating services per the file, yet the command returning does not replace observing readiness across the project. Use `--wait` and an explicit application check when a pipeline needs a startup completion gate.

### 7.4. Clean up the demo Compose project properly

```bash
# Run inside the exact directory containing the lab compose.yaml:
docker compose ps
docker compose down

# Only after stopping other lab containers:
docker image rm local/hc01-ready:1.0
```

Do not run `docker compose down -v` by default if a real project has data volumes. This example declares no volumes, yet scoping cleanup carefully remains a good habit. If the Compose project uses an auto-generated name or you are in the wrong directory, `down` could affect another stack; verify `docker compose config` and `ps` first.

### 7.5. `depends_on.restart: true` is not auto-restart on unhealthy

In Compose long syntax, some versions support the option:

```yaml
depends_on:
  database:
    condition: service_healthy
    restart: true
```

`restart: true` **inside `depends_on`** relates to restarting the dependent service after an explicit update/restart of the dependency **managed directly by Compose**. It does **not** mean that if the database receives `Health=unhealthy`, Docker automatically restarts the API. Also do not confuse it with `services.<service>.restart: unless-stopped`, which is the container restart policy on process exit.

## 8. Designing a readiness endpoint that reflects serving capability

An ideal health endpoint answers **"should this instance receive more requests?"** without overloading the system itself. For an API, criteria may include server warm-up completed, route handlers registered, minimal connections to required dependencies established, or init tasks marked complete.

### 8.1. Condition matrix

| Condition | How should `/live` typically respond? | How should `/ready` typically respond? | Why? |
| --- | --- | --- | --- |
| Process running, loading essential cache | 200 if event loop can respond | 503 | Do not accept traffic before ready |
| Required DB temporarily unreachable | Can be 200 if API can still retry | 503 if every request requires DB | Avoid sending requests that will fail en masse |
| Auxiliary email system temporarily down | Can be 200 | Depends on business endpoints, may stay 200 | Do not block the whole API if email is optional |
| Process event loop completely deadlocked | May time out | May time out | If unable to progress, needs investigation/controlled restart |
| App serving fine but probe script broken | App may still be fine | Broken healthcheck exits non-zero | **False negative** caused by the probe |
| TCP port open but migration unfinished | Can be 200 | 503 | **False positive** if using TCP connect alone |

There is no universal rulebook for all applications. For instance, an API serving public endpoints that do not require the DB might still handle most traffic when the DB is down; readiness should reflect **SLA requirements and actual execution paths**. For a database, `pg_isready` proves the server is accepting connections at the protocol level, not that the schema is right or every business query will succeed.

### 8.2. Distinguishing "internal" vs "external" checks

Docker healthchecks run **inside the container**:

```text
Healthcheck: http://127.0.0.1:8080/ready
           ↳ verifies only the local listener + app readiness logic
```

An external network client traverses multiple layers:

```text
Client → DNS → load balancer → firewall → host published port
       → Docker network → application listener → response
```

**A local healthcheck returning 200 does not prove the entire system's ingress path works.** Therefore, deployment verification should include synthetic requests from the consumer's actual network or through the real proxy/LB. Conversely, if ingress is fine while local readiness fails, inspect the app/probe rather than blaming the network.

### 8.3. Do not let healthchecks break the system

A probe running every 1 second and executing a heavy database query can generate massive load across hundreds of containers. With 200 replicas, a 1-second interval, and each probe hitting the DB, total load can reach roughly 200 DB checks/second before counting retries, fan-out, or failures.

Good designs typically:

- Run **cheap**, deterministic checks with a timeout shorter than the interval.
- Avoid writing business data, running migrations, or performing actions with side effects.
- Avoid making a healthcheck endpoint trigger excessive downstream calls.
- Consider caching an internal readiness summary updated by the app, rather than querying every dependency on each check.
- Set interval/start-period to match startup duration and probe cost.
- Measure false-positive/false-negative rates during new rollouts.

### 8.4. Only rely on states that actually have a consumer

If a container runs standalone and nothing consumes `.State.Health.Status`, a healthcheck is still valuable for **observability and alerting**. However, if the goal is "do not route requests to unready instances," a router/load balancer/orchestrator must consume readiness signals or an equivalent routing mechanism.

For example, a reverse proxy statically configured to a hostname can still forward traffic to an `unhealthy` backend if the proxy knows nothing about Docker's health status. Never write in runbooks that **"because `HEALTHCHECK` is configured, the load balancer automatically removes failed instances"** without verifying the actual integration.

## 9. Slow startup and dependency loops: why `sleep` is not enough

### 9.1. Fixed-duration waits fail in two ways

Example:

```bash
sleep 10
exec /app/server
```

If the DB takes 20 seconds to become ready, the API still starts too early after 10 seconds. If the DB only takes 1 second, `sleep 10` wastes 9 seconds on every deploy. Startup time varies with CPU, disk I/O, caches, networking, resource contention, and actual load.

A better approach is **probing the actual condition** with an explicit deadline, such as when an app must wait for a dependency's TCP/HTTP readiness:

```sh
# Shell pseudocode: illustrates logic; check-ready command must actually exist.
deadline_seconds=60
while ! check-ready dependency:8080; do
  # Check timeout/deadline so we don't wait forever.
  # Can use bounded exponential backoff and jitter.
  sleep 2
done
exec /app/server
```

This is **not a verbatim runnable script**, because `check-ready` is a placeholder and the deadline is not enforced yet. In real applications, prefer retry logic in DB/HTTP client libraries or audited wait tools with clear retry budgets and failure modes. If the dependency can disappear after startup, **runtime reconnect/retry** must also be designed.

### 9.2. A startup gate does not guarantee permanent stability

Right after Compose sees the database become `healthy` and starts the API, the database can still restart, fail over, or suffer a network partition. Therefore:

- `depends_on: service_healthy` helps reduce **initial** race conditions.
- The API must handle runtime connection drops, manage pools/retries/timeouts, and avoid crashing indefinitely on transient errors.
- A healthcheck can transition from `healthy` back to `unhealthy` when a dependency temporarily fails.
- Orchestration/monitoring systems need rules to drain traffic or replace instances when appropriate.

### 9.3. Migrations or init jobs are a different kind of dependency

If an application needs to run a **one-time** database migration, configuring a job that exits with code 0 and using `service_completed_successfully` is better than turning the migration into a long-running daemon that reports healthy.

```yaml
services:
  migration:
    image: example/migrator:1.0
    command: ["./migrate"]

  api:
    image: example/api:1.0
    depends_on:
      migration:
        condition: service_completed_successfully
```

Images and commands are illustrative. In production, migrations also require idempotency, transaction/rollback safety, concurrency control, and schema compatibility during rolling deploys. Compose startup ordering does not prevent migrations from running concurrently across multiple projects/hosts.

### 9.4. Do not use healthchecks to handle graceful shutdown

Startup readiness and graceful termination are two separate problems. When deploying a new version, an old instance may need to **stop accepting new requests, finish in-flight requests, and then exit**. Docker provides stop signals and grace timeouts; orchestrators/load balancers may have separate drain logic.

A healthcheck returning 200 does not prove `SIGTERM` is handled properly. In the Docker lifecycle, check exec-form `ENTRYPOINT`, PID 1, `stop_grace_period`/`--stop-timeout`, and application signal handling. Do not confuse startup readiness with termination/draining.

## 10. Healthcheck performance and security

### 10.1. Every probe is a real workload

Docker executes the health command periodically inside the container. If that command starts a JVM, imports heavy Python modules, or makes multiple network calls, the probe itself can consume significant CPU/RAM—especially with a short `interval`. Measure healthcheck impact in an environment with the same resource limits.

| Setting | Risk | Principled selection |
| --- | --- | --- |
| Interval too short | Too many probes, wasted resources | Choose based on failure-detection target and resource budget |
| Timeout too short | False negatives when host is under load | Measure endpoint p95/p99 latency |
| Timeout too long | A hung probe lingers, slow detection | Use both client timeout and Docker timeout |
| Retries too low | Marks unhealthy on brief network jitter | Choose based on transient failure rate and SLO |
| Retries too high | Late failure detection | Measure MTTR / real detection latency |
| Start period too short | Reports unhealthy during normal warm-up | Measure actual startup duration |
| Start period too long | Hides prolonged startup failures | Set a bounded budget and monitor startup |
| Heavy probe | Worsens application health under load | Use lightweight endpoints and cached readiness summaries |

**An illustrative calculation:** With `interval=10s` and `retries=3`, it typically takes around three consecutive failing probes outside startup to turn unhealthy. However, you cannot treat `30s` as an exact detection bound: the first probe, execution duration, start interval, grace period, scheduler, and previous passes all affect the timeline.

### 10.2. Do not pass secrets into check commands

Avoid:

```dockerfile
# ANTI-PATTERN, for analysis only — never use real tokens.
HEALTHCHECK CMD curl -H "Authorization: Bearer my-secret-token" \
  http://127.0.0.1:8080/ready
```

Secrets in a Dockerfile/image metadata, process command lines, or health logs can leak. Likewise, do not print secrets/configs, HTTP headers containing tokens, or connection strings to stdout/stderr. If readiness must verify a private dependency, design an internal endpoint returning only **minimal aggregated state**, while dependency authentication is managed inside the app/secret store under scoped permissions.

Do not expose a **debug endpoint** capable of leaking database URLs/passwords and turn it into a healthcheck. An ideal `/ready` endpoint returns 200/503 with non-sensitive data, keeping internal infrastructure details off public ports unless necessary and properly protected.

### 10.3. Isolate health endpoints appropriately

An in-container healthcheck calling `127.0.0.1` avoids publishing extra ports to the host. If readiness must be called by an external load balancer, use an approved ingress path or internal proxy with appropriate policies. Do not assume a public HTTP endpoint is safe just because its path is `/health`.

If the container runs as a non-root `USER`, the health command must also have the executable, permissions, CA certificates, and rights required under that user. **Do not run healthchecks as root** or mount the Docker socket just to perform a simple HTTP check.

### 10.4. State-reporting probes should be stable and idempotent

- Do not perform critical write transactions inside a probe.
- Avoid automatically altering schemas or migrating data during healthchecks.
- Use `GET` or lightweight read queries that do not mutate state, matching the check's purpose.
- Define which app failures to report: dependency timeout, exhausted connections, heap overload, queue congestion, or incomplete startup.
- Test failure modes on `SIGTERM`, when a process is `OOMKilled`, and when dependencies recover.

For services handling sensitive data, evaluate the trade-off between deep functional checks and the risk of information disclosure or added load.

## 11. Troubleshooting table: container `Up` yet service unusable

An abnormal health status may reflect a **real application issue**, a **dependency issue**, a **broken probe command**, **environment differences**, or **resource timeouts**. Inspect logs and test requests from the proper namespace before elevating privileges or restarting everything.

| Symptom | Possible cause | Appropriate verification step |
| --- | --- | --- |
| Container `Up`, no `healthy`/`unhealthy` | Image has no HEALTHCHECK | `docker inspect ... .Config.Healthcheck`, verify whether consumers need health status |
| Stuck in `starting` for a long time | Slow startup; large start_period; probe failing; scheduler backed up | `.State.Health.Log`, app startup logs, metrics |
| `unhealthy` while `/ready` returns 200 when called later | Health status updates periodically; probe hits different path/protocol; probe broken | Check each `ExitCode`/`Output`/timestamp |
| `/live` returns 200, `/ready` returns 503 | App alive but not ready or required dependency unreachable | Startup logs, init state, DB/network |
| `exec: "curl": executable file not found` | Minimal image lacks curl | Switch probe to an available executable; use proper exec form |
| `sh: not found` or exit code 127 | CMD-SHELL requires a shell absent from the image | Use exec form; inspect base image |
| Probe exits 0 while API actually fails | Probe too shallow, checking only port/liveness | Define meaningful readiness criteria |
| Probe always 503 despite healthy app | Health endpoint misprotected or probe app logic broken | Test endpoint inside container, inspect app logs and auth policy |
| Health flips between `healthy` and `unhealthy` | Flapping dependency, timeout too short, high load | Metrics/latency, logs, data-driven tuning |
| `docker run` succeeds but `curl localhost` fails | Port not published, wrong host port, listener bound to container loopback, firewall | `docker port`, `.NetworkSettings.Ports`, app listener |
| Compose short `depends_on` fails DB at API start | Waits only for DB container start, not readiness | `service_healthy` + DB probe + API retries |
| `depends_on: service_healthy` waits forever or times out | Dependency never becomes healthy; missing probe tool; hung migration | `docker compose ps`, `inspect Health.Log`, dependency logs |
| DB healthy initially, API loses DB at runtime | Dependency fails post-startup; no runtime reconnect | Connection pool, retry/backoff, and runtime readiness |
| `--restart always` does not restart on unhealthy | Restart policy reacts to process exit, not health failures | `.State.Status`, `RestartCount`, health logs |
| Container stuck `Restarting` | PID 1 crashing/exiting, OOM, or invalid config | `.State.ExitCode`, `.State.OOMKilled`, `docker logs` |
| Healthcheck runs but app lacks permission to read secret | UID/GID/ACL mismatch, ro/rw mounts, user namespaces | `docker inspect .Mounts`, runtime user and file permissions |
| Unhealthy only in production, healthy in dev | CPU/memory pressure, network, dependency latency, volume I/O | `docker stats`, host metrics, timeout logs |
| `docker events` shows no health updates | No new transitions, different filter/time window, no healthcheck | `inspect`, monitor from start; do not treat event stream as infinite history |

### 11.1. Minimal diagnostic commands

```bash
# 1. Confirm the active Docker daemon.
docker context show
docker version

# 2. Check container lifecycle and health.
docker ps -a
docker inspect <container> \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}healthcheck-not-configured{{end}}'

# 3. View actual probe command and application logs.
docker inspect <container> --format '{{json .Config.Healthcheck}}'
docker logs --tail 100 <container>

# 4. Check ports and networks if API is unreachable.
docker port <container>
docker inspect <container> --format '{{json .NetworkSettings.Networks}}'
```

`<container>` is a placeholder; replace it with the real container ID/name. `inspect` output may contain environment variables, mount locations, or sensitive health output. Only share necessary fields after **stripping secrets**.

### 11.2. Checking from inside the container namespace

A `HEALTHCHECK` targeting `127.0.0.1` executes inside the container. To reproduce it, use tools available in the image and valid credentials:

```bash
# Only when the image has Python and an HTTP endpoint like hc01-lab:
docker exec hc01-app python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).status)"
```

If using a distroless or `scratch` image without a shell/Python, use an approved debug image or test stage with diagnostic tools; do not modify production containers live or enable privileged mode just to install inspection tools. If the application listens on a Unix socket or does not expose an HTTP API, build a probe appropriate to that protocol.

### 11.3. When `State.Status=running` yet HTTP requests time out

Several hypotheses:

- Event loop/process deadlock or thread pool exhaustion.
- Startup incomplete, route handlers not ready.
- Listener bound only to `127.0.0.1` inside the container, unreachable via bridge.
- API waiting on DB/DNS or secret mount without a timeout.
- Misconfigured host firewall, port publishing, or Compose network.
- CPU quota/OOM/memory pressure or filesystem/network I/O causing timeouts.

Differentiate layers:

1. HTTP from **inside the container** to `/live`, `/ready`.
2. HTTP from a **client container on the same network** to the container service name and container port.
3. HTTP from the **host** to the published host port.
4. HTTP from an **external client** if an ingress path must be verified.

If it fails inside the container, focus on the app/process/probe. If it works inside the container yet fails on the same network, check bind address/networking; if same-network works yet host fails, check port publishing/firewall. **A `healthy` status in Docker inspect does not replace out-of-container checks.**

### 11.4. Investigation flowchart

```mermaid
flowchart TD
    A["Application fails to serve requests"] --> B["docker inspect: State.Status, Health"]
    B --> C{"Is main process<br/>still running?"}
    C -- "No" --> D["ExitCode/OOM/logs/restart policy"]
    C -- "Yes" --> E{"Healthcheck configured?"}
    E -- "No" --> F["Design suitable probe<br/>for app/consumer"]
    E -- "Yes" --> G["Health.Log: exit code, timeout, output"]
    G --> H{"Can the probe<br/>execute?"}
    H -- "No" --> I["Fix binary/shell/permissions<br/>or timeout"]
    H -- "Yes" --> J{"Does probe pass actual<br/>readiness criteria?"}
    J -- "No" --> K["App init, DB, migrations,<br/>network, resource pressure"]
    J -- "Yes" --> L["Test requests from host/peer<br/>and check routing/ports"]
    D --> M["Fix root cause, build/recreate,<br/>re-measure startup/readiness"]
    F --> M
    I --> M
    K --> M
    L --> M
```

All final steps require **re-testing**; do not mark an issue "fixed" simply because a temporary restart puts the container back into `starting`.

## 12. Deployment checklist: from image to live traffic

| Step | Expected evidence | Notes |
| --- | --- | --- |
| Image check | `docker image inspect` shows valid probe if needed | Do not assume curl/shell exists when image lacks them |
| Build/run | `docker version`, exact image/tag/digest | Successful build does not mean ready |
| Process state | `.State.Status=running` | Only proves main process is running |
| Probe command | `.Config.Healthcheck` matches application | Verify shell/exec-form and paths |
| Startup window | Appropriate `start_period`, `start_interval`, retries | Do not mask errors forever with grace periods |
| Health status | `.State.Health.Status=healthy` when criteria met | Record timestamps, failing streak, probe logs |
| Internal readiness | HTTP/TCP requests inside container/peer network succeed | Separate live from ready |
| Dependency ordering | Compose `depends_on: service_healthy` if needed | App must still handle runtime failures |
| External ingress | Synthetic requests from real client/proxy network | Local health does not prove published ports |
| Restart policy | `unless-stopped`/`on-failure` per process strategy | Does not auto-restart on unhealthy alone |
| Monitoring | Alerts/SLOs on health changes and business metrics | Healthcheck does not replace metrics |
| Resource protection | Suitable CPU/memory/timeouts/backoff | Heavy probes can harm the app |
| Security | No secrets in health output, no public debug endpoints | Verify UID/GID, credentials |
| Rollback | Know how to revert image/config/probe | Reduces risk of bad rollouts |

### 12.1. Setting a startup time budget

In CI/CD, document:

- Startup budget: how long is the app allowed to warm up under normal conditions?
- Readiness threshold: when can it accept its first traffic?
- Grace period/retries aligned with startup distribution and failure-detection targets.
- Pipeline wait deadline for `docker compose up --wait` or health conditions.
- On timeout: halt the release, preserve logs/evidence, and roll back or investigate; never loop forever.

Do not set `start_period=10m` just to stop deployments from looking "unhealthy" if most services should be ready within seconds. Configuration mistakes must be caught early rather than hidden behind oversized wait windows.

### 12.2. Startup data in logs and metrics

Useful metrics include: time from `container start` to the first successful `/ready`, count of `healthy↔unhealthy` transitions, probe latency, HTTP 503/5xx rate, dependency error rate, and container restarts/OOMs. With multiple replicas, measure p50/p95/p99 readiness to set realistic thresholds.

Do not rely on a single point-in-time `docker ps` snapshot to diagnose a prolonged outage. A container can look healthy at the moment of inspection after flapping unhealthy multiple times earlier; events/monitoring and application logs help reconstruct the timeline.

## 13. Practical exercises and review questions

### Exercise A — Predict state and health

A container has a running Python PID 1 process, yet its healthcheck consistently exits with code `1` and has failed 4 times while `retries=3` and `start_period` has already elapsed.

Answer:

1. Must `.State.Status` necessarily be `exited`?
2. What is `.State.Health.Status` most likely to be?
3. How might `docker ps` display that state?
4. Will `--restart=always` automatically restart the container solely because the healthcheck fails?
5. Which inspect field shows the history of recent probe executions?

**Hint:** It can be `running + unhealthy`; restart policies react primarily to the PID 1 lifecycle, not monitoring and restarting for `unhealthy`. `docker inspect ... .State.Health.Log` verifies the probe command and its output.

### Exercise B — Distinguish liveness and readiness

At 8:00 an API opens its TCP socket and `/live` returns HTTP 200, while database schema migration is still running so `/ready` returns HTTP 503. At 8:01 the migration finishes and `/ready` switches to 200.

Explain:

- By what point might the container already be `running`?
- When should a load balancer start sending new traffic if it consumes readiness?
- Why could a TCP-only probe route traffic too early?
- If the API process can still make progress, why is repeatedly restarting it during a DB migration a dangerous choice?

### Exercise C — Write a HEALTHCHECK with timeouts

An application on port 8080 exposes `/ready`; the image includes `curl`. Write a `HEALTHCHECK` with `interval=10s`, `timeout=3s`, `retries=3`, and `start_period=30s`. Why add a timeout inside the HTTP client itself? When does the command exit 0 vs 1? For a `scratch` image without shell/curl, how must the design change?

A reference configuration:

```dockerfile
HEALTHCHECK --interval=10s --timeout=3s --retries=3 --start-period=30s \
  CMD curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:8080/ready || exit 1
```

This is an internal check; it does not require a host published port and does not guarantee external clients can reach the application. With `scratch`, you must use an executable check bundled inside the image, an appropriate exec form, or a check mechanism provided by the orchestration platform.

### Exercise D — Compose startup race

Consider this Compose file:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: example/database:1.0
```

Suppose the database takes 25 seconds to recover its data directory and start its listener. Rewrite `depends_on` using long syntax with `service_healthy`, declare an appropriate DB healthcheck, and explain why **the API still needs retries if the database is lost after startup**.

If migrations should run only once and exit cleanly, which service fits the `service_completed_successfully` condition? Identify the risks of running migrations concurrently across multiple hosts.

### Exercise E — False-negative probe

A container's `/ready` returns HTTP 200, yet its healthcheck is:

```dockerfile
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/ready || exit 1
```

and the runtime image **does not contain `curl`**. Docker reports `unhealthy`. State:

- Which field in `.State.Health.Log` should you inspect first?
- What is the difference between a `curl not found` error and an application HTTP 503?
- Why shouldn't you simply delete `HEALTHCHECK` to declare the service healthy?
- What is one fix that keeps the image small while maintaining a reliable probe?

### Exercise F — Prolonged startup criteria

A service normally warms up in 20 to 35 seconds, and occasionally 50 seconds on cold starts. Propose how to measure and choose `start_period`, `start_interval`, `interval`, `timeout`, `retries`, and pipeline timeouts. Explain the trade-off between **marking unhealthy too early** and **masking real startup errors for too long**. Is changing `start_period=60s` enough to guarantee the service will be ready within 60 seconds?

### Exercise G — Losing the database after startup

Compose uses `depends_on: db: {condition: service_healthy}`. After 10 minutes, the database temporarily drops connections while the API container stays `running`. Analyze:

1. Does Compose automatically stop the API?
2. Which retry/backoff/timeout mechanisms does the API need?
3. Which degraded capabilities should the API healthcheck reflect?
4. When does a container genuinely need a restart? Which component holds authority to decide?
5. Which end-to-end checks are needed to verify system recovery?

### Exercise H — Security and false positives

A team plans to configure a healthcheck calling `/admin/debug?token=SECRET`, printing the entire response to stdout, and running every second. Point out three risk categories: **secret exposure**, **downstream overload**, and **misleading probe evaluation**. Rewrite a strategy using a local `/ready`, short response, no printed tokens, justified interval/timeout, and separated application authentication.

### Completion criteria

| Competency | Evidence of mastery |
| --- | --- |
| Separate process and readiness | Explain why a `running` container can still return 503 on `/ready` |
| Read health state | Use `.State.Health.Status`, `FailingStreak`, `Log` |
| Define HEALTHCHECK | Write `CMD`/`CMD-SHELL`, know which tools must exist in the image |
| Understand timing | Explain `start_period`, `start_interval`, `retries`, `timeout` |
| Spot false-negative probes | Distinguish `curl not found` from application failure |
| Understand restart policies | Know `unhealthy` does not trigger restarts in standalone Docker Engine |
| Understand Compose | Choose `service_healthy` and explain its startup-only scope |
| Verify in practice | Correlate HTTP `/live`/`/ready`, health logs, and app logs |
| Security | Leak no secrets, avoid heavy probes or unnecessary root privileges |
| Incident response | Inspect listeners, dependencies, DNS/networks, resources, and ingress by layer |

## 14. Conclusion

Docker Engine uses the `running` state to indicate that a container's main process still exists. **Service readiness** is a separate requirement: an application may have opened its port yet still be loading data or establishing essential dependencies. `HEALTHCHECK` provides **one health signal** designed by the application/operations team, with states `starting`, `healthy`, and `unhealthy`.

For reliable startup, design a lightweight readiness check with bounded timeouts and no secret exposure; measure warm-up times to choose `start_period`, `retries`, and `interval`; and verify via `.State.Health` and live requests. In Compose, `depends_on: service_healthy` waits for **dependencies at startup**, without replacing retry/reconnect logic if dependencies fail later. `unhealthy` **does not automatically make Docker Engine restart a container**, whereas restart policies govern the PID 1 lifecycle.

A successful deployment should never be concluded from `Up` in `docker ps` alone. Verify along the chain **container running → health ready → dependency ready → real consumer requests succeeding**, aligned with network/firewall/Compose configuration and environment-appropriate security and availability standards.

## References

- [Docker Docs — Dockerfile reference: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): exit codes, interval/timeout/retries, start period, start interval, and health status.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): healthcheck overrides, `--restart`, container options.
- [Docker Docs — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): `STATUS`, `HealthStatus`, and listing containers.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): `.State.Status`, `.State.Health`, and runtime details.
- [Docker Docs — docker events](https://docs.docker.com/reference/cli/docker/system/events/): `health_status` events on state transitions.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies and container process exit conditions.
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, and `service_completed_successfully`.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `healthcheck`, `depends_on`, `restart`, `ports`.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait`, `--wait-timeout`, and project lifecycle.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): image structure and minimizing unnecessary dependencies.
- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): networking, listeners, DNS, and published ports when verifying readiness externally.
