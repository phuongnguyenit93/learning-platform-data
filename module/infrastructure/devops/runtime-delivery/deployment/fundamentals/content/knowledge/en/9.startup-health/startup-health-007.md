# Unready Dependencies and Bounded Waiting or Retries

An application may be started with the right command and still be unable to serve requests. A newly started API may need to connect to a database, wait for a message broker, fetch configuration from a secret manager, or verify an internal service. If dependencies are not ready, the application can fail to start, return errors to users, or repeatedly be restarted by the platform.

In the deployment lifecycle of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, how an application handles dependencies at startup and during runtime must be explicitly designed. The application should distinguish transient errors from configuration errors, wait within a bounded period, retry with increasing intervals, and accept traffic only when eligible to serve. This policy keeps rollouts stable when databases, DNS, or auxiliary services start slowly, while avoiding adding extra load during system incidents.

## 1. A running process does not mean the application is ready

When a container or process appears, the platform only knows the program has started executing. The application may still be:

- Reading and validating configuration.
- Fetching certificates or secrets from a secret manager.
- Resolving DNS and establishing network connections.
- Opening a connection pool to the database.
- Authenticating with a message broker or external service.
- Loading caches, models, or seed data.
- Running migrations or checking schema compatibility.
- Registering with service discovery or an orchestration system.

If the load balancer sends requests as soon as the socket opens, users can encounter errors while the application has not finished initializing. Conversely, if the application waits on a non-essential dependency, the entire service can be delayed even though core functionality works.

Therefore, distinguish:

| State | Meaning | Example |
|---|---|---|
| Process started | Process has been created and is executing | Container in running state |
| Startup completed | Mandatory initialization steps have finished | Valid config, listener and internal components initialized |
| Ready | Instance can accept the traffic routed to it | Essential database connection is operational |
| Healthy | Process is operating per health check criteria | Event loop not hung, process responds to probes |

State names can vary across platforms. What matters is not substituting process started for application readiness.

## 2. Listing and classifying dependencies

Before deciding to wait or retry, teams must identify what components the application depends on and how critical each dependency is.

**Critical dependency:** a component without which the application cannot perform its committed functions. For example, an ordering service needs a database to save orders; an authentication API needs an identity verification system.

**Optional dependency:** a component that can be temporarily unavailable while the application still provides core functionality. For example, a product recommendation service can be temporarily turned off while users still browse and place orders; a system can buffer logs locally when an analytics service is not ready, if designed to allow it.

A dependency table should record:

| Component | Criticality | Readiness condition | Behavior when unready |
|---|---|---|---|
| Orders database | Mandatory | Connection and test query succeed | Do not receive traffic; attempt bounded connections |
| Message broker | Mandatory for worker | Authentication and channel open succeed | Worker does not accept jobs; keep waiting within deadline |
| Recommendation service | Optional | Endpoint responds within limits | Disable recommendations or use fallback |
| Telemetry collector | Usually degradable | Can transmit observability data | Buffer or drop telemetry per policy, do not block business flows unnecessarily |

Classification must be based on the service contract. If a dependency is treated as optional while the application actually cannot complete transactions without it, readiness and fallback behavior are misdesigned.

## 3. Understanding "unready" states

A failed connection does not always share the same cause. Teams must classify errors to choose the right action.

- **Component not yet started:** database or broker is still starting, port not listening yet.
- **Transient network disruption:** route, DNS resolver, or connectivity temporarily disrupted.
- **Overload:** service responds yet rejects requests or processes too slowly.
- **Resource exhaustion:** out of connections, quota, workers, or file descriptors.
- **Misconfiguration:** wrong hostname, port, database name, or secret reference.
- **Invalid permissions:** expired credentials, missing permissions, or revoked access.
- **Incompatibility:** incompatible protocol, schema, or API version.
- **Permanent error:** invalid certificate, invalid arguments, or non-existent target resource.

Some errors can be transient in one system yet signal misconfiguration in another. For instance, connection refused in the first few seconds can mean the database has not opened its port; if it persists because the hostname points to the wrong host, infinite retrying only delays error detection. Policies must rely on error type, dependency state, and deadlines.

## 4. Conditional waiting instead of a fixed sleep interval

A simple yet unreliable approach is letting the application sleep for a fixed duration before connecting to dependencies. For example, waiting 30 seconds does not guarantee the database will be ready after 30 seconds. If the database starts in 5 seconds, the application is delayed needlessly; if the database takes 60 seconds, the application still fails.

Instead, the application should poll readiness conditions periodically:

1. Perform a lightweight, time-bounded check.
2. If successful, move to the next initialization step.
3. If a recoverable error occurs, wait per policy and retry.
4. If an unrecoverable error occurs, stop startup and report the cause.
5. If the overall deadline expires, exit startup with an observable error state.

Waiting must have an overall time bound. An infinite loop can leave a deployment hanging for a long time without surfacing the cause; a fixed sleep interval fails to reflect the real state of the dependency.

Readiness checks must also be calibrated properly. A TCP ping only proves the port is open; it does not prove the account can authenticate or necessary queries can execute. Conversely, an overly heavy check query can place unnecessary load on the database. Choose a small check representing the minimum condition the application genuinely needs.

## 5. Designing bounded retries

Retrying means re-attempting an operation after a failure. Retries help when the cause is likely to resolve on its own, but are dangerous if applied to every error type or without bounds.

A retry policy should define at least:

- **Retryable errors:** which error types are permitted to retry.
- **Attempt timeout:** maximum time for a single attempt.
- **Maximum attempts:** maximum number of tries, if attempt-count limits are used.
- **Overall deadline:** total allowed wait time, including attempt durations and sleep intervals.
- **Backoff:** how pause intervals increase between attempts.
- **Jitter:** randomness added to pause intervals to spread load.
- **Cancellation:** stop condition when the process is canceled or deployment times out.
- **Failure action:** action when the retry budget is exhausted.

Bounding by total time is especially important. An operation can take much longer than expected if every attempt nearly hits its timeout. Limiting only attempt count without limiting total time can stretch startup for too long.

### Exponential backoff

Exponential backoff increases the wait interval after each failure. A basic formula is:

\[
t_n = \min(t_{\max}, t_0 \times 2^n)
\]

Where:

- \(t_0\) is the initial wait interval.
- \(n\) is the number of failed retries so far.
- \(t_{\max}\) is the maximum wait interval.

For example, if the initial interval is 1 second and the cap is 16 seconds, the wait schedule before jitter could be 1, 2, 4, 8, 16, 16 seconds. This lowers call frequency to a dependency while it has not yet recovered.

### Jitter

If hundreds of instances start simultaneously and all retry after exactly 1, 2, and 4 seconds, they can create synchronized waves of requests. This phenomenon is called retry synchronization or a thundering herd.

Jitter adds randomness to wait times. A common approach is full jitter:

\[
t_n = U(0,\min(t_{\max}, t_0 \times 2^n))
\]

Where \(U(0,x)\) picks a random value between 0 and \(x\). Instances therefore retry at staggered times, helping reduce load spikes on the dependency.

Backoff and jitter do not replace a deadline. Even as intervals grow, total waiting time must remain bounded.

## 6. Retry only recoverable errors

Retries only help if the cause can change over time. Teams should build an error classification table based on client libraries, protocols, and dependency contracts.

| Scenario | Typically appropriate action |
|---|---|
| Connection refused while database is starting | Bounded retry |
| Brief timeout from flaky network | Retry if operation is safe |
| HTTP 429 or 503 from auxiliary service | Honor `Retry-After` if present and within deadline |
| HTTP 401/403 from wrong credentials or missing permissions | Stop and report configuration or permission error |
| Unresolvable hostname due to misspelled name | Stop; if resolver reports a temporary failure, apply specific policy |
| Invalid or expired TLS certificate | Stop and require certificate fix |
| Incompatible schema | Stop and require compatibility handling |

Do not retry authentication errors indefinitely. Doing so can generate many failed requests, obscure secret errors, and slow detection of misconfiguration. Likewise, never automatically bypass TLS verification just to get a connection to succeed.

When a dependency returns wait guidance such as a `Retry-After` header, the client should consider that value while still obeying the application's own overall deadline and retry limits.

## 7. Distinguishing startup retries from business-path retries

Startup retries typically aim to wait for a dependency to begin operating. For example, an API waits for the database to open its port and accept connections before marking itself ready.

Business-path retries occur while the application is serving and a specific operation fails. For example, publishing a message to a broker or calling a payment service times out. The two cases need different policies:

- Startup retries can hold the instance unready and operate under a startup deadline.
- Request retries must factor in user-acceptable latency, request deadlines, and the risk of executing operations multiple times.
- Background job retries need a retry schedule, attempt limits, dead-lettering, or re-queue mechanisms.
- Retries when sending commands with side effects must guarantee idempotency or use an idempotency key.

