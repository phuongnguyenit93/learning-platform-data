# Set Transaction Boundaries Around a Business Unit of Work

A transaction boundary defines when a unit of data changes begins, which operations belong to the same transaction, and when the entire set of changes is committed or rolled back. In an application, this boundary should reflect **a business unit of work that needs to be saved together successfully**.

For example, when placing an order, the system may need to create the order, create the order lines, reserve inventory quantities, and record a payment request in an outbox. If a mandatory step fails, the database data must not be left in a half-finished state. These database operations typically belong to the same transaction.

Setting the boundary too small can allow one part of a business operation to commit while another fails. Setting the boundary too wide causes transactions to hold locks for too long, increases contention, and ties up connections. Therefore, it is necessary to properly identify the unit of work, the invariants that must be upheld, and which operations truly require atomicity.

## 1. What Is a Transaction Boundary?

A transaction boundary is the time span during which the DBMS treats the database operations inside it as a single atomic unit. Upon commit, the changes are confirmed according to the DBMS's mechanism. Upon rollback, the uncommitted changes belonging to the transaction are undone.

A transaction typically takes the form:

~~~sql
BEGIN;

-- Read required data.
-- Check business conditions.
-- INSERT / UPDATE / DELETE related tables.

COMMIT;
~~~

If a step fails:

~~~sql
ROLLBACK;
~~~

The boundary is not merely where the two statements `BEGIN` and `COMMIT` are placed. It is an architectural decision about which changes must succeed together or fail together.

### Business unit of work

A business unit of work is an action that is meaningful to a user or the system, such as:

- Placing an order.
- Transferring money between two accounts.
- Confirming a booking.
- Issuing a document.
- Transitioning a request's status and recording the corresponding history.
- Updating a credit limit along with its usage record.

A unit of work may consist of multiple SQL statements, multiple repositories, and multiple domain objects. If all database changes must commit together to preserve invariants, they need to be inside the same transaction.

Conversely, an HTTP request does not always correspond to a single transaction. A request may only read data; a background job may execute the same unit of work without an HTTP request; a long orchestration API may consist of multiple stages with separate short transactions.

## 2. Why Should Boundaries Be Placed Around the Use Case?

In application architecture, the service/application layer typically orchestrates a use case. This is the layer that understands the full business action and knows which changes need to commit together.

For example, placing an order may require:

1. Validating the request and checking input data.
2. Creating the order record.
3. Creating the order lines.
4. Reserving inventory.
5. Writing the payment request event to the outbox.
6. Committing.

If each repository opens and commits its own transaction, the system may encounter a situation where:

- The order is committed.
- Some order lines are committed.
- Reserving inventory fails.
- The user receives an error, yet the database still contains an incomplete order.

Placing the transaction at the use case boundary allows the mandatory database operations to succeed together or roll back together.

### Diagram of a unit of work

~~~text
HTTP request / message / scheduled job
                 |
                 v
       Application service
       begin transaction
                 |
       +---------+----------+
       |         |          |
       v         v          v
    Order     Inventory   Outbox
  repository  repository repository
       |         |          |
       +---------+----------+
                 |
          commit / rollback
                 |
                 v
           Use case result
~~~

Repositories perform data operations within the currently active transaction. They do not need to decide on their own when to commit the entire business operation.

## 3. Identifying Which Changes Must Commit Together

Start by writing down the invariants of the use case. For example, with placing an order:

- A created order must have all of its order lines.
- Inventory must not be reserved beyond the available quantity.
- Each inventory reservation must be tied to the right order.
- A payment request must be durably recorded if the order transitions to the awaiting-payment state.
- An order confirmation event must not be emitted when the order creation transaction has rolled back.

Then classify the operations:

| Operation | Belongs to the order-creation transaction? | Reason |
|---|---|---|
| INSERT order | Yes | Creates the primary business state |
| INSERT order lines | Yes | An order is invalid without its mandatory line items |
| Decrease available inventory | Yes | Must commit together with reserving the items |
| INSERT outbox event | Yes | Ensures the outgoing request exists if the order commits |
| Call payment gateway over HTTP | Should not be held inside DB transaction | Network can be slow, time out, or have an indeterminate outcome |
| Send confirmation email directly | No | Emails do not roll back with the database |
| Write debug logs | Usually no | Not a business change requiring atomicity |
| Update analytics dashboard | Depends on requirements | Can be an asynchronous post-commit task |

