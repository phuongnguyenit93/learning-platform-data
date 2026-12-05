# Comparing Single-Partition Batches with Bounded Asynchronous Writes

In **SPRING_DATA_CASSANDRA**, "writing many records" does not mean "packing every `INSERT` into one `BATCH`." Apache Cassandra organizes data by **partition key** and distributes replicas across nodes; a batch spanning multiple partitions forces the coordinator to coordinate across multiple nodes, driving up latency and load. Conversely, firing individual asynchronous statements without bounding in-flight requests can overflow driver queues or overload the cluster.

This exercise belongs to the **Practice** chapter and compares two specific strategies:

- **Single-partition batch:** grouping several `INSERT`s sharing **the same partition key** into a small `UNLOGGED BATCH` sent as one CQL request.
- **Bounded asynchronous writes:** sending individual `INSERT`s via `CqlSession.executeAsync(...)`, capping active pending requests at `maxInFlight` using a `Semaphore`.

We will design the data model, write illustrative Java code, measure throughput/latency, verify persisted results, and derive selection criteria. Examples use **Java 17+**, Java Driver 4.x APIs compatible with your project's Spring Data Cassandra version, and a test keyspace. `CassandraRepository` and `CassandraTemplate` remain suitable for regular CRUD; calling the driver directly here lets us observe batch structure, in-flight request counts, and completion timing clearly.

> **Goal:** measure empirically to answer "when writing many events into one partition, do small batches or bounded async requests better match our workload and consistency needs?" Do not assume upfront that one option is always faster.

## 1. Expected Outcomes and Comparison Conditions

After this lesson, you will be able to:

1. Distinguish Cassandra `BATCH` from relational database transactions and repository `saveAll()` calls.
2. Write prepared `INSERT` statements matching the partition key and CQL types.
3. Group mutations sharing **the same partition** into small `UNLOGGED BATCH`es.
4. Bound in-flight async requests, handle both submission errors and completion errors, and avoid calling `join()` inside loops.
5. Fairly measure rows written/sec, CQL requests/sec, p95/p99 latency, errors/timeouts, and replica impact.
6. Verify persisted data and choose a strategy based on throughput, latency, correctness, cost, and operational limits.

The experiment requires at least two runs sharing the same total mutation count, row size, consistency level, replication, driver configuration, and external load. A batch of 8 rows is still **8 mutations**, though typically **1 request** sent to the driver/coordinator. Therefore, counting `execute(...)` calls alone cannot prove higher write throughput.

## 2. Designing the Table Around Queries and Partitions

The application collects per-tenant events by day. The API reads a tenant's events over a time span, so use this table:

```sql
-- Lab keyspace already exists, with replication configured for the test DC.
CREATE TABLE IF NOT EXISTS lab.events_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at ASC, event_id ASC);
```

Here:

| Column | Role | Significance for the Experiment |
| --- | --- | --- |
| `tenant_id` and `bucket_day` | **Composite partition key** | Rows sharing **both values** belong to the same logical partition. |
| `occurred_at`, `event_id` | Clustering columns | Orders and uniquely identifies rows within the partition. |
| `payload` | Regular column | Payload size affects bandwidth, storage, compaction, and latency. |

In Cassandra, "same tenant" **is not enough** to mean same partition if `bucket_day` differs. For example, Tenant A on day 01 and Tenant A on day 02 belong to **two different partitions**, because the partition key is `(tenant_id, bucket_day)`.

Read query to verify one partition:

```sql
SELECT tenant_id, bucket_day, occurred_at, event_id, payload
FROM lab.events_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?;
```

`?` is a bind marker for the Java Driver; replace with appropriate literals when running in `cqlsh`. This query supplies the full partition key; for large results, read page by page rather than running `SELECT *` and holding everything in memory. This table requires neither secondary indexes nor `ALLOW FILTERING` for the designed access pattern.

### 2.1. Comparable Test Data

Assume each approach writes **10,000 events**, each with roughly 256 ASCII characters of payload, into **one test tenant/day**. Pick unique `event_id`s and distinct timestamps. To prevent later runs from merely updating rows from earlier runs (since `INSERT` in Cassandra has upsert semantics), use a **fresh test partition per run** with identical scale and distribution. Never mix test data with production tenants.

