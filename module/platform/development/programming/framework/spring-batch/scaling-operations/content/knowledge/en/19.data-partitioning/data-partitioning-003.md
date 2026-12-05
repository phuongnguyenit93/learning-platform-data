# Time-Based Data Partitioning in Spring Batch

## Lesson Objectives

Many batch workloads have a natural time marker: transactions occurring on a given day, hourly logs, events by occurrence timestamp, invoices per accounting period, or data ingested monthly. **Time-based partitioning** assigns each worker an explicit time interval so multiple workers can process independently, rather than forcing a single sequential reader to scan the entire dataset.

This lesson belongs to the **Data Partitioning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. It focuses on scaling Spring Batch via **local/remote partitioning**, while connecting to multi-threaded steps, parallel steps, and distributed models. The emphasis is not merely on splitting data into enough parts, but on designing **time boundaries, queries, load balance, thread safety, retry/restart, and operations** grounded in real resources.

After completing this lesson, you will be able to:

- Choose the right timestamp for partitioning: event time, ingestion time, creation time, or business date.
- Design intervals that are **inclusive at the lower bound and exclusive at the upper bound** so there is no overlap or gap.
- Distinguish fixed UTC time windows from calendar days in a local timezone, including DST.
- Implement a **Partitioner** and a **`@StepScope` reader** so each StepExecution receives its own time window.
- Optimize queries, indexes, and partition counts according to actual data density.
- Handle late-arriving data, watermarks, snapshots, reruns/backfills, and idempotent writers.
- Evaluate local partitioning versus remote partitioning and source/target DB limits.
- Verify restarts, data correctness, and throughput when workers fail or data mutates.

## 1. What Is Time-Based Partitioning?

Suppose a batch job needs to process transactions occurring from day 1 through the end of day 7. With a single reader, all data would be read sequentially. With time-based partitioning, the manager creates **time windows** and assigns each window to a worker StepExecution.

~~~mermaid
flowchart TB
    M["Manager Step / Partitioner"]
    M --> A["Window A: Nov 01 → Nov 02"]
    M --> B["Window B: Nov 02 → Nov 03"]
    M --> C["Window C: Nov 03 → Nov 04"]
    M --> D["... subsequent windows"]
    A --> W1["Worker StepExecution A"]
    B --> W2["Worker StepExecution B"]
    C --> W3["Worker StepExecution C"]
    D --> W4["Worker StepExecution D"]
    W1 --> DB[("Time-indexed data source")]
    W2 --> DB
    W3 --> DB
    W4 --> DB
~~~

In Spring Batch, the **Partitioner does not query and transfer all items itself**. It typically generates **partition names and ExecutionContexts** describing the work units; the worker's reader actually fetches the data. Local partitioning executes worker steps on threads within one JVM. Remote partitioning dispatches execution requests to multiple JVMs, and workers independently read their assigned slice of data.

**Example logical ranges:**

| Partition | Start (inclusive) | End (exclusive) |
| --- | --- | --- |
| window-0 | 2026-11-01T00:00:00Z | 2026-11-02T00:00:00Z |
| window-1 | 2026-11-02T00:00:00Z | 2026-11-03T00:00:00Z |
| window-2 | 2026-11-03T00:00:00Z | 2026-11-04T00:00:00Z |

**Note:** these are days in **UTC**. If the business requires a "Vietnam timezone day" or a timezone with DST, the UTC boundaries will differ and must be converted intentionally.

## 2. Foundational Rule: Half-Open Time Intervals

Each partition owns an interval:

\[
W_i=[t_i,t_{i+1})
\]

This means:

- A record with timestamp **equal to t_i** belongs to the current window.
- A record with timestamp **equal to t_{i+1}** belongs to the next window.
- Two adjacent windows do not overlap if **the end of the previous window = the start of the next window**.

Corresponding query:

~~~sql
SELECT id, occurred_at, amount_cents
FROM source_events
WHERE occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive
ORDER BY occurred_at, id;
~~~

Avoid using:

~~~sql
-- DO NOT use when two windows are adjacent:
WHERE occurred_at BETWEEN :fromTime AND :toTime;
~~~

In SQL, **BETWEEN is typically inclusive on both bounds**. An event timestamped at exactly 12:00 would appear in both the 06:00–12:00 window and the 12:00–18:00 window if an inclusive upper bound is used.

Also avoid hardcoding end-of-day as `23:59:59.999`: timestamp precision may be microseconds/nanoseconds, and a calendar day in a local timezone may not be 24 hours long. Using **an exclusive upper bound equal to the start of the next window** is clearer and less error-prone.

### Proof of Non-Overlap and Completeness

Suppose we need to process the entire span:

\[
W=[T_{\mathrm{start}},T_{\mathrm{end}})
\]

We generate ordered boundary points:

\[
T_{\mathrm{start}}=t_0<t_1<\dots<t_n=T_{\mathrm{end}}
\]

If each partition receives \([t_i,t_{i+1})\), then:

- The union of the intervals equals \([T_{\mathrm{start}},T_{\mathrm{end}})\).
- The intersection of any two adjacent intervals is empty.
- Every timestamp within the assigned span falls into exactly one interval.

This establishes correctness **of the interval-splitting algorithm**. For real data to avoid loss or duplication, records must also have stable timestamps, queries must not miss rows, and writing/restarting must be handled properly.

## 3. Which Timestamp Should You Partition By?

Not every date/time column carries the same meaning. Before writing a Partitioner, lock down **the business time axis**.

| Time type | Meaning | Good fit for? | Risks |
| --- | --- | --- | --- |
| **Event time** (`occurred_at`) | When the business event actually occurred | Transaction, event, and log analytics | Late arrivals or retroactively edited event times |
| **Ingestion time** (`ingested_at`) | When the system received/stored the record | Batch-ingestion ETL, incremental loads | Differs from business date; arrival order != occurrence order |
| **Creation time** (`created_at`) | When the record was created in the source | Append-only table loads, system data | If imports/migrations rewrite old rows, does not reflect business time |
| **Update time** (`updated_at`) | When the record was last modified | Scanning recent changes | Records can migrate between partitions while the job runs |
| **Business date** (`business_date`) | Business period (ledger date, trade date) | Accounting, reconciliation, period close | Not necessarily a UTC instant or unique timestamp |

