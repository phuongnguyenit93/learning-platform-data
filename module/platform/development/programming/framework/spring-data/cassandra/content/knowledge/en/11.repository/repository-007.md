# deleteById, delete, and Required Key Conditions

## Learning Objectives

In Spring Data Cassandra, `CassandraRepository` provides familiar delete operations such as `deleteById(id)` and `delete(entity)`. The method names look like relational database repositories, yet underlying storage behavior still obeys **Cassandra Query Language (CQL)**: data is routed by **partition key**, rows are distinguished by **clustering columns**, and deletes create **tombstones** rather than necessarily removing bytes immediately.

After this lesson in the **Repository** chapter of the `SPRING_DATA_CASSANDRA` module, you will be able to:

- Distinguish `deleteById(ID)` and `delete(T entity)` and know when to use each.
- Read CQL primary keys to determine the values required to delete exactly **one row**.
- Distinguish **row delete**, **partition delete**, and **column delete** at the CQL layer.
- Understand why you cannot delete arbitrarily by a regular column and should not use `ALLOW FILTERING` to "patch" a delete design.
- Handle "delete only if exists" requirements, concurrent writes, retries, and tombstone consequences.
- Evaluate costs when data is replicated across multiple query tables and when applying paging/consistency.

## 1. How Do Deletes in Cassandra Differ from Relational Databases?

In many relational databases, a developer can write `DELETE FROM table WHERE status = 'EXPIRED'` and let the query planner decide how to find rows. Cassandra favors queries that can **identify a partition**; `DELETE` must also obey the table's key rules.

Two key points to remember:

1. **Identify the exact deletion target:** Cassandra uses the full partition key to route to responsible replicas. To delete **a single CQL row** inside a multi-row partition, you also need the corresponding clustering key.
2. **Logical deletion before physical cleanup:** a delete writes a deletion marker (*tombstone*) so replicas recognize that the value/row was deleted in a distributed system. Data does not necessarily vanish from SSTables the moment the statement returns success.

```text
Application
   |
   v
CassandraRepository.deleteById(id)
   |
   v
Spring Data mapping: id -> primary key columns
   |
   v
CQL DELETE with required key conditions
   |
   v
CqlSession / Java Driver -> partition replicas
   |
   v
Write tombstone -> physical cleanup later per Cassandra mechanics
```

Repositories reduce boilerplate, yet they **do not give Cassandra foreign keys, ON DELETE CASCADE, or RDBMS-style multi-table transactions**.

## 2. Simple Example: deleteById with a Single-Column Primary Key

Suppose an application stores device settings, typically queried and deleted by device ID:

```sql
CREATE TABLE device_settings_by_id (
    device_id uuid PRIMARY KEY,
    display_name text,
    enabled boolean
);
```

In this table, `device_id` is both the **partition key** and the **full primary key**; each partition has at most one CQL row for that key.

Java entity:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_settings_by_id")
public class DeviceSetting {

    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("display_name")
    private String displayName;

    @Column("enabled")
    private Boolean enabled;

    public UUID getDeviceId() {
        return deviceId;
    }

    // Add constructors and other getters/setters per project conventions.
}
```

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceSettingRepository
        extends CassandraRepository<DeviceSetting, UUID> {
}
```

Deleting by ID:

```java
UUID deviceId = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");

deviceSettingRepository.deleteById(deviceId);
```

In this example, the data access layer has the complete `device_id` key to pinpoint the exact partition/row to delete. Conceptually equivalent CQL:

```sql
DELETE FROM device_settings_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
```

**Important distinction:** `deleteById` returns `void` under the standard repository contract; this call **does not return** an affected row count like JDBC. Cassandra can write a deletion marker even when the row does not exist at request time. If business logic must know for certain "the row existed and was deleted by this call", you must design an additional check or suitable conditional mechanism.

## 3. delete(entity): The Key Comes from the Object