Beyond the single-partition scenario, also test a **multi-partition** variant, such as 100 tenants/days. Even then, each batch must still group only rows sharing `(tenant_id, bucket_day)`; never dump all 100 partitions into one large `UNLOGGED BATCH`.

## 3. Understanding CQL BATCH Accurately

Cassandra `BATCH` is a mechanism to send **a group of mutations**, not a default accelerator for every `INSERT`.

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO lab.events_by_tenant_day
        (tenant_id, bucket_day, occurred_at, event_id, payload)
    VALUES
        (11111111-1111-1111-1111-111111111111,
         '2026-11-25', '2026-11-25T09:00:00Z',
         22222222-2222-2222-2222-222222222222, 'event-A');

    INSERT INTO lab.events_by_tenant_day
        (tenant_id, bucket_day, occurred_at, event_id, payload)
    VALUES
        (11111111-1111-1111-1111-111111111111,
         '2026-11-25', '2026-11-25T09:00:01Z',
         33333333-3333-3333-3333-333333333333, 'event-B');
APPLY BATCH;
```

Both mutations above share the same composite partition key, making this a **single-partition batch**. In real Java code, bind values via prepared statements rather than building CQL via string concatenation from input data.

| Submission Type | Purpose / Caveat | Suitable for This Experiment? |
| --- | --- | --- |
| Single-partition `UNLOGGED BATCH` | Reduces round-trips/submissions for a small mutation group; avoids logged-batch batchlog overhead. | **Yes**, this is the measured variant. |
| `LOGGED BATCH` | Uses a batchlog to help ensure batch mutations replay after certain failures; still lacks RDBMS transaction isolation/rollback. | Test separately if business semantics require logged batches; do not default to it for throughput. |
| Multi-partition `UNLOGGED BATCH` | Can trigger warnings and force coordinators across multiple partitions/nodes; poor bulk-load tool. | **No**, do not mix cross-partition in the main benchmark. |
| `COUNTER BATCH` | Dedicated to counter mutations and counter-specific rules. | Not applicable to regular event tables. |
| Individual async `INSERT`s | Independent requests capable of concurrent token-aware routing. | **Yes**, provided in-flight requests are bounded. |

**Key points:**

- Batching **does not speed up writes linearly with row count**. 8 mutations inside a batch still must be applied by Cassandra across replicas. It may cut request/coordinator overhead while increasing per-request size and cost.
- Logged batches incur batchlog overhead; using cross-partition batches to chase speed is usually a design flaw. Never batch rows spread across many partitions by default.
- A batch **is not** a SQL transaction with rollback and full read/write isolation. A timeout/error sending a batch can leave write outcomes **indeterminate**; you need a verification strategy.
- Never replace backpressure with giant batches. Track mutation size in **bytes**, not just row count; large payloads can make a batch small in rows yet huge in network/heap cost.
- Batching does not solve **hot partitions**: every mutation for the same key still hits the same replica set. Increasing batch size or concurrency can make a hot partition even hotter.
- Choose `LOGGED`, `UNLOGGED`, and batch sizes based on semantics and benchmarks on your actual Cassandra version; never infer full atomicity/isolation from the word "batch."

## 4. What Is a Bounded Asynchronous Write?

Basic model:

```mermaid
flowchart TD
    P[Producer: event list] --> S{Free permit?}
    S -->|Yes| Q[Bind 1 INSERT and executeAsync]
    S -->|No| W[Wait for permit on worker/harness]
    W --> S
    Q --> C[Driver/coordinator/replicas]
    C --> R[CompletionStage succeeds or fails]
    R --> U[Record outcome, release permit]
    U --> S
