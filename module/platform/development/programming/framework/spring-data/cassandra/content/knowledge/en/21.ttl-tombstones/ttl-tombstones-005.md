# Deleting Columns, Deleting Rows, Null Values, and Tombstone Formation

In **Apache Cassandra**, a `DELETE` statement is not simply finding a row and immediately wiping all its bytes from disk. Cassandra is a distributed database using multiple replicas and immutable SSTable files. So that a delete operation can be reconciled with older copies of data, the system writes a **tombstone** — a deletion marker with a timestamp — and only reclaims physical data once appropriate safety conditions are met.

What often surprises developers is that **assigning `null` to a column can also create a tombstone**, whereas **omitting the column from a write statement** or binding **UNSET** usually means *do not change that column*. Deleting **a column**, deleting **a row**, deleting **an entire partition**, and letting a value **expire via TTL** all have different scopes of impact, even though `SELECT` results might similarly show `null` or missing rows.

This lesson belongs to the **TTL and tombstones** chapter of the **SPRING_DATA_CASSANDRA** module. You will practice CQL, Java Driver, `CqlTemplate`, repositories, and entity mapping; and connect deletion operations to partition key design, write timestamps, consistency, paging, tombstone scans, and distributed data model performance.

After this lesson, you should be able to distinguish:

1. A column never written, a column written as `null`, a `DELETE`d column, and a TTL-expired column.
2. **Cell**, **row**, **partition**, and clustering-range (**range**) tombstones.
3. **CQL `NULL` vs. prepared-statement `UNSET`** in partial writes.
4. Why reading no data does not mean tombstones are gone; how `gc_grace_seconds`, repair, and compaction interact.
5. How to test exact deletion scopes and avoid unnecessary tombstones in Spring Data Cassandra.

## 1. Context: Device Events Table by Day

Suppose an IoT system needs to display a device's events by day and remove sensitive details when their retention expires. The read path is: "Fetch the latest 50 events for device D on day N".

~~~sql
CREATE TABLE device_events_by_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    detail text,
    source text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role in Schema | Meaning |
|---|---|---|
| `tenant_id` | Partition key, component 1 | Isolates data by tenant |
| `device_id` | Partition key, component 2 | Selects the device |
| `event_day` | Partition key, component 3 | Time bucket bounding partition size |
| `occurred_at` | Clustering column 1, DESC | Orders newest events first |
| `event_id` | Clustering column 2, ASC | Distinguishes events sharing the same timestamp |
| `event_type` | Regular column | Event type, e.g., `SCAN` |
| `detail` | Regular column | Content that may need deletion before other fields |
| `source` | Regular column | Origin of the event |

**Distinguish the two key sets:**

~~~text
Partition key:
    (tenant_id, device_id, event_day)

Clustering key:
    (occurred_at, event_id)

Complete Primary Key of ONE row:
    (tenant_id, device_id, event_day, occurred_at, event_id)
~~~

Typical read path:

~~~sql
SELECT occurred_at, event_id, event_type, detail, source
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
LIMIT 50;
~~~

The query identifies **one partition**, then reads at most 50 rows in clustering order. When deleting, **the number of key components in `WHERE` determines the deletion scope**, so you must know the schema before writing any DAO.

## 2. What Is a Tombstone and Why Does Cassandra Need It?

Suppose the same row exists on three replicas. While node C is temporarily down, a client requests deleting the `detail` column on the reachable replicas.

If node A merely "erased" `detail`, then when C returns and responds with the old `detail` value, the system could not easily tell whether that copy should be kept or had been deleted. A **tombstone** is a deletion marker carrying timestamp metadata so replicas can reconcile state:

~~~text
Before DELETE:

    Replica A: detail = "old"
    Replica B: detail = "old"
    Replica C: detail = "old"  (currently offline)

DELETE detail with write timestamp T=200:

    Replica A: tombstone(detail, T=200)
    Replica B: tombstone(detail, T=200)
    Replica C: detail = "old"  (missed the delete)

C rejoins / appropriate repair runs:

    Tombstone(T=200) beats old value(T=100).
    The deleted value is no longer treated as live data.
~~~

A tombstone **is not a copy of the deleted value**. It is metadata representing a deletion or expiration state, stored and propagated across reads, writes, and compaction under Cassandra's rules.

Three consequences:

- **Logical deletion** and **physical space reclamation** happen at different times.
- Replicas can temporarily disagree; consistency level and repair affect whether clients read accurate state.
- Scanning many tombstones on the read path can increase CPU, I/O, latency, and trigger warnings or failures in Cassandra.

### 2.1. Distinguish Write Timestamp from `timestamp` Columns

The `occurred_at timestamp` column stores the **business timestamp** at millisecond precision; it is also a clustering key in our example table. A tombstone, like other mutations, has a **write timestamp** used for version reconciliation, usually in microseconds since Unix epoch.

~~~text
occurred_at = 2026-11-25T09:00:00Z
    -> event occurrence time, CQL value

write timestamp of DELETE = 1795597200123000
    -> mutation metadata, in microseconds
~~~

A delete issued today can delete event data from a year ago. Cassandra does not compare `occurred_at` to decide which delete wins; it uses **timestamp metadata** and reconciliation rules, where a tombstone beats a live cell on equal timestamps in applicable cases.

## 3. Deleting One Column: `DELETE column_name`

Suppose an event was written with all keys and `detail = 'GPS: ...'`. The business wants to **scrub only the sensitive detail** while keeping the event ID, event type, and source.

~~~sql
DELETE detail
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Here:

1. `DELETE detail` names the **regular column** to delete.
2. `WHERE` provides the **complete primary key of one row**.
3. Cassandra writes deletion metadata for `detail`, without deleting `event_type` or `source`.
4. On readback, `detail` typically appears as `null` while remaining columns keep the row alive.

