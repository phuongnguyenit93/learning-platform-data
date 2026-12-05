# Choosing an Event Model for Aggregation When Duplicate Control Is Required

## 1. The Problem: If One Event Is Sent Twice, How Many Times Should the Counter Increment?

Suppose a **Spring Boot + Spring Data Cassandra** application records every time a customer places an order. An admin screen displays "successful orders today" per tenant.

The system receives a message:

```json
{
  "eventId": "22222222-2222-2222-2222-222222222222",
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "metricKey": "orders.completed",
  "occurredAt": "2026-11-25T09:15:00Z",
  "delta": 1
}
```

The consumer updates the counter and encounters a **request timeout**. The broker subsequently redelivers the same message. Two very different questions arise:

- **Cassandra counter:** executing `SET total = total + 1` twice can increment the total by **2**. Cassandra does not recognize two calls as the same business event.
- **Unique order count:** if both messages carry the same `eventId`, the application may want the total to increment by only **1**; this is a **deduplication and data modeling** problem, not a consistency option on an UPDATE statement.

This lesson belongs to the **Counters** chapter of the `SPRING_DATA_CASSANDRA` module, connecting entity mapping, repositories, `CassandraTemplate`, Java Driver/CQL, partition keys, consistency, paging, and performance in distributed data systems.

### Objectives

After this lesson, you will:

1. Know when Cassandra `counter` fits and when it fails the requirement "count each event only once".
2. Distinguish **duplicate messages**, **duplicate business events**, **retries**, and **concurrent updates**.
3. Design **stable event IDs**, an event table as an auditable source of data, and `IF NOT EXISTS` conditions when needed.
4. Understand why **writing a processed marker and then incrementing a counter** does not automatically form a transaction.
5. Choose among **direct counters**, **immutable recomputable events/contributions**, and **checkpointed aggregate snapshots + CAS**.
6. Write sample Java/CQL for each approach and analyze failure points on timeouts or process crashes.
7. Define practical "effectively-once" boundaries for **a single aggregation projection**, without confusing it with system-wide end-to-end exactly-once.
8. Design tests for duplicates, replays, ordering, multiple partitions, and high-throughput operations.

> **Principle:** If the business needs to count the **exact number of unique events**, do not choose `counter` just because it supports addition. Define the **source of truth**, **deduplication key**, **atomicity boundary**, and **recovery capability** first.

## 2. What Does a Cassandra Counter Actually Do?

Cassandra has a `counter` data type supporting addition/subtraction on a column by primary key:

```sql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.order_counts_by_tenant_day (
  tenant_id uuid,
  order_day date,
  shard int,
  total counter,
  PRIMARY KEY ((tenant_id, order_day, shard))
);
```

`RF=1` and DC `dc1` are strictly for running a **single-node lab**. In production, match replication factor, DCs, and repair/monitoring to your topology.

Increment example:

```sql
UPDATE learning.order_counts_by_tenant_day
SET total = total + 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_day = '2026-11-25'
  AND shard = 0;

SELECT total
FROM learning.order_counts_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_day = '2026-11-25'
  AND shard = 0;
```

To decrement, use a counter update with a subtraction:

```sql
UPDATE learning.order_counts_by_tenant_day
SET total = total - 1
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_day = '2026-11-25'
  AND shard = 0;
```

**A counter is not a regular `bigint`.** Counters use a specialized mechanism for distributed addition/subtraction, not a numeric column where you can arbitrarily `INSERT total=15` and `UPDATE total=16`.

### Key Restrictions

| Capability | Counter column | Regular `bigint` column |
| --- | --- | --- |
| Increment/decrement via CQL | `total = total + n` | Typically computed and written as a new value by app or using another model. |
| Assign an absolute value | **Never** use `SET total = 42` | `SET total = 42` is valid on regular columns. |
| Set TTL on the increment itself | **Cannot** use `USING TTL` on counter mutations. | Regular values can use TTL per CQL. |
| `INSERT IF NOT EXISTS` + version condition | Cannot use LWT on counter increments like regular writes. | Can design `IF NOT EXISTS` or `IF version = ?`. |
| Mixing with regular columns in the same table | Outside the primary key, counter tables prohibit mixing counter and non-counter data columns. | Can have multiple regular columns. |
| Retrying same statement after timeout | **Risks double-counting.** | Depending on statement and ID, can be designed for idempotency. |
| Concurrent writes across replicas | Uses dedicated counter mechanism. | Regular data resolves via write timestamp and/or LWT. |

### Why Are Counters Useful Yet Insufficient?

Counters fit **observation/increment counts acceptable as delivery-approximate**, or systems with external retry control accepting drift and reconciliation.

They **have no awareness of `eventId`** inside `SET total = total + 1`. Including `eventId` in an HTTP request body does not make a Cassandra counter reject a second increment. Calling the exact same UPDATE again is still another increment in counter terms.

**Changing CL from `LOCAL_ONE` to `LOCAL_QUORUM` does not create deduplication.** CL governs replica acknowledgment counts, not recognizing two messages sharing a business ID.

## 3. Four Kinds of Duplicates to Distinguish

In event pipelines, multiple sources cause miscounts:

| Kind | Example | Right Mental Model |
| --- | --- | --- |
| **Transport redelivery** | Broker redelivers the same record/offset because consumer didn't ACK. | Can checkpoint by source partition/offset **if processing is ordered**. |
| **Client retry** | HTTP client resends the same create request after a timeout. | Use a stable idempotency key/biz event ID and verify status. |
| **Business duplicate** | Same order emits two `ORDER_COMPLETED` events with **different IDs**. | Pick a business key like `orderId + transition`; `eventId` alone won't catch it. |
| **Concurrent projection** | Two consumers concurrently update the total from stale state. | Use partition ownership or CAS/versioning; avoid unconditional read-modify-write. |
| **Cross-table duplicate** | Ingest succeeds in table A, write to table B fails, then job replays. | Never assume dual-write is transactional; need reconciliation/outbox/replayable stream. |

**Define "the same event" first.** There are at least two ways:

1. **Message identity:** `(tenantId, eventId)`; an ID must never be reused for different content.
2. **Business identity:** `(tenantId, orderId, actionType, version)`, e.g., an order completing once at state version 5.

If a producer mints a **new `eventId` on every retry**, deduplicating by `eventId` is ineffective. Conversely, collapsing all `ORDER_COMPLETED` events for the same `orderId` when business rules allow re-completing at a new version accidentally drops valid events.

### Sample Event Contract

```json
{
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "eventId": "22222222-2222-2222-2222-222222222222",
  "businessKey": "order-123/completed/v5",
  "metricKey": "orders.completed",
  "occurredAt": "2026-11-25T09:15:00Z",
  "delta": 1,
  "schemaVersion": 1
}
```

Fix the semantics of `eventId`, `businessKey`, `delta`, `metricKey`, and event timestamp upfront. On retries, event-identifying fields **must never be regenerated arbitrarily**.

## 4. Three Aggregation Models and Selection Criteria

