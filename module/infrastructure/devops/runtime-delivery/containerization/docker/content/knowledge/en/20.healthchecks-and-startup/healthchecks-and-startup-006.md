# Dependency waiting and application-side connection retries

## 1. Starting in the right order does not mean the system is ready

In Docker, a web application may depend on a database, message queue, cache, or another API. When multiple containers start concurrently, processes **are not necessarily ready to serve immediately after their containers enter the `running` state**.

Example:

1. Docker starts the PostgreSQL container.
2. PostgreSQL needs time to open data files, replay logs, recover from an unclean shutdown, or load configuration.
3. Docker starts the API container.
4. The API tries to connect to the database once, hits `connection refused`, and exits.
5. Moments later the database finishes initializing, yet the API has already failed even though the entire infrastructure is healthy.

Changing container startup order **does not completely eliminate** this failure mode. Even after the API has been running for hours, the database can still restart, undergo leader failover, suffer brief network interruptions, or hit connection limits. Applications need **runtime connection resilience**, not just a startup waiting trick.

```mermaid
sequenceDiagram
    participant D as Dependency
    participant A as Application
    participant O as Docker/Compose
    O->>D: Start container
    O->>A: Start container
    A->>D: Connect / check readiness
    D-->>A: Not ready yet (refused / 503)
    A->>A: Stay unready, backoff + jitter
    A->>D: Retry with timeout
    D-->>A: Still not ready
    A->>A: Bounded wait
    D->>D: Initialization complete
    A->>D: Retry
    D-->>A: Success
    A->>A: Initialize resources and become ready
```

**Goal:** distinguish container start, liveness, readiness, and dependency readiness; design bounded application-side retries with error classification and sensible backoff; understand the role of `depends_on`/`HEALTHCHECK`; practice with a slow-readiness dependency; and avoid infinite retries, retry storms, and duplicate writes.

## 2. Four states to distinguish

| Concept | Question to answer | Example | What is not guaranteed |
|---|---|---|---|
| **Container running** | Has the main process started? | `docker ps` reports `Up` | HTTP server or database is accepting requests |
| **Liveness** | Is the process alive and making enough progress to keep running? | `/live` endpoint returns 200 | All dependencies are ready |
| **Readiness** | Can this instance serve the **intended request types** yet? | `/ready` checks traffic-serving prerequisites | It will remain ready forever |
| **Dependency readiness** | Has the dependent service met the required conditions for this use case? | DB reachable, schema compatible, minimal query succeeds | Every future business operation will succeed |

Docker Engine tracks container states such as `created`, `running`, and `exited`; when a healthcheck is configured, Engine also observes health states such as `starting`, `healthy`, and `unhealthy`. **A container can be `running` yet `unhealthy`**.

In distributed applications, readiness can **change over time**: initially unready, then ready, then temporarily losing readiness when a critical dependency is disrupted. Your design must decide which conditions stop the instance from receiving traffic versus which genuinely warrant restarting the process.

### 2.1. An open TCP port does not mean business readiness

Suppose a database has opened TCP port 5432. A TCP check may succeed, yet the application still fails because:

- The DB is in recovery mode, not yet accepting writes or finishing primary election.
- The account has not yet been granted permissions on the target database/schema.
- Migrations/schema changes required by the new API version are incomplete.
- Connection pools initialize, yet the first query fails.
- A dependent HTTP endpoint still returns `503 Service Unavailable`.

Therefore, probes must match the **dependency's actual readiness level**. Never treat a passing `nc -z db 5432` as full proof that business operations can proceed.

### 2.2. Liveness should not always depend on every other service's readiness

If `/live` queries the database and fails whenever the database slows down, an orchestrator configured to restart on liveness failures can create restart loops, piling extra load onto the database right when it is struggling.

Typically:

- **Liveness:** evaluates whether the process is stuck/broken and needs restarting; avoid deep probes and network dependencies unless truly necessary.
- **Readiness:** evaluates whether this instance should receive traffic; can include **mandatory** dependencies.
- **Startup check:** allows a longer initial bootstrap window while enforcing a clear failure threshold and behavior.

No single readiness definition fits every application: a read-only API might keep serving even if a queue is down, whereas a payment workflow may have to reject requests if the DB is unavailable.

## 3. Three ways to "wait for dependencies" and each one's role

### 3.1. Fixed-duration sleep delays

```bash
# Anti-pattern when used as the primary mechanism.
sh -c 'sleep 10; exec ./app'
```

`sleep 10` has no idea whether the dependency is actually ready. On fast machines it wastes 10 seconds; on slow machines the database might need 30 seconds and the app still crashes. This is not a state check.

### 3.2. Waiting in an entrypoint/wrapper script

