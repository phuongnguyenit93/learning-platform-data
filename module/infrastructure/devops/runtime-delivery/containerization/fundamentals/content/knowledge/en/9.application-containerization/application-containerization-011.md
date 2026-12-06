# Designing Health Check Endpoints with Appropriate Cost and Dependencies

In the chapter **Preparing Applications to Run Properly in Containers**, health checks help determine whether the process inside a container is operating as expected. A good health check endpoint must answer the right operational question, run fast enough, enforce an explicit timeout, and depend only on the components necessary for the state it measures.

With **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, applications must be packaged and operated reliably alongside dependent containers such as databases, caches, queues, or external services. Health checks help Docker and orchestration platforms observe the application, while the endpoint design determines how trustworthy that signal is. If a check goes too deep, runs too frequently, or fans out across many dependencies, the health check itself can generate load, increase latency, and amplify incidents.

## 1. What Questions Should a Health Check Answer?

A health check is an automated periodic test used to determine the status of an application or container. Results are typically categorized as healthy, not ready, or unhealthy, depending on the platform.

A meaningful check must map to a specific operational action:

- Should requests continue being routed to this instance?
- Is the process still alive and capable of making progress?
- Has the application finished starting up?
- Is a mandatory dependency rendering the application unable to serve?
- Should an alert fire or should the instance be replaced?

Avoid creating endpoints that simply return HTTP 200 without verifying anything. Conversely, avoid turning every check into a full-system integration test. The scope of the check must match the decision the system makes upon receiving the result.

### 1.1. Distinguishing Process Status from Application Status

A container can be in the running state while the application inside is deadlocked, not accepting requests, or disconnected from dependencies. Conversely, a batch job can complete normally and exit with code 0; the container entering the exited state is the expected result for that workload.

Therefore, distinguish:

| Status | Meaning |
|---|---|
| Process running | The main process still exists |
| Container running | The runtime is keeping the container up and the main process has not exited |
| Healthy | The health check succeeded according to configured rules |
| Unhealthy | The health check failed enough consecutive times |
| Ready | The application can accept work or traffic per defined criteria |
| Startup complete | The application has finished its required initialization phase |

Docker health status does not replace process status. A container can be running yet unhealthy. An application can finish startup and later lose serving capability. Orchestration platforms can provide separate readiness and liveness probes to distinguish these goals.

In Docker Engine, a failed health check only updates container status to unhealthy and records check output. That status alone does not cause Docker to restart the container. Restart policies handle cases where the main process exits; orchestration platforms may define their own rules to react to health status.

## 2. Distinguishing Startup, Liveness, and Readiness

Three check types commonly used in containerized application design are startup, liveness, and readiness. They serve different objectives, so a single deep check should not be used for all of them.

### 2.1. Startup Check

A startup check answers: has the application finished booting enough to begin regular monitoring?

Applications may need time to:

- Read configuration and load certificates.
- Initialize frameworks or runtimes.
- Load required models, schemas, or datasets.
- Open connection pools.
- Perform internal initialization steps.
- Recover state after a restart.

During this phase, a standard liveness check might fail even though the application is starting up on schedule. A startup probe allocates a dedicated window for startup to complete before other probes apply.

### 2.2. Liveness Check

A liveness check answers: is the process still alive and able to make forward progress?

A suitable liveness check usually inspects internal state, such as:

- The event loop or main worker can still process work.
- Core application components are not deadlocked.
- The internal HTTP server still responds.
- The process has not entered an unrecoverable error state.

Liveness should usually be independent of databases, caches, queues, and external services. If a database temporarily drops connections, the application may still be healthy and reconnect automatically. If liveness depends directly on the database, every instance may restart simultaneously when the true cause lies in the database.

### 2.3. Readiness Check

A readiness check answers: can this instance accept new requests or jobs right now?

