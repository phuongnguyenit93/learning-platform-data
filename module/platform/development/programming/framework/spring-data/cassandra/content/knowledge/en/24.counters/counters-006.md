# Counter Batches and Coordination Limits with Regular Operations

In **Spring Data Cassandra**, incrementing views, downloads, clicks, or an accumulated metric seems simple: read the current value, add 1, then `save(...)`. However, when multiple requests update the same key concurrently, the regular read-modify-write approach easily suffers from **lost updates**. **Apache Cassandra** provides the `counter` data type and `UPDATE count = count + 1` syntax to express increments/decrements directly in the database.

If you need to group multiple increments, CQL provides **`BEGIN COUNTER BATCH ... APPLY BATCH`**. Yet this is not a "stronger" version of counters: it carries strict limits, **cannot mix counter mutations with INSERT/UPDATE/DELETE on regular data tables**, does not allow adding business constraints like a multi-table SQL transaction, and notably **does not solve the risk that retries after timeouts can double-count**.

This lesson belongs to the **Counters** chapter of the **SPRING_DATA_CASSANDRA** module. We will learn how to design counter tables around partition keys, write CQL counter batches, understand the boundary with `LOGGED`/`UNLOGGED` batches, work with the Java Driver and Spring Data Cassandra, handle network errors and exact counting requirements, and apply these practices in testing and operating distributed systems.

> **Key takeaway:** **Counter batches are only for counter updates; you cannot use them to "increment a counter and write a regular event log" in the same CQL transaction.** Furthermore, a counter increment is **non-idempotent**: resending after a timeout can increment again.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `counter` from regular `int`/`bigint` integers.
2. Create tables with counter columns and define partition keys/clustering keys matching read patterns.
3. Write an `UPDATE` incrementing/decrementing counters and a `COUNTER BATCH` with multiple mutations.
4. Explain why regular DML, TTL, timestamps, and LWT cannot be mixed with counter mutations.
5. Identify **ambiguous outcome** and **double-count** risks during timeouts/retries.
6. Understand what counter batches **do not** guarantee regarding atomicity, isolation, and exactly-once.
7. Use prepared statements and `BatchStatement` in Java Driver 4; understand the role of repositories/`CassandraTemplate`.
8. Choose among counters, event ledgers, read models, and aggregates based on required accuracy.
9. Test CQL correctness against real Cassandra and monitor counter workloads.

## 2. Why Is `read -> +1 -> save` Wrong Under Multiple Writers?

A regular table storing `view_count bigint`:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.content_stats_by_id (
    tenant_id uuid,
    content_id uuid,
    view_count bigint,
    title text,
    PRIMARY KEY ((tenant_id, content_id))
);
```

Service A and Service B concurrently process two views:

```text
Initial: view_count = 100

Service A reads 100
Service B reads 100

Service A computes 100 + 1 = 101
Service B computes 100 + 1 = 101

Service A UPDATE view_count = 101
Service B UPDATE view_count = 101

Result may be 101, even though there were two views.
```

This is a **lost update** because both writers overwrite with the same value computed from stale reads. Raising CL to `LOCAL_QUORUM` can improve read/write freshness within a DC, yet **does not turn two read-modify-write steps into a conditional atomic addition**.

### Using a Counter Column to Express Addition

With a counter table, the client sends a **delta**:

```sql
UPDATE commerce_ks.content_views_by_day
SET view_count = view_count + 1
WHERE tenant_id = ?
  AND content_id = ?
  AND bucket_day = ?;
```

Do not send `view_count = 101`. Cassandra receives an **increment** mutation. This eliminates the `read -> +1 -> save` lost update, yet **does not** prevent the same event from being sent twice, retried after a timeout, or having business logic side effects outside the database.

## 3. Counter Columns Are a Special Data Type

Counters use type **`counter`**, with the semantics of a 64-bit signed integer modified via increments/decrements. Important constraints:

| Characteristic | Counter column | Regular `bigint` |
| --- | --- | --- |
| Data | Value accumulated via deltas | Value written directly |
| Write syntax | `SET c = c + n` / `SET c = c - n` | `SET c = n` |
| `INSERT` to set a value | No | Yes |
| Assign absolute number via `UPDATE` | No | Yes |
| TTL updates | No | Possible, depending on cell type |
| Custom timestamp | Not supported on counter updates | Supported per CQL |
| Idempotent when repeating same statement | **No** | Possible, depending on timestamp, TTL, and workflow |
| Mixing with regular columns in one table | No, outside primary-key columns | Yes |
| Regular conditional update support | No LWT/CAS equivalent | Can use `IF` in valid cases |

**Counters cannot be in the primary key.** A table containing counters may only have `counter` columns **outside the primary key**—never add `text status`, `timestamp updated_at`, or `bigint total_amount` to that table.

### Valid Counter Table

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.content_views_by_day (
    tenant_id uuid,
    content_id uuid,
    bucket_day date,
    view_count counter,
    download_count counter,
    PRIMARY KEY ((tenant_id, content_id, bucket_day))
);
```

This table is type-valid:

- `tenant_id`, `content_id`, and `bucket_day` form a **composite partition key**.
- `view_count` and `download_count` are both counter columns.
- No regular columns are mixed into the counter table.

### Invalid Counter Table

```sql
-- WRONG: cannot mix regular non-key columns with counters:
CREATE TABLE commerce_ks.invalid_content_stats (
    tenant_id uuid,
    content_id uuid,
    title text,
    view_count counter,
    PRIMARY KEY ((tenant_id, content_id))
);
```

`title` is a regular `text` column outside the primary key, so the schema is rejected. To read the title, use a separate regular data table.

### Counters Are Not a TTL-Enabled Type

Counters do not expire via `USING TTL 3600` or `default_time_to_live` like regular cells. If you need "views over the last 24 hours", do not put a 24-hour TTL on a counter expecting it to decrement or reset automatically. Design **time buckets**, retention/deletion policies for old buckets, and appropriate queries/aggregations.

## 4. Choosing the Primary Key Around Read Patterns

Suppose the product needs to:

- Read views of a content item for one day.
- Read downloads of the same content item for that day.
- Aggregate weekly/monthly stats via an external pipeline or by reading a bounded number of buckets.

Table `content_views_by_day` uses:

```sql
PRIMARY KEY ((tenant_id, content_id, bucket_day))
```

One day for one content item is one **partition**, containing counter columns `view_count` and `download_count`.

```sql
SELECT view_count, download_count
FROM commerce_ks.content_views_by_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

This is a **key-based read path**. No secondary index is needed to look up a counter by its full partition key.

### Buckets Do Not Automatically Solve Hot Keys

A popular content item can receive tens of thousands of increments per second. All increments to `(tenant_id, content_id, bucket_day)` still concentrate on the same replica set and risk a **hot partition/hot counter**.

Consider sharding:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.content_views_by_day_shard (
    tenant_id uuid,
    content_id uuid,
    bucket_day date,
    shard smallint,
    view_count counter,
    PRIMARY KEY ((tenant_id, content_id, bucket_day, shard))
);
```

