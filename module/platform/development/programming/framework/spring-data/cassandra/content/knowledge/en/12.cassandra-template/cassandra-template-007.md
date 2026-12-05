# Writing Null Values, Skipping Values, and Partial Updates

> **Chapter:** CassandraTemplate  
> **Context:** Spring Data Cassandra accesses Apache Cassandra using a distributed data model through entity mapping, repositories, `CassandraTemplate`, and the Java driver/CQL.  
> **Focus:** Understand the three completely different meanings of **writing null**, **omitting a column update**, and **partial updates**; avoid accidentally deleting data or creating tombstones when implementing PATCH APIs.

## 1. Scenario: Updating One Device Attribute Without Losing Others

An IoT system has a device state table. Each device has a display name, battery level, firmware version, and updated timestamp; the system also stores event history in a separate table keyed by device and UTC day.

Example current state:

~~~text
device_id       = 11111111-1111-4111-8111-111111111111
display_name    = "Warehouse A sensor"
battery_percent = 72
firmware        = "1.2.3"
updated_at      = 2026-11-25T08:00:00Z
~~~

An operator calls a PATCH API to change **only the battery percentage** to `68`. If the application builds an entity with only `batteryPercent=68` and `displayName=null` and performs the wrong write operation, it can wipe out the existing display name instead of preserving it.

Another request lets the operator **clear the display name**, where sending `"displayName": null` is intentional. Meanwhile, when a client **omits `displayName`**, the intent is "do not touch this column."

These are the three critical states:

| Field in PATCH Request | Business Intent | Action in Cassandra |
| --- | --- | --- |
| `displayName` omitted | Keep existing name | **Do not write** to the `display_name` column |
| `displayName: null` present | Clear name value | Write `NULL`/`DELETE` for the column, creating deletion metadata |
| `displayName: "Warehouse B"` present | Change to new value | Write a new value to the column |

**Do not equate null with "nothing to update."** This is the core distinction across `CassandraTemplate`, the generated CQL, and the actual mutation in Cassandra.

## 2. Preparing the Table and Entity for the Running Example

The examples use the `telemetry` keyspace. In a single-node demo environment:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry.device_state_by_id (
    device_id       uuid PRIMARY KEY,
    display_name    text,
    battery_percent int,
    firmware        text,
    updated_at      timestamp
);
~~~

`SimpleStrategy` and RF=1 are suitable only for learning. Multi-node/multi-datacenter production environments require a replication strategy and consistency evaluated against actual topology.

The table's primary key is `device_id`, so modifying state only requires knowing the device; Cassandra can route directly to the corresponding partition. State query:

~~~sql
SELECT device_id, display_name, battery_percent, firmware, updated_at
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Seed sample data:

~~~sql
INSERT INTO telemetry.device_state_by_id
(device_id, display_name, battery_percent, firmware, updated_at)
VALUES (
    11111111-1111-4111-8111-111111111111,
    'Warehouse A sensor',
    72,
    '1.2.3',
    '2026-11-25T08:00:00Z'
);
~~~

Java mapping:

**`DeviceState.java`**

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_state_by_id")
public class DeviceState {

    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("display_name")
    private String displayName;

    @Column("battery_percent")
    private Integer batteryPercent;

    @Column("firmware")
    private String firmware;

    @Column("updated_at")
    private Instant updatedAt;

    public DeviceState() { }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public Integer getBatteryPercent() { return batteryPercent; }
    public void setBatteryPercent(Integer value) { batteryPercent = value; }

    public String getFirmware() { return firmware; }
    public void setFirmware(String value) { firmware = value; }

    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
}
~~~

Use `Integer` instead of `int` for a value that can be absent/null. A nullable Java type **does not by itself dictate** whether Cassandra skips the column or writes a tombstone: that depends on the statement sent and how binding/mapping works.

In Spring Boot with `spring-boot-starter-data-cassandra`, demo connection configuration:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

The datacenter name must match the cluster; `datacenter1` is only an example. Create the schema via migrations before starting the application; do not treat an entity class as proof the table already exists.

## 3. Three States at the CQL Level: VALUE, NULL, and UNSET

Cassandra uses the concept of a **cell mutation**. For a regular column:

1. **Write a real value:** a mutation creates/updates the cell.
2. **Write null or DELETE:** records deletion semantics, typically generating a **tombstone** so the distributed system reconciles replicas.
3. **Omit the column or bind marker as UNSET:** makes no modification to that cell in the statement.