With the same `DeviceSetting` entity, you can use:

```java
DeviceSetting setting = deviceSettingRepository
        .findById(deviceId)
        .orElseThrow();

deviceSettingRepository.delete(setting);
```

Differences between the two methods:

| Method | Input | What Is Required | When Appropriate |
| --- | --- | --- | --- |
| `deleteById(ID id)` | Entity identifier. | Complete, valid ID value mappable to the CQL primary key. | The API already received the ID and does not need to load the entity just to extract its ID. |
| `delete(T entity)` | Entity object. | Entity with a complete primary key value and valid mapping. | You already hold the entity in the business flow and want to delete by its identity. |

For both methods, the essence is **deletion by identity**, not:

- Deleting every row whose regular column matches an entity property.
- Comparing all entity fields against stored data.
- Deleting by arbitrary filter criteria in a request.

For instance, changing `setting.enabled` from `true` to `false` on an object does **not** turn `delete(setting)` into "delete all disabled devices". The field used to address the row remains the primary key.

**Note on entities missing full keys:** never call `delete(entity)` with a request DTO missing its ID or missing components of a composite key. Depending on version and mapping, the operation may fail in Spring Data or produce a delete clause that violates CQL rules. Validate IDs at the service boundary.

## 4. Composite Keys: Partition Key Alone Is Not Enough to Delete One Row

Consider an audit log system storing many events per tenant and day. An API needs to delete **one specific event**, not the entire day's log.

```sql
CREATE TABLE audit_events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Reading the key:

- `(tenant_id, event_day)` is the **composite partition key**. Both values route to the same logical partition.
- `occurred_at` and `event_id` are **clustering columns**. These two columns identify a specific row within the partition.
- `event_type` and `payload` are **regular columns**, not part of the primary key.

```text
Partition: (tenant=T1, day=2026-11-25)
  Row: (08:30:00, E1) -> LOGIN, ...
  Row: (08:45:00, E2) -> UPDATE_PROFILE, ...
  Row: (09:20:00, E3) -> LOGOUT, ...
```

To delete only row E2, the CQL statement needs the full primary key:

```sql
DELETE FROM audit_events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:45:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222;
```

If you only specify:

```sql
DELETE FROM audit_events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25';
```

then this is a **partition delete**: it deletes rows across the **entire tenant/day partition**, not just E2. It may be valid CQL, yet completely wrong for "delete one event".

### 4.1. Why Does Spring Data Need a Composite ID?

Because the table has a multi-column key, the repository's ID type must also express the entire key. A common choice is `@PrimaryKeyClass` with `@PrimaryKeyColumn`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class AuditEventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID eventId;

    public AuditEventKey() {
    }

    public AuditEventKey(
            UUID tenantId, LocalDate eventDay,
            Instant occurredAt, UUID eventId) {
        this.tenantId = tenantId;
        this.eventDay = eventDay;
        this.occurredAt = occurredAt;
        this.eventId = eventId;
    }

    // Add getters/setters and equals/hashCode for all key components.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("audit_events_by_tenant_day")
public class AuditEvent {

    @PrimaryKey
    private AuditEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public AuditEventKey getKey() {
        return key;
    }

    // Add constructors/getters/setters per project conventions.
}
```

Repository declaring the ID using the key class:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface AuditEventRepository
        extends CassandraRepository<AuditEvent, AuditEventKey> {
}
```

Deleting one row:

```java
AuditEventKey key = new AuditEventKey(
        UUID.fromString("11111111-1111-4111-8111-111111111111"),
        LocalDate.parse("2026-11-25"),
        Instant.parse("2026-11-25T08:45:00Z"),
        UUID.fromString("22222222-2222-4222-8222-222222222222")
);