The application spreads increments across a stable set of shards, then reads **all relevant shards** and sums results in the service/aggregation layer.

Trade-offs:

- Increases partition counts and queries per read.
- Requires defining shard count, shard selection algorithm, rebalancing, and monitoring.
- Reading across multiple shards **has no shared snapshot/transaction**.
- Sharding does not eliminate the risk of **double-counting** when retrying the same event.

Do not add shards arbitrarily for small workloads; only shard when metrics show contention/hotspots.

## 5. Counter UPDATE: Increment and Decrement

### Incrementing One View

```sql
UPDATE commerce_ks.content_views_by_day
SET view_count = view_count + 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

### Decrementing a Count

```sql
UPDATE commerce_ks.content_views_by_day
SET view_count = view_count - 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

This is a **delta addition/subtraction**, not an "undo" tied to an operation ID. If the initial increment might not have happened, subtracting 1 to "compensate" can produce negative numbers or corrupt results.

### One UPDATE Modifying Two Counters in the Same Row

```sql
UPDATE commerce_ks.content_views_by_day
SET view_count = view_count + 1,
    download_count = download_count + 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

One statement suffices when business logic intentionally updates two metrics **in the same row**. **You do not need a COUNTER BATCH merely because there are two counter assignments in the same UPDATE.**

### No Direct SET

```sql
-- WRONG: counters cannot be assigned an absolute value like this:
UPDATE commerce_ks.content_views_by_day
SET view_count = 100
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

If a report needs fixing "from 103 down to exactly 100" per event data, do not treat `SET view_count = 100` as a counter capability. Design recomputation, switching buckets/keys, controlled deltas, or a pipeline-driven regular integer read model.

## 6. What Is COUNTER BATCH Used For?

`COUNTER BATCH` is syntax for **multiple counter updates**:

```sql
BEGIN COUNTER BATCH
    UPDATE commerce_ks.content_views_by_day
    SET view_count = view_count + 1
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND content_id = 22222222-2222-2222-2222-222222222222
      AND bucket_day = '2026-11-25';

    UPDATE commerce_ks.content_views_by_day
    SET download_count = download_count + 1
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND content_id = 33333333-3333-3333-3333-333333333333
      AND bucket_day = '2026-11-25';
APPLY BATCH;
```

The two counter updates here belong to **two partitions** because `content_id` differs. They are sent in one counter batch, yet:

- There is no transaction isolation guarantee across the two partitions.
- Calling the batch once does not guarantee readers always observe both counters incrementing simultaneously.
- On request timeout, you cannot conclude whether both applied, neither applied, or only one applied.
- Retrying the entire batch can increment each counter **more than once**.

Counter batches can represent a group of counter updates and save some network round trips. They **do not turn the group into an exactly-once count**, are not for bulk-ingesting millions of events, and do not become a regular logged batch.

### Boundary Diagram

```mermaid
flowchart TD
    A["Request to process two counter events"]
    B["BEGIN COUNTER BATCH"]
    C["Counter UPDATE A"]
    D["Counter UPDATE B"]
    E["Replica set of partition A"]
    F["Replica set of partition B"]
    G["Client receives success / timeout"]
    A --> B
    B --> C --> E
    B --> D --> F
    E --> G
    F --> G
    G -.-> H["On timeout: outcome unknown, do not blind-retry"]
```

This logical diagram does not depict every internal counter-coordination stage across Cassandra versions.

## 7. COUNTER BATCH vs LOGGED and UNLOGGED BATCH

In CQL, distinguish three batch kinds:

| Type | Syntax Pattern | Mutation Kind | Key Characteristics |
| --- | --- | --- | --- |
| **LOGGED** | `BEGIN BATCH` / `BEGIN LOGGED BATCH` per supported syntax | Regular DML | Batchlog aids eventual application of logged batches, especially across partitions |
| **UNLOGGED** | `BEGIN UNLOGGED BATCH` | Regular DML | No logged-batch recovery across multiple partitions |
| **COUNTER** | `BEGIN COUNTER BATCH` | Counter updates | Exclusively for counters; non-idempotent deltas, cannot mix regular mutations |

In many versions, common syntax is `BEGIN BATCH` for logged regular batches, `BEGIN UNLOGGED BATCH` for unlogged, and `BEGIN COUNTER BATCH` for counters.

**Do not equate COUNTER BATCH with LOGGED BATCH.** Counters have specialized update/coordination mechanics and must not be assumed to share the safe replayability of idempotent regular mutations. Never promise "a counter batch writing two counters automatically rolls back both on error".

### When Do You Need a Counter Batch Instead of One UPDATE?

Consider it when **you genuinely want to group multiple counter mutations** and accept the failure boundary. When incrementing one counter, use one `UPDATE`. When incrementing two counter columns in the **same row** per CQL rules, a single statement with two assignments is usually simpler.

### Why Not Use LOGGED BATCH to Get a Batchlog for Counters?

CQL does not allow converting counter mutations into a regular logged batch simply by changing keywords. **Counter updates must use the proper statement/batch type** and cannot mix with regular DML. A counter increment is non-idempotent, so arbitrary replay is not a safe protection against data loss.

## 8. Cannot Mix Counter and Regular DML in the Same Batch

This is the core constraint of this lesson.

Suppose a service wants to:

1. Increment a content item's view count.
2. Write a `VIEWED` event into a regular log table.

