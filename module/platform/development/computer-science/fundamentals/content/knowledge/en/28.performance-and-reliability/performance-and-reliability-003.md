# Average Latency, Percentiles, and Throughput

A service can process hundreds of requests per second while still forcing many users to wait a long time. Conversely, a program that responds very quickly with a single user may not maintain that speed under concurrent access. To understand performance, you need to distinguish three concepts: **latency** of a single operation, **statistics describing the latency distribution**, and **throughput** over a time interval.

These concepts connect computer science fundamentals to real-world operations: algorithmic complexity affects processing time as inputs grow; the operating system decides when a thread receives CPU time; memory and disk affect access speed; networking adds transmission delay; databases can wait on locks; and queues form when request arrival rates approach or exceed processing capacity.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish client-side latency, server-side latency, service time, and waiting time.
2. Compute and interpret **mean**, **median p50**, **p95**, and **p99**, and recognize when each metric misleads.
3. Calculate **throughput per second** and distinguish arrival traffic, completed requests, errors, and business operations.
4. Explain the relationship among traffic rate, response time, and in-flight work using **Little's Law**.
5. Understand why queues, resource contention, and high load create **tail latency**.
6. Design measurements, load tests, bottleneck investigations, and verifiable improvements.
7. Avoid improperly adding or averaging percentiles and recognize the limits of sample data.

## 2. Latency is the time of an operation, with defined start and end points

**Latency** is the elapsed time between a defined start event and a defined end event. It is commonly measured in milliseconds (ms), seconds (s), or microseconds (µs).

For example, with a `GET /api/lessons` request:

- **Client-side end-to-end latency:** from when the client starts sending the request until it receives the complete needed response. It may include connection setup, DNS/TLS if inside the measurement window, network transit, server queueing, and processing.
- **Server-side response time:** from when the server receives the request until it finishes returning the response at the chosen measurement boundary. It may exclude network delay to the user's device.
- **Time to First Byte (TTFB):** time from when the client begins measuring until receiving the first byte; not equivalent to receiving all data.
- **Service time:** time required for a resource to actually process work, separable in models from queue waiting time.
- **Queueing time:** time work waits for a resource or scheduling before processing begins.

Simple model:

```text
Response time ≈ queueing time + service time

End-to-end latency ≈ connection/network transit + wait + processing
                     + response transfer + related overhead
```

The `≈` sign reminds us that stage breakdowns depend on measurement scope: an operation may involve multiple waits, service calls, and network round trips. Do not add metrics that already include one another.

```mermaid
flowchart LR
    A[Client sends request] --> B[Network and connection]
    B --> C[Server queue]
    C --> D[Application processing]
    D --> E[DB query / I-O]
    E --> F[Build and send response]
    F --> G[Client receives result]
```

Example: total request latency is 240 ms. If application logic processing takes only 15 ms, you cannot conclude performance is good; most of the time might lie in DB queries, locks, queues, network, or downstream services. Therefore, **per-stage tracing** is needed before optimizing.

### 2.1. Units must be consistent

- 1 second = 1,000 milliseconds.
- 1 millisecond = 1,000 microseconds.
- A request taking 0.25 seconds equals 250 ms.
- 100 requests/second is a **rate**; 100 ms/request is a **duration**. These two quantities cannot substitute directly for each other.

A common mistake is recording metrics in seconds while setting thresholds in milliseconds, or comparing server-measured API p95 against p95 measured over a user's mobile network.

## 3. Why is the average not enough?

Suppose we record 10 responses from the same API, sorted ascending:

| Rank | Latency (ms) |
| ---: | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 14 |
| 4 | 18 |
| 5 | 20 |
| 6 | 25 |
| 7 | 30 |
| 8 | 140 |
| 9 | 230 |
| 10 | 501 |

The total time is **1,000 ms**, so the **arithmetic mean latency** is:

\[
\bar{t}=\frac{1}{n}\sum_{i=1}^{n} t_i
       =\frac{1000}{10}=100\ \text{ms}.
\]

A 100 ms mean does not mean “a typical request takes around 100 ms.” In this table, **7 out of 10 requests finish within 30 ms**, yet three slow requests pull the average sharply upward.

