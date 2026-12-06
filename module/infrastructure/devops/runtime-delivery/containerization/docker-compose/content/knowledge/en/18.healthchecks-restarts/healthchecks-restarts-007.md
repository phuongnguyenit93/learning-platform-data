# Health and restarts

## Distinguishing healthcheck failures from container auto-restart conditions

A container can remain **running** even while Docker marks it **unhealthy**. For example, an HTTP server process continues serving the home page while **/health** returns **503** because Redis is unreachable or a probe checks the wrong condition. Even if the service declares **restart: always** or **restart: unless-stopped**, Docker **does not automatically restart the container solely because its healthcheck failed**.

Conversely, when **main process PID 1 terminates**, the container leaves the running state. Docker Engine may restart the container according to its **restart policy**, depending on the policy value, exit code, and whether the container was stopped manually. The two mechanisms answer two different questions:

- **Healthcheck:** According to the defined check, is the service inside the container healthy?
- **Restart policy:** Once the container's process lifecycle ends, should Docker attempt to start it again?

This lesson belongs to the **Health and Restarts** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module goal is declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets, enabling reproducible development or integration-testing environments, protecting persistent data, and handling runtime incidents. In this lesson, you will verify firsthand that **failing healthchecks do not increment RestartCount**, whereas PID 1 exiting can trigger the restart policy.

### 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **container lifecycle state** from **health status**.
2. Explain why a **non-zero healthcheck exit code** does not mean **PID 1 exited**.
3. Interpret **restart: "no"**, **always**, **unless-stopped**, and **on-failure**.
4. Distinguish service-level restart policies, **docker compose restart**, and **depends_on.restart**.
5. Inspect **State.Status**, **State.Health.Status**, **RestartCount**, and health logs via Docker CLI.
6. Run a **Redis + Python API** stack, intentionally induce an unhealthy state while keeping the container running.
7. Verify restart policies by causing **PID 1 to exit in the lab**; distinguish restarts from recreations.
8. Analyze how a system recovers when Redis stops after startup without forcing API restarts.
9. Avoid dangerous workarounds: turning healthchecks into PID 1 kill scripts, infinite restart loops, or deleting volumes.

### 2. Two distinct state axes

Container lifecycle and healthchecks are not a single signal.

| Concept | Meaning | How to inspect |
|---|---|---|
| **created** | Container has been created, main process has not started yet | Docker container state |
| **running** | Main process is still running | **.State.Status** |
| **exited** | Main process terminated, container stopped | **.State.Status** and **.State.ExitCode** |
| **starting** | Healthcheck is in its initial checking phase | **.State.Health.Status** |
| **healthy** | Probe succeeded as defined | **.State.Health.Status** |
| **unhealthy** | Probes failed consecutively up to threshold | **.State.Health.Status** |
| **restart count** | Number of times Docker restarted that same container | **.RestartCount** |

A completely valid combination is:

~~~text
State.Status         = running
State.Health.Status  = unhealthy
RestartCount         = 0
~~~

This means the container is running, yet its health check is not passing. It does **not** imply the process crashed, nor does it prove a restart policy wasn't configured.

Conversely, a process can **exit 1** and be restarted by a restart policy even if the service **has no healthcheck**. Restart policies do not require health status.

~~~mermaid
flowchart TD
    A["Container starts running"] --> B{"PID 1 alive?"}
    B -->|"Yes"| C{"Healthcheck succeeds?"}
    C -->|"Yes"| D["running + healthy"]
    C -->|"Below failure threshold"| E["running + starting / evaluating"]
    C -->|"Failures reach threshold"| F["running + unhealthy"]
    D --> B
    E --> B
    F --> B
    B -->|"No"| G["Container exited"]
    G --> H{"Restart policy applies?"}
    H -->|"Yes"| I["Docker attempts container restart"]
    I --> A
    H -->|"No"| J["Keep container stopped"]
~~~

