# Flush Differs from Commit and Does Not Automatically End a Transaction

In Hibernate/JPA, `flush()` and `commit()` often occur close together, but they are not two names for the same action. When `flush()` runs, Hibernate synchronizes pending persistent changes into SQL within the **current transaction**. Only when `commit()` succeeds does the database confirm the changes belonging to that transaction. If the transaction rolls back, transactional changes sent to the database via flush can still be undone.

A common mistake: seeing `INSERT`, `UPDATE`, or `DELETE` in the logs right after `entityManager.flush()` and concluding that the data is committed, all other requests can see it, and the transaction has ended. None of those conclusions are automatically true.

**Core rule: flush is not commit, does not automatically end a transaction, and does not create a sub-transaction.** A transaction can have multiple flushes, and then commit successfully or roll back all transactional changes of the transaction.

This lesson explains dirty checking, flush timing, transaction isolation, rollback, `@Transactional`, `saveAndFlush()`, flush modes, and practical scenarios in Hibernate.

## 1. Three layers of responsibility: object, SQL, and transaction

Consider the `InventoryItem` entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 100)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    private long version;

    protected InventoryItem() {}

    public InventoryItem(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException("Dữ liệu không hợp lệ");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public long getVersion() {
        return version;
    }

    public void decreaseQuantity(int amount) {
        if (amount <= 0 || amount > quantity) {
            throw new IllegalArgumentException("Không đủ tồn kho");
        }
        quantity -= amount;
    }

    public void increaseQuantity(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Số lượng không hợp lệ");
        }
        quantity += amount;
    }
}
~~~

Inside a transaction:

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);
item.decreaseQuantity(3);
em.flush();
~~~

Three layers must be distinguished:

| Layer | Responsibility | Key milestone |
| --- | --- | --- |
| **Persistence context** | Holds managed entities, tracks identity, snapshots, and pending actions | When a setter is called, Java state can change before SQL |
| **Hibernate/JDBC** | Converts pending changes into SQL and executes on the connection | At flush or another synchronization point |
| **Database transaction** | Determines atomicity, isolation, and durability | At commit or rollback |

`item.decreaseQuantity(3)` modifies a Java field of the managed entity. Hibernate can detect dirty state. `em.flush()` sends the corresponding UPDATE to the database. However, the transaction manager has not been asked to commit simply because the third line executed.

~~~mermaid
flowchart TD
    A["Managed entity in persistence context"] --> B["Application modifies persistent state"]
    B --> C["Dirty checking / pending actions"]
    C --> D["flush: JDBC INSERT/UPDATE/DELETE"]
    D --> E["Database executes SQL within transaction"]
    E --> F{"End of transaction?"}
    F -->|"commit succeeds"| G["Changes are confirmed"]
    F -->|"rollback"| H["Transactional changes are discarded"]
~~~

### 1.1. Dirty checking is not commit

Hibernate tracks managed entities and compares persistent state or uses appropriate enhancement mechanisms to detect changes. If an entity is managed:

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(1);
~~~

the application usually does not need to call `persist()` or `merge()` just to save changes. Dirty checking and flush will handle it when needed.

Conversely, if the entity is already detached, modifying the detached object does not create a pending change in the current context. `flush()` does not hunt down every Java object with an ID in the application to write it to the DB.

### 1.2. Flush also handles INSERT and DELETE

Flush does not only generate UPDATEs from dirty checking. It also synchronizes scheduled operations:

~~~java
em.persist(new InventoryItem("SKU-A", 10));
em.remove(existingItem);
em.flush();
~~~

Hibernate may need to INSERT, UPDATE, DELETE, process associations, versions, and SQL ordering per the mapping. A field with `@Transient` or outside the persistent mapping is not written automatically just because flush ran.

## 2. Timeline: flush then rollback

Suppose a row initially has quantity 20:

~~~text
T0: BEGIN TRANSACTION
T1: SELECT item, quantity = 20
T2: Java decreases quantity to 17
T3: flush() → sends SQL UPDATE, current transaction sees 17
T4: Process next business step
T5: ROLLBACK
T6: New transaction re-reads: quantity = 20
~~~

Illustrative SQL for semantics:

~~~sql
BEGIN;