Readiness may inspect mandatory dependencies required for core serving functionality. For example, an API needing a database to read and write data might not be ready if the connection pool cannot obtain a connection or the database fails to respond within a short timeout.

However, not every dependency should flip the entire application to not ready. If an email service is temporarily down while the API still accepts and enqueues email requests, the application can keep serving. Here, the email feature is degraded, yet the instance remains ready for the primary business flow.

### 2.4. Scope Selection Table

| Check Type | Question | Appropriate Dependencies | Action on Failure |
|---|---|---|---|
| Startup | Has the app finished starting? | Internal components needed for startup | Keep waiting; handle startup failure after timeout |
| Liveness | Can the process still operate? | Internal state, minimal external coupling | May restart instance if failure persists |
| Readiness | Can it accept new traffic or jobs? | Mandatory dependencies for core serving | Temporarily stop routing traffic/jobs to instance |
| Dependency monitoring | Is a dependent component working? | That dependency itself and its telemetry | Alert, adjust capacity, or remediate dependency |

Dockerfiles have the HEALTHCHECK instruction to attach a single health status to a container. Docker HEALTHCHECK does not natively provide three independent startup, liveness, and readiness states like Kubernetes. When separation is needed, the application can expose separate endpoints and the orchestrator configures each probe accordingly.

## 3. Designing Simple and Meaningful Check Endpoints

A health check endpoint should respond quickly, have a stable schema, and avoid heavy work. Endpoints are invoked periodically by automation, so even a small per-call cost becomes significant load when multiplied by instance count and frequency.

Example API endpoints:

~~~text
GET /health/live
GET /health/ready
GET /health/startup
~~~

A minimal liveness response can be:

~~~json
{
  "status": "UP"
}
~~~

Readiness can provide overall status along with required dependency statuses:

~~~json
{
  "status": "UP",
  "checks": {
    "database": "UP",
    "messageBroker": "UP"
  }
}
~~~

These details do not need to be exposed publicly to Internet users. Endpoints can be accessible only from internal networks or via container loopback. Avoid including connection strings, sensitive hostnames, tokens, SQL queries, stack traces, or personal data in responses.

### 3.1. Health Checks Are Not Business Endpoints

Do not use health check endpoints to:

- Create or update data.
- Run migrations.
- Clear caches or reinitialize data.
- Send emails, messages, or webhooks.
- Load large files.
- Execute reporting queries or full-table scans.
- Trigger long-running recovery tasks.

Health checks should observe current state. If each call mutates business state, a monitoring system could inadvertently trigger thousands of repeated side effects.

### 3.2. Return Statuses Aligned with Operational Decisions

If `/health/ready` returns 503 when the database is unreachable, the platform can stop sending traffic to that instance. That is reasonable if the API truly cannot serve primary features without the database.

If a dependency only supports an auxiliary feature, returning 503 for the entire application may unnecessarily reduce serving capacity. Decide based on the functional contract: which parts are mandatory to accept new work, and which can degrade, retry, or process asynchronously.

## 4. Estimating the Cost of a Check

Health check cost is not just endpoint handler time. It also includes CPU, memory allocation, network connections, dependency query counts, logs, TLS handshakes, and connection pool impact.

A simple calculation estimates request load:

\[
\text{Calls per second} \approx \frac{N}{I}
\]

Where:

- \(N\) is the number of monitored instances.
- \(I\) is the interval between checks, in seconds.

If each check calls \(F\) dependencies, total dependency calls per second is approximately:

\[
\text{Dependency calls/s} \approx \frac{N \times F}{I}
\]

For example, with 100 instances checked every 10 seconds, each check calling 4 dependencies:

\[
\frac{100 \times 4}{10} = 40
\]

The system generates roughly 40 dependency calls per second solely for health checks. With multiple clusters, multiple probes, or multiple monitoring systems probing concurrently, real load is higher.

### 4.1. Small Costs Can Become Heavy Load

