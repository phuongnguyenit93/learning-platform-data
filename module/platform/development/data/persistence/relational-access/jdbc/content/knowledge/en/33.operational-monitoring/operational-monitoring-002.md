# Monitoring Query Latency and Execution Time Distribution

A Java application may log that a `SELECT` statement ran in 20 ms, yet users still wait 800 ms to receive their data. Conversely, a system may show an **average** response time of only 35 ms, yet every 100 requests a few take over 2 seconds. These two scenarios illustrate why looking at a single “query time” number or a single average is insufficient for monitoring **JDBC** in production.

In the **Operational Monitoring** chapter, this lesson covers tracking **query latency**, measuring JDBC phases across `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`, and analyzing **execution time distributions** using histograms and percentiles (p50, p95, p99). Alongside parameterized SQL, transaction management, and connection pooling, you will learn how to pinpoint whether latency actually originates in the DBMS, network, pool wait, `ResultSet` fetching, data mapping, or `commit()`.

> **Core principle:** Measure **from both the application and DBMS perspectives**, by **stable business operation**, and as a **distribution**, not just an average. `executeQuery()` returning does not mean the entire `ResultSet` has been read; `executeUpdate()` succeeding inside a transaction does not mean `commit()` has completed.

## 1. “Query Latency” Can Refer to Different Time Intervals

A JDBC query request can pass through several stages:

```mermaid
flowchart LR
    A[Request arrives at service] --> B[Wait / borrow Connection]
    B --> C[Prepare Statement]
    C --> D[executeQuery / executeUpdate]
    D --> E[Read ResultSet / map rows]
    E --> F[Commit if writing]
    F --> G[Close resources / return Connection]
    G --> H[Return result]
```

| Measured interval | Start / end | Answers |
| --- | --- | --- |
| **Acquisition latency** | Before `DataSource.getConnection()` until a `Connection` is returned or an error occurs. | Is the request waiting on the pool or creating/validating a physical connection? |
| **Prepare latency** | Before `connection.prepareStatement(sql)` until the statement is obtained. | Is there preparation overhead at the driver/DBMS, network round-trip, or statement cache behavior? |
| **Execute latency** | Before `executeQuery()`/`executeUpdate()` until the method returns or throws. | How long did the driver take for the initial execution step? |
| **Consume/iteration latency** | After `executeQuery()` until all needed rows are read via `rs.next()` and getters. | Is latency in subsequent fetches, data transfer, decoding, mapping, or row processing? |
| **Commit latency** | Before `Connection.commit()` until it returns or throws. | How long does a write transaction take to be confirmed? |
| **Connection hold time** | From `Connection` acquisition until `close()`/pool return. | How long does the request occupy a pool resource? |
| **Operation/endpoint latency** | From start to finish of the entire use case or request. | How long does the user/job wait, including all non-JDBC steps? |

These intervals can **overlap**, so you must not sum arbitrary metrics into a “total”. For example, connection hold time may include prepare, execute, reading `ResultSet`, commit, Java processing, and closing resources. If you already measure `consume`, do not separately add per-`next()` timings that are already part of `consume`.

### ExecuteQuery Is Not Total Result Retrieval Time

```java
long t0 = System.nanoTime();
ResultSet rs = ps.executeQuery();
long t1 = System.nanoTime();

while (rs.next()) {
    consume(rs.getLong(1), rs.getString(2));
}
long t2 = System.nanoTime();

System.out.println("executeQuery ns: " + (t1 - t0));
System.out.println("read-and-consume ns: " + (t2 - t1));
```

This is an **illustrative snippet** assuming `ps` and `consume` exist in scope; `ResultSet` and `PreparedStatement` must be closed via `try-with-resources` in real code. Depending on the driver, a large portion of rows may be buffered during `executeQuery()` or fetched only as `rs.next()` runs. Therefore, never assume `t1-t0` is always “DBMS SQL execution time” and `t2-t1` is purely Java overhead.

