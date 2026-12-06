# Distinguishing a Running Process from a Correctly Functioning Application

A process may exist on a host while the application still cannot serve users. For example, a web server has opened a TCP port but has not finished loading its configuration; a worker is still running but has lost connection to the message broker; an API returns HTTP 200 for a simple check endpoint while every order creation request fails. If the team only looks at the PID or Running status, they may mistakenly conclude that the deployment succeeded.

To verify a deployment, it is necessary to distinguish between **a running process**, **an initialized application**, **an application ready to accept work**, and **an application functioning correctly as required**. These states are related but not synonymous. Designing the startup sequence, health checks, and post-deployment verification helps the service management system, orchestrator, and operations team accurately recognize the state of the application.

## 1. A process existing does not mean the application is healthy

When the operating system creates a process, the program has started executing. However, the application may need additional time to load configuration, open a connection pool, check the schema, initialize cache, connect to a broker, and register with service discovery.

The following states can be distinguished:

| State | Meaning | Example evidence |
|---|---|---|
| Process started | The operating system has created the process | PID exists, process state is active |
| Application initialized | Required internal components have initialized | Startup log, initialization result |
| Ready | The application can accept its assigned type of work | Readiness probe succeeds |
| Healthy | The application meets the defined health conditions | Health status, dependency state, error/latency signals |
| Functionally correct | Business journeys and results work properly | Smoke test, synthetic transaction, data verification |

For example, an API may create a PID and bind port 8080 immediately on startup. Only afterward does the application begin creating the database connection pool. If the load balancer routes traffic as soon as the port opens, the first requests may fail because the database is not ready yet. Process started only proves the process exists; it does not prove the application is ready.

Another situation is an application operating stably from a technical perspective but returning wrong business results. The health endpoint may return HTTP 200, while the fee calculation rule is using the wrong configuration. In that case, technical health checks are not sufficient to confirm product correctness.

## 2. Startup sequence and readiness timing

The startup sequence is the series of steps an application executes before accepting work. A common sequence:

1. Read launch parameters and determine the environment.
2. Load configuration files, environment variables, and secret references.
3. Validate configuration, data types, and required values.
4. Initialize logger, telemetry, and internal components.
5. Create connection pools or clients for the database, cache, and broker.
6. Load metadata, schema version, or required cache.
7. Register endpoints, consumers, or service discovery.
8. Mark the application ready to accept work.

Not every application needs all steps or in the same order. For example, an API may serve independent read endpoints while an optional dependency is not ready yet. A worker consuming a queue needs the broker to be operational before it can accept work. Therefore, readiness must accurately reflect the capabilities that the instance needs to provide.

### Synchronous and asynchronous initialization

Some components are initialized synchronously during start. Others run in the background and continue completing after the HTTP server has started listening. If the application reports ready too early, traffic may arrive before essential components are ready.

The readiness transition point needs to be clearly defined. For example:

- An API is only ready when configuration is valid, routes are registered, and required dependencies are usable.
- A worker is only ready when it has authenticated with the broker, registered its consumer, and can receive messages.
- A scheduler is only ready when it has loaded the schedule and has a mechanism to avoid duplicate execution across multiple instances.
- A batch job does not necessarily need a readiness endpoint; job status, exit code, and processing progress can be used instead.

Avoid using fixed sleep durations such as `sleep 30` to assume the application has finished initializing. Startup time varies with load, environment, and dependency state. Real readiness signals are more reliable than a guessed wait duration.

## 3. Three common probe types

Orchestration and monitoring platforms commonly use three types of probes to evaluate the application lifecycle: startup, readiness, and liveness. Names and configuration mechanisms differ by platform, but the fundamental goals are similar.

### Startup probe — checking initialization

A startup probe determines whether the application has completed its initial initialization process. It is useful for slow-starting applications that need minor migrations, cache loading, or model loading.

When the startup probe has not yet succeeded, the platform can delay executing liveness and readiness probes according to its mechanism. This avoids marking a normally starting application as failed too early.

