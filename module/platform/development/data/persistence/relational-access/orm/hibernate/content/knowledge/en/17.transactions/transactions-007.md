# Timeout, Rollback-Only State, and Errors Surfacing at Commit

## 1. Why Can a Transaction That "Ran All Code" Still Fail?

Suppose an application creates an order:

```java
entityManager.persist(order);
order.addLine(product, 2);

System.out.println("Business processing finished");
// Only afterward does the transaction manager commit.
```

Seeing `"Business processing finished"` printed **does not guarantee** the data was saved successfully. Hibernate may not yet have sent all `INSERT` and `UPDATE` statements to the database; a query may have exceeded its allowed time; or the transaction may already have been marked **rollback-only** due to an earlier error.

Three common scenarios:

1. **Timeout:** a time limit expires, preventing an SQL operation or the entire transaction from proceeding normally.
2. **Rollback-only:** the transaction may still be active in code scope, yet it has been marked so its final outcome **must be rollback**, never commit.
3. **Late error at commit:** a change placed into the Persistence Context earlier is rejected by the database/Hibernate only when flushing at transaction end or when the database checks constraints at commit.

Diagram:

```mermaid
flowchart TD
    A["Begin transaction"] --> B["persist / update / remove"]
    B --> C["Pending changes in Persistence Context"]
    C --> D{"At query, flush, or commit"}
    D --> E["Hibernate sends JDBC SQL"]
    E --> F{"Constraints, timeout, lock, version"}
    F -->|"Valid"| G["COMMIT succeeded"]
    F -->|"Error"| H["Exception / transaction cannot commit"]
    C --> I["Transaction marked rollback-only"]
    I --> J["Transaction ends"]
    J --> K["ROLLBACK / exception per API"]
    H --> K
```

This lesson focuses on **Hibernate ORM and transaction management**. We will distinguish timeouts across layers, understand rollback-only state, identify errors surfacing at `flush()`/`commit()`, and design safe handling strategies.

## 2. Five Concepts to Keep Separate

| Concept | Meaning | Confirms Data Durably? |
|---|---|---|
| **Persistence Context** | Manages entities, dirty checking, and pending synchronization changes | No |
| **Flush** | Hibernate synchronizes pending INSERT/UPDATE/DELETE operations to the database | No; can still roll back |
| **Commit** | Requests transaction confirmation per database/transaction manager mechanics | Yes, if it actually succeeds |
| **Rollback** | Discards uncommitted changes belonging to the transaction | No |
| **Rollback-only** | Marks that the transaction **must not commit**, even if physical rollback hasn't run yet | No |

Common sequence:

```text
beginTransaction()
       │
       ├── persist(entity)     -> entity is managed
       ├── edit managed entity -> dirty checking
       ├── query               -> may auto-flush
       ├── error / timeout     -> may mark rollback-only
       │
       └── commit()
                ├── flush SQL if needed
                ├── database checks constraints
                ├── transaction manager decides commit/rollback
                └── return success or throw error
```

**Important:** `flush()` and `commit()` are not synonymous commands. One transaction can flush multiple times before commit, and every flush can expose SQL/constraint errors.

## 3. There Is More Than One Kind of Timeout

The word "timeout" in a Hibernate application can refer to very different limits.

| Timeout Type | What Does It Limit? | Where Is It Usually Set? | What Happens on Expiration? |
|---|---|---|---|
| **Transaction timeout** | Maximum duration for the transaction unit per transaction manager | Spring `@Transactional(timeout=...)`, JTA `UserTransaction`, Hibernate transaction API | Transaction cancelled or marked rollback-only; failure in SQL or at commit |
| **Query timeout** | Duration for a single query/statement | Hibernate `Query#setTimeout`, JPA query hint, JDBC `Statement#setQueryTimeout` | Query cancellation / timeout exception |
| **Lock timeout** | Wait time to acquire a lock | JPA lock hint, SQL/database settings | Lock acquisition timeout, statement rejected |
| **Database statement timeout** | Server-side statement execution limit | e.g., PostgreSQL `statement_timeout` | Database aborts statement, potentially leaving transaction unusable |
| **JDBC socket/network timeout** | Network I/O wait between app and DB | Driver, datasource, network | JDBC connection/communication exception; commit outcome may become unknown |
| **Connection acquisition timeout** | Wait time to borrow a connection from pool | HikariCP or equivalent pool | Failed to obtain connection; SQL may not have started |
| **Application/request timeout** | HTTP/gRPC client/server response wait | Web server, gateway, client | Request expires, yet server transaction may not have stopped |

These are **different clocks**. Configuring one does not automatically replace the others.

For example, an HTTP client timing out after 2 seconds **does not prove** the server transaction rolled back. The server may keep processing, execute SQL, and commit after the client stopped waiting.

## 4. Time Units: Seconds vs. Milliseconds Are Easily Confused

Illustrative APIs:

| API or Setting | Typical Unit |
|---|---|
| Spring `@Transactional(timeout = 10)` | **Seconds** |
| Hibernate `Query#setTimeout(10)` | **Seconds** |
| JDBC `Statement#setQueryTimeout(10)` | **Seconds** |
| Jakarta Persistence `jakarta.persistence.query.timeout` | **Milliseconds**, e.g., `2000` |
| Jakarta Persistence `jakarta.persistence.lock.timeout` | **Milliseconds**, e.g., `1000` |
| JTA `UserTransaction#setTransactionTimeout(10)` | **Seconds** |

Do not write:

```java
query.setHint("jakarta.persistence.query.timeout", 5);
```

expecting a 5-second limit; that value specifies **5 milliseconds** under Jakarta Persistence hints.

