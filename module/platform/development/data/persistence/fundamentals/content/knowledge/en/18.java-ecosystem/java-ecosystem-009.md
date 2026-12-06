# Fundamental Transaction Management in Spring Applications

A persistence operation in Java is rarely just a single SQL statement. Creating an order, for example, requires **checking and deducting inventory**, saving the order record, and writing an event to be published later. If the last step fails while the first two commit, data is left in an inconsistent state. A **transaction** groups changes within the same database into one unit: either all valid changes commit together, or they roll back when an error requires aborting the transaction.

Spring simplifies transaction management through abstractions like `@Transactional`, `PlatformTransactionManager`, and `TransactionTemplate`. However, **annotations do not replace understanding transaction boundaries**: you must know where a transaction starts, which statements join it, which exceptions trigger rollback, whether a call actually passes through a Spring proxy, and when resources are released.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module's goal is to build understanding of durable storage from data models, schemas, queries, and indexes to transactions, isolation, and concurrency control; learners design Java persistence boundaries, handle connection failures, evolve schemas, secure data, manage backups, and tune performance. Here, the focus is **fundamental transaction management in Spring applications using JDBC or JPA**, ensuring consistency and failure recovery. Examples use standard Spring transactions and PostgreSQL; exact behavior may vary by Spring version, transaction manager, JDBC driver, and DBMS.

## 1. Why Does a Business Method Need a Transaction?

Suppose stock holds 5 units of a product. An order request for 4 units involves three steps:

```text
1. UPDATE inventory: decrement available from 5 to 1
2. INSERT orders: create the order record
3. INSERT outbox_events: record intent to emit OrderCreated
```

If each statement runs in its own autocommit and step 3 fails, steps 1 and 2 are already persisted yet downstream systems never receive an event. If step 2 fails, stock is reduced without an order. **Transaction boundaries should encompass all data changes that must succeed or fail together.**

```mermaid
flowchart TD
    A[Receive order request] --> B[Begin DB transaction]
    B --> C[Conditionally deduct inventory]
    C --> D[Create order]
    D --> E[Write outbox event]
    E --> F{All steps succeed?}
    F -->|Yes| G[COMMIT]
    F -->|No| H[ROLLBACK]
    G --> I[Return saved result]
    H --> J[Return error or business result]
```

With a true DB transaction, participating changes act as a unit under the DB's ACID contract. **Atomicity** does not mean operations outside the DB roll back; **Isolation** does not prevent every race condition unless the isolation level and SQL protect the invariant; and **Durability** still depends on the DB's durable-write configuration.

In Spring, the right place to define a unit of work is normally the **application service/use case**, not individual repository methods. A service may invoke multiple repositories within one transaction; a repository should not commit halfway through if steps belong to one business operation.

## 2. How Does `@Transactional` Work?

`@Transactional` is **declarative transaction metadata**, not a Java command directly executing `BEGIN` at the annotation site. In Spring's standard proxy mechanism, a call routed through a Spring-managed proxy passes through a transaction interceptor:

1. Inspect the method and its transaction attributes (`propagation`, `isolation`, `readOnly`, `timeout`, rollback rules).
2. Through the appropriate transaction manager, **start a new transaction** or **join an existing one**.
3. Invoke the business method; data operations using resources managed by that transaction manager can participate in the same transaction.
4. When the method finishes, the interceptor **commits or rolls back per outcome and policy** if it owns the transaction boundary; if it only joined an outer transaction, it may mark the shared transaction rollback-only.
5. Clean up the transaction context and return the connection per resource-management rules.

```mermaid
sequenceDiagram
    participant Caller as Controller/Caller
    participant Proxy as Spring transaction proxy
    participant TM as TransactionManager
    participant Service as ApplicationService
    participant DB as Database
    Caller->>Proxy: call service.reserve(...)
    Proxy->>TM: create/join transaction
    Proxy->>Service: invoke method
    Service->>DB: UPDATE inventory
    Service->>DB: INSERT orders, outbox
    Service-->>Proxy: return or exception
    alt success
        Proxy->>TM: commit if owner of transaction
    else rollback-triggering error
        Proxy->>TM: rollback/mark rollback-only
    end
    Proxy-->>Caller: result or exception
```