```

Suppose `maxInFlight = 32`. Once 32 requests are pending without completion callbacks, the producer **stops sending more** and waits for a permit. This bounds application-side pending requests and prevents unbounded queue growth. It **does not** guarantee the cluster handles at most 32 physical operations: replication, retries, speculative executions, concurrent traffic from other services, and driver internals still apply.

Three easily confused patterns:

1. **Sequential:** call `execute(...)` and wait for each command one by one; low pressure, but wastes network round-trip time.
2. **Unbounded async:** create and submit tens of thousands of `CompletionStage`s immediately; easily saturates pools/queues and causes timeouts.
3. **Bounded async:** submit only when a permit is available, release on completion; achieves tunable bounded concurrency.

This example calls `Semaphore.acquire()` on a **worker or benchmark driver**, so waiting for a permit **blocks the producer thread**. Never call this blocking version directly on a WebFlux/Reactor event loop. In reactive apps, use `flatMap` with a concurrency cap or equivalent non-blocking backpressure so the event loop is never stalled.

## 5. Common Java Code Shared by Both Approaches

The snippets below focus on Java Driver 4.x (`com.datastax.oss.driver.api.*`). In a Spring Boot application, **reuse** the managed `CqlSession` rather than opening/closing sessions per request. Verify compatibility between Spring Data Cassandra and the Java Driver per your project dependencies.

Main imports:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BatchStatementBuilder;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Statement;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
```

Event structure:

```java
record DemoEvent(
    UUID tenantId,
    LocalDate bucketDay,
    Instant occurredAt,
    UUID eventId,
    String payload
) {}
```

Prepare the statement **once** and reuse it across both approaches:

```java
PreparedStatement insert = session.prepare(
    "INSERT INTO lab.events_by_tenant_day "
  + "(tenant_id, bucket_day, occurred_at, event_id, payload) "
  + "VALUES (?, ?, ?, ?, ?)");
```

Assume `session` is an active `CqlSession` and keyspace `lab` is configured with appropriate replication. Never create a new `PreparedStatement` inside every loop iteration; preparing and metadata lookups have overhead.

Helper to bind one `INSERT`:

```java
static BoundStatement bindInsert(
        PreparedStatement insert,
        DemoEvent event
) {
    return insert.bind(
            event.tenantId(),
            event.bucketDay(),
            event.occurredAt(),
            event.eventId(),
            event.payload())
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
}
```

Java types `UUID`, `LocalDate`, `Instant`, and `String` map to `uuid`, `date`, `timestamp`, and `text`. `LOCAL_QUORUM` works as expected only when topology, RF, and live replicas align; benchmarks must use **the same consistency level** across all variants. You may pick a different level for your environment, but never change CL between approaches and compare throughput.

### 5.1. Why Are Stable IDs and Timestamps Needed?

In Cassandra, a normal `INSERT` is an **upsert**, not a statement that rejects duplicate keys. Re-running a test with the same keys measures updating existing cells instead of inserting new rows, skewing results. Use fresh keys for each run; when testing retries, keep **the same event identifier** and define the write's idempotency semantics.

If an operation uses TTL, server-generated timestamps, counter increments, or service-side effects, retries can change outcomes. Never assume every `INSERT` is idempotent in every context; analyze the mutation type and timestamp/TTL rules before enabling retries.

## 6. Approach A: Small UNLOGGED Batches Within **One Partition**

In this example, `batchSize = 8`. The helper below accepts a list sharing **the same `tenantId` and `bucketDay`**; if data mixes partitions, it fails fast to prevent accidentally creating multi-partition batches.

```java
static List<BatchStatement> makeSinglePartitionBatches(
        PreparedStatement insert,
        List<DemoEvent> events,
        int batchSize
) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be > 0");
    }
    List<BatchStatement> batches = new ArrayList<>();
    if (events.isEmpty()) {
        return batches;
    }

    UUID tenantId = events.get(0).tenantId();
    LocalDate day = events.get(0).bucketDay();

    for (DemoEvent e : events) {
        if (!tenantId.equals(e.tenantId())
                || !day.equals(e.bucketDay())) {
            throw new IllegalArgumentException(
                "Only group mutations sharing the same composite partition key");
        }
    }

    for (int offset = 0; offset < events.size(); offset += batchSize) {
        BatchStatementBuilder builder =
            BatchStatement.builder(DefaultBatchType.UNLOGGED);

        int end = Math.min(events.size(), offset + batchSize);
        for (int i = offset; i < end; i++) {
            builder.addStatement(bindInsert(insert, events.get(i)));
        }

        batches.add(builder.build()
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM));
    }
    return batches;
}
```