This diagram is simplified for learning. The `unhealthy` signal **has no default edge leading directly to restart**. Policy activation timing, manual stops, and restart backoff also depend on Docker Engine.

### 3. What does a healthcheck actually execute?

Example API with Python and a **/health** endpoint:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 3s
~~~

Docker periodically runs a **probe command inside the container**:

- When the endpoint returns HTTP 200, Python normally completes with exit code 0.
- When the endpoint returns HTTP 503, **urllib.request.urlopen** raises an exception and the probe process exits non-zero.
- If connection is refused, times out, or the image lacks the **python** binary, the healthcheck also fails.
- The process running the healthcheck command **is not PID 1**. Its failure **does not cause the main app to exit**.

Options:

| Field | Purpose | Common mistake |
|---|---|---|
| **test** | Check command, `CMD`/`CMD-SHELL` or supported form | Binary missing from image, probe targets wrong hostname/port |
| **interval** | Probe frequency | Too frequent adds load, too sparse delays error detection |
| **timeout** | Maximum duration for one probe run | Too short causes false negatives |
| **retries** | Threshold of consecutive failed probes to turn unhealthy | Confusing with restart count |
| **start_period** | Grace period for startup phase | Assuming Docker must wait the full time before becoming healthy |
| **start_interval** | Probe cadence during startup on supporting versions | Using on overly old Compose/Engine |

During **start_period**, initial failed probes do not count as errors toward the unhealthy threshold. Once a probe succeeds within this window, Docker can switch to healthy early; `start_period` is **not a fixed sleep**.

Without a healthcheck, **.State.Health** may not exist. A running container does **not automatically** mean it is healthy.

#### 3.1. CMD and CMD-SHELL

Direct example for Redis:

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

`CMD` passes the program and arguments without requiring a shell. If a shell expression is needed:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
~~~

`CMD-SHELL` requires the image to contain a shell and the referenced tools. Using **curl** when an image has no curl makes the probe fail even when the application process is fine. Do not add extra tools solely for a healthcheck if a lighter check using existing binaries works.

**A passing healthcheck only proves what the check measures.** A localhost probe can return 200 while other containers cannot reach the service because the server only binds `127.0.0.1` or networking is misconfigured.

### 4. Docker Compose restart policies

Configure a restart policy at the service level:

~~~yaml
services:
  api:
    image: example/api:dev
    restart: unless-stopped
~~~

Core policy meanings:

| Value | When applied | HTTP 503 healthcheck while PID 1 lives |
|---|---|---|
| **"no"** | Do not auto-restart; default if omitted | **Does not restart** |
| **always** | Attempts restart when container stops, respecting manual-stop exceptions | **Does not restart** |
| **unless-stopped** | Restarts similarly to `always`, but preserves intentional stops across daemon restarts | **Does not restart** |
| **on-failure** | Restarts when main process terminates with non-0 exit code | **Does not restart** |
| **on-failure:5** | Like `on-failure` with a retry cap | **Does not restart** |

**Quote `"no"`** so YAML parsers using older YAML rules do not interpret `no` as a boolean.

Operational constraints to remember:

- Docker restart policies normally only take effect once a container has run successfully for a short Engine-defined duration, commonly described as **around 10 seconds**. Killing PID 1 immediately after container creation may not produce the expected demonstration result.
- **Manual stops** invoked by an operator via Docker/Compose are distinguished from self-exiting processes. A manually stopped container does not immediately restart just because `unless-stopped` is set.
- With **unless-stopped**, intentionally stopped containers do not auto-start when the Docker daemon restarts.
- With **on-failure**, **HTTP 500/503** is not the main process's exit code; only when PID 1 actually exits with a matching error code can the policy restart it.
- Restart policies **do not fix misconfiguration**. If an app crashes from a missing secret, it can fall into a crash loop.

For example, **restart: on-failure:5** fits tasks safe to retry when the process reports failure; **restart: always** can cause a one-shot job that completed with exit 0 to re-execute, repeating unintended business actions.