Examples:

~~~sql
-- Write value: change battery percentage; name and firmware are untouched.
UPDATE telemetry.device_state_by_id
SET battery_percent = 68,
    updated_at = '2026-11-25T08:05:00Z'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

~~~sql
-- Clear current name: writes a tombstone for the display_name column.
UPDATE telemetry.device_state_by_id
SET display_name = null
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

More explicit syntax for clearing a column:

~~~sql
DELETE display_name
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

In both delete examples, `display_name` no longer holds a visible value. However, that **does not** mean Cassandra immediately purged the old bytes from disk. Tombstones and compaction govern when deleted data is physically removed.

**`UNSET` is not a CQL literal like `NULL`.** It is a state of a **bind variable** when executing prepared/bound statements via the driver. You do not write `SET display_name = UNSET` as normal CQL syntax. When you want to leave a column untouched, the simplest approach is to **omit it from the `SET` clause** or bind `UNSET` if the prepared CQL statement includes that placeholder.

## 4. How Does UNSET Differ from NULL in Prepared Statements?

Suppose a prepared query handles two columns:

~~~sql
UPDATE telemetry.device_state_by_id
SET display_name = ?, updated_at = ?
WHERE device_id = ?;
~~~

For the first bind marker:

| Bound Value for `display_name` | Expected Behavior |
| --- | --- |
| String `"Warehouse B"` | Updates name to `Warehouse B` |
| `NULL` via `setToNull(...)` | Clears existing name, producing a mutation/tombstone |
| `UNSET` via `unset(...)` | Leaves name untouched; other columns are still updated |

Java Driver 4.x provides `BoundStatementBuilder`. The following snippet expresses all three states:

~~~java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatementBuilder;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class DeviceNameWriter {
    private final CqlSession session;
    private final PreparedStatement statement;

    public DeviceNameWriter(CqlSession session) {
        this.session = session;
        this.statement = session.prepare(
            "UPDATE telemetry.device_state_by_id "
          + "SET display_name = ?, updated_at = ? "
          + "WHERE device_id = ?");
    }

    public void updateName(
            UUID deviceId, NameChange change, Instant now) {
        BoundStatementBuilder builder = statement.boundStatementBuilder()
            .setInstant(1, now)
            .setUuid(2, deviceId);

        switch (change.kind()) {
            case KEEP -> builder.unset(0);
            case CLEAR -> builder.setToNull(0);
            case SET -> builder.setString(0, change.value());
        }

        session.execute(builder.build());
    }

    public enum Kind { KEEP, CLEAR, SET }

    public record NameChange(Kind kind, String value) { }
}
~~~

Indices `0`, `1`, `2` correspond to marker positions in the prepared statement. `KEEP` is shown alongside updating `updated_at`; if a request **changes no fields at all**, the service should reject it or return a no-op rather than writing a meaningless `updated_at`.

**Required invariants:** disallow `SET` with a null value; disallow a null `deviceId`; validate name length, authorization, and timestamp policy. Place constructors/validators on `NameChange` to enforce invariants instead of trusting callers to build valid objects.

Calling `unset(0)` applies only to eligible markers in a statement; **you cannot unset a required partition key**. If `device_id` is UNSET/NULL, Cassandra has no valid routing key. Do not infer from unsetting a data column that primary key columns can be unset as well.

## 5. CassandraTemplate: Partial Updates Without Constructing a Full Entity

Spring Data Cassandra provides `CassandraTemplate` and the `Query`, `Criteria`, and `Update` abstractions. To change **one column** while keeping others intact, use a query/update operation instead of creating an entity filled with null fields.

Example service updating battery percentage:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;
import org.springframework.stereotype.Service;

@Service
public class DeviceBatteryService {
    private final CassandraTemplate template;

    public DeviceBatteryService(CassandraTemplate template) {
        this.template = template;
    }

    public void changeBattery(UUID deviceId, Integer percent) {
        if (deviceId == null || percent == null
                || percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Invalid deviceId or batteryPercent");
        }

        Query query = Query.query(
            Criteria.where("device_id").is(deviceId));

        Update update = Update
            .update("battery_percent", percent)
            .set("updated_at", Instant.now());

        template.update(query, update, DeviceState.class);
    }
}
~~~

