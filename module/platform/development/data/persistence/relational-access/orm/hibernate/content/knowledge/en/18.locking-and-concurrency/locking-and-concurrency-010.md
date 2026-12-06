# Retrying the Entire Business Operation with a New Context When Appropriate

## 1. Why should you not retry only the failed SQL statement?

In Hibernate ORM applications, a business operation often spans multiple related steps inside the same transaction. For instance, placing an order may read stock, check price, create an order, create order lines, and deduct stock:

```java
Product product = session.find(Product.class, productId);

if (product.getStockQuantity() < requestedQuantity) {
    throw new InsufficientStockException();
}

Order order = new Order(customer, product, requestedQuantity);
session.persist(order);

product.decreaseStock(requestedQuantity);
```

Suppose the transaction hits a deadlock or optimistic locking conflict during flush. Merely re-running the final `UPDATE products ...` statement is usually **insufficient**:

- Price and stock may have changed since the initial read.
- The order or other entities may already have been created in the Persistence Context.
- The database transaction may already be marked aborted or rollback-only.
- The Hibernate Session may hold managed entities and queued actions from the prior attempt.
- Re-running just one statement can invalidate earlier business checks.

When the error is a transient concurrency failure and business rules permit retrying, the safe path is typically to **roll back the entire old transaction, close the old Persistence Context, and re-run the entire use case inside a new transaction and context**.

```mermaid
flowchart TD
    A["Receive business command"] --> B["Attempt 1<br/>Transaction + Session A"]
    B --> C["Read data and validate"]
    C --> D["Apply changes"]
    D --> E{"Flush / commit"}
    E -->|"Succeeds"| F["Complete"]
    E -->|"Retryable transient error"| G["Roll back transaction A"]
    G --> H["Close Session A"]
    H --> I["Bounded backoff"]
    I --> J["Attempt 2<br/>New Transaction + Session B"]
    J --> K["Reload current data"]
    K --> L["Re-run full business logic"]
    L --> M{"Commit"}
    M -->|"Succeeds"| F
    M -->|"Still fails"| N["Retry again if budget remains<br/>or return error"]
```

**Retrying the entire operation** does not mean unconditionally looping on every exception. First verify whether the error is transient, the old transaction rolled back, the operation can be re-executed safely, and retry budget remains.

## 2. What does retrying the entire operation mean?

An *attempt* should encompass an atomic business unit:

1. Open an appropriate transaction and Persistence Context.
2. Reload required entities from the database.
3. Validate business conditions against current data.
4. Apply all related mutations.
5. Flush and commit.
6. If it fails, roll back, close the context, and classify the exception.

If the error is classified as retryable, the next attempt must start with a **new transaction and a new Persistence Context**. This ensures Hibernate does not reuse managed instances, dirty-checking snapshots, or transaction state from the failed attempt.

### Not merely repeating the failing method line

Suppose the workflow is:

```text
Read account balance
    ↓
Check sufficient balance
    ↓
Create transfer record
    ↓
Debit source account
    ↓
Credit target account
    ↓
Commit
```

If an optimistic locking failure happens when updating the target account, you must re-run the **entire transfer operation** to re-check source balance, account status, limits, and target data. Never replay only the credit update in a new transaction based on the old validation.

### Why is a new context required?

Hibernate's Persistence Context has a first-level cache and identity map. Loaded entities may still hold stale data; the transaction may already have failed; the action queue may contain unsynchronized changes. After a serious persistence failure, never treat that Session as a clean environment to keep retrying.

Creating a new Session/EntityManager helps:

- Reload entities reflecting state visible to the new transaction.
- Build fresh dirty-checking snapshots.
- Avoid retaining transient/managed entities from the previous attempt.
- Avoid reusing a rollback-only transaction or broken connection.
- Keep each attempt boundary clear for logging, metrics, and reconciliation.

**A new context does not guarantee the absolute latest data in all cases**: transaction isolation, second-level caches, read replicas, and other transactions' commits still apply. Design read sources and caching properly.

## 3. Classifying errors before retrying

Retries help only for errors likely to disappear after a brief delay or reloading data. A deterministic business error will simply fail again.

| Error group | Example | Retry full operation? | Notes |
|---|---|---|---|
| **Deadlock victim** | Database picked transaction as deadlock victim | Usually yes | Roll back whole transaction, retry with backoff |
| **Serialization failure** | High isolation aborts transaction due to concurrent conflict | Usually yes | Must re-run full transaction with fresh snapshot |
| **Optimistic locking conflict** | Entity version no longer matches | Possible, if business allows reconciliation | Reload, re-check conditions, and decide |
| **Lock acquisition timeout** | Could not acquire pessimistic lock within limit | Possible | Verify transaction rolled back and retry budget remains |
| **Transient connection failure before commit** | Connection dropped temporarily, statement unfinished | Possible in some cases | Must confirm transaction rolled back/ended and operation is safe |
| **Query/transaction timeout** | Exceeded time limit | Possible with caution | Distinguish temporary load from inherently slow queries |
| **UNIQUE constraint violation** | Email or request key already exists | Usually no | May be business conflict; re-read to identify idempotent duplicate |
| **FOREIGN KEY / NOT NULL / CHECK violation** | Invalid data or mapping bug | No | Fix data/code/schema; identical retry will not help |
| **Validation/business exception** | Insufficient stock, locked account | No | Return business error |
| **SQL syntax / mapping error** | Bad SQL, missing column | No | Fix code/migration |
| **Authentication/permission error** | DB denied privileges | No | Fix configuration/permissions |