A startup probe should have thresholds and timing sufficient for valid startup cases, yet not so long as to hide a hung startup. If initialization fails, logs need to indicate which step did not complete.

### Readiness probe — checking ability to accept work

A readiness probe answers the question: should this instance receive new traffic or work right now?

An instance may be not ready while starting up, draining to stop, losing a required dependency, or overloaded per policy. When readiness fails, the load balancer or orchestrator can stop sending new work to that instance, while the process continues running to recover.

Readiness does not necessarily require all optional dependencies to be working. Identify which dependencies are actually needed for the type of work the instance accepts. If an auxiliary service does not affect certain endpoints, readiness can be evaluated by serving capability rather than making the entire application unavailable due to a non-essential dependency.

### Liveness probe — checking whether the process needs to be restarted

A liveness probe determines whether the application is still operating internally or has entered an unrecoverable state, such as a deadlock or hung event loop. If liveness fails consecutively according to policy, the platform can restart the container or process.

Liveness should check meaningful internal signals. It should not depend directly on the database, payment gateway, or external services if an outage in those dependencies does not mean the process is dead. If the database temporarily loses connection and all replicas fail liveness, the orchestrator may restart them all simultaneously and worsen the incident.

### Comparing the three probes

| Probe | Question | Failure typically leads to |
|---|---|---|
| Startup | Has the application finished initializing? | Continue waiting or restart per policy |
| Readiness | Should the instance accept new work? | Stop routing new traffic/work to the instance |
| Liveness | Is the process still operating internally and able to self-recover? | Restart the instance/process per policy |

The three probes serve different decisions. Do not use a single shared endpoint with the same logic for all three if the consequences of failure differ.

## 4. Designing meaningful health endpoints

A web application typically exposes endpoints for health checks, such as:

- `/health/live`: checks internal state required to keep running.
- `/health/ready`: checks ability to accept requests or traffic.
- `/health/startup`: indicates initialization has completed.

These are illustrative names; frameworks or platforms may prescribe different names. Endpoints should be lightweight, have bounded response times, and not generate significant load on dependencies.

Example readiness response:

~~~json
{
  "status": "ready",
  "checks": {
    "configuration": "ok",
    "database": "ok",
    "message_broker": "ok"
  },
  "application_version": "4.8.0"
}
~~~

The example above only illustrates structure. In a real environment, return only non-sensitive fields and do not expose internal hostnames, connection strings, tokens, queries, stack traces, or secrets. Detailed administrative endpoints must require authentication and restrict access.

### Status codes and meaning

For HTTP health endpoints, the following can be used:

- HTTP 200 when the corresponding state passes.
- HTTP 503 when the instance is not ready or the checked health state fails.
- Other codes per clear conventions of the platform and checking client.

What matters is that the probe interprets the response properly. An endpoint returning HTTP 200 for every situation will not help detect failures. Conversely, an endpoint returning an error due to a non-essential dependency can remove an instance from traffic even when it can still serve most functions.

Do not use real business endpoints as a liveness probe. A payment test request could create a transaction, send a message, or write data. Health checks should have zero side effects or be clearly isolated.

## 5. Checking dependencies at the right level

Applications often depend on databases, caches, brokers, object storage, DNS, or external APIs. Checking dependencies needs to distinguish between connectivity, usability, and business completion capability.

Dependencies can be categorized into:

- **Required for initialization:** without this dependency, the application cannot establish a valid initial state.
- **Required to accept a type of work:** for example, a worker needs the broker before receiving messages.
- **Important but degradable:** the application still serves partial functionality when a cache or auxiliary service temporarily fails.
- **Optional:** an integration that does not affect core serving capability.

Health checks need short timeouts and frequency limits. Do not run heavy queries or scan entire datasets on every probe. If many replicas check a dependency at high frequency, health checks can add extra load right when the system is experiencing an incident.

Some appropriate checks:

| Dependency | Lightweight check | Considerations |
|---|---|---|
| Database | Open/check connection or simple query with timeout | Do not run large table scan queries |
| Message broker | Check connection and session state | Do not send test messages into business queues on every probe |
| Cache | Check simple operation or client state | Cache may not be required for every request |
| Object storage | Check credentials and access to a test bucket | Avoid continuously creating/deleting objects |
| External API | Check via a separate mechanism or controlled synthetic monitor | External failures should not fail the application's liveness |

When a dependency is unavailable, the application can retry with backoff, limit concurrency, use a circuit breaker, or switch to degraded mode. Readiness should reflect serving capability per policy; liveness should not force restarts just because an external dependency is having an outage.

## 6. Applying health checks in orchestration systems

Platforms can perform health checks at multiple layers:

- **Process supervisor or service manager:** monitors the process and service status.
- **Container runtime:** monitors container health checks.
- **Orchestrator:** uses startup, readiness, and liveness probes to decide workload lifecycle and traffic distribution.
- **Load balancer or ingress:** checks whether backends are accepting requests.
- **Monitoring system:** collects health status and raises alerts for the operations team.

These layers may use different endpoints or signals. Avoid letting them contradict each other. For example, the orchestrator has marked a Pod NotReady while an external load balancer still sends traffic because its own health check has not updated; or the service manager reports Running while the application has not completed initialization.

In Kubernetes, `startupProbe`, `readinessProbe`, and `livenessProbe` are configured separately on the container. Readiness affects whether the Pod is included in Service endpoints; liveness can lead to container restarts when failing up to threshold; startup probe protects slow-starting applications from being checked by liveness too early. Choose `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`, and `successThreshold` based on actual startup time, load, and recovery behavior.

Illustrative configuration example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /health/live
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

This is an illustrative configuration, not a universal threshold for all workloads. For workers without an HTTP server, exec probes or another suitable mechanism can be used. Verify that the probe command produces no side effects and has a short execution time.

## 7. Orderly shutdown and draining state

Health is not only important at startup. When deploying a new version, old instances need to stop accepting new work and finish in-flight work before stopping.

An orderly shutdown procedure typically includes:

1. Receive a stop signal or command from the service manager/orchestrator.
2. Transition readiness to not accepting new work.
3. Remove the instance from the load balancer or service discovery per the platform's mechanism.
4. Wait for in-flight requests to complete within a time limit.
5. Stop accepting new messages and process/acknowledge work with safe semantics.
6. Close connection pools, sockets, threads, and resources.
7. Terminate the process before the shutdown timeout expires.

The draining duration must coordinate with load balancer deregistration time, termination grace period, and application timeouts. If the service manager sends kill too early, in-flight requests or messages may be cut off. If it waits indefinitely, the rollout may hang.

For message-processing workers, determine during shutdown whether in-flight messages will be completed, nacked/requeued, or checkpointed. Handlers should be idempotent if messages may be redelivered. For HTTP APIs, support connection draining and avoid accepting new requests after readiness has switched to false.

## 8. Observing health with logs, metrics, and traces

Health endpoints are instantaneous signals; they do not replace continuous observation. To understand why an application is unhealthy or why users encounter errors, combine three telemetry sources:

- **Logs:** record events, errors, startup steps, shutdown, and state transitions. Should include timestamp, severity, service name, version, and correlation ID.
- **Metrics:** measure values over time such as startup duration, readiness transitions, restart count, request rate, error rate, latency, queue lag, and dependency failures.
- **Traces:** connect operations across multiple services to pinpoint which step in a request or workflow is slow or failing.

Some useful metrics:

| Metric | Meaning | Signal to investigate |
|---|---|---|
| Startup duration | Time from start to ready | Unusual increase or exceeding timeout |
| Readiness state / transitions | State and number of ready/not-ready transitions | Continuous state flapping |
| Restart count | Number of process/container restarts | Rapid increase or restart loop |
| Liveness failures | Number of failed liveness probes | Possibly deadlock or poorly designed probe |
| Dependency error rate | Connection errors to database, broker, cache | Dependency degradation or misconfiguration |
| Request error rate | Proportion of failed requests | Application not processing properly |
| p95/p99 latency | Latency at high percentiles | Resource bottleneck or slow dependency |
| Queue lag | Message processing delay | Worker not keeping up with workload |