For a `SELECT` returning one million rows, total result reading and bytes transferred can dominate the time the DBMS spent finding the first row. Changing `fetchSize` or streaming mode can shift time between phases even while total duration stays nearly constant.

## 2. Measure with a Monotonic Clock, Not a Wall Clock

For **durations within the same process**, use `System.nanoTime()` to compute elapsed deltas:

```java
long started = System.nanoTime();
try {
    runDatabaseOperation();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordDuration("orders.lookup", "total", elapsedNanos);
}
```

`runDatabaseOperation` and `recordDuration` are application-supplied methods. `nanoTime()` must not be used to determine calendar date/time or directly compare timestamps across **two machines**. Only take the **difference between two calls** from the same clock source. In metrics systems, standardize units explicitly—for example, duration histograms in **seconds** or raw measurements in **nanoseconds** converted by the library.

**Always measure error paths as well** using `finally` or an equivalent wrapper. If metrics are only recorded when `executeQuery` succeeds, timed-out, deadlocked, and connection-failed queries **vanish from latency data**, making p95/p99 look better than reality.

### Three Distinct Quantities

| Quantity | Common units | Meaning |
| --- | --- | --- |
| **Latency/duration** | ms, s | Time per operation. |
| **Throughput** | requests/s, queries/s | Completed operations per unit time. |
| **Concurrency** | Borrowed connections, open transactions | Work items simultaneously occupying resources. |

These three quantities influence one another: DBMS saturation at high concurrency can drive latency up without increasing throughput; an undersized pool can spike **borrow wait time** even while the DB itself is not saturated. Diagnosis requires viewing them **together**.

## 3. Averages, Percentiles, and Histograms: Reading Distributions Correctly

Real-world query latency typically has a **long tail**. A small fraction of transactions waiting on locks, fetching large pages, or hitting GC pauses can push p99 very high even when most requests are fast.

| Metric | Interpretation | Limitation |
| --- | --- | --- |
| **Count** | Number of measurements in the window. | Does not tell whether operations were fast or slow. |
| **Mean** | Sum of durations divided by count. | Skewed by a few outliers; hides tail user experience. |
| **Median/p50** | Roughly 50% of samples have latency at or below this value (per percentile estimation). | Does not reveal the slowest tail. |
| **p90/p95** | Roughly 90%/95% of samples fall below the threshold. | Requires sufficient samples, right window, and clean labels to interpret. |
| **p99** | Roughly 99% of samples have latency at or below p99. | Volatile on low sample counts and sensitive to bursts. |
| **Maximum** | Largest value observed in the window. | Sensitive to a single outlier; does not show frequency. |
| **Histogram** | Counts operations falling into duration intervals. | Percentile accuracy depends on bucket choices and sample count. |

Example of 10 sorted measurements (ms):

```text
10, 11, 12, 13, 14, 15, 18, 25, 70, 200
```

The mean is `38.8 ms`, much higher than the **median computed as the average of the two middle values**, `(14 + 15) / 2 = 14.5 ms`. Under the **nearest-rank convention** (`rank = ceil(p × N)`), `p50 = 14 ms`, `p90 = 70 ms`, `p95 = 200 ms`, and `p99 = 200 ms`. The minor difference between median `14.5 ms` and nearest-rank p50 `14 ms` stems from **percentile definition/estimation rules**, not contradictory data. This is purely illustrative: **10 samples are far too few for a stable p99 estimate**, and different libraries use different interpolation/estimation methods so they will not necessarily match nearest-rank exactly.

When most queries are fast but a few are very slow, reporting only “mean latency 38.8 ms” hides the tail impact. Conversely, alerting on p99 without checking count/rate can fire false alarms when a window only contains a handful of measurements.

### Histograms and Percentiles Across Multiple Instances

A histogram might use bucket boundaries in seconds:

```text
0.005, 0.010, 0.025, 0.050, 0.100,
0.250, 0.500, 1.000, 2.000, +Inf
```

In Prometheus-style cumulative histograms, bucket `le="0.100"` counts **all** observations `<= 0.100 s`, not only those between `0.050` and `0.100 s`. Place finer buckets near **SLO thresholds** and coarser ones in less critical regions; coarse boundaries yield coarse p95/p99 estimates.

**Never average per-replica p95 values** and call the result the service-wide p95. Percentiles do not aggregate that way, especially when replicas handle different request volumes. To estimate service-wide percentiles, merge **compatible histogram buckets** or use a backend supporting distribution aggregation, then compute percentiles on the merged data.

## 4. Metric Labels: Identifying SQL Without Exploding Cardinality

A dashboard with only a single “JDBC query duration” for the entire application hides a slow reporting query behind fast primary-key lookups. Attach metrics to **stable operation identifiers**:

```text
operation="orders.find_by_id"
operation="orders.list_recent"
operation="orders.update_status"
operation="payments.insert_batch"
```

Commonly useful labels:

| Label | Example | Notes |
| --- | --- | --- |
| `operation` | `orders.find_by_id` | Constant in code; avoid raw SQL text. |
| `phase` | `pool_acquire`, `execute`, `consume`, `commit`, `hold` | Use consistent measurement boundaries. |
| `outcome` | `success`, `error`, `timeout` | Small, clear set of states. |
| `db_role` | `primary`, `replica` | Useful when reads and writes hit different endpoints. |
| `db_system` | `postgresql`, `mysql`, `mssql` | Optional per monitoring setup; keep values bounded. |
| `service` / `instance` | Service, pod/host attached by telemetry system. | Use standard infrastructure labels; watch cardinality cost. |

**Never put** `user_id`, `order_id`, `request_id`, SQL with interpolated parameters, phone numbers, or tokens into **metric labels**. Each distinct value can create a new time series, increasing monitoring memory/cost and leaking sensitive data. Correlation IDs belong in **traces/logs with access controls and sampling**, not per-request histogram dimensions.

When queries must be distinguished, use an operation name or a **normalized SQL fingerprint** produced by an appropriate observability component; never log raw `PreparedStatement` bind values. Even with `?` placeholders, table/column names and query text can reveal internal structure, so control query text in traces/logs as well.

## 5. Java Example: Breaking Down Latency for a JDBC Query

Suppose we have a table:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

