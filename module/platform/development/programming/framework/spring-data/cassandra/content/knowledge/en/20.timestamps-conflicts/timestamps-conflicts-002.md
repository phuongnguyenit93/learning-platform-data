# Distinguishing `timestamp` Columns from Write Timestamps

In **Apache Cassandra**, the word *timestamp* is used for **two distinct concepts**. The first is the **CQL `timestamp` data type**, used to store a point in time such as `occurred_at` or `updated_at`, and typically mapped in Spring Data Cassandra to `java.time.Instant`. The second is the **write timestamp** (*mutation timestamp*) that Cassandra attaches to written data to reconcile versions across replicas. Despite sharing a name, the two values have **completely different units, origins, and meanings**.

This lesson belongs to the **Timestamps and Conflicts** chapter of the **SPRING_DATA_CASSANDRA** module. We will distinguish the two kinds of timestamps, test `USING TIMESTAMP` and `WRITETIME()`, explain **last-write-wins**, late-arriving writes, clock skew, tombstones, TTL, retries, LWT, and how to verify behavior with `CqlSession`, Spring Data repositories, and `CassandraTemplate`. The focus remains on query-driven data modeling, primary keys, consistency, and performance control in distributed systems.

After this lesson, you will be able to explain why an update carrying a newer `updated_at` can still **lose** to another update, and why `WRITETIME(updated_at)` is not the same value as the `updated_at` column.

## 1. Two Concepts Named Timestamp

| Property | Column of CQL type `timestamp` | Mutation write timestamp |
|---|---|---|
| Nature | **Data value** inside a column | **Metadata used to reconcile versions** of a cell/tombstone |
| Example | `occurred_at = '2026-11-25T09:00:00.123Z'` | `1795597200123000` |
| Base unit | Milliseconds since Unix epoch | Microseconds since Unix epoch |
| Common Java type | `Instant` / `java.util.Date` depending on mapping | `long` microseconds when set directly |
| Viewed in CQL via | `SELECT occurred_at` | `SELECT WRITETIME(status)` |
| Controlled via | Assigning the column in `INSERT`/`UPDATE` | Choosing mutation timestamp via `USING TIMESTAMP`, driver, or default |
| Affects last-write-wins | **Does not automatically decide** which value wins | **Yes**, when mutations compete on the same cell |
| Affects `ORDER BY` | Possible if the column is a **clustering column** | Not an arbitrary column for `ORDER BY` |
| Can change independently? | Yes, if it is a regular column | Can be rewritten with another timestamp when a mutation executes |

<u>Most important takeaway:</u> An `updated_at` column is not an automatic "conflict-control column." If an application writes `updated_at = Instant.now()`, it only changes the **business value**. Cassandra still uses each cell's **write timestamp** to decide which version takes precedence.

### 1.1. Example of the Same Instant Represented Two Ways

Given the instant:

~~~text
2026-11-25T09:00:00.123Z
~~~

Two calculations:

~~~text
CQL timestamp value:
  1,795,597,200,123 milliseconds since epoch

Corresponding write timestamp if we intentionally choose the same instant:
  1,795,597,200,123,000 microseconds since epoch

1 millisecond = 1,000 microseconds
~~~

These numbers are only an **example of the same point in time**; there is no rule that Cassandra automatically takes `occurred_at` as the write timestamp. The two values can differ completely: an event may have occurred yesterday but be written into the system today.

## 2. A Table Illustrating Both Kinds of Time Clearly

Suppose an application manages order state by tenant and ID. The main queries read or update **a single row where the full key is known**:

