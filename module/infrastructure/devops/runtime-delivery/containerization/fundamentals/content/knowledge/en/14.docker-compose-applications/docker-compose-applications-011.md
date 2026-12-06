# Application Connection Retries When Dependencies Start Slowly or Drop

## 1. Objectives and Scope

Applications running with Docker Compose often depend on multiple services: databases, caches, message brokers, internal APIs, or authentication systems. Containers may be created nearly simultaneously, which does not mean every dependency is ready to accept requests. A database may need time to initialize its data directory, run recovery, apply configuration, or open ports. A running service can also lose connectivity temporarily due to restarts, flaky networks, failovers, or overload.

If an application attempts to connect only once at startup, it may exit immediately when a dependency is not yet ready. If it fails to recover connections after starting, a brief database or broker hiccup can leave functionality broken until the container is manually restarted.

Two layers of handling must work together:

- **Startup orchestration:** Docker Compose checks dependency state before starting dependent services.
- **Application-level resilience:** the application retries connections, manages connection pools, sets timeouts, and handles transient errors throughout its lifecycle.

This lesson belongs to the **Running Multi-Container Applications with Docker Compose** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Connection retries are part of application lifecycle design when services are deployed together.

After this lesson, learners will be able to:

- Distinguish a started container from a truly ready dependency.
- Use healthchecks and `depends_on` conditions to coordinate startup order.
- Design bounded retries with exponential backoff and jitter.
- Distinguish transient errors worth retrying from configuration or business errors that should not be retried.
- Recover connection pools after a dependency loses connectivity.
- Avoid retries that cause thundering herds, duplicate requests, or inconsistent transactions.
- Test slow dependency startup, restarts, and network interruptions.

## 2. Why Might a Dependency Not Be Ready Yet?

### 2.1. Container Started Does Not Mean Service Ready

Docker creates a container and launches its main process. The `running` state indicates the container process is executing, not that the application inside has finished initializing or can serve requests.

For example, a PostgreSQL process may already exist while still initializing the database. Redis may be loading persistence data. An API may open its HTTP port before connecting to the database or finishing migrations.

Distinguish these states:

| State | Meaning | Ready for Dependent Applications to Connect? |
|---|---|---|
| Container created | Container has been created | No |
| Process started/running | Main process is executing | Not necessarily |
| Port listening | A process is listening on the port | Not necessarily |
| Healthcheck healthy | Check command met configured criteria | Better, depending on what the healthcheck tests |
| Application ready | Application is ready for required request types | Best match for real requirements |

A healthcheck is only as meaningful as the check it defines. If a healthcheck only tests a TCP port, it does not prove the database has schemas, user permissions, or completed migrations.

### 2.2. Common Causes

- Database needs time for initial data creation, recovery, or loading snapshots.
- Message broker needs leader election, log recovery, or queue initialization.
- Cache is warming data or waiting for cluster formation.
- Service discovery or DNS has not updated a new endpoint yet.
- Dependency restarts while the application is serving requests.
- Network, DNS, proxy, or storage is temporarily unavailable.
- Connection pool holds stale connections already closed by the server.
- Dependency is overloaded and refuses connections or responds slowly.

Not every connection error is transient. Wrong hostnames, wrong ports, wrong passwords, invalid TLS certificates, or a database missing its schema generally require fixing configuration or deployment and cannot be resolved by continuous retries.

## 3. Startup Orchestration with Docker Compose

### 3.1. Short-Form `depends_on` Only Coordinates Order

Example:

~~~yaml
services:
  db:
    image: postgres:16

  api:
    build: .
    depends_on:
      - db
~~~

Compose starts `db` before `api` according to the dependency relation. This short form does not wait for the database to finish initializing or reach `healthy` status. It merely orders container startup.

Consequently, `api` still needs connection retry logic. Otherwise, the API may attempt to connect as soon as the database container starts and fail.

### 3.2. Using `healthcheck` to Determine Readiness

