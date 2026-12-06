# Distinguishing In-Object State from Persisted State

## 1. The Problem in the Data Lifecycle

A Java object can change in memory instantaneously, yet that change is not necessarily written to the database; even after SQL statements have executed, the transaction may still be **uncommitted** or be rolled back. This is a fundamental distinction when designing persistence.

For example, an application processing an order:

```java
Order order = repository.findById(orderId);
order.setStatus(OrderStatus.PAID);
```

After the `setStatus` line, the only guaranteed truth is: **the `order` object inside the Java process currently has `status = PAID`**. To know whether the state has been persisted, you must inspect how the repository works, whether the object is managed by an ORM, what stage the transaction is in, and whether the commit succeeded.

Ignoring these boundaries makes it easy for an application to:

- Respond "paid" even though the transaction rolled back.
- Send a confirmation email while the database record still reads "unpaid."
- Reuse an object containing stale data, overwriting another request's changes.
- Confuse having an ID or calling `save()` with data being durable after a crash.
- Return fresh information from memory while another client reading the database or a read replica still sees the old value.

Within the **data lifecycle** topic, we must track a change from the moment it arises in Java, crosses the persistence boundary, is confirmed by a transaction, and becomes data observable by subsequent reads.

## 2. Two Kinds of State to Name Precisely

### 2.1. In-Memory Object State

This is the set of field values currently held inside a specific object at a given moment:

```java
public final class Order {
    private final java.util.UUID id;
    private String status;
    private long version;

    public Order(java.util.UUID id, String status, long version) {
        this.id = id;
        this.status = status;
        this.version = version;
    }

    public void markPaid() {
        if (!"NEW".equals(status)) {
            throw new IllegalStateException("Only NEW orders can be marked PAID");
        }
        this.status = "PAID";
    }

    public java.util.UUID getId() { return id; }
    public String getStatus() { return status; }
    public long getVersion() { return version; }
}
```

Calling `markPaid()` only modifies the `Order` instance invoked. It does not automatically generate SQL, does not guarantee the database is updated, and does not change the values of other `Order` instances sharing the same ID.

The object lives on the JVM heap; when the process exits, that memory is gone. The object may also be a previously read copy that no longer matches the database because another process just committed.

### 2.2. Persisted State

This is data managed by the storage system according to configured transaction, schema, and durability rules. In a relational database, state is typically represented by one or more rows; in object storage, files, or key-value stores, corresponding write-acknowledgment mechanisms apply.

"Persisted" must be accompanied by a **specific guarantee milestone**:

1. Value created or modified in a Java object.
2. Change registered with the persistence/ORM layer.
3. SQL sent to the database or change written inside a transaction.
4. `COMMIT` confirmation received according to the database's configuration.
5. Replicated, backed up, or synchronized elsewhere under additional guarantees.

These five milestones **are not equivalent**. In most typical JDBC/JPA transactions, a successful `COMMIT` is the boundary an application uses to confirm transaction completion; durability across various failure modes still depends on database, storage, and replication configuration.

### 2.3. Comparison Table

| Aspect | In-Object State | Persisted State in Database |
|---|---|---|
| Where it lives | JVM heap, inside a specific object instance | Storage engine managing records transactionally |
| When it changes | When code assigns fields or invokes methods | When the data-access layer sends writes; becomes committed outcome only when the transaction completes |
| Visibility scope | References to that exact object | Sessions/transactions permitted to read per isolation and sync lag |
| Lifecycle | Tied to object, garbage collection, and process | Tied to storage rules, commit, retention, and recovery |
| Rollback behavior | Java does not automatically revert modified fields | Transaction can roll back uncommitted changes |
| Update conflicts | Unaware of other writers modifying data | Controllable via constraints, locks, versions, and isolation |
| Example | `order.getStatus()` returns `"PAID"` | `SELECT status FROM orders WHERE id = ?` returns status from the reading transaction's perspective |

Do not call every value held by Java the "source of truth." For order data, the transactional database is usually the **authoritative data source**; objects, caches, and read models are representations that can lag behind or diverge from that source.

## 3. Milestones Inside a Transaction

Suppose the database currently has order `O-1` with `status = NEW`.

