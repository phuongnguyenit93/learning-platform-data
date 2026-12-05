# Equal-Timestamp Writes, Deletions, and Conflict Cases

## 1. Why Might a Later Write Still Not Win?

In **Spring Data Cassandra**, applications commonly write data through `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, or `CqlSession`. These APIs handle entity mapping, parameter binding, and CQL execution, yet they **do not change Apache Cassandra's conflict resolution mechanism**.

Cassandra distributes a partition across replicas. Replicas can receive mutations in **different orders** due to network latency, transient errors, or retries. To converge on a single final state during reconciliation, Cassandra uses what is commonly called **last-write-wins (LWW)** based on each value's **write timestamp**; this is not necessarily when the HTTP request completed or the order in which a user observed the operations.

Three central scenarios:

1. Two updates to the **same cell** carry different timestamps: the value with the larger timestamp normally wins.
2. Two updates to the **same cell** carry the **exact same timestamp**: Cassandra applies deterministic tie-breaking rules, **not arrival order**.
3. One operation is a **delete**: Cassandra writes a tombstone with a timestamp; tombstones can shadow older values, including taking precedence over live values when timestamps match.

```mermaid
flowchart TD
    A["Two mutations on the same key/column"] --> B{"Compare write timestamps"}
    B -->|"tA > tB"| C["Mutation A wins"]
    B -->|"tB > tA"| D["Mutation B wins"]
    B -->|"tA = tB"| E{"Does a tombstone conflict with a live value?"}
    E -->|Yes| F["Tombstone wins"]
    E -->|No| G["Deterministic tie-break rule for live values"]
    F --> H["Observed result after reconciliation"]
    G --> H
    C --> H
    D --> H
```

This is the foundational model for **values/cells at the same location**. Whole-row deletes, partition deletes, range tombstones, and collections have their own applicability rules; never assume every mutation reduces to a simple scalar comparison.

**Lesson objectives:** distinguish event time from write timestamp, understand equal-timestamp arbitration, explain `DELETE`/TTL/tombstones, write correct CQL/Java Driver code, and design controlled retries, consistency, and data reconciliation.

## 2. Two "Timestamp" Concepts That Are Not the Same

Suppose we have this table:

```sql
-- Use SimpleStrategy and RF=1 only for a single-node local Cassandra.
CREATE KEYSPACE IF NOT EXISTS orders_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS orders_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    note text,
    updated_at timestamp
);
```

In this table, `updated_at timestamp` is **a CQL data column**. It stores a point in time chosen by the application and typically maps to `java.time.Instant`. Separately, every value written in Cassandra carries a **write timestamp** used for conflict resolution.

| Concept | Nature | Typical precision / unit | What is it used for? |
| --- | --- | --- | --- |
| `updated_at timestamp` | Value of **a CQL column** | CQL `timestamp` represents **milliseconds** since Unix epoch | Business display/sorting if key and query allow |
| Mutation write timestamp | Metadata used when reconciling values | **Microseconds** since Unix epoch | Selecting the winning change under LWW |
| `WRITETIME(status)` | CQL function returning write metadata of the live cell | **Microseconds** | Diagnosing which write is currently winning |
| `USING TIMESTAMP 123...` | Specifies write timestamp in supported DML | **Microseconds** | Explicitly assigning write version at mutation level |
| `timeuuid` | UUID v1 type with an embedded time component | Not a cell's write timestamp | Time-ordered clustering key / identifier |

A statement can store `updated_at = '2026-11-25T10:00:00Z'` while being written with a different write timestamp. **Cassandra does not use the `updated_at` column value to pick the winning mutation.** Nor can you assume a `timeuuid`'s timestamp automatically governs reconciliation on regular columns.

### 2.1. Inspecting Timestamps with `WRITETIME`

```sql
INSERT INTO orders_lab.orders_by_id
    (order_id, status, updated_at)
VALUES (
    11111111-1111-4111-8111-111111111111,
    'PENDING',
    '2026-11-25T10:00:00Z'
);

SELECT order_id, status, updated_at,
       WRITETIME(status) AS status_write_us,
       WRITETIME(updated_at) AS updated_at_write_us
FROM orders_lab.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

`status_write_us` and `updated_at_write_us` are write metadata for **two separate cells**, not two business times. They may match if written in the same mutation, and diverge after separate updates.

`WRITETIME` is not a way to read the timestamp of a **primary key** or **counter**. Never call `WRITETIME(order_id)` to measure "order creation time." When a column has no live value, was deleted, or expired via TTL, `WRITETIME` for that cell can be `null`; it does not expose a full history of past mutations.

### 2.2. Default Write Timestamp Sources

Depending on the **Java Driver, timestamp generator, session configuration, and Cassandra version**, timestamps may be assigned client/driver-side or by the coordinator. In Java Driver 4.x, a timestamp generator emits statement timestamps unless overridden by the application; never assert that **every** default operation always uses the server's clock.

Instead of guessing one universal source, verify in practice:

- Which **driver timestamp generator** is the application using?
- Is `USING TIMESTAMP` in CQL or `.setQueryTimestamp(...)` on the statement used?
- Are different writers time-synchronized (NTP/chrony) and following the same policy?
- Is any writer trying to set timestamps from old event times or using the wrong unit?

## 3. LWW Rules When Timestamps Differ

For a regular column, a simple example:

```text
Same (order_id, status)

Writer A: status = PENDING, write timestamp = 100
Writer B: status = PAID,    write timestamp = 200

Reconciliation result: PAID (timestamp 200 wins)
```

If mutation A arrives at a replica over the network **after** mutation B, it still does not automatically overwrite B, because timestamp 100 is lower than timestamp 200.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant R as Replica
    B->>R: status=PAID, timestamp=200
    R-->>B: ACK
    A->>R: status=PENDING, timestamp=100 (arrives late)
    Note over R: Keep PAID due to larger timestamp
```

**LWW does not mean "whichever repository method ran last wins."** With timeouts, network delays, skewed client clocks, or manual timestamps, Java call order can differ from data version order.

### 3.1. Cassandra Reconciles Per Cell, Without Locking the Whole Entity

Suppose the same row receives:

| Cell | Mutation A | Mutation B | Winning value |
| --- | --- | --- | --- |
| `status` | `PENDING @ 100` | `PAID @ 200` | `PAID` |
| `note` | `note A @ 300` | `note B @ 250` | `note A` |
| `total_amount` | `100000 @ 120` | Does not write this cell | `100000` |

A single row can **combine cells from different mutations**. Do not treat `repository.save(entity)` as a transactional row-wide snapshot/version like JPA with MVCC. Cassandra applies timestamps and markers at finer granularity; multi-cell mutations and collections/tombstones follow specific rules.

This matters especially when a service transitions order status and writes `updated_at` in two separate places: a read can observe an unintended combination when writers compete or use incorrect timestamps.

## 4. Equal-Timestamp Writes: Deletes Win, Live Values Tie-Break

**Equal timestamps do not mean "keep the old value."** Cassandra requires replicas to converge even when they receive mutations in different orders. According to the Apache Cassandra FAQ:

1. **If one mutation is a delete/tombstone, the delete takes precedence over an insert/update with the same timestamp** in the conflicting scope.
2. **If both are different live values**, the system applies a deterministic rule to choose one value; Apache documentation states that the lexicographically greater value wins. This order depends on the type's internal byte representation/comparison, **not** HTTP request order, ACK timing, or business priority.

| Two changes to the same cell | Timestamps | Basic outcome |
| --- | --- | --- |
| `status='PENDING'` and `status='PAID'` | 100, 200 | `PAID` wins due to larger timestamp |
| `status='PAID'` and `status='PENDING'` | 200, 100 | `PAID` wins even if `PENDING` arrives later |
| `status='ALPHA'` and `status='BETA'` | 200, 200 | Deterministic tie-break between live values; **not arrival order** |
| `status='PAID'` and tombstone deleting `status` | 200, 200 | **Tombstone wins** |
| Tombstone `status @ 200` and write `status='PAID' @ 201` | 200, 201 | Newer write with higher timestamp makes cell live again |
| Tombstone `status @ 200` and write `status='PAID' @ 199` | 200, 199 | Older write is shadowed by the tombstone |

**Never turn lexicographical tie-breaking into a business rule.** You cannot guarantee "`PAID` beats `CANCELLED`" by naming statuses so one string compares higher. Data encoding, types, deletes/TTL, and storage details make any such assumption fragile and unmaintainable. When state transitions require strict ordering, use business conditions and appropriate LWTs.

### 4.1. Why Can Equal Timestamps Happen?

- Two writers derive the exact same timestamp from a shared event.
- Two requests pin a timestamp for idempotent retries yet carry **different values**.
- Two processes generate timestamps with insufficient clock resolution or buggy timestamp logic.
- A legacy import/backfill assigns timestamps from a rounded source.
- An application manually sets identical timestamps across statements to "sync" read models.

Drivers may include mechanisms to reduce timestamp collisions within a session, yet **cannot** guarantee global uniqueness or ordering across all processes and datacenters by default.

## 5. CQL Practice: Observing Equal Timestamps and Tombstones

These experiments use **fresh IDs**, run only in a lab environment, and avoid future timestamps. In these examples, timestamps are **microseconds since Unix epoch**. Never copy these literal numbers into production.

### 5.1. Two Writes with the Same Timestamp but Different Values

```sql
-- Use an order_id never previously written in the lab keyspace.
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000000
SET status = 'ALPHA'
WHERE order_id = 55555555-5555-4555-8555-555555555555;

UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000000
SET status = 'BETA'
WHERE order_id = 55555555-5555-4555-8555-555555555555;

SELECT status, WRITETIME(status) AS status_write_us
FROM orders_lab.orders_by_id
WHERE order_id = 55555555-5555-4555-8555-555555555555;
```

Between two live values, the result is chosen by the tie-breaking rule — **not a promise that whichever statement ran second wins**. Try reversing the order of the two commands on **another fresh ID**, rather than rewriting with an old timestamp onto a row that already has higher timestamps and drawing a wrong conclusion.

### 5.2. Writing and Deleting at the Exact Same Timestamp

```sql
-- New key, separate from the previous experiment for clear observation.
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000100
SET status = 'READY'
WHERE order_id = 66666666-6666-4666-8666-666666666666;

