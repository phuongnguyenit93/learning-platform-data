# Tuning Fetch Size

When Spring Batch reads millions of records from a database, a small setting like `fetchSize=50` versus `fetchSize=2000` can noticeably impact **round-trips with the JDBC driver/database, read time, retained memory, time-to-first-row latency, and pressure on the connection pool**. Yet raising fetch size does not guarantee faster reads in all situations: JDBC defines it strictly as a **driver hint**; the driver, transaction/cursor mode, query shape, network, and parallel worker count determine actual behavior. In PostgreSQL specifically, setting a positive `fetchSize` while leaving the connection in auto-commit mode can prevent the driver from using a server-side cursor as expected.

**Tuning Fetch Size** belongs to the **Configuration Tuning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, which focuses on scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and appropriate distributed processing models; measuring bottlenecks, guaranteeing thread safety, retry/restart behavior, and sizing to real resources. The goal is choosing `fetchSize` **through controlled observation** rather than copying a number and calling it optimal.

> **Key message:** `fetchSize` governs how the **JDBC `ResultSet` fetches rows**; `chunkSize` governs the **transaction/commit unit**; `pageSize` governs **paging query batch size**; `gridSize` governs **partition splitting**. They share resource interactions, yet **none substitutes for another**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain JDBC `Statement.setFetchSize(int)` and cases where a driver may ignore the hint.
2. Distinguish `fetchSize` from chunk/commit interval, JDBC batch write size, paging `pageSize`, partition `gridSize`, executor queues, and HTTP/broker prefetch.
3. Configure `JdbcCursorItemReader` in Spring Batch 5.x/Java 17+, understanding cursor opening, row iteration, and resource closing lifecycles.
4. Understand why **PostgreSQL cursor mode** requires verifying transaction/auto-commit state and why MySQL, Oracle, and SQL Server drivers behave differently.
5. Explain trade-offs among network round-trips, first-row latency, heap/direct memory, DB cursor lifetime, and connection occupancy.
6. Calculate **memory budgets across multiple concurrent readers/partitions** instead of sizing for a single cursor.
7. Measure read throughput, committed business throughput, p95/p99 read latency, and worker/DB pool contention.
8. Run a controlled benchmark sweep across fetch sizes with an immutable input snapshot, fixed SQL/query plan, chunk, grid, concurrency, and output sink.
9. Preserve accurate **checkpoints, thread safety, skip/retry/restart, and idempotent writers** while optimizing readers.
10. Analyze benchmark results to pick a balanced operating point matching SLAs, resources, and real workloads.

**Running scenario:** Job `customerSettlementImport` reads 5 million records from PostgreSQL staging; each record is roughly 1 KiB, transformed, and written to an output table with a unique business key. The manager may run 1 worker or partition into 8 worker `StepExecution`s. One run uses `fetchSize=0` (whose semantics depend on the driver), while others test `100`, `500`, `2000`, or `10000`. The goal is not merely records read per second, but **accurate business outputs, completed `JobExecution`s, stable p99, and memory staying within bounds**.

## 2. Where does JDBC fetch size operate?

Under the JDBC model, the application opens a `Connection`, creates a `Statement/PreparedStatement`, executes a query to obtain a `ResultSet`, and calls `ResultSet.next()` to iterate. The driver may **buffer** multiple rows from the server and serve each `next()` call from memory:

~~~mermaid
flowchart LR
    DB[("Database server")] -->|"row blocks / protocol batches"| D["JDBC driver buffer"]
    D -->|"ResultSet.next()"| R["JdbcCursorItemReader"]
    R --> P["ItemProcessor"]
    P --> W["ItemWriter / chunk transaction"]
    W --> O[("Business output DB")]
~~~

`Statement.setFetchSize(F)` gives the driver a **target/hint for how many rows to fetch per trip**, yet **does not require every driver to transmit exactly F rows per TCP packet**. A driver may buffer the entire result, use a server cursor, optimize by bytes, or ignore the hint in certain modes.

~~~java
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement("""
         SELECT record_id, amount
         FROM staged_settlement
         WHERE batch_key = ?
         ORDER BY record_id
         """)) {

    ps.setString(1, batchKey);
    ps.setFetchSize(500); // JDBC hint, not a commit interval

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("record_id");
            // process each row per application contract
        }
    }
}
~~~

The snippet above shows **plain JDBC**, not a Spring Batch job. It does not guarantee server-side cursors across all drivers. With PostgreSQL, connection `autoCommit` and cursor conditions must align; calling `setFetchSize(500)` alone is not enough.

## 3. Distinguishing six commonly confused parameters

| Parameter | Unit | Scope of effect | Does NOT guarantee |
| --- | --- | --- | --- |
| **`fetchSize`** | Rows/hint | Driver fetching rows from `ResultSet` | Rows per commit |
| **`chunkSize`** | Items/chunk | Spring Batch chunk transaction/checkpoint | Driver fetching per exact chunk |
| **`pageSize`** | Rows/query page | Paging reader query construction/page limit | Driver buffering exact `pageSize` |
| **JDBC batch write** | SQL parameter sets/batch | Writer grouping `batchUpdate`/round-trips | Chunk size or fetch size |
| **`gridSize`** | Logical partitions | Partition mapping/manager dispatch | Active workers = `gridSize` |
| **Executor/pool size** | Threads/connections | Real concurrency and resource capacity | Workers can always make SQL progress |

Example: `fetchSize=500`, `chunkSize=100`, `gridSize=8`, executor max 4 threads. Once 4 worker readers open, each driver may buffer around 500 rows while workers commit every 100 items; the 8 partitions do **not** necessarily run simultaneously. Commit order across worker `StepExecution`s may also interleave.

**Common mistake:** raising `fetchSize` and expecting commit counts to drop. Commit count depends primarily on `chunkSize` and skip/retry/transaction policies, not the fetch hint.

## 4. Why can fetch size improve throughput?

Suppose a database holds 2 million rows for a cursor. If the driver **actually uses fetch size as the row count per fetch group**, the ideal number of groups is:

\[
K(F)=\left\lceil\frac{N}{F}\right\rceil
\]

With `N=2,000,000`:

| Fetch size F | Ideal fetch groups | Notes |
| ---: | ---: | --- |
| 50 | 40,000 | Many tiny data fetches |
| 100 | 20,000 | Cuts group count in half vs. F=50 |
| 500 | 4,000 | Better hides network RTT |
| 2,000 | 1,000 | Further reduces overhead |
| 10,000 | 200 | Diminishing returns, larger buffers |

If each round-trip had an independent 2 ms overhead (purely idealized assumption), `40,000 × 2ms = 80s` for F=50 versus `1,000 × 2ms = 2s` for F=2000. **Do not read this as real elapsed time or a guaranteed 78s speedup**: protocol pipelining, cursor modes, bandwidth, serialization, CPU, row mapping, DB query plans, transmitted bytes, and transaction scheduling all affect runtime. If a driver fetches the entire result set upfront, `K(F)` does not describe network behavior at all.

**Lesson:** small fetch sizes waste round-trips when network RTT is significant; larger fetch sizes amortize fixed overhead, yet cannot bypass CPU, bandwidth, disk, or business writer bottlenecks.

## 5. Why does a large fetch size carry costs?

- **Driver/client memory:** more rows/column values buffered together, plus Java object/byte overhead and potential copies.
- **Time-to-first-row:** if the driver waits for a large block or the query/sort takes time, the first row may arrive later; exact behavior is driver-dependent.
- **Network bursts:** each fetch transmits more bytes, creating traffic spikes or backpressure.
- **Long-running cursors/transactions:** a long-lived reader cursor holds connections, snapshots, and server resources regardless of fetch block size.
- **GC:** more objects allocated/retained on the heap; tail GC pauses may climb.
- **Partition multiplication:** large F × many active readers multiplies total memory and connection pressure.
- **Workload skew:** some rows are 2 KiB while others are 2 MiB; counting rows alone fails to predict memory.

**Never conclude "fetchSize=10000 means the JVM holds exactly 10,000 records."** It is a hint; drivers may use internal buffers, conversion copies, or server cursors with different behavior. Measure heap, allocations, result-set traffic, and driver fetch events to know for sure.