| Milestone | Application Action | Object in JVM | Database (Write Session) | Independent Read Session, e.g., `READ COMMITTED` |
|---|---|---|---|---|
| T0 | Read order from database | `NEW` | `NEW` | `NEW` |
| T1 | Set `order.status = PAID` | `PAID` | Still `NEW` if no SQL sent yet | `NEW` |
| T2 | Send `UPDATE` in transaction | `PAID` | Has **uncommitted** change to `PAID` | Typically still sees `NEW` |
| T3a | `ROLLBACK` | Still `PAID` unless object manually restored | Reverts to `NEW` | `NEW` |
| T3b | `COMMIT` succeeds, instead of T3a | `PAID` | `PAID` committed | New read under `READ COMMITTED` typically sees `PAID` |
| T4 | Another process updates `PAID → REFUNDED` and commits | Old object still `PAID` | `REFUNDED` | New read sees `REFUNDED` |

Branches T3a and T3b are **mutually exclusive** within the same transaction. The table describes typical PostgreSQL behavior under `READ COMMITTED`; other databases, isolation levels, and read paths may yield different observations.

```mermaid
sequenceDiagram
    participant J as Java object
    participant P as Repository/ORM
    participant D as Database transaction
    participant R as Another read session

    Note over J,R: Initially status = NEW
    J->>J: setStatus(PAID)
    Note over J: Memory = PAID
    J->>P: Request data write
    P->>D: UPDATE status = PAID
    Note over D: Uncommitted change
    R->>D: SELECT under READ COMMITTED
    D-->>R: NEW
    P->>D: COMMIT
    D-->>P: Success
    R->>D: Fresh SELECT
    D-->>R: PAID
```

Key takeaways:

- **Field changed ≠ SQL executed.**
- **SQL executed ≠ transaction committed.**
- **Transaction committed ≠ every cache/replica/reader immediately observes the same value.**
- **Database rollback ≠ automatically reverting all mutated Java objects.**

## 4. JDBC: Making the Boundary Between Memory and Database Explicit

In plain JDBC, mutating a POJO does not automatically write to the database. You must explicitly write `INSERT`, `UPDATE`, or `DELETE` statements, manage transactions, and inspect results.

### 4.1. Sample Schema for Orders

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED', 'REFUNDED')),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

The `version` column indicates which committed version of the data the program read previously. Conditioning updates on `version` prevents **lost updates** when two sessions edit the same row based on an older snapshot.

### 4.2. Controlled Update and Returning Result After Commit

In this PostgreSQL example, an immutable `OrderSnapshot` helps separate intended modifications from confirmed data:

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.UUID;

record OrderSnapshot(UUID id, String status, long version) {}

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OrderSnapshot markPaid(OrderSnapshot current) throws SQLException {
        if (!"NEW".equals(current.status())) {
            throw new IllegalStateException("Order is not in NEW status");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int affected;
                try (PreparedStatement statement = connection.prepareStatement("""
                    UPDATE orders
                    SET status = 'PAID',
                        version = version + 1,
                        updated_at = now()
                    WHERE id = ? AND status = 'NEW' AND version = ?
                    """)) {
                    statement.setObject(1, current.id());
                    statement.setLong(2, current.version());
                    affected = statement.executeUpdate();
                }

                if (affected != 1) {
                    throw new IllegalStateException(
                        "Order was modified or does not exist; reload required");
                }

                // Written only within transaction. Not yet considered committed.
                connection.commit();

                // Only construct the PAID result after commit() returns successfully.
                return new OrderSnapshot(
                    current.id(), "PAID", current.version() + 1);
            } catch (SQLException | RuntimeException e) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }
}
```

This is a single simple update example, not a complete payment workflow. In production, place state rules and transactions at the appropriate service layer; when multiple tables must change together, use a **shared transaction** so the operations form an atomic unit.

Note:

- `executeUpdate() == 1` indicates the database accepted and applied the statement **within the current transaction**; it does not prove the transaction has committed.
- `commit()` returning successfully is the condition for the method to return a new snapshot.
- If `commit()` throws a network error or timeout, **the outcome may be indeterminate**: the database may have committed even though the application received no response. Do not assume "rollback definitely erased the transaction"; look up state by business/idempotency key and reconcile.
- If two callers both hold `version = 3`, the first caller updates it to `4`; the second caller gets `affected = 0` and must reload or report a conflict. Never silently overwrite with stale data.

### 4.3. What Happens If You Mutate an Object First and Then Roll Back?

```java
Order order = loadOrder();                 // status = NEW
order.markPaid();                          // status = PAID in JVM

