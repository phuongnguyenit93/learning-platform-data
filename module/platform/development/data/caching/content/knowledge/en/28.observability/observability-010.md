# Designing Alerts Based on User Impact and Source Load

> **Chapter:** Observability  
> **Module:** DATA_CACHING  
> **Scope:** Designing alerts based on user experience and data-source capacity when an application uses Caffeine L1, Redis L2, Spring Cache, CDN/HTTP cache, TTL, eviction, invalidation, and cache stampede protection. Focuses on paging on actionable incidents rather than monitoring cache hit ratio in isolation.

## Learning Objectives

After this lesson, you will be able to:

1. Translate business goals and SLOs into alerts for errors, latency, stale data, incorrect access denials, and source load.
2. Distinguish **symptoms from causes**: a drop in hit rate, Redis misses, evictions, or TTL expirations are not necessarily incidents for users.
3. Design measurement across the CDN → Spring API → Caffeine L1 → Redis L2 → DB/source layers with clear denominators and measurement conditions.
4. Calculate expected source query load from conditional hit rates; distinguish DB QPS, pool wait, CPU, connection saturation, and retry amplification.
5. Configure alerts using error-budget burn rates, multiple time windows, capacity-based thresholds, and context-aware suppression.
6. Write illustrative PromQL for request error rate, latency histograms, Redis failures, L1/L2 hits, cache bypass, and DB overload.
7. Measure freshness via source revision/age instead of treating Redis TTL or HTTP `Age` as proof of fresh data.
8. Use dashboards and alert grouping to route on-call engineers to the right runbook and avoid alert storms when Redis or the CDN fails.
9. Handle metric labels and logs safely, avoiding putting raw cache keys, user IDs, tokens, or PII into the observability system.
10. Test and rehearse alerts across cold cache, hot-key stampede, Redis outage, invalidation race, DB saturation, stale permission, and CDN purge scenarios.

## 1. Cache Alerts Must Answer: What Impact Do Users Experience?

A system might report:

```text
Redis cache hit ratio dropped from 94% to 68%.
Caffeine eviction count increased.
CDN MISS grew 3x.
```

These signals can be completely normal after a deployment, a traffic mix shift, or scheduled TTL expirations. Meanwhile, if the Redis hit ratio remains at 99% while the application serves profiles lacking permission checks or stale price data, a severe incident may not show up in the hit ratio at all.

A more useful alert message:

```text
Catalog GET p99 > 300ms for 8 minutes,
DB source reads 1,950/s while safe budget is 1,600/s,
Redis L2 timeout increased during same window.
Runbook: cache-to-source overload.
```

Or:

```text
After policy revocation commit, synthetic request by revoked viewer
still returns private fields; security correctness alarm.
```

**Principle:** place urgent alerts on **user-visible symptoms, correctness violations, or source capacity risk**; cache-tier signals serve as cause-routing aids and risk predictors once clear actionable thresholds exist.

## 2. Goals of DATA_CACHING and the Failure Impact Model

In DATA_CACHING, caching reduces latency and source load while requiring control over correctness, freshness, and capacity. In observability, there are four outcome groups:

| Group | Question to Answer | Symptoms |
| --- | --- | --- |
| **Availability** | Do requests succeed according to contract? | 5xx, timeouts, overload/rejections |
| **Latency** | Are users waiting too long? | p95/p99, slow request ratio |
| **Correctness/Freshness** | Are results accurate and sufficiently fresh? | stale revisions, wrong permissions, incorrect negative 404 |
| **Source safety** | Is the DB/origin overloading from misses/refills? | QPS, pool saturation, queue wait, throttling |

A fifth dimension is cost, typically used for trend evaluation and capacity planning rather than paging on every small fluctuation.

### Example Constraints

Hypothetical system:

- Public catalog: GET success 99.95% over a rolling 30-day window.
- 99% of requests under 250 ms over a rolling 30-day window.
- Catalog tolerates data staleness up to 30 seconds after an update, with a verifiable source revision path.
- Checkout price must never use a stale copy for decision-making.
- The DB has a maximum headroom of 1,500 source reads/s during peak hours.
- Permission revocation must be enforced according to the security contract, independent of Redis TTL.

Each target requires a specific **measurement source** and route/service scope. The numbers above are design examples, not universal standards.

## 3. Read Path Diagram and Telemetry Instrumentation Points

```mermaid
flowchart LR
    B["Browser / client"] --> C["CDN / HTTP cache"]
    C -->|MISS / revalidate| A["Spring Boot API"]
    A --> Z["Authentication / Authorization"]
    A --> L1["Caffeine L1"]
    L1 -->|MISS| L2["Redis L2"]
    L2 -->|MISS / ERROR| S["DB / source"]
    S --> L2
    L2 --> L1
    L1 --> A
    A --> C
    C --> B
```

To understand impact, each layer must be observed without mixing denominators:

- Browser/CDN request throughput, status, response latency, bytes, and cache status.
- Actual origin requests passing through Spring Boot.
- Caffeine L1 lookups/hits/misses/evictions.
- Redis L2 lookups **among requests that missed L1**, hits, misses, timeouts, and command latency.
- DB reads caused by cache misses/fallbacks, queue/pool wait, CPU/I/O, and lock latency.
- Invalidation/outbox/generation propagation and the response's source revision.
- API route/tenant tier/data classification to attach user impact.

**A CDN HIT does not pass through Spring Boot**, so an origin request histogram cannot represent the entire client experience if the CDN handles a large share of traffic. Edge metrics or synthetic probes must be combined with origin telemetry.

## 4. Prioritizing Signals by Actionability

| Tier | Signal | Why Useful |
| --- | --- | --- |
| Page/incident | High SLO error-budget burn | Users are losing availability/latency budget |
| Page/incident | Dangerous source QPS/DB pool + rising latency/errors | Cache failure may take down the source system |
| Page/security | Unauthorized access or critical stale data detected | Correctness/security cannot be solved by adding cache |
| Ticket/warning | Outbox invalidation lag exceeds risk window | Risk of serving stale data |
| Ticket/warning | Sustained drop in conditional hit ratio | Capacity/key/TTL analysis may be needed |
| Dashboard | Redis memory, evictions, Caffeine estimatedSize | Diagnostic signals, not an incident by default |
| Dashboard | Cold-start MISS spike after deploy | Can be an expected state |
| Dashboard | CDN 304/HIT ratio | Bandwidth efficiency and origin load |

### Do Not Page on Every Cache Metric

If a valid workload shift moves hit ratio from 95% → 75% while API latency still meets its SLO and the DB has ample headroom, paging at 2 a.m. rarely helps users. Create tickets/monitors for trends and capacity, and only escalate severity when a defined impact or collapse risk threshold is crossed.

## 5. Golden Signals and How Caching Can Skew Measurements

Common golden signals:

1. **Latency:** end-to-end request latency and dependency latency.
2. **Traffic:** requests/s by service/route.
3. **Errors:** failed requests, timeouts, consistency violations.
4. **Saturation:** DB/Redis/pool/queue/CPU/memory approaching limits.

In cached systems, average latency can look low because 99% HITs are very fast while 1% MISSes take 3 seconds. p99 (and slow request ratio) reveals the affected user group; even p99 can hide a smaller affected segment below p99 if traffic mixes differ.

Example:

```text
99.2% requests: 4ms cache hit
0.8% requests: 1,500ms DB read
Average ~16ms
p99 may still stay near the hit region because 0.8% < 1%.
```

This is an illustrative distribution; exact percentiles depend on calculation method and sample count. You should measure **the ratio of requests exceeding a deadline** (e.g., >250 ms) alongside p95/p99, especially when a request type is rare yet critical.

## 6. Distinguishing SLI, SLO, Alert, and Dashboard

- **SLI (Service Level Indicator):** measured value, e.g., proportion of catalog GETs served successfully within 250 ms.
- **SLO (Service Level Objective):** target, e.g., ≥99.9% over a rolling 30 days.
- **Error budget:** the fraction of requests permitted to miss the SLO within the window.
- **Alert:** an actionable condition to prevent or mitigate an SLO violation or source exhaustion.
- **Dashboard:** a place to display data, not an on-call paging policy in itself.
- **Runbook:** steps for diagnosis, mitigation, and verification.

### Example Outcome-Based SLI

For `GET /catalog/{id}`, a request can be counted as good when:

- It returns a valid business result.
- The HTTP request completes within the latency target.
- No server/dependency error caused the request to fail.

If a product truly does not exist, HTTP 404 can be a **correct** result and should not automatically count as an availability failure. However, a 404 caused by a Redis timeout mis-mapped to NOT_FOUND is a failure. An SLI must be defined from **business semantics**, not just a status-code regex.

## 7. Conditional Hit Ratio: Understanding the Right Denominator

There are three distinct ratios:

\[
H_{L1}=
\frac{\text{L1 hits}}{\text{L1 eligible lookups}}
\]

\[
H_{L2\mid missL1}=
\frac{\text{L2 hits}}{\text{L2 eligible lookups after L1 miss}}
\]

\[
H_{\text{overall}}=
1-(1-H_{L1})(1-H_{L2\mid missL1})
\]

The composite formula assumes every L1 miss goes to L2, every L2 hit serves validly, and no bypass/error/negative semantics alter the denominator.

### Example

L1 hit 80%, Redis L2 hit 90% **among L1 misses**:

\[
H_{\text{overall}}=1-0.2\times0.1=0.98=98\%
\]

At 20,000 eligible reads/s, ideal DB demand from double misses:

\[
Q_{\text{DB}}=20,000(1-0.98)=400/s
\]

If a Redis outage makes L2 unavailable, DB fallback **demand** rises to 4,000/s even while L1 stays at 80% hit. This is demand, not necessarily actual QPS if budgets/load shedding are in place.

**Do not divide Redis hits by total API requests** and call it the "Redis hit rate"; CDN hits, L1 hits, and cache bypasses change the denominator.

## 8. Defining Outcomes for Accurate Measurement

A cache lookup should have an explicit outcome:

| Outcome | Meaning | Which Metric Counts It? |
| --- | --- | --- |
| `HIT_VALID` | Valid entry found and used | valid hit |
| `MISS` | Key absent or TTL expired | miss |
| `NEGATIVE_HIT` | Source-confirmed absent, still valid | negative hit |
| `HIT_STALE_REJECTED` | Value present but revision/visibility insufficient | stale rejected |
| `BYPASS` | Intentionally uncached (private/policy/canary) | separate bypass |
| `ERROR_TIMEOUT` | Redis network/command timeout | dependency error |
| `ERROR_DESERIALIZE` | Unreadable value/schema | payload/schema error |
| `CIRCUIT_OPEN` | Not allowed to call Redis because breaker is open | blocked call |
| `FALLBACK_SOURCE` | Attempted source after miss/error | source load |
| `FALLBACK_REJECTED` | No source permit/deadline | protection signal |
| `STALE_SERVED_ALLOWED` | Served stale within allowed window | permitted stale |
| `ACCESS_DENIED` | Caller lacks permission | security/business outcome |

