# Treating In-Object Data as Persisted Data

A Java service creates an Order object, assigns the status CONFIRMED, calls `repository.save(order)`, and then returns a success status. The screen displays CONFIRMED because the object in RAM has changed. However, if the transaction later rolls back, the INSERT statement has not been flushed yet, or an optimistic-lock conflict occurs at commit time, **the database may have never saved the CONFIRMED status**.

This is a common design pitfall: **equating the state of an in-memory object with the durable state of the storage system**. This pitfall occurs with plain Java objects, DTOs, JDBC, JPA/Hibernate, Spring Data, other ORMs, caches, and asynchronous processing systems. It is especially dangerous when a subsequent decision relies on the "already saved" assumption to send an email, charge money, publish an event, return HTTP 200, or allow the user to proceed.

This lesson belongs to the **Design Pitfalls** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. The content combines thinking about data modeling, transactions, indexes, concurrency, connection errors, schema evolution, security, backups, and performance to show how to distinguish **intended value**, **sent command**, **committed transaction**, and **data observed from a specific read path**.

> **Principle:** A modified field in Java is not proof that SQL ran; completed SQL execution is not proof that COMMIT succeeded; a successful COMMIT at the authoritative source does not guarantee that all replicas/caches have caught up.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish object state, persistence context state, executed SQL statements, uncommitted transactions, and committed data.
- Explain the roles of `persist()`, `save()`, `flush()`, dirty checking, `detach()`, `merge()`, and `@Transactional` in JPA/Spring.
- Identify which point in the write workflow can be considered complete under the application contract.
- Distinguish a successful Java call, a successful JDBC operation, and a confirmed COMMIT result.
- Recognize cases where an object has a new ID/version/value but the database has not persisted it or has persisted a different value.
- Handle rollbacks, constraint errors, optimistic locking, lost updates, transaction propagation, and ambiguous commits.
- Distinguish the authoritative data source from entities/DTOs/caches/read replicas; explain why a read-after-write may return stale data.
- Design APIs, outbox/idempotency, transaction tests, and verify persisted data without trusting the held object.
- Build a code review checklist to prevent triggering side effects based on state that exists only in memory.

## 2. First Example: Changing an Object's Value Does Not Mean the DB Value Changed

Suppose an Order has the status PENDING in PostgreSQL. A Java method might do:

~~~java
Order order = repository.findById(orderId).orElseThrow();
order.setStatus(OrderStatus.CONFIRMED);

return order.getStatus(); // CONFIRMED in the object.
~~~

The last line proves the **getter** returns CONFIRMED. It does not by itself prove:

- Is the object currently managed by JPA or is it detached?
- Is the method inside a write transaction allowed to commit?
- Did dirty checking detect the change?
- Did the ORM send an UPDATE yet?
- Did the UPDATE match the right row, version, and tenant?
- Do constraints or triggers allow the update?
- Did COMMIT finish?
- Is another GET request reading from the primary or a replica/cache?
- After the write, did the database apply defaults, triggers, or conversions that make the stored data differ from the object?

**An object is a point-in-time data representation within a single process. A database is a storage system with its own transactions, constraints, and lifecycle.**

### 2.1. Conditions to Verify at Each Boundary

| Step | What Can Be Affirmed | What Remains Unproven |
|---|---|---|
| Constructor/setter completes | Field in the object has been assigned | Any INSERT/UPDATE execution |
| Calling `repository.save()` | Asked the persistence layer to process | Any SQL execution or durable COMMIT |
| JPA `flush()` completes | Pending SQL statements were sent/executed within the context | Transaction committed or replicas see the data |
| JDBC `executeUpdate()` returns row count | Statement processed by the DB within the transaction scope | Outer transaction committed |
| Transaction COMMIT confirmed | Data committed on the write source per the system's durability policy | All caches/replicas are synchronized |
| GET from replica returns new value | That specific replica/query observed the change | All other read sources have caught up |
| GET from cache returns new value | That entry holds the new value per cache behavior | Cache is the business source of truth |

This is a **chain of evidence**, not synonyms for "saved".

## 3. Two Timelines: Object in RAM vs. Transaction State

Consider an Order update operation:

~~~mermaid
sequenceDiagram
    participant U as Application Service
    participant O as Java Object
    participant E as ORM / JDBC
    participant D as PostgreSQL primary
    U->>O: setStatus(CONFIRMED)
    Note over O: Getter returns CONFIRMED
    U->>E: save() or dirty checking
    E->>D: UPDATE on flush/execute
    D-->>E: Statement OK (not yet COMMIT)
    U->>E: Commit transaction
    E->>D: COMMIT
    D-->>E: COMMIT OK
    Note over D: Committed state
~~~

From the moment the setter runs until COMMIT finishes, the object may hold the new value while the database has not committed that value yet.

### 3.1. Rollback After the Object Has Changed

~~~text
T0: PostgreSQL orders.status = PENDING (committed)
T1: Java order.status = CONFIRMED
T2: Flush UPDATE -> DB processes inside uncommitted transaction
T3: Next step throws exception -> ROLLBACK
T4: PostgreSQL orders.status = PENDING
T5: Java object still holds CONFIRMED if the caller still holds a reference
~~~

An object held in RAM **does not automatically revert to its old state** whenever a transaction rolls back. This state should not be reused to draw conclusions about the database; with JPA, a failed transaction can leave the persistence context unsuitable for further writes, requiring it to be closed/cleared and reloaded per its lifecycle.

### 3.2. An Object in RAM Can Be Newer or Older Than the DB

- **Newer but not durable:** the application assigns a new status, not yet committed.
- **Older than the DB:** another transaction updates the row after our object was read.
- **Different from the DB:** triggers, defaults, generated columns, or DB conversions make the stored value differ from the original object.
- **No corresponding DB row:** object was only just created, or row is uncommitted/rolled back.
- **Not authorized to read/write:** object holds an ID from another tenant, which proper SQL must block access to.

Do not label every case "stale cache"; the root cause may be JPA lifecycle, transactions, concurrency, or data transformations.

## 4. Plain Java Objects and DTOs Have No Persistence Magic

In plain JDBC, a POJO does not automatically generate SQL:

~~~java
public final class Product {
    private UUID id;
    private BigDecimal price;

    public Product(UUID id, BigDecimal price) {
        this.id = id;
        this.price = price;
    }

    public UUID getId() { return id; }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
~~~

Example:

~~~java
Product product = new Product(
    UUID.randomUUID(), new BigDecimal("10.00")
);
product.setPrice(new BigDecimal("15.00"));

// Only an in-memory change; JDBC does not run UPDATE.
assertEquals(new BigDecimal("15.00"), product.getPrice());
~~~

If Product is then returned over HTTP, JSON might show `price=15.00` while the database has no product yet or still stores `10.00`. A valid write command with a connection/transaction is required, along with checking the committed result.

### 4.1. In-Memory Map/Fake Repositories Do Not Prove the Database

~~~java
Map<UUID, Product> inMemory = new HashMap<>();
inMemory.put(product.getId(), product);

product.setPrice(new BigDecimal("99.00"));
assertEquals(
    new BigDecimal("99.00"),
    inMemory.get(product.getId()).getPrice()
);
~~~

The map holds the **same object reference**, so without any update method, the value read from the map has already changed. This is a common flaw in fake repository unit tests: the test passes due to RAM aliasing, not because the persistence adapter saved properly.

When SQL, mapping, constraints, and transactions need to be tested, integration tests against the corresponding DB must be used; fakes should only test logic within the scope they actually simulate.

### 4.2. An Object Containing a UUID Does Not Prove the Row Exists

The application can assign a UUID before INSERT:

~~~java
UUID id = UUID.randomUUID();
Product product = new Product(id, new BigDecimal("10.00"));
~~~

This ID is an intended identifier, **not a confirmation receipt that the row has committed**. Similarly, an ORM assigning a generated ID may require executing INSERT early depending on the ID strategy, yet it does not guarantee the transaction has committed. Do not equate `ID != null` with "entity exists durably".

## 5. JDBC: `executeUpdate()` and COMMIT Are Two Separate Milestones

In JDBC, explicit write statements execute when calling `executeUpdate()` or an equivalent API; however, the transaction boundary still determines durability.

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement stmt = connection.prepareStatement(
            """
            UPDATE products
            SET price = ?, version = version + 1
            WHERE tenant_id = ? AND id = ?
              AND version = ?
            """)) {
        stmt.setBigDecimal(1, new BigDecimal("15.00"));
        stmt.setLong(2, tenantId);
        stmt.setObject(3, productId);
        stmt.setLong(4, expectedVersion);

        int changed = stmt.executeUpdate();
        if (changed != 1) {
            connection.rollback();
            throw new IllegalStateException(
                "Not found or optimistic-lock conflict"
            );
        }
    }

    // By here UPDATE has executed inside the transaction.
    // If an error occurs before COMMIT, it is not yet considered saved.
    connection.commit();
}
~~~

