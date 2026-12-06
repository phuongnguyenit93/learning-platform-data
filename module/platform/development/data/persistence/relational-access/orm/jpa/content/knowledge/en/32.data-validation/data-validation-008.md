# Ensuring Correctness When Data Is Updated Outside JPA

A system using JPA does not necessarily have `EntityManager.persist()`, dirty checking, and `EntityManager.remove()` as its only database write paths. Data can also be modified by **JPQL bulk UPDATE/DELETE, CriteriaUpdate/CriteriaDelete, native SQL, JDBC, batch jobs, ETL, database triggers, stored procedures, data migrations, admin tools, or another service**.

Those updates may succeed at the SQL level while causing a JPA application to misbehave:

- Managed entities retain stale state.
- Second-level cache or query cache returns results from before a batch update.
- External SQL does not increment the `@Version` column, causing optimistic locking to miss a modification.
- `@PreUpdate`, `@PostUpdate`, and Bean Validation do not run per entity.
- SQL bypasses tenant/authorization checks, business state rules, or audit metadata.
- A trigger modifies a value in the DB, but the Java object is not synchronized.
- A migration produces data that no longer matches enums, constraints, or mappings.
- An event is emitted before commit or is never emitted even though a business transition occurred.

The lesson **"Ensuring Correctness When Data Is Updated Outside JPA"** belongs to the **Data Validation** chapter of the **Data Persistence Relational Access ORM JPA** module. The goal is to establish a **shared *correctness contract* across every writer**, rather than just sprinkling a few `refresh()` calls and hoping JPA handles everything automatically.

> **Principle:** JPA entity annotations are not a barrier enforced on every SQL statement permitted to write to the database. Invariants that must hold regardless of writer must be protected by database constraints, transaction/atomic concurrency protocols, authorization controls, and synchronization/reconciliation mechanisms.

---

## 1. Distinguishing "Outside JPA" from "Outside the Persistence Context"

Two situations are commonly lumped together under "updating outside JPA."

**Direct DML updates inside the JPA application itself:**

- `em.createQuery("update ...").executeUpdate()`.
- `CriteriaUpdate` / `CriteriaDelete`.
- `em.createNativeQuery("update ...")`.
- Spring Data `@Modifying` JPQL.
- Hibernate-specific bulk SQL.

These operations still run through part of the JPA/provider API, yet they **do not pass through each managed entity's lifecycle**.

**Updates from another system or tool:**

- `JdbcTemplate`, standalone JDBC driver.
- Scheduled ETL/batch jobs.
- Flyway/Liquibase data migrations.
- Database triggers or stored procedures.
- Another service.
- Import scripts, DBA console.

Another service might itself use JPA managed entities and `@Version` properly. Therefore the critical question is not "is it outside this JVM?", but rather **which mechanism does the writer execute and does it obey the same data contract?**

## 2. Correctness Means More Than a Successful UPDATE

| Aspect | Question |
|---|---|
| Schema | Are NOT NULL, UNIQUE, FOREIGN KEY, and CHECK satisfied? |
| Domain | Are state machine, stock, price, quota, and permissions valid? |
| Concurrent writes | Are there lost updates, phantoms, write skew, or duplicate operations? |
| Version | Is the version column incremented/checked consistently across every writer? |
| JPA state | Are managed entities stale? |
| Cache | Are L2/query/Redis caches stale? |
| Audit | Who changed it, why, and when did it commit? |
| Integration | Are events published after commit, with retries and idempotency? |
| Operations | Can drifted data be detected and repaired? |

SQL can update successfully even when domain state is invalid. Having `PAID` in the enum does not prove a transition `CANCELLED → PAID` is legal.

## 3. Multi-Writer Architecture

```mermaid
flowchart TD
    A[JPA managed entity] --> DB[(Database)]
    B[JPQL bulk / CriteriaUpdate / Native SQL] --> DB
    C[JDBC / Batch / ETL / Migration] --> DB
    D[Triggers / Stored procedures] --> DB
    E[Other service] --> DB
    DB --> F[JPA Persistence Context / L1]
    DB --> G[Shared entity cache / L2]
    DB --> H[Query cache / Redis / Read replica]
    DB --> I[Audit / CDC / Outbox / Search]
```

The database is the authoritative source for writes, but in-memory/cached copies are not automatically updated by every external actor.

To guarantee correctness, you must design both the **write protocol** and the **read/refresh/invalidation protocol**.

---

## 4. Example Model: Order and Product

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(length = 500)
    private String note;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(nullable = false)
    private Long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public String getNote() { return note; }
    public Long getVersion() { return version; }

    public void changeNote(String value, Instant now) {
        note = value;
        updatedAt = now;
    }

    public void markPaid(Instant now) {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders may become PAID"
            );
        }
        status = OrderStatus.PAID;
        updatedAt = now;
    }
}
```

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Product:

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private int stock;

    @Version
    private Long version;

    protected Product() {}

    public int getStock() { return stock; }
    public Long getVersion() { return version; }

    public void reserve(int quantity) {
        if (quantity <= 0 || quantity > stock) {
            throw new IllegalArgumentException(
                "Invalid reservation quantity"
            );
        }
        stock -= quantity;
    }
}
```

`quantity <= stock` in Java is helpful domain validation, but **does not prevent concurrent over-reservation by itself**. If two transactions both observe the old stock, you need locking/optimistic versioning/atomic SQL or an equivalent strategy.

## 5. Schema Constraints as the Final Defense

Illustrative DDL:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL,
    note VARCHAR(500),
    updated_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_order_status
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(60) NOT NULL,
    stock INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_stock CHECK (stock >= 0)
);
```

When a JDBC writer runs directly, constraints that **actually exist in the DB, are enabled, and are supported by the DBMS** continue protecting the data.

Conversely, merely seeing `@Column(nullable=false)` in code **does not prove the production schema has NOT NULL**. Migrations and schema validation must confirm physical structure.

## 6. A Failure Scenario

Initial state:

```text
Order#100
  tenant="acme"
  note="Morning delivery"
  version=7
```

JPA transaction A reads the entity at version 7.

Batch B runs:

```sql
UPDATE purchase_orders
SET note = 'Deliver after 15:00'
WHERE id = 100;
```

B commits.

Possible consequences:

- Entity A still holds `note="Morning delivery"`.
- Version in the database is still 7.
- A can overwrite B without triggering an optimistic conflict.
- `updated_at` did not change.
- JPA `@PreUpdate` was not invoked.
- Shared cache may still hold the old copy.

Each layer of the problem requires its own solution; no single `refresh()` call fixes all of them.

---

## 7. Persistence Context and First-Level Cache

The persistence context is the set of managed entities tied to an EntityManager and unit of work.

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);
```

