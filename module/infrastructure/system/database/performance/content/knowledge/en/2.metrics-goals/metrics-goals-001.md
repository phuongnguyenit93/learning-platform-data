# Average Latency, Median, and p95, p99 Percentiles

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between average latency, median latency, and the p95 and p99 percentiles.
- Choose the appropriate metrics to describe both the typical experience and the slow tail of a database workload.
- Read latency numbers accurately according to measurement scope, time window, and sample count.
- Use latency metrics to identify areas for investigation and verify the effectiveness of an optimization change.

## 1. What Is Latency?

Latency is the time elapsed from a defined start point to a defined end point. For a database, the measurement boundary may be the time an SQL statement executes inside the server, the time a transaction takes to complete, or the time the application waits to receive results from the database.

Before reading any number, you must clearly define the measurement scope:

- **Query latency at the database server** typically reflects execution time and wait periods recorded by the engine. The exact scope depends on the DBMS and measurement tool.
- **Transaction latency** includes multiple statements, lock wait time, processing, and commit or rollback.
- **End-to-end latency at the application** may include connection pool wait time, application queuing, network transit, SQL execution, and result processing.

These three metrics answer different questions. If a user has to wait 800 ms while the query only runs for 100 ms, optimizing the SQL statement alone may not eliminate most of the wait time. Conversely, an increase in end-to-end latency alone is not enough to prove that the database server is the bottleneck.

Latency is commonly recorded in milliseconds (ms). Always use the same unit, start point, and end point when comparing values. A measurement is only meaningful when you know what it is measuring.

## 2. Four Metrics to Read

Suppose we collect the completion times of multiple executions of the same type of operation. Each execution produces a latency sample. From that set of samples, we can calculate the mean, median, and percentiles.

| Metric | Meaning | Question Answered |
| --- | --- | --- |
| Average (mean, avg) | Sum of sample latencies divided by sample count | How much time does each operation take on average? |
| Median (p50) | The middle value when samples are sorted in ascending order | How long does a typical operation take? |
| p95 | Threshold not exceeded by at least roughly 95% of samples | Are most operations, including the slower-than-typical group, performing well? |
| p99 | Threshold not exceeded by at least roughly 99% of samples | Is a group of very slow operations affecting a small portion of users? |

The average is calculated by adding all latencies together and dividing by the number of samples. It is sensitive to very large values. A few queries taking several seconds can pull the average up significantly even when most queries remain fast.

The median is the 50th percentile, often denoted p50. Half of the samples lie at or below this value and half lie at or above it, with minor differences depending on the tie-breaking or even-sample-count rule. The median describes the experience in the middle of the distribution and is less dominated by a few outliers than the average.

p95 is the 95th percentile. If p95 is 180 ms, it means at least roughly 95% of samples have a latency of no more than 180 ms; the rest lie in the slower tail. p99 is interpreted similarly at the 99% level. These are percentile thresholds, not maximum durations: there can always be samples slower than p99.

Because interpolation methods and ranking rules differ across libraries, databases, and monitoring systems, results at percentile boundaries may vary slightly. When comparing systems, use the same calculation method or the same histogram type.

## 3. Example: Why the Average Does Not Tell the Whole Story

Suppose during a measurement window there are 1,000 executions of the same data read operation:

| Count | Latency per Execution |
| ---: | ---: |
| 940 | 20 ms |
| 40 | 80 ms |
| 15 | 250 ms |
| 5 | 2,000 ms |

From this distribution:

- **Median p50 = 20 ms** because the middle sample falls in the group of 940 runs taking 20 ms.
- **p95 is approximately 80 ms** because the position around the 950th sample falls in the 80 ms group.
- **p99 is approximately 250 ms** because the position around the 990th sample falls in the 250 ms group.
- **p99.9 is approximately 2,000 ms** because the samples at the end of the distribution belong to the 2-second group.
- **Average = 35.75 ms**, calculated as `(940 × 20 + 40 × 80 + 15 × 250 + 5 × 2000) / 1000`.

Most operations take only 20 ms, yet a small group has to wait up to 2 seconds. An average of 35.75 ms fails to show that gap clearly. p50 reveals the typical experience, while p95 and p99 expose the slow tail.

This example also shows that p95 or p99 does not necessarily mean exactly 5% or 1% of samples are slower than the threshold. When many samples share the same latency, the actual percentage above the threshold may be smaller; interpolation methods can also cause percentile values to differ slightly.

## 4. Why Database Performance Needs p95 and p99 Monitoring

Query execution times are rarely evenly distributed. An SQL query may run very fast when data resides in the buffer cache, yet much slower when it must read from disk. A transaction may finish immediately with no contention, yet wait on locks when multiple sessions update the same row. An execution plan may be efficient for a common filter predicate, yet very expensive for a rare parameter value.