Semantically, the generated statement only needs to update `battery_percent` and `updated_at` in the matching `device_id` partition. `display_name` and `firmware` **are not in the write request**, so they remain untouched.

`CassandraTemplate` translates `Criteria` and `Update` into a query using entity mapping; it does not turn a query missing a partition key into an efficient query. For a single-partition-key table like `device_state_by_id`, updating by `device_id` routes cleanly.

### Choosing Between APIs

| API | Primary Goal | Notes for Partial Updates |
| --- | --- | --- |
| `CassandraTemplate.update(Query, Update, Class)` | Explicitly lists columns to change while reusing mapping | Ideal for avoiding accidental writes to omitted fields |
| `CassandraTemplate.update(entity)` | Persists a mapped entity | Do not assume it infers which fields were sent in a PATCH |
| `CassandraRepository.save(entity)` | Saves an entity by ID | Does not replace a tri-state PATCH contract |
| `CqlSession` with prepared statements | Controls `setToNull`, `unset`, TTL, consistency, and exact CQL | You handle binding, mapping, and query constraints directly |

**Important:** how the framework handles null fields when turning a **full entity** into a statement can depend on the Spring Data Cassandra version, write options, and mapping behavior. Do not assume `save(entity)` follows a universal rule like "null is always skipped" or "null always creates a tombstone" without inspecting the actual CQL. For PATCH operations, explicitly define mutations via `Update` or intentional prepared statements.

## 6. Why an Entity with Null Fields Cannot Represent PATCH

Suppose a client sends only:

~~~json
{
  "batteryPercent": 68
}
~~~

If a deserializer creates an object:

~~~java
DeviceState input = new DeviceState();
input.setBatteryPercent(68);
~~~

then `input.getDisplayName() == null`. Yet the Java object **cannot tell** whether the client omitted the field or explicitly sent `"displayName": null`. Two distinct requests produce the exact same entity:

~~~json
{"batteryPercent": 68}
~~~

~~~json
{"batteryPercent": 68, "displayName": null}
~~~

Therefore, a plain DTO with `String displayName` cannot preserve **field presence** when omitted and null carry different meanings.

### Designing a Tri-State DTO

Each field can be modeled as:

~~~java
public enum PatchKind {
    ABSENT,  // field omitted from request
    CLEAR,   // field explicitly sent as null
    SET      // field has a new value
}

public record FieldPatch<T>(PatchKind kind, T value) {
    public static <T> FieldPatch<T> absent() {
        return new FieldPatch<>(PatchKind.ABSENT, null);
    }

    public static <T> FieldPatch<T> clear() {
        return new FieldPatch<>(PatchKind.CLEAR, null);
    }

    public static <T> FieldPatch<T> set(T value) {
        if (value == null) throw new IllegalArgumentException("value null");
        return new FieldPatch<>(PatchKind.SET, value);
    }
}
~~~

An update request can hold:

~~~java
public record DeviceStatePatch(
    FieldPatch<String> displayName,
    FieldPatch<Integer> batteryPercent,
    FieldPatch<String> firmware
) { }
~~~

In a real application, the controller/deserializer must retain property presence. You can parse JSON with Jackson `JsonNode` and check `has(...)`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

FieldPatch<String> displayNamePatch(JsonNode body) {
    if (!body.has("displayName")) {
        return FieldPatch.absent();
    }

    JsonNode node = body.get("displayName");
    if (node.isNull()) {
        return FieldPatch.clear();
    }

    if (!node.isTextual()) {
        throw new IllegalArgumentException(
            "displayName must be a string or null");
    }

    return FieldPatch.set(node.asText());
}
~~~

`JsonNode.has("displayName")` distinguishes an omitted property from a property set to `null` (represented by `NullNode`). For all other fields, still validate types, ranges, and allowed values; never silently coerce arbitrary nodes to strings.

**PATCH rules are an API contract decision.** If the product forbids clearing `batteryPercent`, a `"batteryPercent": null` request must be rejected rather than clearing the field or turning it into `0`.

## 7. Handling PATCH in the Service Without Writing Absent Fields

For fields allowed to be cleared, the service builds mutations from the validated DTO. Conceptual flow:

~~~text
Input:
  displayName = ABSENT
  batteryPercent = SET(68)
  firmware = ABSENT

Mutation:
  UPDATE battery_percent = 68
  UPDATE updated_at = currentTime

Not updated:
  display_name
  firmware