### 5. Three easily confused uses of "restart"

**One — service restart policy:**

~~~yaml
services:
  api:
    image: example/api:dev
    restart: unless-stopped
~~~

This is the Docker Engine policy applied to the container's lifecycle.

**Two — operator command:**

~~~bash
docker compose restart api
~~~

This explicitly restarts the service. It **does not prove healthchecks cause restarts** and does not reload all YAML or environment-variable edits into an existing container. After modifying Compose config, run **docker compose up -d api** so Compose applies config/recreates as needed.

**Three — restart inside long-syntax depends_on:**

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_started
        restart: true
~~~

**depends_on.cache.restart: true** relates to explicit Compose operations updating/restarting the dependency (on supporting versions). It **does not make the API auto-restart whenever Redis turns unhealthy or crashes**.

Some platforms also use **deploy.restart_policy**. Never treat all restart fields as identical without verifying the exact runtime and version.

### 6. Lab: Redis healthy, API unhealthy yet PID 1 keeps running

The lab uses two services:

- **cache:** Redis image **redis:7-alpine**, Redis PING healthcheck, named volume **redis_data**, restart policy.
- **api:** custom-built Python HTTP API binding `0.0.0.0:8000`, waiting for Redis healthy at startup and using **restart: unless-stopped**. Initially **HEALTH_MODE=fail** intentionally makes **/health** return 503 while **/** still returns 200.

We use the API to observe **health failure without process exit**, then terminate PID 1 to test the restart policy. Afterward, we edit env vars, recreate the service, and test Redis failing after startup.

#### 6.1. Preparation

Requires Docker Engine, Docker Compose v2 plugin, terminal, editor, and network access for initial image pulls. The lab publishes TCP **8080** on host loopback; if another app occupies that port, choose a different host port.

~~~bash
docker version
docker compose version
docker info
~~~

Create directory layout:

~~~text
compose-health-restart-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Run all subsequent Compose commands from **compose-health-restart-lab**.

#### 6.2. Write an API intentionally separating root and health endpoints

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HEALTH_MODE = os.environ.get("HEALTH_MODE", "fail").lower()
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        redis_ok = redis_ping()
        healthy = HEALTH_MODE == "ok" and redis_ok

        if self.path == "/health":
            http_status = 200 if healthy else 503
            payload = {
                "status": "ok" if healthy else "unhealthy"
            }
        else:
            http_status = 200
            payload = {
                "service": "api",
                "health_mode": HEALTH_MODE,
                "redis_ok": redis_ok,
                "process_still_running": True
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(http_status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"Listening on 0.0.0.0:8000, HEALTH_MODE={HEALTH_MODE}",
        flush=True
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API checks Redis with **PING**. **GET /** returns 200 to show the server still serves HTTP alongside **redis_ok**. **GET /health** only returns 200 when **HEALTH_MODE=ok** and Redis PING succeeds; otherwise it returns 503. Nowhere does the program exit when `/health` returns 503.

This is a demo HTTP server built on the Python standard library, not a production service. Real services need proper readiness, timeouts, graceful shutdown, authentication, and must avoid exposing operational details on public endpoints.

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**Exec-form CMD** ensures Python runs as the container's main process to illustrate PID 1. Do not swap in a shell wrapper without **exec** and still reason the same way about signals sent to PID 1.

Contents of **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

#### 6.3. Complete Compose declaration

~~~yaml
name: compose-health-restart-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      HEALTH_MODE: "fail"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    ports:
      - "127.0.0.1:8080:8000"
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 3s

volumes:
  redis_data:
~~~

Review the key declarations:

| Declaration | Meaning |
|---|---|
| **cache.healthcheck** | Redis PING evaluating whether cache answers commands |
| **api.depends_on.cache.condition: service_healthy** | Compose waits for cache to become healthy before creating api |
| **api.healthcheck** | Calls **/health** inside the API container itself |
| **HEALTH_MODE: "fail"** | Intentionally causes the API healthcheck to fail |
| **api.restart: unless-stopped** | Policy when the API container stops due to process lifecycle |
| **ports: 127.0.0.1:8080:8000** | Publishes API on host loopback for the lab |
| **redis_data** | Named volume for Redis, separating data from writable layer |

