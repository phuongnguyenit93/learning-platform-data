# Scope of @Version for Single-Entity Operations and Batch Limitations

In **Spring Data Cassandra**, the `@Version` annotation helps detect conflicts when **two processes edit the same entity concurrently**. Rather than overwriting blindly, Spring Data Cassandra uses Apache Cassandra's **lightweight transactions (LWT)** to verify the stored version before accepting changes. If the entity was modified by another writer, saving the stale copy fails with `OptimisticLockingFailureException`.

However, a very important limitation is that **optimistic locking via `@Version` is supported by Spring Data Cassandra only for single-entity operations; it does not automatically apply to batch operations**. A `CassandraBatchOperations.update(entityA, entityB)` call does not mean both entities are checked with `IF version = ...`, even though both classes have `@Version` fields.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the **SPRING_DATA_CASSANDRA** module. The content fits within the module's scope: accessing Cassandra via **entity mapping, repositories, CassandraTemplate, and CQL**, while explaining partition key design, consistency, paging, performance, and the meaning of consistency in a distributed data system.

After this lesson, you should be able to:

1. Write a Cassandra entity with `@Version Long version` and understand its version lifecycle across insert/update/delete.
2. Distinguish **Spring-generated single-entity LWTs** from hand-written CQL `IF` statements.
3. Explain why **batches are not automatically protected by `@Version`**, even when invoked through `CassandraTemplate`.
4. Design proper handling for two competing writers, timeouts, retries, and separate projection tables.
5. Write integration tests proving stale updates fail, while checking the risks of mixing batches with non-version-checked write paths.

> **Main takeaway:** `@Version` is not a JVM lock, not a global transaction, and not a property of CQL `BATCH`. It is an **entity-level convention enforced by Spring Data via LWT** on supported single-entity operations.

## 1. Why Is Last-Write-Wins Insufficient for Many Business Rules?

Apache Cassandra typically reconciles competing mutations on the same cell by **write timestamp** (*last-write-wins*). If two requests both read `NEW`, and one transitions to `PAID` while the other transitions to `CANCELLED`, an unconditional `UPDATE` can overwrite the other's result depending on timestamps and execution order.

~~~text
                  Cassandra: order 42, status = NEW
                              |
                 +------------+------------+
                 |                         |
           Writer A reads NEW       Writer B reads NEW
                 |                         |
          Wants to write PAID      Wants to write CANCELLED
                 |                         |
             UPDATE A                  UPDATE B
                 |                         |
                 +------------+------------+
                              |
                    One value wins according to
                    mutation write timestamp.
~~~

If the business contract says "after payment succeeds, stale data must not cancel the order," timestamp-based LWW **does not enforce** that rule automatically. An `updated_at timestamp` column does not help either unless the application executes compare-and-set.

**Optimistic locking** solves a specific class of bugs:

1. Each entity carries a **version** representing the revision the writer read.
2. The writer submits an update **only if the version in Cassandra still equals the read version**.
3. If the update succeeds, the version is incremented.
4. Another writer holding a stale version receives a **conflict** rather than silently overwriting.

This checks **concurrency on an identified single entity**, not historical ordering across multiple partitions or protecting every read model in an application.

## 2. What Is @Version in Spring Data Cassandra?

`@Version` is an annotation in **Spring Data Commons**:

~~~java
import org.springframework.data.annotation.Version;
~~~

It is not JPA's `jakarta.persistence.Version`. Used on a properly mapped Spring Data Cassandra entity, it declares **a version property** for Spring Data to check when executing **single-entity** write operations.

Under Spring Data Cassandra's optimistic locking mechanism:

| Single-Entity Operation | Conceptual Mechanism | On Conflict |
|---|---|---|
| Create new with uninitialized version | `INSERT ... IF NOT EXISTS` | Key already exists → write rejected |
| Update previously read entity | `UPDATE ... IF version = oldVersion`, increment version | Stored version differs → not updated |
| Delete versioned entity | Conditional `DELETE` with entity's version | Version differs → not deleted |
| `CassandraBatchOperations` across multiple entities | Does **not** automatically add `@Version` protection | Do not assume stale entities are detected |

On Spring Data-supported optimistic locking paths, when the condition fails, the framework throws **`org.springframework.dao.OptimisticLockingFailureException`** or a related subtype depending on the operation/version. A business rejection differs from infrastructure failures such as timeouts, unavailable errors, authentication failures, or missing schemas.

### 2.1. Do Not Confuse @Version with Write Timestamps

| Attribute | `@Version Long version` | Cassandra Write Timestamp |
|---|---|---|
| Value | Entity revision number, e.g., 0, 1, 2 | Mutation metadata timestamp in microseconds |
| Storage | A CQL column, e.g., `version bigint` | Metadata used for cell/tombstone reconciliation |
| Update check | Spring uses `IF version = ...` in LWT | Cassandra reconciles data by write timestamp |
| View via CQL | `SELECT version` | `WRITETIME(status)` for eligible columns |
| Cross-table guarantee? | No | No |

`version = 3` does not mean the mutation occurred 3 microseconds after epoch; nor does it mean records in all projection tables are at revision 3.

## 3. Designing a Point-Read Table by Full Primary Key

Suppose an application exposes:

~~~text
GET   /tenants/{tenantId}/orders/{orderId}
PATCH /tenants/{tenantId}/orders/{orderId}/status
~~~

A table keyed by ID:

~~~sql
CREATE TABLE order_state_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    updated_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

| Column | Role | Participates in Optimistic Locking Comparison? |
|---|---|---|
| `tenant_id` | Partition key, first component | Used to locate the exact entity |
| `order_id` | Partition key, second component | Used to locate the exact entity |
| `status` | Regular column | Business state to protect |
| `total_amount` | Regular column | Business value |
| `updated_at` | Regular column, CQL `timestamp` | Business timestamp only |
| `version` | Regular column, CQL `bigint` | **Yes**, Spring compares and increments |