The following example is a complete Java class using a pre-configured `DataSource` and a simple `DurationSink` interface. It records `pool_acquire`, `prepare`, `execute`, `consume`, `connection_hold`, and `operation_total`, including error paths. The class **does not depend directly** on a specific metrics library; production code can implement `DurationSink` with Micrometer, OpenTelemetry, or the chosen telemetry stack.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class OrderLatencyRepository {
    private static final String OP = "orders.find_by_id";
    private final DataSource dataSource;
    private final DurationSink metrics;

    public interface DurationSink {
        // Should be lightweight and never throw exceptions.
        void record(String operation, String phase,
                    String outcome, long nanoseconds);
    }

    public static final class OrderView {
        public final long id;
        public final String status;
        public final BigDecimal totalAmount;

        public OrderView(long id, String status, BigDecimal totalAmount) {
            this.id = id;
            this.status = Objects.requireNonNull(status);
            this.totalAmount = Objects.requireNonNull(totalAmount);
        }
    }

    public OrderLatencyRepository(
            DataSource dataSource, DurationSink metrics) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public Optional<OrderView> findById(long id) throws SQLException {
        long operationStart = System.nanoTime();
        long acquireStart = System.nanoTime();
        Connection acquired;
        String operationOutcome = "error";

        try {
            acquired = dataSource.getConnection();
            metrics.record(OP, "pool_acquire", "success",
                    System.nanoTime() - acquireStart);
        } catch (SQLException failure) {
            metrics.record(OP, "pool_acquire", "error",
                    System.nanoTime() - acquireStart);
            metrics.record(OP, "operation_total", "error",
                    System.nanoTime() - operationStart);
            throw failure;
        }

        // Timestamp after connection is granted, before prepare/execute.
        long holdStart = System.nanoTime();
        try (Connection connection = acquired) {
            String sql = "SELECT id, status, total_amount "
                       + "FROM orders WHERE id = ?";

            long prepareStart = System.nanoTime();
            PreparedStatement prepared;
            try {
                prepared = connection.prepareStatement(sql);
                metrics.record(OP, "prepare", "success",
                        System.nanoTime() - prepareStart);
            } catch (SQLException failure) {
                metrics.record(OP, "prepare", "error",
                        System.nanoTime() - prepareStart);
                throw failure;
            }

            try (PreparedStatement ps = prepared) {
                ps.setLong(1, id);
                ps.setQueryTimeout(5);

                long executeStart = System.nanoTime();
                ResultSet result;
                try {
                    result = ps.executeQuery();
                    metrics.record(OP, "execute", "success",
                            System.nanoTime() - executeStart);
                } catch (SQLException failure) {
                    metrics.record(OP, "execute", "error",
                            System.nanoTime() - executeStart);
                    throw failure;
                }

                try (ResultSet rs = result) {
                    long consumeStart = System.nanoTime();
                    String consumeOutcome = "error";
                    try {
                        Optional<OrderView> value;
                        if (!rs.next()) {
                            value = Optional.empty();
                        } else {
                            value = Optional.of(new OrderView(
                                    rs.getLong("id"),
                                    rs.getString("status"),
                                    rs.getBigDecimal("total_amount")));
                        }
                        consumeOutcome = "success";
                        operationOutcome = "success";
                        return value;
                    } finally {
                        metrics.record(OP, "consume", consumeOutcome,
                                System.nanoTime() - consumeStart);
                    }
                }
            }
        } finally {
            // This finally runs after try-with-resources calls close().
            long finished = System.nanoTime();
            metrics.record(OP, "connection_hold", operationOutcome,
                    finished - holdStart);
            metrics.record(OP, "operation_total", operationOutcome,
                    finished - operationStart);
        }
    }
}
```

Service-layer invocation where `dataSource` and `durationSink` are already configured:

```java
OrderLatencyRepository repository =
        new OrderLatencyRepository(dataSource, durationSink);

Optional<OrderLatencyRepository.OrderView> order =
        repository.findById(101L);
