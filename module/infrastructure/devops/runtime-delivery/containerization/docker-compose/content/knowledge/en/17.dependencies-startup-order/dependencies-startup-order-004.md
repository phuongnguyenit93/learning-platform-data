# Dependencies and Startup Order

## Combining `healthcheck` with the `service_healthy` Condition

In Docker Compose, **a started container does not mean the application inside is ready to accept requests**. PostgreSQL may still be initializing data, Redis may not be accepting connections yet, an API may still be loading configuration, or migrations may not be finished. If a dependent service begins calling too early, you may hit **Connection refused**, **timeouts**, or startup failures even though the dependency works normally a few seconds later.

Compose provides two building blocks to solve this **initialization phase**:

- **healthcheck:** a probe executed inside the container context, allowing Docker to evaluate **starting**, **healthy**, or **unhealthy** status.
- **depends_on** with **condition: service_healthy:** instructs Compose to wait for the dependency to reach **healthy** before creating the dependent service in the applicable startup order.

This lesson belongs to the **Dependencies and Startup Order** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module targets declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, secrets, persistent data, and troubleshooting for reproducible development or integration-testing environments. Here, we design a **startup readiness gate** and observe what it **can** and **cannot** do.

**Most important idea:** **`service_healthy` resolves initialization order based on health status; it is not a promise that the dependency will stay healthy afterward**. Applications still need proper timeouts, retry/backoff, and reconnection capability.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **container running**, **service ready**, and **healthcheck healthy**.
2. Write a service healthcheck and interpret **test**, **interval**, **timeout**, **retries**, and **start_period**.
3. Use the long syntax **depends_on.<service>.condition: service_healthy**.
4. Compare **service_started**, **service_healthy**, and **service_completed_successfully** in appropriate scenarios.
5. Run a **Redis → Python API → client** stack where the API waits for Redis healthy and the client waits for API healthy.
6. Inspect using **docker compose ps**, **logs**, **exec**, **docker inspect**, and HTTP.
7. Simulate a dependency losing connectivity **after startup**, then explain why Compose does not automatically re-orchestrate the entire stack just because health transitions to unhealthy.
8. Diagnose broken healthchecks, false readiness, improper grace periods, and overuse of sleep.

### 2. Started Does Not Mean Ready

Separate the states and conditions:

| Concept | Example | Confirms Business Serving Readiness? |
|---|---|---|
| **Container created** | Docker created metadata/container filesystem | No |
| **Container running** | The container's main process is running | No |
| **Port listening** | Redis opens port 6379 | Not necessarily: the app may not accept commands properly yet |
| **Healthcheck healthy** | The probe command you defined returns exit code 0 | **Only within the scope of what the probe tests** |
| **Service ready** | The application can perform the required operations | Must be proven by an appropriate probe |
| **Integration test passing** | API calls Redis and returns proper response and data | Stronger evidence for a tested flow |

For instance, PostgreSQL may have started its process while still initializing the cluster, running recovery, or not allowing connections yet. With Redis, the main process may be running while **PING** does not respond yet. With an API, the HTTP port may open before the app finishes loading schemas or verifying dependencies.

**A fixed `sleep` command is not a readiness check**. Writing **sleep 15** merely pauses for an arbitrary interval: sometimes too long, sometimes not long enough. A proper healthcheck measures **usable state**, and **service_healthy** lets Compose wait for that state at initialization time.

### 3. Dependency Diagram: Defines Order, Not Recovery

~~~mermaid
flowchart TD
    R["Redis container running"] --> RH{"redis-cli ping<br/>healthy?"}
    RH -->|"No"| RW["Wait / continue probing healthcheck"]
    RW --> RH
    RH -->|"Yes"| A["Compose creates API"]
    A --> AH{"GET /health<br/>API healthy?"}
    AH -->|"No"| AW["Wait for API readiness"]
    AW --> AH
    AH -->|"Yes"| C["Compose creates client"]
    C --> L["Client continues calling API"]
    L -. "Dependency can fail later" .-> F["Needs retry/reconnect and monitoring"]
~~~

Each dependency arrow represents a **condition when Compose creates a service**, not an automatic supervisor that always restarts every dependent whenever any service turns unhealthy.