A database check query taking 20 ms looks cheap when run once. Yet if 500 instances execute 4 queries every 5 seconds, the database receives about 400 health check queries per second. That load can consume connections, CPU, and capacity meant for business requests.

Evaluate:

- Instance count at peak load, not just in development.
- Number of dependencies called per probe.
- Average and high-percentile response latencies.
- Number of new connections created.
- TLS, DNS, and connection establishment overhead.
- Probe frequency and number of systems probing concurrently.
- Generated logs and metrics.
- Behavior when a dependency is slow or disconnected.

### 4.2. Keep Health Checks Time-Bounded

Every check needs a timeout. Never allow a health endpoint to wait indefinitely on a database or HTTP service.

Timeouts should be shorter than the platform's probe budget and small enough to detect hangs. If timeouts are too long, probes can overlap or consume application resources while the system is overloaded.

Also avoid retrying multiple times inside a single health check. If the endpoint retries 5 times while the platform retries the probe 3 times, an outage can generate bursts of repeated requests and delay detection. Perform a single bounded check, letting probe configuration manage consecutive failure counts.

### 4.3. Avoid Creating New Connections on Every Probe

If the application maintains a connection pool, readiness checks can inspect pool state or borrow a connection with a short timeout. Opening a new TCP/TLS connection to a database on every probe increases connection churn and authentication load.

However, merely checking a boolean "pool initialized" flag is insufficient if the pool is exhausted or all connections are broken. Choose the smallest check that still accurately reflects serving capability.

## 5. Choosing Which Dependencies to Check

An application often has many dependencies:

- Primary database.
- Cache.
- Message broker.
- Object storage.
- Authentication service.
- Partner APIs.
- Email or notification service.
- Search or analytics systems.

Do not call every dependency on every health check. First, classify them by necessity for core functionality.

### 5.1. Mandatory Dependencies

A dependency is mandatory if the application cannot accept or complete its primary work when that dependency is down.

For example, an API that can only serve data reads when the primary database is reachable can use readiness to check borrowing a connection and running a lightweight operation such as SELECT 1 with a short timeout.

Even then, running complex business queries is unnecessary. A simple connectivity test usually suffices to verify the network path and basic execution capability.

### 5.2. Optional or Degradable Dependencies

An optional dependency should not cause the entire application to lose readiness if the application can continue serving its core functionality.

Examples:

- The email provider disconnects, yet email requests are still persisted to a queue.
- Cache disconnects, yet the application can query the database at reduced performance.
- Recommendation service is down, yet product pages still render.
- Analytics service pauses, yet core transactions still complete.

Degraded states should be surfaced via metrics, logs, or a separate observability endpoint. Readiness should reflect serving ability under the application's contract.

### 5.3. External Dependencies Can Trigger Cascading Failures

Suppose every API instance calls an external authentication service inside its readiness check. When the authentication service slows down, all instances simultaneously flip to not ready. The load balancer shifts traffic onto fewer remaining instances, overloading them until they fail readiness too.

An unstable external dependency can take down the entire system if wired directly into the readiness or liveness decisions of all instances.

Appropriate mitigations:

- Never check external dependencies in liveness.
- Include a dependency in readiness only if core functionality truly cannot operate without it.
- Use short timeouts and limit call counts.
- Apply circuit breakers or degradation in business flows.
- Monitor dependencies centrally via metrics and synthetic monitoring.
- Avoid having all instances generate heavy check traffic against a dependency simultaneously.

### 5.4. Per-Feature Dependencies

A system may serve multiple request types with different dependencies. If a dependency is only needed for one group of endpoints, a strict global readiness check can pull instances out of rotation for all traffic types.

Where appropriate, split services or workloads by function, or keep the application ready while returning controlled errors for the specific affected feature. Design must reflect real application capabilities; avoid fragmenting health endpoints solely to invent extra statuses.

## 6. Preventing Health Checks from Creating Cascading Load

