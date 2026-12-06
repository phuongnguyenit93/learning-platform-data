# Hibernate Lock Modes and Mapping to Dialect Capabilities

In applications using **Hibernate ORM** to access relational databases, two transactions can concurrently read, update, or delete the same record. Without designing coordination mechanisms, the system can experience **lost updates**, violated business invariants, excessive lock waits, or deadlocks.

Hibernate provides multiple **lock modes** to express locking intent at the ORM layer. However, a lock mode **does not equate to one fixed SQL statement across every database engine**. Hibernate relies on the **Dialect**, JDBC driver, and actual DBMS capabilities to decide how to emit SQL, apply timeouts, check versions, or handle locking queries across multiple steps.

For example:

- `LockModeType.OPTIMISTIC` primarily requests **entity version verification**, not necessarily emitting `SELECT ... FOR UPDATE`.
- `LockModeType.PESSIMISTIC_WRITE` usually asks the database to grant an **appropriate exclusive lock** when reading or locking a managed entity.
- `PESSIMISTIC_READ` may use shared read locks on DBMSs that support them, while Hibernate may have to use a stronger mechanism on others.
- Requests for **NOWAIT**, **SKIP LOCKED**, or specific wait durations depend on DBMS capabilities and Hibernate Dialect mapping, rather than being universally portable options.

This lesson distinguishes lock levels, traces from JPA APIs to Hibernate and SQL, explains Dialect limitations, covers real-world application scenarios, and shows how to test concurrency on the target database.

## 1. Why are locks needed when transactions already exist?

Transactions ensure a group of operations commit/roll back under the ACID properties provided by the DBMS, yet **do not mean all transactions execute serially**.

Suppose an inventory management table:

| sku | available | version |
|---|---:|---:|
| `BOOK-101` | 5 | 7 |

Two concurrent requests want to order 4 units.

```text
Transaction A                      Transaction B
---------------                    ---------------
Read available = 5                 Read available = 5
Check 5 >= 4                       Check 5 >= 4
Compute available = 1              Compute available = 1
Write available = 1                Write available = 1
Commit                             Commit

Stored result = 1, yet the system accepted orders for 8 units.
```

If updates read and write back from the same old value, **lost updates** or overselling can happen. The severity and error mode depend on isolation, SQL, constraints, and how the ORM writes data.

There are several preventive strategies:

1. **Optimistic locking:** allow concurrent reads; on write, verify state/version has not been changed by another transaction.
2. **Pessimistic locking:** acquire database locks early enough so other transactions cannot perform conflicting operations concurrently per DBMS semantics.
3. **Atomic conditional UPDATE:** express both check and mutation in **one SQL statement**, avoiding loading and locking entities for certain operations.
4. **Database constraints and isolation:** use unique/check/FK constraints and appropriate serialization/locking to protect invariants, even for writes outside Hibernate.

Hibernate lock modes mainly serve the first two groups, though sound design evaluates all four.

## 2. Three layers to distinguish: LockMode, Dialect, and physical DB locks

```mermaid
flowchart TD
    A["Business operation\nreserve stock"] --> B["JPA LockModeType\nor Hibernate LockMode"]
    B --> C["Hibernate Session\nLockOptions / Query / EntityManager"]
    C --> D["Hibernate SQL translation + Dialect"]
    D --> E["JDBC statements and parameters"]
    E --> F["Database lock manager\nrow/table/key/range locks"]
    F --> G["Commit, rollback, timeout,\ndeadlock, version conflict"]
```

Each layer carries a different responsibility:

| Layer | Example | Responsibility |
|---|---|---|
| Application | "Only one worker may claim a job" | Chooses consistency requirements |
| JPA/Hibernate API | `PESSIMISTIC_WRITE` | Expresses locking intent |
| Hibernate Dialect | Chooses `FOR UPDATE` or DB-specific SQL hints | Maps intent onto DBMS capabilities |
| Database | Row locks, lock queues, deadlock detector | Actually grants/waits/rejects locks |
| Transaction manager | Commit/rollback | Determines lifetime of DB locks |
| Testing/observability | SQL logs, lock waits, row counts | Verifies actual runtime behavior |

**Hibernate does not build an alternative lock manager to replace the database** for ordinary pessimistic locking. Those locks are enforced via the DBMS's mechanisms through SQL/JDBC.

With optimistic locking, Hibernate typically uses a **version column** and verifies affected row counts, without holding row locks from initial read time like `SELECT ... FOR UPDATE`.

## 3. What is a Dialect in locking mechanisms?

**Hibernate Dialect** is the component describing SQL grammar and specific capabilities of a target DBMS. It influences how Hibernate expresses:

- Row locking inside SELECT statements.
- Shared read locks or exclusive write locks.
- `NOWAIT` or `SKIP LOCKED` syntax when supported.
- Lock timeout options and how timeouts are bound/configured.
- Locking inside SELECTs with JOINs, pagination, DISTINCT, or complex queries.
- Follow-on locking when locks cannot be attached directly to the initial SELECT.
- How the database reports lock timeouts, deadlocks, and optimistic/pessimistic conflicts.
- Capabilities around `FOR UPDATE OF alias` or column lists.

Terms like support/capability here describe Dialect functionality; **internal API names may vary across Hibernate versions**.

### "Having a Dialect" does not mean every mode is supported

For instance, Hibernate receives a `PESSIMISTIC_READ` request, yet the target database lacks matching shared row-lock syntax or the Dialect cannot apply it in the current query. Hibernate may **choose another lock form, emit extra SQL, or reject/ignore certain options** depending on version and context.

Never deduce:

```text
Same JPA enum
       ⇒ Same SQL
       ⇒ Same lock behavior
```

The contract to verify is whether the application's transactions achieve the desired protection **on the real database**.

## 4. Two main lock families: optimistic and pessimistic

### 4.1. Optimistic locking

Best suited when:

- Write conflicts are relatively rare.
- Transactions read data and usually do not edit it.
- Users may hold edits for seconds or minutes.
- You do not want to hold database row locks while users enter data.
- On conflict, the application can report errors or retry in a controlled way.

The standard mechanism is `@Version`:

```sql
update inventory_items
set available = ?, version = ?
where id = ? and version = ?;
```

If the DB version changed, the UPDATE does not affect the expected row count. Hibernate detects stale state and raises an optimistic locking failure.

### 4.2. Pessimistic locking

Best suited when:

- Contention on the same resource occurs frequently.
- Read-then-update operations need immediate coordination.
- You want to serialize transactions that may edit the same record.
- There is a DB job queue / resource claim pattern.
- Conflict-retry costs exceed short lock-holding costs.

A common SQL form on supporting DBMSs:

```sql
select *
from inventory_items
where id = ?
for update;
```

The database can lock the selected row until the transaction ends, causing competing transactions to wait or fail per timeout/lock mode.

**Pessimistic does not mean deadlock-free.** One transaction can hold lock A and wait on B while another holds B and waits on A. You must manage lock ordering, timeouts, retries, and transaction duration.

## 5. Sample entity with `@Version`

```java
package com.example.inventory;

import jakarta.persistence.*;

@Entity
@Table(
    name = "inventory_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_inventory_sku",
        columnNames = "sku"
    )
)
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    private long version;

    protected InventoryItem() {}

    public InventoryItem(String sku, int available) {
        if (available < 0) {
            throw new IllegalArgumentException("available < 0");
        }
        this.sku = java.util.Objects.requireNonNull(sku);
        this.available = available;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getAvailable() { return available; }
    public long getVersion() { return version; }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity <= 0");
        }
        if (quantity > available) {
            throw new IllegalStateException("Insufficient stock");
        }
        available -= quantity;
    }
}
```

Illustrative DDL:

```sql
create table inventory_items (
    id bigint primary key,
    sku varchar(64) not null,
    available integer not null,
    version bigint not null,
    constraint uk_inventory_sku unique (sku),
    constraint chk_inventory_nonnegative check (available >= 0)
);
```

In real systems, sequences or ID generators must match the DBMS; the DDL only expresses structure. `CHECK(available >= 0)` is one safety layer, yet **does not by itself prove two orders were accepted for valid totals** if the service handles concurrency incorrectly. Put reservations inside a transaction with concurrency control.

## 6. Jakarta Persistence `LockModeType` values

JPA publishes enum `jakarta.persistence.LockModeType` for use in `EntityManager` and queries.

| LockModeType | Primary meaning | Needs DB row lock on read? |
|---|---|---|
| `NONE` | No explicit lock requested via this operation | No, though DB still uses normal SQL/transaction locks |
| `OPTIMISTIC` | Requests appropriate optimistic version verification | Not necessarily |
| `OPTIMISTIC_FORCE_INCREMENT` | Optimistic lock plus version increment request | Not necessarily `FOR UPDATE` style; may emit UPDATE |
| `PESSIMISTIC_READ` | Requests a lock preventing write conflicts per contract | Typically emits DB locking SQL |
| `PESSIMISTIC_WRITE` | Requests a stronger lock for read/modify | Typically emits DB locking SQL |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock plus version increment | Typically combines DB locking with version update |
| `READ` | Legacy compatibility name for optimistic mode | Do not confuse with Hibernate native `LockMode.READ` |
| `WRITE` | Legacy compatibility name for optimistic force increment | Do not confuse with Hibernate native `LockMode.WRITE` |

**Never interpret `LockModeType.NONE` as "the database locks nothing at all."** `INSERT`, `UPDATE`, `DELETE`, and even `SELECT` depending on isolation can acquire internal DBMS locks. `NONE` simply means the application is not requesting a special lock mode via that call.

Optimistic modes carry the strongest semantics with **versioned entities**. For entities lacking `@Version`, optimistic checking capabilities may be limited or rejected by the provider; do not assume every mode is supported for every mapping.

## 7. Hibernate has its own `LockMode`

In addition to the Jakarta Persistence enum, Hibernate has `org.hibernate.LockMode`. Its values and native APIs may include modes/synonyms supporting:

- Optimistic and pessimistic operations.
- Historical modes tied to entity read/write state.
- Database-specific requests such as **NOWAIT** or **SKIP LOCKED** in supporting versions.
- Hibernate-native options outside the JPA standard.

Commonly encountered modes:

```java
import org.hibernate.LockMode;

LockMode.PESSIMISTIC_READ;
LockMode.PESSIMISTIC_WRITE;
LockMode.PESSIMISTIC_FORCE_INCREMENT;
LockMode.OPTIMISTIC;
LockMode.OPTIMISTIC_FORCE_INCREMENT;
```

The snippet above lists enum constants for illustration, not standalone Java statements. In real code, pass them as arguments to the corresponding Hibernate locking API.

Older docs or codebases also use names like `UPGRADE`, `UPGRADE_NOWAIT`, `UPGRADE_SKIPLOCKED`, `READ`, `WRITE`. **Their availability, deprecation, and semantics change across versions**, so check the API of the exact Hibernate ORM release in use. Do not treat legacy names as portability contracts in new code just because they appear in a blog post.

### Do not confuse JPA READ/WRITE with Hibernate READ/WRITE

Names are identical, yet the enums' histories and semantics differ. When reading code:

```java
LockModeType.READ
```

and:

```java
org.hibernate.LockMode.READ
```

always check the exact **package and API**. Do not convert mechanically based on the string `"READ"` or `"WRITE"`. Use explicit intent-revealing modes like `OPTIMISTIC` or `PESSIMISTIC_WRITE` whenever possible.

## 8. Ways to request locks via JPA

### 8.1. `find` with LockModeType

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;

InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Inside a proper transaction, Hibernate performs the appropriate locking operation for the entity. Database SQL depends on the Dialect.

### 8.2. `lock` on a managed entity

```java
InventoryItem item = entityManager.find(
    InventoryItem.class, itemId
);

// Request lock after the entity is already managed.
entityManager.lock(
    item,
    LockModeType.OPTIMISTIC
);
```

`lock` applies to a valid managed entity per JPA contract; never use it as a method to automatically reattach a detached object.

If the entity changed in another transaction before the version check, the optimistic lock can fail at check/flush/commit time. Do not assume errors always throw right at the `entityManager.lock` line.

### 8.3. `TypedQuery.setLockMode`

```java
List<InventoryItem> items = entityManager
    .createQuery("""
        select i
        from InventoryItem i
        where i.sku in :skus
        order by i.id
        """, InventoryItem.class)
    .setParameter("skus", skus)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
```

In this query, whether locking happens directly in SQL or via follow-on locking depends on query shape and Dialect. Never assume every SELECT with `setLockMode` gets the exact same `FOR UPDATE` suffix.

### 8.4. Configuring lock mode in Spring Data JPA

A repository method can declare:

```java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from InventoryItem i where i.id = :id")
    Optional<InventoryItem> findLockedById(@Param("id") Long id);
}
```

`@Lock` here is a **Spring Data JPA** annotation passing the lock request down to the JPA provider. It does not turn the query into a long-lived transaction on its own. Services invoking the method must establish proper transactions.

## 9. Standard optimistic locking with `@Version`

Even without specifying `LockModeType.OPTIMISTIC` on every query, Hibernate normally uses `@Version` to protect ORM-managed entity UPDATEs/DELETEs.

Example:

```java
@Transactional
public void reserveOptimistically(Long itemId, int quantity) {
    InventoryItem item = entityManager.find(
        InventoryItem.class, itemId
    );

    if (item == null) {
        throw new IllegalArgumentException("Item not found");
    }

    item.reserve(quantity);
    // On flush, Hibernate checks version.
}
```

Two transactions both read version 7:

```text
A: SELECT id=42, available=5, version=7
B: SELECT id=42, available=5, version=7

A: reserve(4) → available=1
B: reserve(4) → available=1

A: UPDATE ... SET available=1, version=8
   WHERE id=42 AND version=7
   → succeeds

B: UPDATE ... SET available=1, version=8
   WHERE id=42 AND version=7
   → fails to update expected row
   → optimistic locking failure
```

With optimistic locking, one transaction must **roll back or handle the conflict**. Never simply catch the exception and commit a failed `Session`/`EntityManager`.

### What is explicit `OPTIMISTIC` for?

`LockModeType.OPTIMISTIC` can request an entity version check even in a flow that does not directly edit fields — for example, reading a record and running other logic that requires verifying the record did not change before transaction completion.

However, **a version check on one row does not protect all related data**. If an invariant involves the sum across multiple rows, design different locking/isolation/invariants; `OPTIMISTIC` on one entity does not lock an aggregate query.

### Optimistic locking does not hold application locks during "think time"

Users may keep an edit form open for minutes. Holding a transaction/row lock across all that time is risky. Usually the system sends the version in a DTO:

```java
public record EditItemRequest(
    Long itemId,
    long expectedVersion,
    int newQuantity
) {}
```

On update, the service checks expected version per contract and relies on DB/Hibernate optimistic concurrency inside the transaction. **Checking version only in Java and then issuing an unversioned UPDATE still races**; atomicity must sit in SQL/locking semantics.

## 10. `OPTIMISTIC_FORCE_INCREMENT` and intentional version bumps

`OPTIMISTIC_FORCE_INCREMENT` requests an optimistic lock and **increments the entity's version** even when business logic does not modify an ordinary persistent field.

For example, aggregate root `PurchaseOrder` has child lines. A transaction adds an OrderLine without changing scalar attributes on the root. To let other transactions track the order's version and detect aggregate structure changes, consider force-incrementing the root version.

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);