### 4. Structure of a `healthcheck`

A concise example for Redis:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 10s
~~~

| Component | Meaning | Things to Keep in Mind |
|---|---|---|
| **test** | Probe command Docker runs inside the container | Command must exist in the image and reflect desired readiness |
| **interval** | Interval between probe runs per healthcheck mechanics | Too short can create unnecessary load |
| **timeout** | Maximum time allowed per probe run | Too short causes false negatives when service is slow |
| **retries** | Consecutive failures needed to mark unhealthy after grace period applies | Not the number of times Compose auto-restarts |
| **start_period** | Startup grace window during which probe failures do not count toward the failure threshold | Not a "sleep" command blocking all of Docker |
| **start_interval** | Optional setting adjusting probe cadence during startup on supporting Compose/Engine versions | Not required for examples; check version before using |

**How to interpret `start_period`:** when a service first starts, failed healthchecks during the grace period are ignored for failure counting. If a probe succeeds early within this window, the container can become **healthy** right away; subsequent failures are then counted under normal healthcheck rules. Therefore, **start_period does not force the service to wait the full duration before becoming healthy**.

**A healthcheck is a command with an exit code:**

- Exit code **0**: probe succeeded.
- **Non-zero** exit code: probe failed.
- **unhealthy** state occurs once consecutive failures meet the configured threshold.

Avoid probes that only check whether the process is alive when service readiness is the goal. For instance, **ps** showing Redis running is weaker than **redis-cli ping** when you need Redis to actually answer commands.

### 5. How Do `CMD` and `CMD-SHELL` Differ?

Both forms are valid if the tools inside the image support them:

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

The **CMD** form executes the program and arguments directly, without invoking a shell to interpret pipelines or shell operators.

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
~~~

The **CMD-SHELL** form uses the container's shell, enabling pipelines, shell variables, and operators. In return, the image must include a shell and the referenced utilities; minimal images may lack **sh**, **grep**, or **curl**.

**Do not use `test ["CMD", "curl -f http://..."]`** passing the entire command string as a single argument and expecting a shell to split it. Choose **CMD** with separate array items or **CMD-SHELL** if you truly need a shell.

Example for an API with Python's standard library, avoiding installing **curl** just for healthchecks:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
  interval: 4s
  timeout: 3s
  retries: 5
  start_period: 8s
~~~

If the endpoint returns **HTTP 503**, **urllib.request.urlopen** raises **HTTPError** and the Python process exits with a non-zero code; the probe fails. If it returns **HTTP 200**, the command completes successfully.

**Loopback note:** the API healthcheck runs **inside the API container**. **127.0.0.1:8000** here is the API container's loopback, not the published host port. A localhost healthcheck **does not automatically prove** the API can be reached from another container, from the host, or via a load balancer. Add integration tests along the real access path when needed.

### 6. `depends_on` and Three Common Conditions

**Short syntax**:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      - cache
~~~

This syntax expresses a dependency relationship, and Compose ensures **cache is started before api** during dependency-aware lifecycle commands. However, **starting first does not mean cache is healthy**. The normal startup equivalent is **service_started**.

**Long syntax with a health gate**:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_healthy
~~~

This condition instructs Compose to wait for **cache** to reach health status **healthy** before creating **api** in dependency-aware Compose flows.

Comparison table:

| Condition | What Does Compose Wait For? | Good Fit | Limitations |
|---|---|---|---|
| **service_started** | Dependency container has been started | Dependency only needs a running process; app retries on its own | Does not wait for readiness |
| **service_healthy** | Dependency reaches healthy status | API only starts when database/cache passes a valid probe | Only as trustworthy as the healthcheck content itself |
| **service_completed_successfully** | Job-type dependency finishes with exit code 0 | One-shot migration/init job before API runs | Does not replace healthchecks for long-running services |

**service_completed_successfully** is intended for finite-lifecycle jobs, not continuously running Redis/PostgreSQL instances. Conversely, using **service_healthy** for a fast-exiting job without a healthcheck does not accurately express "wait for the job to finish successfully."