A `wait-for-it` script or TCP-polling loop before launching the main process can help some simple workflows. However:

- TCP connect does not prove schemas, permissions, or business readiness.
- If executed **only once before startup**, post-startup disconnects remain unhandled.
- An unbounded wait script can mask permanent configuration errors indefinitely.
- Scripts that omit `exec` break signal forwarding, graceful shutdown, and container exit codes.

Wait scripts can serve as a **supplementary** helper, never a replacement for application-level fault tolerance.

### 3.3. Application-level retries and readiness management

A more durable approach is having the application know **which dependencies are mandatory**, what check is meaningful, what timeouts apply, which errors are retryable, and when to report readiness false or exit startup with a clear error code.

For example, an API can:

1. Read and validate configuration, **failing fast** if secrets/URLs are missing or malformed.
2. Begin initializing connection pools.
3. Attempt DB connection with a **per-attempt timeout**.
4. On transient errors, retry using **exponential backoff + jitter** within an **overall deadline**.
5. Once connected and readiness criteria pass, mark readiness true.
6. If still unready at the deadline, log the cause and either exit non-zero or remain running with readiness false per the chosen architecture.
7. At runtime, handle dropped connections using reconnects, pool validation, and operation-appropriate retries.

Both options in step 6 can make sense: a batch job that cannot function without the DB may exit; an API may keep `/live` up, return `/ready = 503`, and wait for the dependency to return. Decide based on SLOs, orchestration, traffic patterns, and startup budgets.

## 4. Which parts do Docker `HEALTHCHECK` and Compose `depends_on` solve?

Dockerfiles support declaring healthchecks, and Docker Compose supports configuring them per service:

```dockerfile
# Illustrative syntax only; the image must contain the actual check tool.
HEALTHCHECK --interval=5s --timeout=2s --start-period=15s --retries=3 \
  CMD /app/check-ready || exit 1
```

Engine runs the probe on schedule and updates `starting`/`healthy`/`unhealthy` based on the outcome. `start-period` grants tolerance for early startup failures under healthcheck rules; it **does not force Docker to delay starting the process**.

Compose can wait for a dependency to become healthy before **creating/starting dependent services**:

```yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy

  db:
    image: example/db:1
    healthcheck:
      test: ["CMD", "/app/check-db-ready"]
      interval: 5s
      timeout: 2s
      retries: 8
      start_period: 15s
```

This is a **structural example**, not runnable verbatim because the images and `/app/check-db-ready` are placeholders.

### 4.1. `service_started` vs `service_healthy`

| Mechanism | When is the dependency considered satisfied? | Key limitation |
|---|---|---|
| Short-form `depends_on` | Dependent service started per Compose ordering | Does not guarantee application readiness |
| `condition: service_started` | Dependency container has started | Does not prove port/queries are ready |
| `condition: service_healthy` | Dependency has a healthcheck and reached `healthy` | Holds only at the startup check moment; can lose health later |
| Application-side retry | Based on live connection/check results and app policy | Must implement timeouts, backoff, and error handling yourself |

`depends_on` is not a runtime connection-recovery system. After the API starts, the database can still restart or fail over; the API must still detect stale connections and reconnect.

### 4.2. `unhealthy` does not mean Docker Engine auto-restarts

For standard Docker containers, a healthcheck reporting `unhealthy` **does not automatically cause Docker Engine to restart the container**. Restart policies such as `on-failure`, `always`, and `unless-stopped` respond primarily to **process/container lifecycle exits**, not general healthcheck transitions.

An orchestrator may behave differently, so always verify your platform's actual mechanics. Never design around the assumption that "if the healthcheck fails, Docker will heal it by restarting."

### 4.3. Races still exist even when `service_healthy` works

Suppose Compose waits for the DB to turn healthy and then starts the API. Immediately afterward, the DB restarts, the network glitches, or credentials rotate. When the API opens its connection, the DB is unavailable again. This is a **race condition that startup ordering alone cannot eliminate**.

Hence **Compose gating and application retries complement each other without replacing one another**:

- Gating reduces initial startup errors and keeps pipelines cleaner.
- Retries absorb transient glitches at both startup and runtime.
- Readiness informs traffic routers whether an instance can serve.

## 5. Classifying errors: when should you retry?

A sound retry policy does not catch every exception and sleep blindly. Proper classification prevents wasted load or masking config bugs.

