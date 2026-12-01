# Establishing Performance Baselines and Meaningful Alert Thresholds

A NoSQL system can handle thousands of queries per second while remaining healthy, yet it can also time out under low load if a partition becomes too hot, a replica falls far behind, the connection pool runs out of capacity, or compaction cannot keep up. CPU at 85% does not by itself prove an incident, and CPU at 35% does not by itself prove everything is normal. Therefore, rules such as "alert when CPU > 80%" or "alert when query is slower than 100 ms" easily generate noisy alerts and miss real failures.

A **performance baseline** describes the normal metric distribution of a system under a **specific workload, time window, dataset, and configuration**. **Meaningful alert thresholds** indicate when a metric shows that users are affected, a service is at risk of violating its SLO, or a resource is approaching exhaustion to the point where clear action is required.

In the **Observability and Diagnosis** chapter of the **Database No SQL** module, this lesson teaches how to establish baselines for throughput, p50/p95/p99, error rate, capacity, replication, and CDC; design SLIs/SLOs, error budget burn-rate alerts, dynamic alerts, and anti-flapping mechanisms; monitor engine-specific signals for MongoDB, Cassandra, DynamoDB, Redis, and search engines; instrument Java applications with Micrometer; and design dashboards, runbooks, and alert tests.

> **Principle:** A baseline answers "how does the system behave when normal in this context?", whereas a useful alert must also answer "what is at risk, how severe is it, and who can act right now?".

## 1. Why a Single Static Number Is Easily Wrong

Suppose a listing read API produces the following results:

| Period | Requests/s | p95 | Error rate |
| --- | ---: | ---: | ---: |
| Weekday | 500 | 28 ms | 0.02% |
| Weekend evening | 2,000 | 45 ms | 0.03% |
| Incident | 300 | 430 ms | 3.2% |

An alert `p95 > 40ms` will fire on weekend evenings even though the service may still meet the expected user experience. Conversely, if you only watch for high throughput, the incident in the third row goes undetected.

You must distinguish:

- **Anomaly:** a metric deviating from the baseline.
- **SLO violation:** users are not receiving the targeted quality.
- **Capacity risk:** a resource is nearing its limit and may soon cause an SLO violation.

An anomaly does not necessarily warrant a page, while an SLO violation cannot be ignored just because it still resembles the baseline.

## 2. A Baseline Is a Contextual Distribution

An example baseline:

~~~text
service: listing-api
operation: getListingById
region: A
traffic class: interactive reads
observation: weekday and weekend cycles

requests/s: median 500, peak 2,000
latency: p50 12ms, p95 35ms, p99 80ms
bad-request rate: 0.02%
driver pool wait p99: 6ms
cache hit rate: 91%
~~~

All values in this example are **hypothetical for learning purposes**, not production thresholds you can copy verbatim.

It must be accompanied by DB/driver version, node count, schema/index, data size, query mix, cache state, consistency level, and measurement timestamp. Do not compare a benchmark on a small staging dataset against production p95 and assume they are equivalent.

## 3. SLI, SLO, SLA, and Error Budget

| Concept | Meaning |
| --- | --- |
| Metric | Operational measurement over time |
| SLI | Indicator measuring service quality |
| SLO | Target for an SLI over a window |
| SLA | Service commitment that may carry liability clauses |
| Baseline | Background behavior in a defined context |
| Error budget | Allowable failure rate under the SLO |
| Burn rate | Rate at which the error budget is consumed |
| Alert | Condition that detects and routes an actionable issue |
| Runbook | Investigation/mitigation/recovery procedure |

CPU is a useful diagnostic metric, but it is not itself a user-experience SLI. An SLI should measure outcomes users care about: requests returning correct results, fast enough, with appropriate data freshness.

## 4. Stratifying Workloads Before Measuring

A single cluster may run all of the following:

~~~text
getListingById            → point lookup
searchListings            → range/filter/full-text
reserveInventory          → conditional update
exportMonthlyTransactions → long scan
processChangeStream       → CDC consumer
~~~

If you lump all operations into a single histogram, many fast point lookups can mask slow booking transactions.

| Stratification dimension | Example |
| --- | --- |
| Operation | get, search, reserve, export |
| Read/write | Point read, write, bulk |
| Query shape | Indexed lookup, scan, aggregation |
| Traffic class | User interactive, batch job |
| Region | Local/cross-region |
| Data size | Small/large partition |
| Tenant class | Regular/heavy |
| Cache state | Hit, miss, warm-up |
| Consistency | Eventual/stronger mode |

Do not use individual `userId`, `reservationId`, or raw queries as metric labels because cardinality can explode. For specific entities, use controlled logs/traces.

## 5. Measurement Path from User to Storage Engine

~~~text
Web/Mobile
     |
API Gateway
     |
Java Service -- queue/serialization/retries
     |
NoSQL Driver -- pool wait/network
     |
Coordinator/Router -- partition/replica routing
     |
Storage Engine -- index/disk/compaction
~~~

