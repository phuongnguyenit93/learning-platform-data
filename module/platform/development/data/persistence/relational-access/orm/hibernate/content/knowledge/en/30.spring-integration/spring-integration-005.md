# Propagation, Isolation, Timeout, and Exception-Based Rollback Policies in Spring Transactions

In a Spring application combined with Hibernate/JPA, declaring `@Transactional` helps bound a **unit of work**: a sequence of data read/write operations that either commit together or roll back according to a defined policy. However, this annotation is not merely an on/off switch for transactions. It also describes **how to participate in an existing transaction (propagation)**, **the level of data isolation (isolation)**, **transaction time limits (timeout)**, and **when to roll back based on exception type**.

These four option groups are frequently confused:

- **Propagation** answers: should this method join the caller's transaction, or start a new one?
- **Isolation** answers: how is this transaction allowed to observe concurrent changes from other transactions?
- **Timeout** answers: within what time limit is the transaction allowed to operate, and how does the system respond upon expiration?
- **Rollback rules** answer: if the method terminates with an exception, should Spring request a commit or a rollback?

Choices must align with the **transaction manager**, **database**, **JDBC driver**, **Spring proxy mechanism**, and **Hibernate persistence context**. A syntactically valid configuration may fail to execute as expected if the method does not pass through a transactional proxy or if the DBMS does not support the corresponding feature.

This lesson focuses on Spring Framework 6.x / Spring Boot 3.x with Hibernate ORM 6.x and Jakarta Persistence (Java 17+), while explaining principles that continue to apply to newer releases. Examples are split by scenario to make transaction boundaries easy to see, without assuming every illustrative snippet is a complete runnable project lacking dependencies and mappings.

## 1. Transaction Boundaries Coordinate Spring, Hibernate, and the Database

Suppose a user places an order. The service must save the `Order`, deduct inventory, and write an internal history record. If one operation fails, the system should not be left in a half-updated state.

~~~java
@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final InventoryService inventory;

    public CheckoutService(
            OrderRepository orders,
            InventoryService inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public Long checkout(CheckoutCommand command) {
        Order order = Order.from(command);
        orders.save(order);

        inventory.reserve(
                command.productId(),
                command.quantity()
        );

        return order.getId();
    }
}
~~~

In this example, `@Transactional` is `org.springframework.transaction.annotation.Transactional`, not the identically named annotation from `jakarta.transaction`. Spring uses a transaction interceptor together with the configured `PlatformTransactionManager` to start/join a transaction before entering the method and decide commit/rollback when the method ends.

With `JpaTransactionManager`, Spring manages the transactional `EntityManager`; Hibernate uses the corresponding `Session`/`PersistenceContext` to track managed entities and flush changes into the JDBC/database transaction. After commit, data is durably persisted per database guarantees; after rollback, DML operations belonging to the transaction are undone per the DB's ACID capabilities.

**Key point:** the annotation does not automatically create a distributed transaction covering everything. An HTTP call to a payment gateway, a sent email, or a message published straight to a broker **does not automatically roll back with the JDBC transaction**. If coordinating a database and external systems is required, use an outbox, saga, or appropriate consistency design rather than assuming `@Transactional` can "undo" external side effects.

### 1.1. Flow Diagram

~~~mermaid
sequenceDiagram
    participant Caller as Caller / Controller
    participant Proxy as Spring Transaction Proxy
    participant TM as JpaTransactionManager
    participant EM as EntityManager / Hibernate
    participant DB as Database
    Caller->>Proxy: checkout(command)
    Proxy->>TM: Begin or join transaction
    TM->>EM: Bind transactional EntityManager
    Proxy->>EM: Invoke service business logic
    EM->>DB: SQL on flush / query
    alt Method succeeds and transaction can commit
        Proxy->>TM: Commit
        TM->>EM: Flush if needed
        EM->>DB: COMMIT
    else Exception matches rollback rule
        Proxy->>TM: Rollback / mark rollback-only
        EM->>DB: ROLLBACK
    end
    Proxy-->>Caller: Result or exception
~~~

Depending on the flush mode, `INSERT`/`UPDATE` statements may be sent earlier than commit time; Hibernate can also auto-flush before a query. **Seeing an SQL UPDATE in the log does not mean the transaction has committed.**

### 1.2. Spring Transactions Differ from the Persistence Context

| Concept | Role |
| --- | --- |
| `@Transactional` | Declares transaction attributes on a method/class via Spring |
| `PlatformTransactionManager` | Coordinates begin/commit/rollback per persistence resource type |
| `JpaTransactionManager` | Manages JPA `EntityManager` transactions, with optional JDBC integration |
| `EntityManager` / Hibernate `Session` | Tracks entity identity, managed state, and dirty checking |
| JDBC `Connection` | Channel for executing SQL within a database transaction |
| Database transaction | Enforces isolation, locking, commit/rollback |
| Connection pool (e.g., HikariCP) | Lends/reuses connections; **does not determine propagation** |

These layers collaborate but are not identical. An `EntityManager` can exist within an extended context while physical transactions begin and end at service boundaries. Returning a connection to the pool does not automatically erase data held by Hibernate in the persistence context if that context remains active.

## 2. Declaring @Transactional Attributes

Spring's annotation allows configuring four main groups:

~~~java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(
    propagation = Propagation.REQUIRED,
    isolation = Isolation.READ_COMMITTED,
    timeout = 15,
    rollbackFor = BusinessCheckedException.class
)
public void process() throws BusinessCheckedException {
    // DML / ORM operations
}
~~~

- `propagation` defaults to `REQUIRED`.
- `isolation` defaults to `DEFAULT` (uses the transaction manager/DB's default isolation level).
- `timeout` defaults to the transaction manager's setting, usually with no per-method timeout set.
- Spring's default rollback rule normally **rolls back on `RuntimeException` and `Error`**, yet **does not roll back solely for a checked `Exception`**; details are analyzed in the rollback section.
- `readOnly` defaults to `false`; it is an optimization hint, not equivalent to completely blocking writes.

You can place `@Transactional` on a class as a default, then override on individual methods:

~~~java
@Service
@Transactional(readOnly = true)
public class ProductService {

    public ProductDto get(Long id) {
        // Defaults to readOnly = true.
        return loadDto(id);
    }

    @Transactional(readOnly = false)
    public void changePrice(Long id, BigDecimal value) {
        // Writes data, overriding readOnly.
    }
}
~~~

Do not put the annotation on every method out of habit. Place **transaction boundaries by use case**, typically at the service/application layer; repositories performing DB operations participate within that transaction.

## 3. Propagation: How Does a Method Participate in an Existing Transaction?

Spring provides seven primary `Propagation` values:

| Mode | When caller has no transaction | When caller already has a transaction | Typical scenario |
| --- | --- | --- | --- |
| `REQUIRED` | Creates new | Joins the same transaction | Default business service |
| `REQUIRES_NEW` | Creates new | Suspends outer, creates independent physical transaction | Logging/auditing needing separate commit |
| `NESTED` | Usually creates new transaction if manager supports | Creates nested scope via JDBC savepoint on same physical transaction | Optional rollback of one JDBC step |
| `SUPPORTS` | Runs without transaction | Joins existing transaction | Read utility that may participate |
| `NOT_SUPPORTED` | Runs without transaction | Suspends existing transaction to run outside it | Work that shouldn't hold a DB transaction |
| `MANDATORY` | Throws error | Must join existing transaction | API only valid inside an opened unit of work |
| `NEVER` | Runs without transaction | Throws error | API that must run outside transactions |

`REQUIRED` and `REQUIRES_NEW` are usually the two modes needing the deepest understanding. `NESTED` has significant support differences between JDBC and JPA.

### 3.1. REQUIRED: The Default Choice

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final StockService stocks;

    @Transactional(propagation = Propagation.REQUIRED)
    public void placeOrder(PlaceOrderCommand command) {
        orders.save(new Order(command));

        // If StockService.reserve() also uses REQUIRED,
        // both operations join the same physical transaction.
        stocks.reserve(command.productId(), command.quantity());
    }
}
~~~

If `placeOrder()` is called outside any transaction, Spring starts a new one. If called from another transactional method via proxy, it joins the existing transaction.

