# Observing Failures That Appear Only After Receiving Traffic

An application can start successfully, pass health checks, and report ready status, yet still generate errors as soon as it begins receiving real requests. Some requests time out, latency climbs, connection pools exhaust, cache misses spike, or a business flow returns wrong results. These failures often do not appear when only checking the process or calling a simple health endpoint.

The reason is that **successful startup does not equal stable serving capability under real load**. During startup, the application may not have exercised all code branches, created enough connections, warmed caches, experienced concurrency contention, or hit resource limits. Once traffic enters, those conditions emerge.

In module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, observing failures after traffic starts is a key part of post-deployment verification. Teams must monitor the new version under progressively increasing load, separate application errors from dependency errors, establish rollout stop criteria, and preserve the ability to narrow traffic or recover when needed.

## 1. Why do health checks pass while the application still fails?

Health checks typically verify a limited set of conditions. For example, liveness may only confirm the process still responds; readiness may check that the application finished initializing and can accept requests. These checks are essential, yet they cannot represent every business flow and every load level.

An instance can return HTTP 200 on `/health` while:

- Order creation endpoints time out due to a slow database.
- Payment requests fail because external credentials or endpoints are wrong.
- Some routes call untested dependent services.
- The connection pool nears exhaustion when many requests run concurrently.
- Caches are cold, causing latency to spike.
- A code branch fails only on large payloads or rare inputs.
- Background workers cannot keep up with message production rates.
- The application handles a single test request fine yet fails when concurrent requests update the same record.

Three layers of verification must be distinguished:

| Verification layer | Question | Example |
|---|---|---|
| Startup | Has the process initialized enough to proceed with further checks? | Config read, listener bound, mandatory modules loaded |
| Readiness/health | Can the instance accept traffic under defined conditions? | Readiness endpoint returns ready, mandatory dependencies reachable |
| Behavior under traffic | Does the application process real requests accurately and stably? | Error rate, latency, successful transactions, backlog, and resources within thresholds |

Health checks are necessary signals for instance orchestration, whereas traffic observation and business verification reveal whether the version meets operational requirements.

Do not let liveness depend on every external service. If a database or provider API is briefly slow, failing liveness can make the platform repeatedly restart instances that can still serve partial functionality, widening the incident. Readiness can reflect whether the instance qualifies for primary-flow traffic; liveness should focus on whether the process is active and able to self-recover.

## 2. Causes that only emerge under traffic

### 2.1. Concurrent load and resource limits

An application may process individual requests fine yet degrade when many run concurrently. Common limits include:

- Maximum database connections or connection pool size.
- Active workers, threads, or event-loop capacity.
- Container CPU and memory.
- File descriptor or socket limits.
- Connection limits to caches, brokers, or external APIs.
- Lock contention when concurrent requests update the same resource.
- Internal queues growing faster than processing speed.

For instance, each request holds a database connection for roughly 200 ms. As traffic climbs, concurrent requests exceed pool size. New requests wait for connections, driving latency up and eventually timing out. The health endpoint may still respond because it needs no database or uses a lighter path.

Monitor in-flight requests, connection wait times, active connections, busy workers, and CPU/memory usage. Looking only at average CPU can miss saturation in a pool or dependency.

### 2.2. Cold caches and unloaded data

After a new instance starts, in-memory caches are typically empty. First requests may have to query the database, load config, or call external services for data. If many requests cause cache misses simultaneously, the system can trigger a surge of origin queries.

Common symptoms:

- High latency during the first few minutes, then dropping gradually.
- Elevated cache miss ratio after every rollout.
- Higher database load despite unchanged request volume.
- Popular keys generating duplicate origin queries.
- Initial requests for a dataset running noticeably slower.

Mitigations include controlled warm-up, cache preloading, request coalescing, or rate-limiting data loading. Warm-up must use safe requests, avoiding real transactions or creating load spikes on dependencies.

### 2.3. JIT, lazy initialization, and deferred startup tasks

Some runtimes compile code at runtime (JIT), load modules on demand, or initialize clients on the first request. Consequently, first-request latency can exceed normal levels.

If a module only loads when a user calls a specific route, the startup probe will not catch defects in that module. Similarly, an integration client may only open connections the first time the corresponding feature is used.

Teams should identify which components initialize lazily, which routes trigger them, and whether they can be exercised before opening traffic. Do not turn warm-up into a way to hide initialization bugs; if a module fails to initialize, the system must detect and report it clearly.