No dependent requires **api: service_healthy**, so **docker compose up -d** completes once the API starts even though the API's health will turn unhealthy. Adding a dependent waiting on API healthy or running **docker compose up --wait** would cause the wait step to fail due to intentional health failure—that is proper wait behavior, not a restart.

Lab Redis enables no authentication, though it publishes no host port. Do not use this setup on untrusted networks; real environments need secrets, authentication, and network segmentation.

### 7. Experiment A: Unhealthy without restarting

Validate and start:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 api cache
~~~

Once enough probes fail, **api** is expected to show **running/unhealthy** (e.g., `Up (unhealthy)` depending on Docker CLI). **cache** should show healthy.

Call from host:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/health
~~~

On PowerShell, if **curl** is aliased, use **curl.exe**.

| Endpoint | Expected result | What it proves |
|---|---|---|
| **GET /** | HTTP 200 | HTTP server is still running and responding |
| **GET /health** | HTTP 503 | Healthcheck is testing a condition configured to fail |

Sample response from **GET /**:

~~~json
{
  "service": "api",
  "health_mode": "fail",
  "redis_ok": true,
  "process_still_running": true
}
~~~

Get the container ID:

~~~bash
docker compose ps -q api
~~~

Replace **CONTAINER_ID** in the commands below with the actual ID (do not type the literal placeholder):

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

After healthcheck turns unhealthy on a fresh container that has never restarted:

~~~text
State.Status         = running
State.Health.Status  = unhealthy
RestartCount         = 0
~~~

**Decisive point:** many probes in `Health.Log` have non-zero exit codes, yet **RestartCount does not increase merely because of those failed probes**. If RestartCount was non-zero beforehand, compare before/after on the **exact same container ID** rather than assuming 0.

Output from **Health.Log** can include probe stdout/tracebacks. In real environments, check for sensitive data before sharing logs or **docker inspect** output.

### 8. Experiment B: PID 1 exits and restart policy triggers

Keep **HEALTH_MODE=fail** and **restart: unless-stopped**. Only run this once the container has been running long enough for Docker Engine's policy to take effect; finishing Experiment A and waiting for unhealthy usually provides enough elapsed time.

Note the container ID and RestartCount before acting. Then send **SIGTERM** to PID 1 **from inside the container**:

~~~bash
docker compose exec -T api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
~~~

**Only run this in a lab environment authorized for testing.** Since the Python server is PID 1, the signal terminates the main process. The **exec** session may disconnect or return an error as the container stops; that does not mean the experiment failed.

Watch Docker Engine bring the container back up:

~~~bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose ps -q api
~~~

Use the real API container ID afterward to inspect:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
~~~

**Expectation:** **unless-stopped** causes Docker to auto-restart the same container; **RestartCount increments**. Health briefly shows starting, then returns to **unhealthy**, because the API's environment still has **HEALTH_MODE=fail**.

What happened is that **PID 1 exited**, causing the restart policy to evaluate; **the failing healthcheck did not trigger the restart**. Seeing the server print another startup log line after the signal provides further proof.

An Engine restart normally preserves the same **container ID**. Conversely, when Compose **recreates** a container, the container ID changes and the new container's RestartCount starts separately. Always compare IDs before/after when comparing restart counts.

### 9. Experiment C: Fixing health via recreate, not confusing with restart

In **compose.yaml**, change the API environment field from:

~~~yaml
environment:
  HEALTH_MODE: "fail"
  CACHE_HOST: cache
  CACHE_PORT: "6379"
~~~

to:

~~~yaml
environment:
  HEALTH_MODE: "ok"
  CACHE_HOST: cache
  CACHE_PORT: "6379"
~~~

Apply:

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose ps
curl -i http://127.0.0.1:8080/health
~~~

With Redis healthy, **GET /health** should return HTTP 200; the API transitions to healthy after a probe. Since only runtime environment changed, **no image rebuild is needed**.

This is **Compose applying a configuration change and recreating the container**, not an automatic health-driven restart. The container ID changes and the new container's RestartCount returns to 0.

**docker compose restart api** only restarts the existing container manually; it does not update environment variables captured when the container was created. To apply **HEALTH_MODE=ok** from YAML, run **up** as above or **up -d --force-recreate api** when forcing recreation intentionally.

### 10. Experiment D: Cache stops, API becomes unhealthy without restarting the whole stack

Keep `HEALTH_MODE=ok` and confirm Redis/API are healthy. Then manually stop Redis:

~~~bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/health
~~~

Expected:

- Redis was **manually stopped**, so it does not immediately turn back on despite **restart: unless-stopped**.
- The API still serves HTTP; **GET /** returns 200 with **redis_ok=false**.
- **GET /health** returns 503; after enough failed probes, `Health.Status` transitions to **unhealthy**.
- **API's RestartCount does not increment due to failing healthchecks**.

Start Redis again:

~~~bash
docker compose start cache
docker compose ps
curl -i http://127.0.0.1:8080/health
~~~

Once Redis returns PONG and the API opens a fresh connection, **/health** returns to 200; health status turns healthy on the next matching probe **without needing to restart the API**.