```

### Understanding the Exact Scope of This Example

1. `pool_acquire` includes pool waiting, connection validation, or opening a physical connection if needed; it is **not solely** queue time.
2. `prepare` and `execute` are recorded separately. Even when `executeQuery()` returns quickly, `consume` can still be slow due to fetching/decoding.
3. `consume` in this example reads **at most one row** because it queries by primary key `orders.id`; do not generalize this directly to multi-row scans without adapting the loop.
4. `connection_hold` spans preparation, execution, mapping, and `close()`; `operation_total` also includes acquiring the connection. These two metrics **overlap**—do not add them together.
5. `operationOutcome` reflects whether the read succeeded or threw an exception observed by the code. To distinguish `timeout` from `error`, the application can classify `SQLTimeoutException` at the boundary per policy; do not rely solely on error message text.
6. The example assumes `DurationSink.record` is **non-blocking and exception-free**. If metric recording performs synchronous I/O or throws, it can slow down or alter the query outcome. In production, telemetry adapters must be lightweight, off the critical path, and handle their own errors.
7. `connection_hold` is measured from after `getConnection()` returns until after `close()`, which may not match the pool's internal counter (pools have their own timing rules). If closing the connection throws after SQL logic succeeded, `operationOutcome` in this example may still be `success`; if your application needs separate classification for close/reset failures, add appropriate labels or resource wrappers.

For DBMS-side insight, **correlate application metrics** with slow-query logs, execution plans, wait events, and DB statistics. For instance, rising `execute` time alone does not prove “the DB ran SQL slowly”: network, initial row fetching, driver work, and thread scheduling are also involved.

## 6. Writes, Batches, and Commits: Don't Measure Only executeUpdate

For write operations, a statement may finish while `commit()` is the stage that determines whether the transaction is actually confirmed. When `autoCommit(false)` is used, measure `executeUpdate`/`executeBatch`, `commit`, and connection hold time as well.

Example **measuring commit on a caller-owned transaction**:

```java
// Caller already started the transaction; no prior commit.
long commitStarted = System.nanoTime();
String commitOutcome = "error";
try {
    connection.commit();
    commitOutcome = "success";
} finally {
    durationSink.record("orders.update_status",
            "commit", commitOutcome,
            System.nanoTime() - commitStarted);
}
```

This is a method body snippet; `connection` and `durationSink` are already supplied. If `commit()` throws `SQLException` due to connection loss/timeout, recording `error` **accurately reflects what Java observed**, yet **does not prove the transaction rolled back**. The commit outcome may be indeterminate; idempotency and reconciliation are required by business design. Likewise, `BatchUpdateException.getUpdateCounts()` only reports driver-level statement counts and **does not confirm they committed**.

When measuring batches, also track **statement count in the batch**, reported affected rows (if known), error rate, per-batch latency, and commit latency. Never use the exact row count of every batch as an unbounded label; use a batch-size histogram or bounded buckets (e.g., `1–100`, `101–500`, `>500`) if needed.

### Important Boundaries

| Task type | Which metrics should you capture? |
| --- | --- |
| Primary-key `SELECT` | Acquire, execute, consume, total, and outcome. |
| Report returning tens of thousands of rows | Acquire, execute, full `ResultSet` consume, rows returned, bytes if measurable, hold time. |
| Single-row `UPDATE` | Execute, row count, commit if caller owns transaction, lock wait, and total. |
| `executeBatch()` | Batch size, execute duration, outcome, update counts, and transaction commit. |
| Reading/writing `BLOB` or `CLOB` | Stream duration, bytes transferred, connection hold time; avoid stuffing payloads into metrics. |

## 7. From DurationSink to Histograms and Dashboards

In production, `DurationSink` should record into timers/histograms with **consistent metric names and low-cardinality labels**. For example, a service-defined metric convention:

```text
jdbc_phase_duration_seconds_bucket{operation="orders.find_by_id",phase="execute",outcome="success",le="0.025"}  ...
jdbc_phase_duration_seconds_count{operation="orders.find_by_id",phase="execute",outcome="success"}             ...
jdbc_phase_duration_seconds_sum{operation="orders.find_by_id",phase="execute",outcome="success"}               ...
```

These are **illustrative names**, not automatic names from JDBC, Micrometer, or OpenTelemetry. Pick a consistent telemetry standard and unit conversion. With Prometheus-style histograms, once actual metric names are verified, you can query along these lines:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation, phase) (
    rate(jdbc_phase_duration_seconds_bucket[5m])
  )
)
```

This query estimates p95 by `operation` and `phase` across **matching bucket boundaries** over a 5-minute window; summing over `outcome` includes errors/timeouts if recorded in the histogram. When analyzing latency **for successes only**, filter explicitly on `outcome="success"` and track **error rate** separately; never drop errors from overall monitoring.

To measure the proportion of queries exceeding an SLO threshold, a histogram with a bucket matching that threshold is more informative than a single percentile. For example, if the threshold is 200 ms:

\[
\text{Exceedance ratio}
= 1 - \frac{\text{measurements }\le 0.2\text{ s}}{\text{total measurements}}
\]