This snippet focuses on the statement/COMMIT distinction; a production implementation needs rollback on every error branch, exception-suppression protection, and pool-aware connection lifecycle management.

### 5.1. When `autoCommit=true`

In normal JDBC auto-commit mode, a successful statement is committed by the DB per connection/driver semantics, but:

- Do not assume a sequence of multiple statements becomes an atomic transaction just because each statement auto-commits.
- Do not call a multi-step business batch successful if the second step fails after the first step already auto-committed.
- Account for the difference between a SQL statement executing successfully and the HTTP response reaching the client.
- If a network error occurs while confirming the result, the outcome of the operation may be unknown.

### 5.2. Affected Row Count Is Limited Evidence

A value of `1` from `executeUpdate()` can prove one row matched the condition and the statement took effect within the transaction. It does not prove all other steps committed. A value of `0` could mean not found, stale version, wrong tenant, or deleted state. The repository contract must state clearly whether it distinguishes those causes.

## 6. JPA: Entities Have Multiple States, Not Every Object Is Tracked

JPA/Hibernate lets Java work with rows as entities and provides dirty checking. However, the ORM can only synchronize automatically under specific conditions.

### 6.1. Entity States to Distinguish

| JPA State | Meaning | Does a Setter Change the DB? |
|---|---|---|
| New/transient | New object, not yet managed by a persistence context | No; must call persist or an appropriate save flow |
| Managed/persistent | Object belongs to an active persistence context | Changes may be dirty-checked and flushed |
| Detached | Object has left the context, e.g., transaction/session ended | Setters are not auto-flushed by the old context |
| Removed | Entity marked for deletion in the context | DELETE is usually emitted on flush; still requires commit |

Common lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Transient: new Entity()
    Transient --> Managed: persist()
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge() returns managed copy
    Managed --> Removed: remove()
    Removed --> [*]: DELETE on flush and COMMIT
~~~

This simplified diagram illustrates the lifecycle; persist/merge/remove have their own preconditions and exceptions, and cascades/transactions can affect entity graph state.

### 6.2. Managed Entities and Dirty Checking

JPA service example:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;

    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
}
~~~

~~~java
@Service
public class OrderService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void confirm(UUID id) {
        OrderEntity order = em.find(OrderEntity.class, id);
        if (order == null) {
            throw new NoSuchElementException();
        }

        order.setStatus(OrderStatus.CONFIRMED);
        // Managed entity: dirty checking can schedule UPDATE.
        // No need to call save() just for the ORM to detect managed changes.
    }
}
~~~

Given an active transaction, a provider configured to flush changes, a method invoked through a Spring proxy, and no rollback, JPA can automatically emit UPDATE on flush/commit. Even so, **the setter line does not directly equal an UPDATE**. Before the transaction interceptor commits successfully, the method body may have finished while the business operation is not yet complete.

Do not assume every setter on every object is dirty-checked. The object must actually be managed in the right active context and the changed mapping must be recognized by the provider.

### 6.3. Detached Entities Do Not Auto-Write to the Database

~~~java
OrderEntity order = loadOrderInPreviousTransaction(orderId);
// By here the old transaction/context has ended; order may be detached.
order.setStatus(OrderStatus.CONFIRMED);

// No persistence context automatically flushes this change.
return order;
~~~

A DTO layer mapped from an entity has even fewer ties: changing a DTO only changes a data object.

The right fix is not always calling `save()` on arbitrary objects: usually you should open a transaction, load the authoritative entity inside the transaction, validate business preconditions and then mutate the managed entity, or use a conditional UPDATE statement.

### 6.4. `merge()` Does Not Make the Input Object Managed

According to JPA, `merge()` copies the state of a detached entity onto a managed instance and returns that managed instance; the input object remains detached:

~~~java
OrderEntity detached = loadOrderEarlier(orderId);
detached.setStatus(OrderStatus.CONFIRMED);

OrderEntity managed = entityManager.merge(detached);
// managed is the returned instance meaningful to the persistence context.
// detached does not automatically become managed.
~~~

Indiscriminate use of `merge()` can overwrite multiple fields with stale previously loaded state, depending on mapping and provider. For applications with partial updates, loading the current row/expectedVersion and applying a conditional command is usually clearer than sending a whole old detached entity to merge.

**Check the version:** `@Version` and optimistic-lock conflicts can detect a stale entity, though the error may surface at flush/commit, not necessarily right at the `merge()` call.

## 7. `persist()`, `save()`, `flush()`, `commit()`: Four Distinct Events

### 7.1. `persist()` Asks the ORM to Manage a New Object

~~~java
OrderEntity order = new OrderEntity(...);
entityManager.persist(order);
~~~

It marks the entity to be managed and schedules/executes INSERT depending on provider, ID generation strategy, and flush mode. In some cases, INSERT may execute early to obtain an ID (e.g., IDENTITY); in other cases, no SQL runs until flush.

Do not write tests assuming **every** `persist()` has never emitted INSERT; nor claim `persist()` has always executed INSERT and COMMIT.

### 7.2. Spring Data `save()` May Call `persist` or `merge`

With Spring Data JPA, `save(entity)` may determine whether an entity is new/existing to invoke `persist` or `merge` based on its newness-detection mechanism and repository implementation. A `save` call is not a storage transaction independent of the current transaction:

~~~java
@Transactional
public void change(UUID id) {
    OrderEntity order = orders.findById(id).orElseThrow();
    order.setStatus(OrderStatus.CONFIRMED);
    orders.save(order); // Often unnecessary for dirty checking of a managed entity.
    // Method body may finish before the outer transaction COMMITs.
}
~~~

Even if `save()` throws no exception, an outer transaction can still roll back due to a subsequent step. If `save()` is called outside a transaction, the repository method may wrap itself in a transaction depending on Spring Data configuration; that is a **different contract** to verify, not infer from the name `save`.

### 7.3. `flush()` Synchronizes Pending SQL, Not Commit

~~~java
@Transactional
public void create() {
    entityManager.persist(newOrder);
    entityManager.flush(); // Can detect constraint or lock conflicts.
    // If an exception is thrown here or the transaction rolls back later, not committed.
}
~~~

JPA FlushMode, the provider, and certain queries can trigger an auto-flush before commit. Therefore:

- Do not claim SQL only runs at the exact moment of COMMIT.
- Do not claim SQL **has** run simply because an entity holds new values.
- Flush can throw constraint/optimistic locking/DB connectivity errors.
- A successful flush only proves pending SQL was processed up to that point inside the transaction, not durability.
- To prove a transaction committed, verify **outside** the finished transaction.

### 7.4. Flushing Then Rolling Back Still Persists Nothing

~~~text
BEGIN
  INSERT orders(id=O1, status=PENDING)
  FLUSH -> INSERT succeeds
  UPDATE inventory ... -> violation
ROLLBACK
SELECT O1 from new connection -> no row
~~~

Any method returning before the outer transaction completes must not claim "durably saved" based solely on flush.

### 7.5. `saveAndFlush()` Does Not Guarantee Commit Either

The name `saveAndFlush` in Spring Data JPA refers to early flushing within the transaction. If an outer transaction is active, it is **not an independent COMMIT command**. It can help surface constraint errors early, but must not be used as a guarantee that data is safely persisted.

### 7.6. IDs, Versions, and Generated Fields Can Mislead

| Observation in Java | What May Have Happened | How to Verify |
|---|---|---|
| Entity has a new ID | ID assigned in app/sequence before commit | Read the row after commit from authoritative source |
| Entity version incremented | Provider incremented on flush or per update version | Confirm committed version and optimistic lock |
| `@CreationTimestamp` has a value | Provider/DB generated timestamp | Inspect field after commit and timezone |
| DB DEFAULT has a value | Applied only if SQL omits column, statement-dependent | RETURNING/refresh or readback per contract |
| Trigger adjusts total/status | DB may alter the sent value | Read the DB-confirmed value |
| UUID appears in HTTP response | May be an intended ID, no durable row yet | Transaction boundary + readback |

Do not use an entity having a valid ID as the oracle of persistence correctness.

## 8. Spring `@Transactional`: Method Return Does Not Necessarily Mean Transaction Complete

A Spring transaction proxy typically opens a transaction before entering the method, invokes the body, and then commits or rolls back after the body finishes. This leads to an important distinction:

~~~text
Caller
  -> Transaction Proxy starts transaction
     -> Service method body
        -> entity.setStatus(...)
        -> return result from body
     -> Proxy flush/COMMIT
  -> Caller receives result if proxy commits successfully
~~~

If the method is invoked through a proxy with a new transaction owned by the proxy, the **caller** normally receives the result after the proxy completes commit. However, **code inside the method body**, mistimed callbacks, or an outer transaction can still see the result before commit.

### 8.1. Transaction Joining an Outer Scope

~~~java
@Transactional
public void checkout(UUID orderId) {
    confirmOrder(orderId); // Operation nested in outer transaction.
    callSomethingThatCanFail(); // May cause the entire transaction to roll back.
}
~~~

Even when `confirmOrder` returns successfully, it does not create an independent durable commit if it joins `checkout`'s transaction. If `confirmOrder` emits an event upon returning, the event could announce CONFIRMED even if `checkout` rolls back.

### 8.2. Self-Invocation Can Bypass the Proxy

~~~java
@Service
public class OrderService {
    public void process(UUID id) {
        this.confirm(id);
    }

    @Transactional
    public void confirm(UUID id) {
        // If called via this from the same bean in proxy-based AOP,
        // the normal @Transactional interceptor does not run.
    }
}
~~~

Do not assume a transaction exists just because the annotation appears in source code. Inspect the AOP mode, proxy boundary, invocation path, and actual transaction manager.

### 8.3. `readOnly` Does Not Automatically Make Objects Immutable

Spring `@Transactional(readOnly=true)` is generally a hint/setting for the ORM/connection via the manager; it is not a universal mechanism forbidding all setters, nor proof that SQL was committed. A managed entity modified inside a read-only transaction might not be flushed depending on provider policy, or may behave differently depending on configuration. If business logic needs writes, use an explicit write transaction; do not rely on accidental behavior of the read-only flag.

### 8.4. Checked/Unchecked Exceptions and Rollback Rules

Under common Spring defaults, runtime exceptions/Errors trigger transaction rollback by default, whereas checked exceptions may not trigger rollback by default. If the requirement is "any business error X must not commit", configure rollback rules or represent errors appropriately and test with the exact exception type.

Do not catch an exception and return normally while earlier steps in the transaction could still commit. Conversely, after a persistence error marks a transaction rollback-only, trying to force a commit can trigger `UnexpectedRollbackException` at the outer boundary.

### 8.5. `REQUIRES_NEW` Creates a Separate Transaction

An audit-logging method using `REQUIRES_NEW` may commit independently while the outer order transaction rolls back. Sometimes this is intentional for incident auditing, but if the contract requires audit/outbox to accurately reflect business commits, using a separate transaction easily produces unmatched events.

Distinguish the guarantees:

- `REQUIRED` joins an existing transaction (or creates a new one if none exists).
- `REQUIRES_NEW` suspends/separates a new transaction via the Spring proxy/manager.
- External systems outside the DB still do not join the local transaction just because of the annotation.

## 9. The Database Can Reject or Transform Values Held by the Object

Do not treat the initial object as a guaranteed copy of the committed row. The database has its own constraints and transformation rules.

### 9.1. SQL Constraints Are Checked When Statements Run or at Commit

Schema example:

~~~sql
CREATE TABLE accounts (
    tenant_id bigint NOT NULL,
    id uuid NOT NULL,
    email text NOT NULL,
    balance numeric(18, 2) NOT NULL,
    version bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT accounts_balance_nonnegative CHECK (balance >= 0),
    CONSTRAINT accounts_email_unique UNIQUE (tenant_id, email)
);
~~~

Java might hold:

~~~java
Account account = new Account(id, "a@example.test",
                              new BigDecimal("-100.00"));
entityManager.persist(account);
~~~

Even though the object has `balance=-100.00` and `persist` was called, the database will reject the row violating CHECK when INSERT/UPDATE executes. With properly configured deferrable constraints, some constraints may only be checked at COMMIT. Note that PostgreSQL CHECK is not normally deferrable; UNIQUE/FK have deferrable options depending on DDL.

**Test:** verify the row was not committed, not just assert that code called `persist()` or inspect fields on the object.

### 9.2. DB Defaults, Triggers, and Generated Values

Suppose `created_at` is generated by the database:

~~~sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
~~~

If the application omits `created_at` in INSERT, the database fills in the default value. The Java object may still have `createdAt=null` until ORM fetch/generated-value handling or refresh. With DB triggers/logic, the stored field can differ from the sent field.

In PostgreSQL, `RETURNING` can retrieve DB-computed values in the statement itself:

~~~sql
INSERT INTO orders (id, status)
VALUES (:id, :status)
RETURNING id, status, created_at, updated_at;
~~~

However, `RETURNING` values are also the result of a **statement inside a transaction**, not proof the outer transaction committed. After COMMIT, another transaction can modify the row; if you need the latest truth at read time, define query consistency.

### 9.3. Numeric Precision and Time

The object holds `BigDecimal("19.999")`, while the DB column is `numeric(12,2)`. PostgreSQL may round when storing into a fixed-scale column. If the business rule requires "no silent rounding", validation must check using `BigDecimal.setScale` with `RoundingMode.UNNECESSARY` or an equivalent rule before sending SQL.

Similarly:

- `LocalDateTime` without timezone is not equivalent to an absolute `Instant`.
- Timestamp precision can differ between JVM and DB.
- Text strings have collation/normalization rules affecting UNIQUE and ORDER BY.
- A new enum value in Java might not be accepted by an older DB schema.
- UPDATE may be augmented by triggers adding audit columns or updating derived states.

When comparing persisted data, compare according to the **database's representation contract**, not just `equals()` against the pre-mapping object.

### 9.4. Valid Field Values in Java Do Not Guarantee Valid Rows in the DB

Application validators can be bypassed by another batch/job or older code version. DB constraints provide a protection layer at the storage boundary. Conversely, constraints only check defined expressions and cannot automatically enforce every business rule spanning multiple tables or external state. Both are needed, with clearly scoped tests.

## 10. Concurrency: A Recently Read Object Can Become Stale

An object read from the DB reflects only a snapshot at query time. During processing, another transaction may modify the row.

~~~text
DB: account balance=100, version=7

T1: load Account(balance=100, version=7) -> object A
T2: load Account(balance=100, version=7) -> object B
T1: set balance=70
T1: COMMIT balance=70, version=8
T2: set balance=50 on object B still holding version=7
T2: if UPDATE does not check version -> may overwrite T1
~~~

Object B still has `balance=50` in RAM even though the system needs to detect a conflict.

### 10.1. Lost Updates When Writing an Entire Stale Entity

An endpoint accepting a full entity from a client or merging an old detached entity can overwrite fields another user just updated. This is especially dangerous with forms loaded minutes earlier, long sessions, or objects cached across requests.

For example, if SQL is written without protection:

~~~sql
UPDATE accounts
SET balance = :balance,
    email = :email
WHERE tenant_id = :tenant_id AND id = :id;
~~~

An old email value sent in the DTO can overwrite the new email even though the request only intended to modify the balance. Do not treat the entire DTO state as authoritative data. Design commands containing only allowed mutable fields and check `expectedVersion` when needed.

### 10.2. Optimistic Locking: Checking Version at the Authoritative Source

~~~sql
UPDATE accounts
SET balance = :new_balance,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :id
  AND version = :expected_version
RETURNING balance, version;
~~~

When UPDATE returns 0 rows, it could be wrong tenant, nonexistent ID, or version mismatch. Once a newer version exists, the old object must not be used to blindly overwrite it.

With JPA, `@Version` can be used:

~~~java
@Entity
public class AccountEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    private BigDecimal balance;
}
~~~

The ORM can include the version in the UPDATE predicate and detect an optimistic locking conflict on flush/commit. On conflict, the transaction may roll back; **the object in RAM still holds the intended balance**, not the committed balance. After failure, reload state and decide on retry or conflict per contract.

### 10.3. Check and Update Must Share the Same Boundary

Wrong:

~~~java
int available = product.getAvailable();
if (available >= requested) {
    order.setStatus(CONFIRMED); // Only mutates object, does not reserve inventory.
}
~~~

Better for an inventory model in PostgreSQL is atomic checking and decrementing at the authoritative source:

~~~sql
UPDATE inventory
SET available = available - :requested,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :requested
RETURNING available, version;
~~~

If no row is returned, stock was not reserved. A previously read inventory object, even if JPA managed, cannot by itself guarantee the "no overselling" invariant across all concurrency schedules.