try {
    repository.update(order);              // May throw; transaction rolls back
} catch (Exception error) {
    // order.getStatus() may still be PAID!
    // Must mark state as untrusted,
    // reload or discard the object, and handle the error.
}
```

JDBC's rollback mechanism affects the **database transaction**; it cannot automatically undo arbitrary Java field assignments. If downstream code uses this object to decide whether to ship goods or report payment success, it can make wrong decisions.

A safer design keeps objects representing **intended changes** or immutable snapshots, only publishing the new result after a successful write; when a transaction fails, reload state from the authoritative data source before continuing.

### 4.4. The Auto-Commit Case

A JDBC connection typically starts with `autoCommit = true`: each SQL statement commits individually if it completes successfully per driver/database rules. However, a business operation spanning **multiple** statements does not thereby become a single atomic transaction.

For example:

```java
// Assuming connection has autoCommit = true
decreaseStock(connection);   // Statement may already be committed
insertOrder(connection);     // If this fails, stock deduction does not roll back automatically
```

If two operations must succeed together, use `setAutoCommit(false)`, wrap them in a single transaction, and `commit()` after both succeed. In frameworks, understand where transactions are demarcated so you do not accidentally commit before business logic finishes.

## 5. ORM/JPA: Managed Objects Still Do Not Mean Durably Persisted

An ORM maps Java objects to relational data and can emit SQL automatically at certain points. This convenience also makes it easy to confuse the two kinds of state.

### 5.1. Entity Lifecycle States in JPA

| Entity State | Meaning | Persistence Takeaways |
|---|---|---|
| **New / transient** | Newly created object, not part of a persistence context | Editing fields emits no SQL |
| **Managed / persistent** | Entity currently managed by an `EntityManager` | Dirty checking may sync changes to DB on flush; not yet committed |
| **Detached** | Entity previously managed, no longer attached to current persistence context | Field edits are not tracked automatically; may hold stale data |
| **Removed** | Entity marked for deletion in the context | `DELETE` statement may not have run or committed yet |

**Managed** in JPA terminology describes **membership in a persistence context**, not a claim that the object has been durably written to disk. Calling `persist()` on a `new` object typically transitions it to managed, yet when `INSERT` executes depends on the key-generation strategy, provider, and flush timing.

### 5.2. Example of `persist`, Dirty Checking, `flush`, and `commit`

```java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    OrderEntity order = new OrderEntity();
    order.setId(java.util.UUID.randomUUID());
    order.setStatus("NEW");

    em.persist(order);              // Register entity with context
    order.setStatus("PAID");         // Mutate managed entity

    em.flush();                     // Synchronize changes to SQL
    // Database can see PAID inside the current transaction.
    // Other sessions usually do not yet; tx can still roll back.

    tx.commit();                    // Transaction commit boundary
} catch (RuntimeException error) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw error;
} finally {
    em.close();
}
```

This example assumes `OrderEntity` is a valid JPA entity with appropriate mapping and constructor. In Spring/Jakarta EE applications, the framework may manage `EntityManager` and transactions instead of manual code. Regardless of how they are managed, the distinction between object mutation, flush, and commit remains.

Concepts to keep separate:

- **`persist(entity)`:** Brings a new entity under management; does not mean the transaction has committed.
- **Dirty checking:** When a managed entity is modified, the ORM detects changes needing persistence. For detached entities, field edits are typically not synchronized automatically.
- **`flush()`:** Synchronizes pending context changes as database operations; **does not commit**. Constraint errors may surface at flush or later at commit, depending on constraint checking.
- **`commit()`:** Requests completion of the transaction; prior to commit, the provider may auto-flush depending on the flush mode.
- **`refresh(entity)`:** Reloads managed entity state from the database under current transaction semantics; can overwrite unsaved changes on the object.
- **`clear()` / `detach(entity)`:** Stops managing the entity; the Java object keeps its fields in memory, but automatic dirty checking ceases.
- **`merge(detached)`:** Copies state from a detached entity into a managed entity and returns the **managed instance**; the original detached object does not itself become managed. Merge does not resolve all concurrent update conflicts.

Repository library methods like `save()` and `saveAndFlush()` are not standard JPA commands synonymous with `COMMIT`. Check the **transaction boundary** of the framework/caller: a `save()` call running inside an outer transaction returns before that transaction commits.

### 5.3. Why "Entity Has an ID" Still Does Not Prove Commit

An ID can be:

- Generated in Java (`UUID.randomUUID()`) before any SQL is emitted.
- Allocated by a database sequence before the transaction commits.
- Assigned when `INSERT` executes inside a transaction that can still roll back.

Therefore, checking `entity.getId() != null` is insufficient to trigger an "order saved successfully" notification. You must verify the transaction outcome and guarantees from the authoritative source.

## 6. Same ID, Multiple State Representations

Even after a transaction commits successfully, multiple places can hold different states for the same ID:

```mermaid
flowchart LR
    DB[("Primary database\ncommitted")]
    ORM["Persistence context\nmanaged entity"]
    DTO["DTO / Java object\nread earlier"]
    CACHE["Application cache\nwith TTL"]
    RR[("Read replica\nwith lag")]
    VIEW["Read model / Search index\nupdated asynchronously"]

    DB -->|Read / refresh| ORM
    DB -->|Query / mapping| DTO
    DB -->|Invalidation / update| CACHE
    DB -->|Replication| RR
    DB -->|Event / CDC| VIEW