One more point: **restart: always** in a Docker/container restart policy does not automatically make Compose re-wait on dependencies whenever the daemon restarts a container. The **restart** field inside long-syntax **depends_on** (where supported) refers to Compose updating dependents during explicit Compose operations, not a health-transition-driven supervisor. Do not treat it as a replacement for retries/reconnects.

### 7. Lab: Redis → API → Client, Waiting on Each Healthy Layer

The lab consists of three services:

- **cache:** Redis using **redis:7-alpine**, named volume **redis_data**, healthcheck **redis-cli ping**.
- **api:** custom-built Python HTTP API depending on **cache: service_healthy**. The **/health** endpoint returns 200 only after the API finishes an illustrative warmup phase **and** Redis responds to PING.
- **client:** Python container calling the API via service name **api**. Compose creates client only after **api: service_healthy**.

With three services, we observe **a chain of readiness gates**. The delay inside the API exists solely for learning to distinguish **running** from **healthy**; production must check real readiness rather than intentionally sleeping a fixed number of seconds.

#### 7.1. Prerequisites and Directory Structure

Requires Docker Engine, a modern Docker Compose v2 plugin, terminal, text editor, and Internet access on first image pull. Host TCP **8080** must be free.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory:

~~~text
compose-health-gate-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Run all subsequent **docker compose** commands from the **compose-health-gate-lab** directory.

#### 7.2. Writing the API: Readiness Depending on Redis and Warmup Time

Create **api/app.py**:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
READY_DELAY_SECONDS = int(os.environ.get("READY_DELAY_SECONDS", "12"))
STARTED_AT = time.monotonic()


def redis_ping():
    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis Serialization Protocol (RESP): PING.
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG\r\n")