~~~

When a field is `CLEAR`, produce an intentional deletion mutation:

~~~text
Input:
  displayName = CLEAR
  batteryPercent = ABSENT
  firmware = ABSENT

Mutation:
  DELETE display_name
  or UPDATE display_name = null
~~~

Simple organization for an optional field:

~~~java
public void applyDisplayName(
        UUID deviceId, FieldPatch<String> patch) {

    switch (patch.kind()) {
        case ABSENT -> {
            return;
        }
        case CLEAR -> clearDisplayName(deviceId);
        case SET -> rename(deviceId, patch.value());
    }
}
~~~

`clearDisplayName` and `rename` must use CQL/`Update` targeting only that column; do not call `repository.save` with a partial entity and assume it behaves as a patch.

When updating multiple fields in **the same row**, build a single statement setting those columns instead of issuing multiple independent updates. This reduces round-trips and makes the mutation explicit, though it does not create multi-partition ACID transactions.

### Warning About Update Timestamps

If a request has `ABSENT` for every field, do not accidentally bump `updated_at`; doing so creates a mutation when the user requested no changes. Pick a clear policy: return 400 or a no-op per contract, and update `updated_at` only when actual changes are accepted.

## 8. Writing Null Creates Tombstones: What Does That Mean?

Cassandra is designed for distributed storage across multiple replicas. Deleting data is not as simple as erasing bytes on one disk: another replica might temporarily miss the deletion mutation. Cassandra uses **tombstones** to represent deleted data and enable state reconciliation.

When executing:

~~~sql
UPDATE telemetry.device_state_by_id
SET display_name = null
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

or:

~~~sql
DELETE display_name
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

deletion markers must be retained according to retention rules, replica repair, TTL, and compaction. Continuously writing nulls across many fields/rows creates unnecessary tombstones, increasing read costs and background overhead.

**Not all tombstones are bugs.** When business logic genuinely needs to clear a value, tombstones are Cassandra's normal semantics. The problem is generating massive tombstones by mistaking null for "skip field."

### Comparing Both Flows

~~~text
Correct flow:
  PATCH {batteryPercent:68}
    → UPDATE battery_percent=68
    → display_name, firmware unchanged

Wrong flow:
  PATCH {batteryPercent:68}
    → build entity: name=null, battery=68, firmware=null
    → emit mutations deleting name and firmware
    → data loss + unnecessary tombstones
~~~

When monitoring, track read/write latency, tombstones scanned, compaction backlog, and partition size. Do not try to fix excessive tombstones by recklessly lowering `gc_grace_seconds`: tombstone retention is tied to repair and preventing deleted data from resurrecting if replicas fall out of sync.

## 9. A NULL Read Result Does Not Tell Data History

Suppose you query:

~~~sql
SELECT display_name
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

The application receives `null`. This could happen because:

- The column was never written on that row.
- The value was cleared with `DELETE` / `SET ... = null`.
- The column's TTL expired.
- A read hit a replica or consistency level that has not yet seen the latest mutation, depending on conditions.

From a returned `null` alone, **you cannot determine with certainty** whether a value "never existed" or "existed and was later deleted." If the product must distinguish these states, model explicit business metadata—such as `neverSet` / `clearedAt` flags or an audit history table.

Do not overload `NULL` as a complex business state if the application needs to query by that state. Cassandra is not a relational database with general-purpose `IS NULL` predicates indexed across arbitrary columns.

## 10. Omitted Columns and UNSET Are Not Identical in Every Scenario

For the goal of **preserving a regular column**, these two approaches are generally equivalent:

1. Generate CQL containing only the columns actually being modified.
2. Use a prepared statement with all markers and bind `UNSET` to untouched columns.

However:

- Omitting columns keeps CQL shorter and clearer; with many field combinations, the number of distinct prepared statements grows.
- `UNSET` allows reusing a single prepared statement with a fixed column list, though you must check statement-specific semantics.
- Required partition keys and clustering keys **cannot be omitted** when the statement must identify a row.
- Operations such as `IF` conditions, collection mutations, batches, or special statements have version-specific driver/server rules for `UNSET`.
- If `updated_at` is also updated, even when every business field is `UNSET`, the operation still performs a write to `updated_at`.

A simple rule: use `CassandraTemplate` `Update` for small, clear sets of changes; use driver `UNSET` when you genuinely need a single prepared statement while representing three states. Either way, testing **whether untouched columns remain intact** is the ultimate proof.

