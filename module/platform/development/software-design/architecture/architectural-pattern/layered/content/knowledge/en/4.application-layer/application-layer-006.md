# Choosing Transaction Boundaries, Preventing Duplicate Processing, and Defining Result Contracts

This lesson belongs to the **Application Layer** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **learning software organization with layered architecture** curriculum. The application layer orchestrates use cases: it combines business components, data access, and services needed to fulfill a request. When a use case writes data, three decisions directly affect reliability: where a transaction begins and ends, how retried requests are handled, and how outcomes are represented to callers.

These three decisions are closely connected. Transaction boundaries define which data changes must succeed or fail together. Duplicate-processing protection safeguards the system when clients retry or resend requests. The result contract states whether the use case completed, was rejected by business rules, or hit an unexpected error. In Java/Spring applications, these decisions are usually expressed across application services, transaction managers, repositories, and adapters such as HTTP controllers or CLI handlers.

After this lesson, you will be able to choose transaction boundaries suited to a use case, explain why checking before writing is insufficient against concurrent requests, design an idempotency key, and build a result contract independent of HTTP or a specific framework.

## 1. Three Problems to Solve Together

Suppose a customer submits an order placement request. The application needs to check order eligibility, create the order, write order lines, update inventory quantities, and notify the shipping component. Looking at each operation in isolation risks accidentally leaving an order without all its lines, deducting inventory without creating an order, or sending a notification even though the data persistence transaction rolled back.

Distinguish three questions:

| Decision | Question | Goal |
|---|---|---|
| Transaction boundary | Which data changes must commit or roll back together? | Keep state consistent |
| Duplicate-processing prevention | If the same request arrives again due to timeout, retry, or repeated clicks, what happens? | Avoid duplicate side effects and return a consistent result |
| Result contract | Which business outcomes and errors does the caller receive? | Help each adapter respond properly without knowing internal details |

Do not treat these three parts as utilities bolted on after writing the use case. They need to be designed directly around the guarantees the use case promises.

## 2. Choosing Transaction Boundaries Around a Use Case

### A Transaction Is an Atomic Unit of Data Change

A database transaction groups a set of read/write operations into one unit. For relational ACID transactions, the properties are commonly described as:

- **Atomicity:** either all changes in the transaction are committed, or those changes are rolled back.
- **Consistency:** a transaction moves data from one valid state to another valid state according to constraints enforced by the system.
- **Isolation:** concurrent transactions are isolated according to the configured isolation level; how well interleaved reads/writes are prevented depends on the database engine and isolation level.
- **Durability:** after a successful commit, data is durably persisted as guaranteed by the database engine.

Transactions do not automatically make every business rule correct. For example, two concurrent requests both reading one remaining item and both deducting inventory can oversell stock unless operations use locking, atomic conditional updates, or appropriate isolation. Transactions must be combined with constraints, optimistic/pessimistic locking, or conditional update statements depending on the problem.

### Boundaries Are Usually Placed at the Application Service

A practical principle is placing the transaction boundary around **a use case that requires data consistency**. The application service knows which steps together form the use case's outcome, making it the right place to start and end the transaction.

For example, `PlaceOrderService` may need to save the order, order lines, and an outbox record within the same transaction. If any required write operation fails, all of those changes must roll back. The controller only receives the request and invokes the use case; the repository only performs persistence operations. Letting each repository method open an independent transaction could allow part of the use case to commit before another part fails.

```java
@Service
public class PlaceOrderService {
    private final CustomerRepository customers;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(CustomerRepository customers,
                             OrderRepository orders,
                             OutboxRepository outbox) {
        this.customers = customers;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        var customer = customers.findActiveById(command.customerId());
        if (customer.isEmpty()) {
            return new PlaceOrderResult.CustomerUnavailable();
        }

        var decision = Order.place(customer.get(), command.productIds());
        if (decision instanceof Order.Decision.Rejected rejected) {
            return new PlaceOrderResult.Rejected(rejected.reason());
        }

        var order = ((Order.Decision.Accepted) decision).order();
        orders.save(order);
        outbox.save(OutboxMessage.orderPlaced(order));
        return new PlaceOrderResult.Created(order.id(), order.status());
    }
}
```