auditEventRepository.deleteById(key);
```

This assumes `auditEventRepository` is injected and Java types are imported. The key snippet is a **mapping skeleton requiring accessors and equality methods** to be used as a real class; the focus here is supplying all four key components.

### 4.2. What If the API Only Has event_id?

In this table, `event_id` is the final clustering column, **not** the partition key. Knowing `event_id` alone is not enough to route to the partition/row, even if UUIDs appear globally unique.

Design options:

1. Require the client/API to supply `tenant_id`, `event_day`, and `occurred_at` alongside `event_id`.
2. Store lookup metadata from `event_id` to the full key in a dedicated secondary table if this is a frequent requirement.
3. Redesign the table around accessing/deleting by `event_id` when that is the primary access path, while balancing other queries.

Never just change the repository signature to `deleteById(UUID eventId)` when the entity's actual ID is `AuditEventKey`. No Spring Data magic can scan every partition to locate a clustering column automatically.

## 5. Row Delete, Partition Delete, and Column Delete

Three cases have distinct operational meanings:

| Delete Type | Illustrative CQL Statement | Affected Scope |
| --- | --- | --- |
| **Row delete** | `DELETE FROM ... WHERE tenant_id=? AND event_day=? AND occurred_at=? AND event_id=?` | One row with the full primary key. |
| **Partition delete** | `DELETE FROM ... WHERE tenant_id=? AND event_day=?` | All rows in one logical partition. |
| **Column delete** | `DELETE payload FROM ... WHERE tenant_id=? AND event_day=? AND occurred_at=? AND event_id=?` | Deletes the value of the specified data column in that row. |

Example deleting only `payload` of event E2 while keeping the key and `event_type`:

```sql
DELETE payload
FROM audit_events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:45:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222;
```

Never use column deletes to delete an individual primary key component. When a key value must change, you generally need to **write under the new key and delete under the old key** via business-coordinated operations.

### Why Is Partition Delete Dangerous in Services?

For example, a service accepts `tenantId` and `eventDay` to "delete an event" but forgets to require `occurredAt` and `eventId`. If a developer writes manual CQL:

```sql
DELETE FROM audit_events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25';
```

then a valid partition-key request can wipe far more records than intended. Therefore, distinguish business API names clearly:

- `deleteOneEvent(fullKey)`: requires the row's key.
- `purgeEventsOfDay(tenantId, day)`: is a **partition-scale** operation requiring explicit permissions and safeguards.

Never hide a partition-wide delete behind a method name or endpoint that implies deleting a single record.

## 6. deleteById and delete Are Not "Delete by Arbitrary WHERE"

Another requirement: "Delete all audit events where `event_type = 'DEBUG'`." In the sample table, `event_type` is a regular column; Cassandra cannot route by it by default.

Do not assume you can write:

```sql
-- Missing appropriate partition/row locating conditions:
-- DELETE FROM audit_events_by_tenant_day WHERE event_type = 'DEBUG';
```

Or declare a repository method and expect Spring Data to translate it into a cluster-wide find-and-delete ignoring keys:

```java
// Do not assume the method name alone guarantees
// this operation is supported and efficient on the current table.
// void deleteByEventType(String eventType);
```

Instead, answer:

1. Can the API identify the **specific partitions** containing the data to delete?
2. Does another query-driven table help find the **full primary keys** of the rows to delete?
3. Is this a single-record deletion, time-bucket cleanup, or multi-month retention policy?
4. Can an appropriate **TTL** be applied at write time so data expires naturally per business rules?

If you must scan a set of rows to delete, run a job with checkpoints, paging, rate limits, and bounded concurrency; never turn an HTTP request into a full-table scan without cost evaluation.

**`ALLOW FILTERING` is not a general-purpose solution for DELETE.** It does not remove key design constraints and can cause expensive read scans even in CQL situations where filtering is allowed.

## 7. What If the Record Does Not Exist?

When calling:

```java
auditEventRepository.deleteById(key);
```

do not infer that:

- The repository always queries existence before deleting.
- The method returns the number of deleted rows.
- Once the method returns success, every replica has physically purged the data.
- A read at any consistency level will immediately observe the exact same state.

With ordinary CQL deletes, Cassandra can write a deletion marker even if the target row did not exist. Thus, `void` does not say "the deleted row definitely existed beforehand".

### 7.1. Can You Check existsById First?

You can check for **business UX**, such as returning 404 if not found moments earlier:

```java
if (!auditEventRepository.existsById(key)) {
    throw new IllegalArgumentException("Audit event not found");
}

