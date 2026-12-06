# Placing Transaction Boundaries at Business Operations

A request from a Java application may need to execute several SQL statements: check inventory, reserve stock, create an order, and record an event to be published. If only one step succeeds and a later step fails, the database can end up in a state inconsistent with what the user requested. The **transaction boundary** decides which changes must **commit together or roll back together**, while also determining how long connections, locks, and data snapshots are held.

A commonly sound design places the transaction around **one business operation requiring atomicity** (*business use case / unit of work*). This boundary is typically coordinated in the **application service**, rather than having each repository commit on its own, or holding a single transaction across the entire HTTP request lifecycle including network calls and slow processing.

This lesson belongs to the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The topic connects Java persistence design with durable data, transactions, isolation, concurrency control, error handling, schema updates, and system operations. The objective is knowing **where to place transactions, what to include, and what to exclude**, grounded in business invariants and DBMS execution capabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify a business operation requiring atomicity and the changes that must belong to the same transaction.
2. Distinguish transactions from HTTP requests, Java methods, repository calls, and JDBC connections.
3. Place transaction boundaries at the application service layer and organize repositories to participate in the transaction.
4. Use JDBC or Spring `@Transactional` to manage commits, rollbacks, and exceptions properly.
5. Distinguish pure database work from side effects such as sending emails, calling payment APIs, or publishing messages.
6. Recognize limits of local transactions when operations span multiple databases or services.
7. Choose solutions for concurrency, retries, idempotency, and uncertain commit outcomes.
8. Test success paths, rollbacks, contention, and failures at the transaction boundary.

## 2. Starting from Business Invariants

A **business invariant** is a condition that must always hold true whenever the system has committed a completed change. For example:

- Available stock quantity in inventory must not become negative.
- A purchase command with a unique business identifier must not create two confirmed orders.
- An internal funds transfer must record both the debit and the credit, or record neither.
- Once an order has been successfully created, the event to publish must have a durable record for later delivery, if the system promises reliable event emission.

Suppose the **place order** business flow requires:

~~~text
1. Validate that the request is well-formed.
2. Decrease inventory quantity.
3. Insert the order.
4. Insert an event into the outbox table.
5. Publish the event to the shipping system.
6. Return a response to the user.
~~~

Steps 2–4 mutate **the same database** and must stay synchronized: if inventory was decremented, a matching order and an event-to-publish record must exist. This is a candidate for a **local transaction**.

Step 5 communicates with another system: network publishing does not automatically roll back when the DB transaction rolls back. This step must be handled with a separate mechanism, such as a **transactional outbox** after commit.

### 2.1. Which Question Does Atomicity Answer?

A DBMS transaction provides **atomicity**: changes within the transaction commit together or roll back together, across the resources genuinely participating in that transaction.

It **does not automatically guarantee**:

- Race conditions will be prevented if an inappropriate isolation level is used.
- An HTTP request will be processed only once.
- An already-sent email will be recalled if the DB transaction fails.
- Two independent databases will automatically commit/roll back together.
- The application always knows for sure whether the transaction committed if the network drops.

Therefore, defining transaction scope must go hand in hand with **isolation**, idempotency, external systems, and connection failures.

### 2.2. Boundary Diagram by Use Case

~~~mermaid
flowchart TD
    A["HTTP request: place order"] --> B["Validate input and authenticate"]
    B --> C["Application service: begin transaction"]
    C --> D["Reserve inventory"]
    D --> E["Insert order"]
    E --> F["Insert outbox event"]
    F --> G{"All steps valid?"}
    G -->|"Yes"| H["COMMIT"]
    G -->|"No / error"| I["ROLLBACK"]
    H --> J["Return committed result"]
    H --> K["Outbox relay sends message after commit"]
~~~

The transaction boundary lies between `BEGIN` and `COMMIT/ROLLBACK`; the post-commit message-sending relay is **a separate piece of work**. Do not interpret the diagram as meaning all steps always execute sequentially on a single thread; exact execution depends on architecture.

## 3. Why Per-Repository Boundaries Can Be Wrong

A repository typically represents access to one kind of data: `InventoryRepository`, `OrderRepository`, `OutboxRepository`. If **each repository method starts and commits its own transaction**, a multi-step business operation is no longer atomic.