When a proxy **creates a new transaction**, the actual commit happens after the target method returns, **before the proxied call completes**. Therefore, a constraint error caught at `flush`/`commit` can still throw to the caller even after the method body ran to completion. When the proxy only joins an outer transaction, the real commit happens at the outer boundary.

Spring Boot apps commonly auto-configure transaction management when relevant dependencies and beans exist, yet you should never assume every annotated method is active. Verify **Spring-managed bean instantiation, proxy/interception activation, and the actual transaction manager selected**.

## 3. Spring JDBC Example: One Transaction for Update and Outbox

Consider a minimal PostgreSQL schema:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    operation_id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES orders(operation_id),
    event_type TEXT NOT NULL
);

INSERT INTO inventory (product_id, available) VALUES (10, 5);
```

A service using `JdbcTemplate` runs all three steps inside one Spring-managed transaction:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {
    private final JdbcTemplate jdbc;

    public CheckoutService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID reserve(UUID operationId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int changed = jdbc.update("""
                UPDATE inventory
                SET available = available - ?
                WHERE product_id = ? AND available >= ?
                """, quantity, productId, quantity);

        if (changed != 1) {
            throw new IllegalStateException("product missing or insufficient stock");
        }

        jdbc.update("""
                INSERT INTO orders(operation_id, product_id, quantity, status)
                VALUES (?, ?, ?, 'PENDING')
                """, operationId, productId, quantity);

        jdbc.update("""
                INSERT INTO outbox_events(event_id, operation_id, event_type)
                VALUES (?, ?, 'OrderCreated')
                """, UUID.randomUUID(), operationId);

        return operationId;
    }
}
```

In this pattern, `JdbcTemplate` must share the **same `DataSource` managed by the transaction manager** (e.g., a properly configured `JdbcTransactionManager`/`DataSourceTransactionManager`). Spring JDBC binds the connection to the active transaction via Spring's resource synchronization. If another repository manually opens a connection with `DriverManager.getConnection()` outside that coordination, **it does not share the same commit/rollback**.

`JdbcTemplate.update` returns the affected row count. Under PostgreSQL `READ COMMITTED`, `available >= quantity` helps guard concurrent deductions on the same row because the DB serializes row updates via locks and re-evaluates the predicate cleanly. `CHECK (available >= 0)` adds an invariant backstop. Multi-row check-then-write invariants still require dedicated isolation and locking analysis.

**What happens on failure:** if `INSERT orders` or `INSERT outbox_events` throws an unchecked exception that escapes the method, Spring rolls back the proxy-created transaction by default. Stock is not permanently deducted even though `UPDATE inventory` ran earlier. Conversely, if the service catches the exception and **returns normally** without marking rollback-only, the interceptor may commit the partial changes.

**Note on idempotency:** `operation_id` is a unique key so a committed request cannot silently create a second order with the same ID. Still, resending the same ID hits a unique violation here rather than returning the prior result. Production APIs need **outcome lookup by `operation_id` and payload/request-hash verification** at the business boundary — especially when a previous attempt lost commit confirmation — rather than retrying with a brand-new operation ID.

## 4. Which Exceptions Trigger Transaction Rollback?

Spring `@Transactional` defaults to rolling back on **`RuntimeException` and `Error`**, whereas checked exceptions (subclasses of `Exception` other than `RuntimeException`) do not trigger rollback automatically by default. Policies can be customized via annotation attributes or transaction manager configuration; verify your project's actual setup.

| Intercepted Method Outcome | Common Default Expectation | Notes |
|---|---|---|
| Normal return | Commits if proxy owns transaction and not marked rollback-only | Commit may still fail due to constraints, deadlock, or I/O error |
| Throws `RuntimeException` | Rollback | E.g. `IllegalStateException`, Spring `DataAccessException` |
| Throws `Error` | Rollback | Never use `Error` for business control flow |
| Throws checked `Exception` | Usually **does not auto-rollback** | Configure `rollbackFor` if business rules require it |
| Catches exception inside method and returns | Interceptor usually sees normal completion | May commit unless marked rollback-only or DB aborted the transaction |

Example requiring rollback on a checked business exception:

```java
public class FulfillmentException extends Exception {
    public FulfillmentException(String message) {
        super(message);
    }
}

@Transactional(rollbackFor = FulfillmentException.class)
public void allocateForShipment(long orderId) throws FulfillmentException {
    // Write tables that must commit or roll back together.
    // If an abort condition is hit, throw new FulfillmentException(...).
}
```

This is a **policy illustration** without business logic in the body. `noRollbackFor` also exists, though use it carefully because it permits commit despite an exception; misuse can leave half-baked state.

### 4.1. Why Swallowing Exceptions Risks Committing Partial Work

```java
@Transactional
public void unsafe() {
    jdbc.update("UPDATE inventory SET available = available - 1 WHERE product_id = 10");
    try {
        sendOrPersistMoreData();
    } catch (RuntimeException failure) {
        log.warn("failed", failure); // Logging and returning lets transaction commit.
    }
}
```

If an error is caught and never rethrown, Spring cannot tell the application wanted a rollback **solely because an exception occurred inside the method**. Furthermore, certain DB errors abort the transaction internally, causing later SQL or commit to fail regardless of catching. To cancel the entire unit of work, **rethrow an appropriate exception** or mark rollback-only via the transaction context when clearly justified.

```java
TransactionAspectSupport.currentTransactionStatus().setRollbackOnly();
```

This call requires an active Spring-managed transaction in context and is used within a method that caught an error. Marking rollback-only is a specialized escape hatch, not a substitute for clear exception contracts; callers must know the operation did not commit. When an outer transaction wraps multiple calls, marking rollback-only inside makes the **entire outer transaction** unable to commit.

### 4.2. What Does `UnexpectedRollbackException` Signal?

Suppose an inner `REQUIRED` method joins an outer transaction, hits a `RuntimeException`, and its interceptor marks the shared transaction rollback-only. The outer caller catches the exception, continues, and returns normally; at the outer commit boundary, Spring throws **`UnexpectedRollbackException`** because it cannot report a successful commit for a transaction already marked aborted.

```text
Outer @Transactional REQUIRED: begins transaction
    |
    +--> Inner @Transactional REQUIRED: joins same transaction
            -> exception -> marks rollback-only
    |
    +--> Outer catches exception and returns normally
    |
Outer attempts COMMIT -> rollback / UnexpectedRollbackException
```

Never fix this by suppressing the exception or sprinkling `noRollbackFor` blindly. Decide whether business logic truly needs two independent commit units or whether the error should abort the whole transaction.

## 5. `propagation`: Which Transaction Does a Called Method Join?

**Propagation** defines what happens when a transactional method is called while a transaction **already exists or does not exist**. It does not dictate actual SQL isolation for every statement, nor turn multiple datasources into one transaction.

| Propagation | Transaction Already Active | No Active Transaction | Typical Use |
|---|---|---|---|
| `REQUIRED` (default) | Joins existing transaction | Creates new transaction | Most application services |
| `REQUIRES_NEW` | Suspends outer transaction; creates independent new transaction | Creates new transaction | Truly independent commit unit, with clear resource bounds |
| `NESTED` | Creates a savepoint inside existing transaction **if supported by manager** | Usually behaves like `REQUIRED`, creating a new transaction | Partial rollback via savepoint |
| `SUPPORTS` | Joins if active | Runs without creating a transaction | Reads where transaction is optional |
| `MANDATORY` | Joins | Throws error | Method valid only when caller opened a transaction |
| `NOT_SUPPORTED` | Suspends outer transaction | Runs without transaction | Work that must not run inside current transaction |
| `NEVER` | Throws error | Runs without transaction | Forbids calling inside a transaction |

### 5.1. `REQUIRED`: One Shared Commit Unit

```java
@Service
class CheckoutFacade {
    private final OrderWriter orderWriter;

    CheckoutFacade(OrderWriter orderWriter) {
        this.orderWriter = orderWriter;
    }

    @Transactional
    public void checkout(CheckoutCommand command) {
        // Do work participating in the same transaction.
        orderWriter.writeOrder(command);
    }
}

@Service
class OrderWriter {
    @Transactional(propagation = Propagation.REQUIRED)
    public void writeOrder(CheckoutCommand command) {
        // Persist order and related rows.
    }
}
```