For example, a transaction happens at **23:58** but reaches the system at **00:04** the next day. If partitioned by **occurred_at**, it belongs to the previous business day. If partitioned by **ingested_at**, it belongs to the next day's ingestion batch. Either can be valid, depending on **which date semantics end users expect in the output**.

**Rules for choosing the time axis:**

1. Identify which date/time semantics the report or output must align with.
2. Verify whether the column is immutable or tracked with versioning.
3. Determine whether late-arriving events are allowed to revise past outputs.
4. Check timezone and timestamp precision in the source data.
5. Ensure queries can use an index on the chosen column.
6. Record the time window policy in JobParameters and operational logs.

Never pick `updated_at` as a partition key and silently assume a record's position remains fixed throughout the job. If a timestamp moves from window A to B while workers are reading, the record may be read twice or zero times depending on isolation level and execution timing.

## 4. UTC, Local Timezones, and DST

**Instant** represents a point on the UTC timeline. **LocalDate** represents a calendar date. These two types are not interchangeable.

For instance, a day in `Asia/Ho_Chi_Minh` starts at 00:00 Vietnam time, corresponding to **17:00 UTC the previous day** because the timezone is UTC+07 in this context. Queries for a "Vietnam calendar day" must not take a server running in UTC and slice at 00:00 UTC.

In timezones with **Daylight Saving Time (DST)**, a local calendar day can be **23 or 25 hours** long. Taking local midnight and adding `Duration.ofHours(24)` to find the next midnight produces wrong boundaries on DST transition days.

### The Right Way When Local Calendar Days Are Needed

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("America/New_York");
LocalDate businessDay = LocalDate.of(2026, 11, 1);

Instant fromInclusive =
        businessDay.atStartOfDay(businessZone).toInstant();

Instant toExclusive =
        businessDay.plusDays(1)
                   .atStartOfDay(businessZone)
                   .toInstant();
~~~

This code constructs the interval from **the start of this calendar day to the start of the next calendar day** under timezone rules, including DST transitions. On the fall-back day in the example region, this interval is 25 real hours long—which is accurate, not a partitioning bug.

**Contrast with 6-hour UTC windows:** when the requirement is "every six absolute hours," `Instant.plus(Duration.ofHours(6))` is appropriate. When the requirement is "by business calendar day/month," use `LocalDate`, `YearMonth`, and `ZoneId`, then convert bounds to `Instant`.

### Engineering Principles

- Store and compare timestamps with one consistent convention, typically UTC `Instant` or the equivalent DB type.
- Persist the **business `ZoneId`** explicitly if calendar days must be reconstructed, not just a numeric offset.
- Never infer timezone from the JVM's default timezone.
- Never parse ambiguous local times like `2026-11-01 01:30` in a DST transition zone without an offset or disambiguation rule.
- Check the JDBC driver, DB column type, and precision so time bounds are not silently altered during binding.
- When source data is pure `DATE`, partition by **LocalDate** and date predicates; do not force it into timestamps if there is no time-of-day component.

## 5. Sizing Windows by Data Volume, Not Just Calendar Units

A naive design might split by **day**, **hour**, **week**, or **month**. However, not every day contains the same number of records.

Suppose a table has this distribution:

| UTC Day | Event count | Estimated cost |
| --- | ---: | --- |
| Monday | 500,000 | Low |
| Tuesday | 700,000 | Medium |
| Wednesday | 4,000,000 | Very high |
| Thursday | 650,000 | Medium |
| Friday | 600,000 | Medium |

If you assign **one day per partition**, Wednesday's workload can hold up the entire job while the other four workers sit idle. This is known as **data skew / straggler**.

### Three Splitting Strategies

**1. Fixed-duration windows.** For example, every six UTC hours. Easy to name and reproduce; works well when data distribution is fairly uniform.

**2. Business-calendar windows.** For example, each day in a specified zone, or each accounting month. Outputs align cleanly with business boundaries for reconciliation, though load may be heavily skewed.

**3. Adaptive windows from histograms/counts.** Uses hourly/daily record counts or query estimates to pick bounds that balance items per partition. This can improve balance, but makes the Partitioner more complex and requires **freezing the split decisions** across restarts.

Do not assume more partitions are always faster: every StepExecution carries initialization, metadata, reader, connection, and callback overhead. Partitions that are too small inflate coordination cost; partitions that are too large leave a trailing worker holding up the job and make retries expensive.

### Adding a Secondary Key for a "Hot Time Window"

Some systems ingest millions of events within a few minutes, so splitting by hour alone is not enough. If the data allows, a hot window can be further split by **tenant, customer range, ID hash, or shard**. The partition key then becomes a pair:

\[
(\mathrm{timeWindow},\mathrm{shard})
\]

For example, `[12:00,13:00)` is split into four ID shards. You must prove that the combined predicates **cover the window completely without overlap**, and inspect the index/query plan: an expression like `MOD(id,4)` in `WHERE` may not utilize an index the way a simple ID range does.

## 6. Execution Flow in Spring Batch

In **partitioning**, the manager and workers have distinct responsibilities.

~~~mermaid
sequenceDiagram
    participant J as Job
    participant M as Manager Step
    participant P as Time Partitioner
    participant R as JobRepository
    participant W as Worker Step
    participant D as Source/Target DB

    J->>M: Launch manager
    M->>P: partition(gridSize)
    P-->>M: Map name → ExecutionContext
    M->>R: Manage worker StepExecutions
    M->>W: Dispatch window A
    M->>W: Dispatch window B
    W->>R: Load StepExecution / context
    W->>D: SELECT by [from,to)
    W->>D: Process + write in chunks
    W->>R: Checkpoint / status
    W-->>M: Worker completed/failed
    M-->>J: Aggregate status
~~~

In **local partitioning**, the manager usually dispatches work via a `TaskExecutor` to worker threads in the same JVM. In **remote partitioning**, a `PartitionHandler` or integration layer dispatches work to separate worker JVMs. Both architectures can reuse the same **Partitioner** and the same **StepExecutionContext** structure.

**Crucial point:** Spring Batch has no built-in knowledge of `businessDate`, `event_time` columns, or six-hour splits. The developer must implement the Partitioner and reader so each worker only reads its assigned slice.