The mean is useful for estimating total consumed time and appears in several queueing models. However, reporting only the mean hides the minority of requests experiencing severe slowness.

### 3.1. Median (often denoted p50)

The **median** is the middle value of sorted data; with an even number of elements, the common median definition is the average of the two middle values. For the sequence above:

\[
\text{median}=\frac{20+25}{2}=22.5\ \text{ms}.
\]

The **50th percentile (p50)** is often used similarly to median, though **its exact value can differ slightly depending on the percentile convention**. Using the nearest-rank rule shown below, p50 of 10 samples is the 5th value, 20 ms. Both conventions are valid when stated clearly; do not compare numbers computed with different interpolation rules without explanation.

The median is less distorted by a few extreme outliers than the mean. Still, the median can also hide a slow user group: in our example, median is 22.5 ms while the slowest response reaches 501 ms.

### 3.2. Percentiles p90, p95, and p99

A **percentile** describes a value's position within a distribution. Intuitively, p95 is the threshold at or below which roughly 95% of observations fall, under the chosen calculation rule and sample.

One simple method for finite data is **nearest-rank**:

1. Sort `n` samples in ascending order.
2. For `0 < q <= 1`, pick rank `r = ceil(q × n)` (1-indexed).
3. The corresponding percentile is the element at position `r`.

By nearest-rank for the 10 samples above:

| Metric | Rank | Result | Meaning in sample |
| --- | ---: | ---: | --- |
| Mean | N/A | **100 ms** | Total latency divided by request count |
| p50 | `ceil(0.50 × 10) = 5` | **20 ms** | 5/10 samples no greater than 20 ms |
| p90 | `ceil(0.90 × 10) = 9` | **230 ms** | 9/10 samples no greater than 230 ms |
| p95 | `ceil(0.95 × 10) = 10` | **501 ms** | With only 10 samples, p95 equals the maximum sample |
| p99 | `ceil(0.99 × 10) = 10` | **501 ms** | Also equals the maximum sample at this size |

**Note:** Ten requests are far too few to estimate p99 reliably. This example only demonstrates calculation, **not statistical proof that 99% of real requests stay at 501 ms**. With larger samples and representative load characteristics, percentiles carry solid operational meaning. Libraries may use interpolation, t-digest, or histograms instead of nearest-rank; always document the method when precise comparison is needed.

### 3.3. What is “tail latency”?

**Tail latency** describes the slow requests at the upper end of the distribution, commonly tracked via p95, p99, or p99.9. If p50 = 40 ms and p99 = 1,200 ms, most requests are fast while a small fraction are much slower.

Long tails can stem from:

- DB lock waits or long transactions.
- Garbage collection (GC), memory pressure, or paging/swapping.
- Queue buildup when CPU, worker pools, or DB connections are busy.
- Queries on large datasets, ineffective indexes, or cache misses.
- Network jitter, packet retransmissions, or slow downstream services.
- Background jobs, cold starts, thread scheduling, or retries.

A high p99 **does not by itself pinpoint the cause**; you need to inspect resources and processing stages to distinguish among possibilities.

## 4. Throughput: work completed over a time interval

**Throughput** is the volume of work a system completes per unit of time. For APIs, it is commonly measured in **requests per second (RPS)**; for business transactions, **transactions per second (TPS)**; for data transfer, bytes/second or bits/second.

\[
\text{Throughput}=\frac{\text{Completed work units}}{\text{Observation time}}.
\]

Example: a service completes 18,000 requests in 60 seconds:

\[
\frac{18\,000}{60}=300\ \text{requests/second}.
\]

You must specify what a **work unit** is. An HTTP request might return an error; an “order transaction” might invoke multiple APIs; a page load might trigger multiple requests. Thus 300 RPS does not automatically equal 300 users/second or 300 successful business transactions/second.

### 4.1. Arrival rate, completion throughput, and error rate

Three easily confused quantities:

- **Arrival rate (`λ`):** rate at which requests enter the system, in requests/second.
- **Completion rate:** rate at which the system finishes requests (successes **or** errors, depending on counting rules).
- **Successful throughput:** number of contractually successful operations per unit of time.

Suppose over 60 seconds a system receives 18,600 requests, sends responses for 18,000 requests (17,820 successes and 180 errors), with 600 requests still waiting/running when the window closes:

| Metric | Calculation | Result |
| --- | --- | --- |
| Average arrival rate | 18,600 / 60 | **310 RPS** |
| Average response completion rate | 18,000 / 60 | **300 RPS** |
| Successful throughput | 17,820 / 60 | **297 successes/second** |
| Error rate of completed requests | 180 / 18,000 | **1%** |

This is an illustrative arithmetic example. In practice, in-flight requests may carry over from the previous window or into the next; inferring queue changes requires exact boundaries and initial/final in-flight counts. Arrival rate persistently exceeding completion rate indicates the system may be accumulating backlog or dropping requests.

**Higher incoming traffic does not mean successful throughput grows forever.** Once saturated, extra requests may only increase queues, errors, and timeouts; sometimes successful requests/second even drop.

### 4.2. Latency and throughput are not two sides of a trivial formula

You cannot conclude “one request takes 100 ms so the system handles at most 10 requests/second.” That holds roughly only for a single resource processing requests **sequentially** without overlap. A system with multiple workers, asynchronous I/O, and multiple components can process many requests concurrently.

For example, if 20 requests are handled concurrently, each taking 0.1 seconds on average, and the system operates stably, throughput can be around 200 requests/second. This relationship is properly understood via Little's Law.

## 5. Little's Law: linking load, time, and work in progress

In a system in long-term steady state, across the same observation boundary:

\[
L=\lambda W
\]

Where:

- **`L`** is the average number of jobs present in the system (both waiting **and** executing if the boundary includes both).
- **`λ`** is the average steady-state arrival/completion rate, in jobs/second.
- **`W`** is the average time a job stays inside that boundary, in seconds.

For example, when a service stably processes **200 requests/second** with an average response time of **100 ms = 0.1 seconds**:

\[
L=200\times0.1=20\ \text{requests}.
\]

This means roughly **20 requests exist on average** within the measured part of the system—not that exactly 20 threads should be configured.

If completion rate stays at 200 RPS while average time rises to 0.5 seconds, average concurrent requests increase to about 100. This helps explain why high latency forces systems to hold more connections, memory, or pending jobs.

### 5.1. Applicability conditions and limitations

Little's Law does not require all requests to have identical durations, nor does it assume a specific duration distribution. However, applying it requires ensuring:

1. **Consistent boundary:** measure `L` and `W` over the exact same part of the system. Do not multiply system-wide connections by the latency of a single API.
2. **Consistent units:** if `λ` is requests/second, `W` must be in seconds.
3. **Steady state or suitable long-run average:** do not apply mechanically while queues grow unboundedly or immediately after a sudden traffic spike.
4. **Consistent counting:** do not mix canceled, retried, successful, and failed operations without specifying accounting rules.

Little's Law relates **averages**; there is no equivalent general formula `L = λ × p99` to infer active requests from p99.

## 6. Queues, resource utilization, and latency surge near saturation

When multiple requests compete for a finite resource, they may have to wait. Load close to maximum serving capacity typically causes waiting time to fluctuate far more than the processing time of the job itself.

To illustrate using the theoretical **M/M/1** model: requests arrive via a Poisson process, service times are exponentially distributed, one server, ample queue space, steady state, and `λ < μ`. Then:

\[
\rho=\frac{\lambda}{\mu},\qquad
W=\frac{1}{\mu-\lambda}.
\]

- `μ`: maximum average service rate of one server when busy.
- `ρ`: average server utilization in the model.
- `W`: average time **in the entire system**, including waiting and service.

Suppose `μ = 100` requests/second, meaning 10 ms average service time:

| Arrival rate `λ` | Utilization `ρ` | Average response time `W` under M/M/1 |
| ---: | ---: | ---: |
| 20 RPS | 20% | `1/(100-20) = 12.5 ms` |
| 50 RPS | 50% | `1/(100-50) = 20 ms` |
| 80 RPS | 80% | `1/(100-80) = 50 ms` |
| 90 RPS | 90% | `1/(100-90) = 100 ms` |
| 95 RPS | 95% | `1/(100-95) = 200 ms` |

Serving capacity remains 100 RPS, yet as load nears that mark, waiting time climbs rapidly. This is an **illustrative model**, not an exact prediction for any real API. Real systems have multiple workers, bursty arrival patterns, non-exponential service times, bounded connections, retries, and varied queueing policies.