### Retryability is not a fixed property of an exception class name

The same exception class can arise from different causes. For example:

- `JDBCConnectionException` can be a transient network blip or bad connection config.
- `LockAcquisitionException` can be a deadlock or a lock timeout; handling policies may differ.
- `QueryTimeoutException` can be temporary load, a bad query plan, or an overly low timeout.
- `OptimisticLockException` can be a normal edit conflict needing user resolution, not always something to auto-retry.

Combine **exception type, SQLState, vendor error code, transaction status, and use-case context**. Never simply catch `RuntimeException` and loop.

## 4. Concurrency errors that are commonly retryable

### 4.1. Deadlocks

Two transactions lock rows in different orders:

```text
Transaction A                 Transaction B
-------------                 -------------
Lock Account 1                Lock Account 2
Wait for Account 2            Wait for Account 1
       \                         /
        \_____ Deadlock ________/
```

The database detects the wait cycle and typically aborts one transaction as victim. The other can continue.

For the victim transaction:

1. Receive deadlock error.
2. Roll back the failed transaction per database/transaction manager rules.
3. Close the corresponding Persistence Context/Session.
4. Wait a brief interval with jitter.
5. Open a new transaction and re-run the entire operation.

Retrying only the last statement leaves prior locks, decisions, and read data invalid.

### 4.2. Serialization failures

At isolation levels like `SERIALIZABLE`, the database may detect a concurrent execution schedule non-equivalent to any valid serial order and reject one transaction.

For instance, two transactions both read remaining open slots, and each adds one booking. If the database throws a serialization failure, the standard fix is **retrying the whole transaction** with a fresh snapshot, not merely re-running the final INSERT.

In PostgreSQL, SQLState `40001` typically indicates serialization failure, and `40P01` indicates deadlock detected. These codes are PostgreSQL examples; other databases/drivers have their own codes and exception mappings.

### 4.3. Optimistic locking conflicts

Entity has:

```java
@Version
private long version;
```

If another transaction updates the entity first, Hibernate can detect a version mismatch at flush/commit. Retrying can make sense if business rules allow reapplying the intent to fresh data.

Example:

```text
Attempt 1:
  reads stock = 10, version = 4
  request wants 3
  another transaction updated stock = 5, version = 5
  flush 1 -> optimistic lock conflict

Attempt 2 in new context:
  reads stock = 5, version = 5
  re-checks: 3 still available
  deducts 3 -> stock = 2
  commit succeeds
```

If the reload shows only 2 units left, the retry must return an insufficient-stock error. **Never carry over the "enough stock" check from the first attempt.**

## 5. Why must you roll back and close the old Session?

After a serious SQL error, the database transaction may have moved to an aborted state. Hibernate may also have action queues, entity state, and transaction coordination unfit to continue.

Unsafe example:

```java
try {
    session.flush();
} catch (RuntimeException ex) {
    // Do not act as if the transaction is still clean:
    retryLastUpdate(session);
}
```

Risks:

- Transaction may be rollback-only or no longer active.
- Connection may be closed/broken.
- Managed entities still hold values from the old read.
- Unflushed changes or transient entities may linger in memory.
- Retrying one statement skips earlier checks and edits.

### Sequence for ending a failed attempt

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        performBusinessOperation(session, command);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This snippet illustrates a resource-local attempt. When the exception leaves the method, `try-with-resources` closes the Session. The outer retry layer calls this method again so each attempt gets a fresh Session and transaction.

**Do not call `session.clear()` and continue the old transaction as a default fix.** Clear only detaches entities; it does not recover an aborted/rollback-only transaction or broken connection.

## 6. Designing an independent business attempt

A clean pattern separates:

- **Retry coordinator:** decides attempt counts, error classification, backoff, and deadline.
- **Transactional operation:** executes exactly one business attempt in a new transaction.

Hibernate native API example:

```java
public class OrderAttemptService {

    private final SessionFactory sessionFactory;

    public OrderAttemptService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public OrderResult executeOnce(PlaceOrderCommand command) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                OrderResult result = placeOrderInSession(session, command);
                tx.commit();
                return result;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }

    private OrderResult placeOrderInSession(
            Session session,
            PlaceOrderCommand command) {
        Product product = session.find(
            Product.class,
            command.productId()
        );

        if (product == null) {
            throw new ProductNotFoundException();
        }

        if (product.getStockQuantity() < command.quantity()) {
            throw new InsufficientStockException();
        }

        product.decreaseStock(command.quantity());

        Order order = new Order(
            command.requestKey(),
            command.customerId(),
            product,
            command.quantity()
        );
        session.persist(order);

        return new OrderResult(order.getId());
    }
}
```

Command/result classes and entities in the example are assumed properly defined. The key point is that **`executeOnce()` opens a fresh Session and fresh transaction on each invocation**; it never retries internally.

### Coordinator re-invoking all of executeOnce

