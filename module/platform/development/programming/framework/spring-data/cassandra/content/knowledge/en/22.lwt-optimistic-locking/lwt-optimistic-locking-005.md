# Mapping @Version and the Version Increment Mechanism

An application using **Spring Data Cassandra** may have multiple services or requests updating the same order concurrently. Two requests read the same `CREATED` state; one transitions it to `PAID`, while the other transitions it to `CANCELLED`. If both only issue regular `UPDATE`s, Apache Cassandra can accept both mutations and resolve the conflict by **write timestamp**. That suits distributed storage mechanics, but may not fit business rules: a request acting on stale data should not silently overwrite an already-changed state.

**Optimistic locking** solves this by checking the data's **version** at write time. In **Spring Data Cassandra**, the **`@Version`** annotation marks an integer property as the version column. The framework uses Cassandra's **lightweight transaction (LWT)** to verify the condition and increments the version only if the update is accepted. When the version on the server differs from the version held by the entity, the write is rejected and Spring raises **`OptimisticLockingFailureException`** instead of silently overwriting.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the **SPRING_DATA_CASSANDRA** module, set in the context of accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. We will progress from schema, Java entity, CQL `IF`, and repository `save`, through the **version 0 → 1 → 2** lifecycle, to real conflicts, LWT, and testing.

> Examples follow **Spring Data Cassandra 4.5.x** documentation, Apache Cassandra with CQL/LWT, and Java 17+. Only run schema/data-modifying statements in a test keyspace; verify APIs and compatibility against your exact project version before going to production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **last-write-wins (LWW)** is insufficient to prevent a stale request from overwriting newer business changes.
2. Properly declare **`org.springframework.data.annotation.Version`** on an entity property and map it to a CQL column.
3. Understand how Spring Data distinguishes a **new/unsaved** entity from an **existing** entity when `@Version` is present.
4. Describe the lifecycle from **`version = null`** to **`version = 0`**, incrementing to **1, 2, 3...** after each successful update.
5. Understand the relationship between `@Version`, `INSERT ... IF NOT EXISTS`, `UPDATE ... IF version = ?`, and **LWT**.
6. Use **`CassandraRepository.save`** and **`CassandraTemplate`** to protect operations on a **single entity**.
7. Catch and handle `OptimisticLockingFailureException` properly without automatically overwriting after a conflict.
8. Distinguish known version conflicts from **timeouts/network errors with unknown outcomes**.
9. Recognize limitations regarding batches, raw CQL writes, multiple denormalized tables, TTL, and write timestamps.
10. Design integration tests proving that only one of two stale copies can update successfully.

## 2. The Problem: Two Requests Reading the Same Version

Suppose an order has:

```text
order_id = 11111111-1111-1111-1111-111111111111
status   = CREATED
version  = 0
```

Two concurrent requests:

| Logical Time | Request A | Request B |
|---|---|---|
| T1 | Reads `status=CREATED, version=0` | |
| T2 | | Reads `status=CREATED, version=0` |
| T3 | Wants to write `status=PAID` | |
| T4 | | Wants to write `status=CANCELLED` |
| T5 | Completes write | Completes write |

If both execute `UPDATE orders SET status = ? WHERE order_id = ?` **without a condition**, both can report success. The final data is reconciled by write timestamp, **not** by the domain meaning of "which state transition is allowed."

In many business domains, B must not be allowed to cancel an order once A has paid for it. In that case, both must check:

```sql
... WHERE order_id = ?
IF version = 0;
```

If A updates and moves `version` from 0 to 1, B holding a `version=0` copy will **no longer satisfy the condition**. B must re-read the data and decide the next business step rather than overwriting.

### 2.1. Optimistic Locking Is Not a Full-Time Lock

Optimistic locking has these characteristics:

- Does not hold a **server mutex/lock** across the time a request reads and the user edits.
- Allows multiple actors to **concurrently read** the same version.
- Checks for conflicts at **mutation commit time** using compare-and-set.
- On conflict, the client receives an error or unapplied result and must decide to **retry, merge, or reject**.
- Effective when contention rates are much lower than read counts.

`@Version` does not block other requests from reading the row and **does not lock every column across all tables**. Protection holds only when **every relevant write path follows the same version rule**.

### 2.2. Sequence Diagram

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Cassandra LWT
    A->>DB: SELECT row
    DB-->>A: CREATED, version=0
    B->>DB: SELECT row
    DB-->>B: CREATED, version=0
    A->>DB: UPDATE status=PAID, version=1 IF version=0
    DB-->>A: [applied]=true
    B->>DB: UPDATE status=CANCELLED, version=1 IF version=0
    DB-->>B: [applied]=false
    Note over B: OptimisticLockingFailureException
    B->>DB: SELECT row (if reconciliation is needed)
    DB-->>B: PAID, version=1