auditEventRepository.deleteById(key);
```

However, these are **two separate operations**. Between `existsById` and `deleteById`, another client can alter the data; hence this check does not create an atomic delete condition and adds at least one extra read. Use it only when appropriate for requirements, never as an absolute existence guarantee.

### 7.2. When Conditional Delete Is Truly Needed: IF EXISTS

Cassandra supports certain conditional operations via **lightweight transactions (LWT)**. Example:

```sql
DELETE FROM audit_events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:45:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222
IF EXISTS;
```

The conditional CQL result can report whether the operation **was applied** (typically via the `[applied]` field when working with driver results).

`IF EXISTS` is not synonymous with multi-table distributed transactions, and LWT incurs higher coordination costs than ordinary writes/deletes. Use it when **conditionality is a real business requirement**, rather than tacking it onto every delete "to be safer".

The standard repository `deleteById` API does not return `[applied]` status. When conditional semantics and explicit result checking are required, execute CQL through an appropriate API (e.g., the driver or `CassandraTemplate` depending on version capabilities) and inspect the outcome.

## 8. Tombstones: Logical Deletion and Storage Cost

When receiving a delete command, Cassandra cannot simply drop old data from every copy instantly: a replica may be temporarily unavailable, and SSTables are immutable storage structures. Therefore, Cassandra uses tombstones to mark data as deleted.

```text
T0: INSERT  (tenant=T1, day=D, event=E2) -> data written
T1: DELETE  (tenant=T1, day=D, event=E2) -> tombstone
T2: READ    -> must evaluate deletion marker and old data per Cassandra rules
T3: Compaction / appropriate cleanup -> may purge old data
```

### 8.1. Common Tombstone Types

- **Row tombstone:** deletes a specific row.
- **Partition tombstone:** marks an entire partition as deleted.
- **Column/cell tombstone:** deletes a single column value.
- **Range tombstone:** marks a clustering range deleted when CQL supports the corresponding condition.
- **TTL expiration:** expired data can also produce deletion markers requiring processing.

Do not equate the number of `DELETE` statements with the exact number of physical tombstones created: it depends on operation type, schema, version, and how Cassandra represents changes.

### 8.2. Why Can Heavy Deletes Slow Down Reads?

A `SELECT ... LIMIT 20` query may still have to scan through many deletion markers while gathering 20 live rows. Data regions dense with tombstones—especially during clustering range scans or inside large partitions—can spike CPU, I/O, and latency.

For a daily log table:

- Frequently deleting individual events right after processing can build up tombstones.
- If a partition lives for a long time with heavy insert/delete churn, partition size and read cost can stay high even if "live" rows are few.
- When a **retention period** is known at write time, consider TTLs and time bucketing; note that TTLs also create tombstones and are not free deletes.

### 8.3. gc_grace_seconds Is Not the Time Data Is Guaranteed Purged from Disk

Cassandra uses rules around tombstone retention periods, repair, and compaction to prevent replicas holding stale data from resurrecting deleted data (*zombie data*) under certain conditions. The `gc_grace_seconds` parameter governs this safety window.

**Never arbitrarily drop `gc_grace_seconds` to 0 just to reclaim disk space quickly.** You must understand repair schedules, replica health, compaction strategies, and Cassandra version; becoming eligible for tombstone eviction does not guarantee data is purged at that exact moment.

A data retention strategy should be designed **alongside the partition model and operational procedures**, not merely by calling `deleteById` frequently.

## 9. Consistency, Concurrent Writes, and Retries

### 9.1. What Does Consistency Level Affect?

Cassandra replicates data per keyspace replication settings. A delete operation has a **consistency level**, specifying how many replicas must respond for the operation to succeed under the cluster topology.

For instance, `LOCAL_QUORUM` in a properly configured replicated local datacenter increases replica acknowledgment requirements compared to lower consistency levels. Yet it does **not**:

- Turn a delete into an instant physical purge across every node.
- Provide `JOIN`s or cascades to other tables containing the same business record.
- Make deleting by a non-partition-key condition valid.
- Automatically create multi-partition ACID transactions like in relational databases.

Applications must select consistency for writes/deletes and reads according to latency, availability, and data-consistency requirements.

### 9.2. Ordinary Deletes and Competing Writes

Cassandra uses timestamps to resolve competing changes at the data level. If a `DELETE` and an `INSERT/UPDATE` target the same key, the final observed outcome depends on timestamps, ordering, and write semantics—not simply which request reached the HTTP service first.

Scenario:

```text
Service A: deletes event E2
Service B: rewrites event E2 using the old key
                      |
                      v
        Business rules needed on who may write and when