**MISS does not equal Redis error.** Treating every MISS as a failure can trip the circuit breaker by mistake; treating every timeout as a MISS will raise source QPS while the dashboard still reports Redis as "healthy".

## 9. Weighing Hit Ratio by Region and Access Pattern

Two cache regions with the same 80% HIT rate can have very different value:

- Region `publicCatalog`: each miss triggers a complex DB query with multiple joins.
- Region `featureFlagStatic`: each miss is a 0.1 ms computation.
- Region `privateProfile`: per-viewer caching may not be worthwhile due to low reuse and permission risk.
- Region `inventoryDisplay`: high HIT but excessive staleness harms the user experience.
- Region `negativeCustomer`: many valid negative hits, but can mask source errors if mapped incorrectly.

Always evaluate hit ratio alongside:

1. Request volume and eligible lookup count.
2. Cost per miss (CPU, I/O, latency, bytes).
3. Freshness and correctness classification.
4. Region/schema deployment changes.
5. Evictions/TTL/memory pressure.
6. Bypass and error rates.
7. Fallback path when the source is constrained.

**Hit ratio is an optimization metric, not a standalone user SLO.** A change that lowers hit rate while reducing data staleness as required can be the right decision.

## 10. Measurement Sources That Must Be Distinguished

| Source | Measures Well | Limitations |
| --- | --- | --- |
| Spring MVC/WebFlux HTTP server metrics | Origin latency/error/traffic | Excludes CDN HITs that never reach origin |
| Spring Cache/Micrometer cache metrics | Hit/miss/eviction depending on provider and binder | Does not automatically reflect full L1→L2 semantics |
| Caffeine StatsCounter | Local hits/misses/evictions/load | Per process; resets on restart |
| Redis INFO/latency/commandstats | Server memory/commands/network | Unaware of every business key/scope |
| Redis client telemetry | Timeout/connection/pool/command latency | Does not represent total DB cost |
| DB/exporter/tracing | Actual query time, pool wait, CPU, locks | Cannot identify cache-key root cause alone |
| CDN provider | Edge hit, MISS, egress, purge jobs | Tags/status semantics are vendor-specific |
| Application revision probes | End-to-end freshness/security | Probe coverage does not cover every resource |
| Logs/traces | Correlation and root cause | Sampling/PII/retention require management |

**Do not compare counters across layers as if they share the same request sample set.** Redis `keyspace_hits` may include commands from multiple services/regions, while an API metric may only track catalog. Align units and scopes before drawing conclusions.

## 11. Measuring User Impact with Good/Bad Requests

Instead of treating all 4xx responses as errors, the application can define a simple SLI counter:

```text
app_user_request_outcomes_total{
  service="catalog",
  route="GET /catalog/{id}",
  outcome="good|bad"
}
```

A request is `bad` when it fails a **published** requirement: for example, 5xx, timeout, or response exceeding the latency deadline, whereas a legitimate 404 is not counted as bad. If availability and latency SLOs are designed separately, keep **two separate SLIs** to avoid double-counting the same request in one sum.

Example 5-minute bad-request ratio in PromQL (a series **custom-instrumented** by the app, not a default metric):

```promql
sum(rate(app_user_request_outcomes_total{
  service="catalog", outcome="bad"
}[5m]))
/
sum(rate(app_user_request_outcomes_total{
  service="catalog", outcome=~"good|bad"
}[5m]))
```

The formula needs a **sufficient traffic** condition and handling for when the denominator is 0; never treat NaN/absent as "OK". For low-traffic systems, synthetic checks or count-based windows can be more meaningful than short-term rates.

### Why Use Route Templates?

Use `route="GET /catalog/{id}"` instead of `route="/catalog/p17"` to avoid millions of time series, ID leaks, and fragmented histograms. Endpoint class/tenant tier, if needed, should be low-cardinality labels governed by a data-classification policy.

## 12. Error-Budget Alerting: From SLO to Burn Rate

If the availability SLO is **99.9% over 30 days**, the error budget fraction is:

\[
E = 1 - 0.999 = 0.001 = 0.1\%
\]

The burn rate in a window equals:

\[
B=\frac{\text{observed bad-request ratio}}{E}
\]

For example, if the bad-request ratio over 1 hour = 1.44%:

\[
B=\frac{0.0144}{0.001}=14.4
\]

If sustained, 1 hour consumes:

\[
14.4 \times \frac{1}{30\times24}
=0.02
=2\%
\]

of the 30-day error budget.

**Burn rate turns raw errors into error-budget exhaustion risk**, making it better suited for paging than raw Redis miss alerts. However, measurements must be tied to actual routes/user cohorts; the wrong denominator leads to the wrong severity.

## 13. Multi-Window, Multi-Burn-Rate: Fast Detection and Noise Reduction

A reference configuration for a 99.9%/30-day SLO:

| Type | Long Window | Short Window | Burn Threshold | Meaning |
| --- | --- | --- | ---: | --- |
| Fast burn | 1 hour | 5 minutes | 14.4× | Severe errors, page quickly |
| Slow burn | 6 hours | 30 minutes | 6× | Sustained trend, requires intervention |
| Lower urgency | 3 days | 6 hours | 1× | Ticket/capacity review depending on policy |

These thresholds are **common examples illustrating the principle**; tune them based on SLO window, paging policy, user volume, and incident cost rather than treating them as universal constants.

For fast burn, require **both the long and short windows to exceed the threshold**: the long window confirms meaningful impact, and the short window confirms the error is still ongoing. This reduces alerting when a brief spike has already ended but still elevates the long-window average.

### Be Careful with Low Volume

An endpoint with 2 requests/hour and 1 error yields a 50% bad ratio, yet a single error may not warrant paging the entire team. Add a minimum event count or synthetic critical-flow check and evaluate criticality. Conversely, a permission/security violation may require immediate alerting even on a single verified occurrence.

## 14. Sample PromQL: Recording Windowed Burn Rates

Assume the application emits the counter:

```text
app_user_request_outcomes_total{service,route,outcome="good|bad"}
```

Illustrative recording rules:

```yaml
groups:
  - name: catalog-slo
    interval: 30s
    rules:
      - record: catalog:bad_ratio:rate5m
        expr: |
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome="bad"}[5m]))
          /
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome=~"good|bad"}[5m]))
      - record: catalog:bad_ratio:rate1h
        expr: |
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome="bad"}[1h]))
          /
          sum(rate(app_user_request_outcomes_total{service="catalog",outcome=~"good|bad"}[1h]))
      - alert: CatalogFastErrorBudgetBurn
        expr: |
          (catalog:bad_ratio:rate5m > 0.0144)
          and
          (catalog:bad_ratio:rate1h > 0.0144)
        for: 2m
        labels:
          severity: page
          team: catalog
        annotations:
          summary: "Catalog SLO is burning error budget rapidly"
          runbook_url: "https://docs.example.test/runbooks/catalog-slo"
```

**This is an illustrative configuration**: `docs.example.test` is a placeholder URL, and metrics and recording rules must match your real Prometheus/Alertmanager setup. A warning/critical policy should also consider volume gates and the distinction between good and bad requests.

### Checking the Denominator

If `good` and `bad` series do not exist when traffic is zero, PromQL may emit no sample rather than zero. Add a separate rule for **absence of telemetry** and traffic minimums instead of blindly adding `clamp_min(...,1)`, which can produce misleading ratios.

## 15. Alerting on Request Latency: Histograms and Slow Ratios

For request latency, histograms enable aggregating across pods and computing the fraction exceeding a threshold.

Assume the exporter emits a classic histogram:

```text
http_server_requests_seconds_bucket{
  service="catalog",
  uri="/catalog/{id}",
  method="GET",
  le="0.250"
}
http_server_requests_seconds_count{...}
```

Actual names and labels depend on Spring Boot/Micrometer/OTel/Prometheus configuration; this is an example convention.

Ratio of requests taking longer than 250 ms:

```promql
1 -
(
  sum(rate(http_server_requests_seconds_bucket{
    service="catalog", uri="/catalog/{id}",
    method="GET", le="0.25"
  }[5m]))
  /
  sum(rate(http_server_requests_seconds_count{
    service="catalog", uri="/catalog/{id}",
    method="GET"
  }[5m]))
)
```

This formula computes the ratio over **observed requests reaching the Spring origin**. Do not infer that this equals total CDN-to-client latency. If the CDN serves most traffic, add edge/browser RUM metrics or synthetic probes.

