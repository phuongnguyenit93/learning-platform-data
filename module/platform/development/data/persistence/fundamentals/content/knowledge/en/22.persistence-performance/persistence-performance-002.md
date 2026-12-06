# Distinguishing CPU, Memory, I/O, Network, and Lock-Wait Bottlenecks

A Java API fetching an order list suddenly jumps in response time from 80 ms to 2 seconds. The development team sees SQL "running slow" and considers enlarging the connection pool, adding indexes, or upgrading the database server. Yet if the real cause is 30 requests waiting on **row locks**, enlarging the pool may simply pit more transactions against one another. If the cause is **100 small SQL statements** from ORM N+1, adding an index does not eliminate network round trips. If the database is reading too many pages from disk, increasing JVM heap does nothing.

A **performance bottleneck** is the resource, queue, or piece of work currently limiting throughput or inflating latency under a given load condition. In persistence, at least five categories must be distinguished: **CPU, memory, storage I/O, network, and lock waits**. Another frequently misdiagnosed wait source is **waiting to borrow a connection from the pool**.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners apply measurement thinking to Java/JDBC/ORM and PostgreSQL: breaking down durations, reading evidence from query plans and wait events, separating concurrency from actual work, and selecting one verifiable optimization without compromising transactional correctness or data durability.

## 1. Distinguishing "Running Slow" from What Causes Slowness

A request taking 2 seconds **does not mean CPU worked for 2 seconds**. It may spend most of that time:

- Waiting for a runnable Java thread or waiting on the garbage collector.
- Waiting for a connection in the pool.
- Sending a query over the network and waiting for a response.
- Waiting for the database to fetch data from memory or disk.
- Waiting for another transaction to release a lock.
- Reading rows over the network and converting them into Java objects.
- Issuing many small sequential queries.

Three concepts must be kept distinct:

| Concept | Question | Example |
| --- | --- | --- |
| **Latency** | How long does one operation take end-to-end? | API p95 = 1.8 s |
| **Throughput** | How many operations complete per unit of time? | 350 requests/second |
| **Resource utilization / waiting** | Which resource is busy, and who is waiting on whom? | DB CPU 35%, 80 sessions waiting on row lock |

High latency with low CPU is **not a contradiction**: requests may sit in pool queues, wait on locks, wait on network, or wait on I/O. Conversely, high CPU alone does not prove CPU is the sole cause; a system can simultaneously exhibit high CPU and deep lock queues.

A bottleneck is **workload-dependent**. Query A can be CPU-bound while data fits in RAM, yet become I/O-bound once the working set outgrows cache capacity. Multiple causes can also chain together: slow CPU stretches transactions, which in turn makes other requests wait longer on locks.

## 2. Decomposing the Path of a Persistence Request

For a Java API using JDBC, a baseline diagnostic picture looks like this:

~~~mermaid
flowchart LR
    A[HTTP Request] --> B[Java worker / thread]
    B --> C[Wait for connection acquire]
    C --> D[JDBC driver + network]
    D --> E[DB: parse / plan / execute]
    E --> F[CPU / buffer / disk I-O / locks]
    F --> G[DB returns rows]
    G --> H[Network transfer + JDBC fetch]
    H --> I[Java map DTO / serialize JSON]
    I --> J[HTTP Response]
~~~

To pinpoint the bottleneck, measure meaningful segments:

| Segment | Useful clock/metric | If high, check |
| --- | --- | --- |
| Pre-query processing | API trace span, Java CPU/GC | Computation, serialization, contention, thread starvation |
| **Connection acquisition** | Pool acquisition/await time | Pool exhaustion, connection leaks, long-held transactions |
| **Statement execution** | Driver timing + DB query statistics | SQL plan, wait events, I/O, CPU, locks |
| **ResultSet traversal** | Row count, data bytes, fetch duration | Too many rows, network, fetch size, mapping |
| **Transaction close** | Commit duration, lock hold time | WAL/fsync, replication, contention, network |
| Post-query processing | Java CPU/allocation, JSON size | Mapping, object allocation, serialization |

**Never mechanically sum** metrics collected from different systems with different clocks/measurement points and expect the totals to match exactly. For instance, JDBC `executeQuery()` time may cover only receiving the initial batch of results, while subsequent row fetches happen inside `ResultSet.next()` depending on the driver. Database-reported execution time also does not necessarily include Java-side pool waiting or HTTP response serialization.

### Distinguishing Three Common Queues

~~~text
Java request queue -> connection pool queue -> DB lock/I-O/CPU queues
~~~

A request can wait 700 ms in the pool **before** the database ever sees the SQL statement. Seeing on the DB that a query finished in 20 ms does not mean the user waited only 20 ms. Conversely, a 2 ms pool acquisition with a 1 s SQL span does not reveal whether the DB spent that time on CPU or waiting on a lock.

## 3. Diagnostic Workflow: Measure First, Hypothesize Second

A repeatable practical workflow:

1. **Define the symptom:** which endpoint is slow, since when, for which tenant/data size, and how did p50/p95/p99 change?
2. **Pin load conditions:** requests/second, concurrent requests, query types, payload sizes, and read/write ratio.
3. **Break down latency:** measure pool wait, JDBC execute/fetch, transaction duration, Java CPU/GC, and DB-observed SQL time.
4. **Measure suspected areas:** process CPU, GC, heap/RSS, DB wait events, disk latency, network RTT/throughput, and lock blockers.
5. **Formulate a testable hypothesis:** "80% of p99 is due to lock waits among transactions updating the same row."
6. **Apply one controlled change:** shorten transaction duration, fix the query, improve index selectivity, or bound concurrency.
7. **Re-compare under the same conditions:** latency, throughput, CPU, lock waits, query plan, error rate, and business correctness.

Example of a testable hypothesis:

> "The API is slow because an index is missing on `tenant_id` and `created_at`; adding a suitable index will make the query read fewer buffers, reduce DB time, and lower API p95 at the same load."

This is a **hypothesis**, not a conclusion. If `EXPLAIN` shows the query takes only 5 ms while requests wait 900 ms in the pool, a new index is unlikely to resolve the bottleneck.

Never optimize without a baseline. "Feeling faster" on a developer laptop is not sufficient for production decisions.

## 4. CPU Bottlenecks: Compute Work Rather Than Waiting

**CPU-bound** means substantial time goes to computation on the CPU. In persistence, both the **JVM** and the **database process** can become CPU-bound.

Java-side examples:

- Mapping millions of rows into objects, type conversions, or expensive calculations inside `ResultSet.next()`.
- Serializing huge JSON payloads, compressing data, encrypting, or evaluating complex regexes.
- ORM creating excessive entities and dirty-checking a large persistence context.
- Garbage collection and allocation pressure driving up CPU.

Database-side examples:

- JOINs, sorts, and aggregations over large row counts.
- Compute-heavy predicates/expressions, heavy string/JSON comparisons.
- Queries scanning large numbers of records in memory even without heavy disk reads.
- Many small concurrent queries creating parse/plan/execute overhead.

| Signal | Cautious interpretation |
| --- | --- |
| Java process CPU consistently high, Java threads RUNNABLE and burning CPU | JVM-side processing may be the bottleneck |
| Database CPU consistently high, many active queries not mostly waiting on locks/I/O | Engine may be doing too much computation |
| p95 jumps sharply once request concurrency passes a threshold | CPU queuing or contention may be building up |
| DB `shared_blks_hit` large and `shared_blks_read` small in plan | Heavy shared-buffer access; can still be CPU-expensive |
| Changing query to read fewer rows cuts CPU and latency | Evidence supporting excessive data processing hypothesis |

**Do not equate `RUNNABLE` with actually consuming CPU**: a Java thread state can encompass OS/native I/O waits depending on context. To confirm CPU usage, use CPU profiling or sampling; a thread dump is only a snapshot.

### Example of a CPU-Heavy Query Despite Data Living in RAM

~~~sql
SELECT customer_id, COUNT(*), SUM(total_amount)
FROM orders
WHERE created_at >= :fromTime
GROUP BY customer_id
ORDER BY SUM(total_amount) DESC
LIMIT 100;
~~~

If the query processes tens of millions of rows, sorting and hash aggregation can still burn heavy CPU even when nearly all buffers are cache hits. Possible remedies include narrower filtering, appropriate indexes, controlled pre-aggregated tables, or adjusting query requirements. Never assume "seeing `LIMIT 100` means only 100 rows are processed": the database may have to inspect huge numbers of rows **before** picking the top 100.

## 5. Memory Bottlenecks: JVM, Database, and Operating System

**Memory pressure** is more than "heap is nearly full." An application spans multiple memory layers:

~~~text
Java process:
  heap (entities, DTOs, collections, caches)
  metaspace, thread stacks, direct/native buffers

Database host:
  shared buffers / buffer cache
  per-query memory (sort, hash, aggregation ...)
  connection/process memory

Operating system:
  page cache and memory of other processes
~~~

When the working set exceeds available cache/heap capacity, the system can experience frequent GC, allocation stalls, temporary spills to disk, swapping, OS memory exhaustion, or OOM. Memory pressure can therefore **manifest as high CPU, high I/O, or increased latency**.

### Signs Inside the JVM

| Observation | Possibility | Tool/check direction |
| --- | --- | --- |
| Heap usage climbs steadily after GC | Long-lived retention, leak, or unbounded cache | Heap dump / retained object analysis |
| Very high allocation rate, frequent GC | Mapping/serialization creating many temporary objects | Java Flight Recorder (JFR), allocation profiling, GC logs |
| Pause times grow under heavy load | GC/heap pressure impacting tail latency | GC pause histogram, p99, and CPU |
| RSS significantly larger than heap | Native/direct memory, stacks, mappings, runtime overhead | Process metrics, Native Memory Tracking when enabled |
| Service OOMs while reading results | Loading full result set instead of paging/streaming | Row count, page size, persistence context lifecycle |

Do not blindly "fix" this by increasing `-Xmx`. A larger heap can help when heap is genuinely the constraint, yet it can also steal RAM from the OS page cache or worsen memory contention with a co-located database.

### Database Memory and Spills

PostgreSQL, for example, uses RAM for sorts and hashes. If data exceeds the configured budget, operations create **temporary files** and perform disk I/O:

~~~text
EXPLAIN (ANALYZE, BUFFERS):
  Sort Method: external merge  Disk: 256000kB
  Buffers: temp read=..., written=...
~~~