The boundary must cover the database changes that require atomicity. Operations external to the database require a separate coordination protocol, such as a transactional outbox or a saga.

## 4. Example: Placing an Order in One Transaction

Suppose the application has the tables `orders`, `order_lines`, `inventory`, and `outbox_events`. Placing an order must create the order, reserve inventory, and write a payment request event.

The example below illustrates this with PostgreSQL and Spring:

~~~java
@Service
public class PlaceOrderService {

    private final OrderRepository orders;
    private final InventoryRepository inventory;
    private final OutboxRepository outbox;

    public PlaceOrderService(
            OrderRepository orders,
            InventoryRepository inventory,
            OutboxRepository outbox) {
        this.orders = orders;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        Order order = orders.createPending(
            command.customerId(),
            command.items()
        );

        for (OrderItem item : command.items()) {
            int changed = inventory.reserve(
                item.productId(),
                item.quantity()
            );

            if (changed != 1) {
                throw new OutOfStockException(item.productId());
            }
        }

        outbox.add(PaymentRequested.from(order));

        return order.id();
    }
}
~~~

In the example, the repositories use the same transaction manager and the same database transaction. When the method completes normally, Spring commits. If `OutOfStockException` is an unchecked exception, Spring rolls back the transaction by default. You can configure `rollbackFor` if using checked exceptions or different rollback rules.

If a product does not have enough inventory, the exception causes the transaction to roll back: the order, order lines, prior inventory reservations, and outbox event are all prevented from committing.

### Inventory updates must be conditional

The repository can use an atomic SQL statement:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
~~~

An affected row count of 1 means the requested quantity was reserved. A count of 0 means the product does not exist or no longer has enough stock. These two cases should be distinguished if the business logic requires separate messages.

The condition lives inside the `UPDATE` statement so that the DBMS evaluates it at write time. If you only `SELECT` the quantity and check it in the application before issuing the `UPDATE`, another transaction could change the inventory between the two steps.

A `CHECK` constraint can be added:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available_quantity >= 0);
~~~

The `UPDATE` statement expresses the reservation rule; the `CHECK` constraint protects the data against other write paths that might drive the quantity negative.

## 5. Do Not Put Commits Inside Individual Repository Methods

A repository is typically responsible for querying and persisting the data of an aggregate or a group of tables. It does not necessarily own the transaction boundary of the use case that calls it.

An error-prone design example:

~~~java
public Order createOrder(...) {
    // INSERT order
    // COMMIT right here
}

public void reserveInventory(...) {
    // UPDATE inventory
    // COMMIT right here
}
~~~

If `reserveInventory` fails, the order has already committed and cannot be rolled back together with it.

A better design:

~~~java
@Service
public class PlaceOrderService {

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        Order order = orders.create(command);
        inventory.reserveAll(command.items());
        outbox.recordPaymentRequested(order);
        return order.id();
    }
}
~~~

The repositories execute their operations on the current transaction. The application service decides when the use case is complete and the transaction is committed.

### Can a repository have its own transaction?

Yes, but it must be a deliberate decision. A method called inside an active transaction should normally participate in that transaction rather than committing independently.

In Spring, the default propagation is `REQUIRED`: if a transaction already exists, join the current transaction; if none exists, create a new transaction. This is usually appropriate for repositories or sub-services called from a use case.

## 6. Transaction Too Small: Partial Commit

A transaction is too small when steps that must succeed together are committed separately.

Example of a money transfer:

~~~text
Transaction A:
  debit 100 from source account
  COMMIT

Transaction B:
  credit 100 to target account
  error before COMMIT
~~~

The result is that money has been debited from the source account without being credited to the target account. The invariant conserving the total balance is broken.

Both updates must reside in the same transaction:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1
  AND balance >= 100;

-- Check that one row was updated.

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
~~~

In the application, if one step fails, the entire transaction must be rolled back. The two accounts should be locked in a consistent order or handled with an appropriate mechanism to reduce deadlocks under concurrent transfers.

### Signs of a transaction that is too small

- A use case calls multiple repositories, but each repository commits on its own.
- Intermediate state can be read by another transaction as completed data.
- A failed operation leaves behind partially created data.
- The application has to write many compensating statements just to fix partial commits within the same database.
- Invariant checks have to rely on the assumption that all steps always succeed.

