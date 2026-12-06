# Dependency Wait Times and Connection Self-Healing

A container can start before the database, message broker, or HTTP service it depends on is ready to accept requests. Even when all dependencies are healthy at application startup, connections can still drop later due to restarts, deployments, DNS changes, network glitches, or resource limits. Applications must know how to wait properly, enforce timeouts, and self-heal connections on recoverable errors.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study container images, runtimes, networking, and deployment lifecycles. This lesson focuses on inter-service dependencies, startup readiness, controlled retries, runtime reconnection, and combining application behavior with Docker Compose so systems recover reliably.

## 1. Dependencies may not be ready at container startup

In a multi-service application, an API may depend on a database, a worker on a message broker, and a frontend on the API. Docker can create and start containers in order, yet a container's running state only indicates the main process was launched. It does not prove the service inside is ready to serve requests.

Examples:

- A database container is running but still recovering data or replaying WAL.
- A broker opened its process but has not finished binding listeners or initializing metadata.
- An API opened its port but has not completed migrations or cache warm-up.
- Service discovery returns a new address while a client still caches an old IP.
- A dependency is running but temporarily refuses connections due to connection limits.

Therefore, distinguish three states:

| State | Meaning |
|---|---|
| Process started | The process inside the container is running |
| Service ready | The dependency can process the types of requests the client requires |
| Application healthy | The application satisfies its defined health criteria |

Do not use a single signal to represent all three states.

## 2. Startup order does not equal readiness

Docker Compose can order service creation via depends_on. Short-form configuration:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16
~~~

This expresses dependency relationships and startup order. By default, it does not wait for PostgreSQL to finish initializing or accept connections before running the API.

If the app must wait for a dependency to reach healthy status, define a healthcheck for the dependency and use the service_healthy condition:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-lab-password
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s
~~~

The healthcheck tests readiness according to the chosen criterion. For PostgreSQL, pg_isready indicates whether the server accepts connections; it does not confirm that every schema, permission, or API business query works.

Common Compose dependency conditions:

| Condition | Meaning |
|---|---|
| service_started | The dependency has started |
| service_healthy | The dependency reached healthy status per its healthcheck |
| service_completed_successfully | A one-off dependency exited with a success code |

Detailed conditions and behavior depend on the Docker Compose version. Use docker compose config to verify the parsed configuration.

## 3. What does a healthcheck measure?

A healthcheck is a periodic check run by the runtime to update a container's health state. Example:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=3 \
  CMD curl --fail http://127.0.0.1:8080/health/ready || exit 1
~~~

The image must include the curl binary for that probe to work. With minimal images, use an existing healthcheck tool, add an appropriate probe during build, or invoke an application-bundled checker directly. If the healthcheck command does not exist, the container may be flagged unhealthy even while the server works.

Or configure in Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "curl", "--fail", "http://127.0.0.1:8080/health/ready"]
      interval: 10s
      timeout: 3s
      start_period: 20s
      retries: 3
~~~

This Compose example also requires curl inside the API image. Choose a probe suited to the actual image and keep the timeout shorter than the check interval.

A health endpoint should distinguish:

- **Liveness:** the process is still running and not permanently hung.
- **Readiness:** the app can accept new requests and handle critical dependencies.
- **Startup:** whether the app has finished a long initialization phase.

Docker healthchecks mainly report healthy/unhealthy status. Splitting endpoints and deciding restarts/traffic routing remain responsibilities of the application or deployment platform. Docker Engine does not automatically stop all clients from sending traffic when health status flips to unhealthy.

Do not place optional dependencies inside liveness checks. If a database temporarily drops, API liveness can remain fine; readiness can transition to unready while the app keeps retrying connections.

## 4. Why applications must still retry on their own

depends_on and healthchecks aid startup, but do not resolve failures arising after the system is running:

- A database restarts while the API is handling requests.
- A broker fails over to another node.
- A dependency container is recreated and receives a new IP.
- A bridge network or host suffers a brief interruption.
- A connection pool holds sockets closed by the peer.
- A server temporarily rejects connections due to reaching limits.