This is a structural illustration; domain and repository types are abbreviated. Database changes from `orders.save` and `outbox.save` participate in the same transaction if they share the same transaction manager and database. Business-rejected outcomes are returned before writing data so the transaction can finish normally without altering state.

### Transactions Should Not Span Everything

A long transaction increases how long connections, locks, and resources are held, while raising the risk of deadlocks or contention. In particular, avoid keeping a database transaction open while calling a slow HTTP service, waiting on user input, uploading files, or sending emails. A database cannot roll back a sent email or an operation on a remote service.

Identify what must be atomic within a single resource first. With a database transaction, local changes and an outbox record can commit together; a worker dispatches the message after commit. If a workflow must coordinate multiple independent services, consider a saga, compensating actions, or a stateful workflow rather than assuming a standard `@Transactional` covers every service.

### How `@Transactional` Works in Spring

Spring commonly applies transactions via proxies or weaving. When a call passes through the proxy, a transaction is opened or joined per propagation settings, then committed or rolled back when the method finishes. Several points to understand clearly:

- `Propagation.REQUIRED` is the common default: join an existing transaction or create a new one if none exists.
- `readOnly = true` is a hint/optimization setting for read transactions depending on the provider; it is not an absolute safeguard preventing all write statements.
- By Spring's common default, `RuntimeException` and `Error` trigger rollback; checked exceptions do not automatically roll back unless `rollbackFor` is configured accordingly.
- Calling another `@Transactional` method in the same object via self-invocation usually bypasses the proxy, so the annotation on the called method may not take effect as expected.
- A transaction is bound to the execution thread and transaction manager; it does not propagate by default to a new thread or `@Async` task.

Therefore, placing the annotation on every method does not guarantee the right boundaries. Inspect actual call paths, the transaction manager in use, and the exception types that may escape the method.

### Choosing a Just-Enough Scope

| Scenario | Typically Appropriate Approach |
|---|---|
| A use case writing multiple tables in the same database | One transaction at the application service covering the changes that must be atomic |
| A read-only query | A read transaction with `readOnly = true` can be used if appropriate for the provider and consistency needs |
| A task with multiple independent steps resumable after failure | Split into stateful steps with explicit commit boundaries |
| Calling an API/email after persisting data | Commit data first; use an outbox or controlled retry mechanism for the external task |
| Multiple services with separate databases | Consider a saga or workflow; local transactions do not provide cross-service atomicity |

## 3. Preventing Duplicate Processing on Client Retries

### Why Can a Request Arrive Multiple Times?

A client sends a request and does not receive a response in time. That does not tell the client whether the server never processed it or finished processing while the response was lost. The client may retry; proxies, message brokers, or users may also resend it. For read operations, duplicates usually cause no state changes. For operations like creating an order, charging payment, registering, or deducting stock, duplicates can produce unintended side effects.

**Idempotency** is the property that repeating the same operation with the same request identifier produces no additional side effects after the first execution; the system typically returns the stored result or an equivalent result. This is a guarantee at the business operation level, not that every statement in the system naturally runs only once.

For example, the client generates a random `Idempotency-Key` for one user payment confirmation attempt. If the request times out and the client resends with the same key, the server recognizes it as the same logical operation. If the user intentionally initiates a new payment, the client must generate a new key.

### Designing an Idempotency Key

A useful key needs a clear scope and retention window:

- The key is generated for one logical operation, usually by the client or receiving adapter before the first attempt; every retry of that operation reuses the key.
- Key scope should be tied to the tenant/caller and operation type, such as `(tenant_id, operation, idempotency_key)`, to avoid collisions across different users or endpoints.
- Store a fingerprint/hash of the normalized payload. If the same key arrives with a different payload, return a conflict error instead of mistakenly replaying the old result.
- Store enough of the result to replay per the contract, along with the resource identifier or completion state. Do not store secrets or unnecessary sensitive data.
- Define a key retention period aligned with the retry window and business requirements. Deleting keys too early can let an old request cause side effects again.

An example idempotency table might contain:

| Field | Purpose |
|---|---|
| `tenant_id`, `operation`, `idempotency_key` | Unique key within the chosen scope |
| `request_hash` | Detects the same key with a different payload |
| `state` | Status such as PROCESSING or COMPLETED if the model needs to expose in-flight status |
| `result_type`, `result_payload` | Stored business outcome for replay |
| `resource_id`, `created_at`, `expires_at` | Links to the resource and manages retention lifetime |