`CheckoutCommand`, repositories, and Spring imports are placeholders. Calling across another Spring-managed bean routes `OrderWriter.writeOrder` through its proxy. Because `CheckoutFacade` already opened a transaction, both methods normally share the **same physical transaction**. `OrderWriter` does not commit on return; commit happens at the outer boundary.

### 5.2. `REQUIRES_NEW`: Independent Transaction, Not Free

`REQUIRES_NEW` **starts a separate physical transaction**, independent of the outer transaction. The outer transaction suspends while the inner runs; once the inner commits, an outer rollback later **cannot undo the inner commit**.

This helps certain standalone audit records, yet is dangerous when audit or business updates **must be atomic with the outer transaction**. If `order` rolls back while `audit`/`event` already committed, records claim an action happened when it didn't. For events that must accompany business data, use **the same transaction and an outbox**, not `REQUIRES_NEW` automatically.

Moreover, the outer transaction may **hold its connection and locks** while suspended as the inner transaction opens a second connection. High concurrency with `REQUIRES_NEW` can exhaust connection pools and heighten lock waits/deadlocks. Never reach for it just to silence `UnexpectedRollbackException` without verifying business correctness.

### 5.3. `NESTED` and Savepoints Are Not a Second Transaction

When the manager supports JDBC savepoints, a `NESTED` method can roll back changes back to the savepoint while keeping the outer transaction alive. Still, a **nested scope's commit is not independent**: if the outer transaction rolls back, all nested changes are discarded too.

`NESTED` support varies across `DataSourceTransactionManager`, `JpaTransactionManager`, and providers. With JPA, JDBC savepoints do not guarantee consistent rollback of the persistence context, so never assume `NESTED` behaves like a child transaction for entities everywhere. Always verify the transaction manager and test on a real DB.

## 6. Isolation Levels, `readOnly`, Timeouts, and Other Attributes

Example declaring a read-only reporting transaction:

```java
@Transactional(
    propagation = Propagation.REQUIRED,
    isolation = Isolation.REPEATABLE_READ,
    readOnly = true,
    timeout = 30
)
public ReportSnapshot loadReport(long reportId) {
    // Run queries belonging to the same report snapshot.
    // Return materialized DTO before transaction ends.
}
```

This is an illustrative signature; `ReportSnapshot` and body require real implementation. Attributes carry distinct meanings:

| Attribute | Intended Effect | Limitations to Remember |
|---|---|---|
| `isolation = DEFAULT` | Uses datasource/DB default isolation | Defaults vary across DBMSs |
| `READ_COMMITTED` | Prevents dirty reads per DB guarantees | Two `SELECT`s can observe different committed values |
| `REPEATABLE_READ` | Provides a stabler read state inside the transaction | MVCC/locking details vary by DBMS; not always `SERIALIZABLE` |
| `SERIALIZABLE` | Requests serializable transaction schedules | Can raise serialization errors requiring full-transaction retries |
| `readOnly = true` | Hint for transaction manager/driver/ORM read optimization | Not a **security boundary** blocking writes on every DB/provider |
| `timeout = N` | Requests transaction time limit when manager supports it | Does not automatically interrupt blocked HTTP calls or stuck threads |
| `rollbackFor` | Adds exception classes triggering rollback | Cannot determine commit state after lost connection |

Isolation levels and several attributes normally apply only when **creating a new transaction**. When a `REQUIRED` method joins an outer transaction, it typically inherits the outer transaction's isolation/`readOnly`/timeout rather than applying its own inner setting. Spring validates incompatible existing transactions depending on manager/config, yet never rely on an inner annotation silently upgrading isolation.

In PostgreSQL, `READ COMMITTED` permits non-repeatable reads between statements; `REPEATABLE READ` gives a transaction-wide snapshot for ordinary queries; `SERIALIZABLE` can abort schedules with SQLSTATE `40001`. Higher isolation **does not automatically fix** duplicate payments, negative inventory, or uniqueness when SQL/constraints are poorly designed.