## 11. UPSERT: Partial Updates Can Create New Rows

In Cassandra, a normal `UPDATE` has **upsert** semantics: the row does not need to exist beforehand like SQL `UPDATE WHERE` in an RDBMS.

Example:

~~~sql
UPDATE telemetry.device_state_by_id
SET battery_percent = 68
WHERE device_id = 99999999-9999-4999-8999-999999999999;
~~~

If that device row did not exist, Cassandra can still create data at that key with `battery_percent` populated, leaving `display_name`, `firmware`, and `updated_at` absent. Thus, `CassandraTemplate.update(query, update, ...)` **should not be interpreted as "update only if the row already exists"** unless you explicitly enforce a condition with a supported mechanism.

If business logic requires "update only existing devices," consider:

- Enforcing registration in the **device creation flow** and lifecycle management so patches are not sent to unregistered devices.
- Using conditional `IF EXISTS` when Cassandra-level enforcement is required, understanding LWT cost.
- Avoiding `existsById` followed by `update` as an atomic check: those two calls have a race condition.

Conditional CQL example:

~~~sql
UPDATE telemetry.device_state_by_id
SET battery_percent = 68
WHERE device_id = 11111111-1111-4111-8111-111111111111
IF EXISTS;
~~~

You must read the `[applied]` result to see whether the condition passed; LWT uses consensus, is typically costlier than normal writes, and is not the default choice for every sensor telemetry stream.

## 12. TTL and Write Timestamps in Partial Updates

Cassandra supports TTL on written values. Example:

~~~sql
UPDATE telemetry.device_state_by_id
USING TTL 3600
SET display_name = 'Temporary name'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Understand that TTL applies to **the cells written** in that mutation; never assume all other columns in the row automatically expire after one hour. If a column already had a TTL and is rewritten by another mutation, the new value's expiration changes according to the active TTL/default TTL policy.

Therefore, when executing a PATCH:

- `ABSENT` → do not touch the cell, avoiding resetting its TTL.
- `SET` → write the new value; specify TTL if that value should expire.
- `CLEAR` → issue a delete mutation; do not treat "TTL 0" as "skip."
- If `updated_at` is present, treat it as the application event/write time, not automatically identical to **Cassandra writetime**.

Cassandra uses the mutation timestamp during replica conflict resolution. `updated_at` is a business column and may differ from `writetime`. If multiple writers modify the same column concurrently, "the request that arrived last at an API node" does not necessarily win across all replicas; understand timestamp handling and consistency, or use an appropriate synchronization mechanism.

## 13. Preserving Collections: Null Is Not an Empty Collection

If a row contains collections such as `tags set<text>` or `labels map<text,text>`, PATCH must distinguish:

- **Omit `tags`**: leave the tag set untouched.
- **Clear `tags`**: request clearing the collection value or its entries per contract.
- **Set `tags`**: replace the entire tag set.
- **Add/remove one tag**: use partial collection mutations rather than replacing the entire collection.

Example:

~~~sql
-- Update one map entry, keeping other entries intact.
UPDATE telemetry.device_state_by_id
SET firmware = '1.2.4'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

The sample table above uses `firmware text` and does not yet include a map. If the application adds `labels map<text,text>` via migration, a valid map mutation would be:

~~~sql
UPDATE telemetry.device_state_by_id
SET labels['firmware'] = '1.2.4'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Prerequisite: `labels` must exist and be declared as a **non-frozen map**. With `frozen<map<...>>`, do not assume partial entry updates behave like non-frozen maps. Overwriting or deleting collections can generate tombstones; when collections grow large or update continuously, evaluate a separate query-driven table.

**Note:** an empty collection and `null` do not have identical business semantics across all CQL/driver versions or mappers. If the API must distinguish them, test round-trip behavior on your exact version and model a separate status field if needed.

## 14. Intentionally Combining CassandraTemplate and Repositories

An application can use a repository for standard CRUD and `CassandraTemplate` for targeted updates.

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceStateRepository
        extends CassandraRepository<DeviceState, UUID> {
}
~~~

Read example:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class DeviceStateReader {
    private final DeviceStateRepository repository;

    public DeviceStateReader(DeviceStateRepository repository) {
        this.repository = repository;
    }

    public Optional<DeviceState> find(UUID id) {
        return repository.findById(id);
    }
}
~~~

