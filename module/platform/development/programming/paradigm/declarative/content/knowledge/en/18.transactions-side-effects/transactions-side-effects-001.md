# Data-Reading Specifications and World-Changing Specifications

A program may need to answer a question about the current state, or request a change to the outside world. These two needs look similar in source code but have very different contracts. A read operation should describe the data to retrieve and avoid altering observable state. A write operation or command can update a database, send a message, call a payment service, send an email, or create a remote resource.

In declarative programming, a query typically describes **what data is needed**; a command or desired-state specification describes **what needs to be done or what state needs to be reached**. The engine may choose how to execute, optimize a query, or coordinate a controller, yet side effects still need to be managed explicitly.

This boundary relates to Command-Query Separation (CQS), CQRS, transactions, idempotency, and distributed error handling. Understanding these concepts helps design APIs, SQL, Java Streams, and controllers that are predictable, testable, and recoverable when a step fails.

## 1. Reading data and changing state are two different contracts

Command-Query Separation proposes distinguishing two kinds of operations:

- **Query:** returns information about the current state and does not alter the observable state of the system.
- **Command:** requests the system to change state; the primary outcome is that the change is accepted or completed.

Examples in a sales system:

| Need | Operation type | Example |
|---|---|---|
| View order details | Query | Fetch order by ID |
| Find orders in transit | Query | Filter by status and time |
| Create order | Command | Save a new order |
| Cancel order | Command | Transition status and release reservation |
| Send invoice by email | Command/side effect | Send request to email service |
| View wallet balance | Query | Read balance by account |
| Transfer money | Command | Debit and credit in a transaction workflow |

A command can still return data such as an ID, status, or processing result. The distinction is not "queries return values and commands do not"; the distinction is intent and impact on state.

### Example method names expressing the contract

~~~java
OrderDetails getOrder(OrderId id);       // Query
OrderId createOrder(CreateOrder command); // Command
void cancelOrder(CancelOrder command);    // Command
~~~

Method names help callers recognize whether they are reading or requesting a change. A method named `getOrder` that silently updates read status, sends an email, or writes a mandatory audit record breaks caller expectations.

## 2. What is a side effect?

A side effect is any change or interaction that a computation produces outside its return value. Side effects are not inherently bad; systems need side effects to persist data and interact with the outside world. The issue is placing them at the right boundary and making clear when they occur.

Common side effects:

- Writing or deleting data in a database.
- Sending an HTTP request or making an RPC call.
- Publishing a message to a broker.
- Sending an email, SMS, or push notification.
- Writing a file or updating object storage.
- Mutating a shared cache.
- Creating/deleting a cloud resource.
- Writing an audit log or emitting an operationally significant metric/event.
- Changing process state, locks, or shared resources.

Not every interaction carries the same level of criticality. Recording a metric may tolerate losing a few events; debiting an account requires stronger guarantees. The design must determine which side effects are mandatory to complete the use case and which merely support observability.

### Pure functions and functions with side effects

A pure function returns the same result for the same inputs and does not alter external state:

~~~java
BigDecimal calculateTotal(List<LineItem> items) {
    return items.stream()
        .map(item -> item.price()
            .multiply(BigDecimal.valueOf(item.quantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
~~~

The function above computes strictly from the data passed in. It is easy to test because it needs no database, network, or external clock.

A function with a side effect:

~~~java
void sendReceipt(Order order) {
    emailClient.send(
        order.customerEmail(),
        renderReceipt(order)
    );
}
~~~

The function's outcome depends on the email system, and the operation may have already occurred even if the caller receives a timeout or exception. Looking at the return value alone cannot tell for sure whether the email was sent.

A common architecture keeps pure business calculations at the core and gathers I/O at the edges:

~~~text
Input
  |
  v
Pure decision / domain calculation
  |
  v
Command plan
  |
  v
I/O adapters and side effects
  |
  v
External systems
~~~

This is often called functional core, imperative shell. The pure part decides what needs to be done; the outer layer executes operations and manages errors.

## 3. Declarative data-reading specifications

A declarative query describes the result set to retrieve without mandating step-by-step page reads, index scans, or table join order.

Example:

~~~sql
SELECT id, customer_id, total, created_at
FROM orders
WHERE status = 'PAID'
  AND created_at >= :from_time
ORDER BY created_at DESC;
~~~

The query specifies:

- Which columns to return.
- Filtering paid orders.
- Constraining by timestamp.
- Sorting results in descending chronological order.

The database optimizer can choose indexes, join strategies, scan methods, and the execution plan. The caller states the desired result; the engine decides how to fetch the data.

Such a query is usually considered a read operation. However, one should not infer that every statement starting with `SELECT` is completely free of side effects. Some databases allow functions with side effects, sequence advancement, locking clauses, or special extensions. The actual semantics of the statement and called functions must be evaluated.

### Queries can have cost without modifying data

A read-only query can still:

- Consume CPU, memory, I/O, and connection pool capacity.
- Hold a snapshot or lock depending on isolation and syntax.
- Invoke expensive functions.
- Write query logs or infrastructure-level audit records.
- Query another service via a foreign data wrapper or extension.

Therefore, "read-only" refers to the business data modification contract, not that the operation consumes zero resources or leaves no operational trace.

### Read-only transactions

In Spring, a read method can be marked:

~~~java
@Transactional(readOnly = true)
public OrderDetails getOrder(OrderId id) {
    return orderRepository.findDetails(id);
}
~~~

`readOnly` is a hint to the transaction infrastructure and persistence provider. Depending on the transaction manager, driver, and database, it may enable optimizations or place the transaction in read-only mode. This annotation should not be treated as a universal guarantee that every write statement is blocked. If writes must be prohibited, appropriate enforcement mechanisms must exist at the database or data-access layer.

## 4. World-changing specifications

A command describes a requested change. Example:

~~~java
public record CreateOrder(
    CustomerId customerId,
    List<CreateOrderLine> lines,
    String idempotencyKey
) {}
~~~

The command states that the system should create an order from a customer and line items. The handler determines the necessary steps:

1. Validate input data.
2. Check business rules.
3. Calculate totals.
4. Create the `Order` aggregate.
5. Persist the order.
6. Record events to be published.
7. Return the ID and acceptance status.

~~~java
@Transactional
public OrderId handle(CreateOrder command) {
    Customer customer = customerRepository
        .getRequired(command.customerId());

    Order order = Order.create(customer, command.lines());
    orderRepository.save(order);
    outboxRepository.save(
        OutboxMessage.orderCreated(order)
    );

    return order.id();
}
~~~

In this example, the database transaction ensures the `Order` change and the Outbox record are committed or rolled back together if they share the same transactional resource. Actual message publishing will be performed by another component after commit.

A command handler can use imperative code internally to execute the plan. Declarativeness lies in the input contract and business rules, not in forcing every I/O step to be written as a single declarative statement.

## 5. SQL queries and SQL commands

SQL has both data-reading and data-modifying operations:

| Statement | Common role | Effect |
|---|---|---|
| SELECT | Query | Read result set |
| INSERT | Command | Add rows |
| UPDATE | Command | Modify rows |
| DELETE | Command | Delete rows |
| MERGE | Command | Conditional merge |
| CREATE / ALTER / DROP | Schema administration command | Change database structure |

Read example:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = :account_id;
~~~

Modify example:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

The conditional `UPDATE` checks the balance directly in the database. The caller needs to check the affected row count to know whether the debit was accepted.

~~~java
int updated = jdbcTemplate.update(
    """
    UPDATE accounts
    SET balance = balance - ?
    WHERE account_id = ?
      AND balance >= ?
    """,
    amount,
    accountId,
    amount
);

if (updated != 1) {
    throw new InsufficientFundsException();
}
~~~

The condition and update are performed as a single database operation, avoiding the pattern of reading the balance first and writing a client-computed value without concurrency control.

### Locking queries are not like pure non-locking queries

`SELECT ... FOR UPDATE` typically acquires row locks to coordinate with other transactions. It does not update business columns immediately, but it alters lock state and affects concurrent transactions. This illustrates that data-level "reads" can carry concurrency impacts.

When designing queries, distinguish between:

- Regular reads.
- Reads inside a transaction with a snapshot.
- Reads with locks in preparation for an update.
- Reads that invoke functions or extensions with side effects.

## 6. Java Stream: read expressions and transformations should avoid side effects

Java Stream allows describing a data processing pipeline:

~~~java
List<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::displayName)
    .sorted()
    .toList();
~~~

The pipeline describes filtering, projection, sorting, and collecting data. Intermediate operations such as `filter`, `map`, and `sorted` are typically designed to derive results from a data source. They should be stateless and non-interfering: not modifying the source while the pipeline runs and not depending on shared mutable state.

Example to avoid:

~~~java
List<String> result = new ArrayList<>();

customers.parallelStream()
    .filter(Customer::isActive)
    .forEach(customer -> result.add(customer.displayName()));
~~~

Multiple workers can concurrently modify a non-thread-safe `ArrayList`. Result ordering is also not guaranteed to match source order when using `forEach` on a parallel stream.

Prefer using a collector:

~~~java
List<String> result = customers.parallelStream()
    .filter(Customer::isActive)
    .map(Customer::displayName)
    .toList();
~~~

If side effects are needed, place them at an explicit boundary and choose an appropriate API:

~~~java
List<Email> emails = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::email)
    .toList();

emailGateway.sendBatch(emails);
~~~

The stream produces the data to send; the gateway performs the side effect. This separation enables testing filtering and mapping without calling the email service.

### Lazy evaluation and side effects in pipelines

Intermediate stream operations are typically lazy. The pipeline only executes when a terminal operation is invoked. Consequently, placing side effects inside `map` or `peek` can make behavior depend on the terminal operation, short-circuiting, or how the engine executes.

Example:

~~~java
long count = customers.stream()
    .peek(customer -> auditLog.record(customer.id()))
    .count();
~~~

Do not rely on `peek` to guarantee auditing every element. Some implementations can optimize pipelines without iterating each element when the result can be deduced from source size; short-circuiting operations can also stop early. Mandatory side effects require an explicit loop or command with clear execution and error-handling contracts.

### Parallel streams are not a side-effect orchestration mechanism

Parallel streams suit independent, associatively combinable, order-independent computations. They do not automatically provide:

- Distributed transactions.
- Safe retries.
- Exactly-once guarantees.
- API rate limiting.
- Message delivery ordering.
- Rollback mechanisms for side effects that already occurred.

If a pipeline calls an API per element, use an executor or messaging workflow with explicitly designed concurrency limits, timeouts, retries, and observability.

## 7. How do transactions protect a group of changes?

A transaction groups multiple data operations into a logical unit. For database transactions, ACID properties are commonly used to describe guarantees:

- **Atomicity:** changes in the transaction are committed together or rolled back according to the transaction mechanism.
- **Consistency:** the transaction must preserve constraints/invariants enforced by the database and application.
- **Isolation:** concurrent transactions observe and affect each other according to the selected isolation level.
- **Durability:** once committed successfully, changes are stored durably according to the database's guarantees.

Example of transferring money between two accounts:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A'
  AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 'B';

COMMIT;
~~~

This is only a sketch. The application must verify affected row counts, confirm the destination account exists, handle errors, and ensure both statements belong to the same transaction. If any required step fails, the transaction must roll back.

### Transaction boundaries must encompass invariants

If the debit and credit occur in separate transactions, a failure between steps can break balance conservation. If both updates reside in the same database transaction, the database can roll back both when one fails.

Transaction boundaries should be chosen based on the invariants to protect, not merely by method count or repository call count.

### Isolation and contention

Two concurrent transactions can read the same value and both decide to update. Depending on the isolation level, the database may allow, lock, or detect conflicts.

Some anomalies:

- Dirty read: reading uncommitted data from another transaction.
- Non-repeatable read: the same row yields different results within one transaction.
- Phantom read: re-running a query with the same predicate sees a changed set of rows.
- Lost update: one update overwrites another transaction's update.

Optimistic locking with a version column, pessimistic locking, atomic updates, or higher isolation levels can be used depending on invariants and load. Choosing the strongest isolation level is not always best; contention, throughput, and retries must be evaluated.

## 8. Database transactions do not cover HTTP, email, or message brokers

A common design mistake is putting multiple side effects inside a `@Transactional` method and expecting everything to roll back together:

~~~java
@Transactional
public void placeOrder(Order order) {
    orderRepository.save(order);
    paymentClient.charge(order);
    emailClient.sendConfirmation(order);
}
~~~

If the email succeeds but the database commit fails, the email has already left the system. A database rollback cannot recall an email. Similarly, if the payment service already charged the card but the connection timed out before the caller received the response, the caller does not know for sure whether the payment succeeded.

Local transactions typically protect only resources participating in that transaction manager. An HTTP call does not automatically become a member of a database transaction.

### Risks of making network calls inside a transaction

Calling external services while holding a transaction open can:

- Prolong connection and lock hold times.
- Increase contention and timeouts.
- Couple database transaction duration to network latency.
- Cause unsafe retries when a remote side effect succeeded but the response was lost.
- Create inconsistent state between the database and external services.

When coordinating multiple systems, choose an appropriate consistency model rather than assuming a single `@Transactional` spans everything.

## 9. The dual-write problem and Transactional Outbox

Suppose after creating an order, the application must save the `Order` to the database and publish `OrderCreated` to a message broker.

A naive approach:

~~~java
@Transactional
public void createOrder(Order order) {
    orderRepository.save(order);
    messageBroker.publish(new OrderCreated(order.id()));
}
~~~

There are two failure orders:

- Publish first, database rolls back later: consumers receive an event for a non-existent order.
- Database commits first, publish fails: the order exists, but consumers never receive the event.

This is the dual-write problem: two independent systems must change without a shared atomic transaction.

### Outbox pattern

Transactional Outbox writes business data and an event record within the same database transaction:

~~~java
@Transactional
public OrderId createOrder(CreateOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);

    outboxRepository.save(
        OutboxMessage.pending(
            "OrderCreated",
            order.id().toString(),
            serialize(new OrderCreated(order.id()))
        )
    );

    return order.id();
}
~~~

If the transaction commits, both the `Order` and outbox record exist together. If it rolls back, neither exists.

An independent dispatcher reads unsent outbox records and publishes them to the broker:

~~~text
Command handler
      |
      v
Database transaction
  |             |
  v             v
Order row    Outbox row
  |             |
  +---- COMMIT -+
                |
                v
          Outbox dispatcher
                |
                v
            Message broker
                |
                v
              Consumer
~~~

Outbox solves atomicity between business data and event-publishing intent within the same database. It does not make publishing and marking as sent an atomic transaction with the broker.

### Why do consumers still need idempotency?

The dispatcher can publish successfully and then crash before marking the outbox record as sent. Upon restart, it may publish the message again. This is at-least-once delivery in many common designs.

Consumers should store processed event IDs or use a unique-key write so the same event is not applied twice to business state.

Outbox can be implemented via polling or change data capture. Retry logic, event ordering, partition keys, retention, and cleanup of processed records must be defined.

## 10. Idempotency: repeating commands without duplicating side effects

An idempotent operation produces the same final effect whether executed once or multiple times with the same identifier/request. Mathematically, an idempotent transformation $f$ satisfies $f(f(x)) = f(x)$.

For example, setting a resource's status to `ACTIVE` can often be idempotent:

~~~http
PUT /resources/123
Content-Type: application/json

{ "desiredStatus": "ACTIVE" }
~~~

Resending the same request can keep the resource in `ACTIVE` without creating a duplicate resource.

Conversely, a "increase balance by 100" command is not idempotent if executing twice adds 200. A "set balance to 500" command may be idempotent in final value, yet audit, versioning, and concurrency still need consideration.

### Idempotency keys

For order creation or payment operations, clients can send an idempotency key:

~~~http
POST /payments
Idempotency-Key: checkout-7f83a
Content-Type: application/json

{
  "orderId": "order-104",
  "amount": 125000
}
~~~

The server stores the key along with the processing result. If the same key is sent again, the server returns the stored result or continues tracking the existing processing state instead of creating a new charge.

An idempotency design must specify:

- Is the key scoped per tenant, user, or endpoint?
- How long is the key retained?
- What error is returned if the same key is sent with a different payload?
- How are two concurrent requests with the same key serialized?
- How is an in-progress result represented?
- When downstream times out, can the key be used to look up status?

Do not rely solely on in-memory caches for idempotency if requests can hit multiple instances or servers can restart. A shared store with a unique constraint or atomic claim mechanism is usually required.

## 11. Retries are only safe when post-failure state is understood

A timeout does not prove an operation failed. The server may have executed the side effect while the response was lost in transit.

Example:

~~~text
Client sends charge request
          |
          v
Payment service charges card
          |
          v
Response is lost
          |
          v
Client sees timeout
~~~

If the client resends a command without an idempotency key, the customer can be charged twice.

### Error classification

| Error type | Common handling |
|---|---|
| Validation error | Do not retry; fix input data |
| Authentication/authorization error | Do not auto-retry unless credentials/permissions changed |
| Conflict/version mismatch | Re-read state, recompute, or report conflict |
| Rate limit | Retry per guidance/backoff and limits |
| Timeout with unknown side-effect outcome | Look up by idempotency key or business state |
| Transient error before request is sent | May retry with bounds |
| Permanent downstream error | Stop, report error, and handle per business rules |

### Exponential backoff and jitter

Immediate repeated retries can further overload a failing service. Exponential backoff progressively increases wait time; jitter adds randomness so multiple clients do not retry at the exact same instant.

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + jitter
~~~

Attempt count and total duration must be bounded. Retry policies should live at a layer with sufficient visibility into idempotency and business state, avoiding nested retries across multiple layers that amplify requests exponentially.

## 12. Sagas when a business flow spans multiple services

If a process must update multiple independent systems, a single database transaction cannot roll back every system. A Saga splits the process into local steps, each committing within its own system. When a later step fails, the workflow can run compensating actions for completed steps.

Order placement example:

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Charge payment
    |
    v
Arrange shipment
    |
    v
Order completed
~~~

If charging payment fails after reserving inventory, the saga can release the inventory reservation. If arranging shipment fails after charging, the business flow can refund the payment and release the reservation.

Compensating actions do not roll back time. An email already sent cannot be "unsent"; a refund is a new transaction offsetting the charge. Compensation can fail and also requires retries, idempotency, and monitoring.

### Orchestration and choreography

- **Orchestration:** a coordinator tracks saga state and decides the next step.
- **Choreography:** services react to each other's events without a central coordinator.

Orchestration usually makes the overall flow and state easier to see; choreography reduces dependence on a central coordinator but can scatter business flows and make tracing harder. Choose based on step count, observability requirements, evolvability, and coordination complexity.

### Saga state machine

A saga should have explicit states:

| State | Meaning |
|---|---|
| STARTED | Process initialized |
| INVENTORY_RESERVED | Inventory reserved |
| PAYMENT_CHARGED | Payment succeeded |
| SHIPMENT_REQUESTED | Shipment requested |
| COMPLETED | Process finished |
| COMPENSATING | Executing compensating actions |
| COMPENSATED | Compensatable steps compensated |
| FAILED_MANUAL_REVIEW | Requires intervention because auto-recovery is impossible |

Durable state allows recovering the process after restarts and investigating which steps occurred.

## 13. CQS and CQRS are related but not synonymous

Command-Query Separation is an operation-level design principle: queries read, commands mutate state.

CQRS (Command Query Responsibility Segregation) is an architecture separating the command-handling model from the query-serving model. The two models can share a database or use separate stores; CQRS does not mandate event sourcing.

Example:

~~~text
                 Commands
                    |
                    v
              Command model
                    |
                    v
              Write database
                    |
                    v
                 Events
                    |
                    v
             Projection updater
                    |
                    v
               Read model
                    |
                    v
                  Queries
~~~

The command model is optimized for invariants and business updates. The read model is optimized for querying, searching, or UI display. When read models update asynchronously, eventual consistency can arise.

CQRS is unnecessary for every CRUD application. If write and read models are simple, sharing a database and model may be easier to maintain. CQRS is useful when read/write needs diverge significantly, read models require specialized structures, or update workflows emit rich events.

## 14. Eventual consistency and read-after-write

When a command writes to a write model and projections update a read model asynchronously, a query immediately after the command may not see the new data yet.

Example:

1. Client sends a command to create an `Order`.
2. Write database commits the `Order`.
3. Event is published.
4. Projection consumer updates the read database.
5. Client queries the `Order` list before step 4 finishes.

The query result may not yet display the newly created `Order`.

The API must declare its semantics:

- Does the command response confirm acceptance or commit?
- Does the query read from a primary or a replica?
- What is the expected lag of the read model?
- Can the client wait until the projection catches up?
- Can command status be queried via an operation ID?

### Ways to handle read-after-write

- Return the newly created data in the command response so the client need not query immediately.
- Read from the write model/primary for a short window if read-your-writes is required.
- Return an operation ID and let the client poll status.
- Use a version/sequence token to identify which event the read model has processed up to.
- Design the UI to indicate syncing state.

Do not promise strong consistency if queries actually read from replicas or asynchronously updated projections.

## 15. Desired state can also lead to side effects

In declarative configuration systems, users can declare a desired state:

~~~yaml
deployment:
  name: order-api
  replicas: 4
  image: example/order-api:v3
~~~

The controller reads desired state and actual state, then creates or deletes pods, updates workloads, or calls infrastructure APIs to converge.

Key points:

- A desired-state document describes the target, not a history of executed steps.
- The controller may reconcile multiple times.
- Side effects must be idempotent or able to detect already-applied state.
- A reconciliation pass may halt mid-way; the next pass must resume safely.
- Multiple controllers need clear ownership boundaries to avoid overwriting each other.

For example, the requirement "ensure four replicas exist" can be fulfilled by creating one pod if three exist, or deleting one if five exist. The controller does not need the user to specify "create fourth pod" or "delete fifth pod."

### Reading state and applying changes

A reconciliation loop typically has:

~~~text
Read desired state
       |
       v
Read actual state
       |
       v
Compute difference
       |
       v
Plan allowed changes
       |
       v
Apply side effects
       |
       v
Observe actual state again
~~~

Reading desired/actual state is a query. Creating resources or changing configuration is a command/side effect. Separating the two enables testing diff computation independently of execution adapters.

## 16. Designing APIs that separate queries and commands

A clear API separates read endpoints from change-requesting endpoints:

~~~http
GET /orders/104
~~~

Returns a representation of the order. A `GET` request should not trigger business mutations such as charging payment or canceling reservations.

~~~http
POST /orders
Idempotency-Key: order-create-abc
Content-Type: application/json

{
  "customerId": "customer-7",
  "lines": [
    { "productId": "book-3", "quantity": 2 }
  ]
}
~~~

`POST` requests order creation and can produce side effects. The server must validate, check authorization, apply idempotency, and return an appropriate result.

~~~http
GET /operations/order-create-abc
~~~

This endpoint can report whether the command was accepted, is in progress, succeeded, or failed if the command executes asynchronously.

### HTTP methods and side-effect contracts

HTTP defines `GET` as semantically safe: the client does not request a resource state change. `GET` may still produce infrastructure logs, metrics, or cache bookkeeping; that does not make it a business command. Do not use `GET` to perform actions like sending emails, creating orders, or debiting funds.

`PUT` is usually designed to be idempotent regarding target resource state; `POST` is not idempotent by default. However, exact behavior depends on the API contract and implementation. If clients need to retry `POST`, provide an idempotency key or equivalent duplicate-prevention mechanism.

## 17. Testing queries and commands differently

Queries and commands need distinct testing strategies because their contracts differ.

### Query testing

- Correct dataset and filter conditions.
- Correct projection, sorting, pagination, and null semantics.
- Does not modify business data.
- Access control and tenant isolation handling.
- Execution plan/index checks for critical queries.
- Snapshot/consistency checks when queries run inside transactions.
- Sensitive data is not over-returned.

### Command testing

- Input preconditions and invariants are validated.
- Transactions commit or roll back properly.
- No side effects occur when validation fails.
- Idempotency keys prevent duplicate operations.
- Retries do not duplicate side effects.
- Events/outbox records are written within the business transaction.
- Downstream errors are represented and recovered per policy.
- Compensation and saga state update correctly.

### Testing query and command separation

A useful test snapshots business state before and after a query:

1. Create fixtures.
2. Invoke the query.
3. Re-read data from an independent source.
4. Assert no out-of-contract business changes occurred.

For commands:

1. Send the command.
2. Verify post-commit state.
3. Resend the same command/key.
4. Verify no unexpected extra effects occur.
5. Simulate timeouts or crashes at boundary points.

Do not merely mock every repository and HTTP client and claim transactions work. Integration tests against a real database or transaction manager are needed for critical invariants.

## 18. Observing and operating side effects

Side effects need tracking to know whether they were requested, executed, failed, or awaiting retry.

Useful information:

- Command ID and idempotency key.
- Aggregate/resource ID.
- Correlation ID and causation ID.
- Side effect or event name.
- Status: pending, in-progress, succeeded, failed, or compensating.
- Retry count and next retry timestamp.
- Downstream service and latency.
- Transaction outcome.
- Outbox lag and unpublished record count.
- Saga age and current step status.

Do not log secrets, tokens, or sensitive payloads. Log hashes, reference IDs, and minimal metadata for investigation.

### Recommended metrics

| Metric | Question answered |
|---|---|
| Query latency | How long do queries take? |
| Command success/failure rate | How many commands complete? |
| Transaction rollback rate | How many transactions roll back? |
| Retry count | How often must the system retry? |
| Duplicate command count | How many duplicate requests are detected? |
| Outbox pending age | How old is the oldest unpublished event? |
| Consumer lag | How far behind is the read model or consumer? |
| Saga stuck count | Are any workflows stuck in intermediate states? |

Metrics help detect issues; tracing and logs with correlation IDs help follow a command across multiple services.

## 19. Common design mistakes

### Queries with hidden business side effects

For example, an order-viewing endpoint that sends an email or updates status. Callers cannot safely retry or cache queries if each read can alter the world.

### Treating a database transaction as a system-wide transaction

Database rollback does not undo HTTP requests, emails, or already-sent messages. Use outbox, sagas, or suitable coordination mechanisms.

### Retrying non-idempotent commands

Timeouts can occur after side effects have completed. Use idempotency keys, deduplication, or operation state to avoid duplicate execution.

### Using side effects inside Java Stream pipelines

Lazy evaluation, short-circuiting, and parallel execution make side-effect counts and ordering unpredictable. Separate transformations from I/O.

### Holding transactions open while waiting on the network

This increases lock and connection hold times without creating atomicity between the database and external services.

### Adopting CQRS prematurely

Splitting write/read models increases component count, eventual consistency, and operational overhead. Apply it only when genuinely warranted.

### Not declaring query consistency

Clients may query immediately after a command and hit a stale replica. The API must document read-after-write behavior and processing states.

### Lacking recovery state

A multi-step workflow without persisted intermediate state is hard to resume after crashes and obscures which side effects completed.

## 20. Process for designing a use case with both reads and writes

When analyzing a business flow, you can follow this sequence:

1. List questions to answer and separate queries from commands.
2. Identify the business state the command is allowed to change.
3. Write down invariants that must always hold.
4. Identify pure calculations testable independently.
5. Choose transaction boundaries covering invariants within the same resource.
6. List out-of-database side effects and when they are emitted.
7. For dual writes, consider a transactional outbox.
8. For retryable requests, design idempotency keys and deduplication.
9. Across multiple services, define sagas/compensation and recovery states.
10. Declare read-model consistency and how clients observe progress.
11. Design tests for success, failure, timeout, retry, and duplicates.
12. Add logs, metrics, and tracing to monitor side effects.

A decision flow:

~~~text
Use case
   |
   v
Only reading data?
   | Yes
   v
Query contract, no business state mutation

   No
   |
   v
Need to change state?
   |
   v
Command + validation + transaction boundary
   |
   v
Side effects in other systems?
   | No
   +----> Commit local transaction
   |
   Yes
   |
   v
Outbox / idempotency / saga / compensation
   |
   v
Observe and recover
~~~

## Conclusion

Queries describe data to read and should preserve a contract of not mutating business state. Commands describe a requested change and require clearly defined invariants, transaction boundaries, and side effects. SQL optimizers can choose how to execute queries; Java Streams can describe data transformations, yet side effects in pipelines are vulnerable to lazy and parallel execution. Database transactions protect only participating resources—they do not automatically roll back HTTP calls, emails, or message brokers. Outbox records event-publishing intent in the same transaction; idempotency makes retries safe; sagas coordinate distributed steps with compensating actions; CQRS separates read and write models when demand justifies it. Clearly distinguishing queries, commands, and side effects makes systems easier to test, observe, and recover.
