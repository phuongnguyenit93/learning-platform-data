# Defining Latency, Throughput, and Resource Utilization Goals

An application using **Spring Data Cassandra** can return correct results when running a few test requests, yet still become slow or overloaded as the number of users grows. Cassandra is a distributed database: a call to a `Repository`, `CassandraTemplate`, or CQL statement may traverse the Java Driver, coordinator, multiple replicas, the network, and the storage engine's read/write mechanisms. Therefore, performance optimization must start with **measurable targets** for latency, throughput, and resource utilization, tied to realistic queries and data.

This lesson belongs to the **Performance** chapter of `SPRING_DATA_CASSANDRA`. After this lesson, you will be able to set load testing targets by query type, calculate the correlation between traffic rate and concurrent requests, choose monitoring metrics across the application/driver/Cassandra, and distinguish a system that **responds fast** from one that **sustains that speed under load**.

## 1. Three Goals That Must Be Considered Together

| Quantity | Question to Answer | Common Units | Example Symptom of a Problem |
| --- | --- | --- | --- |
| **Latency** | How long does a single request take to complete? | ms, `p50`, `p95`, `p99` | `p99` spikes sharply even though the average remains low. |
| **Throughput** | How many operations **complete successfully** per second? | request/s, operation/s, CQL statement/s | Increasing the number of clients does not increase completed operations. |
| **Resources** | To achieve that latency and throughput, how many resources do the cluster and application consume? | CPU, RAM/heap, GC, IOPS, MB/s, queue depth | CPU or disk saturates, pending compactions accumulate. |

These three quantities are tightly coupled. Cassandra may still achieve `p95 = 60 ms` at `50 requests/s`, yet fail to hold that number at `1,000 requests/s`. Conversely, a stress test might reach high throughput while suffering excessive timeout rates or tail latency, thereby **failing to meet user-serving goals**.

In a distributed system, performance also depends on **query-driven table design**, partition keys, partition sizes, replication factor, consistency level, paging, data modeling, and traffic distribution across nodes. There is no universal optimal `p99` or CPU target for every Cassandra application.

## 2. Start from the Real Workload and Queries

Before setting thresholds, you need to describe the load being measured. A business unit of work (loading a page, creating an order) may correspond to **multiple CQL statements**, not necessarily a single request to Cassandra.

For example, an ordering system using Spring Data Cassandra has two primary access paths:

```sql
-- Query the list of orders for a customer partition:
SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE customer_id = ?;

-- Write an order by its full primary key:
INSERT INTO orders_by_customer
    (customer_id, created_at, order_id, status, total)
VALUES (?, ?, ?, ?, ?);
```

Assume the `orders_by_customer` table is designed with `customer_id` as the partition key and `created_at`, `order_id` as clustering keys. For an order list, you must control the **number of rows and bytes returned**, typically via paging; a `SELECT` fetching an entire very large partition has a different load profile than a 50-row page.

A workload description should specify:

| Attribute | Concrete Example to Define |
| --- | --- |
| Operation types | Read orders by customer, write order, read single order, update status, fetch next page. |
| Read/write ratio | For example, 80% reads, 20% writes at peak hour. |
| Query shape | Does the query include the full partition key? Are there indexes, collections, `ALLOW FILTERING`, or multi-partition queries? |
| Data per call | 50 rows/page, row size, partition width, number of records per partition. |
| Distribution | Number of customers, hot partition distribution, skew across nodes. |
| Consistency level | `LOCAL_ONE`, `LOCAL_QUORUM`, or whatever the application requires. |
| Load shape | Baseline load, peak load, short bursts, monthly growth. |
| Environment | Node count, disk type, RAM, CPU, datacenter count, replication factor. |

**Rule:** benchmarks must run with the exact CQL structure, paging behavior, and consistency level used by the real application. Comparing a `LOCAL_ONE` test against production running `LOCAL_QUORUM` can lead to wrong conclusions about latency.