A **valid read path** must provide **both** `tenant_id` and `order_id`:

~~~sql
SELECT tenant_id, order_id, status, total_amount, updated_at, version
FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

A `WHERE status = 'NEW'` query does not become efficient simply because the entity has `@Version`. LWT evaluates `status` or `version` once **the exact key is already specified**, without indexing all orders by status.

## 4. Entity with Composite Key and @Version Long

### 4.1. Composite Key Mapping Two Partition Components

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
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof OrderStateKey)) return false;
        OrderStateKey that = (OrderStateKey) candidate;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
~~~

**Both components are `PARTITIONED`**, with no clustering key in `order_state_by_id`. `ordinal` defines each component's position in the primary key. If a service only has `orderId` without `tenantId`, it **lacks the complete key path** for this point read.

### 4.2. Mapped Versioned Entity

~~~java
package example.orders;

import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_state_by_id")
public class OrderState {

    @PrimaryKey
    private OrderStateKey id;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("updated_at")
    private Instant updatedAt;

    @Version
    @Column("version")
    private Long version;

    public OrderState() {}

    public OrderState(OrderStateKey id, String status,
            BigDecimal totalAmount, Instant updatedAt) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
        this.updatedAt = updatedAt;
        // version left unset: null signals a new entity under default strategy.
    }

    public OrderStateKey getId() { return id; }
    public void setId(OrderStateKey value) { id = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
~~~

Choose **boxed `Long`** instead of `long` so **unversioned state (`null`)** is represented unambiguously. In Spring Data, when an entity has an `@Version` property, `null` is commonly used to detect new entities; primitive `0` carries a different new-detection meaning and easily causes confusion. This pattern uses `Long` throughout and lets Spring manage the version lifecycle.

`updatedAt` is a **business value** mapped to CQL `timestamp`, whereas `version` maps to `bigint`. Never place `@Version` on `Instant updatedAt` or on a field inside the composite key class.

## 5. Creating a New Entity: IF NOT EXISTS and version = 0

Simple repository:

~~~java
package example.orders;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderStateRepository
        extends CassandraRepository<OrderState, OrderStateKey> {
}
~~~

Creating a new entity:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

OrderStateKey key = new OrderStateKey(tenantId, orderId);
OrderState initial = new OrderState(
        key, "NEW", new BigDecimal("125000.00"), Instant.now());

// initial.getVersion() == null
OrderState saved = repository.save(initial);

// On Spring-managed @Version insert paths,
// version is initialized to 0.
Long persistedVersion = saved.getVersion();
~~~

Per Spring Data Cassandra documentation, for a new entity with `@Version`, Spring uses **LWT `IF NOT EXISTS`**, not an unconditional `INSERT`. Semantically equivalent CQL:

~~~sql
INSERT INTO order_state_by_id (
    tenant_id, order_id, status, total_amount, updated_at, version
) VALUES (?, ?, ?, ?, ?, 0)
IF NOT EXISTS;
~~~

*Note:* This is **semantically illustrative CQL**, not a guarantee that every Spring Data version emits this character-for-character CQL string. Verify actual generated statements in your test environment if your application depends on binding/DDL specifics.

If two requests attempt to create **the same key**:

~~~text
Writer A: INSERT key K, version=0 IF NOT EXISTS
Writer B: INSERT key K, version=0 IF NOT EXISTS

Result: only the mutation satisfying the condition applies.
The losing writer cannot silently overwrite the existing row.
~~~

With Spring Data-managed `@Version`, an unapplied insert due to an existing entity is treated as an **optimistic locking failure**. Do not treat that exception as a network error to retry infinitely.

### 5.1. When version = null Yet the Row Already Exists

Suppose a service constructs a new entity with the same `tenantId/orderId` without reading the existing record:

~~~java
OrderState duplicate = new OrderState(
        new OrderStateKey(tenantId, orderId),
        "PAID", new BigDecimal("125000.00"), Instant.now());

// duplicate.getVersion() == null
repository.save(duplicate);
~~~

Because `version` is `null`, Spring can treat this as a **new entity** and execute a conditional insert. It **does not mean** "if the row already exists, update it to PAID." Read the entity to get its current version, or design a dedicated conditional command/CQL instead of guessing versions.

## 6. Updating an Entity: IF version = oldVersion

Two writers read the same row with `version=0`:

~~~text
             order_state_by_id
            status=NEW, version=0
                     |
              +------+------+
              |             |
         Writer A reads Writer B reads
           version=0      version=0
              |             |
        A wants PAID   B wants CANCELLED
              |             |
     UPDATE ... IF 0   UPDATE ... IF 0
              |             |
      A is applied     B is rejected because
      version: 0 → 1   current version=1
~~~

Semantically, Spring Data executes a condition equivalent to:

~~~sql
UPDATE order_state_by_id
SET status = ?, total_amount = ?,
    updated_at = ?, version = 1
WHERE tenant_id = ? AND order_id = ?
IF version = 0;
~~~

On the next successful write, version `1` is checked and incremented to `2`; the application **does not directly modify version** before calling `save` to bypass this mechanism.

### 6.1. Service Code: read → modify → save

~~~java
package example.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.dao.OptimisticLockingFailureException;

public class OrderStateService {
    private final OrderStateRepository repository;
    private final Clock clock;

    public OrderStateService(OrderStateRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public OrderState markPaid(UUID tenantId, UUID orderId) {
        OrderStateKey key = new OrderStateKey(tenantId, orderId);

        OrderState current = repository.findById(key)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        if (!"NEW".equals(current.getStatus())) {
            throw new IllegalStateException(
                    "Transition requires state NEW");
        }

        current.setStatus("PAID");
        current.setUpdatedAt(Instant.now(clock));

        // If another writer already changed the version,
        // Spring Data throws OptimisticLockingFailureException.
        return repository.save(current);
    }
}
~~~

This is a **synchronous repository** example; a `Clock` bean (e.g., `Clock.systemUTC()`) must be provided by the application. `IllegalArgumentException`/`IllegalStateException` are placeholders for domain errors; real APIs should map them to `404` or `409` per contract.

**Important note:** the `if ("NEW".equals(...))` check in the JVM is **not atomic** with the save operation. It is the **`IF version = ...` condition inside LWT** that detects if another writer modified the entity between those two steps. However, this works only if **every relevant write path obeys version updates** (see Section 10).

### 6.2. Spring Data Throws an Exception When Version Is Stale

~~~java
import org.springframework.dao.OptimisticLockingFailureException;

try {
    OrderState saved = repository.save(current);
    // Treat operation as succeeded only after save actually completes.
} catch (OptimisticLockingFailureException conflict) {
    // Another writer intervened, or entity was created/deleted unexpectedly.
    // Must reload state and decide per domain rules.
}
~~~

**Do not** write:

~~~java
// Wrong intent:
current.setVersion(current.getVersion() + 1);
repository.save(current);
~~~

`version` must remain **the read value**, not "the version the client guesses will come next." The framework uses it as the comparison condition against actual server data.

## 7. Deleting an Entity: Version-Aware Delete vs. Delete by ID

With a previously read `current` entity, Spring Data Cassandra has a single-entity delete path capable of applying optimistic locking:

~~~java
import org.springframework.data.cassandra.core.CassandraOperations;

OrderState current = repository.findById(key).orElseThrow();

// On Spring Data Cassandra APIs supporting single-entity versioned delete:
operations.delete(current);
~~~

Semantically, a conditional delete checks the current version before deleting:

~~~sql
DELETE FROM order_state_by_id
WHERE tenant_id = ? AND order_id = ?
IF version = ?;
~~~

If the version changed, the operation is not considered a successful delete and optimistic locking signals a conflict. This difference is noteworthy:

| API / Intent | Carries Previously Read Version? | Right Assumption |
|---|---|---|
| `operations.delete(entity)` with mapped `@Version` | **Yes** | Single-entity path can verify version |
| `repository.delete(entity)` | **Yes** | Verify version-aware behavior for your repository version |
| `repository.deleteById(key)` | **No** | Cannot infer an `IF version = ...` condition |
| `DELETE FROM ... WHERE key` via direct CQL | **No**, unless `IF` is added manually | Key-based delete; does not check version automatically |

If an API requires "delete **only if the data still matches the version the user saw**," use a framework-supported single-entity delete path or explicit CQL `DELETE ... IF version = ?`. Never call `deleteById` implicitly expecting Spring to remember the version of an object read in a prior request.

**Deleting a row** creates tombstones subject to Cassandra write-timestamp reconciliation rules. `@Version` determines **whether deletion is allowed**, not immediate physical reclamation of tombstones.

## 8. How Does LWT Work?

**Lightweight transactions** use a conditional consensus protocol (commonly **Paxos**) to verify a condition against current data before deciding whether to apply the mutation.

~~~mermaid
flowchart TD
    A[Client reads entity version=4] --> B[Modify values]
    B --> C[UPDATE ... IF version=4]
    C --> D{LWT checks current data}
    D -->|version=4| E[Applied=true, version=5]
    D -->|other version| F[Applied=false, update not written]
    E --> G[Return new entity]
    F --> H[Spring signals OptimisticLockingFailureException]
~~~

`IF` is not a Java `SELECT` followed by an independent `UPDATE`. It is processed inside Cassandra under a conditional protocol. That is why LWT prevents lost updates that `read → validate → unconditional UPDATE` cannot prevent.

### 8.1. Serial Consistency and Regular Consistency

In Java Driver/Cassandra, distinguish:

| Setting | Purpose |
|---|---|
| `LOCAL_SERIAL` or `SERIAL` | Serial consistency for the LWT/consensus phase |
| `LOCAL_QUORUM` and regular levels | Consistency for replica read/write operations |
| Request timeout | Client wait limit; does not make LWT faster |
| Retry/idempotency | Governs how the app handles errors and unknown outcomes |

Choices must align with **replication factor, datacenters, SLAs, and Cassandra version**. `LOCAL_QUORUM` **does not turn** an unconditional `UPDATE` into an LWT. Conversely, `@Version` does not let you skip key-path design.

### 8.2. LWT Is More Expensive Than Regular Writes

LWT needs additional communication rounds and condition checks, typically increasing latency/load compared to unconditional mutations. Implications:

- Avoid adding `@Version` to every entity out of habit, especially append-only event streams.
- On a very hot key, competing writers can elevate contention, retries, and p95/p99 latency.
- Do not treat LWT as a replacement for partitioning/indexing or as an unbounded distributed lock.
- Measure performance under representative data and concurrency; classify conflicts separately from infrastructure failures.

## 9. Documented Limitation: @Version Supports Single-Entity Operations Only

**Spring Data for Apache Cassandra — Optimistic Locking** documentation explicitly states: optimistic locking is supported **for single-entity operations only**; **batch operations are not supported**.

Therefore, distinguish three scenarios:

| Scenario | Entity Has @Version? | Expect Spring to Auto-Generate CAS Condition? |
|---|---|---|
| `repository.save(order)` | Yes | **Yes**, on supported single-entity paths |
| `cassandraTemplate.save(order)` | Yes | **Yes**, on supported single-entity paths |
| `operations.batchOps().update(orderA, orderB)` | Both do | **No**, batches do not support automatic optimistic locking |
| `CqlSession.execute("UPDATE ...")` | Java entity has annotation | **No**, the driver does not inspect entity metadata |
| Direct CQL `UPDATE ... IF version = ?` | Optional | **CQL conditional** because you wrote `IF`, not due to annotation |

All conclusions above apply to **Spring Data Cassandra's managed `@Version` mechanism**. Do not overgeneralize to "Cassandra has no conditional batches at all": CQL does support conditional batches within strict boundaries (see Section 12). The two mechanisms are different.

### 9.1. Why Cannot a Batch Be Treated Like Sequential save() Calls?

Suppose:

~~~java
OrderState a = repository.findById(keyA).orElseThrow();
OrderState b = repository.findById(keyB).orElseThrow();

a.setStatus("PAID");
b.setStatus("CANCELLED");

operations.batchOps()
        .update(a, b)
        .execute();
~~~

This uses `CassandraBatchOperations` on two entities. **It is not equivalent to**:

~~~java
// Two separate operations; each may be protected by Spring Data
// via @Version, yet provides NO atomicity between the two calls.
repository.save(a);
repository.save(b);
~~~

With a batch, never assume the framework generated `IF version = oldVersion` for each entity and incremented versions with the same semantics as single-entity `save`. Moreover, two sequential `save` calls **do not form a two-entity transaction**: if saving A succeeds and B conflicts, A has still changed.

**Recommendation:** keep single-entity optimistic locking paths for updates needing lost-update protection; if an invariant spans multiple records, redesign the invariant boundary, evaluate CQL conditional batch limits, or use workflows with idempotency/reconciliation.

## 10. A CQL Write Path Without IF Can Break @Version Assumptions

Consider an existing entity:

~~~text
key K: status=NEW, version=4
~~~

Service A reads the entity at `version=4`. Meanwhile, Service B sends direct CQL:

~~~sql
-- No version check and no version increment!
UPDATE order_state_by_id
SET status = 'PAID'
WHERE tenant_id = ? AND order_id = ?;
~~~

Now the stored state can be:

~~~text
key K: status=PAID, version=4
~~~

Service A still holds `version=4` and calls `repository.save(...)` with `status='CANCELLED'`. The `IF version = 4` condition **can still hold**, because B changed `status` without **changing `version`**.

This shows:

1. `@Version` is not a table-wide monitor over all mutations.
2. **Every writer** touching protected fields must follow the same version/CAS rule.
3. `@Query`, `CqlTemplate`, `CqlSession`, batches, migration jobs, and other services must all be audited.
4. If multiple writer styles are unavoidable, define a shared conditional write protocol and test for race conditions.

`UPDATE ... SET version = version + 1` is not a universal fix: Cassandra does not provide direct atomic increments on normal `bigint` columns like counters. For business versions, you need a computed next value and `IF version = ?`, or a supported Spring Data API.

## 11. Writing Manual Conditional CQL When Explicit Control Is Needed

A single-row CQL compare-and-set:

~~~sql
UPDATE order_state_by_id
SET status = ?,
    updated_at = ?,
    version = ?
WHERE tenant_id = ?
  AND order_id = ?
IF version = ?;
~~~

Inside a method, parameters mean:

~~~text
?0: new status
?1: new updated_at
?2: new version = expectedVersion + 1
?3: tenant_id
?4: order_id
?5: expectedVersion (the read value)
~~~

### 11.1. Using Java Driver and Reading [applied]

~~~java
package example.orders;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderVersionCasDao {
    private final CqlSession session;
    private final PreparedStatement update;

    public OrderVersionCasDao(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
                "UPDATE order_state_by_id " +
                "SET status = ?, updated_at = ?, version = ? " +
                "WHERE tenant_id = ? AND order_id = ? " +
                "IF version = ?");
    }

    public boolean changeStatus(
            UUID tenantId, UUID orderId, String status,
            Instant updatedAt, long expectedVersion) {

        long nextVersion = Math.addExact(expectedVersion, 1L);
        Row result = session.execute(update.bind(
                status, updatedAt, nextVersion,
                tenantId, orderId, expectedVersion)).one();

        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }

        return result.getBoolean("[applied]");
    }
}
~~~