## 7. Partition Names and ExecutionContext Must Be Stable

A Partitioner typically returns:

~~~text
time-0000 -> fromInclusive=2026-11-01T00:00:00Z
             toExclusive=2026-11-01T06:00:00Z

time-0001 -> fromInclusive=2026-11-01T06:00:00Z
             toExclusive=2026-11-01T12:00:00Z

time-0002 -> fromInclusive=2026-11-01T12:00:00Z
             toExclusive=2026-11-01T18:00:00Z
~~~

The name acts as an identifier that must remain **stable within the same JobInstance**. Lower/upper bounds are inputs to the StepExecution, not transient state living only on the Partitioner's call stack.

### Mistakes That Cause Data Loss on Restart

- Re-instantiating the Partitioner with `Instant.now()` and generating different windows on restart.
- Changing window duration when restarting the same JobInstance.
- Changing the server's default timezone between runs.
- Generating random UUID partition names instead of deterministic naming.
- Querying a new `MAX(event_time)` and extending the range without a cutoff policy.
- Changing reader ordering or filter predicates while keeping old checkpoints.
- Storing entire input payloads in ExecutionContext, making metadata huge and hard to serialize.

**Safer design:** the job receives `windowStart`, `windowEnd`, `timeZone`, or a **frozen** partition policy via JobParameters/metadata. On restart, the same partition identity must resolve to the exact same defined inputs. If you want to process a different period, launch a new JobInstance or a controlled backfill workflow.

## 8. Java Example: Partitioner Splitting Every Six UTC Hours

This example uses **Spring Batch 5.x, Java 17**. The two JobParameters `windowStart` and `windowEnd` are ISO-8601 UTC strings, for example:

~~~text
windowStart = 2026-11-01T00:00:00Z
windowEnd   = 2026-11-03T00:00:00Z
~~~

The 48-hour span is split into **8 six-hour partitions**, from `time-0000` to `time-0007`. If the final interval is shorter than six hours, it takes the remainder instead of rounding up past the boundary.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public Partitioner sixHourTimePartitioner(
        @Value("#{jobParameters['windowStart']}") String windowStart,
        @Value("#{jobParameters['windowEnd']}") String windowEnd) {

    Instant begin = Instant.parse(windowStart);
    Instant finish = Instant.parse(windowEnd);

    if (!begin.isBefore(finish)) {
        throw new IllegalArgumentException(
                "windowStart must be before windowEnd");
    }

    Duration width = Duration.ofHours(6);

    return gridSize -> {
        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();

        int index = 0;
        for (Instant from = begin;
             from.isBefore(finish);
             from = from.plus(width)) {

            Instant candidateEnd = from.plus(width);
            Instant to = candidateEnd.isBefore(finish)
                    ? candidateEnd : finish;

            ExecutionContext context = new ExecutionContext();
            context.putString(
                    "fromInclusive", from.toString());
            context.putString(
                    "toExclusive", to.toString());

            String name = String.format(
                    Locale.ROOT, "time-%04d", index++);
            result.put(name, context);
        }

        return result;
    };
}
~~~

### Why Use ISO Instant Strings?

- Strings are human-readable and easy to log and inspect.
- ExecutionContext only holds simple primitive/string types.
- Workers can parse them back to `Instant` and bind SQL parameters using the appropriate timestamp type.
- Independent of the process's default timezone.

### What Does gridSize Mean in This Example?

`gridSize` is passed by the framework to `Partitioner`. **The example above intentionally ignores `gridSize` when determining boundaries**: the partition count is determined by the span length and the six-hour width. This is valid, provided you understand that `gridSize(8)` on the manager **does not automatically enforce eight partitions** if the job runs over a different time span.

If you want `gridSize` to govern the window count, design a deterministic and exact division formula. Never use `gridSize` as a signal that alters partition boundaries based on worker JVM count during a restart.

**Illustration limits:** for huge spans, guard against excessive partition counts and `Instant.plus` representation bounds; production code should validate window width, max partition count, ISO timestamp inputs, and configurations that could generate too many StepExecutions.

## 9. @StepScope Worker Reader by Time Window

For the partitioner to take effect, the reader in the worker step must query using the exact boundary pair:

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

public record EventRow(
        long id,
        Instant occurredAt,
        long amountCents) {}

@Bean
@StepScope
public JdbcCursorItemReader<EventRow> timeWindowReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromInclusive']}")
                String fromInclusive,
        @Value("#{stepExecutionContext['toExclusive']}")
                String toExclusive) {

    Instant from = Instant.parse(fromInclusive);
    Instant to = Instant.parse(toExclusive);

    if (!from.isBefore(to)) {
        throw new IllegalArgumentException(
                "Invalid time window");
    }

    return new JdbcCursorItemReaderBuilder<EventRow>()
            .name("timeWindowReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, occurred_at, amount_cents
                 FROM source_events
                 WHERE occurred_at >= ?
                   AND occurred_at < ?
                 ORDER BY occurred_at, id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setObject(1, OffsetDateTime.ofInstant(
                        from, ZoneOffset.UTC));
                ps.setObject(2, OffsetDateTime.ofInstant(
                        to, ZoneOffset.UTC));
            })
            .rowMapper((rs, index) -> new EventRow(
                    rs.getLong("id"),
                    rs.getObject(
                            "occurred_at",
                            OffsetDateTime.class).toInstant(),
                    rs.getLong("amount_cents")))
            .saveState(true)
            .build();
}
~~~

This code assumes a PostgreSQL `occurred_at` column of type **TIMESTAMPTZ**, a JDBC 4.2+ driver supporting `OffsetDateTime` binding/reading, and corresponding record/infrastructure beans. This is a Spring Batch 5.x architectural pattern; to compile in a real Java file, place the record in a valid location and add the appropriate imports, class, and configuration.

**Why `@StepScope`?** Each worker StepExecution holds its boundary pair in its own ExecutionContext. A scoped target reader is created per step execution, preventing a singleton reader's cursor from being shared across multiple partitions.

**However, `@StepScope` does not mean per-thread:** if a worker step is configured with **multi-threaded chunks inside the same StepExecution**, threads can share **the same target reader**. To keep recovery straightforward, this example processes chunks sequentially within each partition; concurrency occurs **across partitions**.

