# Load Testing with Representative Data and Access Distributions

A SQL query finishing in 4 ms on a developer laptop does not mean a Java API will respond fast under thousands of requests, multiple tenants, contending writes, and data larger than buffer caches. Conversely, a benchmark seeding millions of synthetic rows yet hitting keys uniformly at random can produce wildly optimistic or pessimistic results compared to real traffic.

**Load testing is meaningful only when data, access patterns, concurrency, and operating conditions are representative enough for the decision at hand.** Rather than asking only "how many queries/second can the DB run?", ask "given realistic customer skew, tables, and transactions, how many *correct* requests can the system satisfy within acceptable p95/p99 latency and error budgets?"

Within the **Performance** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson connects schemas, indexes, queries, transactions, connection pools, concurrency control, and Java persistence tuning. We design a workload with explicit read/write mixes, *hot keys*, tenant skew, and arrival patterns; seed test data; instrument across layers; analyze results; and avoid mistakes that render benchmarks meaningless.

## 1. What Does "Representative" Actually Represent?

The system under test is **an application executing business use cases**, not an isolated SQL snippet. Representativeness spans at least five dimensions:

1. **Data:** row counts, row sizes, tenant counts, data age, NULL ratios, status skew, duplicate frequencies, indexes, and how much fits in RAM.
2. **Access:** endpoint ratios, queried parameters, tenant/key skew, range scans vs. point lookups, first-page vs. deep-page reads.
3. **Timing:** steady vs. bursty traffic, peak hours, short spikes, warm-up state, retries, and co-scheduled background jobs.
4. **Concurrency:** clients, transactions, transaction durations, single-row contention, connection pools, retries, timeouts, and isolation levels.
5. **Infrastructure:** CPU, RAM, IOPS, network, DB version/config, pools, caches, replicas/replication, WAL/checkpoints, GC, and load-generator capacity.

If the goal is improving an order-search endpoint, prioritize that endpoint's skew and metrics. If the goal is assessing **overall platform capacity**, include state-mutating commands, background jobs, replication lag, and multi-use-case resource contention.

| Benchmark | What it measures | What you must not infer |
| --- | --- | --- |
| Single SQL `EXPLAIN (ANALYZE, BUFFERS)` | One execution plan and timing under specific conditions | API p99, peak capacity, pool acquire wait, or burst behavior |
| Java mapping microbenchmark | Isolated mapping/code cost | DB capacity or end-to-end latency |
| DB-only load test | Query/transaction capacity under a synthetic mix | HTTP, auth, serialization, and client network overhead |
| API end-to-end load test | User-facing behavior across app, pools, network, and DB | Exact internal DB bottlenecks without internal traces/metrics |
| Multi-hour soak test | Leak accumulation, memory, bloat, WAL, GC, long-term drift | Short peak capacity unless bursts/stress are included |

Pick the test to match the question. A headline "100,000 ops/second" means nothing without knowing whether an operation was a cached `SELECT` or a multi-`UPDATE` committed transaction.

## 2. From Live Telemetry to a Workload Model

Suppose a Java service manages multi-tenant orders. The numbers below are **illustrative test scenarios only**, not measurements from any specific production app:

| Parameter | Illustrative test scenario |
| --- | --- |
| Scale | 1 million orders, 1,000 tenants, trailing 90 days of data |
| Request skew | 70% from 10 "hot" tenants; 30% across remaining 990 tenants |
| Operation mix | 70% order lists, 20% detail lookups, 10% updates |
| Data distribution | 65% `PAID`, 25% `PENDING`, 10% `CANCELLED` |
| Page depth | Mostly page 1; separate scenario required for deep pages |
| Expected latency | Define SLOs from HTTP ingress to response, never infer from SQL duration |
| Background load | Ingestion, cleanup, checkpoints/vacuum, and replicas if production uses them |

This starts as a **workload hypothesis**. Before treating it as representative, validate against production telemetry:

- Measure per-endpoint traffic ratios across off-peak, peak, and campaign windows.
- Capture tenant distributions by **requests, rows, bytes, and write counts**—all four can skew differently.
- Inspect query fingerprints/shapes from aggregated DB metrics or logs, not merely HTTP URLs.
- Separate cache hits from actual DB reads; cache hit rates shift by tenant and time.
- Measure returned rows, page depth, rows modified per transaction, and optimistic conflict/deadlock rates.
- Check NULL distributions, long strings, duplicate counts, and predicate selectivity.

**Never copy raw production data containing sensitive information straight into test environments.** Anonymize, aggregate, or synthesize data matching statistical properties per security policy. Even replacing emails while leaving rare values or joinable IDs intact can leak PII; audit privacy before exporting data.

### Distinguishing Data Distribution from Request Distribution

One tenant might own 20% of stored orders yet emit 1% of requests, while another owns 1% of rows yet drives 35% of requests. If a generator assumes **access probability scales with row count**, tests miss small-data hot tenants that cause heavy contention. Model the two distributions separately:

```text
             Storage distribution           Access distribution
             --------------------           -------------------
Tenant A     20% of rows                     1% of requests
Tenant B      1% of rows                    35% of requests
Others       79% of rows                    64% of requests

Storage governs table/index/cache sizing.
Access governs hot rows, locks, CPU, and active I/O load.
```

Access often resembles Zipf/Pareto distributions where a tiny key group draws most hits. You do not need to force real data onto a closed-form curve if empirical histograms work; the crucial requirement is **preserving skew** rather than sampling parameters uniformly.

## 3. Preparing Realistic Data Structure and Statistics

The following PostgreSQL test schema belongs **in an isolated test database**. Never run benchmark data generation, deletes, or updates against production:

```sql
CREATE TABLE bench_orders (
    order_id     BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX bench_orders_tenant_recent
ON bench_orders (tenant_id, status, created_at DESC, order_id DESC);
```

Generating **1 million intentionally skewed synthetic rows**:

```sql
-- Run only in a dedicated benchmark database.
-- setseed gives random() a repeatable starting sequence within one session,
-- though exact results across environments are not guaranteed.
SELECT setseed(0.42);

WITH generated AS (
    SELECT g AS order_id,
           random() AS status_draw,
           random() AS age_draw
    FROM generate_series(1, 1000000) AS g
)
INSERT INTO bench_orders (
    order_id, tenant_id, status, total_amount, created_at, version)
SELECT order_id,
       CASE
           WHEN order_id % 10 < 7
               THEN 1 + ((order_id / 10) % 10)
           ELSE 11 + ((order_id / 10) % 990)
       END AS tenant_id,
       CASE
           WHEN status_draw < 0.65 THEN 'PAID'
           WHEN status_draw < 0.90 THEN 'PENDING'
           ELSE 'CANCELLED'
       END AS status,
       round((10 + (order_id % 100000) * 0.01)::numeric, 2),
       CURRENT_TIMESTAMP
           - ((age_draw * 90 * 24 * 3600)::int * INTERVAL '1 second'),
       0
FROM generated;

ANALYZE bench_orders;
```

The `CASE` routes roughly 70% of rows to the first 10 tenants and 30% to the rest. Random draws assign statuses and ages; **this remains synthetic data**: amounts and timestamps correlate artificially with `order_id`/generation, lacking wide payloads, refunds, returns, or seasonality. Never assume it mirrors a full production app on its own.

Verify generated distributions before running tests:

```sql
SELECT COUNT(*) AS orders_count,
       COUNT(DISTINCT tenant_id) AS tenant_count,
       MIN(created_at) AS oldest_order,
       MAX(created_at) AS newest_order
FROM bench_orders;

SELECT status, COUNT(*)
FROM bench_orders
GROUP BY status ORDER BY status;

SELECT tenant_id, COUNT(*) AS orders_count
FROM bench_orders
GROUP BY tenant_id
ORDER BY orders_count DESC
LIMIT 20;
```