`bindInsert` sets consistency on each bound statement for single-write mode; the batch also sets consistency on the **`BatchStatement`**. When using batches, batch-level settings govern the request; check the consistency-override rules of your running driver version.

With `events.size() = 10_000` and `batchSize = 8`, this produces roughly **1,250 CQL requests**, each carrying up to eight mutations. If not evenly divisible, the last batch holds fewer than eight. An illustrative synchronous loop:

```java
List<BatchStatement> batches =
    makeSinglePartitionBatches(insert, events, 8);

long startNanos = System.nanoTime();
for (BatchStatement batch : batches) {
    session.execute(batch);
}
long elapsedNanos = System.nanoTime() - startNanos;
```

This is a **synchronous batch**, used as a reference baseline. Do not use it alone to draw conclusions about batching vs. async, because the two runs also differ in **concurrency level**. In the benchmark section, we will also measure **bounded async batches** to isolate the effect of grouping from the effect of concurrency.

**Practical limits:** never treat `batchSize = 8` as a universal rule. If `payload` grows or row counts increase, a batch can exceed byte budgets or internal thresholds, triggering warnings or rejections. Monitor serialized batch byte size, server warnings, and `batch_size_warn_threshold`/`batch_size_fail_threshold` settings **for your deployed Cassandra version**. For writes spanning many partitions, send bounded individual mutations or redesign the model instead of sending giant batches.

## 7. Approach B: Async Single Statements with Bounded In-Flight Count

Java Driver 4.x returns `CompletionStage<AsyncResultSet>` from `CqlSession.executeAsync(...)`. `CompletionStage` signals completion or failure of the operation, without guaranteeing callbacks run on the caller's thread. For `INSERT`, there are no rows to iterate as in `SELECT`; here the callback records success/failure statistics.

To avoid unbounded submission, enforce `maxInFlight` with a `Semaphore`:

```java
record RunStats(
    long cqlRequests,
    long failedRequests,
    long elapsedNanos
) {
    double requestsPerSecond() {
        return cqlRequests / (elapsedNanos / 1_000_000_000.0);
    }
}

static RunStats runAsyncBounded(
        CqlSession session,
        List<? extends Statement<?>> requests,
        int maxInFlight
) throws InterruptedException {
    if (maxInFlight <= 0) {
        throw new IllegalArgumentException("maxInFlight must be > 0");
    }

    Semaphore permits = new Semaphore(maxInFlight);
    CountDownLatch finished = new CountDownLatch(requests.size());
    AtomicInteger failures = new AtomicInteger();
    long started = System.nanoTime();

    for (Statement<?> request : requests) {
        // Run on a producer/benchmark worker, not on a Reactor event loop.
        permits.acquire();
        try {
            session.executeAsync(request).whenComplete((ignored, error) -> {
                try {
                    if (error != null) {
                        failures.incrementAndGet();
                    }
                } finally {
                    permits.release();
                    finished.countDown();
                }
            });
        } catch (RuntimeException submitError) {
            // Release permits on both synchronous submit errors and async failures.
            failures.incrementAndGet();
            permits.release();
            finished.countDown();
        }
    }

    finished.await();
    return new RunStats(
        requests.size(),
        failures.get(),
        System.nanoTime() - started);
}
```

This is a **bounded-size benchmark runner**. It assumes:

- The Java Driver has an appropriate request timeout configured so stalled operations do not hang forever; production apps need a deadline/watchdog and a plan for interrupted producers.
- `finished.await()` runs on a **benchmark worker**, not a WebFlux request-handling thread.
- `requests` is already held in memory, so **total statements are not input-bounded in memory**. The semaphore bounds **in-flight requests awaiting completion**, not pre-built data. For large ingestion pipelines, use a bounded source/queue or reactive stream with backpressure and keep buffered records small.
- The callback only updates counters and releases the permit; never parse huge payloads, run blocking I/O, or do heavy work on driver completion threads.
- `failures` counts failed **requests**. For async batches, one failed request can contain multiple mutations; report `mutationCount` too and verify persisted data rather than assuming one failed request always equals one failed row.