A database unique constraint on the key tuple is an essential component. Merely running a `SELECT` to check that the key does not exist before an `INSERT` is insufficient: two concurrent requests can both read no record and both start processing.

### Handling Races Atomically

For changes within the same database, a common pattern is using an insert-if-absent operation backed by a unique constraint to claim processing rights for the key. Within the same transaction, the system:

1. Authenticates the caller and validates request syntax/format.
2. Computes the payload fingerprint and attempts to insert the idempotency record under the unique key.
3. If the insert succeeds, the current request is the first processor; execute the use case.
4. Writes business changes, outbox records if any, and the idempotency result in the same transaction.
5. Commits everything together. If the transaction rolls back, the claim record and business changes roll back as well.
6. If the record cannot be inserted because the key already exists, reads the existing record: if the payload hash differs, return a key conflict error; if a completed result exists, replay that result.

An implementation on PostgreSQL can use `INSERT ... ON CONFLICT DO NOTHING` rather than relying on catching a unique violation exception inside a transaction already marked rollback-only. Locking and isolation details must be verified for the specific database. When two requests race for the same key, the unique constraint forces them to coordinate; the losing request is only decided after the winning request's outcome commits or rolls back.

If the design splits claiming into a separate committed transaction holding a `PROCESSING` state, it must add a lease/timeout, recovery when a worker crashes, and rules for requests arriving while processing is underway. A `PROCESSING` record must never remain stuck forever and render the key unusable. With a single-transaction model spanning the claim, business changes, and result, uncommitted intermediate state typically does not need to be visible to other requests.

### Idempotency Does Not Replace All Data Protections

An idempotency key solves identifying the same logical request. It does not replace:

- Unique constraints for data that must be unique by business rules, such as an invoice number or an external payment transaction.
- Authentication and authorization checks on every request.
- Concurrency control on resources, such as deducting stock with conditional statements or optimistic locking.
- Consumer deduplication when messages are delivered at least once.

A client might accidentally generate a new key on every retry; the server then treats them as distinct operations. Therefore, the API contract must clearly instruct clients to keep the same key across retries of the same operation. For financial operations, business keys and reconciliation with the payment provider are also needed; an application-level key alone is not enough for the whole system.

## 4. Designing the Use Case Result Contract

### Business Outcome Differs from HTTP Response

An application service should return an outcome meaningful to the use case. It should not return `ResponseEntity`, HTTP status codes, servlet objects, `CommandLineRunner`, or GUI widget types. Adapters in the presentation layer translate that outcome into channel-specific formats.

A result contract typically needs to represent:

- Success and data needed for the next step, such as order ID and status.
- Predictable business rejections, such as customer unavailable or item not orderable.
- Not-found or state conflict outcomes when they are part of the use case contract.
- Technical or unexpected errors, usually represented by exceptions and handled at an appropriate boundary.

Not every system needs a generic `Result` type. You can use a sealed interface, dedicated data types, intentional business exceptions, or another convention. What matters is that callers can distinguish expected outcomes from unexpected failures.

### Example Result Contract Using a Sealed Interface

With Java supporting sealed types, a closed set of outcomes can be defined:

```java
public sealed interface PlaceOrderResult {
    record Created(UUID orderId, OrderStatus status)
            implements PlaceOrderResult {}

    record CustomerUnavailable()
            implements PlaceOrderResult {}

    record Rejected(OrderRejectionReason reason)
            implements PlaceOrderResult {}
}
```

Callers can handle each case explicitly. An HTTP controller can map `Created` to `201 Created`, `CustomerUnavailable` to `404` or an agreed business code, and `Rejected` to `409` or an appropriate validation response. A CLI can print a corresponding message and return an exit code. A GUI can show a notification or navigate screens. Application does not have to know those presentation choices.

```java
return switch (result) {
    case PlaceOrderResult.Created created ->
            ResponseEntity.created(orderUri(created.orderId()))
                    .body(toResponse(created));
    case PlaceOrderResult.CustomerUnavailable ignored ->
            ResponseEntity.notFound().build();
    case PlaceOrderResult.Rejected rejected ->
            ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(toErrorResponse(rejected.reason()));
};
```