def readiness():
    elapsed = time.monotonic() - STARTED_AT
    if elapsed < READY_DELAY_SECONDS:
        return False, "warming_up"

    try:
        if redis_ping():
            return True, "ready"
        return False, "redis_unexpected_response"
    except OSError:
        return False, "redis_unavailable"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ready, reason = readiness()
        status = 200 if ready else 503

        if self.path == "/health":
            payload = {"status": "ok" if ready else "not_ready"}
        else:
            payload = {
                "service": "api",
                "ready": ready,
                "reason": reason,
                "cache_host": CACHE_HOST,
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"API listening 0.0.0.0:8000; "
        f"demo ready delay={READY_DELAY_SECONDS}s",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The program uses **time.monotonic()** to simulate an application preparation phase. During the first **READY_DELAY_SECONDS**, the API is already **running** and has opened its HTTP port, yet **/health returns 503**. Afterward, **/health** succeeds only if Redis replies **PONG**.

If Redis stops after startup, the readiness function returns **not_ready** again. This is a **request-time** status check rather than caching a permanent **ready=True** flag after startup.

**Two things to distinguish:**

1. **Warmup delay in the lab** is a tool for observing the difference between started and healthy; do not use it as a default readiness mechanism in production.
2. **Redis PING** indicates Redis answers commands, without guaranteeing every business operation will succeed. For Redis requiring authentication/TLS, design a compatible probe and avoid logging secrets.

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Create **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

The lab requires no external Python packages. Binding **0.0.0.0:8000** lets the API listen on all container IPv4 interfaces so clients on the same network can call it by the name **api**; the host accesses it via a separate published port.

#### 7.3. Complete `compose.yaml` Declaration

~~~yaml
name: compose-health-gate-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 6
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      READY_DELAY_SECONDS: "12"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 8
      start_period: 5s

  client:
    image: python:3.12-slim
    command:
      - python
      - -u
      - -c
      - |
        import time
        import urllib.request

        while True:
            try:
                with urllib.request.urlopen("http://api:8000/", timeout=3) as response:
                    print(
                        "client:", response.status,
                        response.read().decode("utf-8"),
                        flush=True,
                    )
            except Exception as exc:
                print(
                    "client_error:", type(exc).__name__, str(exc),
                    flush=True,
                )
            time.sleep(5)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

Important lines:

| Location | Role |
|---|---|
| **cache.healthcheck** | Runs **redis-cli ping** inside the Redis container to supply health status |
| **api.depends_on.cache.condition** | Blocks API creation until Redis is healthy |
| **api.healthcheck** | Checks **/health** on the API container's own loopback |
| **client.depends_on.api.condition** | Blocks client creation until API is healthy |
| **READY_DELAY_SECONDS** | Simulates API running but not ready for 12 seconds |
| **ports: 127.0.0.1:8080:8000** | Publishes API only via host loopback for the lab |
| **cache**, **api** | Internal hostnames from service names on Compose's default network |
| **redis_data** | Named volume separating Redis data from the container's writable layer |

No service needs **links** or fixed IPs. **client** calls **http://api:8000/** over the Docker network; it does **not** call host port **8080**. Redis does not publish **6379** to the host, yet the API on the same default network reaches **cache:6379**.

**On security:** Redis in the lab uses no password to minimize setup components. Do not deploy this configuration to untrusted environments; real setups require authentication, network segmentation, secrets, and appropriate access restrictions.

### 8. Starting Up and Observing the Readiness Gates

Validate configuration first:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

Expect three services: **cache**, **api**, **client**. `config --quiet` validates the effective configuration without executing healthchecks.

Start up:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=60 --timestamps cache api client
~~~

**Expected progression:**

1. Compose creates **cache** first, because **api** depends on cache.
2. Compose waits for Redis's healthcheck to report **healthy** before creating **api**.
3. API begins listening on HTTP yet **/health** returns 503 during the simulated warmup window.
4. Compose waits for API to become **healthy** before creating **client**.
5. Once client runs, its logs start showing successful responses from **http://api:8000/**.

With **up -d**, Compose can still block waiting for dependency gates before returning even when containers run detached; this is normal. To observe startup progression in real time, open a **second terminal** in the same directory and run **docker compose ps -a**, or watch container states in Docker Desktop. Depending on timing, a service may not be created yet, may be starting, or may be waiting; do not conclude a condition failed from a very early snapshot alone.

**If the API becomes healthy too quickly to observe**, do not alter real configurations with infinite sleeps; the lab includes **READY_DELAY_SECONDS=12** so you can clearly see the starting state and client wait window.

Check HTTP after the stack is ready:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Example response when all conditions pass:

~~~json
{
  "service": "api",
  "ready": true,
  "reason": "ready",
  "cache_host": "cache"
}
~~~

The **HTTP 200** line from the API reflects both readiness conditions: warmup finished and Redis PING succeeded. On PowerShell, if **curl** is a different alias, use **curl.exe**.

### 9. Inspecting Health Status and Logs Properly

Core commands:

~~~bash
docker compose ps
docker compose ps -a
docker compose logs --tail=80 cache
docker compose logs --tail=80 api
docker compose logs --tail=80 client
~~~

**docker compose ps** shows container status, published ports, and health status when an image/service defines a healthcheck. **docker compose logs** shows application logs, not necessarily the details of every healthcheck execution.

If you need to inspect Docker Health probe history and exit codes (replace **CONTAINER_ID** with the ID from the first command):

~~~bash
docker compose ps -q api
docker inspect --format '{{json .State.Health}}' CONTAINER_ID
~~~

**docker inspect** retrieves metadata for a specific container. **.State.Health** displays health status and recent check results when the container has a healthcheck. **Healthcheck logs may contain sensitive content** if the command prints credentials or responses; never post raw inspect data from real systems publicly without review.

Check Redis from inside the Redis container:

~~~bash
docker compose exec cache redis-cli ping
~~~

Expect **PONG**. This is a direct inside-container service measurement, conceptually matching the lab's Redis healthcheck.

Check Redis DNS from the API:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

The name **cache** typically resolves to the internal IP assigned by Docker on the shared network. IPs can change when containers are recreated, so API code uses service names and **never hardcodes IPs**.

Check the health endpoint from inside the API container itself:

~~~bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Expect **200** when healthy. If the endpoint returns 503, Python exits with **HTTPError**; that is normal behavior when the probe fails.

### 10. Experiment A: API Running but Not Yet Healthy

Practice observing the warmup phase from the start:

~~~bash
docker compose down
docker compose up -d --build
~~~

While the second command is running, use another terminal to observe:

~~~bash
docker compose ps -a
~~~

Expect **api** to remain running for a period with health status **starting**, while **client** has not yet been created by Compose because **api: service_healthy** is not satisfied yet.

The API starts listening right away, yet **/health** returns HTTP 503 until **READY_DELAY_SECONDS=12** elapses and Redis answers PING. Afterward, the healthcheck passes, and Compose proceeds to create client.

**Why not just set `depends_on: [api]` on client?** Because short syntax only waits for the API container to start. Client could then start calling while the API is still warming up and receive HTTP 503. With **condition: service_healthy**, Compose waits for the probe result confirming readiness as defined.

**Measurement note:** Client logs may start once the API is ready, yet network errors can still occur later. Startup conditions are not a promise that every future request will always return 200.

### 11. Experiment B: Dependency Loses Connectivity After Startup

After the entire stack is healthy, intentionally stop Redis:

~~~bash
docker compose stop cache
docker compose ps -a
docker compose logs --tail=30 api client
~~~

From the host, try requests:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

In the lab, the API may remain **running**, yet the Redis check fails and endpoints return **HTTP 503**. After enough failed probes per **retries/interval**, the API's health status transitions to **unhealthy**. The previously started client keeps running and retrying HTTP; logs show **client_error: HTTPError ... 503**.

**What to observe:** Compose **does not automatically stop the client**, recreate the API, or restart Redis just because a dependency healthcheck turns unhealthy. Health status is an observational signal, not a controller that heals the entire failure graph.

Start Redis back up:

~~~bash
docker compose start cache
docker compose ps
docker compose logs --tail=30 api client
~~~

Once Redis is ready, the API reports readiness success again on subsequent probes. Client also recovers because each loop iteration opens a new request and catches exceptions instead of exiting permanently on a single failed request.

**You do not need to recreate the entire stack to demonstrate recovery.** Real-world stability relies on the application's ability to reconnect, enforce timeouts, apply backoff, use circuit breakers where appropriate, and monitor after startup.

### 12. Experiment C: When a Broken Healthcheck Prevents Dependents from Starting

A common mistake is declaring a healthcheck just to have a healthy flag without verifying that the probe command actually succeeds.

Run this **only in the lab**, after stopping the stack:

~~~bash
docker compose down
~~~

Temporarily change **api**'s healthcheck command from:

~~~yaml
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
~~~

to:

~~~yaml
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/not-exist', timeout=2)"
~~~

The **/not-exist** endpoint is undefined in **app.py**, so it returns **404**, causing the healthcheck to fail. Run:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=40 api
~~~

Expect the API to be **running** yet turn **unhealthy** after the failure threshold; the **client** service is blocked by **api: service_healthy**. Depending on the Compose version, **up** may exit with an error stating the dependency failed to become healthy rather than waiting forever.

**Lesson learned:** **service_healthy depends strictly on the healthcheck you write**. If a probe calls the wrong path, references a missing binary, uses an unrealistic timeout, or checks the wrong port, a working application can still prevent dependents from being created.

After observing, **restore the `/health` endpoint** in Compose and run:

~~~bash
docker compose up -d --build
docker compose ps
~~~

**Do not leave broken healthcheck configs in real projects.** In systems holding data, fault-injection experiments must stay confined to isolated test environments.

### 13. Distinguishing Application Retries from Compose Readiness Gates

Suppose an API needs to connect to a database. There are two distinct failure points:

| Timing | Appropriate Mechanism | Why |
|---|---|---|
| **Initial API creation** | **depends_on: db: condition: service_healthy** | Reduces the chance the API encounters an unready dependency right at creation |
| **Database restarts after API is running** | Retry/backoff/reconnect in the API or DB library | Compose does not re-apply startup gates to every in-flight request |
| **Endpoint DNS/IP changes on container recreate** | Use service name, open fresh connections, handle I/O errors | Stale TCP connections cannot revive themselves |
| **Migrations have not finished** | Use a one-shot job with **service_completed_successfully** or dedicated migration tool | Database healthy does not mean the schema matches the app version |
| **API opened HTTP port but is not ready to handle work** | Readiness endpoint reflecting required business state | Checking only TCP ports can report false healthy |
| **Long-lived dependency outage** | Timeouts, circuit breakers, logs/alerts, and recovery policy | Infinite, tight retries can worsen an outage |

Pseudo-code retry example when an API initiates a database connection:

~~~python
import time

for attempt in range(1, 6):
    try:
        connection = connect_to_database()
        break
    except TransientConnectionError:
        if attempt == 5:
            raise
        time.sleep(min(2 ** attempt, 10))
~~~

This is **pseudo-code**: **connect_to_database** and **TransientConnectionError** represent functions/exceptions provided by a database library, not Python's standard library. In real projects, retry only transient errors within a time cap and avoid retrying permanent authentication or configuration errors. Some client libraries provide built-in reconnection strategies.

**Why are both still needed?** **service_healthy** solves **service creation ordering at startup**; retry/backoff addresses **connection resilience across the entire application lifecycle**.

### 14. Do Not Confuse Healthchecks with Liveness, Readiness, or Completed Migrations

In some orchestration platforms, liveness and readiness are distinct concepts. With traditional Docker healthchecks, you usually expose **a single health status** via one test command. This creates trade-offs:

- If the probe only checks **the process is running**, false positives happen: the app stays healthy even when unable to reach the database.
- If the probe requires **all external dependencies to work**, the app can turn unhealthy during transient blips even though the HTTP server itself is alive and capable of returning controlled errors.
- If the probe always performs **real data writes**, it can cause side effects or heavy load.

Therefore, clarify what the healthcheck is meant for. In this lesson, the API needs Redis to deliver functionality; Redis-backed readiness is chosen as the healthcheck to serve the client's startup condition. In production, you may separate **/live** and **/ready** endpoints for different monitoring/orchestration consumers. Docker Compose does not automatically turn those two endpoints into two separate signals.

**A healthy database does not prove migrations ran.** An upgrade pipeline usually needs a separate migration step and proof of successful completion.

Illustrative one-shot job structure (images/commands are representational, **not a directly runnable compose.yaml**):

~~~yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]

  migrate:
    image: example/migrator:1.0
    command: ["run-migrations"]
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Real projects must provide DB configuration, authentication, secrets, migration scripts, and valid image versions. **pg_isready** primarily checks whether PostgreSQL accepts connections; it **is not verification of migrations, role privileges, or schemas**. Do not use **service_healthy** for a migration job when you want to wait for the process to exit successfully.