~~~text
Controller
  -> OrderService.placeOrder() [REQUIRED, opens TX #1]
       -> StockService.reserve() [REQUIRED, joins TX #1]
  -> Commit TX #1
~~~

If `reserve()` throws an unchecked exception and it passes through the transactional interceptor, the transaction normally rolls back. If an inner `REQUIRED` marks the shared transaction rollback-only yet the outer method catches the exception and tries to commit, `UnexpectedRollbackException` can occur (see section 13).

### 3.2. REQUIRED Does Not Create a "Separate Transaction Per Method"

With two service methods both using `REQUIRED`:

~~~java
@Transactional
public void execute() {
    serviceA.stepA();
    serviceB.stepB();
}
~~~

if both calls go through Spring transactional proxies with no propagation override, they **share the same physical transaction**. There is no "commit at the end of `stepA()` before starting `stepB()`," because `stepA` only creates a logical transaction scope joining the existing transaction.

Interceptor **logical scope** and **physical DB transaction** are not always one-to-one.

## 4. REQUIRES_NEW: Transaction Independent of the Outer One

`REQUIRES_NEW` always requests a separate physical transaction. When an outer transaction exists, Spring suspends the outer resources/context and starts a new inner transaction.

~~~java
@Service
public class AuditService {
    private final AuditRepository audits;

    public AuditService(AuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String requestId, String outcome) {
        audits.save(new AuditEvent(requestId, outcome));
    }
}
~~~

Caller:

~~~java
@Service
public class PaymentApplicationService {
    private final AuditService audit;
    private final PaymentRepository payments;

    @Transactional
    public void confirm(String paymentId) {
        payments.markConfirmed(paymentId);  // Outer TX.
        audit.recordAttempt(paymentId, "ATTEMPT"); // Separate TX.
        throw new IllegalStateException("Business operation failed");
    }
}
~~~

If `recordAttempt` returns normally and the inner transaction commits, the audit record **can still persist** after the outer transaction rolls back due to the exception. This is one of the common purposes of `REQUIRES_NEW`.

### 4.1. What Happens When the Inner Fails?

~~~text
Outer TX A begins
    -> Inner REQUIRES_NEW TX B begins
        -> INSERT audit
        -> error -> ROLLBACK B
    -> Outer A continues if caller catches error and isn't marked rollback-only
    -> COMMIT A or ROLLBACK A per policy
~~~

An inner rollback does not automatically roll back A if the exception is properly handled by the outer method and A was not marked rollback-only for another reason. Conversely, if an unchecked exception escapes the outer transactional boundary, Spring still rolls back A per the outer rules. Independence is at the **physical transaction boundary**, not a guarantee that all exceptions will be ignored.

### 4.2. Connections and Resource Usage

If outer TX A is holding a database connection, inner TX B typically must acquire **another connection** from the pool to execute independently. When many threads simultaneously hold outer transactions and open inner `REQUIRES_NEW` transactions:

- The pool may run out of free connections.
- Threads wait on each other or hit connection acquisition timeouts.
- The inner transaction may wait on locks held by the outer transaction.
- Throughput drops even though the code looks "simple."

Therefore, Spring warns against using `REQUIRES_NEW` indiscriminately when connection pools are small. Size the pool based on **concurrent transactions and maximum nesting depth**, and keep transactions short.

### 4.3. REQUIRES_NEW Is Not a Way to Hide Data Errors

If the outer transaction holds a managed entity with uncommitted/unflushed changes, the inner transaction does not automatically see those uncommitted outer changes. The inner transaction reads the DB under its own isolation. Do not pass an outer entity into an inner transaction assuming it is managed by the inner persistence context.

It is better to pass identifiers/immutable values and reload data inside the inner transaction when needed, while avoiding designs where the inner transaction must read rows locked by the outer transaction.

### 4.4. Should Audits Be Recorded with REQUIRES_NEW?

Yes, if the audit transaction is a relatively independent internal record. Yet it will still fail if the database is unavailable. If the requirement is "audit must never be lost even when the primary DB transaction fails," examine audit/event delivery architecture, off-DB logging, or an appropriate outbox. Do not treat `REQUIRES_NEW` as a distributed transaction with absolute durability.

## 5. NESTED: Savepoint, Not an Independent Transaction

`NESTED` typically relies on JDBC savepoints within **the same physical database transaction**:

~~~text
Outer TX begins
  INSERT A
  SAVEPOINT S
    INSERT B
    error
  ROLLBACK TO SAVEPOINT S   -> B is cancelled
  INSERT C
COMMIT outer TX             -> A and C are committed
~~~

If the outer transaction ultimately rolls back, **all outer and nested changes roll back too**. A savepoint only allows rolling back to a point within the same transaction; it cannot commit independently like `REQUIRES_NEW`.

### 5.1. Example with JDBC and DataSourceTransactionManager

~~~java
@Service
public class JdbcBatchService {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate outer;
    private final TransactionTemplate nested;

    public JdbcBatchService(
            JdbcTemplate jdbc,
            DataSourceTransactionManager manager
    ) {
        this.jdbc = jdbc;

        outer = new TransactionTemplate(manager);
        outer.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRED
        );

        nested = new TransactionTemplate(manager);
        nested.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_NESTED
        );
    }

    public void execute() {
        outer.executeWithoutResult(outerStatus -> {
            jdbc.update("insert into required_events(id) values (?)", 1L);

            try {
                nested.executeWithoutResult(nestedStatus -> {
                    jdbc.update(
                        "insert into optional_events(id) values (?)",
                        2L
                    );
                    throw new IllegalArgumentException(
                        "Optional operation failed"
                    );
                });
            } catch (IllegalArgumentException ex) {
                // Nested scope rolls back to savepoint.
            }

            jdbc.update("insert into required_events(id) values (?)", 3L);
        });
    }
}
~~~

This example assumes the tables exist and the JDBC driver supports savepoints. `DataSourceTransactionManager` suits JDBC-based operations and does not replace transaction management for a full JPA/Hibernate `EntityManager`.

### 5.2. NESTED with JpaTransactionManager/Hibernate

**Do not assume `Propagation.NESTED` is safely supported in JPA.** `JpaTransactionManager` does not enable nested transactions for JPA `EntityManager` in a manner equivalent to JDBC savepoints; nested/savepoint support depends on the transaction manager, JDBC driver, and configuration. Even when a JDBC savepoint exists, **the Hibernate persistence context is not fully "rewound"** to its pre-savepoint state: managed entities, snapshots, and pending changes in the `Session` may become out of sync with the DB after rolling back to a savepoint.

Therefore:

- If a workflow needs partial rollback over JDBC, verify `DataSourceTransactionManager`, savepoint support, and integration tests.
- If using JPA/Hibernate entities, usually redesign the unit of work or use `REQUIRES_NEW` when independent commit/rollback is genuinely needed.
- Do not casually enable `nestedTransactionAllowed` and assume all JPA state will roll back cleanly with exact semantics.
- Do not keep using a Hibernate `Session` after an uncontrolled persistence/JDBC failure, even if you think of JDBC savepoints.

### 5.3. When Should NESTED Be Used?

In a JDBC scenario needing multiple optional sub-steps while committing the final result together. Choose it only with clear guarantees regarding savepoints, exception handling, and application state consistency. For ORM-based domain workflows, splitting explicit transaction boundaries is usually easier to maintain.

## 6. SUPPORTS, NOT_SUPPORTED, MANDATORY, and NEVER

### 6.1. SUPPORTS

~~~java
@Transactional(propagation = Propagation.SUPPORTS, readOnly = true)
public ProductSnapshot summarize(Long id) {
    return querySummary(id);
}
~~~

If the caller has a transaction, the method joins it. If not, the method may run without a self-created physical transaction. Do not mistake `SUPPORTS` for "always having a consistent read snapshot": without an outer transaction, `SELECT` queries may follow connection autocommit behavior.

Spring may synchronize certain resources even within a scope lacking a physical transaction, depending on manager and settings. Define clear data contracts if the method executes multiple `SELECT` statements.

### 6.2. NOT_SUPPORTED

~~~java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
public void generateNonTransactionalReport() {
    // Executed outside any existing transaction.
}
~~~

If the caller already opened a transaction, Spring suspends it while this method executes, then resumes it afterward. The typical goal is avoiding holding a transaction open around long work that does not require database atomicity.