~~~sql
CREATE TABLE order_state_by_id (
    tenant_id uuid,
    order_id uuid,
    occurred_at timestamp,
    updated_at timestamp,
    status text,
    note text,
    revision bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Here `(tenant_id, order_id)` is the **composite partition key** and also the full primary key. The columns `occurred_at`, `updated_at`, `status`, `note`, and `revision` are all regular columns.

| Column | Business meaning | Is it a write timestamp? |
|---|---|---|
| `occurred_at` | When the domain event occurred | No |
| `updated_at` | Time determined by the application for the update | No |
| `status` | Order status `NEW`, `PAID`, `SHIPPED` | No |
| `revision` | **Business** version number managed by the application | No |
| Metadata of `status` | Write timestamp of the `status` cell | **Yes**, viewed via `WRITETIME(status)` |

Point-read query:

~~~sql
SELECT tenant_id, order_id, occurred_at,
       updated_at, status, note, revision
FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

**Why not use a single table for all order history?** A lookup-by-ID table is great for point reads, but it does not naturally support "the 20 most recent status changes for a customer." If you need history, design an event table with appropriate **partition and clustering keys** (Section 12), rather than turning `WRITETIME` into a history-search mechanism.

## 3. CQL `timestamp` Columns: Data About When Something Happened

A CQL `timestamp` represents an **instant on the timeline** with **millisecond** precision. It does not store a time zone name like `Asia/Ho_Chi_Minh`, the original UTC offset, a `ZoneId`, or nanosecond precision from `Instant`.

~~~sql
INSERT INTO order_state_by_id (
    tenant_id, order_id, occurred_at,
    updated_at, status, revision
) VALUES (
    87529939-5371-48e2-a1c4-268e8461260b,
    e15bcb3e-0b28-4d24-b005-b4d999d9c43e,
    '2026-11-24T08:00:00+00:00',
    '2026-11-25T09:00:00.123+00:00',
    'NEW',
    1
);
~~~

`occurred_at` describes when the event occurred; `updated_at` describes when the business logic considers the state changed. **Both are purely column values.** If this command is rewritten at another time, the write timestamp assigned by the driver/server may differ while the content of both columns stays identical.

### 3.1. Spring Data Cassandra Maps to `Instant`

~~~java
import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;

@Column("occurred_at")
private Instant occurredAt;

@Column("updated_at")
private Instant updatedAt;
~~~

With Java Driver 4, `Row.getInstant("occurred_at")` reads a CQL `timestamp`. When a Java value has sub-millisecond nanoseconds, you should **define a normalization or rejection policy at the boundary**:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

static Instant requireMillis(Instant input) {
    if (input == null ||
            !input.equals(input.truncatedTo(ChronoUnit.MILLIS))) {
        throw new IllegalArgumentException(
                "Instant must have millisecond precision");
    }
    return input;
}
~~~

For example, `2026-11-25T09:00:00.123456789Z` will not round-trip losslessly if stored only in a `timestamp` column. You should also avoid converting from `LocalDateTime` to `Instant` using the server's default time zone without explicitly specifying the zone, as the result will vary by environment.

### 3.2. Does a `timestamp` Column Automatically Sort by Write Time?

**No.** If `updated_at` is a regular column as in `order_state_by_id`, the CQL query:

~~~sql
-- Not a valid ORDER BY under this table's primary key:
SELECT * FROM order_state_by_id ORDER BY updated_at DESC;
~~~

does not become valid merely because the column type is `timestamp`. Cassandra supports ordering within a partition based on **clustering columns** and their CQL rules. A `timestamp` column can serve as a clustering key if the table is designed that way, but **the data type does not automatically determine key placement**.

## 4. Write Timestamp: Metadata for Version Reconciliation

When Cassandra stores data, each mutation has a **write timestamp** (microseconds since epoch). For regular columns, cells/tombstones carry timestamps so Cassandra can compare versions at **the same data location** across replicas and SSTables.

In a single mutation assigning multiple columns, the updated cells can share the **same write timestamp**. Later, however, an `UPDATE` modifying only `status` changes the write timestamp of the `status` cell **without necessarily changing the write timestamps of `occurred_at`, `updated_at`, or `note`**.

### 4.1. Inspecting with `WRITETIME()`

~~~sql
SELECT occurred_at, updated_at, status,
       WRITETIME(occurred_at) AS occurred_write_us,
       WRITETIME(updated_at)  AS updated_write_us,
       WRITETIME(status)      AS status_write_us
FROM order_state_by_id
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;
~~~

`WRITETIME(status)` returns a **`bigint` in microseconds** for that cell, not a `timestamp`-typed value. The alias `status_write_us` is used to emphasize the unit.

`WRITETIME(updated_at)` is also **different** from `updated_at`:

~~~text
updated_at             = 2026-11-25T09:00:00.123Z
WRITETIME(updated_at)  = 1795597200123000 (if the writer explicitly used
                                           that exact microsecond value)
~~~

In practice, the two points in time **do not need to match**. A backfill might set `updated_at` to a month ago while the write timestamp belongs to today. A retry might write the same `updated_at` value with a newer write timestamp if the application does not control it.

**Limitations:** `WRITETIME` is generally used for regular data column cells. Do not assume you can arbitrarily query `WRITETIME` on **primary keys, counters, or individual elements of every collection type**. Check CQL capabilities for your version; in this lesson we apply it only to regular scalar columns such as `status`.

### 4.2. Using `TTL()` for Expiration, Not Point-in-Time

~~~sql
SELECT status,
       WRITETIME(status) AS status_write_us,
       TTL(status)       AS status_ttl_s
FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

`TTL(status)` reports the **remaining TTL in seconds** for live data that has a TTL under CQL semantics; it is **not** an update time, and can be `null` when no TTL is set. Deleted/expired data and tombstones are handled differently; never use `TTL` as a clock for ordering mutations.

## 5. Setting Write Timestamps Explicitly with `USING TIMESTAMP`

Cassandra allows clients to supply a mutation's timestamp in CQL:

~~~sql
INSERT INTO order_state_by_id (
    tenant_id, order_id, occurred_at, updated_at,
    status, revision
) VALUES (
    87529939-5371-48e2-a1c4-268e8461260b,
    e15bcb3e-0b28-4d24-b005-b4d999d9c43e,
    '2026-11-24T08:00:00+00:00',
    '2026-11-25T09:00:00.123+00:00',
    'NEW',
    1
) USING TIMESTAMP 1795597200123000;
~~~

This statement demonstrates **both kinds of timestamps in the same query**:

- `updated_at = '2026-11-25T09:00:00.123+00:00'`: **column content**, stored at millisecond precision.
- `USING TIMESTAMP 1795597200123000`: **write timestamp**, used as microsecond metadata for the mutation.

For `UPDATE`, `USING TIMESTAMP` appears before `SET`:

~~~sql
UPDATE order_state_by_id
USING TIMESTAMP 1795597200123100
SET status = 'PAID'
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;
~~~

For `DELETE`, it appears after the table name:

~~~sql
DELETE status
FROM order_state_by_id
USING TIMESTAMP 1795597200123200
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;
~~~

**Warning:** these statements illustrate ordering steps; if run sequentially, the final statement **deletes `status`**. Run them only in a test keyspace and never copy the `DELETE` onto production data.

### 5.1. The Unit Is Microseconds, Not Milliseconds

A dangerous bug is calling `Instant.toEpochMilli()` and passing it directly into `USING TIMESTAMP`:

~~~java
// Wrong unit if passed directly as a write timestamp:
long milliseconds = Instant.parse(
        "2026-11-25T09:00:00.123Z").toEpochMilli();

// Correct for an instant with exact millisecond precision:
long microseconds = Math.multiplyExact(milliseconds, 1_000L);
~~~

If you pass `1795597200123` (milliseconds) instead of `1795597200123000` (microseconds), Cassandra treats it as a **very old** timestamp, so the new update can be overridden by previously written versions.

For an `Instant` with microsecond precision, a general conversion is:

~~~java
import java.time.Instant;

static long toEpochMicroseconds(Instant value) {
    return Math.addExact(
            Math.multiplyExact(value.getEpochSecond(), 1_000_000L),
            value.getNano() / 1_000L);
}
~~~

Cassandra write timestamps are measured in microseconds. If `Instant` has nanoseconds not divisible by 1,000, this code **truncates the sub-microsecond remainder**; when business rules require lossless precision, verify `value.getNano() % 1_000 == 0` before converting.

### 5.2. Do Not Set Arbitrary Future Timestamps

A write timestamp too far in the future can prevent subsequent records with "normal" timestamps from **ever winning** on the same cell until the application uses an even larger timestamp. That is not a business locking mechanism—it is a hard-to-recover error caused by clock drift or manual timestamp entry.

Use explicit timestamps only when you have a clear reason: for example, migrations/replays with an explicit ordering contract, keeping timestamps stable across retries, or coordinating a mutation stream. Otherwise, prefer a well-managed and well-observed driver timestamp policy.

## 6. Last-Write-Wins: Which Value Actually Wins?

Cassandra reconciles cell versions by **write timestamp**: the version with the **larger timestamp** takes precedence. This mechanism is commonly called **last-write-wins (LWW)**, but "last" must be understood in terms of **timestamp metadata**, **not** "the command that reached the server last" and not `updated_at` in the payload.

### 6.1. Two Writers: The Later-Arriving Command Does Not Necessarily Win

Suppose a row has `status = 'NEW'` and two writers send updates:

| Writer | Network order | Write timestamp (µs) | `status` | Expected after reconciliation |
|---|---:|---:|---|---|
| A | Arrives first | `1795597200123200` | `PAID` | **Wins** |
| B | Arrives later | `1795597200123100` | `NEW` | Loses due to smaller timestamp |

~~~sql
-- A executes first with a larger write timestamp.
UPDATE order_state_by_id
USING TIMESTAMP 1795597200123200
SET status = 'PAID'
WHERE tenant_id = ? AND order_id = ?;

-- B arrives later over the network but has a smaller write timestamp.
UPDATE order_state_by_id
USING TIMESTAMP 1795597200123100
SET status = 'NEW'
WHERE tenant_id = ? AND order_id = ?;
~~~

Once mutations are reconciled and replicas respond at an appropriate consistency level, the winning `status` value is **`PAID`**. You cannot assume "the update that arrived last will win."

### 6.2. What If Two Write Timestamps Are Equal?

When two competing mutations have the **same write timestamp**, Cassandra applies deterministic tie-breaking rules so replicas converge; a tombstone takes precedence over a live value when timestamps match. For two live values with equal timestamps, comparing their encoded content affects the outcome according to Cassandra's reconciliation rules.

**Never design business logic around tie-breaking between two live payloads.** Using `long` microseconds **does not guarantee** that two independent writers will always produce distinct timestamps: clock skew or improper timestamp generation can cause unexpected reconciliation outcomes.

### 6.3. Last-Write-Wins Operates Per Cell, Not on the Entire Java Object

Suppose the initial state is:

~~~text
status          = NEW       (writetime = 100)
updated_at      = 09:00Z    (writetime = 100)
note            = waiting   (writetime = 100)
~~~

Two writers:

~~~text
Writer A: SET status = PAID, updated_at = 09:05Z
          using writetime = 300

Writer B: SET note = manual-review
          using writetime = 200
~~~

After reconciliation:

~~~text
status          = PAID           (writetime = 300)
updated_at      = 09:05Z         (writetime = 300)
note            = manual-review  (writetime = 200)
~~~

**There is no single "entity-wide timestamp"** guaranteeing all columns come from the same Java object snapshot. You must control field-level writes, appropriate batches/transactions, idempotency, and business conditions if you need to preserve an invariant spanning multiple columns or tables.

## 7. A Newer `updated_at` Can Still Lose

Suppose an application sends two updates:

~~~text
Command X:
    updated_at (CQL value) = 2026-11-25T09:10:00Z
    status                = PAID
    write timestamp       = 1795597200123400

Command Y:
    updated_at (CQL value) = 2026-11-25T09:20:00Z
    status                = NEW
    write timestamp       = 1795597200123300
~~~

Y carries a **newer `updated_at` value**, yet its write timestamp is **smaller** than X's. If both commands write `status` and `updated_at` to the **same cells**, after reconciliation **X**'s values win: status `PAID` with `updated_at=09:10Z`.

Conclusions:

- Cassandra **does not read `updated_at` and compare the two values** before writing.
- `WRITETIME(updated_at)` reflects the cell's timestamp metadata, not an alias for `updated_at`.
- Using `updated_at` to enforce state progression requires **explicit conditional logic**, such as LWT/versioning, rather than merely adding a timestamp field.

An even subtler hazard is **updating only one column**: a new command updates `status` while omitting `updated_at`; readers then see the new status paired with an old business time. Never rely on an entity object alone to assume every field was updated together.

## 8. Where Does the Default Write Timestamp Come From?

When a CQL statement **does not specify `USING TIMESTAMP`**, a timestamp is chosen according to configuration and runtime environment. With **Java Driver 4**, a client-side **timestamp generator** can supply the default microsecond timestamp for the request; if the client does not supply one, Cassandra uses a timestamp generated by the coordinator.

Therefore, distinguish clearly:

| Layer | Behavior to inspect |
|---|---|
| Spring Data repository / `CassandraTemplate` | Entity CRUD API; does not automatically use `updatedAt` as the write timestamp |
| Java Driver timestamp generator | Default timestamp generation policy; may use the client clock |
| `USING TIMESTAMP` or statement query timestamp | Mutation timestamp specified explicitly |
| Cassandra coordinator | Can assign a timestamp when the client does not send one |
| Application auditing | May populate `@CreatedDate`, `@LastModifiedDate` in data columns; **does not** control write timestamps |

Driver/Spring Data versions and session configuration can change the effective timestamp source. **Do not blindly assume** "Cassandra always uses the server clock" or "always uses the client clock." Inspect driver configuration and verify `WRITETIME()` in a test environment.

### 8.1. Clock Skew Can Cause Confusing Conflicts

~~~text
Node A / app A: clock is 20 seconds fast
Node B / app B: clock is accurate

App A sends a mutation with a future timestamp.
App B sends a mutation later in real time, but with a smaller timestamp.

=> B's mutation may fail to win on the same cell.
~~~

Reduce risk through clock synchronization (NTP), drift monitoring, never letting untrusted clients supply write timestamps arbitrarily, choosing an appropriate generator, and enforcing business constraints with LWT or dedicated coordination when required.

## 9. Controlling Write Timestamps via the Java Driver

When an explicit write timestamp is needed, you can use a **prepared/bound statement** in Java Driver 4. Example:

~~~java
package example.orders;

import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class StatusWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    public StatusWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
                "UPDATE order_state_by_id SET status = ? " +
                "WHERE tenant_id = ? AND order_id = ?");
    }

    public void writeWithTimestamp(
            UUID tenantId, UUID orderId, String status,
            long writeTimestampMicros) {

        BoundStatement bound = update.bind(status, tenantId, orderId)
                .setQueryTimestamp(writeTimestampMicros);

        session.execute(bound);
    }
}
~~~