**Key details to read in the code:** `permits.acquire()` executes **before** `executeAsync()`; `permits.release()` runs in both the completion path **and** the synchronous submit-error catch block. Forgetting to release a permit can deadlock the producer. Calling `stage.toCompletableFuture().join()` inside each iteration degrades this async runner back into sequential waiting and fails to exercise concurrency.

### 7.1. Preparing the Single-Insert List

```java
List<BoundStatement> singleInserts = new ArrayList<>();
for (DemoEvent event : events) {
    singleInserts.add(bindInsert(insert, event));
}

RunStats asyncSingles = runAsyncBounded(
    session, singleInserts, 32);
```

With `events.size() = 10_000`, this sends **10,000 requests** with at most **32 in-flight requests** at once, each carrying one mutation.

`32` is only a starting point for measurement. Test smaller, medium, and larger levels (e.g., 4, 16, 32, 64) if the cluster can handle them; identify where throughput plateaus or p99/timeouts/queues start degrading. Never assume "more in-flight is always faster."

### 7.2. Control Variant: Bounded Async Batches

To isolate **batching** from **concurrency**, reuse the exact same bounded runner to send batches:

```java
List<BatchStatement> batches =
    makeSinglePartitionBatches(insert, events, 8);

// Up to 4 batches in flight: at most 4 x 8 = 32 mutations submitted.
RunStats asyncBatches = runAsyncBounded(
    session, batches, 4);
```

Both runs cap in-flight mutations at **approximately 32** by maximum count: 32 single inserts vs. 4 batches × 8 rows. Yet they are **not strictly equivalent** in resource usage: request sizes, coordinator processing times, batch overhead, and spread differ. You can also test equal `maxInFlight` measured by **request count** to examine another axis.

## 8. Designing a Fair Benchmark Matrix

To properly answer the title's question, do not run just one `batch sync` and one `async singles` trial. Differences can stem from batching, concurrency, caching, or upserting over existing rows. Proposed matrix:

| Code | Strategy | Mutations per 10,000 rows | CQL Requests | In-Flight Bound |
| --- | --- | ---: | ---: | --- |
| **A0** | Synchronous single-row `INSERT` (baseline) | 10,000 | 10,000 | 1 request |
| **A1** | Sync `UNLOGGED BATCH` of 8 rows | 10,000 | 1,250 | 1 batch |
| **B1** | Async single-row `INSERT` | 10,000 | 10,000 | 32 requests |
| **B2** | Async `UNLOGGED BATCH` of 8 rows | 10,000 | 1,250 | 4 batches (~32 mutations) |

For deeper study, repeat B1 at `maxInFlight` 4/16/64 and B2 with batch sizes 2/4/8/16, while **not changing too many parameters at once**. Stop ramping load once timeouts/unavailable errors climb, node saturation hits, or batch size/latency crosses your threshold.

### 8.1. Preparing Runs

1. **Test cluster:** never benchmark directly against sensitive or production data. Record Apache Cassandra version, Java Driver version, Spring Data/Boot version, RF, DC, node count, and server/driver configurations.
2. **Consistent conditions:** identical table schema, `LOCAL_QUORUM` (or chosen CL), payload, row count, expected partition size, statement type, test duration, and client resources.
3. **Prepared statements:** reuse a single prepared `INSERT`; never include `prepare()` time in one strategy without the other.
4. **Isolate data per run:** generate a fresh equivalent tenant/day per run or reset lab data via a controlled procedure. Never run A1 over the same keys just written by B1 and treat both as fresh inserts.
5. **Warm-up:** run a small separate dataset to stabilize drivers/connections/JVM and discard warm-up results. Execute multiple rounds, alternating strategy order to reduce bias from caches, GC, and cluster temperature.
6. **Parallel measurements:** measure elapsed time from submission start until all callbacks complete, request latency histograms, and Cassandra/node metrics over the exact measurement window.
7. **Data verification:** mark a run successful only when there are zero unhandled errors and persisted data matches. On timeouts, treat write outcomes as **indeterminate** before retrying or claiming failure.

### 8.2. Throughput Formulas

Let `N` be the number of mutations verified valid after inspection, and `T` be elapsed seconds of a completed run:

```text
throughput_mutations_per_second = N / T

throughput_requests_per_second  = CQL requests / T

average_mutations_per_request   = mutations / CQL requests

error_request_rate              = failed requests / submitted requests
```

Purely **arithmetic example** (not real measured output): completing 10,000 mutations in 5 seconds yields 2,000 mutations/s; with 8-row batches, CQL requests are about 1,250, or 250 requests/s. Never report 250 requests/s as 250 events/s.

**Specify the latency unit:**

- For single inserts: request latency closely reflects single-mutation latency when no app-side queuing occurs.
- For 8-row batches: request latency is the time for **an entire batch** to be acknowledged, not individual row latency.
- For both: business-perceived latency may include waiting for permits/queues, binding, the request itself, and callback handling; measure **end-to-end event latency** too if API/ingestion SLOs are per-event.
- Capture **p50/p95/p99**, throughput, error/timeout rates, and inter-node skew. Never compare means alone.

To measure request p95/p99 accurately, capture `long sentAtNanos = System.nanoTime()` right before `executeAsync()` and record `System.nanoTime() - sentAtNanos` inside the callback to a thread-safe timer/histogram. Keep bounded samples for error counters/logs; never create per-tenant or per-event-ID metric labels.

## 9. Verifying Data After Writing

Cassandra acknowledging requests at the chosen consistency level is a useful signal, yet completing the practice accurately requires verifying **row counts and values** in the test partition. For a bounded 10,000-event test set, page through results and compare against expected `event_id`s:

```java
PreparedStatement select = session.prepare(
    "SELECT event_id FROM lab.events_by_tenant_day "
  + "WHERE tenant_id = ? AND bucket_day = ?");

BoundStatement bound = select.bind(tenantId, bucketDay)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(500);

int observedRows = 0;
java.util.Set<UUID> observedIds = new java.util.HashSet<>();

for (com.datastax.oss.driver.api.core.cql.Row row
        : session.execute(bound)) {
    observedRows++;
    observedIds.add(row.getUuid("event_id"));
}

// Compare observedRows and observedIds with the eventIds written in this test run.
```

This snippet uses Java Driver 4.x's synchronous `ResultSet`; iterating it may fetch subsequent pages and block the benchmark worker. Run this **after** stopping the write timer, on a test partition of known bounded size. Never scan the entire keyspace to verify, and never run `COUNT(*)` on unbounded production partitions. When payload integrity must be checked, compare `payload` values for a sample or the entire test set as required.

This exercise uses `PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)`; thus the same `event_id` with a different `occurred_at` creates **two distinct rows**. Verify the **full key** set if test data could collide on `event_id`.

### 9.1. Reading Events Across Multiple Partitions

For real workloads spanning many tenants/days, read each matching partition with query-level pagination, avoiding `ALLOW FILTERING`. If the application must page continuously across buckets, maintain cursors per stream and merge order in the service layer. Because this practice focuses on the **write path**, avoid accidentally making verification heavier than the measured workload.

## 10. Errors, Timeouts, and Retries Can Skew Conclusions

The two write paths have different retry semantics at the **request unit** level. A failed single async request leaves only its single mutation uncertain; a failed batch request can leave **multiple mutations** in an uncertain state. In Cassandra, a timeout **never proves the data was not applied**.

| Scenario | What to Check | What to Avoid |
| --- | --- | --- |
| `InvalidQueryException` or CQL type mismatch | Schema, partition key, `uuid/date/timestamp/text` types, mapping | Increasing batch size/concurrency to "fix" the query. |
| `WriteTimeoutException` / request timeout | Statement type, CL, replicas, request outcome, idempotency | Retrying infinitely and assuming all mutations definitely failed. |
| `UnavailableException` | Available replicas vs. consistency level; check RF/DC | Blaming batching when the cluster lacks replicas. |
| Saturated driver queue/pool | In-flight count, pending requests, app-wide concurrency | Submitting unbounded async requests to "boost throughput." |
| Batch size warning/failure | Byte size and mutation count in batch; server thresholds | Using huge batches to minimize request counts at all costs. |
| Hot partition / high write p99 | Write rate to same composite key, replica metrics | Assuming single-partition batching distributes writes across the cluster. |
| Fewer rows found than expected | Callback errors, timeouts, duplicate keys/upserts, wrong partition read, TTL | Looking only at `requests completed` counters. |