| Model | Source of Truth | Duplicate Protection | Cost/Trade-offs | When Suitable |
| --- | --- | --- | --- | --- |
| **A. Direct counter** | `counter` value being added/subtracted | None built-in; retries can double-count. | Simple writes, yet totals can drift and individual contributions are untraceable. | Metrics tolerating drift, with periodic reconciliation or increments controlled outside the DB. |
| **B. Store contributions by event ID** | **Each unique event = one immutable row** | `IF NOT EXISTS` on a stable key within dedup scope. | Storage/LWT overhead; totals need querying/recomputing/rollups rather than atomic single-number updates. | Auditing, billing/exact per-event counts, rebuildability, and reconciliation. |
| **C. Aggregate snapshot + source checkpoint + CAS** | **Ordered, replayable** event stream and per-shard aggregate state | Prevents **same-offset redeliveries** via `lastOffset` written alongside `total` and version condition. | LWT contention; depends on stable source offsets and strict in-order processing. | Near-real-time streaming projections with a durable partitioned log and clear recovery. |

**Models B and C can be combined**, yet combining them across tables/systems does not automatically yield exactly-once. You need a **replayable source of truth** and mechanisms preventing "marked processed without updating total".

```mermaid
flowchart TD
    A["Need to count a metric"] --> B{"Do duplicates corrupt business logic?"}
    B -->|"No / reconciliation acceptable"| C["Cassandra counter<br/>with monitoring/reconciliation"]
    B -->|"Yes"| D{"Need rebuildability & per-event audit?"}
    D -->|"Yes"| E["Event/contribution rows<br/>stable ID + LWT dedup"]
    D -->|"No or still need real-time"| F{"Ordered source log,<br/>replay & stable offsets?"}
    F -->|"Yes"| G["Projection snapshot<br/>offset + version CAS"]
    F -->|"No"| H["Design durable event source,<br/>recovery path & dedup first"]
    E --> I["Checkpointed rollup/materialization<br/>or rebuildable"]
    G --> I
```

## 5. Core Counter Issue: Retry After Timeout

Suppose:

```text
t0  Consumer receives event E
t1  UPDATE total = total + 1
t2  Some replicas apply increment
t3  Client gets WriteTimeout / disconnect
t4  Consumer does not ACK E to broker
t5  Broker redelivers E
t6  Consumer runs UPDATE total = total + 1 again
```

All three outcomes can occur:

1. First attempt **did not apply**; second applies -> total rises once.
2. First attempt **already applied**, only response was lost; second applies -> total rises **twice**.
3. Both fail or remain uncertain -> system must reconcile from the event source.

From the client's perspective at `t3`, **a timeout is an uncertain outcome**, never meaning "Cassandra rolled back" or "no replica wrote".

### Marking Idempotent Does Not Make Increments Safe

```java
// Wrong when used as a way to "fix" duplicate increments:
counterStatement.setIdempotent(true);
```

`setIdempotent(true)` merely tells the Java Driver that the statement is considered safe to retry per policy. It **does not** cause Cassandra to recognize and skip an already-applied increment. Blindly setting `idempotent(true)` on counter increments is dangerous.

### COUNTER BATCH Does Not Solve Dedup Either

```sql
BEGIN COUNTER BATCH
  UPDATE learning.order_counts_by_tenant_day
  SET total = total + 1
  WHERE tenant_id = 11111111-1111-1111-1111-111111111111
    AND order_day = '2026-11-25'
    AND shard = 0;
APPLY BATCH;
```

A valid counter batch does not mean "once per event". If the same batch is replayed after a timeout, each increment inside can still apply again. Never mix counter mutations and non-counter mutations in a batch pretending to create a transaction between "marker" and "counter".

## 6. Java Driver 4.x: Writing Counters with Risk Awareness

Below is a Java gateway illustrating counters **when the business accepts delivery-level semantics and maintains reconciliation**:

```java
package com.example.metrics.counter;

import java.time.LocalDate;
import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CounterGateway {

    private final CqlSession session;
    private final PreparedStatement increment;

    public CounterGateway(CqlSession session) {
        this.session = session;
        this.increment = session.prepare(
            "UPDATE learning.order_counts_by_tenant_day " +
            "SET total = total + ? " +
            "WHERE tenant_id = ? AND order_day = ? AND shard = ?"
        );
    }

    public void add(
            UUID tenantId, LocalDate day, int shard, long delta) {

        if (tenantId == null || day == null || shard < 0
                || delta == 0L) {
            throw new IllegalArgumentException(
                "Partition key and delta must be valid"
            );
        }

        session.execute(
            increment.bind(delta, tenantId, day, shard)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
                .setTimeout(Duration.ofSeconds(3))
                .setIdempotent(false)
        );
    }
}
```

Notes:

- The first `?` is the `delta` value matching the CQL counter type; primary key follows.
- `setIdempotent(false)` communicates intent accurately to driver policies, **not** blocking resends across HTTP/broker layers. The application must manage retries outside the driver.
- `LOCAL_QUORUM` is an illustrative policy. Lab RF=1 still has only one replica in the local DC.
- The update contains no `eventId`, because a counter table does not track processed events. If strict duplicate protection is needed, pick Model B or C.
- Never call `repository.save()` with a `counter` entity as if `total` were an assignable `bigint`.

**Test the most important question:** if the gateway reports a timeout yet the operation applied, will calling it again increment further? With counters, the answer can be **yes**.

## 7. Event Model: A Stable Event ID as Source of Truth

When duplicate control is mandatory, the first step is persisting **immutable event details** under a strong identifier.

### 7.1. Dedup Key Must Define the Right Scope

If business rules scope event ID uniqueness **per tenant**, the lookup-by-ID table can use:

```sql
CREATE TABLE IF NOT EXISTS learning.event_by_tenant_id (
    tenant_id uuid,
    event_id uuid,
    business_key text,
    metric_key text,
    occurred_at timestamp,
    event_day date,
    delta int,
    payload_hash text,
    PRIMARY KEY ((tenant_id, event_id))
);
```

Both `(tenant_id,event_id)` form a composite partition key. This table serves queries **knowing the exact event ID**, not scanning all events by day.

Benefits of keying by ID:

- Two deliveries with the **same tenant/event ID** hit the **same row**.
- You can look up the event by ID to distinguish valid duplicates from payload conflicts.
- Prevents two messages with the same ID but differing `occurred_at` or bucket dates from silently becoming two distinct keys.

**Trade-off:** a lookup-by-ID table does not efficiently support "all events for tenant on day X". Cassandra designs **around query patterns**, so daily timelines/aggregations need separate projections/buckets with explicitly designed sync and recovery.

### 7.2. Conditional Insert with IF NOT EXISTS

```sql
INSERT INTO learning.event_by_tenant_id (
    tenant_id, event_id, business_key,
    metric_key, occurred_at, event_day, delta, payload_hash
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    'order-123/completed/v5',
    'orders.completed',
    '2026-11-25T09:15:00Z',
    '2026-11-25',
    1,
    'sha256:example-canonical-hash'
) IF NOT EXISTS;
```

This is a **lightweight transaction (LWT)**. The CQL result includes `[applied]`:

- `true`: the row did not exist when the condition was coordinated and the statement applied.
- `false`: the key already existed, so **no new row was inserted**.
- Timeout/connection error: **uncertain** from the error alone whether the mutation applied.

`[applied]=false` **is not enough** to conclude it is a benign duplicate. If the same `eventId` arrives with a different `businessKey`, `delta`, or canonical content, the application must raise an **ID collision/payload conflict**, not merge two distinct events.

### 7.3. Computing `payload_hash` Properly

Compute the hash from a **canonical representation** of fields governing identity and immutable content:

```text
canonical content:
tenantId | eventId | businessKey | metricKey |
occurredAt canonical UTC millis | delta | schemaVersion

payloadHash = SHA-256(canonical UTF-8 bytes)
```

Never hash arbitrary JSON key orders, whitespace, or timezone-varying timestamps if representations can vary across retries. For numeric fields, fix types/scales and distinguish null from missing.

Hashing is an **integrity comparison tool**, not a replacement for authentication, authorization, or protection against attackers fabricating new payloads. When events contain PII, avoid logging raw payloads or retaining data beyond policy.

## 8. Spring Data Cassandra: Entity/Repository Reading by Event ID

Using table `event_by_tenant_id` from above.

### 8.1. Entity with Composite Partition Key

```java
package com.example.metrics.event;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("event_by_tenant_id")
public class EventRecord {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID eventId;

    @Column("business_key")
    private String businessKey;

    @Column("metric_key")
    private String metricKey;

    @Column("occurred_at")
    private Instant occurredAt;

    @Column("event_day")
    private LocalDate eventDay;

    private Integer delta;

    @Column("payload_hash")
    private String payloadHash;

    protected EventRecord() {
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getEventId() { return eventId; }
    public String getBusinessKey() { return businessKey; }
    public String getMetricKey() { return metricKey; }
    public Instant getOccurredAt() { return occurredAt; }
    public LocalDate getEventDay() { return eventDay; }
    public Integer getDelta() { return delta; }
    public String getPayloadHash() { return payloadHash; }

    // Add factory/constructor, validation, and immutable update policy.
}
```

### 8.2. Repository Querying by Full Key

```java
package com.example.metrics.event;

import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRecordRepository
        extends CassandraRepository<EventRecord, MapId> {

    @Query(
        "SELECT tenant_id, event_id, business_key, metric_key, " +
        "occurred_at, event_day, delta, payload_hash " +
        "FROM event_by_tenant_id " +
        "WHERE tenant_id = ?0 AND event_id = ?1"
    )
    Optional<EventRecord> findEvent(
        UUID tenantId, UUID eventId
    );
}
```

`MapId` represents composite IDs per Spring Data metadata for entities declaring primary key columns directly. Production systems may also use `@PrimaryKeyClass` with a dedicated ID type.

**Important warning:** standard `repository.save(event)` does not automatically gain `INSERT ... IF NOT EXISTS` semantics merely because the entity has a primary key. To deduplicate via **conditional insert**, use a conditional insert API with an explicit contract or prepared CQL LWT and check `[applied]`.

### 8.3. Java Driver Checking Dedup Results

`EventCommand` is an immutable DTO carrying registration details:

```java
package com.example.metrics.event;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record EventCommand(
    UUID tenantId,
    UUID eventId,
    String businessKey,
    String metricKey,
    Instant occurredAt,
    LocalDate eventDay,
    int delta,
    String payloadHash
) {
}
```

`eventDay` and `payloadHash` must be normalized consistently at the ingest boundary; a retry must never alter immutable fields of the same `eventId`.

```java
package com.example.metrics.event;

import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class EventRegistrationGateway {

    private final CqlSession session;
    private final PreparedStatement createIfAbsent;

    public EventRegistrationGateway(CqlSession session) {
        this.session = session;
        this.createIfAbsent = session.prepare(
            "INSERT INTO learning.event_by_tenant_id " +
            "(tenant_id, event_id, business_key, metric_key, " +
            "occurred_at, event_day, delta, payload_hash) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS"
        );
    }

    public boolean createIfAbsent(EventCommand event) {
        Row result = session.execute(
            createIfAbsent.bind(
                event.tenantId(), event.eventId(),
                event.businessKey(), event.metricKey(),
                event.occurredAt(), event.eventDay(),
                event.delta(), event.payloadHash()
            )
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL)
        ).one();

        if (result == null) {
            throw new IllegalStateException(
                "Did not receive LWT result"
            );
        }

        return result.getBoolean("[applied]");
    }
}
```

This code uses the `EventCommand` record above. In a real project, add validation for required fields, normalize `eventDay` and `payloadHash`, authorize tenant write access, handle LWT timeouts, and control retries. The gateway only illustrates **unique event persistence**, not incrementing the metric yet.

When `false`, read back `EventRecord` by key and compare `payloadHash`/business identity. **Never automatically ignore every `false` as a valid duplicate.**

## 9. Big Trap: Creating an IF NOT EXISTS Marker Then Incrementing a Counter

Code that looks reasonable yet **does not guarantee "each event counted exactly once"**:

```java
// ANTI-PATTERN if an exact total is required:
if (eventGateway.createIfAbsent(event)) {
    counterGateway.add(
        event.tenantId(), event.eventDay(), 0, event.delta());
}
```

Failure point:

```mermaid
sequenceDiagram
    participant Broker as Broker
    participant Consumer as Consumer
    participant Events as Event table IF NOT EXISTS
    participant Counter as Counter table

    Broker->>Consumer: E (attempt 1)
    Consumer->>Events: INSERT E IF NOT EXISTS
    Events-->>Consumer: [applied]=true
    Note over Consumer: Crash before incrementing counter
    Broker->>Consumer: E (redelivered)
    Consumer->>Events: INSERT E IF NOT EXISTS
    Events-->>Consumer: [applied]=false
    Note over Consumer: Skips duplicate
    Note over Counter: Counter never incremented for E
```

Reversing the order to **increment counter first and write marker second** risks **double-incrementing** after a crash in between and replay. No ordering of two separate statements across two partitions/tables creates all-or-nothing atomicity.

**LOGGED BATCH is not a multi-partition SQL transaction**, and counter mutations cannot be mixed with non-counter mutations in a batch. Never use `BEGIN BATCH` as a shortcut to guarantee dedup + counter atomicity.

### Takeaways from the Failure Window

To guarantee the final total is accurate, use at least one of these approaches:

- Persist **unique contributions as the source of truth**, then compute/rebuild rollups from them.
- Maintain a **durable replayable event stream**, and write **total + checkpoint** via a single CAS operation on the same row/partition.
- Use a streaming/transaction platform with an appropriate exactly-once contract, while verifying the boundary where data lands in Cassandra.
- Design a narrow atomic boundary combining marker+state in one partition if Cassandra supports the model cleanly, proving it with CQL/integration tests—never assuming arbitrary tables/partitions share a single transaction.

## 10. Model B: Each Contribution Has an Event ID, Totals Are Recomputable

When the top priority is **never double-counting during aggregation**, instead of mutating a running count at ingest time, store **one row representing each accepted contribution**.

### 10.1. Schema for Reading by Metric and Bucket

```sql
CREATE TABLE IF NOT EXISTS learning.metric_contributions_by_day (
    tenant_id uuid,
    metric_key text,
    event_day date,
    shard int,
    event_id uuid,
    occurred_at timestamp,
    delta int,
    PRIMARY KEY (
      (tenant_id, metric_key, event_day, shard),
      event_id
    )
);
```

This schema serves the query "fetch contributions for a metric on a day/shard", with:

- Composite partition key `(tenant_id, metric_key, event_day, shard)`.
- Clustering key `event_id` ensuring **one row per ID within the shard**.
- `delta` as `+1`/`-1` or a business-defined quantity.
- `occurred_at` as an informational column, not defining time ordering in this schema.