### 10.4. Row Version Is Insufficient for Multi-Row Invariants

`@Version` on individual accounts prevents overwriting the same row, but does not protect invariants spanning two rows (e.g., total credit limit, minimum on-call doctors) if transactions write different rows. You must design constraints, guard-row locks, `SERIALIZABLE`, or appropriate protocols and test for write skew. Do not treat optimistic locking as a promise that "all race conditions are solved".

## 11. Rollbacks and Exceptions: Objects Do Not Know How to Self-Recover

A service operation may mutate multiple managed objects:

~~~java
@Transactional
public void settle(UUID orderId) {
    OrderEntity order = orders.findById(orderId).orElseThrow();
    order.setStatus(OrderStatus.PAID);

    paymentLedger.recordSettlement(orderId); // May throw an exception.
}
~~~

If `paymentLedger` uses the same DB transaction and throws a runtime exception triggering rollback, the `PAID` status in the object is not durable data. If `paymentLedger` is an external HTTP API outside the DB, it may have already caused a side effect even if the local transaction rolls back; both cases need dedicated design.

### 11.1. Do Not Catch Errors and Treat as Success

~~~java
@Transactional
public void unsafe(UUID orderId) {
    OrderEntity order = orders.findById(orderId).orElseThrow();
    order.setStatus(OrderStatus.PAID);

    try {
        publishOrUpdateSomething();
    } catch (Exception ex) {
        log.warn("Ignored failure", ex);
    }
    // May still COMMIT even though a required business step failed.
}
~~~

If a side effect is a mandatory precondition before reporting success, failure behavior must be explicitly defined rather than using a catch-all to legitimize object state. On the other hand, if catching a persistence exception when the transaction has already been placed in an error or rollback-only state by the DB, attempting to return normally can still fail at the transaction boundary.

### 11.2. Rollback Does Not Restore Every Java Field

After a rollback:

- An entity/DTO held in memory may still contain values assigned by setters.
- An object published into an event/callback too early may carry data that never commits.
- A cache eagerly SET by the app before COMMIT may contain values that were never valid in the DB.
- Application Java `List`/`Map` structures are not automatically reverted by a DB transaction.

**Database transactions** must be separated from **in-JVM mutations**. If you must return a result after rollback, do not directly reuse the failed entity; build an error response, reload data, or use a state machine distinguishing tentative from committed.

### 11.3. Outer Transaction Ends After the Inner Method Returns

~~~java
@Transactional
public void placeOrder(Command cmd) {
    OrderEntity order = createOrder(cmd);
    outboxRepository.appendEvent(order.getId());
    // An exception at the end of the method can roll back both operations.
}
~~~

If `createOrder` returns an entity with an ID, do not publish an external event merely because the ID exists. If the outbox shares the same local DB transaction, the outbox record and order commit/roll back together, while a dispatcher publishes the event after commit. This clearly delineates **save intent** from **post-save external impact**.

## 12. Network Errors at COMMIT: Unknown Outcomes

A harder case than deterministic rollback is a **lost acknowledgment**:

~~~text
Service                  PostgreSQL
  |                          |
  |------ COMMIT ----------->|
  |                          | records COMMIT
  |<--- lost response -------X
  |
  | SQLException/timeout
  | Unsure whether transaction committed or not
~~~

There is insufficient evidence to conclude "not saved" just because the caller received a timeout. Commit durability also depends on WAL configuration, `synchronous_commit`, `fsync`, and supported topology; however, when an ACK is lost, whether it committed can itself be unknown to the caller.

### 12.1. Do Not Blindly Retry With a New ID

Wrong:

~~~java
try {
    createOrder(UUID.randomUUID(), request);
} catch (SQLException ex) {
    createOrder(UUID.randomUUID(), request); // May create a duplicate order.
}
~~~

If the first attempt committed and the ACK was lost, the second attempt can create another order for the same intent.

Better design:

- Client/command carries a stable idempotency key within the tenant scope.
- Database enforces UNIQUE on `(tenant_id, request_key)`.
- Write the idempotency record and business effect within the same local transaction.
- Retries use the **same key and payload**, reading authoritative state when the outcome is unknown.
- Return the prior result or a reconciliation-needed status rather than generating an extra business operation.
- Do not rely on a not-found result from a lagging replica to conclude the transaction never happened.

### 12.2. Separate Write Commands From Returned Data Representations

An API might return:

~~~json
{
  "orderId": "4d9b5006-3c83-4f59-89a7-24ebfe777311",
  "status": "CONFIRMED",
  "version": 8
}
~~~

However, the contract must specify **when this response is sent**. With a Spring proxy owning a new transaction that commits successfully, the controller calling the service outside the proxy receives the committed state. Returning an HTTP response directly from a callback inside the transaction or streaming before commit risks sending success before the transaction boundary actually completes.

If the commit outcome is UNKNOWN, do not construct a "COMPLETED" response just because the DTO has `status=CONFIRMED`; use an appropriate error/pending-reconciliation contract.

## 13. Read-After-Write: Primary, Replica, Cache, and Persistence Context

After the primary confirms COMMIT, a subsequent read call may still return stale data if it goes through a **different source**.

~~~mermaid
flowchart LR
    W["Java writer"] --> P[("PostgreSQL primary")]
    P -->|Delayed WAL replay| R[("Read replica")]
    P -->|Delayed invalidation/refresh| C[("Redis cache")]
    G["GET API"] --> Q{"Read routing"}
    Q --> P
    Q --> R
    Q --> C
~~~

### 13.1. Replica Lag Does Not Prove COMMIT Failed

~~~text
T1: UPDATE orders SET status=CONFIRMED on primary; COMMIT OK
T2: GET on replica still at old version -> PENDING
T3: Replica replays COMMIT
T4: GET with new snapshot -> CONFIRMED
~~~

If an API promises read-your-writes, the post-write GET path must read from the primary or wait for the replica to reach the corresponding commit version/LSN with a sufficiently fresh snapshot. A controller object containing CONFIRMED does not make the replica catch up faster.

### 13.2. Cache Hits Can Be Stale

Redis holds an older `PENDING` status. The new Java object after UPDATE has `CONFIRMED`, yet the cache entry still shows `PENDING` because invalidation has not run or an event was lost. **You cannot rely on a cache->DB order as a guarantee** if the use case needs the latest state; you must define clear cache policies and source-of-truth boundaries.

Conversely, updating the cache to `CONFIRMED` **before DB COMMIT** can expose uncommitted state to GET requests if the DB rolls back. Using an `afterCommit` callback avoids some bugs, yet still leaves a window where the process crashes after COMMIT before the callback; a durable outbox is an option for recoverable invalidation.

### 13.3. JPA First-Level Cache Can Hold the Same Managed Object

Within an `EntityManager`/persistence context, managed entities use an identity map. Calling `find()` again with the same ID can return the exact same managed instance without necessarily issuing an independent SELECT to the DB. Thus:

~~~java
OrderEntity e = entityManager.find(OrderEntity.class, id);
e.setStatus(OrderStatus.CONFIRMED);

OrderEntity again = entityManager.find(OrderEntity.class, id);
assertSame(e, again);
~~~

This test **does not prove the database received the UPDATE**; it may only prove JPA returns the same managed instance. To verify actual persisted state, end the transaction/clear the context appropriately and read from a new connection/context after COMMIT, or inspect independently within test scope.

### 13.4. `refresh` Does Not Substitute for Commit

`EntityManager.refresh(entity)` can reload state from the DB for a managed entity per provider semantics, but if the current transaction has not committed or snapshot/isolation does not match, re-reading **within the same transaction** is still not independent proof of a durable commit. Tests must observe from a new transaction/connection after the writer commits.

## 14. External Side Effects Based on Uncommitted Objects

A dangerous design mistake is publishing events or sending notifications immediately when an object changes state:

~~~java
@Transactional
public void confirm(UUID orderId) {
    OrderEntity order = orders.findById(orderId).orElseThrow();
    order.setStatus(OrderStatus.CONFIRMED);

    eventPublisher.publish(
        new OrderConfirmed(order.getId(), order.getStatus())
    );

    // DB flush/commit may still follow later.
}
~~~

A consumer may receive `OrderConfirmed` while the transaction has not committed. If the consumer queries the primary over another connection, it may still see `PENDING`; if the outer transaction eventually rolls back, the `CONFIRMED` event no longer corresponds to authoritative state.

### 14.1. Implementation Options and Limitations