This is a clue worth inspecting, not an instruction to always raise `work_mem`. Query memory limits can be allocated **multiple times within one plan across many concurrent sessions**; raising it too aggressively risks exhausting RAM at high concurrency.

**Distinguish running out of RAM from insufficient cache:** a database can have high I/O because the working set exceeds OS/shared caches without ever hitting OOM. Fixes may involve reading less data, changing indexes/queries, partitioning, or reducing query count, rather than raising memory limits.

## 6. Storage I/O Bottlenecks: Disk Reads/Writes, WAL, and fsync

**Storage I/O-bound** occurs when waiting to read/write data or transaction logs becomes the limiting factor. In a database, I/O activity includes:

- Reading data/index pages not present in buffers.
- Writing dirty pages, checkpoints, and background storage flushes.
- Writing transaction logs such as PostgreSQL WAL.
- Durable synchronization (`fsync` and equivalent mechanisms).
- Writing/reading temporary files when sorts/hashes lack sufficient memory.
- Backup, replication, or maintenance I/O competing on the same device.

A SQL query can be slow right after restart due to cold caches, then speed up once pages are cached. Conversely, a query with a pattern that reads too many blocks can remain I/O-heavy under sustained load.

### Metrics to Examine Together

| Metric | Clue | Why a single metric is insufficient |
| --- | --- | --- |
| Device read/write latency, queue depth | Storage device is busy/queuing | I/O latency also depends on host, cloud tier, and other workloads |
| IOPS/throughput | Read/write intensity | High IOPS alone does not prove a limit was hit |
| DB I/O wait events | Backends recorded waiting on I/O | Wait events are snapshots; look at proportions over time |
| `EXPLAIN ... BUFFERS` shared read/hit | How many pages the plan touches | Shared read is not identical to physical disk read |
| Temporary blocks read/written | Possible sort/hash spills | Inspect plan nodes, `work_mem`, and row counts |
| WAL bytes/write/sync latency | WAL-related write load and commit delay | Commits also depend on locks, replicas, CPU, and network |

In PostgreSQL, `shared_blks_read` or `Buffers: shared read` reflects blocks fetched into shared buffers because they were not already there. **These reads may still be served from the OS page cache**, so they cannot be treated directly as physical disk reads.

For example, adding the right index can reduce pages scanned; however, adding too many indexes **increases write I/O** and vacuum/maintenance overhead. Measure the read–write trade-off.

### Why Commits Can Be Slow Even When UPDATE Is Fast

An `UPDATE` statement may execute quickly while `COMMIT` waits on WAL durability or replication acknowledgements according to system configuration. If replication, checkpoints, or storage latency spike concurrently, transaction duration stretches. Applications must distinguish **SQL statement time** from **commit time**; never measure only up to `executeUpdate()` and conclude the write is done.

## 7. Network Bottlenecks: Latency and Round-Trip Count

A request accessing a database over a network involves at least two factors:

1. **Latency/RTT:** time for one communication round trip.
2. **Bandwidth and payload size:** time to transmit data volume over the network, plus protocol/driver overhead.

Consider a service where the RTT between Java and the database is roughly 8 ms. If code runs **100 sequential queries** and each query needs at least one exchange round trip, network latency alone can contribute around 800 ms before database processing and extra exchanges. This is an illustrative calculation; actual round trips depend on driver/protocol, pipelining, prepared statements, and fetching behavior.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant DB as Database
    loop 100 orders
        J->>DB: SELECT lines WHERE order_id = ?
        DB-->>J: ResultSet
    end
    Note over J,DB: N+1: many sequential round trips
~~~

**Network-bound** behavior can arise even while DB SQL uses very little CPU:

- ORM N+1 issuing many statements instead of querying by a set of IDs.
- Small fetch sizes causing `ResultSet.next()` to trigger many batch fetches.
- Responses returning excessive columns/rows, sending large payloads.
- Service and database deployed in different regions/zones, raising latency and jitter.
- Repeated TLS handshakes, DNS lookups, and connection setups from opening new connections instead of pooling.
- Packet loss or capped bandwidth inflating transfer times.

### Identifying Network-Bound Behavior

If the DB reports 2 ms per SQL query while the JDBC span consistently lasts 20 ms, check **pool waits, fetch/mapping, and round trips** before blaming the network. That gap is not a pure network measurement: driver deserialization, OS scheduling, and Java overhead are inside it too.

Controlled experiments can compare:

- Querying from the Java application host versus from a host near the database, with the same payload.
- SQL statement counts and rows/bytes returned per request.
- Latency across round-trip counts and page/fetch sizes.
- Connection acquisitions and new connection openings.

Never weaken TLS security or move a database onto an unsuitable host solely to shave a network metric. Network and topology choices must also factor in durability, HA, access controls, and cost.

## 8. Lock Waits: Waiting on Another Transaction, Not Computing

A transaction can wait on **row locks, table locks, or other locks** while consuming little CPU. Example:

~~~sql
-- Transaction A:
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 42;
-- A has not COMMITted or ROLLBACKed yet.

-- Transaction B, another connection:
BEGIN;
UPDATE accounts SET balance = balance + 50 WHERE id = 42;
-- B may have to wait for the lock held by A.
~~~