A request can take 500 ms even when DB server execution is only 25 ms if pool wait, backoff, and network account for most of the time.

**End-to-end latency** is a strong candidate for an SLI. **Driver latency, server execution, queue, and disk metrics** help pinpoint the root cause. Do not substitute the execution time of a query inside the DB for user-perceived latency.

## 6. RED and USE

**RED** for requests/services:

- **Rate:** operations per second.
- **Errors:** count/rate of failures.
- **Duration:** latency distribution.

**USE** for resources:

- **Utilization:** CPU, disk, RAM, network, connections.
- **Saturation:** queues, pool wait, throttling, rejected requests.
- **Errors:** errors at the resource layer.

~~~text
Booking p99 ↑ and error rate ↑
          |
          +→ Driver pool wait ↑
          +→ Hot partition throttling ↑
          +→ Disk latency ↑
          +→ Compaction backlog ↑
~~~

RED tells you **users are affected**; USE helps explain **why**.

## 7. Building an Availability SLI with Correct Semantics

\[
SLI_{\text{availability}}=
\frac{\text{good eligible requests}}
{\text{all eligible requests}}
\]

You need to define:

1. Which requests are eligible for the denominator?
2. Does an HTTP 400 from invalid client input count as bad?
3. A booking rejected because inventory is sold out may be a valid business outcome.
4. Does a DB timeout count as bad?
5. Does HTTP 200 with wrong data count as good?
6. Do multiple SDK retries count as multiple user requests?

**Business invariants** such as no double-booking require dedicated checks and alerts. A severe correctness violation cannot be legitimized by an availability error budget.

## 8. Building a Latency SLI

Example SLO:

> 99% of valid listing reads return correct results within 250 ms, measured over a rolling 30-day window.

\[
GoodLatencyFraction=
\frac{\text{eligible requests succeeding within 250ms}}
{\text{all eligible requests}}
\]

The 250 ms value is **illustrative**. A product with different requirements might need 100 ms or 800 ms. Distinguish a 30-day good-request fraction from a 5-minute p99; they are not inherently equivalent in window or aggregation method.

## 9. Error Budget

For a 99.9% good-requests SLO:

\[
AllowedBadFraction=1-0.999=0.001=0.1\%
\]

If there are 10 million eligible requests:

\[
10{,}000{,}000\times0.001=10{,}000
\]

Roughly 10,000 bad requests represent the entire budget in this example.

Do not pick an SLO just because the current system easily achieves it. An SLO must reflect user needs and required reliability, and only then do you measure the gap between the baseline and the target.

## 10. Error Budget Burn Rate

With an allowed bad fraction of 0.1%, if the current bad fraction is 1.44%:

\[
BurnRate=\frac{0.0144}{0.001}=14.4
\]

There are approximately 720 hours in 30 days. If a burn rate of 14.4 persists for one hour under appropriate assumptions:

\[
14.4\times\frac{1}{720}=2\%
\]

That is roughly 2% of the 30-day budget.

A reference **multi-window** configuration:

| Alert | Long window | Short window | Burn rate |
| --- | --- | --- | --- |
| Fast burn | 1 hour | 5 minutes | Both >14.4 |
| Sustained burn | 6 hours | 30 minutes | Both >6 |
| Slow burn | 24 hours | 2 hours | Chosen per policy |

The short window detects and resets quickly; the long window reduces noise. These numbers are **not mandatory defaults** and must be tuned for your SLO, traffic, urgency level, and on-call structure.

## 11. Percentiles: p50, p95, p99

| Metric | Purpose |
| --- | --- |
| Mean | Average; easily hides the tail |
| p50 | Median experience |
| p95 | Slower-than-usual request group |
| p99 | Tail latency |
| Maximum | Extreme value, easily noisy |

If a few requests are very slow while the majority are fast, the mean can still look fine. Therefore, use **distributions**, not just averages.

### Pitfalls

- p99 over a set of 20 requests is unstable.
- Do not average per-node p99 values to compute a global p99.
- Histogram quantiles have approximation error depending on buckets.
- Request timeouts must be counted in SLIs/errors and must not silently disappear from latency instrumentation.

## 12. Histograms and PromQL

A classic histogram:

~~~text
nosql_operation_seconds_bucket{operation="getListing",le="0.05"}
nosql_operation_seconds_bucket{operation="getListing",le="0.10"}
nosql_operation_seconds_bucket{operation="getListing",le="0.25"}
nosql_operation_seconds_bucket{operation="getListing",le="+Inf"}
~~~

PromQL computing p99 by operation:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(nosql_operation_seconds_bucket[5m])
  )
)
~~~

This is a pattern for classic histograms; for native histograms or different metric names, adjust the query accordingly. Buckets should cover key latency/SLO boundaries.

**Wrong:** averaging p99 of server A and server B when traffic differs significantly. **Better:** aggregate histogram observations and compute the quantile across the full set.

## 13. Measuring Both Successes and Failures

If a timer only records after a query succeeds:

~~~java
long start = System.nanoTime();
Result result = database.query();
timer.record(System.nanoTime() - start);
return result;
~~~

Then errors/timeouts cause the method to throw an exception before recording. p99 may look **faster right when the system is failing heavily**.

Record inside `finally` and increment a classified error counter. Distinguish:

- **Logical request latency:** from when the user request arrives until it finishes.
- **Driver attempt latency:** a single DB call, which may retry.
- **Retry/backoff count/duration:** explains why the total request was slow.

A request that succeeds after retries should not be counted as three user requests if it is actually a single client request.

## 14. Benchmarks and Coordinated Omission

A load generator that sends the next request **only after the previous request completes** reduces the arrival rate when the server slows down. That makes tail latency under fixed load look overly optimistic.

When testing performance at a predetermined arrival rate, understand open-loop vs. closed-loop load generation and coordinated omission. A sequential loop of 1,000 requests does not prove the system can sustain 1,000 concurrent requests.

## 15. Building Baselines Across Full Time Cycles

Do not use a quiet day as representative:

- Hourly and weekend peaks.
- Promotions/campaigns.
- Imports/backups/repairs.
- Scheduled compaction.
- Cache cold starts.
- Autoscaling/failover.
- Dataset growth.

For systems with weekly cycles, you usually need to measure multiple representative weekly cycles; if there are monthly cycles, collect corresponding data. There is no fixed number of weeks that fits every deployment.

### Essential Metadata

~~~text
Period and sample interval
Workload/query shape
Traffic volume and concurrency
DB/schema/index version
Node class and cluster size
Region and consistency mode
Cache hit/miss state
Known incidents and maintenance windows
~~~

Do not silently delete every bad data point to make the baseline look pretty. Label incidents and separate the current baseline from the **improvement target**.

## 16. Seasonality and Conditional Baselines

~~~text
02:00–06:00: 100 requests/s
09:00–17:00: 700 requests/s
20:00–23:00: 2,500 requests/s
Sunday peak: 4,000 requests/s
~~~

A static QPS threshold will repeatedly fire "spike" alerts during legitimate peaks.

\[
ExpectedMetric=f(hourOfWeek,trafficBucket,operation,region)
\]

You can compare Saturday 20:00 p95 against previous Saturday 20:00 windows, or within the same 2,000–4,000 requests/s bucket.

Do not prematurely "learn" a one-off incident or non-recurring traffic spike as normal seasonality.

## 17. Skew, Hot Partitions, and Tenants

~~~text
Tenant A: 500 req/s across 100 partitions.
Tenant B: 200 req/s on one partition.
~~~

Even with lower total load, Tenant B can suffer heavy throttling.

Measure per-partition/per-shard load where the DB supports it, top-K hot keys, heavy tenants, and query fan-out. Use sampling/traces when you cannot create millions of metric series; **do not put per-user `userId` into Prometheus labels**.

## 18. Static, Relative, and Dynamic Thresholds

| Threshold type | Example | When appropriate |
| --- | --- | --- |
| Hard/SLO | Good request ratio violates SLO | User impact |
| Static capacity | Disk free near danger zone | Technical boundary |
| Relative | p95 is 2x same-cohort baseline | Regression |
| Seasonal | QPS lower than expected for the hour | Cyclical traffic |
| Forecast | Disk will fill in 3 days | Proactive scaling |
| Composite | Latency + throttling rise together | Diagnosis and noise reduction |

Warning example:

~~~text
p95 > max(2 × expected_p95, 120ms)
for 15 minutes
AND traffic > 50 requests/s
~~~

All thresholds above are **illustrative only**. If the SLO requires 100 ms, do not use a 120 ms floor that ignores violations. The SLO burn alert must remain independent.

## 19. Robust Median/MAD Method

Suppose the baseline p95 for the same workload across seven timestamps is:

~~~text
90, 94, 97, 100, 105, 108, 145 (ms)
~~~

Median = 100 ms. Absolute deviations:

~~~text
10, 6, 3, 0, 5, 8, 45
~~~

MAD = median of the above set = 6 ms.

\[
z_{\text{robust}}\approx
\frac{|x-\operatorname{median}(x)|}
{1.4826\times MAD}
\]

If MAD=0 or the sample size is too small, you must have a fallback. A statistically anomalous value does not necessarily mean users are impacted; check the SLO and required action. If the baseline p95 is already 600 ms when the SLO is 250 ms, **do not raise the threshold to 900 ms simply because the system has been slow for a long time**.

## 20. Duration and Hysteresis

When latency oscillates:

~~~text
100, 152, 99, 155, 101, 150 ms
threshold = 150ms
~~~

Alerting immediately on every point crossing the threshold causes flapping.

Consider:

- `for: 10m` or an appropriate window.
- Rolling metrics.
- Hysteresis: open >150ms, close when <120ms long enough.
- Traffic/sample floor.
- Severity tiered by impact.

Do not delay severe errors such as data loss or double-booking for too long just to reduce noise.

## 21. Tiering Pages, Tickets, and Dashboards