### p99 from a Classic Histogram

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      service="catalog", uri="/catalog/{id}", method="GET"
    }[5m])
  )
)
```

Histogram quantile is an **estimate** affected by bucket boundaries and data distribution. Never average per-pod p99 values to produce a fleet p99; merge buckets first and then compute. With native histograms or bucketless metrics, PromQL must be adapted to the actual instrument.

## 16. Alerting on Source Load: QPS Must Pair with Saturation

A DB capable of handling 2,000 reads/s does not mean 2,001/s must always page: query cost, DB caching, I/O, and background workload vary. Conversely, 1,500/s with expensive slow joins may already exhaust CPU/pools.

Combine:

- DB/source read request rate.
- Query latency p95/p99.
- Active/idle/pending connections, pool acquisition wait.
- CPU, disk I/O, lock contention, replication lag.
- DB timeouts/rejects, transaction queueing.
- Redis L2 errors/miss spikes and Caffeine L1 hits/evictions.
- API errors/slow request ratio.

### Two Alert Groups

**Early warning:** DB read QPS stays near the capacity limit for a period and headroom shrinks, even before user impact is obvious. Prioritize warning or paging according to assessed imminent risk.

**User-impact incident:** DB pool wait/timeouts and API latency/5xx degrade simultaneously. This is a page likely requiring immediate action.

**Do not equate QPS with utilization:** a source may serve 5,000 cheap index lookups/s yet only 500 expensive scans/s. Measure weighted source work/CPU time, query class, and queue time to refine limits.

## 17. Alerting on Cache-Miss Amplification by Source Load

Let:

- \(Q\): cache-eligible requests/s.
- \(H_1\): L1 valid hit ratio.
- \(H_2\): L2 conditional valid hit ratio.
- \(B\): fraction of L1 misses bypassing Redis or encountering Redis unavailable.
- \(F\): source fallback rate capped by admission/bulkhead controls.

Simple model without bypass/errors:

\[
Q_{\text{source,demand}}
=Q(1-H_1)(1-H_2)
\]

In practice, however, **count actual source calls** rather than estimating solely from hits, because:

- Redis timeout → source fallback even when the key exists.
- Intentional cache bypass → source calls outside the L2 sample.
- Refresh-ahead/prefetch creates source calls not driven directly by user misses.
- Duplicate concurrent loaders may load the same key.
- Negative caching and source errors change call counts.
- Cache write errors can cause repeated misses across multiple requests.

A suitable metric:

```text
cache_source_load_attempts_total{
  service,region,reason="l1_l2_miss|redis_error|bypass|refresh|reconcile"
}
```

And:

```text
cache_source_load_outcomes_total{service,region,outcome="success|timeout|error|denied_budget"}
```

**Alerting solely on "Redis hit dropped" does not directly reflect source load** if the source is protected by single-flight, rate limiters, or request rejections.

## 18. Metrics for Source Permits and Load Shedding

Proper cache failure protection can keep **actual DB QPS below the limit** while rejecting many user requests because the source budget is exhausted. Therefore, you cannot conclude the system is healthy just because DB QPS looks safe.

Measure:

- `source_fallback_demand_total`: number of attempts wanting to load the source.
- `source_fallback_permitted_total`: number of attempts granted a permit.
- `source_fallback_denied_total`: number of attempts rejected.
- `source_fallback_wait_seconds`: time spent waiting for a permit.
- `source_requests_inflight`: concurrency.
- `source_queue_depth`: queue depth.
- `source_pool_timeout_total`: connection acquisition timeouts.
- `user_response_rejected_total{cause="source_budget"}`: user impact.

### Example

```text
Redis outage:
  Source demand = 8,000/s
  Source allowed = 1,000/s
  Source denied  = 7,000/s
  DB QPS stable  = 1,000/s
  API 503 rate   = 7,000/s (if no safe fallback exists)