If A keeps its transaction open for several seconds because it makes an HTTP call before committing, B can be delayed for seconds even though the `UPDATE` SQL itself takes only a few milliseconds of CPU once unblocked.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: UPDATE accounts id=42
    DB-->>A: Row updated, lock held until transaction ends
    B->>DB: UPDATE accounts id=42
    Note over B,DB: B waits on lock
    A->>DB: COMMIT
    DB-->>B: B proceeds with UPDATE
    B->>DB: COMMIT
~~~

**Lock wait is not deadlock.** A wait chain can resolve naturally once the lock-holding transaction commits. A **deadlock** is a wait cycle; the DB typically detects and aborts one transaction to break the cycle. A low deadlock count does not prove there is no lock contention: many requests can wait a long time on locks without forming a cycle.

### Lock Symptoms

- PostgreSQL `pg_stat_activity.wait_event_type = 'Lock'` at sampling time.
- `pg_blocking_pids(pid)` returning PIDs blocking a backend (with engine-specific semantics).
- `idle in transaction` sessions holding state/locks while running no SQL.
- Rising p99 when many requests update the same account, inventory row, or resource sequence.
- Throughput rising and lock waits falling when transactions are shortened or hot rows avoided.

**Not every non-null `wait_event_type` is a row lock.** PostgreSQL also has wait types such as `LWLock` (internal synchronization), `IO`, `Client`, `BufferPin`, etc. Read the exact type and event before concluding.

## 9. Connection Pool Waiting Is Not Database Lock Waiting

A connection pool lends out at most its configured maximum connections. When all are held, new threads must **wait on the pool**, even if database CPU is very low.

Example pool with 20 connections:

~~~text
First 20 requests borrowed connections.
   5 are running SQL.
   5 are waiting on locks.
  10 are waiting on another HTTP call while holding a transaction/connection.

21st request: waits inside getConnection().
The database does not know the 21st request is waiting.
~~~

A common mistake is enlarging the pool from 20 to 100 to reduce waiting. If 80 new connections rush into the same hot row lock, the DB bears more sessions and context switches while real throughput may stay flat or drop.

| Measurement | Distinction to keep in mind |
| --- | --- |
| Pool `active connections` | Borrowed connections, not queries actively using CPU |
| `idle connections` | Physical connections ready in the pool |
| `pending/awaiting connections` | Requests waiting to borrow a connection |
| `connection acquisition time` | Cost from requesting to receiving a connection |
| `connection usage/hold time` | Duration a request keeps a connection |
| `db sessions` | Connected sessions; may be active, idle, or waiting |

Fixing this requires identifying **who holds connections too long**: missing `close()`, long-lived transactions, opening a connection before non-DB work, slow ResultSet streaming, or genuinely slow queries/locks. With manual JDBC, use `try-with-resources` to return connections properly. With Spring, do not manually close connections managed by the transaction manager.

## 10. Queueing Formula: Why p99 Can Spike Non-Linearly

A system near its capacity limit typically shows **non-linear queue growth** as traffic approaches processing capacity. An average query time of 10 ms does not mean latency stays 10 ms when many requests arrive together.

**Little's Law** in steady state:

\[
L = \lambda W
\]

Where:

- `L`: average number of items **in the system** (both executing and waiting).
- `\lambda`: average throughput (items/second).
- `W`: average time an item spends in the system (seconds).

For example, if an endpoint completes 200 requests/second with an average duration of 0.2 seconds, roughly `L = 200 × 0.2 = 40` requests are on average being processed or waiting within **the measured system boundary**. That number 40 is **not** a recommendation to set pool size to 40: a request may hold a connection for only a small fraction of those 0.2 seconds, and the system has multiple queues across layers.

Steady-state assumptions, matching boundaries, and using averages are essential. Never plug p99 instead of the mean into the formula to size a pool. To size a pool, measure **actual connection hold times, concurrent queries, DB capacity, and throughput requirements**.

## 11. Using PostgreSQL to Tell What Sessions Are Waiting For

On PostgreSQL, `pg_stat_activity` shows the state and wait events of backends **at the moment of the query**. Read-only example:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    NOW() - xact_start AS transaction_age,
    NOW() - query_start AS query_age,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_start NULLS LAST
LIMIT 50;
~~~

Notes:

- Viewing details of other sessions may be restricted by privileges; appropriate monitoring permissions are required.
- `query_age` from `query_start` is not necessarily "how long current SQL has been burning CPU"; for idle sessions, query text/time may belong to a previous command. Always read alongside `state`.
- `state='active'` can mean actively executing **or waiting on a wait event**.
- `state='idle in transaction'` means a transaction is still open; it may hold locks/snapshots while running no SQL.
- `pg_blocking_pids(pid)` helps analyze locks, though it does not replace understanding lock types and transactions.
- This query is a **snapshot**; waits can change immediately after sampling. Combine with time-series sampling/metrics.

### Viewing Session Proportions by Wait

~~~sql
SELECT
    state,
    COALESCE(wait_event_type, 'CPU/other/not-waiting') AS wait_category,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type
ORDER BY sessions DESC;
~~~

The label `CPU/other/not-waiting` only means **no wait event was observed at snapshot time**; it does **not** prove the session is using CPU. It could be awaiting OS scheduling, executing inside the engine, or in another state.

### Querying Blockers