Log schema:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.view_events_by_id (
    tenant_id uuid,
    event_id uuid,
    content_id uuid,
    event_time timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
```

Writing the following is **invalid**:

```sql
-- WRONG: COUNTER BATCH cannot contain regular INSERT.
BEGIN COUNTER BATCH
    UPDATE commerce_ks.content_views_by_day
    SET view_count = view_count + 1
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND content_id = 22222222-2222-2222-2222-222222222222
      AND bucket_day = '2026-11-25';

    INSERT INTO commerce_ks.view_events_by_id (
        tenant_id, event_id, content_id, event_time
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        44444444-4444-4444-4444-444444444444,
        22222222-2222-2222-2222-222222222222,
        '2026-11-25T03:00:00Z'
    );
APPLY BATCH;
```

It is equally invalid to use regular `BEGIN BATCH` or `BEGIN UNLOGGED BATCH` and mix a counter `UPDATE` with a regular `INSERT`. No fourth batch type exists that automatically merges both semantics.

### Why Doesn't "Same Tenant" Save It?

Even though both tables share `tenant_id`, they are **two separate tables and partitions**. More importantly, Cassandra **forbids mixing the two mutation kinds** inside a batch per CQL rules, not merely because of differing partition keys.

### Alternatives for Counter + Event

- Write the event in a separate command or workflow.
- Increment the counter via a separate counter UPDATE with a careful retry policy.
- If each event must be counted once, use an **event ID and a durable ledger** for deduplication/reconciliation, then maintain projections/aggregates.
- If strict atomicity is mandatory, evaluate another data model and a system with matching transactions/coordination; never pretend COUNTER BATCH is an atomic transaction covering both event + counter.

**Two independent requests can fail partially.** Switching from a batch to two Java calls does not automatically ensure correctness; you must design recovery.

## 9. Do Not Use TTL or Custom Timestamps on Counter Mutations

A counter operation **does not support `USING TTL` or `USING TIMESTAMP` like regular updates**. This is a CQL counter constraint, not a missing Java API feature.

```sql
-- WRONG: TTL on counter update.
UPDATE commerce_ks.content_views_by_day
USING TTL 3600
SET view_count = view_count + 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

```sql
-- WRONG: custom timestamp on counter update.
UPDATE commerce_ks.content_views_by_day
USING TIMESTAMP 1700000000000000
SET view_count = view_count + 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

Likewise, **COUNTER BATCH cannot take custom timestamps**. Do not take a regular batch example with `USING TIMESTAMP` and apply it to a counter batch.

### What If You Want to "Reset Counter at 0:00 Every Day"?

**Design a day bucket** like `bucket_day` so each new day writes to a **different key**, rather than resetting an old counter:

```text
(tenant_id, content_id, 2026-11-25) -> 342 views
(tenant_id, content_id, 2026-11-26) -> starts from logical value 0
```

Here "starts at 0" reflects the absence of counter mutations so far; a non-existent row may return nothing when read. Do not equate a missing row with a row containing `counter=0` at every API tier if distinguishing the two states matters.

## 10. Deleting or Resetting Counters Requires Extreme Caution

Cassandra supports **DELETE on counters** with major restrictions. Per Apache Cassandra documentation, counter deletion is only guaranteed under specific conditions for the first deletion; **do not delete and continue incrementing the same counter key expecting clean semantics like a newly created counter**.

This is one reason **new buckets/keys** are far better than "resetting" an actively updated counter.

### "Reset" Patterns to Avoid

- `UPDATE count = 0` — invalid for counters.
- `DELETE` then `UPDATE count = count + 1` on the **same key** without respecting Cassandra's warnings/limitations.
- Using `TTL` to make counters vanish after 24 hours.
- Reading current count then sending `count = count - currentCount` to zero it out: breaks under concurrent increments and retries.
- Sending a compensating counter decrement after a timeout without knowing whether the prior increment applied.

If you need to normalize counts from a trusted data source:

1. Build a **new aggregate** under a different key/bucket/version.
2. Recompute from the event ledger or authoritative source.
3. Switch the read path to the new aggregate via controlled config/versioning.
4. Do not rely on a "counter reset" operation that CQL does not guarantee.

## 11. Consistency and Freshness When Reading Counters

Counters are replicated across replicas and obey request **consistency levels** per Cassandra's mechanisms. This creates latency/availability/freshness trade-offs, but never turns counter increments into idempotent operations.

A read by key:

```sql
SELECT view_count
FROM commerce_ks.content_views_by_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND content_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25';
```

If reading at `LOCAL_ONE` right after a write acknowledged on one replica, still account for the possibility of observing unconverged counter state on another replica. `LOCAL_QUORUM` has different in-DC quorum properties and costs. In multi-DC, `LOCAL_QUORUM` in DC A does not touch the same replica set as `LOCAL_QUORUM` in DC B.

### High CL Does Not Fix Duplicate Increments

Suppose a service sends `+1` at `LOCAL_QUORUM`, times out, and resends `+1` at `LOCAL_QUORUM`. If the first mutation actually applied, the total can increase twice. **Raising CL does not make Cassandra identify two requests as the same event.**

### Do Not Expect Cross-Counter Snapshots

If a dashboard reads view counts for 10 content items, those keys can reside on different partitions/replica sets. Even when all read at quorum, that is not a global transactional snapshot at one instant. Weigh acceptable staleness and accuracy for reports.
## 12. Timeouts: Why Retrying an Increment Can Double-Count

This is the sharpest contrast between a regular write designed to be idempotent and a counter mutation.

Suppose `view_count = 100`:

1. Service sends `view_count = view_count + 1`.
2. Coordinator/replicas may already apply the increment.
3. Response drops or the driver times out waiting.
4. Service receives `WriteTimeout`/transport failure.
5. Service resends **the exact same `+1` command**.
6. If the first attempt applied, the total can become **102** instead of 101.

```mermaid
sequenceDiagram
    participant API as Service
    participant Coord as Coordinator
    participant R as Counter replicas
    API->>Coord: UPDATE count = count + 1
    Coord->>R: Counter mutation
    R-->>Coord: May already be applied
    Note over API,Coord: Response lost or timed out
    Coord--xAPI: Outcome unknown
    API->>Coord: Retry +1 (if code blind-retries)
    Coord->>R: Counter mutation #2
    R-->>Coord: Ack
    Coord-->>API: Success
    Note over API,R: Counter may increment twice for 1 event
```

**Distinguish clearly:**

| Situation | What Is Known | Next Decision |
| --- | --- | --- |
| Driver receives success | Request satisfied CL response threshold | Record success, yet still prevent duplicate client submissions |
| Query/schema rejected before valid mutation | CQL or input was rejected | Fix bug; never loop infinitely |
| `WriteTimeout` or connection loss | Outcome uncertain | Do not auto-retry counter increments if overcounting is unacceptable |
| Client retries HTTP after lost response | Prior command may already have been processed | Need application-level event/operation IDs, not just CQL retries |

### Why Not Read the Counter to Decide Whether It Incremented?

If count rose from 100 to 101 after a timeout, you cannot prove **this specific event** was counted rather than another concurrent user's event. With concurrent writers, reading the total never identifies the author of each increment.

To answer "was event E already counted?", the system needs data carrying event E's identity, not just a cumulative number.

## 13. Counter Batches Do Not Guarantee Exactly-Once or Rollback

A COUNTER BATCH with two increments:

```text
Mutation A: content X / today / view_count +1
Mutation B: content Y / today / download_count +1
```

Four possible outcomes to consider when the client gets no clear response:

- Both A and B may have been applied.
- A may have been applied, B not yet observed.
- B may have been applied, A not yet observed.
- Neither mutation applied, depending on failure location and execution path.

These are **application-level possibilities to handle**, not claims that all occur under every execution path. COUNTER BATCH is not a multi-partition SQL transaction and provides no safe counter rollback command.

### Do Not Use Decrements to "Undo" Blindly

Suppose increment A succeeded and B failed. A developer decides to decrement A by one. If initial state was merely **UNKNOWN** rather than verified, decrementing can corrupt the count. When concurrent increments occur, unkeyed compensations are even harder to audit.

Therefore, compensating deltas only work when the domain has a separate authoritative source confirming the exact adjustment needed, and the repair mechanism is tested. In many cases, **rebuilding aggregates from an event ledger** is far easier to prove correct.

### Distinguish Atomicity from Observability

A request may execute per-partition steps, yet **concurrent reads across partitions** do not share a snapshot. Even on a single partition, never treat "a batch was sent" as proof that **an event cannot be dropped or double-counted** on retry.

Valid guarantees must rest on **end-to-end workflow idempotency**. COUNTER BATCH cannot enforce uniqueness for events in a regular table.

## 14. Do Multi-Partition COUNTER BATCHes Make Bulk Ingest Faster?

**Not by default.** A huge batch spanning hundreds or thousands of counter keys forces the coordinator to coordinate many replica sets, increasing network fan-out, memory pressure, latency, and timeout ambiguity.

Pattern **to avoid**:

```java
// Pseudo-code: do not use for a million events across many partitions.
for (ViewEvent event : millionEvents) {
    counterBatch.addStatement(counterUpdateFor(event));
}
session.execute(counterBatch.build());
```

Problems:

1. **No idempotent retry** for the grouped increments.
2. One timeout on a massive batch creates an outcome almost impossible to reconcile.
3. High partition counts escalate coordinator and network overhead.
4. A few hot counters inside the batch drag down tail latency for the entire batch.
5. Large payloads or excessive statement counts trigger batch size warnings.
6. Batching does not reduce the total mutations replicas must process.

If the workload **does not require grouping**, sending independent async writes with **bounded concurrency** is usually better, while counter writes still require an explicit unknown-outcome policy.

### Practical Limits Are More Than Statement Count

When evaluating COUNTER BATCH, measure:

| Variable | Impact |
| --- | --- |
| Number of counter assignments | Update workload |
| Number of distinct partition keys | Replica sets potentially involved |
| Nodes / datacenters | Network fan-out |
| RF and CL | Response requirements and latency |
| Hotness of individual counters | Contention and hotspots |
| Bytes and mutation size | Memory/network overhead |
| Retry rate | Overcount risk and extra load |
| Client in-flight requests | Queuing, timeouts, and backpressure |

There is no universal "N statements per counter batch is always optimal". Benchmark against your real workload and topology.

## 15. Java Driver 4: Prepared Statement to Increment One Counter

The clearest way to express semantics in Java is preparing the CQL and binding the delta/primary key.

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class ContentCounterWriter {

    private final CqlSession session;
    private final PreparedStatement incrementViews;

    public ContentCounterWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.incrementViews = session.prepare("""
            UPDATE commerce_ks.content_views_by_day
            SET view_count = view_count + ?
            WHERE tenant_id = ?
              AND content_id = ?
              AND bucket_day = ?
            """);
    }

    public void addViews(
            UUID tenantId,
            UUID contentId,
            LocalDate day,
            long delta) {

        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(contentId);
        Objects.requireNonNull(day);

        if (delta <= 0 || delta > 1000) {
            throw new IllegalArgumentException(
                "Delta outside business limits"
            );
        }

        BoundStatement statement = incrementViews
            .bind(delta, tenantId, contentId, day)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            )
            .setIdempotent(false);

        session.execute(statement);
    }
}
```

Explanation:

- `?` for delta is bound as `long`, matching CQL counter arithmetic.
- `LocalDate` maps to the `date` column via the proper driver codec.
- `setIdempotent(false)` explicitly states **do not retry/speculate as an idempotent write**. Exact retry policy enforcement should be verified against your Java Driver version.
- `LOCAL_QUORUM` is only an illustrative policy requiring matching RF/DC.
- `delta > 0` and `delta <= 1000` are **application bounds**, not CQL counter limits. To decrement, maintain a separate statement with `-`.
- Never create a `CqlSession` per HTTP request; reuse session and prepared statements across the application lifecycle.

### Why Does setIdempotent(false) Matter?

The driver has retry and speculative execution strategies governed by **idempotence** and error types. A counter increment is unsafe to repeat, so code must never claim it is idempotent to "improve reliability".

**However, this flag does not create exactly-once.** It does not stop an API gateway, frontend, or job queue from sending the same event twice, nor does it replace post-timeout reconciliation logic.

### Reading Counters with the Driver

```java
PreparedStatement findViews = session.prepare("""
    SELECT view_count
    FROM commerce_ks.content_views_by_day
    WHERE tenant_id = ? AND content_id = ? AND bucket_day = ?
    """);

Row row = session.execute(
    findViews.bind(tenantId, contentId, day)
        .setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        )
).one();

Long views = row == null || row.isNull("view_count")
    ? null
    : row.getLong("view_count");
```

This snippet assumes `session`, keys, and imports are present. `null` is preserved separately to distinguish a **non-existent row** from a counter value of `0`. A service may display both as 0 for UX, even though storage does not equate them.

## 16. Java Driver 4: Building a COUNTER BATCH

Use `DefaultBatchType.COUNTER` with prepared counter updates.

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CounterBatchWriter {

    private final CqlSession session;
    private final PreparedStatement incrementViews;

    public CounterBatchWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.incrementViews = session.prepare("""
            UPDATE commerce_ks.content_views_by_day
            SET view_count = view_count + ?
            WHERE tenant_id = ?
              AND content_id = ?
              AND bucket_day = ?
            """);
    }

    public void incrementTwoContents(
            UUID tenantId,
            UUID firstContent,
            UUID secondContent,
            LocalDate day) {

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.COUNTER)
                .addStatement(incrementViews.bind(
                    1L, tenantId, firstContent, day
                ))
                .addStatement(incrementViews.bind(
                    1L, tenantId, secondContent, day
                ))
                .build()
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM
                )
                .setIdempotent(false);

        session.execute(batch);
    }
}
```

**Scope notes:**

- Two different `contentId` values target **two partitions** in `content_views_by_day`.
- Every statement is a counter update, with no regular `INSERT`.
- The batch is intentionally marked **non-idempotent**.
- On timeout, **do not resend the same batch** without explicitly accepting the risk of double-counting.
- Bound the statement count and real-world size of the batch.

### When There Is Only One Counter Update

Never construct a COUNTER BATCH containing a single statement. Sending a prepared `UPDATE ... SET count = count + ?` is simpler and avoids misleading the team into thinking a transaction exists.

### Can Async Execution Be Used?

`CqlSession.executeAsync(...)` can be used per the Java Driver API, yet **async does not make counters idempotent**. When tasks fail or time out, your policy still needs unknown-outcome handling, bounded concurrency, metrics, and no blind retries.

## 17. An Easy Mistake: Putting a Regular INSERT into a Counter BatchStatement

The Java Driver batch builder may allow adding statements at the type-API level, yet Cassandra checks **CQL semantics** and rejects invalid counter/non-counter combinations.

Conceptually **invalid CQL** snippet:

```java
BatchStatement batch =
    BatchStatement.builder(DefaultBatchType.COUNTER)
        .addStatement(counterUpdate.bind(...))
        .addStatement(eventInsert.bind(...))
        .build();