Applications must handle connection errors at both times: before becoming ready and while serving requests. Waiting for a dependency only once at startup leaves the app vulnerable to persistent errors on subsequent disconnects.

## 5. Classifying errors before retrying

Not every error can be fixed by retrying. Distinguish transient errors from configuration or business errors:

| Error type | Example | Action |
|---|---|---|
| Dependency not ready | Connection refused while database starts | Retry with backoff within allowed deadline |
| Transient network glitch | Timeout, connection reset | Close broken socket and reconnect |
| DNS/service endpoint change | Old IP no longer routable | Re-resolve service name and open new connection |
| Server overloaded | Too many connections, HTTP 503 | Backoff, cap concurrency, and conditionally retry |
| Wrong authentication | Invalid password or token | Do not keep retrying; fix secret/config |
| Incompatible schema/migration | Missing table/column or failed migration | Halt startup or alert for intervention |
| Invalid request | HTTP 400 or validation error | Do not retry identical unchanged request |
| Ambiguous operation outcome | Client timeout after server may have committed | Check idempotency before resending |

Blind retrying can mask misconfigurations, amplify load, or execute writes multiple times. Retry only errors known to be transient.

## 6. Setting timeouts across multiple layers

A request to a dependency spans multiple phases:

1. DNS resolution.
2. TCP connection establishment.
3. TLS handshake, if enabled.
4. Sending the request or statement.
5. Waiting for the response.
6. Reading and processing returned data.

Set appropriate timeouts per phase or enforce an overall deadline for the operation. A request should never wait indefinitely just because a socket remains open.

| Timeout | Bounds |
|---|---|
| DNS timeout | Hostname resolution duration |
| Connect timeout | Connection establishment duration |
| TLS handshake timeout | TLS completion duration |
| Read/response timeout | Wait time for response data |
| Pool acquisition timeout | Wait time to borrow a connection from the pool |
| Request deadline | Total maximum duration for an operation |

Illustrative HTTP client settings:

~~~text
connect_timeout = 2 seconds
response_timeout = 5 seconds
request_deadline = 8 seconds
~~~

Values are illustrative. Choose timeouts based on normal latency, SLOs, dependency processing times, and the application's request budget.

If each retry starts a fresh timeout without an overall deadline, a request can exceed the caller's expected bound. Propagate deadlines or remaining time across layers to keep retries within budget.

## 7. Exponential backoff and jitter

When a dependency is unavailable, retrying every few milliseconds creates a connection storm. Exponential backoff progressively increases wait time between attempts:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Where:

- \(d_{base}\): initial wait duration.
- \(n\): number of retries already attempted.
- \(d_{max}\): maximum wait cap.

Multiple instances starting simultaneously can retry in lockstep. Add random jitter to spread out connection attempts:

\[
d_n = U(0,\min(d_{max}, d_{base} \times 2^n))
\]

U(a,b) is a random value between a and b. This is full jitter; some libraries use equal jitter or decorrelated jitter.

Illustrative wait schedule:

| Attempt | Max backoff before jitter |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1 s |
| 4 | 2 s |
| 5 onward | Max 5 s |

Backoff must be bounded and retry counts monitored. At startup, enforce a total wait cap and exit with error so orchestration can restart if needed. For long-lived background connections, rate-limited periodic retries can continue alongside threshold alerts.

## 8. Example dependency-wait algorithm at startup

The Python snippet below illustrates retrying connections within an overall deadline. open_dependency_connection represents the real client and must raise identified transient exceptions:

~~~python
import random
import time

def connect_with_retry(open_dependency_connection,
                       total_timeout=60.0,
                       base_delay=0.25,
                       max_delay=5.0):
    deadline = time.monotonic() + total_timeout
    attempt = 0

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("dependency did not become ready")

        try:
            # Client must have a connect timeout smaller than remaining.
            return open_dependency_connection(timeout=remaining)
        except TransientDependencyError:
            attempt += 1
            ceiling = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay = random.uniform(0, ceiling)
            time.sleep(min(delay, max(0, deadline - time.monotonic())))
