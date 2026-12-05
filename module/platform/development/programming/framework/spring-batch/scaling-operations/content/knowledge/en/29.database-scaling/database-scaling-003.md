# Time-Range Partitioning in Spring Batch

## 1. Why Partition Data by Time?

A payment system ingests tens of millions of events every day. A reconciliation job must read events from 00:00 yesterday to 00:00 today, compute results, and persist them. If a single reader scans that entire window on one worker, total runtime is bounded by the read, processing, and write throughput of a single execution.

When records carry a reliable timestamp such as `event_time`, `created_at`, or `ingested_at`, you can split the workload into **non-overlapping time windows**, such as four 6-hour slices. Each window is assigned to its own `StepExecution`, reading and checkpointing independently. This is **time-range partitioning** at the Spring Batch layer.

~~~text
Job input: [2026-11-25T00:00Z, 2026-11-26T00:00Z)

partition0: [00:00Z, 06:00Z)
partition1: [06:00Z, 12:00Z)
partition2: [12:00Z, 18:00Z)
partition3: [18:00Z, 00:00Z next day)
~~~

This lesson, **"Time-Range Partitioning,"** belongs to the **Database scaling** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch for large datasets using multi-threaded steps, parallel steps, partitioning, and distributed architectures while profiling bottlenecks, ensuring thread safety, handling retries/restarts, and selecting resource-appropriate designs.

After this lesson, you will be able to:

- Design **half-open** intervals `[fromInclusive, toExclusive)` so boundary events are neither duplicated nor missed.
- Implement a `Partitioner` producing time-window `ExecutionContext` entries and a `@StepScope` reader receiving its assigned range.
- Handle `Instant`, UTC, local time zones, and Daylight Saving Time (DST) transition dates.
- Distinguish Spring Batch **logical partitioning** from database **physical partitioning**.
- Design snapshots, cutoffs/watermarks, late-arriving data handling, and consistent restarts.
- Optimize SQL/indexes, choose window widths based on data distribution, and diagnose bottlenecks before adding workers.

The main Java examples use **Java 17+, Spring Batch 5.2.x**, and PostgreSQL; when targeting Spring Batch 6.x, verify imports and builder APIs against that version. Configuration snippets note where extra beans or wiring are required.

## 2. The Most Important Rule: Use Half-Open Intervals

Each partition owns the interval:

\[
W_i=[t_i,t_{i+1})
\]

That means accepting events whose timestamp is **greater than or equal to the start** and **strictly less than the end**:

~~~sql
WHERE event_time >= :fromInclusive
  AND event_time <  :toExclusive
~~~

For example, an event with `event_time = 2026-11-25T06:00:00Z`:

- Does not belong to `[00:00Z, 06:00Z)`.
- Belongs to `[06:00Z, 12:00Z)`.

Thus, adjacent windows are **disjoint**, and their union covers the entire target range seamlessly:

\[
t_0<t_1<\dots<t_n,\qquad
\bigcup_{i=0}^{n-1}[t_i,t_{i+1})=[t_0,t_n)
\]

### Why Not `BETWEEN`?

~~~sql
-- Prone to duplicate processing if adjacent ranges share the same boundary:
WHERE event_time BETWEEN :startTime AND :endTime

-- Boundary-safe:
WHERE event_time >= :startTime
  AND event_time < :endTime
~~~

In SQL, `BETWEEN` is **inclusive on both ends**. If partition A ends at 06:00 and partition B starts at 06:00, an event at exactly 06:00 would be read **twice**.

Do not work around this by subtracting `endTime - 1 millisecond`: PostgreSQL timestamps support microsecond precision, other databases have differing temporal precisions, and applications can use nanoseconds. **An exclusive upper bound** is simpler and universally consistent.

### Prerequisites for Zero Omissions

Splitting intervals cleanly is not enough by itself. You must also lock the **job-wide start and end bounds**, ensure the data source does not shift unexpectedly during reads, guarantee every eligible row has a valid timestamp, and apply consistent timezone/type handling across all partitions.

## 3. Which Time Column Should You Partition By?

Not every timestamp makes a good partition key.

| Column | Meaning | Benefits | Risks |
|---|---|---|---|
| `event_time` | Business occurrence timestamp | Suits business-day/hour reporting | Late arrivals or retroactively edited event timestamps |
| `created_at` | Row insertion timestamp in DB | Usually near-immutable | May differ from event time; backfills receive new creation times |
| `ingested_at` | Time recorded by ingestion | Convenient for watermarks and incremental ETL | Does not match business event schedule |
| `updated_at` | Most recent update timestamp | Fits change-sync tasks with CDC/versioning | Easily shifts rows between partitions during processing |
| `business_date` | Accounting/settlement date | Convenient for daily accounting | Lacks sub-day precision; depends on timezone/calendar |

**Prefer a column that stays immutable during a run.** If workers update the same column used in the `WHERE` predicate while reading, remaining rows can shift out of the result set, especially with paging readers. If the source mutates concurrently, freeze a snapshot/version or use an immutable manifest.

Throughout our examples, `event_time` is a UTC event timestamp and `snapshot_id` identifies an input set **frozen before the job runs**. `id` is the unique primary key. This assumption matters: merely adding a `snapshot_id` filter while upstream keeps appending or mutating rows under the same ID does **not** magically create an immutable snapshot.

## 4. Data Model and PostgreSQL Indexing

