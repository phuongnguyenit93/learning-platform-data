# The counter Type and the Purpose of Storing Distributed Counts

A distributed product often needs to store numbers that change continuously: listing views, document downloads, total button clicks, processed events, or a few statistical metrics grouped by day. If multiple application servers update them concurrently, the regular write pattern **read old value -> add one -> write back** easily loses increments. Apache Cassandra provides a specialized data type called **`counter`**, which allows sending **increment/decrement operations** directly to the cluster without requiring the application to read the value first.

However, Cassandra's counter **is not an absolutely exact transactional counter**. Every increment/decrement is an operation with a side effect; if a request was already processed but the client times out and retries, the value may be incremented **twice**. Counters also have limitations regarding schema, CQL, conditional updates, TTL, batches, and resetting. Choosing a counter inappropriately for an account balance or remaining seats can cause serious bugs.

This is the opening lesson of the **Counters** chapter in the **`SPRING_DATA_CASSANDRA`** module. The module guides accessing Apache Cassandra using entity mapping, Repositories, `CassandraTemplate`, and CQL queries; as well as query-driven table design, partition keys, consistency levels, paging, and performance on distributed systems. The goal of this lesson is to properly understand **what a counter is, why it exists, how it works conceptually, and which use cases are truly suitable**, before implementing it in a Spring application.

**After this lesson, you will be able to:**

1. Explain the difference between CQL `counter` and regular `int`/`bigint`.
2. Create a counter table with the proper schema and perform `UPDATE ... SET total = total + 1` and `total = total - 1`.
3. Understand why counters handle concurrent increments yet **do not guarantee exactly-once** semantics for retried requests.
4. Read counters via `CqlSession`/Spring Data and know what operations **cannot** be performed, such as `INSERT`ing a counter value or using `IF`.
5. Distinguish statistical counters from **inventory/balances/business invariants** that require CAS, ledgers, or other models.
6. Design appropriate keys and buckets/shards when a metric becomes too hot.
7. Apply consistency limits, batches, timeouts, metric observability, and reconciliation.

## 1. Why Is Counting Hard in Distributed Systems?

Suppose a listing has `views = 100`. Two servers process two views concurrently:

```text
Server A: SELECT views -> 100
Server B: SELECT views -> 100
Server A: UPDATE views = 101
Server B: UPDATE views = 101

Expected: 102
Actual may be: 101
```

That is a **lost update**. Two servers compute from the same stale value, then overwrite with the new value without an atomic condition.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Cassandra
    A->>C: Read bigint count
    B->>C: Read bigint count
    C-->>A: 100
    C-->>B: 100
    A->>C: Write count = 101
    B->>C: Write count = 101
    Note over C: Two increments, yet the result may be 101
```

One solution is to use **LWT/optimistic locking** on a `bigint`: read the version, `UPDATE ... IF version = ?`, and retry on conflict. This works well when conditional checks are needed, but a metric incremented by many users concurrently can create a massive **Paxos contention hotspot**.

Cassandra counters provide a different model: send a **delta**, rather than sending an absolute value computed from a stale copy.

## 2. What Is a CQL counter?

`counter` is a special Cassandra column type designed for **incrementing or decrementing signed integer values**. It is read via the Java `long`/`Long` type corresponding to a 64-bit count, but it **is not processed like a normal `bigint` column**.

| Column type | Example | How it is updated |
| --- | --- | --- |
| `bigint` | `available = 100` | Write a new value: `SET available = 101` |
| `counter` | `views = 100` | Send a delta: `SET views = views + 1` |

Valid operation:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE tenant_id = ?
  AND view_day = ?
  AND page_id = ?;
```

**Meaning:** the client asks to **add one** to the counter, not to "set the current value to X". Cassandra uses a specialized storage/synchronization mechanism for counters to handle distributed updates.

### Counters Are Not the "Exact Sum of Business Events"

Cassandra does not automatically know whether a view is valid, whether the same request was resent, whether a user double-clicked, or whether an event was already processed in another service. If a program sends **two addition operations**, the cluster can count **two views**, even if they originated from a single user action.

That is the difference between **accumulating operations** and **counting unique events**.

## 3. What Do Counters Help With in Distributed Systems?

Instead of reading, modifying, and writing an absolute number:

```text
READ 100 -> compute 101 -> WRITE 101
```

the client simply sends:

```text
INCREMENT +1
INCREMENT +1
```

Two independent increment requests can both contribute to the total when the system processes them successfully. Mathematically, addition is commutative:

\[
(x + a) + b = (x + b) + a
\]

This is useful when multiple sources increment/decrement the same metric and there is no need to check a complex business condition for each operation.

**However, note:** commutativity **does not mean idempotency**.

\[
x + 1 + 1 \ne x + 1
\]

If the same increment is executed twice due to a retry, it is still **two additions**, not automatically deduplicated.

## 4. When Should You Consider Counters?

Potentially suitable scenarios:

| Metric | Is a counter potentially suitable? | Conditions |
| --- | --- | --- |
| Page/listing views | **Yes** | Tolerates drift from retries/bots/duplicate events or has a pipeline to reduce drift |
| Button click counts | **Yes** | Statistical metric, not the sole source of truth for billing |
| Document download counts | **Yes** | Has duplicate limits and clear counting rules |
| Events processed by workers | **Yes**, as approximate telemetry | Do not use as a checkpoint guaranteeing exactly-once |
| Total invocations of a feature | **Yes** | Accounted for rate, sampling, hot keys, and retention |
| Active booking count | **Needs careful thought** | Increments/decrements must balance; reconciliation is required |
| Remaining available seats (must be non-negative) | **Should not be used alone** | Needs allocation invariants/anti-oversell protection |
| Account balance/money | **Not suitable as source of truth** | Needs a ledger, idempotency, and transaction semantics |
| Single-use promo code | **Not suitable as the sole condition** | Needs unique ownership/CAS or equivalent model |

**How to choose:** counters work well when **the value is a sum of deltas**, update throughput matters, and the business tolerates or can **reconcile discrepancies**. If the value governs money, ownership, hard quotas, or non-negativity, a stronger mechanism is required.

## 5. First Table Design: Views by Day

Suppose we need to count views of a page by tenant and day:

```sql
CREATE TABLE IF NOT EXISTS page_views_by_day (
    tenant_id uuid,
    view_day date,
    page_id uuid,
    views counter,
    PRIMARY KEY ((tenant_id, view_day), page_id)
);
```

| Column | Role | Why chosen? |
| --- | --- | --- |
| `tenant_id` | Partition key, part 1 | Scopes data per tenant |
| `view_day` | Partition key, part 2 | Buckets by day/retention |
| `page_id` | Clustering column | One row per page within the day/tenant partition |
| `views` | **Counter column** | Total deltas applied to the page |

Because of `PRIMARY KEY ((tenant_id, view_day), page_id)`, a query with a complete tenant/day/page identifies the row to read or increment.

**This is a syntax-teaching schema**, not necessarily optimal for a very large tenant: all pages of the same tenant/day **reside in the same partition**. If a tenant has millions of pages or very high increment rates, you must measure partition size/hot partitions and potentially move `page_id` into the partition key or add sharding.

### Why Not Add title to the Counter Table?

A counter table cannot freely mix **regular non-counter columns** with counter columns; the exception is columns belonging to the **primary key**. The following example is **invalid** under Cassandra's counter table model:

```sql
-- INVALID: title is a regular column,
-- views is a counter in the same counter table.
CREATE TABLE page_views_bad (
    page_id uuid PRIMARY KEY,
    title text,
    views counter
);
```

Keep page metadata in **another regular table**. A counter table only contains **primary key and counter columns**.

## 6. Syntax for Incrementing, Decrementing, and Reading Counters

To increment by one:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

To increment by five:

```sql
UPDATE page_views_by_day
SET views = views + 5
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

To decrement by one:

```sql
UPDATE page_views_by_day
SET views = views - 1
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

Reading:

```sql
SELECT tenant_id, view_day, page_id, views
FROM page_views_by_day
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

**Meaning:** the first increment can create counter state for a key that has never been updated. You do not have to `INSERT` a row with value 0 before incrementing.

### What If SELECT Returns No Rows?

A key that has never been updated may **return no result row**. In a display API, the application can adopt the convention **"no row = total 0"**, but that is a **presentation convention**, not proof that Cassandra stored a row with a counter value of 0.

If you need to distinguish "no activity yet" from "incremented/decremented back to 0", looking at the counter value alone **is not enough to preserve history**.

## 7. Ways CQL counter Is NOT Like bigint

A counter has special constraints. Do not copy a regular CRUD example and merely change `bigint` to `counter`.

| Operation | Regular `bigint` column | `counter` column |
| --- | --- | --- |
| `INSERT INTO ... VALUES (..., 10)` | Valid with matching schema | **Cannot be used to initialize/set a counter value** |
| `UPDATE SET value = 10` | Valid | **Invalid**: counters are updated by delta |
| `UPDATE SET value = value + 1` | Not a regular column increment syntax across all CQL | **Correct counter update form** |
| `IF value = 10` on UPDATE | Can use LWT on regular columns when valid | **CAS/LWT is not supported on counter updates** |
| `USING TTL` | Can be used on regular columns | **TTL cannot be used on counters** |
| `USING TIMESTAMP` | Can be used with regular mutations per CQL rules | **Cannot set explicit timestamp on counter updates** |
| Mixing with regular `text` columns in one table | Yes | **No**; only primary key + counters |
| Recounting from event source | Can reset a `bigint` after reconciliation | No simple `SET counter = absoluteValue` operation |

**Two common mistakes:**

```sql
-- Wrong: counters do not accept INSERT to set a value.
-- INSERT INTO page_views_by_day
-- (tenant_id, view_day, page_id, views)
-- VALUES (?, ?, ?, 0);

-- Wrong: counters do not allow SET with an absolute value.
-- UPDATE page_views_by_day
-- SET views = 100
-- WHERE tenant_id = ? AND view_day = ? AND page_id = ?;
```

All counter write paths should have a clear **delta** contract. Do not use a regular entity `save` to express the intent "write current value as N".

## 8. Can a Counter Table Have Multiple Counter Columns?

Yes. A counter table can contain multiple counter columns:

```sql
CREATE TABLE IF NOT EXISTS page_metrics_by_day (
    tenant_id uuid,
    metric_day date,
    page_id uuid,
    views counter,
    downloads counter,
    shares counter,
    PRIMARY KEY ((tenant_id, metric_day), page_id)
);
```

Incrementing views and shares:

```sql
UPDATE page_metrics_by_day
SET views = views + 1,
    shares = shares + 1
WHERE tenant_id = ?
  AND metric_day = ?
  AND page_id = ?;
```

**Important distinctions:**

- Multiple counter columns **can coexist in a counter table**.
- Counters still cannot coexist with `title text` or `price bigint` as regular non-key columns.
- A single mutation updating two counters does not make the entire event/notification system transactional.
- If one of the two deltas needs to be rejected for business reasons, a counter update **does not have `IF`** to check that condition.

If the requirement is "each view is counted exactly once, and only authorized users are counted", the system still needs **authentication, event deduplication, and validation** at the application layer.

## 9. What Makes a Counter "Distributed"?

Cassandra values are replicated across multiple replicas according to the keyspace's **replication factor** and placement strategy. Counters use a specialized storage and synchronization mechanism to combine arithmetic updates across a distributed system; internal representation may involve per-replica/shard counts and reconciliation.

Do not imagine that every increment works like:

```text
Read total 100 on one node -> write total 101 to all nodes
```

A counter is not simply a bigint placed under regular last-write-wins semantics. Its purpose is to handle **delta updates** in a replicated environment.

### What Not to Infer from the Distributed Mechanism

- Does not guarantee all replicas show the same total **immediately under all conditions**.
- Does not guarantee a request arriving twice is counted only once.
- Does not replace access control or validation.
- Does not provide a global transaction tying counters to all other tables.
- Does not turn the counter total into a complete history of sent deltas.

**Proper perspective:** a counter is a **materialized cumulative sum** managed by Cassandra with special update semantics, not a ledger where every individual transaction can be audited.

## 10. Commutativity Is Different from Idempotency

This is the most important takeaway during implementation:

**Addition is commutative:**

\[
100 + 3 + 2 = 100 + 2 + 3
\]

**Addition is not idempotent:**

\[
100 + 3 + 3 \ne 100 + 3
\]

If the same `VIEWED` event is processed twice by a worker, Cassandra has no information to distinguish whether that is **two valid views** or **one view processed twice**.

```mermaid
sequenceDiagram
    participant App as Application
    participant C as Cassandra
    App->>C: UPDATE views = views + 1
    Note over C: Mutation may already have been applied
    C--xApp: Response lost/timeout
    App->>C: Retry UPDATE views = views + 1
    C-->>App: Success
    Note over App,C: One input event may be counted twice