If steps belong to a single atomic unit, place them in the same transaction.

## 7. Transaction Too Wide: Holding Locks and Connections Too Long

A transaction is too wide when it includes waiting time or work that does not need to be inside a single database commit unit.

Example of what not to do:

~~~java
@Transactional
public void processOrder(long orderId) {
    Order order = orders.findById(orderId);
    inventory.reserve(order);

    paymentGateway.charge(order); // Network call inside transaction.
    emailService.sendConfirmation(order); // Send email inside transaction.

    orders.markConfirmed(orderId);
}
~~~

An HTTP or email call can take several seconds, time out, or hang. During that time:

- The transaction continues holding a database connection.
- Row locks may continue to be held.
- Other transactions have to wait.
- The connection pool may become exhausted.
- If the external call succeeds but the database commit fails, the system may end up in an inconsistent state.
- If the transaction retries, the external call may be executed again.

### Shorter boundaries

A better design:

~~~text
Transaction 1:
  create PENDING order
  reserve inventory
  write PaymentRequested to outbox
  COMMIT

Worker:
  read outbox
  call payment provider with idempotency key

Transaction 2:
  update payment/order status
  write next event to outbox
  COMMIT
~~~

The first database transaction finishes quickly after saving the state and the work request. The worker handles external network calls after commit. The payment outcome is recorded in a new transaction.

Not every operation that requires multiple transactions is a single atomic transaction. For workflows spanning multiple systems, state and compensation steps should be modeled explicitly.

## 8. Coordinating with External Systems: Transactional Outbox

A database transaction only guarantees atomicity within the scope of the participating resource manager/database. It does not automatically roll back an HTTP request already processed by an external server, an email already sent, or a message already published.

A common mistake:

1. Write the order to the database.
2. Commit.
3. Send a message to the broker.
4. The broker fails.
5. The order already exists, but there is no message for other systems to process.

If the message is sent before commit, the opposite situation can happen: the broker receives the event, but the database transaction rolls back.

The transactional outbox bridges the gap between the two operations by writing the event in the same database transaction as the business data.