~~~text
PAGE:
  User-facing SLO fast burn,
  critical correctness/durability failure,
  imminent resource exhaustion.

TICKET:
  Query regression, compaction backlog trend,
  mild replica lag, capacity planning.

DASHBOARD:
  Expected CPU peak, normal TTL expirations,
  planned background processing.
~~~

An alert saying only "CPU 80%" without action, scope, or impact is usually insufficient reason to page.

Conversely, a resource alert can justify paging **before users are impacted** if quorum loss or disk exhaustion is imminent and time to remediate is short.

## 22. NoData Is a Distinct State

If an exporter stops scraping, error rate alerts may stay silent:

~~~text
No request series.
No error series.
~~~

Distinguish **genuinely zero traffic**, **broken telemetry pipeline**, and **service down**.

Use:

- Target `up`/heartbeat.
- Black-box synthetic probes.
- Expected scheduled job completion.
- NoData/missing series detection.
- Policy for zero or NaN denominators.

An empty dashboard does not prove the service achieved 0 ms latency.

## 23. Saturation and Little's Law

In a relatively stable system:

\[
L=\lambda W
\]

Where `L` is the average work in the system, `λ` is throughput, and `W` is time in the system. For example, 1,000 requests/s × 0.1s ≈ 100 in-flight requests.

At saturation, queue depth, pool wait, timeouts, throttling, and p99 typically rise while throughput stops scaling with arrival rate. Do not look only at CPU, because a single hot partition or a single storage node can be the bottleneck.

## 24. Finding the Capacity Knee

An illustrative load test:

~~~text
100 req/s   → p95 20ms
400 req/s   → p95 25ms
800 req/s   → p95 40ms
1100 req/s  → p95 90ms
1200 req/s  → p95 220ms + throttling
~~~

The knee near 1,100–1,200 req/s for that **tested configuration and workload** can be used to alert when forecasted peaks enter the risk zone.

You must verify read/write mix, payload size, key skew, consistency mode, cache hit ratio, and background compaction. Do not turn a single benchmark into a universal "hard capacity" for every scenario.

## 25. MongoDB: Metrics to Measure

| Group | Signals |
| --- | --- |
| API/driver | Operation p95/p99, timeout, pool wait |
| Query plan | Documents examined, keys examined, returned |
| Query efficiency | Examined/returned ratio |
| Storage | Disk latency, cache pressure |
| Replication | Secondary lag/failover health |
| Concurrency | Lock/queue contention |
| Sharding | Per-shard load/hot shard |
| Diagnostics | Slow query, explain, profiler samples |

Example:

~~~text
Normal:   p99=40ms, pool wait=5ms, examined/returned=1.2
Incident: p99=800ms, pool wait=300ms, examined/returned=1.2
~~~

The query plan did not change much, yet pool wait surged. Inspect connection pool saturation, concurrency, and network before adding an index.

Profiling/logging can introduce overhead; sampling and retention must be reasonable.

## 26. Cassandra: Compaction and Partitions Matter

| Signal | Purpose |
| --- | --- |
| Coordinator read/write latency | Request quality |
| Timeouts/unavailable | Client errors |
| Pending compactions | Backlog and read/write amplification |
| Tombstones scanned | Resource-heavy queries |
| SSTable count | Read amplification |
| Memtable flush tasks | Write path pressure |
| Dropped messages/queues | Saturation |
| Node GC/heap | Pauses |
| Disk latency/free space | Headroom |
| Repair/replica state | Durability/consistency maintenance |
| Hot partitions/nodes | Skew |

For example, nodes at 95%, 30%, and 28% CPU: an average around 51% hides one node that may be timing out severely. You need per-node/per-partition metrics, not just cluster averages.

Increasing timeouts can mask surface errors while inflating in-flight work; find the bottleneck such as tombstones, compaction, or disk.

## 27. DynamoDB: Consumed Capacity and Throttling

Observe:

- Logical SDK request latency.
- Throttling reasons/events.
- Consumed RCU/WCU and capacity mode.
- Provisioned/autoscaling state if applicable.
- Hot partition/key skew.
- Query vs. Scan workload.
- Evaluated/returned items and filter cost.
- Retry attempts/backoff.
- `ConditionalCheckFailed` per business contract.
- DynamoDB Streams consumer lag.

Example:

~~~text
Table consumed WCU = 2,100/s (normal)
One hot partition = 8% writes throttled
~~~

An alert on "table WCU usage >80%" may miss the issue. On-demand and provisioned modes have different capacity semantics.

`ConditionalCheckFailed` can be a legitimate inventory contention outcome rather than a system error by default.

## 28. Redis: Hit Rate, Eviction, and Freshness

| Signal | Meaning |
| --- | --- |
| Cache hit/miss ratio | Effectiveness |
| Evictions vs. expirations | Memory pressure vs. TTL |
| Used memory/fragmentation | Headroom |
| Command latency/slow log | Performance |
| Blocked clients/connections | Contention |
| Hot keys | Skew |
| DB fallback QPS | Cache miss impact on origin |
| Replica lag/failover | Availability |
| Stale version samples | Correctness/freshness |