```

If the goal is "once a user deletes it, no one may re-create that record", a delete command alone is insufficient. You need write-flow controls, business state checks, or suitable conditional mechanisms.

### 9.3. Retries Must Account for Side Effects

Repeating a delete with the same key generally carries the business intent "this record must be absent". Nevertheless, do not assume every retry in a distributed system is completely risk-free:

- A client timeout does not prove Cassandra never received the delete.
- If another client just wrote a new value to the same key, a delayed delete retry can wipe the new data.
- If deletion triggers actions on secondary tables, caches, object storage, or event streams, those steps need their own idempotency and ordering controls.

Design an **operation ID**, business version/state, or proper synchronization mechanism if the system requires strictness when requests are retried.

## 10. Query-Driven Replicated Data: Deletes Do Not Propagate Across Tables

Cassandra commonly uses **denormalization**: the same business entity is represented across multiple tables to serve different read patterns.

Example:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    order_status text
);

CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    order_status text,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

An order may have rows in both tables. Calling the `orders_by_id` repository:

```java
ordersByIdRepository.deleteById(orderId);
```

provides **no automatic cascade** to `orders_by_customer_month`. To remove the order from the customer list, you must supply the full key of the row in the secondary table: `customer_id`, `order_month`, `created_at`, and `order_id`.

```sql
DELETE FROM orders_by_customer_month
WHERE customer_id = 33333333-3333-4333-8333-333333333333
  AND order_month = '2026-11'
  AND created_at = '2026-11-25T10:00:00Z'
  AND order_id = 44444444-4444-4444-8444-444444444444;