Before and after example:

| Column | Before Delete | After `DELETE detail` |
|---|---|---|
| `event_type` | `SCAN` | `SCAN` |
| `detail` | `GPS: 10.77,106.70` | `null` on read |
| `source` | `gateway-1` | `gateway-1` |
| Primary key | Unchanged | Unchanged |

**Never assign `null` to primary key columns**. Partition and clustering keys are row identifiers/routing paths, not optional fields you delete individually like `detail`.

### 3.1. Reading Back with CQL

~~~sql
SELECT occurred_at, event_id, event_type, detail, source
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

`detail = null` in the result **does not prove** the column has a tombstone: a column that was never written also reads as `null`. To verify a delete operation, you need to know the prior data, the executed statement, and version conditions—not just a snapshot of current state.

### 3.2. Deleting Multiple Regular Columns

When you need to remove `detail` and `source` while keeping `event_type`:

~~~sql
DELETE detail, source
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

This is still **selective column deletion**, not deleting the entire row. Depending on the schema, static columns and collection types have separate rules; our illustrative examples use plain scalar columns to make scope clear.

## 4. Deleting an Entire Row: `DELETE FROM ... WHERE full_primary_key`

To remove **a specific event**, omit the column list after `DELETE` and keep the **complete primary key** in `WHERE`:

~~~sql
DELETE FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Logical outcome: the row with those exact five key components **is no longer visible** once the delete is applied and reads satisfy appropriate consistency. Cassandra typically represents this via a **row tombstone**, shadowing column values of that row key whose write timestamps are no newer than the delete.

Difference from `DELETE detail`:

| Operation | Scope | Does `event_type` remain? | Does `detail` remain? |
|---|---|---|---|
| `DELETE detail FROM ...` | One selected cell/column | May remain | Deleted |
| `DELETE detail, source FROM ...` | Two selected columns | May remain | Deleted |
| `DELETE FROM ...` with full row key | **Entire row** | No row left to read | No row left to read |

**Be careful with `repository.deleteById(key)`:** if `key` is a composite primary key, it must include both partition and clustering components; a lone `eventId` cannot identify a row in this table.

### 4.1. Deleting a Row Is Not a SQL Affected-Row Count

An unconditional `DELETE` can execute even when no data currently exists for the key. A successful CQL response **is not a reliable affected-row count** proving "one existing row was deleted".

If the contract requires "delete only if the row exists", Cassandra supports conditional deletes where appropriate:

~~~sql
DELETE FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?
IF EXISTS;
~~~

`IF EXISTS` uses a **lightweight transaction (LWT)**, which carries higher cost. The application must inspect `[applied]` and distinguish a failed condition from errors/timeouts. Doing a `SELECT` before an unconditional `DELETE` **is not a substitute** for an atomic condition, because another writer can modify the row between the two statements.

## 5. Deleting an Entire Partition: Missing Clustering Keys Can Wipe Many Rows

On `device_events_by_day`, the following statement specifies **all three partition key components** but **no clustering columns**:

~~~sql
-- WARNING: DELETES ALL EVENTS FOR THIS DEVICE ON THIS DAY.
DELETE FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?;
~~~

This is a **partition delete**: every row in the partition is marked deleted across that scope. Cassandra can use a **partition tombstone** to represent the operation; it differs from a sequence of per-event deletes in representation and cost.

~~~text
Partition (tenant=T1, device=D1, day=2026-11-25)

  09:30 — event C
  09:20 — event B
  09:10 — event A

DELETE FROM ... WHERE tenant_id=T1 AND device_id=D1 AND day=2026-11-25

  => A, B, and C all fall in the deleted scope.
     Other day partitions remain separate data paths.
~~~

**Do not give a DAO method a vague name** like `deleteEvents(deviceId)` if it actually deletes an entire partition. Distinguish `deleteOneEvent(fullKey)` from `deleteDeviceDay(tenant, device, day)`, validate permissions and scope, and guard large-scale delete operations with policies.

### 5.1. What Is a Range Tombstone?

When deleting over a **clustering range** supported by Cassandra/CQL and your exact version, the storage engine can represent the deleted range using a **range tombstone** instead of writing individual cell tombstones. This depends on clustering order and CQL restrictions; never assume every `WHERE occurred_at < ?` is a valid `DELETE` on every version/schema.

Important scopes to distinguish conceptually:

| Type | Typical Logical Scope |
|---|---|
| Cell tombstone | One regular column in one row |
| Row tombstone | One row identified by full primary key |
| Partition tombstone | Every row belonging to one partition |
| Range tombstone | A clustering slice of rows, when the operation is supported |

Internal storage may use different marker/cell structures depending on version and data types. For API design, focus on the **scope of data shadowed/deleted** rather than assuming one tombstone always equals a fixed number of bytes or a single physical object.

## 6. CQL `NULL` Differs from an Unwritten Column

Consider an existing row:

~~~text
event_type = SCAN
detail     = "Gate opened"
source     = gateway-1
~~~

The following three operations are **not equivalent**:

~~~sql
-- A: Update only event_type, WITHOUT mentioning detail.
UPDATE device_events_by_day
SET event_type = 'ALERT'
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;

-- B: Assign NULL to detail.
UPDATE device_events_by_day
SET detail = null
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;

-- C: Explicitly delete detail.
DELETE detail FROM device_events_by_day
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

Comparison:

| Case | `detail` after update | Does it emit a delete mutation for `detail`? |
|---|---|---|
| A — omits `detail` | **Keeps old value** | **No**, because the statement doesn't touch that column |
| B — `detail = null` | Reads as `null` | **Yes**, assigning null to a regular column creates a tombstone |
| C — `DELETE detail` | Reads as `null` | **Yes**, explicit deletion |