Example of a flawed design:

~~~text
OrderService.placeOrder()
  -> inventoryRepository.decrease()    [BEGIN, UPDATE, COMMIT]
  -> orderRepository.insert()           [BEGIN, INSERT, ERROR, ROLLBACK]
  -> outboxRepository.append()          [never runs]
~~~

Result: inventory was decremented, yet no order exists. Both SQL statements had their own transactions, but **the business invariant spanning both statements** was broken.

In a multi-step business operation, repositories should **participate in the transaction coordinated by the application service/transaction manager**. Repositories remain responsible for building queries and mapping data; the coordination layer owns deciding when the whole operation has succeeded.

That does not mean every repository method is forbidden from having a transaction: an independent operation that is atomic in a single SQL statement can use the DBMS's automatic transaction. The issue is the **unit of atomicity that must be guaranteed**, not the class name.

## 4. Why a Transaction Should Not Span the Entire HTTP Request Either

At the other extreme, opening a transaction immediately upon receiving a request and committing only when writing the HTTP response can hold connections, locks, and snapshots far longer than necessary.

~~~text
HTTP request
  BEGIN
    Read configuration
    Call HTTP to verify recipient info        <-- network wait
    Generate PDF content                      <-- CPU
    UPDATE database                           <-- begins holding write lock
    Send confirmation email                   <-- non-DB side effect
  COMMIT
HTTP response
~~~

If the email is sent and then `COMMIT` fails, the recipient receives a confirmation notice even though the DB never recorded the corresponding result. If the transaction holds locks while waiting on HTTP, other requests can block and the connection pool can be exhausted.

A better design is typically:

~~~text
Request
  -> authenticate and normalize input
  -> prepare precomputable data
  -> BEGIN
       reads/writes requiring consistency
       verify invariants inside transaction
       write outbox record if needed
     COMMIT or ROLLBACK
  -> return result / schedule post-commit work
~~~

**Transactions should be wide enough to encompass invariants, and short enough to avoid holding resources unnecessarily.** This is a boundary optimization principle, not a rule that there must always be one transaction per request. A single request might run multiple use cases or an independent read; a background job might also need transactions without an HTTP request.

## 5. Designing an Order-Placement Use Case on a Single Database

The following example uses PostgreSQL to illustrate business boundaries. Table names are for practice only; real systems also require appropriate models for pricing, payments, shipping, and authorization.

### 5.1. Schema for Atomic Rules