`setQueryTimestamp(long)` sets the request's **timestamp metadata** in microseconds. It **does not** modify the CQL `updated_at` column. Java Driver 4 uses immutable statements with setters like this: **keep the object returned** by `.setQueryTimestamp(...)`, rather than discarding it.

You can also write CQL explicitly:

~~~java
PreparedStatement update = session.prepare(
        "UPDATE order_state_by_id USING TIMESTAMP ? " +
        "SET status = ? WHERE tenant_id = ? AND order_id = ?");

session.execute(update.bind(
        writeTimestampMicros, status, tenantId, orderId));
~~~

**Pick one way to control the timestamp per statement**; do not set both `USING TIMESTAMP` and a query timestamp on the same request. `USING TIMESTAMP ?` makes intent explicit directly in CQL; `setQueryTimestamp` sets it on the statement object.

`CqlSession` should be lifecycle-managed and shared from the Spring container. `PreparedStatement` instances should be reused instead of re-preparing on every request. Never concatenate sensitive values into CQL strings; use `?` bind markers.

### 9.1. Via `CqlTemplate`

`CqlTemplate`/`CqlOperations` can execute CQL with bind parameters:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public void changeStatus(
        CqlOperations cql, UUID tenantId, UUID orderId,
        String status, long writeTimestampMicros) {

    cql.execute(
            "UPDATE order_state_by_id USING TIMESTAMP ? " +
            "SET status = ? WHERE tenant_id = ? AND order_id = ?",
            writeTimestampMicros, status, tenantId, orderId);
}
~~~

