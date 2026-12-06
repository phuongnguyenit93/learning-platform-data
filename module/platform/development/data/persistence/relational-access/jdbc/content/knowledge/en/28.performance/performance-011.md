# Measuring with Representative Data Instead of Only Mock Databases

## 1. Why Are Measurements on Small Mock Datasets Misleading?

In a **JDBC** application, two Java code paths using identical `DataSource`, `PreparedStatement`, and `ResultSet` APIs can behave very differently against **100 test rows** compared to **10 million rows with realistic distribution**.

For instance, a query retrieving a customer's 100 most recent orders may finish almost instantly on an in-memory database holding a few hundred records. On a real relational database, latency can climb because:

- Tables and indexes span many more data pages and no longer fit wholly in cache.
- A handful of tenants hold millions of orders while most hold only dozens; data exhibits **skew**.
- Rare vs. common filter combinations trigger different execution plans.
- The database handles concurrent connections and transactions.
- Network hops, TLS, connection pooling, data transfer, Java mapping, and garbage collection add to end-to-end duration.
- Edge cases such as `NULL`s, long text fields, foreign keys, and hot rows trigger branches seldom exercised in tiny tests.

Consequently, timing `executeQuery()` against a mock `ResultSet` or a tiny in-memory database answers only **narrow questions** and never proves an app will meet production SLAs.

This lesson belongs to the **Performance** chapter of the **JDBC** module: database access through drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, batching, error handling, and performance. The focus is **measuring against representative datasets and workloads** using a DB/driver/pool matching deployment, while still using mocks for their proper role in logic testing.

After this lesson, you will be able to design representative datasets, build repeatable benchmark scenarios, separate connection/statement/iteration costs, read p50/p95/p99 latencies, spot biased benchmarks, and report performance findings backed by evidence.

> **Principle:** a claim like "the query took 3 ms" is useful only when you know **which query, what data shape, which driver/DB, what concurrency, what cache state, which start/end boundaries, and what variance**.

## 2. Mocks, In-Memory Databases, and Representative Databases Serve Different Purposes

### 2.1. Distinguishing Testing Tiers

| Environment | What It Tests Well | What It Cannot Prove |
|---|---|---|
| Mock `DataSource` / `Connection` / `ResultSet` | API call logic, mapping, error handling, resource closing, repository call counts | Query plans, real I/O, network, locking, throughput, driver or DB performance |
| Tiny in-memory database | Basic CRUD correctness, basic constraints, supported SQL | Speed on large data, buffer caches, production DB behavior, real lock contention |
| Integration DB of the same engine with sparse data | Syntax compatibility, schema, JDBC driver, transactions | Production data skew, full-scan cost, plans as stats and cardinality scale |
| Same DB engine/version with representative data | Plans, indexes, cardinality, most JDBC/DB costs, basic contention | Does not automatically mirror production network, hardware, or live background load |
| Production-like staging under representative load | Ability to meet performance targets in near-real conditions | Still not an absolute guarantee if production config or traffic shifts |

**Mocks are not useless.** They work great for verifying a repository calls `PreparedStatement.setLong(1, id)` or closes `ResultSet` on errors. Yet if a mocked `executeQuery()` merely returns an in-memory Java list, timing it excludes the SQL optimizer, disk storage, TCP, transactions, and connection pooling.

**An in-memory database is not a mock in the strict sense**, yet still cannot replicate a different production DBMS. Testing on H2 does not predict PostgreSQL or MySQL performance because optimizers, data types, indexes, locking, isolation mechanics, and JDBC drivers differ.

A real database **loaded with unrepresentative data** misleads just as easily. Switching from H2 to PostgreSQL while seeding 20 uniform rows cannot test a query serving millions of skewed multi-tenant orders.

### 2.2. Questions to Ask Before Measuring

1. Are you verifying SQL **correctness** or measuring system **latency/throughput**?
2. Are you measuring **one query**, a multi-SQL business flow, or requests going through a connection pool?
3. Does your dataset match realistic row counts, column widths, distributions, `NULL` rates, and relationships?
4. Do queries and indexes match the deployed environment?
5. Are concurrent reads, writes, batches, rollbacks, and background jobs included?
6. Are data, plans, and caches **warm** or **cold**?
7. What targets matter: p95, p99, requests/second, resource bounds, or job completion time?

The answers dictate benchmark design. Never pick tools or guess a fetch size before knowing **what you are trying to measure**.

## 3. "Representative Data" Means More Than Total Row Count

### 3.1. Data Dimensions Affecting Performance

| Dimension to Model | Impact on DB / JDBC | How to Check |
|---|---|---|
| **Row counts** per table | Table/index size, pages read, join/sort costs | Total rows and rows per partition/date |
| **Key distribution** | Hot tenants, power buyers, long-tail items | P50/P90/P99 orders per tenant/customer |
| **Filter selectivity** | Index scan vs. bitmap scan vs. sequential scan | Matching rows per predicate combination |
| **Column correlation** | Cardinality estimates fail when predicates correlate | Counts across `(tenant_id, status, date)` combinations |
| **NULLs and defaults** | Differences in `IS NULL`, comparisons, indexes, `ResultSet` mapping | Per-column `NULL` percentage |
| **Row width** | Network bytes, buffer cache, Java allocations, BLOB/CLOB reads | String length percentiles, payload sizes |
| **Relation cardinality** | 1-to-N joins, heavy fan-out, row duplication | Children per parent and childless cases |
| **Time distribution** | Recent vs. historical queries have different selectivity | Distribution by day/month, seasonality, hot ranges |
| **Indexes and stats** | Optimizer plan and join strategy choices | Index list, post-load stats, actual plans |
| **Read/write/delete mix** | Locks, dirty pages, MVCC, background cleanup | Operation rates over time |
| **Cache state** | RAM hits vs. disk/remote storage reads | Controlled warm/cold tests |
| **Concurrent sessions** | Pool contention, CPU, I/O, locks, memory | Client count, active transactions, pending pool waiters |