```

For instance, session A commits order `PAID` to the primary. Session B might:

- Read directly from the primary in a new `READ COMMITTED` transaction and see `PAID`.
- Still hold a previously constructed `Order` object with `status = NEW`.
- Query within a persistence context that cached the entity and see the old value, depending on the operation.
- Read a read replica that has not received all changes yet and receive `NEW`.
- Read a stale cache or search index and receive `NEW`.

**Committed** does not mean every application copy immediately observes the same value. Data visibility also depends on isolation, transaction snapshots, caches, replicas, and asynchronous synchronization.

### 6.1. Read Semantics to Choose

| Desired Behavior | Implementation Approach | Trade-offs |
|---|---|---|
| Read-your-writes | Read from primary or use session/routing mechanisms with equivalent guarantees | May reduce read-replica offload benefits |
| Consistent view across steps in one transaction | Choose suitable isolation and use connection/transaction consistently | Stronger isolation may increase contention or overhead |
| Search listings can lag by a few seconds | Search index/read model updated via events | Must communicate lag and have a resync mechanism |
| Serve popular reads very fast | Cache with TTL, invalidation, versioning | May serve stale data within a defined window |
| Accurate money/inventory/order decisions | Enforce constraints and atomic updates at the authoritative data source | May require locks, conflict handling, or waiting on commit |

Never use stale cache or DTO values as the **sole** basis for writing a change that must preserve an invariant. Protect invariants at the database write boundary using constraints, transactions, version checks, or equivalent mechanisms.

## 7. Concurrency: Object Accurate at Read Time, Stale at Write Time

Two processes reading the same row can both receive `status = NEW, version = 7`:

1. A reads order version 7 and decides to change it to `PAID`.
2. B also reads version 7 and decides to change it to `CANCELLED`.
3. A writes `PAID` and commits version 8.
4. B still holds the `NEW` object in Java. If B updates unconditionally, `CANCELLED` can overwrite A's change.

This is a form of **lost update**. Checking `status == NEW` on B's object **before** writing is insufficient because the object's state may already be stale.

### Optimistic Locking

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1,
    updated_at = now()
WHERE id = :order_id
  AND status = 'NEW'
  AND version = :version_read;
```

If `row count = 0`, the application must treat this as a conflict or a row that no longer meets the condition. Re-read to make an appropriate decision rather than "forcing the write through" by dropping the condition.

JPA supports optimistic locking via `@Version`:

```java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private java.util.UUID id;

    @Version
    private long version;

    private String status;

    protected OrderEntity() {}

    // Business methods, getters, and setters as appropriate.
}
```