**`[applied]=true`** means the condition held and the mutation applied; **`[applied]=false`** means it was not applied because the condition failed. If a timeout/exception occurs, the outcome is **unknown** — never treat it as `false`.

This DAO uses **explicit CAS**. Whether or not a Java entity has `@Version`, the driver does not manage domain conflicts or exceptions automatically. Callers must map `false` into a business conflict or reload state per policy.

### 11.2. Why Not Use SELECT Then UPDATE?

~~~java
// Flawed reasoning:
if (databaseVersion == expectedVersion) {
    unconditionalUpdate();
}
~~~

Between those two steps, another writer can modify the data. `IF version = ...` checks the condition on the server via LWT; that is the core difference between **true optimistic locking** and an in-JVM pre-write check.

### 11.3. CqlTemplate and CassandraTemplate

`CqlTemplate`/`CqlOperations` allow sending parameterized CQL; however, when you need to read `[applied]` and LWT result metadata precisely, use `CqlSession` or an appropriate result-extractor API:

~~~java
// Explicitly managed CQL; not auto-generated by @Version.
String conditionalCql =
        "UPDATE order_state_by_id " +
        "SET status = ?, version = ? " +
        "WHERE tenant_id = ? AND order_id = ? " +
        "IF version = ?";
~~~

`CassandraTemplate`/`CassandraOperations` fit when you want framework entity mapping and `@Version` semantics on **single-entity operations**. If you need a specialized CQL conditional query outside entity-save paths, check your current API version and never assume `@Version` attaches conditions to arbitrary statements.