## 3. Set Latency Targets Using Percentiles

Latency is the time from a defined start point to a defined end point. There are at least three perspectives:

1. **End-to-end latency:** from when the API receives the request until it returns the response to the user; includes business logic, network, serialization, and all Cassandra calls.
2. **Application → Cassandra latency:** from right before calling `Repository`/`CassandraTemplate`/`CqlSession` until the required data is received/consumed. With paging, specify whether you measure the **first page** or **all pages**.
3. **Driver/Cassandra request latency:** the duration recorded by the driver or server for a single request at that layer; not synonymous with API latency.

Choose and document the **measurement point**. For example, the `GET /customers/{id}/orders` API needs an end-to-end SLO, whereas CQL tuning needs measurements for each individual Cassandra access operation.

### Why Not Rely Only on the Average?

Suppose out of 100 requests, 95 complete in `20 ms`, while 5 take `600 ms`. The average is roughly `49 ms`, making it easy to believe the system is quite fast; yet the slowest group of users waits far longer.

| Metric | Meaning | How to Use |
| --- | --- | --- |
| `p50` | Roughly 50% of measurements have latency at or below this value. | Typical user experience. |
| `p95` | Roughly 95% of measurements do not exceed this value. | SLO for most requests, detects slow tails. |
| `p99` | Roughly 99% of measurements do not exceed this value. | Detects very slow cases; requires sufficient sample size. |
| `max` | The largest latency observed in the measurement window. | Useful for investigation but noisy; should not replace percentiles. |

Percentiles must be accompanied by **sample count** and **time window**. With too few requests, `p99` is unstable. If the system times out at `800 ms`, do not measure percentiles only on successful requests while discarding timeouts; doing so can make reports look good when the system is actually failing.

Two ways of expressing targets must be distinguished:

- **Percentile-based SLO:** `p95 latency <= 150 ms` for read operations, computed over successful requests per a published measurement convention; must be paired with a separate error/timeout SLO.
- **Combined speed-and-success SLO:** at least `99.9%` of valid requests **succeed within 300 ms** over a defined time window. Failed, timed-out, or incomplete requests do not count as met.

The combined formulation better reflects serving experience for API-layer reporting. You must clearly define how client-aborted requests, authentication errors, and invalid queries are handled so the SLI denominator is not skewed.

## 4. Throughput Targets: Distinguish API Requests from Actual CQL

Throughput can be measured at multiple layers:

- **Logical requests/s:** the number of business requests received by the application, such as order list fetches per second.
- **Successful operations/s (goodput):** the number of operations **completed correctly** per second; this is the useful serving output.
- **CQL requests/s:** the actual number of CQL statements sent to Cassandra, which can exceed business requests because one API may call multiple repositories or trigger retries/speculative executions.
- **Rows/s and MB/s:** the actual amount of data read/written, explaining why two workloads with the same requests/s can produce very different loads.

For example, assume peak hour has `300 read APIs/s`, each executing two `SELECT` statements; and `100 write APIs/s`, each executing one `INSERT` statement. The initial load sent to Cassandra is approximately:

\[
300 \times 2 + 100 \times 1 = 700\ \text{CQL requests/s}
\]

If extra executions occur due to retries or speculative execution, actual physical requests can be even higher. Therefore, **do not set the cluster target to 400 requests/s just because the API receives 400 requests/s in total**.

### Little's Law and Concurrent In-Flight Requests

In a relatively steady state, Little's Law provides an estimate:

\[
L = \lambda \times W
\]

Where `L` is the average number of concurrent requests in progress, `λ` is the average throughput (requests/s), and `W` is the average time per request (seconds), with all quantities measured across the **same system boundary**.

For example, `500 requests/s` with an average processing time of `80 ms = 0.08 s` corresponds to roughly `40` concurrent requests in progress. If latency rises while the arrival rate remains `500 requests/s`, queued and in-flight requests tend to grow; as queues continue expanding, the system can approach saturation.