~~~sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.wait_event_type,
    blocked.wait_event,
    blocker.pid AS blocker_pid,
    blocker.state AS blocker_state,
    NOW() - blocker.xact_start AS blocker_xact_age
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL
    UNNEST(pg_blocking_pids(blocked.pid)) AS blocking(blocker_pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = blocking.blocker_pid
WHERE blocked.datname = current_database()
ORDER BY blocker.xact_start NULLS LAST;
~~~

This is a **diagnostic** tool, not an instruction to automatically run `pg_terminate_backend` in production. Before killing a transaction, verify business impact, permissions, and recovery plans. A PID blocking many sessions could be a critical transaction.

## 12. Reading `EXPLAIN (ANALYZE, BUFFERS)` Without Over-Interpreting

For a `SELECT`, inspect the query plan and runtime:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, total_amount
FROM orders
WHERE tenant_id = 501
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY created_at DESC, id DESC
LIMIT 100;
~~~

Key details:

| Plan line | Meaning | Check suggestion |
| --- | --- | --- |
| `Seq Scan` | Sequential scan; **not bad by default** | Row count, selectivity, table size |
| `Index Scan` / `Index Only Scan` | Uses index, may still fetch from heap | Index keys, ordering, visibility map, heap fetches |
| `actual rows` vs estimated `rows` | Statistics mismatch or predicate/selectivity issue | `ANALYZE` stats, correlation, data skew |
| `loops` | How many times a node executed | Plan/nested-loop N+1, row-count multiplication |
| `Sort Method` / `Disk` | Sorted in RAM or spilled to disk | Query/index/order, work memory |
| `Buffers: shared hit/read` | Hit existing buffers or loaded into shared buffers | Pages touched, not directly physical disk I/O |
| `temp read/written` | Temporary files from spilling operations | Aggregates/sorts/hashes and data size |
| `Execution Time` | Instrumented server execution time | Excludes Java pool/network/HTTP |

**`EXPLAIN ANALYZE` actually executes the SQL statement.** With `INSERT`, `UPDATE`, or `DELETE`, it can alter data; never run it in production without understanding the impact. When testing DML in an appropriate environment, you can wrap it in a transaction and `ROLLBACK`, though that still acquires locks, creates I/O, fires triggers, and may cause non-rollbackable external side effects. For sensitive workloads, prefer a copy/test environment or use `EXPLAIN` without `ANALYZE`.

A plan on a small dev database is no guarantee of production behavior. Table size, data skew, statistics, parameter values, warm/cold caches, and concurrency all matter. Also remember `EXPLAIN ANALYZE` instrumentation itself adds overhead.

### When You Want I/O Timing

PostgreSQL provides dedicated I/O metrics and can include read/write timing inside plans when I/O timing statistics are enabled (e.g., `track_io_timing` turned on). System-level I/O stats and views like `pg_stat_io` also depend on **PostgreSQL version**. Never run a query written for a newer release assuming older versions share the exact same columns or views.

## 13. Workload-Level Statistics Instead of Inspecting One Query

A query that is fast by itself yet called thousands of times per second can still consume most resources. If PostgreSQL has the `pg_stat_statements` extension configured and you have suitable permissions, you can inspect aggregated workload metrics:

~~~sql
SELECT
    queryid,
    calls,
    ROUND(total_exec_time::numeric, 2) AS total_exec_ms,
    ROUND(mean_exec_time::numeric, 2) AS mean_exec_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

`pg_stat_statements` must be properly installed and enabled; columns vary by version. It is not guaranteed to exist in every database. Queries are aggregated by fingerprint/normalized form; specific parameter values may still produce different plans and latencies.

Examine **total time, calls, mean, rows, and blocks** together:

- Query A averages 100 ms, called 2 times/minute → probably not a major load driver.
- Query B averages 3 ms, called 20,000 times/minute → may consume far more total resources.
- Query C is only slow for parameters returning many rows → check data skew, plans, and access patterns.

Cumulative counters require considering the sampling interval and reset timestamp. **Never compare cumulative totals from the start of the month directly against p95 from the last 5 minutes** to diagnose an ongoing incident.

## 14. Measuring in Java: Separating Pool, Execute, Fetch, and Close

A repository can time each stage without logging sensitive content:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class OrderReader {
    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findStatus(long orderId) throws SQLException {
        long started = System.nanoTime();
        long acquired = -1;
        long executeStarted = -1;
        long executeReturned = -1;
        long consumed = -1;

        try (Connection connection = dataSource.getConnection()) {
            acquired = System.nanoTime();
            try (PreparedStatement statement =
                         connection.prepareStatement(
                                 "SELECT status FROM orders WHERE id = ?")) {
                statement.setLong(1, orderId);
                executeStarted = System.nanoTime();
                try (ResultSet rs = statement.executeQuery()) {
                    executeReturned = System.nanoTime();
                    Optional<String> status = rs.next()
                            ? Optional.ofNullable(rs.getString("status"))
                            : Optional.empty();
                    consumed = System.nanoTime();
                    return status;
                }
            }
        } finally {
            long ended = System.nanoTime();
            // Demo logging; production should use histograms/metrics/tracing.
            if (acquired > 0) {
                System.out.printf(
                        "poolWaitMs=%.3f%n",
                        millis(acquired - started));
            }
            if (executeStarted > 0 && executeReturned > 0) {
                System.out.printf(
                        "executeCallMs=%.3f%n",
                        millis(executeReturned - executeStarted));
            }
            if (executeReturned > 0 && consumed > 0) {
                System.out.printf(
                        "consumeMs=%.3f%n",
                        millis(consumed - executeReturned));
            }
            System.out.printf("totalWithCloseMs=%.3f%n",
                    millis(ended - started));
        }
    }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }
}
~~~

