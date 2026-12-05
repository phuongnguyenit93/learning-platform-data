# Designing State History and Current View in Separate Tables

In order, fulfillment, or IoT device systems, an entity typically has a **current state** and a **history of state transitions**. The two read needs sound related, yet require two different data organizations:

- The detail screen needs a fast answer to: “What state is this order **currently** in?”
- The tracking screen needs to answer: “**When, in what order, by whom, and from what to what** did the state change?”

Apache Cassandra is designed for efficient querying when the partition key is known. Therefore, with **Spring Data Cassandra**, a common approach stores a **history table** with multiple timestamped records while maintaining a **current-state table** holding the latest summary for each entity. This is **intentional access-pattern denormalization**, not an automatic JOIN mechanism.

This lesson belongs to the **Time-Series Data** chapter of the **SPRING_DATA_CASSANDRA** module. We will design primary keys, time buckets, and clustering orders; write mostly append-only history; maintain the current view using versions and LWT; and handle late events, retries, disconnects, TTLs, replays, and testing of both read paths.

> **Critical boundary:** Two Cassandra tables **do not automatically belong to a cross-partition ACID transaction**. Whether the application writes them via two statements or a logged batch, readers can still observe intermediate states. Decide **the source of truth**, consistency contracts, and reconciliation mechanisms before deploying to production.

## 1. Start from Two Queries, Not from Entities

Suppose an order has these states:

```text
CREATED → CONFIRMED → PACKED → SHIPPED → DELIVERED
             ↘ CANCELLED (subject to business rules)
```

Users need two APIs:

```http
GET /tenants/shop-42/orders/{orderId}/status
GET /tenants/shop-42/orders/{orderId}/history?day=2026-11-25
```

On the first read path, we already know `tenant_id` and `order_id` and want **at most one row**. On the second path, we want **multiple chronological events**, potentially paginated and queried by daily bucket.

| Access Pattern | Data Needed | Search Key | Order |
| --- | --- | --- | --- |
| Current state | `status`, `version`, `last_changed_at` | `tenant_id` + `order_id` | No sorting needed. |
| History within one day | State transitions and actors | `tenant_id` + `order_id` + `event_day` | Newest first or oldest first. |
| Look up one event | `event_id`, version, payload | Must know the matching **key path** or have a separate lookup table | None. |
| Multi-month history | Multiple buckets of the order | List of buckets over the time range | Application coordinates pages/buckets. |

A table with only `PRIMARY KEY (order_id)` cannot store **multiple changes** sharing the same ID. Conversely, answering “get latest status” by always scanning history, sorting, and taking the first row gets complicated when events arrive late or history is bucketed by day.

**Design principle:** Store records of **events that occurred** in history and store **the computed result as of now** in current.

## 2. How Do Event History and Current State Differ?

A history event can be represented as:

```json
{
  "eventId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "tenantId": "shop-42",
  "orderId": "11111111-1111-1111-1111-111111111111",
  "aggregateVersion": 4,
  "fromStatus": "PACKED",
  "toStatus": "SHIPPED",
  "occurredAt": "2026-11-25T09:15:00Z",
  "recordedAt": "2026-11-25T09:15:02Z",
  "actorId": "warehouse-worker-7"
}
```

The current record after processing this event:

```json
{
  "tenantId": "shop-42",
  "orderId": "11111111-1111-1111-1111-111111111111",
  "status": "SHIPPED",
  "version": 4,
  "lastEventId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "lastChangedAt": "2026-11-25T09:15:00Z"
}
```

**History** answers “what happened” and keeps individual events. **Current** answers “what is the latest accepted state under versioning rules”.

Distinguish at least three kinds of timestamps:

- `occurred_at`: when the business-meaningful event occurred; may come from a device or another service.
- `recorded_at`: when the system received/recorded the event, useful for measuring lag.
- **Cassandra write timestamp**: metadata used to reconcile writes, not synonymous with event time or business order.

The event with the latest `occurred_at` **is not necessarily** the event that should win when updating current. Device clocks can drift, events can arrive late, and the business state machine must enforce clear rules.

### 2.1. Two-Read-Path Diagram

```mermaid
flowchart TD
    CMD["Order command or incoming event"] --> POLICY["Validate state machine, version/idempotency"]
    POLICY --> HISTORY["History: orders_status_history_by_day"]
    HISTORY --> PROJ["Projection / reconciliation worker"]
    PROJ --> CURRENT["Current: orders_current_status"]
    API1["GET current status"] --> CURRENT
    API2["GET status history"] --> HISTORY
    FIX["Replay / repair"] --> PROJ
```

This diagram illustrates an option where **history is the source of truth**. Another architecture treats current as the source of truth and emits events via outbox/CDC. Never treat both as “independent sources of truth” without conflict-resolution rules.

## 3. Designing the History Table: Partition Key, Bucket, and Clustering

We use a table keyed by **tenant + order + event day**, where one event is one row.

```sql
-- Assumes keyspace commerce has already been created with suitable replication.
CREATE TABLE commerce.orders_status_history_by_day (
    tenant_id text,
    order_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    aggregate_version bigint,
    from_status text,
    to_status text,
    recorded_at timestamp,
    actor_id text,
    reason text,
    PRIMARY KEY (
        (tenant_id, order_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

**Primary key breakdown:**

| Component | Role | Reason |
| --- | --- | --- |
| `tenant_id` | Partition key component | Isolate access paths per tenant. |
| `order_id` | Partition key component | Primary query is history for **one order**, not all orders in a tenant. |
| `event_day` | Partition key/bucket component | Bounds partition growth and locates by day. |
| `occurred_at` | First clustering column | Orders descending by time within a bucket. |
| `event_id` | Second clustering column | Distinguishes same-timestamp events and adds deterministic ordering. |
| `aggregate_version` | Regular column | Defines business sequence for projecting current; not necessarily equal to chronological order. |

With `PRIMARY KEY ((tenant_id, order_id, event_day), occurred_at, event_id)`, Cassandra distributes rows by the **full composite partition key**; clustering columns define storage/read order **inside each partition**.

### 3.1. Querying History for One Day

```sql
SELECT event_id, aggregate_version, occurred_at,
       from_status, to_status, actor_id, reason