Compose supports healthchecks per service:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s
~~~

Common attributes:

- `test`: check command. The command must exist in the image and return appropriate exit codes.
- `interval`: time between checks.
- `timeout`: maximum time per check.
- `retries`: consecutive failed checks before marking `unhealthy`.
- `start_period`: initial startup period during which failures do not count as standard failures per healthcheck rules.

For PostgreSQL, `pg_isready` tests whether the server accepts connections. It does not replace testing login with the application's actual credentials, schema access permissions, or completed migrations. Healthchecks should reflect the readiness the application genuinely needs.

### 3.3. Waiting for a Healthy Dependency with `depends_on` Condition

Long-form `depends_on` can declare `condition: service_healthy`:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s

  api:
    build: .
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
    depends_on:
      db:
        condition: service_healthy
~~~

With this configuration, Compose waits for `db`'s healthcheck to reach `healthy` before creating/starting the dependent `api`. The name `db` acts as the hostname on the default Compose network; no fixed container IP is needed.

Common conditions:

| Condition | Meaning |
|---|---|
| `service_started` | Dependency has started; equivalent to the basic ordering of short syntax |
| `service_healthy` | Dependency must reach `healthy` per its healthcheck |
| `service_completed_successfully` | Task-style dependency must exit cleanly, typically used for migrations or initialization jobs |

`service_healthy` helps during initial startup. It does not guarantee the dependency stays healthy throughout the application's runtime.

### 3.4. Healthcheck Does Not Replace Application Retries

After Compose starts `api`, the database can still restart or lose connectivity. Compose does not rerun `depends_on` to restart `api` whenever `db` becomes `unhealthy`.

Nor does a healthcheck cause Docker to restart a container simply because it turned `unhealthy`. Standard restart policies react when the container process exits, not merely because a healthcheck reports `unhealthy`.

Therefore, the application itself must be able to:

- Detect broken connections.
- Evict unusable connections from the pool.
- Establish new connections once the dependency recovers.
- Retry safe operations according to policy.
- Report unready status when it cannot serve requests.

## 4. Designing Application-Level Retries

### 4.1. What Is a Retry?

Retrying means attempting an operation again after encountering a potentially transient error. For a dependency, the operation may be opening a connection, borrowing from a pool, publishing a message, or calling an internal API.

A retry policy should specify:

- Which error types are retried.
- Maximum attempt count or maximum retry duration.
- Timeout per attempt.
- Wait interval between attempts.
- Stop condition when the application shuts down.
- How logging and metrics are recorded.
- How to avoid duplicating operations that already succeeded on the server.

Do not retry every exception. Retrying authentication or configuration errors only adds latency and log noise without fixing the root cause.

### 4.2. Classifying Errors

| Error Group | Examples | Typically Appropriate Action |
|---|---|---|
| Transient errors | Connection refused while DB starts, short timeout, connection reset | Retry with backoff |
| Dependency overloaded | Server returns overload or connection-limit errors | Bounded retry, backoff, and load shedding |
| Transient DNS | DNS query timeout or resolver not yet ready | Bounded retry |
| Misconfiguration | Non-existent hostname, wrong port, bad URL | Fail fast and report configuration error |
| Authentication/authorization | Wrong password, user lacks permissions | Do not retry endlessly; fix credentials or permissions |
| Data/business errors | Constraint violation, invalid input | Handle per business logic; do not retry blindly |
| Unknown outcome | Client timed out after server may have committed | Retry only with idempotency or outcome verification |

Some libraries raise different exception types for the same underlying condition. Classify by driver error codes and semantics, not only by broad exception class names.

### 4.3. Exponential Backoff

Retrying continuously with a very short fixed wait can cause multiple instances to flood a recovering database with connection attempts. Exponential backoff increases the wait interval after each failure.

A common formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where:

- \(d_0\) is the initial delay.
- \(n\) is the number of failures so far.
- \(d_{\max}\) is the maximum delay cap.
- \(d_n\) is the wait duration before the next attempt.