**Warning:** `NOT_SUPPORTED` does not mean SQL inside the method "uses no database transaction" at the DBMS level. Individual JDBC statements still run per connection autocommit/defaults. If the method needs multiple DML statements to commit atomically, `NOT_SUPPORTED` is unsuitable.

### 6.3. MANDATORY

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public void updateReservationWithinExistingUnitOfWork(Long id) {
    // Valid only if caller already opened a transaction.
}
~~~

If no transaction exists, Spring throws an exception before running business logic. Useful when a method must never open an independent transaction on its own because it must belong to a larger use case.

### 6.4. NEVER

~~~java
@Transactional(propagation = Propagation.NEVER)
public void checkNonTransactionalContract() {
    // May only execute when no transaction exists.
}
~~~

If the caller is inside a transaction, Spring throws an exception. Unlike `NOT_SUPPORTED`, `NEVER` **does not suspend** the outer transaction to continue; it rejects that situation.

### 6.5. Quick Selection Table

| Requirement | Suggestion |
| --- | --- |
| Entire service workflow succeeds/fails together | `REQUIRED` |
| One DB operation must commit separately regardless of outer rollback | `REQUIRES_NEW` |
| Roll back one JDBC branch to savepoint while committing outer together | `NESTED` with supporting manager/driver |
| Enforce transaction opened by caller | `MANDATORY` |
| Join if transaction exists, okay without | `SUPPORTS` |
| Step out of transaction for work not needing atomicity | `NOT_SUPPORTED` |
| Strictly forbidden from running inside caller's transaction | `NEVER` |

Choose propagation based on **business semantics**, not to "reduce the number of `@Transactional` methods."

## 7. Isolation: Data Isolation Level Between Transactions

Isolation is a database transaction attribute governing how concurrent operations affect each other. Spring provides `Isolation` values:

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void updateProduct() {
    // ...
}
~~~

Values:

- `DEFAULT`: uses the datasource/database default.
- `READ_UNCOMMITTED`.
- `READ_COMMITTED`.
- `REPEATABLE_READ`.
- `SERIALIZABLE`.

**Isolation is not a Hibernate Session-only property.** Spring passes the request down to the transaction manager/connection as supported, while the DBMS enforces visibility/locking/MVCC rules. Exact behavior varies across PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle.

### 7.1. Concurrency Phenomena to Know

**Dirty read:** transaction A reads data written by transaction B before B commits; if B rolls back, A read an uncommitted, non-durable value.

**Non-repeatable read:** A reads the same row twice and sees two different values because B committed an update in between.

**Phantom:** A re-runs a predicate query and sees the set of matching rows change because another transaction inserted, deleted, or modified qualifying rows.

**Lost update:** two transactions read the same value, compute updates concurrently, and the later write silently overwrites the earlier result. Using `REPEATABLE_READ` does not make every DBMS automatically prevent every variant of lost updates; ORMs typically need `@Version`, locks, or appropriate atomic updates.

**Write skew:** two transactions read related data and update different rows, jointly violating a cross-row invariant without adequate isolation/constraints.

### 7.2. Isolation Level Overview Table

| Isolation | Standard Direction | Remaining Considerations |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Allows the least isolated reads per SQL standard | Many DBMSs do not actually expose dirty reads or map it higher |
| `READ_COMMITTED` | Does not see uncommitted changes from other transactions | Non-repeatable/phantom reads can occur depending on DBMS |
| `REPEATABLE_READ` | Preserves repeatable row reads per standard | Phantom/MVCC details and update conflicts depend on DBMS |
| `SERIALIZABLE` | Targets outcomes equivalent to serial execution | Can trigger blocking/deadlocks/serialization failures requiring full transaction retry |
| `DEFAULT` | Uses default managed by database/connection | Not a fixed level across environments |

Do not treat the table as an absolute guarantee for every phenomenon in every database. For example, PostgreSQL treats `READ_UNCOMMITTED` practically like `READ_COMMITTED`; snapshot and phantom implementations in each DBMS can differ from minimal SQL standard descriptions.

### 7.3. READ_COMMITTED Example

Suppose a service reads total stock and then reads it again:

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public InventoryView inspect(Long productId) {
    int before = inventoryRepository.available(productId);
    performAnotherDatabaseRead();
    int after = inventoryRepository.available(productId);
    return new InventoryView(before, after);
}
~~~

If another transaction commits a stock change between the two `SELECT` statements, under `READ_COMMITTED` on some DBMSs `after` can differ from `before`. **The L1 persistence context can complicate this further** if a repository calls entity `find()` and returns a managed object instead of a scalar query. Isolation and L1 loaded state are two separate layers.

### 7.4. SERIALIZABLE and Retry Mechanisms

~~~java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void allocateUniqueSlot(Long slotId) {
    // Check condition then write inside DB transaction.
}
~~~

Higher isolation levels can cause the database to return serialization failures, lock timeouts, or deadlock victim errors under concurrent workloads. Do not simply catch the exception and continue inside the failed transaction. The right approach in most cases is to **roll back the entire attempt**, then retry **the entire unit of work** in a new transaction, provided the operation is idempotent and the retry policy is appropriate.

Do not place retries arbitrarily inside the same Hibernate `Session`/transaction that hit a database failure. Use an orchestration boundary outside the transactional method, with backoff and a retry limit, optionally combined with an idempotency key.

## 8. Isolation Only Takes Effect When Creating a New Transaction

Suppose an outer service opens a transaction:

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void outer() {
    innerService.inner();
}
~~~

Inner method:

~~~java
@Transactional(
    propagation = Propagation.REQUIRED,
    isolation = Isolation.SERIALIZABLE
)
public void inner() {
    // ...
}
~~~

Because inner `REQUIRED` **joins an existing transaction**, it cannot upgrade the outer physical transaction to `SERIALIZABLE` merely via its annotation. Under standard default configuration, the inner isolation attribute is generally not applied because no new transaction starts.

If you want Spring to flag mismatches between inner isolation/read-only settings and an existing transaction, some transaction managers support `validateExistingTransaction`. That **rejects mismatched configurations** rather than switching isolation mid-flight.

### 8.1. REQUIRES_NEW Has Its Own Isolation

~~~java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    isolation = Isolation.SERIALIZABLE
)
public void isolatedWrite() {
    // Has its own physical transaction per manager/DB.
}
~~~

Here Spring requests a new transaction, giving the new isolation setting a chance to apply. DBMS/driver support for that level and the costs of locks/serialization failures still apply.

### 8.2. Isolation Does Not Replace Optimistic Locking

Entity:

~~~java
@Entity
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private int availableQuantity;
}
~~~

`@Version` helps Hibernate detect certain concurrent updates to the same entity. It is an ORM optimistic concurrency mechanism, distinct from DB transaction isolation levels. For inventory updates, you may also need atomic SQL updates, pessimistic locks, or DB constraints to protect invariants.

Do not choose `SERIALIZABLE` as a blanket solution for every workflow when a specific version/constraint rule can be faster and clearer.

## 9. Timeout: Bounding Transaction Duration

Spring lets you declare a timeout in seconds:

~~~java
@Transactional(timeout = 20)
public void recalculatePrices() {
    // ...
}
~~~

When Spring **creates a new transaction**, the timeout attribute is passed to the transaction manager per its execution capabilities. Timeout should not be viewed as a timer guaranteeing immediate abortion of the Java method the instant the clock hits 20 seconds.

### 9.1. Transaction Timeout Differs from Query Timeout

| Timeout Type | What It Bounds | Example |
| --- | --- | --- |
| Spring transaction timeout | Transaction deadline tracked by manager | `@Transactional(timeout = 20)` |
| JPA/Hibernate query timeout | How long one statement/query may run per provider/driver | `query.setHint("jakarta.persistence.query.timeout", 5000)` |
| JDBC statement timeout | Driver/database statement execution duration | `Statement.setQueryTimeout(seconds)` |
| JDBC connection acquisition timeout | Wait time to borrow connection from pool | HikariCP `connectionTimeout` |
| Network/socket timeout | Network/driver I/O wait time | Driver-specific |
| HTTP request timeout | Request handling deadline at web layer | Web server/gateway-specific |

A request may exceed its HTTP timeout while the DB transaction continues on its thread if the system does not actively cancel it. A DB statement may time out before the Spring transaction timeout. And a method blocked on an external HTTP call is not automatically interrupted at the exact millisecond by Spring's transaction timeout like a thread-interrupt deadline.