Calling `find()` again with the same ID inside the same persistence context typically returns the exact same managed instance, thanks to the identity map.

```java
PurchaseOrder again =
    em.find(PurchaseOrder.class, 100L);

// Typically:
assert order == again;
```

This is proper JPA behavior for identity consistency. However, if an external transaction updates the database, the old Java object **does not automatically refresh its fields**.

## 8. Calling find() Again Is Not refresh()

Example:

```java
PurchaseOrder a =
    em.find(PurchaseOrder.class, 100L);

// Another transaction updates note and commits.

PurchaseOrder b =
    em.find(PurchaseOrder.class, 100L);
```

Within the same persistence context, `a` and `b` can still be the exact same object holding the stale state.

If business logic needs a fresh read, consider:

- `em.refresh(a)`.
- Ending the unit of work and using a new EntityManager/transaction.
- `em.clear()` followed by `find()`, after handling pending changes.
- Checking shared cache and transaction isolation.

**Repeated `find()` does not guarantee querying the DB again.**

## 9. When Is em.refresh() Useful?

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

// A stored procedure or JDBC writer has committed.
em.refresh(order);
```

`refresh()` reloads managed state according to JPA semantics.

Useful when:

- A trigger updates a DB-generated column.
- A procedure modifies an already-loaded row.
- An integration test needs to compare persisted values.
- An external writer has committed and the current transaction can see it.

However, refresh **does not bypass transaction isolation**. If B has not committed or A holds an older snapshot under REPEATABLE READ, the outcome depends on DBMS/transaction semantics.

## 10. refresh() Can Discard Pending Changes

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

order.changeNote("Unflushed draft", now);

em.refresh(order); // Can overwrite the draft with DB state.
```

Before refreshing, know:

- Are there unflushed local modifications?
- Do you intentionally want to discard those modifications?
- Should you roll back and reload from scratch?
- If flushing first, could that cause a stale overwrite or conflict?
- Will the cache/transaction snapshot provide the desired value?

**Refresh is not a "harmless" operation to call indiscriminately.**

## 11. em.clear() and Side Effects

```java
em.clear();
```

Clear detaches **all** managed entities from the persistence context. It does not automatically flush pending changes.

After clear:

```java
PurchaseOrder fresh =
    em.find(PurchaseOrder.class, 100L);
```

can reload the entity, but:

- Unflushed changes prior to clear may be lost.
- Existing Java references still hold detached objects.
- L2/query caches can still be stale.
- Transaction isolation still applies.

Do not use `clear()` as a substitute for deliberate transaction design.

## 12. flush() Before Bulk/Clear

A common pattern:

```java
em.flush();

int affected = em.createQuery(
    """
    update PurchaseOrder o
       set o.note = :note
     where o.id = :id
    """
)
.setParameter("note", "Batch")
.setParameter("id", 100L)
.executeUpdate();

em.clear();
```

Intent:

1. Flush managed pending changes before bulk DML.
2. Execute the direct UPDATE.
3. Clear potentially stale entities.

However, flush synchronizes **all eligible pending managed changes**, not just Order. It can trigger SQL/exceptions at unexpected times. For large bulk jobs, using a **separate transaction/persistence context** is usually clearer.

## 13. em.detach() Differs from clear()

```java
em.detach(order);
```

Detaches one entity (and cascade-detached associations if mapped), not the entire context.

It does not automatically refresh the old object. A detached entity still holds its previous values.

If a client holds a detached snapshot for a long time, use optimistic preconditions (version/ETag) on write instead of trusting the snapshot as current state.

## 14. Refreshing the Root Does Not Mean Refreshing the Graph

An Order may reference Customer, OrderLines, and Promotions.

`em.refresh(order)` does not mean every related entity at every depth is automatically reloaded. Consider:

- Cascade refresh mappings.
- Already-initialized collections.
- Managed child instances.
- Second-level collection cache.
- Query cache.
- Provider-specific fetch plan.

If external SQL alters the whole aggregate, **ending the persistence context and loading a fresh aggregate** is often safer than manually refreshing individual nodes.

---

## 15. Bulk JPQL UPDATE Bypasses Per-Entity Lifecycle

```java
int affected = em.createQuery(
    """
    update PurchaseOrder o
       set o.note = :note
     where o.status = :status
    """
)
.setParameter("note", "Batch changed")
.setParameter("status", OrderStatus.NEW)
.executeUpdate();
```

Bulk UPDATE does not run dirty checking per entity.

Consequences:

- Does not automatically invoke `@PreUpdate`/`@PostUpdate` per entity.
- Does not invoke domain methods.
- Does not automatically increment `@Version` via managed lifecycle.
- Does not automatically synchronize already-loaded managed instances.
- Does not run per-entity Bean Validation as a managed update does.
- Does not update audit metadata beyond the columns set by SQL.

Do not treat bulk DML as equivalent to looping over `repository.save(entity)`.

## 16. CriteriaUpdate Is Also Bulk DML

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o =
    update.from(PurchaseOrder.class);

update.set(o.get("note"), "Batch");
update.where(cb.equal(o.get("status"), OrderStatus.NEW));

int affected = em.createQuery(update).executeUpdate();
```

Using Criteria API can make query construction more type-safe, yet **does not turn direct UPDATE into a managed entity lifecycle**.

## 17. Native SQL Run Through EntityManager Still Bypasses Callbacks

```java
int affected = em.createNativeQuery(
    """
    update purchase_orders
       set note = :note
     where id = :id
    """
)
.setParameter("note", "Native change")
.setParameter("id", 100L)
.executeUpdate();
```

This passes through EntityManager, yet is native SQL:

- Does not invoke `order.changeNote()`.
- Does not trigger entity callbacks.
- Does not automatically bump JPA version.
- Does not automatically refresh managed entities.
- May rely on database-specific syntax/driver semantics.

Therefore direct SQL still requires an explicit write protocol.

## 18. Spring Data @Modifying Does Not Fix Everything Automatically

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    update PurchaseOrder o
       set o.note = :note
     where o.id = :id
    """)
int changeNote(
    @Param("id") Long id,
    @Param("note") String note
);
```

These two options help flush/clear the persistence context around the query, yet they do not:

- Add a `WHERE version` predicate.
- Increment `@Version`.
- Run per-entity callbacks / Bean Validation.
- Enforce tenant security.
- Publish domain events.
- Invalidate all shared/application caches.

Understand that `clearAutomatically` can drop unflushed state if flushing is not handled properly.

---

## 19. @Version and Lost Updates

Managed JPA entity:

```java
@Version
private Long version;
```

The provider may emit SQL along these lines:

```sql
UPDATE purchase_orders
SET note = :note, version = 8
WHERE id = 100 AND version = 7;
```

If another writer has changed version 7 → 8, the UPDATE matches zero rows and the provider detects an optimistic conflict.