| Symptom | Initial assessment | Recommended behavior |
|---|---|---|
| `Connection refused` while dependency boots | Likely transient | Retry with backoff and overall limit |
| Connect/read timeout | Possibly transient; inspect load | Bounded retry; check timeouts and concurrency |
| DNS missing record right as service starts | Possibly transient in service discovery | Retry with deadline; check hostname/network |
| HTTP `503`/`502`/`504` | Usually transient dependency error | Bounded retry; honor `Retry-After` when provided |
| HTTP `429 Too Many Requests` | Rate limited | Backoff and honor `Retry-After`, reduce request rate |
| HTTP `500` | May be transient or a bug | Controlled retry; check contract/idempotency and logs |
| HTTP `400`/`404` from wrong endpoint | Usually client or configuration bug | Fail fast or fix config; do not retry blindly |
| HTTP `401`/`403` | Authentication/authorization | Refresh credentials via supported flow or fail; never loop endlessly |
| TLS certificate invalid | Trust/hostname mismatch or expired cert | Fail fast and fix trust/certs; never disable TLS verification |
| Incompatible DB schema version | Deployment/migration mismatch | Do not keep reconnecting expecting the network to fix the schema |
| Exhausted connection pool / overload | Transient yet retries amplify load | Limit concurrency, backoff, circuit breaker |
| Resource genuinely does not exist | Business/input error | Do not retry unless contract specifies eventual consistency |

**Note:** the table above is a starting guide. For example, DNS `NXDOMAIN` caused by a typo in a service name will **never disappear via retries**; HTTP 404 might be temporary in a specific eventual-consistency API. Always follow the dependency's contract.

### 5.1. Readiness queries differ from business requests

A `SELECT 1` check confirms the DB answers a minimal query; it does not guarantee the DB is in the right role, migrations completed, or business transactions will succeed. Readiness should reflect conditions necessary **and practical** for the traffic being served, avoiding heavy probes that strain the DB.

Some runtime operations are unsafe to retry automatically:

- **GET/read-only** operations are usually safer to retry, though stale reads, rate limits, and timeouts still matter.
- **POST money transfers or order creations** might already have executed on the server even though the client timed out. Blind retries create duplicate transactions.
- **Database transactions** may require rolling back and starting a fresh transaction per contract.

For mutating requests, require **idempotency keys**, unique constraints, transactional outboxes, or deduplication before retrying automatically. Retrying a **startup connection** and retrying an **already-dispatched transaction** have very different data-safety implications.

## 6. Designing bounded retries: timeout, backoff, and jitter

### 6.1. Per-attempt timeout

If a single connect call can hang for minutes, outer backoff logic will not help the app start on time. Each attempt needs sensible bounds:

- **Connect timeout:** max wait to establish the connection.
- **Read/response timeout:** max wait for the dependency to respond.
- **Operation timeout:** max total duration for the operation when supported by the client/library.

Timeouts must account for DNS lookup, TLS handshake, connection pooling, and the full request lifecycle. Different client libraries define `timeout` differently; never assume a single `timeout=2` covers every phase.

### 6.2. Exponential backoff

Instead of polling every few milliseconds and hammering a recovering dependency, increase the delay:

\[
d_n=\min(d_{\max},\,d_0\cdot 2^{n-1})
\]

With `d0 = 0.5 s` and `dmax = 4 s`:

| Failure count | Capped base wait time |
|---|---:|
| 1 | 0.5 s |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 onward | 4 s |

Growing with a cap lowers request density while the dependency initializes. However, if hundreds of containers **start simultaneously and wait at identical 0.5/1/2/4-second marks**, they can still trigger a **retry storm**.

### 6.3. Jitter to prevent synchronized retries

A common approach is **full jitter**: pick a random wait between 0 and the base backoff ceiling:

\[
\text{sleep}_n \sim U(0,\,d_n)
\]

This spreads retry timestamps across instances. In real systems, you can use bounded jitter with a minimum floor to avoid overly tight bursts, while honoring server `Retry-After` headers and rate limits.

### 6.4. Overall deadline and retry budget

Never write `while true` and wait forever. Enforce an **overall deadline** for startup (e.g., 40 seconds in the lab), in addition to per-attempt timeouts.

Upon reaching the deadline, the application must behave deterministically:

- Log the dependency, last error, and elapsed duration clearly.
- Exit with a non-zero code so orchestration recognizes startup failure; **or**
- Stay running with readiness false and continue background attempts per defined policy.

At high load, also enforce a retry budget so dozens of microservice tiers do not multiply requests down the stack. A single user request should not be retried independently at every layer for the same fault.

### 6.5. Use a monotonic clock

Measure deadlines using **monotonic** time rather than wall-clock time, which NTP adjustments can shift. A system clock jump should never cause retries to spin forever or abort early.

## 7. Lab: dependency opens port first, becomes ready later

This lab builds two Python services using the standard library, requiring no real database, no runtime Internet access, and no `requests` package. An HTTP server **starts immediately yet returns 503 on `/ready` for the first 12 seconds**, while the client retries with timeouts, exponential backoff, and jitter.