### 9.2. Transaction Timeout with Nested REQUIRED

Outer:

~~~java
@Transactional(timeout = 60)
public void outer() {
    innerService.inner();
}
~~~

Inner:

~~~java
@Transactional(
    propagation = Propagation.REQUIRED,
    timeout = 5
)
public void inner() {
    // Joins outer physical transaction.
}
~~~

When `inner` joins an existing transaction, it **cannot guarantee enforcing a brand-new 5-second physical timeout**. Timeout settings on `inner` primarily apply when `inner` **starts a new transaction**. The outer transaction's deadline continues to govern SQL execution.

If business logic requires a specific query to finish within 5 seconds even though the outer transaction permits longer, configure a dedicated **query/statement timeout** and handle the exception per policy.

### 9.3. REQUIRES_NEW Has Its Own Timeout

~~~java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    timeout = 10
)
public void writeAudit() {
    // Separate transaction, separate deadline per manager.
}
~~~

When the outer transaction is suspended, the inner transaction can receive a 10-second timeout for its new physical transaction. This does not prevent the inner transaction from waiting on connections/locks depending on where the timeout is enforced, as enforcement depends on the manager, driver, and JDBC calls.

### 9.4. Query Timeout with JPA

~~~java
List<Product> products = em.createQuery(
        "select p from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setHint("jakarta.persistence.query.timeout", 5000)
    .getResultList();
~~~

The value of `jakarta.persistence.query.timeout` is specified in **milliseconds** in JPA query hints, unlike `@Transactional(timeout = 20)` which is in **seconds**. Query hint support varies across providers/dialects/drivers; inspect logs and test against the real DBMS.

Hibernate also provides a query-specific timeout API in seconds:

~~~java
session.createQuery(
        "from Product p where p.status = :status",
        Product.class
    )
    .setParameter("status", ProductStatus.ACTIVE)
    .setTimeout(5)
    .getResultList();
~~~

These APIs are not mechanically interchangeable; check the semantics, units, and exceptions of your Hibernate/JPA version.

### 9.5. Timeout Is an Error Signal Requiring Safe Rollback

When a query/transaction timeout causes a JDBC/Hibernate exception, the transaction may be marked rollback-only or the connection may be marked failed by the driver/DBMS. Do not continue executing ORM operations on the same `Session` and try to commit "the rest."

Normally:

1. Let the exception exit the transactional boundary or explicitly mark rollback.
2. Roll back and end the unit of work.
3. Log structured details with a request correlation ID and safe query info.
4. Retry in a **new transaction** if the operation is idempotent and the error is transient.
5. Inspect indexes/query plans/locks/pool load to address the root cause.

Do not simply raise timeouts to huge values to mask a bad query plan or transactions holding locks too long.

## 10. readOnly: Optimization Hint, Not a Rollback Policy

~~~java
@Transactional(readOnly = true)
public ProductDetails loadDetails(Long id) {
    return repository.loadDetails(id);
}
~~~

`readOnly=true` is a **hint** to the transaction manager/provider. With Hibernate, some Spring integrations adjust flush mode and read-only behavior to reduce overhead in read use cases. Yet it **does not mean** every database/driver will reject every write operation, and it is not an authorization or absolute data-protection mechanism.

Dangerous example if misunderstood:

~~~java
@Transactional(readOnly = true)
public void accidentallyWrite(Long id) {
    repository.save(new AuditRecord(id));
}
~~~

The application might fail, skip flushing, or actually write depending on context/manager/DB, so never rely on `readOnly` to enforce the invariant "this method cannot write." Use database permissions, clear API design, and tests if a read-only guarantee is required.

### 10.1. readOnly When Joining an Existing Transaction

An inner `@Transactional(readOnly = true, propagation = REQUIRED)` joining an outer write transaction does not necessarily make the physical transaction read-only. Conversely, an inner write method joining an outer read-only transaction may hit unsuitable conditions. Settings of the outer physical transaction generally govern actual behavior; validation depends on the transaction manager.

### 10.2. Isolation, readOnly, and Timeout Do Not Mean the Same Thing

- Isolation controls how concurrent transactions view data.
- Read-only hints can optimize read paths.
- Timeout bounds duration.
- Propagation determines whether a new transaction starts or joins.
- Rollback rules govern exception responses at boundaries.

Never infer the behavior of one option from another.

## 11. Default Rollback: RuntimeException/Error vs Checked Exception

One of the most dangerous mistakes in Spring transaction integration is assuming **if a method throws any Exception, the transaction automatically rolls back**. Under Spring's common default rules:

- If a method throws an uncaught `RuntimeException` exiting the transaction interceptor: **rollback**.
- If a method throws an `Error`: **rollback**.
- If a method throws a checked `Exception` (not a `RuntimeException`): Spring **does not mark rollback based solely on that exception type**, unless matching rollback rules are configured or the transaction is already rollback-only for another reason.

Example:

~~~java
public class PriceValidationException extends Exception {
    public PriceValidationException(String message) {
        super(message);
    }
}
~~~

~~~java
@Transactional
public void updateThenValidate(Long productId)
        throws PriceValidationException {

    Product product = em.find(Product.class, productId);
    product.changePrice(new BigDecimal("999.00"));

    throw new PriceValidationException("Manual approval required");
}
~~~

If this checked exception exits the proxy with no additional rule, Spring's default interceptor may **commit** the transaction even though the method threw an exception. The caller receiving the exception **does not prove the database rolled back**.

Of course, if the persistence layer already hit a constraint failure and marked the transaction rollback-only beforehand, commit can still fail. Method-level rollback rules cannot "rescue" a DB transaction already marked unable to commit.

### 11.1. Default Behavior Table

| Method Exit | Spring Default Rollback Rule | Notes |
| --- | --- | --- |
| Normal return | Attempts commit if boundary owns transaction | Can fail at flush/commit |
| `IllegalArgumentException` | Rollback | Unchecked `RuntimeException` |
| `IllegalStateException` | Rollback | Unchecked |
| `DataIntegrityViolationException` | Rollback | Spring `DataAccessException` is runtime |
| `OptimisticLockException` | Rollback | Jakarta Persistence runtime exception |
| `IOException` | Does not roll back automatically by checked type alone | Requires `rollbackFor` if domain wants rollback |
| Domain checked `Exception` | Does not roll back by default | Needs explicit rule |
| `Error` | Rollback | Severe error, should not be swallowed |

The table assumes the method actually goes through the Spring transactional interceptor. If the annotation is skipped due to self-invocation, this table cannot predict boundary behavior.

## 12. Defining rollbackFor and noRollbackFor

### 12.1. Rolling Back on Checked Exceptions

~~~java
@Transactional(
    rollbackFor = StockAllocationException.class
)
public void placeOrder(PlaceOrderCommand command)
        throws StockAllocationException {

    orders.save(new Order(command));
    stockAllocator.reserve(command.productId(), command.quantity());

    // If reserve throws checked StockAllocationException,
    // Spring rolls back the transaction because of rollbackFor.
}
~~~

Exception:

~~~java
public class StockAllocationException extends Exception {
    public StockAllocationException(String message) {
        super(message);
    }
}
~~~

You do not have to turn every domain exception into a `RuntimeException` just to get rollback if checked exceptions make sense in your API. Use `rollbackFor` where business logic requires atomicity.

Multiple types can be listed:

~~~java
@Transactional(
    rollbackFor = {
        StockAllocationException.class,
        ExternalValidationException.class
    }
)
public void process() throws StockAllocationException,
                             ExternalValidationException {
    // ...
}
~~~

### 12.2. Not Rolling Back on an Acceptable Exception Type

~~~java
@Transactional(
    noRollbackFor = DuplicateRequestException.class
)
public void acceptRequest(String requestId) {
    requestRepository.markSeen(requestId);

    if (requestRepository.alreadyProcessed(requestId)) {
        throw new DuplicateRequestException(requestId);
    }
}
~~~

If `DuplicateRequestException` is a `RuntimeException` **merely representing a business outcome that does not corrupt the transaction**, `noRollbackFor` can allow prior valid changes to commit. Still, weigh the example carefully: if "already processed" is an idempotency check, returning a normal business result instead of throwing an exception may be cleaner.

**Do not use noRollbackFor on serious persistence errors** to force a commit:

~~~java
// Discouraged:
@Transactional(noRollbackFor = DataIntegrityViolationException.class)
public void unsafeWrite() {
    repository.save(...);
}
~~~

On a constraint violation, the database or Hibernate `Session` may already be in an unsafe state and the transaction may be rollback-only; `noRollbackFor` does not restore a healthy transaction. Roll back and use a new unit of work.

### 12.3. Prefer Type-Safe Rules

Prefer:

~~~java
@Transactional(
    rollbackFor = PaymentRejectedException.class,
    noRollbackFor = CustomerAlreadyNotifiedException.class
)
~~~

over name-based attributes like `rollbackForClassName` and `noRollbackForClassName`, because class-based attributes assist refactoring and reduce ambiguity.

Spring supports pattern-based rules:

~~~java
@Transactional(rollbackForClassName = "com.example.sales.BusinessException")
~~~

Pattern matching matches by **substring of the exception class name**, not a regular expression with strict package/type boundaries. An overly broad pattern like `"Exception"` can match unintended exceptions, including nested class names or suffixes. Whenever possible, use `rollbackFor = SomeException.class`.

### 12.4. When Multiple Rules Match

Spring picks the strongest/most specific matching rule via its rule-matching mechanism. However, complex exception hierarchies and overlapping patterns are hard to read. Keep policies simple:

- Use an intentional domain exception hierarchy.
- Use class-based rules.
- Avoid declaring `rollbackFor = Exception.class` and then piling on conflicting `noRollbackFor` rules if a cleaner API design is possible.
- Test critical error paths with integration tests.

## 13. UnexpectedRollbackException: Inner REQUIRED Marked Rollback-Only

A situation that often surprises developers:

~~~java
@Service
public class OuterService {
    private final InnerService inner;
    private final OrderRepository orders;

    @Transactional
    public void execute() {
        orders.save(new Order(...));

        try {
            inner.doSomething();
        } catch (IllegalStateException ex) {
            // Caller thinks catching the error allows committing.
        }

        orders.save(new Order(...));
    }
}
~~~

Inner:

~~~java
@Service
public class InnerService {
    @Transactional(propagation = Propagation.REQUIRED)
    public void doSomething() {
        throw new IllegalStateException("Something failed");
    }
}
~~~

Sequence of events:

1. Outer opens physical transaction A.
2. Inner `REQUIRED` joins A.
3. Inner throws `IllegalStateException` through `InnerService`'s transactional interceptor.
4. The interceptor applies rollback rules and **marks transaction A rollback-only**.
5. Outer catches the exception and returns normally.
6. Outer's interceptor tries to commit A.
7. Because A is rollback-only, Spring rolls back and may throw `UnexpectedRollbackException` to inform the caller that commit did not happen.

~~~mermaid
flowchart TD
    A["Outer REQUIRED: open TX A"] --> B["Inner REQUIRED: join TX A"]
    B --> C["Inner throws RuntimeException"]
    C --> D["Inner interceptor marks A rollback-only"]
    D --> E["Outer catches exception"]
    E --> F["Outer returns normally"]
    F --> G["Commit A?"]
    G --> H["Rollback due to rollback-only"]
    H --> I["UnexpectedRollbackException"]
~~~

**Why doesn't Spring silently partially commit?** Because the outer caller assumes a normal method return means the transaction committed. When a participant requested rollback, the framework protects correctness by refusing to pretend commit succeeded.

### 13.1. Proper Ways to Handle This

- If the error is a failure of the entire use case: **let the exception propagate** and roll back once at the outer boundary.
- If the sub-step must roll back independently while outer continues: consider `REQUIRES_NEW`, weighing connection/locking costs and separate commit semantics.
- If you simply need an "ineligible" outcome that should not trigger rollback: return a domain result (enum/result object) rather than using `RuntimeException` for ordinary control flow.
- If a real JPA failure occurred: do not continue in the same transaction; roll back and handle in a new transaction.
- If a JDBC step needs rollback within the same outer transaction: consider `NESTED`/savepoints when supported by the manager, without confusing it with JPA nested state.

### 13.2. Where an Exception Is Caught Makes a Difference

If an exception is **thrown and caught entirely within the same method**, it does not pass through an interceptor for any child scope:

~~~java
@Transactional
public void execute() {
    try {
        validateBusinessRule();
    } catch (DomainWarning ex) {
        // Interceptor only sees execute() return normally.
    }
}
~~~

When the method returns normally, Spring applies commit by default unless the transaction was marked rollback-only for another reason. If rollback is required in this case, let a suitable exception cross the transactional boundary or explicitly mark rollback-only.

However, **never catch and commit after a Hibernate/JDBC exception**: the provider/DB may already have marked the transaction failed or the persistence context may be inconsistent.

## 14. Programmatically Marking Rollback-Only

There are cases where you do not want to throw an exception out of an API, yet still need to abort the transaction. Spring provides:

~~~java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public OperationResult tryUpdate(Long id) {
    Product product = em.find(Product.class, id);

    if (!mayChange(product)) {
        TransactionAspectSupport
                .currentTransactionStatus()
                .setRollbackOnly();

        return OperationResult.rejected();
    }

    product.changePrice(new BigDecimal("199.00"));
    return OperationResult.accepted();
}
~~~

`setRollbackOnly()` tells the current transaction status that the transaction must not commit. It differs from `em.clear()` or `em.detach()`: those JPA APIs alter the persistence context, not the physical transaction rollback state.

### 14.1. Distinguish Local and Global Rollback-Only

An outer transaction setting rollback-only on itself rolls back when the method finishes; an inner participant marking the shared physical transaction rollback-only can cause the outer transaction to receive `UnexpectedRollbackException` when attempting to commit. How the exception is reported depends on the transaction manager and where rollback was marked.

### 14.2. Why Not Overuse This API?

It couples code to Spring transaction infrastructure and can mislead callers into thinking a normal return means writes succeeded. For ordinary workflows, throwing a domain exception with clear rollback rules or returning a result without writing anything in the first place is clearer.

Use programmatic rollback only when the business contract truly demands it, and test thoroughly that the DB does not commit.

## 15. Proxies and Self-Invocation: @Transactional May Not Run

Spring typically uses AOP proxies to intercept method calls. This creates a well-known limitation: **calling an `@Transactional` method via `this` inside the same object normally bypasses the proxy**, so the annotation on the called method does not activate a new transaction boundary.

~~~java
@Service
public class InvoiceService {

    public void processBatch() {
        // Direct call inside the same object: bypasses proxy interception
        // of processOne() in default Spring AOP proxy mode.
        processOne();
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void processOne() {
        // Not guaranteed to create a new transaction under self-invocation.
    }
}
~~~

If `processBatch()` is called from outside through the proxy yet is unannotated, self-invocation still prevents `processOne()` from receiving a new interceptor.

### 15.1. Extract to Another Service Bean

~~~java
@Service
public class InvoiceItemService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void processOne(InvoiceItem item) {
        // ...
    }
}
~~~

~~~java
@Service
public class InvoiceBatchService {
    private final InvoiceItemService items;

    public InvoiceBatchService(InvoiceItemService items) {
        this.items = items;
    }

    public void processBatch(List<InvoiceItem> input) {
        for (InvoiceItem item : input) {
            items.processOne(item);  // Goes through Spring bean proxy.
        }
    }
}
~~~

This merely illustrates transactional boundaries. In production, creating a separate transaction for every single item can be very expensive in connections, commits, locks, and latency; choose chunk sizes and batch processing appropriate to your workload.

### 15.2. Common Cases Where the Annotation Has No Effect

- Method is not called through a Spring-managed proxy.
- Self-invocation via `this.method()`.
- Object created with `new` rather than managed by the Spring container.
- Private methods are not supported by normal proxy interception.
- Final classes/methods restrict subclass-based proxies depending on proxy strategy.
- Annotated method called before the bean has completed proxy/lifecycle initialization.
- Async code executing on another thread does not inherit the default thread-bound transaction.
- A bean is wired to an unsuitable transaction manager, or multiple managers exist without selecting the right one.

Spring has an AspectJ weaving mode that handles some self-invocation cases differently from proxy mode, yet it requires proper setup/weaving. Do not assume a project uses AspectJ simply because Spring AOP is on the classpath.

## 16. Transaction Rollback Does Not Mean the Hibernate Session Remains Usable

When Hibernate/JDBC encounters errors such as:

- SQL constraint violation.
- Optimistic lock failure.
- JDBC connection failure.
- Invalid DML/SQL.
- `PersistenceException` during flush.
- Certain transaction/query timeouts.

the persistence context may no longer be reliable for continuing the unit of work. Spring's transaction interceptor will roll back per rules if an exception escapes properly, yet **never catch a Hibernate persistence failure and keep using the failed Session in the same transaction**.

Example to avoid:

~~~java
@Transactional
public void unsafe() {
    try {
        repository.saveAndFlush(new EntityWithInvalidData());
    } catch (DataIntegrityViolationException ex) {
        // Do not continue modifying other entities and try to commit
        // inside the same failed Session/transaction.
    }

    repository.save(new AnotherEntity());
}
~~~

Once a constraint violation occurs, the DB transaction may enter an aborted state (e.g., PostgreSQL); Hibernate `Session` snapshots may also become invalid. `noRollbackFor` does not make a failed transaction healthy again.

Safe approach:

1. Let the exception propagate or roll back the current transaction.
2. Discard the affected persistence context/`Session` per framework-managed lifecycle.
3. If fallback is needed, execute it **in a new transaction** after rollback.
4. Only retry transient errors with a suitable retry policy and idempotency.

For pure Java validation errors occurring before any Hibernate failure, choosing to roll back or return a result depends on domain policy; do not apply the "broken Session" rule blindly to every simple `RuntimeException`.

## 17. Which TransactionManager Executes the Annotation?

`@Transactional` is only metadata. Spring needs a `PlatformTransactionManager` or `ReactiveTransactionManager` matching the operation type.

### 17.1. JpaTransactionManager

In standard blocking Hibernate/JPA applications, `JpaTransactionManager` coordinates `EntityManager` transactions. Spring Boot usually auto-configures it when JPA and a matching datasource are present.

~~~java
@Bean
PlatformTransactionManager transactionManager(
        EntityManagerFactory entityManagerFactory
) {
    return new JpaTransactionManager(entityManagerFactory);
}
~~~

This snippet illustrates the mechanism, not a requirement to declare the bean manually in every Spring Boot app. If auto-configuration already supplies a manager, adding a duplicate bean can cause conflicts.

### 17.2. DataSourceTransactionManager

`DataSourceTransactionManager` is normally used for JDBC over a `DataSource`. It supports JDBC savepoints via `NESTED` when the driver/database supports it and the manager allows it. However, do not replace `JpaTransactionManager` with a JDBC manager in a JPA app expecting entity lifecycle/flushing to coordinate identically.

### 17.3. JtaTransactionManager

`JtaTransactionManager` coordinates JTA transactions and properly enlisted resources. Its semantics differ from local JDBC transactions and it is not the default solution for single-database Spring Boot apps.

Do not equate `REQUIRES_NEW` with a distributed transaction. Even with JTA, coordinating HTTP APIs or brokers requires dedicated resource enlistment/consistency mechanisms.

### 17.4. Multiple Transaction Managers

With multiple data sources/persistence units, specify the matching manager:

~~~java
@Transactional(
    transactionManager = "ordersTransactionManager",
    propagation = Propagation.REQUIRED
)
public void updateOrder() {
    // ...
}
~~~

The bean name in the example must exist and be configured properly. One transaction manager manages only its own resources; annotating with manager A does not automatically pull DB operations managed by manager B into the same atomic transaction.

## 18. Coordinating Transactions with Hibernate Flush and Queries

Hibernate holds managed entity state in the persistence context. `@Transactional` sets the boundary, yet does not mean every change is written to the DB immediately at the setter.

~~~java
@Transactional
public void increasePrice(Long id) {
    Product product = em.find(Product.class, id);
    product.changePrice(product.getPrice().add(
            new BigDecimal("10.00")
    ));
    // Hibernate may issue UPDATE on flush/commit.
}
~~~

### 18.1. Flush Differs from Commit

- **Flush:** pushes pending SQL changes from the persistence context to the DB within the current transaction.
- **Commit:** finalizes the transaction per DB semantics.
- **Rollback:** discards uncommitted DB changes belonging to the transaction.
- **Clear:** detaches entities from the persistence context; not a commit.
- **Refresh:** reloads a managed entity's state; not a rollback of the whole transaction.

~~~java
@Transactional
public void demo(Long id) {
    Product p = em.find(Product.class, id);
    p.changePrice(new BigDecimal("200.00"));

    em.flush(); // May send UPDATE immediately, yet not committed.
    // If an exception occurs and the transaction rolls back, the UPDATE rolls back.
}
~~~

Flush can throw constraint/optimistic-lock exceptions. If it fails, roll back the transaction and end the unit of work; do not catch and keep using the same `Session`.

### 18.2. Timeouts/Locking Can Happen at Flush or Commit

A method whose SQL `SELECT` is fast yet only emits `UPDATE` at commit may encounter lock waits, deadlocks, or optimistic lock conflicts there. Thus exceptions can arise **after the method body returns**, during the interceptor's commit/flush phase. If a caller puts `try/catch` **inside the method** around a repository call while flush happens later, that catch will not intercept commit errors.

Design exception translation/retries at a boundary **outside the transactional method** when handling whole-transaction attempts.

## 19. @Async, Thread Boundaries, and Reactive Transactions

Spring imperative transactions are normally associated with the execution thread and transaction manager resources. Therefore:

~~~java
@Transactional
public void outer() {
    asyncWorker.runAsync();
}
~~~

an `@Async` method running on another thread **does not automatically inherit** the outer's transactional `EntityManager`/physical transaction. If an async worker needs DB atomicity, it must establish its own transaction boundary on its thread (via a Spring proxy).

The same applies when spawning `Thread`, `CompletableFuture.supplyAsync`, or Executor tasks without explicitly designed transaction context propagation.

### 19.1. Do Not Share JPA/Hibernate Sessions Across Threads

`EntityManager`/`Session` is a stateful, non-thread-safe persistence context. Do not pass a managed entity graph to use lazy associations/flushes from another thread expecting the same transaction. Pass immutable DTOs/IDs and load within a fresh transaction as appropriate.

### 19.2. ReactiveTransactionManager Is a Different Model

In the Spring reactive stack, `ReactiveTransactionManager` propagates transaction context via reactive context rather than pure imperative ThreadLocals. Standard blocking Hibernate ORM/JPA does not become reactive simply by returning `Mono`/`Flux`. If the application uses blocking JPA, use the matching transaction manager and execution model rather than mixing reactive semantics casually.

## 20. Summary Table: Timeout, Isolation, and Propagation in Nested Calls

Suppose outer already has physical transaction A with `READ_COMMITTED` isolation and a 30-second timeout.

| Inner Method | Physical Transaction | Does Inner Isolation/Timeout Create a New Rule? | If Inner Fails? |
| --- | --- | --- | --- |
| `REQUIRED` | Joins A | Normally does not alter A's isolation/deadline | Can mark A rollback-only |
| `SUPPORTS` | Joins A | Does not create a new transaction | Exception handled per transactional scope, can affect A |
| `MANDATORY` | Joins A | Does not create a new transaction | Can affect A |
| `REQUIRES_NEW` | Suspends A, opens B | Can apply new isolation/timeout on B | B rolls back separately; A depends on caller |
| `NESTED` | Savepoint in A if manager supports | Usually no separate physical isolation | Rolls back to savepoint; A still decided by outer |
| `NOT_SUPPORTED` | Suspends A, runs outside A | No inner physical transaction created by this scope | Does not auto-rollback A, caller handles exception |
| `NEVER` | Sees A and throws exception | Body does not run | Outer may roll back if exception crosses boundary |

This table does not replace the specifics of a concrete `PlatformTransactionManager`. With JPA in particular, do not assume `NESTED` is supported by default.

## 21. Business Scenario: Placing an Order and Recording an Independent Audit

Consider a simple design:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryService stock;
    private final AuditService audit;

    @Transactional(
        propagation = Propagation.REQUIRED,
        isolation = Isolation.READ_COMMITTED,
        timeout = 20,
        rollbackFor = StockAllocationException.class
    )
    public Long place(PlaceOrderCommand command)
            throws StockAllocationException {

        Order order = orders.save(Order.from(command));
        stock.reserve(command.productId(), command.quantity());

        audit.recordAttempt(order.getId(), "STOCK_RESERVED");
        return order.getId();
    }
}
~~~