Example with 0.5 seconds initial delay and a 10-second cap:

| Failure | Wait Before Next Attempt |
|---:|---:|
| 1 | 0.5 seconds |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6 onward | Maximum 10 seconds |

Backoff reduces retry frequency during prolonged dependency recovery. However, if all instances start together using identical schedules, they can still retry in synchronized waves.

### 4.4. Jitter to Prevent Synchronized Retries

Jitter adds randomness to the wait interval. A common full-jitter formula:

\[
d_n = random(0,\min(d_{\max},d_0 \times 2^n))
\]

This spreads connection attempts out so instances do not all hit the dependency at the same instant. Jitter is especially valuable when multiple replicas or services share a single database, broker, or API.

Do not use jitter as a substitute for retry limits. You still need per-attempt timeouts, total duration caps, or an appropriate retry budget.

### 4.5. Limiting Attempts and Total Elapsed Time

There are two common policy choices:

- **Bounded retries:** stop after a fixed attempt count or total duration, returning an error so external systems can decide whether to restart or mark the workload unready.
- **Long-lived retries:** suited for workers or services that can wait for a dependency to recover, provided they continue reporting unready, rate-limit logs, and honor shutdown signals.

Never leave a user's HTTP request hanging indefinitely in a retry loop. For synchronous requests, total retry time must fit within the request's deadline and upstream callers' timeouts.

## 5. Example Connection Retry Algorithm

The Python example below illustrates a retry loop with exponential backoff, full jitter, per-attempt timeout, and a total elapsed limit. `connect_once` and `TransientConnectionError` represent the driver and error group identified for your actual library.

~~~python
import random
import time

def connect_with_retry(connect_once, max_elapsed=90.0):
    base_delay = 0.5
    max_delay = 10.0
    attempt = 0
    deadline = time.monotonic() + max_elapsed

    while True:
        try:
            # connect_once must set a finite connection timeout
            return connect_once(connect_timeout=3.0)

        except TransientConnectionError:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise

            cap = min(max_delay, base_delay * (2 ** attempt))
            delay = random.uniform(0.0, cap)
            time.sleep(min(delay, remaining))
            attempt += 1
~~~

This is a pattern; replace `TransientConnectionError` with real driver exceptions and ensure only recoverable errors are caught. For errors like wrong passwords or missing databases, fail fast instead of retrying.

`time.monotonic()` uses a monotonic clock to compute deadlines so system clock adjustments do not skew wait durations. In real applications, the loop must also observe shutdown or cancellation signals so retries stop when the container is terminating.

### 5.1. Retries Must Respect Request Timeouts

Every connection attempt needs a finite timeout. Total time includes:

- Time spent establishing the connection.
- Time spent waiting between attempts.
- Time spent authenticating and initializing the session.
- Remaining budget within the request or startup deadline.

If a request has a 5-second deadline, you cannot apply a 90-second retry policy to that request. Startup connections can have their own longer deadline distinct from regular requests.

### 5.2. Canceling Retries on Shutdown

When a container receives `SIGTERM`, the application should stop accepting new work and cancel pending retry loops within the shutdown grace period. Continuing to retry while closing connection pools can open fresh connections right as the process exits.

## 6. Recovering Connection Pools After Dependency Disruption

### 6.1. Connections Can Become Stale

A connection pool keeps connections open for reuse. When a database restarts, a proxy closes idle sockets, or the network drops, the pool may hold dead sockets.

Subsequent connection borrows can encounter:

- Connection reset or broken pipe.
- Socket timeout.
- Server closed the connection.
- Connection validation failure.
- Transaction errors due to a lost session.

Applications must configure pools to detect or evict bad connections and create new ones. Pools often support validation on borrow, idle validation, max lifetime, or keepalive. Setting names vary by library; read your pool's documentation and avoid overly aggressive checks that overload the database.

### 6.2. Distinguishing Connection Retries from Transaction Retries