~~~

TransientDependencyError is a placeholder for driver-specific exceptions. Never catch bare Exception and retry blindly, because programming, configuration, or authentication bugs will never resolve themselves.

In real implementations:

- Bound the driver's connect timeout so a single attempt cannot exhaust the deadline.
- Log attempt counts, elapsed time, and error types without logging secrets.
- Classify errors using database/HTTP client library exceptions.
- Limit CPU/threads so startup retries do not spawn excessive workers.
- Exit clearly with an error code if the dependency fails to become ready within the startup budget.

## 9. Restart policies do not replace application retries

Docker restart policies control whether Docker restarts a container when its main process exits:

~~~bash
docker run -d --restart unless-stopped example/api:1.0
~~~

Common policies:

| Policy | General behavior |
|---|---|
| no | Do not auto-restart |
| on-failure | Restart when process exits non-zero, optionally capped |
| always | Restart whenever container stops, unless manually stopped per Docker semantics |
| unless-stopped | Like always, but honors manual stopped state |

Restart policies observe only the container process lifecycle. An unhealthy container whose process keeps running will not be automatically restarted by Docker. Healthchecks update health status; they are not dependency-retry or connection-healing mechanisms.

Restart policies serve as a recovery layer when an app cannot finish startup within its budget and intentionally exits with an error. However, during brief runtime dependency drops, the app should reconnect on its own rather than terminating the entire process.

## 10. Combining healthcheck, depends_on, and restart policy

Compose example:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      STARTUP_DEPENDENCY_TIMEOUT: "60"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "--fail", "http://127.0.0.1:8080/health/ready"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 20s

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-lab-password
      POSTGRES_DB: appdb
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

volumes:
  db-data:
~~~

The API still needs internal retry/reconnect logic. depends_on waits for readiness when Compose creates services, but does not continuously re-orchestrate startup order whenever the database restarts later.

The API healthcheck should also accurately reflect target readiness. If the readiness endpoint reports unhealthy during brief database drops, that status aids observability without automatically blocking traffic or restarting containers.

## 11. Reconnecting when dependencies drop at runtime

When an active connection fails:

1. Mark the current connection untrusted.
2. Close the socket or evict the broken connection from the pool.
3. Classify the error to see if it is retryable.
4. Re-resolve hostname/service name if needed.
5. Open a new connection with timeout and backoff.
6. Validate the new connection before returning it to the pool.
7. Resume request processing or send failed requests through a safe retry path.

Never reuse a socket that received EOF, reset, or a fatal protocol error. For connection pools, verify validation, idle timeout, and max lifetime settings to reduce the chance of handing out stale sockets.

When a dependency container is recreated, its internal IP may change. Clients should connect via stable service DNS names like db or broker instead of hardcoding container IPs. After errors, clients must re-resolve hostnames and open fresh sockets.

## 12. DNS and service discovery

On user-defined Docker networks or Compose networks, service names are resolved by Docker DNS to appropriate container addresses. A container may get a new IP after recreation while its service name stays constant.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks: [app-net]
  db:
    image: postgres:16
    networks: [app-net]

networks:
  app-net:
~~~

The API connects to hostname db rather than storing the database's current IP in config. However, some runtimes or connection pools cache DNS longer than expected. When reconnecting, verify whether the client performs fresh lookups and cap DNS cache TTLs accordingly.

Successful DNS resolution only proves a hostname resolves. It does not prove the port is open, TLS is valid, authentication succeeds, or the dependency is ready.

## 13. Connection pools and stale connections

Databases and HTTP clients commonly pool connections to reuse sockets. Pooling saves handshake cost, but can hold sockets already closed by servers, proxies, or networks.

Key settings:

| Setting | Purpose |
|---|---|
| Maximum pool size | Caps concurrent connections |
| Minimum idle | Maintains minimum idle connections |
| Connection acquisition timeout | Limits wait time for a pooled connection |
| Idle timeout | Evicts connections idle too long |
| Max lifetime | Recreates connections before reaching max age |
| Validation/keepalive | Detects dead connections per driver mechanism |

Size pools according to database limits and total replicas. For example, 10 replicas each pooling up to 30 connections can demand 300 connections before counting migrations, monitoring, and admin tasks.

Do not enable overly aggressive keepalive or validation queries without calculating total load. Constant validation queries from many instances can add strain to dependencies.

## 14. Request retries and idempotency

Retrying a connection differs from retrying a business operation. If a client submits an order creation call, the server commits, and the response drops, resending the same request can create a duplicate order.

An idempotent operation produces equivalent outcomes when executed multiple times with the same inputs and context. GET is typically designed to be idempotent; resource-creating POSTs are usually not idempotent by default.

For side-effecting operations:

- Use unique idempotency keys or request IDs.
- Persist operation results keyed by idempotency key on the server.
- Design transactions and deduplication.
- Retry only when certain the request did not execute or the server guarantees idempotent handling.
- Never auto-retry arbitrary HTTP POSTs after timeouts.

If whether the server processed the request cannot be determined, treat the status as ambiguous. Look up status by operation ID or idempotency key before resending.

## 15. Circuit breakers and bulkheads

Retries help with transient errors, yet can further overload struggling dependencies. A circuit breaker temporarily stops sending requests when error rates cross a threshold:

- **Closed:** lets requests pass and measures outcomes.
- **Open:** fails fast or returns fallbacks during a cooldown period.
- **Half-open:** permits a small number of probe requests to check if the dependency recovered.

Circuit breakers need bounded probes, reset windows, and observability metrics. Avoid hair-trigger thresholds that trip open on minor blips.

Bulkheads isolate resources per dependency or request group. For instance, separate database and HTTP client pools have distinct quotas so one slow dependency cannot exhaust all application threads or connections.

Combining timeouts, retries, circuit breakers, and bulkheads bounds both latency and blast radius when dependencies degrade.

## 16. Retry storms and load capping

Suppose 100 replicas lose database connectivity simultaneously. If each retries 10 times per second, the database faces thousands of connection attempts per second right as it tries to recover.

Mitigate this risk with:

- Exponential backoff with jitter.
- Concurrency caps on retry attempts.
- Pool size and connection creation rate limits.
- Circuit breakers when dependencies fail continuously.
- Per-request or time-windowed retry budgets.
- Staggered rollouts and startups so replicas do not reconnect simultaneously.
- Monitoring connection attempts, errors, and recovery duration.

Do not retry at every architectural layer simultaneously. If an HTTP client retries 3 times, the service layer retries 3 times, and the gateway retries 3 times, one request can trigger 27 downstream calls. Assign one retry owner per operation type and propagate consistent deadlines.

## 17. Graceful shutdown and reconnecting

When Docker stops or recreates a container, the runtime typically sends SIGTERM first, followed by SIGKILL after a grace period. Applications should:

1. Stop accepting new requests.
2. Mark readiness false.
3. Complete or cancel in-flight requests within deadlines.
4. Close connection pools and client sessions.
5. Flush logs/telemetry.
6. Exit before stop grace period expires.

Compose can set the wait window:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_grace_period: 30s
~~~

Applications must handle SIGTERM properly. Otherwise, Docker can forcibly terminate processes and drop in-flight requests or unflushed state.

When a container is recreated, the new process starts and builds fresh connections. Never attempt to persist sockets across container lifecycles or save old dependency IPs into long-lived configuration files.

## 18. Optional vs. mandatory dependencies

Not every dependency should block startup:

| Dependency | Potentially suitable policy |
|---|---|
| Primary database for request processing | Mandatory for readiness before accepting traffic; retry/reconnect at runtime |
| Message broker for workers | Workers can wait for connection before pulling jobs |
| Cache with fallback | App can run in degraded mode when cache is lost |
| Metrics exporter | Should generally not block app from serving requests |
| Asynchronous email service | Enqueue to queue/outbox and process later |
| Mandatory config/secret service | Must validate config before serving |