`@Transactional(readOnly = true)` may set JDBC read-only hints or change ORM flush modes depending on the framework. Never treat it as authorization enforcement; DB roles and access checks govern who can write. `timeout` usually interacts with query timeouts/transaction managers; end-to-end deadlines require configuring JDBC, pool, and external service timeouts too.

## 7. How Do `PlatformTransactionManager`, JDBC, and JPA Differ?

Spring uses transaction-manager abstractions to coordinate persistence resources. In standard **blocking** flows, `PlatformTransactionManager` provides `getTransaction`, `commit`, and `rollback` for interceptors and `TransactionTemplate`.

| Component | Role | What to Verify |
|---|---|---|
| `DataSourceTransactionManager` / `JdbcTransactionManager` | Manages local transactions on a JDBC `DataSource` | `JdbcTemplate` and manager share the same datasource; driver supports needed isolation/savepoints |
| `JpaTransactionManager` | Manages JPA `EntityManager`/transactions in Spring | EntityManager binds properly to transaction; JDBC sharing same datasource is wired compatibly |
| JTA transaction manager | Coordinates resources supporting distributed transactions | Resource managers truly support enlistment/2PC; never applies to plain HTTP calls |
| `TransactionTemplate` | Programmatic API for blocking transactions | Constructed with the right `PlatformTransactionManager` |
| `ReactiveTransactionManager` | Manages transactions in reactive pipelines | Never mix reactive transaction contexts with ThreadLocal JDBC assumptions |

**Selecting a transaction manager is a real architectural decision**, not an invisible detail. When a project has multiple datasources or transaction manager beans, specify which manager a method uses (`transactionManager`/qualifiers as needed) and verify whether operations expected to be atomic share **one physical transaction**. Two repositories targeting two separate datasources never merge into one transaction simply because a parent method carries `@Transactional`.

In plain JDBC without Spring, `Connection.setAutoCommit(false)`, `commit()`, and `rollback()` control transactions directly. Inside a Spring-managed transaction, however, **never manually call `commit()` or `setAutoCommit` on a Spring-managed connection**: doing so disrupts boundaries controlled by interceptors and pools. Use `JdbcTemplate`, `DataSourceUtils`, or compatible APIs to access the transaction-bound connection.

## 8. With JPA/Hibernate: `save`, `flush`, and `commit` Are Not Synonyms

In JPA, calling `save(entity)` or `EntityManager.persist` puts an entity under persistence context management. Actual SQL may be emitted at `flush` or earlier depending on ID generation strategy, queries, and provider. **`flush()` syncs pending persistence context changes to the DB within the transaction; it is not `COMMIT`.**

```java
@Transactional
public void updateCustomer(Long customerId, String newName) {
    Customer customer = entityManager.find(Customer.class, customerId);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    customer.setDisplayName(newName); // Dirty checking inside transaction.
    entityManager.flush();             // Emits needed SQL, not yet committed.
    // If the transaction rolls back later, changes are still undone.
}
```

A unique/foreign-key violation may surface at `flush`, or at `COMMIT` if constraints are deferred. Never treat `repository.save()` returning an ID as proof the transaction committed cleanly. Let transaction errors propagate to the caller boundary with a clear handling contract.

### 8.1. Persistence Context and Lazy Loading

Managed entities may hold unloaded lazy associations. Returning an entity to a controller after the transaction/EntityManager closes can trigger `LazyInitializationException` (depending on provider and settings). **Never stretch transactions across HTTP response rendering just to suppress that error.** Query/project needed fields and build complete DTOs inside the transaction, or design streaming read APIs with explicit resource lifecycles.

The persistence context also keeps a session-level identity map/cache. Iterating hundreds of thousands of entities grows memory even when JDBC fetches in chunks. Consider DTO projections, keyset pagination, explicit `clear`/`detach` with full lifecycle awareness, or direct JDBC for exports; overly long transactions also hold snapshots/locks that burden the DB.

### 8.2. `@Transactional` on Repositories vs. Services

Some Spring Data JPA repository methods ship with preconfigured transaction metadata, yet **chaining multiple repository calls never becomes atomic automatically**. Calling `save` on two repositories outside a service transaction can open and commit two separate transactions. Put `@Transactional` on the **use-case service** when steps must commit together. Never assume all generated repository methods share identical read-only or transaction settings; check framework contracts and config.