```

A dashboard looking only at DB QPS will look "fine" while the user availability SLO is breaking. **Source protection and user experience must be monitored together**.

## 19. Cache Stampede and Multi-Key Expiration Signals

Cache stampede on **one hot key**:

- Many concurrent requests MISS together.
- Redis is healthy and returns nil.
- The DB handles multiple loads for the same logical key.
- Per-key single-flight is weak or inactive.

Cache avalanche across **many keys**:

- Mass TTL expiration or purge-all.
- Many distinct keys begin missing.
- Global source QPS rises; per-key single-flight alone is insufficient.
- Can appear right after deploy/restart/flush.

### Diagnostic Signals

- Rising conditional L1/L2 MISS rate.
- Rising source loads per unique key/time window for a hot key (do not put raw keys into Prometheus labels).
- Single-flight waiter count/collapsed loads.
- Cache fill latency and source budget denials.
- Redis evicted_keys delta or key expiration rate.
- Outbox/purge operation volume.
- DB pool wait/slow queries.
- API p99/5xx/429/503.

**Do not page on "many expired keys"** if the system remains within SLO and capacity; however, if source headroom drops quickly and the refill queue grows large, alert on risk.

## 20. Redis Health Alerts: When Is It a Root-Cause Signal?

Useful Redis metrics:

| Signal | May Indicate | Does Not Prove |
| --- | --- | --- |
| Command timeout/connection error | Dependency unavailable/degraded | DB is already overloaded |
| Command p95/p99 | Redis slower than baseline | Which user requests are affected |
| Used memory/maxmemory | Capacity near ceiling | All evictions are errors |
| Evicted keys/s | Eviction from maxmemory policies | Whether hit-ratio drop is harmful |
| Keyspace hits/misses | Server-level cache effectiveness | Per-region conditional hit |
| Connected clients / blocked clients | Concurrency/resource pressure | All client errors stem from Redis CPU |
| Network in/out | Traffic/egress cost | Latency or freshness |
| Replication lag/failover | Possibility of reading stale replicas | Source revision of every key |
| Circuit breaker OPEN/HALF_OPEN | Client is self-protecting | Redis is definitely down |
| Redis cluster slot/redirect errors | Routing/topology issue | Cache needs to be flushed |

### Alert Grouping

A Redis outage can trigger 40 pod-specific errors, hundreds of route alerts, and a DB warning. Group by failure domain, service, and incident context to page the right owner, then use route-level metrics for blast-radius analysis. Do not silence all user-impact SLOs simply because a Redis root-cause alert exists.

## 21. Freshness SLI: Tracking Stale Data by Source Revision

A cache still having remaining TTL does not mean the cached value meets freshness requirements. For example:

```text
t0 DB COMMIT product revision 61.
t1 Redis/Caffeine still holds product revision 60.
t2 CDN purge is accepted.
t3 CDN refills from origin with stale revision 60.
t4 Edge has HTTP Age=0 because it just re-cached version 60.
```

Looking only at Redis TTL or CDN `Age`, the system may mistake stale data for fresh data. You must measure the **actual served revision** against the minimum revision required by the source/event contract.

### Suggested Metrics

- `cache_response_revision_stale_total{region,sourceClass}`.
- `cache_stale_value_rejected_total{tier,region}`.
- `source_commit_to_visibility_seconds{region,probeGroup}`.
- `invalidation_event_lag_seconds{pipeline,region}`.
- `outbox_oldest_pending_age_seconds{pipeline}`.
- `policy_generation_mismatch_total{region}`.
- `cdn_response_revision_probe_mismatch_total{routeClass}`.

**Never export every product's revision as a metric label**; with many IDs, cardinality grows without bound. Use mismatch counters per region, lag histograms with low-cardinality labels, or sampled probes with dedicated audit/trace IDs.

## 22. How to Measure Freshness: Sample Probes and Bounds

An illustrative SLO:

> 99.9% of catalog updates must become visible through representative read routes within 30 seconds of DB commit.

You need to specify:

1. **Start time:** DB commit time from the source of truth, not when the invalidation worker started.
2. **End time:** the new response revision actually observed across designated routes/POPs.
3. **Sampling:** which entity/region/tenant tiers are probed.
4. **Coverage:** CDN POPs, origin, Redis L2, and Caffeine L1 each have distinct measurement paths.
5. **Indeterminacy:** missing probe results must not be assumed fresh by default.
6. **Data classification:** do not probe private profiles with unprivileged real accounts.
7. **Clocks:** when using timestamps across multiple systems, account for sync/uncertainty; version comparison still requires an authoritative source.
8. **SLO calculation:** use event volume as the denominator, not request count if the policy measures per update.

### Why Use Both Synthetic and Passive Checks?

- Synthetic: knows the expected revision; catches concrete bugs even during low traffic, but only covers selected samples.
- Passive: measures real traffic scale, though many requests lack an expected latest revision.
- Reconciliation batch: compares sampled cache values against the DB source; costly, but cross-checks data accuracy.

**Claiming "every user sees fresh data within 30 seconds" requires stronger proof than one synthetic GET from a single POP.** State the representative sample set and coverage limits explicitly.

## 23. Permission/Security Correctness Alerts Do Not Wait for Error Budgets

A revoked user still reading private data past the contract cutoff is a security correctness incident, even if the overall error rate is only 0.001%.

Example alert:

```text
Policy revocation event rev82 committed.
Synthetic revoked principal GET returned restricted field.
Alert class: security/correctness, severity critical.
```

Signals to measure:

- `authz_revocation_visibility_lag_seconds`.
- `cache_private_projection_policy_mismatch_total`.
- `security_canary_unauthorized_field_visible_total`.
- `authz_dependency_unknown_total` and fail-closed requests.
- `sensitive_response_shared_cache_violation_total` if measurable.
- `cross_tenant_projection_guard_reject_total`.

**Checks must not leak data**: use synthetic identities/datasets, controlled environments, and limited production canaries compliant with security policy. Never log private response bodies into Prometheus or logs.

### Severity

- A verified permission violation can page immediately without multi-window burn rates.
- Repeated false positives from a broken canary test should also isolate instrumentation/config issues.
- An authz outage does not automatically mean a data leak; if the system fails closed, users may see 503 while confidentiality remains intact.

## 24. Invalidation Backlog Alerts: Which Lag Is Dangerous?

Suppose a system uses a transactional outbox:

```text
DB commit rev71
Outbox row created
Consumer lag = 50s
Redis DEL/publish pending
CDN purge not sent
TTL s-maxage = 5m
```

Not every 50-second queue lag requires paging if the business tolerates 10 minutes of staleness. However, for a permission revocation requiring immediate effect, 50 seconds of lag can be unacceptable.

### Classify by Data Class

| Pipeline | Lateness Policy | Alert |
| --- | --- | --- |
| Public product description | May allow a longer max staleness | Warning when lag puts SLA at risk |
| Display price | Shorter; distinguish display vs checkout | Alert on visible revision |
| Permission revocation | Strict or very short | Immediate security alert on violation |
| Static versioned asset pointer | Has a rollout deadline | Pointer freshness alert |
| Search index generation | Has its own index-lag contract | Warn if lag leads to stale user results |
| Old cache cleanup | Mostly capacity/retention | Ticket for memory/retention risk |

### Outbox Oldest Age vs Queue Depth

A queue with 10,000 messages that consumers drain in 1 second can be healthy. A queue with 1 message stuck for 30 minutes can break freshness. Measure **oldest pending age**, retry count, dead-letter messages, event types, and end-to-end verification.

**Do not treat "event consumed" as proof that Redis/CDN has been completely invalidated.** A consumer may ack before L1 pods receive it, or the CDN may only have accepted the job.

## 25. CDN Alerts Must Account for Both Edge and Origin

A CDN edge HIT ratio drop from 99% to 65% can happen because:

- Newly published hashed assets make a cold edge expected.
- Traffic mix shifted to un-warmed URLs.
- An unplanned broad purge occurred.
- Edge TTL changed.
- Custom cache keys fragmented due to query parameters/cookies.
- Origin legitimately returned `no-store` due to a security patch.
- The CDN provider experienced routing/POP disruption.

### Alert by Impact

If a CDN MISS spike leaves origin QPS/CPU stable and user latency meets SLO, a warning may suffice. If the MISS spike overloads origin/DB or raises browser p99, an incident alert is needed.

Measure:

- Edge traffic, 5xx status, MISS/HIT/REVALIDATED/BYPASS, cache-key category.
- Origin fetch QPS and bytes.
- Real-user latency or synthetic edge probe latency.
- Purge rate/job completion and propagation lag.
- CDN stale response revision probes.
- Browser/client cache behavior across new deployments.
- 404/5xx error caching; prevent temporary errors from being cached too long at the CDN.

**CDN HIT is an HTTP cache layer metric; it does not directly measure Redis L2 or Caffeine L1.** Never combine them into a single ratio without documenting traffic paths and double-counting.

## 26. TTL, Eviction, and Capacity Alerts: Set by Consequence

Increased Caffeine/Redis eviction can be normal when a cache is full under memory-preserving policies. However, evictions on the hot set can trigger heavy source load.

Combined signals:

- Caffeine eviction rate and estimatedSize/weight if weighted.
- Redis `evicted_keys/s`, `used_memory/maxmemory`, memory fragmentation, latency.
- Key expiry rate and TTL distribution if instrumented.
- Cache fill attempts and failure count.
- Conditional hit ratio and source fallback requests.
- DB CPU/query QPS/pool wait.
- API slow request/error rate.

### Classification Examples

| Scenario | Action |
| --- | --- |
| Redis eviction rises, DB/latency stable | Dashboard, capacity review |
| Eviction rises, source reads +80%, DB near cap | Warning, or page when impact is imminent |
| Redis OOM rejects cache SET while GET succeeds | Write/degraded alert, check memory and policy |
| Caffeine L1 hits max size while hits remain stable | Do not page solely because it is full |
| Cache TTL expires on schedule, DB within budget | Not an incident |
| Evictions corrupt authz state because cache holds security markers | Security/correctness incident |

**Memory utilization is a potential cause**, not a user-facing SLI. Link capacity to hit/cost/freshness and plan headroom.

## 27. Circuit Breaker Alerts When Redis Fails

An OPEN breaker signals that Redis may be degraded, not proof that users are seeing errors.

Classify:

- `redis_read_circuit_state{state="open"}`: dependency is being fast-rejected.
- `redis_read_circuit_rejected_total`: attempted calls rejected.
- `redis_command_timeout_total`: underlying errors.
- `cache_source_fallback_total{reason="circuit_open"}`: fallback behavior.
- `source_budget_denied_total`: requests lacking a permit.
- `app_user_request_outcomes_total`: user success/failure.
- `db_pool_wait_seconds`: source saturation.

### Example

The Redis breaker stays OPEN for 40 seconds, yet Caffeine L1 hits remain high and DB fallback stays within budget. API p99 stays at 80 ms and 5xx does not rise. Show a degraded warning to the owner rather than necessarily paging immediately as a customer outage.

If the breaker is OPEN while source fallback denies 3,000/s and API 503 rises, this is a user-impact incident. Page based on SLO + correlation, not OPEN state alone.

**Breakers protect the dependency; they do not automatically throttle DB fallback.** Alerts must monitor both blocked calls and the protected source.

## 28. Alerting on Redis Outages Without Creating an Alert Storm

A Redis outage can trigger:

```text
redis_timeout_alert on 20 pods
redis_breaker_open_alert on 20 pods
cache_hit_ratio_drop on 12 regions
db_qps_high
api_p99_high
api_5xx_high
source_budget_denied
```

If each becomes an independent page, on-call receives hundreds of notifications for one incident.

### Routing Design

- Page primarily on **user SLO** or source overload.
- Route Redis outage as a root-cause diagnostic alert or page the Redis owner when the failure domain is clear.
- Group alerts by service/cluster/environment with an incident ID attached.
- Use dependency-aware inhibition: do not page per-pod cache misses once a Redis cluster outage is confirmed.
- However, **never inhibit security/freshness violations or user SLOs** merely because a Redis outage coexists.
- Post-deploy/cold-start suppression must have a clear expiry and scope.
- Every alert must have an owner, severity, dashboard, and runbook.

**Do not try to "reduce noise" by turning off all alerts during an outage**; the goal is a concise, actionable notification stream that still reflects user impact scope.

## 29. Severity Matrix by Actionability

| Level | When | Audience and Response |
| --- | --- | --- |
| Critical security | Evidence of serving unauthorized/stale critical data | Security/on-call, immediate containment |
| Page availability | Fast burn on user SLO, majority of users/critical flow affected | Service owner on-call |
| Page source exhaustion | DB pool/QPS/queue exceeds critical budget, errors/latency imminent | App + DB on-call |
| Warning | Sustained high outbox lag/fallback budget utilization | Owner during shift or business hours |
| Ticket | Hit ratio drift, cache cost, TTL tuning, key cardinality | Engineering/capacity planning |
| Dashboard only | Planned cold misses, ordinary evictions, release cache warm-up | Trend tracking |

Severity must reflect **user journey, business criticality, and time to exhaustion**, not a single universal magic threshold. A checkout outage affecting 1% of users may be more severe than 2% slow hits on catalog depending on contract.

## 30. "Symptom First" Still Leaves Room for Preventive Alerts

A DB source may approach pool exhaustion before 5xx errors climb. Waiting to page until the user SLO is already broken leads to late intervention.

To page proactively, require **actionable predictive signals**:

- Source QPS reaches 85–90% of tested sustainable capacity for a sustained window.
- Pool pending acquisitions/queue wait increases rapidly.
- Fallback demand rate exceeds budget and is growing.
- Redis cache misses/errors sit directly upstream of the source.
- No approved rollout or maintenance explains the increase.
- The runbook provides safe load-shedding actions: limit fallback, prewarm/batch, appropriate scaling, targeted fixes.

### Illustrative Composite Condition

```text
source_read_qps > tested_headroom_threshold
AND
db_connection_pool_pending > 0
AND
source_queue_wait_p95 > warning_threshold
FOR sustained_window
```

This is an illustrative policy formula. Do not hardcode 85% across all DBs; tested capacity, query cost, and background workloads must be measured first.

**A preventive alert is justified when it closely predicts user impact and leads to action**, not when memory or CPU ticks up by a few percent.

## 31. PromQL for Source Reads, Fallback, and Saturation

Assume the application self-instruments:

```text
cache_source_load_attempts_total{service,region,reason}
cache_source_load_outcomes_total{service,region,outcome}
source_fallback_budget_denied_total{service,region}
db_connection_pool_pending_connections{pool}
db_connection_pool_active_connections{pool}
```

Example PromQL queries:

**Source load attempts/s by reason:**

```promql
sum by (reason) (
  rate(cache_source_load_attempts_total{service="catalog"}[5m])
)
```

**Denied source permits per second:**

```promql
sum(rate(source_fallback_budget_denied_total{
  service="catalog"
}[5m]))
```

**DB pool pending connections by application:**

```promql
sum(db_connection_pool_pending_connections{
  pool="catalog-read"
})
```

**Illustrative composite early warning:**

```promql
(
  sum(rate(cache_source_load_attempts_total{
    service="catalog"
  }[5m])) > 1500
)
and
(
  sum(db_connection_pool_pending_connections{
    pool="catalog-read"
  }) > 10
)
```

These metric names are **examples** and are not guaranteed to exist by default. `db_connection_pool_pending_connections` may need mapping from actual HikariCP/Micrometer exporter series. Numbers 1,500 and 10 are placeholders to be replaced by tested capacity and accurate pod/pool counts.

### Avoid Per-Pod vs Fleet Mistakes

If `source_load_attempts_total` includes a `pod` label, `sum(rate(...))` yields the fleet total across matching labels. If pending pool connections appear per pod, determine whether sum or max reflects the real bottleneck. Never compare fleet QPS against the capacity of a **single** pool.

## 32. PromQL for Redis Transport Errors Without Mixing MISS

Assume the application emits the counter:

```text
cache_lookup_total{
  service="catalog",
  tier="redis_l2",
  outcome="hit|miss|timeout|connection_error|stale_rejected"
}
```

**Transport error ratio among attempted Redis lookups:**

```promql
sum(rate(cache_lookup_total{
  service="catalog", tier="redis_l2",
  outcome=~"timeout|connection_error"
}[5m]))
/
sum(rate(cache_lookup_total{
  service="catalog", tier="redis_l2",
  outcome=~"hit|miss|timeout|connection_error|stale_rejected"
}[5m]))
```

If the cache port also returns `negative_hit`/`deserialize_error` or other outcomes, update the denominator set to match your convention; **never drop failed calls from the denominator**.

**Requests blocked by a circuit breaker** never send a Redis command, so track them with a dedicated metric:

```promql
sum(rate(cache_circuit_blocked_total{
  dependency="redis_l2"
}[5m]))
```

Do not count circuit-blocked requests as Redis network timeouts. You may need to alert simultaneously on blocked rate and user bad requests/source denials to gauge impact.

### Naming and When to Increment Counters

Increment the lookup counter **once when the logical operation finishes**. If the Redis client retries 3 attempts, you can add a separate `redis_attempts_total` metric, but never multiply the logical lookup count by 3 and distort the conditional hit ratio.

## 33. PromQL for Checking Missing Telemetry Data

A Prometheus instance losing scrapes or a service failing to export metrics can cause `sum(rate(...))` alerts to disappear instead of turning red.

Add dedicated alerts:

```promql
up{job="catalog-api"} == 0
```

or:

```promql
absent_over_time(app_user_request_outcomes_total{
  service="catalog"
}[10m])
```

**Caveats:**

- `up==0` only catches scrape targets that still exist in service discovery but fail to scrape; if a target vanishes from discovery, the metric can vanish too.
- `absent_over_time` checks for zero samples across the selected time-series set, so if some pods still emit metrics while others drop off, it will not detect individual missing pods.
- Zero-traffic endpoints may not initialize certain label combinations; use heartbeat/counter initialization or separate discovery checks.
- Logging pipeline lag can skew event-based freshness SLIs if the data-source pipeline breaks.
- Timestamps between exporters and servers must be handled properly.

**Never treat "no datapoint" as proof of zero errors.** A monitoring-data-quality alert needs its own owner and severity and must not auto-inhibit all user SLO alerts if monitoring partially breaks.

## 34. Adding Minimum Traffic Volume Conditions

A burn-rate ratio computed over a handful of requests can fire noisily.

Suppose a service receives 4 requests in 5 minutes and 1 fails:

\[
\text{bad ratio}=25\%
\]

Mathematically the burn rate is huge against a 99.9% SLO, yet 4 samples do not indicate widespread impact. You can:

- Require at least N requests in the window for rate-based paging, tuned to SLO/business criticality.
- Keep exception alerts for critical flows: an authenticated probe for checkout/payment/permission.
- Use longer windows when traffic is low.
- Use absolute error counts or failed user journeys to avoid noisy ratios.
- Never ignore failures on a high-value, low-volume endpoint solely because sample counts are small.

### Illustrative Traffic-Threshold PromQL

```promql
(
  catalog:bad_ratio:rate5m > 0.0144
)
and
(
  sum(increase(app_user_request_outcomes_total{
    service="catalog", outcome=~"good|bad"
  }[5m])) >= 200
)
```

This is a supporting rule, not a replacement for multi-window burn alerts, and is **not** ideal for every route. In production, pair both long and short windows and place the request volume gate at the proper SLO level.

## 35. Baselines, Seasonality, and Traffic Mix

Hit ratio can drop normally when:

- Business hours bring more new users.
- A campaign drives long-tail search queries.
- A new product category launches.
- Cache namespaces bump versions after deployment.
- Autoscaling adds pods, fragmenting the L1 warm set.
- TTLs are shortened to satisfy privacy/freshness requirements.
- A new CDN POP begins receiving traffic.
- Tenants run data migrations.

Display:

- Eligible lookups by region and cache tier.
- HIT/MISS in raw traffic volume, not percentages alone.
- Source reads per request/tenant tier.
- L1 cold-start/restart count.
- Cache config/version markers per deployment.
- User-impact and source-saturation metrics side by side.

### Dynamic Baselines Can Help, with Limits

Historical anomaly detection can flag unusual shifts, but it does not replace absolute capacity/SLO constraints. If seasonal traffic pushes DB QPS past its tested limit, it must not be treated as normal simply because it happens "at the same hour every Monday".

**Never page on an unactionable anomaly**, and do not use an overly recent baseline that normalizes an ongoing degraded state.

## 36. Deployments, Maintenance, and Time-Bounded Suppression

After a deployment changes a cache schema, a few minutes of cold hit ratio can be acceptable if the source budget has headroom. Paging on every MISS spike erodes on-call trust.

A strategy:

1. Record deployment/change markers on dashboards and traces.
2. Define expected cold-start windows per cache region.
3. Allow lowering severity of **cache efficiency warnings** during that window.
4. **Never silence user SLO, source overload, or privacy alarms** just because a deployment is running.
5. Tie suppressions to an owner, expiry, and ticket.
6. If p99 or DB QPS breaches budget, immediately end the "expected warm-up" assumption.
7. If a deployment depresses HITs longer than expected, escalate to investigation.

Adding `deploy_id` as a label on every metric can inflate cardinality and cause time-series churn. Use deployment annotations or governance metadata instead of attaching every build hash to hot-path time series unnecessarily.

## 37. Computing Total Latency and Conditional Tail Latency

An origin request may traverse:

```text
Authentication/authorization:  5ms
Caffeine L1 lookup:            1ms
Redis L2 GET (if L1 MISS):     8ms
DB source (if L2 MISS):       80ms
Serialize/HTTP:                4ms
```

These are hypothetical timings; path totals:

- L1 valid hit: 5 + 1 + 4 = 10 ms.
- L1 miss, L2 hit: 5 + 1 + 8 + 4 = 18 ms.
- L1 miss, L2 miss, DB load: 5 + 1 + 8 + 80 + 4 = 98 ms.

If Redis timeouts stretch to 150 ms before DB fallback, the source path can reach roughly 240 ms; a 200 ms request deadline will no longer have enough budget to succeed.

Track histograms **per dependency/path class**:

- L1 hit end-to-end.
- L2 hit end-to-end.
- Double-miss DB fallback.
- Redis error fallback.
- Circuit OPEN fallback.
- Cache-bypass user path.

**Do not sum component p99 values and claim the result is end-to-end p99**; percentiles do not add linearly across differing distributions and correlations. Use end-to-end request histograms and trace waterfalls for diagnosis.

## 38. Tracing: Connecting Symptoms to the Actual Cache Path

An illustrative distributed trace:

```text
HTTP GET /catalog/{id}        245ms
  authentication               6ms
  cache.l1.lookup              1ms MISS
  cache.l2.redis.get         120ms TIMEOUT
  source.budget.acquire       10ms
  db.product.read             90ms
  cache.write.redis            5ms ERROR
  serialize                   13ms
