# Distinguishing Request-Acceptance Capability from Overall Dependency Health

## 1. Two different questions when assessing service health

In operations, "a healthy service" can be interpreted in multiple ways. A process may be running stably yet unable to process requests because the database is unreachable. Conversely, a service may lose connection to a minor auxiliary system yet still accept and handle most requests via cache or controlled degraded mode.

Therefore, distinguish **readiness to accept requests (readiness)** from **overall health of the service and its dependencies (service/dependency health)**.

- **Readiness** answers: right now, can this instance safely accept additional traffic within its serving scope?
- **Dependency health** answers: what state are the systems the service depends on in, what is the impact level, and can they recover?
- **Liveness** answers: is the process still active and able to keep making progress?
- **Startup state** answers: has the application finished initializing so that other checks make sense?

These concepts are related yet distinct. Readiness is typically the signal used by a load balancer or orchestration platform to decide whether to send new requests to an instance. Dependency health is a broader set of diagnostic and operational signals. A warning on a dependency does not necessarily mean an instance cannot serve; conversely, losing an essential dependency may require an instance to pause accepting a specific class of requests.

For example, a product API reads primary data from a database and fetches images from object storage. If the database is unreachable and the API has no fallback data, the instance cannot process product read requests and should transition to not ready. If object storage temporarily fails while the API can still return product data with a placeholder image, the instance can remain ready to serve. Dependency health should record object storage as degraded so operations investigates, without necessarily removing the instance from the load balancer.

Setting readiness equal to "every dependency is healthy" can cause a minor auxiliary outage to stop traffic for the entire service. Conversely, checking only that the process is running can route traffic to an instance unable to process requests. Good design ties each health signal to its intended use and actual impact on serving capability.

## 2. Readiness, liveness, startup, and dependency health

| Signal | Core question | Consumer | What happens on failure? |
|---|---|---|---|
| Startup probe/check | Has the application finished initializing? | Runtime or orchestration platform | Continue waiting; may restart if startup limits are exceeded |
| Liveness probe/check | Is the process still active and progressing? | Runtime or orchestration platform | Restart the instance per policy |
| Readiness probe/check | Can the instance safely accept new requests? | Service, load balancer, ingress, or scheduler | Stop sending new traffic to the instance |
| Dependency health | How healthy are the database, cache, broker, external APIs, and auxiliary services? | Dashboards, alerts, diagnostics, and operational decisions | Alert, activate degraded mode, or update readiness if critical dependency |

Startup, liveness, and readiness are typically implemented as separate probes, though exact names and behavior depend on the platform. Dependency health can be gathered via probes, metrics, tracing, synthetic checks, or specialized checks.

### Startup: waiting for the application to finish initializing

An application may need time to read configuration, load certificates, initialize caches, establish connection pools, run schema checks, or load initial data. During this phase, the process can exist while not yet able to serve.

Startup checks help the platform distinguish ongoing initialization from a stuck startup. While startup is incomplete, do not judge readiness or liveness using checks that only make sense once the application has started. Set startup bounds matching normal initialization times and reasonable variance.

### Liveness: determining whether the process is still progressing

Liveness should focus on the application's internal state: is the event loop hung, is the main worker progressing, is the process deadlocked or unable to process work? When liveness fails repeatedly, restarting can recover certain internal failures.

Liveness should not check every external service by default. If the database pauses temporarily and liveness fails across all instances simultaneously, the platform may restart every instance even though the fault is in the database. Simultaneous restarts can raise startup load, create extra connections, and slow dependency recovery.

### Readiness: deciding whether to receive additional traffic

Readiness must reflect the instance's serving capability for the types of requests it receives. It can check application state, mandatory configuration, connection pools, internal resources, and certain essential dependencies.

Readiness does not need to prove the entire distributed system is spotless. It needs to determine whether the instance can safely handle new requests. If the application can handle partial functionality while an auxiliary dependency is unavailable, readiness can still pass while dependency health reports degraded status.

## 3. Classifying dependencies by impact level

Not every dependency plays the same role. Before deciding which dependencies affect readiness, map dependencies and classify them by serving impact.

| Dependency group | Role | Example | Possible impact |
|---|---|---|---|
| Critical synchronous | Needed to complete most synchronous requests | Primary database for order-write API | Losing connection can render the instance unable to serve main requests |
| Critical startup | Needed to initialize or load configuration safely | Secret manager, mandatory config, certificates | Failure to initialize can prevent instance from reaching readiness |
| Optional feature | Serves only a secondary feature | Recommendation service, product images, ratings data | Can disable feature or use fallback values |
| Asynchronous | Accepts work via queues or background processing | Message broker, worker queue | API can accept requests while background processing slows or backlog grows |
| Observability/supporting | Supports observability or operations | Telemetry exporter, log collector | Disconnection reduces visibility without necessarily blocking serving |
| External partner | External service outside direct control | Payment gateway, third-party identity service | May affect only a subset of transactions or business flows |