Even with the right unit, **support levels vary across persistence providers, dialects, and JDBC drivers**. Query/lock timeouts are best-effort hints to the provider rather than hard guarantees that a Java thread aborts on the exact millisecond.

## 5. How Does Transaction Timeout Differ from Query Timeout?

Suppose a service executes three steps:

```text
1. Read inventory                2 seconds
2. Write order                   2 seconds
3. Update balance                3 seconds
------------------------------------------
Total duration                   7 seconds
```

If you only configure **query timeout = 5 seconds**, all three individual statements can finish cleanly even though the whole transaction lasted over 5 seconds.

If the transaction manager applies **transaction timeout = 5 seconds** to the whole transaction, the total unit-of-work duration exceeds the limit. The transaction manager can mark rollback-only, raise an error on the next JDBC operation, or fail when finishing the transaction.

### Do Not Confuse Timeout with Pure Java Execution Time

```java
@Transactional(timeout = 5)
public void process() {
    performCpuIntensiveCalculation();
    // Runs pure Java for a long duration.
}
```

There is no guarantee `@Transactional(timeout=5)` will **interrupt** `performCpuIntensiveCalculation()` right at second 5. Depending on the transaction manager, timeout is checked when acquiring connections, issuing statements, or committing; interrupting a running Java thread is a separate matter.

To bound CPU work, RPCs, or HTTP calls, enforce deadlines/cancellation on those tasks directly. Transaction timeout protects transactional resources, **not external non-database I/O timeouts**.

## 6. Setting Timeout with Hibernate `Session`

With resource-local transactions managed by Hibernate, `org.hibernate.Transaction` supports setting timeouts depending on version. One way in Hibernate ORM 6.x:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.getTransaction();

    // Set before starting the transaction.
    tx.setTimeout(10); // Seconds.
    tx.begin();

    try {
        createOrder(session);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This uses the **Hibernate native API**. Actual timeout behavior still depends on the transaction coordinator, driver, and database. Do not assume every JTA container handles `Transaction#setTimeout` identically to resource-local.

### Query Timeout on a Single Query

```java
List<Order> orders = session.createQuery(
    "from Order o where o.status = :status",
    Order.class
)
.setParameter("status", "NEW")
.setTimeout(3) // Hibernate Query: seconds.
.getResultList();
```

Query timeout bounds an individual query to the extent supported by Hibernate/JDBC/DB. It is **not synonymous** with transaction timeout; one transaction may execute multiple queries, each with its own query timeout.

### Jakarta Persistence API

```java
List<Order> orders = entityManager
    .createQuery(
        "select o from Order o where o.status = :status",
        Order.class
    )
    .setParameter("status", "NEW")
    .setHint("jakarta.persistence.query.timeout", 3000)
    .getResultList();
```

The value `3000` is **3,000 milliseconds**. In older Hibernate/JPA 2.x codebases, the hint namespace may be `javax.persistence.query.timeout` with `javax.persistence.*` imports.

## 7. Transaction Timeout in Spring

In a Spring application:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {

    private final OrderRepository orderRepository;

    public CheckoutService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(timeout = 10)
    public void checkout(NewOrderCommand command) {
        Order order = Order.from(command);
        orderRepository.save(order);
        // Other DB operations in the transaction...
    }
}
```

`timeout = 10` specifies a **10-second** limit for the transaction created/managed by Spring per the transaction manager configuration.

### Commonly Overlooked Points

- `@Transactional` timeout applies primarily when the call **actually initiates a new transaction**. A `PROPAGATION_REQUIRED` method joining an existing transaction normally inherits the outer transaction's timeout rather than resetting the clock via the inner annotation.
- Spring normally uses proxy/AOP interception. **Self-invocation** (one method calling another directly on the same object) may bypass the transaction interceptor.
- Timeout does not necessarily abort CPU-bound Java code or external HTTP requests.
- Error reporting timing and statement cancellation depend on the transaction manager, persistence provider, and JDBC driver.
- Method return does not equal successful commit; the interceptor handling the transaction **after** the method exits can throw an error.

When the framework manages transactions, never mix `entityManager.getTransaction().begin()` with `@Transactional`. On container-managed/JTA `EntityManager` instances, calling resource-local transaction APIs is invalid.

## 8. Lock Timeout: Waiting for Locks vs. Slow Query Execution

Two transactions can contend over the same row:

```text
Transaction A:
  SELECT ... FOR UPDATE row Product#101
  Holds lock while processing.

Transaction B:
  Also wants SELECT ... FOR UPDATE Product#101
  Must wait for A to release lock.
```

Application B might want to **wait at most 1 second to acquire the lock**, rather than waiting indefinitely or for tens of seconds.

With Jakarta Persistence:

```java
import jakarta.persistence.LockModeType;
import java.util.Map;

Product product = entityManager.find(
    Product.class,
    101L,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 1000)
);
```

The `lock.timeout` hint uses **milliseconds** per Jakarta Persistence. Provider/database support for exact wait times, `NOWAIT`, or `SKIP LOCKED` should be verified against your target dialect.

### PostgreSQL Server-Side Timeouts

Inside a PostgreSQL transaction, you can use:

```sql
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';
```

- `lock_timeout` targets **lock wait duration**.
- `statement_timeout` bounds **statement duration**.
- `SET LOCAL` is PostgreSQL transaction-scoped, not a portable Hibernate/JPA API.

Do not assume `lock_timeout` guarantees the entire operation finishes in one second; execution, networking, and transaction management take additional time.

## 9. Does a Timeout Make the Transaction Rollback-Only?

**Possibly, yet never infer it solely from the word "timeout."** Depending on timeout type and environment:

1. The transaction manager may mark an expired transaction **rollback-only**.
2. The database may abort the statement, rendering the current transaction unable to run normal statements until rolled back; PostgreSQL enters an *aborted transaction* state after most SQL errors.
3. JPA/Hibernate may throw `QueryTimeoutException`, `LockTimeoutException`, `PersistenceException`, or another exception depending on classification.
4. A lock timeout classified as statement-level failure might **not force** full-transaction rollback in certain setups, while other timeouts/exceptions fail the entire transaction.
5. A JDBC socket timeout can leave the connection unusable and make **commit outcome ambiguous** if it happens mid-communication with the database.

Therefore, after hitting a timeout, inspect **the actual exception, transaction status, and database behavior**. Never keep querying/writing in the same transaction once it is marked rollback-only or the database is in an error state.

### Not All Query Timeouts Are Identical

JPA distinguishes exceptions such as:

- `jakarta.persistence.QueryTimeoutException`: represents statement-level query timeout per JPA contract.
- `jakarta.persistence.LockTimeoutException`: represents statement-level lock timeout impact.
- `jakarta.persistence.PessimisticLockException`: can reflect lock acquisition failure affecting the transaction.
- Other `PersistenceException` or JDBC/transaction manager exceptions: semantics depend on the root cause.

**Never catch every exception and decide the transaction can still commit.** Once the database puts the transaction into aborted state or the transaction manager marks rollback-only, rolling back is the only safe path.

## 10. What Does Rollback-Only Mean?

An **active** transaction can be flagged so it **is no longer permitted to commit successfully**.

Visualize it:

```mermaid
stateDiagram-v2
    [*] --> Active: begin
    Active --> Active: persist / update / query
    Active --> MarkedRollback: setRollbackOnly or error
    Active --> Committed: commit succeeded
    Active --> RolledBack: rollback
    MarkedRollback --> RolledBack: rollback or commit attempt
    Committed --> [*]
    RolledBack --> [*]
