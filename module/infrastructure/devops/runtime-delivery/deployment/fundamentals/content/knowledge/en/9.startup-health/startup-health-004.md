# Startup and Health

## Designing Health Checks by Purpose

A health check is a repeatable test to determine whether a process or instance satisfies a specific operational purpose. An application may already be running yet not finished initializing; it may be initialized yet not ready to accept requests; or it may be serving normally even though an optional service temporarily fails. Therefore, a single check should not be used to represent every state.

Good health check design starts with the question: what decision must the system make based on the check result? Should the orchestrator restart the process, should the load balancer send traffic to the instance, or does the operations team simply need to know a dependency is degraded? Each decision requires its own signal with appropriate success criteria, thresholds, and actions.

In module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, health checks are the mechanism for verifying the startup state and serving capability of a new version before, during, and after rollout. These signals help the orchestrator manage instance lifecycles, route traffic, and detect failures early without causing restart loops or unintended traffic drops.

### 1. Define the purpose before choosing the check

A health check is only useful when its outcome leads to a clear action. Distinguish at least four purposes:

- **Startup check:** has the application completed the necessary initialization steps and can it transition to the serving phase?
- **Liveness check:** is the process still active and able to continue running, or is it hung or in an unrecoverable state?
- **Readiness check:** can the instance safely receive and process new requests at this time?
- **Dependency health check:** what state are the database, broker, cache, API, or auxiliary services in?

Startup, liveness, and readiness checks are typically used by the orchestrator to control workload lifecycles. Dependency health provides diagnostic information and can serve as an input to readiness when that dependency truly determines serving capability.

| Purpose | Question | What to do on failure? |
|---|---|---|
| Startup | Has the application finished initializing? | Continue waiting within limits; if exceeded, treat startup as failed and handle per policy |
| Liveness | Is the process still capable of operating? | Restart the instance if the failure persists and a restart has a chance to recover |
| Readiness | Should the instance accept new requests? | Stop sending new traffic to the instance until it becomes ready again |
| Dependency health | Are dependent services responding properly? | Alert, record degraded status, or apply fallback behavior as designed |

Do not let a single endpoint return a generic "healthy" and use that same result for every decision. A process can be alive yet not ready; an instance can be unready because it is loading cache without needing a restart; a database can be failing while the application process continues operating normally.

### 2. Startup check: distinguishing slow startup from a failed process

Some applications need significant time to initialize: loading configuration, loading models, opening connections, building caches, checking schemas, registering services, or warming up. If liveness starts checking too early, the orchestrator may conclude the application is hung and repeatedly restart it before it has a chance to finish.

The startup check answers whether the application has passed the necessary initialization phase. In Kubernetes, `startupProbe` allows allocating a dedicated startup window; liveness and readiness probes are not executed until the startup probe succeeds.

A startup check should verify truly essential initialization conditions, for example:

- Mandatory configuration has been read and validated.
- Runtime and required modules have been loaded.
- Schema or data version meets defined compatibility conditions.
- Primary listener has been created.
- Mandatory resources have been initialized.
- The application is ready to transition to readiness checking.

Do not make the startup check wait for all background tasks or optional dependencies. If a warm-up task does not affect serving capability, let it run in the background and expose a separate state. If the database must be reachable for the application to operate, startup can verify connection initialization; however, set clear timeouts and limits so a dependency outage does not make the application start indefinitely.

A startup check is not a fixed timer. It must reflect completed initialization conditions. A fast-starting application can pass immediately; a slow-starting application can remain in a starting state within the allowed window.

### 3. Liveness check: restart only when the process cannot self-recover

A liveness check determines whether the process is still operating in a way that allows it to keep serving. The goal is to detect hangs, deadlocks, locked event loops, or internal failures preventing the application from making progress.

A good liveness check is typically:

- Very lightweight and fast-running.
- Checks internal process state or event loop progress.
- Does not call chains of external dependencies.
- Does not run heavy queries or operations with side effects.
- Only fails when restarting is genuinely a reasonable recovery measure.