For example, 1 million orders split evenly across 1,000 tenants behaves very differently from 1 million orders where **2 tenants hold 80% of rows**. `WHERE tenant_id = ?` yields very different plans and timings between those groups. Benchmarking only an average tenant misses the largest users' experience.

### 3.2. Representative Data Does Not Have to Be a Production Copy

Three common strategies:

- **Synthetic data generation** tuned to match production distributions, `NULL` ratios, foreign-key structures, and column widths. Ideal when real data cannot be used.
- **Properly anonymized data**, under security approval and access controls when organizational policy allows. Careful: scrambling only names or emails is insufficient if remaining fields allow re-identification.
- **Purely fabricated data** calibrated using aggregate production statistics such as rows per tenant, status, and month.

You never need real personal data, passwords, or tokens to measure SQL performance. If a column averages 200 characters, generate synthetic 200-character strings instead of copying user text. For relational schemas, maintain **valid foreign keys** and realistic fan-out; inconsistent data tricks optimizers into unrepresentative plans.

### 3.3. A Test-Case Matrix

Never report only a single "tenant 1" run. Include at least:

| Case Type | Example | Risk It Exposes |
|---|---|---|
| **Hot key** | Largest-tier tenant | Heavy row scans, low-selectivity index, concentrated load |
| **Typical key** | Median-sized tenant | Common everyday user experience |
| **Cold key** | Tiny tenant with few orders | Different plan, fixed overhead dominates |
| **No-match** | Zero matching rows for status/date | Search cost when returning empty results |
| **Wide row** | Orders with huge descriptions/JSON | Network transfer and Java heap mapping pressure |
| **Old/new data** | 1-day vs. 2-year query | Index, partition, or cache residency differences |
| **High fan-out** | Customer with huge child counts | `JOIN` cost and row multiplication |
| **Concurrent writes** | Many transactions updating hot keys | Lock waits, deadlocks, WAL/redo, tail latency |

Measure each case **separately** and weight them by real traffic profiles when summarizing; never take an unweighted average across all eight if production traffic hits them unevenly.

## 4. Illustrative Dataset in PostgreSQL

To keep examples concrete and runnable, we use **PostgreSQL**. The DDL/`generate_series`/`ANALYZE` syntax below is PostgreSQL-specific, **not** generic SQL for every DBMS. If deploying on MySQL, SQL Server, or Oracle, build data and inspect plans on that exact engine rather than extrapolating PostgreSQL numbers.

### 4.1. Schema for Order Queries

```sql
CREATE TABLE benchmark_orders (
    order_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    status        VARCHAR(16) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL,
    total_amount  NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE INDEX idx_benchmark_orders_tenant_status_recent
ON benchmark_orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

`order_id` breaks ties deterministically when rows share `created_at`. The index fits the tenant + status + time query below. **Not every multi-column index helps every query**: column order, selectivity, write frequency, and memory cost must be evaluated against the real workload.

### 4.2. Generating Skewed Instead of Uniform Data

Example seeding **1,000,000 synthetic rows** with uneven tenant shares:

```sql
-- Run only in authorized benchmark/staging environments.
INSERT INTO benchmark_orders (
    tenant_id,
    status,
    created_at,
    total_amount
)
SELECT
    CASE
        WHEN g % 100 < 60 THEN 1                 -- hot tenant
        WHEN g % 100 < 85 THEN 2                 -- large tenant
        ELSE 100 + (g % 900)                     -- many small tenants
    END AS tenant_id,
    CASE
        WHEN g % 10 < 7 THEN 'PAID'
        WHEN g % 10 < 9 THEN 'PENDING'
        ELSE 'CANCELED'
    END AS status,
    TIMESTAMPTZ '2025-01-01 00:00:00+00'
        + (g % 500000) * INTERVAL '1 minute' AS created_at,
    (10 + (g % 20000) / 10.0)::NUMERIC(14, 2) AS total_amount
FROM generate_series(1, 1000000) AS g;

-- Refresh optimizer statistics after bulk loading.
ANALYZE benchmark_orders;
```

This creates **deliberate skew**, not a claim about any real company's traffic. Modulo formulas can introduce artificial correlation across tenant, status, and timestamp. Serious benchmarks should **inspect actual generated distributions afterward** and refine generators against target aggregate statistics.

Basic verification:

```sql
SELECT tenant_id,
       status,
       COUNT(*) AS row_count
FROM benchmark_orders
GROUP BY tenant_id, status
ORDER BY row_count DESC
LIMIT 20;

SELECT COUNT(*) AS total_rows,
       MIN(created_at) AS earliest,
       MAX(created_at) AS latest,
       MIN(total_amount) AS min_amount,
       MAX(total_amount) AS max_amount