UPDATE inventory_items
SET quantity = 17, version = 2
WHERE id = 10 AND version = 1;

ROLLBACK;
~~~

These statements describe transaction semantics, not exact SQL Hibernate always emits. Specific `BEGIN`/`COMMIT`/`ROLLBACK` handling is managed via JPA resource-local, JTA, or the Spring transaction manager.

The decisive step is `ROLLBACK`. Executing the UPDATE within the transaction did not make it a durable record. In a database supporting transactions normally, rollback undoes uncommitted transactional changes.

### 2.1. If rollback is replaced with commit

~~~text
T0: BEGIN TRANSACTION
T1: Load item quantity = 20
T2: Change quantity = 17
T3: flush() → UPDATE in transaction
T4: Perform more work
T5: COMMIT
T6: Other transactions can see quantity = 17
~~~

Same flush, different outcome solely because the transaction ultimately committed or rolled back.

### 2.2. Two flushes are not two commits

~~~text
BEGIN TRANSACTION
  Modify A
  flush()  → SQL for A
  Modify B
  flush()  → SQL for B
COMMIT     → confirms both A and B
~~~

If COMMIT is replaced with ROLLBACK, in principle transactional changes for both A and B are undone. There is no new transaction boundary at a flush.

## 3. EntityManager.flush() with resource-local transactions

JPA provides:

~~~java
entityManager.flush();
~~~

With a resource-local transaction, code can manage:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    InventoryItem item = em.find(InventoryItem.class, itemId);
    item.decreaseQuantity(3);

    em.flush(); // Sends UPDATE, transaction has not ended.

    InventoryItem another = em.find(
        InventoryItem.class, otherItemId);
    another.decreaseQuantity(2);

    tx.commit(); // Writes remaining changes if needed, then commits.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

`flush()` does not call `tx.commit()`. After flush, entities normally remain managed, the transaction remains open, and Hibernate can continue tracking further modifications.

This snippet uses JPA **resource-local** transactions. With Spring-managed transactions or JTA, do not manually call `em.getTransaction().begin()`/`commit()` on a container-managed shared `EntityManager`; transaction boundaries are coordinated by the corresponding layer.

### 3.1. Flushing a persistence context, not "saving one field"

~~~java
InventoryItem a = em.find(InventoryItem.class, aId);
InventoryItem b = em.find(InventoryItem.class, bId);

a.decreaseQuantity(2);
b.decreaseQuantity(1);

em.flush();
~~~

Flush synchronizes applicable pending actions across the **persistence context**, not restricted to the entity modified last.

### 3.2. There is not necessarily an UPDATE on every flush

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
em.flush();
~~~

If there is no changed persistent state or pending action, Hibernate may emit no DML. Calling flush does not force the database to receive an UPDATE.

## 4. Commit usually synchronizes pending changes

In most default JPA/Hibernate workflows:

~~~java
tx.begin();

InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(2);

tx.commit();
~~~

the application does not need to call flush manually for Hibernate to write changes. When the transaction is about to commit, Hibernate/JPA can flush pending changes, and then the transaction commits.

This is a one-way relationship:

- **Commit** typically involves performing necessary flushes and then confirming the transaction.
- **Flush** only synchronizes SQL; it does not produce a commit by itself.

With special flush modes (such as Hibernate `MANUAL`), auto-synchronization behavior can differ. Do not assume every configuration auto-flushes like the default.

### 4.1. Successful flush does not guarantee successful commit

A transaction can finish flushing and still fail at commit due to deferred constraints, locks, transaction errors, or infrastructure failures. You cannot conclude "everything is durably saved" merely because `flush()` threw no exception.

### 4.2. SQL appearing in logs does not prove commit

If the log contains:

~~~text
Hibernate: update inventory_items set quantity=?, version=? where id=? and version=?
~~~

that shows Hibernate executed/prepared SQL. To know whether the transaction committed or rolled back, monitor transaction boundaries and commit outcome, not just SQL DML.

## 5. Do other transactions see newly flushed data?

Not necessarily. Data **sent to the database** and data **committed and visible to other transactions** are two different things.

Example:

~~~text
Transaction A                           Transaction B
-----------------------------------     --------------------------------
BEGIN                                   BEGIN
UPDATE quantity = 17
flush, not yet committed
                                        SELECT quantity
                                        → usually sees 20 at READ COMMITTED