### 15. Diagnosing Timeouts While Waiting for Healthy

If running **docker compose up -d** fails to initialize API/client as expected:

1. **Check that `healthcheck` is nested under the right service.**
2. **See whether the dependency is `starting`, `healthy`, or `unhealthy`** via **docker compose ps -a**.
3. **Read dependency logs** to see if the service actually opened its port or the database hit init errors.
4. **Run the probe directly inside the dependency**, e.g., **docker compose exec cache redis-cli ping**.
5. **Inspect health history** with **docker inspect** to check test exit codes and output.
6. **Verify `interval`/`timeout`/`retries`/`start_period`** match realistic startup speed.
7. **Review DNS, service names, networks, and target ports** if the healthcheck touches another service.
8. **Distinguish probe errors from app errors:** a healthy container does not guarantee endpoints are reachable from the host or dependents.

Troubleshooting table:

| Symptom | Possible Cause | Action |
|---|---|---|
| **dependency failed to start: container ... is unhealthy** | Dependency did not pass healthcheck after probes | Inspect health log, startup log, fix root cause instead of removing the gate immediately |
| Redis running yet API is not created | Redis healthcheck missing command, bad syntax, or timeout too low | **docker compose exec cache redis-cli ping**, check image and test |
| Redis healthy yet API returns 503 right after starting | API is warming up or hit its own runtime error | Check **READY_DELAY_SECONDS**, API logs, and grace period |
| API running yet client is not created | API health status is not healthy yet | Check **/health** endpoint and **client.depends_on.api** condition |
| API healthy immediately even though DB/cache is unusable | Probe only checks TCP/process | Write a readiness test covering the required dependency |
| **curl localhost** inside API works yet client calling **api:8000** fails | API bound to 127.0.0.1 instead of network interface, or wrong network membership | Check listen address and network, do not just tweak ports |
| API unhealthy after Redis stops; client keeps running | **depends_on** is not a continuous lifecycle controller | Design retries/reconnects and monitoring, restore Redis |
| Healthcheck using **curl** reports **not found** | Minimal image lacks curl | Use an available binary such as Python urllib, appropriate wget, or an app command |
| Healthcheck returns 0 despite wrong response | Shell pipeline returns exit code of another command, or probe doesn't validate response | Check CMD/CMD-SHELL and proper exit codes |
| Probe command slow, health flapping | Timeout, interval, or probe is too heavy | Reduce probe cost, tune thresholds to real SLOs |
| Edited healthcheck YAML yet status unchanged | Container was not recreated with new config | **docker compose up -d SERVICE** to apply; force recreate only if needed |
| **docker compose restart api** still uses old environment variables | Restart does not recreate containers | Use **up** to update changed container configurations |
| **--no-deps** lets API run before Redis | Flag skips Compose dependency handling | Use only when intentionally running services independently with recovery strategies |
| API depends on healthy DB yet migrations haven't finished | DB healthcheck does not measure schema version | Use a migration job and **service_completed_successfully** where appropriate |