## 9. Programmatic Transactions with `TransactionTemplate`

`@Transactional` works best when an entire method represents one unit of work. When you need a **small, precisely scoped transaction block** and want to avoid proxy/self-invocation pitfalls, use `TransactionTemplate`. Initialize it from the **correct `PlatformTransactionManager`** — using the Spring Boot auto-configured bean when appropriate or registering `new TransactionTemplate(transactionManager)`. Especially with multiple transaction managers, never assume Spring guesses which manager you want.

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class PaymentResultService {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;

    public PaymentResultService(
            JdbcTemplate jdbc,
            TransactionTemplate transactions) {
        this.jdbc = jdbc;
        this.transactions = transactions;
    }

    // Call only after verifying payment outcome from the provider.
    public UUID recordConfirmedPayment(UUID operationId) {
        return transactions.execute(status -> {
            int updated = jdbc.update("""
                    UPDATE orders
                    SET status = 'PAID'
                    WHERE operation_id = ? AND status = 'PENDING'
                    """, operationId);
            if (updated != 1) {
                throw new IllegalStateException("order not pending or not found");
            }
            UUID eventId = UUID.randomUUID();
            // Write outbox in the same transaction as the order status change.
            jdbc.update("""
                    INSERT INTO outbox_events(event_id, operation_id, event_type)
                    VALUES (?, ?, 'OrderPaid')
                    """, eventId, operationId);
            return eventId;
        });
    }
}
```

This example reuses the `orders` and `outbox_events` tables from section 3 so outbox `operation_id` references an existing order. `recordConfirmedPayment` runs **after verifying payment**, not calling the payment provider inside the transaction. Code illustrates a `PENDING` → `PAID` transition. When providers send duplicate callbacks, the update affects `0` rows; production code must distinguish **already processed** from **invalid state**, using event/payment IDs and deduplication constraints so duplicate `OrderPaid` events are never emitted for the same outcome. Design idempotency and reconciliation around the actual provider contract.

`TransactionTemplate` delegates to its configured transaction manager; when the callback throws a runtime exception, the template rolls back per contract. For recoverable errors needing explicit abort, `status.setRollbackOnly()` marks rollback. Never perform slow HTTP calls or blocking external work inside the callback while holding DB connections/locks.

## 10. Common Pitfalls with Spring Transactions

### 10.1. Self-Invocation: Calling via `this` Bypasses the Proxy

```java
@Service
public class OrderService {
    public void placeOrder() {
        this.writeOrder(); // Internal call: can bypass the transaction proxy.
    }