A dependency can belong to multiple groups depending on the request path. For example, a message broker is critical to a command-intake API that must guarantee durable persistence before returning success, yet optional for an endpoint that only displays saved status. Thus, classification should follow business flows or request types, not just system names.

### Critical does not always mean putting it in readiness

Even a critical dependency must be carefully evaluated before adding it to readiness. The question is: when this dependency disconnects, can the instance keep processing new requests under its service contract?

If the database is the primary data store and the API has no alternative, the database may be a readiness condition. If the API can serve read requests from a consistent cache for a bounded window yet cannot write, separate readiness by traffic type or separate read and write endpoints may be needed. If the platform only supports a single boolean readiness per instance, teams must pick a safe policy suited to the traffic routed to that instance.

Do not turn readiness into an aggregator for every alert. Alerts signal issues needing attention; readiness decides whether to route more traffic to an instance. The two signals serve different purposes.

## 4. Designing readiness around real serving capability

A useful readiness check must verify sufficient conditions for the instance to accept new requests. Depending on the application, conditions may include:

- The application completed startup and is in request-accepting state.
- Listeners or server endpoints are active.
- Mandatory configuration is loaded and valid.
- Connection pools of essential dependencies can supply connections or an alternative serving path exists.
- Memory, internal queues, and concurrency limits are not in a state making new requests unsafe.
- The instance is not undergoing graceful shutdown or traffic draining.
- Internal components required for the request path are progressing normally.

Readiness should be lightweight, fast, clearly time-bounded, and create minimal load on dependencies. If every probe runs a heavy database query, many instances probing together can increase load right when the database is having an incident.

### Readiness should not check only the TCP port

An open TCP port only proves something is listening. An application can open its port before loading configuration, connecting to the database, or initializing workers. In that case, TCP checks succeed while real requests still fail.

Conversely, an overly deep check can couple readiness to unnecessary components. Choose checks close to real serving conditions while avoiding running full business logic on every probe.

### Distinguishing instance readiness from service health

Readiness typically evaluates individual instances. Service health evaluates the overall serving capability of a group of instances and dependent layers. One unready instance does not necessarily break service availability if remaining replicas have enough capacity. A service can be degraded even when all instances are ready—for instance, when all instances serve requests yet database latency spikes or a major feature is disabled.

Therefore, track both levels:

- Instance-level: startup, liveness, readiness, restarts, local errors.
- Service-level: request success rate, latency, throughput, saturation, backlog, and business outcomes.
- Dependency-level: availability, latency, error rate, connection pools, timeouts, quotas, and status of each dependency.

## 5. Degraded mode: continuing to serve when dependencies degrade

Degraded mode (controlled reduced-functionality serving) lets an application keep processing safe functionality when a dependency is unavailable or underperforming. This is a business and architectural decision, not merely a technical flag.

Examples:

| Failing dependency | Possible degraded behavior | Condition to guarantee |
|---|---|---|
| Image service | Show placeholder or omit images | Core content remains accurate |
| Recommendation service | Hide suggestions or use default results | Do not slow primary requests with prolonged retries |
| Cache | Read from primary source if capacity allows | Do not trigger a load spike on the database |
| Analytics service | Defer or queue updates | Avoid data loss if analytics are mandatory |
| Message broker | Reject requests needing durable writes or store in a safe outbox | Never return success before ensuring the request is persisted |
| Payment gateway | Pause payment transactions | Never fake a successful payment status |

Degraded mode must specify which features remain available, which are restricted, what data can be stale, and what notices must be shown. If the application serves from cache during a database outage, set staleness bounds and rules forbidding cache use for operations needing strong consistency.

Continuing to serve is not always better than stopping traffic. For financial writes, access permissions, or sensitive data, if exact state cannot be verified, controlled rejection can be safer than returning guessed results.

### Readiness in degraded mode

If the application can continue serving a defined safe subset of requests, readiness can remain passing. Dependency health simultaneously transitions to degraded and the system records the affected feature. If a dependency outage prevents completing most requests or risks wrong results, readiness should fail to stop sending new traffic.

When only a single boolean readiness exists, define it around the instance's serving contract. Do not fail readiness solely because a secondary feature is unavailable, unless service policy requires every feature to be ready before taking any request.