## 12. CassandraBatchOperations: What Batches Are and Are Not

`CassandraOperations.batchOps()` creates a `CassandraBatchOperations` instance to group INSERT/UPDATE/DELETE operations. In modern Spring Data Cassandra versions:

~~~java
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.CassandraBatchOperations;

CassandraBatchOperations batch = operations.batchOps();

batch.update(entityA, entityB);
batch.execute();
~~~

`batchOps()` creates a **logged batch** by default; an overload accepting `BatchType` may be used where supported. A batch object **can be executed only once**. However, operating on **multiple entities** is not upgraded by Spring Data into "multiple `@Version` optimistic locks."

### 12.1. Distinguishing Regular BATCH and LWT

| Mechanism | Has `IF` Condition? | Core Guarantee / Limit |
|---|---|---|
| `repository.save(entity)` with `@Version` | Added by framework for one entity | CAS on that entity's version |
| `CassandraBatchOperations.update(entities)` | **Do not assume** added from `@Version` | Groups mutations; no automatic entity-level optimistic locking |
| CQL `BEGIN BATCH ... APPLY BATCH` without `IF` | No | Batches mutations; does not check current values |
| CQL conditional batch with valid `IF` | Possible | Only within backend-supported bounds, usually **one partition / one table** |
| Multiple individual `save(entity)` calls | Each entity can use CAS | Not atomic across multiple entities |

