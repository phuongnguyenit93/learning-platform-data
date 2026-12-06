# Distinguishing Process Liveness, Application Readiness, and Dependency Health

Within the **Observing Operational State, Logs, and Traces** chapter, this lesson explains three frequently confused states when monitoring containers: whether the process is alive, whether the application is ready to accept work, and whether required dependencies are functioning. Distinguishing these three states helps design meaningful health checks, prevent unnecessary restarts, and catch failures at the right layer.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module teaches how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, and how containers differ from virtual machines. Learners practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Observing state is part of that lifecycle: the runtime reports whether a process is running, health checks signal application condition, and dependency checks show whether external services meet current operational requirements.

## 1. Three Distinct Questions When Checking a Container

When a container shows `Up`, it primarily indicates that the main process is still running from Docker's perspective. It does not guarantee the application finished initializing, is accepting requests, or can connect to its database.

Separate three distinct questions:

1. **Liveness – Is the process/application alive?** Is the application hung, deadlocked, or stuck in an unrecoverable state?
2. **Readiness – Is the application ready to accept work?** Has it finished initializing, loading configuration, and meeting its service contract to handle requests?
3. **Dependency health – Are dependencies operating as required?** Can databases, caches, message brokers, or external services handle the operations the application needs?

These states are related, yet none replaces the others. A database can become briefly unreachable while the API process remains alive and capable of recovering. An API may open a TCP port before finishing schema or cache loading, leaving it not yet ready for business traffic.

| State | Question | Typical Signals | Appropriate Action |
|---|---|---|---|
| Process running | Does PID 1 / container process still exist? | Container state, process exit, runtime events | Track process lifecycle and exit codes |
| Liveness | Is the app still making progress and able to self-recover? | Lightweight internal status endpoint or probe | Alert or restart via orchestrator policy only when genuinely unrecoverable |
| Readiness | Can the app accept new requests right now? | Endpoint checking initialization and serving preconditions | Add or remove instance from traffic or queue consumers |
| Dependency health | Do dependent services respond to required operations? | Connections, timed queries/pings, broker checks | Retry, backoff, circuit breaker, alert, or degrade gracefully |

```mermaid
flowchart TD
    P[Is the container process running?]
    L[Is the app still making progress?]
    R[Is the app ready for traffic?]
    D[Are required dependencies responding?]
    P -->|Yes| L
    P -->|No| STOP[Process exited]
    L -->|No| LIVEFAIL[Liveness failure]
    L -->|Yes| R
    R -->|Not yet| NOTREADY[Hold off new traffic]
    R -->|Yes| D
    D -->|No| DEGRADED[Retry / degrade / report dependency error]
    D -->|Yes| SERVE[Serve requests]
```

## 2. Process Running Does Not Mean the Application Is Healthy

Docker determines container status from the lifecycle of its main process. For example:

```bash
docker run -d --name api alpine:3.21 sleep infinity
docker ps --filter name=api
```

The container shows `Up` because `sleep` is running. However, this container serves no API, listens on no HTTP port, and handles no user traffic. `Up` reflects container lifecycle, not proof of correct application operation.

An application can also keep its process alive while:

- Request-handling threads are deadlocked.
- The event loop stopped processing work.
- Worker threads are blocked on I/O.
- The server bound a port before finishing initialization.
- Database connection pools are exhausted and every request times out.
- The application returns HTTP 500 on every call even though the process survives.

Monitoring solely with `docker ps` is insufficient to judge service quality. Combine process state, application health checks, metrics, and actual request outcomes.

## 3. Liveness: Is the Application Still Making Progress?

Liveness focuses on whether the application itself can continue functioning. A liveness probe should answer: without external intervention, can the application still process work or recover on its own?

A liveness endpoint typically performs lightweight internal checks:

- The main event loop or scheduler is advancing.
- Request handlers are not in a fatal failure state.
- Essential internal components are initialized and free of deadlocks.
- The process has not entered an error state unrecoverable via normal retries.

Example endpoint:

```http
GET /health/live

HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
```

This endpoint should execute quickly with minimal external dependencies. If liveness queries the database and marks the app dead whenever the database drops for a few seconds, the platform may restart every API instance simultaneously during a database blip—amplifying startup load and cascading the outage.

Liveness should not check every external dependency. A temporarily unavailable dependency is typically a reason to drop readiness or return controlled errors, not necessarily a reason to restart the process.

## 4. Readiness: Can the Application Accept New Work?

Readiness answers whether an instance is qualified to serve new requests or consume new messages right now.

An application may not be ready when:

- Loading configuration and secrets.
- Running database migrations or verifying schema compatibility.
- Initializing connection pools.
- Warming caches or loading required models/data.
- Registering with service discovery or syncing required state.
- A mandatory dependency is unresponsive and core functionality cannot work.

Example readiness endpoint:

```http
GET /health/ready

HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"NOT_READY","reason":"initialization_in_progress"}
```

Once initialization completes, the endpoint returns `200 OK`. Load balancers or orchestrators use this signal to route traffic to or drain traffic from the instance.

Readiness can fluctuate throughout the process lifecycle. A healthy serving instance may transition to not-ready while shutting down, draining in-flight requests, or losing a required dependency—all while the process stays alive to finish active requests and close connections cleanly.

## 5. Dependency Health: Are External Services Responding?

Dependency health measures the usability of external services or infrastructure components the application relies on. Examples:

- Database accepts connections and executes a basic query.
- Redis responds to `PING`.
- Message broker permits connections or metadata checks.
- Identity service can issue or validate tokens.
- Object storage can access the required bucket.

A dependency may pass its own check while the application remains unable to operate. For instance, a database might answer `SELECT 1` while the application's database user lacks permissions on a required table. Conversely, an optional dependency might fail while the application continues serving most requests.

### 5.1. Distinguishing Reachability from Functional Health

| Check | What It Proves | What It Does Not Guarantee |
|---|---|---|
| DNS resolution | Service name resolves | Port is open or app processes requests |
| TCP connect | TCP handshake succeeds | Protocol handshake or business operations succeed |
| HTTP 200 from `/health` | Endpoint returned success | Database or all features are operational |
| Database `SELECT 1` | Database accepts and runs basic queries | Schema, permissions, and app queries are valid |
| Redis `PING` | Redis responds to ping | Required keyspace, ACLs, or business commands succeed |

Health checks should match the depth the service relies on. Never treat a shallow ping as proof that the entire dependency stack works.

### 5.2. Mandatory vs. Optional Dependencies

Classify dependencies by service impact:

- **Mandatory:** without it, primary functionality cannot work (e.g., primary transactional database).
- **Important but degradable:** the application can serve partial functionality (e.g., bypassing a cache and falling back to the database).
- **Optional:** failure impacts only secondary functionality (e.g., asynchronous email notifications).

Readiness should depend on mandatory dependencies required for the instance's promised capabilities. Do not mark the entire application not-ready just because an optional dependency is failing.

## 6. Why a Single `/health` Endpoint Is Often Not Enough

One `/health` endpoint can serve basic cases, yet liveness, readiness, and dependency health trigger different actions.

If `/health` returns unhealthy whenever the database disconnects, a supervisor may treat the app as dead and restart containers. If `/health` checks only process survival, a load balancer may keep sending traffic to an instance disconnected from its database.

A clearer design:

```text
/health/live       -> internal state of the process
/health/ready      -> whether the instance can accept new requests
/health/deps       -> dependency status for diagnostics and metrics
```

All three endpoints do not have to be exposed to the public Internet. Restrict them to monitoring networks or internal checks. Dependency endpoints can give operators rich visibility, but avoid exposing hostnames, usernames, connection strings, or sensitive values.

## 7. What Does Docker `HEALTHCHECK` Do?

A Dockerfile can declare `HEALTHCHECK` so the runtime periodically runs a command inside the container and updates its health status.

Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD ["sh", "-c", "wget -q -O - http://127.0.0.1:8080/health/live >/dev/null"]

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The health check command must use tools present in the image. If a minimal runtime image lacks `wget`, `curl`, or a shell, the command fails even when the application works. Bundle a probe binary with the image or implement a check suited to the runtime.

Docker health status has three main values:

- `starting`: initializing or not yet passing checks.
- `healthy`: most recent check passed per health check rules.
- `unhealthy`: consecutive failures reached `retries`.

Health check exit codes:

- `0`: check succeeded.
- `1`: check failed.
- `2`: reserved; do not use for normal results.

Docker stores a bounded history of recent results, including exit codes and output, in the container's health state.

### 7.1. `HEALTHCHECK` Parameters

| Parameter | Meaning |
|---|---|
| `--interval` | Time between periodic checks |
| `--timeout` | Maximum duration for a single check before counting as failed |
| `--start-period` | Initial startup grace window before failures count toward retry limits |
| `--start-interval` | Interval between checks during the start period on supporting Engine versions |
| `--retries` | Consecutive failures needed to transition to `unhealthy` |
| `CMD` | Runs the check command directly in exec form |
| `CMD-SHELL` | Runs the check command via the image's shell |