```

**Marked rollback-only** does not mean the database has already executed `ROLLBACK` at the moment of marking. It records the decision that the transaction **must not finish with a successful commit**.

In JTA, a transaction can have statuses like `STATUS_ACTIVE` or `STATUS_MARKED_ROLLBACK`; the transaction manager handles termination steps. In resource-local JPA, `EntityTransaction` provides `setRollbackOnly()` and `getRollbackOnly()`.

### Statuses Across Layers Are Not Strictly Uniform

- **JPA `EntityTransaction`:** tracks the resource-local transaction's rollback-only flag.
- **JTA:** transaction manager tracks `STATUS_MARKED_ROLLBACK` and other standard states.
- **Spring:** `TransactionStatus` and the transaction interceptor coordinate rollback rules, propagation, and the transaction manager.
- **Database connection:** maintains its own transaction state; e.g., PostgreSQL errors put the transaction into aborted state.

Never inspect an enum or status at one layer and assume every other layer shares the exact same state.

## 11. Marking Rollback-Only in Resource-Local JPA

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityTransaction tx = entityManager.getTransaction();
tx.begin();

try {
    Order order = new Order();
    entityManager.persist(order);

    if (!businessRulesSatisfied(order)) {
        tx.setRollbackOnly();
    }

    if (tx.getRollbackOnly()) {
        tx.rollback();
    } else {
        tx.commit();
    }
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This example assumes a **resource-local** `EntityManager`. `getTransaction()` is not for container/JTA-managed `EntityManager`s.

Meaning:

- `setRollbackOnly()` records the decision that the transaction must not commit.
- `getRollbackOnly()` lets code check the flag before ending when appropriate.
- `rollback()` ends the transaction by discarding uncommitted changes.
- Calling `commit()` after marking rollback-only causes JPA to throw `RollbackException` or an equivalent provider error.

### Rollback-Only Does Not Undo Side Effects Outside the Database

If before marking rollback-only the service sent an email, called a third-party REST API, or wrote an external file, those effects **are not automatically undone** on database rollback. When business invariants require consistency between DB and external systems, design an outbox, idempotency, or compensation workflow.

## 12. Marking Rollback-Only in JTA

In JTA-managed applications, `UserTransaction` can be used in suitable environments:

```java
import jakarta.transaction.UserTransaction;

// userTransaction provided by container/application configuration.
userTransaction.setTransactionTimeout(10); // Seconds.
userTransaction.begin();

try {
    doWork();

    if (shouldCancelBusinessOperation()) {
        userTransaction.setRollbackOnly();
    }

    userTransaction.commit();
} catch (Exception ex) {
    try {
        userTransaction.rollback();
    } catch (Exception rollbackFailure) {
        ex.addSuppressed(rollbackFailure);
    }
    throw ex;
}
```

This illustrates JTA usage; EJB/container-managed transaction environments may **forbid applications from controlling `UserTransaction` directly** like this. Furthermore, after a failed `commit()`, the transaction may already be rolled back/ended, so a subsequent `rollback()` call is not always valid. Check the status and contract of your actual transaction manager.

`UserTransaction#setTransactionTimeout(...)` normally must be set **before beginning the transaction** you want to bound. Scope and defaults are governed by the transaction manager.

In Spring apps using `@Transactional`, manual `UserTransaction` management in services is rarely needed.

## 13. Why Does Spring Often Report `UnexpectedRollbackException` Outside?

A frequent Spring scenario occurs when an inner method marks the transaction rollback-only, yet an outer method **catches and swallows the exception**, thinking everything is fine.

### Two Services Participating in One Transaction

```java
@Service
public class PaymentService {

    @Transactional
    public void charge(Long orderId) {
        // e.g., business validation fails and throws an error.
        throw new IllegalStateException("Payment failed");
    }
}
```