**Do not conclude a batch is a relational SQL ACID transaction.** For a logged batch spanning multiple partitions, the batchlog helps Cassandra replay/complete mutations, but **does not provide cross-partition isolation or an atomic snapshot** like a relational transaction. There can be a window where partial effects are visible before the rest. Coordinator and network costs can also rise.

### 12.2. Limits of Conditional CQL Batches

Cassandra supports **conditional batch** syntax, but batch LWTs are constrained by schema and version; typically conditional operations must target **the same table and partition**. Verify your exact cluster version's documentation before deploying.

Example table storing multiple rows in **the same partition**:

~~~sql
CREATE TABLE order_lines_by_order (
    tenant_id uuid,
    order_id uuid,
    line_id uuid,
    quantity int,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id), line_id)
);
~~~

A conditional batch across two rows **in the same partition** can be expressed conceptually in CQL:

~~~sql
-- Example requiring verification against your exact Cassandra version before use.
BEGIN BATCH
  UPDATE order_lines_by_order
  SET quantity = ?, version = ?
  WHERE tenant_id = ? AND order_id = ? AND line_id = ?
  IF version = ?;

  UPDATE order_lines_by_order
  SET quantity = ?, version = ?
  WHERE tenant_id = ? AND order_id = ? AND line_id = ?
  IF version = ?;
APPLY BATCH;
~~~

In this example, `tenant_id` and `order_id` in both mutations must **match**, while `line_id` identifies two distinct rows in the same partition. Read `[applied]` from the batch result and handle **rejecting the entire conditional batch** if any condition fails.

**Important:** writing manual conditional CQL batches like this **does not** make `CassandraBatchOperations.update(entityA, entityB)` understand `@Version`; it is an application-managed CAS protocol subject to server limits and LWT cost. Never use a conditional batch across two tables or two partitions expecting atomicity.

### 12.3. When Should You Avoid Batches?

- Grouping hundreds of mutations across many tenants/partitions merely to cut API call count.
- Trying to turn two read models `orders_by_id` and `orders_by_customer_month` into a general ACID transaction.
- Trying to protect multiple `@Version` entities simultaneously without real CQL conditions.
- Sending oversized batches that stress coordinators, batchlogs, retries, and p99 latency.
- Requiring read-before-write to enforce complex multi-partition logic.

In these cases, usually **redesign aggregate boundaries**, use independent idempotent writes with reconciliation, or evaluate advanced transactional capabilities supported by **your exact Cassandra version**; never assume Spring Data Cassandra `@Version` provides batch optimistic locking.

## 13. Two Projection Tables: Each @Version Protects Only Its Own Table's Entity

Suppose besides `order_state_by_id`, the system has a customer/month history read table:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    month_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

An order might have:

~~~text
order_state_by_id
    key = (tenant, order)
    version = 7, status = PAID

orders_by_customer_month
    key = (tenant, customer, month, createdAt, order)
    status = NEW
~~~

`OrderState`'s `@Version` **does not automatically update the projection table** when saving `order_state_by_id`. Nor does it verify that the history row holds the same version, because:

1. The two tables use **different primary keys**.
2. `@Version` guards one **entity row** of a single specific mapping.
3. Writing to two tables involves **two mutations**, each able to fail or lag independently.
4. A batch does not turn two updates into a multi-entity optimistic lock.

When cross-table consistency is a product requirement, design:

- A single source of truth / aggregate state guarded by version CAS.
- Events/outbox or a command log with **stable IDs** to propagate changes to projections.
- Idempotent upserts carrying **version/sequence** in the projection to block stale events from overwriting newer ones.
- Periodic reconciliation by partition/key and replay handling for partial failures.
- SLAs on projection lag and UI indicators for eventual consistency.

This is a **distributed systems design problem**, not solved by putting `@Version` on two entities and calling `batchOps()`.

## 14. @Version Does Not Automatically Protect PATCH, Derived Queries, or Raw CQL

Not every operation mentioning an entity goes through the optimistic locking lifecycle:

~~~java
// Entity-level API: has @Version on supported save paths.
repository.save(order);
~~~

Unlike:

~~~java
// A @Query running direct CQL: checking version is CQL's responsibility.
@Query("UPDATE order_state_by_id SET status = ?0 " +
       "WHERE tenant_id = ?1 AND order_id = ?2")
void updateStatusDirectly(
        String status, UUID tenantId, UUID orderId);
~~~

This `@Query` example shows **a repository method**; using `@Query` for DML requires verifying API and return types for your Spring Data Cassandra version, yet the main point holds: **if the CQL has no `IF version = ...` and does not update version**, `@Version` on the entity does not turn this statement into CAS.

Similarly:

- `CassandraTemplate` using `Query/Criteria` to build a key-based `UPDATE` may **not** use version unless it goes through a version-aware single-entity operation.
- `CqlTemplate` executing raw CQL strings is low-level and does **not** read `@Version` mappings to inject `IF`.
- `CqlSession` understands only statements and bind values, **not** Java annotations.
- Data migration jobs or consumers writing direct CQL must honor the data's version protocol if they must not break invariants.