**Dedup scope limit:** this key only prevents duplicates when an event always routes to the **same metric/day/shard**. If the same `eventId` can hit another bucket/shard on retry, two rows can be stored. You need stable canonical routing or a unique `(tenant_id,event_id)` registry at ingress with proper recovery.

### 10.2. Shards Must Be Computed Deterministically

```java
// Distribution idea; do not use process-dependent random hashCode().
int shard = Math.floorMod(stableHash(eventId), shardCount);
```

`stableHash` must be a **well-defined hash algorithm deterministic across instances, languages, and versions**; `shardCount` is part of the data model version. Changing shard count between replays of the same event can route an ID to a different partition.

A simple approach hashes UUID bytes with a fixed algorithm covered by test vectors. Never rely on caches, current node, or round-robin to pick shards for events requiring deduplication.

### 10.3. Writing a Contribution Conditionally

```sql
INSERT INTO learning.metric_contributions_by_day (
    tenant_id, metric_key, event_day, shard,
    event_id, occurred_at, delta
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'orders.completed',
    '2026-11-25',
    2,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25T09:15:00Z',
    1
) IF NOT EXISTS;
```

If `[applied]=true`, a new contribution was recorded. If `false`, **do not increment any count**; look up the existing row and confirm it is the same event.

Consider the cost of **per-event LWT**; that is the trade-off for maintaining a deduplicated event set directly in Cassandra.

### 10.4. Totals Are Defined Over Contributions, Not Call Counts

```text
Total(metric, day) = SUM(delta) of
  valid, unique contribution rows
  across shards belonging to metric/day.
```

If contributions are absolute events with `delta=1`, the total is the count of valid contribution rows. If cancellations/offsets exist, `delta=-1` can represent business reversals, provided conflicting versions are not written under the same ID and cancellation/reversal rules are explicit.

**Never run `SELECT COUNT(*)` over a huge partition on every HTTP request** as a counter replacement: in Cassandra, counting many rows requires heavy scanning/reads. Design **asynchronous rollups, per-bucket rebuilds**, or time-bounded caching paired with documented staleness SLAs.

### 10.5. If Querying Events by Time Is Needed

A table using `event_id` as its clustering key is not optimized for `occurred_at` range queries. When an API needs a timeline, create a companion table:

```sql
CREATE TABLE IF NOT EXISTS learning.events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    metric_key text,
    delta int,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

This is a **separate read model**. When writing both tables, include replay/reconciliation if one write fails; Cassandra does not automatically provide cross-partition atomicity/isolation.

## 11. Why Doesn't an Event Table Automatically Yield Exact Real-Time Aggregates?

Suppose `metric_contributions_by_day` deduplicates successfully. The application wants to update:

```sql
CREATE TABLE IF NOT EXISTS learning.metric_totals_by_day (
    tenant_id uuid,
    metric_key text,
    event_day date,
    shard int,
    total bigint,
    PRIMARY KEY ((tenant_id, metric_key, event_day, shard))
);
```

A read-then-write:

```text
oldTotal = SELECT total
newTotal = oldTotal + delta
UPDATE total = newTotal
```

still suffers **lost updates when two workers run concurrently**:

```text
A reads total = 10
B reads total = 10
A writes total = 11
B writes total = 11
=> Actually two new events, yet total stays 11 instead of 12
```

Swapping `bigint` for a counter removes read-write lost updates, yet **reintroduces double-increment risks on retry**. Using `IF version = ?` to CAS the total without recording processed progress still lets a replayed event add twice.

Therefore, **both layers are needed**:

1. **Contribution identity / deduplication**.
2. **Recoverable aggregation and checkpoint updates**.

An immutable contribution table lets you **rebuild exact totals** over valid rows; that may be a sufficient contract for end-of-day reports. For low-latency real-time totals, design an auditable, replayable pipeline.

## 12. Model C: Offset-Based Aggregation with Checkpointing and CAS

When a **durable ordered event log** already exists (such as a broker with stable partitions/offsets), an option is storing **both the total and the last applied offset in the same Cassandra row**, updating both atomically with LWT/CAS.

### 12.1. Critical Prerequisites

This model prevents **redeliveries of the same record/offset** if:

1. Each record has a `(sourcePartition, sourceOffset)` pair that remains stable across replays.
2. Records within the **same source partition** are processed **in strict order**; never process offset 105 before 104 and mark 104 done.
3. State stores `lastOffset` corresponding to **exactly one ordered source/partition**.
4. Each event has immutable semantics (`delta`, `metricKey`, bucket, etc.).
5. Replayed records for an aggregation shard map to the exact same state key.
6. If a business producer can emit **the same `eventId` at two different offsets**, offset checkpointing **does not deduplicate `eventId`**. An upstream business dedup layer or committed canonical event source is needed.
7. Policies exist for partition count changes, resharding, schema evolution, and source retention.

**Do not confuse "an offset applies only once" with "a business event ID applies only once".** Those are two distinct promises.

### 12.2. Schema for a Per-Source-Partition Snapshot

```sql
CREATE TABLE IF NOT EXISTS learning.metric_progress_by_day_source (
    tenant_id uuid,
    metric_key text,
    event_day date,
    source_partition int,
    applied_total bigint,
    last_offset bigint,
    version bigint,
    PRIMARY KEY (
        (tenant_id, metric_key, event_day, source_partition)
    )
);
```

Here `applied_total` is a **regular `bigint`**, not a Cassandra `counter`. Reason: we must write a **new absolute value** together with the checkpoint and version in one conditional mutation.

Each `source_partition` holds its own state. A service computing the metric/day total fetches active shard states and sums them in the application (with bounded shard counts), or builds higher-level rollups with their own idempotency.

### 12.3. One-Time State Initialization with LWT

```sql
INSERT INTO learning.metric_progress_by_day_source (
    tenant_id, metric_key, event_day, source_partition,
    applied_total, last_offset, version
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'orders.completed', '2026-11-25', 3,
    0, -1, 0
) IF NOT EXISTS;
```

`last_offset=-1` is merely an initial sentinel; actual log offsets may start elsewhere. Do not rely on negative sentinels if your source uses different offset rules. If initialization times out, re-read state rather than overwriting with an unconditional `INSERT`.

### 12.4. Computing New Total and Writing Offset Together via CAS

Suppose current state is:

```text
applied_total = 41
last_offset   = 120
version       = 9
```

The consumer receives a record on the same source partition at offset 121, `delta=1`:

```sql
UPDATE learning.metric_progress_by_day_source
SET applied_total = 42,
    last_offset = 121,
    version = 10
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND metric_key = 'orders.completed'
  AND event_day = '2026-11-25'
  AND source_partition = 3