### 2.4. Untested data and business branches

Smoke tests often use small payloads and simple data. Real traffic can include:

- Legacy records or incomplete data.
- Edge-case values, long strings, or large payloads.
- Tenants with distinct configurations.
- Users with varying permissions.
- Rare business states.
- New data written by an earlier version.

A new version can run cleanly on test data yet fail on production data. Check schema compatibility, legacy data, access permissions, and representative business cases.

### 2.5. Concurrency contention and race conditions

Race conditions appear when outcomes depend on the execution order of concurrent operations. Bugs may not surface in sequential testing yet appear when multiple requests read and update state simultaneously.

For example, two requests check inventory count before deducting stock. If the check and update are not protected by a transaction or proper synchronization, the system can oversell. A simple health check cannot detect this defect.

Conduct concurrency testing on critical flows, checking transaction boundaries, idempotency, and locking or atomic update rules.

### 2.6. Timeouts, retries, and dependent service limits

A dependency may respond fast under low load yet slow down when many requests call it together. Uncontrolled retries can multiply request volume and widen the incident.

Signs include:

- Timeouts rising proportionally with traffic.
- Sharp spikes in retry counts.
- Circuit breakers repeatedly opening.
- Connection pools occupied by waiting requests.
- Errors concentrated on a specific dependency.

Set timeouts aligned with the flow's time budget, bound retries, apply backoff and jitter, and ensure side-effecting operations have idempotency before retrying.

## 3. Signals to monitor when opening traffic

Never rely on a single metric. Good observability combines signals on traffic, errors, latency, resources, and business outcomes.

### Golden signals

Four commonly used signal groups:

- **Traffic:** requests or transactions over time.
- **Errors:** failed request rate, errors by status code, and business errors.
- **Latency:** average latency and percentiles like p50, p95, and p99.
- **Saturation:** utilization or wait times on constrained resources such as CPU, memory, connection pools, and worker pools.

Additionally, monitor application-specific metrics:

- Successful transaction completion rate.
- Confirmed payment rate.
- Orders stuck or processed repeatedly.
- Queue depth and oldest message age.
- Cache hit/miss ratio.
- Open connections and connection wait time.
- Error rate by route, tenant, region, and version.

### RED and USE

Two metric frameworks complementing the golden signals:

- **RED:** Rate, Errors, Duration — request count, errors, and processing time per service or endpoint.
- **USE:** Utilization, Saturation, Errors — usage level, saturation level, and errors of resources.

RED reveals request behavior; USE locates limits in CPU, memory, network, disk, connection pools, or workers. When latency rises, combining both perspectives distinguishes application processing issues from resource/dependency limits.

### Per-version tracking

During canary or rolling updates, metrics must separate old and new versions. Looking only at aggregate error rates can hide failures in a small group of new Pods behind heavy traffic still going to the old version.

Attach appropriate labels such as:

- Service and endpoint/route.
- Version or image digest.
- Environment and region.
- Instance or workload revision.
- Business outcome and error category.

Avoid high-cardinality labels like request ID or user ID in metrics. Detailed identifiers belong in controlled logs or traces.

## 4. Combining metrics, logs, and distributed tracing

Each telemetry type answers a different question:

| Source | Answers the question | Example |
|---|---|---|
| Metrics | How often does the issue occur and what is the trend? | Error rate, p95 latency, pool saturation |
| Logs | What did a specific request or component record? | Database timeout, validation error, exception |
| Traces | At which step in the call chain did latency or error occur? | Slow request in payment provider or database query |

An investigation workflow can start from metrics spotting an error spike in the new version, then filter logs by version and trace ID to locate the failing route or dependency.

Logs should include a correlation ID or trace ID to link processing steps. Never log passwords, tokens, secrets, or unnecessary personal data. When logging business payloads, mask or strip sensitive fields.

Distributed tracing is especially valuable when requests span multiple services. It distinguishes in-app processing time from waiting on databases, brokers, or external APIs. Sampling must be designed to retain enough traces of errors and slow requests; too low a sampling rate can miss rare failures.

## 5. Designing verification steps after opening traffic

A deployment should have clear verification stages. Never shift 100% of traffic as soon as new Pods become ready.

General workflow:

1. **Start instance:** confirm startup completes with no initialization errors.
2. **Readiness:** confirm the instance can accept requests per defined conditions.
3. **Smoke test:** call selected safe endpoints and business flows with test data.
4. **Controlled warm-up:** trigger required modules or caches if design calls for it.
5. **Open small traffic:** route a limited share of requests to the new version.
6. **Observe:** compare errors, latency, saturation, and business metrics against baseline.
7. **Expand in steps:** raise the share while criteria continue passing.
8. **Post-expansion verification:** keep monitoring over a window covering load cycles and background tasks.

~~~mermaid
flowchart TD
    A["Start new instance"] --> B["Startup check"]
    B --> C["Readiness check"]
    C --> D["Smoke test and safe warm-up"]
    D --> E["Open a small traffic share"]
    E --> F["Monitor errors, latency, saturation, and business metrics"]
    F --> G{"Thresholds met?"}
    G -->|Yes| H["Gradually increase traffic"]
    H --> I["Post-expansion verification"]
    I --> J{"Stable through observation window?"}
    J -->|Yes| K["Complete rollout"]
    J -->|No| L["Halt expansion and investigate"]
    G -->|No| L
    L --> M["Reduce traffic or rollback"]
~~~

Observation windows must match system behavior. A high-traffic API can be evaluated in minutes; an hourly job or nightly batch task needs a longer window to verify.

## 6. Canary and incremental traffic shifting

Canary deployments send a small slice of traffic to the new version before expanding. The goal is catching failures with a bounded blast radius.

An illustrative traffic progression:

| Stage | New version traffic share | Continuation criteria |
|---|---:|---|
| Initial canary | 1–5% | Readiness passes, no critical errors |
| Next step | 10–25% | Error rate and latency close to baseline |
| Expansion | 50% | No saturation or business degradation signs |
| Completion | 100% | Metrics stable across defined observation window |

Percentages are illustrative. Low-traffic services may need longer windows to gather enough requests; high-traffic services can use small percentages and still receive substantial request volume.

When comparing canaries, compare the new version against the stable version over the same time window and under similar conditions. If traffic differs by tenant, region, or request type, results may not accurately reflect version quality.

Canaries must also consider data impact. If the new version writes a different schema or event format, even small traffic can produce data incompatible with the old version. Therefore, verify data compatibility and recovery capability before opening canary traffic.

## 7. Defining baselines and stop thresholds

A threshold is meaningful only when compared against the service's normal behavior. Baselines can be drawn from the previous stable version, the same time window, or a defined reference dataset.

Examples of stop conditions:

- New version error rate exceeds baseline by a defined margin.
- p95 or p99 latency climbs steadily and breaches SLO.
- Transaction success rate drops.
- Database connection pool or worker pool saturates.
- Queues grow with no signs of draining.
- New instance readiness repeatedly fails.
- Data corruption, duplicate transactions, or wrong states appear.
- Critical security or authentication errors occur.

Do not set thresholds solely on absolute values. For instance, a 2% error rate might be acceptable for a minor experimental flow yet critically abnormal for checkout payments. Tie thresholds to SLOs and business criticality.

Also define evaluation windows, minimum sample sizes, and how to handle very low traffic. A single failed request should not be treated like thousands of failing requests; yet severe faults such as corrupting data may demand an immediate halt regardless of sample size.

## 8. Separating new-version regressions from pre-existing background faults

As traffic grows, the system may surface pre-existing bugs that appeared rarely before. Teams must determine whether the new change increased errors or merely coincided with another incident.

Comparison techniques:

- Compare the new version with the old version over the same period.
- Compare identical routes, request types, tenants, and regions.
- Check dependency error rates and latencies.
- Correlate timestamps of configuration, secret, schema, or routing changes.
- Inspect logs/traces tagged with version and deployment revision.
- Observe whether errors disappear when traffic shifts back to the old version.

If both old and new versions fail together, the cause may lie in a dependency, infrastructure, or a traffic spike. If errors concentrate in the new version, inspect differences in artifact, config, runtime, and processing logic.

Do not rush to rollback based on a single aggregate metric if rolling back creates data risks or compatibility breakage. However, when signs of data loss, wrong transactions, or security risk appear, teams must halt expansion immediately per established authority and criteria.

## 9. Diagnosing failure types by symptom