Assume `stock.reserve` also uses `REQUIRED`, while `audit.recordAttempt` uses `REQUIRES_NEW`.

**Possible outcomes:**

- Stock reservation returns normally, audit commits separately, outer commits: both order and audit exist.
- Stock reservation throws checked `StockAllocationException`: outer rolls back due to `rollbackFor`; audit was never called.
- Audit throws an uncaught runtime exception: inner B rolls back, exception escapes to outer, causing outer A to roll back by default.
- Audit throws an acceptable error and outer catches it per contract: outer A can still commit; independence and clear failure signals must be explicitly defined.
- Outer times out after audit B committed: audit may exist while order rolls back. This is an **intended** outcome if audit records an attempt, but inappropriate if audit implies the order definitely completed.

### 21.1. Do Not Use REQUIRES_NEW for Every Step

If every method uses `REQUIRES_NEW`, a use case can commit stock, commit order, and commit audit at different times. When the final step fails, earlier steps have already committed and cannot roll back as a unit. This can become a severe atomicity bug.

**Most write operations that must succeed together belong in the same REQUIRED transaction.** Use `REQUIRES_NEW` only when business policy genuinely accepts or demands independent commits.

### 21.2. External Payment Capture

When calling a payment provider, separate:

1. Writing the database transaction.
2. Calling the external payment API.
3. Publishing events/messages.
4. Confirming results and handling retries/idempotency.