IF version = 9;
```

If `[applied]=true`, `applied_total`, `last_offset`, and `version` for that row are written **in the same conditional mutation**.

If the consumer crashes **after CAS but before ACKing the broker**, record 121 may be redelivered. Reading state shows `last_offset >= 121`, so the consumer recognizes **that offset already applied** and skips re-adding.

If the consumer crashes **before CAS**, state still holds offset 120; record 121 is replayed and retried.

If CAS returns `false` because another worker bumped the version, the consumer must **re-read state** and decide based on `lastOffset`. Never blindly take total 41, add again, and retry.

### 12.5. In-Order Processing Requirement

If offsets 121, 122, and 123 belong to the same source partition yet are received/applied out of order, writing `last_offset=123` before 121 and 122 causes the system to **skip** the two earlier events.

Therefore, workers must guarantee:

- Within each source partition, process **sequentially** or use a strict reorder/commit-watermark protocol.
- Never ACK/advance checkpoints past an unapplied event.
- When shard/partition ownership shifts, the new worker reads state/cursor before processing.
- Never compare an offset from source partition A against partition B's offset.
- When one source record projects to multiple metrics, each projection state tracks its own checkpoint/resume ability.

A consumer can process **multiple source partitions in parallel** to boost throughput, provided ordering is preserved within each partition.

## 13. Java Driver: Conditional Update for Total and Checkpoint

### 13.1. DTO with Source Offset

```java
package com.example.metrics.projection;

import java.time.LocalDate;
import java.util.UUID;

public record MetricEvent(
    UUID tenantId,
    String metricKey,
    LocalDate eventDay,
    int sourcePartition,
    long sourceOffset,
    UUID eventId,
    long delta
) {
}
```

`eventId` is retained in the event for auditing/reconciliation, though **replay gating in this example relies on source offset**, not ID comparison. If an event ID appears at two distinct offsets, the service needs a separate business dedup policy.

### 13.2. Gateway with CAS and Bounded Retries

```java
package com.example.metrics.projection;

import java.time.Duration;
import java.util.Objects;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class MetricProjectionGateway {

    private final CqlSession session;
    private final PreparedStatement init;
    private final PreparedStatement read;
    private final PreparedStatement cas;

    public MetricProjectionGateway(CqlSession session) {
        this.session = session;

        this.init = session.prepare(
            "INSERT INTO learning.metric_progress_by_day_source " +
            "(tenant_id, metric_key, event_day, source_partition, " +
            "applied_total, last_offset, version) " +
            "VALUES (?, ?, ?, ?, 0, -1, 0) IF NOT EXISTS"
        );

        this.read = session.prepare(
            "SELECT applied_total, last_offset, version " +
            "FROM learning.metric_progress_by_day_source " +
            "WHERE tenant_id = ? AND metric_key = ? " +
            "AND event_day = ? AND source_partition = ?"
        );

        this.cas = session.prepare(
            "UPDATE learning.metric_progress_by_day_source " +
            "SET applied_total = ?, last_offset = ?, version = ? " +
            "WHERE tenant_id = ? AND metric_key = ? " +
            "AND event_day = ? AND source_partition = ? " +
            "IF version = ?"
        );
    }

    public boolean apply(MetricEvent event) {
        Objects.requireNonNull(event, "event");
        if (event.tenantId() == null
                || event.metricKey() == null
                || event.metricKey().isBlank()
                || event.eventDay() == null
                || event.eventId() == null
                || event.sourcePartition() < 0
                || event.sourceOffset() < 0) {
            throw new IllegalArgumentException("Invalid event");
        }

        // Idempotent create-if-absent for state.
        session.execute(
            init.bind(
                event.tenantId(), event.metricKey(),
                event.eventDay(), event.sourcePartition()
            )
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
            .setTimeout(Duration.ofSeconds(3))
        );

        for (int attempt = 0; attempt < 4; attempt++) {
            Row current = session.execute(
                read.bind(
                    event.tenantId(), event.metricKey(),
                    event.eventDay(), event.sourcePartition()
                )
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            ).one();

            if (current == null) {
                throw new IllegalStateException(
                    "State not ready after initialization"
                );
            }

            long lastOffset = current.getLong("last_offset");
            if (event.sourceOffset() <= lastOffset) {
                // Already processed this offset; requires in-order processing.
                return false;
            }

            long nextTotal = Math.addExact(
                current.getLong("applied_total"), event.delta()
            );
            long nextVersion = Math.addExact(
                current.getLong("version"), 1L
            );

            Row applied = session.execute(
                cas.bind(
                    nextTotal, event.sourceOffset(), nextVersion,
                    event.tenantId(), event.metricKey(),
                    event.eventDay(), event.sourcePartition(),
                    current.getLong("version")
                )
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL)
                .setTimeout(Duration.ofSeconds(3))
            ).one();

            if (applied != null
                    && applied.getBoolean("[applied]")) {
                return true;
            }

            // CAS conflict: re-read and check offset to avoid adding twice.
        }

        throw new IllegalStateException(
            "Too many CAS conflicts; bounded backoff/retry required"
        );
    }
}
```

**Exact scope of this example:**

- It is a **projection mechanism pattern**, not a system-wide exactly-once solution.
- It assumes **in-order source partition processing** and stable mapping from event to state.
- It **prevents same-offset replays**; it does not prevent the same `eventId` appearing at a different offset.
- Running LWT `init` on every call is expensive. Production should **pre-initialize state per bucket/shard** or cache verifiable initialization state rather than starting every event with a Paxos round.
- On CAS conflict, the code re-reads state without backoff; production needs backoff/jitter, total deadline bounds, and metrics.
- **LWT timeouts can be unknown outcomes**: if `session.execute(...)` throws a timeout, never conclude the mutation failed. Callers need recovery/readback/replay by offset; never swallow exceptions and blindly add again.
- The `4` attempt cap is illustrative; if a row is too hot, shard or change the model rather than merely raising attempts.
- `Math.addExact` detects `bigint` overflow; still validate `delta` per business rules.
- In multi-DC clusters, evaluate `LOCAL_SERIAL`/`SERIAL` and read/write CLs for required quorum intersection and semantics.

### 13.3. Never Commit the Source Before CAS Succeeds

Conceptually sound order:

```text
receive record(offset)
  -> map metric/bucket/shard
  -> apply CAS(total, last_offset)
  -> only if succeeded or offset already applied: advance source
  -> if uncertain timeout: readback/replay per source mechanism
```

If the broker ACKs/commits offsets **before** Cassandra state updates, a process crash drops events from the aggregate.

When the broker and Cassandra are separate systems, **there is no automatic shared transaction**. `last_offset` in Cassandra supports recovery after redeliveries, yet you must still design broker retention/rebalancing, partition ownership, and replayability.

## 14. Limitation of Offset CAS: Duplicate eventId at Different Offsets

Suppose a producer sends:

```text
offset 100 -> eventId X, delta +1
offset 101 -> eventId X, delta +1  (business duplicate)
```

The gateway in section 13 sees **two new offsets**, so it can add **twice**. CAS protects the projection against **redelivering one source record**, not against business duplicates that exist as **two distinct records in the log**.

To guarantee each `eventId` contributes only once, add a **recoverable deduplication layer**:

1. **Canonicalized input source:** producer/ingest builds a canonical log emitting each business event once, with durable dedup and tested recovery.
2. **Immutable contributions by ID:** store each event in a stably keyed row via conditional insert, then roll up from the **contribution set** per period/contract.
3. **Stream processing with durable dedup state:** state store/changelog with appropriate transactional policies, pushing idempotent projections to Cassandra.
4. **A narrow atomic boundary:** if merging marker+aggregate inside one partition using conditional operations, verify CQL validity, throughput, partition size, and real recovery.

**Never arbitrarily combine `INSERT event IF NOT EXISTS` followed by `apply offset CAS` as one transaction.** If the process crashes after inserting the event but before CAS, replay sees the event already exists and skipping loses a contribution.

### How to State Guarantees Accurately

Instead of promising "system-wide exactly once", state:

> "The projection avoids double-counting the same source offset on record replay, provided source partitions are processed in order, CAS checkpoints are persisted durably, and records remain replayable; eliminating duplicate business event IDs across offsets is enforced by a separate dedup layer."

That is a **verifiable contract** that does not hide boundaries needing engineering attention.

## 15. Computing Totals Across Multiple Shards Without Full-Cluster Scans

Both direct counters and progress snapshots can be **sharded** to relieve hot partitions.

### 15.1. Counter Source

Example: a daily metric has 4 shards `0,1,2,3`. The service reads the four known partitions:

```sql
SELECT total
FROM learning.order_counts_by_tenant_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_day = '2026-11-25'
  AND shard = 0;