Reopening a connection can usually be retried when the error is transient. Retrying a transaction or write statement is trickier because the client may not know whether the server already committed.

Example:

1. Client sends a money transfer command.
2. Database commits successfully.
3. Connection drops before the client receives the response.
4. Client sees a timeout and resends the command.
5. The transaction could execute twice if no deduplication exists.

For operations with side effects, use idempotency keys, unique constraints, transaction design, or status verification queries before retrying. Never auto-retry every connection error mid-commit without accounting for partial execution.

### 6.3. Managing Connection Pools

Common practices:

- Cap maximum pool size within database capacity.
- Set connection timeout and validation timeout.
- Evict broken connections.
- Do not retain connections longer than lifetimes compatible with proxies or databases.
- Retry creating new connections with backoff and jitter.
- Cap requests waiting for connections to avoid thread exhaustion.
- Monitor active, idle, pending connections, and acquire timeout counts.

If each replica has a max pool of 30 connections and you run 10 replicas, potential connections reach 300—not counting workers and admin tasks. Calculate total connection load system-wide rather than looking at a single container's settings.

## 7. Retrying Calls to APIs or Message Brokers

### 7.1. Calling Internal APIs

When API A calls API B, you can retry transient connection errors, timeouts, or status codes explicitly permitted by the service contract. Set per-call timeouts and an overall deadline, and propagate request IDs or idempotency keys if operations have side effects.

Do not endlessly retry `4xx` errors caused by bad input or authorization. Some `5xx` codes are transient while others indicate logic bugs; classify according to the API's semantics.

### 7.2. Message Brokers

When broker connectivity drops, consumers must reconnect and restore subscriptions per client mechanics. Ensure:

- Consumers do not ack messages before completing processing per desired semantics.
- Message handlers are idempotent or deduplicated in case of redelivery.
- Retries do not spawn unintended duplicate consumer sessions.
- Backoff and connection attempt limits are properly tuned.
- Lag, reconnect counts, and retried/dead-lettered messages are monitored.

Do not wrap an application retry loop around a client library that already provides built-in reconnect and retry policies without understanding defaults, as stacking two layers can multiply wait times excessively.

## 8. Circuit Breakers and Load Shedding

Retries help with brief glitches, but during prolonged dependency outages, continuing to retry every request can overload the system further. A circuit breaker adds state to avoid hammering a failing dependency:

- **Closed:** requests pass through; errors and latencies are tracked.
- **Open:** temporarily short-circuits requests when failure rate exceeds threshold; fails fast or uses fallback.
- **Half-open:** after a cooldown, lets a few probe requests through to test if the dependency recovered.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error rate exceeds threshold
    Open --> HalfOpen: Open timeout expires
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

A circuit breaker does not replace retries. A combined strategy may retry brief glitches while closed, then open the circuit if failures persist. Avoid retrying across multiple layers simultaneously, which multiplies call volume exponentially.

Bulkheads and concurrency limits isolate dependency resources. When a database slows down, do not let unbounded requests hold threads and connections waiting.

## 9. Compose Restart Policies vs. Connection Retries

Docker Compose supports service-level restart policies:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    restart: on-failure

  worker:
    image: registry.example.com/team/worker:1.0
    restart: unless-stopped
~~~

Common policies:

| Policy | Behavior |
|---|---|
| `no` | Do not restart container automatically |
| `on-failure` | Restart when process exits with non-zero exit code |
| `always` | Restart whenever container stops, per Docker rules |
| `unless-stopped` | Restart when stopped unless explicitly stopped by an operator |

A restart policy brings a process back after it exits. It does not retry a failing connection while the process remains alive. If an application catches an exception, logs it, and keeps running without reconnecting, a restart policy will not fix that state.

Healthchecks can mark a container `unhealthy`, yet Docker Compose restart policies do not auto-restart containers solely for being `unhealthy`. Recovering based on health requires appropriate orchestration/monitoring or self-recovery inside the application.