DELETE status
FROM orders_lab.orders_by_id
USING TIMESTAMP 1770000000000100
WHERE order_id = 66666666-6666-4666-8666-666666666666;

SELECT status, WRITETIME(status) AS status_write_us
FROM orders_lab.orders_by_id
WHERE order_id = 66666666-6666-4666-8666-666666666666;
```

The tombstone deleting `status` shares the exact same timestamp as the live value `READY`, so **`READY` is no longer read as a live cell**. If the row has no other live cells left, `SELECT` may return **zero rows** rather than a row with `status = null`. `WRITETIME` of a deleted value is not a reliable deletion-time audit history.

Read back after writing with a **higher** timestamp:

```sql
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000101
SET status = 'PAID'
WHERE order_id = 66666666-6666-4666-8666-666666666666;

SELECT status, WRITETIME(status) AS status_write_us
FROM orders_lab.orders_by_id
WHERE order_id = 66666666-6666-4666-8666-666666666666;
```

`PAID` becomes readable because the new write timestamp **exceeds the tombstone's timestamp**. This does not mean the tombstone is immediately purged physically; Cassandra still runs compaction and garbage collection separately.

### 5.3. Trying a Write Older Than the Tombstone

On a new key:

```sql
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000200
SET status = 'ORIGINAL'
WHERE order_id = 77777777-7777-4777-8777-777777777777;

DELETE status FROM orders_lab.orders_by_id
USING TIMESTAMP 1770000000000300
WHERE order_id = 77777777-7777-4777-8777-777777777777;