Assume the source is prepared as a snapshot-tagged dataset:

~~~sql
CREATE TABLE business_events (
    id          BIGINT PRIMARY KEY,
    snapshot_id VARCHAR(64) NOT NULL,
    event_time  TIMESTAMPTZ NOT NULL,
    payload     TEXT NOT NULL
);

CREATE INDEX idx_business_events_snapshot_time_id
    ON business_events (snapshot_id, event_time, id);

CREATE TABLE processed_events (
    snapshot_id VARCHAR(64) NOT NULL,
    event_id    BIGINT NOT NULL,
    payload     TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, event_id)
);
~~~

Use `TIMESTAMPTZ` so PostgreSQL compares **true instants**; display formatting may vary by session timezone, while comparisons remain normalized. The application binds UTC `Instant`/`OffsetDateTime` values via prepared statements instead of formatting local server timezone strings.

The composite index `(snapshot_id, event_time, id)` supports filtering by snapshot, scanning the time range, and ordering by `event_time, id`. Index column order is a hypothesis to **verify against real data and query plans**: if your workload also filters by tenant or status, or has different selectivity, the optimal index may differ.

### Standard Worker Query

~~~sql
SELECT id, snapshot_id, event_time, payload
FROM business_events
WHERE snapshot_id = :snapshotId
  AND event_time >= :fromInclusive
  AND event_time <  :toExclusive
ORDER BY event_time ASC, id ASC;
~~~

`ORDER BY event_time, id` establishes a **deterministic total order** because `id` is unique, even when thousands of events share the exact same timestamp. Sorting by `event_time` alone allows tied rows to return in arbitrary order across reads, breaking position-based paging and checkpoints.

### Inspecting Execution Plans Before Scaling Workers

Example with literal parameters for manual inspection:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, snapshot_id, event_time, payload
FROM business_events
WHERE snapshot_id = 'snap-2026-11-25-v1'
  AND event_time >= TIMESTAMPTZ '2026-11-25 06:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-11-25 12:00:00+00'
ORDER BY event_time, id;
~~~

`EXPLAIN ANALYZE` **executes the query** and consumes resources; run it on staging or during a safe window. Inspect index vs. sequential scans, actual row counts, buffer hits/reads, sort spills, latency, and differences between sparse and dense windows. An index scan is not automatically faster than a sequential scan when a window covers a huge portion of the table.

## 5. Spring Batch Time-Partitioning Architecture

~~~mermaid
flowchart TD
    J[JobParameters: fromUtc, toUtc, snapshotId] --> M[Manager partition step]
    M --> P[TimeWindowPartitioner]
    P --> A["window_00000: [00:00Z,06:00Z)"]
    P --> B["window_00001: [06:00Z,12:00Z)"]
    P --> C["window_00002: [12:00Z,18:00Z)"]
    P --> D["window_00003: [18:00Z,00:00Z next day)"]
    A --> W1[Worker StepExecution A]
    B --> W2[Worker StepExecution B]
    C --> W3[Worker StepExecution C]
    D --> W4[Worker StepExecution D]
    W1 --> DB[(Indexed events DB)]
    W2 --> DB
    W3 --> DB
    W4 --> DB
    M <-->|Metadata| R[(JobRepository)]
    W1 --> R
    W2 --> R
    W3 --> R
    W4 --> R
~~~

Three components carry distinct responsibilities:

1. **`Partitioner`** divides the time span and creates an `ExecutionContext` per partition. It does not hold JDBC cursors or process records.
2. **Worker `Step`** is a reusable step definition shared across all partitions. Its `@StepScope` reader pulls `fromInclusive/toExclusive` from its **own `StepExecution`** context.
3. **`PartitionHandler`** determines where worker executions run: threads in the same JVM (local partitioning) or via messaging middleware to worker services (remote partitioning).

`gridSize` is a partitioning hint; it **does not itself spawn threads, pods, or connections**. You can have 48 partitions while only 4 workers execute concurrently.

## 6. Implementing `TimeWindowPartitioner`