```

Traces clarify the **request path**, while metrics quantify the fleet as a whole.

### Safe Span Attributes

- `cache.tier`: caffeine/redis/cdn.
- `cache.region`: known enum.
- `cache.outcome`: hit/miss/timeout/stale_rejected.
- `dependency`: redis-catalog/read-db.
- `fallback.reason`: redis_error.
- `source.revision_valid`: true/false.
- `source.budget.permitted`: true/false.
- Application route template.

Never record raw cache keys, emails/user IDs, tokens, or cached values in spans. For tenant-scoped traces, use pseudonymous references only when policy permits.

### Sampling

At a 0.1% sampling rate, rare errors can be missed entirely. Combine unsampled counters/histograms with conditional tail-based sampling (errors/slow requests) where supported, mindful of cost. **Never treat a handful of traces as a fleet-wide histogram.**

## 39. Recording Rules and Metric Quality Principles

Recording rules compute expressions once for reuse across dashboards and alerts. Ensure you:

1. Name rules to convey scope, unit, and window.
2. Separate eligible requests, bypasses, attempted Redis calls, and source fallbacks.
3. Never mix counters with gauges.
4. Apply `rate`/`increase` to counters; do not take meaningless derivatives of current-entry gauges.
5. Account for counter resets from restarts; Prometheus `rate` handles counter resets per its semantics.
6. Never use `avg(p99 per pod)` to compute fleet p99.
7. Control cardinality and label normalization.
8. Ensure customer-facing SLO alerts have complete source telemetry.
9. Test rules against synthetic data before production rollout.
10. Maintain ownership, versioning, and reviews for alert policies.

### PromQL Histograms Missing Series

If the application has not enabled histogram buckets, querying `http_server_requests_seconds_bucket` returns an empty vector; never claim p99=0. Verify actual exporter metrics, histogram settings/OTel metric temporality, and label names before adopting sample PromQL.

## 40. Alert Deduplication, Inhibition, and Escalation

A clean notification structure:

```text
Page: Catalog availability SLO burn
  context:
    - Redis L2 timeout ↑
    - L1 HIT stable
    - DB fallback denied ↑
    - DB pool wait ↑
  linked runbook: cache-source-overload