Goals:

1. Prove **process running does not mean readiness**.
2. Observe that Compose `depends_on: service_started` does not wait for readiness.
3. Verify application-side retries ride out the dependency's unready window.
4. Compare results against `condition: service_healthy`.
5. Read healthcheck status and logs to distinguish network errors from HTTP 503.

Requires Docker Engine, the `docker compose` plugin, and permission to pull the Python image if not cached. Steps use lab resources only. Check the project directory and Compose project name beforehand so you do not affect other apps.

### 7.1. Directory layout

```text
retry-lab/
├── Dockerfile
├── dependency.py
├── client.py
└── compose.yaml
```

No `ports:` declaration is needed: both services talk via the DNS name `dependency` on Compose's default network. The `client` container is a **one-shot startup test**, not a production HTTP server.

### 7.2. Shared Dockerfile

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY dependency.py client.py /app/
RUN addgroup -S app && adduser -S -G app app
USER app
```

The image uses Python to serve and call HTTP; service commands are set in Compose. A non-root user can open port 8080. Base image tags are used in the lab for simplicity; production should pin verified digests and follow an image update policy.

### 7.3. Dependency: immediate liveness, delayed readiness

Contents of `dependency.py`:

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

started_at = time.monotonic()
ready_after = float(os.environ.get("READY_AFTER_SECONDS", "12"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status, payload = 200, b"ALIVE\n"
        elif self.path == "/ready":
            if time.monotonic() - started_at >= ready_after:
                status, payload = 200, b"READY\n"
            else:
                status, payload = 503, b"NOT_READY\n"
        else:
            status, payload = 404, b"NOT_FOUND\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


print(
    f"Listening on 0.0.0.0:8080; ready in {ready_after}s",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

The server opens TCP port 8080 right away and returns HTTP 200 on `/live`. Yet `/ready` returns HTTP 503 until at least `READY_AFTER_SECONDS` seconds have elapsed on the monotonic clock. Thus the experiment intentionally creates **"TCP connect succeeds while dependency is not yet ready."**

### 7.4. Client: retry with deadline, exponential backoff, and jitter

Contents of `client.py`:

```python
import os
import random
import sys
import time
import urllib.error
import urllib.request

url = os.environ.get(
    "DEPENDENCY_URL", "http://dependency:8080/ready"
)
budget = float(os.environ.get("STARTUP_TIMEOUT_SECONDS", "40"))

if budget <= 0:
    print("Invalid STARTUP_TIMEOUT_SECONDS", flush=True)
    sys.exit(2)

deadline = time.monotonic() + budget
attempt = 0

while True:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print("Startup deadline exceeded", flush=True)
        sys.exit(1)

    attempt += 1
    try:
        with urllib.request.urlopen(
            url, timeout=min(2.0, remaining)
        ) as response:
            payload = response.read(32).decode().strip()
            if response.status == 200 and payload == "READY":
                print(
                    f"Dependency ready after attempt {attempt}",
                    flush=True,
                )
                sys.exit(0)
            print(
                f"Unexpected response: {response.status} {payload}",
                flush=True,
            )
            sys.exit(2)

    except urllib.error.HTTPError as exc:
        if exc.code not in (429, 500, 502, 503, 504):
            print(f"Permanent HTTP error: {exc.code}", flush=True)
            sys.exit(2)
        reason = f"HTTP {exc.code}"

    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Lab: bounded overall by deadline.
        # Production: classify DNS/TLS/config errors to fail fast.
        reason = f"{type(exc).__name__}: {exc}"

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        print(f"Deadline exceeded; last error: {reason}", flush=True)
        sys.exit(1)

    ceiling = min(4.0, 0.5 * (2 ** min(attempt - 1, 5)))
    pause = min(remaining, max(0.1, random.uniform(0, ceiling)))
    print(
        f"Attempt {attempt}: {reason}; retry in {pause:.2f}s",
        flush=True,
    )
    time.sleep(pause)
```

Key details explained:

- `urlopen(..., timeout=min(2.0, remaining))` caps each HTTP request attempt in the example; in production check real timeout semantics of your HTTP/DB client.
- HTTP 503 is treated as transient. HTTP 401/403/404 are not retried forever; they exit via the permanent failure branch.
- `time.monotonic()` enforces the **overall deadline**; there is no infinite wait loop.
- `ceiling` grows exponentially capped at 4 seconds.
- `random.uniform` adds jitter; `max(0.1, ...)` imposes a minimum floor to prevent tight spinning.
- Exit code **0** means the client verified the dependency is ready; **1** means the deadline expired; **2** means a non-transient error occurred.

This is an **illustrative startup client**, not a complete production HTTP client. Production systems also need `Retry-After` handling, TLS/cert validation, DNS classification, logging/metrics, retry budgets, cancellation/shutdown handling, and connection pooling.

### 7.5. Compose: intentionally wait only for container start

File `compose.yaml`:

```yaml
services:
  dependency:
    build: .
    command: ["python", "-u", "/app/dependency.py"]
    environment:
      READY_AFTER_SECONDS: "12"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 2s
      timeout: 2s
      retries: 10
      start_period: 2s

  client:
    build: .
    command: ["python", "-u", "/app/client.py"]
    environment:
      DEPENDENCY_URL: "http://dependency:8080/ready"
      STARTUP_TIMEOUT_SECONDS: "40"
    depends_on:
      dependency:
        condition: service_started