A hit ratio drop from 95% to 80% can drive a massive surge in DB fallback traffic. Yet a high hit ratio can still return stale data. **Effective caching and correct caching are two separate criteria**.

Normal TTL expiry is not the same as eviction due to memory exhaustion. Do not page simply because keys expire normally.

## 29. Search Engines: Fast Queries Can Still Be Stale

For OpenSearch/Elasticsearch:

- Search p95/p99.
- Query/indexing rejects.
- Thread pool queues.
- JVM heap/GC.
- Shard count/size/skew.
- Segment merge/indexing pressure.
- CDC ingestion backlog.
- Refresh/query-visible freshness lag.

~~~text
Search p95 = 25ms, normal.
Source latestVersion = 240.
Search latestVersion = 205.
Projection lag = 120s.
~~~

Search is fast, but the data is **not fresh**. Separate the query-latency SLI from the freshness SLI.

## 30. Measuring CDC Latency from Commit to Visibility

~~~text
t0 = DB commit
t1 = CDC capture
t2 = Broker publish
t3 = Consumer update
t4 = Search query sees new version
~~~

\[
CaptureLag=t_1-t_0
\]

\[
VisibleLag=t_4-t_0
\]

If the SLO is "99% of search changes visible within 10 seconds", a broker ACK or zero consumer lag does not prove compliance. Use a version watermark or synthetic probe until a query sees the new version.

Across different host clocks, watch out for clock skew and the source of commit ordering.

## 31. Thresholds by Business Requirement

| System/read path | Freshness to protect |
| --- | --- |
| Search listing | Often can be eventual |
| Analytics dashboard | Can lag by minutes |
| Recently edited profile | May require read-your-writes |
| CDC notifications | Has target delivery delay |
| Booking inventory decision | Must revalidate at the authority |

Do not apply a single "replica lag >10s" threshold to every service. Search freshness differs from a booking commit decision.

## 32. Process for Choosing Alert Thresholds

1. Choose the user impact/capacity risk.
2. Define the SLO/technical invariant.
3. Measure the baseline for the right workload/region/time.
4. Determine safe headroom.
5. Set actionable warnings.
6. Set pages based on SLO burn/imminent failure.
7. Add minimum traffic/sample floors.
8. Choose duration/hysteresis.
9. Route to an owner/runbook.
10. Backtest against normal periods and incidents.

### Illustrative Table

| Signal | Baseline | Warning | Page |
| --- | --- | --- | --- |
| Listing p95 | 35ms | >90ms 15m, sufficient traffic | SLO burn |
| Booking bad rate | 0.02% | >0.2% sustained | Multi-window burn |
| CDC visible lag p99 | 1.5s | >5s 10m | Freshness SLO violated |
| DB pool wait p99 | 4ms | >50ms 10m | SLO impact |
| Redis evictions | ~0 | Increased + cache misses | DB fallback SLO burn |
| Disk free | 45% | Forecast headroom short | Imminent exhaustion |

**All thresholds in the table are hypothetical examples**, not default production values.

## 33. Composite Alerts and False Negatives

~~~text
Alert if:
  p99 > 400ms for 10m
  AND traffic > 100 requests/min
  AND timeout rate elevated
~~~

This can reduce false positives. However, if the timeout metric disappears, the AND condition can mask an incident. You must have an independent SLO detector and a telemetry-loss alert. Do not stack extra conditions just to reduce pages at the cost of missing user impact.

## 34. PromQL for Operations and Timeout Fraction

Assuming these metrics:

~~~text
nosql_operations_total{operation="reserve",status="success"}
nosql_operations_total{operation="reserve",status="timeout"}
nosql_operation_seconds_bucket{operation="reserve",le="0.25"}
~~~

Rate:

~~~promql
sum by (operation) (
  rate(nosql_operations_total[5m])
)
~~~

Timeout fraction:

~~~promql
sum by (operation) (
  rate(nosql_operations_total{status="timeout"}[5m])
)
/
clamp_min(
  sum by (operation) (
    rate(nosql_operations_total[5m])
  ),
  0.001
)
~~~

`clamp_min` only prevents arithmetic division by a tiny denominator; it does not solve sample size or missing series issues. The alert still needs a traffic floor and a NoData policy.

## 35. Illustrative Prometheus Alert Rule

~~~yaml
groups:
  - name: nosql-example
    rules:
      - alert: ListingLatencyRegression
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(nosql_operation_seconds_bucket{
                operation="getListing"
              }[5m])
            )
          ) > 0.12
          and
          sum(
            rate(nosql_operations_total{
              operation="getListing"
            }[5m])
          ) > 50
        for: 15m
        labels:
          severity: warning
          team: listing
        annotations:
          summary: "Listing latency regression"
          description: "Check deploy, driver pool and query plan."
          runbook_url: "https://example.invalid/runbooks/listing"
~~~