**Yet if an external writer alters state while leaving version at 7, JPA gets no signal of the revision change.**

## 20. Scenario Where Version Does Not Increment

```text
Initial: note="Old", version=7

JPA A: loads note="Old", version=7
JDBC B: UPDATE note="Batch" WHERE id=100; COMMIT
        version remains 7

JPA A: changeNote("User")
        UPDATE WHERE id=100 AND version=7 -> succeeds
```

A can overwrite B's change without raising an optimistic conflict. Some providers issue multi-column UPDATEs, increasing the risk of overwriting other fields too.

**`@Version` protects properly only when every writer of versioned state obeys the version protocol.**

## 21. External SQL Must Increment Version Atomically

With a numeric Long version:

```sql
UPDATE purchase_orders
SET note = :new_note,
    updated_at = :now,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id;
```

Characteristics:

- State and version are changed in the **same SQL UPDATE**.
- No need to SELECT the old version and increment in Java when the external writer is permitted an unconditional update by policy.
- Tenant predicate protects data scope.
- Audit timestamp is updated consistently.
- Managed JPA instances holding an older version will be caught when attempting to write, provided optimistic version checking is enforced properly.

If the update has a precondition tied to a prior snapshot, add CAS.

## 22. Compare-and-Set with expectedVersion

```sql
UPDATE purchase_orders
SET note = :new_note,
    updated_at = :now,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
```

Outcomes:

- One row matched: concurrency precondition satisfied.
- Zero rows matched: ID may not exist, wrong tenant, stale version, or another predicate failed.
- Multiple rows matched: abnormal if ID is PK.

An API should not blindly return "stale" whenever affected rows=0, as doing so can leak whether a resource belongs to another tenant.

With numeric versions, incrementing directly inside UPDATE avoids two independent writers reading and computing the next version with a race.

## 23. CAS for Domain Transitions

A business rule permitting only `NEW → PAID`:

```sql
UPDATE purchase_orders
SET status = 'PAID',
    updated_at = :now,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND status = 'NEW'
  AND version = :expected_version;
```

Now SQL simultaneously protects:

- Resource identity/tenant.
- Prior status.
- Expected revision.

If 0 rows match, the service must classify according to policy: not found, not authorized, invalid status, or stale version.

This expresses the precondition in SQL; it does not by itself verify every other complex payment condition.

## 24. Two Transactions with the Same expectedVersion

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant DB as Database
    A->>DB: UPDATE WHERE version=7
    DB-->>A: success; version=8
    B->>DB: UPDATE WHERE version=7
    DB-->>B: no matching version
    Note over B: Stale write / conflict handling
```

Under contention, real transaction/locking semantics may make B wait for A to commit before the condition is re-evaluated.

Do not blindly retry by bumping `expectedVersion` to 8 and overwriting with the old payload unless domain policy permits reapplying/merging.

## 25. Do Not Modify JPA @Version via Setter

Wrong:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, id);

order.setVersion(order.getVersion() + 1);
```

Managed entity versions are owned by the provider. Application code should not increment `@Version` manually.

**Clear distinction:**

- Managed entity write: provider manages version.
- Bulk/native/JDBC write: SQL obeys the version/compare-and-set convention.

## 26. Timestamp Versions Do Not Increment by +1

If an entity uses a temporal version:

```java
@Version
private Instant revisionInstant;
```

you cannot copy the numeric formula:

```sql
SET revision_instant = revision_instant + 1
```

Portable temporal version types vary across JPA/Jakarta Persistence versions—for example, Jakarta Persistence 3.2 added `Instant` and `LocalDateTime`.

Across multiple writers, timestamp generation and comparison require aligned precision between provider, JDBC driver, and DB. Timestamp rounding can cause revision collisions.

For that reason, `Long` is usually easier to define a CAS protocol around in polyglot systems.

## 27. Triggers and Providers Should Not Both Increment Version

A trigger:

```text
BEFORE UPDATE purchase_orders:
    NEW.version = OLD.version + 1
```

can clash with an ORM that already sets the new version in UPDATE. Depending on the trigger, version may increment twice or Java state may diverge from the DB.

Choose one primary generation mechanism:

- Provider-managed version for JPA, while external writers increment per protocol.
- Or DB-managed/generated version properly configured and synchronized with the provider.

If using DB-generated version, verify generated-value mapping, flush/refresh, and native/bulk statements. Never add a trigger and assume JPA automatically understands it.

## 28. Version Does Not Protect Every Invariant

An Order version does not prevent two Orders from selling the same `Product.stock`.

Nor does version replace:

- UNIQUE idempotency keys for Payment.
- FKs for child references.
- CHECK nonnegative stock.
- Atomic increment/decrement.
- Predicate/range protection against phantoms.
- Distributed transactions/outbox.

Concurrency for each shared resource must be evaluated against the **actual rows and invariants**.

---

## 29. Bean Validation and SQL Have Different Scopes

Entity:

```java
@NotNull
@Size(max = 500)
private String note;
```

can be checked via Jakarta Bean Validation integration during appropriate JPA managed lifecycles.

Yet JDBC:

```sql
UPDATE purchase_orders
SET note = NULL
WHERE id = 100;
```

does not run Java Bean Validation. If the database column allows NULL, the SQL can succeed.

Therefore:

- Use Java validation for API feedback and domain state.
- Use DB NOT NULL/CHECK/UNIQUE/FK to protect across all SQL writers.
- Never infer correctness solely from annotations without knowing the production schema.

## 30. @Column(nullable=false) Does Not Automatically Fix Production Schema

```java
@Column(nullable = false)
private String note;
```

is mapping/DDL metadata. It does not prove the live database already has:

```sql
note VARCHAR(500) NOT NULL
```

If an older migration left the schema nullable, external SQL can insert NULL. Verify the physical schema and use controlled migrations.

## 31. Validation Layers Must Cooperate

| Layer | Excels at | Limitation |
|---|---|---|
| DTO/Bean Validation | Input syntax, required fields, client messages | JDBC/batch do not call this API |
| Domain methods | State transitions, business invariants | External SQL can bypass |
| DB constraints | NOT NULL, CHECK, UNIQUE, FK | Cannot express every workflow |
| Atomic SQL/locking | Races and shared counters | Predicates must be designed carefully |
| Reconciliation | Detecting drift after it happens | Does not block invalid writes at write time |

An invariant like "no writer may ever leave negative stock" should have a CHECK or equivalent DB mechanism alongside domain validation.

## 32. CHECK Protects Values, Not Automatically Transitions

```sql
CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
```

prevents `UNKNOWN`, but does not by itself prevent:

```text
CANCELLED → PAID
```

You need a domain service, conditional UPDATE, stored procedure, trigger, or DB-enforced state machine if every writer must be constrained.