-- Arrives later in execution time, yet with a lower timestamp than the delete.
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000250
SET status = 'LATE_ARRIVAL'
WHERE order_id = 77777777-7777-4777-8777-777777777777;
```

`LATE_ARRIVAL` arriving later cannot beat the tombstone at `1770000000000300`. Whether a new value becomes live depends on **timestamps**, not when `execute` was called.

## 6. `DELETE` Is Not Instant Physical Removal

A delete operation in Cassandra writes a **tombstone** representing the deleted data scope. Tombstones are replicated and participate in reconciliation so replicas still holding old values do not "resurrect" them after network outages.

Common deletion forms:

| CQL | Logical scope | What to watch out for |
| --- | --- | --- |
| `DELETE note FROM orders_by_id WHERE order_id = ?` | Deletes only column `note` | Other columns can remain |
| `DELETE FROM orders_by_id WHERE order_id = ?` | Deletes the entire row by key | Writes a row-level tombstone |
| `DELETE FROM events_by_device_day WHERE device_id = ? AND day_bucket = ?` | Deletes the device/day **partition** if keyed as shown | Much broader than deleting one event |
| `DELETE ... WHERE partition_key = ? AND clustering_key >= ?` | Can create a clustering-range deletion marker if supported | Risk of deleting many rows and creating range tombstones |
| `UPDATE ... SET note = null WHERE ...` | Can create a logical cell deletion | Not the same as omitting `note` from `UPDATE` |
| Column `TTL` expiration | Value becomes expired / non-live | Can generate tombstones and compaction overhead |

**A tombstone is not a normal data row.** A `SELECT` reads only live values after reconciliation; Cassandra does not return deletion history directly as rows in business queries.

### 6.1. Deleting a Row vs Deleting a Partition by Exact Primary Key

Example event table:

```sql
CREATE TABLE IF NOT EXISTS orders_lab.events_by_device_day (
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

```sql
-- Delete a single event supplying the full row key.
DELETE FROM orders_lab.events_by_device_day
WHERE device_id = 88888888-8888-4888-8888-888888888888
  AND day_bucket = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = 99999999-9999-4999-8999-999999999999;

-- Delete the entire partition for that device on that day.
DELETE FROM orders_lab.events_by_device_day
WHERE device_id = 88888888-8888-4888-8888-888888888888
  AND day_bucket = '2026-11-25';
```

These two statements differ dramatically in scope: the second deletes **every event of the day** for that device. In services, name methods explicitly like `deleteEvent` vs `deleteDeviceDayPartition`, with matching authorization and validation.

### 6.2. Tombstones with the Same Timestamp as New Writes

Suppose an entire partition was deleted at timestamp `T`. A subsequent insert with write timestamp **less than or equal to `T`** will not make shadowed values reappear within the tombstone's range. This easily happens during historical data imports or when a writer has **clock skew**.

Never conclude "Cassandra lost data" simply because an `INSERT` returned success yet `SELECT` shows nothing. Check timestamps, tombstones, permissions, and consistency before hammering retries.

## 7. `gc_grace_seconds`, Compaction, and Resurrected (*Zombie*) Data

Cassandra must keep tombstones long enough for temporarily disconnected replicas to learn that data was deleted. A critical operational setting is **`gc_grace_seconds`** on the table.

```text
Replica A       Replica B       Replica C (offline)
    X               X                X
    |               |
  DELETE          DELETE             (missed delete)
    T               T                X
    |               |                |
    +---- repair/reconcile ----------+
                 T can propagate to C
```

If replica C stays offline too long while tombstones on A/B are purged, when C returns with old data the cluster may no longer have markers indicating that data was deleted. The result can be **zombie data**: deleted data reappearing.

### 7.1. Lifecycle Mechanics

1. `DELETE` writes a tombstone with a timestamp.
2. Reads/reconciliation use the tombstone to shadow older values in its scope.
3. Repair, hinted handoff, and other sync mechanisms propagate mutations to replicas depending on cluster state.
4. Only after meeting grace/repair conditions can **compaction** purge the tombstone and shadowed data.
5. **Passing `gc_grace_seconds` does not mean immediate physical deletion**; compaction schedules and data-safety conditions still apply.

**Never lower `gc_grace_seconds` to 0 just to reduce tombstone counts** without a repair plan, bounded node downtime, proper replication topology, and operational policies suited to your Cassandra version. Certain versions/strategies optimize append-only time-series workloads, but must be evaluated rigorously rather than copied blindly from blogs.

### 7.2. Tombstone Overhead on Reads

A partition holding millions of deleted/TTL-expired cells causes read paths to burn CPU and I/O filtering out dead data. An API returning only **20 rows** does not prove Cassandra scanned only 20 cells.

Mitigation approaches:

- Avoid collections that are repeatedly updated/deleted and unbounded partitions.
- Design query-driven **time buckets**; bound the time range per API query.
- Match TTL/retention to data lifecycle instead of enabling TTL arbitrarily on every cell.
- Monitor tombstone warnings, p95/p99 latency, compaction, partition sizes, and rows/bytes scanned.
- Maintain regular repair schedules and watch for long-running node outages.

## 8. TTL and Overwrites: Expiration Time Differs from Write Timestamp

`USING TTL` sets the lifetime of the written value, not an arbitration timestamp:

```sql
UPDATE orders_lab.orders_by_id
USING TTL 3600
SET note = 'Temporary data'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

`note` is given a lifetime of roughly one hour. Once expired, it is no longer live and is handled via expiry/tombstone mechanics. **TTL does not mean the whole row disappears immediately** if other columns remain live.

You can inspect remaining TTL:

```sql
SELECT note, TTL(note) AS remaining_seconds,
       WRITETIME(note) AS note_write_us
FROM orders_lab.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Rules to keep in mind:

- Rewriting the same cell with a larger timestamp and a new TTL can alter both the value and expiration lifecycle.
- An expired cell behaves like deleted data during reconciliation; do not expect older writes to reappear automatically.
- Per-column TTLs can differ; a single row read can combine live cells and expired cells.
- On **counters**, Cassandra does not support `USING TTL` or `USING TIMESTAMP` like regular columns.
- For multi-cell collections and UDTs, TTL/tombstone details depend on storage representation; never assume an entire collection shares one uniform timestamp or TTL.

If a client uses a past timestamp to rewrite `note` after `note`'s TTL has expired, the new mutation can be shadowed by the expiration marker/tombstone. Reading `WRITETIME` on non-live values cannot reconstruct the full change history.

## 9. Explicit Timestamps: CQL and Java Driver

### 9.1. `USING TIMESTAMP` in CQL

Supported DML operations allow explicit timestamps:

```sql
UPDATE orders_lab.orders_by_id
USING TIMESTAMP 1770000000000400
SET status = 'PAID'
WHERE order_id = 44444444-4444-4444-8444-444444444444;

INSERT INTO orders_lab.orders_by_id (order_id, status)
VALUES (44444444-4444-4444-8444-444444444444, 'SHIPPED')
USING TIMESTAMP 1770000000000401;

DELETE status FROM orders_lab.orders_by_id
USING TIMESTAMP 1770000000000402
WHERE order_id = 44444444-4444-4444-8444-444444444444;
```

Numbers like `1770000000000400` are **microseconds**, not milliseconds. Mistakenly entering milliseconds yields a value **1,000x smaller in magnitude**, pushing it far into the past and causing unexpected write behavior.

Do not assume **every** statement accepts `USING TIMESTAMP`: counter updates and conditional DML/LWT have their own restrictions. When an operation requires compare-and-set, **do not mix manual timestamps with LWT** without verifying what Cassandra's API/CQL supports.

### 9.2. `BoundStatement.setQueryTimestamp(...)`

Java Driver 4.x supports setting query timestamps via statement options so you can **keep CQL templates fixed**:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class OrderTimestampWriter {

    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public OrderTimestampWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare("""
            UPDATE orders_lab.orders_by_id
            SET status = ?
            WHERE order_id = ?
            """);
    }

    public void writeStatusWithTimestamp(
            UUID orderId, String status, long timestampMicros) {
        BoundStatement statement = updateStatus.bind(status, orderId)
            .setQueryTimestamp(timestampMicros);
        session.execute(statement);
    }
}
```

`timestampMicros` is passed in **microseconds since Unix epoch**; include the unit in variable names so callers never pass milliseconds by mistake. Never create a new `CqlSession` per write; inject the session managed by Spring Boot/Spring Data Cassandra.

**Precedence to remember:** if CQL contains `USING TIMESTAMP` while the statement also calls `.setQueryTimestamp(...)`, **CQL `USING TIMESTAMP` takes precedence**. Avoid setting both on the same request to prevent confusion while debugging.

### 9.3. Converting `Instant` to Microseconds Safely

Java `Instant` has nanosecond resolution; CQL `timestamp` values store milliseconds, whereas query timestamps are expressed in microseconds. An arithmetic conversion:

```java
import java.time.Instant;