For applications with separated endpoints or traffic pools, separate readiness per capability group can be used. For example, a read API can keep serving from cache while a write API is excluded from routing. This requires clear routing and consistency checks so clients do not send write requests to read-only endpoints.

## 6. Timeouts, retries, circuit breakers, and bulkheads

Request-path protection mechanisms help an application react to slow or failing dependencies without exhausting its own resources.

### Timeout

Every dependency call needs a timeout fitting the overall request latency budget. If a request has a 2-second deadline, a dependency cannot wait 10 seconds before failing. Timeouts bound how long threads, connections, and waiting resources are held.

Distinguish connect timeout, read timeout, and overall request deadline. Deadlines should propagate across services so downstream layers do not keep working after the caller has given up.

### Bounded retry

Retries fit transient errors and operations safe to repeat. Retries need attempt bounds, backoff, and jitter, counted within the overall deadline. Retries do not fit every error: authentication errors, data errors, or non-idempotent write requests can cause side effects if resent.

If multiple layers retry simultaneously, actual call counts can multiply. For example, three layers each retrying three times can generate far more calls than intended. Establish a retry budget on the request path and avoid simultaneous retries at every layer.

### Circuit breaker

A circuit breaker tracks dependency errors or timeouts. When error rates exceed a threshold, the breaker opens and temporarily blocks new calls to the dependency for a window. Afterward, half-open allows a few test requests to determine if the dependency has recovered.

Circuit breakers prevent continuing to send high request volume to a failing system. They need proper thresholds and timers; if overly sensitive, a breaker may trip during brief error blips. When open, the application can use a safe fallback or return a controlled error.

### Bulkhead

Bulkheads cap resources dedicated to each dependency or request group. If an external service hangs, separate pools and concurrency limits prevent it from consuming every thread or connection in the application. Requests not depending on that service still have a chance to be processed.

These mechanisms help maintain serving capability during dependency degradation. They do not replace readiness; readiness must still reflect ability to accept requests at check time.

## 7. Preventing cascading failures and restart storms

A failing dependency can spread into a system-wide outage if all dependent services react the same way. For example, a slow database causes API timeouts; API liveness checks the database and fails; the platform restarts all APIs; new instances open connections and load data together; the database overloads further. This is a form of cascading failure.

To limit it:

- Do not tie liveness directly to external dependency state if the process can recover without restarting.
- Use timeouts and concurrency limits on dependency calls.
- Retry with backoff, jitter, and budgets.
- Use circuit breakers to relieve pressure when a dependency fails.
- Cap concurrent instance restarts and avoid rollouts during instability.
- Use readiness to stop sending traffic to unservable instances; do not use restarts as the reaction to every dependency fault.
- Track backlogs, connection pools, and saturation to detect pressure propagation.

If all instances become not ready together, the load balancer may have zero backends left. Monitor ready replica ratios and alert at the service level. A readiness check coupled to the database can remove the entire fleet from routing during a database outage. In some architectures, keeping some instances accepting requests to fail fast or serve fallbacks may be better, though that decision must follow the business contract and safety limits.

## 8. Implementing probes and health endpoints

An application can provide separate endpoints for startup, liveness, and readiness. Endpoint names are conventions; the platform must be configured to call the right endpoints and interpret status codes per policy.

Illustrative example:

~~~text
GET /health/startup
GET /health/live
GET /health/ready
GET /health/dependencies
~~~

Semantics can be defined as follows:

| Endpoint | Succeeds when | Should avoid |
|---|---|---|
| /health/startup | Mandatory initialization steps have finished | Repeatedly running deep checks on all dependencies |
| /health/live | Process is making progress, not internally hung | Failing solely because external APIs or database are disrupted |
| /health/ready | Instance can accept the request types routed to it | Requiring every secondary dependency to be perfect |
| /health/dependencies | Returns individual dependency status, impact level, and check timestamp | Using a single combined outcome to restart all instances |

The dependency health endpoint can be restricted to monitoring systems or require internal access permissions. Do not let public endpoints expose hostnames, database names, software versions, configuration details, or sensitive infrastructure information.

### Example dependency health payload

~~~json
{
  "status": "degraded",
  "checkedAt": "2026-12-02T09:00:00Z",
  "dependencies": {
    "database": {
      "status": "healthy",
      "latencyMs": 18,
      "impact": "critical"
    },
    "recommendation-service": {
      "status": "unavailable",
      "impact": "optional",
      "fallback": "disabled"
    },
    "object-storage": {
      "status": "degraded",
      "latencyMs": 850,
      "impact": "optional"
    }
  }
}
~~~