Do not label metrics with high-cardinality values such as user ID, request ID, or order ID. Those data belong in controlled logs or traces. Health telemetry must also avoid containing secrets and personal data.

## 9. Multi-layer post-deployment verification

After the service manager or orchestrator reports the application is running, verify from the process up to business outcomes.

| Layer | What to verify | Example |
|---|---|---|
| Process | Correct process, no continuous crashes/restarts | PID, restart count, exit code |
| Startup | Initialization complete | Startup state, logs, startup probe |
| Readiness | Instance can accept work | Ready replicas, backend health |
| Dependency | Required dependencies usable | DB connection, broker session |
| Application | Endpoints and workers process properly | Smoke test, synthetic request |
| Business | Final outcome is correct | Create test order, reconcile status and amount |

Smoke tests should go through a realistic path close to users: DNS, TLS, ingress, authentication, API, and dependencies. Only calling localhost inside the container may miss routing, certificate, or load balancer errors.

For an API, test a representative request and verify both the response and related data state. For a worker, send a test message to a dedicated channel or isolated environment and verify the processing result. For a scheduler, verify the job is registered and runs on a test schedule as expected.

Synthetic tests must be distinguished from real transactions. Synthetic tests must use isolated accounts, data, and endpoints so they do not create unintended impact on customers or providers.

## 10. Common mistakes when designing and reading health checks

| Symptom | Possible cause | What to check |
|---|---|---|
| Process Running but requests fail | Application not yet initialized or not ready | Check startup sequence and readiness |
| Container repeatedly restarts when database loses connection | Liveness depends directly on the database | Decouple liveness from dependency checks; review retry and circuit breaker |
| Instance never becomes Ready | Readiness requires an optional dependency or timeout is too short | Identify required dependencies and measure initialization time |
| Health endpoint returns 200 but business logic fails | Probe only checks process or a trivial route | Add smoke tests and business outcome verification |
| Rollout hangs when stopping instances | Shutdown does not drain or timeout is too short | Check signal handling, in-flight requests, and grace period |
| Health checks overload the database | Probe runs heavy queries or frequency is too high | Use lightweight checks, appropriate timeout, and period |
| Worker Ready but not processing messages | Probe only checks process, not consumer state | Verify broker session, subscription, and queue lag |
| Only some replicas are unhealthy | Different config, dependency, or resources | Compare version, config revision, placement, and logs |

When investigating, inspect the timeline: process start time, readiness transition time, first dependency error, restart time, and when traffic began arriving. This sequence helps distinguish startup failures, probe failures, and failures arising after receiving load.

## 11. Pre-release startup and health checklist

Before allowing a version to receive traffic, confirm:

- [ ] Startup sequence and required dependencies are defined.
- [ ] Configuration is validated before the application reports ready.
- [ ] Process started, initialized, and ready have clearly distinct signals.
- [ ] Startup probe has timing and thresholds suited to the application.
- [ ] Readiness only reflects actual ability to accept work.
- [ ] Liveness checks internal state and does not restart solely due to temporary external dependency errors.
- [ ] Health endpoints are lightweight, have timeouts, create no side effects, and expose no sensitive information.
- [ ] Workers, schedulers, and batch jobs have verification methods suited to their workload type.
- [ ] Shutdown sets readiness to false, drains work, and closes resources in an orderly manner.
- [ ] Timeouts of the application, load balancer, and orchestrator are coordinated.
- [ ] Logs, metrics, traces, and alerts for startup, probes, restarts, and dependencies are ready.
- [ ] Smoke tests through the realistic path verify critical endpoints and journeys.
- [ ] Representative business outcomes are verified after deployment.

An existing process only proves the operating system launched the program. An application should only receive traffic once initialized and ready; liveness helps detect internal states needing recovery; business checks confirm users receive correct results. Combining these signals helps teams orchestrate rollouts accurately, avoid unnecessary restarts, and catch early failures that the Running status cannot reflect.
