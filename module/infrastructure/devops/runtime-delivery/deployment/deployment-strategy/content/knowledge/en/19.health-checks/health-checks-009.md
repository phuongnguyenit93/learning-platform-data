# Verifying Behavior When a Dependency Is Partially Degraded Rather Than Completely Down

> **Chapter:** Health Checks  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud platforms.

In production, dependencies rarely have only two states: "working" and "completely down." A database may respond slowly yet still accept queries; a cache may lose part of a shard; a payment service may time out in one region; a message broker may accept publishes while consumer lag grows; DNS or object storage may flake intermittently per request. This is a **degraded** (partially impaired) state.

If health checks verify only whether a dependency is reachable, a service can keep accepting traffic while nearly every request times out. Conversely, if a slow auxiliary dependency marks every Pod NotReady or restarts them, the system can wipe out its own capacity and turn a localized issue into a widespread outage.

Proper design identifies which request types the service can still handle, at what quality and bounds, and then applies appropriate readiness, liveness, timeouts, circuit breakers, fallbacks, and load shedding. Health checks provide signals to orchestrators, while applications handle degradation at the request layer.

After this lesson, learners can:

- Distinguish healthy, degraded, unavailable, and recovering dependency states.
- Classify dependencies by criticality for each business flow.
- Design health endpoints that avoid restart storms or pulling all replicas unnecessarily.
- Decide when readiness should still pass vs. when the service must stop accepting traffic.
- Apply timeouts, retry budgets, circuit breakers, bulkheads, and load shedding.
- Choose controlled fallbacks and define stale-data limits.
- Observe latency, error rates, saturation, queue lag, and business quality.
- Verify degraded behavior during Rolling Update, Blue-Green, and Canary.
- Restore traffic incrementally after dependencies recover.

## 1. Dependencies Are Not Simply Up or Down

A dependency can degrade in many ways:

- **Elevated latency:** connections succeed yet p95/p99 breaches thresholds, holding workers and connections longer.
- **Partial errors:** a fraction of requests return 5xx, timeouts, or business errors while others still succeed.
- **Reduced capacity:** databases exhaust connections, caches overload, brokers throttle, or API providers enforce rate limits.
- **Partial partition loss:** one shard, partition, replica, or availability zone becomes unreachable.
- **Stale/lagging data:** replication lag, stale caches, unindexed search updates, or growing consumer backlogs.
- **Restricted features:** the dependency runs yet disables one API, payment method, or query type.
- **Flaky connectivity:** intermittent DNS, TLS handshakes, packet loss, or connection resets.

Opening a TCP connection does not mean a dependency is healthy enough to serve business workflows. Conversely, an auxiliary API returning errors does not necessarily prevent the main service from handling any requests.

### 1.1. Suggested State Model

| State | Indicators | Application Behavior |
|---|---|---|
| `HEALTHY` | Latency, errors, and saturation within bounds | Serve full functionality |
| `DEGRADED` | Some metrics degraded yet serving remains viable | Limit concurrency, use fallbacks, or disable secondary features |
| `UNAVAILABLE` | Cannot perform a required capability | Controlled rejection of requests relying on that capability |
| `RECOVERING` | Dependency just recovered but not yet stable | Ramp traffic slowly, keep concurrency low, and monitor continuously |
| `UNKNOWN` | Telemetry missing, stale, or untrustworthy | Do not assume healthy; apply safe policies and alert |

These states can be tracked per dependency, capability, or region. Do not collapse everything into a single `healthy` boolean.

### 1.2. Process Health Differs from Dependency Health

A process can stay healthy while the database slows down: the event loop keeps running, thread pools operate, and admin endpoints respond. A process can also hang even when every external dependency is healthy.

Distinguish:

- **Process health:** process is alive, event loop/thread schedulers advance, no deadlocks or hangs.
- **Instance readiness:** instance can accept the traffic classes the service commits to serve.
- **Dependency health:** extent to which each dependency can serve.
- **Business health:** whether critical business workflows meet outcomes and SLOs.

Never substitute one metric for all health dimensions.

## 2. Classifying Dependencies by Serving Capability