Targeted update via the template was shown in Section 5. Keep patch logic inside a dedicated service instead of mixing concerns in controllers:

~~~text
Controller
    ↓ parse PATCH, preserve ABSENT/CLEAR/SET
Service
    ↓ validate permissions, keys, types, and invariants
CassandraTemplate Query+Update / CqlSession prepared statement
    ↓ update only the target columns
Apache Cassandra partition by device_id
~~~

When complex conditions/constraints or explicit per-marker set/unset are required, `CqlSession` may provide the right level of control. Using `CqlSession` does not diminish the value of Spring Data repositories; both paths should share one business contract and consistency policy.

## 15. Query-Driven Design and Partition Keys Remain Prerequisites

In our example, `device_state_by_id` has a single key `device_id`, so the `UPDATE` statements only needed that column. By contrast, a time-series events table might use:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

Updating a single event row in this table requires specifying the **complete full primary key**: `device_id`, `event_day`, `event_time`, and `event_id`. Having only `event_id` or only `device_id` is not a full row key.

Example `UPDATE` of one event row:

~~~sql
UPDATE telemetry.events_by_device_day
SET payload = '{"celsius":25.6}'
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND event_time = '2026-11-25T09:30:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222;
~~~

Never use `ALLOW FILTERING` or bump request timeouts to "fix" an `UPDATE` missing keys. If a new business requirement calls for bulk updates by `event_type`, evaluate the access pattern, projection tables, or an appropriate pipeline—do not treat `CassandraTemplate` as a tool for arbitrary row scanning/updating.

## 16. Concurrency: Partial Updates Beat Full Replacements, Yet Are Not Transactions

Consider two concurrent requests:

~~~text
A: PATCH {displayName:"Warehouse B"}
B: PATCH {batteryPercent:68}
~~~

If each request updates only its target column:

~~~sql
UPDATE telemetry.device_state_by_id
SET display_name = 'Warehouse B'
WHERE device_id = 11111111-1111-4111-8111-111111111111;

UPDATE telemetry.device_state_by_id
SET battery_percent = 68
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

two independent columns usually avoid the lost-update problem caused when a client reads a stale snapshot and overwrites every column.

However:

- If A and B both edit `display_name`, conflicts still resolve by write timestamp.
- If a change has a **multi-column invariant** (e.g., `min <= max`), two independent partial updates can produce an invalid intermediate state.
- If two different rows or tables must be updated synchronously, `CassandraTemplate` does not provide multi-partition ACID transactions.
- If a client times out and retries, evaluate mutation idempotency, TTL, timestamps, and external side effects.
- If mismatched consistency levels are used, reads may see stale state while a replica lags.

For invariants requiring conditions, consider LWT `IF ...` in appropriate CQL and measure its cost; do not turn every PATCH into an LWT by default.

## 17. Read Consistency, Write Consistency, and PATCH

Cassandra is a distributed system. In a single-datacenter keyspace with RF=3, `LOCAL_QUORUM` requires a majority of replicas (2/3). `LOCAL_ONE` requires only one replica in the local datacenter.

A PATCH might write at `LOCAL_QUORUM` while reads use `LOCAL_ONE`. In some situations, reading from a lagging replica can return stale state. Therefore, if the API must guarantee "immediately after PATCH, reads see the new value," evaluate **both** read and write consistency, acknowledgment flows, and multiple concurrent writers—not just the write setting.

Consistency level does not make `existsById` followed by `update` atomic; nor does it make an asynchronous projection appear before the pipeline writes that projection.

A solid practice is to define these contracts explicitly:

| Operation | Contract to Lock Down | Example Questions |
| --- | --- | --- |
| `PATCH /device/{id}` | How many replicas must acknowledge? | Is slightly stale immediate readback acceptable? |
| `GET /device/{id}` | Read consistency and latency budget | Is read-your-writes required? |
| Sync job | Retry/backoff, idempotency | If a client times out, could the mutation have succeeded? |
| Audit log | Reason and timestamp of change | Must we record an explicit `CLEAR` event to distinguish it from never-set? |

## 18. Testing: Proving KEEP, CLEAR, and SET Are Never Mixed Up

Use real Cassandra in an isolated environment or Testcontainers with schemas applied via migrations. Mocking the template cannot prove CQL semantics, tombstones, or `UNSET`.

### Test Matrix