Use `Instant` to represent boundaries on the UTC timeline and `Duration` for fixed window widths (such as 6 hours). Generate **deterministic** partition names independent of threads or worker start times.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class TimeWindowPartitioner implements Partitioner {
    private final Instant startInclusive;
    private final Instant endExclusive;
    private final Duration windowWidth;

    public TimeWindowPartitioner(
            Instant startInclusive,
            Instant endExclusive,
            Duration windowWidth) {

        if (startInclusive == null || endExclusive == null
                || !startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (windowWidth == null || windowWidth.isNegative()
                || windowWidth.isZero()) {
            throw new IllegalArgumentException("Window must be positive");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
        this.windowWidth = windowWidth;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        // gridSize controls concurrency in the handler configuration;
        // with fixed-duration partitioning, the time span determines the window count.
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
        Instant cursor = startInclusive;
        int index = 0;

        while (cursor.isBefore(endExclusive)) {
            if (index >= 10_000) {
                throw new IllegalStateException("Too many time windows");
            }
            Instant candidate = cursor.plus(windowWidth);
            Instant next = candidate.isAfter(endExclusive)
                    ? endExclusive : candidate;

            ExecutionContext context = new ExecutionContext();
            context.putString("fromInclusive", cursor.toString());
            context.putString("toExclusive", next.toString());

            String partitionName = String.format(
                    Locale.ROOT, "window_%05d", index);
            partitions.put(partitionName, context);
            cursor = next;
            index++;
        }
        return partitions;
    }
}
~~~

Example usage:

~~~java
TimeWindowPartitioner p = new TimeWindowPartitioner(
        Instant.parse("2026-11-25T00:00:00Z"),
        Instant.parse("2026-11-26T00:00:00Z"),
        Duration.ofHours(6));

Map<String, ExecutionContext> plan = p.partition(4);
// Produces 4 entries: window_00000 ... window_00003.
~~~

### Intentional Design Choices in This Example

- `Instant`/ISO-8601 UTC prevents timestamp misinterpretation based on the JVM's default timezone.
- `TimeWindowPartitioner` is not declared `final` because the configuration snippet below uses `@StepScope` with class-based scoped proxies, which require subclassing the target. If you use a singleton partitioner with fixed inputs, this proxy constraint does not apply.
- `[start, end)` guarantees every instant maps to at most one window; the final window may be shorter than `windowWidth`.
- `String.format("window_%05d", index)` yields stable partition names as long as **the same input, width, and algorithm** are preserved on restart.
- `LinkedHashMap` keeps plan creation order clear, though it does **not** guarantee workers execute in that order.
- The 10,000-window limit is an illustrative guard, not a Spring Batch limit.
- `gridSize` does not alter duration: a plan of N windows can be executed by fewer than N threads or workers.

**Technical note:** `Instant.plus(Duration)` throws an exception if it overflows Java's supported instant range; validate reasonable job time ranges at your API/scheduler boundary. Never pass an unbounded range or a 1-second window across multi-decade data.

### Supplying Boundaries from `JobParameters` Without Hardcoding

In production, the manager receives `fromUtc`, `toUtc`, and `snapshotId` from `JobParameters`. Because parameters are only resolved at runtime, you can declare the partitioner as step-scoped:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

// Method inside the manager's @Configuration class:
@Bean
@StepScope
public TimeWindowPartitioner timeWindowPartitioner(
        @Value("#{jobParameters['fromUtc']}") String fromUtc,
        @Value("#{jobParameters['toUtc']}") String toUtc) {

    if (fromUtc == null || toUtc == null) {
        throw new IllegalArgumentException("Missing time parameters");
    }
    return new TimeWindowPartitioner(
            Instant.parse(fromUtc),
            Instant.parse(toUtc),
            Duration.ofHours(6));
}
~~~

`snapshotId` is read directly by the reader from job parameters; it must identify a finalized dataset. When launching jobs, choose identifying parameters carefully so restarts reference **the same `JobInstance`**, avoiding fresh `run.id` values when your intent is to recover a failed execution.

## 7. `@StepScope` Worker Reader for Time Ranges

`JdbcCursorItemReader` holds mutable state: the JDBC cursor, read position, and checkpoint. Never share a singleton instance across partitions. `@StepScope` instantiates a separate target reader per `StepExecution`, while singleton dependencies like `DataSource` can be safely shared per the pool's thread-safety contract.

### Concrete Reader Configuration (Spring Batch 5.2.x)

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
import org.springframework.context.annotation.Configuration;

record Event(
        long id,
        String snapshotId,
        Instant eventTime,
        String payload) {}

@Configuration
public class TimeWindowReaderConfiguration {
    @Bean
    @StepScope
    public JdbcCursorItemReader<Event> timeWindowEventReader(
            DataSource dataSource,
            @Value("#{jobParameters['snapshotId']}") String snapshotId,
            @Value("#{stepExecutionContext['fromInclusive']}") String from,
            @Value("#{stepExecutionContext['toExclusive']}") String to) {

        if (snapshotId == null || snapshotId.isBlank()
                || from == null || to == null) {
            throw new IllegalArgumentException("Missing window context");
        }
        Instant fromInstant = Instant.parse(from);
        Instant toInstant = Instant.parse(to);
        if (!fromInstant.isBefore(toInstant)) {
            throw new IllegalArgumentException("Empty time window");
        }

        return new JdbcCursorItemReaderBuilder<Event>()
                .name("timeWindowEventReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, snapshot_id, event_time, payload
                    FROM business_events
                    WHERE snapshot_id = ?
                      AND event_time >= ?
                      AND event_time < ?
                    ORDER BY event_time, id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setObject(2, OffsetDateTime.ofInstant(
                            fromInstant, ZoneOffset.UTC));
                    ps.setObject(3, OffsetDateTime.ofInstant(
                            toInstant, ZoneOffset.UTC));
                })
                .rowMapper((rs, rowNum) -> new Event(
                        rs.getLong("id"),
                        rs.getString("snapshot_id"),
                        rs.getObject(
                                "event_time", OffsetDateTime.class).toInstant(),
                        rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

With modern PostgreSQL JDBC drivers, `OffsetDateTime` pairs cleanly with `TIMESTAMPTZ`; always verify parameter binding and column extraction against your **actual driver and database**. Other databases/drivers may require different timestamp parameter types. Never convert an ambiguous local timestamp string into `java.sql.Timestamp` without an explicit timezone.

**The bean return type is `JdbcCursorItemReader<Event>`** so the framework recognizes the `ItemStream.open/update/close` lifecycle through the scoped proxy. `.name("timeWindowEventReader")` keeps the checkpoint key stable; multiple partitions sharing the same reader name still maintain separate contexts because each partition runs in its own `StepExecution`.

### Worker Step and Idempotent Writer

The sample writer uses PostgreSQL to guarantee each `(snapshot_id, event_id)` is written at most once:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class TimeWindowWorkerConfiguration {
    @Bean
    public JdbcBatchItemWriter<Event> eventWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Event>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO processed_events
                        (snapshot_id, event_id, payload)
                    VALUES (:snapshotId, :eventId, :payload)
                    ON CONFLICT (snapshot_id, event_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(e ->
                        new MapSqlParameterSource()
                                .addValue("snapshotId", e.snapshotId())
                                .addValue("eventId", e.id())
                                .addValue("payload", e.payload()))
                .assertUpdates(false)
                .build();
    }

    @Bean
    public Step eventWorkerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<Event> timeWindowEventReader,
            JdbcBatchItemWriter<Event> eventWriter) {
        return new StepBuilder("eventWorkerStep", repository)
                .<Event, Event>chunk(250, transactionManager)
                .reader(timeWindowEventReader)
                .writer(eventWriter)
                .build();
    }
}
~~~

`Event` is the package-private record defined in the reader example; when splitting across multiple packages, place the record in a shared package (or declare it `public` in its own `Event.java` file) and import it. `assertUpdates(false)` is needed here because `ON CONFLICT DO NOTHING` may update 0 rows for an existing record; otherwise, default writer assertions checking updated row counts would throw an exception. **Do not use `DO NOTHING` to silently mask differing payloads under the same business key**: if business logic requires updating existing results, design controlled versioning, checksums, or explicit upserts.

If a worker writes to the DB and also publishes broker messages or calls external APIs, DB insert idempotency does **not** automatically make external side effects idempotent. Use a transactional outbox, idempotency keys, or downstream deduplication.

### Manager Step: Local Partitioning Wiring Pattern

In Spring Batch 5.2.x, local partitioning can be wired as follows:

~~~java
// Inside the manager's @Configuration class:
@Bean
public Step timeWindowManagerStep(
        JobRepository repository,
        TimeWindowPartitioner timeWindowPartitioner,
        Step eventWorkerStep,
        TaskExecutor partitionTaskExecutor) {

    return new StepBuilder("timeWindowManagerStep", repository)
            .partitioner("eventWorkerStep", timeWindowPartitioner)
            .step(eventWorkerStep)
            .gridSize(4)
            .taskExecutor(partitionTaskExecutor)
            .build();
}
~~~

The snippet above **omits imports and the `TaskExecutor` bean**; provide a bounded thread/queue executor and project dependencies. Actual partition count comes from `TimeWindowPartitioner.partition(...)`, while the executor caps concurrent executions. For remote partitioning, swap in a messaging-backed `PartitionHandler` to dispatch each `StepExecution` to worker processes; **the time-window and reader contract remains unchanged**.

## 8. Timezones, DST, and Business Dates

If a job processes data by **UTC duration** (e.g., every 6 hours on the timeline), `Instant` and `Duration.ofHours(6)` are straightforward. However, if the requirement is "each business day in local time," **never assume a day is 24 hours long**.

### Converting a Local Business Day to a UTC Range

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("America/New_York");
LocalDate businessDate = LocalDate.of(2026, 3, 8);

Instant fromUtc =
        businessDate.atStartOfDay(businessZone).toInstant();
Instant toUtc =
        businessDate.plusDays(1)
                .atStartOfDay(businessZone).toInstant();

long hours = Duration.between(fromUtc, toUtc).toHours();
// 23 hours on the daylight saving spring-forward day in New York.
~~~

On a fall-back DST transition day, a local day can be **25 hours** long. Always use `localDate.atStartOfDay(zone)` and **the next calendar date** to compute both UTC endpoints; never add a fixed `Duration.ofDays(1)` when the contract specifies local calendar days in a DST-observing zone.

For Vietnam, `Asia/Ho_Chi_Minh` does not currently observe DST, yet multinational systems must still account for timezone histories and regional policies. Avoid `ZoneId.systemDefault()`, as different pods may have different system timezones.

### Common Time-Conversion Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Using zone-less `LocalDateTime` as a cursor | Same wall-clock time maps to two instants during DST fall-back | Convert to `Instant` using the business zone up front |
| Adding 24 hours for a local calendar day under DST | Skips or duplicates one hour of data | Compute start of next local date and convert to UTC |
| Using `BETWEEN` across adjacent ranges | Double-counts events right on the boundary | Use `>= from` and `< to` |
| Truncating timestamps to seconds or milliseconds | Duplicates/misses sub-second events | Match JDBC/timestamp types to column precision |
| Passing timezone-less timestamp strings | Depends on DB/worker session timezone | Pass `Instant` or UTC `OffsetDateTime` explicitly |
| Assuming `event_time` is always punctual | Late events/clock skew escape the scan | Use watermarks and a backfill policy |

### When Daily Partitions Are Needed Instead of Hourly Ones

Never use fixed `Duration.ofDays(1)` for local calendars. Generate pairs of consecutive `LocalDate` values in `ZoneId`, convert **both endpoints of each day** to `Instant`, and store each `[fromUtc, toUtc)` interval. Across restarts, keep tzdata versions consistent or persist the resolved UTC boundaries directly in a manifest.

## 9. Late Arrivals, Cutoffs, and Watermarks

An event with `event_time = 10:00` may only be ingested at `13:00` due to network delays. If a job runs at 11:00 scanning `event_time < 11:00`, that event **does not exist in the DB yet** and will not be read. It arrives after the job finishes, even though its timestamp falls within the processed range.

This is a **late-arriving data** problem, not a `Partitioner` bug.

### Mitigation Strategies

1. **Freeze snapshot:** before running, finalize the dataset/version and build a manifest. The job reads only that fixed input set; subsequent batches pick up new events.
2. **Event-time watermark:** treat a time window as settled only after a safety lag, such as processing up to `maxObservedEventTime - allowedLateness` per upstream guarantees. A watermark is a **data-pipeline guarantee** that must be verified; subtracting 2 hours blindly does not guarantee all late events are covered.
3. **Ingestion-time cutoff:** slice reads by `ingested_at` to ensure rows have arrived, then aggregate downstream by `event_time` or business date.
4. **Controlled reprocessing/backfill:** re-run prior windows when late events arrive, relying on idempotent/versioned outputs to avoid duplication.
5. **CDC or event log:** consume immutable offsets/transaction IDs for changes rather than assuming a single time-window query catches every update.

**Never treat `MAX(event_time)` alone as proof that no late events remain.** Upstream sources can deliver delayed events hours or days later. Lateness SLAs and backfill behavior must be part of your upstream contract.

### Locking Inputs via `JobParameters`

Example job launch parameters:

~~~text
fromUtc    = "2026-11-25T00:00:00Z"
toUtc      = "2026-11-26T00:00:00Z"
snapshotId = "snap-2026-11-25-v1"
~~~

These identifying parameters must map to **the exact same dataset** on restart. `snapshotId` is only reliable if that snapshot is genuinely immutable or explicitly versioned; never use a mutable logical alias that could point to different rows the next day.

For continuous workloads, persist the watermark/offset **only after the prior window's output commits** using proper transaction boundaries. Never advance a watermark simply because "the clock reached 12:00" without confirming the prior window completed.

## 10. Checkpointing, Restart, and Consistency

Partitioning gives each window its own `StepExecutionContext` and checkpoint, yet restarts can still corrupt results if the plan changes or inputs shift.

### Normal Recovery Flow

~~~text
window_00000 [00:00,06:00): COMPLETED
window_00001 [06:00,12:00): COMPLETED
window_00002 [12:00,18:00): FAILED at chunk 20
window_00003 [18:00,24:00): COMPLETED

Restarting the same JobInstance:
  -> framework inspects partition metadata
  -> completed partitions typically do not re-run
  -> failed partition resumes from checkpoint if reader/step is restartable
~~~

Exact behavior depends on your Spring Batch version, configuration, and `JobRepository` state; never manually edit `BATCH_STEP_EXECUTION` via SQL to force status transitions.

### Invariants to Preserve Across Restarts

- **Identical identifying `JobParameters`:** `fromUtc`, `toUtc`, and `snapshotId` (if identifying) must stay consistent. Generating a new `run.id` creates a new `JobInstance`.
- **Stable partition names and boundaries:** never alter `windowWidth` or splitting logic within the same `JobInstance` once any partition has committed.
- **Immutable input:** rows must not be inserted, deleted, or modified in `event_time`/`snapshot_id` or payload in ways that invalidate checkpoints.
- **Deterministic read order:** `ORDER BY event_time, id`; for JDBC paging/keyset readers, sort keys must be stable and unique.
- **`ItemStream` lifecycle:** `open/update/close` must work properly, with `saveState(true)` and consistent reader names across runs.
- **Idempotent writer:** all side effects must tolerate re-execution safely.
- **No concurrent execution of the same partition:** broker redeliveries or manager restarts can trigger duplicate dispatches if unguarded.

**`ExecutionContext` is not a distributed lock.** It stores metadata and checkpoints; you still need transactions, unique constraints, idempotency keys, or leases/fencing when multiple processes can touch shared resources.

### Why Total Record Counts Can Mislead

If partition A writes a duplicate ID while partition B drops an ID, total `writeCount` can still match expectations. Reconcile **business key sets** or per-partition checksums (such as distinct ID counts), not just aggregate `readCount`/`writeCount`.

### Cursor vs. Paging Readers

`JdbcCursorItemReader` in our example holds a JDBC cursor open throughout the step, extending connection lifetimes. For large workloads, consider `JdbcPagingItemReader` for stably ordered page reads or custom keyset pagination. Keep in mind:

- Paging restarts reliably only when **sort keys are stable and unique** and the dataset does not shift.
- Offset pagination on tables undergoing inserts/updates/deletes can skip or re-read records.
- Keyset pagination on `(event_time, id)` is typically more stable for forward scans, though it still requires a snapshot/cutoff and checkpointing the last seen key.
- Never swap reader implementations mid-way between runs of the same `JobInstance` without validating checkpoint compatibility.

## 11. Spring Batch Partitioning vs. Physical Database Partitioning

Both concepts share the word "partition," yet they are **orthogonal**:

| Aspect | **Spring Batch partitioning** | **Database table partitioning** |
|---|---|---|
| What is split? | Workload / `StepExecution` | Physical table storage |
| Who controls it? | `Partitioner` and manager step | DDL / table layout / DB planner |
| Primary benefit | Parallel execution and per-slice restart | Partition pruning, retention management, per-partition indexes/storage |
| Partition count | Driven by batch plan (dozens, depending on workload) | Driven by month/day/tenant and DBA strategy |
| Required to use together? | No | No |

Example of monthly PostgreSQL table partitioning:

~~~sql
CREATE TABLE business_events_native (
    id          BIGINT NOT NULL,
    snapshot_id VARCHAR(64) NOT NULL,
    event_time  TIMESTAMPTZ NOT NULL,
    payload     TEXT NOT NULL
) PARTITION BY RANGE (event_time);

CREATE TABLE events_2026_11
    PARTITION OF business_events_native
    FOR VALUES FROM ('2026-11-01 00:00:00+00')
               TO ('2026-12-01 00:00:00+00');

CREATE INDEX idx_events_native_snapshot_time_id
    ON business_events_native (snapshot_id, event_time, id);
~~~

This is a **separate example** illustrating native partitioning; it does not require replacing `business_events` from earlier sections. In PostgreSQL, unique/primary keys on partitioned tables carry constraints tied to the partition key; you cannot simply declare `PRIMARY KEY(id)` on arbitrary partition layouts without including the partition key. Design keys, retention, and default partitions around real data requirements.

**Partition pruning** lets the query planner skip physical partitions outside the queried `event_time` range when predicates and metadata align. Even if a table is physically partitioned by month, Spring Batch can still split a month into 6-hour windows to parallelize processing. Conversely, an unpartitioned but well-indexed table can still be read concurrently by multiple batch workers across non-overlapping time windows.

Do not create tens of thousands of physical table partitions just because your batch job creates tens of thousands of `StepExecution` slices: excessive physical partitions carry planning, catalog, and maintenance overhead.

## 12. Choosing Window Width and Handling Partition Skew

Suppose 24 hours of data have the following distribution:

| 6-hour window | Event count | Illustrative duration |
|---|---:|---:|
| 00:00–06:00 UTC | 0.8 million | 4 minutes |
| 06:00–12:00 UTC | 1.2 million | 6 minutes |
| 12:00–18:00 UTC | 8.0 million | 32 minutes |
| 18:00–24:00 UTC | 2.0 million | 10 minutes |

Even with 4 workers, the job still waits nearly **32 minutes** (plus overhead) for the heaviest partition instead of an ideal 13 minutes. This is **partition skew**, not a Spring Batch defect.

### Three Load-Balancing Strategies

1. **Fixed duration:** fixed 1/3/6-hour windows. Simple and restart-friendly; works well for fairly uniform traffic.
2. **Adaptive boundaries:** use histograms or hourly counts from the snapshot to pick unequal time bounds so record counts or costs are balanced. You must persist a **manifest of chosen boundaries** so restarts do not re-slice the ranges.
3. **Two-dimensional splitting:** split by time plus `hash(id)`/tenant/bucket when a single hour is too hot. Each partition then carries both `[from, to)` and `bucketId`; ensure buckets are disjoint and cover the full set.

Never change `gridSize` or window width across restarts just because a new host has more CPUs; changing the plan breaks alignment with checkpoints from completed partitions.

### Example Combining Time and Hash Buckets

~~~sql
SELECT id, snapshot_id, event_time, payload
FROM business_events
WHERE snapshot_id = :snapshotId
  AND event_time >= :fromInclusive
  AND event_time <  :toExclusive
  AND MOD(id, :bucketCount) = :bucketId
ORDER BY event_time, id;
~~~

The bucket predicate illustrates a deterministic formula for non-negative IDs; in PostgreSQL SQL, `mod` on negative numbers follows signed remainder rules, so normalize if keys can be negative. Expressions like `MOD(id, bucketCount)` typically **cannot use standard B-tree indexes efficiently**, so profile the query plan or use a materialized/indexed bucket column. Never alter `bucketCount` between restarts of the same job instance.

## 13. Concurrency and Database Connection Budgeting

Generating 48 windows from a `Partitioner` does not mean 48 workers should run at once. Suppose you have `P = 48` partitions, `N = 4` worker pods, and each pod runs at most `L = 2` concurrent executions:

\[
C_{\mathrm{active}}\le \min(P,N\times L)
=\min(48,4\times2)=8
\]

If each execution holds a cursor connection, opens writer transactions, and updates metadata, the database may saturate well before application CPUs max out. Rough estimate of **maximum open pool connections**:

\[
C_{\mathrm{cluster}}\approx
N\times P_{\mathrm{pool/worker}}
+P_{\mathrm{manager}}
+P_{\mathrm{other}}
\]

This reflects configured pool capacity/ceilings, **not** active in-use connections or guaranteed per-partition usage. When business and metadata tables reside in separate `DataSource` instances, budget each database separately rather than summing pools across independent databases against a single `max_connections` limit.

### When Adding Workers Fails to Speed Up Execution

| Symptom | Likely bottleneck | Measurement / tuning action |
|---|---|---|
| Low worker CPU, high DB pool pending | Connection starvation or slow queries | Reduce concurrency, tune queries/indexes, check DB capacity |
| DB I/O at 100%, rising buffer reads | Range scans causing heavy disk reads | Inspect `EXPLAIN/BUFFERS`, caching, and physical table layout |
| High worker CPU, idle DB | CPU-bound processor | Increase worker count or CPU limits |
| Large variance in partition duration | Time-based data skew | Use histograms / adaptive boundaries |
| Rising deadlocks / lock waits | Workers writing to hot pages or indexes | Reduce concurrency, align write order, keep transactions short |
| Slow `BATCH_STEP_EXECUTION` updates | Metadata DB overload | Measure commit/polling latency, avoid overly tiny partitions |
| Deep task queue while DB has headroom | Insufficient worker/consumer capacity | Scale workers within pool limits and thread-safety bounds |

Overly narrow windows inflate `StepExecution` creation overhead, metadata rows, transaction setup, and scheduling. Overly wide windows increase skew and reduce restart granularity. Choose window widths based on **actual record counts and runtimes**, not calendar aesthetics.

### Repeatable Benchmarking

Run concurrency levels 1, 2, 4, and 8 against **the same immutable snapshot**. Collect:

- Job wall-clock time, throughput (records/s), and p50/p95 partition durations.
- Rows scanned/returned, query latency, buffer reads/cache hits, and sort spills.
- Pool active/idle/pending counts, DB CPU/IOPS, lock waits, and transaction rollbacks.
- Worker CPU, heap/GC, active threads, and connection lifetimes.
- `readCount`/`writeCount`/skip/retry counts, checkpoint age, and **exact output key reconciliation**.

Never declare partitioning successful solely because wall-clock time dropped if duplicates or omissions exist. Output correctness is an invariant of every benchmark.

## 14. Observability and Range Failure Runbook

### Per-Partition Metrics and Logs

~~~text
jobName, jobExecutionId, stepExecutionId
partitionName
fromInclusive, toExclusive (UTC)
snapshotId or hashed snapshot key
workerInstanceId
readCount, writeCount, commitCount, rollbackCount
durationMs, DB pool waitMs, query latency
last checkpoint / execution status
~~~

Because `JobParameters` and `ExecutionContext` are persisted long-term in metadata tables, never store credentials, tokens, or sensitive PII there. Logs should record only safe keys/bounds with appropriate access controls.

### Scenario A — Records Read Twice at the 06:00 Boundary

1. Verify every query uses `>= from AND < to`, checking for accidental `BETWEEN` or `<= to`.
2. Compare `fromInclusive`/`toExclusive` across the two adjacent `StepExecution` contexts.
3. Check timestamp precision and driver/binder timezone handling to ensure no sub-second truncation occurred.
4. Check whether duplicate business keys came from **retries or duplicate dispatch** rather than overlapping time windows.
5. Add a boundary test with an event at exact `06:00` before re-running.

### Scenario B — Yesterday's Record Count Is Short

1. Check `fromUtc`/`toUtc` and the timezone used to convert from the business date.
2. Determine whether late-arriving events occurred or rows had `event_time`/`snapshot_id` mutated.
3. Inspect skip/filter/read error counts and verify rows match `snapshot_id`.
4. Reconcile the watermark/manifest against actual source event IDs.
5. Backfill/reprocess idempotently; do not merely increase `gridSize`.

### Scenario C — One Window Is Unusually Slow

1. Measure the actual row count in that window and compare against other partitions.
2. Run `EXPLAIN (ANALYZE, BUFFERS)` in staging or a safe window to check index usage and pruning.
3. Check DB pool pending counts, I/O latency, lock waits, and query sort spills.
4. Propose a histogram/adaptive partition plan for a **new job instance** if needed; never re-slice partitions during a restart.

### Scenario D — Worker Crashes Mid-Chunk

1. Inspect `StepExecution` metadata and checkpoint; confirm the old worker has fully stopped.
2. Reconcile committed side effects and verify the input snapshot remains immutable.
3. Restart the **same `JobInstance`/partition plan**; do not create a new job instance just to bypass a failed status.
4. Reconcile output by business key and check for broker redeliveries if running remote partitioning.

### Scenario E — Database Overloaded When Scaling Out

1. Lower concurrency immediately to protect the DB, while monitoring connection wait times and query latency.
2. Inspect indexes, range scans, and the number of concurrently active partitions.
3. Separate metadata and business connection pools, and cap concurrent cursor connections if needed.
4. Increase workers only when DB I/O/CPU headroom exists; otherwise tune SQL or schedule the job off-peak.

## 15. Essential Test Matrix

| Scenario | Input | Expected outcome |
|---|---|---|
| Exact boundary | Events at `05:59:59.999999`, `06:00:00`, `06:00:00.000001` | Each event falls into exactly one window |
| Non-divisible span | 13 hours, `windowWidth` 6 hours | Windows of 6h, 6h, 1h; never exceeding `toExclusive` |
| Empty window | One window with 0 records | Worker completes with 0 items and no error if allowed by business rules |
| Identical timestamps | 1,000 rows sharing the same `event_time` | `ORDER BY event_time, id` is deterministic with all IDs present |
| Skewed data | One hour holds 80% of events | Skew is measured without misdiagnosing data skew as a concurrency bug |
| DST spring-forward / fall-back | New York calendar day crossing DST | Actual 23/25-hour UTC span matching the true business day |
| Late event | Event arrives after its window completed | Handled by watermark/backfill policy without silent loss |
| Worker crash | Killed mid-chunk after commits | Restarts cleanly from checkpoint with idempotent writes |
| Plan mutation | Changing `windowWidth` on restart | Detected/blocked rather than silently altering partition identity |
| Duplicate dispatch | Broker redelivers a partition | Business keys are not duplicated in output |
| Small DB pool | Scaling workers past pool capacity | Clear pending/warnings without data corruption |
| Physical partition pruning | Querying one window on a partitioned table | Planner prunes irrelevant partitions when predicates match |

### Verifying Coverage and Disjointness

For a plan producing `N` windows, verify the invariant logic:

~~~text
assert windows[0].fromInclusive == job.fromUtc
assert windows[N-1].toExclusive == job.toUtc

for i = 0..N-1:
    assert windows[i].fromInclusive < windows[i].toExclusive
    if i > 0:
        assert windows[i-1].toExclusive == windows[i].fromInclusive

for each input event:
    assert countOfMatchingWindows(event.eventTime) == 1
~~~

This is **pseudocode**. Tests should exercise boundary timestamps, identical timestamps, timezone/DST transitions, and payloads inside a realistic snapshot; checking total counts alone cannot prove you didn't simultaneously duplicate one item and drop another.

## 16. Production Readiness Checklist

- [ ] Selected the right timestamp column for the business contract (`event_time`, `ingested_at`, or `business_date`).
- [ ] All windows use **`[fromInclusive, toExclusive)`**; SQL avoids `BETWEEN` at boundaries.
- [ ] `fromUtc/toUtc` are computed in the proper timezone, accounting for calendar days/DST when required.
- [ ] `JobParameters` and the partition plan remain stable for the `JobInstance`; input snapshot/cutoff is immutable.
- [ ] `Partitioner` produces isolated `ExecutionContext` entries and deterministic partition names.
- [ ] Reader uses `@StepScope` and an `ItemStream` with stable naming/checkpointing; no shared mutable cursors.
- [ ] SQL uses a unique/stable sort key, with indexes and execution plans verified.
- [ ] Watermark, late-arrival, and backfill policies are defined.
- [ ] Writer is idempotent; external non-DB side effects use a transactional outbox or deduplication if needed.
- [ ] Batch logical partitioning is clearly separated from physical DB partitioning and each one's cost is understood.
- [ ] Partition count and concurrency are sized to DB connections, CPU, I/O, locks, and metadata overhead.
- [ ] Metrics and logs capture `stepExecutionId`, `partitionName`, time range, and snapshot.
- [ ] Tested mid-chunk restarts, duplicate dispatches, and business-key reconciliation of outputs.
- [ ] Never alter plans mid-instance, edit metadata statuses via SQL, or scale workers without profiling bottlenecks.

## 17. Hands-On Exercises

### Exercise 1 — Draw and Verify Windows

Given a job spanning `[2026-11-25T00:00Z, 2026-11-26T00:00Z)` with `Duration.ofHours(5)`, list all partitions. Prove the final window does not exceed `toUtc`. Place four events at `04:59:59.999999`, `05:00:00`, `09:59:59.999999`, and `10:00:00`, identifying which partition owns each event.

### Exercise 2 — Implement a `@StepScope` Worker

Using `TimeWindowPartitioner`, wire a manager step and a `JdbcCursorItemReader` worker. Inject `@Value("#{stepExecutionContext['fromInclusive']}")`, `toExclusive`, and `jobParameters['snapshotId']`. Add a test proving each worker reads only its assigned range and never touches adjacent partitions.

### Exercise 3 — Business Dates and DST

Compute `fromUtc`/`toUtc` for `2026-03-08` and `2026-11-01` in `America/New_York`. Compare against adding a fixed 24 hours. Explain why a **local business-day** reconciliation job calculates bounds differently from a 24-hour UTC-sliced job.

### Exercise 4 — Late Events and Watermarks

An event occurred at 10:00 but has `ingested_at=13:00`, after the job already processed `[00:00, 12:00)` at 12:10. Design two approaches: (a) waiting on a watermark aligned with the lateness SLA; (b) backfilling the prior window with an idempotent writer. Explain how duplicate outputs are prevented.

### Exercise 5 — Data-Driven Load Balancing

Four 6-hour windows hold 1, 2, 12, and 1 million records respectively. Propose a histogram-based adaptive partition plan so one worker does not carry nearly the entire load. Describe how to **persist a manifest** so restarts preserve the exact same plan.

### Exercise 6 — Controlled Benchmarking

On the same snapshot, run 1, 2, 4, and 8 workers. Record throughput, DB pool pending counts, CPU/I/O, p95 partition duration, and the set of processed event IDs. Identify the point where adding workers stops helping and determine whether the bottleneck is indexing, skew, or contention.

**Self-check questions:** Why is `event_time < toExclusive` safer than `BETWEEN`? Why does every worker need `@StepScope` when the reader holds a cursor? Does increasing `gridSize` automatically increase active worker threads? Why can a calendar day be 23 hours long? When does a watermark differ from a snapshot? Why is a time index alone insufficient if data is skewed? Why must you avoid changing partition names or checkpoint keys across restarts?

## 18. Summary

**Time-range partitioning** lets Spring Batch break large datasets into independent `StepExecution` slices that run in parallel with isolated checkpoints. The core rule is using **half-open windows `[fromInclusive, toExclusive)`**, explicit UTC bounds, a stable partition plan, and deterministic SQL ordering.

Effective scaling goes beyond creating more windows. You need **snapshots/watermarks and late-arrival policies, restartable `@StepScope` readers, idempotent writers, proper indexes and execution plans, and realistic connection/CPU/I/O budgets**. Separating batch logical partitioning from physical DB partitioning, measuring skew, and reconciling business keys lets you scale throughput without sacrificing correctness or recoverability.
