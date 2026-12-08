# Ensuring Transactions Leave No Partial Changes Behind

A single web request may need to perform multiple related changes before returning a result to the user. For example, when placing an order, the application checks inventory, reserves product quantity, creates the order, and writes order line items. If inventory is decremented but saving the order fails, the data no longer reflects a complete business operation.

In an MVC application, the Controller receives the request and calls an application service; the service coordinates the business Model and repositories; the persistence layer writes data. A **transaction** groups changes that must succeed together into a single unit. If an error prevents the operation from completing, the transaction must roll back so none of its changes remain half-saved.

To achieve this, place the transaction boundary properly around the use case, let errors propagate across the transaction boundary according to rollback policy, distinguish retryable errors from errors that retries cannot fix, and handle effects outside the database separately. Returning an error page or HTTP code does not automatically undo data; rollback must happen at the transaction layer before the Controller produces a response.

## 1. What Are Partial Changes?

Partial changes occur when part of an operation is saved while the rest fails, leaving the final state inconsistent with any valid business outcome.

Example in an e-commerce application:

1. The application reads inventory and sees 5 units available.
2. The user orders 2 units; the application reduces inventory to 3.
3. Creating the order fails due to a database error.
4. If the inventory reduction committed separately, the system loses 2 units from stock with no corresponding order.

Other examples:

- A funds transfer debits the sender account without crediting the receiver account.
- Creating a record saves the main row without saving mandatory accompanying details.
- Cancelling an order updates order status without releasing reserved stock.
- Updating a contract writes a new version without writing the required audit history.

The common thread is a use case made of multiple storage operations sharing consistency invariants. If the operations must be treated as a single outcome, they belong inside the same transaction or must be coordinated by a distributed workflow with explicit compensation.

### 1.1. Distinguishing Errors Before Writes vs. Errors After Writes

Not every error carries the risk of leaving partial data:

| Timing | Example | Common Handling |
|---|---|---|
| Before starting mutations | Request missing field or malformed | Reject request; no changes to roll back |
| During business checks | Order cannot be cancelled in current state | Return business error; if nothing written yet, no partial change |
| After one or more writes in transaction | Line items saved but order save fails | Let error roll back all changes in the transaction |
| At commit time | Deadlock, serialization failure, connection lost | Determine whether transaction committed; handle retry or uncertain outcome |
| After commit | Sending email or publishing event fails | Use outbox, retries, or compensating workflow; database rollback is no longer possible |

Distinguishing error timing picks the right recovery strategy. Input validation errors usually do not need an open transaction. Errors occurring after writes start require a rollback policy. Errors calling external services cannot be treated like SQL statement errors inside the same database transaction.

## 2. Transactions Protect Atomicity

A transaction is a unit of work whose changes are committed together or rolled back together according to the database manager's capabilities. Atomicity in ACID protects all-or-nothing execution: never saving half an operation when the rest fails.

For example, placing an order needs to write:

- Updated inventory quantity after reservation.
- Order record.
- Order line items.
- Outbox record if the application needs to publish events after commit.

If all of these sit inside one database transaction, a failure in the last write rolls back the earlier writes. When the transaction commits successfully, all changes are confirmed.

```mermaid
flowchart TD
    A[Receive order request] --> B[BEGIN TRANSACTION]
    B --> C[Check and reserve inventory]
    C --> D[Create order]
    D --> E[Save line items]
    E --> F{All steps succeeded?}
    F -->|Yes| G[COMMIT]
    F -->|No| H[ROLLBACK]
    G --> I[Return success result]
    H --> J[Map error and return response]
```

Rollback only undoes changes belonging to the transaction and participating resources. It does not automatically undo a sent email, an HTTP request already sent to a payment service, or a message already accepted by an external broker.

### 2.1. Consistency Must Be Defined by the Application

Transactions do not inherently know that inventory cannot go negative or that a shipped order cannot be cancelled. The application must define invariants and enforce them via the business Model, application services, database constraints, and proper concurrency control.

For example, the database can define `CHECK (available_quantity >= 0)` to reject negative inventory. The application service still needs to validate ordering rules to return meaningful errors to users. Constraints protect data even if another write path bypasses the application.

### 2.2. A Failed Request Does Not Mean the Transaction Rolled Back