FROM commerce.orders_status_history_by_day
WHERE tenant_id = 'shop-42'
  AND order_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
LIMIT 50;
```

Cassandra locates the exact partition and returns rows in the declared clustering order, **newest first by `occurred_at` within that day**.

Within a single specified partition, `ORDER BY occurred_at ASC` can be used per CQL clustering-order rules and server version if reverse direction is needed. However, **there is no automatic global `ORDER BY` across multiple partitions/days**.

### 3.2. Choose Buckets by Data, Not Habit

`event_day` is a daily bucket (e.g., computed from `occurred_at` in UTC). If an order only changes state a few times, a per-order partition may already be small; daily bucketing enforces a clear cap, though it makes scanning full history more complex.

| Actual Traffic | Consideration |
| --- | --- |
| Dozens of events per order over its entire lifetime | A partition by `tenant_id + order_id` may suffice; daily bucketing is not mandatory. |
| Thousands of events/order/day | Daily or hourly buckets keep partitions bounded. |
| Continuous device telemetry/events | Hourly buckets or extra shards may be needed, increasing partition read counts. |
| Queries mainly ask for “last 30 days” | Match buckets to queries and plan multi-bucket reads. |

There is no universal “every Cassandra partition must stay under N MB” rule valid for all workloads. Measure average size, p95/p99, rows/partition, latency, and tombstone counts.

### 3.3. `event_day` Definition Must Be Immutable

The application must standardize:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

LocalDate bucket = LocalDate.ofInstant(occurredAt, ZoneOffset.UTC);
```

Never call `LocalDate.now()` when a consumer processes the event if bucketing is defined by **event time**. An event occurring yesterday yet processed today must land in **yesterday's** bucket under this rule.

If business rules use local calendar days instead of UTC, specify the `ZoneId`, handle DST/timezone changes, and ensure every writer/replay uses **the exact same rule** so an event never hops buckets on retry.

## 4. Designing the Current Table: One Row per Entity

The current table uses a partition key of **tenant + order**, with no clustering columns needed.

```sql
CREATE TABLE commerce.orders_current_status (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    last_event_id uuid,
    last_changed_at timestamp,
    projected_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Example reading current state:

```sql
SELECT status, version, last_event_id, last_changed_at, projected_at
FROM commerce.orders_current_status
WHERE tenant_id = 'shop-42'
  AND order_id = 11111111-1111-1111-1111-111111111111;
```

This is a single-partition, single-row query. No `MAX(occurred_at)` lookup or multi-bucket history scan is required for the current-status screen.

Field breakdown:

- `status`: latest state accepted under the protocol.
- `version`: monotonically increasing business sequence for **one order**.
- `last_event_id`: trace to the event that produced the current state.
- `last_changed_at`: business event time of the state transition.
- `projected_at`: timestamp when the projection updated, useful for measuring lag.

**Warning:** `projected_at` is neither “the Cassandra write timestamp of every cell” nor proof that all replicas converged. It is simply a value written by the application inside the mutation.

### 4.1. Why Not Put Current Inside the History Table?

Storing history and current as different row types inside the same partition still forces the app to separate row types, ordering, TTLs, and hot-row updates. Separating tables:

- Clarifies read paths: current is always one row; history is many rows.
- Enables **distinct TTL/compaction policies**: history can retain 90 days while current stays alive until order lifecycle ends.
- Avoids reading numerous events just to fetch status.
- Allows rebuilding current from history when sufficient data is retained.
- Introduces **write amplification** and synchronization duties.

Splitting tables is a query-driven design decision; **it does not create a transaction between the two tables**.

## 5. Idempotency Keys and Versions: Business Order Independent of Clocks

To handle late arrivals and duplicates, every state change should carry:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public record OrderStatusEvent(
    String tenantId,
    UUID orderId,
    UUID eventId,
    long aggregateVersion,
    String fromStatus,
    String toStatus,
    Instant occurredAt,
    Instant recordedAt,
    String actorId
) {
    public LocalDate eventDayUtc() {
        return LocalDate.ofInstant(occurredAt, ZoneOffset.UTC);
    }
}
```

Key invariants:

1. **`eventId` identifies one logical event**, staying stable across retries/replays.
2. **`aggregateVersion` increases in accepted transition order for that order**; never use device timestamps as version.
3. The same `eventId` must never carry a different payload across replays.
4. `event_day`, `occurred_at`, and `event_id` used as keys **never change on retry**.
5. If events carry deltas (“add quantity”, “deduct stock”), process strictly in order. If events carry full state, an “ignore stale” policy may work, still requiring explicit business rules.

**Never generate `aggregateVersion` from `System.currentTimeMillis()` or `Instant.now()`.** Clock skew and concurrent writers break ordering; maintain an explicit version owner/protocol.

### 5.1. Uniqueness Limits of `event_id` in the Clustering Key

Because the history key is `tenant_id + order_id + event_day + occurred_at + event_id`, a unique `eventId` **prevents duplicates only when all other key components also match**.

A retry reusing `eventId` with a changed `occurred_at` or `event_day` creates **a second row**. If **system-wide `eventId` uniqueness** is needed, add an idempotency table/identity check with an appropriate key, or enforce it at the producer. Writing `IF NOT EXISTS` on **one full primary key** does not prove uniqueness across buckets.

## 6. Writing History: Append-Only Is a Business Convention

A Cassandra `INSERT` against an existing full primary key acts as an **upsert**. Thus, to keep history **from being overwritten**, enforce rules:

- Every event has immutable full key fields.
- Clients never run arbitrary `UPDATE` or `DELETE` on events.
- Restrict permissions: ingest service gets insert, read service gets select, repair runs separately.
- When required to **accept an event only if the key does not exist**, use `INSERT ... IF NOT EXISTS` and inspect the result.
- Document TTL/deletion retention explicitly; never call history “forever append-only” if rows expire via TTL after 90 days.

Example:

```sql
INSERT INTO commerce.orders_status_history_by_day (
    tenant_id, order_id, event_day, occurred_at, event_id,
    aggregate_version, from_status, to_status, recorded_at, actor_id
) VALUES (
    'shop-42',
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:15:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    4, 'PACKED', 'SHIPPED',
    '2026-11-25T09:15:02Z',
    'warehouse-worker-7'
) IF NOT EXISTS;
```

`IF NOT EXISTS` uses **LWT**, carrying higher cost than regular inserts. Do not turn on LWT for all events just to compensate for missing idempotency planning. When producers ensure stable full keys and repeating identical upserts is acceptable, regular writes may suffice—while still evaluating TTL, timestamps, and duplicates.

### 6.1. What When `IF NOT EXISTS` Does Not Apply?

`[applied] = false` means a row with that full key existed at LWT evaluation time; **it does not prove the existing payload matches the incoming payload**. A proper consumer must read/compare the stored event or rely on an earlier guaranteed dedup check:

- Same event ID/key/payload → retry can be treated as an already-recorded duplicate.
- Same key but different payload → **conflict/invariant violation**; never ignore silently.
- Timeout → uncertain whether LWT applied; reconcile.

## 7. Writing Current: Using LWT to Prevent Old Events from Overwriting New Ones

Never rely on “largest `occurred_at`” to update current. An event that is newer in business version yet carries an earlier timestamp must still follow the contract.

### 7.1. Initial Creation of Current

Suppose an order's first event has version 1:

```sql
INSERT INTO commerce.orders_current_status (
    tenant_id, order_id, status, version,
    last_event_id, last_changed_at, projected_at
) VALUES (
    'shop-42',
    11111111-1111-1111-1111-111111111111,
    'CREATED',
    1,
    bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,
    '2026-11-25T08:00:00Z',
    '2026-11-25T08:00:01Z'
) IF NOT EXISTS;
```

If a row already exists, `[applied] = false`. Never overwrite current with an unconditional `INSERT` just to “push version 1 through”.

### 7.2. Transitioning from Version `n` to `n+1`

Suppose current is at `version = 3` and the next event is version 4:

```sql
UPDATE commerce.orders_current_status
SET status = 'SHIPPED',
    version = 4,
    last_event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,
    last_changed_at = '2026-11-25T09:15:00Z',
    projected_at = '2026-11-25T09:15:02Z'
WHERE tenant_id = 'shop-42'
  AND order_id = 11111111-1111-1111-1111-111111111111
IF version = 3;
```

**Cassandra checks `IF version = 3` via LWT.** If another worker already bumped current to 4, the statement does not apply; re-read and classify as duplicate, out-of-order, or conflict.

| Version in Current | Event Being Processed | Interpretation |
| ---: | ---: | --- |
| 3 | 4 | Can apply transition 3 → 4. |
| 4 | 4 | Event likely already processed; check `last_event_id` and payload. |
| 5 | 4 | Late event; do not regress state. |
| 2 | 4 | Missing version 3; handle gap/wait/replay if sequential order required. |
| No row yet | 1 | Attempt `INSERT ... IF NOT EXISTS`. |
| No row yet | 4 | Prior events missing or needs an explicit snapshot/bootstrap workflow. |

**Never automatically “jump” from version 2 to 4** when events carry deltas or business transitions require strict sequencing. With full-state snapshot events where skipping intermediates is permitted by policy, an “accept latest version” model can work, provided matching CAS and history reconciliation are designed. This lesson uses **contiguous incrementing versions** so examples stay easy to verify.

### 7.3. `IF EXISTS` Is Insufficient for Optimistic Concurrency

`UPDATE ... IF EXISTS` only checks **row existence**, not `version`. Two workers can both satisfy `IF EXISTS` on the same row and the later write wins by timestamp/protocol.

To detect stale reads, use **`IF version = expectedVersion`** or an equivalent business predicate. Regular write `LOCAL_QUORUM` is only a replica threshold, not CAS.

## 8. Late Events, Duplicates, and Reordered Arrivals

Consider an event stream:

```text
Order 1111...
    version 1: CREATED
    version 2: CONFIRMED
    version 3: PACKED
    version 4: SHIPPED
    version 5: DELIVERED
```

Suppose the consumer receives `v5` before `v4` due to broker retries or network delay.

- **History table** can still record the event under its full key; clustering orders by `occurred_at`, not automatically by version.
- **Current table** must not blindly overwrite current with `v5` while still at `v3` if contiguous processing is required.
- The worker can **buffer/requeue `v5`**, then apply `v5` once `v4` completes.
- If `v4` never arrives, implement **gap detection**, dead-lettering, and reconciliation rather than waiting forever.

```mermaid
sequenceDiagram
    participant B as Event broker
    participant P as Projection worker
    participant C as Current table
    B-->>P: Event v5 (arrives first)
    P->>C: SELECT current.version
    C-->>P: version = 3
    Note over P: Gap: missing v4, do not apply v5
    B-->>P: Event v4
    P->>C: UPDATE ... IF version = 3
    C-->>P: applied=true; current=v4
    P->>C: UPDATE v5 IF version = 4
    C-->>P: applied=true; current=v5
```

### 8.1. Two Orderings to Distinguish

- **History display order:** usually `occurred_at` so users see a chronological timeline.
- **Accepted state order:** `aggregate_version`/state machine so late events never regress state.