**Idempotency must be designed intentionally:**

- Assign stable `event_id`s per event and manage timestamps/TTLs via clear rules.
- Repeating an `INSERT` with the same key normally upserts by timestamp and last-write-wins; never assume that is safe for every side effect or update type.
- Never blindly mark `Statement.setIdempotent(true)` when operations involve counters, execution-time-dependent TTLs, or non-idempotent mutations.
- When writing to multiple tables for different query patterns, implement reconciliation and partial-failure handling; a single-partition `UNLOGGED BATCH` does not cover multiple partitions.
- Batches involving special features (LWT, counters) obey strict CQL rules; do not mix them arbitrarily into demo batches.

## 11. Observing Both Application and Cassandra

In Spring Data Cassandra, repositories/`CassandraTemplate` provide convenient APIs, yet benchmarks should inspect **actual CQL requests** and replica behavior. Suggested metrics:

| Layer | Metric | Meaning |
| --- | --- | --- |
| Application | Mutations/s, CQL requests/s, p50/p95/p99, errors/timeouts | Separates row write rate from request rate. |
| Application | In-flight count, permit wait time, queue size, heap, CPU, GC | Evaluates backpressure and producer pressure. |
| Driver | Request latency, throttling/connection metrics if available, retries | Detects client-side bottlenecks, not just server-side ones. |
| Cassandra | Write latency, write timeouts, pending tasks, CPU, disk I/O, compaction | Checks whether coordinators/replicas are overloaded. |
| Cassandra | Partition size, top hot partitions, tombstones/SSTables | Detects overloaded or abnormally large partitions. |

Depending on Cassandra version and operator privileges, tools like `nodetool tablestats lab`, `nodetool tablehistograms lab events_by_tenant_day`, and cluster monitoring can help; note that `nodetool` values can be estimates or aggregates. Never treat one `nodetool` command as sole proof that batching is faster. For a single-partition test, directing all writes to that partition's replica set often becomes the bottleneck: **client-side optimization cannot fix a partition key bottleneck**.

To reduce noise, compare within the same DC, on equivalent node hardware, under comparable background load, across multiple rounds. Never put per-event UUIDs into metric labels because of excessive cardinality.

## 12. What Role Do Spring Data Repository and CassandraTemplate Play?

Example repository:

```java
public interface EventRepository
        extends CassandraRepository<EventEntity, EventKey> {
}
```

Here `EventEntity` and `EventKey` map to `events_by_tenant_day`, with both `tenantId` and `bucketDay` in the partition key. `repository.save(entity)` is a convenient write operation; `saveAll(entities)` **must not be assumed** to execute as a single `UNLOGGED BATCH`, nor does it imply the library automatically caps async concurrency. Inspect your exact implementation/version and generated CQL.

`CassandraTemplate` supports Spring Data mapping, conversion, and CQL operations; the library offers batch/bulk capabilities depending on version, yet cannot replace verifying **shared partition keys**, semantics, and request bounds. To compare both techniques at the driver level, this practice intentionally uses `CqlSession` and prepared statements.

When using `ReactiveCassandraTemplate` or `ReactiveCassandraRepository`, you still need bounded concurrency. Conceptual Project Reactor example:

```java
// Conceptual reactive write path, depending on your Spring Data API/version.
Flux.fromIterable(events)
    .flatMap(event -> reactiveCassandraTemplate.insert(toEntity(event)), 32)
    .then();
```

`toEntity(event)` is an application-provided mapper. The pipeline above must be **subscribed to or returned** from a reactive boundary to execute; `32` caps concurrent inner publishers in `flatMap`, which is not equivalent to building a CQL `BATCH`. Monitor backpressure, resources, and side effects, and never call `block()` on an event loop. Without Reactor or the reactive module, use the bounded async driver loop shown earlier.

## 13. When Should You Choose Which?