HTTP responses `400`, `409`, or `500` only describe outcomes at the protocol boundary. They do not control transactions on their own. If a Controller returns an error page after a service already committed changes, the error page cannot undo them.

Similarly, catching an exception and creating a `FailureResult` object does not guarantee rollback. Check where the exception occurred, who manages the transaction, and what the transaction manager's rollback policy is.

## 3. Placing the Transaction Boundary Around the Use Case

In MVC, the Controller should receive the request, check input structure, obtain authenticated identity, and invoke the application service. The application service defines the business unit that must complete atomically.

```mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant S as Application Service
    participant D as Domain Model
    participant R as Repository
    participant DB as Database
    User->>C: POST /orders
    C->>C: Bind and validate request
    C->>S: placeOrder(command)
    S->>DB: BEGIN
    S->>R: Read required data
    R->>DB: SELECT / UPDATE
    DB-->>R: Data
    S->>D: Check rules and mutate state
    S->>R: Save order and line items
    R->>DB: INSERT / UPDATE
    alt All operations succeed
        S->>DB: COMMIT
        S-->>C: Business outcome
        C-->>User: HTTP success / redirect
    else Error before commit
        S->>DB: ROLLBACK
        S-->>C: Exception or application error
        C-->>User: HTTP error / Error View
    end
```

The transaction boundary should wrap the application service method representing the use case, rather than being scattered across individual Controllers or individual repository methods.

### 3.1. Why Not Put Transactions in the Controller?

If the Controller opens the transaction, data boundaries become coupled to HTTP. The same use case might be invoked from a background job, message consumer, or another API without passing through the Controller. Those callers could forget the transaction or create inconsistent boundaries.

The application service is the right place to coordinate multiple repositories and the business Model into a single operation. The Controller cares only about requests and responses. As a result, different adapters can share the use case with a consistent policy.

### 3.2. Why Not Commit Separately in Each Repository?

Suppose a use case calls three repositories to save an order, line items, and history. If each repository method opens and commits its own transaction, the first two steps can commit before the third fails. At that point, rolling back the third step's transaction cannot undo the previous two commits.

Repositories usually participate in the active transaction opened by the application service. In Spring, default `REQUIRED` propagation joins an existing transaction or creates one if none exists. Verify transaction manager and data source configuration to ensure repositories genuinely share the right transaction.

## 4. Letting Exceptions Cross the Transaction Boundary

In Spring, `@Transactional` is commonly applied via a proxy. When a transactional method exits with an eligible exception, the transaction interceptor marks rollback and executes rollback before the exception reaches the external caller.

Example:

```java
@Service
public class PlaceOrderService {
    private final InventoryRepository inventory;
    private final OrderRepository orders;

    public PlaceOrderService(
            InventoryRepository inventory,
            OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        inventory.reserve(
            command.productId(),
            command.quantity()
        );

        Order order = Order.create(command);
        orders.save(order);

        return new PlaceOrderResult(order.getId());
    }
}
```

If `inventory.reserve()` succeeds but `orders.save()` throws a runtime error, the exception exits the method through the proxy. Spring rolls back the transaction, including both the inventory reservation and the order save belonging to that transaction. The Controller receives the exception only after the transaction interceptor finishes handling the transaction outcome.

This example assumes both repositories participate in the same transaction manager without independent propagation. If each repository uses a separate data source or transaction, a different solution is required.

### 4.1. Spring's Default Rollback Rules

Under Spring's common default configuration:

- `RuntimeException` and `Error` cause the transaction to roll back.
- Checked exceptions do not automatically trigger rollback by default.
- `rollbackFor` can be declared to specify checked exceptions that require rollback.
- `noRollbackFor` can be declared, though only when business rules explicitly want the transaction to commit even if that exception occurs.

Example:

```java
@Transactional(rollbackFor = InventoryRuleException.class)
public PlaceOrderResult execute(PlaceOrderCommand command)
        throws InventoryRuleException {
    // Operations belonging to the same use case.
}
```

If `InventoryRuleException` is a checked exception occurring after writes, `rollbackFor` ensures the rollback policy is declared explicitly.

### 4.2. Do Not Catch Errors and Return a Normal Failure Result

A common bug is catching exceptions inside a transactional method and returning a failure result:

```java
// Avoid: exception is swallowed inside the transaction.
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    try {
        inventory.reserve(command.productId(), command.quantity());
        orders.save(Order.create(command));
        return PlaceOrderResult.success();
    } catch (DataAccessException exception) {
        return PlaceOrderResult.failure("Unable to save order");
    }
}
```

If the exception did not mark the transaction rollback-only itself, the method completes normally and the transaction interceptor may commit. Some database or ORM errors mark the transaction rollback-only implicitly; then commit fails with an unexpected rollback error. Never rely on such implicit behavior.

A simpler approach is letting exceptions propagate through the proxy:

```java
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    inventory.reserve(command.productId(), command.quantity());
    orders.save(Order.create(command));
    return PlaceOrderResult.success();
}
```

Controller advice handles the exception after the transaction has rolled back and maps it into an appropriate response. If you need to translate a technical exception into an application exception, throw the new exception out of the transactional method while preserving the original cause:

```java
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    try {
        inventory.reserve(command.productId(), command.quantity());
        orders.save(Order.create(command));
        return PlaceOrderResult.success();
    } catch (DataIntegrityViolationException exception) {
        throw new OrderPersistenceException(
            "Unable to save order",
            exception
        );
    }
}
```

`OrderPersistenceException` should be an unchecked exception or listed in `rollbackFor`. Never return raw SQL or the original exception to users.

### 4.3. If You Must Catch an Exception Inside a Transaction

Sometimes an application needs to record an error, convert an outcome, or branch within the same method. If writes already occurred and you still return a normal result object, you must mark the transaction rollback-only when the operation cannot complete.

```java
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    try {
        inventory.reserve(command.productId(), command.quantity());
        orders.save(Order.create(command));
        return PlaceOrderResult.success();
    } catch (RecoverablePersistenceException exception) {
        TransactionAspectSupport.currentTransactionStatus()
            .setRollbackOnly();
        return PlaceOrderResult.failure("Unable to complete order");
    }
}
```

This is a low-level control mechanism and must be used carefully. If the transaction is already rollback-only due to the database or ORM, continuing to query or write further usually makes no sense. Prefer letting exceptions exit the transaction boundary; only use `setRollbackOnly()` when the return contract clearly requires it and the team understands the consequences.

### 4.4. Transaction Proxies and Self-Invocation

In common proxy-based setups, calling `this.someTransactionalMethod()` inside the same bean bypasses the proxy. Consequently, `@Transactional` on the called method may not take effect as expected.

Place transaction boundaries on public methods of application services called from other beans, or organize services into beans with clear boundaries. Never see an annotation and assume every call path is transactionally managed.

## 5. Validation and Business Errors Before Writes

One way to reduce partial-change risk is checking determinable conditions before writing data. The Controller can validate request structure; the application service checks permissions and use-case preconditions; the business Model enforces invariants when performing actions.

Examples:

- Quantity missing or non-integer: reject at binding/validation.
- Quantity less than or equal to 0: reject at validation and still protect in the Model if it is an invariant.
- User lacks permission to place orders: reject before mutating data.
- Product discontinued: reject in application/domain before saving the order.
- Stock changes right after the check: requires a transaction plus concurrency control such as conditional updates or locking.

Early checks reduce failures occurring after writes, though they do not replace transactions. State can change between check time and write time; conditions exposed to concurrent requests must be protected at actual update time.

## 6. Database Errors and Rollback-Only State

Persistence errors can arise during writes:

- Unique constraint or foreign key violations.
- Check constraint or `NOT NULL` violations.
- Deadlocks or lock timeouts.
- Optimistic locking conflicts.
- Interrupted database connections.
- Transaction timeouts or serialization failures.

Some errors cause the transaction to be marked rollback-only. When that happens, the application must not keep using the transaction as if it could still commit. Let the error propagate to the transaction boundary, roll back, and map the error outside.

### 6.1. Do Not Keep Writing After Constraint Errors

For example, when inserting a duplicate order code and the database reports a unique violation, the transaction may already be in an uncommittable state. Catching the error and attempting to insert another record inside the same transaction is generally not safe recovery. Roll back the current transaction, then—if business rules permit—start a fresh transaction for the alternative operation.

### 6.2. Optimistic Locking Conflicts

If a record has `@Version` and another transaction updated it first, the current transaction's write can raise an optimistic lock exception. This is a data conflict, not necessarily a system failure.