COMMIT
                                        SELECT again
                                        → may see 17 depending on isolation
~~~

Under `READ COMMITTED` in many databases, a transaction does not see another transaction's uncommitted changes. With `REPEATABLE READ` or snapshot isolation, B may even continue seeing the old snapshot after A commits, until B finishes its transaction.

Details depend on database, isolation, and query type. Do not assert that all databases implement MVCC/locking identically.

### 5.1. A transaction can usually read its own flushed changes

~~~java
item.decreaseQuantity(3);
em.flush();

Number value = (Number) em.createNativeQuery("""
    SELECT quantity
    FROM inventory_items
    WHERE id = :id
    """)
    .setParameter("id", itemId)
    .getSingleResult();

System.out.println(value.intValue());
~~~

In a normal transactional database, a SELECT in the same transaction can see that transaction's own prior writes. This does **not** mean another connection sees uncommitted data.

### 5.2. Early flush can hold locks longer

SQL UPDATE at flush can acquire row locks and hold them until commit/rollback. If the application flushes and then waits on heavy computation or HTTP calls, other transactions may be blocked. Earlier flush is not always better; consider lock and transaction duration.

## 6. Rollback after flush and Java state in RAM

Suppose:

~~~java
tx.begin();

InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(1);

em.flush();
tx.rollback();
~~~

A transactional database usually rolls back the uncommitted UPDATE. However, the Java object `item` may still hold the decremented `quantity` in RAM. **DB rollback does not automatically run all Java setters in reverse.**

After rollback, the persistence context may no longer be suitable for continued use; typically you end the scope, open a new transaction/context, and re-read data when needed.

### 6.1. External side effects outside the database do not auto-rollback

The following actions are not automatically part of the DB transaction:

- Sent emails or SMS messages.
- HTTP requests to external services.
- Message publishing without transaction coordination.
- File writes outside the DB.
- Logs/telemetry.
- Allocated sequence or auto-increment IDs, depending on database.

Example:

~~~java
em.persist(order);
em.flush();

emailService.sendConfirmation(order.getId());

throw new IllegalStateException("Lỗi sau đó");
~~~

The order row can roll back while the sent email cannot be automatically recalled. **Having flushed is not proof the transaction will commit** and is not a safe default moment to trigger irreversible side effects.

If events must be published after commit, consider transaction synchronization, transactional event listeners, or a transactional outbox based on reliability requirements.

## 7. When does Hibernate flush automatically?

Hibernate usually does not flush immediately after every setter. Synchronization timing depends on **flush mode**, query type, entity state, and transaction.

Standard JPA has:

~~~java
import jakarta.persistence.FlushModeType;

em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
~~~

| Mode | Common meaning | Notes |
| --- | --- | --- |
| JPA `AUTO` | Provider synchronizes when needed to ensure query results per contract and at commit | May issue SQL before commit |
| JPA `COMMIT` | Prefers synchronizing at commit | Effect of unflushed changes on pre-commit queries is not guaranteed like AUTO |
| Hibernate `ALWAYS` | Flushes before queries per Hibernate semantics | Hibernate extension, not a JPA enum |
| Hibernate `MANUAL` | Suppresses auto-flushing, requiring explicit flush in appropriate contexts | Can drop writes if misused |
| Hibernate `AUTO` | Common mode managed by Hibernate | Depends on queries and synchronization |

`ALWAYS`/`MANUAL` belong to Hibernate-specific APIs, not values of `jakarta.persistence.FlushModeType`.

### 7.1. Queries can cause Hibernate to flush before commit

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(1);

Long count = em.createQuery("""
    SELECT COUNT(i)
    FROM InventoryItem i
    WHERE i.quantity > 0
    """, Long.class)
    .getSingleResult();
~~~

In AUTO, Hibernate may flush before the query because the query needs to see modified data in the same persistence context. However, **not every SELECT always flushes**, because the provider can determine the query does not touch modified tables or choose another synchronization timing.

With native SQL, synchronization behavior can differ between the `EntityManager` path and Hibernate `Session`, across versions, and with declared query spaces. If business logic requires DML to be sent before a raw SQL statement, explicit flush can be clearer than relying on the query to trigger auto-flush.