These cases create the slow tail of the distribution. If you only monitor the average or median, the slow query group can remain hidden. p95 and p99 help reveal problems such as:

- Queries occasionally reading many data pages due to missing indexes or suboptimal execution plan choices.
- Lock contention causing some transactions to wait a long time while other transactions still complete quickly.
- I/O latency spikes when the buffer cache cannot hold the working set or storage becomes overloaded.
- Connection pool or request queue saturation as concurrency increases.
- Stale data statistics causing the optimizer to pick a poor execution plan for a specific set of parameters.
- A background query, maintenance job, or large write burst competing for CPU, memory, or storage bandwidth with application-facing queries.

Do not conclude the root cause from a single percentile alone. A spike in p99 is a signal to investigate; you need to cross-reference execution plans, query statistics, wait events, locks, buffer cache, CPU, and storage latency to pinpoint the cause.

## 5. Reading the Metrics Together

Reading average, p50, p95, and p99 together helps distinguish between a system-wide slowdown across the entire workload and an issue affecting only a small fraction of requests.

| Symptom | Initial Interpretation | Investigation Direction
| --- | --- | --- |
| Average, p50, p95, and p99 increase together | Many operations are slowing down; shared resources or the entire processing path may be overloaded | Check throughput, CPU, I/O, queues, connection pool, and concurrency |
| p50 is stable, but p95 or p99 increases | A small subset of operations is abnormally slow | Group queries; inspect slow queries, locks, cache misses, and execution plan changes |
| Average is much higher than p50 | A few extremely slow samples are pulling the average up | Find outliers and queries with extreme latency; inspect p95, p99, and p99.9 |
| p95 improves, but p99 worsens | Most samples are faster, yet the extreme slow tail may have worsened | Inspect extreme slow samples, timeouts, contention, and workload distribution shifts |
| p50, p95, and p99 increase alongside throughput | The system may be approaching or exceeding its serving capacity limit | Check saturation points, resource wait times, and scalability limits |

These are initial hypotheses. Confirm them with data broken down by operation type and within the same time window. A percentile increase during a sharp traffic spike may simply be a consequence of load, whereas a percentile increase at constant load may suggest a change in data, execution plans, or the environment.

## 6. Choosing Measurement Scope and Collection Methods

### Measure by Operation Group

Do not lump all queries into a single distribution if they serve different purposes and have different characteristics. A primary-key lookup typically has a very different expected latency from a reporting query scanning millions of rows. Group measurements by endpoint, transaction type, or normalized query pattern.

For databases, useful groupings may include:

- Single-record read by primary key.
- Paginated list lookup.
- Multi-condition search.
- Single-record insert or update.
- Multi-statement transaction.
- Reporting queries or background jobs.

Grouping lets you compare equivalent operations and isolate the exact group causing high latency. Avoid tagging metrics with arbitrary parameter values, user IDs, or record IDs, as label cardinality can grow uncontrollably and consume excessive memory in the monitoring system.

### Record Sufficient Context

Every latency report should include at least the following information:

- Time window and sample count.
- Measurement scope: query, transaction, or end-to-end request.
- Operation type or query group.
- Throughput within the same window, such as queries or transactions per second.
- Error, timeout, and canceled request rates.
- Concurrency level, data size, and cache state if determinable.
- DBMS version, key configuration settings, and execution plan fingerprint when comparisons are needed.

Do not exclude timed-out or failed requests from reports without recording them separately. If you only compute latency for successful requests, the system may look fast on paper while users are actually experiencing frequent errors or waiting until timeout.

### Use Histograms to Track Percentiles

In production monitoring systems, histograms are typically well-suited for storing latency distributions in buckets. Collectors increment sample counts in each bucket; from these counts, the system can estimate p50, p95, and p99 over a time window.

When aggregating across multiple database servers or processes, merge the counts of corresponding buckets and compute percentiles over the combined distribution. Do not average the p95 values of individual servers and call that the system-wide p95. Percentiles are not additive operations like sums or weighted averages.

With raw sample data, percentiles can be computed directly. The example below uses PostgreSQL and assumes a table `query_latency_samples` storing one row per execution; this is an illustrative example, not a built-in system table:

```sql
SELECT
    COUNT(*) AS sample_count,
    AVG(latency_ms) AS avg_ms,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM query_latency_samples
WHERE measured_at >= NOW() - INTERVAL '15 minutes'
  AND query_group = 'orders_by_customer';
```

`percentile_cont` calculates a continuous percentile and may interpolate between two adjacent samples. If you use a different DBMS, check its corresponding percentile function and calculation method. Storing every individual sample in a table is suitable for controlled analysis or testing; production systems typically use dedicated telemetry or histograms to avoid generating unnecessary write load.