Do not use this formula to conclude that you should size the connection pool to exactly 40 connections, because the Java Driver multiplexes many requests over a single connection and execution flow also depends on the coordinator, pools, in-flight limits, and backpressure.

## 5. Define a Resource Budget

A useful performance goal states **what load must be served and the maximum resources allowed to be consumed**. Resources must be measured on both the Java application and the Cassandra nodes:

| Location | Metrics to Observe | What to Check When Metrics Degrade |
| --- | --- | --- |
| Spring application | CPU, heap/RSS, GC pauses, thread pools, queues, serialization time | Application logic, batch processing, paging, memory pressure. |
| Java Driver | In-flight requests, connections/pool, timeouts, retries, speculative executions, latency per CQL type | Driver bottleneck, coordinator selection, retry policy, or client limits. |
| Cassandra node | CPU, RAM/heap, GC pauses, pending read/write tasks | Overloaded node or uneven request distribution. |
| Disk/storage | IOPS, throughput MB/s, disk latency, capacity, pending compactions | SSTable reads, memtable flushes, compaction, I/O resource exhaustion. |
| Queries/data | Read/write latency, tombstones scanned, partition size, rows/bytes returned | Poorly matched query-driven table model, reading excessive data. |
| Network and replication | Network throughput, connection errors, inter-node/cross-DC latency, per-replica load | Consistency overhead, replication, and cross-DC impact. |

An **illustrative-only** internal threshold example: under normal workload, Cassandra node CPU does not exceed `70%` for sustained periods, disk retains enough headroom for compaction, no queues grow continuously, and timeout rate stays below the error SLO. There is no universal Cassandra rule saying `70%` is always safe: CPU, disk, and GC behave differently across hardware, versions, and query models.

Pay special attention to:

- **Hot partitions:** a few partition keys receive most of the traffic, overloading one set of replicas even while cluster-average CPU looks low.
- **Wide partitions:** queries can trigger many SSTable reads, high memory usage, and large byte responses, especially when reading an entire partition.
- **Tombstones:** large amounts of deleted or TTL-expired data can slow reads because tombstones must be scanned and skipped.
- **Compaction:** short benchmarks can look good before compaction load accumulates; run steady-state tests long enough to observe trends.
- **Read/write imbalance:** write-heavy workloads can build up pending compactions, degrading read performance later.
- **Consistency level:** requiring acknowledgments from more replicas affects latency and availability; it must be held fixed as a test condition.

## 6. Sample SLI/SLO Template for Spring Data Cassandra

Suppose the team operating the ordering system has a clear workload and needs evaluation criteria before scaling users. Here is an **example set of targets for practice, not a default standard**:

| API-Layer Operation | Load to Serve | Target Latency | Success | Observation Conditions |
| --- | --- | --- | --- | --- |
| Fetch first page of 50 orders by `customer_id` | `500 API requests/s` sustained | `p95 <= 150 ms`, `p99 <= 300 ms` | `>= 99.9%` over published window | Fixed page size, dataset, and `LOCAL_QUORUM`. |
| Create an order | `200 API requests/s` sustained | `p95 <= 200 ms`, `p99 <= 400 ms` | `>= 99.9%` | Full primary key, fixed payload, written at required consistency. |
| Peak hour | Burst of `800 requests/s` total for 5 minutes | Maintain SLO on priority business paths | Within error budget | Admission limits/backpressure enabled when needed. |

Add operational criteria such as: no continuously growing queues or compaction backlogs under steady load; sufficient resource headroom to handle peak hours and background operations. Derive resource thresholds from your own cluster's benchmark results and record them in dashboards/runbooks.

When using this target table, also define:

1. **SLO window:** 5 minutes for immediate alerting, 1 hour or 28/30 days for service-level evaluation, depending on business needs.
2. **Scope:** a specific endpoint or CQL type, which deployment region, normal hours or all hours.
3. **Valid load ceiling:** committed maximum traffic; you cannot require invariant latency at unlimited load.
4. **Definition of success:** correct data and consistency level, not merely a false HTTP success status.
5. **Error budget:** the acceptable rate of failed, timed-out, or deadline-exceeded requests within the window.