| Scenario | Preferred Approach to Test | Why |
| --- | --- | --- |
| Small writes, simple code needed | Standard Repository/`CassandraTemplate` | Fewer moving parts; prioritizes correctness and maintainability. |
| Many rows in **the same partition**, small mutation groups, reducing request overhead | Small `UNLOGGED BATCH`; benchmark against async | May reduce network/coordinator overhead while respecting byte limits and replica load. |
| Many rows across **many partitions** with well-distributed keys | **Bounded** individual async | Enables token-aware routing, avoids large multi-partition batches; preserves backpressure. |
| One very hot key, saturated replicas | Shard/bucket by query pattern plus bounded concurrent writes | Neither batching nor async moves a single partition onto extra nodes. |
| Mutation group with business atomicity needs | Evaluate `LOGGED BATCH`/LWT semantics or redesign workflow | Cassandra's specific guarantees differ from SQL transaction isolation/rollback. |
| Continuous ingestion under strict SLOs | Throttled pipeline, benchmarked batch size/concurrency, queue and retry monitoring | Achieves throughput while protecting p99 latency and avoiding resource exhaustion. |

There is no universal conclusion that "batch always wins" or "async always wins." Small single-partition batches can reduce request counts yet increase per-batch latency; async individual mutations can achieve strong throughput at the right concurrency yet overheat a partition or trigger retries/timeouts past a threshold. Base your choice on **latency, mutations/s, correctness, and cluster cost** under matching load conditions.

## 14. Self-Directed Extension Exercises

Run these sequentially in your test environment and record results per run:

1. Keep mutation count, payload, and CL fixed. Run B1 with `maxInFlight` at 4, 16, 32, and 64. Where does throughput saturate, and when do p99 or error rates rise?
2. Keep mutation count fixed and compare A1/B2 with batch sizes 2, 4, 8, and 16. How do batch byte size and Cassandra write latency shift?
3. Keep total mutations fixed, but spread data across 100 partitions. Batch **only within each partition**. Which approach better utilizes token distribution?
4. Increase load on a hot partition, stopping if the cluster signals saturation. Does tweaking batch size or concurrency rescue a hot partition?
5. Repeat measurements with a larger payload at the same CL and RF. Does a batch size that worked for small payloads become problematic?
6. Simulate several request timeouts in a test environment; observe whether all mutations are guaranteed absent, and define how to verify before retrying.
7. Write a report stating hypotheses, cluster specs, methodology, throughput/p99 charts, error counts, data verification, conclusions, and measurement limitations.

### Template Table for Recording Real Results

| Run | Batch size | maxInFlight | Mutations/s | CQL requests/s | Per-request p95/p99 | Errors/timeouts | Data verified |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| A0 | 1 | 1 | _(measured)_ | _(measured)_ | _(measured)_ | _(measured)_ | _(checked)_ |
| A1 | 8 | 1 | _(measured)_ | _(measured)_ | _(measured)_ | _(measured)_ | _(checked)_ |
| B1 | 1 | 32 | _(measured)_ | _(measured)_ | _(measured)_ | _(measured)_ | _(checked)_ |
| B2 | 8 | 4 | _(measured)_ | _(measured)_ | _(measured)_ | _(measured)_ | _(checked)_ |

In your report, state explicitly whether p95/p99 refers to **CQL request latency** or **per-event latency**. Without consistent definitions, comparing B1 and B2 easily misleads even when numbers look convincing.

## Takeaways

- Small `UNLOGGED BATCH`es within **one partition** can reduce CQL request counts, but do not automatically boost throughput or spread out a hot key; large or multi-partition batches carry performance risks.
- Async writes require **bounding in-flight work** and handling success, failure, and timeout paths. Simply calling `executeAsync()` does not give the system backpressure.
- Hold **schema, equivalent data, replication, consistency, environment, and resource bounds** constant; run multiple trials and measure mutations/s, request latency, p99, errors, and cluster load.
- Isolate batching effects from concurrency effects by including a **bounded async batch** variant; never compare synchronous batches directly against async singles to draw conclusions solely about batching.
- Verify persisted data after writes and understand timeout/upsert/retry semantics; a failed request **does not always** mean every mutation went unapplied.
- Spring Data Cassandra provides entity mapping, repositories, and `CassandraTemplate`; real-world performance remains governed by **partition keys, consistency, paging, data size, and load distribution**.