Outer service:

```java
@Service
public class OrderService {

    private final PaymentService paymentService;
    private final OrderRepository orderRepository;

    public OrderService(
            PaymentService paymentService,
            OrderRepository orderRepository) {
        this.paymentService = paymentService;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void placeOrder(Order order) {
        orderRepository.save(order);

        try {
            paymentService.charge(order.getId());
        } catch (IllegalStateException ex) {
            // Caught error, yet cannot heal the transaction.
            logPaymentFailure(ex);
        }

        // Method may finish without throwing an exception.
    }
}
```

Assume:

- Both methods are invoked through valid **Spring proxies**.
- `@Transactional` uses default `REQUIRED` propagation.
- `PaymentService.charge()` throws a runtime exception across the inner service's transaction interceptor.

As the exception exits `charge()`, the transaction interceptor can mark the shared transaction **rollback-only**. `placeOrder()` then catches the exception, keeps running, and returns normally. When the outer interceptor tries to commit, the transaction manager detects rollback-only and **rolls back instead of committing**.

The caller then receives something like:

```text
org.springframework.transaction.UnexpectedRollbackException:
Transaction rolled back because it has been marked as rollback-only
```

Exact messages vary across Spring versions and transaction managers, yet the common cause is **outer code expecting commit while an inner participant already marked the transaction uncommittable**.

### Why Doesn't Catching the Error Clear Rollback-Only?

Catching a Java exception only alters **Java control flow**. It does not rewind transaction state previously set by the interceptor, JPA provider, or database.

**Never try to "force commit" a rollback-only transaction.** Decide whether the inner failure should abort the whole unit of work, and design propagation and exception handling per business rules.

## 14. Handling Rollback-Only Scenarios in Spring

### Approach 1: Let the Error Propagate and Roll Back Everything

If payment fails, the order must not be saved either:

```java
@Transactional
public void placeOrder(Order order) {
    orderRepository.save(order);
    paymentService.charge(order.getId());
    // If charge fails, exception propagates and transaction rolls back.
}
```

This is clean when both changes must succeed together in one transaction.

### Approach 2: Separate into an Independent Transaction with `REQUIRES_NEW` When Truly Needed

If recording a failure audit must be decoupled from the main transaction, extract a separate service:

```java
@Service
public class AuditService {

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void recordFailure(String message) {
        auditRepository.save(new AuditEvent(message));
    }
}
```

`REQUIRES_NEW` creates a separate physical transaction when supported by the transaction manager, usually suspending the outer transaction. When the audit transaction commits, an outer rollback **does not automatically roll back the committed audit record**.

However:

- `REQUIRES_NEW` can require a **second connection** while the outer transaction still holds its connection; small pools can starve.
- An independent transaction does not automatically preserve consistency of an operation that fundamentally requires atomicity.
- If a failure came from an SQL statement that aborted the outer transaction, calling a new service on another connection does not heal the outer transaction.
- For publishing events, outbox or proper architecture is usually better than sprinkling `REQUIRES_NEW` everywhere.

### Approach 3: `NESTED`/Savepoints When Infrastructure Supports It

Spring's `Propagation.NESTED` can use a savepoint inside the same physical transaction on supporting transaction managers/infrastructure. It **differs** from `REQUIRES_NEW`. JPA/JTA support is not guaranteed the same way as raw JDBC savepoints.

Do not assume `NESTED` works in every Hibernate configuration, and never use it to recover a transaction whose database state has already errored without rolling back to a valid savepoint.

### Approach 4: Marking Rollback-Only Transparently

When the application intentionally decides it cannot proceed:

```java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public void processOrder(Order order) {
    if (!eligible(order)) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();
        return;
    }

    repository.save(order);
}
```

This relies on the active Spring transaction context. If callers **need to know the operation was rejected**, returning an explicit failure result or throwing an appropriate business exception is usually clearer than marking rollback-only and returning as if successful.

## 15. Spring Rollback Rules: Runtime vs. Checked Exceptions

With common Spring defaults:

- `RuntimeException` and `Error` normally roll back the transaction when escaping an interceptor-managed method.
- Checked exceptions (`Exception` subclasses other than `RuntimeException`) usually **do not** trigger rollback by default unless configured via rollback rules or marked by the transaction manager/provider.

Example:

```java
@Transactional(rollbackFor = IOException.class)
public void importOrders() throws IOException {
    writeOrders();
    readExternalFile();
}
```

Here `rollbackFor = IOException.class` explicitly requests rollback if a checked `IOException` escapes the method.

**Never assume catching an exception anywhere keeps the transaction healthy.** The Spring transaction interceptor observes exceptions at proxy method boundaries, whereas the database/Hibernate may have placed the transaction in an error state independently of Spring rollback rules.

## 16. Errors Can Surface at Persist, Flush, Query, or Commit

Hibernate commonly uses **write-behind**: `persist()` registers a new entity, while the SQL INSERT may run at flush or earlier depending on the identifier generator.

| Timing | Example Error | Why Does It Surface Then? |
|---|---|---|
| `persist()` | `IDENTITY` INSERT fails | Database must generate ID immediately, running SQL right away |
| `flush()` | `UNIQUE`/FK/`NOT NULL`, optimistic locking | Hibernate just sent queued SQL and DB/ORM validated it |
| Before a query | Auto-flush hits pending DML error | Hibernate must sync relevant tables before querying |
| ORM-side `commit()` | End-of-transaction flush hits constraint | Pending SQL had not been sent before commit |
| Database-side `commit()` | Deferred constraints, serialization failure | Database validates at transaction completion |
| Transaction completion | Rollback-only | Transaction manager rejects commit or rolls back with an exception |
| JDBC commit / network I/O | Connection lost | May be uncertain whether DB committed or not |