## 33. Stock: CHECK + Atomic UPDATE

```sql
UPDATE products
SET stock = stock - :quantity,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant
  AND stock >= :quantity
  AND :quantity > 0;
```

Check affected rows and transaction outcome.

`CHECK stock >= 0` is the final line of defense; the UPDATE predicate ensures the business command succeeds only if inventory still satisfies the condition at write time.

A naive read-then-write in Java cannot prevent two transactions from reading stale stock.

## 34. UNIQUE and Idempotency

A payment request may retry after a timeout.

A constraint:

```sql
CREATE UNIQUE INDEX uq_payment_idempotency
ON payments(tenant_id, idempotency_key);
```

prevents creating duplicate records for the same key across both JPA and JDBC.

However, a unique key does not roll back an external payment already charged before insert. You need an idempotency protocol with the payment gateway plus appropriate transaction/outbox/saga design.

## 35. FK Does Not Replace Business Status Rules

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
```

maintains referential integrity, without checking that `Order.status` is `NEW` when inserting an OrderLine.

If external OrderLine writers exist, writers may need to lock the parent Order first and check status, or use appropriate database enforcement. Locking existing child rows does not prevent phantom inserts of new child rows.

## 36. @Column(updatable=false) Is Not DB Authorization

```java
@Column(updatable = false)
private String externalReference;
```

can make JPA omit the field from managed UPDATE SQL, yet external JDBC can still UPDATE the column if DB privileges allow.

If a field must be immutable across all writers, use database privileges, triggers/constraints, or an appropriate schema model rather than relying solely on a mapping flag.

## 37. Enum Mapping and Data Outside JPA

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

When an external writer stores a misspelled `'ARCHVIED'`, the Java enum mapper fails **when reading the entity**, not when the SQL UPDATE runs.

DB CHECK constraints or lookup/reference tables reject invalid values earlier. Migrations adding enum values must be rolled out compatibly across writers and readers.

## 38. Precision/Timezone/Conversion

A SQL value can pass DB constraints yet fail to round-trip cleanly into Java mapping:

- Different DECIMAL precision/scale.
- Microsecond timestamps rounded to milliseconds.
- UTC vs local timestamps.
- Enum strings and collation.
- VARCHAR max lengths.
- UUID text/bytes encoding.
- Long integers losing precision in JS `Number`.
- Inconsistent NULL semantics.

A polyglot data contract should specify type, timezone, precision, normalization, and serialization policies explicitly.

---

## 39. Triggers Can Produce State Unknown to JPA

A DB trigger:

```text
BEFORE UPDATE purchase_orders:
    updated_at = CURRENT_TIMESTAMP
```

can change `updated_at` regardless of what value JPA sent.

After flush, the Java object can retain the pre-trigger `updatedAt` unless the provider is configured to synchronize generated values.

Solutions:

- Choose a provider-supported generated-value mapping.
- Refresh the entity when needed.
- Use `RETURNING` when DB/provider supports it.
- Designate a single owner for timestamp/version.
- Test exact values after DB round-trips.

## 40. Do Not Let Three Writers Share Ownership of updatedAt

Three options:

1. `@PreUpdate` in Java.
2. SQL bulk/native setting it directly.
3. Database trigger setting it.

Each can make sense individually, yet competing over the same column causes values observed in Java, SQL, and audit logs to diverge.

A clear policy:

> Every writer sets `updated_at` in the same UPDATE, with DB NOT NULL enforcing presence.

Or:

> The trigger is the source of truth; ORM mapping knows the column is DB-generated.

Never assume an undocumented policy is "obvious."

## 41. Audit Callbacks Do Not Cover External SQL

```java
@PreUpdate
void audit() {
    lastModifiedBy = currentUser();
}
```

JDBC batches do not run callbacks. If auditing must cover all writers:

- Record actor/job ID in the write contract.
- Or use DB triggers/audit tables/CDC.
- Or route all writes through a single service.
- Standardize actor/tenant propagation for scheduled jobs.
- Never assume `lastModifiedBy` is reliable merely because an entity listener exists.

## 42. Stored Procedures Modifying Multiple Entities

Suppose:

```java
em.createNativeQuery(
    "call normalize_order(:id)"
)
.setParameter("id", orderId)
.executeUpdate();
```

The procedure may modify Order, Lines, and Totals.

`em.refresh(order)` does not automatically refresh every loaded OrderLine or cached related collection. Evaluate:

- Which tables does the procedure touch?
- Which managed instances does JPA currently hold?
- What is the DB transaction visibility?
- Are there pending local changes?
- Do shared/query caches need invalidation?
- Does the procedure obey the version/audit protocol?

When multiple rows change, starting a fresh transaction/persistence context after the procedure is usually easier to reason about than piecemeal object refreshes.

---

## 43. Transaction Visibility: Has the External Writer Committed?

If B executes UPDATE without COMMIT, A calling `refresh()` will likely not see B's state.

`refresh()` does not override rules of:

- READ COMMITTED.
- REPEATABLE READ/SNAPSHOT.
- Row locks.
- MVCC visibility.
- Read replica lag.

To observe newly committed state, you may need a fresh transaction against the authoritative database along with an appropriate context/cache policy.

## 44. READ COMMITTED vs REPEATABLE READ

| Isolation | Key point |
|---|---|
| READ COMMITTED | A new statement can generally see commits finished before the statement, though L1 cache can mask them |
| REPEATABLE READ/SNAPSHOT | A transaction may keep seeing an older snapshot, depending on DBMS |
| SERIALIZABLE | Stronger anomaly protection, may require retrying serialization failures |
| READ UNCOMMITTED | Allows dirty reads on supporting DBMSs; generally unsuitable for critical correctness |

Do not assume identical isolation names imply identical semantics across every DBMS.

## 45. Long-Lived Transactions Easily Hold Stale State

When an EntityManager lives a long time, external updates occur while the context still retains managed entities.

Common remedies:

- Short transactions/persistence contexts scoped per use case.
- Never keep managed entities open across multiple HTTP requests.
- Use DTO snapshots carrying version.
- Re-read in a fresh transaction when needed.
- Avoid overusing `refresh()` in getters (expensive I/O and destructive to in-memory state).

## 46. Read Replica Lag Is Not a JPA Bug

```text
Primary database: Order version=8
Read replica:      Order version=7
```

Even with a brand-new EntityManager and caches disabled, queries routed to a replica can still see v7.

If strong read-after-write consistency is required:

- Read from primary.
- Or use replication consistency tokens/waits when supported by the DB.
- Measure replica lag.
- Evaluate eventual-consistency SLAs.
- Execute CAS/write preconditions against the authoritative primary.

## 47. Refresh Does Not Fix Lost Updates if SQL Is Not Atomic

Two transactions both read `stock=5` and both set `stock=4`. The net decrement may be one instead of two.

Refreshing shortly before writing can reduce stale reads, yet a race remains between read and write.

You need atomic conditional UPDATEs, locks, or suitable optimistic versioning/transaction isolation.

**Fresh observation and safe concurrent mutation are two distinct goals.**

---

## 48. Second-Level Cache and the JPA Cache API

A provider may enable a shared L2 cache.

JPA provides:

```java
Cache cache = entityManagerFactory.getCache();