Production-fidelity tests often require **multiple tables and foreign-key interactions**: `orders`, `order_items`, `payments`, `shipments`, and `outbox_events`. Multi-table transactions and WAL load cannot be modeled faithfully by a single `UPDATE version = version + 1`. At scale, also preserve wide-row ratios, nullable columns, rare values, delete/update churn, and table/index bloat.

**Always refresh statistics after bulk loads** (`ANALYZE` or autovacuum/autoanalyze in PostgreSQL); without representative planner stats, a benchmark may just measure bad plans from stale test setup rather than the architecture under test.

## 4. Query Shapes and Read/Write Ratios

A useful workload comprises meaningful **business operations**, e.g.:

| Operation | Example share | Core SQL/transaction | What to simulate |
| --- | ---: | --- | --- |
| `listRecentPaid(tenantId)` | 70% | Filter + sort + limit | Hot/cold tenants, returned rows, first-page & cache effects |
| `getOrder(tenantId, orderId)` | 20% | Key lookup | Hit/miss ratios, tenant scoping, index lookup |
| `updateOrder(...)` | 10% | Conditional UPDATE or transaction | Hot rows, locks, optimistic conflicts, WAL/commit |

Example list SQL:

```sql
SELECT order_id, created_at, total_amount, version
FROM bench_orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Detail lookup:

```sql
SELECT order_id, status, total_amount, version
FROM bench_orders
WHERE order_id = ? AND tenant_id = ?;
```

Minimal synthetic write command to measure **write and lock cost**:

```sql
-- For resettable test datasets only.
UPDATE bench_orders
SET version = version + 1
WHERE order_id = ? AND tenant_id = ?;
```

That `UPDATE` **does not represent real business transactions** and **is not idempotent**; it merely generates simple write load. For capacity evaluations, substitute real business commands: status/version checks, multi-table transactional writes, outbox inserts, proper commits/rollbacks, and explicit conflict accounting.

**Never equate "90% of queries are SELECT" with "90% of cost is reads."** One write can trigger multiple index updates, WAL writes, locks, and replication sync; one `SELECT` can scan millions of rows. Measure each category individually and mixed together to see cross-effects.

### Same Query Shape, Different Parameters

In `WHERE tenant_id = ?`, a giant tenant may match thousands of rows before `LIMIT`, while a small tenant has only a few. Deep pages or rare `status` filters can switch plans entirely. Sample bind parameters by **selectivity distribution**, not uniform random `order_id`s alone.

In PostgreSQL, prepared statements switch between **custom plans** and **generic plans** per engine rules. An `EXPLAIN` with literals may not match the plan JDBC actually runs. When comparing before/after changes, record driver binding behavior, server-side prepare settings, statistics, and parameter distributions.

## 5. Access Skew, Hot Keys, and Lock Contention

If twenty threads update the exact same row, the DB serializes locks and version updates; throughput stops scaling linearly with threads. If they update twenty independent rows, behavior looks completely different.

```text
Workload A — uniform spread:
  T1 -> row 1     T2 -> row 2     T3 -> row 3
  Little lock contention (though still shares I/O)

Workload B — hot key:
  T1 -> row 42 <- T2
            ^      ^
            T3     T4
  Transactions must serialize writes on the same row