## 6. Rough memory budget estimation

A coarse estimate:

\[
M_{\text{driver-buffers}} \approx
W_{\text{active-readers}} \times F \times B_{\text{row}}
\]

With 8 concurrent readers, F=2,000, and average serialized row size 1 KiB:

\[
8 \times 2,000 \times 1\text{ KiB} \approx 15.6\text{ MiB}
\]

This is **not the total heap required**: add Java object/driver overhead, column decoding, item buffering, `ItemProcessor` objects, writer chunk buffers, JDBC write batches, metadata, GC headroom, and connection/network buffers. If rows carry large JSON/blobs, budget memory using `row bytes p95/p99` rather than the mean.

**When `gridSize` grows while worker threads stay fixed**, active readers may stay constant; when scaling pools or remote nodes too, aggregate memory across workers rises. Only benchmark F alongside worker count in a planned multi-variable phase rather than blaming or crediting fetch size for everything.

## 7. Cursor reading differs from paging reading

Spring Batch provides common database reader types:

| Reader | Reading mechanism | Role of `fetchSize` | Restart relationship |
| --- | --- | --- | --- |
| `JdbcCursorItemReader` | Single `ResultSet` traversed sequentially via cursor | Hint to JDBC statement when fetching rows | Stores position/read count in `ExecutionContext` |
| `JdbcPagingItemReader` | Multiple paged SQL queries with sort key | May only affect driver row fetching **within each page**, depending on version/driver | Restart requires stable sort keys and source snapshot |
| `JpaPagingItemReader` | Paged ORM queries | Distinct from raw JDBC fetch hint; depends on JPA provider | Dedicated paging/`EntityManager` lifecycle |
| File reader | Stream/file reading | **No JDBC `fetchSize`** | File position/resource identity |
| Remote API reader | HTTP/SDK calls | Dedicated API page/batch size | Token/cursor/ETag, not JDBC `Statement` |

**Important:** when using `JdbcPagingItemReader` with `pageSize=200`, setting `fetchSize=2000` (where supported by reader/builder/version) **does not make one SQL page query return 2,000 rows**. Page queries are still governed by the paging provider/SQL; fetch hints have little or no effect when each page is already small.

## 8. Cursor: continuous read()/next(), chunked commits

~~~text
Open reader / execute SELECT
    ├─ driver fetches a batch of rows
    ├─ reader.read() returns item 1
    ├─ reader.read() returns item 2
    ├─ ...
    ├─ chunk(200) -> writer / transaction commit
    ├─ reader continues from the still-open ResultSet
    └─ cursor closes on step completion/cleanup
~~~

In Spring Batch's `JdbcCursorItemReader`, the reader normally keeps its cursor open for the `StepExecution` lifecycle; the cursor connection lifecycle may **differ** from the transaction connection committing each chunk. Never assume every chunk commit closes the cursor, nor assume an active chunk transaction automatically enables PostgreSQL server-side cursor mode.

**When separating the cursor connection from business transactions**, account for connection occupancy and snapshot consistency. When using `useSharedExtendedConnection`/`ExtendedConnectionDataSourceProxy`, thoroughly verify cursor retention across commits, holdability, and driver behavior; never flip flags blindly just for throughput.

## 9. PostgreSQL: fetch size depends on cursor mode

With the **PostgreSQL JDBC driver (pgjdbc)**, the driver can use a server-side cursor/portal to fetch row blocks **when proper conditions are met**. Verify:

1. `Statement/PreparedStatement.setFetchSize(F)` with **positive F**.
2. The connection is **not in auto-commit mode** for the corresponding cursor fetch mechanism (with a valid transaction lifecycle).
3. Statement/result-set type/holdability, query shape, and driver behavior meet requirements; certain settings cause the driver to materialize the entire result.
4. Transactions are still managed/closed cleanly without inadvertently holding long-lived transactions/snapshots.
5. Benchmarks verify **the driver is actually fetching in batches** via evidence (driver logs/test instrumentation, network patterns, and heap), rather than just checking `getFetchSize()`.

**Trap:** an app calls `setFetchSize(500)` while the connection remains `autoCommit=true`; the driver may fetch the entire result at once instead of using a server cursor. Changing `fetchSize` from 500 to 2000 in this case may **make no noticeable difference**.

**Never blindly set global Hikari `autoCommit=false`**: that alters transaction semantics for every other consumer. First inspect the connection that the **reader actually opens**, how Spring Batch manages cursor/step transactions, driver version, and datasource/transaction architecture; choose a fitting strategy and test commit/rollback/restart.

## 10. MySQL, Oracle, SQL Server: do not apply one universal rule

| Engine/driver | What to understand when tuning | Practical verification |
| --- | --- | --- |
| **PostgreSQL pgjdbc** | Positive fetch size + cursor/transaction conditions | Is a server cursor active? Connection `autoCommit` when reader opens? |
| **MySQL Connector/J** | Has distinct streaming/cursor modes; cursor fetching usually requires settings like `useCursorFetch`, server prepared statements, and positive fetch size per driver version | Effective URL/driver flags, heap, and network; do not assume auto-streaming |
| **Oracle JDBC** | Row prefetch/fetch-size behavior depends on driver, column types, query/resultset, and defaults | Driver tracing, per-query latency, memory |
| **Microsoft SQL Server JDBC** | Dedicated adaptive buffering/response buffering and fetch-size semantics | Client buffer/driver settings, server and client metrics |
| **JPA/Hibernate** | `EntityManager`/persistence context/ORM fetch strategies participate | Do not confuse JDBC fetch size with association fetch/join batching |

**MySQL note:** some driver versions support an older streaming technique using special fetchSize values like `Integer.MIN_VALUE`, distinct from cursor-based fetching. **Never copy this trick to PostgreSQL, Oracle, Spring Batch builders, or production without verifying exact driver behavior.** It can tie up connections/result sets and restrict executing additional statements.

**Never use success on H2 to conclude `fetchSize=500` is optimal for PostgreSQL.** H2 is for unit correctness; I/O and cursor benchmarks must use production-like DBs/drivers, such as PostgreSQL Testcontainers for integration and staging with real network/I/O for performance.

## 11. Spring Batch 5.x: configuring JdbcCursorItemReader

Example reader pulling `fetchSize` from app configuration and range bounds from the **worker `StepExecution`'s `ExecutionContext`**:

~~~java
import java.math.BigDecimal;
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record StagedPayment(
        String batchKey, long recordId, BigDecimal amount) {}

@Bean
@StepScope
JdbcCursorItemReader<StagedPayment> stagedPaymentReader(
        DataSource dataSource,
        @Value("${app.batch.reader.fetch-size:500}") int fetchSize,
        @Value("#{stepExecutionContext['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['sourceVersion']}") String sourceVersion,
        @Value("#{stepExecutionContext['startInclusive']}") Long start,
        @Value("#{stepExecutionContext['endExclusive']}") Long end) {

    if (fetchSize <= 0) {
        throw new IllegalArgumentException(
                "For this benchmark choose a positive fetch size");
    }

    return new JdbcCursorItemReaderBuilder<StagedPayment>()
            .name("stagedPaymentReader")
            .dataSource(dataSource)
            .sql("""
                SELECT batch_key, record_id, amount
                FROM staged_settlement
                WHERE batch_key = ?
                  AND source_version = ?
                  AND record_id >= ?
                  AND record_id < ?
                ORDER BY record_id
                """)
            .preparedStatementSetter(ps -> {
                ps.setString(1, batchKey);
                ps.setString(2, sourceVersion);
                ps.setLong(3, start);
                ps.setLong(4, end);
            })
            .rowMapper((rs, rowNum) -> new StagedPayment(
                    rs.getString("batch_key"),
                    rs.getLong("record_id"),
                    rs.getBigDecimal("amount")))
            .fetchSize(fetchSize)
            .saveState(true)
            .build();
}
~~~

**Meaning:**