| Symptom after opening traffic | Possible cause | Investigation direction |
|---|---|---|
| p95 rises without error rate rising | Cold cache, JIT, slow queries, pool waiting | Compare latency by route, cache hits, pool wait, and traces |
| Timeouts rise with concurrency | Exhausted pool, saturated workers, slow dependency | Check queue depth, connection usage, thread/event loop, and downstream latency |
| Only certain tenants fail | Tenant-specific config or data, different permissions | Slice by tenant/route, inspect config and representative data |
| First request fails, later ones succeed | Lazy initialization, unready cache or token | Inspect startup path, client initialization, and warm-up |
| Duplicate transactions or wrong state | Non-idempotent retries, race conditions | Check idempotency keys, transactions, and processing order |
| Worker backlog grows | Slow consumer, processing errors, low concurrency | Monitor publish/consume rate, retries, and message age |
| New version fails while old stays stable | Regression or config/runtime mismatch | Compare digests, config revisions, traces, and test results |
| Both versions fail together | Dependency, infrastructure, or traffic spike | Check shared services, network, capacity, and change timeline |

This table helps narrow the investigation. Confirm causes with logs, metrics, traces, and actual data before drawing conclusions.

## 10. Load testing and concurrency testing

Pre-deployment load testing uncovers limits before real users are affected. Common test types:

- **Load test:** tests the system at expected load.
- **Stress test:** pushes load beyond expected levels to find limits and overload behavior.
- **Spike test:** simulates sudden traffic surges.
- **Soak test:** sustains load for a long duration to detect memory leaks, degradation, or accumulating backlogs.
- **Concurrency test:** tests concurrent operations on shared data and resources.

Load models should reflect real traffic: read/write ratios, payload sizes, endpoint distributions, tenants, connection lifetimes, and traffic bursts. Sending identical requests repeatedly can miss important business branches.

Never use sensitive real data or execute real transactions in test environments without controlled procedures. Use anonymized data, provider sandboxes, or mocked dependencies.

## 11. Warm-up and safe traffic shifting

Warm-up can reduce initial latency, yet must be designed carefully.

Warm-up activities may include:

- Loading required configuration and metadata.
- Opening connections to dependencies.
- Preloading selected hot cache keys.
- Exercising routes or modules with lazy initialization.
- Initializing pools and verifying reachability.
- Running non-mutating read queries.

Warm-up must not create payments, orders, emails, or real business side effects. If testing writes is necessary, use rolled-back transactions, controlled test data, or dedicated test endpoints.

When shifting traffic, confirm new instances are ready and have sufficient capacity. Use a load balancer, service mesh, or ingress to shift traffic incrementally. For long-lived connections like WebSockets or streaming, shifting traffic may require session handling and connection draining.

### Connection draining

When removing old instances from the load balancer, give in-flight requests enough time to finish if design allows. Killing processes immediately can interrupt long requests or active tasks. Termination grace periods and shutdown mechanisms must align with client timeouts and request durations.

## 12. Backpressure and protecting the system under rising load

When request arrival exceeds processing capacity, the application needs controls rather than accepting work unboundedly.

Common mechanisms:

- Limit concurrency or queue size.
- Return controlled errors such as 429 or 503 when overloaded.
- Apply rate limiting per client or tenant.
- Cap retries and avoid retry storms.
- Use circuit breakers for failing dependencies.
- Isolate resource pools for different work classes.
- Offload deferrable work into durable queues.
- Prioritize critical business flows when capacity is constrained.

Backpressure protects systems from cascading overload. Still, define appropriate business behavior: a payment request cannot be silently dropped; the application must return clear status so clients can handle it safely.

## 13. Deciding to proceed, pause, or rollback

When failures are observed after opening traffic, teams should follow a pre-defined plan:

1. Stop increasing the new traffic share.
2. Identify error scope and affected version.
3. Correlate metrics, logs, traces, and dependency health.
4. Determine whether errors cause data corruption or side effects.
5. If needed, shift traffic back to the stable version or disable feature flags.
6. Verify readiness and business flows after shifting.
7. Monitor to confirm errors decline and the system recovers.
8. Record artifact digest, config revision, timestamps, and decisions.

Rollback is not always a safe option. If the new version wrote data under a new schema, the old version might not read it. In such cases, evaluate roll-forward, compatibility layers, or a dedicated data recovery plan.

A stop decision should follow agreed criteria and delegated authority. On-call engineers can be authorized to halt rollouts to protect the service, even if final rollback approval rests with the service owner or incident commander.

## 14. Example: Detecting a failure when ramping traffic for the orders service