static long toEpochMicros(Instant instant) {
    return Math.addExact(
        Math.multiplyExact(instant.getEpochSecond(), 1_000_000L),
        instant.getNano() / 1_000L
    );
}
```

This code **only explains units and conversion**; it does not mean you should always use event time for write timestamps. Two events sharing the same `Instant`, late-ingested data, or skewed device clocks can still create unwanted conflicts. Keep `created_at`/`occurred_at` as **domain time**, and govern write timestamps via a clear persistence policy.

## 10. Spring Data Cassandra: `save`, Partial Updates, and Conflicts

A simple entity:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("note")
    private String note;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderById() {
    }

    // Constructor, accessors, and business methods per project conventions.
}
```

Repository:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Modifying
    @Query("UPDATE orders_by_id SET status = ?1 WHERE order_id = ?0")
    void setStatus(UUID orderId, String status);

    @Modifying
    @Query("DELETE note FROM orders_by_id WHERE order_id = ?0")
    void removeNote(UUID orderId);
}
```

These methods run CQL queries by primary key. They **do not** automatically implement optimistic locking, check prior status versions, or enforce `PENDING -> PAID` when two writers compete.

| Write approach | Benefit | Risk to recognize |
| --- | --- | --- |
| `repository.save(entity)` | Convenient when truly saving an entity | Can write multiple cells per mapping; not an automatic versioned transaction |
| `@Modifying @Query("UPDATE ... SET status...")` | Explicitly targets the cell to modify | Still an unconditional upsert; LWW still applies |
| `CassandraTemplate.update(Query, Update, Entity.class)` | Entity-mapped partial update | Must query by exact key and check API per version |
| `CqlSession + BoundStatement` | Controls `USING TIMESTAMP`, request options, and results | Manually responsible for CQL/binds and avoiding unintended CL/transactions |
| CQL `IF status = ?` (LWT) | Checks concurrent update preconditions within supported scope | Extra cost and requires handling `[applied]`/timeouts |

**Never read an entity with only a few columns populated and then `save` it back** to change one field. Default/null values on unloaded fields can trigger unwanted changes, and write timestamps of affected cells will interact independently. Use keyed **partial updates** when modifying only a few columns.

### 10.1. A Single `save` Does Not Enforce Business State Order

Example:

```text
Request A: transition PENDING -> PAID
Request B: transition PENDING -> CANCELLED
```

If the service simply calls `repository.save(...)` in both requests, the final status can be decided by timestamps/tie-breaking instead of the rules:

```text
PENDING -> PAID      allowed
PENDING -> CANCELLED allowed
PAID    -> CANCELLED must be rejected
```

If this invariant is mandatory, enforce the condition inside the database within an appropriate scope rather than inferring safety from service call order.

## 11. LWT When Business Preconditions Matter, Not Tie-Breaking

CQL provides **lightweight transactions (LWT)** for conditional operations:

```sql
UPDATE orders_lab.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'PENDING';
```

A valid result contains `[applied]` indicating whether the condition held at execution time. `[applied] = false` is not a network error; it means another writer likely changed the status first.

Java Driver example:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class ConditionalOrderStatusWriter {

    private final CqlSession session;
    private final PreparedStatement markPaid;

    public ConditionalOrderStatusWriter(CqlSession session) {
        this.session = session;
        this.markPaid = session.prepare("""
            UPDATE orders_lab.orders_by_id
            SET status = ?
            WHERE order_id = ?
            IF status = ?
            """);
    }

    public boolean markPaidIfPending(UUID orderId) {
        return session.execute(
            markPaid.bind("PAID", orderId, "PENDING")
        ).wasApplied();
    }
}
```

LWT uses **serial consistency** for the conditional phase within supported scope alongside normal consistency for the related write. Never try combining `USING TIMESTAMP` or `.setQueryTimestamp(...)` with an LWT to control version ordering: conditional operations do not support arbitrary custom timestamps like regular DML.

**LWT does not turn multiple denormalized tables into an RDBMS ACID transaction.** If order status also lives in `orders_by_customer_day`, the application service still needs to synchronize and reconcile that read model.

## 12. Retries, Future Timestamps, and Clock Skew

### 12.1. Timeout Does Not Prove the Mutation Was Not Written

```text
Client                   Coordinator / replica
   |  UPDATE status=PAID    |
   |----------------------->|
   |      Some replicas wrote it
   X  response timeout/lost |
   |                        |
   |  Retry                 |
   |----------------------->|
```