**depends_on: condition: service_healthy** in Compose waits for dependencies to be healthy **at startup**, rather than acting as a controller continuously restarting every dependent whenever Redis becomes unhealthy.

### 11. Manual stop vs. process exit

These two operations carry different semantics.

**Operator-requested manual stop:**

~~~bash
docker compose stop api
docker compose ps -a
~~~

Docker honors intentional stops per restart policy rules. With **unless-stopped**, the container does not immediately start back up. To start it again:

~~~bash
docker compose start api
~~~

**PID 1 terminated by a signal inside the container:**

~~~bash
docker compose exec -T api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
~~~

This is not a Docker stop command; the Engine observes the main process terminating and can trigger the restart policy if conditions are met.

Therefore, do not conclude **unless-stopped is broken** merely because the container stays stopped after **docker compose stop api**. That is by design.

One practical difference: with **always**, rules around Docker daemon restarts can bring a manually stopped container back up under applicable conditions, whereas **unless-stopped** preserves intentional stops across daemon restarts. Before relying on this for maintenance, verify your runtime's documentation and behavior.

### 12. on-failure does not react to HTTP status

Example:

~~~yaml
services:
  api:
    image: example/api:dev
    restart: "on-failure:5"
~~~

This policy depends on **the main process's exit code**.

| Scenario | PID 1 | Restart under on-failure? |
|---|---|---|
| API returns HTTP 503 while server keeps running | Alive | **No** |
| API hits unhandled exception and exits 1 | Terminated unsuccessfully | **Possible**, per policy and limit |
| One-shot job finishes normally with exit 0 | Terminated successfully | **No** |

Even when a healthcheck command returns exit code 1, that is **the probe process's exit code**, not PID 1's. Hence it does not trigger **on-failure**.

If a service needs to recover automatically when a health metric fails for a prolonged period, you must build **additional monitoring/controller logic with explicit rules**, or have the app self-exit appropriately on unrecoverable faults. Standalone Docker healthchecks **never act as a restart controller**.

### 13. Why shouldn't a healthcheck kill PID 1?

Sometimes people suggest: when healthcheck fails, run **kill 1**, letting the restart policy rescue the container. That **should not** be the default design:

1. A transient network glitch can make multiple services exit together, widening the outage.
2. A probe with a wrong path, missing binary, or overly tight timeout can trigger a restart loop even while the app works fine.
3. Repeated restarts burn CPU, I/O, and initialization time, and sever in-flight requests.
4. A freshly restarted container loses valuable state for diagnosing the original fault.
5. Sending a kill signal does not substitute for graceful shutdown, transaction cleanup, and data integrity.
6. Restarts cannot fix wrong passwords, incompatible schemas, or unavailable dependencies.