Before writing health checks, map dependencies per capability. A service might need a database for writing orders, a cache for acceleration, a search index for lookup, and a notification provider for emails. When the cache drops, the service can read the database more slowly; when the notification provider fails, orders can still be created and notifications sent later.

### 2.1. Dependency Categories

| Category | Examples | Behavior When Degraded |
|---|---|---|
| Critical synchronous | Primary database for writes, mandatory authorization service | Reject specific requests needing the dependency if no safe option exists |
| Important synchronous | Pricing, inventory, payment provider | Reduce features or use business-approved fallbacks |
| Optional synchronous | Recommendations, avatars, analytics enrichment | Skip, use cache, or return minimal results |
| Asynchronous | Email, webhooks, report generation | Write durable task/outbox and retry later |
| Performance dependency | Cache, CDN, read replicas | Fall back to origin if sufficient capacity exists |
| Observability dependency | Log exporters, tracing backends | Bounded buffer/drop; never block requests over telemetry loss |

"Critical" must be defined by capability and request type rather than system name alone. A database may be critical for order creation yet non-critical for a health diagnostics endpoint. A cache may be optional for profile reads yet critical if sessions live solely in cache with no fallback.

### 2.2. Dependency Matrix by Business Flow

Example for an ordering service:

| Flow | Database | Cache | Pricing | Notifications | Search |
|---|---|---|---|---|---|
| View order details | Critical | Optional | Not needed | Not needed | Not needed |
| Create order | Critical | Optional | Critical or verified snapshot | Async | Not needed |
| Product recommendations | Not needed / optional read | Important | Not needed | Not needed | Important |
| Send confirmation email | Read outbox | Not needed | Not needed | Async dependency | Not needed |
| Health diagnostics | Should not depend | Should not depend | Should not depend | Should not depend | Should not depend |

This matrix shows which capabilities need shedding, which can continue, and which endpoints should return degraded responses. A dependency not required by all requests should not strip readiness from the entire service.

### 2.3. Defining Acceptable Degradation Levels

For each capability, document:

- How long serving can continue when the dependency slows down?
- Maximum age allowed for cached or stale snapshot data?
- Can secondary features be skipped?
- When must errors be returned instead of guessing or serving stale data?
- Which requests take priority when capacity shrinks?
- When must new traffic be halted to protect the dependency?

Never improvise fallbacks for financial, access-control, or data-integrity decisions. For instance, never serve stale product prices indefinitely if business rules require live pricing.

## 3. Readiness, Liveness, and Startup Probes During Dependency Degradation

Kubernetes offers three common probes answering three separate questions.

### 3.1. Liveness: Does the Process Need Restarting?

Liveness should check process liveness and progress: running event loop, deadlock-free worker threads, no severe hangs detected by internal watchdogs.

Never let liveness ping databases, caches, or external APIs such that slow dependencies fail the probe. During a database incident, every Pod failing liveness triggers mass restarts; restarts do not fix the database, drop connection state, spike reconnect load, and cause restart storms.

Include a dependency in liveness only if the process genuinely cannot self-recover or progress without it and restarting is proven to fix the condition. That situation is far rarer than simply returning degraded responses on affected requests.

### 3.2. Readiness: Should the Instance Accept New Traffic?

Readiness governs whether endpoints enter Services/Load Balancers. Readiness should reflect an instance's ability to handle expected workloads, including local saturation and dependencies genuinely mandatory for routed capabilities.

If an optional dependency degrades while instances still serve core requests via safe fallbacks, readiness should normally keep passing. Applications can serve degraded responses for secondary features.

If a critical dependency across all routed requests becomes unavailable without fallbacks, readiness can fail to stop routing new requests to the instance. Weigh the blast radius carefully:

- If a dependency fails on a single Pod or zone, pulling that instance/zone shifts traffic to healthy replicas.
- If a fleet-wide shared dependency fails, all Pods may fail readiness together. That does not heal the dependency and can eliminate all endpoints.
- If the service still handles some capabilities, boolean readiness cannot route per capability. Keep Pods Ready while applications/gateways return controlled errors for unusable capabilities.