// Perform aggregate changes inside the transaction.
```

Essence:

- A version increment is requested via the ORM mechanism.
- Hibernate may emit a SQL UPDATE for the version.
- Execution/increment timing may be deferred to flush or an appropriate provider stage.
- Concurrent transactions may receive optimistic lock conflicts.

**Do not assume force increment locks all child rows.** It protects the root's version metadata per designed contract, which only helps if related update flows consistently follow corresponding version-increment/check rules.

If multiple transactions edit children directly without incrementing the root version, using force increment in only one flow **does not guarantee** the other flows are detected.

## 11. `PESSIMISTIC_READ`: what does a read lock protect?

`PESSIMISTIC_READ` asks the database to prevent conflicting writes per pessimistic read lock semantics.

On DBMSs supporting shared locks on read rows, SQL may look like:

```sql
select *
from inventory_items
where id = ?
for share;
```

That shape is a **PostgreSQL-style illustration**, not fixed SQL emitted by every Hibernate version. Some databases use different syntax or lack the exact requested shared row-lock mode. Hibernate may choose a stronger lock form to satisfy the contract within its capabilities.

### A read lock is not an immutable database-wide snapshot

A transaction read-locking `InventoryItem#42` does not prevent another transaction from inserting new rows into the table unless DB isolation/locks/constraints enforce that. Range or aggregate queries can still suffer **phantoms** under some isolation levels.

Example:

```hql
select i
from InventoryItem i
where i.available > 0
```

Locking returned rows does not automatically block INSERTing a new row matching the condition. Protecting a set-based invariant requires checking isolation, predicate locking, or suitable atomic constraint design.

### When to use it?

Pessimistic read can fit when read data must remain un-updated/un-deleted during a short transaction while allowing other compatible readers. If the DB dialect lacks the desired shared lock, concurrency gains may be lower than expected.

## 12. `PESSIMISTIC_WRITE`: locking for updates

This is the common mode when a service must read a row and update it immediately inside the same transaction.

```java
@Transactional
public void reservePessimistically(
    Long itemId,
    int quantity
) {
    InventoryItem item = entityManager.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new IllegalArgumentException("Item does not exist");
    }

    item.reserve(quantity);
}
```

SQL example on a `FOR UPDATE` DBMS:

```sql
select id, sku, available, version
from inventory_items
where id = ?
for update;
```

Another transaction trying to take a conflicting lock on the same row can **wait** until the first commits/rolls back, or fail due to timeout/NOWAIT/deadlock.

### Timeline

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT item#42 FOR UPDATE
    DB-->>A: Grant lock, available=5
    B->>DB: SELECT item#42 FOR UPDATE
    Note over B,DB: B waits / times out per config
    A->>DB: UPDATE available=1; COMMIT
    DB-->>A: Release lock
    DB-->>B: B proceeds per isolation/DB semantics
    B->>DB: Check available and update or reject
```

This is an **illustrative** timeline. Under higher isolation such as repeatable read/serializable, the second transaction might fail with a serialization error rather than proceeding as shown. Some DBs also use different locks/protocols depending on query and plan.

### The transaction must wrap the entire read–check–update

If code reads with `PESSIMISTIC_WRITE` and the transaction ends **before** editing and writing, the lock no longer protects that gap.

Mistake:

```text
Transaction 1:
  SELECT FOR UPDATE
  COMMIT → lock released

Application does long processing outside transaction

Transaction 2:
  UPDATE based on stale data
```

Pessimistic locks normally belong to the **database transaction**, not the "lifetime of the Java entity." Keeping a Session open after commit does not mean the DB lock stays held.

## 13. `PESSIMISTIC_FORCE_INCREMENT`: combining two mechanisms

`PESSIMISTIC_FORCE_INCREMENT` combines a pessimistic locking request with **forcing a version increment** on a versioned entity per Hibernate/JPA contract.

A suitable case is an aggregate root that both needs immediate coordination of concurrent updates and must emit a version change signal to other optimistic read/write flows.

```java
@Transactional
public void addLine(Long orderId, NewLine input) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.PESSIMISTIC_FORCE_INCREMENT
    );

    if (order == null) {
        throw new IllegalArgumentException("Order does not exist");
    }

    // Add line to aggregate per mapping/lifecycle.
    order.addLine(input.productId(), input.quantity());
}
```

Points to remember:

- The DB must satisfy the pessimistic lock request.
- Entity version is requested to increment, typically generating SQL UPDATE/version mutation.
- This mode does not automatically lock every child table in the aggregate.
- If the entity is unversioned or mapping does not support it, the operation may be rejected or limited.
- Keep transactions short to avoid holding locks long.
- All update paths for the same aggregate must agree on concurrency conventions.

Never use `PESSIMISTIC_FORCE_INCREMENT` thinking "strongest lock equals safest." Unnecessary version bumps cause optimistic conflicts for many other transactions.

## 14. Mapping modes to SQL: typical overview

| ORM request | How DBMS may implement | Differences to verify |
|---|---|---|
| `NONE` | Plain SELECT | Isolation and MVCC still have lock/visibility semantics |
| `OPTIMISTIC` | Version check, possibly at flush/commit | Versioned entity, check timing |
| `OPTIMISTIC_FORCE_INCREMENT` | Version UPDATE with matching predicate | Timing, SQL shape, concurrency |
| `PESSIMISTIC_READ` | Shared row lock or equivalent/stronger fallback | Are shared locks supported? |
| `PESSIMISTIC_WRITE` | `FOR UPDATE`, lock hints, or dialect operation | Row/table/key locks, JOIN, pagination |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock + version mutation | Version, lock ordering, flush |
| NOWAIT request | `NOWAIT` or lock timeout 0 mechanism | Supported by Dialect, fallback/ignored? |
| SKIP LOCKED request | `SKIP LOCKED` or DB-specific skip behavior | Fairness, query semantics, DB support |
| Finite lock timeout | SQL hint/session timeout/driver action | Time unit, scope, support |

**This table is not a mandatory 1–1 mapping.** The SQL translator can pick different statements depending on Hibernate version, query shape, and Dialect; the DBMS then decides the actual lock acquired. To know which mode your app actually runs, inspect the **SQL and real contention behavior**.

## 15. Dialect differences across databases

Database management systems support locking with different grammars and mechanisms.

### 15.1. PostgreSQL

Representative row-lock SQL forms:

```sql
select *
from inventory_items
where id = 42
for update;

select *
from inventory_items
where id = 42
for share;

select *
from inventory_items
where id = 42
for update nowait;

select *
from pending_jobs
where status = 'READY'
for update skip locked;
```

PostgreSQL also has `FOR NO KEY UPDATE`, `FOR KEY SHARE`, and table-targeting options in JOINs. The Hibernate Dialect chooses the exact SQL form based on mode, mapping, and version; do not assume `PESSIMISTIC_WRITE` always renders the bare `FOR UPDATE` string.

### 15.2. MySQL / InnoDB

Modern MySQL versions support variants such as:

```sql
select *
from inventory_items
where id = 42
for update;