```

**Counter updates are not suitable for automatic driver retries as an idempotent request.** If the outcome of the first request is unknown, resending it can cause **an extra increment**.

### Do Not "Fix" It by Increasing Consistency

Choosing `LOCAL_QUORUM` or `QUORUM` affects how many replicas must respond, but it **does not automatically deduplicate two executions of the same addition**. Quorum does not turn `x = x + 1` into an operation with a unique ID.

## 11. Timeouts: Do Not Assume an Increment Failed

A counter update can encounter:

- Client timeout due to network/slow replica.
- Replica unavailable.
- Coordinator failure mid-processing.
- Timeout or retry from a gateway/HTTP client.
- Worker restart after sending the request but before saving its checkpoint.

For **unknown outcome** situations, there are at least two possibilities:

```text
A. Counter update was not applied -> retry is needed.
B. Counter update was already applied -> retry can double-count.
```

The application cannot accurately deduce A vs B from a timeout alone. Define a policy based on requirements:

| Goal | Approach |
| --- | --- |
| Approximate metric, slight drift acceptable | May prefer not retrying/losing some events and recording drift |
| Metric recomputable from an event log | Use the log as source of truth, counter as read model, with periodic reconciliation |
| Every event must be counted exactly once | Put idempotency/dedup at a reliable source and close the gap between dedup + increment |
| Money/inventory/hard quota | Do not use raw counter updates as the sole decision source |

**Note:** even if the worker has an `event_id`, a CQL counter update itself **does not accept `IF event_id not yet processed`** in the same row. Deduplicating in another table and incrementing a counter in this table **is not automatically an atomic cross-partition transaction**.

## 12. Why Is There No Default Exactly-Once?

Suppose a consumer processes messages from a broker:

```text
1. Receive event E.
2. UPDATE counter +1.
3. Commit/ack offset for event E.
```

If the consumer crashes **after step 2 but before step 3**, the broker may redeliver E. The next processing run can increment the counter again.

Reversing the order also has a problem:

```text
1. Receive event E.
2. Ack offset E.
3. UPDATE counter +1.
```

If the consumer crashes after step 2 but before step 3, the increment can be **lost**.

That is the atomicity boundary between two systems. Cassandra counters do not provide an idempotency key per addition; the broker and Cassandra do not automatically participate in a global transaction.

**Options to consider:**

1. Allow **at-least-once** with small drift, documenting the metric as approximate.
2. Store an **event ledger** with unique IDs; compute/reconcile totals from the ledger.
3. Use a **window/batch** aggregator with checkpoints and versioned snapshot replacement into a regular table.
4. Choose an analytics/processing system with stronger aggregation/idempotency semantics if exactness is mandatory.

Do not claim "we deduplicated before incrementing" is sufficient for exactly-once if a failure window between the two steps remains unhandled.

## 13. Can a Counter Be Negative?

Counters are signed integers; a decrement can make the total negative if the application sends more negative deltas than positive deltas.

```sql
UPDATE page_views_by_day
SET views = views - 10
WHERE tenant_id = ?
  AND view_day = ?
  AND page_id = ?;