The application can:

- Roll back the current transaction.
- Reload data in a fresh transaction.
- Recompute the operation if safe to do so.
- Or return `409 Conflict` so the user inspects the new data and decides again.

Never retry infinitely or silently overwrite another user's newer changes.

### 6.3. Deadlocks and Serialization Failures

A database may abort a transaction to resolve a deadlock or isolation violation. If the operation is retryable, retry the entire use case in a fresh transaction—not merely the last statement. Retries must be bounded, use backoff, and apply only when the operation is idempotent or protected against repeated effects.

## 7. Handling Post-Transaction Errors in the Controller

The Controller should neither catch persistence errors nor manually decide rollback. When an exception escapes the application service, the transaction interceptor has already rolled back per policy. At that point, the web adapter maps the error to an HTTP response or error View.

Spring MVC example:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(InsufficientInventoryException.class)
    public ResponseEntity<ApiError> insufficientInventory(
            InsufficientInventoryException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "INSUFFICIENT_INVENTORY",
                "Product does not have enough stock to order."
            ));
    }

    @ExceptionHandler(OrderPersistenceException.class)
    public ResponseEntity<ApiError> persistenceFailure(
            OrderPersistenceException exception) {
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new ApiError(
                "ORDER_NOT_SAVED",
                "Unable to save the order yet. Please try again later."
            ));
    }
}
```

This is a compact example; the project must define `ApiError`, log exceptions with correlation IDs, and standardize status codes. Never include SQL, table names, stack traces, or connection details in responses.

For server-rendered HTML, `@ControllerAdvice` can return an error View or redirect with a flash message. If validation fails before calling the service, preserve valid user inputs and attach errors to the right fields. If an error happens after service rollback, the View can show a generic message and a reference code for support lookup.

### 7.1. Choosing Status Codes by Error Nature

| Error | Common HTTP Response | Guidance for View/Client |
|---|---|---|
| Structural or validation error | `400 Bad Request` or `422 Unprocessable Content` per contract | Show field errors, ask to fix input |
| Unauthenticated | `401 Unauthorized` | Prompt to log in again |
| Insufficient permissions | `403 Forbidden` | State action cannot be performed |
| Resource not found | `404 Not Found` | Show not-found page |
| State or version conflict | `409 Conflict` | Reload and review new data |
| Temporary service error | `503 Service Unavailable` when appropriate | Allow retrying later, optionally with `Retry-After` |
| Unexpected error | `500 Internal Server Error` | Safe message and reference code |

Do not return `500` for validation or recognizable business errors. Nor return `200 OK` with a failure body if the API contract expects status codes to reflect real outcomes.

## 8. Transactions Cannot Roll Back External Side Effects

A database transaction only controls operations participating in the same transaction manager. It cannot undo a sent email, a payment already captured by a payment gateway, or a message already received by another system.

Unsafe example:

```java
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    Order order = orders.save(Order.create(command));
    paymentGateway.charge(order.total());
    emailSender.sendConfirmation(order);
    return new PlaceOrderResult(order.getId());
}
```

If the payment gateway captures funds while the database transaction rolls back, the application can end up with a charge unlinked to any saved order. If the email sends before commit and the commit then fails, the user receives a false confirmation.

### 8.1. Publishing Events After Commit

For side effects not requiring guaranteed delivery, you can register callbacks or listeners that run only after transaction commit. This avoids emitting success notifications before data is persisted.

However, in-memory callbacks can be lost if the process stops after commit before the callback runs. Therefore, after-commit fits non-critical notices or reconstructible work; it does not replace an outbox for events needing durable guarantees.

### 8.2. Transactional Outbox

The Transactional Outbox pattern writes business changes and the event to publish inside the same database transaction. A separate publisher reads the outbox and dispatches events after commit.

```mermaid
flowchart TD
    A[Application Service] --> T[Database Transaction]
    T --> O[Save Order]
    T --> E[Insert Outbox Event]
    O --> C{Commit}
    E --> C
    C --> P[Outbox Publisher]
    P --> Q[Message Broker]
    Q --> W[Consumer]