**Upsert note:** Standard `UPDATE` and `INSERT` in Cassandra do not require the row to exist beforehand because they have upsert semantics. Omitting a column in a write **does not** delete it. Assigning null **does** have a different mutation effect, even if `SELECT` returns `null` in both cases.

### 6.1. `INSERT` Omitting a Column vs. `INSERT` with `NULL`

~~~sql
-- Writes only event_type, leaving detail untouched:
INSERT INTO device_events_by_day (
    tenant_id, device_id, event_day, occurred_at, event_id, event_type
) VALUES (?, ?, ?, ?, ?, ?);

-- Writes detail column as NULL:
INSERT INTO device_events_by_day (
    tenant_id, device_id, event_day, occurred_at, event_id,
    event_type, detail
) VALUES (?, ?, ?, ?, ?, ?, null);
~~~

Because Cassandra's `INSERT` is also an upsert, if the row key already exists:

- The first statement **preserves the existing `detail` column** because it does not write to it.
- The second statement represents **deleting the `detail` value** at the mutation's timestamp (creating a tombstone).

If the row did not exist yet, both cases can make `detail` read as `null`; that **does not prove** identical storage effects. Do not write business logic based on "if it reads as null, the data was never written".

### 6.2. `NULL` Cannot Be Used for Primary Key Components

~~~sql
-- Invalid: a partition key component cannot be NULL.
INSERT INTO device_events_by_day (
    tenant_id, device_id, event_day, occurred_at, event_id, event_type
) VALUES (null, ?, ?, ?, ?, 'SCAN');
~~~

Primary keys locate rows and must be provided validly. There is no "delete a key column with null" to move an event to another key. Changing `event_day` or `occurred_at` means **changing the primary key**, requiring writing to the new row key and deleting the old row with proper consistency/idempotency.

## 7. Prepared Statements: `NULL` and `UNSET` Express Different Intents

The Java Driver allows a variable in a prepared statement to be:

- **Bound to a concrete value**: writes a new value.
- **Bound to `NULL`**: instructs Cassandra to delete the regular column value at that position.
- **Marked `UNSET`**: skips that variable in the mutation; creates no tombstone for the `UNSET` column.

`UNSET` here is a **driver-side bind-marker state**, not a text string `"UNSET"` stored in Cassandra, nor a literal CQL `SET col = UNSET` you can write arbitrarily.

Example with the same key:

~~~sql
UPDATE device_events_by_day
SET detail = ?, event_type = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Java Driver 4:

~~~java
package example.telemetry;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventDetailWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    public EventDetailWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
                "UPDATE device_events_by_day " +
                "SET detail = ?, event_type = ? " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND event_day = ? AND occurred_at = ? AND event_id = ?");
    }

    private BoundStatementBuilder base(
            UUID tenantId, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {
        return update.boundStatementBuilder()
                .setString(1, "SCAN")
                .setUuid(2, tenantId)
                .setUuid(3, deviceId)
                .setLocalDate(4, day)
                .setInstant(5, occurredAt)
                .setUuid(6, eventId);
    }

    public void keepExistingDetail(
            UUID tenantId, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {

        BoundStatement request = base(
                tenantId, deviceId, day, occurredAt, eventId)
                .unset(0)
                .build();

        session.execute(request);
    }

    public void removeDetail(
            UUID tenantId, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {

        BoundStatement request = base(
                tenantId, deviceId, day, occurredAt, eventId)
                .setToNull(0)
                .build();

        session.execute(request);
    }
}
~~~

Indices `0..6` here are **0-based bind marker positions** matching the order of `?` placeholders in the CQL. They are **not** primary key `ordinal` values from an entity. Both methods write `event_type='SCAN'` so the mutation has content; only **`detail`** is handled differently:

- `unset(0)`: does not update `detail` in this request.
- `setToNull(0)`: sends intent to delete `detail`, creating a tombstone.

`BoundStatementBuilder` is used to show the mutable builder API in the driver; with immutable `BoundStatement`, you must capture the returned instance from setter calls. Check your project's Java Driver version if APIs differ.

### 7.1. Why `UNSET` Is Especially Useful for `PATCH`

Suppose an API receives a partial update payload:

~~~json
{
  "eventType": "ALERT"
}
~~~

`detail` **being absent from the request** differs from:

~~~json
{
  "eventType": "ALERT",
  "detail": null
}
~~~

An intentional contract can specify:

| API Input | Meaning | Bind / Statement |
|---|---|---|
| `detail` omitted | Keep existing value | **UNSET** or omit column from CQL |
| `detail: null` | Delete detail | **NULL** or `DELETE detail` |
| `detail: "new value"` | Write new value | Bind concrete string |

To implement this correctly, the DTO/JSON parser must **distinguish an absent field from a null field**. Having only a plain `String detail` defaulting to `null` after deserialization loses that distinction. You can use a three-state wrapper, dedicated update commands, or explicit field-presence tracking in your chosen JSON library.

Never apply this rule silently across all APIs. Each product's PATCH endpoint must clearly define whether `null` means "delete", "no change", or "invalid input", and map it consistently.

## 8. Spring Data Mapping and the Risk of Accidental Null Writes

A Spring Data Cassandra entity for our example table has a composite key and regular columns:

~~~java
package example.telemetry;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() {}

    public DeviceEventKey(UUID tenantId, UUID deviceId,
            LocalDate eventDay, Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.deviceId = deviceId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof DeviceEventKey)) return false;
        DeviceEventKey other = (DeviceEventKey) candidate;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(deviceId, other.deviceId)
                && Objects.equals(eventDay, other.eventDay)
                && Objects.equals(occurredAt, other.occurredAt)
                && Objects.equals(eventId, other.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, deviceId, eventDay,
                occurredAt, eventId);
    }
}
~~~