```

Run at least three access scenarios:

1. **Uniform/control:** evenly spread parameters to measure a low-contention baseline.
2. **Observed skew:** mirrors production tenant/key histograms; primary decision-making baseline.
3. **Hotspot stress:** amplified skew targeting a small key group to measure headroom and graceful degradation.

Separately record **conflict rates, lock waits, deadlocks, retry counts, and transaction durations**. A deadlock retry normally replays **the entire transaction**, never just the final SQL call. Unbounded retries or non-idempotent code corrupt both benchmarks and correctness.

## 6. Load Generation: Closed-Loop vs. Open-Loop Models

These two load patterns are not interchangeable:

**Closed-loop (fixed client count):** each virtual user sends a request, awaits the response, optionally pauses for *think time*, and then sends the next. If the server slows down, the request rate automatically drops. This reflects certain human browsing patterns and suits fixed-concurrency tests.

**Open-loop (fixed/scheduled arrival rate):** the generator dispatches requests on a target arrival schedule independent of server response time. When the server slows down, in-flight queues grow. This models external arrivals, queues, and traffic bursts.

```text
Closed-loop:
client -> request -> await response -> think time -> next request
                     |
               slow server -> actual send rate drops

Open-loop:
clock  -> req 1
       -> req 2 -> arrives even if req 1 hasn't finished
       -> req 3
                     |
               slow server -> queue/backlog grows