### 7.2. JPA COMMIT flush mode is not JDBC autoCommit

`FlushModeType.COMMIT` adjusts the provider's synchronization schedule. It does **not** enable JDBC auto-commit per SQL statement. Do not confuse it with `Connection.setAutoCommit(true)` or assume `flush()` commits when flush mode is COMMIT.

## 8. When is calling flush manually useful?

### 8.1. Detecting certain constraint errors early

If the database has a unique constraint on `sku`:

~~~java
em.persist(new InventoryItem("SKU-EXISTING", 10));
em.flush();
~~~

When Hibernate executes the INSERT, the database can report a duplicate key immediately at flush. This helps avoid executing expensive subsequent business steps before knowing the data is invalid.

However, errors may still appear only at commit if the database uses deferred constraints or transaction-level checks. A successful flush does not replace the commit outcome.

**If flush fails, you usually must roll back and end the current persistence context**, rather than catching the error and arbitrarily continuing writes in the same transaction.

### 8.2. Reading back trigger-generated values

Suppose a database trigger computes tax after updating an invoice:

~~~java
invoice.updateAmount(newAmount);

em.flush();          // Sends UPDATE, trigger can run.
em.refresh(invoice); // Re-reads generated tax_amount.
~~~

Flush pushes changes to the DB; refresh reads persistent state from the DB back into the managed entity itself. If Hibernate supports an appropriate generated-value mapping, manual refresh may not be needed.

### 8.3. Custom SQL needing newly modified data

If a native query needs a newly INSERTed row within the same transaction:

~~~java
em.persist(order);
em.flush();

em.createNativeQuery("""
    UPDATE order_statistics
    SET order_count = order_count + 1
    WHERE account_id = :accountId
    """)
    .setParameter("accountId", accountId)
    .executeUpdate();
~~~

Flush forces pending SQL to be sent before the native command. This is only an ordering example, not suggesting production statistics should use this update pattern without considering concurrency, triggers, or aggregation architecture.

### 8.4. Batch processing and memory management

~~~java
for (int i = 0; i < records.size(); i++) {
    em.persist(records.get(i));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
~~~

`flush()` sends pending SQL; `clear()` detaches managed entities so the context does not grow excessively. However, **there is no commit at every 50th mark** if the loop remains inside one transaction.

If each batch of 50 must commit independently, design independent transaction boundaries per batch, handle partial success, and support idempotent retries.

## 9. Spring Data JPA: saveAndFlush is not commit

Spring Data JPA provides operations such as:

~~~java
repository.save(entity);
repository.flush();
repository.saveAndFlush(entity);
~~~

| API | Purpose | Independently commits when an outer transaction exists? |
| --- | --- | --- |
| `save(entity)` | Persists or merges depending on new-entity detection | No |
| `flush()` | Synchronizes context with database | No |
| `saveAndFlush(entity)` | Save then flush | No |
| `EntityManager.flush()` | Flushes context | No |
| Transaction manager commit | Successfully ends the current transaction | Yes if it owns that transaction |
| Transaction manager rollback | Cancels uncommitted transactional changes | Does not commit |

If calling a repository method **outside an outer service transaction**, Spring Data may open its own transaction for the write method and commit when that method finishes. But inside a `@Transactional` service, `saveAndFlush()` participates in the **currently open transaction**, without creating a nested commit.

### 9.1. Example of service rollback after saveAndFlush

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void createThenFail() {
        repository.saveAndFlush(
            new InventoryItem("SKU-NEW", 10)
        );

        throw new IllegalStateException("Buộc rollback");
    }
}
~~~

With Spring's default rollback policy for unchecked exceptions and a genuinely managed transaction, the `SKU-NEW` row is not committed. The fact that `saveAndFlush()` already sent SQL does not alter transaction atomicity.

If the service catches and swallows the exception, the transaction may proceed to commit depending on rollback-only state and configuration; do not assume "any error guarantees rollback" when code intentionally swallows errors.

### 9.2. saveAndFlush does not keep an object managed forever

If `save()` takes the `merge()` branch for a detached entity, the returned value may be a managed counterpart different from the passed-in object. When the transaction/context ends, that object can also become detached.

This is separate from flush/commit: **object identity and transaction boundaries are two independent axes**.