The payload only illustrates structure and does not represent a mandatory standard. Never include credentials, connection strings, or sensitive internal information in responses. The system should clearly identify per-dependency status, check timestamp, and feature impact.

### Probe configuration and thresholds

When configuring probes, consider:

- Initial delay or startup mechanisms to avoid checking too early.
- Period and timeout suited to normal response times.
- Failure threshold to prevent state changes from a single error.
- Success threshold if multiple consecutive successes are needed before bringing an instance back.
- Grace periods during startup or shutdown.
- Load generated by probes on the application and dependencies.
- Behavior when endpoints are unreachable or return invalid responses.

No single set of thresholds fits every service. Measure real startup, latency, and variance to pick values. Probes should be short, stable, and have timeouts below the platform's overall wait limit.

## 9. Observing service health and dependency health

An operations dashboard should separate instance, service, and dependency signals so on-call engineers understand the scope of impact.

### Instance-level signals

- Startup duration and startup failures.
- Liveness failures, restart count, and exit reasons.
- Readiness state and not-ready duration.
- CPU, memory, file descriptors, threads, and connection pools.
- Request concurrency and internal queues.

### Service-level signals

- Request rate, error rate, and latency percentiles.
- Request success rate by endpoint or business flow.
- Throughput, saturation, and backlog.
- Ready instance ratio, available replica count, and zonal distribution.
- Synthetic transactions or end-to-end flow checks.

### Dependency-level signals

- Availability, latency, and error rate per dependency.
- Timeouts, retries, circuit breaker state, and connection failures.
- Connections in use and rejected connections.
- Queue depth, consumer lag, and processing rate.
- Quotas, rate limits, authentication failures, and certificate status.
- Last check timestamp and health data freshness.

Be wary of stale health data. If monitoring fails to update, a "healthy" status from an earlier check can mislead. Dashboards should show timestamps and freshness; an overly stale signal should transition to unknown rather than remaining healthy.

### Impact-based alerting

Alerts should prioritize user and business impact. An optional dependency can be unavailable while request success rates stay stable thanks to fallbacks; this may warrant a warning to address, not the highest-severity incident. Conversely, rising database latency pushing the API past SLO even as health endpoints return 200 warrants alerting on service-level latency and error rate.

Do not rely solely on health endpoints to evaluate user experience. Health checks are broad signals and may miss specific business flows. Combine metrics, traces, logs, and synthetic checks to understand real impact.

## 10. Readiness in rollouts and traffic orchestration

During deployment, readiness is one of the gates for a new version to receive traffic. The process typically proceeds as:

1. Create new instances and wait for startup to complete.
2. Check readiness to confirm instances can accept requests.
3. Register only ready instances into backends or serving endpoints.
4. Monitor errors, latency, and dependency health as instances start taking traffic.
5. If an instance degrades, stop sending new requests and allow in-flight requests to finish per policy.
6. When replacing old instances, execute draining and graceful shutdown.

An instance can pass readiness yet still require monitoring after receiving traffic. Readiness checks may verify only baseline conditions; real load exposes issues in connection pools, concurrency, caches, or dependencies. Thus, rollouts should ramp traffic in steps with observation checkpoints.

### Traffic draining and graceful shutdown

When an instance must stop, the platform or load balancer should stop sending new requests first. The application needs time to finish in-flight requests, complete or hand off background work, and close connections cleanly.

The order typically includes:

- Marking the instance as no longer accepting new requests.
- Waiting for routing or endpoint propagation updates.
- Waiting for in-flight requests to complete within a time bound.
- Stopping intake of new jobs and completing or returning unfinished jobs per queue semantics.
- Closing connection pools, flushing required data, and exiting the process.

Sending an immediate kill signal can cut off in-flight requests. Keeping readiness true during shutdown lets the load balancer keep sending requests to an exiting instance. Readiness state and lifecycle must coordinate so version replacement does not drop requests.

## 11. Example: API stays ready when recommendation service fails

A catalog API has three dependencies:

- Primary database storing products and prices.
- Recommendation service generating suggested products.
- Object storage serving product images.

The API contract states that product and pricing data are mandatory. Recommendations and images can be temporarily omitted; when images are missing, the API returns a placeholder. Hence, the team designs this policy:

| Component | Dependency health | Readiness | Request behavior |
|---|---|---|---|
| Database | Critical | Fails if no safe serving path exists | Reject or return controlled error for requests needing primary data |
| Recommendation service | Optional | Can still pass | Omit recommendations or return default list |
| Object storage | Optional for catalog API | Can still pass | Return placeholder or fallback image URL |