Classify dependencies by business flow. If an API can still serve health/info endpoints without cache yet cannot write orders without the database, readiness should reflect true required capabilities instead of marking every dependency mandatory.

## 19. Observability for startup waits and reconnects

To tell whether the application is waiting or failing, record:

- Dependency name and operation.
- Attempt count and elapsed time.
- Error type: timeout, refused, reset, DNS, authentication.
- Backoff delay and circuit breaker state.
- Pool active/idle/pending connections.
- Time from process start to readiness.
- Time from dependency recovery to successful requests.
- Requests retried, dropped, or permanently failed.

Suggested metrics:

| Metric | Meaning |
|---|---|
| dependency_connect_attempts_total | Total connection attempts |
| dependency_connect_failures_total | Total connection failures |
| dependency_reconnect_duration_seconds | Time taken to restore connectivity |
| dependency_pool_active | Connections currently in use |
| dependency_pool_pending | Callers waiting for a connection |
| dependency_circuit_state | Circuit breaker state |
| application_ready | Readiness status |

Metric names are suggestions; standardize on your organization's telemetry conventions. Avoid high-cardinality labels like request ID or user ID on metrics.

Logs should include correlation IDs for request tracing and never print passwords, tokens, or connection strings containing secrets.

## 20. Compose practice: waiting for database readiness

Create a Compose file with an API and PostgreSQL:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_CONNECT_TIMEOUT: "2"
      DB_STARTUP_TIMEOUT: "60"
    depends_on:
      db:
        condition: service_healthy
    restart: on-failure

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: lab-password
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s
~~~

DB_* variables are illustrative; the API image must support them and implement deadline-bounded retries. In real environments, never put passwords directly into committed Compose files; use proper secret management.

Validate configuration:

~~~bash
docker compose config
~~~

Start up:

~~~bash
docker compose up -d
~~~

Monitor status:

~~~bash
docker compose ps
docker compose logs --follow api db
~~~

Observe health:

~~~bash
docker inspect --format '{{.State.Health.Status}}' "$(docker compose ps -q db)"
~~~

The command substitution above uses Bash/POSIX shell syntax. In PowerShell, capture the container ID from docker compose ps -q db and pass it to docker inspect using PowerShell syntax.

## 21. Practice reconnecting after dependency restart

In a lab environment, restart the database:

~~~bash
docker compose restart db
~~~

Observe:

- Does the API log temporary connection errors?
- Do in-flight requests fail or safely retry?
- Does the connection pool evict stale sockets and open fresh connections?
- Does the API re-resolve the db hostname?
- Does recovery time stay within service objectives?
- Does it trigger a retry storm or excessive new connections?

Inspect logs:

~~~bash
docker compose logs --since 5m api
docker compose logs --since 5m db
~~~

Restarting the database is a straightforward test. You can also test network interruptions in an isolated lab environment, never disrupting hosts or user-facing projects.

## 22. Verifying timeouts and backoff

Create an unready lab dependency or point to a test hostname/port with no listener. Verify the application:

1. Enforces a finite connect timeout.
2. Does not retry aggressively in a tight loop.
3. Uses growing backoff with jitter.
4. Respects the startup deadline.
5. Does not infinitely retry authentication/config errors.
6. Logs no secrets.
7. Connects successfully once the dependency returns.

Record the timeline:

| Time | Event | Expected outcome |
|---|---|---|
| T0 | API starts | Readiness is false |
| T0 + short | First connection fails | Transient error logged |
| Subsequent attempts | Retry with backoff/jitter | No burst spikes |
| Dependency ready | Connection succeeds | Pool initialized |
| After ready | Dependency restarts | Client evicts broken sockets and reconnects |
| Dependency recovers | New connection succeeds | New requests processed normally |