This is a DAO/service-level method; result verification, retries, and tenant authorization are governed by business logic. `CqlTemplate` executes CQL directly and does not require a `@Table` entity for the statement above.

### 9.2. Via `CassandraTemplate` and Repositories

`CassandraTemplate`/`CassandraOperations` and `CassandraRepository` can read and write entities, but **never assume** `repository.save(entity)` uses `entity.getUpdatedAt()` as the write timestamp. When a specific write timestamp must be guaranteed, use the statement API or write options supported by your Spring Data version, and **verify `WRITETIME()` on real data**.

The key separation is:

~~~text
Entity.updatedAt (Instant, CQL timestamp)
                  ≠
Cell write timestamp (long microseconds)
~~~

Similarly, Spring Data auditing `@LastModifiedDate` can populate the **modified-date column value** via callbacks/auditors, but it does not create a compare-and-set mechanism and does not govern Cassandra's write timestamp.

## 10. Spring Data Entity Illustrating Both Kinds of Timestamps

Composite key class:

~~~java
package example.orders;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderStateKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    public OrderStateKey() {}
    public OrderStateKey(UUID tenantId, UUID orderId) {
        this.tenantId = tenantId;
        this.orderId = orderId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderStateKey)) return false;
        OrderStateKey that = (OrderStateKey) value;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
~~~

Entity:

~~~java
package example.orders;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_state_by_id")
public class OrderState {

    @PrimaryKey
    private OrderStateKey id;

    @Column("occurred_at")
    private Instant occurredAt;

    @Column("updated_at")
    private Instant updatedAt;

    @Column("status")
    private String status;

    @Column("note")
    private String note;

    @Column("revision")
    private Long revision;

    public OrderState() {}