For example, a `/health/live` endpoint can return success when the HTTP process still handles check requests and the main loop is not stuck. If the application has an internal watchdog, the endpoint can confirm the watchdog is still receiving heartbeats.

Do not let liveness depend directly on the database, Redis, or external APIs. If the database has an outage, every application instance could fail liveness simultaneously and restart. That does not fix the database and loses connections, local caches, or in-progress recovery. When the dependency comes back, a wave of simultaneous restarts can create a spike in connection load.

If the process is still operating yet cannot serve because a dependency failed, readiness should reflect that. Liveness should fail only when the process itself is stuck or in a state unrecoverable via bounded waiting or retries.

### 4. Readiness check: deciding whether an instance receives traffic

A readiness check answers whether an instance can accept new requests and process them according to the service contract. Results are typically used by a load balancer or orchestrator to add or remove the instance from the traffic-receiving endpoint set.

Readiness may check:

- The application has completed startup.
- Listeners and routers are ready.
- Mandatory configuration is valid.
- Core dependencies are reachable if without them the application cannot serve.
- Connection pools or critical resources are ready.
- The instance is not in shutdown, draining, or maintenance mode.
- Schema and protocol versions are compatible with current request flows.

When readiness fails, the standard action is to stop sending new requests to the instance, not to restart it. When conditions recover, the instance can return to receiving traffic. This is the key difference from liveness.

Readiness should reflect the serving capability of the instance, not the overall health of every system in the organization. If an optional analytics or email service temporarily fails while the API can still process core transactions, readiness does not necessarily have to fail. The application can record a separate degraded state and queue secondary tasks for later processing.

Conversely, if the primary database is unreachable and the API cannot complete any core operations, the instance may be unready. Consider how shared dependency outages are handled: if all instances fail readiness together, traffic may stop completely. This may be the right behavior when safe serving is impossible, but it must be intentional and paired with dependency-level alerting.

### 5. Dependency health: observing each dependent service separately

Dependency health provides the status of each dependency so the operations team knows where a failure lies. An aggregated endpoint can return the status of the database, cache, broker, and external APIs, yet it should not be assumed by default that all those statuses determine liveness or readiness.

Example internal report:

~~~json
{
  "status": "degraded",
  "dependencies": {
    "database": "healthy",
    "cache": "healthy",
    "message_broker": "unavailable",
    "payment_api": "healthy"
  }
}
~~~

This data is illustrative; real endpoints should avoid returning internal hostnames, credentials, queries, stack traces, or information that could aid an attack. Only status and general error codes may be shown to authorized viewers.

Dependency checks should have timeouts, rate limits, and avoid generating significant load. If every instance calls a dependency's health endpoint every second, the checking system itself can overload the dependency during an outage. Short caching, jitter, circuit breakers, and a centralized probe can be used to gather status.

If dependency health is used as an input to readiness, include only dependencies mandatory for serving capability in the calculation. For optional dependencies, recording degraded status and alerting separately is usually more appropriate.

### 6. Choosing the right probe type

Orchestrators typically support several ways to execute health checks. Each type has a different verification scope:

| Probe type | How it checks | What it can confirm | Limitations |
|---|---|---|---|
| HTTP/HTTPS | Sends request to endpoint and reads status code | App handles HTTP requests, endpoint can check internal state | Too shallow or too heavy endpoints both cause misleading results |
| TCP socket | Attempts to open connection to port | A process is listening on the port | Does not prove the app handles requests, TLS, or authentication |
| Exec/command | Runs command inside container/host | Specific filesystem condition or process state | Consumes resources, depends on commands and environment; easy to check the wrong process |
| gRPC health | Calls gRPC health checking protocol | Service reports status per gRPC health standard | Requires service to implement health protocol and matching probe config |

**HTTP probes** fit web apps and APIs. The endpoint must return a status code defined by the platform as success (typically 2xx; some platforms also accept 3xx); other codes are considered failures per probe rules. With HTTPS, verify certificate configuration and platform probe behavior. Endpoints should not perform heavy work or query large datasets.