```

`...` are placeholders in **pseudo-code**; this is not a standalone compilable snippet. Even if the builder constructs the object, the server rejects a counter batch containing regular mutations.

**Do not try to fix it by switching to `DefaultBatchType.LOGGED` or `UNLOGGED`.** The no-mixing rule still holds. Separate the two write streams and design idempotency/reconciliation.

## 18. Spring Data Cassandra: Repositories Do Not Automatically Understand Increments

An entity with `Long viewCount` works for **reading data** via mapping, yet `repository.save(entity)` does not mean `UPDATE view_count = view_count + 1`.

### Counter Read Entity

Example of a counter table with a **simple key** to illustrate basic mapping:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.content_totals_by_id (
    content_id uuid PRIMARY KEY,
    view_count counter,
    download_count counter
);
```

Target Java entity:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("content_totals_by_id")
public class ContentTotal {

    @PrimaryKey("content_id")
    private UUID contentId;

    @Column("view_count")
    private Long viewCount;

    @Column("download_count")
    private Long downloadCount;

    // Constructor/accessors used for read mapping.
}
```

A repository can be used for reads by ID if supported by your release's mapping:

```java
public interface ContentTotalRepository
        extends CassandraRepository<ContentTotal, UUID> {
}
```

**Never call `repository.save(contentTotal)` to "save the new count"** like an ordinary entity: Cassandra counters only permit increments/decrements, whereas entity `save` can generate regular `INSERT`/`UPDATE SET view_count = ?` with invalid semantics. If your project version offers counter-specific APIs, verify the exact statements they emit.

### CassandraTemplate and Counter Updates

`CassandraTemplate` supports mapping/query operations, yet **do not assume every generic update API turns a `Long` into counter arithmetic**. For exact semantics:

1. Check the exact Spring Data Cassandra version you run.
2. Use a supported counter operation API if available.
3. Or use `CqlSession`/prepared CQL as in the examples above.
4. Test generated CQL and real increment/decrement results.
5. Never let a mapper persist an entire counter object with invalid regular fields.

A service can continue using repositories and `CassandraTemplate` for regular entities, while isolating **counter write paths** into an explicitly named component such as `ContentCounterWriter` so it is never mistaken for CRUD.

## 19. Counters Cannot Be Used as Optimistic Locks or Business Guards

Some requirements sound like counters yet actually need **conditional checks**:

- Only increment registrations if below a cap of 100.
- Only deduct inventory if enough stock remains.
- Only increment once per user per day.
- Only deduct budget once payment is confirmed.
- Never allow quantities to become negative.

Counter increments **have no compare-and-set on the counter itself** like regular `UPDATE ... IF count < limit`. Running `count = count - 1` can produce negative values and never checks remaining stock.

### Inventory Example: Why Counters Are the Wrong Tool

```text
Stock = 1