```

This is an illustrative sequence when two operations share the same `expectedVersion` and no other operation intervenes. In practice, either request A or B can win, but **two version 0 → 1 transitions cannot both succeed on the same row** through the same CAS mechanism.

## 3. Which Annotation Is @Version?

In Spring Data Cassandra, you must import:

```java
import org.springframework.data.annotation.Version;
```

**Do not confuse** it with an annotation of the same name in another framework or a property merely named `version` without the annotation. `@Version` belongs to **Spring Data Commons** and is used by the Cassandra module to detect new entities and enforce optimistic locking.

Example declaration:

```java
@Version
@Column("version")
private Long version;
```

Here:

- `@Version` designates **version management**.
- `@Column("version")` specifies the CQL column name, which is a **regular column**.
- `Long` is a numeric wrapper. For a new entity, `null` lets Spring Data recognize it as unsaved.
- After a successful insert through Spring Data Cassandra's flow, the initial version is **0** (per the official example for `Long`).
- After each successful entity update through the version-checked flow, the framework increments the version to **1, 2, 3...**.

**Not every Java `@Version` property can be arbitrarily placed into the primary key.** In this lesson, version is a regular `bigint` column; it is **not** part of the partition key or clustering key and is **not** a counter column.

### 3.1. How @Version Differs from Other "Version" Concepts

| Concept | Example | Role |
|---|---|---|
| `@Version Long version` | 0 → 1 → 2 | Logical entity revision checked via LWT |
| CQL write timestamp | `1700000000000000` | Microsecond timestamp used to resolve regular mutation conflicts |
| `updated_at timestamp` | `2026-11-25T10:00:00Z` | Application-supplied business timestamp |
| Schema version | Migration V1/V2 | Database structure version; not a row optimistic lock |
| Kafka event revision | Sequence/event ID | Event ordering in a topic; relates to CAS only if explicitly designed |

Do not use `updated_at` in place of `@Version` when the goal is optimistic locking. Two requests can receive the same millisecond timestamp or suffer host clock skew, whereas **LWT compares the current column value against the expected version**.

### 3.2. Using Long Instead of a Self-Incremented Primitive

Spring Data Commons has a new-entity detection rule: a **wrapper** `@Version` property that is `null` is considered new; with a **primitive** version, `0` can signify unsaved. Consequently, version initialization and starting numbers can be confusing when using primitives.

This lesson uses **`Long`** and leaves it `null` before the first insert for an unambiguous state. Do not manually write `entity.setVersion(1L)` before the first `save`, and do not "pre-increment" in the controller. The framework manages the increment when the operation is accepted.

## 4. Creating a CQL Schema for a Versioned Entity

### 4.1. Keyspace and Test Table

```sql
-- Intended for single-node lab. Multi-datacenter production requires
-- a replication strategy/replication factor suited to your topology.
CREATE KEYSPACE IF NOT EXISTS sdc_version_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_version_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    total_cents bigint,
    updated_at timestamp,
    version bigint
);
```

Design summary:

| Column | CQL Type | Purpose |
|---|---|---|
| `order_id` | `uuid PRIMARY KEY` | Partition key identifying one order row |
| `status` | `text` | Business status |
| `total_cents` | `bigint` | Monetary amount in minor units, avoiding floating-point drift |
| `updated_at` | `timestamp` | Update timestamp for display/light auditing |
| `version` | `bigint` | CAS revision managed by Spring Data |

All read/write record operations in this lesson specify **`order_id`**. You do not need `ALLOW FILTERING` or a secondary index to do optimistic locking on a row by key.

**Do not add an index on `version`** just to perform CAS. The `IF version = ...` condition is evaluated inside **an LWT on the identified row/partition**, without scanning the whole table by version.

### 4.2. Version Is Real Data on the Server

`@Version` is not a Java-memory-only field. On a successful write, the CQL row stores a real `version` value for other requests to check.

You can observe it:

```sql
SELECT order_id, status, total_cents, updated_at, version
FROM sdc_version_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

If the record has not been created yet, there is no row. If created via Spring Data with `@Version Long`, version normally starts at **0**; after one update, it becomes **1**.

### 4.3. Keeping Version Data Separate from CQL Counters

The `version bigint` column is a normal integer, **not a `counter`**. On a CAS write, Spring Data prepares the new value and applies the old condition—for example, `SET version = 1 ... IF version = 0`. It is not a CQL counter `SET version = version + 1` statement.

Cassandra counters have distinct semantics and limitations; never use a counter to replace a `@Version`-managed column.

## 5. Mapping a Java Entity with @Version