The values 0.12s, 50 req/s, and 15m are **learning placeholders**. The `example.invalid` URL is a placeholder, not a real runbook. Adjust selectors by region/cohort, metric naming, and NoData handling for real use.

## 36. Java Micrometer Instrumentation

A Java service using Micrometer:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class NoSqlTelemetry {
    private final MeterRegistry registry;

    public NoSqlTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(
            String operation, Callable<T> action)
            throws Exception {

        Timer timer = Timer.builder("nosql.operation")
                .tag("operation", operation)
                .publishPercentileHistogram()
                .register(registry);

        Timer.Sample sample = Timer.start(registry);
        String status = "success";
        try {
            return action.call();
        } catch (Exception error) {
            status = "error";
            throw error;
        } finally {
            sample.stop(timer);
            Counter.builder("nosql.operations")
                    .tag("operation", operation)
                    .tag("status", status)
                    .register(registry)
                    .increment();
        }
    }
}
~~~

### Implementation Notes

- Ensure the appropriate Micrometer dependency and `MeterRegistry` are configured.
- `operation` must be a bounded set of values; do not use user IDs or raw queries as tags.
- Production should classify timeout, throttled, and business conflict instead of a simple success/error split.
- Configure histogram buckets/ranges to match the SLO.
- `finally` ensures the timer records failed operations as well.
- If the driver retries automatically, clarify whether the timer measures the logical request or a single attempt.

## 37. Driver Attempts vs. Logical Latency

~~~text
Logical request:
  DB attempt 1: 20ms → throttled
  Retry backoff: 50ms
  DB attempt 2: 25ms → success
  Total: about 95ms + overhead
~~~

If you only measure the successful DB attempt, the dashboard reports 25ms, which misrepresents user latency. You need two metric groups:

- Logical request duration/status.
- Attempt latency, retries, backoff, throttle reasons.

Do not mix attempt errors into the logical-request SLO denominator without a clear definition.

## 38. Tracing to Find Root Cause

A specific request:

~~~text
API queue: 350ms
Driver pool wait: 200ms
DB execution/network: 100ms
Serialization: 50ms
Backoff: 100ms
Total: 800ms
~~~

A trace of a **single request** shows where time was spent. However, `p99(queue)+p99(DB)+p99(serialization)` across different request sets does not automatically equal `p99(total)`.

Metrics show distributions; traces show causal paths; logs show query fingerprints/errors; the DB profiler shows execution details.

## 39. Post-Deploy Baselines and Cold Starts

A new deploy can change query plans, indexes, partition keys, cache TTLs, driver pooling, instance sizes, or CDC batch sizes.

~~~text
Version A: p95=40ms at 800 req/s.
Version B: p95=55ms at 800 req/s.
~~~

Compare the canary with matching workload, dataset, cache state, and traffic cohorts whenever possible. If B receives only heavy tenants, raw p95 comparisons can be misleading.

After a restart, cache and JIT warm-up can make latency differ from steady state. Baselines should separate the warm-up phase; however, real user requests served during warm-up still count under the SLI contract and are not exempt by default.

## 40. Capacity Forecasting

Instead of firing a "disk >90%" alert too late:

\[
TimeToFull\approx\frac{FreeCapacity}{NetGrowthRate}
\]

With 600 GiB remaining and net growth of 100 GiB/day → roughly **6 days** under a linear model.

In practice, compaction, repair, snapshots, sudden imports, and retention changes can cause usage spikes. Forecasts need uncertainty/headroom; do not treat 6 days as an exact deadline.

## 41. Alert Quality and Alert Fatigue

Track:

- Pages per on-call shift.
- Fraction of pages requiring real action.
- Time-to-detect/time-to-mitigate.
- Repeat/flapping alerts.
- Incidents with no alert (false negatives).
- Duplicate alerts sent for the same root cause.

Reduce noise via grouping/inhibition, proper severity/ownership, duration, and backtesting. **Do not simply turn off alarms to hit a low page count**; quality means detecting the right issues early enough.

## 42. Runbook for Rising p99 Latency

1. Check user impact, bad-request rate, and SLO burn.
2. Verify telemetry has sufficient samples and exporters are healthy.
3. Compare against the same-hour/traffic-cohort baseline.
4. Check recent deploys, schema, index, or cluster changes.
5. Inspect Java queues, thread pools, and retries/backoff.
6. Inspect driver connection pool wait and network.
7. Inspect query plans, partitions, compaction, and disk/GC.
8. Check replica/CDC freshness if reading projections.
9. Throttle batch load, roll back deploys, rate-limit hot traffic, or scale the actual bottleneck per the runbook.
10. Verify SLO recovery and confirm no business invariants were broken.

Do not just raise timeouts to hide a growing queue.

## 43. Runbook for Cache Miss Spikes

1. Compare hit/miss ratio against the same-workload baseline.
2. Check cold starts, TTL expiry, and evictions.
3. Check memory headroom and hot keys.
4. Check recent invalidations or deploys.
5. Measure DB fallback QPS and p99.
6. Check for stampedes/concurrent cache loads.
7. Apply single-flight, backpressure, or rate limiting when needed.
8. Do not increase TTL if it violates the freshness contract.