~~~sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES (:order_id, 'PENDING_PAYMENT');

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
)
VALUES (
    :event_id,
    :order_id,
    'PaymentRequested',
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

After commit, a worker reads the outbox and publishes the event. The worker may send duplicates if publishing succeeds but marking it as sent fails. Therefore, consumers must be idempotent or have an inbox/deduplication key.

An outbox does not provide absolute exactly-once delivery. It prevents losing the intent to emit an event between committing data and publishing a message; delivery is typically at-least-once and duplicates must be handled.

## 9. Transaction Boundaries and Propagation in Spring

Spring provides transaction management via annotations or explicit APIs. Understanding propagation is essential because a method called inside a transaction may join the current transaction or create its own.

### REQUIRED

This is the default propagation:

- If the caller already has a transaction, the method joins that transaction.
- If none exists, Spring creates a new transaction.
- When a child method fails and marks the transaction rollback-only, the caller cannot normally commit that transaction successfully.

This is usually the right choice for sub-services/repositories belonging to the same unit of work.

### REQUIRES_NEW

`REQUIRES_NEW` suspends the current transaction and creates an independent transaction:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAuditAttempt(AuditEntry entry) {
    auditRepository.save(entry);
}
~~~

The audit transaction can commit even if the outer transaction rolls back. However, that means the audit entry is not in the same atomic unit as the business change.

Use it only when you truly want an independent commit. Using it indiscriminately can create states where the audit log claims an action occurred while the corresponding business change was rolled back.

`REQUIRES_NEW` may also require an additional connection while the outer transaction still holds the suspended connection, increasing pressure on the connection pool.

### NESTED

`NESTED` typically uses a savepoint inside the current transaction if the transaction manager and database support it. It allows rolling back a subset of operations to the savepoint, rather than being an independently committed transaction.

Verify actual support in your transaction manager and JDBC driver. Do not assume all DBMSs or transaction manager types support it identically.

### Self-invocation and annotation boundaries

In Spring's proxy-based transaction management, calling a `@Transactional` method from another method within the same instance usually bypasses the proxy. Consequently, the annotation on the internally called method may not trigger a transaction as expected.

Transactions should be placed on public application service methods called through a Spring bean proxy, or `TransactionTemplate` should be used when explicit boundaries are needed. Verify the proxy configuration and actual call paths of the application.

## 10. JDBC: Explicit Boundary Management

If using JDBC directly, the application service or an equivalent abstraction can own the transaction:

~~~java
public void transfer(
        DataSource dataSource,
        long fromId,
        long toId,
        BigDecimal amount) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debit(connection, fromId, amount);
            credit(connection, toId, amount);
            insertTransferRecord(connection, fromId, toId, amount);

            connection.commit();
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
~~~

The helpers `debit`, `credit`, and `insertTransferRecord` receive the same `Connection`. That way, they participate in the same transaction. If each helper obtained a different connection, they would no longer be in the same local transaction.

In production code, additional handling is needed:

- Restoring connection state if connections are managed manually or returned to a pool.
- Distinguishing errors before commit from errors during commit.
- Not reusing a connection in an unknown state after an error.
- Checking the affected row count.
- Ensuring rollback does not mask the original error.
- Using a transaction manager/framework if the application already has centralized management.

With a JDBC connection pool, the connection is returned to the pool when closed; pools typically reset state, but the application must still adhere to the contracts of the pool and transaction manager.

## 11. Rollback Rules and Business Errors

An exception does not always mean a transaction will automatically roll back. The behavior depends on the framework and configuration.

In Spring, by default transactions typically roll back on `RuntimeException` and `Error`, whereas checked exceptions do not automatically trigger a rollback by default. You can declare:

~~~java
@Transactional(rollbackFor = BusinessRuleException.class)
public void executeUseCase(...) throws BusinessRuleException {
    // Database changes belonging to the same use case.
}
~~~

Or use a `RuntimeException` for errors that prevent the use case from completing, depending on project conventions.

Distinguish between:

- **Pre-transaction validation**: invalid input data, which can be rejected before opening a transaction.
- **Business rule failure after reading data**: the transaction may need to roll back because some operations have already been performed.
- **Technical errors**: deadlock, serialization failure, connection failure.
- **Unsuccessful outcome that is a valid business state**: for example, insufficient inventory. The reservation part can be rolled back and a rejection result returned.

If an exception is caught and not rethrown, the framework may assume the method completed normally and commit. If a rollback is required, mark the transaction rollback-only or let an appropriate exception exit the transaction boundary.

## 12. Transaction Boundaries and Isolation Levels

The transaction boundary determines which operations commit together. The isolation level determines how transactions observe and coordinate with other transactions.

These two decisions are related but do not replace each other:

- A properly scoped transaction with an unsuitable isolation level can still encounter lost updates, write skew, or phantoms.
- `SERIALIZABLE` isolation cannot fix a use case split into two separate transactions when business rules require them to commit together.
- Row locks can protect part of the data, but do not automatically cover omitted tables or predicates.

For example, when confirming a booking, checking capacity and recording the reservation must happen in a single transaction with an appropriate concurrency mechanism. Depending on the model, you can use an atomic conditional `UPDATE`, a guard row, a constraint, or `SERIALIZABLE`.

Do not choose `SERIALIZABLE` for every use case solely out of a desire for safety. Identify the invariants, queries, and possible conflicts, then choose the corresponding isolation/locking/constraints.

## 13. Transaction Boundaries Should Not Span User Think Time

An edit screen may remain open for several minutes. You should not start a transaction when the user opens the form and hold it open until they click Save.

Instead:

1. Read the data and version when opening the form.
2. Let the user edit outside any transaction.
3. When they click Save, start a short transaction.
4. Perform a conditional `UPDATE` matching the version that was read.
5. If the version no longer matches, return a conflict so the user can reload or merge changes.
6. Commit if the condition succeeds.

Optimistic locking example:

~~~sql
UPDATE documents
SET title = :new_title,
    body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :version_read;
~~~

If no rows are updated, the data has changed or the record no longer exists. The application does not hold locks while the user is thinking.

## 14. Background Jobs and Batch Processing

A worker may process thousands of records. Putting the entire job inside one long transaction can hold many locks, tie up connections, and make a rollback very expensive if an error occurs near the end.

If the business logic allows processing independent groups, you can split the work into per-chunk transactions:

~~~text
Fetch chunk 1
  BEGIN
  process and update chunk 1
  COMMIT

Fetch chunk 2
  BEGIN
  process and update chunk 2
  COMMIT

...
~~~

Each chunk is a separate commit unit. This changes the semantics: if chunk 3 fails, chunks 1 and 2 have already committed. Therefore, you need to:

- Define checkpoints.
- Make operations safe to retry.
- Use an idempotency key or unique constraint for result records.
- Persistently record progress.
- Define how to resume after a crash.
- Avoid splitting if the business rules require the entire batch to be atomic.

For jobs claimed from a database queue, claiming a job, marking it `RUNNING`, and committing can be a short transaction. Long-running work happens outside the transaction; the outcome is recorded in another transaction, with a lease or claim token to handle dead workers and expired jobs.

## 15. Workflows Spanning Multiple Services: Saga

A local ACID transaction usually cannot span multiple independent databases and services without implementing distributed transactions such as XA/2PC. In a microservices architecture, each service typically owns its own database.

For example, placing an order may go through:

1. Order service creates a `PENDING` order.
2. Inventory service reserves stock.
3. Payment service collects payment.
4. Order service transitions to `CONFIRMED`.

Each service has its own local transaction. If payment fails after inventory has been reserved, the system needs a compensating action to release the stock. This is the Saga pattern.

~~~text
Create PENDING order
       |
       v
Reserve inventory
       |
       v
    Payment
   /       \
Success   Failure
   |           |
   v           v
CONFIRMED   Cancel reservation
               |
               v
           Mark FAILED
~~~

A Saga is not one large database transaction. It is a workflow consisting of multiple independently committed steps, with progress state, retries, timeouts, and compensation.

Each step needs to be idempotent or carry an operation ID so duplicate messages do not create duplicate effects. Compensation is a new business action, not a physical rollback of a previously committed transaction.

## 16. Transaction Boundaries and ORM Persistence Context

With an ORM such as JPA/Hibernate, the persistence context tracks loaded and modified entities. On flush or commit, the ORM synchronizes changes to the database.

The transaction boundary is usually also the sensible boundary for a use case's persistence context:

- Entities loaded inside the transaction can be managed and updated.
- Lazy loading typically requires the persistence context to still be open.
- After the transaction/persistence context closes, entities may become detached.
- A flush can occur before commit and surface constraint violations or SQL errors.
- Commit can still fail even after the method body has finished executing.

Do not arbitrarily keep the persistence context open across the entire HTTP response lifecycle if doing so triggers queries outside the transaction or obscures data access boundaries. Load the needed data inside the transaction and return appropriate DTOs.

Also remember that a database transaction rollback does not automatically revert every in-memory object mutation. If the ORM modified an entity in the persistence context and the transaction then rolls back, avoid continuing to use the stale object state as if it reflected the database. You typically need to clear, refresh, or discard the persistence context according to how the framework manages it.

## 17. Scenarios with Indeterminate Commit Outcomes

A connection drop can happen at the exact moment the client sends `COMMIT`. The database may have committed, yet the response never reaches the application. The application cannot conclude with certainty that the transaction rolled back.

This is an ambiguous commit outcome.

Do not automatically re-run a non-idempotent operation such as debiting money or creating a payment without a mechanism to recognize an already-processed request. Use an operation ID/idempotency key stored durably alongside business data, then query the state to determine the outcome.

For critical operations:

- Each request has a stable idempotency key.
- The database has a `UNIQUE` constraint scoped to the key.
- The processing outcome is saved in the same transaction.
- Duplicate requests read back the saved outcome.
- Side effects outside the database are handled via outbox/provider idempotency.

Transaction boundaries help commit internal changes together; idempotency handles the case where the caller does not know whether the transaction committed.

## 18. Testing Transaction Boundaries

Tests should prove both the success path and mid-way failure cases.

### Test all-or-nothing commit

- Invoke a valid use case.
- Re-read the related tables using a new transaction/connection.
- Verify that the order, order lines, inventory reservation, and outbox event all exist.
- Verify that the business state is correct.

### Test rollback on intermediate step failure

- Set up initial data.
- Force the inventory reservation or outbox write step to fail.
- Invoke the use case.
- Verify that the order and order lines were not committed.
- Verify that inventory updated in prior steps was rolled back.
- Verify that no partial outbox event exists.

### Test propagation boundaries

If using `REQUIRED`, verify that the child method joins the current transaction. If using `REQUIRES_NEW`, verify that the child transaction commits independently as intended when the outer transaction rolls back. Do not use `REQUIRES_NEW` without verifying its business consequences.

### Test errors at commit time

Some errors, such as deferred constraints or serialization failures, may only surface during flush/commit. Tests need to verify errors at the actual boundary, not only inside the method body.

### Test external side effects

- If the database rolls back, no event may be published or email sent as if the business action succeeded.
- If the database commits before the worker publishes, the outbox record must still remain for processing.
- If the worker publishes duplicates, consumers must handle them idempotently.

Use integration tests with the actual DBMS and transaction manager of the application. Simply mocking repositories does not prove real locking, rollback, or isolation behavior.

## 19. Common Design Mistakes

### Each repository commits on its own

A multi-step use case can leave behind partial commits. Place the transaction in the application service/use case and have repositories join the current transaction.

### Opening a transaction from the start of an HTTP request to the end of the response

A request may include authentication, external service calls, response serialization, or slow processing. Those steps do not need to hold database locks. Open the transaction around the reads/writes that require atomicity.

### Calling external services while holding locks

Network latency is unpredictable. Save state and outbox records, then process external calls after commit.

### Using REQUIRES_NEW to "make sure it gets saved"

An independent transaction can commit data that is no longer consistent with the outer transaction. Use it only when you genuinely want the effect to exist independently.

### Catching an exception and returning success

The framework may commit if the exception is swallowed and the transaction has not been marked rollback-only. Explicitly define which exceptions require rollback and which business outcomes constitute failure.

### Splitting batches without checkpoints/idempotency

Part of a batch may commit before a later part fails. You need to know where to resume and avoid duplicate processing.

### Assuming one transaction spans multiple databases

A local transaction usually covers only a single resource manager. Multiple databases or services require a properly configured distributed transaction or saga/outbox.

## 20. Process for Choosing Transaction Boundaries

1. **Identify the use case**: which business action is being performed?
2. **Write down the invariants**: which conditions must hold after commit?
3. **List database changes**: which tables, aggregates, counters, reservations, and events need updating?
4. **Group atomic changes**: which changes must commit or roll back together?
5. **Separate external operations**: handle HTTP, email, brokers, and user wait time after commit or via saga/outbox.
6. **Choose the application service as the coordinator**: place the transaction around the use case; repositories join the current transaction.
7. **Choose propagation and rollback rules**: define `REQUIRED`, `REQUIRES_NEW`, savepoints, and which exceptions trigger rollback.
8. **Choose isolation/locking/constraints**: protect invariants under concurrency.
9. **Keep transactions short**: do not sleep, make network calls, or wait for users while holding locks.
10. **Test commit/rollback**: verify actual database data after both success and failure.
11. **Handle retries and indeterminate outcomes**: retry the entire appropriate transaction, and use idempotency and outbox.
12. **Measure in operations**: transaction duration, lock waits, connection pool usage, deadlocks, and retry rates.

## 21. Quick Selection Table

| Scenario | Appropriate Boundary |
|---|---|
| A use case updating multiple tables in the same database | One transaction in the application service covering the changes that must commit together |
| A repository called from a use case that already has a transaction | Join the current transaction; do not commit separately |
| Reading data for an edit screen | Short read transaction; on Save, open a write transaction and check version |
| Sending email or calling a payment provider | Post-commit via outbox/worker; use idempotency |
| Batch divisible into independent parts | One transaction per chunk, with checkpoints and safe retries |
| Workflow across multiple services/databases | Local transaction per step, coordinated via Saga/outbox |
| Audit that must persist even if the business operation rolls back | An independent transaction may be used if the requirement is clearly defined and independence is accepted |
| Work that holds locks for a long time | Split into status/lease/reservation and multiple short transactions |

Good transaction boundaries accurately reflect a business unit of work that must be persisted consistently. The application service is usually the right place to coordinate repositories within the same transaction; repositories perform data operations and join the active transaction. Keep transactions wide enough to protect invariants, yet short enough not to hold connections and locks while waiting on networks or users. For work spanning multiple services, use outbox, idempotency, and sagas to manage separate commit steps in a controlled manner.