| Prior State | PATCH | Expected State After |
| --- | --- | --- |
| `display_name = Warehouse A` | `displayName` omitted | Remains `Warehouse A` |
| `display_name = Warehouse A` | `"displayName": null` | Name cleared |
| `display_name = Warehouse A` | `"displayName": "Warehouse B"` | Becomes `Warehouse B` |
| `battery_percent = 72` | `"batteryPercent": 68` | Battery becomes 68; other fields unchanged |
| `battery_percent = 72` | `"batteryPercent": null` when clear is disallowed | Request rejected |
| Row does not exist | Standard keyed UPDATE | Verify agreed upsert semantics |
| Row does not exist | UPDATE `IF EXISTS` | `[applied]` is false |
| Multiple writers updating two different columns | Two partial updates | Unrelated fields are not lost |
| One column has a TTL | PATCH another field | Does not accidentally refresh the untouched column's TTL |

### CQL Verification Example

After seeding sample data:

~~~sql
-- Update battery only.
UPDATE telemetry.device_state_by_id
SET battery_percent = 68
WHERE device_id = 11111111-1111-4111-8111-111111111111;

-- Display name must remain intact if no mutation targeted it.
SELECT display_name, battery_percent
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Then test clearing:

~~~sql
DELETE display_name FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;

SELECT display_name
FROM telemetry.device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

When using prepared statements, add tests for `unset(0)` and `setToNull(0)` against identical initial data. Assert the values of other columns after writing—do not merely verify that no exception was thrown.

### Never Turn Tests into Production Data Modifications

Use a dedicated test keyspace, random UUIDs, or an isolated dataset. When using Testcontainers, start a compatible Cassandra version, apply DDL before tests, and configure the local datacenter and connection properly. Running write/delete tests against a production keyspace can destroy live data.

## 19. Observability and Common Error Handling

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Battery PATCH wipes out device name | Mapped entity with null fields accidentally wrote/deleted them | Use `Query + Update` containing only battery and `updated_at` |
| Sent `displayName:null` yet name was not cleared | Every null was treated as ABSENT/UNSET | Track property presence and invoke clear explicitly |
| Client omitted name yet name was still deleted | DTO failed to distinguish absence from null | Use tri-state PATCH or presence-aware JSON parsing |
| Added `UNSET` and query failed | Marker placed at wrong index or used on required key | Unset only valid regular columns; bind all keys |
| UPDATE reported success yet created an incomplete row | Cassandra UPDATE can upsert | Verify create/update rules; use `IF EXISTS` if needed |
| LWT is slower than regular writes | Consensus overhead | Reserve for business invariants requiring guarantees |
| Many tombstones after PATCH | Accidentally writing nulls or rewriting/deleting many columns | Inspect actual CQL/mutations; cut unnecessary clears |
| PATCH succeeded yet GET shows old data | Read consistency or lagging replica | Check RF, read/write consistency, load, and topology |
| Field TTL changed unexpectedly | Rewrote a TTL cell or used different write options | Inspect TTL/writetime and write only target columns |
| `@Transient` caused field not to persist | Field excluded from entity mapping | Review annotations and schema; do not use it for per-request PATCH control |
| Query updates wrong partition | Incomplete primary key bound on composite-key table | Query according to real schema; do not patch with filtering |

When debugging, log **updated field names and operation kinds (KEEP/CLEAR/SET)** rather than sensitive payloads. Record request correlation IDs, query timeouts, p95/p99 latency, retry rates, tombstone scans, and compaction backlogs. Never log passwords, tokens, or full sensor payloads unnecessarily.

## 20. Safe PATCH Implementation Workflow

A workflow from requirements to production:

1. **Lock down the API contract:** which fields are optional, which can be cleared, which are SET-only; specify ABSENT/CLEAR/SET semantics and HTTP responses.
2. **Verify schema:** every `UPDATE` supplies the full partition key; columns and types match Java mappings.
3. **Design a tri-state DTO:** preserve property presence from JSON; validate types, ranges, permissions, and field counts.
4. **Choose the write API:** `CassandraTemplate.update(Query, Update, ...)` for fixed field sets; `CqlSession` when detailed `setToNull`/`unset`/LWT is needed.
5. **Control lifecycle:** avoid unintended upserts; consider `IF EXISTS` when required by the contract.
6. **Analyze consistency and concurrency:** determine where read-your-writes, same-key conflicts, and idempotent retries apply.
7. **Integration test:** KEEP preserves, CLEAR deletes, SET updates; test TTL, non-existent rows, and concurrent writers.
8. **Measure performance:** round-trips, write latency, tombstones, compaction, timeouts, and peak device load.
9. **Staged rollout:** canary, observe, verify existing data is not unexpectedly cleared; prepare application rollback.