If a device clock is off, `occurred_at` on `v5` might be earlier than `v4`. In that case, chronological history queries and version order will diverge; the UI should display versions or clarify sort order.

### 8.2. Multiple Actors Requesting State Changes Concurrently

Two services both read current `version=3` and submit changes. If both mint `version=4` events without a single version owner, history can end up containing **two events claiming the same version**.

Therefore, state transitions must pass through a consistent decision point: a state-machine coordinator, CAS on current, a sequential per-aggregate log/processor, or another proven ordering protocol. **Never expect the history table's primary key to allocate unique versions automatically.**

## 9. Choosing the Source of Truth: History-First or Current-First?

There are two main approaches—do not mix them unconsciously.

### 9.1. Model A — History/Event Log as Source of Truth

1. Service accepts commands through validation and allocates event ID/version per protocol.
2. Persists the event durably to history or a durable event log.
3. A projection worker reads events and updates current.
4. On worker failure, **replay events** to rebuild current.
5. Current read APIs accept **eventual consistency** or use “wait until projection reaches version X” when read-your-writes is required.

Strength: clean audit/replay when event history is complete and immutable. Trade-off: current can **lag**, and teams must operate consumers, checkpoints, and replay/backfill pipelines.

**Design challenge:** A daily-bucketed history table does not automatically provide an ordered **global stream** for efficient replay. You need a durable event source, CDC, or explicit poller rather than assuming Cassandra pushes every INSERT to consumers in version order.

### 9.2. Model B — Current as Source of Truth During Command Handling

1. Service reads current and validates the transition.
2. Conditionally updates current with `IF version = ?`.
3. Once current commits, emits the history event via an **outbox/durable workflow**.
4. A worker or pipeline populates history and other read tables.
5. Monitor missing events, reconcile, and replay.

Strength: current state decisions commit fast in the command path. Risk: **current updates while event emission fails**, leaving history missing an audit record. Full auditability requires a durable publication mechanism; Cassandra does not provide a multi-partition ACID SQL outbox transaction automatically.

### 9.3. Comparison Matrix

| Criterion | History-First | Current-First |
| --- | --- | --- |
| Authoritative state source | Event log / accepted event sequence | Current row and CAS state machine |
| Current latency | Subject to projection lag | Updated immediately during command |
| Rebuilding current | Replay complete history/log | Needs logs/snapshots if rebuildable |
| Partial-write risk | Event saved, current behind | Current changed, history/outbox missing |
| API contract | Can return accepted + version/cursor | Can return state post-CAS |
| Operational needs | Durable events, checkpoints, replay | Reliable event publication, audit reconciliation |

**There is no “free consistency”.** Your architecture must explicitly specify what happens when one CQL statement succeeds and the next fails.

## 10. Dual Writes and Logged Batches Do Not Solve Everything

Suppose a service writes history then current via two CQL requests:

```text
INSERT history → ACK
UPDATE current IF version=3 → timeout
```

At least three outcomes are possible:

- History was written; current has not updated.
- Current updated, yet the response was lost.
- Another writer updated current first, failing the condition.

If a service puts Spring's `@Transactional` around two Spring Data Cassandra methods, **never assume those two requests become a multi-partition ACID transaction**.

### 10.1. Should You Use `LOGGED BATCH`?

Cassandra `BEGIN LOGGED BATCH` uses a batchlog for **eventual application** of accepted mutations per its protocol, yet:

- **Does not provide snapshot isolation** across tables or partitions.
- Does not enforce event/version ordering or business state machines.
- Does not protect non-Cassandra side effects (Kafka, emails, payments).
- A batch timeout does not mean “all mutations rolled back”.
- LWT/conditional batches have strict limitations; **never assume you can atomically CAS current and INSERT history across arbitrary partitions** inside one conditional batch.

In this design, history and current live in **two different tables and two different partitions**; an event-driven model with idempotent projections/reconciliation keeps failures and recovery far more transparent.

### 10.2. Failure and Recovery Matrix

| Case | History | Current | Action |
| --- | --- | --- | --- |
| Event not yet written | Missing | Unchanged | Retry ingest with stable ID if safe. |
| Event written, projection didn't run | Present | Old version | Consumer replays/projects event. |
| Projection CAS timeout | Present | **Uncertain** | Read current, compare version/event ID; idempotent retry if needed. |
| Event v4 arrives twice | Same event | Already v4/v5 | Detect duplicate and skip once payload match verified. |
| Event v3 arrives after v5 | Full history present | Already v5 | Do not regress current. |
| Current changed, history missing (current-first) | Event missing | New version | Durable event recovery/reconciliation; audit alert. |
| Two events share version with differing payloads | Logic conflict | Valid writer unclear | Halt projection for that entity; investigate invariant breach. |

**Retries must target desired state**, not blindly react to exception types. A client timeout does not prove the mutation did not execute.

## 11. Spring Data Cassandra Mapping for Both Tables

The mapping layer should reflect **each read path's keys**, rather than forcing one entity with one `@PrimaryKey` across both history and current.

### 11.1. Current Entity with Composite Key

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    public OrderKey() {}

    public OrderKey(String tenantId, UUID orderId) {
        this.tenantId = tenantId;
        this.orderId = orderId;
    }

    public String getTenantId() { return tenantId; }
    public UUID getOrderId() { return orderId; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof OrderKey)) return false;
        OrderKey other = (OrderKey) obj;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_current_status")
public class CurrentOrderStatus {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("version")
    private Long version;

    @Column("last_event_id")
    private UUID lastEventId;

    @Column("last_changed_at")
    private Instant lastChangedAt;

    @Column("projected_at")
    private Instant projectedAt;