80% CPU utilization **does not mean** latency must equal a fixed number. You must identify the bottlenecking resource: CPU, memory, disk, network, thread pool, connection pool, DB locks, or third-party limits.

### 6.1. Impact of retries and timeouts

Suppose an overloaded service causes some requests to time out. If clients immediately retry without limits, actual traffic hitting the server increases further, lengthening queues and creating a destructive feedback loop.

Commonly considered mitigations include retry limits, backoff with jitter, admission control, end-to-end budget-aware timeouts, and idempotency design. Each involves trade-offs: early rejection keeps the system healthy but requires proper user-facing handling; retries are only business-safe when operations support idempotent execution or deduplication.

## 7. Measuring and presenting latency reliably

A report stating “p95 = 250 ms” is meaningful only when you know **what was measured, where, over which window, and under what load**.

### 7.1. Defining a reproducible measurement

For an API saving lesson progress, an example measurement specification:

- **Target:** `POST /api/progress` on the tested server version.
- **Measurement point:** from server receiving the request until finishing sending the HTTP response.
- **Grouping:** method, route template (excluding user IDs), deployment region, and response class where appropriate.
- **Units:** seconds in the metrics backend, displayed in ms in reports if desired.
- **Window:** e.g., 5 minutes or 15 minutes.
- **Population included in percentiles:** state clearly whether all responses or only successful ones are included; if only successes, **report error rate separately**.
- **Load context:** arrival rate, completion rate, in-flight count, dataset size, and system configuration.
- **Target:** e.g., 95% of successful requests in the window complete under 300 ms at 200 RPS test load; error rate has its own target.

An API returning `500` in 5 ms can make “average latency” look better while the actual service is worse. Therefore, **latency and correctness/error rate must be tracked together**.

### 7.2. Ways to store latency data

| Storage method | Strengths | Limitations |
| --- | --- | --- |
| Raw individual observations | Exact percentile computation per chosen rule and outlier analysis | Expensive storage at high load; requires data & access management |
| Bucketed histogram | Aggregatable across instances, convenient for dashboards and alerts | Percentiles estimated from buckets, dependent on bucket boundaries |
| Sketches like t-digest or DDSketch | Compact representation of large distributions, supports algorithmic merging | Has approximation error and specific merge rules; requires understanding the tool |
| Mean only | Cheap and easy to read | Cannot recover p95/p99 or distribution shape |
| p95/p99 only | Easy to view tail trends | Cannot re-aggregate overall distribution across groups |

Avoid creating metric labels from `user_id`, `request_id`, or URLs with dynamic IDs, as this causes time-series cardinality explosions. Use route templates like `/api/lessons/{id}` and only attach labels with controlled value counts.

### 7.3. Do not average percentiles

Suppose two servers:

- Server A handles **100 requests**, p95 = 80 ms.
- Server B handles **9,900 requests**, p95 = 400 ms.

Computing `(80 + 400) / 2 = 240 ms` is **not the p95 of all 10,000 requests**. Even a request-weighted average of p95 values does not generally equal the system-wide p95. Computing an overall percentile requires the **underlying distribution**, or mergeable structures such as histograms with consistent buckets or compatible sketches.

Adding p95 values across sequential services also does not give end-to-end p95. Slowdowns may happen on different requests or be correlated. To study real user experience, measure **end-to-end latency** and use tracing to attribute slow stages.

### 7.4. Python statistics calculation example

The code below uses the exact 10 samples from Section 3 and the nearest-rank rule to illustrate the math. It is a learning example, not a production metrics collector:

```python
from math import ceil
from statistics import mean, median

latencies_ms = [10, 12, 14, 18, 20, 25, 30, 140, 230, 501]

def percentile_nearest_rank(values, percent):
    if not values:
        raise ValueError("Need at least one observation")
    if not 0 < percent <= 100:
        raise ValueError("Percent must be in (0, 100]")

    ordered = sorted(values)
    rank = ceil(percent / 100 * len(ordered))
    return ordered[rank - 1]

print(f"mean:   {mean(latencies_ms):.1f} ms")
print(f"median: {median(latencies_ms):.1f} ms")
for p in (50, 90, 95, 99):
    print(f"p{p}:    {percentile_nearest_rank(latencies_ms, p)} ms")

# Results for the data above:
# mean:   100.0 ms
# median: 22.5 ms
# p50:    20 ms
# p90:    230 ms
# p95:    501 ms
# p99:    501 ms
```