    @Transactional
    public void writeOrder() {
        // Not guaranteed a transaction when called via this.writeOrder().
    }
}
```

Under **default Spring proxy mode**, internal calls on the same object bypass the proxy, so `@Transactional` on `writeOrder` is not intercepted. Clean solutions are placing the annotation on methods **called from another bean through the proxy**, extracting a bean, or using `TransactionTemplate`. With AspectJ weaving, behavior differs; do not generalize across setups. Likewise, `private` methods cannot be proxied properly, objects created with `new` outside Spring receive no proxy interception, and subclass proxies have restrictions on `final` classes/methods; verify your proxy mode and actual interception.

### 10.2. Calling `@Async`, Spawning Threads, or Returning Reactive Streams

In standard imperative transactions, Spring binds transaction context to the **current thread**. Spawning threads, invoking `@Async`, or submitting to executors does not carry over the JDBC transaction/connection. Returning a `CompletableFuture` or `Flux` likewise does not keep downstream async work inside a completed blocking call's transaction.

Spring has separate transaction support for reactive pipelines via `ReactiveTransactionManager` and Reactor context. With R2DBC/reactive stacks, design for reactive semantics; **never apply ThreadLocal JDBC assumptions to async publishers**. Where blocking and reactive code meet in one use case, define commit boundaries and error/cancellation handling explicitly.

### 10.3. External Services Do Not Join Local Transactions

```java
@Transactional
public void checkout() {
    saveOrder();
    paymentGateway.charge(); // Not rolled back by local DB if already charged.
}
```

If `charge()` succeeds and `saveOrder()` or DB commit fails, the payment gateway still charged the customer. If HTTP times out, the provider may still have processed it without replying. Never keep DB transactions open across network waits out of convenience. Design **outbox + idempotency + reconciliation**, `PENDING` states, and sagas/compensation when workflows span independent systems. `@TransactionalEventListener(phase = AFTER_COMMIT)` helps trigger post-commit work, yet an in-memory callback **does not replace a durable outbox** if the process crashes.

### 10.4. Rollback Does Not Guarantee `COMMIT` Outcomes Are Known

If the JDBC connection drops **during `COMMIT`**, the caller cannot know whether the DB committed. An exception from commit does not prove rollback occurred. Non-repeatable write workflows therefore require **stable operation IDs, unique constraints, authoritative state lookup/reconciliation, and same-ID retries when permitted**. Never call `rollback()` on a broken connection and assume nothing persisted.

## 11. Retrying Aborted Transactions Must Happen Outside the Failed Transaction

PostgreSQL can return `40001` for serialization failures or `40P01` for deadlocks; these DB-aborted transactions can usually be retried by re-running the **entire business unit** in a fresh transaction with exponential backoff, jitter, max attempts, and a deadline. Re-read data, recompute decisions, and never reuse the aborted transaction.

A clean Spring structure places **retry orchestration outside** and **each attempt inside** a transactional method invoked across beans:

```text
RetryCoordinator (no active transaction)
  |
  +-- Attempt 1 -> Spring proxy -> BEGIN -> business SQL -> ROLLBACK
  |                              SQLSTATE 40001
  +-- wait backoff + jitter
  +-- Attempt 2 -> Spring proxy -> BEGIN -> business SQL -> COMMIT
  `-- return result
```

Putting the retry loop inside one `@Transactional` causes attempt 2 to run on an aborted/rollback-only transaction and fail. With `@Retryable` or framework decorators, **interceptor ordering** between retry and transaction decides whether each attempt gets a fresh transaction; verify with integration tests. For `REQUIRES_NEW`, evaluate pool usage and correctness while any outer transaction remains open.

**Never retry every `SQLException` or `DataAccessException` automatically.** Distinguish constraint violations, invalid data, transient disconnects, and unknown commit outcomes. Retries never fix bad configs, SQL syntax errors, or invalid input.

## 12. Testing Transactions: Prove Rollback and Commit for Real

Testing a `@Transactional` method with mocked repositories does not prove database rollback works. Write **integration tests against a real DB or equivalent environment** using the real transaction manager.

| Scenario | Test Action | What to Verify |
|---|---|---|
| Full workflow succeeds | Invoke service through Spring bean | `inventory`, `orders`, and `outbox_events` all reflect commit |
| `INSERT outbox` fails | Inject error after deducting stock and creating order | All three steps roll back; stock returns to pre-transaction level |
| Checked exception | Method throws checked exception with/without `rollbackFor` | DB state matches configured policy |
| Internal call via `this` | Call method via self-invocation | Verify presence or absence of transaction empirically, not by annotation alone |
| Inner `REQUIRED` marks rollback-only | Outer catches error and completes normally | Transaction does not commit; may throw `UnexpectedRollbackException` |
| Independent `REQUIRES_NEW` | Inner commits, outer rolls back | Inner persists while outer aborts; inspect pool and business invariants |
| Transaction vs. HTTP | Mock provider returning success/timeout after DB write | DB rollback does not undo provider; idempotency/outbox handles state |
| Two concurrent stock deductions | Run two contending transactions on same product | Non-negative stock invariant holds; losing request handled cleanly |

### 12.1. `@Transactional` on Test Methods Can Hide Real Commits

Spring Test can **open a transaction for the test itself and roll it back afterward** when a test class/method is annotated `@Transactional`. While handy for keeping fixtures clean, this can mask commit-time errors or cause `REQUIRED` methods under test to join the test transaction instead of starting real production-like transactions.

To verify true commits and rollbacks, run tests without an enclosing test-managed transaction, or manage boundaries explicitly with `TestTransaction` where suitable. Read final state from a separate transaction/connection after the business call finishes. With deferred constraints, you must reach actual commit to observe violations.

### 12.2. Confirm the Real Transaction Context