**Healthchecks should remain a measurement.** Automating health-based recovery belongs in a dedicated operational policy with thresholds, monitoring, crash-loop protection, proper permissions, and testing.

### 14. Applications need post-startup recovery mechanisms

Neither **service_healthy** nor **restart policies** alone ensure an API calling Redis/PostgreSQL remains resilient throughout its entire lifecycle.

Key strategies:

- **Timeouts:** prevent network calls from hanging indefinitely.
- **Bounded retries:** retry transient faults, stop early on fixed password/schema errors.
- **Exponential backoff with jitter:** keep all replicas from slamming a recovering dependency simultaneously.
- **Reconnect:** discard dead TCP connections and open new ones when endpoints change.
- **Circuit breakers** where appropriate: relieve load on failing dependencies and allow gradual recovery.
- **Graceful degradation:** return controlled error responses when a dependent feature is unavailable.
- **Appropriate health/readiness:** measure conditions strong enough for required flows, not just PID presence.
- **Alerting:** alert on prolonged unhealthy states, crash loops, OOMs, and rising business errors.

Illustrative pseudocode:

~~~python
def fetch_with_retry():
    for attempt in range(5):
        try:
            return fetch_dependency(timeout=2)
        except TransientNetworkError:
            if attempt == 4:
                raise
            sleep_with_backoff_and_jitter(attempt)
~~~

This snippet **is not runnable standalone Python**: **fetch_dependency**, **TransientNetworkError**, and **sleep_with_backoff_and_jitter** are placeholders for your real client library mechanisms. For write operations, guarantee idempotency before retrying to avoid duplicate effects.

### 15. Evidence-based investigation before deciding to restart

Status inspection commands:

~~~bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=80 api cache
docker compose ps -q api
~~~

With the **CONTAINER_ID** from the last command:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.State.ExitCode}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

| Metric | Helps answer |
|---|---|
| **State.Status** | Is the container running or exited? |
| **State.Health.Status** | Is the probe starting, healthy, or unhealthy? |
| **State.ExitCode** | If PID 1 exited, which exit code did it return? |
| **RestartCount** | How many times did Docker Engine restart the container? |
| **State.Health.Log** | Which command, exit codes, and outputs did recent probes produce? |

A running container can hold a default **State.ExitCode** value; do not use that field alone to judge current process health. Without a healthcheck, **State.Health** may not exist; check for presence before reading child fields.

You can watch Docker events in another terminal:

~~~bash
docker compose events
~~~

`events` provides an extra trace source, not a replacement for `inspect` or logs. Be mindful of Docker Engine access permissions and never publish sensitive data that may appear in logs/inspect.

### 16. Practical troubleshooting table