`start_period` is not a fixed sleep before checks begin. Docker still runs probes during this period; startup failures follow start-period rules. A single passing check during `start_period` marks startup complete for counting subsequent failures.

`start_interval` depends on Engine and Compose version support. Across mixed host versions, verify Compose config and runtime documentation.

### 7.2. `HEALTHCHECK` Does Not Automatically Restart Containers

Docker marks a container `unhealthy` after enough failures. Being `unhealthy` does not automatically cause Docker to restart the container. Restart policies like `always` or `unless-stopped` react primarily when the container process exits, not when health status flips to `unhealthy`.

If action is required on `unhealthy`, use an orchestrator, automation, or monitoring system with explicit policies. Avoid infinite restart scripts on every health failure, as they can trap services in restart loops during dependency outages.

## 8. Docker Compose: `healthcheck` and `depends_on`

Compose supports declaring service-level health checks:

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: example-password
      POSTGRES_DB: orders
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/orders-api:1.0
    depends_on:
      db:
        condition: service_healthy
```

Compose waits for `db` to reach `healthy` before starting `api` under `service_healthy`. The database check uses `pg_isready` to verify basic PostgreSQL connection readiness.

Never put real passwords in examples or committed Compose files. In real deployments, supply credentials through secret mechanisms and configure applications to read secrets safely.

### 8.1. Short vs. Long `depends_on` Syntax

Short syntax:

```yaml
services:
  api:
    depends_on:
      - db
```

This controls startup order only: Compose starts the dependency before the dependent service, without waiting for the database to be ready for queries.

Long syntax with health condition:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

`service_healthy` requires the dependency to define a health check and become `healthy` before Compose starts the dependent service.

Compose also supports `service_completed_successfully` for job dependencies that must exit cleanly before another service starts, such as a migration job. That checks container completion status, not a readiness endpoint.

### 8.2. `depends_on` Controls Startup Order Only

`depends_on` does not establish continuous dependency supervision across the application lifecycle. If the database is healthy when `api` starts and later disconnects, Compose does not automatically mark `api` not-ready based on that dependency.

Applications must handle runtime failures with bounded retries, reconnection logic, timeouts, circuit breakers, and accurate readiness reporting. Periodic database health checks help operators see status, but do not replace application resilience.

## 9. Designing Good Health Checks

A good health check is fast, stable, and faithful to its purpose.

### 9.1. Set Timeouts and Limit Cost

Health checks need short, explicit timeouts. If a probe hangs indefinitely, monitoring stalls and misses real failures.

Avoid running heavy queries, large scans, or deep chains of external calls on every probe. High-frequency expensive health checks can overload the very dependency already under stress.

### 9.2. Avoid False Positives and False Negatives

- **False positive:** probe passes when the application cannot actually do work (e.g., checking only an open TCP port).
- **False negative:** probe fails even though the application can still serve traffic (e.g., failing readiness when an optional dependency disconnects).

Match each probe to its purpose: liveness checks internal state; readiness checks serving ability; dependency probes monitor critical dependencies individually.

### 9.3. Prevent Cascade Failures

If every API's liveness depends on the database, a brief database outage triggers mass API restarts. When APIs restart simultaneously, they hammer the recovering database with fresh connections, worsening the outage.

A safer design:

- Liveness checks only whether the application makes progress.
- Readiness flips to not-ready if a mandatory dependency prevents serving new requests.
- The application stays alive, retries with backoff, and caps connection pools.
- Dependency health is tracked separately so operators see the true origin.
- Circuit breakers or bulkheads contain the blast radius of failing dependencies.

### 9.4. Avoid Information Disclosure

Health responses should return status and generic reason codes. Never expose connection strings, passwords, access tokens, stack traces, or internal hostnames to unauthorized clients. Restrict detailed endpoints to administrative networks.

## 10. Example Endpoints in a Spring Boot Application

Spring Boot Actuator provides health endpoints and health indicators. Dependencies like databases can participate in health aggregation depending on configuration and application dependencies.

Example configuration enabling health probes:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

In Spring Boot versions supporting availability probes, dedicated groups include:

- `/actuator/health/liveness`: application liveness state.
- `/actuator/health/readiness`: application readiness state, optionally aggregating configured indicators.
- `/actuator/health`: aggregated health state.

Exact paths and probe support depend on the Spring Boot/Actuator version. Verify which endpoints your application actually exposes. Do not include every dependency in readiness automatically; group health indicators to match service responsibilities.

If the database is mandatory to serve the API, readiness can reflect database status. If cache is purely a performance optimization and the app falls back to the database, cache unavailability should not necessarily mark the whole service not-ready.

### 10.1. Health Indicators and Dependency Timeouts

Health indicators must enforce short dependency timeouts. If a database query stalls for 30 seconds while probed every 5 seconds, overlapping probes stack up and add load. Apply tight connection/query timeouts and bound concurrent checks.

### 10.2. Separating Public and Internal Details

Expose generic status publicly while restricting details:

- Public/readiness response: `UP` or `OUT_OF_SERVICE`.
- Management endpoint: individual dependency statuses and technical details for operators.

Protect detailed views with authentication, network policies, or exposure controls. Never enable `show-details: always` on public endpoints.

## 11. Readiness During Shutdown and New Releases

Readiness matters not just at startup. When a container is about to stop, the application should stop accepting new work before exiting.

A graceful shutdown flow includes:

1. Receiving the stop signal from the runtime.
2. Marking readiness as not-ready or deregistering from the load balancer.
3. Stopping acceptance of new requests or messages.
4. Completing in-flight requests within the grace period.
5. Closing connection pools and releasing resources.
6. Exiting cleanly before the runtime forces a kill.

Docker supports `STOPSIGNAL` and stop timeouts; Compose supports `stop_grace_period`. Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    stop_grace_period: 30s
```