If latencies are stored as floating-point numbers, handle `NaN`, infinity, invalid negative values, or missing inputs before calculating statistics. Production systems typically use dedicated metrics tooling.

### 7.5. Prometheus histogram example

Suppose a system uses a histogram metric `http_request_duration_seconds_bucket` with labels `route` and `le` (bucket upper bound); the query below estimates p95 over a 5-minute window:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      route="/api/progress"
    }[5m])
  )
)
```

This example uses a Prometheus **classic histogram**. Ensure buckets are placed around regions of interest (e.g., the 300 ms threshold), metrics and labels match the system, sufficient observations exist, and the approximation method is understood. Native histograms or other monitoring tools have their own query syntax. Do not interpret the result as an exact nearest-rank percentile over raw samples.

To assess availability, also count total requests, total errors, and success rate over the same window rather than looking at a single p95 line.

## 8. Proper performance measurement via load testing

**Load testing** lets you observe performance under controlled workloads. A meaningful workflow requires agreeing on:

1. **Key behaviors:** reading lesson lists, saving progress, submitting assignments, or grading; each has different costs.
2. **Load definition:** incoming requests/second, operation mix, payload size distribution, active sessions, and authentication needs.
3. **Representative environment:** instance counts, CPU/RAM, database, sample data, caches, network, and dependencies sufficiently similar to target for valid comparison.
4. **Warm-up and baseline:** let caches/JIT/connections stabilize if steady state is desired; measure cold start separately if needed.
5. **Controlled ramp-up:** from low load to target load and higher when checking limits.
6. **Concurrent collection:** arrival RPS, completion RPS, errors, p50/p95/p99, in-flight requests, queues, CPU, memory, disk I/O, DB locks, and connection pools.
7. **Hold each load level long enough:** to observe saturation trends, backlog, and variance, not just a few seconds.
8. **Analyze and verify:** locate the bottleneck resource, change one primary variable, and re-run an equivalent scenario to compare.

### 8.1. Closed-loop vs. open-loop load

In a **closed-loop model**, each virtual client waits for a response before sending the next request. If the server slows down, the load generator automatically slows its send rate; charts can appear less severe than reality when user demand is independent of response speed.

In an **open-loop model**, request sending is scheduled by an external arrival rate (e.g., 200 requests/second) regardless of whether previous requests have finished. This is better when testing how a system handles fixed arrival demand; the generator must have enough resources and record any delays caused by falling behind schedule.

**Coordinated omission** is the omission of latency intervals that should have been recorded because the load generator paused sending new requests while waiting for old ones. It can produce artificially low latency percentiles. When requests arrive on an independent schedule, use tools/configurations that account for intended send times and delayed or dropped requests, matching the test objective.

### 8.2. Target load, stress, and soak differ

- **Load test:** verifies quality at expected traffic.
- **Stress test:** pushes beyond expected levels to find saturation points, failure modes, and recovery behavior.
- **Soak test:** sustains load over a long period to uncover memory leaks, resource accumulation, or gradual degradation.
- **Spike test:** introduces sudden surges to observe autoscaling, queues, and admission limits.

These labels describe objectives; duration and load levels must be chosen based on the actual product.

## 9. Real-world case study: reading progress in a learning platform

Suppose a team manages the `GET /api/progress` API and sets **illustrative targets**, not measurements from a live system:

- Under a **300 incoming requests/second** test load, the API needs server-side p95 latency **at or below 300 ms** over a 15-minute window.
- Error response rate as defined by the test **below 0.1%**.
- Test dataset scaled to several hundred thousand learners and enough progress records for meaningful queries.

Illustrative load-test results:

| Metric | Result |
| --- | ---: |
| Average arrival rate | 300 RPS |
| Completed response throughput | 300 RPS |
| Mean latency of successful responses | 120 ms |
| p50 of successful responses | 70 ms |
| p95 of successful responses | 270 ms |
| p99 of successful responses | 750 ms |
| Error rate | 0.5% |

**Analysis:** p95 of successful responses meets the 300 ms target, yet the 0.5% error rate exceeds the 0.1% target; thus **the scenario fails overall criteria**. A p99 of 750 ms indicates a portion of requests are significantly slow and warrant investigation, even if they do not breach the p95 threshold.

Next questions: are errors HTTP 5xx, timeouts, or valid rejections? Are slowdowns concentrated in courses with many records, certain data partitions, cache miss waves, or DB lock periods? Metrics can be grouped cleanly by route and response status, using tracing to pinpoint root causes.

### 9.1. A bottleneck investigation plan

Suppose tracing shows many slow requests spend most of their time waiting on a database query:

1. **Confirm with data:** inspect slow queries, execution plans, rows scanned, and connection/lock wait times.
2. **State hypothesis:** e.g., “the query filtering by `learner_id` scans too many rows because it lacks a suitable index.”
3. **Test small change:** add the appropriate index in a test environment, accounting for extra write cost and storage space.
4. **Re-run under identical load and data:** compare p50/p95/p99, successful RPS, CPU, and query duration; watch errors and side effects.
5. **Controlled rollout:** monitor after applying; prepare a rollback plan if write queries or deployment time are adversely affected.

Do not reflexively choose “add a cache” upon seeing high latency. Caching can speed up reads but complicates updates and data consistency; if a learner who just finished a lesson must see updated progress immediately, the cache needs an appropriate synchronization mechanism.

### 9.2. Algorithmic complexity and real-world latency

Suppose a progress calculation scans the entire learning history in `O(n)` on every query. As records grow from 1,000 to 100,000, theoretical operations can grow dramatically. Moving to an appropriate data structure or index can reduce some query costs, though outcomes still depend on I/O, data distribution, index updates, and maintaining consistency.

**Big-O notation describes complexity growth trends**, not a substitute for measuring p95/p99. Conversely, a fast benchmark on small data does not prove an algorithm will scale well on large data.

## 10. Performance is tied to reliability

A service can be very fast when working yet fail frequently. Therefore systems must track performance alongside availability, correctness, and recoverability.

A **Service Level Indicator (SLI)** might measure the fraction of valid requests completing successfully below a latency threshold. For example:

```text
Fast and successful SLI
  = valid requests succeeding under 300 ms
    / total eligible valid requests in window