| Symptom | Possible cause | How to verify/fix |
|---|---|---|
| **Up (unhealthy)** yet no restart | PID 1 is still running | Check Status, Health, RestartCount; inspect probe and business faults |
| **restart: always** does not fix HTTP 503 | Restart policies do not react directly to health | Fix readiness/dependencies and retry logic |
| Probes fail briefly right after startup | Warmup or `start_period` too short | Tune grace period and probe conditions based on real timings |
| Health fails yet API returns **/** 200 | Root and `/health` measure different things | Call `/health` directly, check health log, compare code |
| **curl: not found** in health log | Image lacks curl | Use an existing binary or package a proper probe |
| Process crashes repeatedly, RestartCount rises | App bug, signals, or resource/OOM issue | Check logs, `State.ExitCode`, `OOMKilled`, and host resources |
| Ran **docker compose stop** yet no auto-restart | Docker honors manual stops | Run **docker compose start** when ready to resume |
| **on-failure** does not restart after exit 0 | Clean exit is not a failure | Pick a policy matching the job lifecycle |
| RestartCount resets to 0 after editing YAML | Compose recreated a new container | Compare container IDs before/after |
| **docker compose restart** ignores new env vars | Restart does not recreate config | Use **docker compose up -d api** |
| Redis stopped, API unhealthy, client still runs | Health is not a controller for the whole dependency graph | Implement retry/reconnect; restore Redis |
| API healthy on localhost yet unreachable from other containers | Server binds `127.0.0.1` only or wrong network | Check bind address, DNS, network membership |
| Added **depends_on.restart: true** yet no auto-restart on cache crash | Field serves explicit Compose actions | Do not use in place of runtime monitoring |
| Healthcheck differs after edit yet container keeps old values | Container was not recreated | Use **up** to apply changes |
| No space left on device, corrupted volume data | Infrastructure/data issue, not fixable by restart | Check disk space, logs, volumes, backups, and restore |

Recommended diagnostic sequence: **Confirm PID 1 is running → read health status/log → inspect restart count/exit code → test endpoints and dependencies → classify runtime/config fault → fix actual root cause**. Never substitute repeated restarts for diagnosis.

### 17. Dependencies do not auto-restart every dependent

Example:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    image: example/api:dev
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
~~~

When Compose **starts the API**, it waits for `cache` to become healthy. If Redis hits trouble afterward:

- If **Redis PID 1 exits**, `cache`'s restart policy can restart Redis.
- If **Redis stays running yet unhealthy**, the policy does not auto-restart solely for health.
- **Compose does not auto-restart the API** every time `cache`'s health changes.
- The API needs **reconnect** logic, while operations need monitoring to confirm `cache` actually recovered.

To run a migration job before the API, use **service_completed_successfully** for the one-off job. Never rely on Redis's healthcheck to assume schema migrations finished. A sound dependency graph does not grant runtime fault tolerance unless the app handles dropped connections.

### 18. Do not use restarts in place of backups and data management

Redis in the lab mounts a named volume:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped

volumes:
  redis_data:
~~~

Data in a named volume normally survives container replacements and restarts. **That is persistence, not backup.** Restarts do not guarantee zero lost transactions or protect against host/volume corruption. Critical data requires independent backups and restore tests.

Never run **docker compose down -v** just to "clean up" when seeing unhealthy: that flag can delete named volumes and cause data loss. Never delete secrets/configs/volumes as a blind guess while debugging health. If a healthcheck requires auth, avoid putting literal passwords in the command where **docker inspect** or logs can expose them.

### 19. Choosing solutions by scenario

| Goal | Option to consider | What NOT to expect |
|---|---|---|
| Long-running API needs recovery after PID 1 crash | **restart: unless-stopped/always** + graceful shutdown | Every HTTP 503 auto-restarting the container |
| Job should only retry when process exits with error | **on-failure**, retry cap, idempotency | Failing HTTP probes triggering exit policies |
| Migration job completes with exit 0 | Appropriate job lifecycle config; dependent waits for **service_completed_successfully** | **always** being a safe default |
| API alive while DB briefly unavailable | Retry/backoff/reconnect and proper readiness | Restarting the API fixing the DB |
| Deadlock while PID 1 remains alive | Health detection, alerting, controlled external controller | Service-level `restart` alone detecting deadlocks |
| Probe hits wrong port or lacks binary | Fix healthcheck and apply config | Raising `retries` forever fixing syntax/config errors |
| Stop service for maintenance | **docker compose stop** and planned start | `unless-stopped` ignoring stop operations |
| CI integration tests | Startup health gate + end-to-end tests | Healthcheck replacing full business testing |

In production, monitor a combination of **health status, restart count, exit code, OOM, logs, latency, business errors, and dependency health**. Each metric supplies part of the truth.

### 20. Practice exercises and questions

**Exercise 1 — Reading state.** A container has **restart: always**, PID 1 is an active HTTP server, and **/health** returns 503 repeatedly. What are its health and lifecycle states? Does it auto-restart? Guiding answer: **running + unhealthy** and **no restart solely for health**.