### 3.3. Startup Probe: Has Initialization Finished?

Startup probes protect slow-starting apps from early liveness checks. They wait on local initialization, config loading, and listener creation. Never turn startup probes into unbounded external dependency waits.

If an app must sync schema/config from a dependency before serving, the startup gate can wait within a clear deadline. Once expired, report startup failure and the specific cause.

### 3.4. Probe Decision Matrix

| Scenario | Liveness | Readiness | Request Behavior |
|---|---|---|---|
| Healthy process, slow cache, good fallback | Pass | Pass | Use bounded stale cache or rate-limited origin reads |
| Healthy process, recommendation API failing | Pass | Pass | Omit recommendations or return basic content |
| Write database unavailable, no safe write path | Pass if process progresses | Can fail if service only serves writes | Controlled rejection of writes; preserve independent capabilities if any |
| One Pod lacks usable connection pool locally | Pass if process alive | Fail after threshold | Traffic shifts to other Pods |
| All replicas throttled by shared dependency | Pass | Avoid mass failure merely masking an outage; pick service-level policy | Circuit breakers, queues/load shedding, retryable errors |
| Process deadlock | Fail | Usually fails too | Restart instance |
| Telemetry dependency lost while service serves | Pass | Pass | Bounded buffer/drop of telemetry |

### 3.5. Layered Health Endpoints

Expose distinct endpoints:

- `/live`: reflects process liveness only.
- `/ready`: drives Kubernetes readiness, returning 2xx when the instance can accept routed workloads.
- `/health/details`: structured diagnostics covering each dependency, capability, latency, circuit state, and last successful check; restricted to authorized operators.
- `/metrics`: quantitative telemetry for alerts and rollout analysis.

Kubernetes HTTP probes primarily interpret HTTP status codes as pass/fail; they do not parse JSON like `{"status":"degraded"}`. If `/ready` returns 200 with a degraded body, the Pod remains Ready. When diagnostics convey degradation, they can return JSON with `overall=DEGRADED` on a separate endpoint or via explicit status conventions.

## 4. Health Checking Dependencies Without Adding Load

### 4.1. Shallow vs. Deep Checks

- **Shallow check:** verifies the process and local listeners respond fast.
- **Dependency check:** tests connectivity or minimal operations against a dependency.
- **Synthetic transaction:** executes a small representative business flow, such as writing/reading a probe record in a controlled environment/namespace.
- **Business signal:** measures real outcomes like order-creation success rates or confirmed payments.

Never run heavy synthetic transactions inside every kubelet probe. Probes run frequently across many replicas; querying DBs or multiple APIs each time can overload a dependency right when it is degrading.

### 4.2. Caching Dependency Check Results

A background checker can sample periodically and cache the latest results:

- Status and timestamp of the last check.
- Latency and error type.
- Consecutive success/failure counts.
- Circuit breaker state.
- Age of health data.

Readiness/diagnostics read this snapshot instead of firing bursts of concurrent requests to dependencies. Expired snapshots must transition to `UNKNOWN`, never automatically treated as healthy.

### 4.3. Timeouts, Thresholds, and Hysteresis

Health checks require:

- Timeouts shorter than normal request timeouts.
- Failure thresholds so single packet drops do not flip state.
- Success thresholds or recovery windows to avoid flapping.
- Cooldowns before flipping readiness/circuit states where appropriate.
- Jitter so replicas do not probe in lockstep.
- Separate bounded concurrency and connection pools for probes.

Do not set thresholds so high that prolonged degradation goes unnoticed, nor so low that transient glitches flip the entire fleet.

### 4.4. Policy Configuration Example

```yaml
healthPolicy:
  checks:
    database:
      criticalFor: [order-read, order-write]
      timeout: 250ms
      interval: 5s
      failureThreshold: 3
      recoverySuccesses: 5
    cache:
      criticalFor: []
      timeout: 100ms
      interval: 10s
      failureThreshold: 3
      recoverySuccesses: 3
      fallback:
        mode: stale-while-revalidate
        maxStaleness: 60s
    recommendation:
      criticalFor: []
      timeout: 150ms
      interval: 15s
      failureThreshold: 2
      fallback:
        mode: disable-feature
  readiness:
    includeProcessProgress: true
    includeOptionalDependencies: false
    failWhenNoCoreCapabilityAvailable: true
```