```

Here:

1. Compose creates a shared network for the project; `client` resolves `dependency` via DNS name `dependency` and internal port `8080`.
2. `service_started` ensures container start ordering, **without waiting for `/ready` to return 200**.
3. The healthcheck probe calls `/ready` **inside the `dependency` container**. On HTTP 503, Python raises `HTTPError` so the command exits non-zero; on HTTP 200, the probe succeeds.
4. `start_period` governs early failures under healthcheck rules; it does not stop `client` from running during that time.
5. `client` retries `connection refused` if the server has not opened its port yet, and `HTTP 503` once the port is open yet unready.
6. No `ports:` is needed since communication stays on the Compose network.

### 7.6. Run and observe

Inside `retry-lab`:

```bash
docker compose config
docker compose up --build -d
docker compose ps -a
docker compose logs client dependency
```

Expected behavior:

- Right after launch, `dependency` may show `starting`; `/ready` is not ready yet.
- `client` logs lines like `Attempt N: HTTP 503` or transient connection errors, with varying retry pauses from jitter.
- Roughly 12 seconds after the `dependency` process starts, `/ready` returns 200 and `client` logs `Dependency ready after attempt N`.
- `client` **exits with code 0** because it is a one-shot startup check; the `dependency` server stays running. The `client` container is not a long-lived web service.

Check health and exit code with:

```bash
docker compose ps -a

# Get the dependency container ID in this Compose project.
docker compose ps -q dependency

# In a POSIX shell:
docker inspect "$(docker compose ps -q dependency)" \
  --format 'Health={{.State.Health.Status}}'

docker compose logs --tail=50 client dependency
```

If `client` runs before DNS or the dependency's listener comes up, it logs connection errors on its first attempts; that is exactly what retries handle. If `client` times out or exits permanently, inspect logs, network, endpoint, listener, and dependency state.

**Clean up lab resources:**

```bash
docker compose down
```

Run only in the exact lab directory/project. This stops/removes containers and networks belonging to the Compose project; there is no need to delete Python images/BuildKit cache or run `docker system prune`.

## 8. If `service_started` is replaced with `service_healthy`, are retries still needed?

To compare, change `client`'s `depends_on` block to:

```yaml
    depends_on:
      dependency:
        condition: service_healthy