**Interpreting properly:**

- `poolWaitMs` measures until `getConnection()` returns: it may include pool waiting **plus connection creation/validation work**, not purely pool queue wait time.
- `executeCallMs` is the time for the driver call to return, **not guaranteed** to cover fetching all rows or purely server execution time.
- `consumeMs` includes additional fetching, decoding, and Java mapping during traversal.
- `totalWithCloseMs` also includes preparation, cleanup, resource closing, and Java overhead; these numbers **do not form a complete non-overlapping breakdown** unless intermediate steps are also timed.
- If a failure occurs before a stage timestamp is assigned, that stage has no reading; never record negative durations as valid results.

In production, record **histograms** and trace spans by operation type, row count, and success/error status, without using `orderId`, SQL parameters, or personal data as high-cardinality metric labels. Per-request `System.out.printf` is demo code; heavy logging can become a new bottleneck.

### With ORM/JPA

Measure SQL statements per request and watch for N+1, unexpected lazy loads, dirty checking, flush/commit duration, and persistence context size. A fast `repository.findById()` is not necessarily the full cost: serializing an entity with lazy associations may fire extra queries or throw errors outside a transaction.

## 15. Quick Diagnostic Matrix for the Five Bottleneck Categories

| Suspected bottleneck | Stronger evidence | Misleading signs | Discriminating experiment |
| --- | --- | --- | --- |
| **CPU** | High process CPU, profiler pinpoints hot methods/nodes, queues rise with load | Seeing threads `RUNNABLE` alone | Reduce row count/algorithm cost, measure CPU time and throughput |
| **Memory** | High GC/allocation, heap/RSS pressure, DB temp spills, rising cache misses | Seeing small free memory alone | Profile allocations, measure temp files, limit materialization |
| **Storage I/O** | High storage read/write latency, DB I/O waits, plan reading many pages/temp | Seeing high shared reads alone | Measure device + buffers + cold/warm behavior |
| **Network** | RTT/loss/throughput, many JDBC round trips, huge payloads | JDBC elapsed > DB elapsed | Count round trips, bytes, compare network paths |
| **Lock wait** | Lock wait events, blockers, long transactions, hot rows | Low DB CPU or slow `UPDATE` | Measure wait/block chains, shorten transactions |

**Connection pool wait** should be tracked separately: it is a **queue before the database** and can originate from any of the five categories, connection leaks, or misconfigured pool/concurrency settings.

Do not turn this matrix into a "one metric = one cause" rule. For instance, low DB memory, sort spills, and I/O waits can occur together; identify the **causal mechanism** before altering configuration.

## 16. Scenario 1: High p99 Despite Low DB CPU

A balance-update API shows:

~~~text
API p99:                  2.4 s
JDBC connection acquire:  6 ms
SQL UPDATE duration:      2.3 s
DB CPU usage:             25%
pg_stat_activity:         many sessions wait_event_type = Lock
Blocker:                  transaction idle in transaction 2.1 s
~~~

**Primary hypothesis:** the `UPDATE` is waiting on another transaction holding a lock. Adding CPU or RAM is unlikely to help. Remediation steps:

1. Identify the blocking transaction and which use case opens and holds it.
2. Avoid HTTP calls, sending emails, or waiting on users **while a transaction is open**.
3. Shrink critical sections and update multiple rows in a consistent order to reduce deadlocks.
4. Check indexes on `UPDATE` predicates to limit scan time and locked scope.
5. Configure lock timeouts and **bounded, idempotency-safe** transaction retries if business rules allow.

**Do not** enlarge the pool from 20 to 200 just because requests wait on locks; that can worsen contention. **Do not** automatically terminate blockers in production without verifying business safety.

## 17. Scenario 2: High DB CPU, Indexed Query Still Slow

A reporting system shows:

~~~text
DB CPU:           consistently 90-100%
Shared buffer hit: very high
Shared read:      low
Query calls:      35,000/minute
Rows fetched:     1,500,000/minute
DB Lock waits:    rare
~~~

The query may be burning CPU because it is **called too often** or processes too many rows/expressions. Combine:

- `pg_stat_statements` looking at `total_exec_time`/`calls`, not only slowest single query.
- `EXPLAIN` checking rows, loops, filters, and sorts.
- Java tracing checking how many SQL queries one request emits.
- DB/Java CPU profiling appropriate for the environment.

ORM N+1 example:

~~~java
List<Order> orders = orderRepository.findRecentOrders(100);
for (Order order : orders) {
    // May trigger a separate query if the lazy association is not loaded.
    int lineCount = order.getLines().size();
    summarize(order, lineCount);
}
~~~

If 1 query fetches orders and 100 queries fetch order lines, performance suffers from both **DB CPU overhead** and **network round trips**. Fixes include fetching by ID set, query projection, or suitable batching; do not rush to turn on eager loading across all associations, which can cause **Cartesian products** and oversized payloads.

## 18. Scenario 3: High Heap, High Disk/Temp I/O, and Dropping Throughput

An export endpoint handles 200,000 records:

~~~text
Java heap:       spikes sharply on every export
GC pauses:       frequent under concurrent requests
DB EXPLAIN:      Sort Method: external merge
DB temp writes:  spike during export
HTTP response:   tens of MB
~~~

This can involve **multiple linked bottlenecks**:

1. Query sorts too much data, spilling to temp disk.
2. JDBC/materialization loads huge numbers of rows into heap.
3. Large JSON/CSV serialization and network transfer.

Remediation directions:

- Use pagination/keyset or bounded batch processing.
- Trim columns/rows; avoid `SELECT *` when exports need only a few fields.
- Use streaming with backpressure and **manage ResultSet/transaction lifecycles** without holding connections indefinitely.
- Evaluate indexes supporting `ORDER BY` and filters where appropriate.
- If sort memory truly needs tuning, measure workload and concurrency together before changing `work_mem`.
- For large exports, consider async jobs generating files into object storage, decoupled from long synchronous requests.

Raising `-Xmx` alone will not fix query spills; raising `work_mem` alone will not stop Java from holding all 200,000 entities in memory.

## 19. Optimize Systematically Without Trading Away Correctness

Many shortcuts accidentally break transactions or data integrity:

| Optimization idea | Potential benefit | What to watch out for |
| --- | --- | --- |
| Add index matching predicate/order | Fewer blocks read, faster row lookup | Write cost, storage size, index maintenance |
| Use projection instead of full entity | Less network/heap, less mapping | Ensure all required fields are returned |
| Batch multiple INSERT/UPDATE statements | Fewer round trips and overhead | Transaction size, rollback, constraints, idempotency |
| Shorten transactions | Less lock hold time and pool usage | Must keep invariant-linked updates in the same transaction |
| Increase pool size | Serve more concurrent requests | If DB is already CPU/lock/I/O limited, can make things worse |
| Increase DB/JVM memory | Fewer cache misses/spills or GC in some cases | OOM, losing OS page cache, contention |
| Cache read results | Fewer repeated queries | Staleness, invalidation, tenant isolation |
| Use read replicas | Offload read traffic | Replication lag, read-your-writes, query consistency |
| Retry failed queries | Recover transient failures | Retry storms, ambiguous transaction outcomes, duplicate side effects |
| Lower isolation or drop constraints | May reduce waiting in some cases | **Can break business invariants**; never a default optimization |

In particular, never use `NOLOCK`-style dirty reads, arbitrarily lower isolation, or disable durability just to "pass a benchmark." When managing money, orders, inventory, or idempotency, performance must be evaluated **alongside correctness**.

After each change, measure throughput, p95/p99, errors, DB utilization, lock waits, pool acquisition, and signs of corrupted data. A local improvement can shift the bottleneck to another layer.

## 20. Designing Load Tests That Isolate Causes

A useful load test requires controlled conditions:

1. **Representative data:** size, hot-key skew, tenant count, indexes, partitions, warm/cold cache.
2. **Representative workload:** read/write mix, returned row counts, long operations, transactions, and batches.
3. **Stepped load levels:** measure multiple concurrency/arrival rates to locate the latency knee.
4. **Observability ready beforehand:** JVM GC/CPU, pool, DB CPU, I/O, wait events, network, and tracing.
5. **Single-variable comparisons:** keep data/cache/concurrency equivalent when testing different queries/indexes/pools.
6. **Correctness verification:** monetary totals, inventory counts, duplicates, missing events, commits/rollbacks—not just HTTP 200.
7. **Warm-up and state logging:** JIT, connection pools, page caches, and DB statistics all affect results.

### Closed-Loop vs. Open-Loop

- **Closed-loop:** clients wait for a response before sending the next request. When the server slows down, offered load can drop too; avoid **coordinated omission** hiding long waits from statistics.
- **Open-loop:** requests are sent at a predetermined arrival rate. Great for testing queues/overload, though bounded carefully to avoid unintended outages.

Never run destructive stress tests against production without controlled plans and approval. For critical workloads, use anonymized data environments simulating realistic resource constraints.

### Reading p95 and p99

If p50 stays at 70 ms while p99 climbs to 3 seconds, some requests may be hitting lock waits, GC pauses, network jitter, or pool queues—**averages** will hide this. Group latencies by operation, endpoint, DB instance, response size, tenant tier, and time; never create metric labels holding user IDs or sensitive SQL parameters.

## 21. Common Mistakes

| Mistake | Why it goes wrong | How to fix |
| --- | --- | --- |
| Seeing slow SQL and adding an index immediately | May be waiting on pool/locks/network | Decompose latency and inspect plan/wait events first |
| Seeing low DB CPU and concluding DB is healthy | Sessions may wait on locks/I/O or hit throughput limits | Measure waits, pool, and storage |
| Treating `shared_blks_read` as physical disk reads | OS page cache may serve them | Combine device I/O with DB stats |
| Seeing `RUNNABLE` threads and assuming CPU-bound | Thread state is not a CPU sample | Use a CPU profiler / JFR |
| Enlarging connection pool without limit | Increases contention, session memory, lock waits | Size based on DB capacity and hold time |
| Increasing JVM heap to cure all memory issues | DB spills and OS cache are unaffected | Separate heap, native memory, DB, and OS memory |
| Measuring only `executeQuery()` | Fetch/commit/GC/network happen elsewhere | Measure execute, consume, commit, pool, and full request |
| Treating `EXPLAIN ANALYZE` as read-only for all SQL | DML still executes | Be cautious; use test DB and deliberate rollbacks |
| Optimizing isolated queries without checking `calls` | Tiny queries called excessively can dominate cost | Inspect total cost and N+1 |
| Benchmarking against tiny tables | Plans/working sets mismatch production | Use representative data, skew, and load |
| Seeing `LIMIT 100` and assuming DB processes only 100 rows | Sorts/aggregates may process millions of rows | Inspect actual rows/loops in plan |
| Removing transactions/constraints to cut locks | Corrupts data | Preserve invariants; shorten critical sections |
| Infinite retries on timeout | Amplifies load and risks duplicate side effects | Bounded retries, backoff, idempotency |
| Measuring only averages | Hides p99, queues, and hot-key edge cases | Use histograms, p95/p99, and breakdowns |
| Optimizing one metric without checking after-effects | Bottleneck shifts to another layer | Re-run tests and measure end-to-end |