**TCP probes** are useful when an application has no HTTP endpoint, such as a broker or pure TCP service. However, an open port only proves a socket is listening; the process might still fail to handle the protocol or authenticate.

**Exec probes** can check pid files, sockets, worker status, or an internal health command. Ensure the command finishes quickly, has clear exit codes, and creates no side effects. A complex shell script may fail due to missing binaries in minimal images, filesystem permissions, or environment differences.

**gRPC health checks** suit gRPC services implementing the health checking protocol. Status can be reported for the entire server or individual services. Distinguish a live server process from a specific service being ready.

Choose the smallest check that sufficiently proves the required condition. Do not use a TCP probe in place of functional verification if the decision requires knowing whether the instance can process real requests.

### 7. Designing clear and safe health endpoints

If the application provides HTTP endpoints, separate them by purpose instead of using a single shared endpoint:

| Example endpoint | Purpose | What should be checked |
|---|---|---|
| `/health/startup` | Confirm initialization completion | Mandatory config, modules, and initialized resources |
| `/health/live` | Confirm process is still operating | Event loop, watchdog, or minimal internal state |
| `/health/ready` | Confirm ability to accept traffic | Listener, shutdown state, and core dependencies |
| `/health/dependencies` | Diagnose dependencies | Individual status of database, cache, broker, and APIs |

Endpoint names are illustrative conventions; other names can be chosen as long as semantics are consistent and probe configurations point to the right places.

A health endpoint should:

- Respond quickly with a low timeout.
- Never create business data or send real messages.
- Never return secrets, tokens, connection strings, stack traces, or sensitive internal details.
- Not require broad administrative privileges to invoke.
- Be reachable from probes or load balancers per defined network policy.
- Have a stable format for automation to parse.
- Not expose version or configuration information if public endpoints do not need to provide it.

Detailed internal endpoints can require authentication or be exposed only on administrative networks. Public endpoints should return minimal information. Do not use a public endpoint to list all internal dependencies and configuration.

### 8. Setting probe period, timeout, and thresholds

A correct check with poorly chosen timing configuration can still cause erroneous restarts or traffic removal. Important parameters include:

- **Initial delay:** wait duration before the first probe, if the platform uses this parameter.
- **Period:** interval between checks.
- **Timeout:** maximum wait duration for a single check.
- **Failure threshold:** consecutive failures before concluding a check fails.
- **Success threshold:** consecutive successes needed to restore status, if supported by the platform.
- **Startup budget:** total duration startup probes are allowed to fail before treating startup as unsuccessful.

Conceptual configuration example for an HTTP application:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36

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
  successThreshold: 2
~~~

This is a Kubernetes example illustrating separation of concerns; actual values must be based on the application's startup time, latency, and SLOs. With the startup probe above, failure threshold and period give a wait window of roughly three minutes, plus timeouts and actual scheduling timing. Do not copy these numbers verbatim for every workload.

When setting parameters:

1. Measure normal startup duration and worst-case valid conditions.
2. Choose a timeout larger than the normal latency of the probe endpoint itself, yet low enough to detect hangs.
3. Choose a period that detects fast enough without generating unnecessary load.
4. Use a failure threshold to avoid a single brief glitch causing an immediate state change.
5. Choose an appropriate success threshold so instances do not flap continuously between ready and not ready.
6. Verify whether total detection and action time aligns with recovery goals.

A probe running too frequently can create load on the application and dependencies. A probe running too infrequently can slow failure detection. Too low a timeout causes false positives under load; too high a timeout prolongs failure detection. Measure in practice and tune based on operational data.

### 9. Avoiding false positives and false negatives

**False positives** happen when a probe reports failure even though the application can still serve. Causes can include too short a timeout, endpoints depending on an optional service, probe contention under load, or overly complex checks.

**False negatives** happen when a probe reports success even though the application actually cannot serve. For example, an endpoint only checks that the HTTP process is alive while business requests cannot connect to the database; or the TCP port is open while the request-processing worker is hung.

To reduce both types:

- Align each probe with its purpose and check only relevant conditions.
- Benchmark probe endpoints under representative load.
- Do not use liveness to check external dependencies.
- Use readiness to check truly essential serving conditions.
- Add business smoke tests in the pipeline or post-rollout instead of stuffing everything into high-frequency probes.
- Monitor probe failure counts, response times, and restart/endpoint-removal counts.
- Test dependency outage, slow startup, and shutdown scenarios in testing.

Health checks are operational signals, not replacements for monitoring, alerting, or synthetic tests. An endpoint can continually return success while p99 latency spikes or business transaction rates drop. Combine health checks with metrics and user-perspective verification.

### 10. Integrating health checks with rollout and traffic management

In rolling updates, the orchestrator typically waits for new instances to reach readiness before continuing to replace old instances. If readiness is properly designed, traffic is only routed to the new version after it is ready.

In blue-green or canary, readiness helps confirm new instances can serve; metrics and smoke tests help verify quality under real traffic. Do not treat passing readiness as sufficient to ramp traffic to 100%. Readiness primarily indicates an instance can accept requests; it does not prove all business flows and performance meet SLOs.

A deployment flow may include:

1. Create new instances.
2. Wait for startup probe to succeed.
3. Wait for readiness probe to pass consecutively up to threshold.
4. Send a portion of traffic or run controlled smoke tests.
5. Monitor errors, latency, saturation, and business metrics.
6. Increase traffic if thresholds are met; halt or shift traffic back to the stable version if not.
7. When stopping or replacing old instances, transition to draining state and stop accepting new requests.

During shutdown, the application should fail readiness before or concurrently with draining so the load balancer stops sending new requests. Then, the process finishes in-flight requests within the allowed limit, closes connections, and stops workers safely. If liveness continues running during shutdown, configure it so an orderly shutdown is not mistaken for a failure requiring a restart.

### 11. Design example for orders-api

Suppose `orders-api` needs about 45 seconds to load configuration, initialize connection pools, and register routes. The application uses PostgreSQL to store orders, Redis for caching, and an optional email service.

**Startup:** endpoint `/health/startup` returns success only after mandatory configuration is valid, routes are registered, and the connection pool has finished initializing. If startup exceeds the allocated budget, the orchestrator marks startup failed so the team investigates logs.

**Liveness:** endpoint `/health/live` confirms the event loop and main process are still responsive. It does not call PostgreSQL, Redis, or the email service. If the database loses connection, liveness can still pass to avoid mass restarts.

**Readiness:** endpoint `/health/ready` confirms the application has finished initializing, is not shutting down, and can reach the database via the established pool. Redis can be treated as optional if the application still serves when cache is unavailable. The email service does not fail readiness because email tasks can be queued.

**Dependency health:** an internal endpoint or dedicated metrics record PostgreSQL, Redis, and the email service. When Redis fails, status can be degraded and an alert raised; when PostgreSQL fails, readiness fails because order-write flows cannot be served safely.

After new instances pass startup and readiness, the rollout begins shifting traffic. The team continues tracking database error rates, latency, and order creation success rates. If readiness passes yet transactions still fail due to a schema change, smoke tests or business metrics will catch the issue and the rollout can pause.

### 12. States in the instance lifecycle

An instance can transition through multiple states. Separating states clearly prevents misinterpreting probe results:

| State | Meaning | Platform action |
|---|---|---|
| Pending/Creating | Resources are being created | Do not send traffic yet |
| Starting | Process is running but startup is incomplete | Wait for startup probe within budget |
| Running, not ready | Process is running but not eligible to serve | Exclude from traffic-receiving endpoints |
| Ready | Initialized and able to accept requests | Eligible to be included in load balancing |
| Unready/Degraded | Unable to serve part or all functionality per policy | Stop or restrict traffic; raise alert |
| Terminating/Draining | Leaving the serving instance pool | Stop accepting new requests, finish current requests |
| Failed | Startup or liveness failed past threshold | Restart or replace instance per policy |

Specific state names vary across Kubernetes, PaaS, and load balancers. The table describes a conceptual lifecycle so teams design consistent application behavior and routing decisions.