An exception thrown at `tx.commit()` **does not immediately prove the database `COMMIT` statement itself failed**. The error may come from **flushing `INSERT`/`UPDATE`/`DELETE` executed by Hibernate right before calling JDBC commit**.

To distinguish them, inspect SQL logs, root cause, `SQLState`, transaction status, and constraint definitions.

## 17. Example: A `UNIQUE` Error Surfacing Only at Commit

Suppose the entity:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "email", nullable = false, unique = true)
    private String email;

    protected Customer() {}

    public Customer(String email) {
        this.email = email;
    }
}
```

The database already contains `lan@example.test` enforced by an actual `UNIQUE` constraint.

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Customer duplicate = new Customer("lan@example.test");
        session.persist(duplicate);

        System.out.println("persist() returned");

        tx.commit(); // INSERT may be flushed here.
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

With `SEQUENCE`, the ID can be allocated upfront while the INSERT stays queued. `persist()` returns normally; the database detects the duplicate email only when the INSERT runs during the flush inside `commit()`.

Therefore:

- Logs before commit **do not prove the record was saved**.
- A non-null ID **does not prove the INSERT succeeded**.
- Handle exceptions around the entire transaction boundary, not just around `persist()`.
- After a constraint error, roll back and close the Session; do not continue writing inside the same Persistence Context as if nothing happened.

Calling `session.flush()` proactively before `commit()` surfaces the error earlier. Yet adding `flush()` only shifts **when the error is detected**—it does not fix duplicate emails or uniqueness rules.

## 18. Errors Surfacing Truly at Database `COMMIT`: Deferred Constraints

Some databases allow deferring constraint checks until transaction end. PostgreSQL example:

```sql
CREATE TABLE seat_reservations (
    id BIGINT PRIMARY KEY,
    flight_id BIGINT NOT NULL,
    seat_number VARCHAR(10) NOT NULL,
    CONSTRAINT uq_flight_seat
        UNIQUE (flight_id, seat_number)
        DEFERRABLE INITIALLY DEFERRED
);
```

Inside one transaction:

```sql
BEGIN;

INSERT INTO seat_reservations
    (id, flight_id, seat_number)
VALUES (1, 100, '12A');

INSERT INTO seat_reservations
    (id, flight_id, seat_number)
VALUES (2, 100, '12A');

-- INSERTs may not raise the deferred UNIQUE error yet.
COMMIT; -- Rejected because end-of-transaction data still duplicates.
```

With `DEFERRABLE INITIALLY DEFERRED`, earlier SQL statements succeeding does not guarantee the transaction can commit. At commit, the database verifies invariants and rolls back on violation.

**Not all constraints are deferrable.** In PostgreSQL, `NOT NULL` and `CHECK` cannot be deferred like deferrable `UNIQUE`/`FK` constraints. Syntax and capabilities vary across DBMSs.

### Easily Confused Scenario

```text
Hibernate: flush() finishes without errors.
Application: logs "SQL sent".
Database: waits until COMMIT to validate deferred UNIQUE.
Database: rejects COMMIT.
```

Calling `flush()` again cannot fix it if the constraint remains deferred and the final state violates it. Fix the data or business flow so the transaction ends validly.

## 19. Optimistic Locking Can Also Fail Late

Suppose an entity has:

```java
@Version
private long version;
```

Two transactions both read `Order#101` at version 3:

```text
Transaction A                 Transaction B
--------------------------    ---------------------------
Read Order#101 version=3      Read Order#101 version=3
                              Update status and commit
                              DB version=4
Update status in Java
commit()
  flush UPDATE with version=3
  UPDATE affects 0 rows
  -> optimistic locking error
```

Application A hits no error on `order.setStatus(...)`. Hibernate checks update validity only when issuing SQL at flush.

The exception may appear as `OptimisticLockException`, `StaleObjectStateException`, or a framework-translated exception depending on the API. In Spring, you may see exceptions in the `ObjectOptimisticLockingFailureException` hierarchy.

### Do Not Retry Blindly

After an optimistic locking conflict:

1. Roll back the failed transaction.
2. Load fresh data in another context/transaction.
3. Inspect what changes someone else committed.
4. Decide whether to report conflict, merge cleanly, or retry if idempotent and permitted by policy.

Do not call `refresh()` unconditionally to overwrite user edits or retry endlessly.

## 20. One JDBC Error Can Make the Database Transaction Unusable

In PostgreSQL, when an SQL statement errors inside a transaction (e.g., an immediate `UNIQUE` violation), the transaction typically enters an **aborted** state. Subsequent statements receive errors such as:

```text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
```

Example:

```sql
BEGIN;

INSERT INTO customers(email)
VALUES ('lan@example.test');
-- Violates UNIQUE; statement fails.

SELECT COUNT(*) FROM customers;
-- Rejected because the transaction is aborted.

ROLLBACK;
```

In Java, catching the exception and running another query does not restore database state:

```java
try {
    session.flush(); // SQL fails.
} catch (RuntimeException ex) {
    // Merely catching the exception does not heal the transaction.
}

// Continuing to use this session/transaction is dangerous.
```

**Safe rule:** when a serious persistence/JDBC error occurs inside a unit of work, roll back and close `Session`/`EntityManager` per lifecycle. To try again, start a fresh transaction and Persistence Context.

On databases supporting savepoints, specific failures may be recovered with `ROLLBACK TO SAVEPOINT` if both transaction and framework are explicitly designed for it. Never assume any `Session` can recover simply by catching exceptions and continuing.