In tests, verify calls traverse the Spring proxy and `@Transactional` truly takes effect. Check transaction manager logs at appropriate levels, inspect connection/autocommit state where needed, and verify SQLSTATE handling in deadlock/serialization tests. Confirm connections are released on both return and exception, with no streams/ResultSets left open past transaction end.

## 13. Operations: Keep Transactions Short, Robust, and Observable

The longer a transaction runs, the longer the app holds **pool connections**, row locks, snapshots, and DB resources. In PostgreSQL, long-held old snapshots block tuple cleanup and increase table bloat. Never wrap large file reads, multiple HTTP API calls, or multi-minute reports inside one transaction unless a single snapshot/commit unit is genuinely required.

Monitor at minimum: pool connection acquire time, transaction duration, lock waits, deadlocks, rollback counts, retry counts, SQLSTATEs, commit duration, and `idle in transaction` sessions. `pg_stat_activity` and pool telemetry like HikariCP metrics help identify long transactions. Include safe operation IDs in logs/traces while keeping passwords and sensitive values out of SQL logs.

**Post-commit durability** also relies on DB configuration and infrastructure; `@Transactional` never replaces backups, migrations, connection monitoring, indeterminate-error reconciliation, or DB privilege controls. Transactions enforce consistency boundaries, not invulnerability to every system fault.

## 14. Decision Table for Choosing Spring Transaction Boundaries

| Problem | Suggested Approach | What to Check |
|---|---|---|
| Two or more updates must commit together | `@Transactional` on application service | Shared datasource/transaction manager, rollback rules |
| Need a short transaction block mid-method | `TransactionTemplate` | Exact scope and propagation |
| Read-only report needing a consistent snapshot | Read-only transaction with fitting isolation | DBMS behavior, query duration, lazy resources |
| Concurrent requests contending on stock | Atomic conditional `UPDATE` or locking/optimistic locking | Affected row count, constraints, isolation |
| Checked exception must trigger rollback | Matching `rollbackFor` | Does exception actually cross the interceptor? |
| One step must commit independently | Consider `REQUIRES_NEW` | Business correctness and connection pool usage |
| `40001`/deadlock needs retry | Retry **outside** each fresh transaction | Max attempts, deadline, idempotency |
| DB commit followed by message publish | Transactional outbox | At-least-once delivery, consumer deduplication |
| Payment API call times out | Operation ID, idempotency, reconciliation | Never assume API didn't process on missing response |

## 15. Pre-Production Checklist

1. **What exact unit of work does the transaction wrap?** Which tables and invariants must commit/roll back together?
2. **Is the method genuinely intercepted by Spring?** Any self-invocation, `new`-instantiated objects, `private/final` methods, or cross-thread calls?
3. **Are the transaction manager and datasource aligned?** Do JDBC, JPA, and repositories share one physical transaction where atomicity is required?
4. **Do rollback rules match business exceptions?** Are checked exceptions, caught exceptions, and rollback-only handled explicitly?
5. **Can propagation cause accidental independent commits?** How do `REQUIRES_NEW`, `NESTED`, and outer transactions affect invariants?
6. **Do isolation and timeouts match requirements?** Never rely blindly on defaults when concurrency impacts correctness.
7. **Does the transaction hold connections across network waits or slow work?** Can non-DB work move outside to keep transactions shorter?
8. **What happens if commit errors or loses confirmation?** Are operation IDs, idempotency, and authoritative reconciliation ready before retrying?
9. **If using JPA, are flush and lazy loading handled cleanly?** Never treat `save` as commit or return lazy entities past boundaries.
10. **Have real commits and rollbacks been integration-tested?** Were concurrency, end-of-transaction errors, and independent state reads verified?

**Conclusion:** Spring offers convenient APIs for managing transactions, yet correctness relies on **business boundaries and actual resource configuration**. Use `@Transactional` or `TransactionTemplate` to group DB writes that must commit together, understand rollback/propagation/isolation, keep transactions short, guard concurrency, and never assume external operations roll back alongside the DB. When exceptions or timeouts leave commit outcomes unknown, reconcile before retrying. That foundation enables Java applications to build durable, safe, and operable persistence layers.