### 13. Observing and maintaining health checks

After deployment, monitor the health checks themselves as an operational component:

- Startup success rate and startup duration distribution.
- Readiness failure rate by instance, revision, and dependency.
- Liveness failure count and restarts over time windows.
- Probe endpoint latency and timeout counts.
- Ratio of ready instances to total desired instances.
- Time from deploy to instance ready.
- Frequency of traffic removal from instances and recovery times.
- Correlation between probe failures, business errors, and dependency health.

If a release doubles startup time, that can signal a new dependency or heavy initialization step. If readiness flaps under high load, the endpoint may be contending for resources with business requests or have too low a timeout. If liveness fails at the same time as a database outage, the probe may be wrongly coupled to the database.

When changing runtimes, frameworks, network configurations, or dependency management, review the probes. An old endpoint may no longer reflect application state after an architecture change.

### 14. Common mistakes

**Sharing one endpoint for startup, liveness, and readiness.** A single signal cannot accurately express three distinct decisions. Separate endpoints or at least separate logic by purpose.

**Checking the database in liveness.** Database failures can make all instances restart continuously. Liveness should check process progress; readiness evaluates dependencies mandatory for serving capability.

**Using a TCP probe and treating it as proof the app is healthy.** An open port does not prove TLS, authentication, protocol, or business logic works. Choose HTTP, gRPC, or smoke tests matching the purpose.

**Overly strict readiness.** Putting every optional service into readiness can remove all instances when a secondary feature fails. Distinguish hard dependencies from soft dependencies.

**Overly shallow readiness.** Checking only the listener can miss that the application lacks database access permissions or has not loaded configuration. Check conditions that truly determine serving capability.

**Probes that are too heavy or run too often.** Large queries, calling many APIs, or scanning all dependencies on every probe creates load and destabilizes results. Use lightweight checks, reasonable caching, and deep checks on a schedule or via synthetic tests.

**Not budgeting for startup.** Liveness starting too early causes slow-starting applications to restart continuously. Use a startup probe or configure an appropriate grace period.

**No shutdown and draining design.** Instances are stopped while requests are still in flight, causing partial failures during rollouts. Set readiness to false, stop accepting new requests, and finish current requests within bounds.

**Treating health checks as complete monitoring.** Passing probes do not guarantee latency, throughput, or business outcomes meet requirements. Combine metrics, logs, traces, and smoke tests.

### 15. Health check design checklist

Before deploying probes to production, teams should confirm:

- [ ] Each health check ties to a specific decision: startup, restart, routing, or diagnostics.
- [ ] Startup check reflects initialization conditions and has a clear time budget.
- [ ] Liveness detects only unrecoverable process states.
- [ ] Liveness does not depend directly on databases or external services.
- [ ] Readiness checks conditions genuinely needed to accept new requests.
- [ ] Optional dependencies have separate degraded status and do not automatically make the whole instance unready.
- [ ] Probe type—HTTP, TCP, exec, or gRPC—fits the protocol and purpose.
- [ ] Endpoints are fast, stable, side-effect free, and do not expose sensitive information.
- [ ] Period, timeout, failure threshold, and success threshold are chosen based on measured data.
- [ ] Probes are tested under slow startup, dependency outages, high load, and shutdown.
- [ ] Readiness is integrated with load balancers/rollouts; liveness is integrated with restart policies.
- [ ] The application supports draining and graceful shutdown.
- [ ] Metrics exist for probe latency, failures, restarts, and time to ready state.
- [ ] Smoke tests and business metrics supplement health checks across rollout stages.

### Conclusion

Purpose-driven health check design enables the platform to take the right action for each application state. Startup confirms initialization is complete; liveness signals a process needs recovery via restart; readiness decides whether an instance accepts new traffic; dependency health aids diagnosing auxiliary services. When the right probe type is chosen, timeouts and thresholds are data-driven, mandatory dependencies are separated from optional ones, and health checks are paired with rollouts and monitoring, teams can detect errors early without causing unnecessary restarts or traffic disruptions.