```

The two deletes hit different partitions/tables. If one succeeds and the other fails, the two views can temporarily diverge. The business layer must define:

1. Which table is the **authoritative source of truth**.
2. Whether secondary-table key metadata must be stored to delete accurately.
3. How to retry/reconcile partial updates.
4. Whether to use a **soft delete** or business status `DELETED` before cleaning up physical data.

`BATCH` does not inherently provide relational isolation and transactional semantics across distinct tables/partitions. Using multi-partition logged batches requires evaluating semantics and coordination overhead, never treating them as a bulk-delete accelerator.

## 11. deleteAll and Large-Scale Deletions

The name `deleteAll()` tempts users into thinking of a quick table cleanup. Yet in Cassandra, **deleting all rows** or deleting large portions of data via batches of ordinary deletes can consume heavy resources and generate masses of tombstones.

Never use `repository.deleteAll()` as an ad-hoc maintenance call on large production tables. Exact execution behavior depends on repository/version; you must assess row count, key-reading requirements, and generated load.

Scenarios where alternative strategies fit better:

| Need | Option to Consider | Note |
| --- | --- | --- |
| Data only needs N-day retention | Business-aligned TTL and time bucketing. | TTL also creates tombstones; measure impact. |
| Delete an entire tenant for one day | Partition delete if schema and rules permit. | Confirm the operation truly intends to wipe the **whole partition**. |
| Wipe an entire test table | Appropriate admin/CQL tools with environment controls. | Never run destructive operations in production without operational procedures. |
| Delete records matching non-key criteria | Job reading eligible keys, paging, and deleting under throttling; or a query table. | Full-table/cross-partition scans can be very expensive. |
| Delete for privacy compliance | Design spanning secondary tables, caches, backups, and related stores. | Tombstones do not mean bytes on every system are purged instantaneously. |

Data deletion driven by compliance or retention policies must be evaluated against regulations and system architecture, not solely on a repository API returning success.

## 12. Direct CQL and CassandraTemplate When Operation Control Is Needed

Repositories fit deleting an entity when you already hold its primary key. When you need a specialized condition or column-level operation, use `CassandraTemplate` or prepared CQL via the compatible Spring Data / Java Driver API.

Example preparing a delete via the driver:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class AuditEventCqlDelete {

    private final CqlSession session;
    private final PreparedStatement deleteOne;

    public AuditEventCqlDelete(CqlSession session) {
        this.session = session;
        this.deleteOne = session.prepare("""
            DELETE FROM audit_events_by_tenant_day
            WHERE tenant_id = ?
              AND event_day = ?
              AND occurred_at = ?
              AND event_id = ?
            """);
    }

    public void delete(
            UUID tenantId, LocalDate eventDay,
            Instant occurredAt, UUID eventId) {
        session.execute(deleteOne.bind(
                tenantId, eventDay, occurredAt, eventId));
    }
}
```

Key highlights:

- The query binds **all four primary key columns**.
- The prepared statement is created once when constructing the illustrative object, not on every delete.
- Input values are never concatenated into the CQL string.
- As written, this method does not use `IF EXISTS`, so it receives no "previously existed" outcome from an LWT condition.

In Spring applications, `CqlSession` typically has a container-managed lifecycle. Never close the session after each `delete()` call; the driver manages underlying connections and request execution.

### Repository, Template, or Driver?

| Approach | Strength | Watch Out For |
| --- | --- | --- |
| `repository.deleteById(id)` | Concise, fits entity deletion by ID. | ID must be complete; returns no row count. |
| `repository.delete(entity)` | Convenient when you already have an entity with a valid key. | Does not match regular columns or cascade automatically. |
| `CassandraTemplate` | Finer operation control via Spring Data API while leveraging mapping. | API varies by version; CQL key rules still apply. |
| `CqlSession` + prepared CQL | Full control over statements and conditional results. | You manage binding, query semantics, and testing. |

## 13. Designing Safe Delete APIs

Consider the endpoint:

```text
DELETE /tenants/{tenantId}/audit-events/{eventId}
```

If the table is keyed by `(tenant_id, event_day)` with clustering key `(occurred_at, event_id)`, this endpoint **lacks the information required to query/delete one row directly**.

You can improve it into an API carrying full key details:

```text
DELETE /tenants/{tenantId}/audit-days/{eventDay}/events/{occurredAt}/{eventId}
```

Or if you want to keep URLs short, the service needs a lookup table from `eventId` to the **full CQL key**. That lookup table also requires appropriate creation, update, deletion, and reconciliation strategies.

### Pre-Delete Checklist Workflow

1. **Authentication/authorization:** is the request allowed to act on this tenant or data?
2. **Identify operation scope:** deleting one row, one partition, or one column?
3. **Validate keys:** are both partition key and clustering key complete for the chosen scope?
4. **Check business state:** is deletion allowed in the current state; is `IF EXISTS`/LWT or application-level coordination needed?
5. **Check derived data:** are there list tables, caches, or external systems needing follow-up?
6. **Check retention policy:** is immediate deletion, soft delete, or TTL the right model?
7. **Measure:** monitor delete rates, latency, tombstones, timeouts, and impact on read queries.