FROM benchmark_orders;
```

For near-production environments, also inspect table/index sizes, absent tenant groups, monthly curves, child tables, `NULL`s, partitions, and storage settings.

### 4.3. What Scale Is Enough?

One million rows is purely **illustrative**. If production holds 50 million rows each carrying several KB of JSON, 1 million rows hides real costs. Conversely, if production holds 20,000 rows, inflating to 100 million solves the wrong problem.

Plan at least three tiers:

- **Current typical scale:** row counts and skew matching today's environment.
- **Projected growth scale:** e.g., 6–12 months out based on grounded forecasts.
- **Stress scale:** controlled overload beyond projections to locate breaking points—clearly labeled as stress testing, not baseline workload.

Always record exact schema versions, migrations, indexes, optimizer statistics, DB versions, and row counts per run. Changing indexes or distributions between runs invalidates blaming Java code for latency deltas.

## 5. Choosing a Representative Workload, Not Only the Easiest SQL

Sample query for an order-listing API:

```sql
SELECT order_id, created_at, total_amount
FROM benchmark_orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

**Why this query?** It mixes tenant filtering, status filtering, time bounds, and a row limit; speed hinges on skew, indexes, and JDBC transfer cost. Parameters `?` bind via `PreparedStatement`, avoiding string concatenation.

Test combinations such as:

| Scenario | Tenant | Status | Time Window | Limit | Question |
|---|---|---|---|---:|---|
| Hot–recent | 1 | PAID | 30 days before fixed cutoff | 100 | Querying high-volume tenant |
| Hot–old | 1 | PAID | Spanning many months | 100 | Range width and cache impact |
| Medium | 2 | PENDING | 90 days | 100 | Different predicate selectivity |
| Cold | Small tenant | PAID | Wide | 100 | Is fixed overhead dominant? |
| No-match | Non-matching tenant/filter | PAID | Wide | 100 | Cost of empty-result lookup |
| Large-result | Hot tenant | PAID | Wide | 10,000 | `ResultSet` scanning and mapping cost |

Fix the reference timestamp (e.g., a fixed date inside the generated dataset) instead of calling `Instant.now()` between runs, which would silently **shift query bounds over time**. With section 4's dataset, `created_at` falls in a synthetic range; pick cutoffs **inside that actual range**.

Beyond `SELECT`, a complete JDBC application workload typically includes:

- `INSERT` and `UPDATE` on hot/cold keys, including missing-row cases.
- Multi-table write transactions with foreign keys.
- `PreparedStatement.executeBatch()` at real batch sizes, covering both success and failure cases.
- 1-to-N join queries and high fan-out shapes.
- Multi-row `ResultSet` reads with intended fetch sizes.
- Pool borrowing under concurrent contention.

Never benchmark a single `SELECT LIMIT 1` and claim the whole app handles "10,000 requests/second".

## 6. Defining Clear Measurement Boundaries

When a repository calls `DataSource.getConnection()` and runs SQL, separate multiple intervals:

```mermaid
flowchart LR
    A["Start DB request"] --> B["DataSource.getConnection()"]
    B --> C["prepareStatement + bind"]
    C --> D["executeQuery()"]
    D --> E["ResultSet.next() + getXxx"]
    E --> F["close ResultSet/Statement"]
    F --> G["close Connection / return to pool"]
    G --> H["End measurement"]
```

A useful breakdown reports:

| Interval | Includes | Notes |
|---|---|---|
| **Acquire** | `dataSource.getConnection()` | May include pool wait, validation, and opening physical connections |
| **Prepare + bind** | `prepareStatement(...)` and `setXxx(...)` | Client/driver cost; may involve network depending on driver |
| **Execute** | From before `executeQuery()` until `ResultSet` returns | May not cover fetching all rows from the DB |
| **Consume** | `rs.next()` loop + `getXxx()` + mapping | May include network I/O when driver fetches lazily |
| **Cleanup** | Closing result set, statement, connection; transaction end | May involve DB/pool work; not always zero |
| **Total** | Before `getConnection()` through cleanup | Closest to what the caller actually waits for |

**Crucially:** `executeQuery()` duration **does not equal server-side SQL execution time**. One driver returns `ResultSet` early and fetches remaining rows inside `next()`, while another buffers many rows during `executeQuery()`. To understand server behavior, combine DB metrics and execution-plan tools.

If the app calls `ResultSet.getString()` on huge JSON columns, mapping time is real latency too. Never stop the timer when `ResultSet` arrives and announce "query complete".

## 7. Java 17+ Example: Measuring Connection, Execute, Consume, and Total

This snippet uses zero third-party benchmark libraries beyond the JDK. It illustrates **integrated JDBC timing**, not an industrial load generator or microbenchmark harness. The caller provides a `DataSource` configured for the target DB and driver.

### 7.1. Single Measurement with `PreparedStatement` and `ResultSet`

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Objects;

public final class JdbcQueryProbe {
    private static final String SQL = """
            SELECT order_id, created_at, total_amount
            FROM benchmark_orders
            WHERE tenant_id = ?
              AND status = ?
              AND created_at >= ?
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """;

    public record Sample(
            long acquireNanos,
            long executeNanos,
            long consumeNanos,
            long totalNanos,
            int rows,
            long checksum
    ) {}

    private final DataSource dataSource;

    public JdbcQueryProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Sample sample(
            long tenantId,
            String status,
            Instant fromInclusive,
            int limit
    ) throws SQLException {
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }

        long started = System.nanoTime();
        long acquireNanos;
        long executeNanos;
        long consumeNanos;
        int rows = 0;
        long checksum = 0;

        try (Connection connection = dataSource.getConnection()) {
            acquireNanos = System.nanoTime() - started;

            try (PreparedStatement ps = connection.prepareStatement(
                    SQL,
                    ResultSet.TYPE_FORWARD_ONLY,
                    ResultSet.CONCUR_READ_ONLY)) {
                ps.setLong(1, tenantId);
                ps.setString(2, status);
                ps.setTimestamp(3, Timestamp.from(fromInclusive));
                ps.setInt(4, limit);

                // JDBC hint, not a guarantee of 100-row fetches.
                ps.setFetchSize(100);
                ps.setQueryTimeout(10);

                long beforeExecute = System.nanoTime();

                try (ResultSet rs = ps.executeQuery()) {
                    executeNanos = System.nanoTime() - beforeExecute;
                    long beforeConsume = System.nanoTime();

                    while (rs.next()) {
                        long orderId = rs.getLong("order_id");
                        BigDecimal amount =
                                rs.getBigDecimal("total_amount");
                        Timestamp created =
                                rs.getTimestamp("created_at");

                        if (rs.wasNull()
                                || amount == null
                                || created == null) {
                            throw new SQLException(
                                    "Invalid null data in benchmark");
                        }

                        // Consume all three columns, not just next().
                        // Long overflow is acceptable for relative sanity checks,
                        // not a cryptographic hash.
                        checksum = checksum * 31 + orderId;
                        checksum = checksum * 31 + amount.hashCode();
                        checksum = checksum * 31 + created.hashCode();
                        rows++;
                    }

                    consumeNanos =
                            System.nanoTime() - beforeConsume;
                }
            }
        }

        // total includes prepare/bind, consumption, and resource cleanup.
        long totalNanos = System.nanoTime() - started;

        return new Sample(
                acquireNanos,
                executeNanos,
                consumeNanos,
                totalNanos,
                rows,
                checksum
        );
    }
}
```

**Notes when reading the code:**

1. `System.nanoTime()` measures **elapsed intervals**, not wall-clock timestamps. `totalNanos` is captured **after closing** the result set, statement, and connection.
2. `acquireNanos` measures `getConnection()`. With pooling, it can cover waiting and connection validation, not solely TCP handshakes.
3. `executeNanos` covers only `executeQuery()`. `consumeNanos` covers both `rs.next()` and column getters, so it can include network/driver fetching plus Java reads.
4. `setFetchSize(100)` is a hint; some drivers require extra properties or explicit transactions for server cursors. Here `autoCommit` is left untouched to observe current `DataSource` defaults.
5. `setQueryTimeout(10)` is a driver-enforced statement limit, **not necessarily** covering total elapsed time or non-JDBC Java work.
6. Each sample prepares a statement and returns the connection to the pool, matching typical single-call repositories. If production holds a connection across multiple SQL calls in one transaction, write a **separate** benchmark mirroring that lifecycle.
7. `checksum` catches unexpected data/result shifts between runs, though it does not replace full correctness verification and can theoretically collide.
8. `TIMESTAMPTZ` and `LIMIT` fit PostgreSQL. On other engines, adapt SQL, timezone binding, and pagination syntax.

**Technical detail:** after `created = rs.getTimestamp(...)`, `rs.wasNull()` applies strictly to that most recent getter—not all three columns. The code also explicitly checks `amount == null` and `created == null`, while `order_id` is non-null by schema. If a schema allows nulls on multiple columns, check `wasNull()` right after each respective getter instead of once at the end.

### 7.2. Why Not `System.currentTimeMillis`?

`System.currentTimeMillis()` tracks wall-clock time subject to NTP/system clock jumps and coarser granularity. `System.nanoTime()` is built for elapsed intervals and suits per-call latency measurements.

Never log **every row** inside `while (rs.next())` when benchmarking: logging I/O overwhelms DB costs. Likewise, calling `rs.next()` without reading columns fails to measure application mapping and type-conversion overhead.

## 8. Measuring Repeatedly: Warm-Up, p50/p95/p99, and Variance

### 8.1. Why One Run Is Never Enough

The first run is often slow because:

- The JVM just loaded classes and JIT has not compiled hot paths.
- The pool has to open initial physical connections.
- The driver prepares statements and the DB builds execution plans.
- Buffer pools and OS page caches lack relevant pages.
- Background tasks, GC, or storage systems show transient latency spikes.

Later runs speed up via caches, yet **warm-cache benchmarks** do not represent infrequent post-restart queries or working sets exceeding RAM.

Therefore:

1. **Warm up** intentionally and exclude warm-up samples from final latency stats.
2. Collect enough measured iterations with fixed inputs or defined input distributions.
3. Report percentiles, not just minimums or averages.
4. Repeat benchmark sessions across multiple runs to observe variance.
5. Document cache state, pool settings, DB state, and concurrency.

### 8.2. Percentile Helper in Standard Java

The code below warms up and collects 100 samples for **one scenario**, using **nearest-rank percentiles**: sorting samples and picking position `ceil(p × N)` (1-indexed).

```java
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class JdbcScenarioRunner {
    public record Summary(
            int samples,
            int rowsPerRun,
            double totalP50Ms,
            double totalP95Ms,
            double totalP99Ms,
            double acquireP95Ms,
            double executeP95Ms,
            double consumeP95Ms
    ) {}

    private JdbcScenarioRunner() {}

    public static Summary run(
            JdbcQueryProbe probe,
            long tenantId,
            String status,
            Instant fromInclusive,
            int limit,
            int warmups,
            int measurements
    ) throws SQLException {
        Objects.requireNonNull(probe);
        if (warmups < 0 || measurements <= 0) {
            throw new IllegalArgumentException(
                    "warmups >= 0 and measurements > 0");
        }

        for (int i = 0; i < warmups; i++) {
            probe.sample(tenantId, status, fromInclusive, limit);
        }

        List<Long> total = new ArrayList<>();
        List<Long> acquired = new ArrayList<>();
        List<Long> executed = new ArrayList<>();
        List<Long> consumed = new ArrayList<>();
        int expectedRows = -1;
        long expectedChecksum = 0;

        for (int i = 0; i < measurements; i++) {
            JdbcQueryProbe.Sample sample =
                    probe.sample(
                            tenantId,
                            status,
                            fromInclusive,
                            limit
                    );

            // Benchmark contract: fixed dataset and deterministic ordering.
            if (i == 0) {
                expectedRows = sample.rows();
                expectedChecksum = sample.checksum();
            } else if (sample.rows() != expectedRows
                    || sample.checksum() != expectedChecksum) {
                throw new SQLException(
                        "Result changed between runs: "
                                + "dataset may be mutating");
            }

            total.add(sample.totalNanos());
            acquired.add(sample.acquireNanos());
            executed.add(sample.executeNanos());
            consumed.add(sample.consumeNanos());
        }

        return new Summary(
                measurements,
                expectedRows,
                toMillis(percentile(total, 0.50)),
                toMillis(percentile(total, 0.95)),
                toMillis(percentile(total, 0.99)),
                toMillis(percentile(acquired, 0.95)),
                toMillis(percentile(executed, 0.95)),
                toMillis(percentile(consumed, 0.95))
        );
    }

    private static long percentile(List<Long> values, double p) {
        if (values.isEmpty() || p <= 0 || p > 1) {
            throw new IllegalArgumentException("Invalid percentile");
        }
        values.sort(Long::compareTo);
        int index = (int) Math.ceil(p * values.size()) - 1;
        return values.get(index);
    }

    private static double toMillis(long nanos) {
        return nanos / 1_000_000.0;
    }
}
```

Usage:

```java
JdbcQueryProbe probe = new JdbcQueryProbe(configuredDataSource);