## 21. Why Is Rollback-Only Sometimes Detected Only at Commit?

A transaction manager may mark rollback-only **the moment an error crosses an inner boundary**, yet outer code never checks that flag.

```text
Begin transaction
    |
    +-- Outer service save(order)
    |
    +-- Inner service throws RuntimeException
    |      |
    |      +-- Interceptor marks rollback-only
    |
    +-- Outer catches exception and returns normally
    |
    +-- Transaction interceptor attempts commit
            |
            +-- Detects rollback-only
            +-- Performs rollback
            +-- Reports UnexpectedRollbackException
```

The key distinction is **when the transaction gets marked** versus **when the caller is notified that commit cannot succeed**.

### Why Does Spring Throw `UnexpectedRollbackException`?

Spring prevents callers from believing a transaction committed when it actually rolled back. If the outer scope did not trigger rollback itself yet an inner participant forced the whole transaction to roll back, the framework throws `UnexpectedRollbackException` at the end to report the true outcome.

Exact behavior depends on:

- Physical transaction scope and logical transaction scopes.
- Propagation (`REQUIRED`, `REQUIRES_NEW`, `NESTED`).
- How rollback-only was marked.
- Transaction manager, configuration, and where the exception occurred.

Do not write code assuming `UnexpectedRollbackException` always appears at the exact same line in every setup.

## 22. Table Distinguishing Easily Misread Symptoms

| Observation | Likely Meaning | What to Check |
|---|---|---|
| Service method returns normally, then caller receives error | Transaction interceptor failed on commit | Stack trace at commit, rollback-only, flush |
| `persist()` succeeded yet commit failed with duplicate key | INSERT flushed late | SQL logs, `UNIQUE` constraint |
| Slow query ran, then transaction failed to commit | Transaction/query timeout | Which timeout type, DB error, rollback-only |
| Inner method failed, outer caught it yet still rolled back | Participating transaction marked rollback-only | Propagation, proxy boundary, rollback rules |
| `flush()` succeeded yet commit failed with `UNIQUE` | Deferred constraint or other commit-time failure | Constraint deferrability and `SQLState` |
| Two requests edited one entity, last commit failed | Optimistic locking conflict | `@Version` and UPDATE row count |
| Commit reported dropped connection, outcome unknown | Ambiguous commit outcome | Connection/network logs, reconcile DB via business key |
| Saw `TransactionRequiredException` | No active/valid transaction | Transaction boundary / `EntityManager` type |
| Tried querying after JDBC error and failed again | DB transaction aborted / Persistence Context broken | Roll back and close context |

Never diagnose solely from **the last method name in a stack trace**. One `commit()` spans multiple steps: ORM flush, JDBC execution, database constraints, and transaction completion.

## 23. Exception and Rollback Handling in Resource-Local Hibernate

A unit-of-work pattern:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

public Long createOrder(SessionFactory factory, NewOrderData data) {
    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Order order = new Order(data);
            session.persist(order);

            tx.commit(); // May flush and throw here.
            return order.getId();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
            }
            throw ex;
        }
    }
}
```

In this example:

- **Commit is inside `try`**, not outside error handling.
- On flush/commit failure, code attempts rollback while the transaction is active.
- If rollback also fails, the original exception is preserved with the rollback failure attached as suppressed.
- `try-with-resources` closes `Session` when the method finishes.
- `Session` is never reused after an exception.

### Important Caveat

If the error stems from **a lost connection right at `COMMIT`**, you cannot be certain whether the database committed or not. A subsequent `rollback()` may fail or cannot undo an already-completed commit. Therefore, **calling rollback in `catch` is proper resource cleanup, not absolute proof nothing ever committed on the database**.

## 24. Connection Failure at Commit: The Outcome Can Be Indeterminate

This situation is riskier than an ordinary constraint violation:

```text
Application                   Database
-----------                   --------
Sends COMMIT ---------------> Receives COMMIT
                                Commit succeeds
               X connection drops
No response received
Application sees timeout/IOException
```

On the application side, the exception says **no confirmation was received**. Yet the database may already have committed. Immediately retrying the entire business operation risks creating **duplicate orders, duplicate charges, or duplicate events**.

### Principles for Handling Ambiguous Commit Outcomes

1. Never assume every `commit()` exception equals **guaranteed rollback**.
2. Design an **idempotency key** or **unique business key** for retryable operations.
3. Reconcile state using a new transaction and business key once connectivity returns.
4. Distinguish retry duplicate-key collisions from real business errors.
5. For payments or external tasks, use idempotent APIs and queryable transaction statuses.

Example:

```sql
CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL UNIQUE,
    amount NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

If a request with `request_key = 'checkout-abc-123'` loses its response at commit, the retry should check/apply that exact same key via unique-constraint-backed idempotency and a proper transaction, rather than generating a new unrelated payment key.

## 25. Timeout, Rollback-Only, and Out-of-Transaction Operations

Suppose a service does:

```java
@Transactional
public void checkout(Order order) {
    orderRepository.save(order);
    emailClient.sendConfirmation(order); // Sends email immediately.
}
```

If `emailClient.sendConfirmation(...)` succeeds yet database commit later fails, the user received a confirmation email for an order that **never committed**.

Conversely, if sending the email fails and the exception is caught, the transaction may have become rollback-only at one layer or remain committable depending on code and configuration. Either way, **emails/RPCs do not participate in the database transaction** merely by being called inside `@Transactional`.

### Transactional Outbox

When notifications must go out after business data commits, a common pattern is:

1. In the same database transaction, save the order and an **outbox event** row.
2. Commit the transaction.
3. A worker reads committed outbox rows and sends emails/events.
4. Mark processed on success, with bounded retries; consumers handle duplicates/idempotency.