**Never fix errors by setting a healthcheck to always return 0** just to make Compose finish. Doing so destroys the observability value of the healthy signal.

### 16. Operational Limitations You Must Know

#### 16.1. Conditional Startup Is Not a Permanent Conditional Lifecycle

After Compose creates **api** and **client**, changes to Redis's health status **do not automatically cause Compose to rerun all startup logic**, roll back data, or restart dependents. Docker can apply a container restart policy when the **main process exits** per policy rules, yet an **unhealthy** health status alone is not a **restart container** command.

Therefore, systems must handle **temporary dependency loss**, timeouts, reconnects, bounded retries, and business-appropriate degradation.

#### 16.2. Healthchecks Do Not Replace Security

Lab Redis publishes no host port, yet services on the same network can still reach it. Real systems need authentication, TLS where appropriate, secrets, network segmentation, and access control. **Never put literal credentials in healthcheck commands** because inspect/logs can expose them.

A passing healthcheck also does not prove backups can be restored, volume data is intact, or replication is in sync. Verify those goals through dedicated procedures.

#### 16.3. Compose Version Scope

Long-syntax **depends_on**, condition values, and extended healthcheck options can vary in support across Compose releases and deployment platforms. This lab targets **modern Docker Compose plugin v2**. Run:

~~~bash
docker compose version
docker compose config --quiet
~~~