This illustrates an application policy configuration, not a standard Kubernetes schema. Timeouts, intervals, and thresholds must match real latency/SLOs, capacity, and dependency traits.

## 5. Graceful Degradation Behavior

Graceful degradation lets a service keep providing safe functionality when a dependency impairs. It must be designed before incidents rather than improvised by swallowing errors.

### 5.1. Conditional Fallbacks

Common fallbacks:

- Latest cache when origin data is slow.
- Verified snapshots for slowly changing data.
- Dropping recommendations, analytics, or enrichment.
- Persisting auxiliary tasks into durable queues/outboxes for later execution.
- Switching to read-only mode when writes are unsafe.
- Returning `202 Accepted` with a job ID when work is durably stored and processed asynchronously.

Each fallback must define activation criteria, max duration, data source, metrics, and expiration behavior.

### 5.2. Stale Data and Freshness Limits

Stale cache keeps experiences intact during slowdowns, yet is safe only if business rules tolerate data lag.

Examples:

- Product catalogs may tolerate 60-second cache staleness.
- Inventory may require near-real-time accuracy; stale data risks overselling.
- Account balances or payment statuses must not fall back to stale values if wrong decisions result.

Responses using stale data should record internal telemetry for `source_age`, cache hit/miss, and fallback reason. Expose staleness metadata to clients only when allowed by the API contract.

### 5.3. Never Fake Success

If the payment provider is unavailable, never return "payment successful" just to avoid request errors. Return `PENDING` if the intent is durably persisted and reconciled later; if processing cannot be guaranteed, return a retryable error or state that the feature is temporarily unavailable.

Fallbacks must never alter business semantics. Returning sparser data can be valid; returning a false success is not.

### 5.4. Feature Degradation by Capability

Isolate secondary features into independently toggleable modules/capabilities:

- Recommendations.
- Personalized ranking.
- Avatar/image enrichment.
- Analytics event enrichment.
- Notification dispatch.

When a corresponding dependency degrades, disable that capability and log the reason. Keep core flows running when safe.

## 6. Timeouts, Retries, and Retry Budgets

Degraded dependencies stretch requests, tying up thread/connection pools. Timeouts are the first line of resource defense.

### 6.1. Per-Hop Timeouts

Every request carries an overall deadline. Child dependency timeouts must be shorter than the parent's remaining deadline, leaving margin to serialize responses and log.

Example with a 1.5-second total deadline:

| Step | Illustrative Budget |
|---|---:|
| Gateway and authentication | 150 ms |
| Database query | 450 ms |
| Pricing API | 350 ms |
| Optional recommendation | 150 ms |
| Serialization/response margin | 200 ms |
| Headroom | 200 ms |

If every dependency sets an independent 2-second timeout, a request easily blows past its SLO and holds resources too long. Propagate deadlines/cancellations downstream rather than timing out only at the gateway.

### 6.2. Selective Retries

Retries fit only when:

- Errors are likely transient.
- Operations are idempotent or carry idempotency keys.
- Time remains in the request deadline.
- The dependency has capacity for retries.
- Retry counts are capped.

Never repeatedly retry validation, authorization, or schema errors. On timeouts, clients may not know whether the server committed; enforce idempotency or query state.

### 6.3. Exponential Backoff and Jitter

Example exponential delay with jitter:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Cap attempts and total retry duration. If all replicas retry in lockstep, a recovering dependency gets hit by a massive burst.

### 6.4. Retry Budgets

Cap total retries per request or retry ratio relative to baseline traffic. Once budgets exhaust, return controlled errors or queue work. Retry budgets stop minor errors from multiplying incoming load.

### 6.5. Avoiding Cascading Retries Across Tiers

If the gateway retries 3 times, service A retries 3 times, and service B retries 3 times, one request can trigger many downstream calls. Designate a single retry owner at an appropriate tier, propagate deadlines, and agree on maximum attempts.