```

A classic blunder is running a 20-thread closed-loop test, seeing steady p99, and claiming the system handles 2,000 req/s. **Concurrency is not arrival rate.** Measure actual sent rates, completed throughput, and wait times; Little's Law in steady state gives:

\[
L \approx \lambda \times W
\]

where `L` is average requests in the system, `λ` is completed throughput (requests/s), and `W` is average residence time. This links **averages in steady state**—never compute p99 from thread counts, nor apply it when arrival rates grow unbounded backlogs.

### Coordinated Omission

A generator that issues a new request **only after the prior one finishes** skips requests that *would have arrived* while the server stalled. Latency histograms look **artificially good** because scheduled wait times were omitted.

For open-loop workloads, measure latency from **scheduled arrival time** or use load tools supporting coordinated-omission correction. If the generator itself falls behind schedule, log *missed/late starts* rather than quietly throttling down and reporting green numbers.

## 7. Java/JDBC: A Purpose-Built Minimal Load Probe

The following is a **closed-loop harness** using `ExecutorService`, with each worker borrowing a connection per operation. It uses section 3's dataset to demonstrate mixing the three operations, sampling hot tenants, measuring end-to-end **JDBC-layer** latency, counting errors, and cleaning up resources.

It **does not replace production load tools**: it omits arrival schedules, streaming histograms, HTTP overhead, think time, separate warmup, TLS, distributed generators, and coordinated-omission protection. Data sizes and `UPDATE`s target a resettable benchmark DB—**never run against production**.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.SplittableRandom;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

public final class JdbcWorkloadProbe {
    private static final long ROW_COUNT = 1_000_000L;

    public record Summary(
            long attempted, long errors, double elapsedSeconds,
            double requestsPerSecond, double p50Ms, double p95Ms,
            double p99Ms) {}

    public static Summary run(DataSource dataSource, int workers,
                              int operationsPerWorker) throws Exception {
        if (workers <= 0 || operationsPerWorker <= 0) {
            throw new IllegalArgumentException("workers/operations must be > 0");
        }

        ExecutorService executor = Executors.newFixedThreadPool(workers);
        CountDownLatch startGate = new CountDownLatch(1);
        LongAdder attempts = new LongAdder();
        LongAdder errors = new LongAdder();
        ConcurrentLinkedQueue<Long> samplesNs =
                new ConcurrentLinkedQueue<>();
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int workerId = 0; workerId < workers; workerId++) {
                final int id = workerId;
                tasks.add(executor.submit(() -> {
                    SplittableRandom random =
                            new SplittableRandom(1000L + id);
                    startGate.await();
                    for (int n = 0; n < operationsPerWorker; n++) {
                        long orderId = chooseOrderId(random);
                        long tenantId = tenantForOrder(orderId);
                        double op = random.nextDouble();
                        long started = System.nanoTime();
                        attempts.increment();
                        try {
                            if (op < 0.70) {
                                listRecentPaid(dataSource, tenantId);
                            } else if (op < 0.90) {
                                readOne(dataSource, tenantId, orderId);
                            } else {
                                touchVersion(dataSource, tenantId, orderId);
                            }
                        } catch (SQLException failure) {
                            errors.increment();
                            // No auto-retry: retry policy belongs to workload definition.
                        } finally {
                            samplesNs.add(System.nanoTime() - started);
                        }
                    }
                    return null;
                }));
            }

            long startNs = System.nanoTime();
            startGate.countDown();
            for (Future<?> task : tasks) {
                task.get(); // Surface any worker exceptions.
            }
            long elapsedNs = System.nanoTime() - startNs;

            List<Long> latencies = new ArrayList<>(samplesNs);
            Collections.sort(latencies);
            double seconds = elapsedNs / 1_000_000_000.0;
            return new Summary(
                    attempts.sum(), errors.sum(), seconds,
                    attempts.sum() / seconds,
                    percentileMs(latencies, 0.50),
                    percentileMs(latencies, 0.95),
                    percentileMs(latencies, 0.99));
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    private static long chooseOrderId(SplittableRandom random) {
        // Matches bucket formula used when generating section 3 dataset.
        // 70% of requests target hot tenant group.
        boolean hot = random.nextDouble() < 0.70;
        long orderId;
        do {
            orderId = random.nextLong(1L, ROW_COUNT + 1);
        } while ((orderId % 10 < 7) != hot);
        return orderId;
    }

    private static long tenantForOrder(long orderId) {
        return orderId % 10 < 7
                ? 1 + ((orderId / 10) % 10)
                : 11 + ((orderId / 10) % 990);
    }

    private static void listRecentPaid(DataSource dataSource, long tenantId)
            throws SQLException {
        String sql = """
            SELECT order_id, created_at, total_amount, version
            FROM bench_orders
            WHERE tenant_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, order_id DESC LIMIT 50
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, tenantId);
            ps.setQueryTimeout(3);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    // Must consume results: never time only executeQuery().
                    rs.getLong("order_id");
                    rs.getBigDecimal("total_amount");
                    rs.getLong("version");
                }
            }
        }
    }

    private static void readOne(
            DataSource dataSource, long tenantId, long orderId)
            throws SQLException {
        String sql = """
            SELECT order_id, status, total_amount, version
            FROM bench_orders WHERE order_id = ? AND tenant_id = ?
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setLong(2, tenantId);
            ps.setQueryTimeout(3);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing expected row in test data");
                }
                rs.getString("status");
                rs.getBigDecimal("total_amount");
            }
        }
    }

    private static void touchVersion(
            DataSource dataSource, long tenantId, long orderId)
            throws SQLException {
        String sql = """
            UPDATE bench_orders
            SET version = version + 1
            WHERE order_id = ? AND tenant_id = ?
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setLong(2, tenantId);
            ps.setQueryTimeout(3);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("UPDATE missed test row");
            }
        }
    }

    private static double percentileMs(List<Long> sorted, double fraction) {
        if (sorted.isEmpty()) return Double.NaN;
        int index = Math.max(0,
                (int) Math.ceil(fraction * sorted.size()) - 1);
        return sorted.get(index) / 1_000_000.0;
    }
}
```

Sample invocation after initializing a pooled test `DataSource`:

```java
// Measure after a separate warmup step, on a seeded database.
var result = JdbcWorkloadProbe.run(dataSource, 16, 2500);
System.out.printf(
    "attempted=%d errors=%d rps=%.1f p50=%.1fms p95=%.1fms p99=%.1fms%n",
    result.attempted(), result.errors(), result.requestsPerSecond(),
    result.p50Ms(), result.p95Ms(), result.p99Ms());
```

### Mandatory Caveats to Include in Any Report