JdbcScenarioRunner.Summary hot = JdbcScenarioRunner.run(
        probe,
        1L,
        "PAID",
        Instant.parse("2025-05-01T00:00:00Z"),
        100,
        20,   // warm-up
        100   // measured iterations
);

System.out.println(hot);
```

`configuredDataSource` is prepared by the app (driver/pool, URL, credentials, test environment). The snippet assumes imports for `java.time.Instant` and the benchmark classes above. Never hardcode credentials into documentation or logs.

**Runner limitations:**

- If data is updated concurrently, checksum checks abort the run. That is **intentional** for fixed-dataset benchmarks, not suitable for concurrent write benchmarks. To benchmark with live updates, decouple consistency checks from latency and design tests matching business rules.
- Per-stage p95s (acquire/execute/consume) **cannot be summed** to derive total p95 because they can come from different samples.
- A p99 from just 100 samples is highly sensitive to single outliers. Production capacity planning needs larger sample counts, multiple runs, and proper confidence bounds; never base an SLA on a 100-sample p99.
- This runner runs **sequentially on one thread**, not simulating 50–500 concurrent requests or pool contention.
- Timing repeated runs on a hot dataset differs from cold starts, random queries, or mixed operations. Label reported results accurately.

## 9. Concurrency Scenarios: JDBC Performance Is Not Just `executeQuery`

A pool capped at 20 connections cannot serve 100 simultaneous active queries at once. When 100 requests issue heavy queries concurrently, many **wait for the pool** before SQL even starts.

Benchmark scenarios such as:

| Workload | What It Reveals |
|---|---|
| 1 sequential client | Baseline latency with near-zero contention |
| 5–10 clients | Shared-resource effects and warm-cache scaling |
| Near pool limit | Pool waits, DB CPU/I/O, lock waits |
| Above pool limit | Pending connections, request timeouts, tail latency |
| Realistic read + write mix | Locks, MVCC/undo, WAL/redo, buffer eviction |
| Fast queries mixed with slow queries | Head-of-line blocking, latency distribution, fairness |
| Batch jobs alongside APIs | I/O, connection, lock contention, endpoint latency spikes |

Control both **arrival rate** and concurrency. A *closed-loop* load generator that waits for each response before sending the next request **throttles itself when the system slows down**, hiding coordinated-omission effects when real users keep arriving. For bursty SLA-bound systems, also test fixed arrival rates (open-loop) while tracking errors, timeouts, and rejected requests.

Accompany timings with:

- Throughput: requests/sec, rows read/sec, batches/sec.
- Latency: p50, p95, p99, and deadline-miss rate.
- Errors: SQLState, timeouts, deadlocks, pool exhaustion, retry rates.
- Pool: active, idle, pending, borrow latency, hold duration.
- DB: CPU, IOPS, lock waits, long transactions, buffer hit/miss, connections.
- JVM: heap, GC pauses, allocation rate, app CPU.

**Never call a JDBC optimization successful if throughput rises while error rate, p99, or pool wait spikes.**

## 10. Using DB Execution Plans to Explain Benchmark Results

In PostgreSQL, inspect:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM benchmark_orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2025-05-01T00:00:00Z'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
```