    public CurrentOrderStatus() {}

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey value) { key = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
    public UUID getLastEventId() { return lastEventId; }
    public void setLastEventId(UUID value) { lastEventId = value; }
    public Instant getLastChangedAt() { return lastChangedAt; }
    public void setLastChangedAt(Instant value) { lastChangedAt = value; }
    public Instant getProjectedAt() { return projectedAt; }
    public void setProjectedAt(Instant value) { projectedAt = value; }
}
```

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CurrentOrderStatusRepository
        extends CassandraRepository<CurrentOrderStatus, OrderKey> {
}
```

`findById(new OrderKey(tenant, orderId))` queries the exact full primary key of the current table. Never use a plain `UUID` as the repository ID type when the entity has a composite partition key.

### 11.2. History Entity Also Needs Its Own Key

History has a **five-component full key**, mapped by its own `@PrimaryKeyClass`:

```java
@PrimaryKeyClass
public class OrderStatusHistoryKey implements java.io.Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private java.util.UUID orderId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private java.time.LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private java.time.Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED)
    private java.util.UUID eventId;

    // Add constructors, getters/setters, equals/hashCode.
}
```

This example focuses on **key components and ordering**; in real code, complete the `@Table` entity, event fields, and key `equals/hashCode` for reliable mapping.

You can use `CqlTemplate` to read history directly into DTOs instead of creating full entities for every event. Pick abstractions by access pattern and mapping complexity—there is no rule that “every table needs a repository”.

## 12. `CqlTemplate`: Explicit-Key Current/History Queries

Example reading current via `CqlTemplate`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStatusReader {

    private final CqlTemplate cql;

    public OrderStatusReader(CqlTemplate cql) {
        this.cql = cql;
    }

    public String currentStatus(String tenantId, UUID orderId) {
        return cql.query(
            "SELECT status FROM commerce.orders_current_status " +
            "WHERE tenant_id=? AND order_id=?",
            rs -> rs.next() ? rs.getString("status") : null,
            tenantId, orderId
        );
    }
}
```

Here `?` is a CQL positional bind marker, not repository `@Query`'s `?0`. The read path uses only the **full partition key**; never concatenate tenant values into CQL strings.

Querying history into a bounded DTO list:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

public record StatusHistoryItem(
    UUID eventId,
    long version,
    Instant occurredAt,
    String fromStatus,
    String toStatus
) {}

public List<StatusHistoryItem> historyForDay(
        String tenantId, UUID orderId, LocalDate day) {
    return cql.query(
        "SELECT event_id, aggregate_version, occurred_at, " +
        "from_status, to_status " +
        "FROM commerce.orders_status_history_by_day " +
        "WHERE tenant_id=? AND order_id=? AND event_day=? LIMIT 50",
        (row, rowNum) -> new StatusHistoryItem(
            row.getUuid("event_id"),
            row.getLong("aggregate_version"),
            row.getInstant("occurred_at"),
            row.getString("from_status"),
            row.getString("to_status")
        ),
        tenantId, orderId, day
    );
}
```

This second snippet illustrates a method inside the same service holding `CqlTemplate cql`. In production, verify `query` overloads and row accessors for your version, and handle missing/null `aggregate_version` in legacy rows.

**Never accept `day` from input and forget tenant authorization.** Verify tenant/order ownership before returning history, because an ID in a URL is not proof of caller access rights.

## 13. Java Driver and LWT: Guarded Projection Writes

When enforcing `IF NOT EXISTS`/`IF version`, Driver 4.x and `ResultSet.wasApplied()` report outcomes cleanly. Below is **the core of a projection worker**, assuming events already received valid versions from a trusted protocol.