- This is **closed-loop**: each worker waits for its prior operation before starting the next. Raising `workers` is not setting an independent arrival rate.
- `attempted / elapsedSeconds` reports **attempted throughput**, including errors; to report **goodput**, isolate `success = attempted - errors` and validate business correctness. A `SELECT` returning HTTP 200 with stale/wrong rows is not a success.
- Latency spans from before `getConnection()` until read/write completion, covering **pool waits and JDBC time**, yet **excluding** HTTP, request deserialization, response serialization, generator network hops, and external side effects.
- All samples stay in RAM and sort post-run, suiting only bounded runs. Multi-million-request runs need streaming histograms/dedicated tools to avoid heap pressure inside the load generator.
- `touchVersion()` is a synthetic write lacking business checks for a **resettable test DB**. It omits full transactional complexity and alters caches/distributions during runs.
- The generator couples access and storage distributions via `order_id` so the example stays reproducible. More realistic workloads calibrate both distributions independently from aggregated telemetry.
- Always report error/timeout rates—never discard slow samples or compute percentiles solely over successes. When pools or DBs saturate, errors rise while successful-only p99 can look falsely calm.

## 8. Designing Test Phases and Load Curves

A single 30-second run at 16 threads proves little. Map **the SLO boundary, saturation knee, and recovery behavior**.

| Phase | Execution | Purpose |
| --- | --- | --- |
| Preparation | Build schema/data/indexes, update stats, verify ratios and skew | Avoid invalid tests from flawed seeding |
| Warmup | Run moderate traffic and discard warmup metrics from main results | Stabilize JIT, pools, caches, and query plans |
| Baseline | Run current normal load with realistic skew | Comparison anchor after changes |
| Step/ramp | Increase arrival rate or concurrency in steps, holding each step steady | Locate p95/p99 knees, error onset, and saturation |
| Burst | Spike load sharply in short bursts | Measure backlogs, pool waits, and recovery |
| Soak | Sustain target load for hours | Catch bloat, memory leaks, log growth, GC, and slow drift |
| Recovery | Drop load and watch backlog drain; optionally test failover | Measure recovery from overload or failures |

When comparing index A vs. B, hold **workload, data scale, infrastructure, and state controlled**; repeat runs and report variance. Never compare a cold-cache baseline against a warm-cache run and declare an index 2x faster.

### Both Warm and Cold Caches Matter

- **Warm cache:** index/data pages sit in RAM; reflects steady state when working sets fit memory and repeat.
- **Cold/recovery cache:** pages are uncached; reflects startups, failovers, or shifting working sets, driving sharp disk I/O and latency increases.

Never flush OS caches on shared machines or disrupt other workloads to "force a cold test." Use isolated environments, controlled restarts, or operator-approved methods. Report actual cache states rather than claiming "cold" casually.

## 9. Capturing Proper Metrics Across Java and Database

High API p99 can stem from pool waits, DB locks, network, GC, or SQL scans. Instrument across layers to isolate the cause.

| Layer | Metrics to collect | Questions |
| --- | --- | --- |
| Load generator | Requests scheduled/sent/completed, late starts, client errors, CPU | Did the tool sustain the target schedule? |
| HTTP/API | End-to-end p50/p95/p99, goodput, timeouts, status codes | What did users actually experience? |
| Java runtime | CPU, heap, GC pauses, thread counts, queue depth | Did bottlenecks occur before reaching the DB? |
| Connection pool | Active/idle/pending, acquire time, usage time | Are requests queuing on the pool or holding connections too long? |
| JDBC/ORM | SQL count, query duration, N+1, flush/commit time | How many SQL calls and round trips per use case? |
| DB execution | Plans, rows scanned/returned, buffers, temp files, I/O | How are queries using indexes, scans, and sorts? |
| Concurrency | Lock waits, deadlocks, retries, transaction duration | Are hotspots or long transactions stalling work? |
| Durability/replication | WAL rate, checkpoints, replication lag, disk free | Does write load endanger logs or replicas? |