```mermaid
sequenceDiagram
    participant App as Checkout service
    participant DB as Database
    participant Worker as Outbox worker
    participant Mail as Email provider
    App->>DB: INSERT orders + INSERT outbox in 1 transaction
    App->>DB: COMMIT
    DB-->>App: Commit result
    Worker->>DB: Read committed outbox
    Worker->>Mail: Send notification
    Mail-->>Worker: Acknowledgement
    Worker->>DB: Mark delivered
```

Outbox binds **the intent to emit an event** to the business transaction. It does not make external systems commit inside the same database transaction; retries and deduplication are still necessary.

## 26. How to Investigate an Error Surfacing at Commit

A useful investigation order:

**Step 1 — Identify the transaction manager.** Is it Hibernate resource-local, Spring `JpaTransactionManager`, Spring `DataSourceTransactionManager`, or JTA? APIs and statuses differ.

**Step 2 — Find the root error.** Inspect the root cause, `SQLState`, constraint name, optimistic lock error, timeout, connection failure, or rollback-only flag; do not stop at a wrapper exception.

**Step 3 — Read emitted SQL.** Which `INSERT`/`UPDATE` statements ran at commit? Did a pre-commit query trigger an auto-flush?

**Step 4 — Check expiration timing.** Did the timeout hit at transaction, statement, lock, pool, or HTTP gateway level? Were units seconds or milliseconds?

**Step 5 — Locate where rollback-only was marked.** Did an inner Spring method throw a runtime exception? Did code call `setRollbackOnly()`? Did JTA report `STATUS_MARKED_ROLLBACK`?

**Step 6 — Inspect actual schema.** Are `UNIQUE`/FK/`NOT NULL`/`CHECK` enforced, or `DEFERRABLE`? Did committed data collide?

**Step 7 — Check concurrency.** Were there `@Version` checks, lock waits, deadlocks, serialization failures, or concurrent requests updating the same record?

**Step 8 — Distinguish commit outcome.** Clear constraint failures differ from lost connections at `COMMIT`; the latter requires reconciliation before retrying.

**Step 9 — Roll back and close the broken Persistence Context.** Never reuse a Session after a serious persistence error.

**Step 10 — Update design or retry policy.** Fix invariants, transaction boundaries, timeouts, idempotency, or outbox design based on root cause rather than just raising timeouts.

### Diagnostic Logging

In Spring Boot applications using Hibernate ORM 6.x:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.springframework.transaction=TRACE
```

Combined with JDBC/database logs, these loggers reveal which statements ran and where transactions started/ended. In production, **never enable bind logging casually**, as it can expose PII, payment details, or secrets.

Log **correlation IDs**, transaction/business IDs, start timestamps, timeout types, exception chains, and `SQLState` (where safe) for reconciliation.

## 27. Controlling Long Transactions and Resource Pressure

An overly long transaction can:

- Hold connections and database locks for a long time.
- Increase deadlock or lock timeout risk.
- Accumulate many managed entities inside the Persistence Context.
- Queue large pending SQL batches until flush, making commits slow and errors harder to trace.
- Extend snapshot/MVCC lifetimes and DB pressure depending on the engine.
- Hit transaction timeouts even if no single statement is slow.

### Generally Helpful Strategies

**Shrink transaction boundaries:** run pure Java computations or external API calls outside the transaction when safe per business rules; keep only atomic DB work inside.

**Use controlled batches/chunks:** jobs importing millions of rows can split transactions into chunks if business rules allow. Periodic `flush()/clear()` helps memory, while each chunk needs its own retry/idempotency policy.

**Index locking queries:** long lock waits may come from inefficient `UPDATE`/`DELETE` row scans rather than too-low timeouts.

**Set timeouts from measurements:** observe p95/p99 query latency, lock waits, and transaction duration. Raising timeouts indefinitely hides deadlocks or poor query plans.

**Keep transactions short under pessimistic locking:** never hold database locks while waiting on emails, HTTP calls, or user interactions.

### Do Not Treat "Increasing Timeout" as a Universal Fix

If an SQL statement always violates a `UNIQUE` constraint, increasing timeout only delays failure if waiting is involved. If optimistic locking reports a version mismatch, raising timeout never resolves the data conflict either.

## 28. Exercise Example: Timeout and Rollback-Only in a Payment Flow

Suppose an application has:

- `orders` storing orders.
- `payments` storing payment requests with `request_key UNIQUE`.
- `outbox_events` storing notification events.
- `CheckoutService` configured with an 8-second transaction timeout.

Scenario:

1. Checkout starts and persists an `Order`.
2. An inner service checks payment limits, detects insufficient funds, and throws a runtime exception.
3. The outer service catches and logs the exception without rethrowing.
4. The outer transaction interceptor prepares to commit.

**Question 1:** Why might the caller still receive `UnexpectedRollbackException`?

Hint: the inner service joined the same `REQUIRED` transaction and marked it rollback-only when the runtime exception crossed its interceptor; catching it in outer does not remove the rollback-only flag.

**Question 2:** If you need to record an audit event about the declined payment even when the order rolls back, what should you consider?

Hint: an independent audit transaction when policy permits, outbox for events tied to committed transactions, or a dedicated audit pipeline with clear responsibilities. Choose based on atomicity requirements and actual datasources.

**Question 3:** If the database reports a lost connection right after `commit()`, should you retry creating a `Payment` with a new `request_key`?

No. The commit outcome may be ambiguous; reuse the same `request_key` to reconcile and preserve idempotency.

**Question 4:** If a lock query took 2 seconds and the transaction timeout is 8 seconds, is everything guaranteed to succeed?

No. Remaining steps may exceed 8 seconds total; lock timeout is also an independent limit.

**Question 5:** If a `UNIQUE` constraint is defined `DEFERRABLE INITIALLY DEFERRED`, does `flush()` returning cleanly prove the transaction can commit?

No. The database can still reject it at `COMMIT`.

## 29. Hands-On Practice with Resource-Local Hibernate

### Part A — Observing Late Failures

1. Create a `customers` table with `UNIQUE(email)`.
2. Save a customer with email `demo@example.test` and commit.
3. Open a new `Session`/transaction; persist a second customer with the same email using `SEQUENCE`.
4. Log before and after `persist()`.
5. Call `tx.commit()` and observe the exception and SQL.
6. Try calling `session.flush()` before commit and observe how error timing shifts.

**Key takeaway:** failures happen when SQL/constraints are checked, not necessarily at the Java line registering `persist`.

### Part B — Marking Rollback-Only

```java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