In long-form `depends_on`, `restart: true` can instruct Compose to restart dependent services when Compose explicitly updates or restarts a dependency. This is not a policy that restarts dependents whenever a dependency crashes and Docker restarts it.

## 10. Complete Compose Example

The following example sets up PostgreSQL and an API. Compose waits for the database to be healthy on initial startup; the API must still retry connections to survive later disruptions.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s
    restart: unless-stopped

  api:
    build: .
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_CONNECT_TIMEOUT: "3"
      DB_RETRY_MAX_ELAPSED: "90"
    depends_on:
      db:
        condition: service_healthy
    restart: on-failure

volumes:
  db-data:
~~~

Explanation:

- `db` has a healthcheck using `pg_isready`.
- `api` is started by Compose only after `db` becomes healthy.
- Hostname `db` resolves via Compose network DNS.
- `api` receives timeout and retry-budget settings at the application layer; variable names merely illustrate the configuration contract the app should implement.
- `restart: on-failure` helps restart `api` if its process exits with a non-zero status.
- Volume `db-data` persists database files across container lifecycles.

Passwords in the example are placeholders. Real deployments must use proper secret mechanisms and never commit credentials to source or images. Tune healthchecks to your database image and real readiness needs.

## 11. Testing Slow Dependency Startup and Outages

### 11.1. Testing Slow Startup

You can increase dependency initialization time in a lab or wrap a test service with a startup delay before opening its port. Observe:

- Whether Compose waits for the healthcheck when using `service_healthy`.
- Whether the API retries if connections still fail.
- Whether logs record attempts, wait durations, and causes clearly.
- Whether the API reports ready only once essential dependencies are ready.

Never add fixed `sleep` commands to production apps in place of readiness. Sleeping merely delays the first attempt and fails when startup durations vary.

### 11.2. Testing Dependency Restarts

In development:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f api db
~~~

Once the application is confirmed working, restart the database:

~~~bash
docker compose restart db
~~~

Observe the API:

- Does the connection pool detect broken connections?
- Does the app reconnect with backoff?
- Do requests during the DB interruption return appropriate errors?
- Once the DB is healthy again, does the API resume serving without a manual restart?

Depending on the database and driver, active connections may close and need recreation. Do not expect in-flight transactions to continue seamlessly.

### 11.3. Testing Prolonged Outages

Stop the database in the lab:

~~~bash
docker compose stop db
~~~

Verify that the API does not enter a tight retry loop, exhaust threads or connection pools, and updates readiness accurately. Then start it again:

~~~bash
docker compose start db
docker compose ps
docker compose logs --tail=100 api db
~~~

When the DB recovers, the API should reconnect within a reasonable period. If the app chooses finite retries and exits, confirm the restart policy and operational procedures bring the service back cleanly.

### 11.4. Checking Health and Logs

~~~bash
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' db
docker inspect --format '{{.State.RestartCount}}' api
docker compose logs --since=5m api
~~~

`db` health status, `api` restart count, and logs distinguish an unready dependency from an app that exited and restarted or one that stayed alive without reconnecting.

## 12. Observing Retries and Avoiding Secondary Load

Retries need telemetry so operations teams know whether the system is recovering or stuck in an error loop.

Record:

- Total connection failures and successful reconnects.
- Retry counts by dependency and error category.
- Time from disconnect to recovery.
- Connection pool acquire timeouts.
- Requests rejected or timed out during dependency outages.
- Readiness and health status.
- Circuit breaker state and state transitions.
- Messages retried or sent to dead-letter queues when using a broker.

Logs should include dependency name, error category, attempt count, and backoff wait. Never log passwords, connection strings with credentials, tokens, or sensitive payloads.

Rate-limit logs during continuous retries. Log warnings for the initial attempts, then throttle or aggregate via metrics. When connectivity succeeds again, emit a recovery event so operators know the outage ended.