On timeout, the client does not always know whether the request applied. Retry rules must reflect **idempotency** and business goals:

- `UPDATE status='PAID' WHERE order_id=?` with a fixed ID can be idempotent in **desired value** if there are no competing writers, though not guaranteed under all timestamp/TTL scenarios.
- `INSERT` generating a fresh UUID on every retry can create **two** business orders.
- `counter = counter + 1` is **not idempotent**; retries can double-increment.
- Appending to a `list` is not idempotent by default.
- `DELETE` on the same key may repeat the deletion intent, yet new timestamps and concurrent writes must be evaluated.
- LWT timeout leaves the **applied outcome unknown**, and must never be assumed to be `false`.

Never attach `.setIdempotent(true)` to every statement merely to make the driver retry aggressively: that flag is an **application assertion**, not proof that the operation is safe.

### 12.2. Timestamps Set in the Future

If a writer sets a write timestamp **far in the future**, subsequent normal writes with lower timestamps can repeatedly **lose**. The database does not "wait until that future time to apply writes"; it compares numeric timestamps immediately during reconciliation.

Typical symptoms:

- `UPDATE` reports success, yet `SELECT` still returns the old status.
- `WRITETIME(status)` shows an abnormally high write timestamp on the current value.
- Only certain columns "refuse to update," while others keep changing.
- An import/backfill job or a client with a ms/µs unit bug ran shortly before the issue appeared.

**Never fix this by adding an even larger timestamp.** That just creates more corrupted-timestamp data. Instead, identify the offending writer, fix its time configuration, classify affected records, and run a controlled remediation plan.

### 12.3. Clock Synchronization Still Matters

When different clients/servers generate timestamps, clock skew can make a later mutation appear **older**. Synchronizing system clocks (via NTP/chrony), using timestamp generators with clear behavior, monitoring write timestamps, and avoiding blindly setting mutation timestamps from domain event times are vital safeguards.

Never use a `WRITETIME` number to deduce exact HTTP latency or absolute commit time across every replica. It is write-ordering metadata, not a request trace.

## 13. Does Consistency Level Change Win/Loss Rules?

**No.** `LOCAL_ONE`, `LOCAL_QUORUM`, and other levels specify **replica acknowledgment requirements**, without altering reconciliation order by write timestamps and tombstones.

With RF=3 in a single datacenter, `LOCAL_QUORUM` requires a majority of local replicas to respond. A successful quorum write followed by a quorum read on the same key guarantees replica intersection, reducing stale-read risk under normal conditions. However:

1. A write with a timestamp lower than a tombstone **does not win** merely because it used `LOCAL_QUORUM`.
2. Two writers using equal timestamps still trigger tie-breaking even when both are ACKed.
3. Quorum **does not** protect state from a writer sending future timestamps or invalid business transitions.
4. Another denormalized table may still be out of sync even when both tables are read at quorum.
5. `LOCAL_ONE` can observe unsynchronized replica data; distinguish **stale replicas** from **mutations losing by timestamp**.

Therefore, when a value "won't change," do not immediately raise CL. Check all three areas: **key/query**, **timestamps/tombstones**, and **replicas/consistency**.

## 14. Multi-Table Query Sync and Deleting Data

Suppose an order appears in two read models:

```sql
-- Detail lookup by order_id
-- orders_lab.orders_by_id(order_id PRIMARY KEY, ...)

-- Listing orders by customer and day
CREATE TABLE IF NOT EXISTS orders_lab.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

When cancelling or deleting an order, the application service must handle:

1. The authoritative **source of truth** for state/deletion per business rules.
2. Complete primary keys to delete rows from **each** table.
3. Stable IDs/idempotency keys so retries do not create new business records.
4. Partial failures: deleted from lookup table while still present in customer list, or vice versa.
5. Tombstone retention windows, repair schedules, and potentially offline replicas.
6. Data in backups, caches, search indices, or downstream systems if compliance/deletion requires it.

```text
OrderDeletionService
    ├── authorize + determine required keys
    ├── mark deletion / business state in source of truth
    ├── remove from orders_by_customer_day
    ├── remove or tombstone orders_by_id
    ├── retry and reconcile partial failures
    └── audit outcome / expose suitable API status
```

Never force an arbitrary shared write timestamp across all tables pretending it creates an **atomic transaction**. Independent read models can fail at different moments. Spring's `@Transactional` does not create cross-table Cassandra ACID transactions; batches and LWTs have their own scopes/limits and do not replace business synchronization design.

In event-driven workflows, clarify what happens when replaying an old event: replays must be **idempotent and state-checked**, never overwriting newer states with old timestamps or resurrecting deleted records.

## 15. Testing to Reproduce Conflicts

### 15.1. Single-Node Lab: Testing Timestamps and Tie-Breaking

A single node suffices to verify the logical rules in Section 5:

1. Create keyspace/table `orders_lab.orders_by_id`.
2. Write two different values at the same timestamp, then read `WRITETIME`.
3. On a fresh ID, write `status` and delete `status` at the exact same timestamp.
4. Rewrite `status` with a timestamp higher than the tombstone, then test a lower timestamp on another test ID.
5. Test two fields with independent write timestamps to observe composite rows.
6. Test a column with `TTL 2` seconds, reading before/after expiry; do not confuse expiration time with compaction time.

Results validate **semantics**, and cannot extrapolate timeout, repair, quorum, or zombie behaviors of a multi-replica cluster from an RF=1 lab.

### 15.2. Java Driver and Spring Data Integration Tests

A test can look like:

```java
UUID id = UUID.randomUUID();
long t = 1770000000000500L;