## 22. Diagnostic Exercise: Three APIs

Three Java endpoints show the following hypothetical metrics under high load:

| Metric | API A: `GET /orders` | API B: `POST /transfer` | API C: `GET /report` |
| --- | ---: | ---: | ---: |
| API p95 | 850 ms | 1,800 ms | 3,200 ms |
| Pool wait p95 | 5 ms | 12 ms | 600 ms |
| JDBC SQL p95 | 700 ms | 1,700 ms | 2,200 ms |
| DB CPU | 92% | 18% | 70% |
| Lock wait | Rare | Very high | Low |
| DB temp spill | Unclear | Low | Very high |
| SQL/request | 101 | 3 | 2 |
| Returned data | Small, many separate requests | Very small | Very large |

**Questions:**

1. For API A, what should be investigated first: missing index, N+1, or larger connection pool? Explain.
2. Why can API B be slow despite only 18% DB CPU? Which views/metrics help locate the blocker?
3. Which multiple bottlenecks is API C likely hitting simultaneously? Would you raise `work_mem` right away?
4. If enlarging the pool from 20 to 80 does not speed up API B, does that align with the lock-contention hypothesis?
5. Why can you not simply add `SQL p95` and `pool wait p95` to get exact `API p95`?
6. Is an optimization that cuts DB CPU by 20% acceptable if it increases concurrent overwrite errors?

### Suggested Answers

**API A:** 101 SQL/request is a strong signal of **N+1**. First measure statement counts and queries per type; evaluate batch fetching, projections, or querying by ID sets. High CPU may stem from total SQL count or mapping, with network round trips also contributing. Still check plans before ruling out missing indexes, and do not blindly enlarge the pool.

**API B:** many sessions waiting on row/table locks can make `UPDATE` take seconds while using little CPU. Use `pg_stat_activity`, `wait_event_type`, `pg_blocking_pids`, transaction age, lock duration, and tracing to identify blockers. Fix long transactions/hot rows; a bigger pool does not make blockers release locks.

**API C:** high pool wait, high temp spills, and huge payloads point to multiple stages: DB sort/aggregate spills, long-held connections, and heavy network/mapping of large results. Prioritize query plans, trimming returned data, pagination/batching, and measuring storage/GC. Revisit `work_mem` only after knowing memory budgets and concurrency.

**Question 5:** the percentile of a sum is **generally not equal to the sum of percentiles** of its parts; components correlate and peak at different times. Use end-to-end per-request tracing and distribution analysis rather than adding two p95 values.

**Question 6:** No. Performance is only one goal of persistence; transactions, isolation, and domain invariants must remain intact.

## 23. Checklist for Handling a Persistence Performance Incident

1. **Symptoms:** which endpoint, timeframe, load profile, p50/p95/p99, and error rates changed?
2. **Measurement boundaries:** are pre-DB Java work, pool acquisition, statement, fetch, commit, and response serialization separated?
3. **CPU:** which process is busy, and what work do profilers/plans show?
4. **Memory:** are heap, GC, RSS, DB working set, or temp spills problematic?
5. **Storage I/O:** are reads/writes/WAL/temp, device latency, or wait events abnormal?
6. **Network:** have RTT, round-trip counts, packet loss, bytes/rows transferred, and DB topology been checked?
7. **Locks:** are blockers, `idle in transaction` sessions, hot rows, deadlocks, or transaction durations abnormal?
8. **Pool:** do active/idle/pending, acquisition time, and connection hold time match DB sessions?
9. **Queries:** have `EXPLAIN`, estimated/actual rows, `BUFFERS`, index selectivity, call counts, and N+1 been measured?
10. **Correctness:** could the proposed change impact isolation, consistency, commit guarantees, durability, or idempotency?
11. **Testing:** are workload and data representative, and was a single factor changed and re-measured?
12. **Post-deploy monitoring:** are new baselines, guardrails, rollback plans, and alerts on p99/lock/IO/GC/pool in place?

**Conclusion:** never equate "database is slow" with "needs CPU" or "missing index." A Java persistence API traverses multiple queues and diverse types of work; **CPU, memory, I/O, network, and lock waits** leave distinct signatures yet often interact. Reliable optimization means **measuring latency by stage, cross-checking evidence from JVM, pool, and database, validating one hypothesis with controlled experiments**, and preserving transaction and data guarantees throughout deployment.