```

Instead of four separate pages, grouping by service/environment/incident delivers one primary page enriched with correlation signals. The Redis team can receive a dependency-specific diagnostic alert.

### Constraints

- Inhibit per-pod Redis alerts once a Redis cluster outage is confirmed.
- Never inhibit user SLO alerts while symptoms remain severe.
- Never inhibit permission/security correctness alerts.
- When root cause is uncertain, group by service and owner rather than automatically blaming Redis.
- Acknowledgements must carry timeouts and escalate if the SLO continues degrading.
- Planned-maintenance silences must have expiry and tight scope.
- Source capacity alerts may page even before API degradation if time to saturation is short.

**An alert must drive action**, including recipient, threshold, duration, evidence, dashboard, runbook, and recovery conditions.

## 41. Case Study A: Redis Outage, DB Looks "Green" While API Fails

Suppose an application handles:

- 25,000 catalog GET/s.
- 80% L1 hit.
- 95% Redis L2 hit on L1 misses when healthy.
- 1,200 source reads/s DB budget allocated to catalog.
- Redis suffers a 2-minute network outage.
- Source limiter caps fallback at 1,200/s.
- No stale fallback exists for this endpoint.

**Before outage:**

\[
Q_{\mathrm{L2}}=25,000(1-0.80)=5,000/s
\]

\[
Q_{\mathrm{DB}}=5,000(1-0.95)=250/s
\]

**After Redis outage:**

\[
Q_{\mathrm{DB,demand}}=5,000/s
\]

However, the limiter only allows 1,200/s. About 3,800 requests/s want to read the source but receive no permit. Depending on policy, they return 503, wait in a bounded queue, or take a safe fallback.

### Which Alerts Are Needed?

**Page:** user request bad ratio/latency burn; rising source fallback denials. **Warning/diagnostic:** Redis timeouts, breaker OPEN, falling L2 availability ratio. **Source overload:** DB pool wait/CPU/QPS nearing limit.

With only `DB QPS > 2,000`, this incident goes undetected because the rate limiter pins the DB at 1,200/s. With only `Redis down`, user impact remains unclear.

### Triage

1. Confirm API 5xx/latency and affected routes.
2. Inspect Redis client errors, breaker states, and L1 hits.
3. Compare desired fallback vs permitted vs denied.
4. Do not remove the source limiter to "stop 503s": the DB may collapse.
5. Check Redis network/topology; upon recovery, continue monitoring cold-cache refills.
6. Keep the source budget active until L2 hit ratio, DB QPS, and p99 stabilize.

## 42. Case Study B: Redis Healthy, Yet TTL Avalanche Overloads DB

Suppose:

- 40,000 requests/s.
- L1 hits drop as 20 pods just restarted.
- Tens of thousands of Redis keys expire together.
- Redis GETs return valid MISSes with near-zero timeouts.
- Multiple source loaders fetch the same data concurrently.
- API p99 jumps 6x and DB pool waits exceed deadlines.

**Redis health metrics can look completely green.** Alerts keyed on Redis timeouts will miss this root cause.

Signals to combine:

- L1 valid hit ratio drop aligned with pod restart markers.
- Rising L2 MISS ratio while GET latency remains low.
- Rising source load attempts/rejections/queueing.
- Rising DB connections/pending pool waits and slow queries.
- User latency/error burn.
- Dropping single-flight collapsed-load ratio or high duplicate loader count.

### Actions

1. Cap DB fallback/global source QPS first.
2. Check whether a planned deploy/restart or synchronized TTL caused it.
3. Limit refill concurrency; enforce per-key coalescing.
4. Prewarm hot keys within budget without trying to warm the entire working set.
5. Review cache TTL jitter/expiry distribution for future releases.
6. Do not OPEN the Redis breaker solely due to high GET MISSes.
7. Never run `FLUSHALL` to "rebuild cache" while it is already cold.

**A good alert** reports the symptom "source saturation + user latency" and diagnostic context "miss surge after restart" instead of blaming the Redis network.

## 43. Case Study C: High Cache Hit Ratio, Wrong Data Revision

A public product detail is updated:

```text
t0 DB COMMIT revision 91.
t1 Redis L2 holds revision 90.
t2 CDN purge is accepted.
t3 CDN MISSes; origin reads rev90 from Caffeine.
t4 CDN caches rev90 with a fresh TTL.
t5 Redis updates to rev91, while CDN still holds fresh rev90.
```

Dashboard:

```text
CDN HIT 99%
Redis HIT 98%
API p99 30ms
DB QPS low
```

Everything looks great for performance. Yet the **freshness SLO** may already be breached.

### Required Signals

- Source commit revision/event timestamp.
- Origin read revision, request route/version.
- Caffeine/Redis stale-rejected counters.
- CDN edge response revision probes.
- Outbox/invalidation/purge propagation state.
- "Commit → visible" latency by data class.

### Actions

1. Do not clear caches before confirming the origin holds the new revision.
2. Inspect stale loaders, Caffeine L1, and invalidation event ordering.
3. Fix source readiness/revision guards.
4. Perform targeted CDN purge once origin is ready.
5. Re-probe end-to-end revisions and audit results.

**High performance does not prove correctness.** Source revision alerts provide detection coverage that hit rate can never replace.

## 44. Case Study D: User Permission Just Revoked

Employee u20 loses permission to view profile u17 at t=0, yet Caffeine L1 retains a projected private view and Redis holds a cached positive ALLOW.

If the permission revocation contract requires new requests after commit to be blocked, a request from u20 at t=1 returning private fields is a security incident **even if it occurs once**.

Metrics:

- `authz_revocation_visibility_lag_seconds`.
- `policy_generation_mismatch_total`.
- `cache_private_projection_used_after_revoke_total` if guards can detect it.
- Synthetic revoked-user canary pass/fail.
- Authz dependency UNKNOWN/fail-closed outcomes.
- HTTP response shared-caching violations.

### Why Not Use Error-Budget Burn?

Most API calls still return 200, API p99 looks fine, and hit ratio stays high. A leak may generate zero 5xx or slow requests. You need a correctness/security monitor independent of availability.

### Actions

- Block the leaking route/cache path, failing closed if needed.
- Verify current authorization before every cache hit.
- Invalidate scoped entries/epochs and verify multi-pod propagation.
- Assess CDN/browser copies if previously mis-cached as public/shared.
- Trigger incident handling and audit per security policy.

**Never log private field payloads inside metrics or alert bodies** to "prove the bug"; use controlled test identifiers and a secure evidence workflow.

## 45. Case Study E: CDN HIT Drops After Deploying Versioned Assets

A frontend deployment introduces 1,500 newly content-hashed assets:

```text
Old: /assets/app.a1c2.js
New: /assets/app.f9e8.js
```

CDN edge hit ratio drops from 98% to 75% for 5 minutes as unrequested URLs arrive. Yet:

- CDN/Browser latency stays on target.
- Origin file storage handles the bandwidth.
- API DB QPS is unchanged.
- JS errors/404s do not rise.
- Edge HITs recover after warm-up.

This is typically an **expected cold cache**—no need to page on edge hit ratio alone.

### When Should You Page?

- New asset 404/5xx spikes prevent users from loading the app.
- HTML/manifest points to chunks not yet uploaded.
- Origin egress/latency hits limits and page load failures climb.
- CDN cache poisoning/key mismatch mixes content across tenants or locales.
- Release HTML/version pointers fail to reflect the active version within SLO.

**Deploy markers help explain behavior; they do not replace SLIs.** If JS breaks widely, "deploying" is no reason to silence user-impact alerts.

## 46. Measuring Performance Cost and Source Load per Request

A cache optimization can reduce DB reads while increasing Redis CPU/network or L1 heap/GC overhead.

Questions to answer:

- How many Redis commands does each user request generate on average?
- How many DB queries does each source miss trigger?
- What are response/cache payload sizes and bytes/s?
- Did L1 heap occupancy or GC pauses rise?
- What are Redis memory usage, evictions, and network egress?
- Did L2 hit ratio drop after enforcing secure per-tenant key scoping?
- Does cache fill cause write amplification?
- How does invalidation frequency impact the hot set?
- How many extra source reads does an average purge cause?
- Does transferring one large object vs many small GETs have different latency trade-offs?

### Read Amplification Example

If an API catalog GET loads 10 product summaries via 10 sequential Redis GETs, request latency can climb even with a 95% Redis hit ratio. Measure command count/request, batching/pipelining behavior, network RTT, decode size, and p99.

**Efficiency metrics serve capacity planning and tuning**, rarely paging unless they induce user latency or source saturation.

## 47. In What Order Should an On-Call Dashboard Answer Questions?

Tier-one dashboard layout:

1. **User impact:** successful/failed requests, p95/p99/slow ratio, critical paths.
2. **Correctness:** revision mismatches, authz errors, stale-served, negative 404 mismatches.
3. **Source safety:** DB QPS vs safe budget, pool pending, query latency, denied fallbacks.
4. **Dependency health:** Redis timeouts/p99, breaker states, Caffeine hits/misses/evictions.
5. **Change context:** deployments, invalidation jobs, CDC/outbox lag, CDN purges, TTL changes.

Drill-down dashboard:

- Per-route/region traffic mix.
- L1/L2 conditional hit ratios.
- Source reads by fallback reason.
- Redis/DB diagnostics via access-controlled logs/tracing, not raw Prometheus labels.
- CDN POP status/egress/cache-key variants.
- Deployment/config timeline and recent incident notes.

### Key Questions

- Which users/flows are affected at the cohort/route level?
- When did the impact begin?
- Is the DB overloaded, or protected while the API rejects requests?
- Is Redis genuinely failing, or just serving many MISSes?
- Is wrong or stale data being served?
- What changes occurred recently?
- Which runbook and mitigation steps are safest?

A dashboard with 100 unordered charts is often less useful than 10 charts with clear thresholds and ownership.

## 48. Runbook A: API SLO Burn Alert and Rising DB Source Load

**Initial triage:**

1. Confirm the alert is still active, check bad ratio, latency, and critical routes.
2. Compare service throughput against baseline: did traffic surge or efficiency drop?
3. Inspect Caffeine L1 HIT, Redis L2 conditional HIT, bypasses, and errors.
4. Compare desired source fallback against actual source loads and denied budget.
5. Inspect DB pool pending, CPU/IO, slow queries, and replication lag.
6. Check for recent deploys, purges, TTL/schema changes, or Redis failovers.
7. Check whether permission or freshness violations are occurring concurrently.

**Mitigation:**

- Redis unavailable: keep breakers/source budgets active, fix network/topology; avoid retry storms.
- Cold cache: bounded hot-key prewarming, TTL jitter, and single-flight.
- Hot key: per-key coalescing and source query optimization.
- Broad purge: halt new purge batches, throttle refills, do not issue further purge-alls.
- Query-bound DB pool pressure: shed/reduce source workload and optimize queries rather than merely raising timeouts.
- Security/freshness: fail closed/enforce version guards; never serve stale private data to rescue latency.

**Closure verification:** API SLO recovered, source headroom restored, values/revisions verified, and alerts cleared for understood reasons. Never close an incident solely because Redis GETs return success.

## 49. Runbook B: Freshness or Invalidation Lag Alert

1. Confirm the committed source revision/policy generation and deadline.
2. Locate the event ID, outbox/stream state, oldest age, and retries.
3. Inspect Redis/Caffeine generation/contents within authorized scope.
4. Check whether direct origin reads (bypassing CDN) return the new revision.
5. Check whether the CDN purge job was accepted/completed and which variants are affected.
6. If the origin is still stale, fix invalidation/read guards before purging the CDN.
7. Once the origin is fresh, execute targeted purge/revalidation on the exact URLs/tags.
8. For private data, verify authz guards and `no-store`/shared-cache policies.
9. Re-probe representative routes/POPs, documenting coverage limits.
10. Close the event once visibility criteria pass, or hold PARTIAL if continued monitoring is required.

**Do not infer from "30 seconds left on Redis TTL" that freshness is safe for 30 seconds** if the DB already committed a change requiring immediate security enforcement.

## 50. Runbook C: Overly Sensitive Alerts or Missing Monitoring Data

Alert spam is also an operational incident, but it must never be cured by turning off critical signals.

1. Identify the alert expression, label cardinality, window, and threshold.
2. Inspect request sample counts, denominators, missing metrics, and scrape gaps.
3. Check whether cold starts, deployments, or campaigns shifted the traffic mix.
4. Cross-check user SLO/source safety/correctness in the same window.
5. If false positive: fix classification/thresholds/minimum volumes rather than silencing indefinitely.
6. If alerts disappear when an exporter dies: add telemetry-absence alerts.
7. Verify Alertmanager grouping/inhibition is not masking security SLOs.
8. Verify recording rules share matching labels and traffic scope.
9. Check runbook URLs, team ownership, and escalation paths.
10. Test rule changes against synthetic time series before canary rollout.

**Good alerts must be sensitive enough to catch incidents yet clear enough for on-call action.** Track false pages, missed incidents, and mean time to detect/resolve.

## 51. Spring Boot/Micrometer: Instrumenting at the Right Boundary

In a cache-aside service, instrumentation must distinguish:

- Whether the caller **was authorized** to use that cache region.
- L1 hit/miss and Redis L2 hit/miss/error.
- Whether source fallback was **attempted** or denied by budget.
- Whether the final response returned success, timeout, stale-allowed, or error.
- Whether cached values were rejected for invalid revision/permission.

Java example with Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class CacheOutcomeMetrics {
    private final MeterRegistry registry;

    public CacheOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordLookup(String tier, String region, String outcome) {
        // tier/region/outcome must be enums or allowlisted values.
        registry.counter(
            "cache.lookup.events",
            "service", "catalog",
            "tier", tier,
            "region", region,
            "outcome", outcome
        ).increment();
    }

    public void recordSourceBudgetDenied(String region) {
        registry.counter(
            "source.fallback.budget.denied",
            "service", "catalog",
            "region", region
        ).increment();
    }
}
```

This is an **instrumentation example** excluding request authorization, caching coordination, and safe-value validation. Dots and counter names may be normalized by the Prometheus meter registry (counters typically receive a `_total` suffix); inspect your live metrics endpoint rather than copying PromQL without checking actual series names.

### Conventions and Risks

- `region` is a configured enum, not a raw cache key.
- `outcome` is a bounded set containing no exception messages.
- `tier` is `caffeine_l1`/`redis_l2` or an equivalent enum.
- Never register new timers/meters with unique product/user labels per request.
- Count logical lookups once; track retry attempts in a separate metric.
- Do not record "HIT" before validating source revision if a hit is defined as a **used value**.
- Do not double-count one request across multiple outcomes on the same counter unless explicitly contracted.