writer.writeStatusWithTimestamp(id, "DRAFT", t);
writer.writeStatusWithTimestamp(id, "PAID", t + 1);

var row = session.execute(
    session.prepare("""
        SELECT status, WRITETIME(status) AS wt
        FROM orders_lab.orders_by_id
        WHERE order_id = ?
        """).bind(id)
).one();

assert row != null;
assert "PAID".equals(row.getString("status"));
assert row.getLong("wt") == t + 1;
```

This snippet **illustrates the test body** with `writer` and `session` supplied by test fixtures. In real projects, use JUnit/AssertJ, seed isolated data per test, assert nullability explicitly, and avoid relying on pre-existing timestamps on the same ID from prior tests.

Additional tests:

- Update via `@Modifying @Query` by primary key, then read back via `CqlSession`/`WRITETIME`.
- Partial update of one column without accidentally modifying other columns.
- Column `DELETE` vs row/partition `DELETE`.
- LWT `IF status = ...` covering `wasApplied() == true/false` and separate timeout cases.
- Retries after timeouts with stable IDs, never generating fresh UUIDs for the same request.
- Reads across multiple consistency levels when running an actual multi-RF cluster.

### 15.3. Multi-Replica Tests: Deletions and Repair

To test divergent replicas or zombie risks, use a **multi-node/replica** environment:

1. Use appropriate replication and verify partition replicas.
2. Write a row and verify on a healthy cluster.
3. Intentionally isolate one replica **in a test environment**, and execute a delete at an appropriate consistency level.
4. Restore the replica; observe hinted handoff/repair and read outcomes after convergence.
5. Verify repair schedules and node-outage handling **without** shortening grace windows or deliberately creating zombies in production.
6. Measure read latency with heavy tombstones, compaction, and keyed pagination.

A single RF=1 container integration test does not prove deletion durability under RF=3 or quorum properties.

### 15.4. Outcome Verification Matrix

| Scenario | What to observe | What never to assume |
| --- | --- | --- |
| `status=A @ t1`, `status=B @ t2` with `t2 > t1` | `B`, `WRITETIME=t2` if unshadowed | `B` won because the request ran second |
| Two live values at same timestamp | Converges via tie-break | Whichever ran second always wins |
| Live write and delete at same timestamp | Live value shadowed by tombstone | `SELECT` always returns a row with null |
| Write with timestamp lower than delete | Does not resurrect cell | `UPDATE` throws an error for losing by timestamp |
| Write with timestamp higher than delete | Creates a new live value | Old tombstone was immediately purged from disk |
| TTL expires | Cell no longer live; tombstone may exist | Whole row or whole partition vanished |
| One replica missed a delete | Outcome after repair/reconciliation | Data always auto-converges even if tombstone purged |
| LWT returns `[applied]=false` | Condition not satisfied | Timeout also means `false` |

## 16. Common Operational Issues

| Symptom | Hypothesis to check | Investigation path |
| --- | --- | --- |
| UPDATE succeeds yet SELECT still returns old value | Update timestamp is lower than winning value/tombstone | Check `WRITETIME`, timestamp generator, and writer logs |
| Second write with equal timestamp didn't win | Tie-breaking, not last-arrival-wins | Inspect timestamps and values on that cell |
| Re-insert after DELETE shows no data | Insert used timestamp <= tombstone | Check `USING TIMESTAMP` and driver query timestamp |
| Some cells changed while others didn't | Per-cell timestamp resolution | Read `WRITETIME` per live column; check `save`/partial updates |
| Deleted data returns after node outage | Replica missed delete; tombstone purged before repair | Check `gc_grace_seconds`, downtime duration, repair/compaction |
| High read latency despite `LIMIT 20` | Heavy tombstones in partition | Measure tombstone scans, partition size, compaction |
| TTL expired yet another column stays alive | TTL applies only to written values | Check per-column TTL and row liveness |
| Fresh `updated_at` alongside stale status | Domain timestamp differs from write timestamp | Compare both columns/metadata and write order |
| Conflicts after historical backfill | Job used timestamps outside policy | Audit time sources; avoid abnormal overwrites |
| LWT treated like a regular write | Missing `[applied]` or timeout handling | Use conditional APIs and controlled retries |
| Two read models out of sync | One table succeeded, the other failed | Service retries, reconciliation, and divergence metrics |
| Team wants to set `ALL` on every request | CL does not alter tie-breaks or tombstones | Revisit invariants, LWT, data model, and clocks |

**Short diagnostic workflow:**

1. Confirm the **exact keyspace, table, partition key, and clustering key**.
2. Use narrow keyed CQL to inspect **live values** and `WRITETIME` on relevant columns.
3. Cross-check **write timestamps**, timestamp sources, TTL, and delete scope.
4. Check for **concurrent writes**, imports/replays, and writers with different clocks.
5. Check replicas, consistency, timeouts, repairs, and compaction if divergence is suspected.
6. Fix root causes in **application policy** before forcing timestamps or retries.

## 17. Practice Exercises

**Exercise 1 — Timestamps are not event time.** A row has `updated_at = '2026-11-25T10:00:00Z'`, yet `WRITETIME(status)` holds a different microsecond number. Explain what each represents, and why updating `updated_at` does not automatically make `status` win conflicts.

**Exercise 2 — Two writes with different timestamps.** Given `status='PENDING' @ 1000` and `status='PAID' @ 2000`, a replica receives `PAID` first and `PENDING` second. Predict the outcome and explain why arrival order does not decide it.

**Exercise 3 — Tie-breaking.** Two writers use the same timestamp for `status='ALPHA'` and `'BETA'`. What rule does Cassandra need so replicas converge? Why should you never pick status names alphabetically to control business logic?

**Exercise 4 — Same-timestamp delete.** Write a cell at timestamp `T`, then `DELETE` that cell at timestamp `T`. Predict the read result. What happens if another mutation writes the cell at `T-1` or `T+1`?

**Exercise 5 — Deletion scope.** Design `events_by_device_day` keyed by `((device_id, day_bucket), occurred_at, event_id)`. Write CQL to delete one event vs the entire partition. Explain the danger of a repository method name that hides its scope.

**Exercise 6 — Clock skew and units.** A client calls `.setQueryTimestamp(1770000000000L)` while the system uses microseconds. Identify the unit bug and its impact. Propose validation, logging, and an `Instant`-to-microseconds conversion.

**Exercise 7 — Zombies.** On an RF=3 cluster, one replica misses a delete and stays offline longer than the grace/repair policy allows. Describe why deleted data can resurrect, and how operations prevent that risk without recklessly shrinking grace windows.

**Exercise 8 — State machine.** Two requests race to move an order from `PENDING` to `PAID` or `CANCELLED`. Write CQL `IF status='PENDING'`, inspect `[applied]`, and classify an ambiguous-outcome timeout.

**Exercise 9 — Safe retries.** One client times out while writing status; another uses a counter to count processing attempts. Compare retry risks between setting a fixed value and incrementing a counter. Design an idempotency key to prevent duplicate processing.

**Exercise 10 — Two read models.** Deleting an order from `orders_by_id` succeeds while deleting from `orders_by_customer_day` fails. Propose a reconciliation workflow, full keys for deletion, stale-read implications, and API status reporting.

### Self-Check Questions

1. Does Cassandra use request arrival order or write timestamps to arbitrate changes to the same cell?
2. How do `updated_at timestamp`, `timeuuid`, and `WRITETIME(status)` differ?
3. When two live values share the same timestamp, why is a deterministic tie-break rule required?
4. Between a tombstone and a live value at the same timestamp, which wins?
5. Why can an `UPDATE` succeed without changing the value returned by reads?
6. Why doesn't `SELECT` after `DELETE` always return a row with null columns?
7. How do `gc_grace_seconds` and compaction relate to zombie data?
8. How does TTL differ from a write timestamp?
9. What unit does `setQueryTimestamp(...)` use, and when combined with `USING TIMESTAMP`, which takes precedence?
10. Why shouldn't manual timestamps replace LWT when controlling state transitions?
11. Does consistency level `LOCAL_QUORUM` change tombstone/timestamp rules?
12. Which tests require a multi-replica cluster rather than a single local container?

## Conclusion

In **Spring Data Cassandra**, sending a mutation **later** does not guarantee it will win: Cassandra reconciles values by **write timestamp**; at equal timestamps, **tombstones take precedence over live values**, while two live values are resolved deterministically rather than by request order. Mutation timestamps are in **microseconds** and are distinct from CQL `timestamp` columns, `timeuuid`, or business clocks. `DELETE` writes tombstones to keep old data from returning, requiring proper management of **TTL, `gc_grace_seconds`, repair, compaction, and replicas that missed deletes**. Repositories, `CassandraTemplate`, and the Java Driver all follow these rules; whenever using `USING TIMESTAMP`/`setQueryTimestamp`, control units, clock sources, and conflicts. For critical state, prefer **LWT conditions, stable keys, idempotency, and multi-read-model reconciliation**, rather than relying on tie-breaks or pushing timestamps artificially high. Correctness, consistency, paging, and performance remain sustainable only when table design and write paths match distributed Cassandra semantics.

### Reference Documentation

- [Apache Cassandra FAQ — What happens if two updates are made with the same timestamp?](https://cassandra.apache.org/doc/latest/cassandra/overview/faq/index.html)
- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra Java Driver 4.x — Statement API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/cql/Statement.html)