## 7. Circuit Breakers and Bulkheads

### 7.1. Circuit Breakers

Circuit breakers stop calling a dependency once error rates/latency breach thresholds, giving it room to recover.

States:

- `CLOSED`: passes requests through and tracks results.
- `OPEN`: fails fast or returns fallbacks without adding load to the dependency.
- `HALF_OPEN`: admits a limited number of probes/requests to test recovery.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: errors/latency exceed threshold
    OPEN --> HALF_OPEN: open timeout expires
    HALF_OPEN --> CLOSED: probes succeed per criteria
    HALF_OPEN --> OPEN: probe fails
```

Configure circuit breakers per dependency and capability. Never use a single service-wide breaker when endpoints depend on different backends. Limit `HALF_OPEN` requests to prevent recovery storms.

### 7.2. Bulkheads

Bulkheads partition resources so one slow dependency cannot consume all workers/connections of a service:

- Separate thread pools for pricing or recommendation calls.
- Separate connection pools for database reads/writes where workloads justify it.
- Semaphores capping concurrent calls to a provider.
- Dedicated queues with explicit capacities and deadlines.

When a secondary dependency's pool fills, fail fast or fall back rather than starving the main API's workers.

### 7.3. Circuit Breakers Do Not Replace Timeouts

Breakers still need timeouts so single calls do not hold slots forever. Timeouts detect slow individual calls; breakers aggregate outcomes to decide whether to stop calling; bulkheads cap resource consumption. All three address related yet distinct problems.

### 7.4. Breaker Scoping

Key breakers by dependency endpoint/region/tenant when needed. Too-broad breakers trip every request when only one sub-API fails; too-narrow breakers fragment state and complicate observation. Scope breakers to independent failure domains.

## 8. Load Shedding and Backpressure

When dependencies lose capacity, services must shed incoming work before queues, thread pools, and connection pools run dry.

### 8.1. Request Prioritization

Classify traffic:

- Core transactions and high-SLO requests.
- Retryable user requests.
- Deferrable background jobs.
- Analytics, recommendations, and non-essential tasks.
- Health probes and control-plane operations.

Under overload, drop/pause low-priority classes first. Never let background jobs starve live transactions of database connections.

### 8.2. Backpressure

Backpressure slows producers when consumers/dependencies fall behind:

- Cap queue depth and concurrency.
- Reject enqueues when durable queues near capacity per policy.
- Return `429` or `503` with clear retry guidance.
- Include `Retry-After` when retry windows can be estimated.
- Pause consumers or reduce prefetch when downstream slows.

Never build unbounded queues to hide slow dependencies. Full queues signal the need for alerts, load shedding, or scaling.

### 8.3. Distinguishing Overload Errors from Functional Errors

A service may return degraded responses for recommendations while still completing order creation. Returning 503 on every request solely over a secondary feature means losing graceful degradation.

## 9. Designing Readiness Policies for Dependency Degradation

Readiness is a boolean at the endpoint/Pod level, whereas dependencies have multiple capabilities and states. Policies must pick meaningful thresholds.

### 9.1. Suggested Rules

1. Process deadlocked or unable to accept requests: liveness/readiness fail per cause.
2. Secondary dependency slow while fallbacks hold: readiness passes; secondary capability degrades.
3. Critical dependency fails on one instance while others stay healthy: fail readiness on the affected instance after threshold so traffic shifts to healthy ones.
4. Fleet-wide shared dependency fails: never restart all Pods; base readiness decisions on remaining serving capability and service-level policy.
5. Some capabilities still work: keep instances Ready if routing cannot split routes; return controlled errors for unavailable capabilities.
6. Telemetry untrustworthy: mark dependency `UNKNOWN`, alert, and fail-safe for high-risk actions.

### 9.2. Do Not Turn Readiness into a Naive Dependency Aggregator

A `/ready` endpoint calling 8 dependencies sequentially and failing if any single one errors can:

- Lengthen probe durations and trigger timeouts.
- Generate health-check bursts against dependencies.
- Let an optional dependency take down all Pods.
- Cause flapping when one dependency flickers.
- Trigger feedback loops: slow dependency → Pod NotReady → traffic shifts onto fewer Pods → remaining Pods slow down too.

Instead, readiness reads sampled states, evaluates core capabilities and local saturation, while diagnostics present full dependency health.

### 9.3. Deployment Probe Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
```