Example `OrderState.java`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderState {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("total_cents")
    private Long totalCents;

    @Column("updated_at")
    private Instant updatedAt;

    @Version
    @Column("version")
    private Long version;

    public OrderState() {
    }

    public OrderState(
        UUID orderId, String status, Long totalCents, Instant updatedAt
    ) {
        this.orderId = orderId;
        this.status = status;
        this.totalCents = totalCents;
        this.updatedAt = updatedAt;

        // Leave null for new entities; Spring Data sets it after insert.
        this.version = null;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getTotalCents() {
        return totalCents;
    }

    public void setTotalCents(Long totalCents) {
        this.totalCents = totalCents;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Assume Spring Boot/`CqlSession` connects to default keyspace `sdc_version_lab`. `@Table("orders_by_id")` does not create the keyspace or automatically synchronize production schemas.

### 5.1. Entity Design Notes

- **Version must be a persistable property**: never annotate this field with `@Transient`.
- Do not put `@Version` on a getter-only computed property that does not map to a column.
- The CQL column `version` must exist in the table with a type compatible with Java `Long`, i.e., `bigint` in this example.
- Never place `@Version` on `orderId` or any partition key component.
- Never expose `@Version` as a client-freely-editable field; the API should accept `expectedVersion` for verification while the server manages the entity's version.
- For DTOs/partial projections, ensure `version` is loaded completely if a `save` follows. Saving an entity without a valid version can cause the framework to mistake it for new.

### 5.2. Minimal Connection Configuration (Lab)

Spring Boot 3.x example:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: sdc_version_lab
```

The datacenter name `datacenter1` is illustrative only; check your actual cluster, for example:

```sql
SELECT data_center FROM system.local;
```

The application needs the corresponding dependency such as `spring-boot-starter-data-cassandra` and a compatible Spring Data Cassandra version. Do not run auto-schema generation in production just to try this lesson; prefer controlled CQL migrations.

## 6. @Version Helps Spring Data Distinguish New and Saved Entities

This is an important aspect of `@Version` beyond conflict checking.

### 6.1. With Long version = null

When you create a new entity:

```java
OrderState order = new OrderState(
    UUID.randomUUID(),
    "CREATED",
    199_000L,
    Instant.now()
);

System.out.println(order.getVersion()); // null
```

With `@Version Long` set to `null`, Spring Data treats this entity as **new**. The first insert/save is guarded by **`IF NOT EXISTS`** under Cassandra's optimistic locking mechanism. If the condition is applied, the initial version is assigned **0**.

Subsequently:

```text
Before save:    version = null
INSERT:         IF NOT EXISTS; stores version = 0
After insert:   version = 0
UPDATE #1:      IF version = 0; writes version = 1
UPDATE #2:      IF version = 1; writes version = 2
...
```

This is the logical sequence described in Spring Data Cassandra documentation; actual CQL generated by the framework may vary in column order and bind markers.

### 6.2. Why Can an Entity with a UUID Still Be Treated as New?

Without a version, many repositories inspect `@Id`/`@PrimaryKey` to infer whether an entity is new. However, Cassandra does not have widespread RDBMS-style auto-increment IDs: applications typically **generate the UUID before inserting**.

When `@Version` is present, state detection prioritizes checking **the version property** instead of assuming "having a UUID means the row already exists." Thus, an entity with an already-assigned `orderId` and `version == null` can still be inserted via the create-if-absent flow.

### 6.3. Do Not Manually Set version = 0 and Call save to Create New Rows

With the **`Long` wrapper**, Spring Data treats `null` as the new state. A new entity mistakenly assigned `version=0L` may be treated as **already persisted** and routed through the update/CAS branch rather than the desired insert branch.

Common mistake:

```java
OrderState order = new OrderState(
    id, "CREATED", 199_000L, Instant.now()
);
order.setVersion(0L); // Avoid pre-initializing just to "prepare for insert".

repository.save(order);
```

Leave version `null` and let `repository.save`/`template.insert` handle it per mapping—**do not pre-populate version numbers manually**. If you must import historical data, plan a dedicated migration instead of abusing this flow.

### 6.4. Another Reason Not to Use Version as an ID

An ID answers "which order is this?" Version answers "which state revision is the client holding?" They must have distinct roles:

```text
(order_id = X, version = 0) -> (order_id = X, version = 1)
```

Both remain **the same row under `order_id`**, not two different partitions.

## 7. Saving via CassandraRepository: Conditional Auto-Increment

### 7.1. Declaring the Repository

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderStateRepository
        extends CassandraRepository<OrderState, UUID> {
}
```

The repository provides `save`, `findById`, and CRUD methods by default. When the entity maps `@Version`, **single-entity** write paths through APIs supporting optimistic locking use Spring Data's LWT/version-check mechanism.

### 7.2. Creating a New Order

```java
import java.time.Instant;
import java.util.UUID;

public OrderState createOrder(
    OrderStateRepository repository, long totalCents
) {
    OrderState newOrder = new OrderState(
        UUID.randomUUID(),
        "CREATED",
        totalCents,
        Instant.now()
    );

    // Version before save is null.
    OrderState saved = repository.save(newOrder);

    // With @Version Long, initial version is 0.
    System.out.println(saved.getVersion()); // 0

    return saved;
}
```

This is a **method fragment** illustrating the calls inside a real service class. If `repository.save` is rejected because `IF NOT EXISTS` is not satisfied, the framework raises an optimistic locking error rather than silently upserting another row at the same primary key.

**Important:** use **the object returned by the method** as the post-save state source, especially when entities are immutable or the framework constructs a new instance. Never assume the pre-call object is mutated in place across all mapping styles.

### 7.3. Updating via save()

Suppose an order already exists with `version = 0`:

```java
OrderState current = repository.findById(orderId).orElseThrow();

current.setStatus("PAID");
current.setUpdatedAt(Instant.now());

OrderState updated = repository.save(current);

System.out.println(updated.getVersion()); // 1
```

Semantically, the framework verifies that the server still holds `version = 0` and then writes the new state along with **`version = 1`** in one conditional mutation. If another actor previously bumped the version to 1, this request cannot "slip past" with version 0.

**Do not manually call `current.setVersion(current.getVersion() + 1)`.** The framework needs the old version to form the condition and computes the new version itself. If you increment beforehand, the application can send the **wrong** expected version and trigger confusing failures or break logic.

### 7.4. Do Not Mix In Unconditional Rescue Operations

Another statement:

```sql
UPDATE sdc_version_lab.orders_by_id
SET status = 'CANCELLED'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

**does not go through `@Version` automatically**, because it is direct CQL without `IF version = ...` and does not increment `version`. It can update `status` even while a Spring Data entity holds revision 1.

If some writers use the repository while others use `CqlSession`, ETL jobs, bulk loaders, or unconditional CQL console commands, you **no longer guarantee** optimistic locking across all changes. Enforce a rule that every mutation path touching the aggregate respects version/CAS.

## 8. Equivalent CQL: IF NOT EXISTS and IF version = ?

To understand what the framework does, run a **semantically equivalent** CQL flow. This is not an exact transcript of every statement Spring Data 4.5 generates.

### 8.1. Creating the Row the First Time

```sql
INSERT INTO sdc_version_lab.orders_by_id (
    order_id, status, total_cents, updated_at, version
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'CREATED',
    199000,
    '2026-11-25T09:00:00Z',
    0
)
IF NOT EXISTS;
```

If the row does not exist yet, the server returns `[applied] = true` and the row has `version = 0`.

Try running the same statement again:

```sql
INSERT INTO sdc_version_lab.orders_by_id (
    order_id, status, total_cents, version
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'CREATED',
    199000,
    0
)
IF NOT EXISTS;
```

Because the primary key already exists, the server returns `[applied] = false`. This is a "do not create duplicate keys" constraint, not just a version check.

### 8.2. Updating to Version 1

```sql
UPDATE sdc_version_lab.orders_by_id
SET status = 'PAID',
    version = 1,
    updated_at = '2026-11-25T09:01:00Z'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 0;
```

When the row currently has version 0, the result is `[applied] = true`. Re-read:

```sql
SELECT order_id, status, version
FROM sdc_version_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expected:

```text
status  = PAID
version = 1
```

### 8.3. A Writer Holding Stale Version 0 Will Fail

```sql
UPDATE sdc_version_lab.orders_by_id
SET status = 'CANCELLED',
    version = 1
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 0;
```

At this point the server holds `version = 1`, so the result is:

```text
[applied] = false
```

The `PAID` status remains intact; the stale request is **not** applied. When Spring Data runs the corresponding logic via an `@Version` entity, the failed branch is translated into **`OptimisticLockingFailureException`**.

### 8.4. Updating from Version 1 to 2

```sql
UPDATE sdc_version_lab.orders_by_id
SET status = 'SHIPPED',
    version = 2,
    updated_at = '2026-11-25T09:02:00Z'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

With no competing mutations, the result is `[applied] = true` and the final version becomes 2.

### 8.5. Version and CAS Model

```mermaid
flowchart TD
    A["Read entity: version = n"] --> B["Application modifies business fields"]
    B --> C["UPDATE SET field=new, version=n+1 IF version=n"]
    C --> D{"[applied]?"}
    D -->|true| E["Return entity/revision n+1"]
    D -->|false| F["OptimisticLockingFailureException"]
    F --> G["Do not overwrite; re-read or return conflict"]
```

An unconditional `UPDATE` can **upsert** a non-existent row. The `IF version = n` condition turns the operation into CAS and prevents writing when the precondition fails.

## 9. Two Entity Copies and OptimisticLockingFailureException

### 9.1. Full Scenario with Repository

Suppose a newly created order has version 0:

```java
OrderState first = repository.findById(orderId).orElseThrow();
OrderState second = repository.findById(orderId).orElseThrow();

System.out.println(first.getVersion());  // 0
System.out.println(second.getVersion()); // 0

first.setStatus("PAID");
OrderState savedFirst = repository.save(first);

System.out.println(savedFirst.getVersion()); // 1

second.setStatus("CANCELLED");

// second still carries version=0, but the server is now at version=1.
repository.save(second); // throws OptimisticLockingFailureException
```

Two `findById` calls create two independent mapped copies of the same row. `second` does not automatically update alongside `savedFirst`; the condition at Cassandra detects that the version has changed.

### 9.2. Catching the Right Exception

```java
import org.springframework.dao.OptimisticLockingFailureException;

try {
    repository.save(second);
} catch (OptimisticLockingFailureException ex) {
    // Conflict: this entity copy is stale.
    // Do not call save() unconditionally with an arbitrary new version.
    // Return 409/412 or load the current state to handle it.
}
```

In Spring, `OptimisticLockingFailureException` is a data-access layer exception. It **differs** from using `CqlSession` directly and getting `ResultSet.wasApplied() == false`: Spring Data translates conditional write failures into this exception per its API.

### 9.3. Does a Failed Update Increment the Version?

In persisted server state: **no**. If `IF version = 0` is not satisfied, the mutation is rejected, so no update occurs from that request and the server version preserves the winning writer's state.

However, **the Java object state of the failed request may depend on implementation details and lifecycle callbacks**. Never treat the object held in the exception path as a canonical source of state; re-read from the server if further processing is needed.

### 9.4. When Two Requests Share the Exact Same Java Entity Instance

Never share **one mutable entity object** across multiple requests/threads and call setters and `save` concurrently. Even though CAS protects server data, a JVM data race can mix payloads between the two requests.

Each request should hold its **own working instance**, or use immutable DTOs and load state to apply changes inside a clear CAS method.

## 10. Service Guarding Client-Supplied expectedVersion

An HTTP API commonly receives:

```json
{
  "status": "PAID",
  "expectedVersion": 0
}
```

The client is requesting: "Only transition status if the copy I viewed is still version 0."

### 10.1. Do Not Just Read the Latest and Save

A common logic bug:

```java
// API receives expectedVersion, but this code ignores it.
OrderState current = repository.findById(orderId).orElseThrow();
current.setStatus(nextStatus);
return repository.save(current);
```

This code has repository-level CAS, yet if the client sent a **stale expectedVersion**, the server just loaded the latest state and still applies the client's change. Thus, the request can bypass the framework's version check even though the client was editing stale data.

**Compare the client's expectedVersion with the freshly read version** before mutating, and still rely on `save`'s CAS to block races arising after the SELECT.

### 10.2. Illustrative Service

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderCommandService {

    private final OrderStateRepository repository;

    public OrderCommandService(OrderStateRepository repository) {
        this.repository = repository;
    }

    public OrderState changeStatus(
        UUID orderId, long expectedVersion, String nextStatus
    ) {
        OrderState current = repository.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException(
                "Order not found"
            ));

        if (!Objects.equals(current.getVersion(), expectedVersion)) {
            throw new VersionConflictException(
                "Client holds a stale version"
            );
        }

        // Validate authorization and allowed transitions before writing.
        current.setStatus(nextStatus);
        current.setUpdatedAt(Instant.now());

        try {
            return repository.save(current);
        } catch (org.springframework.dao.OptimisticLockingFailureException ex) {
            throw new VersionConflictException(
                "Order changed during processing"
            );
        }
    }

    public static class VersionConflictException
            extends RuntimeException {
        public VersionConflictException(String message) {
            super(message);
        }
    }
}
```

This code has two layers of protection:

1. **HTTP/client precondition:** `expectedVersion` must match the version just read. Otherwise, the stale request is rejected immediately.
2. **LWT at Cassandra:** after reading, another actor might still write; `repository.save(current)` re-checks the version at mutation time.

**Do not try to solve races by running `SELECT` and `if(version == expected) UPDATE` unconditionally.** The gap between those two statements is still wide enough for another writer to change the row.

### 10.3. Mapping to HTTP 409 or 412

At the REST layer, the application can adopt conventions:

| Scenario | Suggested Response |
|---|---|
| Create new order, `IF NOT EXISTS` succeeds | `201 Created` |
| Update sent with stale expectedVersion | `409 Conflict` or `412 Precondition Failed` |
| CAS fails because another writer intervened | `409 Conflict` / `412 Precondition Failed` |
| Order does not exist | `404 Not Found` |
| Transition disallowed by current state | `409 Conflict` / `422 Unprocessable Content` per API |
| Timeout / connection error with unknown outcome | Do not lump into conflict; handle via idempotency and reconciliation |

If using HTTP `If-Match`/ETag standards, you can represent the version as an ETag and return `412 Precondition Failed` when the precondition no longer holds. Tie ETag design to the **actual resource** without leaking sensitive data; do not infer versions across every table from a single global number.

### 10.4. Avoid Swallowing the Cause of Conflicts

Error handlers should preserve useful details such as order ID (with exposure controlled), expectedVersion, operation type, correlation ID, and error category. Do not log the entire row or sensitive fields just for debugging.

## 11. @Version When Deleting Entities

Spring Data Cassandra optimistic locking applies to **entity insert, update, and delete** on write paths supporting the version mechanism. This is easy to overlook when designing order-deletion APIs.

### 11.1. Deleting by a Versioned Entity

```java
OrderState current = repository.findById(orderId).orElseThrow();

// If another writer updated the row between SELECT and DELETE,
// the version-checked entity delete path can be rejected.
repository.delete(current);
```

Semantically equivalent CQL:

```sql
DELETE FROM sdc_version_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 2;
```

If the row has version 2, the condition is accepted; if another writer bumped the version to 3, the stale delete is not applied and Spring raises an optimistic locking failure.

### 11.2. Delete Does Not Increment Version

An accepted delete creates a **tombstone** under Cassandra semantics. It **does not mean incrementing version to n+1 and keeping the row**. After deletion the row may no longer be visible; understand tombstone/compaction lifecycles and key-recreation risks.

### 11.3. deleteById Is Not Equivalent to delete(entity)

`repository.deleteById(id)` only takes **an ID**, without an expectedVersion from the copy the user read. Never assume it enforces the same precondition as **`repository.delete(entityWithVersion)`**.

If an API requires "delete only the revision I am viewing," take an explicit `expectedVersion` and use a version-checked delete path, or run `DELETE ... IF version = ?` through a verified API.

In production, test which **overloads** of your repository/template version actually enforce optimistic locking; Spring Data documentation states optimistic locking applies to **single-entity operations**, so do not extrapolate it to bulk or query mutations.

## 12. @Version vs. Explicit CQL CAS: When to Use Which?

### 12.1. @Version for Framework-Managed Entities

`@Version` lets Spring Data automatically:

- Detect new state via the version property.
- Insert rows using **IF NOT EXISTS**.
- Check version before **UPDATE**.
- Write the incremented version when an update succeeds.
- Check version on **entity DELETE**.
- Raise `OptimisticLockingFailureException` on known conflicts.

Application code is concise, **but only safe when mutations actually go through version-supported paths**.

### 12.2. Explicit CQL CAS for Narrow or Driver-Specific Tasks

When you need to update a single column and avoid mapping other fields into the mutation, you can use prepared CQL:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class OrderCasWriter {

    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public OrderCasWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare("""
            UPDATE sdc_version_lab.orders_by_id
            SET status = ?, version = ?
            WHERE order_id = ?
            IF version = ?
            """);
    }

    public boolean changeStatus(
        UUID orderId, long expectedVersion, String newStatus
    ) {
        ResultSet resultSet = session.execute(
            updateStatus.bind(
                newStatus,
                expectedVersion + 1,
                orderId,
                expectedVersion
            )
        );
        return resultSet.wasApplied();
    }
}
```

Here, code manages the version manually; `ResultSet.wasApplied()` returns **true/false** for the conditional statement. With a Spring Data `@Version` entity, the framework handles this and may raise `OptimisticLockingFailureException`.

**Do not mix the two mechanisms in a way that increments version twice.** If one path calls manual CAS and bumps the version, a stale entity subsequently saved via the repository will be rejected—which is the intended consequence.

### 12.3. When Not to Use @Version?

Optimistic locking may be unnecessary for:

- Immutable events written by unique event ID with a dedicated idempotency policy.
- Upsert commands designed to **win by write timestamp** without checking prior values.
- Statistics/materialized read-model tables where conflicts are resolved by other mechanisms.

Do not use `@Version` where LWT cost is high and business logic needs no invariant. Conversely, do not strip versioning from a sensitive aggregate merely for throughput when lost-update risk exists.

## 13. LWT, Consistency Levels, and Performance Cost

### 13.1. Why Is Optimistic Locking Not Free?

Cassandra LWT uses a **Paxos**-style consensus protocol to evaluate conditions and apply mutations only when conditions match. This requires extra round-trip coordination among replicas, so latency is typically higher than regular writes.

| Write Type | Goal | Trade-Off |
|---|---|---|
| `UPDATE ...` without `IF` | Fast upsert via LWW | Does not detect stale writes |
| `INSERT ... IF NOT EXISTS` | Create row only when absent | LWT, extra coordination |
| `UPDATE ... IF version = n` | CAS preventing overwrite when version changed | LWT, higher latency and contention |
| `@Version` entity + `repository.save` | Framework-managed CAS/version | Convenient, but every protected write pays LWT cost |
| `DELETE ... IF version = n` | Delete only the matching revision | LWT, incurs cost and creates tombstones on delete |

This table does not give fixed millisecond numbers. Real cost depends on replication, datacenter, workload, consistency, contention level, and load.

### 13.2. Regular Consistency and Serial Consistency Are Two Different Things

A conditional mutation involves:

- **Regular consistency level**, such as `LOCAL_QUORUM`, for normal read/write response requirements.
- **Serial consistency level**, `SERIAL` or `LOCAL_SERIAL`, for the LWT consensus phase in the appropriate scope.

Configure them according to replication strategy and topology. Raising regular consistency alone to `QUORUM` **does not turn an `UPDATE` without `IF` into CAS**.

On an RF=1 lab cluster, you can still experiment with LWT to learn the mechanics, but do not extrapolate availability or performance to a multi-node RF=3 production cluster.

### 13.3. Hot Keys and Contention

If thousands of requests/s update **the same `order_id`** with `@Version`, many requests will hold stale versions and fail. Continuous retries further amplify load on the hot partition and increase Paxos rounds.

Signals to measure:

- `OptimisticLockingFailureException` rate by endpoint.
- p50/p95/p99 latency of LWT requests.
- Wait time, request timeouts, and retry counts.
- High-contention keys or tenants (emit metrics with sensitive data controls).
- Multi-table/read-model writes triggered after a successful CAS.
- Duplicate HTTP requests due to clients not using ETag/version properly.

When contention gets too high, consider **serializing by aggregate at the application layer, per-key queues, redesigning business workflows, or reducing update frequency**—not just raising timeouts indefinitely.

### 13.4. Do Not Use LWT as a System-Wide Distributed Lock

`@Version` protects CAS on **a specific row/entity**; it is not an "SQL transaction spanning multiple tables" and does not automatically provide a distributed lock for the entire application. Across multiple partitions or systems outside Cassandra, you also need idempotency, reconciliation, and orchestration.

## 14. Retries, Timeouts, and Idempotency

### 14.1. Conflicts Differ from Timeouts

Distinguish three outcomes:

| Outcome | Meaning | Initial Action |
|---|---|---|
| **APPLIED** | Server confirmed the condition held | Return new result, use stored version |
| **NOT_APPLIED / conflict** | Condition did not match; Spring throws `OptimisticLockingFailureException` | Do not overwrite; return conflict or re-read |
| **UNKNOWN / timeout** | Client received no certain result | Reconcile by operation ID and key; avoid assuming failure |

Do not treat every `DataAccessException` as an optimistic-lock conflict. Mapping errors, bad schemas, unavailable clusters, timeouts, and unmet LWT conditions are distinct failure modes.

### 14.2. Why Is Unconditional Retry Dangerous?

Suppose a client sends `UPDATE version 3 → 4`. The server applies it, but the response is lost. The client retries the same mutation:

- The retry sees the server version is already 4.
- The `IF version = 3` condition fails.
- The client receives a conflict, **even though the first attempt actually succeeded**.

To make an API idempotent per request, you need an **operation ID/idempotency key**, persisting enough info to recognize the request and reconcile actual state. `@Version` guards against stale writes, but **does not automatically ensure retries return the same response**.

### 14.3. What Should You Do After a Conflict?

Reasonable strategies:

1. **Reject with 409/412:** the client reloads and asks the user to confirm.
2. **Controlled merge:** only if changes are independent and a valid domain merge rule exists.
3. **Bounded retry:** reload current version, re-verify transitions and expectedVersion; retry only when the operation is **safe to re-execute**.
4. **Abort the command:** if the new state makes the operation invalid (e.g., cannot CANCEL after PAID).

Mistake:

```java
// AVOID: turning every conflict into an overwrite with fresh state.
try {
    repository.save(stale);
} catch (OptimisticLockingFailureException ex) {
    OrderState fresh = repository.findById(stale.getOrderId()).orElseThrow();
    fresh.setStatus(stale.getStatus());
    repository.save(fresh);
}
```

This defeats the purpose of "checking others' changes"—it forces the old command through regardless of the new state. If the business genuinely permits retrying, **re-evaluate domain conditions against the new state** first.

## 15. @Version Limitations: Batches, Raw CQL, TTL, and Multiple Read Models

### 15.1. Optimistic Locking Is Supported Only for Single-Entity Operations

Spring Data Cassandra documentation states explicitly: **Optimistic Locking is supported for single-entity operations only; batch operations are not supported.**

Therefore, do not put multiple `@Version` entities into a batch assuming the framework will independently CAS each entity with the same guarantees as `save(entity)`.

When business logic needs to modify multiple rows or multiple tables, identify the invariant that truly needs protection and choose a pattern:

- LWT/CAS on **one primary aggregate**.
- Then update read models via idempotent writes and reconciliation.
- Or design an alternative transaction/workflow with well-understood boundaries.
- Never equate Cassandra batches with multi-table SQL transactions with arbitrary isolation.

### 15.2. Raw CQL Does Not Automatically Increment Version

`@Version` is metadata used by Spring Data only on write paths that support it. If you run:

```sql
UPDATE sdc_version_lab.orders_by_id
SET status = 'REFUNDED'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

This CQL **has no `IF version = ...`** and **does not change `version`**. An entity request that read version 2 can subsequently write version 3 and overwrite `status` unaware that raw CQL just changed it.

Therefore, enforce **conventions across all writers**, including ops scripts, imports, cleanup jobs, `CassandraTemplate` query updates, and other client services. You cannot simply slap on an annotation and declare every write to the table optimistically locked.

### 15.3. The Version Field Must Not Be Dropped When Saving an Entity

If a query only selects:

```sql
SELECT order_id, status
FROM sdc_version_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

and maps the result to `OrderState` and calls `save`, the `version` field may be `null` because it was not selected. Spring Data may interpret the object as a **new** entity and attempt `IF NOT EXISTS` instead of the expected update.

For operations that **intend to write back**, load the **full version**; for read-only views, use projections/DTOs so partial entities never sneak into write paths.

### 15.4. TTL and @Version

CQL TTL applies per written column value. If `version` carries a TTL and expires before other business fields, a row can retain `status` while its version is logically deleted; the `@Version` flow then no longer has a reliable precondition as intended.

Pay special attention to:

- Writing `UpdateOptions.ttl(...)` on a versioned entity can alter the TTL of written fields.
- If TTL applies to `version` as well, it might expire with or separately from `status`.
- Do not build a lifecycle where "a versioned row still exists while its version self-deletes" without redesigning the CAS mechanism.
- For aggregates needing optimistic locking over their lifetime, consider **keeping version as a non-TTL regular column** or designing intentional table/schema retention.
- If the whole row has a TTL and key re-creation after expiration is permitted, redefine what "same ID" means and handle retry/create-if-absent accordingly.

TTL does not replace version checks, and version checks do not solve every expiration/tombstone/re-creation edge case.

### 15.5. @Version Does Not Create Atomic Cross-Table Synchronization

In Cassandra, to serve queries you often maintain:

```text
orders_by_id
orders_by_customer_month
orders_by_status_day
```

A successful CAS on `orders_by_id` does not atomically update the other tables. If the application must show updated read models, design:

- Idempotent writes for secondary tables.
- Retries/compensation or reconciliation jobs.
- Events/outbox suited to your architecture.
- Event ordering rules to avoid replaying stale events.
- Monitoring for synchronization lag across read models.

**Optimistic locking is a row-modification guard**, not a system-wide transaction coordinator.

## 16. Adding @Version to a Live Table: Safe Migration

### 16.1. Adding a CQL Column Is Not Enough

If the table previously had:

```sql
CREATE TABLE sdc_version_lab.legacy_orders_by_id (
    order_id uuid PRIMARY KEY,
    status text
);
```

Add the column:

```sql
ALTER TABLE sdc_version_lab.legacy_orders_by_id
ADD version bigint;
```

Existing rows **do not automatically get `version = 0`**. On read, the mapper may receive `null`. If you then pass an `@Version Long` entity with `null` to `save`, the framework may treat it as **new** and attempt `INSERT IF NOT EXISTS`, which fails because the old row already exists.

### 16.2. Suggested Migration Workflow

1. **Inventory writers:** find every API, job, CQL script, ETL pipeline, and service still writing to the legacy table.
2. **Update schema:** add `version bigint` via controlled migration.
3. **Choose a backfill strategy:** initialize version for old rows with a safe rule (likely a batch job keyed by primary key; never run a whole-table `UPDATE` like SQL).
4. **Control interleaved writes:** prevent legacy writers from updating state without updating version during backfill/rollout.
5. **Phased rollout:** move writers to the version-aware flow, checking mappings and return values.
6. **Monitor conflicts:** track `OptimisticLockingFailureException` and API responses during dual-run.
7. **Complete cutover:** verify no write path bypasses version, or document explicit exceptions.

**Do not run:**

```sql
-- INVALID as a whole-table SQL update; missing partition key:
UPDATE sdc_version_lab.legacy_orders_by_id
SET version = 0;
```

Cassandra `UPDATE` requires identifying the appropriate key. Backfills must target each row's primary key or run through a proper data pipeline.

### 16.3. Version 0 and Existing Rows

If an existing row has `version = 0`, it is an **existing** entity, not always "new." With the `Long` wrapper in this lesson, **`null`** is the unsaved indicator. Therefore, migrating from versionless rows to version 0 must be tested explicitly against your exact Spring Data version.

### 16.4. Rollback Is More Than Reverting an Annotation

If you roll back code to a writer that does not update `version`, new operations can break invariants for writers still using `@Version`. Rollback plans must cover write policies and data state, not just removing a Java annotation.

## 17. Integration Test Proving Version Increment and Stale-Write Detection

This is the best way to verify the contract on a real stack.

### 17.1. Test Environment

Prepare a test Cassandra instance with keyspace `sdc_version_lab` and table `orders_by_id` from Section 4. Use Testcontainers or a CI-managed test Cassandra server. Never run seeding/mutation tests against a production cluster.

Ensure the test uses real **Spring Data Cassandra**, not just mocked repositories: mocks do not execute LWT and therefore cannot prove optimistic locking.

### 17.2. Illustrative JUnit 5 Test

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

@SpringBootTest
class OrderStateRepositoryIT {

    @Autowired
    private OrderStateRepository repository;

    @Test
    void versionShouldIncreaseAndRejectStaleEntity() {
        UUID id = UUID.randomUUID();

        OrderState newOrder = new OrderState(
            id, "CREATED", 199_000L, Instant.now()
        );

        // Initial version is left to the framework.
        assertThat(newOrder.getVersion()).isNull();

        OrderState stored = repository.save(newOrder);
        assertThat(stored.getVersion()).isEqualTo(0L);

        // Two reads produce two distinct snapshots of the same row.
        OrderState a = repository.findById(id).orElseThrow();
        OrderState b = repository.findById(id).orElseThrow();

        assertThat(a.getVersion()).isEqualTo(0L);
        assertThat(b.getVersion()).isEqualTo(0L);

        a.setStatus("PAID");
        OrderState saved = repository.save(a);

        assertThat(saved.getVersion()).isEqualTo(1L);

        b.setStatus("CANCELLED");

        assertThatThrownBy(() -> repository.save(b))
            .isInstanceOf(OptimisticLockingFailureException.class);

        OrderState current = repository.findById(id).orElseThrow();

        assertThat(current.getStatus()).isEqualTo("PAID");
        assertThat(current.getVersion()).isEqualTo(1L);
    }
}
```

Tests should run in a dedicated keyspace, generate random IDs, and not depend on test execution order. Without Testcontainers, the schema/cluster must be provisioned beforehand; `@SpringBootTest` alone does not start a Cassandra server.

### 17.3. Checking the Next Update

After the basic test, you can add:

```java
OrderState current = repository.findById(id).orElseThrow();

current.setStatus("SHIPPED");
OrderState shipped = repository.save(current);

assertThat(shipped.getVersion()).isEqualTo(2L);
```

Precondition: this runs after the row's version is already 1 with no competing mutations. Use the same `id` in the test method or a separate test with matching setup.

### 17.4. Testing Create-If-Absent

Another test can create two new entities with the same `orderId` and `version == null`, then call `save` twice. The first is accepted; the second **cannot create a duplicate row** due to `IF NOT EXISTS`. Assert `OptimisticLockingFailureException` on the second call per Spring Data's contract.

### 17.5. Testing Stale Delete

Create an order, load two copies, update copy A to increment version, then attempt to delete copy B via `repository.delete(b)`. Expected result: the stale delete is rejected; verify exact overload behavior on your target version.

**Do not test `@Version` merely by asserting `getVersion()` increments in Java.** The essential proof is that **a stale writer is rejected at Cassandra**, because that is real optimistic locking.

## 18. Troubleshooting: @Version Not Incrementing or Not Blocking Writes

| Symptom | Possible Cause | How to Investigate and Fix |
|---|---|---|
| `version` is always `null` after reading | Missing CQL column; SELECT omitted version; wrong mapping | Check `DESCRIBE TABLE`, `@Column("version")`, full SELECT |
| Entity has UUID yet save treats it as new | `@Version Long` is currently null | Review state detection, migration, and create flow |
| New entity with `version=0L` gets treated as update | Manually initialized wrapper version before insert | Leave null before create; use proper API |
| `version` does not increment after raw CQL | CQL bypassed Spring Data `@Version` | Use CAS with `IF version` or version-supported entity path |
| Two concurrent updates both succeed without conflict | One writer bypassed version; or did not write same row/version | Inspect generated CQL, write paths, keys, and LWT |
| `OptimisticLockingFailureException` appears frequently | High contention on same key; stale clients; command replays | Reduce contention, return 409/412, analyze retries |
| `OptimisticLockingFailureException` on insert | ID already exists with `IF NOT EXISTS` | Avoid blind upserts; check uniqueness/idempotency |
| Cannot save partial entity | Query omitted version/primary key | Use read-only projections or load full entity |
| `deleteById` deletes even though client held old version | Method takes only ID, lacks expectedVersion | Use versioned entity delete or explicit CAS delete |
| Regular status update bypasses CAS | A service/script ran `UPDATE` without `IF` | Standardize write policy across all writers |
| LWT timed out and unsure if server wrote | Lost response after conditional mutation | Reconcile by operation ID, read state; do not assume false |
| Setting custom write timestamp with LWT errors | Conditional CQL disallows arbitrary `USING TIMESTAMP` | Remove custom timestamp on LWT; let protocol manage timestamps |
| Using batch with multiple versioned entities | Optimistic locking is not supported for batches | Separate single-entity CAS and idempotent workflows |
| Version expires before status | TTL applied to the version column | Fix TTL policy and mapping; ensure version stays alive |
| API takes version yet overwrites with stale client data | Service ignored client's expectedVersion after loading row | Check precondition before save and keep LWT for race protection |
| LWT latency spikes sharply | Hot partition/contention, replication, and round trips | Measure p95/p99, conflict rate, data model, and consistency |

### 18.1. Checklist During a Lost-Update Incident

1. Confirm the exact **primary key** each request operated on, not just the same business ID in logs.
2. Check that the Spring Data entity has `@Version` from the right package and a matching `version bigint` column.
3. Verify whether the write path is version-supported `save(entity)`/`update(entity)` or an unconditional raw query.
4. Compare the client's `expectedVersion`, the pre-mutation version, and the current server version.
5. Verify whether CQL `IF version = ?` / `IF NOT EXISTS` is actually executed on the write path.
6. Classify whether the exception is an optimistic conflict, timeout, mapping issue, or another error.
7. Check if any job/script/worker bypasses version or updates another read model.
8. Measure contention and retries on hot keys; do not blindly increase timeouts without knowing the root cause.
9. Add an integration test proving stale writes are rejected for each critical write path.

## 19. Practice Exercises

### Exercise 1 — Choose the Correct Import

In Spring Data Cassandra, which import is correct for optimistic locking?

```java
import org.springframework.data.annotation.Version;
```

**Answer:** This is the `@Version` annotation supported by Spring Data Cassandra.

### Exercise 2 — Predict the Version

Entity `OrderState` uses `@Version Long version`, newly created with `version = null`. No other actor is contending.

**Question:** What is the version after a successful insert, first successful update, and second successful update?

**Answer:** **0 → 1 → 2**.

### Exercise 3 — Two Concurrent Requests

A and B both read `version=4`. A writes `version=5 IF version=4` and succeeds. B still sends `IF version=4`.

**Question:** Will B be applied?

**Answer:** No, assuming no other operation moved version back to 4; CQL returns `[applied]=false` and Spring Data throws `OptimisticLockingFailureException`.

### Exercise 4 — Analyze Broken Code

```java
OrderState order = repository.findById(id).orElseThrow();
order.setVersion(order.getVersion() + 1);
order.setStatus("PAID");
repository.save(order);
```

**Question:** What is the bug?

**Answer:** Incrementing `version` manually before the framework runs CAS sends the wrong expected version. Only modify business fields and let Spring Data increment on a successful update.

### Exercise 5 — Legacy Migration

A table already has many rows without a version column. You add `version bigint` and put `@Version` in Java.

**Question:** Why might old rows be treated as new entities?

**Answer:** The wrapper version reads as `null`; state detection may treat them as new. You need a backfill/cutover plan before enabling version checks across all writers.

### Exercise 6 — Stale Delete

An order is at version 8; a stale client holds version 7 and tries to delete it. Write the CQL:

```sql
DELETE FROM sdc_version_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 7;
```

**Expected:** `[applied] = false`; the row at version 8 is not deleted.

### Exercise 7 — Why Reading Latest and Saving Is Still Wrong

An endpoint receives `expectedVersion=5`. The service ignores that field, loads the row at version 6, changes status, and calls `save`. Can it succeed? What is wrong with the client contract?

**Answer:** It can succeed because the service loaded the fresh version 6. However, the client was editing from version 5; the service must verify the client's precondition before saving, and then rely on LWT to block races.

### Exercise 8 — Comparing @Version and Last-Write-Wins

Two `UPDATE status` requests without `IF` can both succeed; the outcome is reconciled by write timestamp. If stale requests must be rejected, what should be used?

**Answer:** CAS/LWT via `IF version = expected` or entity `@Version`, not merely raising consistency.

### Exercise 9 — Retrying After Timeout

A request sends CAS `version 3 → 4`; the server writes it, but the response is lost. A retry with `expectedVersion=3` gets a conflict.

**Question:** Can you conclude the first request failed?

**Answer:** No. Reconcile state/operation ID because the first attempt may already have completed.

### Exercise 10 — Batches and Multiple Tables

A workflow creates an order in `orders_by_id` and updates `orders_by_customer_month`. With `@Version` on `OrderState`, are both tables updated atomically like an SQL transaction?

**Answer:** No. Optimistic locking supports single-entity operations and does not solve batch or multi-read-model transactions.

### Exercise 11 — Testing

Building on the integration test in Section 17, add steps:

1. Create a new entity, assert version 0.
2. Read two copies; A updates to version 1.
3. B saving the stale copy must throw an optimistic-locking exception.
4. Re-read and assert status/version remain as A wrote them.
5. C updates version 1 → 2, assert success.

**Why not replace this test with a Mockito mocked repository?** Because mocks do not execute CQL LWT and do not verify real CAS against Cassandra.

### Exercise 12 — API Design

Build a `PATCH /orders/{id}/status` endpoint accepting `expectedVersion`, requiring an authenticated tenant, validating transitions, and returning the new version.

**Requirements:** specify the `404`, `409/412`, success, timeout, and validation-error branches. Add an idempotency key if requests may be retried after timeouts.

## 20. Self-Check Questions

1. **Which package contains Cassandra `@Version`?** `org.springframework.data.annotation`.
2. **What version property type fits this lesson?** `Long` mapped to CQL `bigint`, left `null` before creation.
3. **What condition does inserting a versioned entity use?** `IF NOT EXISTS` per Spring Data Cassandra documentation.
4. **What is the initial version of `@Version Long` after insert?** **0**.
5. **After one successful update from version 0, what does the version become?** **1**.
6. **Can two writers both holding version 0 both succeed in CAS-transitioning to 1?** No, under the conditional mechanism on the same row.
7. **Is version incremented on the client before save or by the framework on a successful write?** Managed by the framework; do not pre-increment.
8. **Where does LWT verify the condition?** In Cassandra via `IF version = ...`/`IF NOT EXISTS`, not just in the JVM.
9. **Which exception does Spring Data throw on version mismatch?** `OptimisticLockingFailureException`.
10. **Is `repository.save` on an `@Version` entity the same as raw `UPDATE` without `IF`?** No; optimistic-lock saves use LWT.
11. **Can `@Version` stop a raw CQL writer that ignores version?** No.
12. **Can deleting a versioned entity check version?** Yes, via version-supported single-entity delete paths; delete by ID does not carry an expectedVersion that way.
13. **Can `@Version` be used for batch updates as one transaction?** No; Spring Data supports optimistic locking only for single-entity operations.
14. **Does `QUORUM` automatically enable CAS?** No. Only conditional CQL with `IF` runs LWT.
15. **Why should conflicts be reported back to the client?** Because the data changed and the stale update may no longer be valid.
16. **Does a timeout always mean `wasApplied=false`?** No; the outcome may be unknown.
17. **Is an entity read without the `version` column safe to save?** No; it may be treated as new or lack the precondition.
18. **Why must all writers be aligned?** Because raw mutations that skip version updates can break the invariant.
19. **What is needed when adding version to existing rows?** Migration/backfill and a cutover avoiding mixed writers.
20. **Does optimistic locking replace query-driven Cassandra data modeling?** No; partitioning, clustering, consistency, and paging remain separate design concerns.

## 21. Summary

- **`@Version`** marks a Spring Data Cassandra entity's revision property. Use **`org.springframework.data.annotation.Version`**, typically **`Long version`** mapped to a **`bigint`** column.
- For a new entity with `version == null`, Spring Data detects it as new, executes **`INSERT IF NOT EXISTS`**, and stores initial version **0**; subsequent successful updates advance it to **1, 2, 3...**.
- On update, the framework uses **LWT/CAS** equivalent to `UPDATE ... SET version=n+1 ... IF version=n`. A writer holding a stale copy is rejected and receives **`OptimisticLockingFailureException`**.
- **Never increment version manually** before saving. Use the entity returned by the repository/template to read the new version, and load the full version when reading an entity to update.
- **LWT has a cost**: concurrent requests contending on the same key can cause higher latency/timeouts and conflict rates. Use optimistic locking for invariants that need protection, not indiscriminately for every mutation.
- **Does not protect every write path**: raw CQL without IF, batches, ETL jobs, or other read-model tables can bypass version unless explicitly designed.
- **Entity deletion** can check version; **deleteById** takes only an ID and does not replace a client precondition. TTL, tombstones, and version migrations also need dedicated strategies.
- **Distinguish conflicts from timeouts**: a timeout may have applied the mutation, so retries require idempotency/reconciliation.
- **Verify with real Cassandra integration tests**: two copies at the same version, one save succeeds, one save is rejected, and stored data retains the expected version.

## References

1. [Spring Data Cassandra — Persisting Entities: Optimistic Locking](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `@Version` mechanism, `IF NOT EXISTS`, CAS for update/delete, version 0 → 1, exceptions, and single-entity limits.
2. [Spring Data Cassandra — Repository Core Concepts / Entity State Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html): new-entity detection via `@Version`, null wrappers, primitive zero, and `@Id`.
3. [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): entity annotations, `@PrimaryKey`, `@Column`, and `@Version`.
4. [Spring Data Cassandra 4.5 — CassandraOperations JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraOperations.html): `save`, `insert`, `update`, and `delete` for entities.
5. [Spring Data Cassandra 4.5 — CassandraRepository JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/CassandraRepository.html): CRUD methods and entity mapping.
6. [Spring Data Commons — Version annotation](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/annotation/Version.html): version marker for optimistic locking.
7. [Spring Framework — OptimisticLockingFailureException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html): exception thrown when optimistic locking fails.
8. [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT IF NOT EXISTS`, `UPDATE ... IF`, `DELETE ... IF`, and LWT cost.
9. [Apache Cassandra — Lightweight Transactions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): CAS/Paxos and CQL conditions.
10. [Apache Cassandra Java Driver 4.19 — Consistency Levels](https://apache.github.io/cassandra-java-driver/4.19.0/core/consistency/): regular and serial consistency, `SERIAL`/`LOCAL_SERIAL`.
11. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): binding CQL parameters and statement reuse.
12. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): designing tables by primary key/access pattern before optimizing writes.