When using monotonic counters, compute the ratio from **deltas/rates over the same window**, rather than dividing cumulative totals since process start and presenting that as the last 5 minutes' rate. Beyond latency histograms, dashboards should display count/throughput, error rate, timeouts, retries, pool active/idle/pending counts, and DB wait events.

## 8. Designing Dashboards Around Operational Questions

A useful dashboard does not need dozens of identical charts. It should lead from **slow user experience** to **verifiable root causes**:

| Chart group | What to look for |
| --- | --- |
| **Endpoint latency p50/p95/p99** | Which requests are slow; is it tail degradation or average shift? |
| **JDBC operation latency p50/p95/p99** | Which DAO/SQL template is slowing down over time? |
| **Phase breakdown** | How are `pool_acquire`, `execute`, `consume`, `commit`, and `connection_hold` changing? |
| **Traffic + error rate** | Requests/queries per second, SQL errors, timeouts, deadlocks, retries. |
| **Connection pool** | Active, idle, pending, acquisition timeouts, hold time; is the pool exhausting? |
| **DBMS** | CPU, I/O, lock waits, active sessions, slow queries, transaction duration, plan regressions. |
| **Result size** | Rows returned, bytes/LOBs where measurable, page/fetch counts, batch sizes. |

Do not plot `p99` for every label combination if sample counts are tiny. For low-volume operations, showing **sample counts and individual slow trace durations** is often more useful than a p99 jumping wildly on every request. Dashboards should clearly state window size, time units, and environment (prod/staging).

### Example Analysis of Four Latency Spike Patterns

| Observation | Plausible hypothesis | Evidence to verify |
| --- | --- | --- |
| `pool_acquire` p99 rises, `execute` flat. | Pool is exhausted or has a leak/long transaction. | Pool pending, hold time, connection count, threads/stack traces; whether DB is idle. |
| `execute` rises for one query, pool healthy. | Query plan, locks, I/O, or network/driver in execute phase. | DB slow query, plan, lock waits, wait events, load level. |
| `consume` rises, rows/bytes returned increase. | Large data transfer, slow fetch/decoding/mapping. | Rows returned, network bytes, fetch size, heap/GC, profiler. |
| `commit` rises under concurrent writes. | Log flush, contention, or cross-transaction synchronization. | DB transaction log/WAL, I/O latency, lock waits, transactions/s. |

These are **investigation hypotheses**, not definitive diagnoses from a single metric. For instance, rising `execute` during socket slowness can look just like slow SQL from the application's viewpoint.

## 9. SLOs and Alerts: Measure What Users Actually Experience

An illustrative SLO:

> Over the evaluation window, at least 99% of **successful** `orders.find_by_id` calls complete **end-to-end operation** within 200 ms, while error rate is tracked by a separate SLI.

This is only an **example**, not a universal JDBC threshold. Proper thresholds depend on service requirements, real data volumes, and endpoint latency budgets. Do not define an SLO solely on `executeQuery()` if users wait for the entire result set to be fetched and mapped into objects.

A balanced alerting strategy:

1. **Pair latency with error rate:** timed-out or failing queries must never vanish from charts.
2. **Require sufficient samples:** do not alert on p99 for an operation with only one request in 5 minutes without a minimum sample condition.
3. **Use short and long windows:** catch sudden incidents while dampening brief multi-second spikes.
4. **Alert on user-facing impact:** alert on the rate of requests exceeding 200 ms alongside error budget burn, then use `phase` to investigate.
5. **Correlate with DBMS:** a 100% DB CPU alert means something different from slow users; do not use one metric as a proxy for everything.
6. **Have mitigation paths:** rate limiting, reducing job concurrency, query tuning, evidence-based pool adjustments, or release rollback on plan regression.

Never increase `maximumPoolSize` just because `pool_acquire` rose without checking if the DB is saturated or connections are held too long. A larger pool can push more queries into the DB, making `execute` and p99 worse.

## 10. Slow Query Logs, Traces, and DBMS Signals

Java-side measurements should be linked with database-side tooling to answer **“what did the DBMS actually execute?”**:

- **Slow-query logs or query statistics:** identify slow SQL patterns, frequency, execution time, and regressions; depending on the DBMS, logged execution time may differ from application-observed time.
- **Execution plans:** show scans/indexes, joins, sorts, and estimated vs. actual costs where supported. Check plans in environments with production-like data and statistics.
- **Wait events/lock monitoring:** separate slowness caused by lock waits, I/O, log flushes, or contention.
- **Distributed tracing:** link endpoint → service → JDBC operation → downstream services via traces/spans; nested span durations must not be summed arbitrarily.
- **GC and runtime metrics:** heavy object mapping or GC pauses can inflate `consume` and end-to-end latency even when SQL is fast.

### Example of an Information-Controlled “Slow Log”

```text
service=orders-api
operation=orders.find_by_id
phase=execute
duration_ms=950
outcome=timeout
sql_state=<classified code if available>
trace_id=<trace ID for correlation>
```

Here `trace_id` belongs in **logs/traces**, not histogram labels; `<...>` entries are illustrative placeholders. Never log emails, tokens, card numbers, or SQL with `?` replaced by real values. If query text is stored under policy, scrub sensitive details and enforce access controls.

**Sampling:** detailed tracing for every query at scale can be expensive. Conditional sampling can capture errors, timeouts, and queries exceeding a threshold, paired with aggregate metrics covering all traffic. If you sample only slow traces, **never compute traffic-wide percentiles from that trace sample**: the distribution is biased by the sampling rule.

## 11. How Timeouts, Retries, and Latency Distributions Interact

Timeouts are part of operational observability, and they come in distinct forms:

| Timeout | Scope affected | What to record |
| --- | --- | --- |
| Pool connection wait | Before obtaining a connection to run SQL. | `pool_acquire` duration, acquisition errors, pending count. |
| `PreparedStatement.setQueryTimeout` | Statement execution as supported by driver. | Whether `execute`/`consume` failed, SQLState, whether connection remains usable. |
| Network/socket timeout | Driver waiting on network or DB response. | Network error, disconnect point, commit outcome certainty. |
| DBMS transaction/lock timeout | Transaction waiting on locks or exceeding DB bounds. | Wait event, rollback status, error code, transaction scope. |
| Request deadline/gateway timeout | Entire HTTP or RPC request. | Total latency, SQL and external steps, whether backend work continues running. |

`setQueryTimeout(5)` **does not guarantee** every driver cancels a query at exactly 5 seconds, nor does it bound total connection hold time, streaming reads, commit, or retries. When `Statement.cancel()` or a timeout occurs, the driver may only **attempt cancellation**; you must not infer that the transaction definitely rolled back.

When a write operation times out after `commit()` is sent, **the outcome may be indeterminate**. Metrics should distinguish `commit_error` from `business_failed`; the system needs idempotency keys and authoritative reconciliation before retrying. If retries issue additional SQL runs, track both **attempt count** and **total logical request duration**: end-to-end user latency can be far larger even when single-attempt p95 stays low.