```

If the transaction rolls back, neither the order nor the outbox record commits. If commit succeeds, the publisher can resend the event whenever broker receipt is uncertain. Consumers need idempotency or deduplication by event ID to avoid applying effects multiple times.

### 8.3. Sagas and Compensating Actions

For workflows spanning multiple independent services or databases, you cannot assume one ACID transaction covers all of them. A Saga splits the workflow into local transactions and defines compensating actions when a later step fails.

Example:

1. Create the order in `PENDING` state.
2. Reserve inventory.
3. Ask the payment gateway to charge funds.
4. If payment succeeds, confirm the order.
5. If payment fails, release inventory and mark the order failed.

A compensating action is a new business operation, not a physical rollback of already-committed databases. Sagas require workflow state, timeouts, bounded retries, idempotency, and handling of uncertain outcomes.

## 9. Safe Retries and Uncertain Outcomes

Do not resend a request whenever an error occurs. Distinguish:

- **Definite rollback errors:** the transaction rolled back; retryable if the cause is transient and the operation is safe.
- **Business errors:** insufficient stock, invalid state, or lack of permission; retrying verbatim will not solve the problem.
- **Errors before the server receives the request:** clients can resend if designed safely.
- **Lost connection at or after commit:** the client does not know for sure whether the server committed.

This last case is especially critical. The server may have committed successfully while the response was lost in transit. The client sees a timeout and resends; without idempotency, the application can create two orders or charge twice.

### 9.1. Idempotency Keys

For order creation, payments, or transfers, clients can attach an idempotency key per operation intent. The server stores the key along with state and result. When receiving the same key again:

- If the operation completed, return the stored result.
- If the operation is in progress, return an in-progress status or guide checking again.
- If the key is reused with a different payload, reject it because one key must not represent two different intents.

A unique constraint on the key and saving the idempotency record inside the same transaction as the business change prevents two concurrent requests from duplicating effects. This policy does not replace invariants, though it prevents retries from producing duplicate results.

### 9.2. Retrying the Entire Use Case in a Fresh Transaction

When a deadlock or serialization failure rolls back a transaction, a retry must open a fresh transaction and re-read the latest state. Never reuse entities or the persistence context from a rolled-back transaction.

Retries must:

- Limit attempt counts and use backoff.
- Apply only to errors classified as transient.
- Ensure the operation is idempotent or carries an idempotency key.
- Never retry validation, authorization, or unchanged business-rule errors.
- Log attempt counts and final causes.

## 10. Notes on Propagation and Independent Transactions

Spring supports several propagation modes. Understanding them matters because an inner transaction can commit independently of the main transaction.

| Propagation | General Behavior | Risk to Watch |
|---|---|---|
| `REQUIRED` | Joins current transaction or creates a new one if none exists | Usually fits steps of the same use case |
| `REQUIRES_NEW` | Suspends current transaction and starts an independent one | Inner transaction can commit even if outer transaction rolls back |
| `NESTED` | May use savepoints inside current transaction if manager/database supports it | Not supported by all configs; semantics differ from full rollback |
| `SUPPORTS` | Joins if a transaction exists, otherwise runs non-transactionally | Must understand behavior when called standalone |

Do not mark repositories saving critical business data with `REQUIRES_NEW` just to "make sure it saves". If the main transaction fails while the inner one committed, data can still end up in a partial state. Use independent transactions only when business requirements explicitly want that data to persist independently, such as certain audit logs under dedicated policy.

## 11. Testing to Prove No Partial Changes Occur

Unit tests can verify the Model rejects invalid states, but proving rollback requires testing with the real transaction manager and database or an equivalent integration environment.

| Test | How to Perform | What to Verify |
|---|---|---|
| Rollback after first write | Make the second operation fail after the first wrote | None of the transaction's changes committed |
| Constraint violation | Produce data violating unique/check/foreign key | Transaction rolls back and error maps properly |
| Runtime vs. checked exception | Throw each exception type inside transaction | Rollback policy matches configuration |
| Caught exception | Catch error inside service and check rollback-only | No accidental commit of partial changes |
| Concurrency | Two requests concurrently update stock or version | Invariants remain valid after both finish |
| Outbox | Failure before commit and failure when publisher sends | Outbox does not exist on rollback; event retryable after commit |
| Idempotency | Send same key repeatedly, including concurrently | Only one business effect occurs |

### 11.1. Rollback Test Example

Suppose a use case decrements inventory and saves an order. The test can configure the order repository to throw an exception after inventory was updated. Once the service exits, read inventory in a fresh transaction and verify the value matches the initial quantity.

```java
@SpringBootTest
class PlaceOrderTransactionTest {
    @Autowired
    PlaceOrderService placeOrder;