| Notification Approach | What Can Be Guaranteed | Remaining Issues |
|---|---|---|
| Publish right after setter | Object data changed | DB not yet committed, event may be wrong |
| Publish after flush | SQL executed within transaction | Can still roll back |
| In-JVM `afterCommit` callback | Does not run before successful commit per callback contract | JVM may crash after commit before publishing |
| Transactional outbox in same DB transaction | Saves event intent with business row, atomic commit/rollback | Async dispatch, duplicates/out-of-order must be handled |
| Separate message broker transaction | Broker commits per broker policy | Not automatically atomic with local DB |

### 14.2. Transactional Outbox: Intent Committed Together

~~~sql
CREATE TABLE order_outbox (
    event_id uuid PRIMARY KEY,
    tenant_id bigint NOT NULL,
    order_id uuid NOT NULL,
    event_type text NOT NULL,
    order_version bigint NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
~~~

The application writes the business row and outbox row in the same PostgreSQL transaction. A dispatcher reads committed outbox records and publishes them with retries and idempotency. When the DB rolls back, the outbox event rolls back too; state residing only in a temporary object is never advertised.

**Do not assume outbox creates exactly-once delivery across all systems.** A message can be redelivered after a timeout or consumer restart. Event IDs, versions, deduplication, and idempotent handlers remain necessary.

### 14.3. When Not to Treat a DTO Response as a Durable Event

A DTO containing `confirmed=true` may merely be a projected calculation. Placing that DTO onto an in-memory queue before commit allows the queue to process a business event that never happened. Only use object payloads after binding them to a valid commit under a clear protocol.

### 14.4. External Calls Before COMMIT Also Hold Connections Too Long

Making HTTP/payment calls inside a local transaction and waiting can hold connections and row locks too long. If the external call succeeds while the DB rolls back, compensation becomes necessary. Usually you should split the workflow into durable states like `PENDING`, outbox events, and a later confirmation step rather than treating `setStatus(CONFIRMED)` as having completed every external system.

## 15. Defining Success Timing in the Application Contract

The question "has it been saved?" can only be answered after the contract defines which milestone counts as success.

### 15.1. Three Layers of Success

| Layer | Example | What Can Be Reported? |
|---|---|---|
| Intent accepted | Request validated and placed in a durable queue | ACCEPTED/PENDING if the queue is authoritative for intent |
| Local transaction write and commit OK | Order row/outbox confirmed on primary | Local persistence step complete per durability policy |
| Cross-service business workflow complete | Payment capture, inventory reserve, notification, or sync shipping | COMPLETED when workflow preconditions are proven |

Do not conflate a temporary object state with all three. If the backend only accepted an async request, HTTP 202 with an operation ID is usually clearer than 200 "completed", though status codes depend on the specific API protocol.

### 15.2. Use Commands and Results Instead of Letting Entities Report Commits

Example separating two layers of meaning:

~~~java
public record ConfirmOrderCommand(
    long tenantId, UUID orderId, long expectedVersion
) {}

public record ConfirmOrderResult(
    UUID orderId, long committedVersion, String status
) {}
~~~

The application service receives the command, checks preconditions, and writes within the proper transaction; the controller only receives `ConfirmOrderResult` after the service-owned transaction proxy completes successfully. Avoid methods joining an uncommitted outer transaction while returning a result named `committedVersion`. If an outer transaction is still running, name it `tentativeVersion` or explicitly define that the result takes effect only after outer commit.

### 15.3. Do Not Return JPA Entities as Durable Contracts

Returning a managed entity directly to a controller carries risks:

- Lazy fields trigger SQL after the transaction closes.
- The entity remains mutable and prone to unintended modification.
- Serialization exposes internal fields/unauthorized PII.
- GET responses reflect object values not refreshed from the database.
- Circular JPA relationship references cause serialization errors/N+1 queries.
- Callers assume the entity stays DB-attached across all application layers.

Return immutable DTOs defined by the API and data source, distinguishing tentative representations from commit step outcomes. Even a DTO is not independent DB proof if constructed before commit.

## 16. Designing Clear Transaction and Repository Contracts

One way to reduce confusion is making repository contracts state their guarantees explicitly.

### 16.1. Avoid API Names That Make Callers Over-Assume

Names like `save()`, `update()`, and `persist()` are convenient, yet do not reveal:

- Does it join an outer transaction?
- Does it flush immediately or defer?
- Does it publish external events?
- Does it hit the primary or a write-behind cache?
- Does it guard against concurrent overwrites?
- Does it return values after DB-generated columns/triggers?

You do not necessarily have to rename every method, but **documentation and tests** must specify outcome boundaries. For instance, `updatePriceIfVersionMatches(...)`, `createInCurrentTransaction(...)`, or `reserveInventoryAtomically(...)` express critical preconditions more clearly than a generic `save(entity)`.

### 16.2. One Transaction Owner per Use Case

Spring example:

~~~java
@Service
public class ChangePriceService {
    private final ProductWriteRepository products;
    private final OutboxRepository outbox;

    @Transactional
    public long changePrice(
            long tenantId,
            UUID productId,
            long expectedVersion,
            BigDecimal newPrice) {
        long version = products.updateIfVersionMatches(
            tenantId, productId, expectedVersion, newPrice
        );
        outbox.appendProductPriceChanged(tenantId, productId, version);
        return version;
    }
}
~~~

This assumes both repositories share the same `DataSource` and transaction manager; invocation goes through the transaction proxy; `updateIfVersionMatches` returns the new version or throws a conflict if UPDATE affects no rows. The method body returns the version before the proxy performs commit; callers outside the proxy may treat that value as committed only once the proxy finishes cleanly and no unfinished outer transaction remains.

If a repository opens its own new transaction while the service assumes all writes share one transaction, the atomicity boundary breaks. Test with a failure in the second step.

### 16.3. When and Where to Read Back?

After DB commit, reading back is useful when:

- Database-computed values from `DEFAULT`, `GENERATED`, or `TRIGGER` are needed.
- You need state confirmed under a fresh snapshot.
- You want to reconcile multi-table UPDATE/DELETE effects and constraints.
- You need to return an authoritative representation to the client.

However, not every write requires an extra SELECT; `RETURNING`, JPA generated-value mapping, or a DTO built from confirmed values may suffice per contract. If you do read back, know whether the source is the primary, a new transaction/snapshot, or a lagging replica; reading back from the wrong source causes further confusion.

### 16.4. Repositories Are Not Where All Business Decisions Live

A repository can enforce a conditional UPDATE; the domain/application service decides when `PENDING -> CONFIRMED` transitions, inventory decrements, emails, or charges are permitted. An object holding a desired state cannot replace transactions protecting invariants or cross-system workflows.

## 17. Security: Seeing Data in an Object Does Not Mean Authorized to Save or Read

In a multi-tenant system, an object can be deserialized from a request or cache:

~~~java
OrderEntity candidate = request.toOrderEntity();
candidate.setTenantId(request.tenantId());
repository.save(candidate);
~~~

If `tenantId` comes from unverified input, a request can attempt to write into another tenant. Even if a full DTO looks valid, you still must:

- Derive tenant and actor from a trusted security context.
- Scope queries/transactions by tenant.
- Check ownership, roles, and field-level authorization.
- Reject client-supplied arbitrary versions, privileged statuses, or system-controlled fields.
- Use parameterized SQL instead of concatenating data into queries.
- Avoid returning entities containing internal state or credentials in responses.
- Log audits corresponding to committed actions, not just intended object mutations.

### 17.1. Mass Assignment Directly via Entities

If a controller binds JSON directly onto an entity containing fields like `isAdmin`, `balance`, `status`, or `tenantId` and calls `save`, clients can alter protected business fields. Separate command DTOs containing only permitted mutable fields, validate them, and load the current object within an authorized transaction.

### 17.2. Tenant Isolation and Version Fields

For optimistic updates, SQL needs tenant/id/version together:

~~~sql
UPDATE orders
SET status = :status,
    version = version + 1
WHERE tenant_id = :authorized_tenant
  AND id = :order_id
  AND version = :expected_version
  AND deleted_at IS NULL
RETURNING version;
~~~

An entity loaded with a valid ID belonging to a different tenant is not proof the caller is permitted to update it. The SQL WHERE clause must use the authenticated tenant; avoid classifying 0-row results in ways that leak the existence of records in other tenants.

## 18. Schema Evolution: Java Classes and DB Schemas Can Drift Out of Sync

Having a new field on a Java entity does not mean the database already has the corresponding column:

~~~java
@Column(name = "shipping_address_encrypted")
private byte[] shippingAddressEncrypted;
~~~

If the migration adding the column has not been applied on a shard/replica, SQL commands can fail. If the column exists yet historical data is not backfilled, read-back objects may contain null or defaults, violating the new code's assumptions.

### 18.1. Expand -> Migrate -> Contract

~~~mermaid
flowchart LR
    A["Old DB schema"] --> B["Add new column"]
    B --> C["Compatible writers"]
    C --> D["Backfill"]
    D --> E["Reconcile"]
    E --> F["Switch readers"]
    F --> G["Contract old column"]
~~~

Check:

- Are old and new binaries schema-compatible during rolling deployment?
- Can old writers continue writing without the new column?
- Do new and old data map consistently during the transition?
- Is the backfill idempotent, checkpointed, and guarded against overwriting newer writes?
- Do new readers distinguish unbackfilled rows from business nulls?
- Have replicas/read models caught up before cutover?
- Verified after commit rather than trusting a newly constructed object from a DTO?

### 18.2. Entity Annotations Are Not the Actual Schema

Annotations like `@Column(nullable=false)`, `@Version`, `@Enumerated`, or `@Index` describe mapping/intent at the Java or schema-tool layer; they **do not prove** production PostgreSQL has the corresponding constraints/indexes/migrations. Verify applied migrations, database structure, and integration tests against the actual schema.

Likewise, having `@Transactional` in code does not guarantee transactions actually run through a proxy. Do not treat annotations as sole proof: test behavior and observability.

## 19. Testing Properly: Use Database Evidence, Not the Object as an Oracle

A test can pass even when no record has ever committed:

~~~java
@Test
void wrongTest() {
    OrderEntity order = new OrderEntity(...);
    order.setStatus(OrderStatus.CONFIRMED);
    orderRepository.save(order);

    assertEquals(OrderStatus.CONFIRMED, order.getStatus());
}
~~~

The assertion checks only the in-RAM object. Even if the test runs inside `@Transactional` and `save` emits SQL, the entire test transaction can roll back at the end while the getter still returns `CONFIRMED`.

### 19.1. Different Levels of Evidence

| Evidence | Reliable For What? | Insufficient For What? |
|---|---|---|
| Object getter | Object holds desired field | Successful DB write |
| Mock `verify(save)` | Method was invoked | SQL and commit |
| JPA `find` on same `EntityManager` | Persistence context state | Independent DB query |
| `flush()` without error | SQL processed up to flush point | Commit completed |
| Checking row in same transaction | Consistency within that snapshot/transaction | Durable after commit |
| Query via new connection/transaction after COMMIT | Committed state observable from that source | All replicas/caches updated |
| Restart/fault-injection test | Certain recovery guarantees in tested scenarios | All crashes and data loss impossible |

### 19.2. Repository Integration Tests With Real PostgreSQL

With JUnit 5, Spring Boot, and Testcontainers, tests can spin up a test PostgreSQL instance and run production-like migrations. There is no need to touch a production DB or shared environment.

Skeleton example:

~~~java
@SpringBootTest
@Testcontainers
class OrderPersistenceIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderApplicationService application;
    @Autowired JdbcTemplate jdbc;
}
~~~