## 12. Common Mistakes When Monitoring Query Latency

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring only `executeQuery()` on a million-row report. | Omits `ResultSet.next()`/fetch/mapper time. | Measure result consumption up to the required boundary. |
| Reporting only the mean without a distribution. | Hides tail latency, timeouts, and lock waits. | Use histograms, p50/p95/p99, count, and error rate. |
| Averaging per-pod p95 values. | Mathematically invalid when distributions and traffic differ. | Merge compatible buckets first, then compute percentiles. |
| Using `user_id` or parameterized SQL in metric labels. | Huge cardinality, high cost, data-leak risk. | Use bounded operation names or fingerprints. |
| Dropping failed/timed-out measurements. | Dashboard creates false impression everything is fast. | Record durations for all outcomes; analyze success and error separately. |
| Using wall-clock timestamps to compute elapsed time. | NTP/clock adjustments skew durations. | Use `System.nanoTime()` or metrics SDK timers. |
| Summing `execute`, `hold`, and `total` for endpoint latency. | Double-counts overlapping phases. | Define exact measurement boundaries. |
| Treating `pool_acquire` as DB SQL execution time. | Confuses pool starvation with slow queries. | Measure acquisition separately and correlate pool metrics. |
| Computing traffic p99 from sampled slow-query traces. | Distribution biased toward slow requests only. | Compute from full histograms or properly weighted sampling. |
| Assuming a `commit` timeout means rollback. | Can retry a write twice. | Idempotency, reconciliation, and indeterminate outcome classification. |
| Writing metrics with synchronous I/O per row. | Telemetry itself slows down the app. | Lightweight timers/histograms recorded per operation, not per cell. |
| Applying one p99 threshold to every query. | Noisy alerts or missed slow reports/jobs. | Per-operation SLOs aligned with business expectations. |

## 13. Practice Exercise: Reading a JDBC Dashboard

A Java service uses a pooled `DataSource` and `PreparedStatement` to retrieve order history. After a deployment, the system records these **hypothetical** metrics over the same 5-minute window:

| Metric | Before deploy | After deploy |
| --- | ---: | ---: |
| `orders.list_recent` p50 operation total | 65 ms | 70 ms |
| `orders.list_recent` p95 operation total | 180 ms | 510 ms |
| `orders.list_recent` p99 operation total | 320 ms | 1,900 ms |
| `pool_acquire` p95 | 8 ms | 12 ms |
| `execute` p95 | 55 ms | 62 ms |
| `consume` p95 | 95 ms | 440 ms |
| Average rows returned | 100 | 2,000 |
| Error/timeout rate | 0.1% | 0.4% |

Answer the following:

1. Is it reasonable to conclude the DBMS is executing SQL 10× slower just because p99 total jumped sharply? Why?
2. Which phase changed most noticeably? What are three hypotheses worth checking?
3. Why cannot you sum the p95 values of `acquire`, `execute`, and `consume` to derive total p95?
4. If each pod exports a different p95, can you average those p95 values to get the service-wide p95?
5. Why must p99 be read alongside sample count and error rate? How would omitting timeout failures distort the metrics?
6. If `orders.list_recent` retries twice after a timeout, what additional metrics are needed to separate per-attempt latency from actual user wait time?
7. Which labels are safer for a histogram: `operation`/`phase`/`outcome` or `order_id`/`user_id`? Why?

**Suggested Answers:**

1. **No.** Total p99 spans multiple phases; `execute` p95 increased only slightly, while average rows returned and `consume` jumped substantially. Check DB plans, network, and mappers before blaming DBMS SQL execution.
2. `consume`. Inspect row/column count selected, network fetches/bytes, decoding/DTO/GC overhead, and holding `ResultSet` open long.
3. Stage percentiles may come from **different requests**, and intervals can also overlap. Never sum percentiles to infer a total percentile.
4. No. Merge compatible histograms (or properly weighted/merged distribution summaries) first, then estimate the service-wide p95.
5. p99 is unstable at low sample counts; omitting errors makes the distribution appear faster than reality and conceals severe issues.
6. Measure **attempt count**, total **logical request** duration (including retries/backoff), and post-retry success completion rate.
7. Use `operation`/`phase`/`outcome` because they have bounded values; `order_id`/`user_id` cause high cardinality and may expose sensitive data.

**Key Takeaway:** To monitor **JDBC** accurately, measure **acquire → prepare → execute → consume → commit → release** along well-defined boundaries, assign stable operation names, collect histograms, and track **p50/p95/p99 alongside count, error rate, and throughput**. Never equate `executeQuery()` with total result-reading time, never sum percentiles, never place user identifiers in metric labels, and always cross-check application latency against DBMS plans, wait events, and metrics before optimizing.