~~~sql
CREATE TABLE inventory (
    sku       TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE purchase_orders (
    id         UUID PRIMARY KEY,
    command_id UUID NOT NULL UNIQUE,
    sku        TEXT NOT NULL REFERENCES inventory(sku),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    status     TEXT NOT NULL
);

CREATE TABLE outbox_events (
    id           UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type   TEXT NOT NULL,
    payload      JSONB NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

- `inventory.available >= 0` is protected by a DB `CHECK` constraint, not just Java validation.
- `purchase_orders.command_id UNIQUE` creates a deduplication point for a business command.
- `outbox_events` records the intent to publish an event within the same transaction as the order.
- These constraints do not solve all operational concerns on their own; for instance, the outbox publisher worker must handle duplicate delivery, failures, and retries.

### 5.2. SQL Statements That Must Share One Transaction

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 2
WHERE sku = 'SKU-001'
  AND available >= 2;

-- Application verifies affected rows = 1.
-- If 0: insufficient stock or missing SKU -> rollback.

INSERT INTO purchase_orders (
    id, command_id, sku, quantity, status
) VALUES (
    '00000000-0000-4000-8000-000000000101',
    '00000000-0000-4000-8000-000000000201',
    'SKU-001', 2, 'CREATED'
);

INSERT INTO outbox_events (
    id, aggregate_id, event_type, payload
) VALUES (
    '00000000-0000-4000-8000-000000000301',
    '00000000-0000-4000-8000-000000000101',
    'OrderCreated',
    '{"orderId":"00000000-0000-4000-8000-000000000101"}'::jsonb
);

COMMIT;
~~~

This runs sequentially for illustration; the fixed UUIDs are for test databases only. In a real service, if `UPDATE` affects 0 rows, the service must **stop and roll back** rather than proceeding to insert the order. If the second `INSERT` fails due to a constraint, the entire transaction must roll back, including the inventory decrement.

`UPDATE ... WHERE available >= ?` is a **conditional write**. On appropriate transactional engines, it avoids the pattern of the application reading stock and blindly writing based on stale data. Still, it must be paired with concurrency error handling and real testing on your target DBMS.

### 5.3. Placing the Transaction in the Application Service with Spring

An illustrative design:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(
            InventoryRepository inventory,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        validate(command);

        var existing = orders.findByCommandId(command.commandId());
        if (existing.isPresent()) {
            ensureSameRequest(existing.get(), command);
            return existing.get().id();
        }

        int changed = inventory.reserve(
            command.sku(), command.quantity());
        if (changed != 1) {
            throw new InsufficientStockException(command.sku());
        }

        UUID orderId = UUID.randomUUID();
        orders.insert(
            orderId, command.commandId(),
            command.sku(), command.quantity(), "CREATED"
        );
        outbox.insertOrderCreated(UUID.randomUUID(), orderId);

        return orderId; // Spring commits when the interceptor finishes normally.
    }

    // validate / ensureSameRequest represent business validation logic.
    // PlaceOrderCommand, repositories, and exceptions are illustrative
    // components that must be implemented properly in a real project.
}
~~~

This example is written at the **application service skeleton** level, so the interfaces, domain types, and validation methods must be defined in the project. The core point lies in the boundary: `inventory`, `orders`, and `outbox` must share **one transaction manager and the same transactional database/data source**. With Spring, `@Transactional` only works as intended when the method is called through transaction interception and configured properly.

If one of the repositories opens an independent connection and commits separately, the annotation on the service **cannot fix** the split transaction on its own. You must verify how repositories acquire connections and how the transaction manager manages resources.

### 5.4. Handling Duplicate Requests and Concurrency

The `findByCommandId` check above looks up results for an already-processed command. It is **not enough by itself to prevent a race**:

~~~text
T1: findByCommandId -> not found
T2: findByCommandId -> not found
T1: attempts INSERT command_id X
T2: attempts INSERT command_id X
~~~

The `UNIQUE(command_id)` constraint in the database must serve as the final line of defense. The losing transaction can receive a unique-key violation and must roll back. Afterward, a **new transaction** can read the result tied to that command ID and verify the request payload matches before returning the stored result. Do not treat every unique violation as a signal to "return success": the error might originate from another constraint.

This is why **transactions and idempotency are complementary mechanisms**: transactions protect changes within a single attempt; idempotency handles multiple deliveries of the same business intent.

## 6. JDBC: Manually Managing One Transaction Across Multiple Repositories

Without a framework transaction manager, the service layer can borrow a connection from `DataSource`, disable auto-commit, execute the business steps over the **same connection**, and then commit/roll back.

### 6.1. Example Transferring Balance Between Two Accounts

~~~sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance NUMERIC(16, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, balance)
VALUES (101, 500.00), (102, 250.00);
~~~

Illustrative Java code:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null
                || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            Throwable primaryFailure = null;
            try {
                connection.setAutoCommit(false);

                int debited = debit(connection, fromId, amount);
                if (debited != 1) {
                    throw new IllegalStateException(
                        "Source account absent or insufficient balance");
                }

                int credited = credit(connection, toId, amount);
                if (credited != 1) {
                    throw new IllegalStateException(
                        "Destination account absent");
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                try {
                    connection.setAutoCommit(originalAutoCommit);
                } catch (SQLException resetFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(resetFailure);
                    } else {
                        throw resetFailure;
                    }
                }
            }
        }
    }

    private static int debit(
            Connection connection, long id, BigDecimal amount)
            throws SQLException {
        try (PreparedStatement sql = connection.prepareStatement(
                "UPDATE accounts "
              + "SET balance = balance - ? "
              + "WHERE id = ? AND balance >= ?")) {
            sql.setBigDecimal(1, amount);
            sql.setLong(2, id);
            sql.setBigDecimal(3, amount);
            return sql.executeUpdate();
        }
    }

    private static int credit(
            Connection connection, long id, BigDecimal amount)
            throws SQLException {
        try (PreparedStatement sql = connection.prepareStatement(
                "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
            sql.setBigDecimal(1, amount);
            sql.setLong(2, id);
            return sql.executeUpdate();
        }
    }
}
~~~