Entity:

~~~java
package example.telemetry;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_events_by_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey id;

    @Column("event_type")
    private String eventType;

    @Column("detail")
    private String detail;

    @Column("source")
    private String source;

    public DeviceEvent() {}

    public DeviceEvent(DeviceEventKey id, String eventType,
                       String detail, String source) {
        this.id = id;
        this.eventType = eventType;
        this.detail = detail;
        this.source = source;
    }

    public DeviceEventKey getId() { return id; }
    public void setId(DeviceEventKey value) { id = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public String getDetail() { return detail; }
    public void setDetail(String value) { detail = value; }
    public String getSource() { return source; }
    public void setSource(String value) { source = value; }
}
~~~

Repository:

~~~java
package example.telemetry;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
~~~

`repository.findById(fullKey)` reads an event by full key; `repository.deleteById(fullKey)` expresses intent to delete the row. The public classes above belong in **separate Java files** in the same package with proper keyspace/entity-scan configuration.

### 8.1. Do Not Guess the Null Semantics of `save()`

Example:

~~~java
DeviceEvent event = new DeviceEvent(
        fullKey, "SCAN", null, "gateway-1");

repository.save(event);
~~~

Do not infer **from this code alone** that `detail=null` will definitely:

- Be sent as CQL `NULL` and create a tombstone; **or**
- Be skipped completely like `UNSET`.

Actual behavior depends on Spring Data Cassandra version, entity type, `InsertOptions`/`UpdateOptions`, how `save` maps null values, and custom converters. Especially during a **PATCH**, an entity built from a partial DTO can cause data loss if it writes too broadly unintentionally.

**Safe rule:** for a selective update, specify the exact columns to modify using `CqlTemplate`, `CassandraTemplate` with verified APIs/update options, or a `CqlSession` prepared statement. Inspect the actual emitted CQL and read back data in integration tests; never treat `save` as "merge only the fields the client mentioned" unless verified.

### 8.2. `CqlTemplate` for Column Deletes and Row Deletes

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlOperations;

public final class EventDeletionDao {
    private final CqlOperations cql;

    public EventDeletionDao(CqlOperations cql) {
        this.cql = cql;
    }