## 44. Runbook for Cassandra Compaction Backlog

1. Check read/write SLIs and timeouts.
2. Inspect pending compactions per node/table.
3. Check disk latency/free space, GC, and flush backlog.
4. Check tombstone scans, SSTable count, and hot partitions.
5. Identify recent batch imports, repairs, or TTL cleanups.
6. Shed load or adjust capacity/compaction per verified runbook steps.
7. Confirm the backlog drains and p99 returns to baseline.

Metrics and tuning knobs depend on Cassandra/driver version; there is no single global compaction queue threshold for all systems.

## 45. Runbook for DynamoDB Throttling

1. Identify the operation, table, index, and region.
2. Check throttling reasons and user-visible errors.
3. Compare consumed capacity against the capacity mode.
4. Check key skew/hot partitions.
5. Inspect SDK retry/backoff/latency.
6. Check autoscaling reaction if enabled.
7. Reduce batch concurrency or optimize key/access patterns.
8. Measure SLO recovery and cost.

## 46. Fault Injection and Backtesting

| Test | Scenario created | Expected outcome |
| --- | --- | --- |
| A | Artificial DB latency | Latency/SLO alert |
| B | Pool starvation | Saturation warning |
| C | Hot partition | Per-node/key throttling |
| D | CDC consumer paused | Freshness/backlog alert |
| E | Cache miss spike | DB fallback impact |
| F | Exporter stopped | NoData/TargetDown |
| G | Expected weekend peak | No false page |
| H | Query plan regression | Diagnostics warning |
| I | Disk growth spike | Forecast warning |
| J | One tenant degraded | Scoped alert |

Backtest against historical data containing both normal periods and incidents to measure false positives and false negatives. Run fault injection in a lab/staging or controlled environment.

## 47. Baseline Report Template

~~~yaml
service: "listing-api"
operation: "getListing"
database: "MongoDB"
scope:
  region: "example-region"
  trafficClass: "interactive"
observation:
  period: "representative weekly cycles"
  interval: "15s raw, 5m aggregate"
  incidents: "labeled separately"
  releaseVersion: "example-v1"
baseline:
  p50Ms: 12
  p95Ms: 35
  p99Ms: 80
  badRequestRatePct: 0.02
  poolWaitP99Ms: 6
  cacheHitRatePct: 91
slo:
  target: "99.9% good requests over 30 days"
  goodDefinition: "successful within 250ms"
alerts:
  page: "multi-window error budget burn"
  warning: "p95 regression with enough traffic"
  capacity: "forecast headroom and saturation"
owner: "listing-oncall"
runbook: "internal runbook link"
review: "after schema/index/traffic changes"
~~~

The numbers are examples; production reports must come from real metrics with links and runbooks confirmed by the operations team.

## 48. Hands-On Exercises

### Exercise 1 — Baseline and Traffic

An API has p95=35ms at 500 req/s and p95=75ms at 2,000 req/s. Is there enough evidence of a regression? What context is missing?

### Exercise 2 — RED/USE

Build a table of RED metrics for the Booking API and USE metrics for the database/driver. Classify impact vs. diagnosis.

### Exercise 3 — Denominator

An API has 100 timeouts, 500 sold-out responses, and 1,000 client validation errors. Choose how to compute the SLI per the contract.

### Exercise 4 — Error Budget

SLO 99.9%, 8 million eligible requests. Calculate the number of allowed bad requests.

**Hint:** 8,000.

### Exercise 5 — Burn Rate

Allowed bad rate=0.1%, observed=0.6%. What is the burn rate? How much % of the 30-day budget does six hours at that rate consume under stable assumptions?

**Hint:** 6 and 5%.

### Exercise 6 — p99

Node A has 100 requests with p99=500ms; Node B has 100,000 requests with p99=20ms. Why is the average of the two p99s not the global p99?

### Exercise 7 — Missing Timeout Observations

A timer records only on success. When timeouts spike, the dashboard p99 drops. Explain why and fix it.

### Exercise 8 — Seasonality

Weekend traffic is 4x higher. Design a baseline keyed by hour of week and traffic buckets.

### Exercise 9 — MAD

Compute the median and MAD of [90,94,97,100,105,108,145]. Does a high statistical deviation always warrant a page?

**Hint:** median=100, MAD=6.

### Exercise 10 — Low Traffic

Two requests, one failure, 50% error rate. Why do you need a sample floor and synthetic probes?

### Exercise 11 — SLO vs. Baseline

Baseline p95=100ms, SLO is 99% under 150ms. Why might warning only when p95>300ms be too late?

### Exercise 12 — NoData

The exporter dies and the error counter disappears. Design an alert that does not treat this as healthy.

### Exercise 13 — Cassandra

Three nodes have CPU 95%, 30%, 28%; cluster average is ~51%. Choose per-node saturation alerts.

### Exercise 14 — Tombstones