This snippet only demonstrates a local JDBC transaction. A real monetary system also requires unique transfer command IDs, ledgers/auditing, idempotency mechanisms, authorization, rounding rules, contention handling, and outcome verification upon connection loss.

Key points:

- Both `UPDATE` statements use the **exact same connection object** borrowed by the service.
- If the second step fails, the service rolls back the earlier debit as well.
- `try-with-resources` closes the JDBC lease at the end; with a pool, `close()` normally returns the connection to the pool.
- Rollback exceptions are preserved via `suppressed` so they do not mask the original failure.
- Resetting `autoCommit` can fail and cause the caller to see an error after `commit()` already succeeded; distinguish cleanup failures from actual transaction outcomes and avoid blind retries.
- `commit()` does not by itself resolve connection loss after the server receives the commit but before the client receives the response.

**Limitations of the example:** it does not guarantee deadlock prevention, balance checks do not replace all concurrency controls, and exceptions/messages are not yet mapped to business API errors. In larger projects, use a reliable transaction manager to avoid duplicating transaction boilerplate across services.

### 6.2. Why Not Pass Connections Arbitrarily Everywhere?

You can pass `Connection` to internal repository functions within a transaction scope, but avoid letting domain models or controllers depend directly on JDBC. A transaction-coordination/repository abstraction keeps business code decoupled from storage technology.

Never store a connection in a singleton field shared across requests: transactions and session states would bleed together. Every unit of work must have a clear resource borrow/release lifecycle.

## 7. Spring `@Transactional`: Behaviors You Need to Understand

### 7.1. Commit and Rollback Depend on More Than Just the Annotation

Under common Spring transaction configurations:

- A `@Transactional` method invoked through an interceptor joins or starts a transaction according to propagation.
- If the method completes normally, the transaction manager attempts to commit at the boundary end.
- If an **unchecked exception** (such as `RuntimeException` or `Error`) is thrown, Spring defaults to marking rollback.
- For **checked exceptions**, the common default does not roll back unless configured, though `rollbackFor` or other rules can be specified.
- Rollback only reverses operations on resources genuinely participating in the transaction; sent HTTP calls, written files, or published external messages are not automatically undone.

Example:

~~~java
@Transactional(rollbackFor = BusinessValidationException.class)
public void executeBusinessOperation() throws BusinessValidationException {
    // BusinessValidationException is a checked exception
    // on which the use case wants to roll back when thrown.
}
~~~

Do not rely on checked/unchecked assumptions without checking the transaction policy of your framework version and project.

### 7.2. Swallowing Errors Inside a Transaction Can Cause Wrong Commits

~~~java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    inventory.reserve(command.sku(), command.quantity());

    try {
        orders.insert(command);
    } catch (DataAccessException error) {
        log.warn("Could not insert order", error);
        // Wrong if the method continues and is treated as successful.
    }
}
~~~

If an exception is caught and neither rethrown nor marked for rollback appropriately, the transaction manager may attempt to commit the remaining changes (or the DBMS may already have placed the transaction in an aborted state). Whether it fails or partially commits depends on DB state, yet **you cannot rely on the annotation to rescue a flow that hid an error**.

When a business operation cannot complete, express failure explicitly so the transaction manager rolls back. If a step is purely *best effort*, separate its semantics and handling boundary clearly.

### 7.3. Self-Invocation and Proxy Calls

Under common proxy/AOP mode in Spring, annotations apply when calls go through the proxy. One method in a bean directly calling another `@Transactional` method on the same instance may **not be intercepted as expected**:

~~~java
@Service
public class ExampleService {
    public void outer() {
        inner(); // Internal call typically bypasses the proxy.
    }

    @Transactional
    public void inner() {
        // Does not automatically get a new transaction from this annotation.
    }
}
~~~

Organize entry points so container-managed callers cross the proper boundary, split the use case into another service, or use explicit transaction APIs if needed. Exact behavior depends on proxy configuration, AspectJ, and the framework; verify in practice.

### 7.4. Propagation: REQUIRED, REQUIRES_NEW, NESTED

A use case may call another service that carries its own transaction annotation. Propagation defines how those calls relate to an existing transaction:

| Propagation (Spring) | Core Idea | Consequences to Consider |
|---|---|---|
| `REQUIRED` | Join current transaction; create a new one if none exists | Steps typically commit/roll back together |
| `REQUIRES_NEW` | Suspend current transaction and open an independent transaction | Inner transaction can commit even if outer rolls back |
| `NESTED` | Use nested transaction via savepoint when transaction manager/resource supports it | Can roll back to savepoint, but not equivalent to an independent transaction |
| `SUPPORTS` | Join if a transaction exists; run non-transactionally otherwise | Does not guarantee atomicity if caller has no open transaction |
| `MANDATORY` | Require an active existing transaction | Helps catch calls violating boundaries |

Example risk:

~~~text
placeOrder()           [REQUIRED, transaction T1]
  reserveInventory()   [joins T1]
  auditService.log()   [REQUIRES_NEW, transaction T2: COMMIT]
  insertOrder()        [T1 fails -> ROLLBACK]
~~~

Result: T2's audit entry persists even though T1's order rolled back. Sometimes this is intentional (independent best-effort logging), but for **an outbox that must describe committed state**, splitting into an independent transaction is usually wrong.

`REQUIRES_NEW` can also require a second connection while the outer transaction still holds one; if many threads do this concurrently, the pool can exhaust. `NESTED` and savepoints depend on the transaction manager/driver and are not guaranteed across every backend.

Another scenario: transactions join together, one step marks `rollback-only`, and the caller catches the exception and tries to commit—resulting in an error like `UnexpectedRollbackException`. Investigate why the shared transaction was marked rollback-only rather than silently ignoring it.

## 8. Isolation and Atomicity Are Different Problems

Placing transaction boundaries properly protects **atomicity**, yet does not automatically eliminate race conditions. Consider decrementing stock:

~~~text
T1: SELECT available -> 1
T2: SELECT available -> 1
T1: UPDATE available = 0; COMMIT
T2: UPDATE available = 0; COMMIT
~~~

If both flows record a successful order, two products may have been sold from a single unit of inventory even though the column never went negative. Both transactions completed atomically, yet **the invariant matching accepted orders against remaining stock was violated**.

A generally more effective approach places the condition directly into the write SQL:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

In the snippet above, `:quantity` and `:sku` are named-parameter notation typical of data access libraries; in raw JDBC `PreparedStatement`, convert them to `?` and bind values by position. This is not syntax directly usable in `psql`.

Proceed with creating the order only if `affected rows = 1`. This implements a conditional write; test it against your actual DBMS, isolation level, and workload.

Other options include:

- **Optimistic locking:** add a `version` column and update only if the version still matches.
- **Pessimistic locking:** select and lock target rows using `SELECT ... FOR UPDATE` or an equivalent mechanism.
- **Database constraints:** unique, foreign key, and check constraints to enforce rules expressible in the DB.
- **`SERIALIZABLE` / conflict detection:** use when business logic has multi-row invariants requiring serializable equivalence, accepting that transactions may need to retry.

Not every multi-row business constraint can be solved with a `CHECK`. If two transactions read "another person is still on call" and then update two distinct rows, *write skew* can still happen under some snapshot isolation implementations. Design concurrency controls around the specific invariant.

## 9. One Use Case Does Not Always Equal One Database Transaction

If a use case spans multiple systems, a local transaction governs only a subset. For example:

~~~text
Place order:
  - Order Database: save order
  - Payment Gateway: charge funds
  - Warehouse Service: reserve goods
  - Message Broker: notify processing
~~~

You cannot assume `@Transactional` on `OrderService` will atomically commit/roll back all components above. The transaction manager guarantees atomicity only across resources it actively manages with compatible protocols.

### 9.1. Transactional Outbox

When you need creating an order to accompany the intent to publish an event:

~~~text
Transaction T1 (Order DB):
  INSERT purchase_orders
  INSERT outbox_events
  COMMIT

Outbox relay (post-commit, independent job):
  Read unsent events
  Send to message broker
  Mark / record delivery result
~~~

If T1 rolls back, neither the order nor the outbox event exists. If the relay fails after commit, the outbox record remains for retry. However, a relay can deliver successfully and crash before marking it sent: **messages can be delivered more than once**. Consumers require idempotency/deduplication by event ID or an appropriate business key.