```

Then recreate the lab containers via Compose following standard project workflow—stopping the lab, validating config, and starting again:

```bash
docker compose config
docker compose up --build -d
docker compose ps -a
docker compose logs client dependency
```

With `service_healthy`, Compose waits for `dependency` to report `healthy` from its healthcheck before starting `client`. In this experiment, `client` **may succeed on its very first attempt**, because `/ready` already returns 200.

Yet applications must still keep retries because:

- The dependency can drop connections right after Compose confirms healthy.
- Docker networking, DNS, connection pools, or the real backend can glitch after startup.
- In production, a service may run outside the same Compose project or behind registries/service discovery.
- A dependency can report healthy while specific business operations still fail.
- Instances may be scaled/recreated at different times from initial startup.

**Never remove retries just because `depends_on: service_healthy` worked in a lab.** Gates help startup, while retries handle dynamic runtime failures.

## 9. Avoid confusing healthchecks with restart policies

| Scenario | Typical result on standard Docker Engine | Required design |
|---|---|---|
| Process running, healthcheck fails | Container status becomes `unhealthy` while process stays running | Observability/alerting and platform-level traffic routing |
| Process exits non-zero with `--restart=on-failure` | Docker may restart per policy | Fix root cause, prevent crash loops |
| Process healthy yet dependency disconnects | No guarantee Docker auto-restarts | App-level retry/reconnect, readiness false when needed |
| `depends_on: service_healthy` passed, then DB goes down | Startup condition does not handle subsequent runtime faults | Application resilience and separate recovery mechanisms |

A restart policy does not replace retries. Repeated restarts can:

- Spike connection storms against a recovering dependency.
- Discard in-memory state or in-flight work.
- Create **crash loops** and hinder debugging.
- Add latency and drop requests if routing/readiness is absent.

If a process truly cannot do meaningful work without a dependency, failing fast **after a bounded deadline** may be appropriate. If it can recover without restarting, staying not-ready with background retries is usually better. This choice must align with your architecture and real scheduler/traffic controller behavior.

## 10. Startup and runtime: two distinct retry lifecycles

### 10.1. Startup

At startup:

- Validate configuration, secrets, and endpoints first.
- Initialize pools/clients with bounded timeouts.
- Confirm **mandatory** dependencies are ready at the level the app needs.
- Report readiness true only when the instance is eligible for traffic.

Do not let optional dependencies act as **startup blockers**. For example, optional analytics can run in degraded mode, whereas an order-writing DB may be a core dependency.

### 10.2. Runtime

Once the application is running:

- TCP connections can drop when backends restart or load balancers shift endpoints.
- DNS/service discovery can return new IPs; clients must not cling to broken connections forever.
- Connection pools must detect stale connections, open fresh ones, and enforce timeouts.
- When critical dependencies are unavailable, the app can flip readiness false or reject certain requests.
- Requests with side effects must use idempotency/deduplication when retried.

Never assume "connected once means connected for the container's entire life." That assumption causes applications to keep failing after rolling restarts even when Compose startup worked cleanly.

### 10.3. Shutdown and cancellation

When Docker sends `SIGTERM` to stop a container, the application should:

1. Stop accepting new work or flip readiness false.
2. Cancel pending retry sleeps so waiting does not block shutdown.
3. Close pools/connections and finish or roll back work per policy.
4. Exit within the configured `stop_grace_period`/stop timeout.

In Python and other languages, long-running production retry loops must honor cancellation tokens/signals; `client.py` in our lab exits on success or deadline and does not implement full graceful shutdown.

## 11. Avoiding retry storms and cascading failures

When a critical database or API recovers, hundreds of containers may retry at once. If every service runs an unjittered `sleep 1` loop, the dependency can be overwhelmed the moment it comes back up.

Protective layers:

| Mechanism | Problem addressed | Notes |
|---|---|---|
| **Exponential backoff** | Lowers retry frequency during prolonged outages | Use a cap and deadline |
| **Jitter** | Spreads retry timing across many instances | Does not fix overload alone |
| **Connect/read timeouts** | Prevents each attempt from hanging indefinitely | Must cover DNS/TLS/pool |
| **Retry budget** | Caps extra load generated by retries | Enforce at the right layer |
| **Circuit breaker** | Pauses requests to consistently failing dependencies | Needs half-open probes so recovery isn't blocked |
| **Bulkhead/concurrency limit** | Stops a broken dependency from exhausting threads/pools | Balances throughput and timeouts |
| **Rate limit / `Retry-After`** | Respects backend serving capacity | Do not hammer 429 responses |
| **Metrics + alerts** | Shows whether the system is recovering or stuck | Avoid noisy alerts on normal transient retries |

A system may have retries in the HTTP client, API service, middleware, and database driver. If every tier retries three times unchecked, backend calls multiply exponentially. Pick **where retries belong** and bound cross-tier amplification.

### 11.1. Signs you must shed load rather than increase retries

- `too many connections` or pool exhaustion errors rise with client count.
- Dependency is CPU-throttled or running out of memory.
- Queues grow rapidly even as retries continue.
- HTTP 429/503 counts spike after container groups restart.

Fixes include reducing concurrency, tuning pools, scaling the backend, staggering startups, resolving bottlenecks, or enabling circuit breakers; **raising retry counts** does not automatically cure overload.

## 12. Readiness and dependencies in multi-service architectures

Suppose an API has three dependencies:

| Dependency | Mandatory for every request? | Suggested startup behavior |
|---|---|---|
| Orders database | Yes for order reads/writes | Wait for connection/minimal query and managed migrations |
| Redis cache | Possibly not, if API has a fallback | Need not block full startup; allow controlled degraded mode |
| Analytics API | Usually not | Background/async queue retries; never block primary requests |

Do not write `/ready` so that every external service must return 200 before the API is considered alive, as systems can often serve core functions safely when auxiliary dependencies fail.

### 12.1. Migrations and leader election are more than TCP connect

In multi-replica rollouts, if **every API replica runs schema migrations** as soon as the DB connects, races, locks, or duplicate migration errors can happen. Instead:

- Separate migrations into a controlled job or deploy step.
- Use migration tools enforcing proper locking/versioning.
- Have the app verify required schema/version in readiness.
- Enable traffic only once app versions match current data schemas.

If the dependency is a database with read/write roles, checks must verify the instance can perform the required operations—a read-only replica may be healthy for reads yet **unready for writes**.

### 12.2. Should auth/TLS errors be retried automatically?

Authentication or trust failures usually stem from misconfiguration, missing permissions, or certificate chains. Never "fix" them by disabling certificate verification or looping endlessly with invalid passwords. If the system supports formal token refresh/rotation, follow that contract with bounded retries; otherwise fail with clear context and without logging secrets.

## 13. Observing the system when a dependency is not ready

### 13.1. Reading container health and logs

```bash
docker compose ps -a
docker compose logs --tail=100 dependency client
docker compose ps -q dependency