**Exercise 2 — Which exit code matters?** Distinguish healthcheck exit code 1 from PID 1 exit code 1. When does **restart: on-failure** act? When does it not?

**Exercise 3 — Measuring RestartCount.** Run Experiment A, note the container ID and RestartCount after the API turns unhealthy. Run Experiment B to terminate PID 1. Compare on the same container ID and explain why the counter changed.

**Exercise 4 — Recreate vs. restart?** Change `HEALTH_MODE` from `fail` to `ok` and run **docker compose up -d api**. Why can the ID change? Why shouldn't the new container's RestartCount be compared directly against the old one?

**Exercise 5 — Post-startup outage.** Stop Redis in Experiment D. The API keeps running while health fails; does it auto-restart? When Redis starts again, why does the API return to healthy without restarting?

**Exercise 6 — Manual stop.** Run **docker compose stop api** with `unless-stopped`. Why doesn't the API immediately turn back on? Which command intentionally starts it again?

**Exercise 7 — Critiquing a bad fix.** A teammate wants the healthcheck to run **kill -9 1** whenever the database times out. Describe the consequences regarding false negatives, dropped requests, crash loops, and cascading outages; propose retry/backoff, alerting, and timeouts instead.

**Exercise 8 — Finished job.** A report-export job finishes cleanly and exits 0. What can happen if **restart: always** is configured? Which choice suits a one-shot job better?

**Exercise 9 — depends_on.restart.** Why doesn't **depends_on.cache.restart: true** mean the API restarts whenever cache turns unhealthy? Contrast with **api.restart: unless-stopped**.

**Exercise 10 — Fixing the healthcheck.** The API returns HTTP 200 on `/` even when Redis is down, yet its primary feature requires Redis. Design a health endpoint reflecting the proper dependency without exposing secrets or causing write side effects.

### 21. Self-assessment checklist

- [ ] I understand **unhealthy** does not automatically trigger a restart policy.
- [ ] I can distinguish **State.Status**, **State.Health.Status**, and **RestartCount**.
- [ ] I know a healthcheck runs in a separate probe process from PID 1.
- [ ] I know the roles of **test**, **interval**, **timeout**, **retries**, and **start_period**.
- [ ] I understand the differences among **restart: "no"**, **always**, **unless-stopped**, and **on-failure**.
- [ ] I know **on-failure** evaluates PID 1's exit code, not HTTP 503.
- [ ] I distinguish manual stops from process exits.
- [ ] I distinguish service restart policies, **docker compose restart**, and **depends_on.restart**.
- [ ] I can use **docker compose ps**, **logs**, and **docker inspect** to verify state.
- [ ] I completed the lab showing unhealthy does not restart while killing PID 1 triggers restart.
- [ ] I do not confuse **up/recreate** after editing environment variables with Engine restarts.
- [ ] I understand the **service_healthy** gate applies to startup, not continuous lifecycle orchestration.
- [ ] I know apps still need timeouts, retries, backoff, reconnects, and alerting.
- [ ] I do not turn healthchecks into kill commands or make health always return 0 to hide faults.
- [ ] I never run **down -v** to "fix" health errors and wipe Redis data.

When finished with the lab:

~~~bash
docker compose down
~~~

This stops and removes the project's containers and networks, **preserving the `redis_data` named volume by default**. Do not add **-v** when keeping data. To repeat the initial experiment, revert `HEALTH_MODE` to **fail** and run **docker compose up -d --build**; remember that **operator-initiated** up/recreate is not an automatic healthcheck restart.

**Expected outcome:** You have verified via health logs, PID 1 state, and RestartCount that **failing healthchecks only shift health status to unhealthy**, while **restart policies only engage when the process/container lifecycle satisfies Docker Engine conditions**. Understanding this boundary helps you fix real root causes, recover dependencies safely, and design multi-service Compose stacks without flawed restart assumptions.