## 13. Common Design Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| API exits as soon as DB starts | Short-form `depends_on` waits only for container start | Use healthcheck + `service_healthy` and application retries |
| API stays running yet fails to recover after DB restart | Retried only at startup; stale connections not handled | Configure pool validation and runtime reconnects |
| Retries overload the recovering DB | Missing backoff/jitter or stacked retry layers | Use exponential backoff, jitter, and retry budgets |
| App hangs indefinitely on a request | Missing overall deadline | Set request, connection, and total retry timeouts |
| Wrong password retried continuously | Errors not classified | Fail fast on configuration/auth errors |
| Transaction executed twice | Retried write with unknown outcome | Use idempotency keys, unique constraints, or state verification |
| Healthcheck healthy yet API still fails | Healthcheck only probes port or process | Check readiness the application actually needs |
| Container unhealthy yet does not restart | Confused health status with restart policy | Use proper orchestration; app must self-recover |
| All services retry simultaneously | Fixed backoff without jitter | Add jitter and concurrency limits |
| Restart policy creates a crash loop | App exits repeatedly without proper backoff | Design startup retries, limit restarts, and inspect root cause |

## 14. Workflow for Designing Retries in a Compose Application

Follow these steps:

1. **List dependencies:** databases, caches, brokers, internal APIs, and whether each is required or optional.
2. **Define readiness:** identify what proves a dependency is ready for the app.
3. **Declare healthchecks:** choose realistic check commands, timeouts, intervals, retries, and `start_period`.
4. **Declare `depends_on`:** use `service_healthy` for dependencies needed at startup; use `service_completed_successfully` for prerequisite initialization tasks.
5. **Design app retries:** classify errors, set per-attempt timeouts, backoff, jitter, total deadline, and cancellation.
6. **Configure connection pools:** evict broken connections, cap pool size, and set suitable validation.
7. **Protect side-effect operations:** apply idempotency or outcome verification before retrying.
8. **Define application readiness:** refuse traffic when required dependencies are unready or unavailable.
9. **Design post-startup recovery:** handle DB restarts, broker reconnects, and DNS/network glitches while the process remains alive.
10. **Test failure modes:** slow dependencies, stops, restarts, timeouts, bad auth, and recovery.
11. **Observe and tune:** adjust retry budgets, pool sizes, and timeouts using real-load metrics and logs.

## 15. Pre-Deployment Checklist

- Every dependency has an explicit readiness condition.
- Healthchecks test actual ability to serve, not just a running container.
- `depends_on` uses the right condition and is not mistaken for long-term availability.
- The app retries transient errors both at startup and during runtime.
- Configuration, authentication, and business errors are not blindly retried.
- Each connection attempt has a timeout; requests have overall deadlines.
- Retries use exponential backoff and jitter.
- Appropriate attempt caps or retry budgets exist.
- Retries abort on shutdown or request cancellation.
- Connection pools evict stale connections and cap total connections.
- Writes use idempotency or handle uncertain outcomes safely.
- Restart policies are understood accurately and do not substitute for reconnect logic.
- Readiness, health, logs, and metrics reflect dependency state.
- Slow dependency startup, restarts, and prolonged outages have been tested.

## 16. Conclusion

Docker Compose can coordinate startup order and wait for dependencies to become healthy using healthchecks combined with `depends_on` and `condition: service_healthy`. This reduces errors when a database or broker needs initialization time, yet it solves only the startup phase. When dependencies drop later, applications must recover connections themselves.

Effective retries classify errors, enforce timeouts, cap total elapsed time, use exponential backoff with jitter, and halt on shutdown or deadline expiration. Connection pools must evict stale sockets and open fresh ones. For operations with side effects, enforce idempotency or verify state before retrying to prevent duplicate execution.

Restart policies handle container process exits; they cannot fix a broken connection inside a live process and do not auto-restart containers merely for reporting `unhealthy`. Combining Compose readiness, application-layer retries, connection pool management, circuit breakers, and telemetry makes multi-container systems far more resilient to slow startups and dependency disruptions.