```java
public OrderResult placeOrderWithRetry(
        PlaceOrderCommand command) {

    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return attemptService.executeOnce(command);
        } catch (RuntimeException ex) {
            if (!isRetryable(ex) || attempt == maxAttempts) {
                throw ex;
            }

            sleepBeforeRetry(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is only the high-level structure. In production code, `isRetryable` must analyze root causes and vendor codes; `sleepBeforeRetry` needs backoff, jitter, deadlines, and interruption handling. Do not call `Thread.sleep()` casually on request threads if the system provides an appropriate scheduler/resilience mechanism.

## 7. Spring example: retrying outside the transaction, creating a new transaction per call

In Spring, the clearest pattern is usually **a retry coordinator bean invoking a transactional worker bean via proxy**.

### 7.1. Worker executing exactly one transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderAttempt {

    private final ProductRepository products;
    private final OrderRepository orders;

    public PlaceOrderAttempt(
            ProductRepository products,
            OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public OrderResult executeOnce(PlaceOrderCommand command) {
        Product product = products.findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);

        if (product.getStockQuantity() < command.quantity()) {
            throw new InsufficientStockException();
        }

        product.decreaseStock(command.quantity());

        Order order = new Order(
            command.requestKey(),
            command.customerId(),
            product,
            command.quantity()
        );
        orders.save(order);

        return new OrderResult(order.getId());
    }
}
```

When invoked through the Spring transaction proxy:

- Spring starts or joins a transaction per propagation rules.
- The transaction-bound EntityManager/Persistence Context is used.
- When the method exits normally, the transaction interceptor flushes/commits.
- If flush/commit fails, the exception may be thrown **after the method body returns**.

### 7.2. Coordinator with no enclosing transaction

```java
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService {

    private final PlaceOrderAttempt attempt;

    public PlaceOrderService(PlaceOrderAttempt attempt) {
        this.attempt = attempt;
    }

    public OrderResult place(PlaceOrderCommand command) {
        int maxAttempts = 3;

        for (int number = 1; number <= maxAttempts; number++) {
            try {
                // Proxy call: each invocation creates a new transaction.
                return attempt.executeOnce(command);
            } catch (RuntimeException ex) {
                if (!RetryPolicy.isRetryable(ex)
                        || number == maxAttempts) {
                    throw ex;
                }
                RetryPolicy.pause(number);
            }
        }

        throw new IllegalStateException("Unreachable");
    }
}
```

Key requirements:

1. `PlaceOrderService.place()` **does not** carry `@Transactional` wrapping the loop.
2. `PlaceOrderAttempt.executeOnce()` is called through the Spring bean proxy, not self-invoked within the same class.
3. The transaction interceptor finishes/rolls back the attempt's transaction before the exception reaches the coordinator.
4. The coordinator retries only after the old attempt has ended.

If the coordinator also has an enclosing `REQUIRED` transaction, worker calls by default join **the same physical transaction**, preventing subsequent attempts from running in fresh transactions.

### Why not place @Retryable and @Transactional carelessly on the same method?

Interceptor/proxy ordering decides whether retries run **inside one long transaction** or each retry opens a fresh transaction. If retry advice sits inside transaction advice, multiple attempts share the same rollback-only transaction.

You can use Spring Retry or Spring Framework resilience/retry facilities, provided you explicitly configure **retries outside transaction boundaries**. Splitting into a coordinator bean and an `executeOnce` bean as shown is easy to reason about.

## 8. Backoff and jitter: do not retry immediately in tight loops

If many requests hit deadlocks/lock timeouts and immediately retry together, they collide again. This can trigger a **retry storm**:

```text
100 requests fail together
    ↓
100 requests retry immediately
    ↓
Database still overloaded/lock-contended
    ↓
Mass failure repeats
    ↓
Load and latency escalate further
```

### Exponential backoff

A common strategy increases wait time with attempt count:

\[
delay_n = \min(cap,\ base \times 2^{n-1})
\]

Example with `base = 100 ms`, `cap = 2 s`:

| Next attempt | Nominal wait interval |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 onward | Max 2,000 ms |

### Jitter

Add randomness so clients do not all retry at the exact same moment. One simple form:

\[
delay = random(0,\ min(cap,\ base \times 2^{attempt-1}))
\]

This is *full jitter*. Other variants exist; pick one consistent with your retry library.