Endpoints here carry distinct semantics: `/live` does not query DB/cache; `/ready` evaluates process progress, local saturation, and core capabilities per policy; `/startup` confirms initialization completed. Replace digests and parameters with values validated in real environments.

## 10. Example: Slow Cache While Database Remains Healthy

Suppose `catalog-api` uses a database as source of truth and Redis for speed. Redis p99 spikes from 5 ms to 800 ms, timing out on 15% of requests. The database stays healthy yet lacks capacity for 100% of traffic if every request misses cache simultaneously.

### 10.1. Inappropriate Behavior

- Readiness fails on all Pods just because Redis is slow.
- Liveness calls Redis and restarts every Pod.
- Every request retries Redis repeatedly before falling back to the database.
- Cache misses unleash query bursts that overload the database.

### 10.2. Engineered Behavior

1. Background health checker detects Redis `DEGRADED` via latency/error windows.
2. Redis circuit breaker switches `OPEN` once threshold trips.
3. Cache client fails fast instead of waiting out long timeouts per request.
4. Serve bounded stale cache—say, 60 seconds if business rules allow.
5. Cap database read concurrency on cache misses with request budgets and backpressure.
6. Disable or degrade non-essential cache-dependent features.
7. Readiness keeps passing while the service serves catalog safely via fallbacks with sufficient local capacity.
8. Diagnostics report `redis=DEGRADED`, while metrics track stale responses, fallback rates, DB QPS, and latency.

### 10.3. When the Database Starts Feeling Load

If fallbacks push DB QPS and p99 past guardrails:

- Lower fallback concurrency.
- Return 503/429 for non-essential or unservable requests.
- Use stale cache only within approved time bounds.
- Preserve capacity for core endpoints.
- Alert operators and pause rollouts if degradation started alongside a release.

Never turn Redis degradation into a database outage via unbounded fallbacks.

## 11. Example: Payment Provider Partially Timing Out

A payment provider times out on 20% of requests in EU while working fine in APAC. `checkout-api` can use multiple providers or place payment intents in pending state if the business contract allows.

### 11.1. Classifying Outcomes

- Explicit provider decline: business rejection; do not retry like a network error.
- Provider timeout: unknown whether processed; query state by idempotency key before retrying.
- Provider 5xx: potentially transient; bounded retries per policy.
- Provider throttling: reduce concurrency and honor retry guidance.
- Regional provider outage: fail over to backup provider only if tokenization, currency, idempotency, and routing policies match.

### 11.2. Avoid Fake Fallbacks

Never mark payments succeeded just because the request was sent. You can store `PAYMENT_PENDING` if the intent is durably persisted and a worker reconciles it. APIs must represent pending states clearly so clients avoid duplicate orders or premature fulfillment.

### 11.3. Readiness

If the payment provider fails while checkout still handles carts, order views, or alternative payment methods, readiness need not fail the whole Pod. Gateways/apps should selectively reject capabilities tied to the impaired provider.

## 12. Observing Degraded States

Health endpoints show recent state; metrics and traces reveal impact scope and trends.

### 12.1. Per-Dependency Metrics

| Metric | Meaning |
|---|---|
| `dependency_request_duration_seconds` | Latency per dependency/operation |
| `dependency_requests_total{result}` | Success, timeout, 5xx, throttled counts |
| `dependency_health_state` | Healthy/degraded/unavailable/unknown per snapshot |
| `dependency_health_snapshot_age_seconds` | Age of latest health check |
| `circuit_breaker_state` | Closed/open/half-open |
| `circuit_breaker_rejected_total` | Calls failed fast by breaker |
| `fallback_total{reason}` | Fallback invocations and reasons |
| `fallback_data_age_seconds` | Age of fallback data |
| `bulkhead_in_use` | Active slots/concurrency |
| `bulkhead_rejected_total` | Calls rejected by resource caps |
| `request_shed_total{class}` | Shed requests by traffic class |
| `queue_lag_seconds` | Asynchronous work lag |
| `business_success_rate` | Business completion ratio |