### 13.1. Appending History Conditionally

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public boolean appendHistory(CqlSession session, OrderStatusEvent event) {
    SimpleStatement statement = SimpleStatement.builder(
            "INSERT INTO commerce.orders_status_history_by_day " +
            "(tenant_id, order_id, event_day, occurred_at, event_id, " +
            "aggregate_version, from_status, to_status, recorded_at, actor_id) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS")
        .addPositionalValues(
            event.tenantId(), event.orderId(), event.eventDayUtc(),
            event.occurredAt(), event.eventId(), event.aggregateVersion(),
            event.fromStatus(), event.toStatus(),
            event.recordedAt(), event.actorId()
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .build();

    return session.execute(statement).wasApplied();
}
```

`false` means **condition not met**, not a timeout. On `false`, compare the existing event with the incoming payload. When `session.execute` throws an exception, never assume the event wasn't saved: the LWT may have committed while the client lost the response.

### 13.2. Initial Creation of Current

```java
import java.time.Instant;

public boolean createCurrentIfAbsent(
        CqlSession session, OrderStatusEvent event) {
    if (event.aggregateVersion() != 1) {
        throw new IllegalArgumentException("Initial event must be version 1");
    }

    SimpleStatement statement = SimpleStatement.builder(
            "INSERT INTO commerce.orders_current_status " +
            "(tenant_id, order_id, status, version, last_event_id, " +
            "last_changed_at, projected_at) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS")
        .addPositionalValues(
            event.tenantId(), event.orderId(), event.toStatus(),
            event.aggregateVersion(), event.eventId(),
            event.occurredAt(), Instant.now()
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .build();

    return session.execute(statement).wasApplied();
}
```

`Instant.now()` in `projected_at` is for metrics; across retries it may vary, yet **must never be used as business order**. If `projected_at` must stay immutable across retries, derive it from a command/projection attempt ID.

### 13.3. Applying Subsequent Events with Compare-and-Set

```java
public boolean applyNextVersion(
        CqlSession session, OrderStatusEvent event) {
    if (event.aggregateVersion() <= 1) {
        throw new IllegalArgumentException("Use create for version 1");
    }

    long expected = event.aggregateVersion() - 1;

    SimpleStatement statement = SimpleStatement.builder(
            "UPDATE commerce.orders_current_status " +
            "SET status=?, version=?, last_event_id=?, " +
            "last_changed_at=?, projected_at=? " +
            "WHERE tenant_id=? AND order_id=? IF version=?")
        .addPositionalValues(
            event.toStatus(), event.aggregateVersion(), event.eventId(),
            event.occurredAt(), java.time.Instant.now(),
            event.tenantId(), event.orderId(), expected
        )
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .build();

    return session.execute(statement).wasApplied();
}
```

In this snippet, `false` can happen for several reasons:

- The event was already processed.
- Current version is newer.
- Current version is older and **a prior event is missing**.
- Current row does not exist.
- Concurrent workers contended.

Therefore the caller **must read current and classify the cause**, never blindly retry on `false` or throw “Cassandra error”.

### 13.4. Do Not Treat the Three Methods as One Transaction

`appendHistory(...)`, `createCurrentIfAbsent(...)`, and `applyNextVersion(...)` are shown individually. A production worker needs a durable protocol ensuring recorded events reach the projection, with checkpoints, retries, dead-lettering, and reconciliation.

**Never call all three back-to-back and claim “atomically committed”.** Crashing between append and projection leaves history updated while current stays behind. Replay capability is what bridges that gap at the application level.

## 14. TTL, Tombstones, and Retention: Separate Policies for Both Tables

History grows continuously, whereas current holds one row per entity. Hence **TTLs should be decided separately**.

For example, retaining history for only 90 days:

```sql
-- Illustrative retention policy for a new history table only.
CREATE TABLE commerce.orders_status_history_90d_by_day (
    tenant_id text,
    order_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    aggregate_version bigint,
    to_status text,
    PRIMARY KEY ((tenant_id, order_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
  AND default_time_to_live = 7776000;
```

`7776000` seconds equals 90 24-hour days. **This is a separate illustrative table, not an instruction to arbitrarily ALTER a table already in use**.

For current:

- Usually **avoid short TTLs** if orders must remain queryable throughout their lifecycle.
- If current must be purged under retention, use a dedicated workflow so current is never lost before history is processed/rebuilt.
- Avoid partial updates where `version` expires via TTL while `status` stays live: CAS/optimistic locking would no longer reflect valid state.
- If current is rewritten repeatedly, cell TTLs may shift; know how `default_time_to_live` and `USING TTL` behave.

### 14.1. Tombstones Do Not Vanish Immediately Upon TTL Expiration

When history TTL expires, Cassandra treats data as logically deleted with associated **tombstone/expiration metadata**. Physical disk reclamation depends on compaction, safety rules, repair, and `gc_grace_seconds`.

Never drop `gc_grace_seconds=0` recklessly to “clean faster”; a replica missing deletes without repair can resurrect zombie data if tombstones are purged prematurely.

For time-series with relatively uniform TTLs and infrequent edits, **TimeWindowCompactionStrategy (TWCS)** may be worth evaluating. Yet TWCS does not automatically fix:

- Updates to older events outside their write window.
- Non-TTL rows mixed with short-TTL rows in the same SSTable/window.
- Tombstones still blocked from reclamation.
- Oversized partitions or multi-bucket range scans.

**Never pick TWCS blindly for the current table**: current is mutable, frequently updated, and has a very different workload from append-oriented history.

### 14.2. History TTL Affects Replay Capability

If history keeps 90 days, on day 91 you may **no longer have the full event chain** to rebuild current from scratch. Rebuilding requires at least one of:

- Durable snapshots/checkpoints with versions, allowing replay from the snapshot forward.
- Long-term event logs/archives in external storage.
- Business rules requiring rebuilds only within the retention window.
- Another authoritative source holding complete state.

Never advertise “current can always be rebuilt from history” when TTL purges the historical events needed to do so.

## 15. Paginating History and Querying Multiple Buckets

Although Cassandra supports paging, **paging state applies to one specific statement** rather than carrying across multiple daily partitions automatically.

### 15.1. Single Daily Bucket

```sql
SELECT occurred_at, event_id, aggregate_version, to_status
FROM commerce.orders_status_history_by_day
WHERE tenant_id = 'shop-42'
  AND order_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

Set a driver page size and return an opaque `nextCursor`; never use `OFFSET`. If the API accepts cursors from clients, bind them to tenant/order/day/query fingerprint and protect integrity so one tenant's cursor cannot be replayed against another tenant.

### 15.2. One Week or Multiple Months

If a query spans a full week:

1. Determine the list of daily buckets inside the requested range.
2. Query sequentially or with bounded fan-out using **full partition keys**.
3. Within each bucket, track its own paging state.
4. Merge results by `occurred_at/event_id` or `aggregate_version` per contract.
5. Return a **composite cursor** containing the current bucket and its paging state, bound to authorization scope.
6. Cap bucket counts, payloads, and concurrency; never scan all cluster partitions.

Never write `ORDER BY occurred_at DESC` across all days expecting Cassandra to sort across partitions. Likewise, never emulate a current table by running `MAX(occurred_at)` across every bucket on every read.

## 16. Rebuilding Current from History: Checking Versions, Gaps, and Checkpoints

A safe rebuild follows a disciplined sequence:

1. **Pick a trusted source of truth:** full event log or sufficient history + snapshots.
2. Identify target orders/tenants, starting versions, and bucket ranges.
3. Read events in **business version** order; if history is sorted by `occurred_at`, sort/reconstruct in the app or use a version-indexed query table.
4. Verify no mandatory versions are missing and no two events share a version with differing payloads.
5. Apply transitions through the state machine with idempotency and retries.
6. Write current via CAS/controlled snapshot swap so live incoming updates are never overwritten.
7. Run live event processing and backfill in parallel under a checkpoint protocol to prevent gaps.
8. Reconcile versions, statuses, and `last_event_id` after rebuilding.
9. Track lag, errors, deadlines, and load limits; keep a rollback plan.

### 16.1. New Events Arriving Mid-Backfill

Example:

```text
Backfill reads history up to v100.
Meanwhile, live worker already projected current to v105.
Backfill runs unconditional UPDATE current = v100.
→ Current state regresses.
```

The fix is not bumping CQL write timestamps on backfill. Instead, use **version CAS**, a staging table + controlled cutover, or replay protocols bounded to a fixed watermark to prevent regression.

If `v103` is missing from history due to TTL or ingestion failure, never pretend current `v105` was rebuilt from “complete history” without evidence.

## 17. Testing Both Read Paths and Synchronization Failures

Good integration tests verify **business semantics** rather than merely checking that two INSERTs did not throw exceptions.

### 17.1. Scenario Matrix

| Scenario | Expected History | Expected Current |
| --- | --- | --- |
| First event v1 | Holds event v1. | Creates current v1 via `IF NOT EXISTS`. |
| Valid event v2 | Appends event v2. | Transitions v1 → v2 via CAS. |
| Replay v2 with same key/payload | No extra logical event added. | Version does not increment again. |
| Event v4 arrives while current at v2 | History may store v4. | Keeps v2; flags gap v3. |
| Event v3 arrives later | History has v3. | Applies v3 then v4 in order. |
| Event v2 arrives while current at v4 | May retain recorded historical event. | **Does not revert to v2.** |
| History write succeeds, projector stops | Event persists. | Current stays old; catches up after recovery. |
| CAS update times out | Event persists. | Outcome **uncertain**; re-read version/event ID. |
| Same version with two distinct payloads | Flag conflict. | Never pick arbitrarily by higher timestamp. |
| Past history TTL | Old events may have expired. | Current retained under its own retention policy. |

### 17.2. JUnit Example Using Driver/Statements with LWT

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CurrentStatusCasIntegrationTest {

    @Autowired
    CqlSession session;

    @Test
    void cannotApplySameVersionTwice() {
        String tenant = "tenant-test";
        UUID orderId = UUID.randomUUID();
        UUID firstEvent = UUID.randomUUID();

        boolean created = session.execute(
            SimpleStatement.builder(
                "INSERT INTO commerce.orders_current_status " +
                "(tenant_id, order_id, status, version, last_event_id) " +
                "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS")
                .addPositionalValues(
                    tenant, orderId, "CREATED", 1L, firstEvent)
                .build()
        ).wasApplied();

        assertTrue(created);

        boolean moved = session.execute(
            SimpleStatement.builder(
                "UPDATE commerce.orders_current_status " +
                "SET status=?, version=?, last_event_id=? " +
                "WHERE tenant_id=? AND order_id=? IF version=?")
                .addPositionalValues(
                    "CONFIRMED", 2L, UUID.randomUUID(),
                    tenant, orderId, 1L)
                .build()
        ).wasApplied();

        boolean duplicate = session.execute(
            SimpleStatement.builder(
                "UPDATE commerce.orders_current_status " +
                "SET status=?, version=?, last_event_id=? " +
                "WHERE tenant_id=? AND order_id=? IF version=?")
                .addPositionalValues(
                    "CANCELLED", 2L, UUID.randomUUID(),
                    tenant, orderId, 1L)
                .build()
        ).wasApplied();

        assertTrue(moved);
        assertFalse(duplicate);

        var row = session.execute(
            SimpleStatement.builder(
                "SELECT status, version " +
                "FROM commerce.orders_current_status " +
                "WHERE tenant_id=? AND order_id=?")
                .addPositionalValues(tenant, orderId)
                .build()
        ).one();

        assertNotNull(row);
        assertEquals("CONFIRMED", row.getString("status"));
        assertEquals(2L, row.getLong("version"));
    }
}
```

This test proves **versioned CAS on the current table** against a configured test cluster. It does **not** by itself prove history and current are atomic, does not perform multi-node fault injection, and does not verify the app's replay pipeline. Add tests with out-of-order `v3`/`v4` events and projector restarts.

### 17.3. Testing Late Events

Scenario:

1. Seed current v1.
2. Append history v2 and v3 with fixed IDs.
3. Attempt to project v3 while current is v1 → `IF version=2` returns false; flag gap.
4. Project v2 → succeeds.
5. Project v3 → succeeds.
6. Resend v2 → current remains unchanged.
7. Query history by bucket and confirm no second logical record was created.
8. Query current by full key and verify v3, status, and `last_event_id`.

Never assert “v3 must succeed immediately because it has the highest `occurredAt`” when the protocol requires contiguous versions.

## 18. Performance and Operational Metrics

Two tables speed up reads at the cost of extra writes and synchronization responsibility.

| Group | Metrics / Checks |
| --- | --- |
| Current reads | p50/p95/p99 latency by `(tenant_id, order_id)`, error rate, CL. |
| History reads | Page size, rows per bucket, buckets/query, bytes read, tombstones. |
| Writes | Write amplification, p95/p99 latency, LWT contention, timeouts, retries. |
| Projection | `current.version` vs. latest source version, lag seconds, backlog, DLQ. |
| Correctness | Duplicate events, missing versions, conflicting payloads at same version, lingering gaps. |
| Storage | Partition sizes, SSTable counts, compaction, disk growth, TTL expirations. |
| Recovery | Replay duration, backlog after node downtime, repair/checkpoint progress. |
| Security | Cross-tenant queries, consumer permissions, history access audits. |

**Never measure throughput of a single `SELECT` by order ID and assume the history table handles production load.** Real workloads may read 30 days across multiple buckets or orders with bursts of same-millisecond events; benchmark the real access patterns.

### 18.1. When Is a Third Table Needed?

If the product needs “all orders of this tenant that transitioned to `SHIPPED` today”, neither existing table **has a suitable primary key** for that query. Never add `ALLOW FILTERING` on current.

You can design a table keyed by `(tenant_id, status, day)` with suitable clustering and a **dedicated projection pipeline**, though it increases write amplification and must delete/move rows as status changes. Only add a third read path when the query and SLA clearly justify it.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing only history and scanning all time for “latest” | Costly, hard multi-bucket paging | Dedicated current table by full key |
| Storing only current without logs/snapshots | Cannot audit or rebuild history | Define event logs, retention, and replay |
| Partitioning history solely by `tenant_id` | Large tenants create hot/wide partitions | Bucket by order/time and measure load |
| Using `occurred_at` as business version | Clock skew/out-of-order events regress current | Monotonically increasing per-aggregate version |
| Generating new `event_id` or `event_day` on retry | One event turns into multiple rows | Immutable keys across retries |
| Using plain `INSERT` thinking it deduplicates automatically | Same full key gets overwritten silently | Idempotency contract or `IF NOT EXISTS` where needed |
| Ignoring all `IF NOT EXISTS=false` cases | Masks same-key conflicting payloads | Compare payloads / monitor conflicts |
| Using only `IF EXISTS` for current updates | Fails to stop stale versions | CAS `IF version=?` |
| Unconditional `UPDATE` on current during replay | Backfills/old events regress current | Version CAS, watermarks, and reconciliation |
| Treating logged batches like SQL transactions | Readers see partial writes; timeouts stay unknown | Durable workflows and repair |
| Giving current the same short TTL as history | Version/status disappear prematurely | Distinct TTL policy per table |
| Setting history TTL while promising full-history rebuilds | Old events expire; replays miss data | Snapshots/archives/checkpoints |
| Querying multiple buckets expecting global CQL `ORDER BY` | No automatic cross-partition sort | Bounded application-level merge/paging |
| Applying v5 when current is v3 without checking gaps | Corrupts deltas/state machines | Process v4 first or use an explicit latest-state protocol |
| Omitting tenant auth checks when reading by `orderId` | Cross-tenant status/history leaks | Enforce permissions, keys, and scoped cursors |
| Polling/replaying without deadlines | Backlogs, retry storms, hot partitions | Bounded concurrency, DLQ, observability |

## 20. Scenario Exercises

**A — Key Design.** An order emits 20 events/day; the API always reads one day of history. Why is `PRIMARY KEY ((tenant_id, order_id, event_day), occurred_at, event_id)` better than keying only by `tenant_id`?

**B — Current.** Why not fetch current by running `ORDER BY occurred_at DESC LIMIT 1` on every page load? What happens once history splits across daily buckets?

**C — Late Arrival.** Current is `version=6`, and event `version=5` arrives late. Should `v5`'s status overwrite current?

**D — Missing Version.** Consumer receives `v9` while current is `v7`. If events describe deltas, why shouldn't it jump straight to `v9`?

**E — Duplicate Event.** An event keeps `event_id` intact yet retries with a new `occurred_at`. Does Cassandra guarantee the same full key so two rows are avoided?

**F — Dual-Write Timeout.** History insert succeeds, then current CAS times out. Can you claim current has not updated? What must you reconcile?

**G — Batches.** Does a logged batch writing both tables create a transactional snapshot for all readers? If not, what architecture recovers current after crashes?

**H — TTL.** History TTL is 90 days while current is retained long-term. After 120 days, can current be rebuilt completely from live history alone?

**I — One Order or Two Orders?** Event `v5` has an earlier `occurred_at` than `v4` due to a skewed device clock. How will chronological history and versioned current differ?

**J — Adding a New Query.** You need all `SHIPPED` orders for a tenant today. Can the two existing tables answer this without wide scans? What must be weighed?

**K — Backfill.** While a backfill reaches `v100`, a live worker advances to `v105`. Why is `UPDATE current SET version=100` dangerous?

**L — Testing.** `UPDATE ... IF version = 7` returns `[applied]=false`. Can you conclude Cassandra failed? Which causes must be distinguished?

### Answer Hints

1. Each partition isolates one order within one daily bucket, curbing hot partitions and enabling clustering-ordered reads.
2. Daily-bucketed history has no global order across partitions; the current table gives one stable row per key.
3. No. Keep current at `v6` and recognize the duplicate/late event; the event may still live in history.
4. Transition `v8` may be missing, leading to invalid state-machine steps or wrong deltas.
5. No. The full key changed, creating another row. Keep every key component immutable and enforce event-uniqueness protocols.
6. No. A timeout can happen after CAS applied. Read current version, `last_event_id`, and status and reconcile before retrying.
7. There is no general cross-partition isolation; use durable event sources, idempotent projectors, replay/checkpoints, and reconciliation.
8. Not necessarily. Older events expired via TTL; snapshots, archives, or another source log are needed.
9. History ordered by `occurred_at` may display `v5` out of business sequence relative to `v4`, whereas current must advance strictly by `aggregate_version`.
10. Neither table is designed for that query; add a query table keyed by status/tenant/day or a suitable index after measuring sync costs.
11. Unconditional writes regress state; use version CAS or staged rebuilds/watermarks.
12. No; it could be a duplicate, stale event, gap, missing row, or a concurrent writer that just committed. Read state/version to classify.

**Key takeaway:** History and current are **two views optimized for two distinct queries**. History uses bucketed partition keys + clustering to record transitions over time; current uses the entity's full key to serve immediate latest-state reads. Enforce **stable event identity, explicit version ordering, late-event handling, and LWT when preventing overwrites**. The two tables never synchronize atomically on their own: reliability requires choosing a source of truth, organizing projections/replays/reconciliation, aligning TTLs, and monitoring both read latency and **projection lag**.

### Versioned References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/index.html)
- [Apache Cassandra — CQL DML, Conditional Updates](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Time Window Compaction Strategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra — Repair and Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/mapping.html)
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — Repository Support](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)