    @Autowired
    InventoryRepository inventory;

    @MockBean
    OrderRepository orders;

    @Test
    void rollsBackInventoryWhenOrderSaveFails() {
        inventory.setAvailableQuantity(10L, 5);
        given(orders.save(any(Order.class)))
            .willThrow(new OrderPersistenceException("write failed"));

        assertThrows(OrderPersistenceException.class,
            () -> placeOrder.execute(commandFor(10L, 2)));

        assertEquals(5, inventory.getAvailableQuantity(10L));
    }
}
```

This is a sketch; real tests must ensure the inventory repository participates in the same transaction manager and uses a test database. If the test method itself is wrapped in a test-framework-managed transaction, pay attention to commit/rollback timing and how data is re-read. Mocking the order repository can trigger an exception before its SQL executes, yet the inventory update must still be a real database write to prove rollback.

### 11.2. Do Not Let Test Transactions Hide Bugs

Some frameworks automatically roll back test transactions after a test finishes. That does not prove the service itself rolls back at the right time. Design tests so the service is invoked through its proxy and state is read back in an independent transaction after the service finishes. `TestTransaction` or a separate transaction can be used depending on test setup.

### 11.3. Testing Race Conditions

Use a barrier or latch so two requests read initial state simultaneously before updating. After both complete, verify total reserved quantity does not exceed stock, no duplicate orders exist, and conflict errors map properly. Avoid `Thread.sleep` to guess execution timing because tests become flaky.

## 12. Common Mistakes

**Returning an error page while the transaction committed.** HTTP errors do not roll back databases. Ensure errors cross the transaction boundary before mapping to responses.

**Catching exceptions and returning normal failure outcomes.** Transactions can commit unless marked rollback-only. Let exceptions exit the transactional method or mark rollback explicitly.

**Putting transactions only on individual statements.** Multi-step use cases can leave earlier parts committed. Place transactions around the use case requiring atomicity.

**Assuming every exception rolls back.** Spring defaults to handling `RuntimeException` and `Error`; checked exceptions need explicit policy. Declare `rollbackFor` when needed.

**Swallowing database errors and keeping writing.** The transaction may already be rollback-only and the persistence context unsafe to continue. Roll back and start a fresh transaction if recovery is needed.

**Calling external services inside long transactions.** Emails, payments, and message brokers do not automatically roll back with the database. Use after-commit, outbox, or Sagas depending on delivery guarantees.

**Retrying all errors.** Business errors do not go away on retry; retrying writes can create duplicate effects. Classify errors and use idempotency.

**Using `REQUIRES_NEW` to save partial business data.** Independent transactions can commit even if the main one rolls back, producing inconsistent data. Use only when independence is an explicit requirement.

**Assuming a timeout means the server did not commit.** The response may have been lost after commit. Use idempotency keys or status-lookup endpoints to handle uncertain outcomes.

## 13. Error and Transaction Handling Checklist

When designing a use case with multiple data modifications, ask:

1. Which changes must succeed or roll back together?
2. Does the transaction boundary wrap the application use case?
3. Do all repositories share the same transaction manager and data source?
4. Which errors occur before writes, during writes, at commit, or after commit?
5. Do exceptions exit through the proxy to trigger rollback?
6. Do checked exceptions have appropriate `rollbackFor` declarations?
7. Does any `catch` block swallow exceptions and return normally after writes?
8. Do database constraints or concurrency controls protect invariants?
9. Are there external side effects needing outbox, after-commit, or Sagas?
10. Are retries bounded and applied only to transient errors?
11. Are repeated requests or uncertain timeouts protected by idempotency?
12. Do integration tests prove database state is restored upon failure?

## Conclusion

To ensure transactions leave no partial changes behind, place transaction boundaries around use cases, let errors pass through the transaction manager per rollback policy, and map to responses only after the transaction has finished. Controllers accept and answer requests; application services coordinate transactions; the business Model protects rules; repositories and databases execute consistent changes. External side effects require after-commit, outbox, or Sagas; retries require error classification and idempotency. Integration tests must verify that when any step fails, no portion of the transaction's data is committed unintentionally.