**Verification rule:** inspect which CQL statement is actually sent at the bottom; never conclude optimistic locking is active merely from seeing `@Version` on a class.

## 15. Timeouts, Retries, and Unknown LWT Outcomes

An LWT may **have applied in Cassandra** while the client **received no response** due to timeout or connection drop. In this case:

~~~text
Client: UPDATE ... IF version=4
             |
             v
Cassandra: applied=true, version=5
             |
        Response lost
             |
Client: timeout
~~~

The client **must not** interpret a timeout as "definitely did not update." Retrying the same `IF version=4` condition can return `[applied]=false` because the first request already succeeded.

### 15.1. Outcome Classification and Actions

| Result | Meaning | Handling |
|---|---|---|
| `save` returns entity cleanly | Update confirmed by framework | Return new state |
| `OptimisticLockingFailureException` | Version/condition unmet | Reload and handle domain conflict |
| Driver/CQL `[applied]=false` | That specific LWT did not apply | Compare actual state; return conflict or idempotent success per contract |
| Timeout/transport exception | **Unclear** whether mutation applied | Look up by key/command ID; policy-driven retry |
| `InvalidQueryException` | Invalid CQL/schema/condition | Fix query or migration |
| Unavailable/overloaded | Infrastructure conditions unmet | Backoff/circuit-breaker; no spin retries |

### 15.2. Never Retry by Arbitrarily Bumping Version

A broken pattern:

~~~java
// DO NOT do this after a conflict:
order.setVersion(order.getVersion() + 1);
repository.save(order);
~~~

You just altered **`expectedVersion`** on an unverified assumption. If another writer changed business state or values, you can accidentally force a stale mutation past the check.

Instead, re-read the **current entity**, validate domain invariants, and decide whether to issue a **new command** with the new version. For commands needing idempotency across retries, carry a stable `commandId`; many workflows also require a dedicated deduplication table/record or event log.

### 15.3. HTTP APIs Should Separate 404, 409, and 503

- `404 Not Found`: row key does not exist per contract and access checks.
- `409 Conflict`: state/version changed so the command cannot apply as requested.
- `503 Service Unavailable` or appropriate infrastructure code: Cassandra temporarily unavailable; never claim with certainty that the mutation did not occur.

Never return "updated successfully" simply because a request was sent without confirming the outcome. Conversely, never equate every timeout with a version conflict.

## 16. Cost and Operational Capacity

When evaluating `@Version`, measure:

| Metric | Why It Matters |
|---|---|
| LWT p50/p95/p99 latency | Consensus can increase processing time |
| `OptimisticLockingFailureException` conflict rate | Reveals business contention or clients holding stale versions |
| LWT timeouts / unavailable errors | Separates infrastructure errors from valid conflicts |
| Mutations/sec on a single partition | Hot keys amplify contention |
| Retry rate and backoff | Prevents retry storms when the cluster is busy |
| Replication factor / DC | Determines available consistency/serial consistency |
| Projection lag and partial write failures | `@Version` does not guard other read tables |
| Tombstones / TTL | Deletes and data expiration incur read/compaction costs |

No single timeout or serial consistency setting fits "every cluster." Choose based on data distribution, SLAs, replication, traffic, and your Apache Cassandra version.

`@Version` does not replace the **partition key**. With key `(tenant_id, order_id)`, each update targets one partition; to list orders by `status` or customer/month, build dedicated access paths/projection tables rather than expecting LWT to filter.

## 17. Integration Test: Two Entity Copies Contending

A unit test mocking a repository only verifies that code called `save`; it **does not prove** Spring generated `IF version = ...`, CQL executed properly, or Cassandra rejected stale updates. Run a real Cassandra test in CI/Testcontainers or an isolated test cluster.

### 17.1. Testing insert → update → stale save

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

@SpringBootTest
class OrderStateOptimisticLockingIntegrationTest {

    @Autowired OrderStateRepository repository;

    @Test
    void staleWriterCannotOverwriteNewerVersion() {
        OrderStateKey key = new OrderStateKey(
                UUID.randomUUID(), UUID.randomUUID());

        OrderState created = repository.save(new OrderState(
                key, "NEW",
                new BigDecimal("100.00"),
                Instant.parse("2026-11-25T09:00:00Z")));

        assertEquals(0L, created.getVersion());

        OrderState writerA = repository.findById(key).orElseThrow();
        OrderState writerB = repository.findById(key).orElseThrow();

        assertEquals(0L, writerA.getVersion());
        assertEquals(0L, writerB.getVersion());

        writerA.setStatus("PAID");
        writerA.setUpdatedAt(
                Instant.parse("2026-11-25T09:01:00Z"));
        OrderState savedA = repository.save(writerA);
        assertEquals(1L, savedA.getVersion());

        writerB.setStatus("CANCELLED");
        assertThrows(
                OptimisticLockingFailureException.class,
                () -> repository.save(writerB));

        OrderState persisted = repository.findById(key).orElseThrow();
        assertEquals("PAID", persisted.getStatus());
        assertEquals(1L, persisted.getVersion());
    }
}
~~~

**Run prerequisites:** `order_state_by_id` schema already created, cluster/test keyspace configured, and Spring Boot Test dependencies available. This code is an example for adding to a project and **has not been executed in STEP 4**.

`UUID.randomUUID()` in fixtures isolates each test run; real business commands must use stable IDs across retries. Never test races/deletes against production data.

### 17.2. Testing Duplicate-Key Insert