    public boolean deleteDetail(
            UUID tenantId, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {

        return cql.execute(
                "DELETE detail FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND event_day = ? AND occurred_at = ? AND event_id = ?",
                tenantId, deviceId, day, occurredAt, eventId);
    }

    public boolean deleteOneEvent(
            UUID tenantId, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {

        return cql.execute(
                "DELETE FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND event_day = ? AND occurred_at = ? AND event_id = ?",
                tenantId, deviceId, day, occurredAt, eventId);
    }
}
~~~

**Do not interpret the `boolean` returned by `cql.execute` as an affected-row count.** For unconditional mutations, success does not mean the row existed beforehand. If atomic existence checking and deletion are needed, consider LWT `IF EXISTS` with its corresponding cost.

When deleting an entire partition, expose a separate API with strict validation and explicit warnings rather than quietly dropping `occurredAt/eventId` from a method like those above.

## 9. TTL: Expiration Also Creates Tombstones

**TTL (Time To Live)** specifies the lifespan of written data. When TTL expires, the value is no longer treated as live; the storage engine must record **expiration metadata for data reconciliation**, tied to tombstones and subsequent cleanup.

Example setting a 3,600-second TTL for `detail`:

~~~sql
UPDATE device_events_by_day
USING TTL 3600
SET detail = 'temporary location'
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Here:

- The TTL of the `detail` value is **3,600 seconds** from when the mutation is applied under Cassandra's TTL rules.
- After TTL expires, `detail` is no longer read as a live value.
- `event_type` and `source` **do not auto-expire** just because `detail` was updated with a TTL.
- Physical data and expiration metadata may remain on disk until safe compaction/cleanup runs.

### 9.1. `INSERT` with TTL

~~~sql
INSERT INTO device_events_by_day (
    tenant_id, device_id, event_day, occurred_at, event_id,
    event_type, detail, source
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
USING TTL 86400;
~~~

In this example, the **non-key values** written in the mutation get a one-day TTL per Cassandra semantics; the primary key does not turn into a "nullable column" or a "column with arbitrary updatable TTL" like regular data.

If only `detail` should expire after one hour while `event_type` stays long-term, split the mutations like the `UPDATE ... USING TTL 3600 SET detail=...` example; do not apply TTL 86400 to every field expecting only one field to expire.

### 9.2. TTL Can Be Configured at the Table Level

~~~sql
CREATE TABLE temporary_device_events (
    device_id uuid,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id), event_id)
) WITH default_time_to_live = 604800;
~~~

`default_time_to_live = 604800` corresponds to one week. This is a **separate table example** for data sharing a uniform retention policy, not a recommendation to alter `device_events_by_day` if it holds data meant to be kept long-term.

Default TTL and per-statement explicit TTL must be understood under your Cassandra version's rules. Setting or changing TTL on a live production table affects data lifecycles, tombstones, and retention planning; plan migrations, testing, and storage capacity checks.

### 9.3. `TTL()` Is Not `WRITETIME()`

~~~sql
SELECT event_type, detail,
       TTL(detail) AS detail_ttl_seconds,
       WRITETIME(detail) AS detail_write_micros
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

| Expression | Unit / Meaning |
|---|---|
| `detail` | Live text value, or `null` if no live value exists |
| `TTL(detail)` | Remaining TTL seconds of a live cell with TTL, if applicable |
| `WRITETIME(detail)` | Microsecond CQL write timestamp of the live cell |

`TTL(detail)` can be `null` when there is no TTL or the cell has no live value; you **cannot** treat `TTL() = null` as proof there is no tombstone. `WRITETIME` is not a tool for listing existing tombstones in SSTables.

## 10. Why Do Null, `DELETE`, and TTL Affect Read Performance?

Cassandra SSTables are immutable after being written. A row can have multiple cell versions across memtables/SSTables and across replicas. On read, the system must merge matching versions, including tombstones.

~~~text
Older SSTable:
    (event A, detail = "v1", writetime = 100)

Memtable / Newer SSTable:
    (event A, tombstone(detail), writetime = 200)

SELECT detail:
    Must reconcile versions and tombstones.
    Logical result: detail = null.

Later compaction:
    Can purge old data and tombstones
    once safety conditions are satisfied.
~~~

If a partition holds thousands/millions of deleted or TTL-expired cells, queries may have to **scan many tombstones** to find enough live rows. A `LIMIT 20` clause does not always mean Cassandra only reads 20 cells from storage.

Metrics to monitor:

- p50/p95/p99 latency of `SELECT` by partition key and clustering range.
- Tombstones scanned per read, live cells scanned, and tombstone threshold warnings.
- Partition size, number of SSTables touched on read, hot partitions.
- Update/delete/TTL rates, pointless write mutations, and write amplification.
- Disk usage, compaction backlog, repair status, replica availability, and timeouts.
- Fetch/page counts and actual data read when using `Slice` or driver paging.

In real clusters, metric names and observability tools vary by version/distribution. Inspect **table metrics**, warning logs, and Cassandra admin tools; never guess tombstone ratios merely by looking at returned row counts.

### 10.1. A Common Paradox

~~~text
Client asks for: the 20 latest events of a device.
Partition has 1,000 events; the 980 newest events expired via TTL.
Client sees very little live data.

Yet Cassandra may still have to process many expiration markers
to determine which rows remain valid before returning results.
~~~

This is why you need **proper retention and partitioning design**. Shrinking `pageSize` or raising timeouts endlessly does not fundamentally solve a partition bloated with expired data.

## 11. `gc_grace_seconds`, Compaction, and Zombie Data Risk

Cassandra cannot arbitrarily drop tombstones too early because an offline replica might still hold a copy of the data **from before deletion**. One related setting is **`gc_grace_seconds`**, a safety window supporting deletion-marker synchronization before tombstones become eligible for garbage collection.

~~~sql
-- Example schema/retention check. Do not alter production without cause.
SELECT table_name, gc_grace_seconds, default_time_to_live
FROM system_schema.tables
WHERE keyspace_name = 'app_data'
  AND table_name = 'device_events_by_day';
~~~

Note:

1. **`gc_grace_seconds` is not TTL**. TTL determines when data expires; grace governs safe deletion-marker cleanup.
2. **Passing grace does not mean tombstones vanish instantly**. Compaction, SSTable overlap, related data conditions, and storage version affect purge eligibility.
3. **Compaction does not replace repair**. A replica that missed a delete can resurrect old data (*zombie data*) if tombstones are purged before copies synchronize under safety conditions.
4. **Do not habitually set `gc_grace_seconds` to 0** to save disk space; repair policy and system-specific conditions must be evaluated with operations teams.
5. Short vs. long TTL, compaction strategy, and repair cadence are **data-coupled operational decisions**, not a "Java setting" solved by annotations.

### 11.1. Illustrating Zombie Data Risk

~~~text
T0: Row has value "old" on replicas A, B, C.

T1: C goes offline. DELETE arrives at A and B.
    A/B hold tombstone; C still holds "old".

T2: Tombstone gets purged before safety conditions are met.

T3: C returns and introduces "old" during sync/reconciliation.
    With no tombstone left to block it, old data can reappear.
~~~

This model explains **why grace period, repair, consistency levels, and replica outages must be coordinated**. It does not predict every grace reduction creates zombies, but it is a risk you must analyze before changing settings.

### 11.2. Compaction Strategy and Time Series

For event data using time buckets and uniform retention, **TimeWindowCompactionStrategy (TWCS)** may be worth benchmarking on supported Cassandra versions. However:

- Late-arriving writes, differing per-column TTLs, and random updates/deletes can degrade windowing efficiency.
- An overly hot partition remains problematic even with TWCS.
- There is no single "best" compaction strategy for every table.
- Changing strategy or TTL in production requires a migration/measurement plan.

Do not turn on TWCS or shorten grace just because this lesson discusses tombstones; evaluate real access patterns and operational constraints.

## 12. `DELETE` with Timestamps and Late-Arriving Data

Tombstones also carry a **write timestamp** just like regular mutations. For the same `detail` cell, suppose:

| Mutation | Write timestamp (µs, simulated) | Effect After Reconciliation |
|---|---:|---|
| Write `detail='old'` | 100 | Initial value |
| `DELETE detail` | 300 | **Tombstone beats** old value |
| Late write `detail='late'` | 200 | **Does not resurrect value** while tombstone 300 is active |
| Truly newer write `detail='new'` | 400 | Can beat tombstone 300 per reconciliation rules |

~~~sql
-- Illustrates metadata ordering only.
UPDATE device_events_by_day
USING TIMESTAMP 100
SET detail = 'old'
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;

DELETE detail FROM device_events_by_day
USING TIMESTAMP 300
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;

UPDATE device_events_by_day
USING TIMESTAMP 200
SET detail = 'late'
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

Values `100/200/300` represent microseconds since Unix epoch **strictly for diagram comparison**. Never run tiny old timestamps against production rows written with current timestamps. In real tests, use a fresh fixture row and controlled microsecond timestamps.

**Do not treat a tombstone as a permanent write ban.** A new mutation with a higher write timestamp can rewrite the cell. If business rules require "a deleted event can never be recreated", enforce authorization, idempotency, lifecycle checks, and validation rather than relying solely on `DELETE`.

### 12.1. Cell-Level LWW Does Not Replace Business Invariants

If two writers update `detail` and `source` with differing timestamps, the result can combine columns from both commands. Changing `detail` to null does not alter `source`, and vice versa.

For a rule like "allow deleting detail only while event status is OPEN", consider CQL conditional mutations/LWT where semantics fit, check `[applied]`, and handle conflicts. LWT adds latency cost and does not create multi-table ACID transactions automatically. Never combine `USING TIMESTAMP` arbitrarily with LWT.

## 13. Deletes, TTL, and Queries Across Multiple Partitions

A time-series table has **day as part of the partition key**. Deleting the Nov 25 partition is completely different from deleting the day before. To delete 30 days of a device's history, the system must know **the relevant day buckets** and run a rate-limited process.

Do not write:

~~~sql
-- Wrong intent: missing partition key components;
-- not how to delete all events for a device.
DELETE FROM device_events_by_day
WHERE device_id = ?;
~~~

For long-term retention management:

1. Define **retention durations** by tenant/device and legal requirements.
2. Pick sensible TTLs when data shares a uniform lifecycle.
3. For scheduled partition deletion, enumerate valid buckets/key tuples and rate-limit execution.
4. Avoid issuing millions of tiny per-row `DELETE`s in one partition when retention/bucketing handles it better.
5. Monitor tombstone counts, disk/compaction/repair after cleanup runs.
6. For sensitive-data deletion requirements, do not equate "invisible to queries" with **immediate physical erasure across all replicas, backups, and snapshots**; enforce aligned security/retention policies.

**Batch statements are not magic** for massive delete campaigns. Cross-partition batches increase coordinator load and do not turn multiple statements into instant physical deletion. Prefer bucketed design and controlled execution.

## 14. Pagination Does Not Fix Tombstone Scans

Spring Data Cassandra supports `Slice<T>` and `CassandraPageRequest` for multi-row reads:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventPageRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM device_events_by_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 AND event_day = ?2")
    Slice<DeviceEvent> findInDay(
            UUID tenantId, UUID deviceId, LocalDate day,
            Pageable pageable);
}
~~~