- `.fetchSize(fetchSize)` passes the fetch hint to the JDBC cursor reader; it **does not change items/chunk**.
- `.name(...)` matters for `ItemStream` state keys; when multiple readers share an `ExecutionContext`, names must avoid accidental collisions.
- `@StepScope` gives each partition worker its own reader; never share one mutable singleton cursor reader across worker threads.
- `batchKey/sourceVersion` pin the source snapshot; `startInclusive/endExclusive` are **half-open** bounds. The partitioner must populate all four values in each worker's `ExecutionContext`.
- `ORDER BY record_id` is reliable for checkpoints only if `record_id` is unique within `(batch_key,source_version)`, the source is immutable, and the reader/driver supports clean restarts.

**Wiring into a real application:** the `staged_settlement` table (Section 23), `Partitioner`, `DataSource`, imports, domain transforms, transaction manager, and `JobRepository` belong to the rest of the project. This targets Spring Batch 5.x and does not imply every legacy builder/version shares identical signatures.

## 12. Externalize fetchSize in config rather than hardcoding during sweeps

~~~yaml
app:
  batch:
    reader:
      fetch-size: 500
      chunk-size: 200

# The properties below are application-defined,
# not Spring Batch built-in property names across every version.
~~~

Choose an explicit test sweep:

~~~text
fetchSize ∈ {50, 100, 500, 2000, 5000, 10000}
chunkSize = 200, fixed during the fetch benchmark phase.
gridSize  = 4, fixed in phase 1.
executor  = 4 active workers, fixed in phase 1.
~~~

In an **isolated fetch-size experiment**, vary only `fetchSize` while holding SQL, indexes, dataset, network RTT, JDBC driver, reader implementation, step retry policy, and pool sizing constant. If you also change `chunkSize` from 200 to 2000, gains from reduced commit overhead get misattributed to fetch size.

**You do not need to test every value in production**; this range is a starting sweep for small/staging benchmarks. You can use sparse search followed by refinement around the SLA-compliant region to cut test cost.

## 13. A worker Step with an independent chunkSize