```

This example combines errors and latency, though you must clearly define which requests count as valid, client cancellations, timeouts, which error classes are excluded, and window timing. An **SLO (Service Level Objective)** is the target level for an SLI over a specified interval; it is not automatically synonymous with a legal contract commitment (SLA).

Beyond percentiles, track **threshold exceedance rates**. Two systems with the same 250 ms p95 can differ widely in the fraction of requests exceeding 1 second, user impact, and network-region distribution. With few samples, p99 can fluctuate wildly; counts of threshold violations over total requests often clarify the scale of impact.

A reliability strategy requires sensible timeouts, resource limits, backpressure/admission control, retry handling, early failure detection, and recovery mechanisms. **Optimizing throughput at all costs** can worsen tail latency and error risk; sometimes limiting accepted traffic is necessary to honor commitments to already-accepted requests.

## 11. Common metric interpretation mistakes

| Mistake | Why it misleads | Remedy |
| --- | --- | --- |
| Reporting only mean latency | A small group of very slow requests is hidden | Track mean, p50, p95/p99, and error rate |
| Calling p99 “99% of all requests are always faster than this” | It is a statistic over a defined sample and window | State scope, method, sample size, and uncertainty |
| Averaging p95 across instances | Mean of percentiles does not equal percentile of combined data | Merge distributions/histograms first, then compute percentiles |
| Summing p95 across multiple services | Slow requests do not necessarily occur on the same call | Measure end-to-end latency; use tracing to attribute stages |
| Counting all HTTP responses as “successful” | Fast failures make latency metrics look good | Separate total requests, successes, errors, and timeouts |
| Confusing arrival rate with completion throughput | Queues grow while thinking the system keeps up | Measure both rates and backlog count |
| Converting ms to s incorrectly | Thresholds and dashboards off by a factor of a thousand | Attach clear units to metrics, calculations, and tables |
| Omitting load, dataset size, or config | Two measurements become incomparable | Record environment, dataset, workload, and version |
| Using closed-loop load when fixed arrival rate is desired | Slow server makes generator send less | Choose suitable load model; check coordinated omission |
| Concluding high CPU is the sole cause | Might be waiting on locks, disk, network, or pools | Cross-check tracing, queues, resources, and timestamps |
| Using 10 samples to report p99 as a reliable KPI | High percentiles are sensitive to small sample sizes | Increase observations, show sample count and window |
| Optimizing only benchmark scores | Can hurt safety, correctness, or real quality | Pair correctness and error rates with performance goals |

## 12. Practice exercises

### Exercise 1 — Computing statistics from small data

Given 10 latencies (ms):

```text
10, 12, 14, 18, 20, 25, 30, 140, 230, 501
```

1. Calculate mean and standard median.
2. Calculate p50, p90, p95, and p99 using the nearest-rank rule.
3. Explain why median, nearest-rank p50, and mean differ.
4. With only 10 samples, why is p99 not reliable enough to report for a multi-user system?

**Check answer:** mean = **100 ms**; median = **22.5 ms**; nearest-rank p50 = **20 ms**, p90 = **230 ms**, p95 = **501 ms**, p99 = **501 ms**. With 10 samples, p95 and p99 both hit the maximum value; better tail estimation requires large, representative data.

### Exercise 2 — Throughput and Little's Law

A stable service completes 9,000 requests in 60 seconds; average time a request stays in the system is 200 ms.

1. Calculate completion throughput in RPS.
2. Estimate average in-flight requests via Little's Law.
3. If in-flight requests climb continuously while completion RPS holds steady, what might that indicate?

**Check answer:** throughput = `9000/60 = 150` RPS. Average time = `0.2` s. `L = 150 × 0.2 = 30` requests. If pending requests accumulate, arrival rate may exceed completion rate or the system is in a transient phase; check load and measurement boundaries before concluding.

### Exercise 3 — Trade-offs in system optimization

Suppose the team proposes caching for a progress-read API. Previously p95 = 320 ms, errors 0.1%; after the change p95 = 100 ms, errors 0.1%, but learners sometimes see stale progress for 30 seconds.

1. Which metric indicates performance improved?
2. Why can the new approach not be declared better if the product requires “read-your-writes immediately”?
3. Name at least two ways to solve the data consistency problem and the trade-offs of each.
4. Write a before-and-after measurement plan covering load, p95, errors, and “write then read immediately” tests.

**Hint:** Consider write-time cache invalidation, appropriate cache TTLs, consistent read paths, or data model adjustments; each carries cost and limits. Tests must verify both performance and functional contracts.

### Exercise 4 — Designing dashboards and load tests

You manage the `POST /api/submissions` API for a learning platform. Propose:

1. Latency units and measurement boundaries.
2. Metrics for arrival load, successful throughput, errors, p50, p95, and p99.
3. How to break down by route and error code without creating excessive labels.
4. One open-loop test and one soak test, with representative mock data.
5. Three signals that should halt load increases or trigger investigation, e.g., continuously rising backlog, rising error rate, p99 spike, or DB lock waits.

## 13. Checklist when reading or presenting performance reports

- [ ] Defined start and end boundaries for every latency measurement.
- [ ] Recorded ms/s units, time window, sample size, and percentile calculation method.
- [ ] Reported mean, p50, p95/p99, and error rate appropriately.
- [ ] Distinguished arrival traffic from completed responses and successful count.
- [ ] Captured dataset size, load model, hardware/software configuration, and measured version.
- [ ] Aggregated percentiles properly from distributions, never averaging p95 values.
- [ ] Checked queues, resource usage, and tracing before concluding root causes.
- [ ] Avoided measurement setups that drop slow requests or mask timeouts.
- [ ] Evaluated correctness, consistency, and recoverability alongside performance.
- [ ] Documented hypothesis, verification tests, and before/after results when optimizing.

**Key takeaway:** **Mean** gives average duration, **p95/p99** exposes the slow part of the distribution, and **throughput** shows work completed over time. No single metric describes overall system quality on its own. Only by measuring with proper boundaries, units, load, and alongside error rates do you gain a reliable basis for finding bottlenecks and improving software.