select *
from inventory_items
where id = 42
for share;
```

Availability of `NOWAIT`, `SKIP LOCKED`, shared-lock syntax names, and support levels depend on **MySQL/InnoDB version**. Isolation and query/index plans also drive gap/next-key locking, so never conclude "only one row is locked" from a simple SELECT if the predicate lacks an appropriate index.

### 15.3. Oracle

Oracle supports locking variants with `FOR UPDATE`, `NOWAIT`, `WAIT n`, and `SKIP LOCKED` in appropriate versions/contexts. Illustrative example:

```sql
select *
from inventory_items
where id = 42
for update nowait;
```

Millisecond timeout requests in JPA are not necessarily expressible with millisecond precision in Oracle because syntax/drivers may use different units and scopes. The Hibernate Dialect translates where possible, while the application must verify.

### 15.4. SQL Server

SQL Server typically expresses lock intent via **table hints**, such as combinations like:

```sql
-- Conceptual illustration, not fixed Hibernate SQL.
select *
from inventory_items with (updlock, rowlock)
where id = 42;
```

Support for `UPDLOCK`, `HOLDLOCK`, `ROWLOCK`, `READPAST`, or other choices depends on transaction isolation and queries; `READPAST` is not an exact clone of `SKIP LOCKED` in every scenario.

### 15.5. H2 and test databases

H2 may support some locking syntax, yet **does not fully replicate** the row locks, MVCC, timeouts, deadlocks, and optimizers of PostgreSQL/MySQL/Oracle/SQL Server. Passing an H2 test does not prove `SKIP LOCKED` job claims or deadlock handling will behave identically in production.

**Rule:** Using the same JPA API across different DBMSs does not guarantee equivalent SQL, round trips, lock scope, or failure timing. Test against the real supported DBMS/version.

## 16. Timeouts: wait, fail fast, or skip locked rows?

When transaction B needs to lock a row already held by A, applications have three common responses:

1. **Wait:** B waits until A releases the lock, or hits a timeout limit.
2. **NOWAIT:** B rejects nearly immediately if the lock cannot be acquired.
3. **SKIP LOCKED:** B skips locked rows and processes others.

The three options serve distinct purposes.

| Strategy | Target behavior | Use case |
|---|---|---|
| Wait | Queue for the resource | Updating a mandatory specific entity |
| NOWAIT | Avoid unpredictable wait latency | API returning "busy" and allowing retry |
| SKIP LOCKED | Pick other work if first row is busy | Multiple workers claiming jobs |

### Do not confuse lock timeout with query timeout

- **Lock timeout:** time spent waiting to **acquire locks**.
- **Query timeout:** overall limit for a **query to finish**, which can include many wait/execution phases.
- **Transaction timeout:** transaction time limit enforced by the transaction manager.
- **JDBC socket/network timeout:** driver/communication I/O timeout.

A query can run slowly after acquiring a lock, and a query timeout does not guarantee the DB lock timeout policy is properly configured.

## 17. The `jakarta.persistence.lock.timeout` hint

Jakarta Persistence provides a standard hint to request a lock timeout, normally expressed in **milliseconds**:

```java
import jakarta.persistence.LockModeType;
import java.util.Map;

InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 0)
);
```

The intent of `0` is **do not wait** when a lock cannot be acquired on supporting providers/DBMSs. For a positive duration:

```java
Map<String, Object> hints =
    Map.of("jakarta.persistence.lock.timeout", 3000);
```

the intent is capping the wait around 3,000 milliseconds.

However:

- It is a **hint**, not a guarantee that every provider/dialect honors it precisely.
- Some DBMSs have different timeout limits/units.
- In some cases Hibernate must alter SQL syntax, change session settings, or pick a fallback.
- Some databases/drivers may ignore or lack support for specific hints.
- Older Hibernate versions used the `javax.persistence.lock.timeout` namespace; use the Jakarta/Java EE API matching your project.
- If a lock is not acquired, inspect the exception and transaction state rather than assuming uniform behavior.

For new `jakarta.persistence` applications, specify the Jakarta namespace explicitly and test against the target dialect.

### Timeout 0 does not automatically mean NOWAIT syntax is used

Hibernate may map timeout 0 to SQL NOWAIT on supporting DBMSs; if the DB lacks support or query shape restricts it, behavior can differ. **Inspect the SQL and measure failure timings under real contention.**

## 18. Hibernate `LockOptions` and provider-specific choices

In Hibernate's native API, locking parameters such as mode, timeout, and scope can be expressed via `org.hibernate.LockOptions` and matching query/session APIs.

Configuration idea:

```java
import org.hibernate.LockMode;
import org.hibernate.LockOptions;

LockOptions options =
    new LockOptions(LockMode.PESSIMISTIC_WRITE);

// Timeout configuration methods and constants
// depend on the Hibernate version in use.
```

Some Hibernate versions expose conventional constants such as:

- `LockOptions.NO_WAIT`: do not wait.
- `LockOptions.WAIT_FOREVER`: ORM requests unlimited wait, still subject to DB/transaction timeouts.
- `LockOptions.SKIP_LOCKED`: request skipping locked rows when supported.

**Never treat constant names as proof the DBMS received that option.** Use the API of your exact Hibernate version and inspect rendered SQL.

Hibernate-specific lock modes have changed across ORM generations. For example, older docs expressed NOWAIT or SKIP LOCKED with `LockMode.UPGRADE_NOWAIT`, `UPGRADE_SKIPLOCKED`; modern code usually checks `LockOptions` or locking methods for the active release. Do not copy syntax from one major version to another without verifying compatibility.

## 19. SKIP LOCKED for job queues: where it fits and where it is dangerous

Suppose you have a table:

```sql
create table pending_jobs (
    id bigint primary key,
    status varchar(20) not null,
    created_at timestamp not null,
    attempts integer not null
);
```

Multiple workers must pick READY jobs without claiming the same job.

Illustrative SQL on a supporting DBMS:

```sql
select id, status, created_at, attempts
from pending_jobs
where status = 'READY'
order by created_at, id
for update skip locked
limit 1;
```

Worker A holds a lock on Job#1; Worker B can **skip Job#1** and pick Job#2. This lets multiple workers claim distinct rows instead of queueing behind a single job.

```mermaid
sequenceDiagram
    participant A as Worker A / Tx A
    participant DB as pending_jobs
    participant B as Worker B / Tx B
    A->>DB: SELECT READY FOR UPDATE SKIP LOCKED
    DB-->>A: Job#1 locked
    B->>DB: SELECT READY FOR UPDATE SKIP LOCKED
    DB-->>B: Job#2 (skipped locked Job#1)
    A->>DB: UPDATE Job#1 status=RUNNING
    B->>DB: UPDATE Job#2 status=RUNNING
    A->>DB: COMMIT
    B->>DB: COMMIT
```

Syntax ordering of `FOR UPDATE`/`LIMIT` and shared capabilities vary by DBMS. Hibernate may render different SQL; **do not paste this example into every dialect**.

### What SKIP LOCKED does NOT guarantee

- **Does not guarantee fairness**: a frequently locked job may be skipped repeatedly.
- **Does not guarantee sequentially consistent results**: returned rows may differ from a desired logical snapshot.
- **Does not replace job status and claim transactions**: jobs must be marked claimed inside the same proper transaction.
- **Does not automatically deliver exactly-once side effects**: workers can crash after calling external systems and before commit; idempotency and recovery are needed.
- **Not a good fit for general API pagination**: skipped rows create missing/unstable pages.
- **Does not protect nonexistent rows or unindexed predicates.**

### When should it be avoided?

Do not use SKIP LOCKED where users expect to "read every debt" or "sum all transactions accurately," because skipping locked rows yields incomplete results. It fits **work stealing / job claiming** where temporarily skipping a busy task is acceptable.

## 20. NOWAIT for fail-fast APIs

Suppose an order state-transition operation must lock the root row. If another transaction is already processing the order, the API may want to return "currently being updated" instead of blocking a request thread for seconds.

Requesting lock timeout 0, on supporting DBs, can produce:

```sql
select *
from orders
where id = ?
for update nowait;
```

When the lock cannot be acquired, the database can fail almost immediately. At the application layer:

- Catch the appropriate lock-timeout/pessimistic-locking exception.
- Roll back the transaction as required by the state reported by the provider.
- Return a meaningful message or retry with backoff.
- Never expose raw internal JDBC/SQLSTATE errors directly as business messages.

**NOWAIT does not mean the operation is immune to all latency.** Queries still parse/plan, read data, and traverse the network. Under tight request timeouts, query/transaction timeouts and resource limits are still required.

## 21. Follow-on locking: why can Hibernate lock after SELECT?

Certain SQL query shapes forbid or poorly support attaching `FOR UPDATE` directly:

- SELECTs using `DISTINCT`.
- Queries with `GROUP BY`, aggregations, or projections.
- Outer JOINs with structures where the DBMS disallows direct row locks on the nullable side.
- Pagination, unions/subqueries, or dialect-specific restrictions.
- Multi-table queries where only the root entity should be locked.

When appropriate, Hibernate may use **follow-on locking**: first executing a SELECT to identify the entities to lock, then emitting additional SQL to acquire locks for those rows.

```text
HQL: select o from Order o ... order by ...
      + request PESSIMISTIC_WRITE

