# Comparing Batches With Bounded Asynchronous Requests in Spring Data Cassandra

When an application needs to write thousands or millions of records into **Apache Cassandra**, two approaches are often weighed against each other:

1. Packing multiple mutations into a **CQL BATCH** statement.
2. Sending many **independent, asynchronous** mutations via the Java Driver while capping the number of concurrently executing requests (*bounded concurrency*).

These two approaches solve **two different problems**. BATCH is primarily a mechanism for **grouping write operations with specific semantics**: logged, unlogged, or counter batches. Bounded async **throttles traffic and exploits parallelism** across multiple partitions/nodes, yet **does not create group atomicity**. Choosing the wrong one can overload coordinators, generate unnecessary batchlog I/O, spike p99 latency, and cause duplicate or inconsistent writes when retrying after timeouts.

This lesson belongs to the **Batch** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, CQL queries, and the Java Driver. It covers partition modeling, the batchlog, bounding `in-flight` requests, backpressure, failures, and idempotency; and provides examples using Spring Data Cassandra, Java Driver 4.x, reactive programming, and a reproducible benchmarking plan.

> **Selection rule:** If multiple mutations need the **semantics of a small write group**, evaluate the corresponding batch type. If many independent rows simply need **high throughput**, start with **prepared statements + async requests with bounded concurrency**, monitoring latency, timeouts, and cluster load. **Never use multi-partition LOGGED batches as a default bulk ingestion accelerator.**

## 1. Two Concepts Commonly Equated

### BATCH: Grouping Mutations Into One CQL Command

Example:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO events_by_account_day (
        account_id, bucket_day, occurred_at, event_id, event_type
    ) VALUES (?, ?, ?, ?, ?);

    INSERT INTO events_by_account_day (
        account_id, bucket_day, occurred_at, event_id, event_type
    ) VALUES (?, ?, ?, ?, ?);
APPLY BATCH;
```

Cassandra receives one **batch statement** containing mutations. A batch has its own **type**, atomicity/isolation rules, and payload limits. Having multiple `INSERT`s in a batch does not guarantee they share a partition key: you must inspect the **bound values**.

### Bounded Async: Many Separate Statements, With a Cap

```text
Event source
    |
    v
Producer / scheduler
    |
    v
Cap at most K uncompleted requests
    |                |                |
    v                v                v
executeAsync(S1) executeAsync(S2) executeAsync(S3)
    |                |                |
    v                v                v
Different replicas/partitions by token
    |                |                |
    +------ completion + outcome ------+
                   |
                   v
        Release slot for next request