Buyer A sends decrement -1
Buyer B sends decrement -1

If both are accepted:
  stock can become -1
```

Counters are great for statistics, yet do not prevent overselling. When business rules require hard invariants, consider **conditional regular-column updates, reservation workflows, serializable transactions in an appropriate store**, or coordination by an authoritative source. Use Cassandra LWT where conditional mutation scope and cost fit, rather than trying to cram `IF` into a counter batch.

### Never Use Counters to Detect Exactly-Once Events

A counter reading 500 does not tell you **which 500 event IDs** were counted. It is not set membership, a unique index, or a ledger. To deduplicate, store event identities elsewhere.

## 20. Event Ledger: When the Business Needs Auditable Counts

Suppose every download has an `event_id`. We want to know whether an event was recorded and be able to recompute totals.

Event-by-ID table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.view_events_by_id (
    tenant_id uuid,
    event_id uuid,
    content_id uuid,
    occurred_at timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
```

Record an event with a deduplication condition on a **regular table**:

```sql
INSERT INTO commerce_ks.view_events_by_id (
    tenant_id, event_id, content_id, occurred_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    44444444-4444-4444-4444-444444444444,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25T03:00:00Z'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` is **LWT/Paxos** on a regular table, carrying higher cost than unconditional inserts. It only claims/verifies event identity by key within the configured consistency scope.

### Why Is That Still Insufficient for Exactly-Once Increments?

If a service executes:

```text
1. INSERT event IF NOT EXISTS -> applied = true
2. UPDATE counter +1
```

a failure window remains:

- If step 1 succeeds and the service crashes before step 2, the event is stored yet the counter did not increment.
- If step 2 incremented yet the response dropped, retrying can increment again.
- Because **regular event inserts and counter updates cannot be mixed in one CQL BATCH**, the two steps do not form a single transaction.

### A More Reconcilable Architecture

```mermaid
flowchart TD
    A["HTTP / source event, with event_id"]
    B["Immutable event ledger / authoritative source"]
    C["Event processing pipeline"]
    D["Dedup/checkpoint and aggregation"]
    E["Metric read model"]
    F["Dashboard / API"]
    G["Rebuild and reconciliation"]
    A --> B --> C --> D --> E --> F
    B --> G --> E
```

Principles:

1. **Stable event ID** from the source; retries must reuse the ID, never mint a new one.
2. Persist events durably with deduplication rules.
3. Maintain aggregates with checkpoints/versions or reconcilable idempotent updates.
4. Support **rebuilding from the ledger** when counts drift.
5. Never put a non-idempotent counter mutation as the final step while ignoring checkpoint-commit failure windows.
6. If instant, exact absolute counts are mandatory, revisit requirements and pick an appropriate storage/transaction system.

**A counter can serve as an approximate/eventual read model**, while the ledger explains why the total is what it is. Adding a ledger while still firing uncontrolled counter `+1` calls **does not automatically yield exactly-once**.

## 21. Distinguishing Lag-Tolerant Metrics from Exact Figures