When the recommendation service disconnects, the dependency health endpoint reports unavailable, dashboards raise alerts, and the circuit breaker stops calling the service briefly. The catalog API stays ready because it can still return accurate product data. Request success rates are still tracked separately for endpoints with and without recommendations.

If the database disconnects and caches are ineligible to serve, readiness shifts to not ready so the load balancer stops sending new requests to that instance. Liveness remains healthy as long as the process is not hung. Operations resolves the database issue without causing a restart storm across the entire API.

This example shows that dependency health describes the full state of dependent systems, while readiness governs an instance's safe serving capability under its request contract.

## 12. Common mistakes and fixes

| Design mistake | Consequence | Improvement |
|---|---|---|
| Readiness requires all dependencies to be healthy | One secondary dependency outage removes all instances from traffic | Classify dependencies by impact on request paths |
| Liveness calls database or external APIs | Dependency failures cause restart storms | Keep liveness focused on process and internal state |
| Readiness checks only a TCP port | Instance receives traffic before application is ready | Check application state and essential serving conditions |
| Probes repeatedly run heavy queries | Health checks add load to weakened dependencies | Use lightweight checks, reasonable result caching, and suitable intervals |
| Missing degraded mode | One secondary feature failure breaks whole requests | Design fallbacks and define data limits |
| Unbounded retries | Amplifies load, ties up threads, spreads incident | Timeouts, retry budgets, backoff, and circuit breakers |
| Dashboard shows only one green/red status | Cannot tell which dependency or feature is impacted | Separate instance, service, and dependency health |
| No verification after shifting traffic | Instances pass readiness yet fail under real load | Canaries, observation windows, and per-endpoint metrics |
| No draining before stopping | In-flight requests get cut off | Coordinate readiness, routing, and graceful shutdown |
| Stale health data still treated as healthy | Masks loss of observability | Display freshness and unknown status |

## 13. Health design and operations checklist

**Classification and serving contract:**

- [ ] Dependencies are listed by request path and feature.
- [ ] Critical, optional, asynchronous, and supporting dependencies are identified.
- [ ] Safe behavior when each dependency degrades is documented.
- [ ] Cases where readiness must fail vs. where degraded mode is allowed are defined.
- [ ] Not all dependency health is merged into a single restart signal.

**Probes and endpoints:**

- [ ] Startup check reflects mandatory initialization.
- [ ] Liveness detects only internal errors preventing process progress.
- [ ] Readiness reflects ability to safely accept new requests.
- [ ] Dependency health has separate status, timestamp, and impact level.
- [ ] Probes have timeouts, periods, and failure thresholds matching measured data.
- [ ] Probes are lightweight and create negligible load on dependencies.
- [ ] Endpoints do not leak secrets or sensitive infrastructure details.

**Resilience:**

- [ ] Timeouts and deadlines are set on dependency calls.
- [ ] Retries have bounds, backoff, jitter, and idempotency checks.
- [ ] Circuit breakers and bulkheads are applied on necessary request paths.
- [ ] Fallbacks are bounded and do not corrupt business data or state.
- [ ] Mechanisms exist to prevent restart storms and cascading failures.

**Rollout and observability:**

- [ ] Instances receive traffic only after passing readiness.
- [ ] Errors, latency, and business outcomes are monitored after traffic shifts.
- [ ] Traffic draining and graceful shutdown work properly.
- [ ] Dashboards separate instance, service, and dependency health.
- [ ] Health data carries timestamps and freshness.
- [ ] Alerts rely on user impact and SLOs, not just probe status codes.
- [ ] Runbooks identify failing dependencies, blast radius, and recovery actions.

## 14. Connecting to deployment strategy and reliability

Readiness and dependency health are complementary signals throughout the deployment lifecycle. Readiness helps route traffic to instances able to serve; dependency health helps teams understand dependent systems, spot degraded mode, and investigate root causes. Liveness catches hung processes, while startup checks protect initialization.

When deploying a new version, verify startup, readiness, and behavior under real traffic. When dependencies degrade, applications must clearly decide which features continue, which pause, and when instances leave routing. When stopping old versions, readiness must coordinate with draining and graceful shutdown so no new requests arrive during exit.

Designing these signals for their proper purposes avoids both extremes: sending traffic to unservable instances, or dropping every instance just because an auxiliary dependency failed. Operations teams can make decisions based on actual serving capability, user impact, and health evidence at every system layer.