A timed-out request does not prove the server-side operation did not happen. For example, a client sends an order creation request, the server records the order, and the response is lost. If the client resends without an idempotency key, the system may create two orders. Thus, retries must be designed alongside operation semantics.

## 8. Timeouts, deadlines, and retry budgets

Timeout limits how long a single operation may wait. Deadline is the final point in time by which the entire process must finish. Retry budget is the remaining time or attempt allowance permitted to be spent.

Suppose an application has 90 seconds to start:

- Reading configuration and validating secrets takes at most 10 seconds.
- Database connection has a 40-second deadline.
- Broker connection has a 25-second deadline.
- Internal initialization and service registration have at most 15 seconds.

This is an example time allocation. If steps run in parallel, the total deadline need not equal the sum of individual step times; if sequential, calculate the sum plus headroom. Crucially, sub-timeouts must not exceed the overall startup deadline.

When an attempt nears its timeout, cancel the request or close the pending connection if the library supports it. If only the caller stops waiting while the background operation continues, subsequent attempts can overlap and create multiple simultaneous connections.

Do not set timeouts so short that healthy systems fail over normal network fluctuations. Too long a timeout holds resources and slows recovery. Choose based on real latency, SLOs, dependency type, and allowed startup duration.

## 9. Limiting retries to prevent incident amplification

When a dependency is overloaded, continuous retries increase request volume to the very component having trouble. If multiple services retry simultaneously, load can propagate and cause cascading failures.

Limiting measures include:

- Exponential backoff and jitter.
- Overall deadline and maximum attempts.
- Limits on pending connections and concurrent retry attempts.
- Retry budgets by request ratio or time window.
- Circuit breakers when a dependency repeatedly fails during serving.
- Bulkheads to cap resources dedicated to each dependency.
- Bounded queues and backpressure policies for background work.

A **circuit breaker** typically has three states:

1. **Closed:** allows requests through and tracks failures.
2. **Open:** temporarily blocks requests when failure rates exceed threshold, failing fast or using fallback.
3. **Half-open:** lets a small number of probe requests through to determine whether the dependency has recovered.

Circuit breakers help when an application is running and calling an unstable dependency. They do not replace bounded startup retries; the two mechanisms can work together, but require clear rules so they do not aggressively retry while constantly tripping the circuit.

## 10. Readiness, liveness, and startup probes

In Kubernetes, the three probe types serve different roles:

| Probe | Question | On failure |
|---|---|---|
| Startup | Has the application finished starting within the allowed limit? | After allowed failures, the container is treated as failed to start and may be restarted |
| Readiness | Can the instance currently receive traffic? | Pod is removed from serving endpoints until readiness passes again |
| Liveness | Is the process still operating per defined criteria? | Container may be restarted |

Startup probes are helpful for applications with long startup durations. While the startup probe has not succeeded, Kubernetes does not use readiness and liveness probes to evaluate the container. This avoids liveness restarting an application simply because it needs extra time to initialize.

Readiness should reflect the conditions needed to accept traffic. If the database is a mandatory dependency for all critical requests, readiness can check connectivity or an equivalent signal. If an optional dependency temporarily fails, readiness need not fail if the application can still serve with its designed degraded functionality.

Liveness should focus on process health, such as a hung event loop or an application unable to continue processing. Do not check every external dependency inside liveness. If the database temporarily loses connection, all Pods could fail liveness together and restart simultaneously, making system recovery even harder.

Probes need appropriate timeouts, intervals, and failure thresholds. Overly frequent probes can generate load; overly sensitive probes can remove healthy instances over brief fluctuations. Probe endpoints should be lightweight, predictable, and perform no heavy business work.

## 11. Startup order orchestration does not replace readiness checks

Some platforms allow declaring startup order or dependencies between services. For example, Docker Compose can wait for one service to be marked healthy before starting a dependent service. Kubernetes has init containers to run preparation steps before the application container starts.

These mechanisms help coordinate certain steps, yet their limits must be understood:

- Starting the database before the API does not guarantee the database is ready to accept queries.
- A service marked healthy at startup can lose connectivity immediately afterward.
- Resource creation order does not guarantee a dependency remains available throughout the lifecycle.
- An init container waiting on a service can keep a Pod in initializing state; it still needs timeouts and error handling.

In distributed systems, components can restart independently. Applications must handle dependencies disappearing after startup, rather than relying solely on initial startup ordering.

## 12. Handling optional dependencies with fallbacks

If a dependency is non-essential, the application can provide controlled degraded mode instead of blocking the entire startup.

Examples:

- Recommendation service unready: display a default list.
- Analytics service unready: buffer events within bounds or drop non-essential data per policy.
- Cache unready: query primary data source with appropriate load limits.
- Search service unready: provide basic lookup capability if supported.

Fallbacks must ensure they do not introduce new risks. For instance, bypassing cache can send a load spike to the database; unbounded buffering can fill memory or disk; serving stale data can cause wrong decisions where strong consistency is required.

Applications should clearly expose degraded states in metrics and logs. When a fallback activates, operations teams need to know which dependency is failing, how many requests are affected, and the conditions to return to normal mode.

## 13. Example retry policy when waiting on a database

Suppose an order API needs a database to serve requests. On startup, the application attempts connection with these rules:

- Per-attempt connection timeout: 3 seconds.
- Overall deadline for the connection step: 60 seconds.
- Initial wait interval: 500 milliseconds.
- Doubling backoff, capped at 8 seconds.
- Full jitter so instances do not retry at the same moment.
- Retry transient connection errors and timeouts; stop immediately on authentication or invalid configuration errors.

Illustrative flow:

~~~text
START
  |
  v
Load and validate configuration
  |
  v
Connect to database with per-attempt timeout
  |
  +---- Success ----> Initialize repository layer
  |                         |
  |                         v
  |                    Mark startup complete
  |
  +---- Permanent error --> Stop and report configuration/auth error
  |
  +---- Transient error --> Check overall deadline
                              |
                  +-----------+-----------+
                  |                       |
             Deadline left           Deadline expired
                  |                       |
                  v                       v
          Backoff with jitter       Fail startup with cause
                  |
                  v
              Retry connect
~~~

If the database becomes ready after 4 seconds, the application proceeds without waiting the full 60 seconds. If the database cannot connect within the deadline, the application halts startup with an observable error state. When the error is a wrong password, the application does not repeat the same request for a minute; it reports an authentication error so the team fixes the secret or permissions.

After startup, the application still needs to handle database disconnections. Connection pools must evict broken connections, recreate connections within bounds, and requests must have timeouts. Readiness can transition to false if the application cannot serve core functions; liveness should not restart merely because the database is temporarily disrupted.

## 14. Observing waiting and retrying

A retry policy is hard to operate if teams do not know which dependency the application is waiting on, how many attempts it made, and why it failed.

Signals to record:

- Dependency name and operation type, without logging credential contents.
- Attempt count and time spent against the deadline.
- Error classification: timeout, connection refused, auth failure, or configuration error.
- Response duration of each attempt.
- Current startup and readiness state.
- Number of instances waiting on the same dependency.
- Retry rate, post-retry success rate, and deadline expiration count.

Logs should have appropriate severity. A temporary retry during startup does not necessarily need an error log; a warning or structured event can be recorded. When the deadline expires, log an error with the cause and enough details to investigate. Do not log tokens, passwords, full connection strings, or sensitive payloads.

Metrics help spot trends, such as rising p95 startup duration, increasing average retries, or many Pods waiting on the database. Traces can reveal whether startup time was spent fetching secrets, resolving DNS, or opening connections.

## 15. Startup and retry design checklist

Before deploying the application to the target environment, teams can review:

- [ ] Dependencies are listed and classified as mandatory or optional.
- [ ] Readiness conditions for each dependency are defined using appropriate checks.
- [ ] Transient errors are distinguished from configuration, authentication, and compatibility errors.
- [ ] Each attempt has a timeout and the overall startup has a deadline.
- [ ] Retries have attempt limits or a time budget, backoff, and jitter.
- [ ] Retried operations are safe; business operations have idempotency where needed.
- [ ] Optional dependencies have clear fallbacks and resource limits.
- [ ] Readiness, liveness, and startup probes have distinct purposes and suitable thresholds.
- [ ] Liveness does not trigger mass restarts solely because an external dependency is temporarily disrupted.
- [ ] The application handles dependency disconnections after startup completes.
- [ ] Logs, metrics, and traces reveal the dependency, attempt count, deadline, and failure cause without exposing secrets.
- [ ] The policy has been tested when dependencies start slowly, are overloaded, disconnect, or return permanent errors.

A reliably deployed application must know which dependencies are truly mandatory, wait on readiness conditions with meaningful checks, and stop when deadlines expire. Retries should apply only to recoverable errors, with clear timeouts, backoff, jitter, and budgets. When readiness accurately reflects serving capability, liveness does not amplify incidents, and waiting is fully observable, the system can start more reliably while still catching misconfigurations or unrecoverable dependencies quickly.