| Metric | Should You Use Counters? | Reason |
| --- | --- | --- |
| Informational content views | Can fit | Tolerates lag and minor SLA-bounded drift |
| Click counts for trending recommendations | Can fit | High throughput, per-event audit unnecessary |
| Public download counts | Can fit | Inform users that counts may update with delay |
| Total transaction money | **Never use counters as sole source of truth** | Needs ledger, reconciliation, zero double-counting |
| Available sellable inventory | **Usually unsuitable** | Needs anti-oversell invariants |
| Billable service usage quotas | Needs careful design | Drift can cause misbilling or abuse |
| Unique participation totals | Needs event/member ledger | Same user can resubmit requests |
| Soft display request quota | Can consider | Tolerates approximations and needs clear fallback |

**"Exact counting"** must be defined: exact per which events, within what window, after what delay, how duplicates are handled, and whether temporary drift is permitted during node/datacenter outages. No CQL type answers that contract for you.

## 22. Reasonable Use Cases for COUNTER BATCH

Not every counter batch is wrong. Some cases are worth considering:

### Case A — Two Metrics from the Same Action

An accepted event increments `view_count` for a content item and `view_count` for a category. Both counter mutations must go to Cassandra.

**Can you use COUNTER BATCH?** Possibly, if you accept lack of isolation, lack of exactly-once, and have evaluated timeout cases. For guaranteed per-event accuracy, rely on a rebuildable ledger/aggregator instead.

### Case B — Multiple Counter Rows in the Same Partition

Another schema optimized for tenant/day metrics:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.metrics_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    metric_name text,
    segment text,
    metric_value counter,
    PRIMARY KEY ((tenant_id, bucket_day), metric_name, segment)
);
```

Two rows:

```text
(tenant_id, 2026-11-25, "view", "mobile")
(tenant_id, 2026-11-25, "view", "web")
```

belong to **the same partition** in one table yet have distinct clustering keys. COUNTER BATCH can group both partition-local counter updates; however, **never conclude from sharing a partition that two increments became exactly-once for an event or gained a rollback API**.

In particular, for a huge tenant, daily partitions can grow too hot or too wide. A schema putting shard/metric in the partition key may improve throughput while complicating aggregation.

### Case C — Approximate Dashboard Accepting Unknown Outcomes

An engagement metric can tolerate slight drift and stay useful. A team might decide **not to retry counter increments on unknown outcomes**, trading possible undercounting of a few events to prevent retry overcounting. That is a **business policy**, not a Cassandra rule.

Another team may choose to retry to reduce missed events and accept overcounting. Track metrics and document error bounds; never claim "we chose COUNTER BATCH so Cassandra prevents duplicates".

## 23. When NOT to Use COUNTER BATCH

| Requirement | Why Counter Batch Is Unsuitable | Alternative to Evaluate |
| --- | --- | --- |
| Write metadata + counter in one atomic transaction | Cannot mix regular DML and counter mutations | Durable event source + projector/reconciliation or transactional system |
| Count every event exactly once across retries | Counters are non-idempotent | Event ID ledger + rebuildable aggregate |
| Read multiple counters in a single snapshot | No cross-partition snapshot | Aggregation job with version/watermark markers |
| Enforce hard cap never exceeding 100 | Counters lack value-based compare-and-set | Conditional regular table/reservation |
| Reset counters daily via TTL | Counters do not support TTL | Daily bucket keys and retention policy |
| Increment millions of counter keys in one batch | Fan-out, timeouts, poor error control | Bounded async writes or streaming aggregator |
| Delete counter and recreate same key to reset | Counter delete/re-update behavior is restricted | New key/bucket/version |
| Increment counter and send email atomically | CQL cannot execute external APIs | Saga/outbox/idempotent workflow |
| Increment counter when user only "previews" | Must define valid events | Enforce event semantics at ingress |
| Compute unique counts from a counter | Counters do not track which IDs were seen | Set membership/ledger/approximate distinct algorithm per requirements |

## 24. Multi-Datacenter and Counter Batches

Suppose a keyspace has RF3 in HCM and RF3 in Hanoi. An app in HCM sends a COUNTER BATCH, and a dashboard in Hanoi reads immediately.

Points to remember:

- Counter updates traverse Cassandra's replication and consistency policies.
- `LOCAL_QUORUM` only cares about **the local DC** to satisfy local CL; it does not ensure the remote DC is already updated.
- Global `QUORUM` across multi-DC RF differs from `LOCAL_QUORUM`.
- Two counter keys can map to different replica sets.
- **Results across two partitions do not form a simultaneous snapshot.**
- Changing CL does not cure `+1` non-idempotency.
- Cross-DC failover must account for replication lag, retries, and clients resubmitting the same event.

### Client DC Failover Scenario

```text
T0: HCM sends increment for event E, client gets timeout
T1: Traffic fails over to Hanoi
T2: HTTP request for E is resent
T3: Counter may increment a second time
```

This is a **workflow-layer at-least-once delivery/ambiguous outcome** issue. Even if submissions use different CLs, Cassandra counters still cannot tell that two mutations represent the same event E.

If discrepancies are unacceptable, use an idempotent event ledger/aggregation instead of a bare increment API.

## 25. Performance: Measure by Counter Key, Not Just by Batch

Counter workloads require monitoring similar to regular writes, plus duplicate/unknown-outcome risk.

| Metric Group | Reason |
| --- | --- |
| Read/write p50/p95/p99 | Detect hot counters and slow replicas |
| Timeouts/unavailable | Monitor unknown-outcome situations |
| Retries/speculative requests | Alert on potential duplicate increments |
| Distinct partition keys per batch | Assess fan-out |
| Batch size bytes/statements | Assess coordinator pressure |
| Counter increment rate per key | Detect overly hot content/tenant keys |
| CPU, disk I/O, GC, network | Cluster resource impact |
| Pending requests, in-flight statements | Backpressure and queuing |
| Replication/repair health | Reads may diverge across replicas/DCs |
| Aggregate divergence vs event ledger | Measure business drift/convergence lag |
| Deduplicated events and UNKNOWN outcomes | Assess ingestion/retry quality |

**A 10-statement batch can still struggle** if all target one hot partition, whereas 100 tiny statements spread evenly across nodes may behave differently. Never judge solely by statement count.

### Backpressure Matters More Than Unbounded Batching

For high-volume event streams, services should cap concurrency and rate:

```text
Ingress event IDs
    -> validation, dedup/queue (if required)
    -> worker pool bounding in-flight writes
    -> small prepared UPDATE/COUNTER BATCH
    -> metrics: confirmed / unknown / rejected
    -> reconciliation or rebuild from ledger