SQL #1: SELECT data / IDs / entity rows
SQL #2: SELECT ... WHERE id IN (...) FOR UPDATE
        (or per-row/batch, depending on Hibernate & Dialect)
```

### Implications to know

1. One Java query can emit **multiple SQL statements**.
2. There is a time gap between the initial SELECT and actual lock acquisition; Hibernate handles provider semantics within its capabilities.
3. The row set may be altered by another transaction during that window, depending on isolation and locking.
4. Locking by ID batches can affect lock acquisition order and deadlocks.
5. N+1 lock statements can introduce substantial latency.
6. Timeouts and NOWAIT may behave differently than in a single `SELECT FOR UPDATE`.
7. Some queries/projections do not support locking as expected and the provider may throw an exception.

### Example query needing caution

```java
List<PurchaseOrder> orders = entityManager
    .createQuery("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.status = :status
        """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.PENDING)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
```

This query combines a collection fetch join, `distinct`, and a lock request. SQL/behavior depends on Hibernate version, dialect, and mappings; beyond locking, there are risks of row multiplication and pagination issues. **Do not assume Hibernate sends one single SQL statement with FOR UPDATE.**

If you need to lock an order, a more controllable pattern is usually:

1. Query only target IDs using an appropriate query.
2. Within the same transaction, lock root rows by ID in deterministic order.
3. Once locked, load necessary related data.
4. Re-check business conditions before updating.

This approach also requires evaluating races between the ID lookup step and the lock step. It does not replace transaction isolation/constraints.

## 22. Lock scope: locking the root entity or the whole object graph?

A Java entity can reference many other entities:

```text
PurchaseOrder
  ├── OrderLine #1
  ├── OrderLine #2
  └── Customer
```

When requesting `PESSIMISTIC_WRITE` on `PurchaseOrder`, **never assume** the database locks every table/row reachable from the object graph.

Jakarta Persistence defines `PessimisticLockScope.NORMAL` and `EXTENDED`, passed via a lock-scope hint on supporting providers/DBMSs.

- **NORMAL:** focuses on rows belonging to the locked entity per mapping and related inheritance tables.
- **EXTENDED:** can request locking additional rows in collection/join tables or association tables per specification, **without meaning recursively locking every child entity**.

How Hibernate/Dialect supports lock scope depends on provider, query, and mapping. If business rules require protecting OrderLines from other transactions, explicitly identify which rows need locks and lock them explicitly or add corresponding versioning/constraints.

### Do not treat cascade as universal "row lock propagation"

`CascadeType.ALL` governs entity lifecycle operations like persist/merge/remove/refresh/detach, **not** a promise that every row in the graph automatically gets `FOR UPDATE`. Entity lock requests and lifecycle cascades are two separate contracts.

## 23. Locks and transaction isolation: overlapping yet not interchangeable

Familiar isolation levels:

- `READ_UNCOMMITTED`.
- `READ_COMMITTED`.
- `REPEATABLE_READ`.
- `SERIALIZABLE`.

Names and actual behaviors differ across DBMS/MVCC implementations. For example, PostgreSQL and MySQL InnoDB both have a "REPEATABLE READ" level, yet snapshot details, gap locking, and conflict resolution are not identical.

| Issue | Can isolation affect it? | Can explicit locks help? | Notes |
|---|---|---|---|
| Dirty read | Yes | Related, though isolation is primary focus | DBMS may not actually permit dirty reads |
| Non-repeatable read | Yes | Row locks can restrict changes | Check lock and query timing |
| Lost update | Yes | Optimistic/pessimistic/atomic updates | Requires concrete testing |
| Phantom/range anomalies | Yes | Row-locking existing rows may be insufficient | May need predicate/range/serializable |
| Deadlock | Isolation/locks influence it | Explicit locks can also cause deadlocks | Requires lock ordering and retries |
| Write skew | Yes | Locking some rows may be insufficient | Depends on multi-row invariants |

### Do not treat PESSIMISTIC_WRITE as transaction-wide SERIALIZABLE

Locking `InventoryItem#42` targets that specific resource. If an invariant is "total in-progress orders across all customers below 100," locking one single row is insufficient. Design the invariant in the schema or use isolation/locking covering the relevant dataset.

### JDBC transactions must remain active

When using pessimistic locking, keep locks until commit/rollback per DBMS. If auto-commit ends `SELECT FOR UPDATE` immediately, the lock does not protect subsequent Java processing. With an ORM transaction manager, you typically need one transaction enclosing read, check, and update.

## 24. Row locks can become range/key/table locks

The name `PESSIMISTIC_WRITE` can mislead developers into thinking the database locks only a single Java entity. In reality, DBMS lock managers can use:

- Row-level locks.
- Key locks.
- Gap/next-key locks.
- Page locks.
- Table locks or lock escalation.
- Predicate/SIREAD locks in serializable MVCC.
- Intent locks at structural levels.

What gets locked also depends on **indexes and execution plans**.

Example:

```sql
select *
from inventory_items
where sku = ?
for update;
```

If `sku` has a unique index, the database can pinpoint the target row efficiently. If the predicate lacks an index or uses a range condition, some engines/isolation modes can lock a wider range or scan more rows.

To reduce contention:

1. Index actual locking predicates.
2. Limit the number of rows locked.
3. Avoid full table scans when trying to lock a specific resource.
4. Keep transactions short.
5. Maintain consistent lock ordering.
6. Measure lock waits and deadlock graphs on the real database.

**ORM locks cannot fix a bad SQL execution plan.** A slow query holds locks longer and increases latency for other transactions.

## 25. If the entity does not exist, how does locking help?

Suppose you want to guarantee **no two Customers have the same email**:

```java
Customer c = findByEmail(email);
// If null, persist a new Customer.
```

Two transactions can both query "not found" and both INSERT. `PESSIMISTIC_WRITE` on a **nonexistent** entity has no existing row to lock in the usual way.

The right solution is typically a **unique constraint**:

```sql
alter table customers
add constraint uk_customer_email unique (email);
```

Then the application handles conflicts when two transactions create concurrently. Specific DBMSs/isolation modes can lock ranges/gaps/predicates to protect non-existence, yet that is DBMS-specific and should not blindly replace unique constraints.

### "Check first" does not replace constraints

```text
A: SELECT email='a@example.com' → absent
B: SELECT email='a@example.com' → absent
A: INSERT
B: INSERT
```

Only a DB unique constraint or a sufficiently strict serializable/locking design protects invariants under true concurrency. Hibernate `@Column(unique = true)` is metadata; if production uses migrations, verify the **actual constraint** exists.

## 26. Pessimistic locks can interact with `@Version`

An entity with `@Version` can still be read with `PESSIMISTIC_WRITE`.

In that case:

- The database can grant a lock to the current transaction.
- Hibernate still tracks the entity's version state.
- On UPDATE, Hibernate may execute version checking/incrementing per mapping.
- If the entity was stale before locking or transaction isolation conflicts, optimistic/stale exceptions can still occur.
- Pessimistic requests **do not disable `@Version`**.

Thus, writing:

```java
entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

does not mean Hibernate drops version checks in UPDATEs. Depending on mode and timing, Hibernate may emit extra SQL to uphold the contract.

### When to combine them?

You can use:

- `@Version` to detect stale updates from other transactions/clients.
- `PESSIMISTIC_WRITE` for hot write paths that frequently collide.
- Atomic SQL for simple edits needing high throughput.

There is no need to pessimistically lock every operation just because an entity is versioned. Overusing pessimistic locks can cripple application concurrency.

## 27. Atomic conditional UPDATE is another very important option

For inventory, a single SQL statement is sometimes more efficient than load + lock + check:

```sql
update inventory_items
set available = available - :quantity
where id = :id
  and available >= :quantity;
```

Read the **affected row count**:

- `1`: one row satisfied the predicate and was updated.
- `0`: missing row or insufficient stock at update time.
- The database evaluates the predicate and updates as one SQL statement inside the transaction.

This is a useful pattern to protect `available >= 0` without holding a pessimistic lock from a separate SELECT step. On many DBMSs, UPDATE still acquires necessary internal locks inside the engine, while the app avoids an extra upfront SELECT FOR UPDATE.

### HQL bulk mutation

```java
int changed = entityManager.createQuery("""
    update InventoryItem i
    set i.available = i.available - :quantity
    where i.id = :id
      and i.available >= :quantity
    """)
    .setParameter("quantity", quantity)
    .setParameter("id", itemId)
    .executeUpdate();

if (changed != 1) {
    throw new IllegalStateException(
        "Item missing or insufficient stock"
    );
}
```

**Very important note:** HQL bulk UPDATE has different semantics from entity dirty checking; it usually does not update managed instances in the persistence context and does not automatically handle `@Version` like managed entity updates unless the query explicitly uses a supported mechanism. If business rules need version increments, design them in the bulk mutation per Hibernate version or update via managed entities. After bulk mutations, already-loaded objects may be stale; clear/refresh as needed.

### When is it insufficient?

If business logic must inspect data across multiple tables/rows, trigger side effects dependent on read state, or maintain complex invariants, a single conditional update cannot express everything. You must then design transactions/locking across the entire critical section.

## 28. Locks do not solve deadlocks

A basic scenario:

```text
Transaction A                     Transaction B
-------------                     -------------
Locks Order#1                     Locks Order#2
Wants Order#2                     Wants Order#1
→ waits on B                      → waits on A
```

This is a deadlock wait cycle. The database can detect it and pick a victim transaction to roll back.

### Reducing deadlocks in Hibernate code

**Lock in a consistent order.** When handling multiple IDs, sort them first:

```java
List<Long> ids = new ArrayList<>(requestedOrderIds);
ids.sort(Long::compareTo);

for (Long id : ids) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
    // Keep transaction short.
}
```

This reduces one class of deadlocks, without eliminating all deadlocks from foreign keys, triggers, indexes, or related tables.

**Do not hold locks during non-DB I/O.** HTTP calls, reading large files, or waiting on users inside a transaction holding row locks drives up contention sharply. Prepare data beforehand, lock briefly to update state, commit, and handle side effects via outbox/idempotency patterns where suitable.

**Retry the entire transaction** with bounded backoff if deadlock/serialization failure is an allowed transient error. Do not retry only the `flush` line inside a failed Session.

## 29. Common exceptions

When a lock request fails, different exception classes can surface depending on JPA/Hibernate/driver/framework:

| Error category | General meaning | Handling direction |
|---|---|---|
| `OptimisticLockException` | Version/state changed; optimistic check failed | Roll back, reload, report conflict or retry appropriately |
| Hibernate `StaleObjectStateException` | Hibernate detected stale entity | Check version and SQL |
| `PessimisticLockException` | Pessimistic locking failed, usually tied to transaction rollback per contract | Roll back and handle failure |
| `LockTimeoutException` | Lock wait timed out per provider contract | Determine whether transaction remains usable per provider/DB |
| JDBC deadlock/serialization error | DB picked victim or could not serialize | Roll back full transaction, retry if safe |
| Hibernate `LockAcquisitionException` | Failed to acquire lock per JDBC cause | Inspect SQLSTATE/vendor code |
| Query/transaction timeout | Query/transaction exceeded another limit | Check timeout settings at the right layer |

JPA distinguishes lock failures that roll back the transaction from those that do not per contract. However, drivers/DBMSs vary in statement error handling, transaction states, and exception wrapping. **Do not try to keep using a transaction marked failed by the database.** Check rollback-only/transaction state and treat rollback + starting a fresh unit of work as the safe default after concurrency failures.

In Spring, exceptions may translate to `DataAccessException` or appropriate subclasses. Do not catch merely by matching a string in error messages; inspect cause chains, SQLSTATEs, and vendor codes systematically.

## 30. When locking fails, how should retries work?

A proper retry policy must satisfy:

1. Old transaction is rolled back/closed.
2. Each retry opens a new transaction/persistence context.
3. Data is reloaded and business predicates re-evaluated.
4. Retry count is bounded.
5. Backoff/jitter is applied under high contention.
6. Non-idempotent external side effects are never blindly re-executed.

Pseudocode example:

```java
for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    try {
        return transactionRunner.runInNewTransaction(() -> {
            InventoryItem item = entityManager.find(
                InventoryItem.class,
                itemId,
                LockModeType.PESSIMISTIC_WRITE
            );
            item.reserve(quantity);
            return item.getId();
        });
    } catch (RetryableConcurrencyFailure ex) {
        if (attempt == MAX_ATTEMPTS) {
            throw ex;
        }
        backoff(attempt);
    }
}
```

This is **strategy-illustrating pseudocode**; `transactionRunner`, `RetryableConcurrencyFailure`, and `backoff` must be defined per your framework, including rollback semantics. Do not copy this as complete production Java.

A funds-transfer API should never auto-retry an external transaction already sent successfully without an **idempotency key** and clear transaction state tracking.

## 31. How to inspect actual SQL generated by the Dialect

To know the exact SQL Hibernate emits for a lock request:

### 31.1. Enable SQL logging

In Spring Boot with Hibernate ORM 6+, you can enable:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind parameter logger names may differ in older versions. Do not leave bind TRACE enabled long-term in production as it can log PII, business IDs, and sensitive data.

### 31.2. Capture SQL with StatementInspector

```java
import java.util.ArrayList;
import java.util.List;
import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class SqlCapture implements StatementInspector {

    private final List<String> statements = new ArrayList<>();

    @Override
    public String inspect(String sql) {
        statements.add(sql);
        return null; // Keep SQL unchanged.
    }

    public List<String> getStatements() {
        return List.copyOf(statements);
    }
}
```

If used with a single sequential test Session, you can capture SQL text to see whether locks appear on the initial SELECT or an auxiliary query. If registered globally on a multi-threaded SessionFactory, implement a thread-safe collector/context isolation instead of a plain `ArrayList`.

`StatementInspector` does not tell you:

- How long a transaction waited for a row lock.
- Bind parameter values.
- Actual row locks granted by the DB.
- Execution plans or wait graphs.
- SQL run on other JDBC connections outside Hibernate.

Therefore, combine it with database lock views/statistics and integration tests using two contending connections.

### 31.3. SQL text is not the sole proof

Seeing `FOR UPDATE` does not prove the service holds the lock long enough. If the transaction commits immediately after SELECT, a subsequent transaction will not wait. Tests must synchronize two transactions to prove concurrency guarantees.

## 32. Designing locking integration tests with two transactions

A meaningful test needs **two truly independent connections/transactions** and timing coordination.

Case for testing `PESSIMISTIC_WRITE`:

```text
Setup:
  Insert InventoryItem#42.

Transaction A:
  BEGIN
  SELECT item#42 with PESSIMISTIC_WRITE
  Signal "lock acquired"
  Hold transaction open

Transaction B:
  BEGIN on separate connection
  Wait for A's signal
  Try SELECT item#42 with PESSIMISTIC_WRITE + timeout

Assertions:
  B waits, fails fast, or times out per requested policy
  (DBMS/Dialect dependent)

Cleanup:
  COMMIT/ROLLBACK A
  Ensure B rolled back/closed properly
  Retry after A releases lock and verify expected result
```

In Java/JUnit, use `CountDownLatch` or `CyclicBarrier` to coordinate two threads. Never **share the same Hibernate Session/EntityManager across threads**. Each transaction needs its own Session/connection.

### Details to avoid fake tests

- Ensure the Connection Pool has at least two physical connections.
- Do not let both operations accidentally run inside the same test framework transaction.
- Do not wrap the whole test in a default test transaction that hides setup data from worker threads.
- Setup must commit before the two transactions begin, if needed.
- Add test timeouts so CI does not hang if a lock is never released.
- Always roll back/close in `finally` during cleanup.
- Run on a production-like DBMS, not just H2.
- Never assert "B waited exactly 1,000 ms" because scheduling, drivers, and DB timeout units have jitter.
- Verify SQL and final data values after conflict.

## 33. Pseudocode for testing locks with two independent Sessions

```java
// Skeleton illustrating the idea; not a complete test.
CountDownLatch lockedByA = new CountDownLatch(1);
CountDownLatch releaseA = new CountDownLatch(1);

Future<?> futureA = executor.submit(() -> {
    try (Session sessionA = sessionFactory.openSession()) {
        Transaction txA = sessionA.beginTransaction();
        try {
            InventoryItem item = sessionA.find(
                InventoryItem.class,
                42L,
                LockModeType.PESSIMISTIC_WRITE
            );

            lockedByA.countDown();
            releaseA.await(5, TimeUnit.SECONDS);

            txA.commit();
        } catch (Exception ex) {
            if (txA.isActive()) txA.rollback();
            throw new RuntimeException(ex);
        }
    }
});

// Wait until A truly holds the lock before starting B.
assertTrue(lockedByA.await(5, TimeUnit.SECONDS));

try (Session sessionB = sessionFactory.openSession()) {
    Transaction txB = sessionB.beginTransaction();
    try {
        // Request timeout/nowait per active API.
        // Assert outcome per target DBMS contract.
    } finally {
        if (txB.isActive()) txB.rollback();
    }
} finally {
    releaseA.countDown();
    futureA.get(10, TimeUnit.SECONDS);
}
```

To use real code, prepare `executor`, imports, DB setup, JUnit assertions, and transaction/hint configurations; the `Session.find` overload with lock mode also depends on Hibernate version/native API. A less API-coupled approach is using Jakarta Persistence `EntityManager.find(..., LockModeType, Map)` inside each transaction. The key takeaway of this skeleton is **the testing sequence and two independent persistence contexts**.

## 34. Mode ↔ Dialect test matrix

A lock test suite should include at least these rows:

| Scenario | Business expectation to verify |
|---|---|
| `OPTIMISTIC`, no concurrent modifier | Version check succeeds |
| Two writers with same old version | One update rejected per optimistic locking |
| `OPTIMISTIC_FORCE_INCREMENT` | Root version increments per provider semantics |
| `PESSIMISTIC_READ` + competing writer | Writer blocked/waiting or equivalent DB behavior |
| `PESSIMISTIC_WRITE` + competing writer | Two writers cannot enter critical section improperly |
| Pessimistic timeout = 0 | Fails fast when lock is already held, if Dialect supports |
| Finite timeout | Fails/behaves appropriately, never hangs indefinitely |
| SKIP LOCKED job claim | Two workers pick two distinct jobs when first is locked |
| Query with JOIN/DISTINCT | SQL and lock behavior fit, no target entity missed |
| Pagination + lock | Verify results and potential follow-on locking |
| Zero-row predicate | Invariant protected by constraint/atomic strategy, not assumed row lock |
| Deadlock | One transaction fails/rolls back, retry policy works |
| Transaction commit/rollback | Lock released at exact scope |
| Different isolation levels | Verify serialization/lost-update/phantom per DBMS |
| L2 cache enabled | Lock requests are not confused with cached entity state |

Each test should record:

```text
Hibernate version:
Dialect class:
DBMS/version:
JDBC driver/version:
Transaction isolation:
LockModeType / Hibernate LockMode:
Lock timeout / hints:
Actual SQL:
Number of SQL statements:
Observed wait/timeout/error:
Final row/version values:
```

Recording these details helps spot regressions when upgrading the ORM or switching databases.

## 35. Locking with JOIN FETCH and collections: use caution

A graph-fetching query:

```hql
select o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

can produce multiple SQL result rows for one `PurchaseOrder` due to collection JOINing. Attaching `PESSIMISTIC_WRITE`:

- Some DBMSs forbid `FOR UPDATE` on certain outer-join structures.
- Hibernate may require follow-on locking.
- Not guaranteed all `OrderLine`s are locked as business logic expects.
- Pagination on collection-fetch queries already carries correctness/performance risks.
- Lock ordering between parent and child can affect deadlocks.

If business logic needs to edit an order and multiple lines:

1. Identify which aggregate root needs protection.
2. Lock the root row first in consistent order.
3. Load necessary lines with an appropriate query.
4. If other transactions can edit lines **without locking the root**, root locking alone cannot protect them.
5. Standardize all write paths for the aggregate or add versioning/constraints.

A `@Version` on the root does not automatically increment when children are modified directly outside the root either. Business consistency must be designed across all write paths.

## 36. Locks and caches / persistence context

Hibernate maintains a first-level cache in the Session and optionally a second-level cache per configuration.

An entity already loaded in the same persistence context may hold stale state. When calling a locking operation:

- Hibernate may skip loading the entity as a normal query, or may have to emit SQL to acquire a pessimistic DB lock per contract.
- Optimistic locks may only record a version check requirement.
- L2 caches do not replace database row locks; cached data is not automatically guarded by DB `FOR UPDATE`.
- Native SQL or external writers can leave caches stale if invalidation is wrong.
- `contains(entity)` only checks managed membership; it does not prove the transaction owns a lock.

Do not write:

```java
if (session.contains(item)) {
    // "Already locked" — wrong inference.
}
```

`contains` only tells you the object is managed, not that a pessimistic lock is held in the database.

Similarly, `session.getCurrentLockMode(entity)` or lock-mode inspection APIs (if supported in your version) reflect the lock mode Hibernate associated with the entity, not a live query of DBMS row-lock status across the entire graph.

## 37. Locks and flush timing

Hibernate may not send an UPDATE right when you invoke a setter. Dirty checking and flushing dictate when SQL runs:

```java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(1);
// Not necessarily an UPDATE yet.

entityManager.flush();
// ORM synchronizes needed changes.
```

The pessimistic lock may already have been granted during SELECT before UPDATE. Commit/rollback determines transaction outcome and releases locks per DB semantics.

### Flush is not commit

If `flush()` executed an UPDATE yet the transaction rolls back, the database can still undo the change. Conversely, `clear()` only empties the persistence context; it does not release row locks held by the transaction and does not roll back executed SQL.

`LockModeType` does not replace transaction demarcation either. A pessimistic lock request outside a transaction is normally invalid per JPA contract and can throw `TransactionRequiredException`.

### Auto-flush before lock queries

If the Session has pending updates, Hibernate's flush mode can trigger an auto-flush before executing a locking query. This affects SQL ordering, lock ordering, and deadlock behavior. When analyzing concurrency, inspect **the entire SQL sequence inside the transaction**, not just the `FOR UPDATE` query.

## 38. Choosing modes by business need

| Need | Commonly considered choice | Reason |
|---|---|---|
| Long-lived edit forms | `@Version`/optimistic | Avoid holding DB locks while user types |
| Updating a low-contention row | Default optimistic with `@Version` | Low contention, conflicts can retry |
| Updating a very hot row, short op | `PESSIMISTIC_WRITE` | Coordinates writers before processing |
| Read needing stability before update in tx | `PESSIMISTIC_READ` or WRITE | Depends on DB contract and write likelihood |
| Force aggregate version change | `OPTIMISTIC_FORCE_INCREMENT` | Emits version signal |
| Hold pessimistic lock and increment version | `PESSIMISTIC_FORCE_INCREMENT` | Combines both goals |
| Multi-consumer worker queue | SKIP LOCKED (if DB supports) | Picks another job when head is locked |
| API needing fast rejection when busy | NOWAIT / lock timeout 0 | Avoids long lock waits |
| Creating records with unique business keys | DB UNIQUE constraint | Locking nonexistent rows is insufficient |
| Simple stock deduction | Conditional atomic UPDATE | Combines check + write in SQL |
| Complex multi-row invariant | Designed isolation/locks/constraints | Locking one entity does not guard a whole set |

These are **design suggestions**, not automatic 1–1 mappings from use case to a single mode. Final decisions depend on contention frequency, transaction duration, retry feasibility, database isolation, and other write paths.

## 39. Common misconceptions

| Claim | Accurate understanding |
|---|---|
| "`LockModeType.NONE` means the database acquires no locks." | No special lock request is made, yet DB still has lock/isolation semantics. |
| "`OPTIMISTIC` generates `SELECT FOR UPDATE`." | Optimistic usually relies on version checks, avoiding long DB locks from read time. |
| "With `@Version`, you must always specify `OPTIMISTIC`." | Hibernate normally uses version automatically for managed entity UPDATE/DELETE. |
| "`PESSIMISTIC_READ` always uses one exact shared-lock syntax." | Dialects may emit different SQL or a stronger lock. |
| "`PESSIMISTIC_WRITE` guarantees transaction-wide serializability." | It targets locked resources; broader data scopes need additional mechanisms. |
| "Hibernate Dialect always implements NOWAIT/SKIP LOCKED." | Capability depends on DBMS/version/query; hints may be unsupported. |
| "JPA READ is identical to Hibernate `LockMode.READ`." | Different namespaces and semantic histories; never match by string name. |
| "Lock timeout and query timeout are the same." | One caps lock wait; the other caps query/operation execution per config. |
| "SKIP LOCKED provides fair pagination." | Can skip rows and cause starvation; better suited for queue claiming. |
| "Locking the root locks the entire child graph." | Lock scope depends on SQL, mappings, lock scope, and DB; not recursive by default. |
| "Locks stay held until the Java Session closes." | DB locks typically follow the **transaction**; commit/rollback can release them earlier. |
| "One `SELECT FOR UPDATE` always emits one SQL statement." | Follow-on locking can generate extra statements. |
| "Locking a nonexistent ID prevents duplicate INSERTs." | Unique constraints/serialization or non-existence protection strategies are needed. |
| "Pessimistic locking eliminates all deadlocks." | Explicit locks can still deadlock; lock ordering/retries are needed. |
| "`PESSIMISTIC_WRITE` renders `@Version` useless." | Both mechanisms can coexist and enforce different contracts. |
| "Lock timeout errors are always safe to continue the transaction." | Must verify transaction state and provider/DB semantics. |
| "Passing H2 tests proves production locking is right." | Must test against the real DBMS/version and JDBC driver. |
| "`session.contains(entity)` proves a row lock was acquired." | Contains only checks persistence context membership. |
| "Dynamic SQL or caching can replace DB locks." | Optimizations do not provide locking guarantees under high concurrency. |

## 40. Workflow for designing and testing locking in a project

**Step 1 — Identify invariants.** E.g., "available is non-negative" or "each job has at most one owner at a time."

**Step 2 — Identify all write paths.** Do APIs, batch jobs, schedulers, native SQL, or other services write the same data? If so, Hibernate locks in one service may not cover all paths.

**Step 3 — Choose the lowest mechanism that is safe enough.** If one field can use atomic conditional update, try that before holding row locks. For form edits, `@Version` usually fits. For hot resource claims, pessimistic/SKIP LOCKED can help.

**Step 4 — Define transaction boundaries.** Acquire lock, check, and update inside a short-duration transaction. Never wait on network/user input inside the critical section.

**Step 5 — Check Dialect and DBMS version.** Which modes support shared locks, NOWAIT, SKIP LOCKED? How are timeouts mapped? Does the expected query shape trigger follow-on locking?

**Step 6 — Observe SQL.** Enable logging/capture in integration tests and examine statements before/after the lock request, not just the final query.

**Step 7 — Test real concurrency.** Two independent transactions/connections, synchronized via latches, verifying B waits/fails/skips properly.

**Step 8 — Test failover and errors.** Deadlocks, lock timeouts, optimistic conflicts, rollbacks, retry/idempotency, connection drops.

**Step 9 — Measure performance.** Transaction duration, lock wait histograms, deadlock rates, throughput, query plans, and indexes.

**Step 10 — Document the contract.** Record DBMS version, Hibernate version, lock mode, timeouts, SQL, and invariant tests; re-verify after version upgrades.

```mermaid
flowchart TD
    A["Concurrent operations on data"] --> B{"Can invariant be expressed in one atomic SQL?"}
    B -->|Yes| C["Conditional UPDATE / DB constraint"]
    B -->|No| D{"Low conflicts and retryable?"}
    D -->|Yes| E["@Version / optimistic locking"]
    D -->|No| F["Pessimistic locking in short transaction"]
    F --> G{"Acceptable to skip locked rows?"}
    G -->|Yes| H["Consider SKIP LOCKED"]
    G -->|No| I["WAIT / NOWAIT / timeout per use case"]
    C --> J["Test two transactions on real DBMS"]
    E --> J
    H --> J
    I --> J
    J --> K["Measure SQL, lock waits, rollbacks, and retries"]
```

## 41. Summary: a mode is an intent, Dialect is a translator, DBMS is the executor

Core takeaways when working with locking in Hibernate:

1. **JPA `LockModeType`** gives a relatively portable vocabulary to request optimistic or pessimistic locking.
2. **Hibernate `LockMode` and `LockOptions`** offer extra controls, yet depend on Hibernate version and Dialect.
3. **Optimistic locking** normally uses `@Version` and checks state/version on write, avoiding DB row locks from initial read time.
4. **Pessimistic locking** requests database locks; concrete SQL can be `FOR UPDATE`, shared-lock clauses, or varying table hints.
5. **`PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, and `PESSIMISTIC_FORCE_INCREMENT`** are not three ways to spell the same thing; they differ in lock strength and version-increment demands.
6. **NOWAIT/SKIP LOCKED/timeouts** are conditional capabilities depending on DBMS/Dialect; never assume every hint is enforced.
7. **Follow-on locking** can cause a single Hibernate query to emit multiple SQL statements to lock selected entities.
8. **Lock scope, JOINs, pagination, indexes, and isolation** shape actual lock coverage and latency.
9. **Transaction boundaries** determine DB lock hold time; `flush`, `clear`, and `close` are not equivalent to commit/rollback.
10. **Database constraints, conditional atomic UPDATEs, and `@Version`** are often indispensable alongside explicit locks to uphold business invariants.
11. **Concurrency tests on the real DBMS** are mandatory proof; SQL logs alone or H2 compatibility mode are not enough.

The most reliable mindset is: **derive locks from business invariants, inspect what SQL Hibernate translated the request into, and verify on the DBMS that concurrent transactions are truly protected as designed**. Only after completing these three steps does a Hibernate lock mode become an operable, verifiable concurrency contract rather than just an enum placed in code.