## 52. Testing Alert Rules with Synthetic Time Series

A PromQL rule that looks reasonable may still break under:

- Request counters resetting on pod restarts.
- A route receiving zero traffic.
- A service losing scrapes for 3 minutes.
- Multi-pod alerts with wrong label grouping.
- Good-request metrics disappearing while bad-request metrics remain.
- Latency histograms lacking an appropriate bucket.
- Denominator shifts from CDN bypass.
- Multi-window burn rates with inverted AND/OR logic.
- Alerts stuck in pending due to overly long windows or `for` durations.

### Test Cases to Simulate

| Test Case | Synthetic Data | Expected Result |
| --- | --- | --- |
| Healthy steady | 100,000 good, 20 bad/5m | No 99.9% SLO page |
| Sustained high error | 2% bad ratio over 1h and 5m | Fast-burn page |
| Recovered spike | 1h error still high, 5m clean | Fast-burn clears |
| Short transient | Errors spike 1m then recover | No false page when multi-window/`for` gate applies |
| No traffic | Missing denominator | Never report healthy 0/0; apply telemetry/low-volume policy |
| Scrape down | `up=0`/series absent | Data-quality alert |
| 100% Redis MISS | 0 timeouts, many misses | Do not trip Redis transport alarm |
| Source limiter active | Low DB QPS, high denials | Page user SLO/source denial per policy |
| Permission violation | One synthetic revoked viewer receives private data | Immediate security alert |
| Planned deploy | L1 hit drops, source stays healthy | Do not page on hit ratio |

Many teams use `promtool test rules` to verify recording/alert rules against input time series. Define expected firing/resolution times and labels in test fixtures and run them via your **project's actual pipeline**, not just theoretical examples.

**Visual rule review is not enough**: test behavior under realistic request rates, counter resets, and missing data before rollout.

## 53. Chaos/Load Testing: Simulating Cache Incidents Safely

A drill can proceed in phases:

```text
Phase 0: Baseline traffic with warm cache.
Phase 1: Inject controlled Redis GET delays/timeouts.
Phase 2: Breaker OPEN, source fallback throttled by limit.
Phase 3: Redis recovers while cache is cold.
Phase 4: Budget-controlled refill and stable source QPS.
Phase 5: Verify user SLO and data revisions.
```

### Assertions

- Redis timeouts and breaker states are detected as dependency events.
- Fast-burn user alert fires once user-facing failures cross threshold.
- Source QPS stays within safe capacity while the rate limiter operates.
- Denied fallback counter climbs as requests are load-shed.
- L1 valid hits continue serving while Redis is unavailable.
- Zero stale permissions/private data returned.
- Redis GET MISSes are not counted as transport failures.
- Half-open recovery does not trigger a cold-refill DB avalanche.
- Invalidation backlogs are not falsely marked completed.
- After recovery, hit rates and user latency trend back to baseline.

### Test Execution Safety

Never run `FLUSHALL` or shut down production Redis to "test alerts". Use staging, isolated cache namespaces, or controlled canaries with scope/rate guards, rollback plans, and on-call notice. Tests must never touch sensitive production data or credentials.

**Tests must also verify actionability:** alerts route to the right receiver with summary/labels/runbook and without generating dozens of duplicate pages.

## 54. Game Day: Incidents Affecting Only One Tenant Cohort or Route

Suppose 20 tenants exist, but only tenant t42 runs complex search queries while the others achieve high cache hits. Global p99 and error rates can hide t42 behind the larger volume of other tenants.

Approach:

- Track SLIs by **business route class** and low-cardinality tenant tier/cohort.
- Avoid putting every raw tenant ID into metrics if it causes cardinality or security issues.
- Use service-level critical user journeys or scoped synthetic probes for tenant classes.
- Permission-controlled tracing/logs can investigate specific tenants via correlation IDs.
- When enterprise customers require per-tenant SLOs, design dedicated telemetry with explicit cardinality/retention budgets.
- Never assume a high global hit ratio means every cohort is healthy.
- Apply appropriate low-volume policies for small, low-traffic cohorts.

### Cardinality Classification

| Label | Appropriate? | Notes |
| --- | --- | --- |
| `service=catalog` | Usually yes | Bounded set |
| `route=GET /catalog/{id}` | Yes | Route template |
| `cache_region=productSummary` | Yes if registry-bounded | Not raw keys |
| `tier=redis_l2` | Yes | Bounded |
| `outcome=timeout` | Yes | Enum |
| `tenant_tier=enterprise` | Yes if classification approved | Contains no tenant ID |
| `tenant_id=UUID` per request | Usually avoid | High cardinality/privacy |
| `product_id=p17` | No | Millions of IDs |
| `cache_key=<raw>` | No | PII, secrets, cardinality |
| `trace_id=<unique>` | Not as metric label | Use exemplars/traces if supported |

**SLO segmentation must be representative and comply with data-handling policies**—never inject personal data into telemetry for quick debugging convenience.

## 55. Capacity Planning: Alerting Before Source Exhaustion

Forecasting can combine:

- Estimated traffic growth.
- Conditional L1/L2 hit ratios by workload.
- Source query cost distribution.
- Current DB headroom and tested max sustainable QPS.
- Redis memory/eviction trends.
- Expected cache TTLs/invalidations from the release calendar.
- Demand under failure modes, not steady state alone.

### Scenario Modeling

Suppose:

- User requests: 24,000/s.
- L1 valid hit: 75%.
- L2 conditional valid hit: 80%.
- DB capacity for this flow: 1,400 source loads/s.
- Complete Redis L2 outage.
- L1 warm set drops from 75% to 50% during autoscaling/restarts.

Healthy state:

\[
Q_{\mathrm{source}}=24,000(1-0.75)(1-0.80)=1,200/s
\]

Headroom is 200/s. If Redis fails while L1 remains at 75%:

\[
Q_{\mathrm{source,demand}}=24,000(1-0.75)=6,000/s
\]

If L1 simultaneously drops to 50%:

\[
Q_{\mathrm{source,demand}}=24,000(1-0.50)=12,000/s
\]

**Steady-state capacity is not resilience capacity.** Alerts should reflect source survivability across normal, degraded, and cold-start scenarios. An organization may choose load shedding/safe stale serving instead of provisioning DB capacity for the full 12,000/s; what matters is measuring and deciding user behavior in advance.

## 56. Comprehensive Lab: Designing Alerts for Caffeine + Redis + DB

An e-commerce platform uses Spring Boot, Caffeine L1, Redis L2, DB source, and CDN. **Assumed** parameters:

- 30,000 total eligible catalog requests/s reaching the Spring Boot origin.
- 80% L1 valid hit ratio under normal conditions.
- 90% Redis L2 conditional valid hit ratio on L1 misses.
- Other DB baseline workload: 500 queries/s.
- Safe total DB workload capacity: 1,800 queries/s in this scenario.
- Redis GET timeout: 150 ms during a network partition.
- Source fallback budget: 1,200 reads/s above baseline.
- API user availability SLO: 99.9% over 30 days.
- Critical catalog GET latency target: 250 ms.
- Over the past 1 hour, bad-request ratio is 2.0%; over the past 5 minutes, 2.4%.
- A deployment drops Caffeine L1 hit to 50% for 10 minutes.
- When Redis is unavailable, L2 attempts hit an OPEN breaker; all L1 misses may require the source.
- An outbox event for product rev104 has been pending for 80 seconds; public detail freshness contract is 30 seconds.
- A permission revocation canary receives a private field after commit.
- CDN edge shows a 99% hit rate, yet some responses still return product rev103.

### Questions

1. Normally, how many Redis L2 lookups/s occur?
2. Normally, how many DB source reads/s come from double misses?
3. What is normal total DB QPS under these assumptions?
4. During a Redis outage with L1 still at 80%, what is source fallback demand/s?
5. With 1,200 additional fallback reads/s, how much source demand/s can be denied if no other safe fallback exists?
6. If a deployment drops L1 hit to 50% while Redis remains unavailable, what does fallback demand become?
7. Compute the error budget ratio E for the 99.9% SLO.
8. In the 1-hour window, what burn rate corresponds to a 2% bad ratio?
9. Sustaining a 2% bad ratio for 1 hour over 30 days consumes what percentage of the error budget?
10. Do 2% over 1 hour and 2.4% over 5 minutes meet a 14.4× fast-burn threshold?
11. DB QPS stays below 1,800/s because the budget blocked requests. Can we conclude the user SLO is healthy?
12. Redis returns 100% MISSes with zero timeouts after a restart; should a Redis transport alert fire?
13. Caffeine evictions spike after deployment while API latency and DB stay within budget: page or ticket?
14. Outbox pending 80 seconds against a 30-second freshness contract: which alert is needed and what must be verified?
15. Does a 99% CDN hit rate prove product rev104 is visible?
16. A permission canary exposes one private field after revocation: do we wait 5 minutes for an error-budget alert?
17. If the HTTP histogram only captures origin requests, can it be called client end-to-end latency?
18. What are two common pitfalls when writing PromQL over metrics with missing traffic/scrapes?
19. List at least five metrics needed on a "cache-source overload" page.
20. Write a minimal alert title and initial runbook action for three scenarios: Redis outage, TTL avalanche, and stale critical data.

## 57. Suggested Answers and Explanations

**1. Redis L2 lookups:**

\[
Q_{L2}=30,000(1-0.8)=6,000/s
\]

**2. DB reads from double misses:**

\[
Q_{\mathrm{DB,miss}}=6,000(1-0.9)=600/s
\]

**3. Normal total DB:**

\[
Q_{\mathrm{DB,total}}=500+600=1,100/s
\]

Leaving 700/s headroom if other workloads and query costs remain unchanged.

**4. Redis outage, L1 80%:** 6,000 source reads/s demanded; zero L2 hits.

**5. Denied demand:** 6,000 − 1,200 = **4,800/s** may be rejected or take another fallback. Total DB under the limiter is ~1,700/s, still under 1,800/s, yet thousands of user failures may occur.

**6. L1 50%:** 30,000 × 0.5 = **15,000 source reads/s** desired. Capped at 1,200/s, roughly 13,800/s lack permits.

**7. Error budget ratio:**

\[
E=1-0.999=0.001
\]

**8. Burn rate over 1 hour:**

\[
B=0.02/0.001=20
\]

**9. 30-day budget consumed in 1 hour:**