The template depends on migration setup, Testcontainers dependencies, JUnit/Spring, and application beans. What matters is **not using a fake database with different semantics** when trying to verify PostgreSQL constraints, transactions, isolation, and SQL dialect.

### 19.3. Testing Transaction Commit Then Querying With a Fresh Snapshot

An integration test:

~~~java
@Test
void confirmedOrderIsVisibleAfterSuccessfulCommit() {
    UUID id = fixture.createCommittedPendingOrder();

    // Call through the service's Spring proxy so it owns the transaction.
    application.confirmOrder(id);

    // Do not wrap the test method in an outer transaction.
    // JdbcTemplate runs SELECT from the DB after the service returns.
    String status = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class,
        id
    );

    assertEquals("CONFIRMED", status);
}
~~~

**Assumptions to state explicitly:** the fixture already committed, `application.confirmOrder` is invoked via proxy with its own transaction, the PostgreSQL primary is the read source, the test has no outer `@Transactional`, and the subsequent query uses a new statement/snapshot.

If the test is wrapped in `@Transactional` from JUnit/Spring Test, reading back within the same transaction does not prove commit. Nor should a test simply call `repository.findById()` inside an `EntityManager` holding the managed entity from the update step and conclude it persisted.

### 19.4. Testing Rollback After Object Mutation

~~~java
@Test
void objectMutationIsNotProofOfCommit() {
    UUID id = fixture.createCommittedPendingOrder();

    assertThrows(IllegalStateException.class, () ->
        tx.executeWithoutResult(status -> {
            OrderEntity order =
                entityManager.find(OrderEntity.class, id);
            order.setStatus(OrderStatus.CONFIRMED);
            entityManager.flush();

            throw new IllegalStateException("Simulated failure");
        })
    );

    String persisted = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class,
        id
    );
    assertEquals("PENDING", persisted);
}
~~~

The example assumes `tx` is a `TransactionTemplate` bound to the same JPA transaction manager, the fixture has committed, `EntityManager` is container-managed, and the test has no outer transaction. If using an older `EntityManager` still holding the modified entity after rollback, clear/close the context before asserting. The goal is verifying committed data from the DB source, **not calling the getter again on the rolled-back order**.

### 19.5. Testing Optimistic-Lock Conflicts

A deterministic scenario:

1. T1 reads row `version=7`.
2. T2 reads the same row `version=7` and commits an update to `version=8`.
3. T1 attempts to commit changes from `version=7`.
4. T1 must conflict/roll back per contract.
5. Database retains T2's change; T1's object may still hold its desired state, unpersisted.

With JPA, the conflict may appear at flush/commit, so tests must place assertions around the **entire transaction boundary**, not just the setter. With JDBC using `WHERE version=7`, check `affected rows=0` and that committed data was not overwritten.

### 19.6. Testing Database-Generated Data

If the DB uses generated/default/trigger values, tests should assert:

- Stored SQL values obey constraints and mappings.
- When INSERT uses `RETURNING`, the object/result receives the DB-returned values accurately.
- When reconciling after commit, a fresh query sees the stored values.
- Immutable fields were not overwritten.
- `BigDecimal`/timezone/nullability are handled per contract, not just old `object.equals()`.

### 19.7. Testing Replica/Cache Reads per Guarantee

If a use case promises eventual consistency, tests should specify wait bounds and stale response behavior. If promising read-your-writes, tests must simulate replica lag/stale cache and verify routing to primary or proper version/LSN checks.

A test saying "POST then GET after 200 ms always passes" is merely empirical under one condition, not proof of consistency under changing workloads or networks.

### 19.8. Do Not Use SQL Logs as Sole Proof of Commit

A log showing `UPDATE` proves a SQL statement may have been prepared/sent, not COMMIT. Hibernate SQL logging can print emitted SQL even when the transaction subsequently rolls back.

For investigations, combine transaction outcomes, correlation-ID logs, affected rows, SQLSTATE, audit/outbox transactions, and authoritative readbacks. Do not log sensitive data or full SQL parameters if they contain PII.

## 20. Case Study: Confirming an Order and Publishing an Event

### 20.1. Flawed Design

Order Service wants to confirm an order after checking inventory:

~~~java
@Transactional
public void confirm(UUID orderId) {
    OrderEntity order = orders.findById(orderId).orElseThrow();

    if (inventoryCache.getAvailable(order.getSku()) > 0) {
        order.setStatus(OrderStatus.CONFIRMED);
        orderEventPublisher.publish(
            new OrderConfirmed(orderId)
        );
    }
}
~~~

Overlapping mistakes:

1. Using cached inventory as the final decision source instead of reserving at the authoritative source.
2. Calling `setStatus` and treating the order as saved.
3. Publishing an event before the DB transaction commits.
4. Not verifying optimistic version or valid state transition.
5. Not distinguishing COMMIT exceptions from unexecuted business logic.
6. No idempotency for the confirm command.
7. Consumers might read a replica that has not replayed the update.

### 20.2. Safer Design

Assume order and inventory reside in the **same PostgreSQL** and can be protected in one local transaction. If they belong to separate services/DBs, a different workflow is needed rather than a fake single transaction.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL primary
    participant O as Outbox Worker
    participant B as Message Broker
    API->>DB: BEGIN
    API->>DB: Verify order version/state
    API->>DB: Atomic inventory reservation
    API->>DB: Update order status/version
    API->>DB: Insert outbox event
    API->>DB: COMMIT
    DB-->>API: COMMIT OK
    API-->>API: Return confirmed response
    O->>DB: Read committed outbox
    O->>B: Publish event (retryable)
~~~

A conditional inventory reservation statement:

~~~sql
UPDATE inventory
SET available = available - :requested,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :requested
RETURNING available, version;
~~~

Only when reservation succeeds do we update the order with `expectedVersion` and valid state transition in the same transaction. Insert the outbox event in the same transaction. If any step fails, the entire local transaction rolls back and no **committed** `OrderConfirmed` event exists in the outbox.

After the proxy transaction commits successfully, the controller can return the corresponding representation. Consumers must tolerate duplicate events and may need to wait for read replicas to catch up if reading orders from a replica upon receiving the event.

### 20.3. If Inventory Lives in Another Service's DB

If Order DB and Inventory DB are independent:

- Do not treat Order Service's `@Transactional` as a transaction spanning both DBs/HTTP.
- Do not advertise `CONFIRMED` merely because the order object changed before Inventory Service reserved stock.
- Design `PENDING_RESERVATION` state, outbox, idempotent reservation commands, deadlines, and failure/compensation states.
- Clearly define the source of truth for each piece of data.
- Business completion occurs only when cross-service preconditions are proven by the workflow.

This is where confusing **object state** with **durable distributed state** easily produces orders marked "confirmed" with no actual stock.

### 20.4. Case Study Verification Matrix

| Failure | Consequence If Trusting Object | Protection and Testing |
|---|---|---|
| Setter runs, DB rolls back | Falsely returns CONFIRMED | Rollback test + primary readback |
| Outbox INSERT fails | Missing event or partial workflow | Shared transaction + assert both roll back |
| Stale Redis inventory | Overselling | Atomic reserve on authoritative DB |
| Two requests confirm stale version | Both decide on stale snapshot | Optimistic version, idempotency |
| COMMIT OK but event worker dies | Event not published | Durable outbox, retries |
| Event arrives twice | Consumer creates duplicate side effect | Event ID, dedup/idempotency |
| COMMIT ACK lost | Client recreates order | Stable request key + reconciliation |
| Replica has not replayed | Consumer GET sees PENDING | Primary/read-your-writes/watermark per contract |
| JPA entity detached | `setStatus` emits no UPDATE | Transaction-bound load/update or explicit command |
| Trigger alters field | Response differs from DB value | `RETURNING`/readback and mapping contract |

## 21. Code Review Warning Signs

| Code Pattern / Claim | Risk | Review Question |
|---|---|---|
| `order.setStatus(CONFIRMED); return ok()` | No proof of write | Who owns the transaction and COMMIT? |
| `repository.save(entity); publish(event)` | Event may precede commit | Is there an outbox or safe protocol? |
| `entity.getId() != null` -> persisted | ID may be generated before INSERT/COMMIT | Which source has the committed row? |
| `saveAndFlush()` -> durable | Flush is not COMMIT | Can an outer transaction still roll back? |
| `@Transactional` on private/self-called method | Proxy does not intercept call | Does the interceptor actually run? |
| Catch `DataAccessException` and return `Optional.empty()` | Turns infrastructure failure into not found | Are failures distinguished from absence? |
| Detach then mutate object | Setter not tracked by ORM | Who calls update/merge and checks version? |
| Merge full detached entity from request | Overwrites modified fields | Are command DTOs/`expectedVersion` used? |
| Same `EntityManager` `find()` to verify | May return identity map entry | Did transaction end and context clear? |
| Cache SET before DB COMMIT | Exposes uncommitted state | What is the invalidation/commit order policy? |
| Replica GET right after primary POST | Possible stale read | Does the contract promise read-your-writes? |
| Checked exception caught/returned | Transaction may still commit | What are rollback rules and failure policy? |
| Unintended `REQUIRES_NEW` event/audit | Side effect detached from business commit | Do they need to share a transaction? |
| Test only `verify(mock.save)` | Actual SQL unknown | Are there real-DB integration tests? |
| Pass entity directly to controller | Leaks fields/lazy load/wrong DTO | Are DTOs scoped by authz and commit status? |
| Disconnect -> retry with new UUID | Duplicates when commit outcome unknown | Is there a stable idempotency key? |

**Common thread:** durability of a change cannot be inferred from method names, annotations, IDs, getters, or SQL logs alone. You must know the transaction boundary and the authoritative truth that the action depends on.

## 22. Diagnostic Workflow When the Object Is Right but Stored Data Is Wrong

When facing "logs show object was CONFIRMED yet DB query still shows PENDING", do not rush to add `save()`, `flush()`, or `sleep()`. Investigate along boundaries in order:

### 22.1. Step 1 — Identify the Record and Authoritative Data Source

- Does the object have the right `tenantId`, primary/business key, and version?
- Is the verification query reading from primary, read replica, cache, search index, or a different test DB?
- Could soft deletes, row-level security, schema/`search_path`, or transaction snapshots cause scope mismatch?
- Have `requestId`, `commandId`, and timestamp been matched properly to the business operation?

**Do not conclude from a stale replica GET that the primary never committed.**

### 22.2. Step 2 — Inspect Object and Context State

- Is the object new, managed, detached, or removed?
- Is the same active `EntityManager`/persistence context in play?
- Was the setter invoked on the actual managed instance?
- Was `repository.save()` invoked with proper persist/merge semantics?
- Did a mapper create a copy or immutable DTO where code mutated only the copy?
- Was a read-only transaction or self-invocation altering flush/transaction behavior?

Example:

~~~text
Object in memory:       status=CONFIRMED
Persistence context:    DETACHED
SQL UPDATE emitted:     NONE
Authoritative DB:       PENDING
Root cause:             mutated detached entity, no write path
~~~

### 22.3. Step 3 — Locate SQL and Row Counts

- Did SQL INSERT/UPDATE/DELETE actually execute?
- Does the WHERE clause include proper tenant, ID, version, and valid status?
- What was the UPDATE affected row count?
- Did DB constraints, foreign keys, triggers, or conversions fail?
- Are flush mode, batching, or delayed flush schedules involved?
- Was SQL routed to a different transaction via multiple `DataSource`s or transaction managers?

Do not log PII or sensitive query parameters to debug. Use trace IDs, SQL templates, timings, affected rows, SQLSTATE, and safe metadata.

### 22.4. Step 4 — Trace Transaction Outcome

- Who owns the transaction?
- Was the method called through the `@Transactional` proxy or self-invocation?
- Did the transaction join an outer scope?
- Was there an exception after setting fields, or was rollback-only marked?
- Did a COMMIT error, timeout, or connection drop leave the outcome unknown?
- With multiple DBs, did any step commit independently on another source?

Example:

~~~text
Object status:          CONFIRMED
SQL UPDATE emitted:     YES
Affected rows:          1
Transaction final:      ROLLBACK
Authoritative DB:       PENDING
Root cause:             later step/side effect caused rollback
~~~

### 22.5. Step 5 — Re-Read Through the Right Source and Snapshot

After COMMIT is confirmed, execute an explicit query on the authoritative source using a new transaction/snapshot. If the result differs:

- Check triggers/defaults/database-generated fields.
- Check whether another writer updated the row after commit.
- Reconcile version and audit/transaction logs per policy.
- Verify the right schema/shard/tenant was targeted.

If the primary is right while GET remains stale, pivot to investigating replication lag, cache invalidation, HTTP caching, and ORM identity maps.

### 22.6. Step 6 — Choose the Fix by Root Cause

| Root Cause | Appropriate Fix |
|---|---|
| Mutated POJO/DTO only | Execute write command inside proper transaction |
| Detached entity | Load managed entity in transaction or merge with version/contract |
| Delayed flush | Understand ORM flush mode, test at transaction boundary; flush when early error detection is needed |
| Transaction rollback | Fix error/transaction flow; do not rely on post-rollback objects |
| UPDATE count=0 | Handle not-found/conflict/wrong-tenant per contract |
| Trigger/DB default changed value | `RETURNING`/refresh/readback from right source |
| Concurrent writer | `expectedVersion`, constraints/locking per invariant |
| Lost COMMIT ACK | Idempotency/reconciliation, do not retry with new ID |
| Stale replica/cache | Freshness-based routing or versioning/invalidation |
| Event emitted too early | Outbox/after-commit matching required reliability |
| API returns unsuitable entity | DTO separating command/result, check authz and transaction |

**No single extra `save()` call fixes all of the above simultaneously.**

## 23. Self-Check Exercises

### Exercise A — Setter on a Managed Entity

A `@Transactional` method loads a managed Order entity and calls `setStatus(CONFIRMED)` without calling `save()`. No exception occurs.

**Question:** Can it be saved? Why shouldn't you say the setter directly committed it?