This illustrates how an HTTP adapter maps the contract; exact status codes must follow the product's API contract. If using a Java version that does not yet support pattern matching for switch as shown above, `instanceof` or a visitor can be used.

### Expected Outcomes vs. Exceptions

A helpful rule of thumb:

- Use explicit business outcomes for expected situations where the caller needs to decide the next step, such as rejection due to current state.
- Use exceptions for technical errors or errors that cannot be handled as normal outcomes, such as database unavailable, internal serialization failure, or unexpected invariant violations.
- Never swallow exceptions and return `null` or a fake success result.
- Never let internal exception messages become public user-facing messages.

This boundary depends on use case semantics. For example, "order not found" may be a normal result of a search query; in an operation requesting cancellation of an order that must exist, it may be represented as an explicit rejection outcome. Pick a consistent convention and document it in the contract.

### How Return Values Affect Commit/Rollback

In Spring, returning a `Result`-type object from a `@Transactional` method does not automatically roll back the transaction. If the method returns `Rejected` after writing some data, the transaction will normally commit unless an appropriate exception is thrown, the transaction is marked rollback-only, or explicit control is used.

Therefore:

- Check rejection conditions before writing whenever possible.
- If a rejection happens after data has been modified and those changes must not persist, roll back explicitly: throw an exception configured for rollback, use `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` when truly needed, or manage the transaction with `TransactionTemplate` for clearer control.
- Do not use exceptions for every business branch just to trigger rollback; exceptions can obscure control flow and generate noisy logs. Choose outcomes vs. exceptions based on the contract, then define transaction behavior explicitly.

A result is only considered successful after the transaction commits successfully. Spring's transaction interceptor performs the commit when the proxied method call finishes; commit errors can occur after the method body has already constructed the result object. The adapter receives the result from the proxy call after the interceptor completes, so it still needs to treat commit failures as use case execution failures.

## 5. Combining Idempotency, Transactions, and Result Contracts

An order-creation flow can combine all three parts as follows:

```mermaid
flowchart TD
    Request[Request + Idempotency-Key]
    Validate[Validate caller, syntax, and fingerprint]
    Claim[Claim key via unique constraint]
    Existing{Key already exists?}
    Same{Payload hash matches?}
    Replay[Replay stored result]
    Conflict[Return key conflict]
    Execute[Execute use case in transaction]
    Persist[Persist order, outbox, and result]
    Commit[Commit transaction]
    Response[Adapter converts result to HTTP / GUI / CLI]
    Request --> Validate --> Claim --> Existing
    Existing -- Yes --> Same
    Same -- Yes --> Replay --> Response
    Same -- No --> Conflict --> Response
    Existing -- No --> Execute --> Persist --> Commit --> Response
```

For this diagram to hold under concurrency, the claim step must be an atomic operation protected by a unique constraint; a read before write is not enough. Under the same-transaction model, business changes and the idempotency result commit together. If commit fails, no successful result is stored for replay. A subsequent retry request can win the claim and re-execute the use case.

The stored result for replay should be the use case's stable contract or a versioned representation of it. Storing only a raw HTTP response couples idempotency logic tightly to a single adapter. You can store `result_type`, result fields, and version; HTTP/GUI/CLI then converts that outcome into its appropriate presentation. If the same key is only supported within a single endpoint, storing a normalized endpoint-contract response can also be reasonable, provided the scope is documented clearly.

## 6. External Side Effects and Transactional Outbox

Suppose after creating an order, the application must publish `OrderPlaced` to a message broker. If the message is sent before committing the database, consumers may receive an event for an order that ultimately rolls back. If the database commits first and then the message is sent, the application could crash between the two steps and the message would never be sent.

**Transactional outbox** closes this gap by writing an event record to an outbox table in the same transaction as the business changes. A separate process reads committed records and sends them to the broker; after sending, it marks them or advances a checkpoint. Thus, creating data and recording the intent to emit an event share the same commit boundary.