The grace period must match maximum drain time and deployment system timeouts. If it is too short, the runtime sends `SIGKILL` before shutdown completes.

## 12. Docker `HEALTHCHECK` Is Not Equivalent to Orchestrator Probes

Docker maintains a single health status per container. It does not offer separate independent liveness and readiness channels like full orchestrators.

In Kubernetes, liveness probes determine when to restart a container; readiness probes determine whether a Pod joins service endpoints to receive traffic; startup probes give slow-starting apps grace time by delaying other probes until startup passes. These are Kubernetes concepts, not automatic features of Docker Compose.

| Capability | Docker `HEALTHCHECK` | Orchestrator with Separate Probes |
|---|---|---|
| Record health status | Yes: `starting`/`healthy`/`unhealthy` | Yes, per probe type and workload state |
| Separate liveness and readiness | No separate independent channels by default | Configurable separately |
| Auto-remove from service traffic | Not automatic from Docker health status alone | Readiness normally controls endpoints/traffic |
| Restart on liveness failure | Docker health status alone does not restart | Orchestrator liveness policy can restart container |
| Wait for slow startups | `start_period` and related options | Dedicated startup probe available |

When migrating an application from local Compose to Kubernetes or another orchestrator, map endpoint semantics to the right probes instead of blindly reusing a single check for everything.

## 13. Observing Status with the Docker CLI

Overview status:

```bash
docker ps
docker ps --format 'table {{.Names}}\t{{.Status}}'
```

When a health check is configured, the status column displays `healthy`, `unhealthy`, or `health: starting` alongside container status.

Detailed inspection:

```bash
docker inspect orders-api --format '{{json .State.Health}}'
```

Health output includes status, failing streak, and recent check results with exit codes and output. Probe output can contain error details; keep credentials and sensitive data out of health check outputs.

Application logs:

```bash
docker logs --tail=100 orders-api
docker logs -f orders-api
```

Container events:

```bash
docker events --since 15m --filter container=orders-api
```

`docker ps` shows running state and current health; `docker inspect` shows probe history; `docker logs` reveals application causes; `docker events` timestamps `start`, `die`, `restart`, and `health_status` transitions.

## 14. Complete Compose Example

The example below pairs a database and an API. The database has its own health check; the API starts only after the database reports healthy. The API includes an internal liveness check so the runtime can monitor application state.

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

  api:
    image: example/orders-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/live"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 30s
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

volumes:
  db-data:

networks:
  backend:
    driver: bridge