Java example:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {

    private RetryDelay() {}

    public static Duration fullJitter(
            int retryNumber,
            Duration base,
            Duration cap) {

        long baseMillis = base.toMillis();
        long capMillis = cap.toMillis();

        int exponent = Math.min(retryNumber - 1, 20);
        long upper = Math.min(
            capMillis,
            baseMillis * (1L << exponent)
        );

        long millis = ThreadLocalRandom.current()
            .nextLong(upper + 1);

        return Duration.ofMillis(millis);
    }
}
```

The snippet caps the exponent to prevent excessive bit shifting; production code must still validate invalid base/cap values and guard overflows if accepting untrusted inputs.

### Backoff must fit inside the deadline

Suppose a request has 1 second remaining before its deadline, while backoff suggests waiting 2 seconds. Never sleep and start an attempt guaranteed to exceed the deadline. The coordinator should check **remaining time** before each sleep and before starting a new transaction.

Retry counts must also be finite. Never use an infinite loop to "wait for the database to recover."

## 9. Idempotency: retries must not create duplicate effects

A business operation may execute multiple times due to:

- Transaction failure and coordinator retry.
- Client resending a request after a timeout.
- Worker restarting after missing an acknowledgement.
- Connection dropping right at commit so the app does not know whether the DB committed.

If every attempt creates a brand-new order or payment, **duplicate effects** can happen.

### Using a stable request key

Table example:

```sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT uk_orders_request_key UNIQUE (request_key)
);
```

The client sends one idempotency key per purchase intent. **All attempts of the same intent use the exact same key**; never generate a new key on retry.

### Checking and handling duplicates

Inside the transaction:

1. Look up the order by `request_key`.
2. If it already exists and the command matches, return the existing outcome per idempotency policy.
3. If not found, run business checks and create the order.
4. The unique constraint protects when two concurrent requests both check "absent" and both insert.
5. If a unique violation hits due to a racing request, the failed transaction must roll back; a fresh transaction can query by request key to determine the outcome.

**Do not catch any unique error and return success.** A unique violation on SKU or email is a different business error. Only treat as an idempotent duplicate when confirming the exact constraint/key and verifying matching payload/owner.

### Payloads must stay consistent

If a client sends the same request key with different command contents (e.g., quantity 2 initially, quantity 5 later), the application needs a clear rule:

- Reject because the key was already used for another payload.
- Or define the key as representing one specific operation and require a fresh key for a new intent.

You can store a hash of key payload fields alongside the request key to detect invalid key reuse.

## 10. Ambiguous commit outcome: retries must reconcile first

A network drop right at commit creates a special situation:

```text
Application sends COMMIT
       ↓
Database commits successfully
       ↓
Network drops before application receives ACK
       ↓
Application receives timeout/connection exception
```

The application **does not know for sure** whether the transaction committed. Never assume catching the exception and retrying is always safe.

### How to handle it

1. Close/discard the broken connection and Persistence Context.
2. Open a new connection/transaction to reconcile by request key or business key.
3. If the business record already committed, return the existing result.
4. If confirmed not committed, retry per policy.
5. If state remains indeterminate, return an error allowing later reconciliation rather than creating a new operation.

Idempotency keys solve the case where the app does not know if commit succeeded. **Full-operation retry and idempotency reinforce each other**: retry guarantees data is reloaded/rechecked in a clean context; idempotency prevents one intent from producing multiple outcomes.

## 11. External side effects: email, HTTP, payments, and messages

A Hibernate transaction rollback cannot undo:

- Sent emails.
- HTTP requests already delivered to another service.
- Payments already captured by a payment gateway.
- Messages already published to a broker.
- Files written to filesystems or object storage.

Unsafe example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = createAndSaveOrder(command);
    emailClient.sendConfirmation(order);
    // If commit afterward deadlocks/times out, the email was already sent.
}
```

If the transaction retries completely, the email may be sent multiple times even though only one order eventually commits.

### Transactional outbox

A common design:

1. In the same database transaction, persist `Order` and `OutboxEvent`.
2. Commit the transaction.
3. A worker reads committed outbox events.
4. Sends the message/email with a stable event ID.
5. Marks delivered; consumers/providers need idempotency to handle duplicate deliveries.

```mermaid
sequenceDiagram
    participant S as Order service
    participant DB as Database
    participant W as Outbox worker
    participant P as External provider
    S->>DB: INSERT order + outbox event
    S->>DB: COMMIT
    DB-->>S: Success
    W->>DB: Read committed outbox
    W->>P: Send event with stable event ID
    P-->>W: Acknowledgement
    W->>DB: Mark event delivered
```

When the order transaction retries, the rolled-back attempt's outbox row rolls back with the order; only events from committed transactions are dispatched by the worker. Still, workers can resend if acknowledgements drop, so stable event IDs and idempotent handling remain necessary.

### Calling payment APIs

When calling a payment provider, pass provider-supported idempotency keys and model payment states explicitly. Avoid holding database transactions/locks open while waiting on slow HTTP calls whenever possible; design state machines, outboxes, or sagas per business needs.

## 12. Do not generate a new command or different random data on each attempt

Retrying the full use case should preserve the **user's original intent**, while reloading database state.

Example command:

```java
public record PlaceOrderCommand(
    String requestKey,
    Long customerId,
    Long productId,
    int quantity,
    BigDecimal agreedUnitPrice
) {}
```

Fields such as `requestKey`, `quantity`, and contractually agreed price must stay constant across attempts. Meanwhile, stock levels, product status, account limits, and versions must be **reloaded from the database** every time.

### Things to watch out for

- Never generate a new `requestKey` on each retry.
- Never invoke random generators to choose different business outcomes arbitrarily.
- If using current time as business data, decide whether it means client request time or commit-attempt time; pass a fixed timestamp inside the command when appropriate.
- Never reuse entity objects from a prior attempt in a new attempt.
- Never hold a mutable DTO accumulating intermediate results across retries.
- Recompute derived values from fresh data if rules require.

**Keeping the command stable does not mean keeping an old entity snapshot.** The command captures intent; the fresh Persistence Context supplies database state to verify whether that intent remains valid.

## 13. Distinguishing retries from optimistic locking and pessimistic locking

Three complementary concepts:

| Mechanism | Purpose | On conflict |
|---|---|---|
| **Optimistic locking (`@Version`)** | Detects entities modified by other transactions since read | Reports conflict; application decides retry, merge, or user action |
| **Pessimistic locking** | Holds locks preventing certain conflicting edits/deletes during processing | May wait, time out, or deadlock |
| **Full-operation retry** | Re-runs a unit of work after transient failure | Opens new transaction/context and re-runs full use case |