If a field is unsupported, consult the plugin/Compose Specification for your version rather than guessing field names. Legacy **docker-compose** v1 and **docker compose** v2 do not share identical feature sets.

#### 16.4. Distinguish `docker compose up` from `docker compose run`

**docker compose up** applies the configured dependency graph to bring up the stack. For targeted service commands like **docker compose up -d --no-deps api**, you tell Compose to skip initializing dependencies for that operation. Do not use **--no-deps** if you rely entirely on health gates to guarantee dependencies are ready.

**docker compose run** creates a one-off container for a dedicated task and does not mirror every condition/port/lifecycle rule of **up**. When validating the full startup flow, prefer **up** with the proper configuration.

### 17. Extended Practice: Designing a Complete Startup Chain

An application stack might look like:

~~~text
database (healthcheck)
    ↓ service_healthy
migration job (exit 0 on completion)
    ↓ service_completed_successfully
API (real healthcheck)
    ↓ service_healthy
worker/client
~~~

Each edge has its own condition:

- Database must **pass readiness checks**.
- Migration must **execute successfully once**.
- API must **be ready to serve** required requests.
- Worker/client should implement **retry/reconnect** if the API changes state after startup.

However, **do not add unnecessary dependencies**: a service performing tasks independent of the API should not be blocked on the API's health. Choose edges based on **actual requirements** rather than chaining the whole system just to look ordered.

Avoid dependency cycles such as **api depends_on worker** and **worker depends_on api**; a startup graph with a cycle has no valid topological order. If two services need bidirectional communication once running, design a single startup direction when truly required, or let the applications discover each other once both are up.

### 18. Practice Exercises

**Exercise 1 — Predict order.** Given:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_healthy
~~~

Question: Is the API created merely because the Redis container is running? **Answer:** No; Compose waits for **cache** to be marked healthy by the **redis-cli ping** probe in applicable dependency startup flows.