Suppose a new version of **orders-api** has been deployed to production. Startup and readiness probes both pass. Smoke tests successfully create a test order. The team shifts 5% of traffic to the new version.

After a few minutes, p95 latency doubles and order-write timeouts increase. Metrics show the new version's connection pool frequently hitting its limit; traces show most time spent waiting to acquire connections, while individual database query latency has not changed significantly.

The team executes:

1. Halt ramping traffic from 5% to 25%.
2. Compare pool usage and request concurrency between old and new versions.
3. Inspect logs and find the new version holds connections longer due to a transaction lifecycle change.
4. Shift new traffic back to the stable version per plan.
5. Confirm timeout rate and p95 return to baseline.
6. Produce a fix artifact, run concurrency and load tests before the next rollout.

In this example, health checks and smoke tests passed because they did not generate enough concurrency to exhaust the pool. Canary deployment limited the blast radius and let the team catch the regression before all users were impacted.

~~~mermaid
sequenceDiagram
    participant LB as Load Balancer
    participant New as New Version
    participant DB as Database
    participant Obs as Observability System
    LB->>New: Route 5% of requests
    New->>DB: Acquire connection for request
    DB-->>New: Grant connection
    New->>DB: Execute query
    DB-->>New: Return result
    Obs->>New: Collect latency, pool usage, and errors
    Obs-->>LB: Alert timeout/p95 spike
    LB->>New: Halt traffic increase
    LB->>LB: Shift traffic back to stable version
~~~

## 15. Common misconceptions

**"Passing readiness means the application works well."** Readiness only reflects the checked conditions. It does not prove every route, dependency, and business flow works under load.

**"One passing smoke test is enough to open 100% traffic."** A single test request does not represent concurrency, diverse data, peak load, or background work. Ramp traffic in steps and observe.

**"Low CPU means the system is not overloaded."** Connection pools, worker pools, locks, queues, or dependencies can saturate while CPU stays low.

**"Errors after deploy must be caused by new code."** Errors can stem from traffic spikes, dependencies, data, config, or concurrent events. Compare versions and shared components.

**"More retries will make requests succeed."** Uncontrolled retries amplify load and cause duplicate side effects. Use timeouts, backoff, retry caps, and idempotency.

**"Warming up by calling real business endpoints is safe."** Warm-up requests can create real orders, payments, or notifications. Use only side-effect-free operations or controlled test data.

**"Rolling back the image fixes every failure."** Written data and migrations may be incompatible with the old version. Plan application and data recovery separately.

## 16. Post-traffic-opening observation checklist

Before opening traffic:

- Are startup and readiness checks working properly?
- Have mandatory dependencies been checked from the new instances?
- Do smoke tests cover critical business flows?
- Do caches, JIT, or lazy initialization need safe warm-up?
- Are capacity and concurrency limits sufficient?
- Do metrics, logs, and traces distinguish new/old versions?
- Have baselines and stop thresholds been defined?
- Are observers assigned and authorized to halt the rollout?
- Is there a plan for connection draining, traffic reduction, and rollback/roll-forward?

While opening traffic:

- Does actual traffic reaching the new version match expected proportions?
- Are error rates, p95/p99 latency, and saturation within thresholds?
- Do connection pools, worker pools, caches, and queues show signs of saturation?
- Are transaction success rates and data accurate?
- Are errors concentrated by route, tenant, region, or dependency?
- Does the new version deviate unusually from baseline?
- Is it necessary to pause traffic expansion or shift back to the stable version?

After completion:

- Has the new version passed an observation window suited to load cycles?
- Are background jobs and queues processing normally?
- Are error rates and latencies stable after expansion?
- Have artifact digest, config revision, and rollout decisions been recorded?
- Have temporary alerts or debug modes been returned to normal operating state?

## 17. Connecting traffic observation to release decisions

Failures appearing only after an application receives traffic show that pre-traffic checks and post-traffic checks must be treated as two consecutive stages. Startup and readiness confirm instances can participate; smoke tests verify basic flows; canarying and observation under load confirm real behavior.

Teams must prepare baselines, per-version metrics, correlated logs and traces, stop thresholds, decision authority, and recovery options before ramping traffic. When signals pass, expand step by step. When failures emerge, stop expanding, contain blast radius, and choose rollback or roll-forward based on both application and data state.

This process lets teams catch regressions within a small scope, distinguish application defects from dependency or infrastructure issues, and complete releases only when the new version proves stable serving capability under near-real load conditions.