Metric names are illustrative. Keep label cardinality bounded (dependency, region, operation, result); never use raw customer IDs, request IDs, or dynamic URLs as labels.

### 12.2. Alerting on SLOs and Symptoms

Alerts should combine:

- Rising p95/p99 latency.
- Rising error/timeout rates.
- Falling business success rates.
- Rising thread pool, connection pool, CPU, or queue saturation.
- Prolonged open circuit breakers.
- Fallback rates or stale data ages breaching limits.
- Stale dependency health snapshots.

A bare "dependency down" alert does not show impact. You need to know which request classes suffer, in which regions, and whether fallbacks still hold SLOs.

### 12.3. Separating Symptoms from Causes

Rising API latency can stem from slow databases, cache misses, retry storms, or saturated thread pools. Per-dependency traces, remaining timeout budget logs, and pool metrics pinpoint root causes. Never merely add replicas when a dependency is the bottleneck.

## 13. Health Gates for Deployments

During rollouts, health gates must catch releases that amplify dependency usage or alter fallback behavior.

### 13.1. Canary by Dependency Metrics

At 5% candidate traffic, compare stable vs. candidate:

- Per-dependency latency and errors.
- Average downstream calls per request (catching retry amplification).
- Cache hit ratios and stale fallback rates.
- Database QPS, pool saturation, and lock waits.
- Circuit breaker open/reject rates.
- Business success rates.

A candidate can return HTTP 200 yet generate 5× database queries due to a broken cache key. Checking Pod readiness alone misses this completely.

### 13.2. Pause or Rollback

Pause rollouts when:

- Dependency saturation rises alongside candidate traffic.
- Error budget burn exceeds thresholds.
- Fallback/stale responses breach business limits.
- Candidate circuit breakers open more often than stable.
- Candidate increases queue lag or downstream errors.

Roll back binaries if regressions stem from new code and older versions remain data/config compatible. If an independent dependency outage occurs, pause/hold the rollout and address the dependency; rollbacks will not fix external outages.

### 13.3. Recovery Gates

Do not promote immediately after a dependency passes a single probe. Wait across multiple stable windows, keep half-open concurrency low, inspect backlogs and stale data, then ramp traffic in small waves.

## 14. Recovering After Degradation

A dependency flipping from degraded to healthy does not mean the system fully recovered. Backlogs, cache invalidations, stale connection pools, or pending requests may remain.

### 14.1. Recovery Sequence

1. Verify dependency stability across multiple latency/error windows.
2. Transition circuit breakers to `HALF_OPEN` and admit limited probe requests.
3. Ramp concurrency in small steps if probes succeed.
4. Refresh connection pools if old connections faulted, adding jitter to avoid reconnect storms.
5. Taper off fallbacks and verify data freshness.
6. Drain queue backlogs under rate limits; prioritize tasks by age and business value.
7. Reconcile pending transactions or uncertain side effects.
8. Return circuit breakers to `CLOSED` once criteria pass.
9. Re-enable shed capabilities and monitor SLOs.

### 14.2. Avoid Reopening All Traffic at Once

If 100 Pods reconnect and bypass stale caches within the same second, the dependency can overload again. Use jitter, gradual ramp-ups, pool warm-up, and concurrency caps.

### 14.3. Handling Backlogs

Queue lag may keep climbing even after dependencies heal because workers stay concurrency-capped. Scale consumers up slowly and ensure:

- Side effects are idempotent.
- Old messages remain compatible with current consumers.
- Retries/DLQs do not loop.
- Databases and providers have headroom for background plus live traffic.
- Backlog draining does not push user latency beyond SLOs.

## 15. Lab Exercise: Dependency Degraded Rather Than Unavailable

Practice in staging with mocked dependencies or controlled fault injection. Never deliberately slow down production dependencies.