```

Each statement has its **own success/failure outcome**. There is no overarching transaction. The number of requests awaiting acknowledgment is bounded, never growing unboundedly with input size.

Important distinction: **bundling commands** is not **throttled parallelism**. A batch may hold scattered mutations yet still route through a single coordinator; a bounded async stream can distribute statements across multiple appropriate coordinators/replicas via the driver's load-balancing policy.

## 2. Design Tables Around Queries Before Choosing a Write Path

Suppose a system receives transaction events and needs to read "the 20 most recent events for account A on day D":

```sql
CREATE TABLE events_by_account_day (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    amount_minor bigint,
    PRIMARY KEY ((account_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Here:

- The **partition key** is the pair `(account_id, bucket_day)`.
- `occurred_at` and `event_id` are **clustering columns**.
- Two events for the same account on different days belong to **two different partitions**.
- Two events for different accounts on the same day also belong to **two different partitions**.
- Reading by account and day pinpoints one partition without scanning the whole table.

```sql
SELECT occurred_at, event_id, event_type, amount_minor
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
LIMIT 20;
```

When choosing between batching and async, the **actual partition key of each mutation** matters more than row count or table name. If 100,000 events land in one gigantic partition, splitting them into async requests will not cure a hot partition; you must revisit bucketing/sharding and read queries. If events spread evenly across many partitions, bounded async can exploit load distribution far better.

## 3. Logged, Unlogged, and Counter Batches: Recalling Exact Scope

| Type | Primary Purpose | Critical Limitation |
|---|---|---|
| `LOGGED` | For multi-partition batches, uses the **distributed batchlog** to help complete all accepted mutations per Cassandra semantics | **No isolation across multiple partitions**; adds batchlog overhead |
| `UNLOGGED` | Groups mutations **without a distributed batchlog**, usually appropriate when all share one partition | Across multiple partitions, may partially apply on failure |
| `COUNTER` | Groups increments/decrements on counter columns | Never mix with regular mutations; counter increments are **not idempotent** |
| Many independent async requests | Throttles and distributes individual mutations | No group atomicity; must handle each outcome and retry individually |

**Note:** Cassandra can optimize a **same-partition** logged batch without needing the distributed batchlog. Comparing performance purely by the names `LOGGED` and `UNLOGGED`, while ignoring actual partition counts, easily leads to wrong conclusions.

### Atomicity Does Not Mean Multi-Partition Isolation

With a multi-partition logged batch, the batchlog allows Cassandra to **continue completing** mutations if a coordinator fails at certain points. Yet a concurrent reader can observe data in partition A before seeing it in B. This is not an RDBMS multi-row/multi-table ACID transaction.

For same-partition batches, Cassandra provides atomicity/isolation semantics within the **partition boundary**. That does not extend to other partitions, even in the same table or for the same business account.

## 4. Direct Comparison Across Design Criteria

| Criterion | Multi-Mutation Batch | Bounded Async With Individual Statements |
|---|---|---|
| Client requests | One request per batch | One request per mutation |
| Coordinator | One coordinator handles batch, then fans out mutations | Driver can distribute statements via routing/token |
| Parallelism | Internal mutations can fan out; not a bulk-throughput optimizer | Actively keeps at most K requests running |
| Batchlog | Multi-partition logged has dedicated overhead | No distributed batchlog across the group of requests |
| Group atomicity | Depends on batch type and same vs. different partitions | **None** |
| Group isolation | Within same partition per supported semantics | **None** across requests |
| Failures | Single response can obscure per-mutation state; must consider batch/replay semantics | Individual completion/failure per statement |
| Retries | May repeat whole group; requires understanding idempotency | Can retry only failed or uncertain mutations |
| Memory/backpressure | Batch size must be capped; one huge batch holds large payloads | In-flight cap bounds pending requests, **does not automatically bound upstream queue** |
| Typical sweet spot | Small write groups needing atomicity/completion guarantees | Independent multi-partition ingestion |
| Observability | Batch size, batchlog, total latency, coordinator load | Per-statement latency/timeouts/errors, in-flight count, queue depth |
| Business risk | Mistaking batch for a multi-partition transaction | Assuming all requests succeed simultaneously or in order |

Neither row in this table is "always faster". Real results depend on RF, consistency, mutation size, partition count, topology, network, compaction, driver settings, and benchmark hardware.

## 5. Why Are Multi-Partition Logged Batches Usually Bad for Bulk Ingest?

Suppose a producer receives 5,000 events across 1,000 accounts. Packing all of them into one logged batch:

```text
Client
  |
  v
One coordinator receives a huge BATCH
  |-- Writes batchlog per server mechanism
  |-- Fans out mutations to many replicas/token ranges
  |-- Collects ACKs per consistency
  |-- Handles timeouts/batchlog cleanup/replay
```

Costs that can arise:

1. Extra **batchlog I/O** for multi-partition logged batches.
2. **One coordinator must coordinate** many mutations scattered across the cluster.
3. **Large payloads** increase memory, serialization, parsing, and network pressure.
4. When one node slows down, batch **tail latency** degrades.
5. **A single batch failure** is hard to attribute to one specific event for selective retry.
6. Batches can breach server warn/fail thresholds.
7. Retrying the whole group after a timeout re-sends mutations that already applied.

Do not treat fewer client-side API calls as proof of lower cluster I/O. Cassandra still must process every mutation on its target partitions and replicas.

### Do Not Recommend Multi-Partition Unlogged Just to Skip the Batchlog

Switching `BEGIN BATCH` to `BEGIN UNLOGGED BATCH` removes the distributed batchlog but does **not** make a multi-partition batch transactionally safe. If a coordinator or network failure occurs, some mutations may apply while others do not. For many independent operations, bounded async is easier to observe and recover per statement.

## 6. Cases Where Batching Genuinely Adds Semantic Value

### Grouping Two Rows in One Partition

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO events_by_account_day (
        account_id, bucket_day, occurred_at,
        event_id, event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        '2026-11-25T08:00:00Z',
        aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
        'DEBIT', 100000
    );

    INSERT INTO events_by_account_day (
        account_id, bucket_day, occurred_at,
        event_id, event_type, amount_minor
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        '2026-11-25',
        '2026-11-25T08:01:00Z',
        aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
        'FEE', 2000
    );
APPLY BATCH;
```

Both rows share `account_id + bucket_day`. If the application needs them to appear as a unit within the **partition boundary**, a small single-partition unlogged batch can be preferable to two independent async requests.

### Two Projections in Two Different Tables/Partitions

```sql
CREATE TABLE event_by_id (
    event_id uuid PRIMARY KEY,
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_type text
);
```

A small logged batch containing:

- `INSERT` into `events_by_account_day` for listing by account/day.
- `INSERT` into `event_by_id` for lookup by event ID.

can help complete both mutations upon failure, yet **does not force both tables to become visible at the exact same instant**. Use cases requiring simultaneous visibility across both projections need appropriate read/reconciliation/state-machine strategies.

### Counters Cannot Simply Switch to Blind Async Retries

```sql
CREATE TABLE page_views_by_day (
    page_id uuid,
    bucket_day date,
    views counter,
    PRIMARY KEY (page_id, bucket_day)
);
```

`UPDATE ... SET views = views + 1` is a counter mutation. Whether sent individually asynchronously or inside a `COUNTER BATCH`, you must understand the risk of **timeout after the increment already applied**. On retry, it can increment twice. A semaphore or `flatMap(concurrency)` **does not turn an increment into an exactly-once operation**.

## 7. Reasoning About Throughput and In-Flight Concurrency

For async writes, there are two distinct quantities:

- **Concurrency K:** maximum requests currently awaiting completion.
- **Arrival/production rate:** how fast the source generates mutations.

Under relatively steady conditions, you can build intuition from **Little's Law**:

```text
In-flight requests ≈ Actual throughput × Average latency

K ≈ completed requests/second × average seconds/request
```

This is an average relationship, **not a formula guaranteeing peak throughput**. When latency climbs due to network or compaction, the same K yields lower throughput. Raising K unboundedly can worsen queues, timeouts, and tail latency.

### Two Different Kinds of "Limits"

| Limit | What It Constrains | What It Does Not Constrain |
|---|---|---|
| **Max in-flight requests** | Too many requests awaiting ACK on the client | Event source can still queue unboundedly before the scheduler |
| **Rate limiter** | Too many requests issued per second | Slow requests can still pile up in-flight |
| **Bounded input queue** | Producer queue memory | System can still overload if processing rate is too high |
| **Per-key serialization** | Competing mutations on the same primary key arriving out of order | Aggregate load across many keys can still be high |
| **Batch size cap** | One oversized batch in mutations/bytes | Many concurrent batches can still overload the cluster |

Production designs typically require **multiple layers**: bounded input queues, in-flight caps, rate control, error budgets, and controlled retries/backoff. "Asynchronous" alone does not mean "backpressured".

## 8. Token-Aware Routing: A Conditional Advantage of Separate Statements

With a prepared statement containing the full partition key `(account_id, bucket_day)`, the Java Driver can compute the **routing key/token** from bound values and metadata, then prefer a coordinator aligned with the partition's replicas.

```sql
INSERT INTO events_by_account_day (
    account_id, bucket_day, occurred_at,
    event_id, event_type, amount_minor
) VALUES (?, ?, ?, ?, ?, ?);
```

If each async write uses one `BoundStatement` for a single partition, the driver can build an **individual query plan** from each request's routing key.

For a multi-partition batch, no single routing key accurately represents all mutations. The driver/coordinator must pick a coordination path for the entire batch. Consequently, **some multi-partition workloads** achieve better coordinator distribution using independent async writes.

**Not an absolute guarantee:** token-aware routing still depends on metadata, local DC, topology, policy, replica availability, and driver version. If individual statements lack full partition-key values, splitting a batch into async writes will not magically create routing keys.

## 9. CQL Prepared Statements Separate Data From Structure

Use a prepared INSERT template:

```java
PreparedStatement prepared = session.prepare(
    "INSERT INTO events_by_account_day " +
    "(account_id, bucket_day, occurred_at, event_id, " +
    " event_type, amount_minor) VALUES (?, ?, ?, ?, ?, ?)"
);
```

Benefits:

- **One stable query shape**, avoiding repeated prepare overhead.
- Bind markers carry data, avoiding UUID/type/value string concatenation.
- Driver can leverage prepared metadata for routing when the full partition key is present.
- Each event gets its own `BoundStatement` with appropriate consistency/timeout/idempotency options.
- Per-mutation failures tie directly to an event ID and can be retried individually.

Never prepare fresh CQL per event. Never let client input choose arbitrary table/column names; bind markers are strictly for **values**, while CQL identifiers must belong to allowlisted queries.

**`PreparedStatement` can be shared**; `BoundStatement`s carry per-invocation values. In Spring Boot applications, inject the lifecycle-managed `CqlSession` instead of creating a session per request.

## 10. Java Driver 4.x: Firing Unbounded Async Writes Is Wrong

Easy-to-write yet risky code:

```java
// Anti-pattern: firing the entire source without any bound.
for (Event event : events) {
    session.executeAsync(prepared.bind(
        event.accountId(),
        event.bucketDay(),
        event.occurredAt(),
        event.eventId(),
        event.type(),
        event.amountMinor()
    ));
}
```

Problems:

1. No explicit max in-flight cap from the application.
2. A fast source can blow up pending requests/queues.
3. No tracking of per-statement completions or failures.
4. The program may think writes finished while requests are still in flight.
5. No way to know which events belong in a retry/dead-letter queue.
6. No stopping policy when the cluster overloads.
7. The driver may reject requests once internal limits fill, yet **overload errors must not be used as your primary backpressure mechanism**.

Specifically, `executeAsync` returns a `CompletionStage<AsyncResultSet>`, **not** a guarantee that the mutation was acknowledged when the method returns. Only successful completion indicates the request finished under the chosen driver settings and consistency level.

## 11. Java Driver 4.x: Bounded Async With Semaphore and Phaser

A more complete pattern uses a `Semaphore` to cap pending requests and a `Phaser` to wait for **all dispatched requests** to complete. This pattern suits a finite pipeline running on a **dedicated producer thread**; never call this blocking method directly on Java Driver event-loop threads or blocking-sensitive reactive schedulers.

### Event Data and Result Types

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record Event(
    UUID accountId,
    LocalDate bucketDay,
    Instant occurredAt,
    UUID eventId,
    String eventType,
    long amountMinor
) {}

public record IngestSummary(
    long acknowledged,
    long failed,
    Throwable firstFailure
) {}
```

In production code, validate non-null fields, amounts, and event IDs at the boundary. These records illustrate keeping **stable primary keys** across retries.

### Bounded Ingestion Class

```java
import java.util.concurrent.Phaser;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public final class BoundedEventIngestor {

    private final CqlSession session;
    private final PreparedStatement insert;

    public BoundedEventIngestor(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO events_by_account_day " +
            "(account_id, bucket_day, occurred_at, event_id, " +
            " event_type, amount_minor) VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public IngestSummary ingest(
            Iterable<Event> source, int maxInFlight
    ) throws InterruptedException {

        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }

        Semaphore slots = new Semaphore(maxInFlight);
        Phaser pending = new Phaser(1); // Producer holds one party.

        AtomicLong acknowledged = new AtomicLong();
        AtomicLong failed = new AtomicLong();
        AtomicReference<Throwable> firstError = new AtomicReference<>();

        try {
            for (Event event : source) {
                // BLOCKING: run only on a dedicated producer thread.
                slots.acquire();
                pending.register();

                try {
                    BoundStatement bound = insert.bind(
                        event.accountId(),
                        event.bucketDay(),
                        event.occurredAt(),
                        event.eventId(),
                        event.eventType(),
                        event.amountMinor()
                    ).setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM
                    );

                    session.executeAsync(bound)
                        .whenComplete((rows, error) -> {
                            try {
                                if (error == null) {
                                    acknowledged.incrementAndGet();
                                } else {
                                    failed.incrementAndGet();
                                    firstError.compareAndSet(null, error);
                                }
                            } finally {
                                slots.release();
                                pending.arriveAndDeregister();
                            }
                        });
                } catch (RuntimeException error) {
                    failed.incrementAndGet();
                    firstError.compareAndSet(null, error);
                    slots.release();
                    pending.arriveAndDeregister();
                }
            }
        } finally {
            // Wait for all dispatched requests before returning results.
            pending.arriveAndAwaitAdvance();
        }

        return new IngestSummary(
            acknowledged.get(),
            failed.get(),
            firstError.get()
        );
    }
}
```

**Component breakdown:**

1. `Semaphore(maxInFlight)` allows at most K statements holding unreleased slots.
2. `slots.acquire()` **blocks the producer** when K requests are already running: this applies backpressure at the emission point.
3. `Phaser` tracks registered requests. Finishing the loop does not mean requests are done; `arriveAndAwaitAdvance()` waits for them.
4. `whenComplete` processes completion, updates counters, and **always releases the slot** in `finally`.
5. Synchronous errors while binding/dispatching must also **release the slot and deregister** to avoid hanging forever.
6. Avoid storing a giant `List<CompletionStage>` for every event; in-flight coordination memory is bounded by K if `source` is also streamed controllably.
7. `LOCAL_QUORUM` is only an illustrative choice; actual RF and local DC must match.

**Limitations of this sample:** it only counts successes/failures and records the first error; **it does not persist failed event IDs for retry**. Production requires a **replayable data source** and a reliable **outcome store/dead-letter queue**. If the producer is interrupted at `acquire()`, already-dispatched requests are awaited in `finally`, while **undispatched** events are not written and the caller must handle interruption. Callbacks must stay lightweight; never block driver I/O threads with heavy work, synchronous disk writes, or sleeps.

This `Phaser` and semaphore pattern illustrates a **finite** pipeline. For 24/7 continuous streams, add cancellation, shutdown hooks, retry scheduling, metrics, durable queues, and rate control.

### Acknowledged Does Not Mean Every Replica Has Written

`acknowledged` increments when the Driver reports successful completion **per the statement's consistency level**. It does not prove every replica of the partition or every denormalized table has converged. Likewise, `failed` may include **timeouts where it is unknown whether the mutation applied**; distinguish client results from actual database state.

## 12. Multi-Layer Backpressure in Real Systems

```mermaid
flowchart TD
    A["Replayable queue/event stream"] --> B["Bounded producer reads"]
    B --> C{"In-flight slot free?"}
    C -->|Yes| D["Bind PreparedStatement"]
    C -->|No| E["Wait / pause intake"]
    E --> C
    D --> F["CqlSession.executeAsync"]
    F --> G{"Completion"}
    G -->|Success| H["ACK source + metrics"]
    G -->|Failure| I["Classify error, retry/DLQ"]
    H --> J["Release slot"]
    I --> J
    J --> C
```

A semaphore only throttles **requests after the source has been read up to `acquire()`**. If an HTTP gateway buffers a million payloads in RAM or an input queue is unbounded, memory can still grow without limit. Therefore:

- Use a durable queue or backpressured streaming mechanism upstream of the producer.
- Bound queue poll batches and pending capacity.
- ACK/commit source offsets only according to a policy guaranteeing desired outcomes.
- When multiple events for the same key have ordering constraints, use **per-key serialization** or versioning/conditional writes.
- Add a rate limiter if the cluster has a steady requests/second ceiling.
- Distinguish fresh requests from retries to prevent retry storms.
- On shutdown, drain in-flight requests or checkpoint unacknowledged events.

Never write `whenComplete(... -> session.executeAsync(...).join())` on a driver callback thread. Blocking or uncontrolled recursion inside callbacks can stall event loops, cause deadlocks, or spike tail latency.

## 13. How Should You Choose K?

There is no single standard value of K for every cluster.

Factors to examine:

| Factor | What Happens as K Increases |
|---|---|
| Throughput | May climb until hitting cluster/network saturation |
| p95/p99 latency | Can spike sharply once replicas saturate |
| Timeouts | Increase if client/server queues lengthen |
| Memory | More live requests and payloads in flight |
| Coordinator/replica CPU | Increases parallel work up to saturation |
| Compaction backlog | Builds up when writes outpace background compaction |
| Hot partitions | Not reduced; can worsen hotspot contention |
| Driver throttling | Requests may queue or get rejected past internal limits |

A practical tuning procedure:

1. Start with a small K on a representative test cluster.
2. Increase K in steps while holding dataset, CL, payload sizes, and partition count constant.
3. Measure **successfully acknowledged** throughput, not just dispatched request rate.
4. Watch p50/p95/p99 latency, failures, timeouts, node utilization, and queues.
5. Pick K before the "knee" of the curve where throughput gains flatten while latency/errors spike.
6. Configure separate rate/concurrency caps per workload if workloads share resources.
7. In production, use capped adaptive tuning tied to SLOs if needed; never scale K unboundedly.

**Never benchmark on RF=1 and copy the exact same K to RF=3 multi-DC.** Consistency, networking, replica placement, and write amplification differ substantially.

## 14. Spring Data Cassandra: batchOps and Bounded Async Differ

At the Spring Data layer, `CassandraOperations` provides entity-mapped batching:

```java
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import org.springframework.data.cassandra.core.CassandraOperations;

public void persistPair(
        CassandraOperations operations,
        AccountEvent first,
        AccountEvent second) {

    // Both events must share accountId + bucketDay if single-partition
    // isolation is required; validate at the service boundary.
    operations.batchOps(DefaultBatchType.UNLOGGED)
        .insert(first, second)
        .execute();
}
```

`AccountEvent` is a `@Table` entity mapped to `events_by_account_day`, constructed with its composite primary key. Each `CassandraBatchOperations` instance supports a single `execute()`; never reuse an executed instance across requests.

**Different from bounded async:** `batchOps(...)` is an API for **grouping mapped writes into a batch**, not a built-in "global maxInFlight". Running many batches in parallel still needs concurrency bounds and dedicated performance monitoring.

### Query Options and Consistency

In Spring Data Cassandra versions supporting the corresponding API:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions options = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

operations.batchOps(DefaultBatchType.LOGGED)
    .withQueryOptions(options)
    .insert(projectionById, projectionByAccount)
    .execute();
```

Here, `projectionById` and `projectionByAccount` are two entities mapped to different tables. `QueryOptions` only adjusts execution attributes; it **does not create multi-partition isolation**.

Overload names, `withQueryOptions` availability, and mapping APIs can vary by version; verify Javadoc and tests against your project's exact Spring Data Cassandra dependency before production use.

## 15. Java Driver: BatchStatement for Single-Partition and Multi-Partition

Use the driver directly when exact control over CQL and batch type is needed:

```java
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;

BatchStatement samePartition =
    BatchStatement.builder(DefaultBatchType.UNLOGGED)
        .addStatement(insert.bind(
            accountId, day, t1, eventId1, "DEBIT", 100000L
        ))
        .addStatement(insert.bind(
            accountId, day, t2, eventId2, "FEE", 2000L
        ))
        .build();

session.execute(samePartition);
```

This snippet assumes `insert` is the prepared statement from Section 9, variables are initialized, and both rows **share `accountId + day`**. If `day` differs, the batch becomes multi-partition and failure/load characteristics change.

With a two-projection logged batch:

```java
BatchStatement twoProjections =
    BatchStatement.builder(DefaultBatchType.LOGGED)
        .addStatement(insertById.bind(
            eventId, accountId, day, occurredAt, "PAYMENT"
        ))
        .addStatement(insertByAccount.bind(
            accountId, day, occurredAt, eventId, "PAYMENT"
        ))
        .build();

session.execute(twoProjections);
```

`insertById` and `insertByAccount` must be prepared statements matching each table's schema and bind-value order. This is not a "global financial transaction"; it is simply a mutation group maintaining two projections.

Java Driver 4.x statement objects are immutable: setters like `setConsistencyLevel(...)` normally **return a new statement**, so retain the return value. Never confuse client-side batch count with the replicas/partitions the coordinator actually processes.

## 16. Reactive Spring Data Cassandra: flatMap With Concurrency

If the application already uses Project Reactor and Spring Data Cassandra reactive APIs, you can throttle operations using the `concurrency` argument of `Flux.flatMap`:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.data.cassandra.core.ReactiveCassandraOperations;

public Mono<Void> ingestReactive(
        Flux<AccountEvent> source,
        ReactiveCassandraOperations operations) {

    int maxConcurrent = 32;

    return source
        .flatMap(
            event -> operations.insert(event).then(),
            maxConcurrent
        )
        .then();
}
```

Meaning:

- `flatMap(..., 32)` limits the **number of concurrently subscribed inner publishers**, effectively throttling concurrent inserts.
- `then()` completes once the pipeline finishes per Reactor semantics without returning individual entities.
- These are **many separate inserts**, not a CQL BATCH; there is no group atomicity.
- `ReactiveCassandraOperations` runs on Spring Data's reactive infrastructure; API versions must match your chosen dependencies.

**Crucial:** by default, an error in `flatMap` can terminate the pipeline early, cancel upstream, or leave already-dispatched requests finishing mid-air. When you need to **record per-event outcomes** without dropping items, convert errors into outcome objects inside each inner publisher or use a semantically sound retry/durable-queue strategy; never just wrap the whole pipeline in `onErrorResume(... -> Mono.empty())` and pretend everything succeeded.

Furthermore, `flatMap` involves **prefetching**, internal queues, and upstream publishers; bounded concurrency does not guarantee bounded total memory if the source or downstream uses unbounded buffering.

### Pattern Capturing Each Event as an Outcome

```java
record WriteOutcome(
    java.util.UUID eventId,
    boolean acknowledged,
    Throwable error
) {}

Flux<WriteOutcome> outcomes =
    source.flatMap(event ->
        operations.insert(event)
            .thenReturn(new WriteOutcome(event.eventId(), true, null))
            .onErrorResume(error ->
                Mono.just(new WriteOutcome(
                    event.eventId(), false, error
                ))
            ),
        32
    );
```

Outcomes must be **consumed and persisted controllably** per application requirements. Never call `collectList()` on a stream of millions of events unless you want the entire result set in RAM; use a sink or processing pipeline with proper backpressure/durability.

## 17. No Completion Ordering Guarantee Across Async Requests

Even when a producer emits event A before B:

```text
Producer:  A ------> B ------> C
Completion:
               B -> C --------> A
```

Requests can hit different coordinators/replicas and complete in a different order than issued. If two events share the **same primary key/cell** and write different values, Cassandra resolves conflicts by **write timestamp**, not the order in which a Java loop called `executeAsync`.

Example:

- A sets `state = 'PAID'`.
- B sets `state = 'REFUNDED'`.
- If both run concurrently with timestamps out of business order, the winning value may be unexpected.

To protect state:

1. Use immutable row/event IDs to avoid overwriting the same cell when applicable.
2. When per-key ordering is required, **serialize writes per key** or use an ordered partitioned event stream.
3. For conditional transitions, use **LWT** with `IF` and check `[applied]`.
4. Never simply raise to `LOCAL_QUORUM` hoping to "force" a later request to win.
5. Never pack two competing updates into a batch expecting the second CQL line to win.

**Increasing concurrency often exposes races faster**, so design domain ordering before optimizing throughput.

## 18. Timeouts and Retries: Async Gives Granularity, Not Certainty

When an `executeAsync` completion fails with a timeout:

- You cannot assume the mutation **was not applied**.
- Some replicas may have received the mutation before the client timed out.
- Retrying may submit a second mutation with a newer write timestamp.
- For counter increments, retrying can double-increment.
- For TTL writes or collection mutations, idempotency must be evaluated carefully.

The advantage of **independent requests** is that the application knows **exact event IDs of failed outcomes** for targeted verification/retries. Yet "request failed" does **not** automatically mean "server wrote nothing".

### Retry Policy Table

| Mutation | Retry After Timeout | Key Condition |
|---|---|---|
| `INSERT` event with fixed UUID, immutable values | Can be designed idempotently | Keep ID, content, and timestamp/TTL policy identical |
| `UPDATE state = 'PAID'` | Must check contention | Can be overwritten by newer state; consider LWT/version |
| `UPDATE counter = counter + 1` | **Not automatically safe** | Risk of double-counting |
| `DELETE` row by fixed key | Can fit logically | Still evaluate timestamps/tombstones/side effects |
| LWT `IF state = ...` | Must inspect outcome semantics | Timeout does not mean condition wasn't applied |
| Multi-partition batch | More complex than single mutation | Batchlog/replay, partial visibility, and group idempotency |

Never build an infinite, zero-backoff retry loop. When a cluster is already overloaded, immediate retries trigger a **retry storm** that worsens the outage. Use retry budgets, exponential backoff with jitter, per-statement deadlines, and error classification.

### Defining "Complete" in Ingestion

A pipeline must state explicitly when to ACK the source:

- After the driver acknowledges the statement at CL?
- After a read-back verifies the data?
- After both projections are created?
- After downstream consumes an event?
- Or after the event is durably persisted in a replayable queue?

Never let a `void ingest()` method return right after firing async requests and treat events as committed. That is a classic bug in ingestion jobs and data pipelines.

## 19. Consistency Level, RF, and Multi-DC Affect Benchmarks

A fair comparison must use the **exact same consistency level** across both strategies if the goal is comparing throughput for the same durability/availability contract.

Example RF=3 in one datacenter:

| CL | Brief Meaning | Impact to Measure |
|---|---|---|
| `LOCAL_ONE` | Waits for one replica in the DC | Lower latency possible; check read-after-write semantics |
| `LOCAL_QUORUM` | Waits for a majority of replicas in the DC | Higher ACK requirement; can raise tail latency |
| `ALL` | Waits for every target replica | Lower availability when replicas fail or lag |

Never compare a logged batch running `LOCAL_QUORUM` against async writes running `LOCAL_ONE` and declare one "technologically faster". The two workloads have different acknowledgment requirements.

In multi-DC setups, `QUORUM` can require cross-region ACKs while `LOCAL_QUORUM` only requires the local DC. Both strategies pay cross-DC replication costs, yet request response thresholds differ. Driver `local-datacenter` controls query-plan locality; it **does not automatically turn statement CL into LOCAL**.

## 20. Batch Size, Payload, and Partition Count Are Three Separate Variables

A batch of 100 tiny-row statements differs completely from a batch of 100 statements holding large blobs.

| Variable | Measured In | Impact |
|---|---|---|
| Mutation count | Count | Number of operations the coordinator must process |
| Serialized bytes | Bytes | Network/memory/I/O, warn/fail thresholds |
| Distinct partition keys | Count | Token/replica fan-out and single-partition semantics eligibility |
| Table count | Count | Schema/mapping and projection count |
| Batch type | LOGGED/UNLOGGED/COUNTER | Batchlog and mutation kinds |
| RF/CL/DC | Config | ACK counts/scope and latency |
| In-flight batches | Count | Concurrent load beyond each individual batch |

Cassandra defines thresholds like `batch_size_warn_threshold` and `batch_size_fail_threshold` in server config, yet **these are not sizing targets**. Even a small batch below the warn threshold can create hot-partition contention or multi-node fan-out.

An ingestion pipeline typically needs to track **bytes/sec** and **rows/sec**, not just statements/sec; writing 1,000 100-byte rows behaves differently from writing 1,000 200-KiB rows.

## 21. Reproducible A/B Comparison Experiment

Frame a concrete question: "For 100,000 independent events spread across many accounts/days, which strategy achieves higher sustained acknowledged throughput while keeping p99 latency and error rates within SLO?"

### Preparing the Dataset

- Dedicated test keyspace with identical `events_by_account_day` schema.
- Same set of events with fixed UUIDs, realistic row sizes, and realistic insert/update ratios.
- Enough distinct partition keys to test load distribution, plus a same-partition test subset.
- Appropriate RF and CL for the test cluster; warm up so the driver discovers metadata, prepares statements, and stabilizes connections.
- Never run competing benchmarks concurrently on the same cluster.

### Candidate Strategies

| Group | Execution Method | Measurement Goal |
|---|---|---|
| A | Small `UNLOGGED` batch, **same partition** | Write-group semantics and minimal cost |
| B | Small `LOGGED` batch, **multiple partitions** | Batchlog cost, completion/failure behavior |
| C | Multi-partition `UNLOGGED` batch | Observe anti-pattern and partial failure |
| D | `executeAsync` per statement, small K | Bounded-concurrency baseline |
| E | `executeAsync` per statement, sweeping K upward | Throughput/latency sweet spot |
| F | Reactive `flatMap(..., K)` | Compare vs. async driver at identical cap and mapping overhead |
| G | Single synchronous `execute` in a loop | Simple baseline, not a production target |

Groups A/B/C have **different semantics**, so never use a single throughput figure to declare them "equivalent". When comparing speed, explicitly document each group's **processing contract and failure modes**.

### Required Metrics

1. **Acknowledged rows/sec** and completion rate at CL.
2. p50/p95/p99 latency per mutation or batch.
3. **Total time until the entire dataset finishes**, not just dispatch duration.
4. Errors: timeouts, unavailable, driver overload, and other failures.
5. Retry attempts, mutations needing reprocessing, and duplicate business outcomes.
6. Max/average in-flight count, queue depth, and backpressure duration on the source.
7. Coordinator CPU/network; replica write latency and disk I/O.
8. Batchlog/replay metrics when testing logged batches.
9. Pending compactions and SSTable/tombstone growth.
10. JVM memory/GC and network bandwidth.

**Never exclude failed requests from throughput statistics.** If one option looks "fast" while timing out 10% of requests that must be retried, comparing only initial dispatch counts is misleading.

## 22. Testing Failure Behavior and Recovery

A normal benchmark on a healthy cluster does not verify failure semantics.

### Case 1: Timeout on an Async Request

- Send an event with a fixed ID.
- Trigger a controlled timeout in a test environment — never induce incidents in production.
- Inspect row state by primary key.
- Reprocess the **exact same event ID and payload** under the idempotency policy.
- Record client response, database state, and recovery time.

### Case 2: Logged Batch Across Two Projections

- Build a small logged batch touching two partitions/tables.
- In a multi-node test cluster, simulate a coordinator/network failure at the appropriate point using supervised fault-injection tools.
- Observe that projections can **become visible asynchronously** before converging.
- Inspect batchlog/replay behavior via server metrics/logs.
- Never use a single-node RF=1 lab result to claim failure recovery is verified.

### Case 3: Multi-Partition Unlogged

- Execute a batch containing two independent mutations.
- Induce a failure on the test cluster; check whether only one mutation applied.
- Document why this fails if the app needs cross-partition all-or-none.
- Contrast with two independent async requests: both require per-outcome handling, yet async makes tracking IDs and retrying one mutation much cleaner.

### Case 4: Counter Increments

- Run a counter batch or async counter update.
- Confirm that executing the same mutation twice can increment the value twice.
- Design event IDs/dedup if exact-once counting is required.

### Case 5: Source Faster Than Sink

- Increase input production speed.
- Verify semaphore/flatMap caps hold in-flight count within design limits.
- Verify upstream queues are bounded/durable, or producers block/pause cleanly.
- Verify stopping/restarting does not drop unacknowledged events.

Never simulate network partitions or kill nodes on a production cluster; run only in authorized environments with dedicated fault-testing procedures.

## 23. Avoiding Traps When Interpreting Benchmarks

| Hasty Conclusion | Why Is It Wrong? | How to Re-Evaluate |
|---|---|---|
| "One batch replaces 100 requests so it's 100x faster" | Replicas still process 100 mutations; batchlog/coordinator overhead can raise cost | Measure completed rows/sec and I/O |
| "Async is always faster than batches" | Same-partition groups have different semantics and fewer requests | Compare under matching business requirements |
| "No batchlog means it's safe" | Multi-partition UNLOGGED can partially apply | Test failure semantics |
| "K=1000 is better than K=100" | Load can pass saturation, spiking p99/timeouts | Sweep K and measure error budgets |
| "Returned CompletionStage means write succeeded" | Stage was just created, not completed | Await completion and inspect errors |
| "LOCAL_QUORUM makes multi-partition writes atomic" | CL only sets replica acknowledgment threshold | Examine isolation and batchlog |
| "Logged batch is a distributed ACID transaction" | No multi-partition isolation, no SQL rollback | Design state machines and reconciliation |
| "A timeout means the row doesn't exist" | Mutation may already have applied on replicas | Check by ID, retry safely |
| "Counter batches can retry because the group is atomic" | Counter increments are non-idempotent | Deduplicate or change data model |
| "maxInFlight caps total RAM" | Upstream queues/result lists can remain unbounded | Bound all buffers and sources |
| "Submission order equals apply order" | Async and LWW timestamps guarantee neither | Per-key ordering / LWT |

**Common measurement bug:** running 100,000 async writes and timing only the `for` loop without awaiting completions. That measures **dispatch speed**, not Cassandra-acknowledged write speed.

## 24. Design Scenarios: Which Approach Should You Choose?

### Scenario A: Immutable Event Log Across Many Accounts

- Replayable Kafka/queue source.
- Every event has a stable UUID.
- Events are independent; no group atomicity needed.
- Partition key includes `account_id + bucket_day`.
- Target tens of thousands of rows/sec while keeping p99 and timeouts bounded.

**Preferred choice:** Prepared INSERTs + bounded async (or reactive `flatMap` with concurrency), durable per-event outcomes, and rate/backpressure control. Never pack thousands of partitions into one logged batch.

### Scenario B: Two Rows in One Partition Must Appear as One Read Unit

- Both mutations share `account_id + bucket_day`.
- Few rows, needing same-partition isolation.
- No cross-partition transaction required.

**Option to consider:** Small single-partition UNLOGGED batch. Issuing two separate async requests lets readers observe one row before the other.

### Scenario C: Writing Two Projection Tables for One Event

- Two tables serve two different query patterns.
- Data may need convergence after failures.
- Application tolerates brief skew across tables and has reconciliation.

**Option to consider:** Small logged batch + reconciliation, or separate writes via a replayable pipeline/outbox depending on the business contract. Never call a logged batch cluster-wide isolation.

### Scenario D: Transferring Money Between Two Balances

- Must validate balance and prevent double-spending.
- Multiple accounts, multiple partitions.
- Requires auditing and strong financial invariants.

**Do not rely solely on:** LOGGED/UNLOGGED batches or async. Design an appropriate ledger/transactional boundary and orchestration mechanism matching the invariants; Cassandra BATCH does not replace multi-partition SQL transactions.

### Scenario E: Continuous Page-View Counter Updates

- Duplicate counter increments can arrive from queues.
- Clients retry after timeouts.

**Choose by semantics:** Both `COUNTER` batches and individual counter `UPDATE`s risk double-counting. If "exactly once per event" is required, store event IDs/deduplicate before incrementing or aggregate from an event log.

## 25. Production Checklist for Batches and Bounded Async

1. **Need:** Do you need write-group semantics or pure throughput?
2. **Partition key:** Have you evaluated all key components for every mutation?
3. **Batch type:** Does LOGGED/UNLOGGED/COUNTER match requirements and column types?
4. **Partition count:** Are multiple partitions hiding inside a batch assumed to share an account?
5. **Atomicity/isolation:** Are you confusing batchlog eventual completion with ACID transactions?
6. **Batch size:** Are mutation count, bytes, and partition count capped per batch?
7. **Prepared CQL:** Are `PreparedStatement`s reused with bound values instead of unbounded query shapes?
8. **In-flight cap:** Does bounded async cap pending requests at K and release slots on every error path?
9. **Upstream:** Do queues/sources have backpressure or durability instead of unbounded buffering?
10. **Completion:** Do you await all requests and capture per-event outcomes?
11. **Retries:** Are timeouts classified and event IDs kept stable, without blindly retrying counters?
12. **Idempotency:** Have TTLs, timestamps, collection mutations, LWTs, and side effects been assessed?
13. **Ordering:** Are mutations sharing a primary key serialized or protected with LWT?
14. **Consistency:** Are RF/CL/local DC configured appropriately and benchmarked under identical conditions?
15. **Concurrency tuning:** Have you swept K against throughput, p95/p99, errors, and cluster load?
16. **Reactive:** Have `flatMap` concurrency, prefetch, cancellation, and error handling been tested?
17. **Spring Data:** Is `CassandraBatchOperations` single-use, with version-accurate APIs/overloads?
18. **Driver:** Are `BatchStatement` and `BoundStatement` typed properly, retaining immutable setter returns?
19. **Observability:** Do you have metrics for in-flight count, queue depth, batch size, batchlog, retries, and compaction?
20. **Failure lab:** Have coordinator/replica failures been tested on a test cluster without disrupting production?
21. **Read paging:** Are partition/clustering keys and `LIMIT`/page sizes designed properly for verification reads?
22. **Recovery:** Can unacknowledged events be replayed and projection tables reconciled?
23. **Safety:** Never use BATCH or async to bypass authorization, schema validation, or tenant isolation.
24. **Final decision:** Document why batch or bounded async was chosen and which tradeoffs were accepted.

**Conclusion:** In Cassandra, **BATCH is a tool carrying mutation-grouping semantics**, whereas **bounded asynchronous requests are a technique for throttling parallelism and throughput**. Logged batches help complete multi-partition mutation groups via the batchlog without cross-partition isolation; unlogged batches help small same-partition groups; counter batches are strictly for counters and do not protect against duplicate retries. For independent bulk ingestion, prepared statements paired with **in-flight limits, backpressure, per-event outcomes, and deliberate retries** are usually a far better foundation than giant batches. Results must be verified under representative RF/CL/topology and realistic data, tracking p95/p99, timeouts, compaction, and failure recovery. With **Spring Data Cassandra**, explicitly choose `CassandraBatchOperations`, Java Driver `BatchStatement`, `executeAsync`, or `ReactiveCassandraOperations` aligned with your business contract and operational capacity.

## References

- [Apache Cassandra — CQL BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): BATCH syntax, logged/unlogged/counter, and CQL constraints.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys, clustering, and query-driven tables.
- [Java Driver 4 — Batch Statements](https://apache.github.io/cassandra-java-driver/4.18.1/core/statements/batch/): `BatchStatement` and batch types.
- [Java Driver 4 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.1/core/async/): `executeAsync`, `CompletionStage`, and asynchronous execution.
- [Java Driver 4 — Request Throttling](https://apache.github.io/cassandra-java-driver/4.18.1/core/throttling/): throttling/queues and request limits.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): mapped entity operations and batching.
- [Spring Data Cassandra — CassandraBatchOperations API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraBatchOperations.html): `insert`, `execute`, and batch options.
- [Spring Data Cassandra — Reactive Cassandra](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra.html): reactive operations and publisher model.
- [Project Reactor — Flux.flatMap](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): concurrency and reactive composition details.