```

Repeat for `shard = 1, 2, 3` and sum in the service. Never assume Cassandra provides efficient `ORDER BY` or `SUM` across **arbitrary partitions** without an appropriate query model.

### 15.2. Progress Snapshot

Similarly, for `metric_progress_by_day_source`, query by **full partition key**:

```sql
SELECT applied_total, last_offset, version
FROM learning.metric_progress_by_day_source
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND metric_key = 'orders.completed'
  AND event_day = '2026-11-25'
  AND source_partition = 3;
```

The final total sums the source partitions belonging to that metric/day across the **known list of active source partitions**. If one shard is lagging or unreachable, the API must apply a **partial/lagging result** policy rather than returning an incomplete sum claiming 100% accuracy.

### 15.3. More Shards Increase Read Cost

| Shard Count | Positive | Trade-off |
| --- | --- | --- |
| 1 | Fast total read; few requests. | Hot partition; writers contend on same state/CAS. |
| 4 | Splits write load and contention. | Must read and sum multiple partitions. |
| 32 or more | Can cool down each shard. | Higher read fan-out, overhead, and complexity; shard count versioning needed. |

Pick shard counts from **actual traffic**, not fixed textbook numbers. If shard counts change mid-day, define how readers handle both old and new shard schemes or run reconciled migrations.

## 16. Consistency, LWT, and Limits of "Correct After Write"

### 16.1. RF and CL Do Not Fix Double-Counting

In an RF=3 DC:

- `LOCAL_ONE` typically needs one replica response.
- `LOCAL_QUORUM` typically needs two responses.
- LWT also uses **serial consistency** for consensus rounds.

Choosing `LOCAL_QUORUM` helps reason about read/write state via quorum under proper conditions, yet:

- Does not know which event IDs were counted in a counter.
- Does not make retried counter increments idempotent.
- Does not make dual writes across two tables transactional.
- Does not guarantee a consistent snapshot when sequentially reading multiple shards.
- Does not fix a source broker emitting duplicate business IDs.

Reading totals from **multiple partitions** across distinct moments can observe shards updated to different points. If reports require a sharp cut-off, use watermarks, cutoff offsets, or closing workflows.

### 16.2. LWT Carries Cost

`INSERT IF NOT EXISTS` and `UPDATE ... IF version = ?` add coordination rounds. Under tens of thousands of events/sec:

- LWT on a single total row creates contention.
- Repeatedly hitting the ID registry for duplicates elevates read/write latency.
- Excessive shards inflate aggregation and operational costs.
- LWT timeouts require different handling from `[applied]=false`.
- Monitor CAS conflict rates, p95/p99 latency, in-flight requests, retries, and data lag.

**Correctness and scalability are two distinct problems.** A schema that stays accurate in a 10-event lab may fail at high throughput; load-test with realistic RF/DC and key distributions.

### 16.3. "Exactly Once" Must Be Scoped

Commonly confused phrases:

| Statement | Exact Scope |
| --- | --- |
| "Counters increment atomically" | One counter mutation runs via Cassandra's counter mechanism; no business ID dedup. |
| "LWT IF NOT EXISTS" | An event with the **same primary key** cannot be inserted twice if condition fails. |
| "Checkpoint offset + CAS" | One source record/offset does not re-increment the projection on replay when ordering/state assumptions hold. |
| "Count unique events" | Requires business identity and a canonical event/contribution source; not just offsets. |
| "End-to-end exactly once" | Must verify every boundary: producer, broker, consumer, Cassandra, read model, HTTP, and recovery; never infer from a single CQL query. |

## 17. TTL, Tombstones, and Dedup Lifecycle

Counters and events have different retention policies.

### 17.1. Do Not Apply TTL to Counter Increments

Counter columns do not support `USING TTL` like regular columns. To "count daily and expire after 90 days", put a **time bucket** in the partition key and retire/delete partitions/counters per policy (rather than setting TTL on counter columns).

### 17.2. Expired Event Markers Open the Door to Duplicates

If `event_by_tenant_id` or `metric_contributions_by_day` has a 7-day TTL, yet the broker can replay old events after 30 days, the dedup marker has vanished. An old event looks **brand new** and is accepted again.

Enforce this relationship:

```text
Retention of identity/dedup state
    >= maximum replay window + recovery/reconciliation window
       (plus operational headroom)
```

Yet retaining markers very long increases storage, partition counts, and tombstones. This is a **business retention decision**, not merely a TTL parameter.

### 17.3. TTL Does Not Reclaim Disk Immediately

Expired TTL values stop being live data, yet tombstones and SSTable bytes remain until compaction/purge conditions are met. `gc_grace_seconds`, repair, and replica health affect safe tombstone purging; never set grace to 0 just to "free disk faster".

If a contribution store serves as the **source of truth for rebuilding totals**, expiring events/markers before closing books or before reconciliation deadlines breaks rebuild accuracy.

### 17.4. Consider Privacy-Driven Deletions

Event IDs, tenant identifiers, and payloads can be sensitive. TTL does not automatically purge all backups/snapshots/logs, requiring cross-system privacy/retention policies. Payload hashes used for dedup must also comply with data governance and access controls.

## 18. Paging and Reading Event Data for Rebuilds

When recomputing totals from **contribution rows**, process large row counts with bounded memory.

### 18.1. Queries Must Target Exact Partitions

```sql
SELECT event_id, occurred_at, delta
FROM learning.metric_contributions_by_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND metric_key = 'orders.completed'
  AND event_day = '2026-11-25'
  AND shard = 2;