### Optimistic locking does not auto-retry

`@Version` only detects conflicts. If the application wants automatic retries, a coordinator must:

1. Catch the exact optimistic locking exception.
2. Roll back the current transaction.
3. Open a fresh context.
4. Reload entities and re-check business rules.
5. Reapply the intent if still valid.

### Pessimistic locking does not eliminate all failures

`PESSIMISTIC_WRITE` reduces collisions on a single row, yet can still suffer:

- Lock timeouts.
- Deadlocks when locking multiple rows in differing orders.
- Connection/transaction timeouts.
- Constraint violations on other tables.

Retries can still help, provided they are bounded and paired with consistent lock ordering where possible.

## 14. Spring Retry and transaction boundaries

You can use Spring Retry or Spring resilience/retry mechanisms, but **interceptor ordering is critical**.

### Controllable model: outer coordinator, inner transactional worker

```text
Retry coordinator (no @Transactional)
  ├── attempt.executeOnce() -> Transaction A
  │       └── commit/rollback + close context
  ├── backoff
  ├── attempt.executeOnce() -> Transaction B
  │       └── commit/rollback + close context
  └── return result or final error
```

Each proxy call to the worker starts a new transaction because the prior transaction already finished.

### If using `@Retryable`

Example structure:

```java
@Service
public class OrderRetryFacade {

    private final OrderTransactionalWorker worker;

    public OrderRetryFacade(OrderTransactionalWorker worker) {
        this.worker = worker;
    }

    @Retryable(
        retryFor = RetryableDatabaseException.class,
        maxAttempts = 3
    )
    public OrderResult place(PlaceOrderCommand command) {
        return worker.executeOnce(command);
    }
}
```

Worker as a separate bean:

```java
@Service
public class OrderTransactionalWorker {

    @Transactional
    public OrderResult executeOnce(PlaceOrderCommand command) {
        // One full execution of the use case.
        // Transaction interceptor finishes before errors
        // propagate back to RetryFacade through the proxy.
        return doPlaceOrder(command);
    }
}
```

This is an illustrative structure. Verify:

- Spring Retry is configured and the annotation version matches.
- `RetryFacade` is not already inside an outer transaction enclosing the attempts.
- `worker.executeOnce()` passes through the transaction proxy.
- Retry rules cover only classified transient errors.
- Commit-time exceptions from the transaction interceptor return to the retry advice in the right order.

**Do not rely on default AOP ordering to guess fresh transactions.** If retry advice wraps outside transaction advice, each attempt can create its own transaction; if transaction advice wraps outside retry advice, multiple attempts share one transaction. Verify explicit advice ordering and run integration tests.

### Avoid self-invocation

In Spring proxy mode, calling `this.executeOnce()` inside the same object can bypass the transaction proxy. Separate the worker into its own bean or use supported proxy wiring so every attempt genuinely gets a fresh transaction.

## 15. Where in the architecture should retries live?

Retries can sit at multiple layers, yet there should be **one clear owner** for a given error/use case.

| Location | When suitable | Risks |
|---|---|---|
| Repository | Isolated I/O failure with self-contained retryable semantics | Usually lacks enough context to replay full business logic |
| Transactional worker | One atomic attempt | Retrying inside the same transaction/context is wrong |
| Application service/coordinator | Holds full command and can launch new transactions | Must avoid enclosing outer transaction |
| HTTP/controller/client | Retrying idempotent service calls | Can multiply retries across client, gateway, and service |
| Message consumer | Retrying messages with clear delivery semantics | Duplicate processing; needs idempotent consumers and DLQ |

### Avoid retry multiplication

Suppose:

- HTTP client retries 3 times.
- API gateway retries 3 times.
- Service retries 3 times.
- Database driver also retries certain errors.

Downstream executions multiply across layers rather than staying at 3. Systems easily overload during partial outages.

Pick a single **retry owner** per boundary, propagate deadlines/budgets where possible, and cap total executions. Never stack retry policies without calculating combined amplification.

## 16. Retry policies need bounds and deadlines

A minimal policy must specify:

- List of retryable errors.
- Max attempts (clarifying whether it counts the first run or only retries).
- Backoff and jitter.
- Overall request/job deadline.
- Interruption/cancellation behavior.
- Per-attempt metrics and logging.
- Handling ambiguous commit outcomes.
- Idempotency and reconciliation.

Policy example:

```java
public record RetryPolicyConfig(
    int maxAttempts,
    Duration baseDelay,
    Duration maxDelay,
    Duration totalDeadline
) {}
```

Sample configuration:

| Parameter | Illustrative value |
|---|---:|
| Max attempts | 3 |
| Base delay | 100 ms |
| Max delay | 1 s |
| Total deadline | 5 s |
| Retryable errors | Deadlock, serialization failure, selected lock timeouts |
| Non-retryable | Business validation, FK/NOT NULL, mapping, permissions |

Numbers are examples only. Measure database latencies and use-case latency requirements to tune values.

### Interruption must be respected

If the coordinator is sleeping during backoff and the thread gets interrupted, never swallow the signal and keep retrying:

```java
try {
    Thread.sleep(delayMillis);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new RetryCancelledException(ex);
}
```

In reactive or scheduled applications, use native delay/cancellation mechanisms instead of blocking threads.

## 17. When should you NOT retry?

### Business errors

E.g., `InsufficientStockException`, `AccountClosedException`, `OrderAlreadyCancelledException`. If state hasn't changed, retrying the same command produces the same failure. To retry after a business event, require a new trigger or command.

### Constraint violations from invalid data

FK, NOT NULL, CHECK, or UNIQUE usually signal violated invariants. Do not unconditionally retry the same payload. Unique errors from races/idempotency must **reload and inspect the exact constraint**, never treating every duplicate as success.

### SQL syntax, mapping, or schema mismatches

Code/schema bugs fail identically on every attempt. Retrying merely wastes resources and hides root causes.

### Permission or authentication failures

Bad database privileges will not heal after a short backoff. Surface operational errors and fix configuration.

### Ambiguous commit-outcome errors

Never retry non-idempotent creation commands without reconciling first. Connection exceptions at commit can happen after the database already committed.

### Caller canceled the request

Once cancellation or the deadline expires, never start another attempt just because retry counts remain. Cancellations should propagate across coordinator and worker per contract.

## 18. Reloading data and reapplying business rules

A proper retry must **recompute decisions that depend on database state**.

Order placement example:

```java
@Transactional
public OrderResult executeOnce(PlaceOrderCommand command) {
    Product product = productRepository.findById(command.productId())
        .orElseThrow(ProductNotFoundException::new);

    Customer customer = customerRepository.findById(command.customerId())
        .orElseThrow(CustomerNotFoundException::new);

    if (!customer.isActive()) {
        throw new CustomerInactiveException();
    }

    if (product.getStockQuantity() < command.quantity()) {
        throw new InsufficientStockException();
    }

    BigDecimal currentPrice = product.getPrice();
    BigDecimal total = currentPrice.multiply(
        BigDecimal.valueOf(command.quantity())
    );

    product.decreaseStock(command.quantity());
    Order order = Order.create(
        command.requestKey(),
        customer,
        product,
        command.quantity(),
        currentPrice,
        total
    );
    orderRepository.save(order);

    return new OrderResult(order.getId(), total);
}
```

On each `executeOnce` call:

- Customer is reloaded and active status re-checked.
- Product is reloaded and stock re-checked.
- Current price is re-read per pricing rules.
- Order total is recomputed from valid attempt data.
- Version is checked at flush/commit.

If sales contracts require honoring a **quoted price** rather than live catalog price, the locked price must be passed in the command/valid quotation and checked for expiry; never silently alter quoted prices because of a retry.

## 19. Concurrency and fairness during retries

Retrying many times does not guarantee a request eventually wins. Under high contention, one request may conflict repeatedly.

Factors to consider:

- **Hot rows:** many transactions updating the same product/account.
- **Lock order:** use cases acquiring locks in consistent order.
- **Transaction duration:** longer lock hold times raise deadlock likelihood.
- **Batch size:** a transaction updating too many rows extends lock hold time.
- **Retry fairness:** backoff/jitter spreads attempts out, yet does not guarantee strict fairness.
- **Admission control:** limit concurrent operations when the database is overloaded.

If a row suffers constant contention, raising retry limits only worsens load. Consider:

- Queueing commands by key (e.g., product ID).
- Serializing updates per aggregate.
- Using conditional atomic SQL updates.
- Reservation/queueing models instead of contending on one row.
- Separating read models and write models if the workload suits it.

### Does atomic conditional update replace full use-case retries?

Simple mutations can run as atomic statements:

```sql
UPDATE products
SET stock_quantity = stock_quantity - :quantity
WHERE id = :product_id
  AND stock_quantity >= :quantity;
```

If affected rows equal 1, stock deduction was checked atomically in the database. If 0, the product is missing or stock is insufficient (requires follow-up query/classification).

This works well for a **local invariant**, yet if the use case also creates orders, payments, outbox rows, and validates customers, the entire transaction still must remain consistent. Atomic updates do not automatically bundle unrelated steps into a complete workflow.

## 20. Observing retries via logs and metrics

Retries must never happen silently. Record:

| Log/metric field | Purpose |
|---|---|
| `operationName` | Use case being retried |
| `requestKey` / correlation ID | Correlates attempts for the same intent |
| `attemptNumber` / `maxAttempts` | Tracks how many times attempted |
| `exceptionClass` | Error category |
| `SQLState` / vendor code | Database error classification |
| `transactionDuration` | Duration of each attempt's transaction |
| `backoffDuration` | Wait time before next attempt |
| `outcome` | success, retry, exhausted, rejected, unknown commit |
| `deadlineRemaining` | Remaining time budget |

### Never log sensitive data

Do not log full payloads, payment details, passwords, or PII in retry logs. Log request keys/correlation IDs and approved safe fields.

### Useful metrics

- Total operations.
- First-attempt success rate.
- Average retries per operation.
- Retry recovery rate.
- Retry exhausted counts.
- Deadlock/serialization/optimistic conflicts by type.
- Total p95/p99 latency including backoff.
- Requests aborted due to deadlines/cancellation.

If retry success rates rise alongside response times and DB load, the retry policy may be masking a contention bottleneck rather than genuinely improving reliability.