Never treat "delete by ID" as synonymous with "erase all business traces" when data lives across multiple stores.

## 14. Testing Edge Cases That Commonly Fail

Integration tests against a Cassandra test environment with matching schema should cover:

| Test Case | Expected Outcome |
| --- | --- |
| Delete via `deleteById` with valid single key | Row cannot be read at that key via an appropriate query after the operation is observed at matching consistency. |
| Delete via `delete(entity)` | Only the row matching the entity's primary key is targeted. |
| Delete E2 in a partition holding E1/E2/E3 | E1 and E3 are not deleted along with it. |
| Delete with ID missing composite key components | Input is rejected or operation fails; never silently turns into a partition delete. |
| Delete a non-existent record | Do not infer deleted count from `void`; follow the business API contract. |
| Delete with `IF EXISTS` | Read `[applied]` result per the appropriate driver/API contract. |
| Concurrent write and delete on the same key | Outcome follows the designed concurrency-handling policy. |
| Delete a record replicated to another table | Verify all views are updated/reconciled per business policy. |
| High-volume deletions | Track latency, tombstones, partition sizes, and compaction/repair rates. |

Three-row reasoning example:

```text
Before:
  (T1, 2026-11-25) -> E1, E2, E3

Call deleteById(key of E2):
  (T1, 2026-11-25) -> E1, E3

Issue CQL DELETE with only (T1, 2026-11-25):
  corresponding partition is marked deleted
```

This conceptual illustration describes the **logical row state**, not that physical bytes were purged immediately from SSTables or all replicas simultaneously.

## 15. Self-Check Questions

**Question 1.** A table has `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`. Are `tenant_id` and `event_day` alone enough to delete one event?

**Answer:** No. Those two values identify the partition; deleting exactly one row also requires `occurred_at` and `event_id`. A CQL delete specifying only the partition key deletes the entire partition.

**Question 2.** Does `delete(entity)` compare the entity's `event_type` and `payload` to identify which row to delete?

**Answer:** You must not assume that. Entity deletion locates rows by primary key, not by regular columns.

**Question 3.** Does calling `existsById` followed by `deleteById` guarantee the row still exists at deletion time?

**Answer:** No. Those are two separate operations with a window between them; if atomic row-level conditionality is required, consider `IF EXISTS`/LWT and inspect the applied result.

**Question 4.** Why can deleting many rows slow down `LIMIT 20` queries?

**Answer:** Cassandra may have to scan past many tombstones to find 20 live rows. `LIMIT` does not eliminate the cost of processing deletion markers.

**Question 5.** Does deleting an order from `orders_by_id` remove it from `orders_by_customer_month`?

**Answer:** Not automatically. These are two separate tables with different keys; each view requires its own deletion/reconciliation mechanism.

**Question 6.** Why shouldn't `gc_grace_seconds` be lowered to 0 just to delete data faster?

**Answer:** Tombstones help prevent stale data on replicas from resurrecting; evicting them too early without considering repair and cluster state creates risks. Physical cleanup also depends on compaction and other conditions.

## Summary

`deleteById(ID)` and `delete(T entity)` in Spring Data Cassandra delete by **entity identity**, yet must be understood within the CQL model: the **partition key locates the partition**, and the **clustering key identifies the row** inside it. For composite keys, provide the **entire primary key** when intending to delete a single row. Avoid confusing that with a partition delete or deleting by a regular column.

Every delete must account for **tombstones, replication, consistency, retries, concurrency, and data replicated across multiple tables**. Repositories keep Java code concise; key design, deletion semantics, and performance control still must align with Apache Cassandra—just as when using `CassandraTemplate` or direct CQL.