```

If queues grow, scale or throttle to capacity rather than cramming tens of thousands of increments into one batch.

## 26. Integration Testing: From Valid CQL to Fault Injection

**Unit tests** mocking `CqlSession` only verify builders/statements; they do not prove Cassandra accepts the mutation or how replicas behave on timeout.

Use a test cluster with schemas matching production data types and appropriate RF. Only run chaos/fault injection in authorized environments.

### Test A — Single Counter Operations

1. Create `content_views_by_day` in a test keyspace.
2. Pick a primary key with no counter yet.
3. Send `UPDATE view_count = view_count + 1`.
4. Read back via `SELECT view_count`.
5. Send `+2` and verify the value increased by 2.
6. Try `SET view_count = 100` and verify Cassandra rejects it.

### Test B — Two-Key COUNTER BATCH

1. Use two distinct `content_id`s.
2. Send a `BEGIN COUNTER BATCH` incrementing each key by 1.
3. Read both counters after the request succeeds and test state stabilizes.
4. Check statement types and partition count.
5. Never conclude from the happy path alone that cross-key isolation/fault atomicity exists.

### Test C — Mixing Regular DML Is Rejected

1. Create regular table `view_events_by_id`.
2. Build a `COUNTER BATCH` with a counter UPDATE and a regular INSERT.
3. Verify Cassandra rejects it.
4. Try placing a counter UPDATE in a regular `BEGIN BATCH` and verify the error.
5. Do not "fix" code by suppressing warnings or changing CL.

### Test D — TTL and Timestamps

1. Try `USING TTL` on a counter UPDATE.
2. Try `USING TIMESTAMP` on a counter UPDATE.
3. Record syntax/semantics errors per version.
4. Verify counter batches reject custom timestamps.
5. Keep a separate regular-table test showing TTL works on regular cells, **not** on counters.

### Test E — Non-Idempotent Retries

1. Seed a counter in a known state using a fresh test key.
2. Intentionally send increments with the same delta twice.
3. Verify the count increases twice.
4. Simulate timeout/lost response in an isolated environment.
5. Verify the service **does not assume failure = not incremented**.
6. Ensure retry policies never auto-reissue counters as idempotent statements.

### Test F — Multiple Writers and Hot Keys

1. Spin up N workers incrementing the same counter key.
2. Compare against N workers spread across many keys/shards.
3. Measure p95/p99, timeouts, and throughput—not just final values.
4. Evaluate the impact of consistency level and topology.
5. Never extrapolate single-node test results to an RF3/multi-DC cluster.

### Test G — Event Ledger and Two-Operation Failure Window

1. Write regular event `IF NOT EXISTS` successfully.
2. Simulate a crash **before** the counter increment.
3. Recover the service and verify detection of events not yet reflected in aggregates.
4. Simulate a counter increment succeeding while the response drops.
5. Verify workers can reconcile/rebuild counts without double-counting.

**Goal:** Prove the workflow design, not just that a single CQL statement runs.

## 27. Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Cassandra rejects counter `INSERT` | Counters only increment/decrement via `UPDATE` | Use `SET count = count + ?` |
| `SET count = 42` rejected | Cannot assign absolute numbers to counters | Design aggregate/adjustment via another workflow |
| Counter table fails creation | Mixing `counter` with regular columns | Separate metadata into a regular table |
| `BEGIN BATCH` with counter update errors | Wrong batch type | Use COUNTER BATCH with counter updates only |
| COUNTER BATCH with event INSERT errors | Mixing regular and counter DML | Separate writes; design ledger/reconciliation |
| TTL on counter rejected | Counters do not support TTL | Use time buckets |
| Custom timestamp on counter rejected | CQL restricts counter timestamps | Do not supply custom timestamps |
| `repository.save` does not increment as expected | Entity save is not an increment | Use counter-specific CQL/API |
| Timeout yet count increased twice | Retried non-idempotent increment | Remove blind retry; use event IDs/reconciliation |
| Reading counter after failover shows different value | Unconverged replicas/DCs or retries | Check CL, routing, repair, and event duplicates |
| High view volume creates hot partition | Too many increments hitting one key | Evaluate shards/buckets and backpressure |
| Unexpected negative counter | Decrements lack non-negative guard | Use conditional regular data/business model |
| Cannot reset to 0 | Counters lack direct assignment | Create new bucket/key or rebuild aggregate |
| Deleting counter then incrementing behaves oddly | Counter deletion/reuse is restricted | Never reuse deleted keys to reset |
| Added event ledger yet still overcounting | Gap between event and increment, duplicate deliveries | Design dedup/aggregation and rebuilds |
| Multi-key COUNTER BATCH is slow | Fan-out, hot keys, overload | Shrink batch size or bounded async independent writes |
| High CL still has duplicates | CL is not idempotency | Use event identity and business contract |
| Dashboard demands instant consistent totals | Reading across partitions without snapshot | Design watermarks/authoritative aggregates |
| Mapping counter to `Long` yields null | Counter never incremented or row absent | Distinguish missing from zero in API |
| COUNTER BATCH "succeeds" yet stats mismatch events | Duplicate events, bad business filters, or pipeline drift | Reconcile event IDs and calculation rules |

### Debugging Order

1. Confirm whether the table has **counter columns** or regular `bigint`.
2. Inspect the actual CQL: `UPDATE c = c + ?` or `SET c = ?`?
3. Check the batch type: `COUNTER` or `LOGGED/UNLOGGED`?
4. Verify **no regular DML/TTL/custom timestamps** exist inside counter batches.
5. Verify full partition keys and key distribution.
6. Trace operation IDs/event IDs, retries, speculative execution, and timeout outcomes.
7. Measure p95/p99, hot partitions, node health, and replication.
8. Compare counts against the event ledger/aggregate if available.
9. Only then decide whether to adjust CQL, retry policies, schema, or the overall workflow.

## 28. Self-Check Exercises

### Exercise 1 — Valid Counter Table or Not?

A table has `content_id uuid PRIMARY KEY`, `views counter`, and `title text`. Is it valid?

<details>
<summary>Answer hint</summary>

No. When a table has counters, all non-primary-key columns must be counters. `title` is a regular column and must move to a regular table.

</details>

### Exercise 2 — COUNTER BATCH Mixing INSERT

A service wants to insert an event into `view_events_by_id` and increment `view_count` inside one COUNTER BATCH. Will Cassandra accept it?

<details>
<summary>Answer hint</summary>

No. COUNTER BATCH cannot contain regular INSERT/UPDATE/DELETE; regular batches also cannot contain counter updates. Separate the operations and design idempotency/reconciliation or another storage model.

</details>

### Exercise 3 — Retry After Timeout

A counter is currently 7. The client sends `+1`, gets a timeout, and resends `+1`. What can the counter become?

<details>
<summary>Answer hint</summary>

It can be 8 or 9 in a simple scenario with no other writers, depending on whether the first attempt applied and how the retry fared. You cannot tell from the timeout alone; with concurrent writers and replica lag, it gets even more complex.

</details>

### Exercise 4 — 24-Hour TTL

To count daily views, a developer proposes `USING TTL 86400` on the counter. Is that valid?

<details>
<summary>Answer hint</summary>

No. Counter updates do not support TTL. Use `bucket_day` in the primary key to create a separate counter per day; retention/deletion of old buckets requires its own policy.

</details>

### Exercise 5 — Using Counters for Inventory

A warehouse has 1 item left. Two customers buy simultaneously, and the service issues two `stock = stock - 1` commands. Will the counter reject the second order?

<details>
<summary>Answer hint</summary>

No. Counter decrements do not enforce `stock >= 1` via LWT. Use reservations/conditional regular data or an appropriate transactional system to prevent overselling.

</details>

### Exercise 6 — Assigning an Absolute Value

A team wants to set `view_count = 100` to fix a report. Can they run `UPDATE view_count = 100`?

<details>
<summary>Answer hint</summary>

No. Counters support increments/decrements, not direct assignment. To fix an auditable report, reconcile from the event source to build a new aggregate or apply controlled deltas under a clear concurrency policy.

</details>

### Exercise 7 — Two Counters in the Same Row

A request needs to increment `view_count` and `download_count` for the same content/day. Is COUNTER BATCH mandatory?

<details>
<summary>Answer hint</summary>

No. A single `UPDATE` with two counter assignments works when CQL/schema semantics match. COUNTER BATCH is only needed when grouping multiple mutation statements.

</details>

### Exercise 8 — Sharding

A content item gets tens of thousands of views/sec, creating a hot partition on `(tenant_id, content_id, bucket_day)`. Is adding `shard` to the partition key enough to solve every problem?

<details>
<summary>Answer hint</summary>

It can reduce contention when increments spread evenly, but it increases partitions read and requires summing results. Sharding does not fix duplicate events, non-idempotent retries, or multi-shard snapshot reads.

</details>

### Exercise 9 — Is Event IF NOT EXISTS Enough?

An app inserts an event `IF NOT EXISTS` and then increments a counter `+1`. If it crashes between the two steps, can the counter undercount?

<details>
<summary>Answer hint</summary>

Yes. The two operations cannot be mixed in one COUNTER BATCH and share no transaction. The ledger has the event while the counter projection was not updated. You need checkpoints/reconciliation/rebuilds or a more idempotent aggregation model.

</details>

### Exercise 10 — LOCAL_QUORUM and Exactly-Once

Suppose all counter updates use `LOCAL_QUORUM`. Does that guarantee an HTTP event is counted only once?

<details>
<summary>Answer hint</summary>

No. Consistency level governs replica response requirements, does not assign event identities, and does not stop clients from resending increments after timeouts. You need idempotency/ledgers/aggregation matching business requirements.

</details>

## 29. Pre-Production Checklist for COUNTER BATCH

- [ ] Confirmed **counter deltas are needed**, not regular `bigint`/value assignments.
- [ ] Schema contains only primary key columns and counter columns, never mixing regular fields.
- [ ] Never using `INSERT` or `SET counter = n` to write counters.
- [ ] All counter updates use `SET c = c + n` or `SET c = c - n`.
- [ ] Counter columns are never used in the primary key.
- [ ] Counter updates do not use TTL/custom timestamps per regular DML semantics.
- [ ] Never treating `DELETE + re-increment same key` as a safe reset.
- [ ] If daily/monthly resets are needed, designed new buckets/keys/versions.
- [ ] COUNTER BATCH contains only valid counter updates.
- [ ] Never mixing COUNTER BATCH with regular INSERT/UPDATE/DELETE.
- [ ] Never trying to replace COUNTER with LOGGED/UNLOGGED to get SQL transactions.
- [ ] Never using COUNTER BATCH for global snapshots or cross-partition rollbacks.
- [ ] Only grouping small counter mutations with clear justification; bounding statements, bytes, and distinct partitions.
- [ ] Never using a giant batch for bulk ingestion.
- [ ] Set driver statement/batch `idempotent=false` and verified retry/speculative policies.
- [ ] On timeout, application distinguishes **CONFIRMED / REJECTED / UNKNOWN**.
- [ ] Never blind-retrying increments/decrements when drift is unacceptable.
- [ ] Defined policies for duplicate HTTP/events and operation IDs.
- [ ] If exact counts are required, built an event ledger/aggregation/reconciliation pipeline.
- [ ] Never assuming `IF NOT EXISTS` followed by `+1` is a gap-free shared transaction.
- [ ] Never using counters as authoritative stock, balances, or hard quota guards.
- [ ] Selected CL/local DC/RF fitting requirements and fault tolerance.
- [ ] Verified full partition keys across queries and counter batches.
- [ ] Evaluated hot keys, sharding, bucket sizing, and read fan-out.
- [ ] Never assuming `repository.save(...)` issues a counter increment.
- [ ] Using `CqlSession`/prepared CQL or a verified counter-specialized API.
- [ ] Integration tests cover counter updates, batches, invalid mixing, TTL, timeouts, and concurrency.
- [ ] Monitoring p95/p99, timeouts, retries, hot partitions, replica health, and ledger drift.
- [ ] Enforced authorization/tenant scoping on **every** counter key.
- [ ] Never running fault injection or destructive load benchmarks in production outside approved procedures.

## 30. References and Scope of Applicability

Principles around the `counter` type and CQL BATCH should be verified against your project's **specific Apache Cassandra version and distribution**; driver/framework APIs can also evolve across releases.

- [Apache Cassandra — Data Types, Counters section](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html): counter type constraints, TTL, deletion, and non-idempotency.
- [Apache Cassandra — Data Manipulation, UPDATE/BATCH sections](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): update/batch syntax and differences from transactions.
- [Apache Cassandra — Using a counter](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/counter-column.html): increment/decrement and COUNTER BATCH examples.
- [DataStax CQL — BATCH](https://docs.datastax.com/en/cql-oss/3.x/cql/cql_reference/cqlBatch.html): counter/non-counter mixing restrictions and custom timestamps per version docs.

When using Java code, verify the Java Driver 4, Spring Boot, and Spring Data Cassandra versions pinned in your dependency management. Illustrative entity/service snippets require completing imports, mappings, and connection configuration for your project; only blocks marked as **illustrative/pseudo-code** are not meant to compile verbatim.

**Conclusion:** **COUNTER BATCH** is a mechanism for grouping **counter column** increment/decrement operations—**not** a logged transaction across counters and regular metadata. Cassandra forbids mixing counter mutations with regular DML in the same batch; counters do not support absolute assignments, TTL, custom timestamps, or conditional CAS like regular columns. When a request times out, the increment may already have applied, so **non-idempotent retries can double-count**. With **Spring Data Cassandra**, design partition keys around read paths, use prepared CQL/Driver or appropriate counter APIs, bound mutation counts and key hotness; when counts must be business-accurate, build **event identity, deduplication, reconciliation, and aggregate rebuildability** instead of placing that burden on COUNTER BATCH.