**`EXPLAIN ANALYZE` actually executes the query.** For `SELECT` in a test DB, it reveals timings and row counts; for write statements (`INSERT`, `UPDATE`, `DELETE`), never run it casually on real data because it mutates state. Even inside a rolled-back transaction, side effects such as sequences or external triggers may persist depending on the DB. Keep plan inspection in controlled environments with strict privileges.

Key plan signals:

| Detail | Meaning |
|---|---|
| `Index Scan`, `Index Only Scan`, `Seq Scan` | Whether DB accesses rows via index or scan |
| Estimated rows vs. actual rows | Cardinality estimation gaps, often tied to skew/statistics |
| `Sort`, `Hash Join`, `Nested Loop` | Sorting and join strategies |
| Buffers hit/read | Cache and page read activity per DB tool |
| Per-operator and total time | Points to DB-side processing bottlenecks |
| Loop counts and join rows | Catches fan-out or plan-level N+1 behavior |

Plans are still not the whole picture. `EXPLAIN ANALYZE` generally **excludes full wire transfer and Java `ResultSet` mapping costs**. Meanwhile, Java timings absorb network latency, connection acquisition, encoding, and OS scheduling. Combining both sides gives reliable diagnosis.

### 10.1. Do Not Look Only at Whether SQL Uses an Index

An index might speed up `tenant_id = 1` while slowing down `INSERT`/`UPDATE` due to index maintenance. A query returning just 100 rows can still touch many pages if predicates are unselective or matching rows are scattered.

Evaluate indexes across:

1. Hot, typical, cold, and no-match scenarios.
2. Changes in p50/p95/p99 latency and actual row counts.
3. Index footprint, write overhead, and maintenance cost.
4. Query plans across varying bind values.
5. Real prepared-statement and plan-caching behavior in driver and DB.

**Never evaluate solely with one `EXPLAIN` using an easy literal.** Some DBs switch between generic and custom plans under prepared statements; bind values and stats alter performance. Verify through the actual JDBC path.

## 11. Measuring Transactions, Batches, and `ResultSet`s Against Real Data

### 11.1. Write Transactions Must Include `commit()`

A multi-SQL operation like transferring money or placing an order cannot be judged by summing individual `executeUpdate()` times while ignoring `commit()`, locks, and rollbacks.

```text
getConnection()
  |
setAutoCommit(false)
  |
INSERT order
  |
INSERT order_items / UPDATE inventory
  |
commit()  <-- may involve I/O, WAL/redo, locks, and network latency
  |
close()
```

When transactions fail, rollback and cleanup times also impact SLAs. Benchmarks must mirror realistic contention, hot keys, rows per order, and items per order.

For write benchmarks, reset input state or generate controlled new IDs: repeating the exact same `INSERT` turns subsequent iterations into `UNIQUE` constraint errors, while repeating an incremental `UPDATE` alters test conditions. Never benchmark against live production data with real business side effects.

### 11.2. Batching Depends on Row Count, Batch Size, and Error Rates

`PreparedStatement.addBatch()`/`executeBatch()` typically cuts overhead compared to individual commands, yet exact gains depend on:

- Rows per batch and bound column counts.
- Payload sizes and data types, including BLOB/CLOB.
- Indexes and constraints on target tables.
- Wrapping transaction vs. auto-commit.
- Driver batch-rewriting capabilities and generated-key handling.
- Error rates, `BatchUpdateException`, and rollback/retry policy.

Benchmark candidate batch sizes such as 50, 200, and 1,000 (**test points**, not fixed rules) under equivalent datasets, transactions, and total row counts. If 1,000 rows succeed except one failing item forces rolling back and retrying the whole batch, real-world throughput can lose to smaller chunks.

### 11.3. `ResultSet`: Measure Both Reading and Mapping

A `SELECT` returning 10,000 rows is not done just because `executeQuery()` took 5 ms. Depending on the driver, most cost may sit in 10,000 `next()` calls, converting `BigDecimal` or `Timestamp`, decoding UTF-8 strings, or reading BLOBs.

When comparing `setFetchSize(...)` settings, keep constant:

- Query, dataset, and actual rows consumed.
- `ResultSet` type (`TYPE_FORWARD_ONLY` for forward scans).
- Mapping and checksum/validation so Java does not optimize away work.
- Driver, network, and pool configuration.
- Capture heap and throughput alongside latency.

Some drivers require `autoCommit=false` for server-side cursors; others use dedicated protocols. **`setFetchSize` is only a generic API hint**, never a guarantee RAM stays bounded to that row count. If comparing two fetch sizes alters transaction settings, document that change rather than calling it a single-variable A/B test.

## 12. Avoiding Common Benchmark Biases