Do not place a long network call inside a DB transaction without weighing locks, timeouts, and connection usage. An asynchronous workflow with outbox/saga is often better suited for production.

## 22. Checked Exceptions, Unchecked Exceptions, and Domain Outcomes

Exception hierarchy design impacts transaction rules. Example:

~~~java
public class OrderRejectedException extends Exception {
    public OrderRejectedException(String message) {
        super(message);
    }
}

public class InvalidOrderStateException extends RuntimeException {
    public InvalidOrderStateException(String message) {
        super(message);
    }
}
~~~

- `OrderRejectedException` is checked; if prior operations must roll back, declare `rollbackFor`.
- `InvalidOrderStateException` is unchecked; defaults to rollback when exiting the interceptor.
- Exceptions thrown for **normal business conditions** should sometimes be replaced with typed results, avoiding using transaction rollback as routine control flow.
- If an exception occurs before any DB modification, rollback may emit no SQL DML, yet still preserves a consistent boundary.
- Do not rely on exception names containing `Validation` or `Business` to guess whether Spring rolls back by default; what matters is **whether the class inherits checked or unchecked and what rules are declared**.

### 22.1. Spring Exception Translation

Spring Data/JPA repositories can translate certain persistence exceptions into the `org.springframework.dao.DataAccessException` hierarchy, which are runtime exceptions (e.g., `DataIntegrityViolationException`, `OptimisticLockingFailureException`). These normally trigger default rollback when exiting the transactional interceptor.