Query p99 rises alongside tombstones scanned and SSTable count. Design an investigation covering compaction, GC, and disk.

### Exercise 15 — DynamoDB

Table consumed WCU is normal, yet a hot key throttles 8% of writes. What alert should be added?

### Exercise 16 — Conditional Failure

Is `ConditionalCheckFailed` a system error or a business conflict? State criteria to distinguish them.

### Exercise 17 — Redis

Cache hit ratio drops from 95% to 80%, and DB fallback rises. Set warning/page rules based on impact.

### Exercise 18 — Search

Search p95=25ms, yet CDC lag=120s. Create a freshness SLI measured up to query-visible updates.

### Exercise 19 — Retry Latency

Attempt 1=20ms error, backoff=50ms, attempt 2=25ms success. Roughly what is the logical latency?

### Exercise 20 — Disk Forecast

600 GiB remaining, growing at 100 GiB/day. Compute time-to-full and state the model's limitations.

### Exercise 21 — Composite Alerts

A rule checks high p99 AND high CPU AND high timeouts. If the CPU exporter goes down, what false negative can occur?

### Exercise 22 — Metric Tags

Why shouldn't userId or raw queries be Micrometer labels? Propose alternatives.

### Exercise 23 — PromQL

Write queries for p95 from a classic histogram and request rate; add a NoData/traffic-floor policy.

### Exercise 24 — Deploy Comparison

A new index increases p95 from 40→55ms. Design a canary cohort comparison.

### Exercise 25 — Alert Fatigue

A team receives 200 pages/week, 90% non-actionable. What should be done to cut noise without missing incidents?

### Exercise 26 — Runbook

Draft a runbook for a 4× p99 spike: user impact → telemetry → pool wait → query plan → saturation → mitigation.

### Exercise 27 — Fault Test

Design tests for CDC lag, cache miss spike, hot partition, and exporter loss. Specify expected alert and detection time.

### Exercise 28 — Capstone

Design monitoring for MongoDB listings, Cassandra event history, DynamoDB conditional writes, Redis cache, and search projection. Include SLIs/SLOs, workload baselines, latency/error/saturation, CDC freshness, capacity alerts, owner/runbook, NoData, and backtesting.

**Hint:** start from user impact/SLO, then trace downward to each storage engine.

## 49. Adoption Checklist

1. Have business-critical operations been identified?
2. Does the SLI have clear good/bad criteria and denominator?
3. Are baselines stratified by workload/region/traffic?
4. Are peak/off-peak windows and background jobs covered?
5. Are histograms configured with enough buckets instead of averaging p99?
6. Are timeouts/failures measured?
7. Are retry attempts separated from logical requests?
8. Are traffic floor, duration, hysteresis, and NoData configured?
9. Are SLO burn alerts independent of resource composites?
10. Are hot partitions/nodes protected from being masked by cluster averages?
11. Do Mongo query plans, Cassandra tombstones/compaction, Dynamo throttling, and Redis evictions have dedicated metrics?
12. Is CDC freshness measured through to the query-visible version?
13. Is cache correctness evaluated separately from hit rate?
14. Are capacity forecasts and headroom tracked?
15. Are metric labels low-cardinality and free of PII?
16. Do alerts specify owner, severity, runbook, and clear action?
17. Have alert rules been tested against historical data and fault injection?
18. Are baselines reviewed after deploy/schema/index changes?
19. Are alert fatigue and false negatives tracked?
20. Do business invariants have dedicated detectors outside the availability budget?

**An alert stating only "CPU >80%" without impact, duration, scope, and action is usually not a meaningful threshold.**

## 50. Summary

1. **A baseline** is a metric distribution for the right load, data, time, and configuration, not just a cluster average.
2. **SLI/SLO** protects user-facing quality; baselines detect regressions and capacity risks.
3. **RED and USE** are complementary layers: one measures impact, the other diagnoses resources.
4. **p95/p99 must be computed from proper distribution data**, with adequate sample size and failed requests included.
5. **Error budget burn rate** quantifies urgency over time without letting a drifting dynamic baseline mask SLO violations.
6. **Meaningful thresholds** require duration, sample floor, hysteresis, a no-data policy, and an actionable response.
7. **NoSQL systems have engine-specific signals:** MongoDB pool/index, Cassandra partitions/compaction/tombstones, DynamoDB throttling/hot keys, Redis cache/eviction, and search/CDC freshness.
8. **A fast query does not prove fresh data.** Freshness requires its own SLI.
9. **Java metrics, PromQL, and runbooks must be tested**, including fault injection, backtesting, and post-deploy reviews.
10. **The ultimate goal is detecting and resolving real incidents faster**, not having as many alerts as possible.

**Practical rule:** before creating any NoSQL alert threshold, answer four questions: **"what SLO or risk is it protecting?", "what is the baseline under this exact workload?", "how long must it breach before action is needed?", and "who will do what when the alert fires?"**. Only when those answers are backed by data and verifiable do baselines and alerts reliably support observability, diagnosis, and system operations.