## 21. Testing retries properly

Testing only `RetryPolicy.isRetryable(...)` is insufficient. Verify that each attempt uses a separate transaction and context, and that later attempts reload database state.

### Scenario-based tests

1. First attempt hits a simulated deadlock/optimistic conflict.
2. First transaction rolls back.
3. First Session/EntityManager closes.
4. Second attempt opens a fresh context.
5. Second attempt reloads data and re-checks business rules.
6. Exactly one business outcome commits.

### Spring testing tips

- Mock or spy on `OrderTransactionalWorker` to confirm exact invocation counts.
- Use integration tests with a real database to prove transaction boundaries, because mocks do not verify commit-time exceptions get retried properly.
- Check `TransactionSynchronizationManager.isActualTransactionActive()` at key points to verify the coordinator does not hold an outer transaction.
- Record transaction IDs/connection identities in tests or inspect SQL logs.
- Use barriers/latches to stage controlled optimistic locking races; avoid random sleep-based tests.
- Confirm external side effects fire only once per outbox/idempotency rules.

### Testing non-retryable cases

- Insufficient stock.
- FK/NOT NULL/validation errors.
- Permission/configuration errors.
- Reusing a request key with a different payload.
- Expired retry deadline.
- Thread interruption/cancellation.
- Ambiguous commit outcomes requiring reconciliation.

### Avoid relying solely on H2 for concurrency conclusions

Deadlocks, SQLSTATEs, isolation, lock timeouts, deferrable constraints, and JDBC driver behaviors differ from production databases. For workflows relying on PostgreSQL/MySQL/Oracle behavior, run integration tests against the matching DBMS or compatible environment.

## 22. Common retry implementation mistakes

### Mistake 1: Retrying inside the same transaction

```java
@Transactional
public void placeWithRetry(Command command) {
    for (int i = 0; i < 3; i++) {
        try {
            executeBusinessSteps(command);
            return;
        } catch (RuntimeException ex) {
            // Transaction may already be rollback-only/aborted.
        }
    }
}
```

This is dangerous: iterations share the same transaction and Persistence Context. Once damaged, later iterations are not clean attempts.

### Mistake 2: Catching all RuntimeExceptions

```java
catch (RuntimeException ex) {
    retry();
}
```

This retries validation, null pointers, mappings, permissions, and business errors. Always classify root causes.

### Mistake 3: Retrying only the last statement

Fails to re-run business checks and data reads; easily mixes stale decisions with fresh DB state.

### Mistake 4: Reusing entities from a failed attempt

Old entities can be detached, stale, or carry rolled-back IDs/state. New attempts must load entities in a fresh context; reuse only immutable commands and stable business keys.

### Mistake 5: Infinite retries or zero backoff

Causes retry storms and stalls requests. Enforce max attempts, deadlines, exponential backoff, and jitter.

### Mistake 6: Duplicating retries across layers

Client, gateway, service, and repository all retrying multiplies attempts. Assign one retry owner and overall budget.

### Mistake 7: Lacking idempotency

Requests can produce duplicate orders/payments/messages when commit succeeded yet acknowledgement dropped. Use stable request keys and reconciliation.

### Mistake 8: Triggering side effects inside transactions

Emails/payments/messages can succeed even if the database rolls back. Use an outbox or suitable workflow.

### Mistake 9: Ignoring commit-time exceptions

The method body returns normally while the transaction interceptor fails at flush/commit. Retries must wrap **the entire call through the transactional proxy**, not just pre-commit code.

### Mistake 10: Assuming a new context always sees the latest data

Isolation, replica lag, and L2 caches can still serve stale data. Verify read sources, transactions, and cache configuration.

## 23. More complete implementation pattern: policy + attempt + idempotency

A clean architecture:

```text
Controller / Message consumer
          │
          ▼
Application Retry Coordinator
  - deadline
  - attempt budget
  - error classification
  - backoff + jitter
          │
          ├── Attempt 1
          │     └── Transactional worker
          │           ├── New transaction
          │           ├── New Persistence Context
          │           ├── Reload entities
          │           ├── Revalidate business rules
          │           ├── Apply changes
          │           └── Commit / rollback
          │
          ├── Attempt 2 (if retryable)
          │     └── New transactional worker
          │
          ▼
Idempotent result / final exception
```

### Pseudocode