~~~java
@Bean
Step importWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<StagedPayment> stagedPaymentReader,
        ItemProcessor<StagedPayment, NormalizedPayment> processor,
        ItemWriter<NormalizedPayment> writer,
        @Value("${app.batch.reader.chunk-size:200}") int chunkSize) {

    return new StepBuilder("importWorkerStep", jobRepository)
            .<StagedPayment, NormalizedPayment>chunk(
                    chunkSize, transactionManager)
            .reader(stagedPaymentReader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

With `fetchSize=500` and `chunkSize=200`, the driver **may** prefetch several hundred rows while the worker commits every 200 items. With `fetchSize=50`, a 200-item chunk **may** span multiple fetch groups. This is purely a mental model when fetch-size buffering is active; never deduce exact network round-trips from `chunkSize/fetchSize`.

**Transaction boundary:** `ItemWriter.write` executes within the chunk transaction, yet returning from `write` does not guarantee DB commit yet; count business effects from transaction outcomes/ledgers/reconciliation. The reader cursor connection may remain independent of chunk transactions and keep holding its result set if a chunk rolls back.

## 14. JdbcPagingItemReader: distinguishing pageSize and fetchSize

A paging reader emits multiple SQL queries with `LIMIT`/keyset semantics via a `PagingQueryProvider`. Two knobs exist:

- `pageSize`: how many rows **each page query** requests from the provider.
- `fetchSize`: where supported by API/driver, a hint for how JDBC fetches rows **within that page's result set**.

~~~text
JdbcPagingItemReader(pageSize=250)
   Query page 1: max ~250 rows
   Query page 2: max ~250 rows
   Query page 3: max ~250 rows

fetchSize=2000 does not turn page 1 into 2000 rows.
~~~

Spring Batch 5.x configuration pattern with a query provider:

~~~java
@Bean
@StepScope
JdbcPagingItemReader<StagedPayment> pagingReader(
        DataSource dataSource,
        PagingQueryProvider queryProvider,
        @Value("${app.batch.paging.page-size:250}") int pageSize) {

    return new JdbcPagingItemReaderBuilder<StagedPayment>()
            .name("stagedPaymentPagingReader")
            .dataSource(dataSource)
            .queryProvider(queryProvider)
            .pageSize(pageSize)
            .rowMapper((rs, rowNum) -> new StagedPayment(
                    rs.getString("batch_key"),
                    rs.getLong("record_id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
~~~

**Incomplete snippet:** `PagingQueryProvider` must configure `SELECT/FROM/WHERE`, a **unique sort key**, and query parameters for `batchKey`/range/snapshot. Never deploy an example missing a provider as a production reader. Do not treat `JdbcPagingItemReader` as "a cursor reader whose fetch size equals `pageSize`."

**When benchmarking paging:** sweep `pageSize` first in its own phase, measuring SQL query counts/plans and memory; only test driver fetch size if the API/version/provider exposes it and instrumentation confirms an actual effect.

## 15. Relationship among fetch size, page size, and chunk size by example

| Configuration | Primary significant effect | Risk |
| --- | --- | --- |
| Cursor F=50, chunk=200 | Many small fetch groups if driver streams | Round-trips/latency |
| Cursor F=500, chunk=200 | Can buffer data spanning multiple chunks | Memory/cursor connection |
| Cursor F=5000, chunk=200 | Fewer fetch groups if supported | Memory/GC, time-to-first-row |
| Paging page=100, chunk=200 | One chunk may span multiple pages | SQL query overhead |
| Paging page=1000, chunk=200 | One page can feed several chunks | Buffer/page memory |
| Paging page=1000, fetch=50 | Driver may fetch multiple groups within each page | Provider/driver dependent |

**Mistake to avoid:** setting all three to `1000` just to "synchronize sizes." Each number serves a **different layer**; optimal values can differ dramatically depending on row size, RTT, DB CPU, and transaction cost.

## 16. Partitions multiply active cursors

Spring Batch local partitioning:

~~~mermaid
flowchart TD
    M["Manager / Partitioner: gridSize 8"] --> E["TaskExecutor: 4 threads"]
    E --> P0["Worker P0: cursor F=2000"]
    E --> P1["Worker P1: cursor F=2000"]
    E --> P2["Worker P2: cursor F=2000"]
    E --> P3["Worker P3: cursor F=2000"]
    P0 --> DB[("Shared PostgreSQL")]
    P1 --> DB
    P2 --> DB
    P3 --> DB
    DB --> CP["Connection pool + DB server resources"]
~~~

With `gridSize=8` and executor max 4, **at most roughly four `StepExecution`s run concurrently** in this local model; remaining partitions wait. Raising executor threads to 8 increases total driver buffering and active server cursors/connections accordingly.

**Benchmark fetch size fairly:** hold active workers constant in phase 1. Only after narrowing candidate F on one worker should you test `F × workers`, because an F that works fine at W=1 can trigger memory or DB pool exhaustion at W=16.

## 17. Illustrative executor and grid configuration

~~~java
@Bean
ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("fetch-bench-");
    executor.initialize();
    return executor;
}

@Bean
TaskExecutorPartitionHandler partitionHandler(
        @Qualifier("importWorkerStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {
    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(8);
    return handler;
}
~~~

**Note:** `gridSize` is a partition-count hint passed to `Partitioner`; it does not raise max threads. If each worker holds a cursor connection, too small a DB pool causes starvation; if writers/`JobRepository` use separate datasources, budget **every pool**. There is no universal `Hikari.maximumPoolSize=gridSize` formula.

## 18. How long do server cursors hold resources?

Cursor reading typically has a long lifecycle:

~~~text
StepExecution start
    → reader.open()
    → connection / statement / resultset opened
    → reader.read() loops across many chunk transactions
    → worker finishes or errors
    → reader.close() / cleanup
~~~

Operational consequences can include:

- Connections held far longer than a single chunk commit.
- Server cursors/portals/transaction snapshots tied to reader and driver lifetimes.
- Large `ORDER BY` queries requiring sorts and temp disk spill regardless of `fetchSize`.
- If a worker stalls on CPU or DB writes, the reader cursor still occupies its connection while fetching nothing.
- With many partitions, worker readers hold many connections simultaneously.

**Do not tune `fetchSize` hoping to "release connections early"**: `fetchSize` only alters fetching; freeing connections/cursors sooner requires changing reader lifecycle/architecture (paging, sharding, shorter transactions, pre-materialized snapshots) when needed.

## 19. Reading large rows: SELECT columns and row mapping matter too

A `SELECT` such as:

~~~sql
SELECT * FROM huge_payment_staging
WHERE batch_key = :batchKey;
~~~

can pull **massive JSON/BLOB/TEXT columns** even when the processor only needs ID and amount. Fetching 500 rows of 50 KiB behaves completely differently from 500 rows of 300 B.

**Recommendations:**

1. `SELECT` only the columns actually needed for business transformation.
2. Use indexed predicates on `batchKey`, range bounds, and stable sort keys.
3. For huge LOBs, consider split fetches or streaming APIs; measure row sizes and JDBC driver handling.
4. Profile `RowMapper`: JSON parsing, `BigDecimal`, or date conversions can burn CPU even when the network is uncongested.
5. Measure p50/p95/p99 row sizes rather than assuming every row matches the average.
6. With sparse/skewed partitions, measure actual rows/partition, not just key-range width.

**Fetch size cannot fix a bad SQL query plan.** If the database full-scans or sorts millions of rows due to a missing index, raising F from 200 to 2000 will not cure the root cause.

## 20. Snapshot consistency during long-running cursors

A reader can only restart and parallelize reliably when source identity is stable. Common hazards:

- Input rows inserted, updated, or deleted while workers read.
- Under `READ COMMITTED`, two queries/pages can observe different states on a mutable source.
- Cursors and paging have distinct snapshot semantics depending on DB isolation, transactions, and reader lifecycles.
- Raising F does not turn a mutating table into an immutable snapshot.
- Retries after rollback can reprocess the same row; writers must be idempotent.

**Example:** `recordId` 101 is deleted and a new `recordId` 102 is inserted during paging. If a reader uses offset pagination without a stable snapshot, rows shift and cause **skips or duplicates**. This is not a `fetchSize` bug, yet benchmarking fetch on a mutable source ruins comparability.

**Solution:** immutable staging tables/files/object manifests with versions, stable sort keys, fixed partition bounds, and business reconciliation. On PostgreSQL, appropriate transaction/snapshot isolation is an option, weighed against long-lived snapshot/connection pressure—never extend transaction lifetimes indefinitely just for easier benchmarks.

## 21. Restarts/checkpoints do not rely on a specific fetchSize

`JdbcCursorItemReader` is an `ItemStream` that saves its read position/state in `ExecutionContext` when `saveState(true)` is set. **`fetchSize` is not the checkpoint offset**; it only hints how many rows to fetch at a time. If a worker commits 1,000 logical items and crashes after the driver prefetched 2,000 rows, client buffering **does not mean 2,000 rows were business-committed**.

~~~text
Cursor fetch buffer may have delivered rows 1..2000 to client.
Worker processes/chunk-commits rows 1..1000.
Worker JVM dies at row 1050.

Restart must rely on committed checkpoints/source snapshots,
not on "how many rows JDBC fetched into RAM."
~~~

**Checks:**

1. `StepExecution` metadata/chunk checkpoints update per `JobRepository`/transaction manager semantics.
2. Cursor reader position restores cleanly during `open(ExecutionContext)` in the new `JobExecution`.
3. Some rows may be **reprocessed** if checkpoints and business DB commits are not strictly atomic; writers must be replay-safe.
4. Across multiple partitions, each worker `StepExecution` keeps isolated state; never share one mutable cursor reader.
5. Input snapshot/version, range bounds, and sort keys must stay **unchanged** between failure and restart.
6. Never change partitioning strategy/`gridSize` on the same `JobInstance` simply because a new fetch-size benchmark ran faster.

**Never claim `saveState(true)` alone guarantees exactly-once business effects.** It participates in framework checkpoint/restart, independent of sink idempotency and distributed delivery.

## 22. FetchSize vs. transaction/rollback blast radius

Suppose `chunkSize=200` and `fetchSize=2000`. A chunk failing at item 180 rolls back per fault-tolerant step policy; it **does not automatically roll back all 2000 prefetched rows**. Conversely, with `chunkSize=2000` and `fetchSize=200`, one chunk spans multiple fetch batches inside a much larger transaction.

| Change | Primary direct impact | Risk |
| --- | --- | --- |
| Raise `fetchSize` | Driver cursor/network buffering | Heap, first-row latency, server cursor behavior |
| Raise `chunkSize` | Items per transaction commit | Lock duration, rollback/retry blast radius |
| Raise `pageSize` | Rows per page query and paging state | Page buffers/query cost |
| Raise `gridSize` | Logical partition count | Metadata/skew/coordination |
| Raise worker pool | Concurrent requests/cursors | DB connections, CPU, GC, locks |

**Never use `fetchSize` to fix transaction timeouts** caused by writer lock contention. If fetching is fast while commits stall, the DB writer rather than the fetch hint is the bottleneck.

## 23. SQL fixture for reproducible benchmarks

~~~sql
CREATE TABLE staged_settlement (
    batch_key     VARCHAR(120) NOT NULL,
    source_version VARCHAR(100) NOT NULL,
    record_id     BIGINT NOT NULL,
    tenant_id     VARCHAR(100) NOT NULL,
    amount        NUMERIC(18,2) NOT NULL,
    payload_hash  VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, source_version, record_id)
);

CREATE TABLE settlement_output (
    benchmark_run VARCHAR(120) NOT NULL,
    batch_key     VARCHAR(120) NOT NULL,
    source_version VARCHAR(100) NOT NULL,
    record_id     BIGINT NOT NULL,
    net_amount    NUMERIC(18,2) NOT NULL,
    payload_hash  VARCHAR(128) NOT NULL,
    PRIMARY KEY (benchmark_run, batch_key, source_version, record_id)
);

-- Source PRIMARY KEY already creates a B-tree index covering
-- (batch_key, source_version, record_id); inspect execution plans
-- before adding extra indexes.
~~~

**Why include `benchmark_run` on output?** Each benchmark run reads the identical source snapshot while writing to **an isolated output namespace**, preventing subsequent runs from becoming duplicate no-ops that appear artificially fast. In production, business/idempotency keys belong to **logical effects** and source/version, not random benchmark run IDs; `benchmark_run` is strictly for test isolation.

### Reader SQL must pin source version

~~~sql
SELECT batch_key, record_id, amount
FROM staged_settlement
WHERE batch_key = :batchKey
  AND source_version = :sourceVersion
  AND record_id >= :startInclusive
  AND record_id < :endExclusive
ORDER BY record_id;
~~~

`JdbcCursorItemReader` in Section 11 passes `sourceVersion` from the worker `ExecutionContext`; the partitioner must propagate the immutable snapshot version from `JobParameters`/manifest to every worker. Never filter solely by `batchKey` and hope every row matches the right snapshot.

## 24. Idempotent writer before benchmarking

Suppose a pure transformation `netAmount=amount * 0.95` rounded per business rules; a PostgreSQL writer might use conflict handling:

~~~sql
INSERT INTO settlement_output
    (benchmark_run, batch_key, source_version,
     record_id, net_amount, payload_hash)
VALUES
    (:run, :batchKey, :sourceVersion,
     :recordId, :netAmount, :payloadHash)
ON CONFLICT (benchmark_run, batch_key, source_version, record_id)
DO NOTHING;
~~~

**This is only part of idempotency.** If a duplicate key arrives with a different `netAmount` or `payloadHash`, `DO NOTHING` silently hides bugs; production and benchmark correctness gates must **compare existing values against expected ones**, or use a transactional business operation ledger/conditional `UPSERT` with conflict detection. In balance-updating transactions, `DO NOTHING` on an auxiliary table is insufficient unless the same transaction guards the business effect.

**Important for benchmarks:** `readCount` and `writeCount` do not always equal **newly committed logical rows**; a writer can skip/no-op/conflict. Only measure configuration speedup across runs passing **input-output equality** per contract.

## 25. Designing a controlled fetchSize benchmark

| Factor | Held constant in phase 1 | Why |
| --- | --- | --- |
| Source | 5M-row snapshot, identical keys/values/checksum | Constant workload |
| SQL | Identical `WHERE`/`ORDER BY` and query plan | Avoid confusing index gains |
| JDBC driver | Identical version/cursor flags | Consistent fetch-hint behavior |
| Reader | `JdbcCursorItemReader` | Avoid mixing paging/cursors |
| Chunk | `chunkSize=200` | Stable commit frequency/rollback scope |
| Partitions | `gridSize=4`, fixed ranges | Stable partition scheduling |
| Workers | 4 active threads | Constant active cursor count |
| DB pool | Identical limits and pool config | Equal pool contention |
| Network | Identical RTT/bandwidth/topology | Comparable round-trip costs |
| Writer | Identical business SQL and target layout | Comparable output timing |
| Error policy | Identical retry/skip/fail rules | Avoid confusing retry amplification |
| Candidate F | 50, 100, 500, 2000, 5000, 10000 | Independent variable |

**Execution order:** preflight → recorded warm-up → one F config → reconciliation → save metrics/run report → cleanup/isolate output → next config. Repeat multiple times and **alternate/randomize F order** to avoid cold-cache bias; choose repetitions based on observed variance.

You do not necessarily have to flush OS page caches if benchmarks mirror warm-cache production; simply apply **the exact same cache policy** to every config and document it clearly. Shut down competing services or log background load, avoiding comparisons between midnight runs and peak-hour runs.

## 26. Measuring the right timing milestones

~~~text
Job start
  Reader open + execute SELECT
    First ResultSet.next / first item ready
      Subsequent read() durations (fetch groups appear here)
        ItemProcessor
          ItemWriter SQL + transaction commit
            StepExecution complete
              Reconciliation/publication complete
~~~

Measure at minimum:

- `reader.open.duration` and **time-to-first-item**: do large fetch buffers/sorts/query startup delay the first row?
- `reader.read.duration` (sampled or aggregated histogram): `read()` latency including waits for the next driver fetch batch.
- `worker.chunk.duration`: end-to-end chunk time, separating reader/processor/writer.
- `db.connection.acquire.duration` and `db.query/commit.duration`: are DB pools or locks bottlenecking?
- `job.makespan`: full job/validation/publication against SLAs.
- `business.committed.records_per_sec` and p95/p99 latencies: not just `readCount/s`.
- `heap.used/alloc_rate/gc.pause`, RSS, and direct/native memory if drivers allocate off-heap buffers.
- `active.readers`, `open.connections`, `executor.queued`, plus broker queue age if remote.

**Never add reader p99 + writer p99 and call it end-to-end p99:** tail observations may come from completely different chunks. Use instrumentation scoped to chunk/request identity and proper histograms.

## 27. Measuring read() duration without per-record logging

On multi-million-row jobs, per-item logging or timers with high-cardinality tags can make observability dominate benchmark cost. An aggregating adapter (illustrative, holding no business state):

~~~java
final class TimedItemReader<T> implements ItemStreamReader<T> {
    private final ItemStreamReader<T> delegate;
    private final LongAdder totalReadNanos = new LongAdder();
    private final LongAdder successfulReads = new LongAdder();
    private final LongAdder readCalls = new LongAdder();

    TimedItemReader(ItemStreamReader<T> delegate) {
        this.delegate = delegate;
    }

    @Override
    public T read() throws Exception {
        long started = System.nanoTime();
        try {
            T item = delegate.read();
            readCalls.increment();
            if (item != null) {
                successfulReads.increment();
            }
            return item;
        } finally {
            totalReadNanos.add(System.nanoTime() - started);
        }
    }

    @Override
    public void open(ExecutionContext context) {
        delegate.open(context);
    }

    @Override
    public void update(ExecutionContext context) {
        delegate.update(context);
    }

    @Override
    public void close() {
        delegate.close();
    }

    long totalReadNanos() { return totalReadNanos.sum(); }
    long successfulReads() { return successfulReads.sum(); }
    long readCalls() { return readCalls.sum(); }
}
~~~

This snippet uses Spring Batch's `ItemStreamReader` and `ExecutionContext`; match imports and exception signatures to your version. **Do not equate `totalReadNanos()` with pure network time:** it includes `RowMapper`, driver decoding, and everything inside `delegate.read()`. `LongAdder` reduces contention when threads update counters, yet **the delegate reader is still not thread-safe**; place the wrapper inside `@StepScope`/per-worker rather than sharing one singleton cursor across threads.

**Limitation:** these aggregate counters **do not reset automatically between runs** if the bean is reused; instantiate a fresh reader/wrapper per run and capture snapshots at step end. Measure first-row/open duration and timeouts separately, and never compare `System.nanoTime()` across separate JVMs.

## 28. PostgreSQL: verifying actual fetch mode

Verification protocol:

1. In an **integration environment**, match production's pgjdbc version/config and a representative source query.
2. Observe connection `autoCommit`/transaction state **right when `reader.open()` runs**, rather than guessing from another transaction manager or global defaults.
3. Set `fetchSize=100`, run a few thousand rows, and measure heap, time-to-first-row, and read durations.
4. Set `fetchSize=2000` on the identical source and conditions; compare server/client evidence of fetch batch counts and memory.
5. If both values behave identically, check whether the driver **actually entered cursor mode** or ignored the hint and materialized everything upfront.
6. When testing `autoCommit`/extended-cursor settings, confirm business commit/checkpoint semantics stay intact via rollback/restart tests.

**Never enable verbose DEBUG logging across all 5 million rows during main timing benchmarks.** Use a small diagnostic run to confirm wire protocol behavior, then disable verbose logs during performance runs so log I/O does not skew latencies.

## 29. Testcontainers verifies driver behavior, not full load capacity

An integration test can use PostgreSQL Testcontainers and a Spring Batch reader on a **fixture of a few thousand rows**:

~~~java
@Test
void positiveFetchSizesReadSameOrderedKeys() throws Exception {
    List<Long> expected = LongStream.range(0, 10_000)
            .boxed().toList();

    List<Long> small = executeReaderWithFetchSize(50);
    List<Long> large = executeReaderWithFetchSize(2000);

    assertEquals(expected, small);
    assertEquals(expected, large);
    assertEquals(new HashSet<>(expected).size(),
                 new HashSet<>(small).size());
}
~~~

`executeReaderWithFetchSize` is a **fixture helper you must implement** with DB seeding, reader open/read/close, and connection wiring. This test proves **key-level correctness** across two fetch sizes—it does not prove block fetching occurred or which is faster. Verify `autoCommit`/cursor conditions and protocol evidence separately, and run performance tests outside standard CI with production-like resources.

### Source-error and reader-exception tests

- Query timeout mid-cursor read.
- DB connection drop mid-`ResultSet`.
- Process kill after several chunk commits.
- Reader exception on a malformed row (mapping/decimal/null).
- Driver/server restart invalidating the open cursor.
- Job restart on the same `JobInstance`/snapshot with an idempotent writer.

**Never add `skip(Exception.class)` just to turn benchmarks "green."** Skip/fail/retry rules must honor business contracts; when skips are permitted, enforce quarantine and data-quality gates.

## 30. Post-run reconciliation SQL

Assuming `netAmount=ROUND(amount*0.95,2)` and a 1-to-1 valid input-to-output mapping:

~~~sql
-- Missing outputs for the source snapshot:
SELECT s.record_id
FROM staged_settlement s
LEFT JOIN settlement_output o
  ON o.batch_key = s.batch_key
 AND o.source_version = s.source_version
 AND o.record_id = s.record_id
 AND o.benchmark_run = :benchmarkRun
WHERE s.batch_key = :batchKey
  AND s.source_version = :sourceVersion
  AND o.record_id IS NULL;

-- Outputs not belonging to the source snapshot:
SELECT o.record_id
FROM settlement_output o
LEFT JOIN staged_settlement s
  ON s.batch_key = o.batch_key
 AND s.source_version = o.source_version
 AND s.record_id = o.record_id
WHERE o.benchmark_run = :benchmarkRun
  AND o.batch_key = :batchKey
  AND o.source_version = :sourceVersion
  AND s.record_id IS NULL;

-- Wrong values or mismatched content hashes:
SELECT s.record_id, s.amount, o.net_amount
FROM staged_settlement s
JOIN settlement_output o
  ON o.batch_key = s.batch_key
 AND o.source_version = s.source_version
 AND o.record_id = s.record_id
WHERE o.benchmark_run = :benchmarkRun
  AND s.batch_key = :batchKey
  AND s.source_version = :sourceVersion
  AND (
       o.net_amount <> ROUND(s.amount * 0.95, 2)
       OR o.payload_hash <> s.payload_hash
  );
~~~

**Expected result:** all three queries return 0 rows when every input produces an output and `payload_hash` semantics match. With filters/skips/one-to-many outputs, adapt checks to **expected outcome classes** and true cardinality rather than relying on bare `COUNT(*)` alone. Only runs with valid `JobExecution`/`StepExecution` status **and** PASS reconciliation enter the decision benchmark table.

## 31. Hypothetical benchmark results table

**Figures below solely illustrate how to read results**, not executed measurements or recommended defaults. Assume 5 million records, four active readers, chunk=200, **verified** server cursor mode, identical source/target states, and every run passing correctness gates:

| Fetch size F | Median job elapsed | Business throughput | Time-to-first-item p95 | Peak JVM heap | Notes |
| ---: | ---: | ---: | ---: | ---: | --- |
| 50 | 1,000 s | 5,000 records/s | 60 ms | 0.9 GiB | Many fetch groups |
| 100 | 750 s | ~6,667 records/s | 75 ms | 1.0 GiB | Lower network overhead |
| 500 | 550 s | ~9,091 records/s | 95 ms | 1.1 GiB | Significant improvement point |
| 2,000 | 520 s | ~9,615 records/s | 140 ms | 1.5 GiB | Throughput starts saturating |
| 5,000 | 525 s | ~9,524 records/s | 230 ms | 1.9 GiB | More memory, minimal gain |
| 10,000 | 565 s | ~8,850 records/s | 450 ms | 2.4 GiB | Hypothetical GC/memory pressure |

**Interpretation:** F=500 or F=2000 may outperform F=10000 here because throughput is similar while first-row latency and heap stay lower. F=2000 looks ~5.5% faster than F=500 in these hypothetical figures; repeat runs to confirm whether the gap exceeds **run-to-run variability**.

**Never treat this table as a "standard Spring Batch tuning baseline."** Different drivers, networks, JDBC connection modes, row sizes, CPU pressure, sort costs, and DB server constraints yield different curves.

## 32. Do not simply pick the F with the highest records/s

A valid configuration must pass multiple criteria:

~~~text
Correctness:
  Accurate Job/Step outcomes
  Input→output reconciliation PASS
  Retries/restarts do not duplicate logical effects

Performance:
  Job deadline met
  Committed throughput met
  Time-to-first-result / p99 read/chunk latency within SLO

Resources:
  Heap/GC headroom available
  DB connections and cursor pressure within budget
  No starvation of co-located workloads
~~~

**Pareto frontier:** a configuration not dominated by another that is **both faster and lower in latency/memory/resource cost** on meaningful criteria. If F=2000 beats F=500 by only a few percent while raising heap by 40%, F=500 may be the safer production choice under higher concurrency.

**Important:** size F for both **steady-state** and **worst-case rows**, not just average row size; a handful of large-blob rows can push p99 memory past budget.

## 33. When raising fetch size produces no speedup

| Observation | Likely cause | How to verify |
| --- | --- | --- |
| F=100 and F=2000 show nearly identical heap/throughput | Driver ignores hint / no server cursor | Inspect `autoCommit`/cursor config, driver protocol evidence |
| First row very slow at both F values | Poor SQL scan/sort/index | `EXPLAIN`, query duration, disk I/O |
| Reader is fast yet job stays slow | Processor/DB writer is the bottleneck | Per-stage durations, commit latency |
| Raising F spikes heap/GC sharply | Driver buffered rows/large payloads | Allocation/heap profile, row sizes |
| Raising F increases DB pool pending waits | Long-lived cursor connections, small pool | Active/pending/acquisition time, reader lifecycle |
| Changing F stretches `StepExecution` with low DB CPU | Locks/idle waits/executor queue/slow consumer | Worker spans, thread states, pool metrics |
| Paging reader ignores F changes | `pageSize`/query already bounds results | SQL/page query counts, provider behavior |
| Remote workers show no gain | Network/broker/remote DB congested | Queue age, worker CPU, DB locality |
| p99 spikes while mean stays steady | Memory bursts, GC, large rows, or slow fetch batch | Per-item/step latency histograms |
| Repeated runs fluctuate wildly | Cache/network/CPU interference | Randomize runs, log load, increase sample size |

**Diagnostic order:** first prove the fetch hint **actually took effect**, then locate the new bottleneck; if the writer consumes 90% of wall time, halving reader time barely moves total elapsed time. Never keep cranking F up reflexively when DB locks already dominate.

## 34. Query plans and indexes can matter far more than F

In PostgreSQL, inspect the query plan on a **test/staging snapshot**:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT record_id, amount
FROM staged_settlement
WHERE batch_key = 'bench-2026-11'
  AND source_version = 'v3'
  AND record_id >= 100000
  AND record_id < 200000
ORDER BY record_id;
~~~

`EXPLAIN ANALYZE` **actually executes the query**; on large tables it consumes significant resources, so never run it casually on production DBs during peak hours. Look for index range scans vs. heap fetches, sorts/disk spills, row estimates, and buffer hits/reads. If the query sorts millions of rows or full-scans, fewer network fetch groups will not cure elapsed time.

**Distinction:** server-side cost vs. server-to-client transfer cost. `EXPLAIN ANALYZE` primarily reflects the server execution plan; it **does not fully measure transmitting and mapping the `ResultSet` inside the JVM**, so end-to-end reader instrumentation remains essential.

### Reading unneeded columns is wasted "fetching" too

`SELECT *` pulls JSON/LOB fields unused by business logic. Use narrow projections, index filter/sort columns, keep `RowMapper` lean, and only then tune F. Changing projections or indexes is **a separate experiment**—avoid changing SQL and F in the same run.

## 35. Combining fetch size with concurrency after isolation

After shortlisting candidate F at workers=1 or fixed W=4, build a matrix:

| FetchSize | Active workers | Raw buffer estimate at 1 KiB/row | Question |
| ---: | ---: | ---: | --- |
| 500 | 1 | ~0.49 MiB | Single-reader baseline |
| 2000 | 1 | ~1.95 MiB | Does it reduce fetch overhead? |
| 500 | 8 | ~3.9 MiB | Do 8 cursors contend on pool/DB? |
| 2000 | 8 | ~15.6 MiB | Does heap/GC still have headroom? |
| 5000 | 16 | ~78.1 MiB | How does row-size p99 swing memory? |

**Numbers are illustrative multiplications**, not real Java object overhead or driver buffering. Never assume a fixed ratio between F and heap-resident rows. When varying both W and F, run a structured multi-variable experiment to analyze **interactions**, rather than attributing everything solely to `fetchSize`.

In remote partitioning, **total memory spreads across worker JVMs**, while shared DB/server connection pressure accumulates centrally. The manager may hold almost no `ResultSet` data if workers read the source directly; do not charge all worker buffers to manager heap.

## 36. Failure modes to watch when fetchSize is large

| Scenario | Safe way to test | What to verify |
| --- | --- | --- |
| Huge F + wide rows | Fixture with a few % large blobs/JSON | Bounded heap/GC, no sudden OOM |
| Cursor query timeout | Inject tight deadline in staging | Job `FAILED`/retried per policy, no fake `COMMITTED` |
| Network drop between fetch groups | Proxy/network fault test | Exception, cleanup, clean restart |
| DB restart mid-`ResultSet` | Kill test DB container | Reader fails; partial commits reconciled |
| Worker JVM kill mid-chunk | Kill child process with handshake | Replay-safe business effects |
| Worker kill after DB commit before checkpoint | Failure hook with commit evidence | Idempotent writer and recovery policy |
| One partition with 50× larger rows | Skewed dataset | Active reader memory and tail metrics |
| Source version changes on restart | Alter staging snapshot in test | Detect mismatch; never read wrong checkpoint |
| DB pool exhausted | Intentionally shrink pool | Bounded timeout/alert, no hang |
| Multiple partition readers sharing singleton | Intentionally bad test config | Detect race/cursor corruption |
| Driver fetch hint ignored | Toggle `autoCommit`/driver mode in test | Diagnostics clearly expose lack of streaming |
| `RowMapper` throws on an item | Inject conversion error | Skip/quarantine/fail per policy, zero lost rows |
| Non-unique paging provider sort key | Duplicate sort values | Test skips/duplicates on restart |

**Never treat `throw new RuntimeException()` in a processor as equivalent to a worker JVM crash.** Process crashes leave cursors, broker ACKs, and `StepExecution` metadata in very different states. Every test must specify **the exact failure point and which resources already committed**.

## 37. When to change architecture instead of raising F further

Warning signs:

1. DB server query plans or source I/O are the bottleneck, not network round-trips.
2. Business writer/transaction commits dominate job elapsed time.
3. Long-running cursors hold connections for hours and starve the pool.
4. One worker sequentially reads a massive file/table while other CPUs sit idle.
5. Mutable sources break checkpoint/paging reliability.
6. Remote workers trigger excessive shared DB scans or poor data locality.

**Better architectural alternatives:**

- Index/query tuning and selecting only required columns.
- Range partitioning with `@StepScope` readers and stable source snapshots.
- `JdbcPagingItemReader` with unique sort keys when cursor connection lifetimes are problematic.
- Pre-materialized immutable files, object-storage manifests, or bulk ingestion when data locality/throughput demands it.
- Writer JDBC batching, eliminating lock hot spots, staging per worker then merging.
- Connection-pool/DB resource sizing from metrics rather than matching `gridSize` blindly.

**Do not switch to paging just because "cursors are slow"**: paging executes many SQL queries and can be slower or inconsistent on mutable sources. Re-benchmark end-to-end and verify fault/restart semantics for any new architecture.

## 38. Runbook: tuned fetch size, yet the job stays slow

1. **Confirm the symptom:** is job makespan, reader time, first-row latency, p95/p99, heap, or DB connection wait degrading?
2. **Verify data integrity:** are source snapshot/version, row-size distribution, query filters, and output reconciliation valid?
3. **Verify effective config:** which reader (`Cursor` or `Paging`), actual `fetchSize`, driver version, and statement/connection settings?
4. **If PostgreSQL:** do cursor/transaction/`autoCommit` meet batch-fetching requirements? Verify with protocol evidence, not YAML alone.
5. **Inspect SQL plan:** index range scans, `ORDER BY`, sort spills, LOB columns, and database I/O.
6. **Measure pipeline stages:** reader open/next, processor CPU, writer DB commits, `JobRepository` metadata, and publication.
7. **Inspect concurrency:** active workers/cursors, executor queues, `gridSize`, Hikari active/pending, DB server connections.
8. **Inspect memory/GC:** driver buffers, allocation rates, large rows, and RSS.
9. **Measure network:** RTT, byte throughput, broker/backpressure if remote, and fetch group counts where instrumented.
10. **Run controlled F sweep:** fix chunk/grid/workers/input/SQL, repeat runs, and alternate order.
11. **Pick by SLO/correctness:** complete business output, p99 and memory within budget, recovery tests PASS.
12. **Document decision:** selected F, evidence, rollback triggers, and re-benchmark criteria.

### Scenario A — differing fetchSizes produce identical elapsed times

~~~text
F=100:   900 s, heap 1.2 GiB
F=5000:  895 s, heap 1.2 GiB
PostgreSQL reader connection has autoCommit=true;
client still buffers results similarly in both tests.

=> Inspect cursor mode/driver behavior.
   Do not conclude fetchSize=5000 is optimal.
~~~

### Scenario B — read throughput jumps, yet total job stays flat

~~~text
Read throughput: 30k → 60k rows/s
Writer committed throughput: ~12k records/s
DB lock wait p99: high
Job elapsed: no meaningful drop

=> Writer/DB is the bottleneck. Stop raising F.
   Optimize SQL/locking/chunk/connection budgets in a separate phase.
~~~

### Scenario C — job speeds up in test, then OOMs in production

~~~text
Test: F=10000, W=1, median rows 600 B, heap OK.
Prod: F=10000, W=16, row size p99 250 KiB.
Heap/GC/driver buffer pressure spikes abruptly.

=> Benchmarks must account for F × active readers × row size tail.
   Lower F/W, trim wide columns, add memory headroom.
~~~

**Never modify global JDBC auto-commit, query transaction isolation, datasource pools, or `StepExecution` metadata in production without design and recovery tests.** Tuning fetch size is an operational change affecting connection behavior and performance—never break commit semantics just to post faster benchmark numbers.

## 39. FetchSize in remote partitioning and remote chunking

When moving from local to distributed processing, **where the reader runs** dictates where `fetchSize` must be configured and measured:

| Architecture | Where the reader usually runs | Where `fetchSize` takes effect | Additional checks |
| --- | --- | --- | --- |
| Local partitioning | Each worker `StepExecution` in manager JVM | Each local worker reader | Executor pool, shared DB connections |
| Remote partitioning | Each worker JVM per partition `ExecutionContext` | **Worker JVMs**, not just the manager | Aggregate DB connections across pods, source locality |
| Remote chunking | Manager usually owns `ItemReader`, dispatches chunks | **Manager reader** | Manager read rate, chunk dispatch/backpressure, broker |
| Multi-threaded step | Reader/`StepExecution` in one JVM across chunks | Reader `ResultSet` if using JDBC | Shared-reader thread safety, checkpoints |
| Parallel steps | Whichever step owns the reader | Each individual reader bean | Flow joins, shared datasource capacity |

**Remote partitioning:** setting `fetchSize` only in the manager's `application.properties` may **change nothing** if worker services use separate configs and open JDBC `ResultSet`s themselves. Verify effective configs, driver/auto-commit settings, and pod memory on worker pods.

**Remote chunking:** raising `fetchSize` can accelerate the manager reader while worker DB writers remain the bottleneck; if dispatch is unbounded, broker backlogs and record-to-visible latency rise despite impressive `readCount/s`. Fetch hint is neither message chunk size nor broker prefetch.

**Multi-threaded step:** even with an optimal `fetchSize`, a stateful singleton `JdbcCursorItemReader` generally cannot be shared safely across threads. Isolate readers per partition or synchronize state by design; guarding reads behind one coarse lock caps scaling and alters checkpoint/restart behavior.

## 40. Auditable benchmark report template

Each run must capture effective configuration and verified results from a **confirmed data source**, rather than filling in assumed defaults:

~~~yaml
# Illustrative report, NOT a Spring Boot configuration.
runId: fetch-benchmark-F500-run3
experiment: cursor-fetch-size-fixed-workload
application:
  java: "17"
  springBatch: "5.x"
  jdbcDriver: "pgjdbc version from actual runtime"
  readerType: JdbcCursorItemReader
  workerRole: local-partition-worker
input:
  batchKey: synthetic-settlement-2026-11
  sourceVersion: immutable-v3
  expectedRecords: 5000000
  sourceManifestHash: "record-actual-checksum-here"
configuration:
  fetchSize: 500
  chunkSize: 200
  gridSize: 4
  maxActiveWorkers: 4
  jdbcAutoCommitAtReaderOpen: "actual observed value"
  serverCursorVerified: "true/false, with evidence"
  dbPoolLimit: "observed configuration"
results:
  jobBatchStatus: COMPLETED
  sourceRowsCovered: "actual observation"
  committedLogicalRecords: "actual observation"
  wallTimeSeconds: "actual observation"
  timeToFirstItemP95Millis: "actual observation"
  peakHeapMiB: "actual observation"
  dbConnectionPendingMax: "actual observation"
  reconciliation: "PASS/FAIL"
  restartTest: "PASS/FAIL/NOT_RUN"
~~~

**This is a custom report schema**, not a format emitted automatically by Spring Batch. When archiving reports, also include source query/schema/index versions, driver URL flags, CPU/memory limits, database topology, GC settings, network RTT, time window, raw repeated observations, and SLO targets.

### Comparing two runs

If both `fetchSize` and `autoCommit` differ, label the report **two-variable change**; never attribute outcomes solely to F. If source snapshot/version differs or input/output reconciliation FAILS, **exclude that run from configuration selection**.

## 41. Fetch-size tuning anti-patterns

| Mistake | Consequence | Replace with |
| --- | --- | --- |
| Treating `fetchSize` as items/transaction | Wrong commit expectations | Distinguish `chunkSize` and `fetchSize` |
| Treating `fetchSize` as SQL paging size | Expecting page queries to return more rows | Tune `pageSize` independently |
| Treating JDBC fetch as fixed network packet counts | Misjudged round-trips/bytes | Check actual driver/protocol behavior |
| Raising F to 100,000 without measuring heap | GC/OOM, rising tail latency | Sweep and inspect row-size distributions |
| Ignoring PostgreSQL `autoCommit`/cursor conditions | Driver materializes entire result | Verify effective reader connection |
| Setting global `autoCommit=false` blindly | Alters app-wide transaction semantics | Test controlled designs with regressions |
| Copying MySQL `Integer.MIN_VALUE` to other drivers | Non-portable/broken streaming mode | Driver-specific docs and config tests |
| Sizing memory from F while forgetting concurrency | Production heap far higher than staging | Budget across active readers × row bytes |
| Benchmarking H2 and deploying to PostgreSQL | Different query plans and driver behavior | Production-like DB/driver |
| Calling `readCount/s` committed throughput | Ignores retries/rollbacks/dedup | Business output reconciliation |
| Changing F, chunk, grid, and SQL together | Cannot isolate root cause | Controlled one-factor experiments |
| Re-running against a populated target | Duplicate no-ops fake higher speed | Isolate outputs per run |
| Testing restarts on mutable staging data | Shifted checkpoints cause skips/duplicates | Immutable snapshot + stable sort key |
| Sharing one cursor reader across threads | Races, corrupted cursors/`ExecutionContext` | `@StepScope` worker readers |
| Assuming big prefetch frees connections early | Cursor stays open until reader closes | Measure reader lifecycle/architecture |
| Tracking averages while ignoring p99 | Tail GC/wide rows go unseen | p50/p95/p99, heap, and queue age |
| Enabling verbose SQL logs during timing runs | Log I/O skews benchmarks | Separate small diagnostic runs |
| Skipping `StepExecution`/restart tests | Duplicate side effects after crashes | Idempotent writers + fault tests |
| Picking F from a single fastest run | Noise/cache bias | Repeats, alternating order, variance |
| Using large F to compensate for bad query plans | Fails to fix DB scan/sort bottlenecks | Tune indexes/queries first |

## 42. End-of-lesson practice exercise

**Context:** build a Java 17+/Spring Batch 5.x app with **immutable** PostgreSQL staging. Seed 100,000 rows for the integration profile and 5 million rows for the performance profile. Output tables have unique business keys and a replay-safe writer. A local-partitioning job uses `TaskExecutorPartitionHandler`, a `@StepScope` `JdbcCursorItemReader`, and `chunkSize=200`.

**Part A — correctness setup**

1. Create a staging source with `batchKey/sourceVersion/recordId`, including a subset of wide-payload rows and sparse/skewed distributions.
2. Verify half-open partition ranges with zero overlaps/gaps, unique query sort keys, and persisted `ItemStream` reader state.
3. For F=50 and F=2000, assert output key/value lists match expected results identically, not just counts.
4. Kill a worker mid-step, restart the same `JobInstance` with unchanged snapshot and partition map, and verify replay-safe outputs.

**Part B — verify driver fetching**

5. Use PostgreSQL Testcontainers/production-matching driver with brief diagnostic tracing; check `autoCommit`/cursor mode on the reader connection.
6. Compare F=50/500/2000 across a few thousand rows; observe read durations, time-to-first-row, and heap.
7. Test a config where the driver disables cursor mode; explain why changing F alters or fails to alter behavior.
8. Turn off verbose diagnostic logging before main throughput runs.

**Part C — performance sweep**

9. Hold SQL/indexes/driver, chunk=200, grid=4, executor=4, DB pool, and network constant.
10. Run F=50/100/500/2000/5000/10000, each with isolated output and the same source snapshot.
11. Alternate order and repeat runs; capture read elapsed, first-row time, job wall time, committed records/s, GC/heap, and DB pending waits.
12. Reconcile outputs after **every run**; disqualify any run failing correctness.
13. Pick two candidate F values; test at active workers=1/4/8 to uncover memory/DB pool interactions.
14. Run additional tests for wide-row outliers, DB disconnects, worker crashes, and partial chunk rollbacks.

**Part D — decision**

15. Present throughput vs. F curves alongside p99, time-to-first-row, memory, and variance.
16. Explain why higher F stops helping: ignored hint, saturated network, or writer bottleneck?
17. Recommend an F meeting **SLOs, memory headroom, and recovery correctness**; document config version and rollback conditions.

**Passing criteria:** concrete evidence of whether the driver honored or ignored fetch hints, fair benchmarks, zero missing/duplicate records, safe restarts, and data-backed tuning rationale. Never accept "F=5000 is best" solely from `readCount/s` of a single run.

## 43. Pre-production checklist

- [ ] Confirmed whether reader is `JdbcCursorItemReader`, `JdbcPagingItemReader`, or another implementation.
- [ ] Distinguished `fetchSize`, `chunkSize`, `pageSize`, writer JDBC batching, `gridSize`, and executor concurrency.
- [ ] Recorded exact driver version and database engine; verified fetch-hint behavior.
- [ ] For PostgreSQL, checked cursor/transaction/`autoCommit` **on the reader connection** rather than guessing from YAML.
- [ ] Avoided changing global connection `autoCommit`/transaction semantics without full regression tests.
- [ ] Reader SQL projects needed columns only, uses stable query plans/indexes, unique sort keys, and stable snapshots.
- [ ] Partitioned readers use `@StepScope`/isolated state; no thread-unsafe shared mutable cursors.
- [ ] Snapshot version/ranges persisted reliably in `StepExecution`/`ExecutionContext` for restarts.
- [ ] Fetch size driven by explicit config with range validation and logged in benchmark reports.
- [ ] Measured time-to-first-row, reader throughput, job elapsed time, and committed logical records/s.
- [ ] Measured heap/GC and row-size distribution, including wide-row outliers.
- [ ] Memory budget accounts for F × active readers × bytes/row plus driver/JVM overhead.
- [ ] Measured open cursors/connections, Hikari active/pending, timeouts, and DB server locks/CPU.
- [ ] Benchmark setup holds source/SQL/driver/chunk/grid/workers/network constant during isolation sweeps.
- [ ] Evaluated paging `pageSize` separately if using `JdbcPagingItemReader`.
- [ ] Each run uses distinct identifying `JobParameters`/output namespaces without re-running a `COMPLETED` `JobInstance`.
- [ ] Multiple runs repeated in alternating order, reporting median/variance and raw samples.
- [ ] SQL key/value/source-version reconciliation PASSED for every candidate run.
- [ ] Writer is idempotent; duplicate keys with differing payloads are detected rather than silently `DO NOTHING`.
- [ ] Retry/skip/fail and chunk commit outcomes remain accurate on reader/cursor errors.
- [ ] Tested DB disconnects, network failures, JVM crashes, restarts, and source snapshot mismatches.
- [ ] Verified effective `fetchSize` on worker JVMs for remote partitioning, and on the manager reader for remote chunking.
- [ ] Never confused broker ACKs/request dispatch with business commits or output publication.
- [ ] Metrics/logs avoid high-cardinality labels on record IDs or request IDs.
- [ ] Defined SLOs for throughput, p95/p99 latency, memory headroom, connection budgets, and rollback runbooks.
- [ ] Scheduled re-benchmarking whenever drivers/DB/indexes/schemas/queries, row-size distributions, or worker concurrency change.

**Key takeaway:** **tuning fetch size** optimizes **JDBC result fetching**, not transaction size or worker count directly. Picking an effective value requires knowing **whether the driver actually uses streaming/cursor-fetch**, measuring network and memory costs on real workloads, accounting for concurrency multipliers across active readers, keeping snapshots/checkpoints stable, and reconciling business outputs across retries and restarts. The best `fetchSize` is the one that **meets throughput and latency SLOs within memory and connection budgets, with headroom and verified correctness**—not necessarily the largest number.