**Note:** rolling back code does not restore values already deleted and compacted away. If erroneous nulls were written to production, recovery may require audit logs, snapshots/backups, or another source of truth. That is why PATCH semantics must be tested **before** opening traffic.

## 21. Practice Exercises

### Exercise A — Three Field States

Initial data: `display_name="Warehouse A sensor"`, `battery_percent=72`. For the three JSON payloads below, determine the resulting mutations:

~~~json
{"batteryPercent": 68}
~~~

~~~json
{"displayName": null}
~~~

~~~json
{"displayName": "Warehouse B sensor"}
~~~

**Hint:** the first request only sets battery; the second clears name; the third sets name. Omitting a field is not clearing the field.

### Exercise B — UNSET and NULL on a Prepared Statement

A prepared statement has `SET display_name = ?, updated_at = ? WHERE device_id = ?`. Write two bindings for the first marker using `unset(0)` and `setToNull(0)`. Explain why the first preserves the name while the second creates a delete mutation, and why the `device_id` marker cannot be unset.

### Exercise C — Choosing CassandraTemplate vs. Repository

A service only needs to update `battery_percent` and `updated_at` for a device. Write a query combining `Criteria.where("device_id")` with `Update.update(...)`. Why shouldn't you construct an entity with other fields null and call `save` when the PATCH API must preserve other columns?

### Exercise D — Races and Read-Modify-Save

Two concurrent requests modify name and battery, both reading the old entity and saving the whole entity back. Describe a lost-update scenario and propose column-level partial updates to reduce contention. Why is separate handling still needed if both edit the same column?

### Exercise E — TTL and Tombstones

One column has a one-hour TTL, and a PATCH request edits only another column. Explain why you should not rewrite the entire entity; which measurements prove tombstone counts and latency change due to unnecessary mutations?

### Exercise F — Existence Checks

Product requirements state a PATCH may execute only when the device is already registered. Why is `existsById` followed by `update` insufficient for an atomic guarantee? Use `IF EXISTS` in CQL and explain LWT cost and how to read `[applied]`.

### Exercise G — Query-Driven Schema

An event table has `PRIMARY KEY ((device_id, event_day), event_time, event_id)`. The API only receives `eventId` and wants to clear `payload` of an event. Can `CassandraTemplate.update` be used directly by `eventId`? Design an event-location lookup table or adjust the API to provide full keys; evaluate the synchronization cost of the lookup table.

**Completion criteria:** learners clearly distinguish NULL/tombstone, UNSET/preserve, and value updates; write partial updates matching the partition key; design tri-state PATCH contracts; understand upsert, TTL, consistency, and concurrency risks; and verify against real Cassandra instead of inspecting Java objects alone.

## 22. Checklist When Reviewing a Partial Update

- [ ] Does the API distinguish **absent** fields, **null** fields, and fields with **values**?
- [ ] Are omitted fields **excluded** from the mutation?
- [ ] Is NULL/CLEAR permitted only on fields the product allows clearing?
- [ ] Are `CassandraTemplate Update` or explicit statement bindings used instead of unintended full-entity saves?
- [ ] Does the query include the full partition key, and for rows with clustering keys, are all key columns specified?
- [ ] Is it decided whether UPDATE permits upserts or requires `IF EXISTS`?
- [ ] Are TTLs checked so untouched cells are not rewritten?
- [ ] Are retry safety, consistency, and race conditions analyzed?
- [ ] Do integration tests verify KEEP, CLEAR, SET, and unrelated fields?
- [ ] Are tombstones, latency, and compaction monitored, with a recovery plan for accidental clears?

## References

- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `Query`, `Criteria`, `Update` operations, and entity mapping.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): field mapping, annotations, and data types.
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `save` and key-based access.
- [Java Driver 4 — Bound statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/): binding values, `setToNull`, and `unset`.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `UPDATE`, `DELETE`, `NULL`, `TTL`, `IF EXISTS`, and primary keys.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven modeling, partition keys, and update limits.