With proper version support/mapping, the provider detects conflicts on update and typically throws an optimistic locking exception. Establish a clear conflict-handling strategy: return HTTP 409, prompt the user to reload, or perform bounded retries when the operation is safely repeatable.

### Pessimistic Locking and Isolation

`SELECT ... FOR UPDATE` or equivalent locking mechanisms can block other writers while the transaction remains open. The cost is lock waiting, possible deadlocks, and reduced throughput if transactions run long.

Isolation levels address different anomalies. You cannot infer from `READ COMMITTED` that all multi-row rules are safe: for aggregate conditions or cross-row constraints, analyze **write skew**, phantoms, and options such as `SERIALIZABLE`, locking, or suitable constraint design.

Common principle: **write correctness must be checked right before or within a concurrency-coordinated write operation**, not solely via the state of a previously read object.

## 8. Failures, Rollbacks, and Indeterminate Commit Outcomes

A write path must distinguish at least four situations:

| Situation | State in Java | Database State | Correct Handling |
|---|---|---|---|
| Validation fails before SQL | Draft may have been mutated | No new changes written | Do not report success; fix input |
| SQL/flush fails, transaction rolls back | Managed object/POJO may still hold new fields | Uncommitted changes discarded | Do not treat stale object as saved data; close/discard failed context, reload |
| Commit returns success | May hold new state | Transaction confirmed by DB per configured guarantees | Safe to report success; mind replica/cache lag |
| Commit timeout or connection drop | Object may have changed | **Uncertain** whether commit succeeded | Look up by stable key; avoid re-creating duplicate side effects |

When an ORM transaction fails, a persistence context still containing mutated entities may no longer be trustworthy. In real frameworks, follow rules for failed transactions and open a fresh context as appropriate; **do not** keep using stale objects as if they were synchronized with the database.

### 8.1. Why Retries Need Idempotency

Suppose a client sends an order creation request `requestId = R100`. The server commits successfully, but the network drops before returning the response. The client cannot know on its own whether it should create a new order. If it retries with a new `requestId`, it could create two orders or deduct stock twice.

Place a unique key in the database:

```sql
CREATE TABLE order_requests (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES orders(id),
    request_hash TEXT NOT NULL
);
```

A rigorous flow uses the **same request ID** across retries, stores the key and outcome in the **same transaction** as the business operation, checks the payload on duplicate request IDs, and returns the existing result. Design handling for in-flight requests, timeouts, and key retention duration. Never assume an error means no commit happened.

### 8.2. Emitting External Events After Commit

A common mistake:

```java
order.setStatus("PAID");
emailClient.sendPaidEmail(order); // Email sent successfully
repository.save(order);           // Database may fail/roll back
```

Emails do not roll back with the database; the system announced a status that may have no corresponding record.

On the other hand, sending an email **after** commit also has a gap: the database commits, then the process crashes before sending the email. A common solution is the **transactional outbox**:

1. In one transaction, update `orders` and insert an `outbox` row representing the event.
2. Commit the transaction.
3. A worker reads the outbox and dispatches the event, retrying when needed.
4. Consumers deduplicate repeated events using `event_id` or an idempotency key.

The outbox persists the business change and the **intent to emit an event** atomically in the same database. It **does not guarantee exactly-once delivery on its own**; accept at-least-once delivery and handle duplicates safely.

## 9. Designing Persistence Boundaries in Java Applications

You must answer explicitly: **When is data a draft in Java? When has it been handed to a repository? Who owns the transaction? When is success returned?**

A controllable organization:

```mermaid
flowchart TD
    I["Request / Command\nuser intent"]
    S["Domain service\nvalidate + invariant"]
    R["Repository\nSQL or ORM reads/writes"]
    T["Transaction boundary\ncommit or rollback"]
    DB[("Database\nauthoritative data source")]
    O["Response / DTO\nafter transaction outcome"]

    I --> S
    S --> R
    R --> T
    T --> DB
    T -->|"Commit succeeded"| O
    T -->|"Error or outcome unknown"| E["Reconcile / safe retry"]
```

Typical responsibilities:

- **Domain model or command:** Represents intent and business rules; mutating fields does not mean the database has updated.
- **Repository:** Reads and writes data, maps between rows and objects, and surfaces row counts, constraint violations, and optimistic locks.
- **Service/transaction boundary:** Defines which updates must commit together; verifies outcome before announcing success.
- **Database:** Enforces constraints, isolation, logging, and commit per configuration.
- **DTO/response:** Presents results to clients per the chosen consistency contract; avoid arbitrarily returning stale cached objects.
- **Outbox/integration:** Synchronizes to external systems with separate retry and reconciliation mechanisms.

### Immutable Snapshots vs. Mutable Entities

Two common design directions exist:

**Snapshot/command approach:** The domain holds inputs and the read snapshot; the repository accepts conditional commands checked by version, commits, and returns a new snapshot. Its strength is making the exact point when data counts as saved obvious. You write mapping and SQL explicitly.

**Managed entity approach:** The domain mutates a managed JPA entity; the provider tracks dirty fields and flushes. Its strength is convenient representation of rich relationships. You must carefully control transactions, fetching, flushing, versions, and detached entity cases.

Both can be right. Do not pick an approach just because it "auto-saves"; choose based on invariant complexity, update frequency, testability, and how your team maintains transactions.

### Distinguishing API Promises

A response can carry different meanings:

- **`202 Accepted`:** The system accepted the request for processing; do not claim the business operation has committed if it is still queued.
- **`200 OK` / `201 Created` after commit:** Safe to confirm the outcome once the corresponding transaction succeeded.
- **`409 Conflict`:** Appropriate when optimistic locking or state rules detect a conflict.
- **Timeout/`5xx` when commit response is lost:** Clients must not assume the operation rolled back; retry with the same key or query status.

An HTTP status is meaningful only when tied to the endpoint's **actual contract**. Returning `200 OK` before commit or before corresponding business guarantees misleads clients.

## 10. Databases Do More Than Store Field Values

Persisted data also obeys schemas, indexes, and operational policies. A Java object can hold values valid at the class level that are **invalid** in the database:

- `NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys can reject statements/commits.
- Schema migrations can add fields, change defaults, or alter data types; old objects and new rows no longer map one-to-one.
- Triggers, generated columns, or database defaults can make post-commit data differ from what Java predicted; use `RETURNING` or reload when exact values are needed.
- Database permissions and business authorization can forbid writes even after an object is mutated.
- Backups, transaction logs, and replication determine crash or infrastructure-failure recoverability; serializing an object to a file does not provide database transaction properties.

### Do Not Confuse Serialization with Business Persistence

Java serialization, JSON serialization, and mapping entities to DTOs merely produce a representation of an object at a point in time. By themselves they do not provide:

- Atomic multi-record writes.
- Uniqueness across competing requests.
- Transaction rollback.
- Recovery meeting target RPO/RTO.
- Schema upgrade management and data access control.

If choosing files or object storage over a relational database, you still must define durable write milestones, atomic replacement mechanisms, versioning, and multi-writer handling.

## 11. Testing the Boundary Between Objects and Persisted Data

The following scenarios test real behavior rather than just testing getters on a Java object.

| Test Case | Setup | Result to Prove |
|---|---|---|
| **Unsaved object mutation** | Read `NEW`; mutate field to `PAID` without calling repository or committing | Reading from the database in an independent session still returns `NEW` |
| **Flush then rollback** | Inside a JPA transaction, `persist`/mutate entity, `flush()`, then roll back | Database has no committed changes; Java object may still hold mutated values |
| **Read-your-writes** | Update inside transaction, re-read on same connection; read separately under `READ COMMITTED` | Writing session sees new value; independent session does not until after commit |
| **Two competing writers** | Two requests both read `version = 7` and attempt updates | Only the update matching the version condition succeeds; the other gets a conflict |
| **Indeterminate commit outcome** | Drop connection at commit boundary, retry with same `requestId` | No duplicate business effect; resolves existing result or state needing reconciliation |
| **Detached entity** | Read entity in closed context, mutate field outside transaction | Field edit is not auto-saved; if merged, version is handled and managed instance returned |
| **Stale cache or lagging replica** | Commit to primary, read immediately from cache/replica | Lag is observed and characterized; behavior meets consistency contract |
| **Incident recovery** | Commit a record, crash process or test DB environment, then restore | Record matches configured durability guarantees; RPO/RTO metrics measured |

When testing transactions, run verification reads on a **different connection/transaction** or open a fresh persistence context specifically for the assertion. If the same `EntityManager` caches the entity in its first-level cache, `find()` may simply return the mutated in-memory object, creating the illusion that data was persisted even when nothing committed.

Avoid tests shaped only like:

```java
order.markPaid();
assertEquals("PAID", order.getStatus());
```

That test verifies **in-memory logic**, not persistence. Write tests must independently verify SQL/constraints, transaction behavior, and observable state after commit or rollback.

## 12. Common Misconceptions

**"I called `save()`, so it must be permanently saved."** A repository method may merely register a change or write SQL inside an open transaction. Check the transaction boundary and durability guarantees.

**"Java objects get reverted when the database rolls back."** JDBC does not do this; JPA also does not guarantee restoring all object fields to pre-transaction values. Reload or discard untrusted state.

**"`flush()` equals `commit()`."** Flush syncs pending changes to the database within a transaction; rollback can still cancel them.

**"Having a primary key prevents conflicts."** A primary key identifies a row; two sessions can still read an old version and race to update that row. Use versions, locks, or suitable update conditions.

**"Once the primary commits, everywhere reads the same value."** Caches, replicas, read models, and transaction snapshots can lag behind.

**"The ORM automatically saves edits to detached objects."** Detached entities do not receive automatic dirty checking; `merge` or an explicit write must happen inside a conflict-controlled transaction.

**"Seeing data inside a transaction means the transaction is durable."** A transaction usually reads its own changes, even when uncommitted.

## 13. Self-Assessment Questions

**Question 1.** In a JPA transaction, you call `order.setStatus("PAID")` followed by `em.flush()`. Immediately afterward, another constraint causes the transaction to roll back. How can the state in the object and in the database differ?

**Question 2.** Two browser tabs both load an order at version 5. One tab saves version 6; the other submits edits based on version 5. What prevents silent data overwriting?

**Question 3.** An order-creation API called `commit()`, then the connection dropped and the client got a timeout. Should the client retry with a new request ID? Why or why not?

**Question 4.** Why might calling `entityManager.find()` in the same persistence context fail as independent proof that a modified value has committed?

**Question 5.** A direct read from the primary shows an order as `PAID`, while a UI reading from a read replica shows `NEW` for a few seconds. Is this necessarily a write failure? What design is needed if users must always see their own changes?

### Suggested Answers

1. The object may still show `PAID`, while rollback discards the uncommitted update so the database retains its pre-transaction state.
2. Optimistic locking via `version` and a `WHERE version = 5` condition, or an equivalent concurrency control mechanism; conflicts are detected so the client can reload and decide.
3. No. The commit may have succeeded; reuse the idempotency key, look up the result, and reconcile if needed.
4. JPA may return the managed entity already sitting in the first-level cache; context state must be distinguished from committed state observed by an independent session.
5. Not necessarily; asynchronous replication has lag. Post-write reads can be routed to the primary, or session-scoped read-your-writes guarantees can be implemented.

## 14. Implementation Checklist

Before announcing "data has been saved," verify:

1. Is the object a draft, DTO, POJO, managed entity, or detached entity? Could it be stale?
2. Has the write been emitted as SQL, and if so, which transaction is it in?
3. Who owns `commit()`/`rollback()`? Is an outer transaction still open?
4. On write conflicts, are constraints/row counts/versions checked with clear behavior?
5. If a timeout occurs at commit, does the system have an idempotency key and result-reconciliation path?
6. When are responses or events emitted? Do they depend on uncommitted object values?
7. Does the client read from primary, replica, persistence context, or cache? What is the data freshness contract?
8. Do schemas, migrations, access controls, backups, and durability settings align with the API's promises?

**Core Principle:** In-object state is what the Java process currently *believes or intends to change*; persisted state is what the authoritative data source has *confirmed according to transaction boundaries and durability guarantees*. By keeping these two milestones clearly distinct, you can write testable Java code, avoid lost updates, handle connection failures safely, and report accurate outcomes to users.