~~~java
@Test
void newVersionedEntityDoesNotSilentlyUpsertExistingRow() {
    OrderStateKey key = new OrderStateKey(
            UUID.randomUUID(), UUID.randomUUID());

    OrderState first = new OrderState(
            key, "NEW", new BigDecimal("100.00"),
            Instant.parse("2026-11-25T09:00:00Z"));
    repository.save(first);

    // Another NEW entity with the same primary key; version is still null.
    OrderState second = new OrderState(
            key, "PAID", new BigDecimal("100.00"),
            Instant.parse("2026-11-25T09:01:00Z"));

    assertThrows(OptimisticLockingFailureException.class,
            () -> repository.save(second));
}
~~~

This is an **additional method inside the integration test class above**. It verifies `IF NOT EXISTS` on the `@Version` insert path. Do not infer that regular Cassandra `INSERT` has uniqueness checks: the difference occurs because Spring Data chooses LWT for versioned entity operations.

### 17.3. Mandatory Test for Batches

Because documentation confirms batches **are not automatically protected by `@Version`**, do not merely test that a batch "runs without error." Write a test verifying your system's assumptions:

1. Create two versioned records via `repository.save`.
2. Read entities A/B, then have another writer update one via a valid `save` path.
3. Execute a batch on the stale A/B copies **only in a test environment**.
4. Observe the actual CQL sent and the post-batch version/data.
5. Verify the application **does not rely on** the batch throwing `OptimisticLockingFailureException` for each stale entity.
6. If conditions across multiple records in the same partition are required, test conditional CQL batches **separately** per server rules; never infer from `@Version`.

There is no valid "test" that pretends `batchOps().update()` is an alias for two `repository.save()` calls. The two code paths have different contracts.

### 17.4. Additional Concurrency Scenarios to Test

| Test | Expectation |
|---|---|
| Two writers at version 0 | Only one writer can transition version 0 → 1 |
| Writer holding stale version long-term | Save fails; service handles conflict |
| Delete with stale version | Does not delete after entity changed via versioned delete path |
| Delete by ID | Does not automatically enforce version check |
| Raw CQL UPDATE without incrementing version | Exposes risk of breaking `@Version` invariant |
| LWT retry after simulated timeout | Handles unknown outcome without arbitrarily bumping version |
| Two access tables | Detects projection lag / partial writes |
| Batch with stale entities | Does not rely on automatic optimistic locking |
| Conditional batch in same partition | Checks `[applied]` and server constraints |
| Hot partition / many writers | Measures conflicts, p99, timeouts, and retry amplification |

## 18. Approaches When Multiple Entities Must Change

Systems do not always need "one transaction containing every entity." Identify the **business invariant** first:

### 18.1. One Aggregate Root as Source of Truth

If the primary order state only needs decisions anchored on one `order_state_by_id` row:

1. Use `@Version`/LWT to protect **one source-of-truth row**.
2. After a successful write, emit a command/event with a stable ID and version.
3. Update other projections asynchronously with idempotency and sequence checks.
4. Reconcile as needed, tracking projection lag metrics.

This is usually easier to reason about than trying to "lock" rows across multiple tables in different partitions simultaneously.

### 18.2. Application-Driven Conditional Batch

If the invariant genuinely spans multiple rows **in the same table and partition**, investigate conditional CQL batches supported by **your exact Cassandra version**. When doing so:

- Write explicit `IF` clauses for the required conditions.
- Ensure all mutations stay within valid bounds.
- Read and handle `[applied]`.
- Measure LWT cost and contention risk.
- Never use `CassandraBatchOperations` as a covert way to enable `@Version`.

### 18.3. Multi-Partition or Multi-System Transactions

If you must update multiple partitions/tables under strict constraints, evaluate transactional features **actually provided by your backend version**, or a workflow/saga pattern with compensation and idempotency. Newer Cassandra releases offer advanced transactional directions, yet **you must not infer from that that Spring Data `@Version` supports batch optimistic locking**.

For high-correctness write paths, separate command validation, conditional writes on the aggregate, and individually monitored/reconciled read-model updates.

## 19. Common Errors and How to Isolate Them

| Symptom or Misconception | Cause | Resolution |
|---|---|---|
| `save` throws `OptimisticLockingFailureException` | Version changed / conditional insert failed | Re-read entity; handle domain conflict properly |
| `save` on `version=null` entity fails to update existing row | Spring treats it as new and uses `IF NOT EXISTS` | Use loaded entity/version or dedicated CAS |
| Using `long version` leads to confusing new-state behavior | Primitive 0 has distinct state-detection semantics | Use nullable `Long`; test lifecycle |
| Raw CQL update overwrites values unknown to `@Version` | No version increment, no `IF version` | Align write protocol across all writers |
| Batch `update(a,b)` does not report stale update as expected | `@Version` does not support batches | Do not rely on annotation; pick proper multi-record pattern |
| Two separate `save`s: A succeeds, B conflicts | No transaction across two calls | Design compensation / idempotent projections |
| `deleteById` deletes even though entity changed | Delete path lacks expected version | Use version-aware delete or CQL `IF` |
| LWT times out after Cassandra may have written | Outcome unknown | Reconcile by key/commandId; bounded retries |
| Conflict rate rises sharply | Many writers contending on one partition/entity | Reduce contention; sequence commands per aggregate |
| p99 spikes after adding `@Version` | LWT consensus adds round trips | Benchmark and guard only essential invariants |
| Using `WRITETIME` instead of version | LWW metadata is not business CAS | Keep `version` column and proper conditions |
| Querying wrong key while using `@Version` | Optimistic locking does not create indexes | Fix partition key/read model rather than raising timeouts |

Do not log sensitive payloads merely to inspect `IF version`. In test/staging environments, use controlled request trackers/driver metrics to observe CQL and `[applied]`, protecting bind values and tenant IDs.

## 20. Practice Exercises

A logistics system manages package states:

~~~sql
CREATE TABLE package_state_by_id (
    tenant_id uuid,
    package_id uuid,
    state text,
    last_scanned_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, package_id))
);
~~~

Requirements:

~~~text
GET   /tenants/{tenantId}/packages/{packageId}
PATCH /tenants/{tenantId}/packages/{packageId}/state