```

The query specifies the full partition key, fitting the schema. Still, if a shard holds millions of events, **never** materialize all rows into a single in-memory `List`.

### 18.2. Driver Paging State and Memory Bounds

The Java Driver provides fetch page size and paging state; Spring Data Cassandra supports paging via `Slice`/`CassandraPageRequest` on compatible repository methods.

- `pageSize(100)` controls fetch chunk size, not capping total query results at 100 rows.
- `LIMIT 100` caps a single query's output, not creating a full-bucket scan plan.
- Paging state is an opaque token bound to statement/values; never turn it into SQL offset/page numbers.
- For long rebuilds, keep source checkpoints/cursors or keyset pagination over clustering keys, plus a strategy for concurrent inserts/deletes during scans.
- Never promise an immutable multi-page snapshot merely because CL is quorum.

### 18.3. Why Partition into Bounded Buckets/Shards?

An oversized partition causes read amplification, tombstone scanning, and high memory/latency—especially with heavy TTL usage. Under high event volume, choose hourly/daily buckets and controlled shards around **queries**. Each shard shrinks partition size at the cost of higher aggregation fan-out.

For quarterly reports spanning billions of events, never run `SELECT COUNT(*)` per request; build **checkpointed, rebuildable rollups** or a suitable analytics pipeline.

## 19. Failure Matrix: What Happens at Each Crash Point?

Compare three paths: direct counters, decoupled marker + counter, and offset CAS. Use this matrix for design reviews.

| Failure Point | Direct Counter | Marker IF NOT EXISTS then Counter | Offset + Total in Same CAS |
| --- | --- | --- | --- |
| Crash before sending write | Broker replay retries normally. | Neither marker nor total written; replayable. | State unchanged; offset replayable. |
| Timeout during write | Unknown; retry may double-count. | Marker or counter uncertain; needs reconciliation. | Unknown; re-read state/offset then replay per policy. |
| Crash after marker, before increment | N/A. | **Lost contribution** if replay sees marker and skips. | No such window inside one CAS state. |
| Crash after increment, before marker | N/A. | **Double-count risk** if order is reversed. | No such window inside one CAS state. |
| Crash after CAS, before broker ACK | N/A. | Depends on position between two mutations. | Replay of same offset is **skipped** once state is re-read properly. |
| Same event ID at new offset | Counter increments again. | Blocked by marker if retention/identity hold, yet total update gap remains. | **Still increments**; requires separate ID dedup. |
| Two workers updating concurrently | Increments use counter mechanics, no dedup. | Two marker CAS calls decide a winner, yet checkpoint isn't atomic with total. | CAS version prevents stale overwrites; handle contention and ordering. |
| Replica/cluster temporarily unavailable | Timeout/unavailable; status uncertain. | Either step may fail independently. | CAS/readback may time out; halt/recover cleanly. |

**The choice depends on the accuracy bar.** If the business requires auditable money/order counts, choose a model with **unique source events and reconciliation/rebuilds**. Direct counters alone rarely prove per-event accuracy.

## 20. System Observability and Reconciliation Strategy

### 20.1. Metrics to Track

| Metric | Why It Matters |
| --- | --- |
| `received_events_total` | Messages received, **not** unique business events. |
| `new_unique_events_total` | Conditional inserts applied, or identities successfully canonicalized. |
| `duplicate_event_ids_total` | Duplicate rate by stable ID. |
| `duplicate_payload_conflicts_total` | Same ID with differing payload; data quality error. |
| `projection_applied_total` | Source offsets/records projected successfully. |
| `projection_skipped_offset_total` | Replays skipped via checkpoint; distinct from business duplicates. |
| `projection_lag_seconds` | Latency from event occurrence to current aggregate. |
| `cas_conflicts_total` | Contention/LWT conflicts on state. |
| `counter_unknown_outcomes_total` | Timed-out increments where application is unknown. |
| `reconciliation_difference` | Gap between materialized total and total recomputed from source of truth. |
| `p95/p99_write_latency` | Evaluates LWT/COUNTER cost and cluster load. |
| `partition_bytes/tombstones` | Detects hot/large partitions and TTL-heavy reads. |

Never log raw payloads, user IDs, or sensitive business data without policy approval; use correlation IDs, purpose-scoped hashing, and compliant log retention.

### 20.2. Reconciliation Is a Design Requirement, Not Firefighting

A reconciliation job can:

1. Pick a **closed** bucket per business watermark.
2. Read the canonical contribution set still within retention.
3. Recompute shard sums in memory/streaming using overflow-checked addition.
4. Compare against materialized totals.
5. Record audit findings, flag lag, and diagnose divergence causes.
6. Either **rebuild** snapshots or emit corrective events per policy; avoid uncontrolled manual counter overwrites.

If all events needed for reconciliation were already purged by TTL, divergence cannot be proven from counters alone. Raw event retention must therefore align with reporting/audit SLAs.

### 20.3. Closing Buckets via Watermarks

With late events, a "Day 25 total" report may continue shifting after midnight. Define:

- **Event-time bucket** from `occurredAt` and business timezone.
- **Processing-time cutoff** and allowed lateness window for late events.
- Watermark / "closed day" policy and how corrective events are recorded.
- Rules for changing shard counts or consumer partitions.
- UI contract: provisional vs reconciled numbers.

If metrics drive billing, locked totals may require immutable snapshots and a separate correction/audit ledger rather than silently mutating closed figures.

## 21. Anti-Patterns to Recognize

| Anti-Pattern | Problem | Better Alternative |
| --- | --- | --- |
| Incrementing counter on every message delivery | Broker redeliveries and HTTP retries double-count. | Define event identity and canonical source. |
| `setIdempotent(true)` on counter increments | Driver ignores business events; retries still add again. | Never mark safe when semantics disallow it. |
| Writing marker first then incrementing counter | Crash after marker **loses contribution**. | Durable replay + CAS checkpoint or rollup from contributions. |
| Incrementing counter first then writing marker | Crash after increment **double-counts**. | Avoid non-atomic two-step updates. |
| Wrapping marker and counter in a CQL BATCH | Counters cannot mix with regular mutations; no multi-partition ACID. | Choose data/stream model matching boundaries. |
| Using only offsets, ignoring event IDs | Two offsets carrying the same business event still count twice. | Deduplicate business events first or sum unique event rows. |
| Treating `repository.save(event)` as unique insert | Upsert does not reject existing IDs. | `INSERT IF NOT EXISTS` and inspect `[applied]`. |
| Changing `eventDay`/shard on retry for same `eventId` | Bucketed marker misses key; duplicates slip through. | Immutable canonical routing / registry ID. |
| Running `SELECT COUNT(*)` on every dashboard open | Heavy data scans; unpredictable latency. | Periodic materialized rollups/rebuilds. |
| Reading total then `SET total = total+1` in app | Lost updates under concurrent writers. | CAS versioning on snapshot or sequential pipeline. |
| CAS snapshot while processing offsets out of order | Larger offset advances first, dropping smaller events. | Serialize per source partition / watermarks. |
| Retrying CAS timeout like normal conflict | CAS may already have applied; status uncertain. | Re-read offset/version and recover. |
| Marker TTL shorter than replay window | Old events appear "new" after marker expires. | Retain dedup state long enough and reconcile. |
| Multiple shards without registry/versioning | Aggregation misses old shards after resharding. | Version routing and shard lists. |
| Claiming end-to-end exactly-once from one CQL statement | Ignores producer/broker/consumer/Cassandra boundaries. | Document exact guarantees at every boundary. |

## 22. Hands-On Labs and Test Matrix

### Lab 1 — Prove Counters Are Non-Idempotent

1. Create `order_counts_by_tenant_day` on a single-node lab.
2. Run `UPDATE total = total + 1` once and read `total`.
3. Run the **exact same UPDATE statement** again.
4. Compare results and explain why Cassandra cannot tell it was a retry of the same event.
5. Write down why raising CL or using `COUNTER BATCH` does not answer the identity question.

Never inject faults in production for testing.

### Lab 2 — Deduplicating Events with IF NOT EXISTS

Using `event_by_tenant_id`:

1. Send `INSERT ... IF NOT EXISTS` with a fixed event ID.
2. Expect `[applied]=true` on the first run.
3. Resend the same ID/content and expect `[applied]=false`.
4. Resend the same ID with a different `delta` or `businessKey`—still `false`; compare stored data to catch **payload conflict**.
5. Simulate a timeout in test; explain why a timeout cannot be treated as `false`.

### Lab 3 — Prove Marker + Counter Has a Failure Window

Draw two timelines:

- Marker write succeeds, crash before counter increment.
- Counter increment succeeds, crash before marker write.

For each timeline, analyze the outcome on message replay. Conclude why **reordering the two operations does not create exactly-once**.

### Lab 4 — Contribution Table and Rebuilds

1. Create `metric_contributions_by_day`.
2. Insert three distinct event IDs `A,B,C`, same `tenant/metric/day/shard`, `delta=1`.
3. Resend `B` with `IF NOT EXISTS`: no duplicate row is created.
4. Read contributions by exact partition key and compute total `3`.
5. Send correction event `D` with `delta=-1` (if policy permits); new total is `2`.
6. Try changing `eventDay`/shard for the same ID and discuss dedup scope.

### Lab 5 — Offset + CAS

Initialize `metric_progress_by_day_source`:

```text
total = 0
last_offset = -1
version = 0
```

Process:

| Source offset | Event ID | Delta | Expected Outcome |
| ---: | --- | ---: | --- |
| 100 | A | +1 | Total 1, checkpoint 100. |
| 100 | A | +1 | **Skip** replayed offset 100; total stays 1. |
| 101 | B | +1 | Total 2, checkpoint 101. |
| 102 | B | +1 | Total **3** if the same event ID B was emitted at a new offset: proves offset dedup is not business dedup. |
| 103 | C | -1 | Total 2 if valid correction; checkpoint 103. |

Explain the requirement for a **canonical event source** and in-order processing when using offsets for accurate recovery.

### Lab 6 — Two Writers and Version Conflicts

Two processes both read `version=10, total=5`, each trying to apply a new offset:

1. Process A attempts `UPDATE ... IF version=10`.
2. Process B also attempts version 10.
3. Only one CAS applies; the other worker must re-read state.
4. Check `last_offset` to determine whether the event was already processed.
5. Never blindly overwrite `total=6` or increment a counter after a conflict.

### Lab 7 — Testing TTL/Replay Horizon

Simulate a marker retained for only 1 day while the broker permits 7-day replays. Replay a day-1 event after the marker expires. Conclude the retention policy is insufficient; redesign for **max replay window + reconciliation time**.

### Comprehensive Test Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| Same ID/content received twice | Deduplicates properly **within the defined key scope**. |
| Same ID with differing payload | Detects conflict instead of treating as a benign duplicate. |
| Same `businessKey` with new ID | Does the business dedup policy catch it? |
| Retrying counter after timeout | Risks double-incrementing; never promises exactly-once. |
| Crash between marker and increment | Risks losing or doubling contributions. |
| Projection replays same source offset | CAS checkpoint prevents re-adding. |
| Projection receives two offsets with same event ID | Offset CAS **does not** automatically deduplicate business duplicates. |
| Two CAS attempts on same version | Only one applies; the other reconciles. |
| Out-of-order offsets | Must never skip lower unapplied records. |
| Source partition rebalance | New worker resumes at right checkpoint without dual unmanaged owners. |
| Change of hash/shard count | Requires routing versioning/migration, preventing an ID from shifting shards. |
| RF=1 lab | Never extrapolate quorum/fault tolerance of RF=3. |
| Multi-shard reads | Explicit provisional/watermark contract; never treated as automatic snapshot. |
| Marker TTL expires before replay | Proves duplicates can slip back in. |
| Large partitions/tombstones | Measure read latency, paging, repair/compaction. |
| Sign flips / numeric limits | Validate `delta`, overflow, and corrections. |

## 23. Production Deployment Checklist

- [ ] Clearly defined **a unique event** via `eventId` or versioned business key; ID stays stable on retries.
- [ ] Determined the impact of duplicates: tolerable drift, reconcilable, or strict per-event exactness.
- [ ] Understood counters are non-idempotent additions; never use `setIdempotent(true)` to mask retries.
- [ ] Never attach TTL/normal LWT arbitrarily to counters, or mix counter/non-counter in a batch.
- [ ] Maintained a durable/replayable event source if totals must recover after outages.
- [ ] Explicitly selected the source of truth: counter, event contributions, or ordered source log.
- [ ] With `IF NOT EXISTS`, always check `[applied]` and distinguish valid duplicates from payload conflicts.
- [ ] Never treat `repository.save` as a conditional insert unless the API path truly issues conditional CQL.
- [ ] Never pair marker and counter in two requests while claiming atomicity.
- [ ] When using offset+CAS, update `total`/`lastOffset`/`version` **in the same conditional mutation**.
- [ ] Source partition/offset and routing keys are stable; process in order without advancing past unapplied records.
- [ ] If the same `eventId` can appear across offsets, enforce separate **business dedup** and safe recovery.
- [ ] Planned handling for LWT timeouts/unknown outcomes, CAS conflicts, and bounded retry/backoff.
- [ ] Defined ownership/rebalance policy across multiple consumers to prevent out-of-order processing.
- [ ] Shard count and routing algorithms are versioned so an event never switches shards across retries/upgrades.
- [ ] Evaluated RF/CL/serial CL per local DC and topology, never extrapolating from single-node labs.
- [ ] Bounded shard/partition counts, paging, and rebuild times; never run `COUNT(*)` over huge datasets on API requests.
- [ ] Aligned event TTL, dedup retention, replay horizon, backups, and reconciliation windows.
- [ ] Instrumented duplicate IDs, payload conflicts, projection lag, CAS conflicts, unknown outcomes, and reconciliation drift.
- [ ] Tested mid-step crashes, replays, timeouts, out-of-order records, corrections, resharding, and multi-DC.
- [ ] Avoided logging sensitive data and enforced tenant authorization at every API/consumer boundary.
- [ ] Scoped "exactly once" claims explicitly with clear conditions and verification boundaries.

## 24. References and Next Steps

For applying to a specific project, consult the exact version of:

- [Apache Cassandra CQL DDL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html): `counter` type, primary keys, partition/clustering columns, and table structure.
- [Apache Cassandra CQL DML](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html): `UPDATE counter = counter + n`, `INSERT IF NOT EXISTS`, `UPDATE ... IF`, `COUNTER BATCH`.
- [Apache Cassandra Architecture](https://cassandra.apache.org/doc/latest/cassandra/architecture/overview.html): replication, coordinators, consistency, and read/write paths.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): entity mapping, repositories, `CassandraTemplate`, optimistic locking, and repository query methods.
- [Java Driver 4.x — Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/): prepared/bound statements, idempotency, consistency/serial consistency, and timeouts.

These references serve as baseline docs; in real systems always verify against your deployed versions of Apache Cassandra, Spring Boot, Spring Data Cassandra, and the Java Driver.

**Conclusion:** If the requirement is simply **accumulating received mutation calls**, Cassandra counters can be helpful, yet **do not automatically prevent message retries or business duplicates**. When **counting unique events** is required, preserve immutable identities and pick a verifiable/rebuildable model: per-event contribution rows with `IF NOT EXISTS`, or an ordered event stream feeding a projection that updates `total + lastOffset + version` inside one CAS. Never equate offset dedup with business-ID dedup, never pair markers and counters in two separate steps and promise a transaction, and verify every failure window with replays, readbacks, suitable consistency, checkpoints, and reconciliation.