## 23. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only short-form depends_on | API can start before DB is ready | Healthchecks and service_healthy where appropriate |
| Thinking unhealthy healthcheck auto-restarts containers | Process stays running despite unhealthy status | App self-healing or explicit orchestration policies |
| Retrying continuously with zero delay | Connection storms and heightened dependency load | Exponential backoff + jitter |
| Infinitely retrying auth errors | Masks misconfiguration and floods logs/load | Classify errors and fail fast on permanent faults |
| Missing connect/read timeouts | Requests or startup hang indefinitely | Layered timeouts and overall deadlines |
| Reusing sockets after connection reset | Subsequent requests keep failing | Evict broken connections and reconnect |
| Hardcoding container IPs | Breaks after dependency recreation | Use service DNS names and re-resolve |
| Retrying non-idempotent POSTs | Duplicate writes | Idempotency keys/deduplication |
| Retrying at every layer | Downstream calls multiply | Pick a single retry owner and budget |
| Oversized pools across many replicas | Database exhausts connections | Calculate total pool capacity and cap it |
| Readiness depending on optional services | App pulled from traffic unnecessarily | Identify business-critical dependencies |

## 24. Resilience design process

1. List dependencies and classify mandatory vs. optional.
2. Define readiness signals for each dependency.
3. Configure healthchecks with suitable timeouts and start periods.
4. Use Compose dependency conditions for startup when needed.
5. Enforce connect/read timeouts and request deadlines in clients.
6. Retry transient errors with exponential backoff, jitter, and retry budgets.
7. Reconnect after socket errors; re-resolve service DNS when needed.
8. Manage connection pools, circuit breakers, and bulkheads.
9. Protect side-effecting operations with idempotency.
10. Handle SIGTERM and close pools on shutdown.
11. Monitor startup time, retries, pools, and recovery duration.
12. Test dependency restarts, network interruptions, and recovery in test environments.

## 25. Implementation checklist

- [ ] Dependencies listed and classified as mandatory vs. optional.
- [ ] Startup order is not confused with readiness.
- [ ] Healthchecks verify the required capabilities.
- [ ] Compose uses service_healthy or service_completed_successfully where appropriate.
- [ ] Application enforces startup deadlines and connect timeouts.
- [ ] Retries apply only to transient errors.
- [ ] Backoff is capped and jittered.
- [ ] Runtime reconnects evict broken sockets and re-resolve hostnames.
- [ ] Connection pools are sized across total replicas.
- [ ] Request retries enforce idempotency or outcome verification.
- [ ] Circuit breakers/bulkheads are used where suitable.
- [ ] Restart policies are not treated as replacements for reconnect logic.
- [ ] SIGTERM is handled and connection pools close cleanly.
- [ ] Metrics/logs expose attempts, errors, readiness, and recovery time.
- [ ] Dependency restarts and network interruptions have been tested.

## 26. Key takeaways

- A running container does not mean dependencies are ready.
- Short-form Compose depends_on orders startup without waiting for service readiness.
- Healthchecks and service_healthy assist startup; they do not fix runtime connections.
- Restart policies react to process lifecycles, not automatically to unhealthy status.
- Timeouts must cover connect, response, pool acquisition, and overall deadlines.
- Exponential backoff with jitter mitigates retry storms when many replicas recover together.
- Retry only transient errors; handle authentication/configuration and business errors separately.
- When a connection resets, evict the broken socket, re-resolve the service name, and open a fresh connection.
- Connection pools need sizing caps, validation, and lifetimes.
- Retrying side-effecting operations requires idempotency to avoid duplicate work.
- Circuit breakers and bulkheads prevent dependency failures from cascading.
- Graceful shutdown must stop accepting new requests and close pools before process exit.
- Track retry counts, readiness, and recovery time to evaluate resilience.

Resilience does not come from a single Docker flag. It emerges from accurate readiness, finite timeouts, bounded retries, safe reconnection, pool management, and clear operational signals. When applications and runtimes coordinate under these principles, systems withstand slow-starting dependencies or brief outages without amplifying load or cascading failures.