| Bias | Why It Skews Results | Prevention |
|---|---|---|
| Testing only 100 mock rows | Lacks real optimizer, I/O, indexes, and locks | Run integration tests with large, realistically distributed data |
| Using SQLite/H2 as proxy for another DB | Different engines, drivers, planners, and locking | Measure on target engine/version |
| Testing only one small tenant | Misses hot keys and data skew | Cover hot, typical, cold, and no-match scenarios |
| Omitting `ORDER BY` | Non-deterministic results complicate checksums | Add deterministic tie-breaker ordering |
| Measuring a single run | JVM, pool, cache, and OS noise | Warm up, repeat, and report percentiles |
| Reporting only averages | Hides p95/p99 spikes and timeouts | Report percentiles, error rates, and sample counts |
| Timing only `executeQuery()` | Drops `ResultSet.next()` and mapping time | Time the entire lifecycle and individual phases |
| Not consuming the `ResultSet` | Driver may not have fetched rows yet | Iterate all expected rows |
| Ignoring pool wait | App latency diverges from DB query latency | Measure `getConnection()` separately |
| Ignoring commit/rollback | Misses real transaction cost | Measure full transaction including error paths |
| Warm test cache vs. cold production reads | Overly optimistic about I/O | Test warm and cold explicitly or state limits |
| Benchmarking on a laptop with local DB for a networked prod app | Missing network RTT and bandwidth limits | Match topology or analyze network separately |
| Changing indexes/schema mid-experiment | A/B changes multiple variables at once | Freeze dataset/schema/config and record versions |
| Seeding uniform data | Optimizer plans differ from skewed production | Reproduce real distributions and correlations |
| Sending unbounded load | Unintended saturation crashes testbed | Control arrival rates, concurrency, and deadlines |
| Retrying silently during benchmarks | Masks slow runs or errors | Report retries, timeouts, and failure rates |
| Running write `EXPLAIN ANALYZE` on real DB | Can mutate real data | Restrict to isolated test environments |
| Using raw production data | Privacy and data-leak risks | Use synthetic or approved anonymized data |
| Filtering out failed runs from stats | Reports artificially clean numbers | Always include error, cancel, and timeout rates |

### 12.1. Changing One Variable Does Not Mean Ignoring the Environment

When comparing before/after index or fetch-size changes, hold steady:

- Query text and scenario bind values.
- DB/driver versions, JVM flags, pool, and network.
- Dataset size and distribution.
- Optimizer statistics and connection state.
- Concurrency, arrival rate, and warm-up.
- Measurement window, timers, and percentile calculations.

When complete isolation is impossible, **document** differences and alternate A/B rounds to dampen temporal/cache drift. Never credit a small Java edit when you simultaneously upgraded DB CPU, added an index, and warmed caches.

### 12.2. Benchmarks Are Not Unit Tests

Avoid brittle hard-coded timing assertions in unit tests:

```java
long started = System.nanoTime();
repository.findAll();
assertTrue(System.nanoTime() - started < 5_000_000);
```

On shared CI runners, a 5 ms threshold flakes due to scheduling, GC, host load, and connection startup. Unit tests should verify **correctness** and **deterministic behavioral invariants** (e.g., issuing one statement instead of N+1). Performance benchmarks belong in controlled environments with multiple samples and clear load conditions.

## 13. Reporting Benchmarks So They Are Reproducible

A report must say more than "40% faster." Include:

| Group | Details to Record |
|---|---|
| Goal | Target endpoint/transaction/SQL and SLA |
| Environment | DB engine/version, JDBC driver/version, JVM, OS, CPU, RAM, storage, network |
| Schema | Migration/version, indexes, and partitioning policy |
| Data | Rows/table, tenant/status distributions, `NULL` rates, row width, join fan-out |
| Workload | Read/write ratio, scenario keys, SQL/bind values, concurrency, arrival rate |
| JDBC | DataSource/pool size, autoCommit, isolation, fetch size, batch size, timeouts |
| Timing | Warm-up, measurement window, sample counts, cache state |
| Results | p50/p95/p99, throughput, error/timeout rates, CPU/I/O/heap/pool metrics |
| Diagnosis | Execution plans/DB metrics, hypothesized bottlenecks and evidence |
| Comparison | Baseline vs. candidate, changed variable, contextual percentage change |
| Limitations | Unmodeled factors: background load, topology, larger scale, failover |
| Reproducibility | Dataset generator, random seed, run flags, query scripts, code revision |

Illustrative results table (**synthetic numbers, not real measurements**):

| Scenario | p50 (ms) | p95 (ms) | p99 (ms) | Errors | Notes |
|---|---:|---:|---:|---:|---|
| Hot tenant, 100 rows | 18 | 44 | 71 | 0/1000 | Warm buffer cache, 10 clients |
| Typical tenant, 100 rows | 6 | 12 | 20 | 0/1000 | Same configuration |
| Cold tenant, 100 rows | 4 | 9 | 16 | 0/1000 | Many requests match only a few rows |
| Hot tenant, 10,000 rows | 145 | 280 | 390 | 3/1000 | Mapping/fetch dominates |

These values are **invented purely to illustrate reporting format**, never to be cited as PostgreSQL or real-system benchmarks. Analysis should highlight high tail latencies on hot tenants and large results, cross-referencing plans, network, and mapping rather than saying "JDBC is slow".

### 13.1. When Is an Improvement Meaningful?

Compare gains on the **same workload and environment** against run-to-run variance. If a change cuts p50 by 2% while session-to-session p50 variance is 10%, you lack evidence of a real improvement.

Conversely, cutting hot-tenant p95 from 300 ms to 120 ms without raising timeouts or write latency can be highly valuable when backed by sufficient realistic samples. Still check for regressions on cold keys, write queries, memory, and concurrent scalability.