\[
20\times\frac{1}{30\times24}\times100\%
\approx2.78\%
\]

Ratio conditions and denominators follow the defined SLO.

**10. Fast burn:** 1 hour = 20×; 5 minutes = 24×. Both exceed 14.4×; assuming sufficient traffic and required `for` duration, the alert should fire.

**11. No.** A source rate limiter can keep DB QPS under cap while rejected fallbacks and API 503s spike. Measure denied requests and user bad ratio.

**12. No.** Redis nil/MISS is a valid GET outcome. Alert on source demand/cold refill rather than misclassifying it as a Redis transport failure.

**13. Consider a ticket/dashboard** for standalone eviction/hit ratio behavior. Escalate severity only when source saturation/user impact occurs or evictions affect security/correctness.

**14. Outbox lag > freshness SLO signals a breach or imminent risk.** Verify DB commit revision, event state, origin L1/L2, CDN purge, and response revision probes; do not simply tweak TTL.

**15. No.** The CDN may HIT an old representation refilled from a stale origin; verify actual served revisions against the source.

**16. No.** A confirmed privacy/permission violation must trigger security incident policy immediately, independent of availability SLO burn.

**17. No.** Spring origin histograms miss CDN HITs that never reach origin and also omit client/browser/network latency.

**18.** A zero/absent denominator can yield empty results; lost scrapes/exporters can make alerts disappear or skew ratios. Add volume gates and telemetry-health checks.

**19.** At minimum: user bad ratio/latency; Redis errors/breaker; conditional L1/L2 hit/miss; fallback demand/denied; DB QPS/pool wait; recent purge/deploy markers; and source freshness if relevant.

**20. Example alerts and actions:**

| Incident | Alert Title | Initial Runbook Step |
| --- | --- | --- |
| Redis outage | Catalog user SLO burn + Redis timeout | Hold breaker/source budget, verify topology; monitor cold recovery |
| TTL avalanche | DB fallback saturation after cache misses | Single-flight/budget/prewarm; do not FLUSH |
| Stale critical | Source revision visibility SLO violation | Verify DB commit, origin readiness, L1/L2 invalidation, targeted CDN purge |

**Learning takeaway:** on-call engineers need user symptoms, source risk, and correctness boundaries before intervening.

## 58. Common Anti-Patterns in Cache Alerting

| Anti-pattern | Why Wrong | Fix |
| --- | --- | --- |
| Page when Redis hit ratio < 90% | Detached from user/source impact | Conditional hit + source budget/SLO |
| Treat every cache MISS as a Redis error | Normal cold cache triggers incidents | Separate MISS from transport errors |
| Use global Redis keyspace hit rate for one API | Multiple services/commands share denominator | Instrument by region and logical lookup |
| Watch only DB QPS, ignore denied fallbacks | Rate limiter hides user failures | Add source budget rejected and API SLI |
| Add L1 and L2 HITs directly | Different denominators, double counting | Conditional hit ratios |
| Average per-pod p99 values | Percentiles do not add linearly | Merge histograms by buckets |
| Monitor only origin latency when CDN is large | CDN HITs never reach origin | Edge/RUM/synthetic telemetry |
| Use `Age=0` to prove fresh source data | CDN may have just re-cached stale data | Source revision visibility probes |
| Assume 5m remaining TTL means valid data | TTL does not reflect DB commits | Invalidation/revision SLO |
| Page on standalone Caffeine eviction | Normal eviction policy may be working properly | Composite alerts with source/user impact |
| Page on every pod's Redis timeout | Alert storm | Group/inhibit by failure domain |
| Suppress all SLOs during every deploy | Masks real user failures | Dampen nuisance warnings only, with expiry |
| Apply identical thresholds across all routes | Business criticality differs | Per-user-journey SLOs |
| 1 error out of 2 requests pages the entire fleet | Noisy low-volume ratio | Minimum samples or critical-flow probes |
| Put raw user/product/cache keys in labels | Cardinality/PII/cost risks | Route/region/outcome enums |
| Count retry attempts as logical lookups | Skewed HIT/error ratios | Separate logical vs attempt counters |
| Spring Cache metric logs HIT before revision guard | HIT may actually be rejected | Count valid hit after validation |
| Treat Redis breaker OPEN as proof Redis is down | Could be local client pool/network issue | Diagnose transport, pool, topology |
| High cache hit means no stale alert needed | Stale data can HIT 99% | Independent freshness SLI |
| Wait for error budget on security alerts | Even a small leak is severe | Separate policy/security alarms |
| Alert without a runbook | On-call does not know what to do | Owner, context, runbook, escalation |
| Treat PromQL no-data as "healthy" | Dead exporter silences alerts | Absent/scrape health alert |
| `avg(rate(counter))` instead of `sum` for fleet QPS | Miscounts source throughput | Aggregate along the proper dimension |
| Never verify histogram buckets exist | p99 query returns nothing | Validate actual metric schema |
| Alert on brand-new metrics without baselines | False positives | Load/canary/recording-rule tests |
| Ignore config deploys or tenant traffic mix | Confusing hit ratio drift | Change annotations, cohort metrics |
| Alert only on DB CPU without checking pools | Pool queueing occurs before CPU spikes | Pending/queue wait/deadlines |
| Close incident as soon as Redis PING turns green | Cold cache/DB still overloaded | API SLO + source headroom verification |
| Allow stale permissions to reduce source QPS | Permission violation | Fail closed, authoritative authz |
| Never test HALF_OPEN cold recovery | Redis recovers, DB collapses | Game day recovery phases |
| Boost hit rate by caching private data broadly | Data leak | Data minimization and scope-aware policies |

## 59. Acceptance Checklist for Cache Alerting Systems

### SLI/SLO and Users

- [ ] Clear definitions exist for user journeys, good/bad requests, and route scopes.
- [ ] Availability, latency, and correctness/freshness SLOs are separated.
- [ ] Error-budget policies exist for high-traffic endpoints.
- [ ] Dedicated low-volume rules/probes cover critical endpoints.
- [ ] Valid 404 responses are not automatically treated as server outages.
- [ ] RUM/CDN/synthetic telemetry exists where edge HITs bypass origin.
- [ ] Security correctness alerts run independently of availability/error budgets.
- [ ] Revision/age evidence sources exist for measuring staleness.

### Cache and Source Load

- [ ] L1 and L2 hit ratios use proper conditional denominators.
- [ ] HIT_VALID, MISS, NEGATIVE, STALE, ERROR, BYPASS, and CIRCUIT_OPEN are classified separately.
- [ ] Source fallback demand, permitted, denied, and queue wait are measured.
- [ ] DB QPS relies on tested capacity/headroom rather than magic thresholds.
- [ ] Pool pending/active, slow queries, CPU/IO, and replication lag are tracked where applicable.
- [ ] Redis timeouts/latency, eviction/memory, and breaker states are tracked.
- [ ] Single-flight collapsed loads and cold-cache/TTL stampede signals exist where used.
- [ ] Outbox oldest age, retries, and CDN purge completion/visibility lag are tracked.
- [ ] Version guards and source revision mismatch counters are instrumented.
- [ ] Pre-saturation source alerts exist where meaningful lead time exists.

### Metrics, PromQL, and Data Quality

- [ ] Actual Micrometer/exporter output matches metric names and labels for the running version.
- [ ] Logical lookups are not double-counted across driver retries.
- [ ] Counters and gauges follow strict semantics.
- [ ] Fleet p99 is computed from merged histograms, never averaged pod p99s.
- [ ] PromQL ratios handle zero/absent denominators and minimum traffic gates.
- [ ] Scrape/`up`/telemetry-absence alerts exist.
- [ ] Recording rules are tested against synthetic test series.
- [ ] Route templates replace dynamic URLs.
- [ ] No raw user IDs, product IDs, keys, emails, or tokens appear in metric labels.
- [ ] Metric cardinality and telemetry costs are bounded.
- [ ] Trace sampling does not replace counters representing full request volume.
- [ ] Deploy/change metadata is visible without creating high-cardinality labels.

### Alert Policy and Operations

- [ ] Every page includes an owner, severity, summary, dashboard, and runbook.
- [ ] Alerts prioritize user SLO, source exhaustion, and security correctness.
- [ ] Multi-window burn detection reduces noise where appropriate.
- [ ] Grouping/inhibition follows failure domains without muting security alerts.
- [ ] Silences/maintenance windows carry expirations and audit trails.
- [ ] Escalations trigger if alerts go unhandled or worsen.
- [ ] Alerts do not page solely on Caffeine eviction or Redis hit-ratio drift.
- [ ] Separate runbooks cover Redis outage, cold cache, source overload, and freshness.
- [ ] Post-Redis-recovery checks verify L2 warming and DB load.
- [ ] Post-incident reviews track false pages, missed detections, and response times.

### Testing

- [ ] Controlled tests cover Redis timeouts/breaker OPEN.
- [ ] Tests verify 100% MISS with healthy Redis does not fire transport outages.
- [ ] Tests cover TTL avalanches and multi-key source misses.
- [ ] Tests verify active source budgets with rising user 503s.
- [ ] Tests cover high CDN hits serving stale revisions.
- [ ] Tests cover permission revocation and cross-tenant data leaks.
- [ ] Tests cover invalidation backlogs and partial L1 propagation.
- [ ] Tests cover missing histogram metrics and absent scrape data.
- [ ] Tests cover low traffic and pod-restart counter resets.
- [ ] Tests verify alerts route to the right receiver without spawning dozens of duplicate pages.
- [ ] Tests verify deployment cold-start suppression never masks user SLOs.
- [ ] Fault injection is never run on production Redis/DB or with unauthorized sensitive data.

## 60. Conclusion

**Cache alerts are most valuable when they protect user experience and source capacity, rather than merely reflecting a pretty or ugly HIT/MISS percentage.** A Redis cache with a low hit rate while the API remains fast and the DB retains headroom may simply need tuning. Conversely, a 99% hit ratio can coexist with authorization bugs, stale data, or rate-limiter rejections that an isolated cache dashboard misses completely.

In DATA_CACHING, start from **user SLIs/SLOs and error-budget burn**, measure **DB/source demand, permitted/denied fallbacks, and saturation**, distinguish **Caffeine L1 from Redis L2 conditional hits**, add **freshness/security probes**, and design alerts equipped with **runbooks, owners, severities, grouping, and post-incident verification**. Coordinating telemetry, TTL, eviction, invalidation, circuit breakers, single-flight, and source-load budgets allows caching to cut latency and cost without obscuring source failures or data correctness.