```

Explanation:

- `db` uses `pg_isready` to verify PostgreSQL accepts basic connections.
- `api.depends_on.db.condition: service_healthy` makes Compose wait for `db` to become healthy at startup.
- `api` defines a lightweight liveness check on an internal endpoint.
- The API port binds only to host loopback for local lab testing.
- The database publishes no host port; the API reaches it via hostname `db` on network `backend`.
- `db-data` persists database files across container lifecycles.

This example assumes the API image includes `curl` and serves `/health/live`. If the image lacks `curl`, substitute an available tool or a bundled health probe binary. The password is read from an environment variable for Compose interpolation in the lab; production should use secret management and never commit real passwords.

Because the API's health check tests liveness only, Docker can still report `api` as `healthy` even if `db` disconnects after startup. This illustrates why Docker health status alone cannot replace readiness and dependency health monitoring. The application needs a dedicated readiness endpoint and retry/backoff handling for database outages.

## 15. Practice: Simulating Startup and Dependency Health

Run in a lab environment without production credentials.

### 15.1. Start the Database with a Healthcheck

Create a Compose file matching the example above and set `DB_PASSWORD` in your lab environment. Validate config before running:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Watch `db` transition from `health: starting` to `healthy` as probes succeed.

### 15.2. Observe the API Waiting on Its Dependency

While `db` is not yet healthy, Compose holds off starting `api` because of `condition: service_healthy`. Check status:

```bash
docker compose ps
docker compose logs db
```

Once `db` is healthy, `api` starts. This enforces startup ordering, not continuous dependency supervision.

### 15.3. Inspect Health Status and Output

```bash
docker inspect <api-container> --format '{{json .State.Health}}'
docker inspect <db-container> --format '{{json .State.Health}}'
```

Replace placeholders with container names from `docker compose ps`. Compare API and database probes; record exit codes, timestamps, and outputs.

### 15.4. Analyze Dependency Disconnection

In the lab, stop the database:

```bash
docker compose stop db
```

Observe the API process and Docker health status. Because the API liveness probe checks only the internal event loop, the container can stay `healthy` while requests needing the database fail. That is not necessarily a bug in the liveness probe; it demonstrates why dependency health and readiness must be observed separately.

Restart the database:

```bash
docker compose start db
```

Check whether the API reconnects and recovers. If not, inspect logs, connection pools, retry/backoff settings, and application readiness logic.

### 15.5. Clean Up

```bash
docker compose down
```

This keeps named volumes by default. Run `docker compose down -v` only if this is disposable lab data and you verified the project and volume names.

## 16. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container `Up` yet API serves no requests | Process is alive, but server is unready or deadlocked | Check readiness endpoint, logs, and threads/event loop |
| Health check stays `unhealthy` | Probe binary missing from image, wrong path/port, or short timeout | Test command inside container manually |
| Container `healthy` yet business requests fail | Probe checks only process or port, missing real readiness | Design proper readiness checks and monitor real request metrics |
| API won't start even though `db` container is `Up` | Database isn't ready; health check hasn't passed yet | Use `service_healthy`; inspect `pg_isready` and DB logs |
| API restarts continuously during DB outage | Liveness depends directly on the database | Decouple liveness from dependencies; use retry/backoff and readiness |
| `depends_on` doesn't wait for DB readiness | Short syntax enforces start order only | Use long syntax `condition: service_healthy` with a DB healthcheck |
| DB drops after startup yet API stays `healthy` | Docker healthcheck checks internal liveness only | Add separate readiness and dependency health signals |
| Health checks create heavy load | Probes run expensive queries or call dependencies too often | Lower probe cost, tune intervals/timeouts, cap concurrency |
| Health output leaks secrets | Probe prints connection strings or credentials | Return generic status codes only and sanitize output |
| `restart: unless-stopped` won't restart `unhealthy` container | Restart policy reacts to process exits | Use orchestrator/automation policies rather than relying on health status alone |

## 17. Design and Operational Principles

- Track process state, liveness, readiness, and dependency health as distinct signals.
- Liveness checks whether the app makes progress; avoid direct coupling to external services that can suffer brief interruptions.
- Readiness reflects ability to accept new work and changes dynamically during startup, dependency loss, or shutdown.
- Check dependencies to the functional depth required; classify mandatory, important, and optional dependencies.
- Use reasonable timeouts, retries, and intervals; avoid resource-heavy health checks.
- Use `depends_on: condition: service_healthy` for Compose startup dependencies when needed, while still implementing retries inside the application.
- Remember Docker `HEALTHCHECK` yields a single health status; it does not split liveness/readiness or restart unhealthy containers automatically.
- Protect health endpoints and never return credentials or internal topology to unauthorized callers.
- Correlate health states with logs, metrics, traces, and real request outcomes.
- On shutdown, flip to not-ready, drain traffic, and finish active work before exiting.
- Verify probe behavior on the exact Docker Engine/Compose version and production image.

## 18. Conclusion

A running process proves only that the main process has not exited. Liveness evaluates whether the application continues making progress and can self-recover; readiness determines whether an instance can accept new work; dependency health verifies whether external services meet the application's operational needs. No single signal fully represents the others.

Docker `HEALTHCHECK` records container health status, while Compose `depends_on: condition: service_healthy` coordinates dependency startup ordering. Neither replaces readiness-based traffic routing, application resilience during dependency outages, or orchestrator restart policies. Designing purpose-built probes, capping probe cost, and pairing them with retries, backoff, circuit breakers, logs, and metrics allows systems to respond accurately when applications or dependencies fail.