## 7. Measurement Diagram from API to Cassandra

```mermaid
flowchart LR
    U[Load generator / Client] --> API[Spring API / Service]
    API --> R[Repository / CassandraTemplate]
    R --> D[Java Driver]
    D --> C[Coordinator]
    C --> N[Replica nodes]
    API -.-> M1[API latency, goodput, errors]
    D -.-> M2[Driver latency, retries, in-flight]
    N -.-> M3[CPU, I/O, GC, compaction, partitions]
```

Measuring at all three points helps isolate root causes. If API latency rises while driver latency stays flat, the bottleneck may be in the Java thread pool, serialization, or business logic. If driver timeouts increase, check the coordinator, cluster load, and network. If every query gradually slows alongside rising tombstone scans and disk reads, prioritize reviewing the table model or data lifecycle.

## 8. Example of Measuring a Read Operation with Micrometer

Spring Boot Actuator and Micrometer can record timing for a specific read path. The Java example below times a paginated `CqlSession` call by partition key. The `Timer` measures **strictly the method scope** (the query and fetching up to 50 rows), and does not automatically represent end-to-end API latency.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderReadGateway {
    private final CqlSession session;
    private final MeterRegistry meters;

    public OrderReadGateway(CqlSession session, MeterRegistry meters) {
        this.session = session;
        this.meters = meters;
    }

    public List<UUID> firstPage(UUID customerId) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "error";
        try {
            SimpleStatement statement = SimpleStatement.builder("""
                    SELECT order_id FROM orders_by_customer
                    WHERE customer_id = ?
                    """)
                .addPositionalValue(customerId)
                .setPageSize(50)
                .setIdempotent(true)
                .build();

            List<UUID> ids = new ArrayList<>();
            for (Row row : session.execute(statement)) {
                ids.add(row.getUuid("order_id"));
                if (ids.size() == 50) {
                    break;
                }
            }

            outcome = "success";
            return ids;
        } finally {
            sample.stop(Timer.builder("cassandra.order_read.duration")
                .tag("operation", "first_page_by_customer")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(meters));
        }
    }
}
```

**Explanation and limitations of the example:**

- `setPageSize(50)` is a driver-level page size hint; it is not CQL `LIMIT 50`. The loop stops after 50 rows so the measurement covers the **first page**; when multiple pages must be read, measure the entire traversal duration as well.
- `setIdempotent(true)` fits this `SELECT` query assuming it is read-only; do not blindly apply it to counter updates or writes with side effects.
- Micrometer tags only use `operation` and `outcome` with bounded cardinality. **Never attach `customerId`, `orderId`, full CQL strings, or UUIDs as metric tags**, because high cardinality causes severe memory and monitoring system pressure.
- `publishPercentileHistogram()` produces histogram data for compatible backends; cross-instance percentile aggregation and bucket configuration depend on the backend. Check both counts and error distributions when reading dashboards.
- For a Spring Data `Repository`, you can wrap the service method calling the repository with a similar timer. Keep the start/stop boundaries consistent across test runs so results remain comparable.

Real systems should collect HTTP metrics at the controller/gateway, driver metrics, and Cassandra node metrics—not rely solely on a single method timer.

## 9. Designing a Reproducible Load Test

A reliable test requires consistent query shapes, data, cluster state, and configuration across runs. Recommended process:

1. **Lock down the environment:** record versions of Cassandra, Java Driver, Spring Boot/Spring Data, node count, datacenter, RF, consistency, CPU/RAM/disk, and container limits. Do not compare runs across different configurations as if they were the same test.
2. **Generate representative data:** sufficient rows and partition distribution close to production; mix small/large partitions and hot keys according to real statistics. Too small a dataset may fit entirely in cache, hiding disk I/O and compaction.
3. **Define the workload:** read/write ratio, CQL query mix, payloads, rows/page, arrival rate over time, timeouts, retry policy, and traffic split across endpoints.
4. **Warm-up:** let connections, JIT, caches, and the system stabilize at a baseline load. Record the warm-up duration and exclude startup figures from steady-state conclusions.
5. **Controlled ramp-up:** gradually increase arrival rate and record `p50/p95/p99`, goodput, errors, CPU, disk latency, GC, and pending tasks at each step.
6. **Steady-state run:** hold the target load long enough to verify whether queues, compaction, and resources stabilize or accumulate; add a longer soak test when assessing operational risk.
7. **Burst and overload testing:** measure recovery after bursts, timeout behavior, queuing/backpressure, and load limits, rather than recording peak throughput alone.
8. **Verify results:** check read/write data correctness, error rates, incomplete requests, and client timeouts. Do not mark a run "PASS" merely because the load generator sent the expected number of requests.

Depending on your goal, you can use k6/Gatling/JMeter at the HTTP layer or Cassandra-specific tools at the CQL layer. The two answer different questions: HTTP tests validate the application path; direct CQL tests isolate Cassandra-side cost. Whichever tool you use, **keep the request arrival rate constant** when comparing latencies across load levels, and watch out for *coordinated omission* if the load generator slows down whenever the server slows down.

## 10. Identifying Saturation Points and Making Decisions

Suppose a series of tests runs on the same cluster; the numbers below are **illustrative examples only**, not real measurements:

| Send Rate | Goodput | Read `p95` | Highest Node CPU | Errors/Timeouts | Assessment |
| --- | --- | --- | --- | --- | --- |
| 200 req/s | 200 req/s | 55 ms | 35% | 0% | Headroom remaining. |
| 500 req/s | 498 req/s | 120 ms | 65% | 0.4% | May meet some SLOs; check against exact targets. |
| 800 req/s | 715 req/s | 350 ms | 94% | 10.6% | Saturated: adding load does not yield proportional goodput. |

At `800 req/s`, the concern is not just rising CPU: goodput fails to keep pace with arrivals, `p95` balloons, and errors/timeouts spike. Identify the actual bottleneck before adding nodes or tuning the driver. For example:

| Symptom | First Direction to Investigate |
| --- | --- |
| Some nodes are hot while others are idle | Hot partitions, token distribution, queries concentrated on specific partition keys. |
| Disk read latency, tombstone scans, and `p99` rise together | Query shape, TTL/deletes, partition size, compaction. |
| Application CPU is high while Cassandra is idle | Serialization, business logic, large objects, blocking threads. |
| Timeouts rise alongside retries/speculative executions | Retry policy, timeout thresholds, cluster overload; reduce unnecessary extra requests. |
| Queries return too many rows or auto-fetch many pages | Paging, column projection, output limits, and table modeling. |

If the goal requires `p95 <= 150 ms` at `500 req/s`, a run with `p95 = 120 ms` is **not enough** to pass if the success SLO is `>= 99.9%`: the example above has `0.4%` errors, or only `99.6%` success. Latency and errors must always be evaluated together.

## 11. Common Mistakes

| Mistake | Why It Leads to Wrong Decisions | How to Fix |
| --- | --- | --- |
| Setting only "fast query under 100 ms" | Lacks percentiles, throughput, load level, and measurement window. | Write complete targets by operation, `p95/p99`, goodput, and load conditions. |
| Reporting only average latency | Hides tail latency. | Track histograms, percentiles, sample counts, and timeouts. |
| Counting sent requests as completed throughput | Under overload, many requests time out or are dropped. | Distinguish offered load from successful goodput. |
| Benchmarking Cassandra with tiny data or non-production partition access | Fails to reflect partition size, SSTables, tombstones, and disk. | Create realistic data/distribution; inspect query plans and CQL. |
| Switching `LOCAL_QUORUM` to `LOCAL_ONE` just for prettier benchmarks | Changes consistency conditions compared to business requirements. | Fix consistency levels to match production. |
| Monitoring only cluster-average CPU | Misses hot nodes, disk bottlenecks, and pending compactions. | Observe per-node metrics plus storage/GC metrics. |
| Extrapolating first-page timing to full-result cost | Fetching subsequent pages incurs additional requests and bytes. | Measure first page, next page, and full traversal separately. |
| Enabling retries/speculative execution without counting extra load | Logical requests/s no longer equal physical CQL/s. | Track physical requests, retries, idempotence, and in-flight counts. |
| Running short benchmarks and concluding long-term capacity is sufficient | Compaction, queue buildup, or GC swings have not surfaced yet. | Combine ramp, steady state, soak, and burst tests. |

## 12. Target and Result Worksheet for Projects

When planning performance for a Spring Data Cassandra module, use this template to avoid missing details:

| Field | Content to Fill In |
| --- | --- |
| Operation | API name, `Repository`/`CassandraTemplate` method, or corresponding CQL statement. |
| Data & schema | Table, partition key, row/partition size, rows per page. |
| Consistency & topology | Read/write CL, RF, datacenter, node count, and disk type. |
| Target load | Average, peak, and burst requests/s; read/write ratio. |
| SLI/SLO | `p95`, `p99`, success within deadline, timeout/error budget. |
| Allowed resources | CPU/heap/GC, IOPS, disk latency, compaction, in-flight limits, and headroom. |
| Observed data | Dashboards/metrics, measurement interval, sample count, error rate, version, and deployed commit. |
| Conclusion | Pass/fail, bottleneck, proposed changes, and re-test results. |

A clearly written target looks like: **"During peak hours at 500 first-page read requests per second, on a three-node cluster configured like the test environment with `LOCAL_QUORUM`, at least 99.9% of valid requests must succeed within 300 ms; `p95` of successful requests must not exceed 150 ms; resources must not build a continuously growing backlog over a 30-minute window."** These numbers are examples only; replace them with business requirements and real capacity measurements.

### Self-Check Question

An API receives `400 requests/s`, each API call executes `3` CQL statements, and on average `2%` of CQL requests incur **one** extra send due to retries. Assuming each send processes a similar amount of data, approximately how many CQL sends per second are expected?

<details>
<summary>Answer and Reasoning</summary>

Initially there are `400 × 3 = 1,200` CQL statements/s. Assuming each CQL statement has a 2% probability of incurring exactly one extra send, there are approximately `1,200 × 0.02 = 24` additional sends/s, for about **1,224 CQL sends/s**. This is a load estimate, not goodput; in practice, retries may be distributed unevenly by CQL statement type and error kind.

</details>

## 13. Checklist for Defining Performance Goals

- [ ] Every critical API is mapped to its CQL statements and partition-key access paths.
- [ ] Baseline, peak, and burst load levels, read/write ratios, page sizes, and data distributions are defined.
- [ ] SLIs/SLOs exist for `p95/p99`, deadlines, success rates, and time windows; errors/timeouts are not excluded from availability reporting.
- [ ] Offered load, API-layer goodput, and actual CQL requests/s at the driver/cluster are distinguished.
- [ ] Consistency level, replication, topology, and driver configuration are documented and held fixed across comparison runs.
- [ ] Per-node Cassandra resource metrics are collected alongside Spring/Java Driver metrics.
- [ ] Benchmarks use representative data with sufficient duration for warm-up, steady state, compaction, and bursts.
- [ ] Conclusions are based on latency, **successful** throughput, and headroom together—never on a single average number.

**Remember:** performance goals for Spring Data Cassandra must be tied to **a specific workload, specific load conditions, and a specific definition of success**. Measure end-to-end latency, driver/CQL latency, goodput, and per-node resources to understand how much serving capacity remains, rather than only tuning a query to run fast under light load.