    public OrderStateKey getId() { return id; }
    public void setId(OrderStateKey value) { id = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public String getNote() { return note; }
    public void setNote(String value) { note = value; }
    public Long getRevision() { return revision; }
    public void setRevision(Long value) { revision = value; }
}
~~~

Repository:

~~~java
package example.orders;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderStateRepository
        extends CassandraRepository<OrderState, OrderStateKey> {
}
~~~

Read by full key:

~~~java
OrderStateKey id = new OrderStateKey(tenantId, orderId);
Optional<OrderState> order = repository.findById(id);
~~~

These examples should be placed in separate Java classes/files with appropriate imports and an existing test schema. **No Java field on the entity above maps directly to write timestamp metadata**; to read metadata, use `WRITETIME` in CQL or an appropriate projection/query.

## 11. Querying `WRITETIME` with Java Driver Without Confusing It with `Instant`

To inspect metadata of **the same cell**:

~~~java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public record OrderStateTiming(
        Instant businessUpdatedAt,
        Long statusWriteMicros,
        String status) {
}

public OrderStateTiming readTiming(
        CqlSession session, UUID tenantId, UUID orderId) {

    PreparedStatement ps = session.prepare(
            "SELECT updated_at, status, " +
            "WRITETIME(status) AS status_write_us " +
            "FROM order_state_by_id " +
            "WHERE tenant_id = ? AND order_id = ?");

    Row row = session.execute(ps.bind(tenantId, orderId)).one();
    if (row == null) {
        return null;
    }

    Long writeTime = row.isNull("status_write_us")
            ? null
            : row.getLong("status_write_us");

    return new OrderStateTiming(
            row.getInstant("updated_at"),
            writeTime,
            row.getString("status"));
}
~~~

These are **declarations that belong in appropriate Java files/classes**. `Long` is used for `statusWriteMicros` because metadata may be absent (for example, if the cell has never been written). Never force a microsecond `long` into `Instant` via `Instant.ofEpochMilli(statusWriteMicros)`, which uses the wrong unit.

If you want to convert a write timestamp to `Instant` for display or debugging:

~~~java
import java.time.Instant;

static Instant fromEpochMicros(long micros) {
    long seconds = Math.floorDiv(micros, 1_000_000L);
    long microPart = Math.floorMod(micros, 1_000_000L);
    return Instant.ofEpochSecond(seconds, microPart * 1_000L);
}
~~~

In public APIs, avoid exposing the write timestamp as a business `updatedAt` without clear explanation. You can return only the application-defined `updatedAt` externally, while keeping `statusWriteMicros` for internal observability/debugging.

## 12. Timestamps in Event Ordering Keys

Another model stores **one row per event**, such as status history per order/day:

~~~sql
CREATE TABLE order_events_by_day (
    tenant_id uuid,
    order_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, order_id, event_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

Query:

~~~sql
SELECT occurred_at, event_id, event_type, payload
FROM order_events_by_day
WHERE tenant_id = ?
  AND order_id = ?
  AND event_day = ?
LIMIT 50;
~~~

Here `occurred_at` is a **`timestamp`-typed clustering column**. It controls **row ordering within the partition**, **not write timestamp metadata**. A late-arriving event with an older `occurred_at` still lands according to its event-time key, provided the corresponding row/key is written and not shadowed by other metadata.

Distinguish clearly:

| When a user asks… | Value to use |
|---|---|
| "When did the event occur?" | `occurred_at` (CQL timestamp) |
| "History in occurrence-time order?" | Clustering `occurred_at` (plus `event_id` tie-breaker) |
| "With what timestamp was the `event_type` cell written?" | `WRITETIME(event_type)` |
| "How many steps has the current state gone through?" | Business version/sequence, not inferred from `WRITETIME` |
| "All latest events across the entire tenant?" | Needs an appropriate access pattern/table, not just `ORDER BY` |

**Do not treat `WRITETIME(occurred_at)` as a clustering sort key.** Primary keys have their own storage representation, and `WRITETIME` is not a key-metadata query tool. If you need ordering by system ingestion time, model a **separate business column/key** with a clear generation policy and clock-skew handling.

## 13. Deletions, Tombstones, and Timestamps

On `DELETE` or TTL expiration, Cassandra uses **tombstones** to represent deleted/expired data in a distributed system. Tombstones also carry timestamps so an older write from another replica cannot reappear during reconciliation.

Example:

~~~sql
-- Write status at timestamp 1000.
UPDATE order_state_by_id USING TIMESTAMP 1000
SET status = 'NEW'
WHERE tenant_id = ? AND order_id = ?;

-- Delete status at timestamp 3000.
DELETE status FROM order_state_by_id USING TIMESTAMP 3000
WHERE tenant_id = ? AND order_id = ?;

-- A late write with timestamp 2000 will not resurrect status.
UPDATE order_state_by_id USING TIMESTAMP 2000
SET status = 'PAID'
WHERE tenant_id = ? AND order_id = ?;
~~~

In this example, `1000/2000/3000` are **microseconds since Unix epoch** used purely to illustrate ordering. **Never use such values in real applications** because they lie far in the past; run tests with current epoch timestamps or controlled test values.

Points to remember:

- Deleting does not immediately erase all physical bytes across every SSTable/replica.
- A tombstone with a larger timestamp blocks data with a smaller write timestamp.
- At the **same timestamp**, a delete/tombstone takes precedence over a live cell under Cassandra's reconciliation rules.
- Tombstones are purged according to compaction/`gc_grace_seconds` and replica safety; misconfiguration or missed deletes on offline replicas can cause **zombie data**.
- Frequent deletes, heavy TTL usage, and poorly modeled updates can increase tombstone scans and p99 latency.

**Important:** a cell no longer appearing in reads does not mean no tombstone remains or that every replica converged instantaneously.

### 13.1. TTL Is Not a Write Timestamp

~~~sql
UPDATE order_state_by_id
USING TTL 3600
SET note = 'temporary'
WHERE tenant_id = ? AND order_id = ?;
~~~

TTL is the **time-to-live of data**, typically measured in seconds. `WRITETIME(note)` is metadata for the mutation's timestamp; `TTL(note)` is the remaining lifetime if the cell has a TTL. Both metadata values answer **different questions**.

A subsequent write to `note` without a TTL can change the cell's expiration policy; other columns in the same row can have separate TTLs. Do not assume deleting one column deletes the whole entity, and do not treat TTL as a compare-and-set mechanism.

## 14. When LWW Is Not Enough: LWT and Business Versioning

LWW is a record reconciliation rule; it **does not automatically enforce business conditions** like "an order already `SHIPPED` cannot return to `NEW`." Assigning increasing clock-based timestamps does not fully solve two independent writers, slow requests, replays, or clock skew.

If an operation requires the condition "only transition `NEW -> PAID`," you can use a **lightweight transaction (LWT)**:

~~~sql
UPDATE order_state_by_id
SET status = 'PAID', revision = 2
WHERE tenant_id = ? AND order_id = ?
IF status = 'NEW';
~~~

When executing via the driver, read `[applied]`:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement ps = session.prepare(
        "UPDATE order_state_by_id " +
        "SET status = ?, revision = ? " +
        "WHERE tenant_id = ? AND order_id = ? " +
        "IF status = ?");

Row outcome = session.execute(
        ps.bind("PAID", 2L, tenantId, orderId, "NEW")).one();

if (outcome == null) {
    throw new IllegalStateException("Missing LWT result");
}
boolean applied = outcome.getBoolean("[applied]");
if (!applied) {
    // Current state is no longer eligible; handle domain conflict.
}
~~~

LWT requires additional consensus rounds and carries higher cost than regular writes. **Never mix `USING TIMESTAMP` or client-provided write timestamps with LWT conditional statements**: Cassandra does not allow custom timestamps on conditional statements that way. If you need to preserve business time, store it as a **separate `timestamp` column**, rather than treating it as the LWT's write timestamp.

### 14.1. A `revision` Number Is Not Automatically Compare-and-Set

Merely writing:

~~~sql
UPDATE order_state_by_id
SET revision = 3
WHERE tenant_id = ? AND order_id = ?;
~~~

**does not** cause Cassandra to reject a writer holding an older revision. To enforce a version constraint, use an explicit condition, such as:

~~~sql
UPDATE order_state_by_id
SET status = 'SHIPPED', revision = 3
WHERE tenant_id = ? AND order_id = ?
IF revision = 2;
~~~

Check `[applied]` and handle conflicts deliberately. Do not treat `LOCAL_QUORUM` as a form of LWT: **consistency level** determines how many replicas acknowledge, whereas **IF/LWT conditions** check the mutation's precondition. Both must be configured appropriately for your replication and SLA.

## 15. Retries, Timestamps, and Idempotency

After a timeout, a client may not know whether a write was applied. Distinguish carefully:

| Retry approach | Risk / Meaning |
|---|---|
| Replaying the same `SET status='PAID'` on the same key | Can often be designed idempotently, provided it does not break business invariants |
| Retrying with a **newer** write timestamp | Can overwrite another mutation that occurred between attempts |
| Retrying with the **same chosen write timestamp** | Preserves reconciliation order for the same command; avoid ties with different payloads |
| Retrying `UPDATE counter = counter + 1` | Not idempotent: may increment multiple times |
| Appending to a `list` | Can add duplicates when the request re-executes |
| Retrying LWT after a timeout | May receive `[applied]=false` because the first attempt succeeded |
| Generating a new `order_id` or clustering timestamp per retry | Can create duplicate business rows under new keys |

**A controlled approach:** give the command a `commandId`, a stable primary key, and a stable payload; if an explicit timestamp is needed, choose it once and reuse it on retries. Also cap retry counts, use backoff, never auto-retry non-idempotent operations, and use LWT when invariants require compare-and-set.

A self-selected timestamp **does not replace an idempotency key**; the same timestamp on two different payloads can still trigger tie-breaking contrary to business intent.

### 15.1. Do Not Use Untrusted Client Timestamps as Write Timestamps

Suppose a mobile client sends `updatedAt=2099-01-01` and the backend passes that value to `USING TIMESTAMP`. Clock skew, a bug, or a malicious payload could render the cell "un-updatable" by current write timestamps. You should:

- Validate the source and range of time values.
- Separate `clientOccurredAt` (reported data) from the system's write timestamp.
- Enforce bounds on clock skew and future times.
- For business ordering, use controlled versions/sequences or LWT.

## 16. Integration Testing: Proving the Two Timestamp Types Differ

A good test does not only compare the entity read back with the entity written. It should **verify CQL column values** and **write timestamp metadata** independently. Use a dedicated test Cassandra instance, pre-created keyspaces/tables, controlled replication/consistency, and never run `USING TIMESTAMP` experiments on production.

### 16.1. Predictable CQL Verification

On a brand-new test row, pick fixed write timestamps near the current era:

~~~sql
-- Step 1: write two columns with timestamp 1795597200123000.
INSERT INTO order_state_by_id (
    tenant_id, order_id, occurred_at, status
) VALUES (
    87529939-5371-48e2-a1c4-268e8461260b,
    e15bcb3e-0b28-4d24-b005-b4d999d9c43e,
    '2026-11-24T08:00:00+00:00',
    'NEW'
) USING TIMESTAMP 1795597200123000;

-- Step 2: update status with a larger timestamp.
UPDATE order_state_by_id
USING TIMESTAMP 1795597200123200
SET status = 'PAID'
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;

-- Step 3: attempt to write an older status with a smaller timestamp.
UPDATE order_state_by_id
USING TIMESTAMP 1795597200123100
SET status = 'NEW'
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;

-- Step 4: inspect both values and metadata.
SELECT occurred_at, status,
       WRITETIME(occurred_at) AS occurred_write_us,
       WRITETIME(status) AS status_write_us
FROM order_state_by_id
WHERE tenant_id = 87529939-5371-48e2-a1c4-268e8461260b
  AND order_id = e15bcb3e-0b28-4d24-b005-b4d999d9c43e;
~~~

Expected result once mutations converge on the test fixture:

~~~text
occurred_at        = 2026-11-24T08:00:00Z    (business value)
status             = PAID                    (winning write timestamp)
occurred_write_us  = 1795597200123000       (written only in step 1)
status_write_us    = 1795597200123200       (winning write in step 2)
~~~

Both columns were initially written in the same `INSERT`, yet **have different `WRITETIME` values after only `status` is modified**. This confirms that the write timestamp is not shared metadata for the whole row.

### 16.2. JUnit + Java Driver Example

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class WriteTimestampIntegrationTest {
    @Autowired CqlSession session;

    @Test
    void businessTimestampAndWriteTimestampAreIndependent() {
        UUID tenantId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        long baseUs = 1795597200123000L;
        Instant occurred = Instant.parse("2026-11-24T08:00:00Z");

        PreparedStatement insert = session.prepare(
                "INSERT INTO order_state_by_id " +
                "(tenant_id, order_id, occurred_at, status) " +
                "VALUES (?, ?, ?, ?) USING TIMESTAMP ?");

        session.execute(insert.bind(
                tenantId, orderId, occurred, "NEW", baseUs));

        PreparedStatement update = session.prepare(
                "UPDATE order_state_by_id USING TIMESTAMP ? " +
                "SET status = ? WHERE tenant_id = ? AND order_id = ?");

        session.execute(update.bind(
                baseUs + 200L, "PAID", tenantId, orderId));

        // Arriving later with a smaller write timestamp must lose.
        session.execute(update.bind(
                baseUs + 100L, "NEW", tenantId, orderId));

        PreparedStatement select = session.prepare(
                "SELECT occurred_at, status, " +
                "WRITETIME(occurred_at) AS occurred_us, " +
                "WRITETIME(status) AS status_us " +
                "FROM order_state_by_id " +
                "WHERE tenant_id = ? AND order_id = ?");

        Row row = session.execute(
                select.bind(tenantId, orderId)).one();

        assertNotNull(row);
        assertEquals(occurred, row.getInstant("occurred_at"));
        assertEquals("PAID", row.getString("status"));
        assertEquals(baseUs, row.getLong("occurred_us"));
        assertEquals(baseUs + 200L, row.getLong("status_us"));
    }
}
~~~

In integration tests, ensure the `order_state_by_id` table exists and configure appropriate consistency. On multi-replica clusters, choose read/write strategies that provide the desired response guarantees and avoid false conclusions from un-converged replicas. Within the scope of authoring STEP 4, **this illustrative code has not been executed**; Gradle/CI verification and technical review will take place in a separate QA step.

### 16.3. Additional Tests to Consider

| Scenario | Expectation to verify |
|---|---|
| Newer CQL `updated_at` value, older write timestamp | The newer value **does not automatically win** merely because the payload date is newer |
| Same cell, write timestamp A > B | A wins after reconciliation |
| Updating only `status` | `WRITETIME(occurred_at)` remains unchanged |
| Equal write timestamps, two different live payloads | Do not rely on arrival order as a business rule |
| Delete/tombstone with larger timestamp | Writing with an older timestamp does not resurrect the cell |
| TTL on `note` | Distinguish remaining TTL seconds from `WRITETIME` microseconds |
| Retry with fixed timestamp | Same command does not accidentally override another mutation via a new timestamp |
| LWT `IF revision = n` | Verify `[applied]` and conflict handling |
| Driver timestamp generator / clock skew | Do not infer clock-based timestamp source without checking configuration |
| Reading via Spring Data entity | `Instant` round-trips at millisecond precision; do not confuse with write timestamp |

## 17. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `updated_at` the write timestamp | Misunderstands LWW behavior | Separate business fields from `WRITETIME` metadata |
| Passing `Instant.toEpochMilli()` to `USING TIMESTAMP` | Timestamp is 1,000x smaller than intended | Convert properly to microseconds; check overflow/precision |
| Writing a newer `updated_at` expecting it to win | A writer with older metadata can still lose | Use LWT/versioning for business ordering |
| Assuming `WRITETIME(status)` applies to the whole row | Different columns have distinct metadata | Inspect each relevant cell individually |
| Querying `WRITETIME` on a primary key like a regular column | Query does not match CQL rules | Use regular columns or design an appropriate read model |
| Generating write timestamps on mobile clients | Clock skew or future timestamps shadow data | Use a trusted system-side timestamp policy |
| Retrying with a new timestamp and an old payload | Can overwrite updates that occurred meanwhile | Keep command ID/timestamp and evaluate idempotency |
| Mixing client-supplied timestamps into LWT | Unsupported for conditional mutations | Store business time in a column; use `IF` |
| Using `LOCAL_QUORUM` assuming LWT is unnecessary | Business races still occur | Use explicit conditions when invariants require them |
| Treating tombstones as instant physical deletion | Ignores compaction, grace periods, and zombie risk | Monitor TTL/deletes, repairs, and lifecycle |
| Using a regular `timestamp` column in `ORDER BY` | CQL does not allow it unless it is a clustering column | Design partition/clustering keys for the query |
| Using `WRITETIME` as an event log | Lacks full mutation history | Store events as separate rows with stable keys |

## 18. Practice Exercises

A logistics system stores current package state:

~~~sql
CREATE TABLE package_state_by_id (
    tenant_id uuid,
    package_id uuid,
    scanned_at timestamp,
    last_seen_at timestamp,
    state text,
    version bigint,
    PRIMARY KEY ((tenant_id, package_id))
);
~~~

An offline scanner sends an event **late**. Two mutations:

~~~text
Mutation A:
  scanned_at value   = 2026-11-25T09:00:00Z
  state              = AT_HUB
  write timestamp    = 1795597300000000

Mutation B:
  scanned_at value   = 2026-11-25T09:10:00Z
  state              = IN_TRANSIT
  write timestamp    = 1795597200000000
~~~

Assume both write `scanned_at` and `state` to the exact same primary key.

**Exercise A — Predict reconciliation:** After both are received and data converges, what values do `state` and `scanned_at` hold? Which `scanned_at` has the later date-time value, and which write timestamp is actually larger?

**Exercise B — Fix the design:** The application wants to guarantee state progresses only `CREATED -> AT_HUB -> IN_TRANSIT -> DELIVERED`. Write CQL `UPDATE ... IF state = ?` or `IF version = ?` and explain how to handle `[applied]=false`. Why does comparing `last_seen_at` in Java followed by an unconditional `UPDATE` fail to eliminate races?

**Exercise C — Verify with CQL:** Write both mutations using `USING TIMESTAMP`, then run `SELECT scanned_at, state, WRITETIME(scanned_at), WRITETIME(state)` to compare. Run this on a **test cluster** with dedicated UUID keys, never touching production.

**Exercise D — Scan history:** Design `scans_by_package_day` with partition key `(tenant_id, package_id, scan_day)` and clustering `(scanned_at DESC, scan_id ASC)`. Explain why clustering on `scanned_at` sorts by event time rather than `WRITETIME`. Write a query for the 50 most recent scans and describe how to continue using paging state.

### Self-Check Questions

1. How do CQL `timestamp` and write timestamp differ in **units**?
2. Does `updated_at = '2026-11-25T09:00:00Z'` automatically become the cell's write timestamp?
3. Does `WRITETIME(updated_at)` equal the `updated_at` value?
4. Does a writer arriving later on the network with a smaller write timestamp always win?
5. Does `USING TIMESTAMP` accept milliseconds directly from `toEpochMilli()`?
6. When two writers update **two different columns**, must those columns share the same timestamp metadata?
7. Why can a fast client clock prevent subsequent updates from winning?
8. How does a tombstone with a larger write timestamp block a late-arriving write?
9. Does `LOCAL_QUORUM` automatically turn an `UPDATE` into a compare-and-set?
10. When you need event history ordering and paging, should you rely on `WRITETIME` or on the event table's clustering key?

**Suggested answers:** (1) milliseconds vs microseconds; (2) no; (3) no, value vs metadata; (4) no, LWW follows metadata; (5) no, must convert units; (6) no, metadata is per cell; (7) future timestamps can overshadow newer mutations; (8) an older mutation cannot resurrect a cell while the tombstone applies; (9) no, LWT/IF is required; (10) a clustering key designed for the access pattern.

## 19. Pre-Deployment Checklist

- [ ] Clearly distinguished **CQL `timestamp` (milliseconds)** from **write timestamp (microseconds)**.
- [ ] Understood `occurred_at`, `updated_at`, and `scanned_at` as **business data**, not reconciliation metadata.
- [ ] Identified the source and reliability of default write timestamps: driver generator or coordinator.
- [ ] When using `USING TIMESTAMP`/`setQueryTimestamp`, verified units, precision, overflow, and valid time range.
- [ ] Prevented untrusted clients from arbitrarily controlling write timestamps.
- [ ] Tested `WRITETIME` on **regular columns** without mistakenly querying primary keys.
- [ ] Understood LWW operates per cell/tombstone; avoided treating an entity as an automatic atomic snapshot.
- [ ] Avoided building business logic on tie-breaking between two live values with equal timestamps.
- [ ] Used `IF`/LWT or a verified versioning mechanism whenever state transitions must be conditional.
- [ ] Distinguished consistency levels, LWT serial consistency, and business validation.
- [ ] Kept primary key/command ID across retries and considered keeping timestamps stable when idempotency requires it.
- [ ] Planned for tombstones, TTL, compaction, repair, and zombie data risk.
- [ ] Avoided using `WRITETIME` as an event log or for full-table sorting.
- [ ] Designed history tables with suitable partition/clustering keys and bounded partition/page sizes.
- [ ] Verified both **column values** and **write timestamp metadata** in integration tests.
- [ ] Monitored p95/p99 latency, retries, clock skew, hot partitions, tombstones, and LWT contention.

## References

- [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — Architecture: Dynamo](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Apache Cassandra Java Driver 4 — Query Timestamps](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/query_timestamps/).