Never equate a single query's speedup percentage with whole-application speedup: end-to-end gain depends on that query's share of total request time alongside pooling, serialization, and other services.

## 14. Practical Workflow from Functional Testing to Performance Measurement

### Step 1 — Verify SQL and JDBC Correctness

Before benchmarking, verify with unit/integration tests:

- Proper parameter binding via `PreparedStatement`.
- Accurate `ResultSet` mapping, `NULL` handling, and data types.
- Clean closing of `ResultSet`/`PreparedStatement`/`Connection` on success and error paths.
- Proper transaction rollbacks across multi-step operations.
- No SQL injection risks from concatenating user input into SQL.

A fast benchmark returning wrong data has zero value.

### Step 2 — Prepare Representative Dataset and Statistics

- Lock down engine/driver, schema, and indexes matching production.
- Generate data with representative row counts, widths, skew, fan-out, and `NULL`s.
- Validate generated distributions with aggregate check queries.
- Refresh optimizer statistics if required by the DB (e.g., `ANALYZE` in PostgreSQL).
- Record generator seed and dataset version for reproducibility.

### Step 3 — Define Workload and Targets

Include hot/typical/cold/no-match scenarios, high-row queries, and transactional/batch operations. Fix input variables, time cutoffs, limits, and scenario weights. State latency, throughput, timeout, and resource targets upfront.

### Step 4 — Measure the Baseline

Measure each scenario **separately**, warm up, and run multiple iterations. Capture p50/p95/p99, row counts, checksums, throughput, errors, and acquire/execute/consume phases. Then run concurrent and mixed read/write scenarios in a safe environment. Never mutate data during baseline runs that require a fixed snapshot.

### Step 5 — Diagnose Bottlenecks

- Slow `getConnection()` → inspect pool, connection count, waiting threads, login/connect timeouts.
- Slow `executeQuery()` and DB plan → inspect indexes, statistics, sorts/joins, locks, and DB CPU/I/O.
- Slow `ResultSet.next()`/mapping → inspect data volume, fetch size, network, type conversions, and row counts.
- Slow commit → inspect contention, WAL/redo, storage, and transaction boundaries.
- Slow only under concurrency → inspect shared resources, pool sizing, hot locks, and GC.

### Step 6 — Test One Verifiable Change

For example: add/refine an index, rewrite SQL to filter earlier, narrow selected columns, tune fetch size, change batch size, eliminate N+1 queries, bound results, or change pagination. Re-run the exact same workload, check gains and regressions, and document measurement boundaries.

### Step 7 — Turn Findings into Action

If a change meets goals, roll it out cautiously with a rollback plan. Use production monitoring to verify p95/p99, error rates, pool metrics, and DB resources. Staging benchmarks supply vital evidence yet **never replace** live post-deployment observability.

## 15. Advanced Exercise: Designing Experiments Resistant to "Fake Good Benchmarks"

Execute against a test DB and your target JDBC driver:

1. Create `benchmark_orders` and populate data with the sample SQL or a custom generator matching your chosen distribution. Record total rows, tenant counts, skew, and index size.
2. Run identical SQL for a hot tenant and a cold tenant. Measure both matching and no-match cases. Never merge them into one average.
3. Use `JdbcQueryProbe` to measure acquire, execute, consume, and total times. Verify identical row counts and checksums within each fixed-dataset scenario.
4. Test fetch sizes 10, 100, and 1000, while **explicitly verifying** whether the driver actually fetches in batches. Track heap, network, and latency.
5. Run `EXPLAIN (ANALYZE, BUFFERS)` on representative filter values in a test PostgreSQL environment; compare estimated rows, actual rows, and index usage.
6. Repeat at 1, 10, and 50 concurrent clients using a suitable load generator. Watch p95/p99, DB CPU, pool waits, timeouts, and error rates.
7. Build a `JOIN` scenario with high child fan-out to inspect row multiplication. Compare the `JOIN` query against an app-issued N+1 loop.
8. Benchmark a batch `INSERT` at two batch sizes, including `commit()` and rollback upon a constraint failure. Keep DB state controlled across rounds.
9. Switch a dataset from **uniform** to **skewed** while keeping total row count equal. Observe how the hot key's query plan and latency change, and explain why row count alone is insufficient.
10. Write a report documenting methodology, environment, percentiles, error rates, plans/metrics, changed variables, and aspects not covered by the benchmark.

## 16. Key Takeaways

- **Mocks and tiny databases prove logic within their scope, not production performance.**
- **Representative data spans size, distribution, skew, column correlations, fan-out, row width, indexes, and updates**, not just total row count.
- **Use the right engine/driver/pool and realistic workloads** to evaluate query plans, I/O, transactions, concurrency, and JDBC latency.
- **Measure the entire lifecycle:** `getConnection()`, prepare/bind, `executeQuery()`, `ResultSet` consumption, commit if any, and cleanup. `executeQuery()` time is not user-perceived query time.
- **Warm up, measure repeatedly, report p50/p95/p99 and error rates**—never extrapolate SLAs from a single run or fast mock.
- **Combine Java timings with DB execution plans and metrics**; never draw conclusions from only one side.
- **Protect test-data privacy and reproducibility:** use synthetic or properly anonymized data, keeping schema, seeds, configuration, and scenarios fixed.
- **An improvement is worthwhile when it helps real workloads without causing major regressions** in other cases or under concurrent load.