### Conditions for a Restartable Reader

`saveState(true)` is only one piece of checkpoint design:

- The dataset must remain sufficiently stable while workers read and during restarts.
- `ORDER BY occurred_at, id` defines a total order, assuming `id` is a unique key.
- If late records arrive or timestamps mutate between passes, the checkpoint offset may no longer match the original dataset.
- The driver and DB must support cursors, transactions, and accurate timestamp retrieval for the column type.
- The writer must tolerate items/chunks being reprocessed.

When the source changes continuously, you may need snapshots, high-watermarks, or a different paging/checkpoint strategy. Never treat `@StepScope` or `saveState(true)` as an automatic guarantee that a job is safely restartable.

## 10. Idempotent Writer by Business Key

Time partitioning does not prevent a worker from reprocessing after a failure. When writing to a target table, design the writer with **safe-replay** semantics.

PostgreSQL example:

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import javax.sql.DataSource;

import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<EventRow> eventSummaryWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<EventRow>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO event_summary
                     (event_id, occurred_at, amount_cents)
                 VALUES (?, ?, ?)
                 ON CONFLICT (event_id) DO UPDATE SET
                     occurred_at = EXCLUDED.occurred_at,
                     amount_cents = EXCLUDED.amount_cents
                 """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.id());
                ps.setObject(2, OffsetDateTime.ofInstant(
                        item.occurredAt(), ZoneOffset.UTC));
                ps.setLong(3, item.amountCents());
            })
            .build();
}
~~~

This assumes `event_summary.event_id` has a **UNIQUE/PRIMARY KEY** constraint. Upsert fits when **writing the latest value** is the desired business outcome. If the writer **accumulates counters** or triggers payments/emails/HTTP calls, a simple upsert is insufficient: you need idempotency keys, a ledger, a transactional outbox, or transaction-level reconciliation.

A trickier case is **versioned event updates**. If an older replay overwrites newer data, "no duplicate rows" idempotency is still not enough. You may need `source_version` and a conditional update that only applies newer versions, paired with reconciliation.

## 11. Wiring the Worker Step, Manager Step, and TaskExecutor

Continuing from the beans above, an illustrative local partitioning configuration:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step timeWindowWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<EventRow> timeWindowReader,
        JdbcBatchItemWriter<EventRow> eventSummaryWriter) {

    return new StepBuilder(
            "timeWindowWorkerStep", jobRepository)
            .<EventRow, EventRow>chunk(500, transactionManager)
            .reader(timeWindowReader)
            .writer(eventSummaryWriter)
            .build();
}

@Bean
public TaskExecutor timeWindowExecutor() {
    ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(64);
    executor.setThreadNamePrefix("time-window-");
    executor.initialize();
    return executor;
}

@Bean
public Step timeWindowManagerStep(
        JobRepository jobRepository,
        @Qualifier("sixHourTimePartitioner")
                Partitioner timePartitioner,
        @Qualifier("timeWindowWorkerStep")
                Step workerStep,
        @Qualifier("timeWindowExecutor")
                TaskExecutor taskExecutor) {

    return new StepBuilder(
            "timeWindowManagerStep", jobRepository)
            .partitioner(
                    "timeWindowWorkerStep", timePartitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(taskExecutor)
            .build();
}
~~~

These are **configuration snippets paired with the examples above**, not a standalone project: the application still needs a `Job` bean, JobRepository, transaction manager, DataSource, schema, and Spring Batch dependencies. Bean methods must reside inside a valid `@Configuration` class or equivalent setup. Package/API names should be verified against your target Spring Batch version; this code targets **5.x**.

### Do Not Confuse These Three Parameters

| Parameter | Effect | Example |
| --- | --- | --- |
| **Window width** | Data size per partition | Six UTC hours |
| **Grid size** | Parameter passed by manager to Partitioner/handler; exact semantics depend on config | 8 |
| **Executor concurrency** | Number of local workers executing concurrently per pool and handler config | 4 threads |
| **Chunk size** | Target number of input items per transaction/chunk | 500 |

In the example, 48 hours produce eight partitions; four threads can process them in multiple waves. If the job receives 30 days of input, the Partitioner will generate **120 partitions**, even though `gridSize` remains 8. In that case, re-evaluate StepExecution counts, queues, metadata, worker sizing, and operational overhead.

**Thread safety:** the `@StepScope` reader is isolated per StepExecution. The singleton writer bean in the example should only be shared if its implementation and underlying resources support concurrent usage; if it holds a mutable per-partition buffer, give it its own scope or another state-isolation mechanism. Concurrent worker transactions can still contend inside the database.

## 12. Indexes and Queries Determine the Value of Time Partitioning

Time-based partitioning only pays off when the DB can efficiently locate each interval.

For this query:

~~~sql
SELECT id, occurred_at, amount_cents
FROM source_events
WHERE occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive
ORDER BY occurred_at, id;
~~~

A candidate index is:

~~~sql
CREATE INDEX idx_source_events_occurred_id
    ON source_events (occurred_at, id);
~~~

This index can support range filtering and ordered scans, but **is not automatically optimal** for every schema or data distribution. Inspect the query plan, rows scanned, I/O, memory, and actual timing. For sources also filtering by tenant:

~~~sql
SELECT id, occurred_at, amount_cents
FROM source_events
WHERE tenant_id = :tenantId
  AND occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive
ORDER BY occurred_at, id;
~~~

Consider an index leading with `tenant_id` followed by `occurred_at, id` if it matches query patterns and overall workload.

### Avoid Transforming Indexed Columns in WHERE Unnecessarily

~~~sql
-- Can make a regular index on occurred_at
-- difficult to utilize effectively:
WHERE DATE(occurred_at) = :businessDate;
~~~

Instead, use a range predicate on timestamp values converted to the right bounds:

~~~sql
WHERE occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive;
~~~

Some databases support expression indexes or special partition pruning; therefore verify with **EXPLAIN** rather than treating every use of `DATE()` as unconditionally wrong.

### Table Partitioning Is Not Spring Batch Partitioning

- **Spring Batch partitioning:** splits **execution work** into StepExecutions and readers per window.
- **Database table partitioning:** splits **physical storage** by range/list/hash inside the DB for data lifecycle management and query optimization.

Both mechanisms can complement each other—for example, monthly DB table partitions paired with daily/hourly Spring Batch workers. If the query predicates enable **partition pruning**, the DB can cut down I/O. Conversely, if many workers scan the same hot physical partition simultaneously, contention still occurs.

## 13. Cursors, Paging, and Stable Read Order

A single window can contain millions of items. The reader still needs a solid fetching and checkpointing strategy.

**JdbcCursorItemReader:**
- Reads from a `ResultSet`/cursor, typically holding query/connection resources for the duration of the read.
- Works well when the driver streams efficiently and concurrent readers are bounded.
- Uses read position/state for restarts via the `ItemStream` contract.
- Watch out for snapshot semantics, transaction isolation, cursor lifetime, DB timeouts, and driver fetch size.

**JdbcPagingItemReader:**
- Splits queries into pages and generally requires a stable, unique sort key.
- Adds per-page query overhead, but works cleanly with certain sources and reconnect patterns.
- If new or modified rows appear mid-scan, paging can still experience row shifts or order changes.
- Page size is not commit interval, and sort keys must be configured carefully.

When timestamps tie, **`ORDER BY occurred_at` alone does not define a deterministic order** across records. Adding a unique secondary key like `id` establishes a total order:

~~~sql
ORDER BY occurred_at ASC, id ASC
~~~

If building custom keyset pagination, compare the tuple together:

~~~sql
WHERE occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive
  AND (
        occurred_at > :lastOccurredAt
        OR (
             occurred_at = :lastOccurredAt
             AND id > :lastId
           )
      )
ORDER BY occurred_at, id
LIMIT :pageSize;
~~~

This illustrative keyset pattern requires special handling for the **first page** when no last key exists yet, and must checkpoint the `(occurred_at, id)` pair within the transaction. Do not swap out Spring Batch's built-in reader for a custom keyset query without properly designing restart state.

## 14. Snapshots and Watermarks: Is the Data Static?

A time window only defines **which records qualify by timestamp**. It does not guarantee those records are already in the DB when the job starts or remain unchanged until the job finishes.

### 14.1. Closed Append-Only Sources

If the source contains immutable data and the window is already closed, workers can read time windows independently. This is the easiest scenario.

### 14.2. Sources Receiving Ongoing Events

Suppose a job processes event time `[00:00,06:00)` at 06:10. An event occurred at 05:55 but arrives at the source at 06:30: it **did not exist** when the job scanned at 06:10. It will be missed if the system treats the window as permanently finished.

Available policies:

- **Watermark/delay:** only process windows considered sufficiently settled after an agreed delay.
- **Ingestion cutoff:** pin `ingested_at <= cutoff` alongside the event-time window to define a logical batch snapshot.
- **Replay/backfill:** reprocess older windows in a controlled manner with an idempotent writer.
- **Versioned updates:** if event payloads change, use versions or valid update timestamps during merging.
- **Change Data Capture or reconciliation:** track late-arriving changes to update outputs downstream.

**A watermark is not a guarantee that later events will never arrive.** It is a policy defining acceptable lateness; data arriving past the watermark needs an explicit business handling process.

### 14.3. Limitations of an Ingestion Cutoff

Suppose all workers apply the same frozen cutoff:

~~~sql
SELECT id, occurred_at, amount_cents
FROM source_events
WHERE occurred_at >= :fromInclusive
  AND occurred_at < :toExclusive
  AND ingested_at < :ingestionCutoff
ORDER BY occurred_at, id;
~~~

This predicate defines the record set by ingest time **only if `ingested_at` is recorded reliably and row visibility/commits align with the cutoff**. It **does not automatically create a database snapshot**: a late-committing transaction stamped with an earlier `ingested_at`, or an updated/deleted row, can still alter the result set. For strict snapshot guarantees, consider transaction snapshots/consistent exports, immutable staging tables, or versioned sources.

## 15. Reruns, Backfills, and Intentional Overlapping Time Windows

Not every overlapping window is a bug. Some architectures intentionally **re-read the most recent window** to pick up late events. In that case, distinguish between:

- **Overlap between partitions of the same run:** usually a bug because two workers claim the same item.
- **Overlap across separate runs/backfills:** can be a valid policy if the writer is idempotent and reconciliation is clear.

For example, re-running the last two days every day:

~~~text
Run A: [2026-11-01, 2026-11-03)
Run B: [2026-11-02, 2026-11-04)
                   ^^^
      Window Nov 02 is intentionally reprocessed
~~~

In this case, a unique `event_id` or `(source_id, source_version)` must identify processed records. Never rely on `runId` as the unique key of a business record if replays are supposed to update rather than duplicate rows on every run.

### When Must You Use a New JobInstance?

If you intentionally change the input set—such as backfilling a different period or re-running with a new rule/version—you should normally create a new JobInstance/JobParameters and keep clear reconciliation history. **Restart** means resuming an already-defined logical unit of work; never silently change `windowEnd` or the splitting rule on restart and treat it as the same work.

When you need to change a partitioning algorithm that has already partially executed, prepare a migration/reconciliation plan instead of simply changing code and restarting on top of old metadata.

## 16. Retries, Rollbacks, and Per-Window Idempotency

A Partitioner can produce flawless windows while a worker still fails mid-chunk.

### Example Failure After Commit

1. Worker A processes window 00:00–06:00.
2. One chunk successfully commits to the DB.
3. The worker/JVM is killed before reporting status back to the manager.
4. The manager or restart process determines work remains to be recovered.
5. Already-written items may be re-read/reprocessed depending on checkpoints and orchestration.

Distinguish responsibilities clearly:

| Component | Responsibility |
| --- | --- |
| **ExecutionContext** | Window inputs and checkpoint state of a StepExecution |
| **ItemStream** | Manages `open/update/close` to restart readers/writers where applicable |
| **Transaction manager** | Commits/rolls back managed resources within a transaction |
| **JobRepository** | Execution metadata and recoverable state |
| **Idempotent writer** | Ensures repeated writes do not corrupt business outcomes |
| **Data reconciliation** | Proves end-of-period records are accurate with no duplicates/omissions |

A StepExecution status of `COMPLETED` reports framework execution status—**it does not automatically prove non-transactional side effects occurred exactly once**. For external APIs, you may need idempotency keys, outboxes, or compensating actions.

### Avoiding Re-Execution of a Still-Running Partition

If a remote worker loses connectivity while still actively executing, blindly reassigning the same `StepExecution` to another JVM can cause concurrent access to the same slice. Check JobRepository state, heartbeat/timeout settings, partition handler behavior, and ownership locking.

## 17. Thread Safety Across Scaling Models

A time-window splitting scheme can be used across multiple topologies, but thread-safety profiles differ.

| Model | Where do time windows live? | Prominent risks |
| --- | --- | --- |
| **Sequential step** | Reader scans multiple windows one after another | Hard to utilize multiple CPUs; simple to debug |
| **Multi-threaded step** | One StepExecution, multiple chunk threads may share reading | Mutable reader/cursor, commit/checkpoint ordering |
| **Parallel steps** | Each flow/step may receive a different time period | Flows may write to the same target or have dependencies |
| **Local partitioning** | Each partition has its own StepExecution and `@StepScope` reader | Shared DB, skew, singleton writer, metadata |
| **Remote partitioning** | Each worker JVM independently reads one window | Network/coordination, JobRepository, shared source/target |
| **Remote chunking** | Manager typically reads and sends chunks | Does not inherently split readers by time window on workers |

For datasets with a clear timestamp key and cursor-based readers, **local/remote partitioning** makes ownership much easier to reason about than sharing one reader in a multi-threaded step. Still, `@StepScope` binds to the **StepExecution**, not individual chunk threads. If a worker step enables multi-threading inside a partition, you must re-evaluate thread safety of its reader and writer.

## 18. Remote Partitioning: Preserving the Window Contract When Scaling Out

Suppose a single JVM is CPU-bound while the source DB can sustain multiple concurrent time-window readers. Remote partitioning lets you reuse the exact same **Partitioner** to generate windows and dispatch them across separate worker JVMs.

~~~mermaid
flowchart LR
    M["Manager: create time windows"] --> Q[["Request channel"]]
    Q --> W1["Worker JVM 1: window A"]
    Q --> W2["Worker JVM 2: window B"]
    Q --> W3["Worker JVM 3: window C"]
    W1 --> D[("Source & target")]
    W2 --> D
    W3 --> D
    R[("Persistent JobRepository")] --- M
    R --- W1
    R --- W2
    R --- W3
~~~

Workers receive StepExecution requests, read `fromInclusive`/`toExclusive` from ExecutionContext, and run the same worker step. The JVMs do not share a Java heap, yet they still:

- Query the same source database; many workers can trigger full scans or connection waits.
- Write to the same target tables and indexes.
- Update metadata in the JobRepository.
- Incur dispatch, serialization, and message-monitoring overhead.
- Require idempotency and duplicate-request controls.

**Do not switch to remote merely to spin up more workers.** First measure reader and target DB throughput and confirm a single JVM is actually the bottleneck. If the DB is already saturated with four local workers, adding more JVMs will likely just increase wait times and rollbacks.

## 19. Capacity Planning: Partition Count, Worker Count, and SLA

Suppose a batch has **N** total records, each worker processes **r** items/s alone, and there are **p** concurrent workers. The ideal compute bound is `p × r`, while end-to-end throughput is still bounded by source and target capacity:

\[
R_{\mathrm{job}}\leq
\min(p\,r,R_{\mathrm{read}},R_{\mathrm{write}})
\]

This formula assumes each input produces one output and all throughputs share the same unit; if a processor filters or fans out items, adjust accordingly. Moreover, individual worker throughput can degrade due to contention as `p` increases.

### Example Target DB Bottleneck

- Each worker: max 3,000 items/s running solo.
- Four workers: ideal compute capacity of 12,000 items/s.
- Source DB: max 15,000 items/s for this workload.
- Target DB: max 9,000 items/s.

Then:

\[
R_{\mathrm{job}}\leq\min(12{,}000,15{,}000,9{,}000)
=9{,}000\ \mathrm{items/s}
\]

Adding a fifth or sixth worker will not break past the 9,000 items/s write ceiling.

### Bound from the Slowest Partition

If one partition holds 2 million items while others hold 100 thousand items, total job runtime is dictated by the giant partition. Use enough partitions to balance work, while keeping in mind that excessive partitions add StepExecution creation, cursor setup, and JobRepository update costs.

### Total Connection Budget

If each worker JVM has a max pool of 10 connections and there are six JVMs, total configured capacity from workers alone can reach **60 connections**, excluding the manager and other applications. That is not necessarily the active connection count, but you must measure connection wait, DB CPU, lock wait, and throughput to choose an acceptable concurrency level.

## 20. Observing Time-Based Partitions in Production

A time-partitioning system needs metrics across **JobExecution**, **StepExecution**, windows, and workers to spot boundary bugs or stragglers.

| Metric | Meaning |
| --- | --- |
| `fromInclusive`, `toExclusive` | Exact span received by the worker |
| `readCount`, `writeCount`, `filterCount` | Read/write counts per partition |
| `commitCount`, `rollbackCount`, skip/retry | Fault tolerance activity and recovery cost |
| Partition elapsed time | Heaviest/slowest window |
| SQL p95 latency, rows scanned | Are indexes and partition pruning working? |
| DB connection wait, lock wait | Are source/target saturating as workers scale? |
| Worker heap/GC, CPU | JVM limits and reader/processor cost |
| Queue depth/age (remote) | Are workers waiting on requests or is the broker backing up? |
| Late event count and replayed event count | Does the watermark policy match reality? |
| Missing/duplicate business keys | Data correctness after job and restart |

Example structured log:

~~~text
jobExecutionId=5310
stepExecutionId=5412
partitionName=time-0007
fromInclusive=2026-11-02T18:00:00Z
toExclusive=2026-11-03T00:00:00Z
worker=worker-jvm-02
readCount=420000
writeCount=420000
rollbackCount=0
elapsedSeconds=77
status=COMPLETED
~~~

These numbers are illustrative only. When exporting metrics to Prometheus or similar systems, avoid putting every `stepExecutionId` or dynamic timestamp into unbounded-cardinality labels; keep detailed IDs in logs/traces and export histograms grouped appropriately by window.

## 21. Real-World Scenario: 24 Million Events Over Two Days

An analytics pipeline must process **24 million events** from the last 48 hours. Records carry UTC `occurred_at` and unique IDs; once the ingestion cutoff is locked, the source is considered stable for the run. The SLA is **25 minutes** from job start to completion.

### Step 1 — Calculate Required Throughput

\[
R_{\mathrm{required}}=
\frac{24{,}000{,}000}{25\times60}
=16{,}000\ \mathrm{items/s}
\]

You need headroom for initialization, metadata, and transient errors, so the operational target should exceed this idealized lower bound.

### Step 2 — Split into Eight Six-Hour Windows

~~~text
time-0000: [D1 00:00, D1 06:00)
time-0001: [D1 06:00, D1 12:00)
time-0002: [D1 12:00, D1 18:00)
time-0003: [D1 18:00, D2 00:00)
time-0004: [D2 00:00, D2 06:00)
time-0005: [D2 06:00, D2 12:00)
time-0006: [D2 12:00, D2 18:00)
time-0007: [D2 18:00, D3 00:00)
~~~

All timestamps are **UTC** with exclusive upper bounds. This is a logical example where D1–D3 denote consecutive days.

### Step 3 — Measure Bottlenecks Before Adding Workers

**Hypothetical** benchmark results:

| Configuration | Job-wide throughput | Estimated minimum time | Notes |
| --- | ---: | ---: | --- |
| Sequential step | 5,000 items/s | 80 minutes | Misses SLA |
| 2 local partition workers | 9,000 items/s | 44.4 minutes | Improved, still insufficient |
| 4 local partition workers | 15,000 items/s | 26.7 minutes | Close to SLA, slightly short |
| 8 remote workers | 17,500 items/s | 22.9 minutes | Exceeds ideal minimum |
| 12 remote workers | 17,700 items/s | 22.6 minutes | Negligible marginal gain |

Durations in the table come from dividing `N/throughput` and are not a guarantee that the job finishes in that exact time; when throughput is measured job-wide, you must also validate sampling and overhead. All figures are **hypothetical** and do not represent default Spring Batch performance.

The numbers show scaling from 8 to 12 workers yields only about 1.1% more throughput; inspect DB I/O, connections, and locks before scaling further.

### Step 4 — Spot the Heavy Window

One 18:00–00:00 window holds 8 million events while the other windows split 16 million events. Four workers finish most of the dataset early and end up waiting on the heavy window.

Options to consider:

- Split the heavy window into 3 or 6 smaller windows, still using `[start,end)`.
- Build an hourly histogram to choose bounds that roughly equalize record counts.
- Freeze partition names and boundary lists **before execution/restart**.
- Verify whether tiny windows create too many StepExecutions and cursors.

If using an auto-balancing algorithm backed by DB `COUNT`, persist/freeze the split decisions instead of recomputing them against changing data on restart.

### Step 5 — Test Failures and Late Events

Simulate killing a worker mid-chunk, restart, and reconcile `event_id`s. After the job finishes, a few events from the prior day arrive late. The system runs a controlled backfill for the older window with an idempotent writer, maintaining an audit trail of the run and cutoff.

**Scenario takeaway:** the value of time partitioning comes from **data ranges that can be partitioned accurately and read efficiently**, not merely running more JVMs. Skewed splits, saturated DBs, or mutating inputs can erase all gains.

## 22. Mandatory Test Scenarios

### 22.1. Unit Testing the Window-Splitting Algorithm

Given input `[00:00,12:30)` and a six-hour width, expect:

| Partition | Lower bound | Upper bound |
| --- | --- | --- |
| 0 | 00:00 | 06:00 |
| 1 | 06:00 | 12:00 |
| 2 | 12:00 | 12:30 |

Checks:

- The first partition starts at `windowStart`.
- Each partition's `end` equals the next partition's `from`.
- The last partition ends at `windowEnd`.
- No empty windows or `from >= to`.
- `windowStart >= windowEnd` fails fast with a clear error.
- Identical JobParameters produce **identical names and bounds** on repeated calls.

Example DB-independent assertion helper:

~~~java
static void assertContiguous(
        java.util.List<java.time.Instant[]> windows,
        java.time.Instant expectedStart,
        java.time.Instant expectedEnd) {

    if (windows.isEmpty()) {
        throw new AssertionError("No windows");
    }

    java.time.Instant cursor = expectedStart;
    for (java.time.Instant[] w : windows) {
        if (!w[0].equals(cursor) || !w[0].isBefore(w[1])) {
            throw new AssertionError(
                    "Gap/overlap or empty partition");
        }
        cursor = w[1];
    }

    if (!cursor.equals(expectedEnd)) {
        throw new AssertionError("Wrong final boundary");
    }
}
~~~

This is an illustrative helper; when testing a real Partitioner, convert the returned Map of ExecutionContexts into an ordered list of windows first.

### 22.2. Boundaries and Precision

Create three events with timestamps:

~~~text
event A: 05:59:59.999999 UTC
event B: 06:00:00.000000 UTC
event C: 06:00:00.000001 UTC
~~~

With two windows `[00:00,06:00)` and `[06:00,12:00)`, A belongs to the first window; B and C belong to the second window. Test using the actual timestamp type and precision of your DB and JDBC driver.

### 22.3. Timezones and DST

- A day in `Asia/Ho_Chi_Minh` must begin at 00:00 local, not 00:00 UTC.
- DST transition days in DST zones can be 23 or 25 hours long.
- Confirm no window is duplicated during the fall-back hour.
- Compare `Instant` and offsets in logs rather than comparing bare local-time strings.

### 22.4. Retry/Restart

1. Run a few chunks, kill one worker, and inspect state.
2. Restart with the exact same JobParameters/partition inputs.
3. Reconcile business keys, record counts, and output values.
4. Test a worker committing successfully but losing its completion reply.
5. Test a late event arriving after the cutoff and run the backfill procedure.
6. Test DB timeouts, retry/backoff, deadlocks, and malformed payloads.
7. Test another worker JVM attempting to execute the same StepExecution concurrently; the design must prevent or detect this.

### 22.5. Performance

Compare on the same data snapshot:

- Sequential step.
- Local partitioning with 2, 4, and 8 threads.
- Remote partitioning if a single JVM is a proven bottleneck.
- Fixed hourly/daily windows vs. histogram-balanced windows.
- Query plans, rows scanned, DB connection wait, and per-partition elapsed time.
- Throughput and total elapsed time **alongside** data correctness after fault injection.

Never change DB indexes, chunk size, worker count, and window width all at once and guess which change caused the speedup.

## 23. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "One day per partition guarantees balanced load." | Daily event counts can vary wildly; measure the distribution. |
| "BETWEEN across adjacent bounds does not cause duplicates." | BETWEEN is typically inclusive on both ends; use `>= from AND < to`. |
| "End of day is 23:59:59.999." | Precision and timezones vary; use the start of the next day as an exclusive upper bound. |
| "A local day is always 24 hours." | DST can produce 23- or 25-hour days. |
| "Event time and ingestion time are interchangeable." | They represent different business concepts and late-arrival semantics. |
| "@StepScope makes the reader partition data automatically." | The Partitioner must build the context, and the reader must apply SQL predicates. |
| "GridSize(8) always creates eight partitions." | Actual partition count depends on Partitioner logic; the six-hour example ignores gridSize. |
| "Adding more partitions never slows things down." | Metadata, connections, query overhead, and DB contention can all increase. |
| "A restartable reader stays correct on continuously mutating sources." | Checkpoints depend on stable datasets and ordering; use snapshots or change-tracking strategies. |
| "Re-running an old window always creates duplicates." | Replay is safe if the writer is idempotent and business semantics are clear. |
| "Time partitioning and DB table partitioning are the same thing." | One splits StepExecutions; the other splits physical storage. |
| "Remote partitioning automatically makes the source DB faster." | Multiple workers still hit the same DB and can cause bottlenecks. |
| "Job COMPLETED proves no late events were missed." | You need watermark/backfill policies and data reconciliation. |

## 24. Time-Based Partitioning Design Checklist

- [ ] Clearly selected the time axis: event, ingestion, creation, update, or business date.
- [ ] Defined the business timezone/`ZoneId` and DST rules when using calendar days.
- [ ] Used non-overlapping `[fromInclusive,toExclusive)` windows within each run.
- [ ] Boundary timestamp precision matches DB and JDBC driver capabilities.
- [ ] JobParameters and cutoff policies remain stable across restarts.
- [ ] Partition names are deterministic; ExecutionContext stores only small required inputs.
- [ ] `@StepScope` reader consumes context properly and validates `from < to`.
- [ ] SQL applies both bounds accurately with a deterministic `ORDER BY` for reader/checkpointing.
- [ ] Query plans, indexes, and table pruning verified on realistic data.
- [ ] Record density measured per window and skew/stragglers evaluated.
- [ ] Partition count, worker concurrency, chunk size, and connection pool tuned independently.
- [ ] Multi-threaded chunk execution within a partition is disabled unless the stateful reader is verified safe.
- [ ] Snapshot/watermark policy established for late-arriving and mutating data.
- [ ] Backfills/reruns have an idempotent writer and reconciliation process.
- [ ] Partition names/ranges are never altered arbitrarily when restarting the same JobInstance.
- [ ] Tested worker kills, rollbacks, retries, and lost replies in distributed setups.
- [ ] Monitored read/write counts, per-partition elapsed time, DB waits, and job-wide throughput.
- [ ] Verified SLA targets and resource costs before adding worker JVMs.

## 25. Self-Check Questions

**1. Why should time windows use an exclusive upper bound?**

So an event timestamped exactly on the boundary falls only into the following window. Two intervals `[00:00,06:00)` and `[06:00,12:00)` do not overlap while still covering 06:00 completely.

**2. If the requirement is "days in Vietnam time," should we split at 00:00 UTC?**

No. Use `LocalDate` and the business `ZoneId` to get local start-of-day and the next local start-of-day, then convert both to `Instant` for queries.

**3. Why is partitioning by `updated_at` risky on a mutating source?**

A record can move from one window to another when its timestamp updates, causing duplicate reads or missed rows depending on scan timing. Use snapshots, CDC, or an appropriate versioning strategy.

**4. `gridSize = 8`, but the Partitioner splits 30 days into six-hour intervals. Will there be exactly eight partitions?**

No. If the Partitioner logic ignores `gridSize`, 30 days × 4 windows/day produces roughly **120 partitions**. Worker concurrency is a separate decision.

**5. Why might adding an index on `occurred_at` alone fail to solve the entire bottleneck?**

Performance also depends on query plan, selectivity, sort keys, target table writes, connection pools, I/O, and contention from concurrent readers hitting the source. Benchmark the entire pipeline.

**6. An event occurs before 06:00 but lands in the DB at 06:30 after the window already finished. How can you handle it?**

Use a watermark/delay, an ingestion cutoff paired with a late-event workflow, or backfill the older window with an idempotent writer. Define an explicit business policy.

**7. Why is local partitioning usually easier for managing `JdbcCursorItemReader` state than a multi-threaded step sharing one reader?**

Each partition gets its own StepExecution and `@StepScope` target reader, with its own SQL bounds and checkpoint. A multi-threaded step has multiple chunk threads inside one StepExecution, which may share a mutable reader.

**8. If a worker finishes committing but its reply is lost, can re-sending the request be assumed harmless?**

No. Verify the StepExecution status and prevent parallel execution of the same work unit; the writer must be idempotent because side effects were already committed.

**9. How does splitting every 24 hours via UTC `Instant` differ from using `LocalDate` in a DST zone?**

A 24-hour UTC interval is always 24 real hours; a local calendar day in a DST zone can be 23 or 25 hours. Choose based on business semantics.

**10. When should you move from local to remote partitioning?**

When you have verified that a single JVM/host is the true bottleneck and both source and target have spare capacity for more workers. If the DB is already saturated or window skew is unaddressed, going remote will not help on its own.

---

**Key takeaway:** Time-based partitioning works when each worker owns a **half-open, stable, index-queryable time interval**. Spring Batch provides `Partitioner`, `StepExecution`/`ExecutionContext`, and `@StepScope` to execute multiple slices concurrently; choosing timestamps, timezones, watermarks, snapshots, idempotency, and load balance remains a design responsibility. Measure actual bottlenecks, keep boundaries stable across restarts, and scale workers only when **both throughput and data correctness** are proven.