This consistency mechanism relies on durable records and retries; it does not turn the DB and broker into a single atomic transaction.

### 9.2. Sagas and Compensating Actions

For long business workflows across services, the **saga** model may be needed: each step has a local transaction and, when a later step fails, the system executes appropriate **compensating actions**.

~~~text
T1: create order awaiting payment   COMMIT
T2: request payment                 succeeds
T3: reserve warehouse stock         fails
Compensate: request refund/void payment, move order to appropriate status
~~~

Compensating actions are **not instant rollbacks**: they can take time, require retries, need monitoring, and require handling cases where compensation itself fails. Users may observe intermediate states. State machines and reconciliation are required to prevent duplicate execution or dropped steps.

### 9.3. Are Distributed Transactions Suitable?

Some systems support distributed commit protocols like 2PC/XA. These incur overhead, compatibility limits, and risks during infrastructure outages. Do not treat a service annotation as implicitly enabling distributed transactions.

Choosing among local transactions + outbox, sagas, or distributed transactions must be based on consistency requirements, participating systems, infrastructure, and operational capability.

## 10. Retries, Rollbacks, and Uncertain `COMMIT` Outcomes

### 10.1. Retries Must Encompass the Entire Business Operation

A transaction can be aborted due to deadlock, serialization failure, or other conflicts. When business rules allow retrying, you must **roll back and re-run the entire transactional operation** against fresh data:

~~~text
for attempt from 1 to MAX_ATTEMPTS:
    BEGIN
    read current state
    validate business rules
    perform all DB writes
    COMMIT
    return result

    if known retryable concurrency failure:
        ROLLBACK if still active
        bounded backoff (+ jitter)
        repeat from BEGIN
~~~

For example, PostgreSQL uses SQLSTATE `40P01` for deadlocks and `40001` for serialization failures. Never retry indefinitely, and do not assume every `SQLException` is retryable. Schema errors, data violations, or permission errors require separate handling.

Once a transaction has been marked aborted/invalid, retrying just the final SQL statement inside **the same transaction** usually cannot fix it; previously read business conditions may already be stale as well.

### 10.2. Do Not Use Transactions to Mask Duplicate Execution Risks

A purchase command can arrive multiple times due to client retries or flaky networks. Therefore:

- Attach a stable **idempotency key/command ID** to the business unit of work.
- Use a `UNIQUE` constraint to prevent duplicate writes in the DB.
- If the same command arrives again, verify payload equivalence and return the stored result when appropriate.
- Do not send emails or charge payments directly inside a transaction retry loop unless the external system supports a full idempotency contract.

**The hardest case:** the application sends `COMMIT` and loses the connection before receiving the response. The DB may already have committed. Calling `rollback()` afterward does not prove the transaction did not commit. You must **reconcile by command ID** on a new transaction/connection before deciding to retry.

### 10.3. Cleanup Errors Must Not Mask the Primary Error

In JDBC, `rollback()` and `close()` can also fail. If the first SQL failure is overwritten by a rollback exception, debugging and retry decisions become difficult. Preserve the initial failure as the `cause` or primary exception, and attach secondary errors via `addSuppressed()` where appropriate.

In Spring, inspect why a transaction rolled back, errors during commit, and exceptions thrown by the transaction interceptor. **Do not** turn every error into a generic "try again later" message without classification.

## 11. Read Transactions and Long-Running Tasks

### 11.1. Not Every `SELECT` Query Needs an Explicit Long Transaction

If an endpoint reads a single row via one `SELECT`, the DBMS's default single-statement transaction may already suffice for the query's consistency needs. Holding `@Transactional(readOnly = true)` open across multiple steps does not automatically make an API faster or safer.

When a report executes multiple `SELECT`s that must observe a consistent snapshot, a read transaction with suitable isolation (such as PostgreSQL `REPEATABLE READ` for standard `SELECT`s) may be needed. Semantics vary across DBMSs and statement types; `readOnly = true` in Spring is typically a framework *hint*/configuration, not a guarantee that every engine blocks writes.

Long read transactions still have costs: holding pool connections, retaining old row versions/snapshots in MVCC engines, and potentially impacting operations.

### 11.2. Batch Jobs: Do Not Pack Unbounded Records Into One Transaction