**Exercise 2 — Why is health status still `starting`?** The API has **start_period: 5s**, **interval: 3s**, **retries: 8**, and a simulated 12-second warmup. Explain why it can be running without being healthy yet, and why the healthcheck can return HTTP 503 multiple times without immediately becoming unhealthy.

**Exercise 3 — Spotting a weak probe.** An API healthcheck only checks **listening socket 8000**, while its core functionality requires PostgreSQL access. Propose a readiness probe reflecting real business requirements while considering cost and avoiding data mutation.

**Exercise 4 — Fixing a missing check binary.** An image lacks curl, yet Compose healthcheck uses **curl -f http://localhost:8000/health**. Fix it using Python urllib if Python is present, or add an appropriate probe tool during build as needed. Explain why wrong shell/CMD syntax also fails probes.

**Exercise 5 — Proving dependencies apply only at startup.** Bring up the lab, wait until all three services work, run **docker compose stop cache**, and observe **ps**, **logs client**, and **/health**. Then run **docker compose start cache**. Explain why client remains alive and recovers when Redis returns.

**Exercise 6 — Migration job.** A job runs migrations and exits 0; the API may only start once migrations finish. Why pick **service_completed_successfully** over **service_healthy**? Draw the `database → migrate → api` chain with appropriate conditions.

**Exercise 7 — Localhost healthcheck.** The API runs and returns HTTP 200 on **127.0.0.1:8000/health** inside its own container, yet client cannot reach **api:8000**. List at least three next checks: server bind address, shared network/DNS, actual listening port, and firewall/namespace if needed.

**Exercise 8 — Avoiding false-safety designs.** A teammate proposes adding **sleep 30** to every service and removing healthchecks and retries. Point out three problems: fixed timers do not reflect readiness, unnecessary startup slowness, and inability to recover from post-startup dependency loss.

**Exercise 9 — Evaluating alerts.** The API turns **unhealthy** when Redis goes down while the HTTP process keeps running. Is this necessarily a healthcheck bug? Explain the chosen readiness semantics and why readiness and liveness signals should be separated in larger systems.

### 19. Self-Assessment Checklist

- [ ] I can distinguish **started**, **running**, **healthy**, and **ready**.
- [ ] I can write an appropriate healthcheck for a service and know it runs inside the container.
- [ ] I understand **test**, **interval**, **timeout**, **retries**, and **start_period**.
- [ ] I know when to use **CMD** versus **CMD-SHELL**.
- [ ] I know how to declare **depends_on.cache.condition: service_healthy**.
- [ ] I understand short-syntax **depends_on** does not guarantee dependency readiness.
- [ ] I can distinguish **service_started**, **service_healthy**, and **service_completed_successfully**.
- [ ] I can run the **Redis → API → client** lab driven by readiness gates.
- [ ] I observed the API running while `/health` returned 503 before becoming ready.
- [ ] I know how to inspect with **docker compose ps**, **logs**, **exec**, and **docker inspect**.
- [ ] I can explain why Compose does not automatically stop client when Redis turns unhealthy.
- [ ] I know applications still need retries, timeouts, and reconnects after startup.
- [ ] I do not use always-0 healthchecks or fixed **sleep** timers as substitutes for real readiness.
- [ ] I understand healthchecks do not replace security, backups, or persistent data handling.
- [ ] I know not to use **down -v** merely to fix a startup failure.

When finished with the lab and containers are no longer needed:

~~~bash
docker compose down
~~~

This command stops and removes containers and networks created by the project, **preserving the `redis_data` named volume by default**. Do not run **docker compose down -v** to end the readiness lab if you wish to keep Redis data stored in the volume. When restarting from scratch, use **docker compose up -d --build**; to inspect step-by-step ordering, open a second terminal and watch **docker compose ps -a** while **up** enforces the health gates.

**Expected outcome:** You can configure healthchecks reflecting dependency readiness, use **depends_on: condition: service_healthy** to control service creation order in Docker Compose, and verify via states/HTTP/logs instead of guessing timings. At the same time, you clearly recognize the limits: healthy conditions reduce premature-startup failures but **do not replace** fault tolerance, monitoring, and connection recovery across the lifecycle of a multi-container stack.