**Hint:** In JPA, dirty checking can write changes on flush/commit if context/transaction/provider allow. The setter only changes the object field; commit is confirmed at the transaction boundary, not at the setter.

### Exercise B — Detached Object

An API receives an `OrderEntity` deserialized from a request, changes its status, and returns that entity without calling any repository.

**Question:** Will the database automatically update?

**Hint:** No. This object is detached/unmanaged in the current context. Use an authorized command DTO, load authoritative state, update inside a transaction, and guard concurrency.

### Exercise C — `saveAndFlush` With Outer Transaction Rollback

Method A calls `repository.saveAndFlush(order)` and returns the entity. Method B owns the outer transaction, later throws an exception, and rolls back.

**Question:** Can the order be considered durably saved?

**Hint:** No. Flush synchronizes pending SQL but does not commit the outer transaction. The object may retain the new value while the committed row remains unchanged.

### Exercise D — Non-Null Object ID

The client generates a UUID before INSERT, sends a response containing the UUID, yet INSERT is rejected by a DB CHECK constraint.

**Question:** Does the UUID prove the record exists?

**Hint:** No. An ID can be generated before DB statements and commit. Transaction outcome and constraint handling are required.

### Exercise E — Re-Reading With the Same `EntityManager`

After `setStatus(CONFIRMED)`, the service calls `entityManager.find()` with the old ID and receives an object with `CONFIRMED`.

**Question:** Does that prove the DB wrote it?

**Hint:** Not yet. The first-level cache/identity map can return the same managed instance. Verify committed state using a fresh transaction/context at the authoritative source.

### Exercise F — Updating a Stale Object

T1 reads account version 4 and holds the object. T2 updates the account to version 5. T1 submits the entire stale entity back to save.

**Question:** What can happen and how do you protect against it?

**Hint:** Lost update or optimistic-lock conflict. Use `@Version` or `UPDATE WHERE version=4`, do not arbitrarily merge all stale fields, and return conflict/refresh per contract.

### Exercise G — Trigger Modifies Value

Java INSERTs price `19.999` into a `numeric(12,2)` column, and the database stores `20.00` by scale coercion rules.

**Question:** Does the object getter reflect the exact committed value?

**Hint:** Not necessarily. Validate to avoid unintended rounding and read DB-generated/stored representations when the contract requires them.

### Exercise H — Event Sent Before COMMIT

Java sets Order `CONFIRMED` and publishes an event, then the transaction rolls back at the end.

**Question:** What wrong information could the consumer receive and what design mitigates this risk?

**Hint:** The consumer received `OrderConfirmed` even though the DB did not commit. Write an outbox row in the same local transaction, let a dispatcher publish after commit, and make consumers idempotent.

### Exercise I — Lost COMMIT Acknowledgment

The DB commits, but a socket error causes the application to receive an `SQLException`. The application retries creating a new record with a new UUID.

**Question:** What is the consequence and what protection is needed?

**Hint:** Can create a business duplicate. Use a stable idempotency key, UNIQUE constraint, authoritative reconciliation, and retry the exact intent.

### Exercise J — Replica Returns Stale Data

POST succeeds on primary; GET hits a replica that has not replayed yet and returns PENDING.

**Question:** Is this evidence that POST failed?

**Hint:** No. It may be replica lag. If the API requires read-your-writes, read from primary or check replica watermarks.

### Exercise K — Unit Test With In-Memory Fake

`FakeRepository` stores the same object reference in a `HashMap`. The test mutates the object and reads back from the fake seeing the new field without calling update.

**Question:** Has the test proven the persistence adapter is correct?

**Hint:** No. The outcome comes from mutable object aliasing. Real SQL/schema/transaction integration tests are needed.

### Exercise L — Checked Exception Without Rollback

A `@Transactional` method updates a managed entity and throws a checked exception not covered by rollback rules.

**Question:** Is the DB guaranteed to roll back?

**Hint:** No. Verify Spring rollback configuration and test with the actual exception type; default behavior usually rolls back on runtime exceptions/Errors, not all checked exceptions.

### Exercise M — `@Transactional` Called via `this`

An outer service method calls `this.innerTransactional()`, where the inner method has `@Transactional`; there is no outer transaction.

**Question:** Is the annotation guaranteed to apply?

**Hint:** With normal proxy-based Spring AOP, self-invocation bypasses the proxy; invoke through an appropriate bean/proxy boundary or change the design, then verify.

### Exercise N — Data Rolled Back Yet HTTP 200 Returned

A controller uses an entity after `setStatus(PAID)` to build the response before the transaction finishes. Afterward, a DB constraint error occurs.

**Question:** What false promise is the API making?

**Hint:** It equates a projected representation with a committed outcome. Success responses must align with the commit/business boundary per contract; handle transaction failures instead of sending premature success.

## 24. Review Checklist Before Treating Data as Saved

### Object State and ORM Mechanics

- [ ] Know whether the object is a POJO/DTO, managed, or detached; do not infer from setters.
- [ ] Do not use `ID != null` as proof the row committed.
- [ ] Understand `persist`, `merge`, dirty checking, `flush`, and provider-specific ID generation.
- [ ] Do not assume `save`/`saveAndFlush` always commits an independent transaction.
- [ ] Do not test persistence via getters on the very object just mutated.
- [ ] When verifying, read via an appropriate context/transaction without accidentally hitting first-level cache.

### Transactions and Failures

- [ ] Identify the exact transaction owner, propagation, and `DataSource`/manager.
- [ ] Confirm `@Transactional` calls actually pass through a proxy or appropriate interception mechanism.
- [ ] Check rollback rules and exception handling; do not swallow mandatory errors.
- [ ] Do not return committed status before the contracted transaction completes.
- [ ] Do not treat `flush` or affected row count as proof of outer COMMIT.
- [ ] Do not reuse rolled-back objects as authoritative data.
- [ ] Handle `UNKNOWN` COMMIT outcomes and idempotency when required.
- [ ] External DB-outside side effects are not mistaken as part of the local transaction.

### Concurrency and Data Invariants

- [ ] Locking/versioning or lost-update controls exist for concurrent writers.
- [ ] `UPDATE`/`DELETE` checks tenant, ID, status, and `expectedVersion` appropriately.
- [ ] Key invariants are enforced at the DB/transaction level, not only on objects.
- [ ] Verified constraints/defaults/triggers/generated values and data type mappings.
- [ ] If using JPA `@Version`, test conflicts at flush/commit, not only setters.
- [ ] Do not merge an entire stale detached entity from a request when only partial updates are needed.

### Read Paths, Events, and Security

- [ ] Distinguish primary, replicas, caches, and ORM first-level cache.
- [ ] Read-your-writes is explicitly designed if the API promises immediate post-write reads.
- [ ] Do not update caches to committed state before DB commit without an appropriate protocol.
- [ ] Events/notifications follow outbox/after-commit policies with clearly understood limits.
- [ ] Controllers do not bind/return arbitrary JPA entities containing internal fields or privileges.
- [ ] Tenant/actor come from a trusted security context, not client claims.

### Testing and Operations

- [ ] Real PostgreSQL tests exist when contracts depend on SQL, constraints, or isolation.
- [ ] Tests cover rollback after setter and after flush.
- [ ] Tests cover readback using a fresh transaction/connection after commit.
- [ ] Tests cover concurrent writers, stale versions, and cross-tenant mutations.
- [ ] Tests cover commit timeout, idempotent retry, or reconciliation when required by business rules.
- [ ] Tests verify side effects are not emitted when the business transaction rolls back.
- [ ] Traces/metrics capture transaction outcome, version, SQLSTATE, source role, and correlation ID.
- [ ] Do not log sensitive plaintext/secrets merely to prove SQL ran.
- [ ] An investigation runbook exists when the object looks right but DB data disagrees.

## 25. Conclusion

The pitfall **"Treating in-object data as persisted data"** stems from conflating two worlds: Java memory can change immediately upon a setter call, whereas a database accepts and exposes state strictly according to its own SQL, constraints, transactions, commits, and replication.

A reliable persistence design must always answer four questions:

1. **What state is the object in?** POJO, managed, or detached?
2. **What has the database actually done?** Received a request, executed SQL, flushed, or committed?
3. **Which data is authoritative and who is reading?** Primary, replica, cache, or persistence context?
4. **What failure and concurrency guarantees exist?** Rollback, conflicts, ambiguous commits, idempotency, and external side effects?

**Remember:** values inside an object can represent intent, a snapshot, or a tentative result. They become persisted data in the business sense only when persistence and transaction boundaries actually satisfy the contract. Verify that using committed state, data invariants, and independent tests rather than trusting a getter or the name `save()`.