If a job imports one million rows, a single transaction can create massive lock hold times, log volume, and rollback overhead. Split the job into independent batches if business rules permit:

~~~text
Import job:
  Batch 1 -> separate transaction -> COMMIT -> checkpoint 1
  Batch 2 -> separate transaction -> COMMIT -> checkpoint 2
  Batch 3 -> error -> ROLLBACK batch 3
  Retry from appropriate checkpoint
~~~

Changing from one large transaction to multiple batches **alters atomicity semantics**: earlier batches may already be committed even if a later batch fails. You must design import statuses, checkpoints, idempotency, and handling of partial progress.

### 11.3. Asynchronous Flows Do Not Inherit Transactions Automatically

In Java, `@Async`, `CompletableFuture`, workers, or callbacks can run on different threads. A Spring transaction bound to the current thread commonly **does not propagate across threads**; sharing the same `DataSource` does not create a shared transaction.

For durable background work, create an independent unit of work with its own transaction, enqueue/outbox mechanism, and clear error boundaries. Do not hold a request's connection/transaction open waiting for an asynchronous task to finish.

## 12. Measuring the Cost of Transaction Boundaries

Every transaction consumes resources: connections, log records, locks, snapshots, and commit work. An overly long transaction can:

- Block other write transactions.
- Hold connections and exhaust the pool under load spikes.
- Prolong retention of old row versions in MVCC systems.
- Increase probability of deadlocks, timeouts, and retry failures.
- Widen the blast radius of failures: rolling back a huge transaction discards far more work.

An overly small or poorly split transaction can:

- Commit partial data when the use case is incomplete.
- Demand complex compensation or recovery logic.
- Incur extra network/commit round trips for work that could be done together cleanly.
- Expose half-finished state to users.

Measure metrics such as: transaction duration, connection hold time, lock waits, deadlocks/serialization failures, rollback counts, p95/p99 latency, and retry frequency. Whenever changing boundaries, evaluate both **business correctness** and **load capacity**.

## 13. Testing Transaction Boundaries

Testing only "calling the service returns success" is insufficient. Test failure injection at intermediate steps and concurrent requests.

| Test Case | Expected Evidence |
|---|---|
| All DB steps succeed | Inventory, order, and outbox commit together |
| `inventory.reserve` affects 0 rows | Neither order nor outbox is created |
| `orders.insert` violates a constraint | Decremented inventory in the transaction rolls back |
| `outbox.insert` fails | Order and inventory both roll back |
| Two commands buy the last remaining stock | No more orders accepted than actual inventory |
| Same `command_id` sent twice | Only one order created; duplicate handling is consistent |
| Serialization/deadlock error | Bounded retry of the entire transaction |
| Connection dropped at commit | Never assume commit/rollback without evidence; reconcile |
| Outbox relay sends then crashes | Consumer avoids uncontrolled duplicate side effects |
| Calling service via Spring proxy / self-invocation | Actual transaction boundaries match design |

With PostgreSQL, open two independent connections and control execution order to reproduce races. Do not mock repositories to claim real rollback behavior works: integration tests with a real DBMS and transaction manager catch discrepancies mocks cannot show.

Not every case needs to be a heavy test. Prioritize tests targeting **risk of data corruption** and scenarios depending on DBMS transaction semantics.

## 14. Common Mistakes

| Mistake | Consequence | Redesign |
|---|---|---|
| Each repository commits separately | Multi-step use cases can partially commit | Place transaction at application service |
| Wrapping long network calls inside a transaction | Holds locks/connections too long | Move network I/O outside transaction |
| Catching exceptions and continuing as success | DB may commit data missing mandatory steps | Rethrow/mark rollback properly |
| Putting `@Transactional` on an internal method and calling via `this` | Interceptor may not execute | Call through managed boundary or use transaction API |
| Using `REQUIRES_NEW` for outbox tied to an order | Outbox can commit even if order rolls back | Have outbox join the order's transaction |
| Reading stock and writing from stale value | Overselling/lost updates | Conditional writes, locks, or proper concurrency control |
| Treating `@Transactional` as a system-wide transaction | External side effects do not roll back | Outbox, saga, or suitable coordination mechanism |
| Retrying individual SQL statements inside a failed transaction | Invariants are not re-evaluated | Retry the entire use-case transaction |
| Blindly retrying when `COMMIT` loses response | Can execute command twice | Idempotency keys and reconciliation |
| Holding one transaction for massive import jobs | Large locks/logs/rollbacks, hard recovery | Checkpointed batches if business permits |