Fetching the first page and continuing:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<DeviceEvent> first = repository.findInDay(
        tenantId, deviceId, day, CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<DeviceEvent> second = repository.findInDay(
            tenantId, deviceId, day, first.nextPageable());
}
~~~

**Distinctions:**

- Page size caps rows returned in **one fetch page**, not the maximum tombstones storage must examine.
- `LIMIT 20` caps total rows returned by the query, **not proving only 20 cells were scanned**.
- Paging state is bound to the exact CQL/bind values; never reuse one day's cursor for another day.
- Deletes/TTLs occurring mid-pagination can alter the dataset. Paging state does not provide an immutable snapshot across requests.

If p99 is high due to tombstones in a hot partition, shrinking page size only affects fetch behavior slightly. Analyze partition design, live-data ratio, TTL lifecycle, and compaction.

## 15. Verifying with CQL: `NULL` Results Are Not Enough to Conclude

Suppose a row was created:

~~~sql
INSERT INTO device_events_by_day (
    tenant_id, device_id, event_day, occurred_at, event_id,
    event_type, detail, source
) VALUES (?, ?, ?, ?, ?, 'SCAN', 'secret', 'gateway-1');
~~~

After executing `DELETE detail`, run:

~~~sql
SELECT event_type, detail, source,
       WRITETIME(event_type) AS type_write_us,
       WRITETIME(detail) AS detail_write_us,
       TTL(detail) AS detail_ttl_s
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Result after delete is applied:

~~~text
event_type       = SCAN
detail           = null
source           = gateway-1
detail_write_us  = null (no live cell for WRITETIME to return)
detail_ttl_s     = null (no live cell TTL)
~~~

**Do not infer from `detail_write_us=null` that "there is no tombstone".** `WRITETIME` is a CQL function for live cell data where supported, not a tombstone inventory tool. Deep storage investigation requires Cassandra metrics/diagnostics, not just a single-row `SELECT`.

### 15.1. Inspecting Schema and TTL Configuration

~~~sql
SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'app_data'
  AND table_name = 'device_events_by_day';

SELECT default_time_to_live, gc_grace_seconds
FROM system_schema.tables
WHERE keyspace_name = 'app_data'
  AND table_name = 'device_events_by_day';
~~~

`app_data` is only an example keyspace; substitute your application's provisioned keyspace. `DESCRIBE TABLE` is a `cqlsh` command, not a standard prepared CQL statement sent over `CqlSession`.

## 16. Integration Tests: `NULL` Deletes, `UNSET` Preserves

To verify exact semantics, use a **Cassandra test instance** with the table created and fixture rows using dedicated keys. A test can:

1. Write `detail='initial'`, `event_type='SCAN'`.
2. Prepared `UPDATE` with `detail` as `UNSET` and `event_type='ALERT'`; verify `detail` remains `initial`.
3. Prepared `UPDATE` with `detail` as `NULL`; verify `detail` becomes `null` while `event_type` remains present.
4. Rewrite `detail` with a **newer** mutation when allowed by contract; verify the value can become live again.
5. Delete the **exact row** using the full primary key; verify other rows in the partition remain intact.
6. In a separate isolated test, delete an **entire partition** and verify all rows in that partition are affected while other partitions remain intact.

### 16.1. Integration Test Skeleton with Java Driver