try {
    Customer customer = new Customer("cancel@example.test");
    entityManager.persist(customer);

    tx.setRollbackOnly();

    System.out.println(tx.getRollbackOnly()); // true.
    tx.rollback();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Open a new transaction to confirm the record was not committed. Never verify persistence by inspecting the Java ID or in-memory object.

### Part C — Two Spring Services

Create `OuterService` and `InnerService` following the `REQUIRED` example. Have Inner throw a runtime exception while Outer catches it and returns normally. Observe `UnexpectedRollbackException` when the interceptor finishes the transaction.

Then compare with:

- Outer not catching the exception.
- Inner invoked via a separate bean/proxy.
- Inner using `REQUIRES_NEW` (when business rules match).

The goal is **seeing transaction boundaries clearly**, not "silencing errors" by catching every exception.

### Part D — Query Timeout and Lock Timeout

Run two transactions accessing the same row with pessimistic locking. Configure different `lock.timeout` and query timeout values, observing exceptions and database state. Run against a real database/driver to see actual lock and cancellation behavior; H2 or in-memory test DBs can differ from PostgreSQL/MySQL.

### Part E — Commit Failure with Uncertain Outcome

Simulate the application hitting a network error while awaiting commit confirmation. Design a table with `request_key UNIQUE` and a reconciliation step in a fresh transaction to decide whether a retry is needed. Never deliberately sever production connections to test.

## 30. Ten Self-Check Questions

1. How do `flush()` and `commit()` differ?
2. Why can `persist()` succeed while commit still fails on `UNIQUE`?
3. Does `@Transactional(timeout = 5)` use seconds or milliseconds?
4. Does the hint `jakarta.persistence.query.timeout = 5000` use the same unit as `Query#setTimeout(5)`?
5. Does a query timeout guarantee the entire transaction ends within that same deadline?
6. Can a transaction marked rollback-only be "saved" simply by catching the exception?
7. Why can an outer Spring method catching an inner `REQUIRED` error still receive `UnexpectedRollbackException` at the end?
8. Can a deferred constraint fail commit even when flush reported no error?
9. Why can `@Version` conflicts be detected late at flush?
10. When network drops right at commit, why is retrying a business operation without idempotency dangerous?

**Guiding answers:** (1) flush sends SQL without confirming the transaction; (2) Hibernate can defer INSERT until flush during commit; (3) seconds; (4) different units, though both example values equal 5 seconds; (5) no; (6) no; (7) inner already marked the shared transaction rollback-only; (8) yes; (9) because version is checked when UPDATE runs; (10) because the database may already have committed even though the application got no response.

## 31. Practical Principles to Remember

1. **Timeouts exist at multiple layers:** transaction, query, lock, database statement, connection pool, socket, and HTTP timeouts do not substitute for one another.
2. **Verify timeout units carefully:** Spring/JTA/Hibernate queries typically use seconds; JPA timeout hints typically use milliseconds.
3. **Transaction timeout is not a universal Java interrupt mechanism.** Enforcement depends on manager, driver, and database.
4. **Rollback-only means uncommittable**, not necessarily that physical DB rollback already ran at marking time.
5. **Catching exceptions does not clear rollback-only.** Under Spring `REQUIRED`, an inner method marking rollback-only can cause outer commit to throw `UnexpectedRollbackException`.
6. **Errors surfacing at commit may actually be flush errors.** Hibernate often defers `INSERT`/`UPDATE` and constraint checks until transaction end.
7. **Some errors truly trigger at database `COMMIT`**, such as deferred constraints or serialization failures.
8. **After serious JDBC/persistence errors, roll back and close the Persistence Context.** Never continue using a broken `Session` as a clean context.
9. **Network failures at commit can yield ambiguous outcomes.** Never blindly retry non-idempotent operations; use request/business keys to reconcile.
10. **Transaction boundaries, cascades, isolation, versioning, and side effects must be designed together.** Never send emails or charge payments externally assuming DB rollback will undo everything.

Whenever a Hibernate error surfaces only at commit, ask in order: **"Did SQL flush already?", "Which layer timed out?", "Was the transaction already rollback-only?", "Which constraint or version was just checked?"**, and **"Is the commit outcome certain or ambiguous due to connection loss?"**. Those questions lead to fixing the true root cause rather than merely bumping timeouts or swallowing exceptions.

### Official References for Further Reading

- [Hibernate ORM User Guide — Transactions and concurrency](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#transactions)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM User Guide — Locking](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#locking)
- [Hibernate ORM Javadocs — Transaction](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Transaction.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Transactions Specification](https://jakarta.ee/specifications/transactions/)
- [Spring Framework Reference — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework Reference — Transaction propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [PostgreSQL Documentation — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html)