```java
public OrderResult execute(
        PlaceOrderCommand command,
        Instant deadline) {

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (Instant.now().isAfter(deadline)) {
            throw new OperationDeadlineExceededException();
        }

        try {
            // Proxy calls transactional method:
            // attempt's transaction/context ends before returning.
            return transactionalWorker.executeOnce(command);
        } catch (RuntimeException ex) {
            if (!classifier.isRetryable(ex)) {
                throw ex;
            }

            if (attempt == maxAttempts) {
                throw new RetryExhaustedException(ex);
            }

            Duration delay = backoff.delayFor(attempt);
            if (Instant.now().plus(delay).isAfter(deadline)) {
                throw new OperationDeadlineExceededException(ex);
            }

            sleeper.sleep(delay);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is structural pseudocode, not a complete retry library. Production needs interruption handling, monotonic clocks/deadlines, rollback handling, ambiguous-commit handling, logging, metrics, and database-specific exception mapping.

## 24. Checklist for deciding whether to retry

Before retrying an error, confirm:

1. **Is the error transient?** Deadlocks/serialization usually are; validation/permission/schema errors are not.
2. **Has the old transaction finished?** Did rollback complete or is the transaction manager still holding rollback-only state?
3. **Has the old Persistence Context been discarded?** Never reuse a failed Session.
4. **Does the new attempt reload necessary state?** Never use stale entities or prior check results.
5. **Is the entire use case re-run?** All related validations and mutations must execute again.
6. **Is the command stable and idempotent?** Same intent must share the same request key.
7. **Are there external side effects?** Emails/payments/messages need outbox or idempotency.
8. **Are deadline and retry budget still intact?** Never retry past request expiration.
9. **Are other layers retrying?** Avoid multiplying attempts.
10. **Is commit outcome certain?** If connection drops at commit, reconcile before recreating.

If these questions cannot be answered clearly, automatic retries can make things worse.

## 25. Practice exercise: money transfer with optimistic locking

Suppose two accounts exist:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0),
    version BIGINT NOT NULL
);

CREATE TABLE transfers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL REFERENCES accounts(id),
    to_account_id BIGINT NOT NULL REFERENCES accounts(id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0)
);
```

Command:

```java
public record TransferCommand(
    String requestKey,
    long fromAccountId,
    long toAccountId,
    BigDecimal amount
) {}
```

Each attempt must:

1. Check if `request_key` already has a transfer.
2. Reload both accounts inside a fresh transaction.
3. Verify both accounts are valid and balance suffices.
4. Debit source account and credit target account.
5. Persist transfer with the same `request_key`.
6. Commit.

On optimistic lock conflict, roll back the entire attempt and retry with a fresh context. If the fresh attempt finds insufficient balance, return a business error.

### Self-check questions

1. Why not retry only the target account's UPDATE?
2. Why must `requestKey` stay unchanged across attempts?
3. If commit succeeds yet the connection drops before ACK, what must happen before retrying?
4. Why must a fresh attempt reload both accounts?
5. If the first attempt sent an email and then the transaction rolled back, what impact can a retry have?
6. When should you return an optimistic conflict error instead of auto-retrying?

Hints: (1) must preserve balance consistency across both accounts and re-check source; (2) for idempotency; (3) reconcile by `requestKey`; (4) versions/balances may have changed; (5) duplicate email or confirming an unpersisted transaction; (6) when user resolution is needed or retry budget/deadline expired.

## 26. Practice exercise: deadlocks and full-transaction retries

Create `accounts` tables and a transfer use case. Design two test threads:

- Thread A updates account 1 then account 2.
- Thread B updates account 2 then account 1.

Use barriers/latches for controlled overlap. Observe the database detecting the deadlock and aborting one transaction as victim.

Next:

1. Add a retry coordinator catching only the exact deadlock error via SQLState/vendor code.
2. Open a fresh transaction/Session per attempt.
3. Add bounded backoff+jitter.
4. Measure total attempts, latency, and deadlock rates.
5. Standardize lock ordering by account ID to reduce deadlocks.
6. Verify transfer idempotency to ensure funds are never transferred twice.

**Avoid `Thread.sleep()` for test synchronization wherever latches/barriers work; timing-based tests flake easily.**

## 27. Principles to remember

1. **Retrying the full operation means re-running an atomic unit of work**, covering reads, business validation, entity mutations, and commit.
2. **Each attempt must have a fresh transaction and Persistence Context.** Roll back the old transaction and close the old Session before trying again.
3. **Never retry inside a rollback-only/aborted transaction.** Clearing the Persistence Context does not heal a broken transaction.
4. **Retry only classified transient errors.** Deadlocks, serialization failures, and selected optimistic/lock conflicts may qualify; validation, constraint, and mapping errors do not.
5. **Fresh attempts must reload data and re-run business rules.** Never keep managed entities, snapshots, or DB-dependent decisions from prior attempts.
6. **Place retries outside transaction boundaries.** In Spring, transactional workers must be called through proxies; avoid self-invocation and outer transactions wrapping the retry loop.
7. **Bound retries with max attempts, deadlines, backoff, and jitter.** Prevent retry storms and cross-layer retry amplification.
8. **Idempotency is mandatory for replayable operations.** Use stable request/business keys and reconcile when commit outcomes are uncertain.
9. **Design external side effects separately.** Outboxes, idempotent consumers/providers, or sagas safely handle email, payments, and messages.
10. **Measure and test against the real database.** SQLSTATEs, lock behavior, isolation, transaction managers, and drivers vary across environments.

When a Hibernate transaction hits a concurrency failure, think in sequence: **classify whether the error is retryable → end the old transaction → discard the old Persistence Context → open a fresh transaction/context → reload data → re-run all business rules → commit with guaranteed idempotency**. That is the foundation for making retries boost reliability without turning transient errors into duplicate or invalid business data.

### Official references

- [Hibernate ORM User Guide — Transactions and concurrency](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#transactions)
- [Hibernate ORM User Guide — Optimistic locking](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#locking-optimistic)
- [Hibernate ORM User Guide — Pessimistic locking](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#locking-pessimistic)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM Javadocs — Session](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Session.html)
- [Spring Framework Reference — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework Reference — Transaction propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Spring Retry](https://github.com/spring-projects/spring-retry)
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