# Run while the dependency container still exists:
docker inspect "$(docker compose ps -q dependency)" \
  --format '{{json .State.Health}}'
```

`State.Health.Log` (when present) records probe results, exit codes, and capped output. Avoid letting probes print credentials, tokenized URLs, or user data. Docker health status does not replace app metrics, yet helps pinpoint where startup stalled.

### 13.2. Minimum recommended metrics and logs

| Data group | Example | Purpose |
|---|---|---|
| Startup latency | `dependency_ready_duration_seconds` | Measure time from start to readiness |
| Retry count | `dependency_connect_retry_total` | Track how often dependencies are unready |
| Retry classification | `error_type`, HTTP status, DNS/timeout | Separate transient glitches from config errors |
| Client timeout | p95 connect/read latency | Detect bottlenecks or backend overload |
| Readiness state | ready/unready transitions | Track instance eligibility for traffic |
| Circuit breaker / pool | open/half-open, active connections | Assess resilience and recovery capacity |
| Business errors | 5xx/timeout rate on critical endpoints | Measure user impact, not just process status |

Avoid logging full URLs containing secrets, connection strings with passwords, sensitive response bodies, or auth tokens. Across many replicas, retry logs can grow huge; use bounded structured logs, sampling where appropriate, and alerts tuned to real user impact.

## 14. Diagnostic workflow when the app still cannot connect

```mermaid
flowchart TD
    A["App reports dependency unready"] --> B{"Is host/port/auth config valid?"}
    B -->|"No"| C["Fail fast; fix config/secret/endpoint"]
    B -->|"Yes"| D{"Does DNS resolve service name?"}
    D -->|"No"| E["Check Compose network, service name, DNS"]
    D -->|"Yes"| F{"Does TCP connect succeed?"}
    F -->|"No"| G["Listener, port, startup, firewall, backoff"]
    F -->|"Yes"| H{"Does readiness/operation succeed?"}
    H -->|"No"| I["DB recovery/schema/role, 503/429, auth"]
    H -->|"Yes"| J["Mark ready and continue serving"]
```

### 14.1. Observation commands

```bash
# Check Engine and service status.
docker context show
docker compose ps -a
docker compose logs --tail=100

# Inspect project container networks.
docker network ls
docker compose ps -q dependency

# Probe directly inside dependency while container is running:
docker compose exec dependency \
  python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).read().decode())"