## 7. Setting Latency Goals

Goals must be tied to operations that users or downstream systems actually care about. A single blanket goal for the entire database is usually hard to act on because different query groups have different characteristics.

Illustrative example for a UI-facing lookup operation:

- p95 does not exceed 200 ms over a 15-minute window.
- p99 does not exceed 500 ms over the same window.
- Error and timeout rates are tracked alongside latency.
- Goals are evaluated when throughput and concurrency are at expected levels.

The numbers above are only examples. Realistic goals must be grounded in product requirements, the overall request time budget, data characteristics, infrastructure capacity, and measured baselines. If an application has a 500 ms budget for an entire request, you cannot default to allocating all 500 ms to database queries because network transit, application processing, and dependent services also take time.

Set separate goals for critical read, write, and transaction groups when they have different requirements. Also monitor throughput and error rates to prevent achieving low latency by rejecting requests or shedding load in ways that break expected product behavior.

## 8. Measurement and Post-Optimization Verification Process

1. **Choose the operation and measurement scope.** Define the query or transaction group, start and end points, measurement unit, time window, and target goal.
2. **Collect a baseline.** Record sample count, avg, p50, p95, p99, throughput, errors, timeouts, and load level. Use data representative of actual data sizes and access patterns.
3. **Identify when and which group is slow.** Compare across time, query groups, and servers. Cross-reference with query statistics, execution plans, rows read, cache hit ratio, I/O, CPU, wait events, and lock wait times.
4. **Form a testable hypothesis.** For example: the order lookup query is scanning too many rows; transactions updating the same record are causing contention; or the connection pool is forming a queue before queries even begin.
5. **Make a controlled change.** Adjust SQL statements, indexes, pagination approach, batch size, or concurrency level. Document the change and modify only one group of factors at a time if causal attribution is needed.
6. **Re-measure under equivalent conditions.** Use the same operation group, dataset, duration, throughput, and concurrency. Verify cache state and system warm-up so you do not compare a warm-cache run against a cold-cache run.
7. **Evaluate both benefits and costs.** Confirm that p95, p99, and target goals improved; simultaneously check throughput, error rates, write duration, index size, I/O load, and other query groups.
8. **Monitor after rollout.** Observe multiple real-world load windows to catch regressions caused by shifts in data distribution, query parameters, or concurrency levels.

A change is only considered effective when the improvement is confirmed under equivalent measurements and introduces no unacceptable degradation in related metrics. For instance, adding an index may reduce read query p99 while increasing write latency and storage footprint; both sides must be measured.

## 9. Common Pitfalls

- **Looking only at the average.** The average can mask a group of slow queries. Always examine p50, p95, and p99 as well.
- **Treating p99 as the maximum latency.** A small percentage of samples can still be slower than p99; check timeouts and extreme outliers.
- **Reporting percentiles without sample counts.** p99 computed from a few dozen observations is unstable and may reflect only a single sample.
- **Comparing two different workload windows.** Traffic volume, concurrency, data size, and cache state can alter results.
- **Mixing non-equivalent query types.** A fast query group can mask a critical yet slow query group.
- **Averaging per-server p95 values.** This does not yield the system-wide p95; you must merge distributions or histograms.
- **Confusing query latency with end-to-end latency.** The two measurements have different scopes and must be named clearly.
- **Ignoring errors and timeouts.** Measuring only successful requests can make reports look artificially good.
- **Optimizing one percentile while ignoring other metrics.** Lower p95 accompanied by worse p99, errors, throughput, or write times is still a signal requiring investigation.

## 10. Checklist When Reading a Latency Report

- [ ] Measurement scope and start/end boundaries are clearly defined.
- [ ] avg, p50, p95, and p99 are provided in the same unit.
- [ ] Sample count and time window are included.
- [ ] Operations with different characteristics are grouped separately.
- [ ] Throughput, concurrency level, errors, and timeouts are provided for context.
- [ ] Percentiles are computed from an appropriate distribution or histogram, not by averaging sub-percentiles.
- [ ] Latency spikes are cross-referenced with execution plans, locks, I/O, cache, and resource metrics.
- [ ] Before-and-after optimization measurements are conducted under equivalent conditions.

## Conclusion

The average describes the mean time cost across executions; the median describes the execution in the middle of the distribution; p95 and p99 expose the slow tail. When tuning database performance, read these metrics alongside sample count, throughput, error rate, and workload context. Use them to pinpoint which operation group to investigate, then confirm the root cause using execution plans and resource metrics. Finally, re-measure under equivalent conditions to prove the change improved the user experience without shifting costs onto another part of the system.