You do not need to add `rollbackFor = RuntimeException.class` on all methods just to get that default policy.

### 22.2. Commit Can Fail Even When the Method Throws Nothing

~~~java
@Transactional
public void create() {
    repository.save(new Entity(...));
    // SQL INSERT may not have flushed yet.
}
~~~

If a uniqueness violation is detected on flush at commit, the method body completed, yet the transaction still fails. The proxy's caller may receive `DataIntegrityViolationException` or another commit-phase exception. Therefore, rollback tests must inspect data after the transaction, not just check whether the method body threw.

## 23. Retries Must Wrap Outside a Transaction Attempt

A common mistake:

~~~java
@Transactional
public void unsafeRetry() {
    try {
        repository.saveAndFlush(...);
    } catch (DataAccessException ex) {
        repository.saveAndFlush(...); // Retrying inside the same failed TX.
    }
}
~~~

This is risky because the JDBC transaction/`Session` may already be marked rollback-only. To retry transient errors such as serialization failures or deadlocks, the proper structure is typically:

~~~text
Retry orchestration (outside TX)
  -> Attempt 1: transactionalService.execute() -> rollback/fail
  -> Backoff
  -> Attempt 2: transactionalService.execute() -> new TX
  -> ...
~~~

Illustrative example:

~~~java
@Service
public class RetryCoordinator {
    private final TransactionalOrderService orders;

    public RetryCoordinator(TransactionalOrderService orders) {
        this.orders = orders;
    }

    public void executeWithRetry(OrderCommand command) {
        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                orders.executeOnce(command); // Spring proxy opens new TX.
                return;
            } catch (TransientDataAccessException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                // In practice, add backoff + jitter as appropriate.
            }
        }
    }
}
~~~

`TransactionalOrderService.executeOnce` must be a transactional method on **another bean** invoked through a proxy. `TransientDataAccessException` is a Spring DAO error family; not every error in it can be retried blindly. Distinguish exception causes/database SQLSTATEs and ensure the operation is idempotent.

If using `@Retryable` from Spring Retry, interceptor ordering between retry and transaction also matters: the goal is **each attempt getting a new transaction**, not all attempts sharing one physical transaction. Verify AOP ordering configuration with integration tests.

## 24. Testing Propagation and Rollback with Integration Tests

Unit tests mocking repositories do not prove real rollback because mocks have no database transactions. For critical policies, use integration tests with an appropriate datasource/DBMS.

### 24.1. Testing Checked Exceptions and rollbackFor

Service example:

~~~java
@Service
public class ShipmentService {
    private final ShipmentRepository shipments;

    public ShipmentService(ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @Transactional(rollbackFor = ShippingRejectedException.class)
    public void createAndFail(String reference)
            throws ShippingRejectedException {
        shipments.save(new Shipment(reference));
        throw new ShippingRejectedException("Carrier rejected");
    }
}
~~~

Conceptual test:

~~~java
@SpringBootTest
class ShipmentTransactionIT {

    @Autowired ShipmentService shipmentService;
    @Autowired ShipmentRepository shipmentRepository;