An outbox typically provides at-least-once delivery; it does not by itself guarantee consumers process messages only once. A worker may publish successfully and crash before marking the record sent, leading to redelivery. Consumers must be idempotent or store processed message IDs in the same transaction as consumer state changes. If per-aggregate ordering is required, add a partition/key or sequence and ordering rules.

Do not arbitrarily send emails or call payment APIs inside a database transaction expecting rollback to undo them. Distinguish local data that can roll back from side effects on external systems. For payments, a stateful workflow is usually needed, along with an idempotency key sent to the provider if supported, and a reconciliation/compensation process when outcomes are ambiguous.

## 7. Testing Use Case Guarantees

Testing should focus on observable behavior, especially mid-flight failures and concurrent requests.

| Guarantee | Recommended Test | What to Verify |
|---|---|---|
| Atomic transaction | Induce failure after saving partial data | No partial changes remain after rollback |
| Use case boundary | Invoke use case through Spring proxy with test database | Repositories participate together in the transaction per desired config |
| Sequential idempotency | Send twice with same key and payload | Only one resource created; second call receives stored result |
| Concurrent idempotency | Send multiple requests in parallel with same key | Unique constraint/atomic claim prevents duplicate processing |
| Key conflict | Reuse same key with different payload | Second request rejected per contract |
| Result contract | Test every success and business rejection branch | Adapter maps each outcome properly; application has no HTTP dependency |
| Outbox | Commit successfully and simulate worker redelivery | Events are not lost; consumers tolerate duplicate delivery |

With Spring, integration tests using a real database or Testcontainers verify transactions and unique constraints far closer to production behavior than mock repositories. Concurrency tests should fire multiple requests genuinely in parallel and verify final record/side-effect counts. A sequential test run twice is insufficient to prove protection against race conditions. Also test transaction rollback configuration for checked exceptions if the use case can throw them.

## 8. Common Mistakes

1. **Each repository commits part of the use case on its own.** When a later step fails, data committed in an earlier step remains. Place the transaction around the group of changes that must be atomic.
2. **Keeping transactions open while calling remote services.** This holds connections/locks too long and does not provide cross-system atomicity. Use an outbox or an appropriate workflow.
3. **Checking keys only with a SELECT query.** Two concurrent requests can both pass the check. A unique constraint and atomic claim operation are required.
4. **Generating a new key on every retry.** The server cannot recognize it as the same operation. Clients must keep the key until a definitive outcome is received or the retry window expires.
5. **Reusing the same key for a different payload.** This can replay the wrong result. Store a fingerprint and reject key conflicts.
6. **Assuming returning `Result.Error` automatically rolls back.** Spring normally commits if the method returns normally. Explicitly decide which changes need rollback.
7. **Returning HTTP status codes from application services.** This forces the use case to know the transport protocol. Return business outcomes and let adapters map them.
8. **Assuming an outbox guarantees exactly-once delivery.** Workers or brokers can redeliver. Consumers still need safe duplicate handling.

## 9. How to Make Decisions

When designing a use case, proceed in this order:

1. Identify which state must remain consistent if the use case succeeds; group those database operations into a short, clear transaction.
2. List side effects outside the database; move them to an outbox or a workflow with retry/compensation if needed.
3. Determine whether requests can be retried or duplicated. For critical state-changing operations, define key scope, fingerprint, retention period, and race handling.
4. List the business outcomes callers need to distinguish; create a stable result contract independent of HTTP/GUI/CLI.
5. Define which failures are business outcomes and which are exceptions; specify which branches commit and which roll back.
6. Test success, rejection, mid-flight failure, sequential retries, and concurrent requests.

For example, with `PlaceOrder`, a design might use one transaction to save the order, order lines, and outbox; a unique key so one confirmation creates only one order; and `PlaceOrderResult` to represent `Created`, `CustomerUnavailable`, or `Rejected`. The HTTP controller translates outcomes into status/JSON, while a CLI translates them into messages/exit codes. If the database fails, the exception crosses the transaction boundary to roll back; if a client retries with the same key after a timeout, the server returns the stored result instead of creating a second order.

Transaction boundaries, idempotency, and result contracts form the reliability guarantees of the application layer. Choosing the right boundaries keeps data from being half-written; recognizing duplicate requests makes retries safe; and clear contracts let multiple communication channels share one use case without dragging presentation details into business logic.