States: CREATED → AT_HUB → IN_TRANSIT → DELIVERED.
Prevent a stale command from rolling state backward.
~~~

### Exercise A — Entity and Repository

Create `PackageKey` with two partitioned fields at ordinals 0 and 1. Create `PackageState` containing:

~~~java
@Version
@Column("version")
private Long version;
~~~

Create `CassandraRepository<PackageState, PackageKey>`. Write a service that reads by key, validates the state transition, and calls `repository.save(entity)`; trace the scenario where two writers both hold `version=2`.

### Exercise B — Equivalent Conditional CQL Statement

~~~sql
UPDATE package_state_by_id
SET state = ?, last_scanned_at = ?, version = ?
WHERE tenant_id = ? AND package_id = ?
IF version = ?;
~~~

Suppose the current version is 2:

- If `[applied]=true`, the new version becomes 3 per your protocol.
- If `[applied]=false`, do not treat the mutation as written; inspect actual state/version to decide.
- If timed out, **do not** infer false: check whether the request may have applied.

### Exercise C — Batch Limitations

Suppose you must update `package_state_by_id` and a `scans_by_package_day` table with partition key `(tenant_id, package_id, scan_day)`. Answer:

1. Do the two tables share the same partition key?
2. Does `@Version` on the state entity protect the scan row?
3. Does `batchOps().update(packageState).insert(scan)` automatically check versions on both?
4. If the first mutation succeeds while the scan record is not yet visible, what contract should the user receive?
5. Propose an appropriate command ID, event log/projection, retry, and reconciliation design.

### Exercise D — Choosing Strategy by Scope

| Problem | Recommended Strategy |
|---|---|
| One state entity edited by two writers | `@Version` on single-entity operation |
| Create new without duplicating primary key | `INSERT IF NOT EXISTS` (generated by Spring for new versioned entity) |
| Update one row via driver outside Spring | CQL `IF version = ?` with controlled version increment |
| Two rows in same table/partition needing one condition | Evaluate server's conditional CQL batch |
| Two tables in different partitions needing business consistency | Aggregate/source of truth + idempotent projections/reconciliation |
| Chronological scan list for a package | Read model with proper partition/clustering keys, not `@Version` |

### Self-Check Questions

1. Which package holds Spring Data Cassandra's `@Version`?
2. Why choose nullable `Long` over `long` in the examples?
3. For a new entity with null version, which CQL condition does Spring Data use?
4. Writers A and B both read version 0; why can't both write successfully via a version-aware save path?
5. When version mismatches, which exception does Spring throw?
6. Does `repository.deleteById(key)` automatically know the version the client saw?
7. Does `CassandraBatchOperations.update(a,b)` automatically run two `@Version` CAS checks?
8. Does Cassandra support **conditional CQL batches** in valid cases?
9. What risk does a raw CQL UPDATE changing status without incrementing version introduce?
10. Does an LWT timeout prove `[applied]=false`?
11. Why does `LOCAL_QUORUM` not replace `IF version = ?`?
12. Why do two projection tables both having versions still not create a multi-table transaction?

**Suggested answers:** (1) `org.springframework.data.annotation.Version`; (2) null identifies new entities; (3) `IF NOT EXISTS`; (4) only the mutation whose current version matches `IF` applies; (5) `OptimisticLockingFailureException`; (6) no; (7) no; (8) yes, with strict constraints on same table/partition and server version; (9) a writer holding the old version can still overwrite; (10) no; (11) replica consistency differs from business CAS; (12) each entity/table is a separate write path, not automatically synchronized atomically.

## 21. Pre-Deployment Checklist

- [ ] Identify the exact invariant to protect: lost updates on **a single entity**, not all system data.
- [ ] Table has a **complete primary key** and a `version bigint` column matching the mapping.
- [ ] Import `org.springframework.data.annotation.Version` correctly; do not confuse with JPA.
- [ ] Use nullable `Long`, or thoroughly verify new-entity detection semantics for your chosen type.
- [ ] New entities have null version; never pre-increment version before saving.
- [ ] Verify single-entity inserts use `IF NOT EXISTS` and updates use `IF version`.
- [ ] Use version-aware delete only when version checking is needed; do not confuse with `deleteById`.
- [ ] Catch and handle `OptimisticLockingFailureException` as a domain conflict; never retry blindly.
- [ ] Distinguish LWT conflicts from timeouts, unavailable errors, schema errors, and connection errors.
- [ ] Every writer using `CqlTemplate`/`CqlSession`/`@Query`/batches respects the version protocol if modifying shared data.
- [ ] Do **not** assume `@Version` works automatically inside `CassandraBatchOperations`.
- [ ] Never use multi-partition CQL `BATCH` as a global SQL transaction.
- [ ] If using conditional CQL batches, verify **same partition/table** constraints for your server version.
- [ ] Have idempotency, outbox/event, and reconciliation strategies when updating multiple projection tables.
- [ ] Test two writers, duplicate inserts, stale updates/deletes, and version-bypassing write paths.
- [ ] Evaluate LWT contention, p95/p99, consistency/serial consistency, retries, and load.
- [ ] Never use `@Version` to substitute for query-driven design, paging, partitioning, or indexing.
- [ ] Article is at the Markdown drafting stage; a dedicated technical/QA review pass will run before publication.

## References

- [Spring Data Cassandra — Persisting Entities: Optimistic Locking](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Repository Core Concepts and Entity State Detection](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html).
- [Spring Data Cassandra — Object Mapping and @Version](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html).
- [Spring Data Cassandra — CassandraBatchOperations Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraBatchOperations.html).
- [Spring Data Cassandra — CassandraOperations Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/CassandraOperations.html).
- [Apache Cassandra — CQL Data Manipulation, BATCH and IF](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra Java Driver 4 — Query Idempotence](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/idempotence/).