**p95 and p99 are not averages.** Across 10,000 requests, p99 marks roughly the threshold not exceeded by ~99% of samples (per the chosen percentile rule)—it never implies the slowest 1% "doesn't matter." Report timeouts separately so they aren't quietly dropped from success histograms.

Analyzing queries with PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount, version
FROM bench_orders
WHERE tenant_id = 123 AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the SQL statement; this `SELECT` suits test environments. On `UPDATE`/`DELETE`, `EXPLAIN ANALYZE` alters data—never run directly on production without safeguards. For multi-tenant skew, sample **representative** hot and cold parameters rather than one flattering tenant.

Inspect scan types, filters, estimated vs. actual rows, sort methods, temp files, buffer hits/reads, and `track_io_timing` if enabled. A new index may speed a hot tenant's reads while slowing writes; evaluate **the entire system** rather than one `SELECT` time post-index.

## 10. Interpreting Results and Deciding Whether Optimization Succeeded

There is no "good RPS" divorced from requirements. Define **SLOs and pass/fail gates upfront**, e.g. (hypothetical):

```text
Target load: 300 arrival requests/second sustained for 20 minutes
Requirements:
  - infra error rate < 0.1%
  - end-to-end p95 < 180 ms
  - end-to-end p99 < 400 ms
  - zero order invariant violations
  - replica lag and pool waits within defined operational bounds
```

These numbers illustrate gate-setting only, never universal Java or PostgreSQL targets.

A reporting table must **never substitute placeholder guesses for real results**:

| Metric | Baseline | Post-change | Source |
| --- | --- | --- | --- |
| Scenario and data version | Record version tag | Keep identical or note diff | Environment manifest |
| Arrival rate / sent / completed | Measured | Measured | Load generator |
| Goodput and errors/timeouts | Measured | Measured | Client/server traces |
| API p50/p95/p99 | Measured | Measured | Histograms/metrics |
| Pool acquire p95/p99 | Measured | Measured | Pool metrics |
| DB CPU/I/O, lock waits | Measured | Measured | DB monitoring |
| WAL rate / replica lag | Measured | Measured | DB/replication |
| Invariant violations | Count + evidence | Count + evidence | Data integrity checks |

Evaluate results in order:

1. **Was the test valid?** Did the generator hold schedule without client errors, did data match skew, and did the app complete real work?
2. **Did SLOs hold at target load?** Evaluate p95/p99, errors, goodput, and backlogs *together*.
3. **Where did the system bottleneck?** Pools, SQL, locks, disk, WAL, CPU, GC, network, or external dependencies?
4. **Did the change introduce trade-offs?** Faster SELECTs vs. slower UPDATEs from an index, better p50 with persistent p99 timeouts, higher batch throughput at the cost of longer transactions?
5. **Are results reproducible?** Do repeated runs under the same manifest show consistent trends?

Before claiming success, verify **correctness**: non-negative counts where invariants demand, zero duplicate bookings, zero lost outbox events, exact affected rows, and intact idempotency. Fast throughput over corrupted data fails requirements.

## 11. Mistakes That Render Benchmarks Meaningless

| Mistake | Why it misleads | Fix |
| --- | --- | --- |
| 100 rows instead of millions | Everything stays cached; planner picks toy plans | Seed realistic row counts, sizes, and stats |
| Every tenant identical | Misses hot tenants, skew, and contention | Preserve real tenant/key/query histograms |
| Every request runs `SELECT 1` | Misses joins, sorts, transactions, and WAL | Simulate real use cases and operations |
| Reading only page 1 | Misses deep paging, rare filters, and reports | Sample across page depths, predicates, row counts |
| No background jobs | Ignores I/O, lock, vacuum, and log competition | Run essential background tasks alongside load |
| No warmup or mixing cold vs. warm | JIT/caches/plans shift mid-run | Define warmup/cache states and repeat runs |
| Only scaling threads | Leaves arrival rates and backlogs uncontrolled | Use open-loop when testing arrival rates |
| Counting attempts as successes | Hides timeouts and data corruption | Separate sent/completed/goodput/errors/correctness |
| Measuring averages only | Hides tail latencies and timeouts | Track p95/p99, histograms, and error rates |
| Generator hits 100% CPU | Measures generator bottleneck, not server | Monitor generator resources and scale out |
| Using unprotected production data | Violates privacy and security | Use properly anonymized/synthetic datasets |
| Running `UPDATE` benchmarks on prod | Corrupts real data and takes real locks | Test only in isolated, resettable environments |