## 15. Practice Exercises

### Exercise 1. Boundary of the Place-Order Use Case

A service sequentially (1) deducts inventory, (2) inserts an order, (3) sends an email, (4) writes outbox. Which steps belong in the same local transaction if inventory, order, and outbox share a DB?

**Hint:** (1), (2), and (4) share the transaction. Sending email must not run inside the transaction without suitable idempotency/coordination contracts; the outbox relay handles it post-commit.

### Exercise 2. Repository Commits Early

`InventoryRepository.reserve()` calls `COMMIT`. `OrderRepository.insert()` hits a unique error. The service has `@Transactional`. Is inventory guaranteed to roll back?

**Hint:** No. If the repository committed on its own transaction, the service transaction cannot roll back already-committed changes. Check how connections/the transaction manager are used.

### Exercise 3. Checked Exceptions and Rollback

A Spring `@Transactional` method updates the DB, then throws a checked exception that configuration does not list for rollback. Is the DB guaranteed to roll back?

**Hint:** No. The common default rolls back on unchecked exceptions and `Error`; configure `rollbackFor` or equivalent policy when checked exceptions must trigger rollback.

### Exercise 4. Self-Invocation

Method `create()` in a Spring bean directly calls `saveInternal()` in the same bean; only `saveInternal()` has `@Transactional`. Is a transaction guaranteed to start?

**Hint:** Not with common proxy-based AOP. Call through an appropriate transaction proxy/boundary or use an explicit transaction API.

### Exercise 5. Two Users Buying the Last Item

Exactly one unit remains in stock. Two requests both read `available = 1`, then both create orders. Is merely opening a transaction per request enough to prevent overselling?

**Hint:** No. Use conditional updates `available >= quantity`, DB constraints, and row-count/conflict handling appropriate for the DBMS.

### Exercise 6. Timeout During Commit

The application sends `COMMIT` and loses network connectivity before receiving the response. Can it always assume the transaction rolled back and retry?

**Hint:** No. The transaction may have committed. Use a stable command ID, reconcile state, and retry strictly per idempotency contract.

### Exercise 7. Transactions in a Data Import Job

A job updates 100,000 rows in one transaction and frequently times out, rolling back everything. The team wants to split it into 100 batches of one commit each. What must be decided first?

**Hint:** Can batches commit independently? If one batch fails, how are prior batches handled? Design checkpoints, idempotency, job state, and recovery capability.

### Exercise 8. `REQUIRES_NEW` Causing State Drift

An order-creation use case runs in T1; the outbox method uses `REQUIRES_NEW`, creating T2 and committing. T1 later rolls back. What happens?

**Hint:** The outbox committed even though no order exists. If outbox records must reflect committed orders, use the same transaction as the order.

## 16. Takeaways

- **Transaction boundaries are determined by business operation invariants.** A multi-step DB use case may need to commit/roll back together; repository method names do not determine atomicity.
- **Application services are typically where transactions are coordinated** across repositories; controllers and domain models keep their own responsibilities.
- **Transactions should be sufficient and short.** Enclose checks and writes needing consistency, and avoid holding connections/locks during external service calls or non-DB processing.
- **`@Transactional` works only when configured and invoked properly.** Understand rollback rules, propagation, self-invocation, and how repositories join data sources.
- **Atomicity does not replace isolation.** Race conditions still require conditional updates, optimistic/pessimistic locking, constraints, and appropriate isolation levels.
- **A single DB transaction does not cover distributed systems.** Outbox, sagas, idempotency, and reconciliation handle external side effects and uncertain outcomes.
- **Verify with failures and concurrency**, not just happy paths; prioritize testing rollbacks, races, duplicate commands, and lost commit responses.

Placing transaction boundaries at business operations enables the Java persistence layer to guarantee data changes completely per meaningful intent while keeping resources and lock durations under control. Good design starts from **the invariants to protect**, and only then selects JDBC, Spring, isolation levels, and external-system coordination strategies.