cache.evict(PurchaseOrder.class, 100L);
cache.evict(PurchaseOrder.class);
cache.evictAll();
```

These APIs evict cached entities from the shared cache layer, yet:

- They do not refresh managed objects sitting in L1.
- They do not automatically clear provider query caches.
- They do not automatically clear Redis/Spring Cache.
- They do not prove invalidation propagated across all app nodes.
- `evictAll()` is expensive and should not be called on every row update.

## 49. L2 Eviction Does Not Change L1

```text
A: em.find(Order#100) -> managed version=7
B: JDBC UPDATE version=8, COMMIT
B: evict L2 Order#100
A: em.find(Order#100) -> still managed v7
```

A must reload in an appropriate context/isolation or rely on version conflict detection on write. Shared-cache eviction does not alter the reference A already holds.

## 50. Query Cache Is a Separate Concern

A cached query:

```jpql
select o.id
from PurchaseOrder o
where o.status = 'NEW'
```

after external SQL changes status can keep returning the stale list of IDs.

Evicting an entity from L2 does not necessarily evict cached query results. Query caches are typically provider-specific; JPA defines no universal query-cache invalidation API.

If business correctness requires fresh result sets, avoid caching or implement an appropriate invalidation/read policy.

## 51. Application Cache / Redis Differs from JPA

Spring Cache:

```java
@Cacheable("orderViews")
public OrderView getOrder(Long id) { ... }
```

does not cease being stale when `em.refresh()` is called.

You need:

- Tenant-scoped cache keys.
- Eviction / TTL / versioned keys.
- Post-commit invalidation.
- Cross-node propagation.
- Race avoidance: evicting before commit lets a reader repopulate stale data.
- An eventual consistency contract and cache repair.

## 52. Deletes Outside JPA and Stale Objects

B runs:

```sql
DELETE FROM purchase_orders
WHERE id = 100;
```

A still holds a managed Java object for Order#100.

When A attempts UPDATE/DELETE, it may hit stale state / optimistic lock failure; cache reads may also return a non-existent record.

Solutions include proper version/CAS delete semantics, cache invalidation, FK constraints, and clear transaction boundaries.

## 53. Cache Invalidation via Outbox / CDC

An external writer does not notify the ORM by default about changed rows.

Options:

1. Write DB changes and an outbox event in the same transaction.
2. Commit.
3. Worker/CDC emits the invalidation event.
4. Application nodes evict cache entries.
5. Consumers handle duplicate/out-of-order messages.
6. For critical reads, bypass cache and query the authoritative DB.

If heavy caching is unnecessary, disabling L2 for externally mutated entities is often simpler than building a complex custom invalidation protocol.

---

## 54. Tenant and Authorization Checks Must Appear in Direct SQL

A JPA query:

```jpql
select o from PurchaseOrder o
where o.id = :id
  and o.tenantId = :tenant
```

versus external SQL:

```sql
UPDATE purchase_orders
SET status = 'PAID'
WHERE id = :id;
```

can accidentally drop the tenant check.

A direct write contract should include:

```sql
WHERE id = :id
  AND tenant_id = :authenticated_tenant;
```

The tenant comes from trusted identity/job context, never from an arbitrary client payload.

Do not treat `@Filter` or ORM multi-tenancy annotations as DB-level authorization enforced on every JDBC writer.

## 55. Database Privileges and Row-Level Security

A multi-writer system should follow least-privilege access:

- The app role cannot ALTER/DROP constraints.
- The ETL role can only UPDATE required tables/columns.
- The migration role is managed separately.
- Row-level security when DBMS and threat model permit.
- Stored procedure contracts for sensitive tables.
- Logging/auditing tied to writer identity.
- Verifying permissions against a real database.

Both business correctness and security suffer when SQL updates the wrong tenant or unauthorized data.

## 56. Shared Write Contract

A team document should define:

| Component | Rule |
|---|---|
| Owner | Which service/team may modify the table? |
| Identity | ID, tenant scope, and primary keys |
| State | Valid transitions and preconditions |
| Version | When incremented, who manages it, CAS semantics |
| Audit | Actor, job ID, reason, time source |
| Transaction | Isolation, locks, rollback, retry |
| Cache | L1/L2/query/app invalidation policy |
| Events | Outbox/CDC, payload, ordering, idempotency |
| Security | DB role, tenant/authorization |
| Migrations | Compatible deployment and data validation |
| Reconciliation | Measuring/repairing drift |
| Testing | Which DBMS/dialect/driver is verified |

Any write path ignoring this contract is a source of risk, no matter how optimized the SQL.

---

## 57. Managed JPA Command Following the Contract

Example application service:

```java
@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public OrderService(Clock clock) {
        this.clock = clock;
    }

    @Transactional
    public void pay(
            Long orderId,
            String tenantId,
            Long expectedVersion) {

        PurchaseOrder order = em.createQuery(
            """
            select o
            from PurchaseOrder o
            where o.id = :id
              and o.tenantId = :tenant
            """,
            PurchaseOrder.class
        )
        .setParameter("id", orderId)
        .setParameter("tenant", tenantId)
        .getSingleResult();

        if (!Objects.equals(
                order.getVersion(),
                expectedVersion)) {
            throw new StaleOrderException();
        }

        order.markPaid(clock.instant());
        // JPA @Version checked at flush/commit.
    }
}
```

Imports for `Clock`, `Objects`, `EntityManager`, `PersistenceContext`, Spring annotations, and `StaleOrderException` must be declared appropriately. `tenantId` must come from trusted context.

This illustrates a managed entity use case:

- Tenant-scoped load.
- Client `expectedVersion` check for long-running forms.
- Domain method enforcing transition.
- Provider managing version.
- DB constraints still present.

## 58. Equivalent JDBC Command Following the Contract

Spring JDBC example:

```java
@Transactional
public int payWithJdbc(
        long orderId,
        String tenantId,
        long expectedVersion,
        Instant now) {

    return jdbcTemplate.update(
        """
        UPDATE purchase_orders
        SET status = ?,
            updated_at = ?,
            version = version + 1
        WHERE id = ?
          AND tenant_id = ?
          AND status = 'NEW'
          AND version = ?
        """,
        "PAID",
        Timestamp.from(now),
        orderId,
        tenantId,
        expectedVersion
    );
}
```

This illustrates `JdbcTemplate`, `java.sql.Timestamp`, and `java.time.Instant`.

Check the returned row count, errors, and transaction commit while keeping the same audit/outbox policy as the JPA command.

**JDBC itself is not wrong; failing to align domain preconditions, version, cache, and audit across writers is the problem.**

## 59. When to Choose Bulk/Native Over Managed Entities?

| Criterion | Managed entity | Bulk/native/JDBC |
|---|---|---|
| Domain methods | Easy to invoke | Must be replicated in service/SQL |
| Optimistic version | Managed by provider | Must obey version protocol manually |
| Validation | JPA/Bean Validation integration | DB constraints / manual validation |
| Callbacks | Lifecycle callbacks run | Not per-entity |
| L1 consistency | Provider maintains managed state | Can become stale |
| Updating many rows | Hydration/dirty-checking overhead | Can be more efficient |
| DB-specific SQL | Limited | More flexible |
| Audit/events | Still needs service/outbox | Must be designed explicitly |
| Cache | Provider may assist | Separate invalidation policy |

Do not hydrate a million entities just to increment an atomic counter; conversely, do not turn a complex domain workflow into an invariant-free bulk UPDATE just for performance.

---

## 60. Audit and Events Must Reflect Commit

A JPA `@PostUpdate` is not after-commit, and external bulk writers do not trigger callbacks.

If an `OrderPaid` event is required across all writers, design it explicitly:

1. Apply the business transition per contract.
2. Write the audit/outbox record inside the **same DB transaction**.
3. Commit.
4. Publisher dispatches committed records.
5. Consumers process idempotently.

Never send Kafka/email/webhooks from callbacks or before transaction commit assuming side effects roll back with the DB.

## 61. Transactional Outbox

```text
BEGIN TRANSACTION
    UPDATE purchase_orders
    INSERT INTO outbox_messages(...)
COMMIT

Outbox worker:
    read committed outbox rows
    publish to broker
    mark delivered / retry
```

If the DB transaction rolls back, both the Order UPDATE and the outbox INSERT roll back.

If the process crashes after commit, the outbox row remains. Duplicate publishes can still happen on crash between publishing and marking delivered; consumers need deduplication/idempotency keys.

## 62. CDC: Observing Changes Across Every Write Path

Change Data Capture reads committed row changes from the database log and can be used to:

- Invalidate caches.
- Sync search indexes.
- Audit changes originating from JDBC/native SQL.
- Detect unexpected external updates.

However, CDC:

- Does not block invalid data at write time.
- Does not inherently capture rich domain event semantics.
- Introduces lag, ordering, and duplication considerations.
- Requires schema evolution and consumer replay policies.

CDC is an **observation/synchronization** layer, not a replacement for database constraints and concurrency protocols.

## 63. After-Commit Hooks Are Not Durable Delivery

A Spring hook:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
void onOrderPaid(OrderPaid event) { ... }
```

prevents side effects from running before commit, yet a process crash after commit and before publishing can still lose the event.

When durable recovery/delivery is required, an outbox or equivalent mechanism is more appropriate.

---

## 64. Migrations and Backfills Must Respect Version Policy

A migration:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE status = 'LEGACY_PENDING';
```

can omit:

- Version increment.
- `updated_at`.
- Audit metadata.
- Cache invalidation.
- Outbox/domain events.
- Tenant or state-specific conditions.
- Coordination with active JPA transactions.

Even a one-off script can cause lost updates or cause older app versions to misinterpret new state.

## 65. Expand–Migrate–Contract

Standard workflow when old and new application versions run concurrently:

1. **Expand:** add backward-compatible schema.
2. Deploy readers that understand new states/columns.
3. Backfill/migrate data according to transaction/version policy.
4. Verify constraints, row counts, caches, and events.
5. Switch all writers to the new contract.
6. **Contract:** drop legacy schema/logic once no old writers remain.

Do not deploy a mandatory NOT NULL column immediately while older app instances cannot populate it yet, unless an appropriate default/migration handles it.

## 66. Does a Backfill Need to Bump Version?

If a backfill mutates business fields that managed JPA writers read and modify, it **usually must bump version** to preserve optimistic concurrency.

```sql
UPDATE purchase_orders
SET note = :normalized,
    updated_at = :now,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant;
```

Do not blindly bump versions across millions of rows if the migration only touches internal metadata outside the concurrency contract or if a DB trigger already manages version.

Evaluate change scope, deployment timing, and client ETag conflicts.

## 67. Do Not Disable Constraints Uncontrolled

Batch imports sometimes want to temporarily disable constraints/indexes for speed. If unavoidable:

- Have a maintenance plan and restricted privileges.
- Have a backup/rollback strategy.
- Stage and validate data beforehand.
- Re-enable **and validate existing rows**.
- Check for duplicates/FK/corrupt records.
- Record job ID, row count, checksum, and schema version.
- Run reconciliation after deployment.

Re-enabling a constraint without validating existing rows does not prove existing data is valid.

---

## 68. Reconciliation: Detecting Violating Data

Check queries that can serve as a safety net:

```sql
SELECT id, stock
FROM products
WHERE stock < 0;

SELECT id, status
FROM purchase_orders
WHERE status NOT IN ('NEW', 'PAID', 'CANCELLED');

SELECT id
FROM purchase_orders
WHERE updated_at IS NULL;
```

If DB CHECK/NOT NULL constraints are enforced properly, these anomalies generally cannot arise via normal writes; they remain useful for catching legacy data, broken migrations, or previously disabled constraints.

Never use reconciliation as a substitute for database enforcement.

## 69. Multi-Table Reconciliation

Suppose `Order.total` must equal the sum of Lines:

```sql
SELECT o.id, o.total_amount,
       SUM(l.unit_price * l.quantity) AS computed_total
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
GROUP BY o.id, o.total_amount
HAVING o.total_amount <>
       SUM(l.unit_price * l.quantity);
```

These illustrative columns must exist in the actual schema. Production reconciliation must account for:

- Orders without Lines.
- Discounts, taxes, shipping.
- NULL semantics.
- Decimal precision/rounding.
- Snapshot consistency during concurrent writes.

Reconciliation catches mismatches after the fact; prevention requires enforcing invariants at the right transaction/DB boundary.

## 70. Do Not Blindly Auto-Repair Drift

When a total mismatch appears, do not automatically overwrite total with `SUM(Lines)` without knowing the true source of truth.

Good repair workflow:

1. Classify the anomaly.
2. Identify the authoritative source.
3. Take a consistent snapshot.
4. Dry-run and review.
5. Apply corrective SQL with version/tenant/audit.
6. Transaction/idempotency/rollback.
7. Cache invalidation/outbox if needed.
8. Re-verify.

The repair job itself is an external writer that must obey the correctness contract.

## 71. Observability for External Writes

An audit/log record can include:

```json
{
  "operation": "NORMALIZE_ORDERS",
  "jobId": "job-001",
  "tenantId": "acme",
  "rowsMatched": 1000,
  "rowsUpdated": 997,
  "transactionOutcome": "COMMITTED"
}
```

Never log full PII or sensitive SQL bind values.

Useful metrics:

- Version mismatches.
- Constraint violations.
- Lock waits/deadlocks.
- Affected rows vs expected rows.
- Cache invalidation lag.
- CDC/outbox backlog.
- Replica lag.
- Reconciliation mismatches.
- Transaction rollbacks.

Affected row count alone does not prove a domain transition succeeded completely.

---

## 72. Integration Test: External Update and L1

Scenario:

1. Seed Order v7 and commit.
2. EntityManager A loads Order v7.
3. JDBC transaction B executes UPDATE on note + version, commits.
4. A still holds stale Java object state.
5. A calls `find()` again in the same context; observe identity map behavior.
6. A calls `refresh()` under appropriate isolation or opens a new context to load v8.
7. If A modifies the old entity and flushes, check for optimistic conflict.
8. Clean up via rollback/clear; never reuse a failed transaction.

Two independent EntityManagers or JDBC connections make tests realistic.

## 73. Testing a Writer That Omits Version

Negative test:

```text
A loads Order v7
B executes UPDATE on note without bumping version
B commits
A executes UPDATE WHERE version=7
```

It may succeed without an optimistic conflict. This proves why the external writer needs a version bump.

After fixing writer B to increment version, re-test expecting A to encounter a stale conflict.

## 74. Testing Bulk DML Bypassing Lifecycle

Compare:

- A: managed entity update then flush.
- B: JPQL bulk UPDATE.
- C: native SQL/JDBC UPDATE.

Evaluate:

- Callbacks/Bean Validation.
- `updatedAt` and version.
- Persistence context staleness.
- DB constraints.
- Cache invalidation.
- Domain/audit events.

Test not only final data values, but also metadata and invariants that must stay consistent.

## 75. Testing CAS Concurrency

Two transactions using the same `expectedVersion`:

```text
A UPDATE ... WHERE version=7
B UPDATE ... WHERE version=7
```

Expect only one operation to satisfy the precondition.

Use `CountDownLatch`/barriers and timeouts to coordinate rather than relying on `Thread.sleep()`. If a transaction fails, roll back and retry only in a fresh transaction per domain policy.

## 76. Testing Real DB Constraints

An entity has `@NotNull`/`@Size`; write a JDBC test bypassing JPA and attempt to insert/update invalid values.

Verify the DB actually enforces NOT NULL/CHECK/UNIQUE/FK. Do not substitute an in-memory DB for the target database if constraint/trigger/isolation semantics differ.

## 77. Testing Triggers, Versions, and Generated Values

Scenario:

1. Managed JPA UPDATE.
2. Read authoritative DB state.
3. Verify version incremented exactly once.
4. Verify generated timestamp precision/timezone.
5. JDBC UPDATE on the same table.
6. Verify trigger/provider did not double-increment.
7. Check Java managed state after flush/refresh per mapping.
8. Check cache invalidation.

## 78. Testing Cache Across Multiple Nodes

Node A caches Order v7. External writer B updates to v8.

Verify:

- Cache invalidation reaches all nodes or TTL policy behaves properly.
- Query cache no longer returns stale IDs.
- Redis/application cache updates per transaction policy.
- Critical read paths can bypass cache.
- Duplicate/delayed CDC/outbox events are still handled cleanly.

## 79. Testing Tenant Isolation and Security

Direct SQL integration tests should check:

- Tenant comes from trusted identity.
- SQL parameter binding, no string concatenation of input.
- Wrong tenant cannot modify the row.
- DB roles/RLS if used.
- Error mapping for `affectedRows=0` does not leak resource existence.
- Batch credentials have no unnecessary privileges outside scope.

## 80. Testing Migrations and Repairs

Migration/backfill tests cover:

- Schema compatibility with old and new app versions.
- Data precision and enum mapping.
- Version policy under concurrent JPA writes.
- Row counts/checksums and constraints.
- Cache invalidation.
- Audit/outbox if required.
- Retry/idempotency.
- Post-run verification/reconciliation.

---

## 81. Common Failure Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| SQL committed yet entity still stale | Persistence context L1 | Refresh/new context, consider isolation |
| Second `find()` still stale | Identity map | Do not use `find` instead of `refresh` |
| `clear` loses edits | Unflushed pending changes | Flush appropriately or separate tx |
| `refresh` loses draft | Refresh overwrites state | Deliberately roll back/merge |
| L2 evicted yet same EntityManager stale | L1 is not evicted | Transaction boundary/refresh |
| Query cache still lists old row | Query-result cache uninvalidated | Provider strategy/disable |
| Redis returns pre-commit state | Evicted too early | Post-commit invalidation/outbox |
| JDBC UPDATE skips listener | Bypasses managed lifecycle | Audit/service/DB policy |
| Bulk JPQL does not bump version | Bypasses provider version mgmt | SQL increment/CAS |
| JPA overwrites external changes | External writer did not bump version | Shared version contract |
| Version increments twice | Both trigger and ORM increment | Single owner/version strategy |
| `@NotNull` fails to block JDBC NULL | Bean Validation did not run | DB NOT NULL |
| `@Column(nullable=false)` yet NULL stored | Physical schema differs from code | Migration/schema check |
| Negative stock | Read-then-write race | Atomic UPDATE, lock, CHECK |
| `CANCELLED → PAID` | Domain transition bypassed | Conditional UPDATE/service/trigger |
| Enum fails to deserialize from DB | Writer stored invalid value | CHECK/reference table |
| Trigger sets `updatedAt`, Java object unchanged | Generated field unsynced | Refresh/mapping |
| Duplicate request creates another payment | Missing idempotency | Unique key + gateway strategy |
| External delete leaves cached row | Cache not invalidated | Invalidation/event/TTL |
| Replica returns old version | Replication lag | Read primary/consistency token |
| Another tenant updated | SQL lacks authorization scope | Tenant predicates + DB roles |
| Soft delete skips PostRemove | It is an UPDATE | Domain policy/timestamp/version |
| External job emits no event | JPA callbacks do not run | Outbox/CDC |
| Event emitted before DB rollback | Published pre-commit | Outbox |
| Migration causes mass version conflicts | Uncoordinated deployment/client state | Migration contract |
| Repair job picks wrong source of truth | Missing reconciliation policy | Dry-run/authoritative source |
| Local test passes, production fails | Different DB isolation/triggers/cache | Test on target DB |

## 82. Exercise 1: `find()` After JDBC Update

A loads Order v7. B commits Order v8. A calls `find()` again in the same EntityManager.

**Answer:** Not guaranteed to fetch v8; it may return the same managed instance. Use `refresh` or a fresh context at the right time and account for transaction visibility.

## 83. Exercise 2: External SQL Fails to Bump Version

B updates `note` yet leaves version at 7. A also holds Order v7.

**Answer:** JPA may fail to detect B's edit because `WHERE version=7` still matches. Version must be bumped atomically or another agreed concurrency strategy must be used.

## 84. Exercise 3: Bean Validation

JPA entity has `@NotNull` while the DB allows NULL, and a batch writer inserts NULL.

**Answer:** JDBC does not invoke Bean Validation. DB NOT NULL/constraints provide the shared defense.

## 85. Exercise 4: CAS Zero Rows

`UPDATE ... WHERE id, tenant, status, version` returns 0 rows.

**Answer:** Do not immediately conclude stale version; it could also be wrong tenant, missing row, or invalid status. Error classification must avoid leaking info and match contract.

## 86. Exercise 5: `@Modifying`

Does Spring Data `@Modifying(clearAutomatically=true)` run `@PreUpdate` and increment `@Version` automatically?

**Answer:** No; it only helps manage the persistence context around a modifying query and does not turn bulk DML into a managed update.

## 87. Exercise 6: Trigger Double Version

JPA update sets `version=8`, and a trigger bumps it to `version=9`.

**Answer:** Version generation is out of sync. Designate one owner and a compatible provider mapping.

## 88. Exercise 7: L2 Cache

External SQL commits, the app evicts L2, yet transaction A still holds the stale entity.

**Answer:** Evicting L2 does not refresh L1. Address at persistence context / transaction boundaries and retain optimistic version checks.

## 89. Exercise 8: Read Replica

New EntityManager, no cache, yet reads are still stale.

**Answer:** Possibly replication lag or transaction snapshot. Use a consistency policy / primary read for critical paths.

## 90. Exercise 9: Migration

A script updates 100,000 rows while skipping version/audit/cache invalidation.

**Answer:** Risks lost updates, stale reads, and missing events. Migrations must follow the write contract, coordinate deployment, and include verification/reconciliation.

## 91. Exercise 10: Repair

Reconciliation finds `Order.total` differs from `SUM(Lines)`.

**Answer:** Do not repair immediately without verifying the authoritative total and adjustments. Use dry-run, transaction, version, audit, cache invalidation, and re-verification.

---

## 92. Practical Checklist

**Before allowing a new writer to UPDATE the database:**

- Identify the table owner and all existing writers.
- Identify invariants enforceable at the DB level.
- Check `@Version`, timestamps, triggers, and ownership.
- Choose appropriate CAS/locking/isolation.
- Define tenant/authorization checks and DB roles.
- Inspect physical constraints in the production schema.
- Define cache invalidation and consistency requirements.
- Design audit/outbox/CDC if needed.
- Specify transaction/rollback/idempotency/retry rules.

**When executing direct DML:**

- Bind SQL parameters.
- Include `WHERE` with resource/tenant/state/version as needed.
- Increment version in the same UPDATE when version-protected state changes.
- Maintain timestamps/audit per policy.
- Check affected row counts and classify errors accurately.
- Never emit external events before commit.
- Never disable constraints without a validation plan.
- Avoid mixing managed state and bulk DML without intentional flush/clear handling.

**After commit:**

- Refresh/clear/reload stale managed entities as needed.
- Invalidate L2/query/app caches when policy requires.
- Synchronize DB-generated values.
- Process outbox/CDC and duplicate events.
- Measure anomalies/conflicts/latency.
- Run reconciliation and repairs when needed.

**Mandatory testing per use case:**

- Two JPA/JDBC writers on the same row.
- Version bump vs missing bump.
- Schema constraints when Bean Validation is bypassed.
- Trigger/provider version coordination.
- Bulk/native skipping callbacks.
- L1/L2/query cache and multi-node behavior.
- Transaction isolation / replica lag.
- Cross-tenant access attempts.
- Migration/rollback/repair.
- Crash/retry/idempotency/outbox.

## 93. Decision Flowchart

```mermaid
flowchart TD
    A[Writer wants to modify database] --> B{Managed JPA entity lifecycle?}
    B -->|Yes| C[Domain method + provider @Version]
    B -->|No| D[Direct SQL write contract]
    D --> E[Business WHERE + tenant + CAS/version]
    C --> F[DB constraints]
    E --> F
    F --> G[Transaction COMMIT/ROLLBACK]
    G --> H{Stale JPA context/cache?}
    H -->|Yes| I[Refresh/clear + eviction policy]
    H -->|No| J[Read per consistency policy]
    I --> K{Audit/events/projections?}
    J --> K
    K -->|Yes| L[Transactional outbox / CDC]
    K -->|No| M[Metrics + reconciliation]
    L --> M
    M --> N[Integration tests on real DB]
```

## 94. Summary

Data updated outside JPA **is not inherently wrong**, yet the default protections of the managed entity lifecycle **no longer apply automatically**.

Key points to remember:

1. **Bulk JPQL, CriteriaUpdate, native SQL, JDBC, triggers, and migrations have different semantics from managed entity writes.**
2. **Persistence context can hold stale state**; repeated `find()` is not refresh. `refresh()`/`clear()` risk discarding pending changes.
3. **L1, L2, query cache, Redis, and replica lag are distinct sources of stale data**, each requiring its own policy.
4. **`@Version` prevents lost updates only when all writers follow the version policy.** External SQL must bump/check version atomically when applicable.
5. **Bean Validation and JPA callbacks do not run across all SQL writers**, making database constraints an essential defense.
6. **CHECK/UNIQUE/FK/NOT NULL cannot express every business invariant**, especially state transitions and multi-row concurrency; domain/DB transaction protocols are required.
7. **Triggers/generated columns must be coordinated with the provider**, avoiding double increments and mismatched timestamps.
8. **Every direct SQL operation must be scoped by tenant/authorization** and run under least-privilege DB roles.
9. **Events/audit must reflect committed state**, not `@PostUpdate` or pre-commit publishes; outbox/CDC enables reliable synchronization.
10. **Migrations/backfills/repair jobs are also writers**, requiring version, cache, audit, rollback, and verification plans.
11. **Reconciliation detects/repairs drift afterward**; it does not replace atomic write-time constraints.
12. **Integration tests against a real database are essential** for concurrency, caches, triggers, transaction isolation, and external write paths.

A resilient JPA system does not have to forbid all direct SQL updates. What matters is that **every actor permitted to write adheres to a single contract for valid data, versioning, atomicity, authorization, caching, and recoverability**. When that contract is explicit and verified, data remains consistent even when changed by batch jobs, JDBC, migration scripts, or non-JPA systems.