```

For `/ready` before initialization completes, Python `urlopen` raises `HTTPError 503`; that is expected during startup. Do not assume a network failure solely because a probe exits non-zero.

When testing connectivity **from the client container**, use hostname `dependency` and internal port `8080`; `127.0.0.1` inside `client` is `client`'s own loopback, not `dependency`'s.

### 14.2. Common error table

| Symptom | Common cause | Resolution |
|---|---|---|
| `connection refused` right after startup | DB/API process hasn't opened listener yet | Bounded retry; inspect logs and port |
| TCP connects yet HTTP `503` | Service opened port before becoming ready | Use readiness probe and backoff retries on 503 |
| Compose `depends_on` used yet API still fails | Waited only on `service_started` or post-healthcheck race | Use appropriate gate plus app-side retries |
| Container `healthy` yet real queries fail | Probe too shallow; schema/role/backend unready | Design probe matching business prerequisites |
| Container `unhealthy` yet stays running | Docker Engine does not auto-restart on unhealthy alone | Verify health and operational policy |
| Fine at startup, fails hours later | Dependency reconnect/failover/DNS change | Runtime reconnects, pool validation, readiness |
| `sleep 30` still fails in CI | Boot times fluctuate | Condition-based wait with deadline |
| Client retries infinitely on HTTP `401` | Wrong credentials/permissions | Fail fast or controlled auth refresh |
| TLS error while code keeps retrying | Trust/hostname mismatch or expired cert | Fix certs/CA; never disable TLS verification |
| DNS cannot resolve `db` | Wrong service name or mismatched Docker network | Check `docker compose ps`, network inspect, config |
| Updated DB image tag yet app still fails | Image swap didn't handle schema/compatibility automatically | Check migrations/versions and rollback plan |
| Many pods/containers retrying cause overload | Missing jitter/rate limits, multi-layer retries | Backoff + jitter + retry budget + concurrency limits |
| App exits immediately when dependency is down | Retry deadline too short or missing error classification | Tune policy to RPO/RTO/SLO, inspect logs |
| App hangs silently without errors | Connections lack timeouts or infinite retry loop | Per-attempt timeout + global deadline |
| Client timeout causes duplicate orders | Retrying non-idempotent mutating operations | Idempotency keys, deduplication, transaction semantics |
| Healthcheck querying DB slows DB down | Probe too heavy or interval too short | Reduce probe cost, balance interval and timeout |
| API readiness flaps continuously | Flaky dependency, probe lacks hysteresis | Set thresholds/policies and track impact |

## 15. Deployment checklist template

Before releasing a Docker service with dependencies:

1. List **mandatory** vs **optional** dependencies; define readiness per capability.
2. Treat startup ordering as only part of the problem; never rely on `depends_on` for connection recovery.
3. Configure connect/read timeouts and an explicit **overall startup deadline**.
4. Classify **transient** vs **permanent** errors; never retry invalid auth/config/schemas forever.
5. Use exponential backoff with **jitter and a wait cap**; honor `Retry-After`.
6. Enforce retry limits, rate/concurrency limits, and alerts against retry storms.
7. Decide whether hitting the deadline exits the process or leaves readiness false; align restart policies accordingly.
8. Keep healthchecks and readiness meaningful, lightweight, and secret-free in logs.
9. Distinguish service startup from mid-run disconnects; support reconnects and pool validation.
10. For write operations, ensure retries preserve idempotency/transaction semantics.
11. Test slow dependency startup, network drops, restarts, failovers, and DNS changes.
12. Test graceful shutdown so retry sleeps do not stall container termination.
13. Verify `docker compose config` and observe health/logs/metrics in a production-like environment.
14. Maintain investigation and rollback runbooks for timeout, pool, retry-policy, or migration changes.

## 16. Self-check questions

1. Why is a database container reporting `running` not enough for the API to query it successfully?
2. How do liveness and readiness differ? When should a disconnected dependency affect readiness only?
3. How do `depends_on: service_started` and `condition: service_healthy` differ in when dependent services start?
4. Why does an application still need its own retry/reconnect logic even when using `service_healthy`?
5. Does Docker Engine automatically restart a container merely because its healthcheck turns `unhealthy`?
6. What goes wrong with `sleep 10` when boot times vary between laptops and CI?
7. A TCP port is open while DB schema migrations are still running: is a TCP check sufficient for readiness?
8. Why is HTTP 503 usually retryable, whereas 401/403 requires different handling?
9. How does a per-attempt timeout differ from an overall deadline?
10. Compute the first four backoff waits with `d0=0.5s`, `dmax=4s`, and doubling.
11. What risk does jitter mitigate when 100 containers start together?
12. A client encounters HTTP 503 and then succeeds on retry after 12 seconds: what does that prove about startup ordering and application retries?
13. Why shouldn't you blindly retry a payment request that timed out?
14. If a dependency disconnects yet the API still serves read-only functionality, how should readiness behave?
15. If three service layers each retry 3 times, why does backend load risk exploding?
16. When using connection pools, what must happen after a DB failover or network blip?
17. Why must startup retry loops respect `SIGTERM` and cancellation?
18. When healthcheck is `healthy` yet business operations still fail, which layers should you inspect?

### Reference answers

- **Questions 1–4:** Process running does not mean ready. Compose gating aids startup yet cannot protect subsequent runtime changes; app-side retries remain essential.
- **Questions 5–7:** Docker Engine does not auto-restart on unhealthy by default; fixed `sleep` does not check state; an open TCP port does not prove schema/roles or business readiness.
- **Questions 8–11:** Retry transient errors only; combine per-attempt timeouts with an overall deadline; backoff 0.5/1/2/4s plus jitter keeps fleets from retrying in lockstep.
- **Questions 12–13:** Dependencies may open ports before readiness, and clients recover if they retry. Mutating requests require idempotency to avoid duplicates.
- **Questions 14–16:** Readiness should reflect core capabilities without blocking needlessly; multi-tier retries amplify load; connection pools must clear stale connections.
- **Questions 17–18:** Retries must cancel cleanly on shutdown; health probes verify only what they measure, not every real operation.

**Conclusion:** Waiting on dependencies should not stop at container ordering or fixed sleeps. Docker `HEALTHCHECK` and Compose `depends_on` provide **startup observation and ordering**, while applications themselves must **classify errors, retry with timeouts/backoff/jitter, manage readiness, and reconnect across runtime changes**. Combining these mechanisms cleanly reduces startup race failures, prevents overload when dependencies recover, and builds Docker services that deploy, test, and run reliably.