    @Test
    void checked_exception_rolls_back_when_configured() {
        assertThrows(
            ShippingRejectedException.class,
            () -> shipmentService.createAndFail("SHIP-501")
        );

        assertFalse(
            shipmentRepository.existsByReference("SHIP-501")
        );
    }
}
~~~

Do not place `@Transactional` indiscriminately on the test method itself when the goal is observing service commit/rollback; Spring test transactions can wrap the whole test and roll back by default, masking bugs where the service mistakenly committed.

An integration test needs an isolated schema/database, proper cleanup, and must call the service through a real Spring proxy. `@SpringBootTest` and `@Autowired` come from Spring Boot/Test; `@Test` comes from JUnit Jupiter.

### 24.2. Testing REQUIRES_NEW

Create an outer method modifying A, calling an inner `REQUIRES_NEW` audit method B, after which outer throws an unchecked exception. After the call finishes:

- A **does not exist** (outer rolled back).
- B **still exists** if inner committed and no other DB logic intervened.

Inspect rows inside a fresh `EntityManager`/transaction so you do not read stale L1 state.

### 24.3. Testing Inner REQUIRED and UnexpectedRollbackException

Have inner `REQUIRED` throw a runtime exception; outer catches and returns. Assert at the outer proxy boundary that the transaction does not commit and throws `UnexpectedRollbackException` per manager configuration. Use two Spring beans to ensure the call passes through two interceptors.

### 24.4. Testing Isolation and Timeouts

- Isolation: use **two physical transactions/threads** synchronized with latches to create concurrent read/write scenarios; never draw conclusions from a single `EntityManager`.
- Timeout: use a controlled workload/query on the specific DBMS to verify exceptions/rollbacks; avoid relying on `Thread.sleep()` assuming Spring will interrupt the method at the exact deadline.
- `NESTED`: use a datasource/driver supporting savepoints, verify one branch rolls back while outer commits, and **do not** assume Hibernate `EntityManager` state rewinds.
- Pool: measure `REQUIRES_NEW` behavior while outer holds a connection under concurrent threads when throughput/capacity matters.

## 25. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Annotated method does not roll back | Self-invocation or bean not proxied | Call through managed bean or redesign boundary |
| Checked exception occurs yet data still commits | Default rollback covers only `RuntimeException`/`Error` | Use appropriate `rollbackFor` |
| Outer catches inner exception yet commit throws `UnexpectedRollbackException` | Inner `REQUIRED` marked shared transaction rollback-only | Do not swallow errors; adjust flow/propagation |
| `REQUIRES_NEW` does not start a new transaction | Annotation hit by self-invocation; proxy skipped | Extract bean/proxy or use `TransactionTemplate` |
| Pool runs out of connections under `REQUIRES_NEW` | Outer holds connection, inner borrows another | Reduce nesting/transaction duration, size pool |
| `NESTED` reports unsupported | Manager/driver lacks savepoint/nested support | Use supporting JDBC manager or redesign |
| Rollback-to-savepoint leaves JPA entities stale | Persistence context does not rewind with JDBC savepoint | Do not use nested JPA as nested entity state |
| Inner isolation has no effect | `REQUIRED` joins outer transaction | Set isolation on outer or start new TX intentionally |
| Method exceeds timeout yet Java code keeps running | Timeout is not a hard thread deadline | Check manager, JDBC statement timeout, and boundaries |
| `readOnly=true` still allows writes or fails unexpectedly | Read-only is usually a hint/optimization | Use DB privileges/API contracts/validation |
| Catching `DataIntegrityViolationException` then saving again fails | Transaction/Session after JDBC failure is unsafe | Roll back and use a fresh transaction |
| Updates appear before commit | Hibernate auto-flush or explicit flush | Distinguish flush from commit |
| `@Async` does not see outer transaction | Thread-bound context is not inherited | Create dedicated boundary in async bean |
| Retries fail to recover | Retry sits inside transaction or same failed Session | Move retry orchestration outside transactional method |
| Two datasources yet `@Transactional` only protects one | Wrong transaction manager selected | Specify manager and resource ownership |
| `@Transactional` on private/final method has no effect | Proxy interception limited | Use public method/bean, verify proxy mode |
| `SERIALIZABLE` causes serialization failures | DB concurrency conflict | Roll back and retry in a new TX if safe |

## 26. Transaction Design Checklist for Hibernate Services

1. **Define the atomic unit of work:** which DB writes must commit/roll back together?
2. **Place transactions at service boundaries**, not arbitrarily on every method.
3. **Prefer REQUIRED** when write steps must succeed together.
4. **Use REQUIRES_NEW only when independent commit is truly needed** and accept the consequences when outer rolls back.
5. **Do not assume NESTED works with JPA EntityManager** like JDBC savepoints.
6. **Choose isolation based on invariants and DBMS capabilities**, rather than defaulting to `SERIALIZABLE` for every query.
7. **Use @Version/locking/constraints to prevent lost updates**, instead of relying solely on isolation.
8. **Set timeouts intentionally** and distinguish transaction/query/pool/network timeouts.
9. **Classify exceptions**: checked, unchecked, database failures, and domain outcomes.
10. **Declare rollbackFor on checked exceptions** when the whole unit of work must abort.
11. **Do not use noRollbackFor to continue after severe persistence errors.**
12. **Do not swallow inner REQUIRED exceptions** once rollback-only has been marked.
13. **Verify calls go through transactional proxies**, especially around self-invocation and async code.
14. **Retry only in a new transaction** when the operation is idempotent and errors are truly transient.
15. **Separate external I/O from DB atomicity** using outbox/saga/idempotency where needed.
16. **Test commit/rollback on a real database** with two transaction contexts when verifying isolation.
17. **Observe SQL/flush/connection pool metrics** to understand why transactions are slow or timing out.
18. **Keep Session/EntityManager within proper scopes**, never reusing a context after severe failures.

## 27. Practice Exercises

### Exercise 1 — REQUIRED

A `CheckoutService` using `REQUIRED` calls `StockService` also using `REQUIRED`. `StockService` throws `IllegalStateException`. Both use the same `JpaTransactionManager`. Explain which physical transaction rolls back and why.

### Exercise 2 — REQUIRES_NEW

An outer method creates an order, an inner `REQUIRES_NEW` writes an audit row and commits, then the outer throws a `RuntimeException`. How can the order and audit exist afterward? What changes if the inner exception propagates to outer?

### Exercise 3 — NESTED

A JDBC workflow must save mandatory event A, attempt optional B, then save C. If B fails while A/C must still commit together, which propagation applies? Why should that conclusion not be applied directly to a Hibernate persistence context?

### Exercise 4 — Isolation

Transaction A reads the same row twice while B updates and commits. Describe what can happen under `READ_COMMITTED`, why the same answer does not apply to every DBMS under `REPEATABLE_READ`, and when optimistic locking is needed.

### Exercise 5 — Inner Isolation

Outer opens `READ_COMMITTED`, inner `REQUIRED` declares `SERIALIZABLE`. Why does inner not change the physical transaction's isolation? How can mismatches be detected instead of silently ignored?

### Exercise 6 — Checked Exceptions

~~~java
@Transactional
public void allocate() throws AllocationException {
    repository.save(...);
    throw new AllocationException("Rejected");
}
~~~

`AllocationException extends Exception`, not `RuntimeException`. What is the default commit/rollback outcome? Write the annotation when business rules require rollback.

### Exercise 7 — Catching Exceptions

Outer catches a `RuntimeException` thrown by inner `REQUIRED` and returns. Why can `UnexpectedRollbackException` still occur? Give two fixes based on business semantics.

### Exercise 8 — Timeout

Compare `@Transactional(timeout = 10)` with `jakarta.persistence.query.timeout = 10000` and Hikari `connectionTimeout = 10000`. Which bounds the transaction, query, and connection acquisition?

### Exercise 9 — Self-Invocation

A class has an unannotated method A directly calling method B annotated `@Transactional(REQUIRES_NEW)`. Why might B fail to open a new transaction? Reorganize into two Spring beans so B is intercepted.

### Exercise 10 — Hibernate Failure

A constraint violation occurs during `saveAndFlush`. Why is catching the exception and calling another `save` in the same `Session` unsafe? Does `noRollbackFor` guarantee commit succeeds?

### Exercise 11 — Async and Retry

Why does `@Async` not automatically use the caller's transaction? For serialization failures, should retry live outside or inside the transactional attempt?

### Exercise 12 — Testing Rollback

Outline an integration test confirming a checked exception with `rollbackFor` truly leaves no DB row. Why can a test method carrying `@Transactional` mask a bug?

**Hints:** (1) same transaction, rolls back; (2) audit can commit independently; (3) JDBC savepoint, JPA context does not rewind; (4) concurrency visibility depends on DB, `@Version` guards updates; (5) isolation applies on transaction creation, `validateExistingTransaction` if manager supports; (6) checked does not roll back by default, add `rollbackFor`; (7) shared rollback-only, propagate or choose a different transaction boundary; (8) seconds/milliseconds and different resources; (9) proxy bypass; (10) Session/DB transaction may be invalid; (11) thread-bound and retry in new TX; (12) observe DB from an independent transaction.

## 28. References

- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional` mechanics, proxies, and transaction boundaries.
- [Spring Framework Reference — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, `NESTED`, and logical/physical transactions.
- [Spring Framework Reference — Rolling Back](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html): rollback rules and checked/unchecked exceptions.
- [Spring Framework Javadocs — Transactional](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html): `propagation`, `isolation`, `timeout`, `rollbackFor`, and `noRollbackFor`.
- [Spring Framework Javadocs — JpaTransactionManager](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html): JPA transaction management and nested caveats.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): persistence context, flushing, optimistic locking, and transaction APIs.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `EntityManager`, lifecycle, transaction semantics, flush, and `@Version`.

**Conclusion:** `@Transactional` is a transaction boundary contract, not merely a "has rollback" annotation. `Propagation.REQUIRED` typically binds business steps into one transaction; `REQUIRES_NEW` opens a separate physical transaction with connection/consistency costs; `NESTED` relies on savepoints and cannot serve as default nested JPA state. `Isolation` is enforced by the DBMS, `timeout` is not a hard deadline for every Java operation, and Spring's default rollback rules distinguish unchecked from checked exceptions. To ensure correctness, place rules at the right proxy/service boundary, handle rollback-only explicitly, never reuse a failed Hibernate `Session`, and verify critical scenarios with integration tests against a matching database.