1. **Build a sample service.** Include a main API, cache, database, and an optional dependency like recommendations.
2. **Record baseline.** Measure p50/p95/p99, error rate, cache hits, DB QPS, active connections, and business success rate.
3. **Inject partial degradation.** Increase cache latency or fail 10–20% of requests while letting others succeed.
4. **Inspect health endpoints.** Confirm `/live` stays passing; `/ready` reflects core serving capability; diagnostics report the dependency degraded.
5. **Test fallbacks.** Enable stale cache or disable recommendations; verify freshness bounds and response contracts.
6. **Test timeouts/retries.** Increase dependency latency; verify request deadlines, retry budgets, and jitter.
7. **Test circuit breakers.** Drive breakers from CLOSED to OPEN to HALF_OPEN; verify probe/concurrency caps.
8. **Test bulkheads.** Slow down the secondary dependency; confirm the main API pool keeps capacity.
9. **Simulate overload.** Raise traffic until queues/pools near limits; verify priority-based backpressure/load shedding.
10. **Run Canary.** Route partial traffic to a candidate; compare downstream QPS, fallback rates, breaker states, and business metrics against stable.
11. **Recover dependency.** Restore normal latency/errors; confirm gradual ramp-up, cache freshness, and backlog drain.
12. **Report.** Record probe states, readiness, errors, latency, fallbacks, retry amplification, and recovery times.

Recording table:

| Metric | Healthy Baseline | Degraded | Recovering |
|---|---:|---:|---:|
| Dependency p95/p99 latency | … | … | … |
| Dependency timeout/error rate | … | … | … |
| `/live` result | … | … | … |
| `/ready` result | … | … | … |
| Diagnostics state | … | … | … |
| Business success rate | … | … | … |
| Fallback/stale response rate | … | … | … |
| Circuit breaker state | … | … | … |
| Retry amplification | … | … | … |
| DB/connection pool saturation | … | … | … |
| Queue lag/backlog | … | … | … |
| Recovery ramp duration | … | … | … |

**Completion criteria:** learners prove dependencies can degrade while processes stay alive; readiness does not fail merely over optional dependencies; requests hitting impaired dependencies time out/fall back/load shed cleanly; core resources are not exhausted; and recovery triggers no fresh load spikes.

## 16. Checklist for Health Check Design Under Dependency Degradation

- [ ] Built a dependency matrix by capability and request class.
- [ ] Defined business-approved fallbacks along with freshness bounds.
- [ ] Liveness does not depend on external dependencies in ways causing restart storms.
- [ ] Readiness reflects serving capability and local saturation, not failing over optional dependencies.
- [ ] Dependency health checks use timeouts, intervals, thresholds, hysteresis, and jitter.
- [ ] Probes run no heavy queries or bursts against weakened dependencies.
- [ ] `UNKNOWN` state exists for stale/missing telemetry.
- [ ] Every downstream call enforces a timeout inside the request deadline.
- [ ] Retries are bounded with backoff/jitter, idempotency, and retry budgets.
- [ ] Circuit breakers implement `CLOSED`/`OPEN`/`HALF_OPEN` and probe caps.
- [ ] Bulkheads isolate resources for critical vs. secondary dependencies.
- [ ] Load shedding and backpressure define priorities, queue caps, and retry guidance.
- [ ] Never fake success for payments, authorization, or critical workflows.
- [ ] Metrics cover latency, errors, saturation, fallback age, breakers, queue lag, and business success.
- [ ] Canary gates compare dependency load and business metrics across stable/candidate.
- [ ] Recovery enforces gradual ramp-up, pool warm-up, and backlog control.
- [ ] Rehearsed partial failures, fleet-wide shared dependency incidents, and telemetry loss.

**Operational principle:** when a dependency degrades, evaluate which capabilities remain safe to serve. Keep processes alive while they still advance; pull instances from traffic only when readiness genuinely cannot serve assigned workloads. Use timeouts, retry budgets, circuit breakers, bulkheads, and fallbacks to contain blast radius, then ramp traffic back up slowly once dependencies stabilize.