### 9.3. @Transactional(readOnly = true) can change flush behavior

In some Spring + Hibernate integrations, `readOnly = true` optimizes by setting a different flush mode or dirty-checking behavior. If business logic genuinely needs writes, use an appropriate write transaction; do not try to call flush to bypass read-only intent.

How strongly the database enforces read-only also depends on driver and transaction manager; it is not an identical guarantee across every configuration.

## 10. Multiple flushes and one commit in Spring

A service can do:

~~~java
@Transactional
public void moveStock(Long fromId, Long toId, int amount) {
    InventoryItem from = em.find(InventoryItem.class, fromId);
    InventoryItem to = em.find(InventoryItem.class, toId);

    from.decreaseQuantity(amount);
    em.flush(); // UPDATE at debit step.

    to.increaseQuantity(amount);
    em.flush(); // UPDATE at credit step.

    // When the method finishes successfully:
    // Spring transaction manager proceeds to commit.
}
~~~

Both flushes remain in the **same transaction**. If a later step throws an exception causing the transaction to roll back, both transactional changes are undone.

Do not insert flushes to "lock in" individual steps thinking the first step becomes irreversible. For real inventory/money transfers, you must also handle concurrency with `@Version`, locking, transaction isolation, and proper validation.

### 10.1. Independent commits require independent transactions

If the real requirement is:

~~~text
Transaction A → COMMIT
Transaction B → COMMIT or ROLLBACK independently
~~~

two real transactions must be designed. Spring offers `REQUIRES_NEW` propagation under suitable proxy/transaction-manager conditions, though you must watch for self-invocation, connection pools, the inner transaction not seeing uncommitted outer transaction changes, and partial outcomes.

**Do not use `REQUIRES_NEW` merely as a substitute for flush.** It changes business atomicity and can sometimes cause data inconsistency.

## 11. JDBC batching and frequent flushing

Hibernate can group statements into a JDBC batch if mapping, driver, and configuration allow, for example:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

If code writes:

~~~java
for (InventoryItem item : items) {
    em.persist(item);
    em.flush();
}
~~~

then each flush can forfeit the opportunity to batch multiple operations together. Flushing at a reasonable batch size can reduce round-trips and limit memory.

However, `GenerationType.IDENTITY` typically demands early INSERTs to retrieve IDs, which can restrict batching. When optimizing performance, observe actual SQL and JDBC behavior rather than just counting `flush()` calls.

### 11.1. Do not infer SQL order from setter order

Hibernate has an action queue and can order operations to satisfy FKs/mappings and optimize batching. A series of `persist()` calls followed by flush does not necessarily emit INSERTs verbatim in Java line order.

If native SQL depends on an inserted row, establish an intentional synchronization point and respect database constraints.

## 12. IDENTITY can INSERT before an explicit flush

With:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

Hibernate usually needs an INSERT for the database to assign the generated ID. In some contexts it may execute INSERT early without waiting for a developer-invoked `flush()`.

With `SEQUENCE`, Hibernate can request a sequence number before INSERT. Even if the ID is already populated, **you cannot conclude the transaction has committed**.

After rollback, an allocated ID may remain in the Java object and sequences do not rewind, even though the row was never committed. That is not a sign the database still holds the new row.

## 13. Errors at flush and at commit

Errors that can arise when SQL executes:

- Unique, not-null, check, or foreign key constraint violations.
- Data incompatible with SQL column types.
- Optimistic locking: version mismatch.
- Deadlocks, lock timeouts, or JDBC errors.
- Trigger/stored procedure failures.

Errors can appear at `flush()` because that is when SQL is sent. However, deferred constraints or transaction-level errors may only appear at `commit()`. Therefore **a successful flush does not prove commit will certainly succeed**.

### 13.1. Do not arbitrarily continue a transaction after a flush error

~~~java
try {
    em.flush();
} catch (PersistenceException ex) {
    // DO NOT ignore and keep using EntityManager
    // as if the transaction were still completely valid.
}
~~~

After a database/persistence error, the transaction may already be marked rollback-only and the context may be inconsistent. The normal path is to roll back, end the scope, and create a new transaction/persistence context when needed.

### 13.2. Optimistic locking happens when DML is checked

With `@Version`, Hibernate may emit an equivalent UPDATE:

~~~sql
UPDATE inventory_items
SET quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If another transaction changed the version, Hibernate can detect the conflict when the SQL UPDATE runs or at flush/commit depending on the mechanism. Flushing early can surface the error earlier, **not reconcile** the conflict.

## 14. Difference between flush and refresh

An easily confused pair:

~~~java
em.flush();         // From persistence context down to DB.
em.refresh(item);   // From DB up to managed item.
~~~

For example, if the database has a trigger computing `updated_at`:

~~~java
item.decreaseQuantity(1);
em.flush();          // Sends UPDATE so trigger runs.
em.refresh(item);    // Reloads updated_at from DB.
~~~

Flush does not automatically pull every trigger-modified value back into the Java object. Refresh can help when fresh state must be read immediately, though it can overwrite unflushed edits. Appropriate generated-value mappings are sometimes better than manual refresh.

## 15. Flush and cascade

Example relationship:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

When persisting `Order`, cascade can schedule INSERTs for `OrderLine`s. When removing a child from the collection, orphan removal can schedule DELETE. Flush sends SQL for the scheduled operations.

However:

- Persist parent/child, flush, then roll back → uncommitted transactional INSERTs can be undone.
- Delete parent/child, flush, then roll back → uncommitted transactional DELETEs can be undone.
- Transaction rollback does not automatically restore all Java objects and associations in memory.

Cascade governs which ORM operations propagate; commit/rollback governs the transaction outcome, not the number of flushes.

## 16. Transaction boundaries and external side effects

A risky code pattern:

~~~java
@Transactional
public Long placeOrder() {
    Order order = new Order();
    em.persist(order);
    em.flush();

    remotePaymentService.charge(order.getId());

    return order.getId();
}
~~~

If remote payment succeeds but committing the Order fails, external payment may have occurred while the database never confirms the order.

Conversely, a slow remote call after flush can hold DB locks/connections for a long time. Integration must be designed for the business domain using idempotency, outbox, sagas, or after-commit handling; **do not treat flush as a distributed transaction commit point**.

## 17. Observing flush and transactions in Hibernate

In Hibernate 6 and Spring Boot, development logging can be enabled:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

The bind logger can expose sensitive data; use it only in secure environments.

To analyze a request, observe all of:

1. When the transaction begins.
2. Which entities are managed and which fields changed.
3. Whether SQL fires on explicit flush or auto-flush.
4. Whether JDBC batching or generated IDs are involved.
5. Whether the transaction commits, rolls back, or is marked rollback-only.
6. Under what isolation level other requests read data.

SQL logs alone only show DML activity, not that the transaction definitely committed.

## 18. Misconceptions to avoid

| False claim | Accurate statement |
| --- | --- |
| "Flush is commit." | Flush sends SQL; commit confirms and ends the transaction. |
| "Flush automatically ends the transaction." | The transaction remains open until commit/rollback. |
| "Two flushes are two transactions." | Multiple flushes can occur inside a single transaction. |
| "Rollback only cancels changes after the last flush." | Rollback cancels uncommitted transactional changes of the entire transaction. |
| "Seeing SQL UPDATE means data is durable." | DML may still be uncommitted or later rolled back. |
| "Having an ID means the insert committed." | IDs can be allocated before commit. |
| "saveAndFlush always commits." | Inside an outer transaction, it flushes without an independent commit. |
| "Flush processes only the last modified entity." | Flush synchronizes pending actions across the persistence context. |
| "AUTO flushes after every setter." | Hibernate normally batches changes; queries/commit can trigger flush. |
| "Every query flushes." | Depends on flush mode, query spaces, and API path. |
| "If flush succeeds, commit cannot fail." | Some failures can still occur at commit. |
| "After flush, other transactions see the data." | Depends on commit and isolation. |
| "Rollback reverts Java objects to old values." | DB rollback does not run setters backward. |
| "Flush brings all new trigger values into the entity." | Generated mapping or refresh may be needed. |
| "To commit every 100 records, flush every 100." | Separate transaction boundaries are needed to commit per batch. |

## 19. Decision checklist for manual flush

Before inserting `em.flush()`, answer:

1. **Who manages the current transaction?** JPA resource-local, JTA, or Spring?
2. **Is there a reason SQL needs to run early?** Constraint checks, triggers, dependent native queries?
3. **Can it wait until commit flush?** If no intermediate result is needed, that is usually simpler.
4. **Do other entities in the context have pending changes?** Flush may send them too.
5. **If flush fails, how does the service roll back?** Do not keep using a corrupted context.
6. **If a later part fails, will the whole transaction roll back?** Understand Spring's rollback policy.
7. **Are there emails, SMS, or external API calls?** They do not automatically roll back.
8. **Is an actual commit needed at this point?** Create a transaction boundary then, do not substitute flush.
9. **Will locks be held too long after flush?** Consider throughput and deadlocks.
10. **Will frequent flushes break batching?** Tune to the workload.
11. **Does isolation expose uncommitted data to other transactions?** Do not infer from SQL logs alone.
12. **Are you confusing `saveAndFlush()` with commit?** Check the outer transaction.

## 20. Practice exercises

### Exercise 1 — Flush then rollback

Suppose initial quantity is 10:

~~~java
tx.begin();

InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(2);

em.flush();
tx.rollback();
~~~

In a new transaction, what is `quantity` if no other transaction interferes? Why does seeing UPDATE in logs not prove durable storage?

### Exercise 2 — Two flushes and one commit

~~~java
tx.begin();
updateA();
em.flush();
updateB();
em.flush();
tx.commit();
~~~

How many transactions are there? If commit fails and the transaction rolls back, what happens to A and B?

### Exercise 3 — Spring Data JPA

~~~java
@Transactional
public void createAndFail() {
    repository.saveAndFlush(
        new InventoryItem("SKU-X", 10)
    );
    throw new IllegalStateException("Failure");
}
~~~

With default rollback for unchecked exceptions, is row `SKU-X` committed? What might differ if calling the repository outside an outer transaction?

### Exercise 4 — AUTO flush and query

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.decreaseQuantity(1);

Long count = em.createQuery("""
    SELECT COUNT(i)
    FROM InventoryItem i
    WHERE i.quantity > 0
    """, Long.class).getSingleResult();
~~~

Explain why Hibernate may flush before the query. Does running the query mean the transaction committed?

### Exercise 5 — Error at flush

An INSERT violates a unique constraint. After an error at `em.flush()`, is it safe to catch the exception and keep using the `EntityManager` and commit? Why or why not?

### Exercise 6 — IDENTITY

An entity receives a generated ID after `persist()`, then the transaction rolls back. Does having the ID prove the row committed? Why does INSERT sometimes run before an explicit `flush()`?

### Exercise 7 — Money transfer

In one transaction, A is debited 100,000 VND, flushed, B is credited 100,000 VND, and then an exception causes a rollback. Why are both transactional updates undone? What risk arises from sending an SMS after flush but before commit?

### Exercise 8 — Batch processing

A job writes 10,000 rows, flushing and clearing every 100 while keeping one transaction around the whole job. An error at row 9,000 causes rollback. How many rows were committed? What must change to commit every 100 records?

### Hints

- **Exercise 1:** Quantity remains 10 after rollback, assuming a transactional DB and no other modifying transaction.
- **Exercise 2:** One transaction; both A and B share the final commit/rollback outcome.
- **Exercise 3:** The row does not commit on properly configured rollback; a repository opening its own transaction outside an outer scope can commit at method end.
- **Exercise 4:** AUTO can synchronize needed changes before the query; queries do not commit by themselves.
- **Exercise 5:** Usually you must roll back and use a new context/transaction after a persistence failure.
- **Exercise 6:** Having an ID before commit does not guarantee durable data; IDENTITY may need INSERT to fetch the ID.
- **Exercise 7:** Rollback undoes both transaction changes, whereas an external SMS is not automatically recalled.
- **Exercise 8:** Zero rows from that transaction commit if the whole transaction rolls back; design per-batch transactions to commit in chunks.

---

**Takeaway:** `flush()` **synchronizes persistent changes into SQL within the current transaction**; `commit()` **confirms and ends the transaction**; `rollback()` **discards uncommitted transactional changes**. A transaction can flush multiple times, SQL can appear before commit, and a successful flush can still be rolled back. To ensure atomicity and durability, understand and manage **transaction boundaries**, not merely flush calls or SQL logs.