Health checks can create an incident-amplifying feedback loop if many instances call a dependency and fail together.

A scenario:

1. Database begins responding slowly.
2. Every API instance runs its readiness check and waits on the database.
3. Health check requests occupy the connection pool.
4. Business requests wait longer.
5. Probes time out; instances turn not ready.
6. Traffic concentrates onto remaining instances.
7. Remaining instances endure higher load and fail as well.

To limit this:

- Keep probes lightweight with explicit deadlines.
- Avoid fanning out to many dependencies per call when unnecessary.
- Use dependency status updated from a background monitor when appropriate, with an explicit TTL.
- Limit connections usable by health checks.
- Avoid stacked retries across layers.
- Consider jitter so not all instances probe at the exact same instant.
- Do not let readiness failures trigger restarts during a global dependency outage.

Docker HEALTHCHECK does not offer built-in jitter configuration. If call times must be staggered, design a background monitor or in-app scheduling, keeping the maximum acceptable staleness age well-defined.

### 6.1. Controlled Caching of Dependency State

An application can run a background task to check dependencies periodically, letting the readiness endpoint read the latest result instead of querying every dependency on every request.

This reduces fan-out, but requires defining:

- Timestamp of the latest check.
- Maximum age for which stale results remain valid.
- Behavior if the background task hangs.
- How to prevent multiple concurrent checks of the same dependency.
- How state transitions back once the dependency recovers.

Never report healthy indefinitely simply because a past check passed. If status is too stale, readiness should reflect lack of fresh evidence or apply an appropriate degraded policy.

## 7. Configuring Docker HEALTHCHECK

Dockerfiles support the HEALTHCHECK instruction to define a command for checking container status.

Example:

~~~dockerfile
FROM nginx:stable

HEALTHCHECK --interval=30s \
            --timeout=3s \
            --start-period=20s \
            --retries=3 \
  CMD ["curl", "-fsS", "http://127.0.0.1/health"]
~~~

In this example, the image must include curl and the application must serve the declared endpoint. Avoid adding curl to production images solely for health checks without considering size, package source, and attack surface. A small probe binary or built-in checking mechanism can be used where suitable.

Primary options:

| Option | Meaning |
|---|---|
| --interval | Duration between checks |
| --timeout | Maximum duration for a single check |
| --start-period | Startup window during which initial probe failures do not count toward the retry streak |
| --retries | Consecutive failures required before marking unhealthy |
| CMD | Runs executable and arguments in exec form |
| CMD-SHELL | Runs command through the default shell |

Docker defaults typically use an interval of 30 seconds, timeout of 30 seconds, start-period of 0 seconds, and 3 retries. Set explicit values tailored to application characteristics rather than relying on defaults.

### 7.1. Health Check Exit Codes

The health check command returns an exit code:

- **0:** check succeeded; container marked healthy.
- **1:** check failed.
- **2:** reserved; do not use.

If the check process times out or fails to run, the check counts as failed. Docker tracks consecutive failures and transitions status to unhealthy when the retries threshold is reached.

Health check output is stored in container health state to aid troubleshooting. Never put sensitive information in output, as anyone permitted to inspect the container can read it.

### 7.2. CMD vs. CMD-SHELL

Exec form:

~~~dockerfile
HEALTHCHECK --timeout=3s CMD ["curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
~~~

Docker invokes curl directly. The executable must exist in the image.

Shell form:

~~~dockerfile
HEALTHCHECK --timeout=3s CMD curl -fsS http://127.0.0.1:8080/health/ready || exit 1
~~~

In a Dockerfile, HEALTHCHECK uses the CMD keyword; the command itself can be written in shell form or exec form. Shell form is useful when shell operators are needed. In Docker Compose, the test field can use CMD-SHELL to instruct a shell to interpret the string. When simply running an executable with plain arguments, exec form avoids shell dependencies.

If the base image lacks a shell or curl, the corresponding health check command will fail. With distroless or scratch images, consider adding a small check binary built with the application, or using platform probes capable of checking endpoints over the network.

### 7.3. start-period and retries

start-period gives the application time to finish starting up. Failures within this window do not increment the failure streak like normal checks. Once a check succeeds during the startup period, the container is considered started; subsequent failures count against retries.

If startup time varies with data or environment, measure actual startup duration and pick a start-period with reasonable margin. Too short a value can mark the container unhealthy while still starting; too long delays detecting real startup failures.

Higher retries require more consecutive failures before transitioning to unhealthy. Too low reacts to transient blips; too high delays detecting persistent outages.

## 8. Configuring Health Checks in Docker Compose

Compose allows declaring health checks on services:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
      interval: 20s
      timeout: 2s
      retries: 3
      start_period: 30s

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
~~~

In the example:

- The API checks its internal readiness endpoint.
- The database uses pg_isready to verify the PostgreSQL server is ready for connections.
- Timeouts are bounded so probes do not hang excessively.
- Start period grants services time to boot.

If the API depends on the database during startup, Compose can use the service_healthy condition:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 3s
      retries: 5
~~~

This condition tells Compose to wait until the database is healthy before creating or starting the dependent service per configuration. It is not a continuous dependency monitor that automatically handles all runtime outages later. The application still needs timeouts, bounded retries, circuit breakers, and disconnect handling while running.

## 9. Separating Readiness and Liveness in Orchestration Platforms

When deploying on Kubernetes, startupProbe, livenessProbe, and readinessProbe can be configured separately. Each probe triggers a different action:

- Startup probe allows the application time to start.
- Liveness probe failing past threshold can trigger container restarts.
- Readiness probe failing marks the Pod unready to receive traffic through a Service.

Example:

~~~yaml
containers:
  - name: api
    image: example/catalog-api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

This example illustrates separating probe goals; values must be tuned to startup duration, load, and serving requirements of the application.

If readiness depends on the database, a database outage stops routing traffic to the Pod. If liveness also depends on the database, Kubernetes may mass-restart containers even though the application processes are still healthy. Keep liveness scoped internally and use readiness to reflect ability to accept work.

Docker HEALTHCHECK and Kubernetes probes do not share identical semantics. Docker records a single health status for the container; Kubernetes supports separate probes with distinct actions. When switching deployment environments, remap probe objectives instead of copying a single endpoint into every probe.

## 10. Designing Timeout, Interval, and Failure Threshold

Probe parameters should be chosen together.

### 10.1. Interval

Interval determines check frequency. Short intervals detect changes faster but increase load on the application and dependencies. Long intervals reduce load but delay failure detection.

Choose interval based on:

- Service criticality.
- Acceptable failure detection time.
- Expected instance count at peak.
- Cost per probe.
- Actual frequency of state transitions.

There is no need to check an endpoint performing only a simple internal assertion every second if the system does not need that sensitivity.

### 10.2. Timeout

Timeout limits a single probe. Timeout must be large enough to tolerate normal latency under expected load, yet small enough that one check cannot tie up resources for long.

If an internal endpoint normally responds in a few milliseconds, a timeout of a few seconds is reasonable. If a probe must call a dependency over the network, enforce separate connect and read timeouts inside the application and ensure total time stays within the external probe timeout.

### 10.3. Failure Threshold

Failure threshold or retries specifies how many consecutive failures trigger a state transition. Low values make the system more sensitive to transient errors; high values reduce false positives but extend detection time.

Test against scenarios including:

- A single random request timeout.
- A dependency slowing down for a few seconds.
- A prolonged dependency disconnect.
- Application startup.
- CPU throttling.
- Temporary connection pool exhaustion.

The goal is distinguishing brief self-healing hiccups from sustained error states requiring action.

### 10.4. Start Period Is Not Infinite Waiting

Start period only handles the startup phase. If the application fails to finish booting after the expected duration, detect and investigate it rather than extending start period indefinitely.

Track startup duration in metrics to base values on data. If startup depends on large migrations or data loading, consider separating migration tasks from each replica's startup so multiple instances do not perform heavy work concurrently.

## 11. Suitable Design Patterns

### 11.1. API with a Mandatory Database

- Liveness checks only that the server and internal event/processing loop respond.
- Readiness checks ability to borrow a database connection with a short deadline and minimal operation.
- Connection pools are reused rather than opening unbounded new connections per probe.
- When the database disconnects, instances become not ready if the API cannot serve core functionality.
- When the database recovers, readiness returns once connections work.

### 11.2. API with an Optional Cache

- Liveness does not depend on the cache.
- Readiness stays healthy if the API can still query the database when the cache is down.
- The application records a degraded state and monitors the cache via metrics.
- Business flows have fallbacks and cap database load.

If the cache is mandatory to ensure correctness or serving capacity, readiness may need to reflect it. Decisions must follow the application's contract.

### 11.3. Message-Consuming Worker

Workers do not necessarily need an HTTP endpoint serving user traffic. Checks can verify:

- The worker process is still running.
- The job-fetching loop is still making progress.
- The worker can reach the broker when needed to receive jobs.
- The worker is not stuck in an unrecoverable processing state.

Worker readiness should have a clear meaning, such as "can accept new jobs." When draining for shutdown, it can turn not ready before exiting. Liveness should not restart a worker merely because a queue is temporarily empty.

### 11.4. Applications with Optional Dependencies

If an auxiliary feature stops working, the application may still serve remaining functionality. Do not let an analytics or notification service cause the entire API to lose readiness if the architecture supports asynchronous processing or degradation.

Tracking individual dependency status helps operations teams know which feature is impacted without removing the entire instance from service.

## 12. Measuring and Observing Health Checks

Health checks should be monitored as an operational component. Collect:

- Probe success and failure counts.
- Endpoint latency.
- Timeout counts.
- Failure streaks or healthy/unhealthy transition counts.
- Status and freshness of dependency checks.
- Startup duration.
- Ratio of ready instances.
- Restarts related to liveness or process errors.

Metrics should carry just enough labels for analysis, such as service, environment, and probe type. Avoid using request IDs, user IDs, or unbounded values as metric labels because cardinality can explode quickly.

If multiple instances turn unhealthy simultaneously, inspect shared dependencies and infrastructure before assuming individual instance defects. If only one instance fails, inspect that instance's resources, configuration, and logs.

Health endpoints should return concise responses. Detailed diagnostic data belongs in metrics, controlled logs, or properly access-restricted internal endpoints.

## 13. Troubleshooting Health Checks

### 13.1. Container Always Unhealthy

Inspect health check status and logs:

~~~bash
docker inspect --format '{{json .State.Health}}' catalog-api
~~~

Review recent check runs, exit codes, and output. Common causes:

- The health check command does not exist in the image.
- Wrong endpoint or port.
- Application binds only to a different address.
- Endpoint returns an HTTP status outside the success range.
- Timeout is too short.
- Startup period is unsuitable.
- Application is genuinely not ready.

Check application logs:

~~~bash
docker logs --tail 200 catalog-api
~~~

### 13.2. Probes Increase Database Load

Check instance count, interval, queries per probe, and number of systems probing concurrently. Check whether health checks create new connections or run heavy queries.

Narrow dependency scope, increase intervals where suitable, use background-cached state with a TTL, and cap connection counts. Do not remove mandatory checks just to make metrics look clean; keep signals accurately reflecting serving ability.

### 13.3. Instances Restart Repeatedly During Dependency Failures

Check whether liveness calls external dependencies. If so, move dependency checks to readiness or dependency monitoring as appropriate. Liveness should only detect internal faults where the process can no longer run.

Also review restart policies, failure thresholds, and timeouts to avoid restart loops.

### 13.4. Health Checks Pass Yet Users Still Hit Errors

The endpoint might merely check that the server returns HTTP 200 without reflecting real request-handling ability. Identify minimal serving conditions: connection pools, worker capacity, queue backlog, or critical config state.

Add just enough readiness signal without turning the endpoint into a heavy business test. Synthetic test flows can run separately from monitoring systems at controlled rates and loads.

## 14. Hands-On: Designing a Bounded-Cost Health Check

Suppose an API has a primary database and an optional email service. The API can persist email requests into a queue for later processing.

Design:

- /health/live: verifies only that the HTTP server and internal processing loop respond.
- /health/ready: verifies the API has started and the primary database can execute a minimal operation within a short timeout.
- Email provider status is tracked separately; email failures do not mark the whole API not ready because requests are still saved to the queue.

Illustrative Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY app.jar /app/app.jar
COPY healthcheck /usr/local/bin/healthcheck
RUN chmod +x /usr/local/bin/healthcheck

HEALTHCHECK --interval=30s \
            --timeout=2s \
            --start-period=40s \
            --retries=3 \
  CMD ["/usr/local/bin/healthcheck"]

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The healthcheck binary is a small project-provided utility that calls the readiness endpoint over loopback and returns 0 on success, 1 on failure. It must enforce an internal deadline shorter than Docker's timeout. Never assume a JRE image comes with curl or a shell.

An illustrative script version if the image includes curl:

~~~sh
#!/bin/sh
curl -fsS --connect-timeout 1 --max-time 2 \
  http://127.0.0.1:8080/health/ready >/dev/null
~~~

After building and running the container, observe:

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' catalog-api
docker inspect --format '{{json .State.Health.Log}}' catalog-api
~~~

Test across scenarios:

1. Start the API and measure time until healthy.
2. Stop the database in the test environment and observe readiness.
3. Keep the email provider unreachable while still allowing the API to write to the queue; verify the API stays ready by design.
4. Inject database latency and observe timeouts and failure streaks.
5. Recover the dependency and confirm status returns to healthy.
6. Scale simulated instance counts to estimate total probes and dependency calls per second.

Record probe latency, database connection counts, and logs to verify the check is sufficiently lightweight. Never run load tests against production systems.

## 15. Health Check Design Checklist

- [ ] Each probe answers a specific operational question.
- [ ] Startup, liveness, and readiness are clearly separated.
- [ ] Liveness mainly checks internal state without external service dependencies.
- [ ] Readiness checks only dependencies truly needed to accept work.
- [ ] Optional dependencies have degradation or separate monitoring.
- [ ] Every check enforces a timeout and bounded call count.
- [ ] No multi-layer retries amplify load.
- [ ] Endpoints perform no migrations, data writes, or heavy operations.
- [ ] Total load estimated from instance count, interval, and dependency count.
- [ ] Startup period and failure threshold based on actual measured timings.
- [ ] Image includes the executable required to run the health check.
- [ ] Health check output contains no secrets or sensitive data.
- [ ] Verified healthy/unhealthy transitions and behavior when dependencies drop.
- [ ] Verified health checks do not cause restart loops or overload dependencies.
- [ ] Metrics and logs exist to analyze probe latency, timeouts, and dependency status.

## 16. Conclusion

Health checks add value when they accurately reflect serving capability and drive appropriate operational actions. Startup verifies the application has booted, liveness detects a process no longer capable of running, and readiness determines whether an instance can receive new traffic or jobs. These goals must be separated, especially when applications depend on databases, caches, queues, and external services.

Design lightweight probes with suitable timeouts, intervals, and failure thresholds; check only mandatory dependencies; and avoid unnecessary retries and fan-out. Calculating cost by instance count and frequency prevents health checks from becoming an extra load source during incidents. Combining probe states with metrics, logs, Docker health status, and orchestration mechanisms keeps containerized applications stable, diagnosable, and resilient.