## 12. Practice Exercises

### Exercise 1: Uniform Data vs. Skewed Traffic

A test suite seeds 1,000 tenants with 1,000 orders each and picks tenants uniformly (0.1% each). In reality, 5 tenants generate 80% of requests. What risks does the test miss?

**Answer:** misses hot tenants/keys, cache and lock contention, skewed resource usage across tenants, and planner choices triggered on high-volume tenants. Model **storage** and **access** distributions separately from live telemetry.

### Exercise 2: Better p99, Higher Error Rate

Before: success p99 = 300 ms, errors = 0.1%. After: success p99 = 150 ms, errors = 8%. Is the system faster?

**Answer:** no. Slow requests likely timed out and dropped out of success histograms. Report sent/completed/goodput, errors, timeouts, and latencies across all requests per policy; blowing the error budget fails the change.

### Exercise 3: Concurrency Is Not RPS

A 10-worker script sends SQL and waits for each response before sending the next. When the DB slows down, RPS halves. Does this prove the system handles the initial arrival rate?

**Answer:** no. Closed-loop senders naturally slow down when the server stalls. For fixed arrival rates, run open-loop tests, track backlogs/late starts, and guard against coordinated omission.

### Exercise 4: Picking What to Optimize

API p99 spikes at peak hours. SQL p95 is only 8 ms, while pool pending climbs and connection acquire p99 hits 900 ms. Should you start by adding indexes?

**Answer:** not enough evidence yet. Investigate why connections stay held (HTTP inside transactions, ORM lazy loads, connection leaks, long transactions) and check pool/DB sizing. Indexes help only when query plans are the measured bottleneck.

### Exercise 5: Benchmarking `UPDATE` Without Business Checks

In production, reservations use a transaction reading stock, conditionally decrementing, and inserting a booking + outbox record. A benchmark runs only `UPDATE version=version+1` and reports great throughput. Can you size production DB hardware from that?

**Answer:** not directly. The toy workload skips multiple SQL calls, index updates, transaction boundaries, WAL/commits, locks, and correctness checks. Model the full equivalent transaction, verify invariants, and include realistic retries and contention.

### Pre-Publication Benchmark Checklist

- Documented **benchmark question**, workload, SLOs, configs, and measurement scope?
- Do data volumes, row sizes, tenants, skew, history, NULLs, and relationships match?
- Do **traffic and parameter distributions** reflect hot keys, filters, page depths, read/write mixes, and background jobs?
- Separated closed-loop from open-loop, controlling rates, think time, concurrency, and coordinated omission?
- Warmed up, controlled cache states, verified generator headroom, repeated runs, and archived environment manifests?
- Measured p50/p95/p99, goodput, errors, backlogs, pool waits, SQL plans, lock waits, WAL, and replica lag?
- Verified correctness, transaction/idempotency behavior, data privacy, and clean resets between runs?
- Grounded conclusions in SLO-compliant loads and trade-offs rather than one flashy RPS number?

**Conclusion:** Credible persistence benchmarking starts not with load-generator scripts, but with **representative data and access models**. Preserve tenant/key skew, read–write ratios, transactions, concurrency, cache states, and infrastructure limits; then measure tail latency, goodput, errors, and business correctness together. Only when test conditions and measurements are documented, verified, and repeatable do results justify adding indexes, rewriting queries, resizing pools, changing transaction boundaries, or scaling databases.