~~~java
package example.telemetry;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class NullUnsetTombstoneIntegrationTest {

    @Autowired CqlSession session;

    @Test
    void unsetPreservesColumnButNullDeletesIt() {
        UUID tenant = UUID.randomUUID();
        UUID device = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        LocalDate day = LocalDate.of(2026, 11, 25);
        Instant occurredAt = Instant.parse("2026-11-25T09:00:00Z");

        PreparedStatement insert = session.prepare(
                "INSERT INTO device_events_by_day " +
                "(tenant_id, device_id, event_day, occurred_at, event_id, " +
                "event_type, detail, source) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)");

        session.execute(insert.bind(
                tenant, device, day, occurredAt, eventId,
                "SCAN", "initial", "gateway-1"));

        PreparedStatement update = session.prepare(
                "UPDATE device_events_by_day " +
                "SET detail = ?, event_type = ? " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND event_day = ? AND occurred_at = ? AND event_id = ?");

        var unsetBuilder = update.boundStatementBuilder()
                .unset(0)
                .setString(1, "ALERT")
                .setUuid(2, tenant)
                .setUuid(3, device)
                .setLocalDate(4, day)
                .setInstant(5, occurredAt)
                .setUuid(6, eventId);
        session.execute(unsetBuilder.build());

        PreparedStatement select = session.prepare(
                "SELECT detail, event_type FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND event_day = ? AND occurred_at = ? AND event_id = ?");

        Row afterUnset = session.execute(
                select.bind(
                        tenant, device, day, occurredAt, eventId)).one();
        assertNotNull(afterUnset);
        assertEquals("initial", afterUnset.getString("detail"));
        assertEquals("ALERT", afterUnset.getString("event_type"));

        var nullBuilder = update.boundStatementBuilder()
                .setToNull(0)
                .setString(1, "ALERT")
                .setUuid(2, tenant)
                .setUuid(3, device)
                .setLocalDate(4, day)
                .setInstant(5, occurredAt)
                .setUuid(6, eventId);
        session.execute(nullBuilder.build());

        Row afterNull = session.execute(
                select.bind(
                        tenant, device, day, occurredAt, eventId)).one();
        assertNotNull(afterNull);
        assertTrue(afterNull.isNull("detail"));
        assertEquals("ALERT", afterNull.getString("event_type"));
    }
}
~~~

The test above uses Java 10+ `var` and driver 4, assuming schema/keyspace already exist. On multi-replica Cassandra, choose suitable consistency and test setup so unconverged reads are not mistaken for semantic bugs. **This is illustrative code and has not been executed in STEP 4**.

An integration test verifies only **logical outcomes** via CQL; it does not measure physical tombstone counts. To compare tombstone scans before/after, run metrics/benchmarks in an isolated environment with controlled load and compaction policies.

### 16.2. Testing Exact Row vs. Exact Partition `DELETE`

Suggested fixture:

~~~text
Partition P1 = (tenant A, device X, day 25):
    event e1, e2, e3

Partition P2 = (tenant A, device X, day 24):
    event e4

Partition P3 = (tenant A, device Y, day 25):
    event e5
~~~

First test:

~~~sql
-- Delete only e2 when full clustering key is known:
DELETE FROM device_events_by_day
WHERE tenant_id = ? AND device_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

Expect `e1/e3` to remain in P1; `e4/e5` in P2/P3 are untouched. Second test, with a **fresh** fixture: supply only the partition key to `DELETE` and confirm all of P1 is deleted while P2/P3 are untouched. Never run negative/destructive tests against production or shared data.

## 17. Common CRUD Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Passing `null` when meaning "do not update" | Creates tombstones, can wipe old data | Distinguish absent from null; use `UNSET` or omit column |
| Using `save(entity)` for PATCH without checking null mapping | May write too broadly unintentionally | Use explicit-column updates and integration tests |
| `DELETE` missing clustering keys | Can wipe an entire partition instead of one event | Require complete row key for delete-one operations |
| Treating successful `DELETE` as affected-row-count = 1 | Returns wrong business outcomes | Use a fitting contract or LWT `IF EXISTS` if needed |
| Assuming `detail=null` proves no tombstone exists | Confuses missing cell with deleted cell | Rely on mutation history, schema, and diagnostics |
| Setting TTL on the entire event when only `detail` should expire | Loses columns that should persist | Set TTL only on expirable columns or split read models |
| Forgetting TTL on an upsert path | Data outlives policy expectations | Design lifecycle and test every write path |
| Repeatedly retrying TTL writes | Shifts expiration deadline | Choose retry/idempotency policies accounting for TTL |
| Lowering `gc_grace_seconds` without justification | Zombie data risk if a replica misses deletes | Coordinate repair, compaction, and availability |
| Deleting millions of rows individually in one hot partition | Tombstone scans, write amplification, and p99 spikes | Time bucketing, retention, rate limiting, and monitoring |
| Assuming `LIMIT 20` only scans 20 cells | Query may still scan many tombstones | Monitor metrics and fix data modeling |
| Trying to change a primary key by assigning `null` | Invalid CQL | Write under new key, then handle old key |
| Reading via `LOCAL_ONE` and assuming every replica deleted it | May read from unconverged replica | Choose consistency/repair matching requirements |
| Treating tombstones as instant physical deletion across backups | Risk of violating retention/privacy policies | Manage replicas, snapshots, backups, and lifecycles |

## 18. Practice Exercises

A logistics application stores package scan events:

~~~sql
CREATE TABLE package_scans_by_day (
    tenant_id uuid,
    package_id uuid,
    scan_day date,
    scanned_at timestamp,
    scan_id uuid,
    scan_type text,
    location_note text,
    operator_id uuid,
    PRIMARY KEY (
        (tenant_id, package_id, scan_day),
        scanned_at, scan_id
    )
) WITH CLUSTERING ORDER BY (scanned_at DESC, scan_id ASC);
~~~

### Exercise A — Delete Sensitive Content, Keep Event

Policy: after 24 hours, `location_note` must be removed, while `scan_type`, `operator_id`, `scanned_at`, and keys are kept. Tasks:

1. Write `UPDATE ... USING TTL 86400 SET location_note=?` with the full primary key.
2. Write `DELETE location_note FROM ... WHERE` to proactively delete before TTL.
3. Explain why `DELETE FROM ... WHERE fullPrimaryKey` is a **different** operation.
4. List the compaction/repair/retention policies you must check if data must truly be erased from all replicas and backups.

CQL solution skeleton:

~~~sql
-- Set a 1-day TTL only on location_note in this statement.
UPDATE package_scans_by_day
USING TTL 86400
SET location_note = ?
WHERE tenant_id = ? AND package_id = ? AND scan_day = ?
  AND scanned_at = ? AND scan_id = ?;

-- Proactively delete exactly one column of one specific row.
DELETE location_note FROM package_scans_by_day
WHERE tenant_id = ? AND package_id = ? AND scan_day = ?
  AND scanned_at = ? AND scan_id = ?;
~~~

### Exercise B — PATCH and Three States

Endpoint:

~~~text
PATCH /tenants/{tenantId}/packages/{packageId}/scans/{scanId}
~~~

If the client sends:

~~~json
{"scanType":"REVIEWED"}
~~~

then `location_note` must **remain unchanged**. If the client sends:

~~~json
{"locationNote":null}
~~~

then `location_note` must **be deleted**. If it sends:

~~~json
{"locationNote":"verified"}
~~~

then write the new value. Design a DTO distinguishing *absent/null/value* and map to **UNSET/NULL/bound value** or targeted CQL mutations. Because the URL lacks `scan_day`/`scanned_at`, explain how to resolve the full key via a locator/read model or change the API contract; never delete from this table using `scanId` alone.

### Exercise C — Deleting One Day and Checking Blast Radius

Write a `DELETE` for **one row** and a `DELETE` for an **entire partition** by `(tenant_id, package_id, scan_day)`. Create a two-day, two-package fixture. Explicitly verify data outside the delete scope remains intact.

### Exercise D — Tombstone Scans and Retention

A device produces 2 million scans/day, and 95% of `location_note` values expire in one day. The page listing the 50 latest scans has high p99 latency. Propose:

- Hourly bucketing or sharding if data distribution warrants it.
- Keeping only necessary columns and separating data with different TTLs when helpful.
- Checking tombstone scans, partition size, compaction/repair/TTL, and load.
- Benchmarking without equating `LIMIT 50` to "scanning 50 cells".
- Evaluating table compaction/retention strategies against production requirements.

### Self-Check Questions

1. Why does `UPDATE detail=null` differ from `UPDATE event_type='SCAN'` omitting `detail`?
2. Does `UNSET` in a prepared statement mean the same as `NULL`?
3. How do `DELETE detail FROM ...` and `DELETE FROM ...` differ in scope?
4. When supplying only the partition key to `DELETE FROM`, what can happen?
5. If a row reads `detail=null`, does it definitely contain a tombstone?
6. Once TTL expires, is disk space guaranteed to be reclaimed immediately?
7. How does `TTL(detail)` differ from `WRITETIME(detail)`?
8. Is `gc_grace_seconds` a business data TTL?
9. Why is repair needed before tombstones are purged under safety conditions?
10. Does `LIMIT 20` guarantee Cassandra examines only 20 cells?
11. Does `repository.save(entity)` with a null field always use `UNSET` in every version?
12. What does `IF EXISTS` on a `DELETE` solve, and what is the trade-off?

**Suggested Answers:** (1) assigning null expresses deletion intent; omitting a column leaves it unchanged; (2) no; (3) single column vs entire row; (4) deletes the entire partition; (5) no; (6) no; (7) remaining lifespan in seconds vs microsecond write timestamp; (8) no; (9) prevents stale replicas from resurrecting old data; (10) no; (11) no, verify actual behavior; (12) atomic existence check via LWT, at higher latency/cost.

## 19. Pre-Deployment Checklist

- [ ] Confirm exact **partition key and clustering columns** before writing any `DELETE`.
- [ ] Distinguish **column**, **row**, **partition**, and **clustering-range** deletes.
- [ ] Delete a single row using the **complete primary key**, never omitting clustering keys.
- [ ] Never pass `null` when the intent is "leave the existing value unchanged".
- [ ] Ensure PATCH APIs cleanly distinguish **absent / null / concrete value** fields.
- [ ] Have prepared statements use `UNSET` for fields to keep and `NULL` for intentional deletion.
- [ ] Never treat `save(entity)` as a partial-field merge without testing null mapping.
- [ ] When using `CqlTemplate` or the driver directly, bind parameters in exact order and type.
- [ ] Understand TTL produces expired data/tombstones; never treat TTL as instant byte reclamation.
- [ ] Verify `default_time_to_live`, `gc_grace_seconds`, and compaction strategy on real tables.
- [ ] Establish repair cadence and replica incident procedures before changing grace periods.
- [ ] Never use `WRITETIME`/`TTL` to conclude physical tombstones are gone.
- [ ] Account for retries, write timestamps, and late-arriving updates/deletes.
- [ ] Avoid unbounded batch deletes across many partitions.
- [ ] Add integration tests for `UNSET` vs `NULL`, delete-one vs delete-partition, and TTL.
- [ ] Monitor tombstones scanned, p95/p99, partition size, compaction/repair, and timeouts.
- [ ] Define backup/snapshot policies if sensitive data must be erased per compliance rules.
- [ ] Do not assume from a lesson's `WRITTEN` status that example code was executed in QA/production.

## References

- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — Storage Engine](https://cassandra.apache.org/doc/latest/cassandra/architecture/storage-engine.html).
- [Apache Cassandra — Compaction](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/index.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/).