```

If the previous total was 3, subtracting 10 is not automatically rejected by Cassandra simply because the logical result will be `-7`.

**Do not use a standalone counter to enforce a "never negative" invariant.**

For example, "remaining seats" needs to:

- Verify the user is authorized to reserve a seat.
- Ensure two concurrent requests do not sell the same slot.
- Never allocate beyond quota.
- Handle retries, refunds, and timeouts.

Counters do not have a CAS equivalent like `UPDATE ... IF views >= 10` to guarantee those conditions. It is better to design **slot ownership**, **LWT on regular rows**, a ledger, or an appropriate allocation workflow.

## 14. Counters Do Not Support Resetting to an Absolute Value

A `bigint` column can be updated like this:

```sql
UPDATE metric_snapshots_by_day
SET total = 1000
WHERE ...;
```

However, `counter` does not support assignments like:

```sql
-- WRONG for counter:
-- UPDATE page_views_by_day SET views = 0 WHERE ...;
```

### What If You Want to Start a New Counting Period?

Prefer **creating a new key/bucket** (for example, a new `view_day` or a new `generation` in the partition key) instead of trying to reset an old counter.

### What If You Detect Counter Drift?

A compensating operation `views = views - k` is **a new delta**, carrying the same timeout/retry risks as an addition. It is not equivalent to updating a versioned row, nor does it record missing event history.

If you need a reliable absolute number after reconciliation, consider a **regular snapshot table** separate from the counter, storing `total bigint` alongside a version/watermark computed from a replayable source.

## 15. DELETE on Counters and Key Reuse: A Point of Caution

Cassandra uses deletion markers/tombstones and replica synchronization to resolve data versions. With counters, **deleting and then reusing the same key for further increments** can carry caveats regarding replica state, repair, replay, and counter history depending on version and operational conditions.

**Do not treat this sequence as a safe, atomic reset:**

```text
DELETE old counter
-> UPDATE counter +1 on the exact same key
-> assume all replicas see the new count starting at 1
```

Especially in distributed systems where a replica may be temporarily offline, do not use counter deletion to "wipe history clean" and then rely on the new total as a critical source of truth.

**Recommendation:** use a **new bucket/generation key**, store counting-period state in a regular metadata table, and handle retention/deletion via a procedure tested against your exact Cassandra version and topology. Do not attach TTL directly to counters.

## 16. Counters and TTL: Different from Regular Metric Tables

Regular data columns can use `USING TTL` to expire automatically after a duration, whereas counters have specific restrictions and **do not use TTL like a regular column**.

```sql
-- INVALID for counter:
-- UPDATE page_views_by_day USING TTL 3600
-- SET views = views + 1
-- WHERE tenant_id = ? AND view_day = ? AND page_id = ?;
```

If you need to count the last 24 hours:

1. Bucket counters by **day/hour**.
2. When reading, fetch the list of buckets within the window.
3. Sum the buckets in the application or an appropriate read model.
4. Design retention/deletion for buckets **no longer in use**, testing the constraints around counters/repair.
5. Do not assume you can attach `TTL 86400` to a counter to maintain a sliding window without bucket design.

**Warning:** "last 24 hours" in real time is a sliding window; bucketing by **calendar day** may require reading **two or more buckets** and handling time boundaries. A calendar-day bucket does not automatically equal a rolling 24-hour window.

## 17. Counters and IF/LWT: Do Not Mix the Two Mechanisms

LWT uses Paxos to check conditions on operations Cassandra supports, for example:

```sql
UPDATE booking_state_by_id
SET business_version = 4
WHERE booking_id = ?
IF business_version = 3;
```

For counters, **conditional updates based on the counter value are not supported**:

```sql
-- WRONG: do not use IF as a CAS on a counter.
-- UPDATE page_views_by_day
-- SET views = views + 1
-- WHERE tenant_id = ? AND view_day = ? AND page_id = ?
-- IF views < 100;
```

A counter update **does not enforce** the condition "below 100" and has no `[applied]` result like LWT to report a rejected version.

### What If You Need a Strict Limit of 100 Uses?

Design a **grant/slot table** with one row per granted use, or a **versioned record** with CAS and workflow checks. Do not use a `uses` counter as the sole decision maker:

```text
Read counter = 99
Two workers both see 1 use remaining
Both send +1
-> total can exceed 100
```

A counter can be used to **display statistics**, while the source of truth for granted uses must live in a mechanism with proper conditions and idempotency.

## 18. Spring Data Cassandra: What Is Automated?

Spring Data Cassandra enables data access via Repositories, `CassandraTemplate`, `CqlOperations`/`CqlTemplate`, and the `CqlSession` bean. They help manage connections, type mapping, query execution, and Spring integration.

**However, abstractions do not change CQL counter semantics:**

- `repository.save(entity)` is designed for CRUD/entity persistence; **do not treat it as the standard way to increment a counter**.
- `@Version` on entities is generally for version-based optimistic locking, **and does not allow attaching LWT to a counter column**.
- `CassandraTemplate` has update/query APIs, but you must not assume every way of passing a `Long` becomes a valid counter delta.
- `CqlSession`/`CqlOperations` with `SET views = views + ?` expresses the operation's intent clearly.

A sensible pattern: **Repositories read regular entities/metadata**, while a **counter gateway** exposes `incrementView`, `decrementView`, and `getViewCount` methods.

## 19. Entity Mapping Counters for Reading

If you want to map counter results to Java objects, you must respect the composite key. The following mapping is a basic example:

```java
package example.metrics.data;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class PageViewKey implements Serializable {
    @PrimaryKeyColumn(
            name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
            name = "view_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate viewDay;

    @PrimaryKeyColumn(
            name = "page_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private UUID pageId;

    public PageViewKey() {}

    // Add constructor/getters/setters/equals/hashCode.
}
```

Entity:

```java
package example.metrics.data;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("page_views_by_day")
public class PageViewCounter {
    @PrimaryKey
    private PageViewKey key;

    @Column("views")
    private Long views;

    public PageViewCounter() {}

    // Add constructor/getters/setters.
}
```

**These snippets focus on mapping** and are not complete compilation units until getters/setters and `equals/hashCode` are added. A CQL `counter` column is a 64-bit integer when read; verify Spring Data/driver conversions for your exact project version.

**Important:** mapping `Long views` is for **reading the value**, not to allow `save(new PageViewCounter(..., 500L))` to set the counter to 500. CQL counters still only support delta updates.

## 20. Java Driver 4.x: Sending Deltas with PreparedStatement

A simple gateway can accept a Spring-managed `CqlSession` and prepare the query once:

```java
package example.metrics.data;

import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class PageViewCounterGateway {
    private final CqlSession session;
    private final PreparedStatement increment;

    public PageViewCounterGateway(CqlSession session) {
        this.session = session;
        this.increment = session.prepare("""
            UPDATE page_views_by_day
            SET views = views + ?
            WHERE tenant_id = ?
              AND view_day = ?
              AND page_id = ?
            """);
    }

    public void addViews(UUID tenantId,
                         LocalDate day,
                         UUID pageId,
                         long delta) {
        if (tenantId == null || day == null || pageId == null) {
            throw new IllegalArgumentException("Missing counter key");
        }
        if (delta <= 0 || delta > 1000) {
            throw new IllegalArgumentException(
                "Delta must be between 1 and 1000");
        }

        BoundStatement statement = increment
            .bind(delta, tenantId, day, pageId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setIdempotent(false);

        session.execute(statement);
    }
}
```

**Explanation:**

1. `UPDATE ... SET views = views + ?` uses the proper counter increment operation.
2. `delta` is bounded in the example to prevent arbitrarily huge inputs; the value 1000 is an **illustrative policy**, not a Cassandra-imposed limit.
3. `setIdempotent(false)` makes clear that the operation **is not safe to re-execute arbitrarily**. Retries also depend on driver/app policy; do not rely solely on a single flag while ignoring error-handling architecture.
4. `LOCAL_QUORUM` is an example consistency level; actual choice depends on RF, local DC, topology, and SLO.
5. Do not create/close `CqlSession` per request; the session should be reused.

For a decrement, maintain **a separate prepared statement** containing `views = views - ?`, while validating a positive delta. Do not accept negative delta inputs and concatenate CQL strings dynamically.

### Why Explicitly Mark Non-Idempotent?

A counter update has a side effect every time it executes. A retry, speculative execution, or duplicate from a service can increment/decrement multiple times. Declaring `setIdempotent(false)` on the statement helps the driver apply appropriate idempotence-related policies; however, **retries at the gateway or message consumer remain under your system's control**.

## 21. Reading Counters with the Java Driver

A prepared SELECT by **full key**:

```java
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement query = session.prepare("""
    SELECT views
    FROM page_views_by_day
    WHERE tenant_id = ?
      AND view_day = ?
      AND page_id = ?
    """);

Row row = session.execute(
        query.bind(tenantId, day, pageId))
    .one();

long views = row == null ? 0L : row.getLong("views");
```

Here `row == null ? 0L` is a **display API convention**, not meaning every non-existent key has a physical counter row of 0 stored.

### Does Reading Immediately After Writing Always Show the Exact Total?

Do not overpromise. Visibility depends on **consistency level, replication, cluster health, concurrent writes, and read timing**. Even with `LOCAL_QUORUM`, the SELECT receives a **point-in-time observation**, not a history of every event, nor does it guarantee whether a prior timed-out client request was applied.

If an API endpoint needs to show a statistical number, eventual/delayed updates may be acceptable. If the count decides money or ownership, do not use a counter SELECT as a final decision condition.

## 22. Repository and CassandraTemplate: How to Use Them Properly?

For a counter table, a Repository can be useful for **reads by ID** or fixed queries, provided your mapping/driver/version supports the counter type:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface PageViewReadRepository
        extends CassandraRepository<PageViewCounter, PageViewKey> {
    // Use findById(...) to read by key,
    // do not use save(...) to "set views = 10".
}
```

When using `CassandraTemplate` or `CqlOperations`:

- For **reads**, leverage mapping or a `RowMapper` to retrieve `Long`.
- For **writes**, generate valid CQL **counter increment/decrement** statements, not regular UPDATE set-value queries.
- If a Template API provides increment/decrement helpers, check the Javadoc/version and generated CQL before using them.
- When tight control over retries/idempotence is needed, a direct driver gateway is often easier to review.

**Do not mix abstractions in a way that accidentally changes semantics:** reading a counter row as an entity **does not mean** an entity with `views = 500` can be saved back like regular data.

### Tenant Control

`tenant_id` should be determined from a valid authentication/authorization context; do not blindly trust a UUID from client input. Allowing any caller to send arbitrary deltas lets attackers skew statistics or create hot partitions.

## 23. What Is a COUNTER BATCH?

CQL has a dedicated batch type for counters:

```sql
BEGIN COUNTER BATCH
    UPDATE page_metrics_by_day
    SET views = views + 1
    WHERE tenant_id = ?
      AND metric_day = ?
      AND page_id = ?;

    UPDATE page_metrics_by_day
    SET downloads = downloads + 1
    WHERE tenant_id = ?
      AND metric_day = ?
      AND page_id = ?;
APPLY BATCH;
```

**Notes:**

1. Use `COUNTER BATCH` for **counter updates**; do not mix counter mutations with regular non-counter INSERT/UPDATE statements.
2. A counter batch **does not become LWT**: there is no `IF views < 100`, and it does not deduplicate replayed requests.
3. A batch is not a way to "guarantee each message is counted once"; if the whole batch is re-executed, all deltas in the batch can be added again.
4. Do not bundle thousands of counter updates into a multi-partition batch hoping to optimize throughput.
5. Measure actual overhead; many counters across different partitions usually need an appropriate traffic-distribution strategy.

### Do Not Use Regular LOGGED/UNLOGGED Batches to Mix Counters

Counter data has its own rules, so use the proper counter batch type when grouping counter statements. A batch containing **both** counter and regular mutations is not a valid Cassandra transaction across all CQL types.

**Important:** `COUNTER BATCH` does not replace multi-step SQL transactions and does not provide exactly-once guarantees for deltas.

## 24. Hot Counters and Partition Keys

A metric such as "total platform views today" can receive **very many updates per second**. If every write hits a single partition/key, one replica group can become a **hotspot**, even when the rest of the cluster has plenty of capacity.

```text
All requests:
  UPDATE global_views SET count = count + 1 WHERE id = 'today'

                 |
                 v
           One partition
                 |
                 v
     Replica set serving this key
```

The issue is not just row count in the partition: **update frequency on the same partition**, contention, network, CPU, and I/O can all drive tail latency up.

### Choose Keys Based on Query Questions

If the API always asks "views of page P on day D", consider partition key `(tenant_id, day, page_id)` to distribute pages rather than just `(tenant_id, day)`.

If **a single page P is too hot**, even partitioning by page can become overloaded. In that case, you need a **sharded counter**.

## 25. Sharded Counters: Splitting One Metric Across Multiple Partitions

One way to mitigate a hot key is to split the same metric into **N shards**, each with a **different partition key**:

```sql
CREATE TABLE IF NOT EXISTS page_views_sharded (
    tenant_id uuid,
    view_day date,
    page_id uuid,
    shard_no int,
    views counter,
    PRIMARY KEY ((tenant_id, view_day, page_id, shard_no))
);
```

Here `shard_no` **is part of the partition key**, not merely a clustering column. Therefore, shards can be distributed across multiple partitions/replica sets.

```mermaid
flowchart TD
    A["Page P view"] --> B["Pick shard 0..N-1"]
    B --> C0["Partition P, shard 0: +1"]
    B --> C1["Partition P, shard 1: +1"]
    B --> C2["Partition P, shard 2: +1"]
    B --> CN["Partition P, shard N-1: +1"]
    C0 --> D["Bounded read fan-out"]
    C1 --> D
    C2 --> D
    CN --> D
    D --> E["Sum shards in application"]
```

**Writes:** pick a shard using an appropriate distribution function (e.g., stable request ID hash or controlled randomness), then send the delta to that shard.

**Reads:** query **each shard** within the bounded range N, then sum the values in the application:

\[
\text{views}(P,D) = \sum_{s=0}^{N-1} \text{counter}(P,D,s)
\]

### Trade-offs of Sharding

| Benefit | Cost |
| --- | --- |
| Reduces pressure on a single hot partition | Reads must fan out across multiple partitions |
| Increases write load distribution | Total may observe shards at different points in time |
| Can increase N as scale demands | Must manage **shard generation/N** and compatible read paths |
| Each write remains a simple delta | Retries can still double-count; sharding does not create exactly-once |

Do not change N from 16 to 32 and **read only the 32 new shards** while discarding old counts. Use a generation/bucket version and aggregate the old shard set per your migration policy.

## 26. Time Bucketing and Partition Limits

Counting by day/hour is often useful because:

1. APIs frequently ask for statistics over time ranges.
2. Each bucket has a clearer business lifecycle.
3. Retention and historical archiving can be coordinated per period.
4. Prevents a single partition from growing indefinitely over years.

Examples:

| Query | Bucket to consider |
| --- | --- |
| Views today | By day |
| Views in a recent hour | By hour or finer if needed |
| 90-day statistics | By day, with periodic aggregation |
| Yearly total | Monthly/yearly aggregated snapshots, not scanning unbounded buckets |

**Buckets do not make counting more accurate**: they only partition data and queries. If a request is processed twice within the same bucket, it can still increment twice.

### Combining Buckets with Shards

When a popular page receives hundreds of thousands of views per second, you can use:

```text
partition key = (tenant_id, time_bucket, page_id, shard_no)
```

Choosing N, bucket width, total reads, and TTL/retention on source tables must reflect actual workloads. **Do not add shards to every small metric** as that adds unnecessary read cost and complexity.

## 27. Consistency Levels for Counters

Counters operate across multiple replicas, so consistency level still plays a role. However, **counter consistency does not equate to a counter ledger linearizing every event**.

| Level | Consideration | What it does NOT guarantee |
| --- | --- | --- |
| `ONE` / `LOCAL_ONE` | Lower response requirement, may reduce latency depending on topology | Does not guarantee seeing all concurrent updates |
| `LOCAL_QUORUM` | Requires a quorum of replicas in the local DC per RF | Does not prevent double-counting on retry |
| `QUORUM` | Quorum across the keyspace/replica set RF | Does not provide CAS/unique event IDs |
| `ALL` | Requires broader responses, sensitive to replica failures | Does not turn counters into transactional balances |

Actual choice must be based on **RF, NetworkTopologyStrategy, the driver's local DC, SLAs, and availability**. A write/read consistency level pair only helps reason about response/visibility guarantees under specific conditions; it does not eliminate all retry and convergence issues.

### Multi-DC

- If the app reads/writes primarily in one DC, `LOCAL_*` levels are typically considered.
- If the app writes counters from multiple DCs, you must evaluate replication lag, clocks/network, regional outages, and total read semantics.
- Do not mix different policies arbitrarily and claim every region always sees the exact same count at every moment.

**Important:** `SERIAL` and `LOCAL_SERIAL` are for **LWT/Paxos**; do not use them thinking they "upgrade" counter updates to CAS.

## 28. Performance Observability and API Protection

A view-counting system can be abused or overloaded if any client can directly send:

```text
POST /metrics/add?delta=100000000000
```

**Do not let clients freely choose the delta**, except for authorized and validated internal APIs:

- Authenticate the principal and tenant.
- Validate the page/metric before incrementing.
- Constrain `delta` (usually only `+1` for valid views).
- Rate limit by tenant/page/IP/session per policy.
- Document whether sampling, bot filtering, or business event dedup is applied.
- Do not log sensitive data or every request ID in excessive detail.

### Metrics to Monitor

| Group | Metrics |
| --- | --- |
| API | QPS, p50/p95/p99 latency, rate limits |
| Driver | Request timeouts, retry count, in-flight, pending requests |
| Counter | Delta write rate, read rate, distribution by key/shard |
| Cluster | CPU, GC, network, disk I/O, replica health |
| Partition | Hot keys, partition size, tombstones/compaction |
| Data quality | Drift vs event log, duplicate rate, reconciliation duration |
| Recovery | Updates with unknown outcome, replay backlog |

### Cost of Reading Sharded Totals

If a total has 128 shards and clients read all of them on every page load, each request fans out to many partitions. You can use a periodically updated **total cache/snapshot** to reduce load, while accepting data staleness and clearly stating the total is **eventually updated**.

## 29. Counters vs Ledger/Snapshot Tables

When the true goal is **view statistics**, counters can be a reasonable read model. But when the goal is **knowing exactly which events occurred**, you need an auditable source.

A simple event ledger:

```sql
CREATE TABLE IF NOT EXISTS view_events_by_page_day (
    tenant_id uuid,
    view_day date,
    page_id uuid,
    event_id uuid,
    occurred_at timestamp,
    PRIMARY KEY ((tenant_id, view_day, page_id), event_id)
);
```

With a stable event ID, a workflow can use `INSERT ... IF NOT EXISTS` by event ID to **deduplicate at the ledger table**. However, **do not assume** the ledger LWT step and the counter update step in **another counter table** have become one transaction.

A common architecture:

```mermaid
flowchart TD
    A["Event with stable eventId"] --> B["Validate / deduplicate"]
    B --> C["Ledger or durable log"]
    C --> D["Aggregator/reconciliation"]
    D --> E["Periodic bigint snapshot + watermark"]
    D --> F["Counter read model (if suitable)"]
    E --> G["Dashboard/report"]
    F --> G
```

**Selection table:**

| Need | Counter | Ledger + snapshot |
| --- | --- | --- |
| High-frequency delta writes | Convenient | Requires ingestion/aggregation |
| Simple total queries | Convenient | Convenient after materialization |
| Auditing individual events | **No** | **Yes**, if stored completely |
| Deduplicating by event ID | Not directly | Can be designed |
| Recomputing totals after bugs | Hard without raw source | Can replay/reconcile |
| Exactness for money/quotas | Do not use alone | Needs additional appropriate transactions/invariants |
| Risk of duplicate writes on retry | Yes | Can be handled if properly designed |

Do not call ledger + snapshot automatically "exactly-once" if the pipeline has not resolved transaction boundaries, replay, and idempotency.

## 30. Important Question: Are Counters a Complete CRDT?

Distributed systems often use the concept of CRDT (conflict-free replicated data type) to describe data that can merge under specific rules. Cassandra counters have specialized internal mechanisms to aggregate changes across replicas, but **the CQL counter API must not be equated with an application-level CRDT providing exactly-once/idempotent event processing**.

A service still must solve:

- Redelivered messages.
- API timeouts after a mutation has been applied.
- Worker restarts between update and checkpoint.
- Increments/decrements generated from invalid or erroneous events.
- Totals needing correction after historical data ingestion.
- Shard/partition counts changing over time.

**Why highlight this?** The phrase "replicated counter" easily misleads developers into thinking "Cassandra automatically deduplicates every increment". There is no basis for promising that. **Replica merge capability** and **business request deduplication** are two separate problems.

## 31. Lab A: Incrementing and Reading a Counter

Practice in a **test keyspace**, not with real production data.

**Step 1 — Create the table**:

```sql
CREATE TABLE IF NOT EXISTS page_views_by_day (
    tenant_id uuid,
    view_day date,
    page_id uuid,
    views counter,
    PRIMARY KEY ((tenant_id, view_day), page_id)
);
```

**Step 2 — First increment** for a non-existent key:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

**Step 3 — Read**:

```sql
SELECT views
FROM page_views_by_day
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND view_day = '2026-11-25'
  AND page_id = f1a7208a-271e-4e55-b12f-685c65fc8c15;
```

With no concurrent mutations and clean test data, the expected initial total is **1**. Reading after sending `+5` expects **6**, and after `-2` expects **4**. If the environment has retries/network issues, analyze the outcome instead of trying to "fix" the number by guessing.

**Step 4 — Spin up two worker groups**, each executing a known number of increments, and observe the total and timeouts/retries. The goal is to understand the mechanics and risks, not to claim exactness under every failure mode.

**Step 5 — Try invalid statements** (in the test environment) such as `SET views = 100`, `INSERT views`, `USING TTL`, and `IF` conditions to inspect the CQL errors and document the limits.

## 32. Lab B: Testing Duplicates and Timeouts

Suppose an event has a fixed ID:

```text
eventId = E-123
tenant = T
page = P
delta = +1
```

**Step 1:** record the initial total before processing.

**Step 2:** send an `UPDATE views = views + 1` and simulate **the client not receiving a response** in the test environment. You can use fault injection/proxy in test; do not induce production network faults.

**Step 3:** the application resends **the same CQL/delta** as a retry.

**Step 4:** read the total; you may see the total increase twice if both updates were applied. When you do not know exactly which execution succeeded, do not generalize from a single passing test that all timeouts behave identically.

**Step 5:** design an **at-least-once** or **at-most-once** contract for statistics and explicitly state the acceptable drift.

**Step 6:** if the business requires counting each event once, propose a ledger/dedup + aggregation design and analyze failure windows between systems.

**Step 7:** verify the code does not mark counter updates as `idempotent=true` merely because they use a prepared statement.

## 33. Lab C: Sharding Hot Counters

**Requirement:** estimate today's views for a page with very high traffic.

**Step 1:** create `page_views_sharded` as in section 25 with `N = 8` or `16` shards.

**Step 2:** for each event, choose `shard_no` using the application's distribution rule and increment `+1` on one shard.

**Step 3:** use 8 or 16 SELECTs by the corresponding shard keys, then sum `long` values in the application:

```java
long total = 0L;
for (long shardValue : shardValues) {
    total = Math.addExact(total, shardValue);
}
```

`Math.addExact` detects `long` overflow during application-side addition. It does not change the data type limits or semantics of Cassandra counters.

**Step 4:** compare write latency, in-flight requests, and p99 of **one hot partition** versus **N partitions** under the same controlled workload.

**Step 5:** measure the cost of reading N shards and calculate whether a cache/snapshot is needed.

**Step 6:** suppose N grows from 8 to 16; design a generation/version scheme so **counts in the 8 old shards are not lost**.

**Step 7:** test reading the total when one shard is slow/times out and define the API contract to return an **incomplete value**, error, or stale snapshot; do not silently return a missing-shard sum as if it were an exact total.

## 34. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `bigint` read-modify-write for concurrent views | Lost updates | Use counter deltas or appropriate CAS/aggregation |
| Using `INSERT` to set counter = 0 | Invalid CQL | Increment a non-existent key or create a new counting period |
| Using `SET counter = absoluteValue` | Invalid CQL | Delta update or regular snapshot table |
| Putting counter and `title text` in one counter table | Invalid schema | Separate metadata into a regular table |
| Using TTL on counters | Unsupported | Time buckets and controlled retention |
| Using `IF views < 100` | LWT not supported on counters | Design CAS/quota/slot ownership |
| Driver/app auto-retrying all counter updates | Can double-count | Mark non-idempotent, use retry/reconciliation policies |
| Treating timeouts as definitely failed updates | Miscounting on resend | Classify outcomes as unknown, use a ledger if needed |
| Using counters as money balances | No invariant protection, lacks auditability | Ledger + appropriate transactions |
| Using counters to track hard-capped remaining seats | Can exceed quota/go negative | LWT/ownership model |
| Counting all tenants in one partition | Hot partition | Key by tenant/page/bucket/shard |
| Putting shard only as a clustering column | Still the same hot partition | Put shard into the **partition key** |
| Reading 1/16 shards and calling it the total | Wrong metric | Read/aggregate all active shards |
| Changing shard count and dropping old group | Lost historical totals | Generation plan and dual-read/aggregation |
| Deleting and recreating the same counter key to reset | Risks from replicas/counter history | Use a new bucket/generation key |
| Using COUNTER BATCH to guarantee exactly-once | Batch replays can still double-count | Deduplicate at source, reconcile |
| Assuming prepared statements are idempotent | Unsafe retries | Separate query preparation from operation semantics |
| Measuring only average latency | Hides hot keys and p99 | Monitor p95/p99, write rate, and replica load |

## 35. Self-Check Questions

**Question 1.** What is the most important difference between a counter and a `bigint` when updating?

<details>
<summary>Suggested answer</summary>

Counters are updated via **deltas** such as `views = views + 1`, rather than absolute value assignments like `SET views = 101`. They use a specialized storage mechanism for distributed updates.
</details>

**Question 2.** A view sends `+1`, times out, and resends `+1`. Is the total guaranteed to increase by only 1?

<details>
<summary>Suggested answer</summary>

No. If both mutations are processed, the total can increase by **2**. Counter updates are not idempotent; you need a retry policy and/or an event source for reconciliation.
</details>

**Question 3.** Can you define `CREATE TABLE (..., views counter, title text)` where `title` is not part of the primary key?

<details>
<summary>Suggested answer</summary>

No. Counter tables cannot mix counter columns with regular non-counter columns. Regular metadata should be stored in a separate table.
</details>

**Question 4.** Why can't a standalone counter guarantee that remaining seats never go negative?

<details>
<summary>Suggested answer</summary>

Counters allow negative deltas and do not provide a CAS condition like `IF current >= delta` on the counter. Two workers can also race and retries can cause double-counting. Use an appropriate allocation/LWT/ledger model.
</details>

**Question 5.** Does `LOCAL_QUORUM` make an increment operation exactly-once?

<details>
<summary>Suggested answer</summary>

No. Consistency level controls replica response requirements; it does not recognize resent event IDs or prevent duplicate processing.
</details>

**Question 6.** Does a sharded counter with `shard_no` in the clustering key instead of the partition key reduce hot partitions?

<details>
<summary>Suggested answer</summary>

It does not reduce hot partitions as intended, because all shards remain in **a single partition**. To distribute writes, shards must produce **distinct partition keys**.
</details>

**Question 7.** Why is `COUNTER BATCH` not a relational transaction across multiple operations?

<details>
<summary>Suggested answer</summary>

It groups counter updates per Cassandra rules, but does not provide general SQL CAS/idempotency/rollback, and especially does not handle external side effects.
</details>

**Question 8.** If you need total views for the last 24 hours, why is `USING TTL 86400` on a counter not a solution?

<details>
<summary>Suggested answer</summary>

Counters do not support TTL like regular columns. You need time-based buckets and to aggregate the buckets covering the desired range.
</details>

**Question 9.** If a metric needs to be audited and recomputed accurately from individual events, is a counter enough?

<details>
<summary>Suggested answer</summary>

No. Counters only retain cumulative totals, not the full list of events/IDs. You need an event ledger/log and an appropriate aggregation/reconciliation pipeline.
</details>

**Question 10.** Does `PreparedStatement` automatically protect counter updates against retries?

<details>
<summary>Suggested answer</summary>

No. A prepared statement binds parameters and reuses the query shape; a counter update remains a non-idempotent addition/subtraction.
</details>

**Question 11.** Why shouldn't you reset a counter by deleting and re-incrementing the same key?

<details>
<summary>Suggested answer</summary>

Counters have history/replica synchronization and caveats around deletes, replays, and repair; do not treat DELETE + UPDATE on the same key as a safe atomic reset. Choose a new generation/bucket and test retention/repair.
</details>

**Question 12.** A statistics API returns 0 when the counter row does not exist yet. Does that mean Cassandra has already stored a row with 0?

<details>
<summary>Suggested answer</summary>

Not necessarily. "No row = 0" may simply be an **application convention** when displaying metrics.
</details>

## 36. Production Counter Design Checklist

1. Is the **meaning of the count** clear: exact event count or approximate sum of deltas?
2. Are there requirements for **exactly-once, auditing, non-negativity, or hard quotas**? If so, a standalone counter may be unsuitable.
3. Does the counter table contain only **primary key and counter columns**, without mixing regular non-key columns?
4. Do all write paths use **delta updates**, never `save`/`SET absoluteValue`?
5. Are **event duplicate/retry semantics** defined and statements marked non-idempotent?
6. Are **unknown timeouts** distinguished from confirmed failures?
7. Is there an event source/ledger for reconciliation if high metric quality is required?
8. Are access controls/validation/rate limits enforced for tenant, metric, and delta?
9. Does the **partition key** support queries and avoid hot tenants/pages?
10. If sharded, is `shard_no` in the **partition key**, with N/generation clearly managed?
11. Is **read fan-out** controlled when aggregating shards/buckets?
12. Are **time windows**, timezones, and day/hour boundaries accounted for?
13. Is there a retention/reset plan using **buckets/generations**, avoiding misuse of DELETE/TTL?
14. Is `COUNTER BATCH` used within proper scope without mixing regular writes?
15. Does the consistency level match RF/DC, without being mistaken for CAS?
16. Have benchmarks been run with multiple writers, hot keys, p95/p99, and timeouts/retries?
17. Is drift against source events and recovery time monitored?
18. Is there handling for when a shard/replica is slow or unavailable?
19. Is there a policy for negative numbers and anomalous values?
20. Are **statistical counters** separated from **sources of truth for money/bookings/inventory**?

## 37. Key Takeaways

- **`counter` is a Cassandra column type for distributed delta additions/subtractions**, not a `bigint` updated via read-modify-write.
- **Correct syntax:** `UPDATE ... SET views = views + 1 WHERE ...`; `views = views - 1` is also supported. Never `INSERT`/`SET` an absolute value directly into a counter.
- **A counter table can have multiple counters**, but cannot contain regular non-counter columns outside the primary key.
- **Counter updates are not idempotent.** Timeouts/retries/duplicate events can increment/decrement multiple times; prepared statements and quorum do not prevent double-counting.
- **Counters do not support LWT/CAS or TTL like regular columns.** Do not use a counter alone to guarantee balances, hard quotas, or non-negativity.
- **Use counters for statistics** when small drift is acceptable or a ledger/reconciliation pipeline exists; use another model for critical invariants.
- **`COUNTER BATCH`** is for counter mutations, is not an SQL transaction, cannot mix with regular non-counter mutations, and does not guarantee exactly-once.
- **Time bucketing and partition-key sharding** help manage retention, hot partitions, and write throughput, at the trade-off of higher read fan-out/aggregation cost.
- **Spring Data Cassandra** assists with mapping/repositories/templates and using `CqlSession`, but does not alter Cassandra's counter semantics.
- **Good design starts from business questions, partitioning, and failure/retry policies**, not simply from switching a numeric type to `counter`.

### References

- [Apache Cassandra – CQL Data Types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html)
- [Apache Cassandra – CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – Distributed Architecture](https://cassandra.apache.org/doc/stable/cassandra/architecture/overview.html)
- [Apache Cassandra Java Driver – Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/)
- [Apache Cassandra Java Driver – Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Batches](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/batch/)
- [Apache Cassandra Java Driver – Idempotence](https://apache.github.io/cassandra-java-driver/4.18.0/core/idempotence/)
- [Spring Data for Apache Cassandra – Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
