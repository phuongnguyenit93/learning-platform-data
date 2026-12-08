# Business Invariants That Must Be Protected Inside a Transaction

An operation in an MVC application often involves multiple related steps: validating business conditions, reading data, mutating the state of one or more objects, persisting results, and building a response for the user. If one write step succeeds while the next fails, data can fall into an invalid state. For example, the system might deduct inventory without creating the order, or debit the sender in a transfer without crediting the recipient.

A **transaction** groups related persistence operations into a consistent unit. When a transaction commits, changes are confirmed; when it rolls back, changes belonging to the transaction are undone according to the capabilities of the database management system. In MVC, transaction boundaries are usually placed around a use case in the application service layer. The Controller receives requests and invokes the use case; the service coordinates business Models and repositories; the persistence layer performs reads and writes within the same transaction.

Transactions help protect business invariants, but do not automatically make every rule right. The application must still identify invariants, check them in the right place, handle concurrency across requests, and use database constraints to enforce conditions that must hold even when multiple processes write concurrently.

## 1. What Is a Business Invariant?

A business invariant is a condition that must always hold true for a valid state of the business domain. Invariants are often expressed as assertions that can be verified before or after an operation.

Examples in an e-commerce system:

- Order line quantity must be greater than 0.
- Available inventory must never be negative.
- A shipped order cannot transition to cancelled.
- Each order number must be unique within its defined scope.
- Order total must be consistent with order lines and applied pricing policies.
- An order line must belong to its corresponding order.

Examples in an accounting system:

- Balance must not fall below the permitted overdraft limit.
- A transfer transaction must debit and credit the exact same amount.
- A transaction reference code must not be processed twice unintentionally.

Invariants differ from simple input validation. "Recipient name must not be blank" is typically an input constraint. "Order total must not exceed the customer's credit limit" is a business invariant that must be evaluated in the context of stored data and can be affected by concurrent requests.

### 1.1. Where Do Invariants Belong?

Not all conditions are checked at the same layer:

| Condition Type | Typical Enforcement Layer | Example |
|---|---|---|
| Request structure | Controller boundary / validation framework | Required fields, data types, string length |
| Single domain object rule | Entity or Value Object | Positive quantity, valid state transition |
| Use case rule | Application Service | Whether customer can place order, coordinating multiple aggregates |
| Data uniqueness and referential integrity | Database constraints and repositories | Unique keys, foreign keys, check constraints |
| Concurrency-dependent state condition | Transactions, locks, or conditional updates | Preventing overselling inventory under concurrent requests |

The Controller can validate input data for early feedback, but should not be the sole guardian of invariants. The same use case may be invoked from another API, background job, or different adapter. Important business rules must be enforced in the application or domain layer, while database constraints protect conditions that stored data must always obey.

### 1.2. Single-Object Invariants vs. Multi-Object Invariants

A simple invariant can be protected inside a single domain object. For instance, `OrderLine` rejects negative quantities. An invariant spanning multiple objects or records requires coordination at the aggregate, application service, and transaction levels.

For example, placing an order requires checking stock, creating the order, and writing order lines. Checking stock with a `SELECT` followed later by an `UPDATE` may fail when two requests run concurrently. Both business rules and data write mechanisms must be designed to prevent selling more than available stock.

## 2. Transactions and ACID Properties

A transaction is a unit of work over data. A transaction is commonly described by the four ACID properties:

| Property | Meaning | Relation to Business Logic |
|---|---|---|
| Atomicity | Changes in a transaction are confirmed together or undone together | Avoid creating partial orders or recording only one side of a transfer |
| Consistency | The transaction transitions data from one valid state to another per defined constraints | Stock, balances, and data relationships continue to satisfy invariants |
| Isolation | Concurrent transactions do not expose or produce outcomes violating the chosen isolation level | Two requests do not both sell the last remaining unit in stock |
| Durability | After successful commit, data is persisted durably per DBMS guarantees | Confirmed orders do not vanish after ordinary failures |

ACID does not mean the database understands business rules on its own. The DBMS only enforces conditions expressed via transactions, isolation, constraints, or appropriate storage mechanisms. If the application fails to define invariants or scopes transactions improperly, data can still become corrupted even though every SQL statement succeeds.

## 3. Placing the Transaction Boundary Around the Use Case

In MVC, the Controller should focus on receiving requests, validating boundary inputs, extracting user identity, and invoking the application service. The application service coordinates all work to be executed as a single business unit.

Example order placement flow:

```mermaid
sequenceDiagram
    actor User as User
    participant C as OrderController
    participant S as PlaceOrderService
    participant D as Order / Inventory Model
    participant R as Repository
    participant DB as Database
    User->>C: POST /orders
    C->>C: Bind and validate request
    C->>S: execute(command)
    S->>DB: BEGIN TRANSACTION
    S->>R: Read products and inventory
    R->>DB: SELECT / lock or check version
    DB-->>R: Current data
    S->>D: Check ordering rules
    S->>R: Deduct inventory and save order
    R->>DB: UPDATE / INSERT
    DB-->>S: Write result
    S->>DB: COMMIT
    S-->>C: PlaceOrderResult
    C-->>User: Redirect or HTTP response
```

The transaction boundary wraps the changes that must succeed together: updating inventory and saving the order. If saving the order fails after deducting inventory, the transaction rolls back so partial changes are not retained.

### 3.1. Why Not Put Transactions in the Controller?

The Controller is an HTTP adapter. If a transaction begins and ends in the Controller, data boundaries become coupled to one delivery protocol. Background jobs or another adapter might invoke the same logic without going through the Controller and accidentally omit the transaction.

Placing transactions in the application service lets the use case own a consistent boundary. Repositories invoked inside typically participate in the active transaction via the transaction manager. The Controller only receives the result once the service finishes or receives an error mapped at the web boundary.

### 3.2. What Should a Transaction Cover?

A transaction should be large enough to preserve the use case's invariants, without spanning every activity in a request indefinitely.

Typically inside the transaction:

- Reading state needed to decide modifications.
- Checking or applying business behavior.
- Writing all records required to complete the use case.
- Writing an outbox record if events must be published after commit.

Typically avoid keeping a transaction open while:

- The user is filling out a form or waiting to confirm.
- Calling an external service with unpredictable latency.
- Sending emails or calling payment APIs over the network for extended periods.
- Waiting for further user interaction.

Long transactions hold locks longer, increasing contention and timeout risks. Separate external work into post-commit steps or explicit multi-step stateful workflows.

## 4. Example: Protecting Invariants with Spring `@Transactional`

Suppose an order must deduct inventory and be saved along with its order lines. The application service coordinates the operation inside a single transaction:

```java
@Service
public class PlaceOrderService {
    private final ProductRepository products;
    private final OrderRepository orders;

    public PlaceOrderService(
            ProductRepository products,
            OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId());

        for (RequestedOrderLine requested : command.lines()) {
            Product product = products.findById(requested.productId())
                .orElseThrow(ProductNotFoundException::new);

            product.reserve(requested.quantity());
            order.addLine(product, requested.quantity());
        }

        products.saveAllForOrder(order.getProducts());
        orders.save(order);

        return new PlaceOrderResult(order.getId(), order.getStatus());
    }
}
```

This is a conceptual example; repository names and how products are saved depend on the project's persistence model. What matters is that inventory writes and order writes participate in the same transaction. If one write throws an exception causing rollback, prior changes in the same transaction are also reverted.

### 4.1. Rollback Behavior Must Be Clearly Understood

Under Spring's common default configuration, `@Transactional` rolls back when a method exits with a `RuntimeException` or `Error`. Checked exceptions do not trigger automatic rollback by default. If business logic uses a checked exception to signal an error requiring rollback, declare an explicit policy, for example:

```java
@Transactional(rollbackFor = OrderRuleViolationException.class)
public PlaceOrderResult execute(PlaceOrderCommand command)
        throws OrderRuleViolationException {
    // Execute use case.
}
```

A method that catches an exception and returns a normal failure result can allow the transaction to commit unless it is marked rollback-only. Therefore, avoid swallowing errors after writing partial data without an explicit policy. Either throw an appropriate exception, mark rollback-only, or use a result mechanism paired with intentional rollback configuration.

### 4.2. `@Transactional` and Proxies

In Spring's common proxy-based configuration, transaction advice is applied only to calls passing through the proxy. Calling another `@Transactional` method via `this.someMethod()` on the same object typically bypasses the proxy, so the annotation on the called method may not take effect as expected.

Placing transaction boundaries on `public` application service methods invoked from other beans is straightforward. Pay attention to your transaction manager, propagation settings, and proxy configuration; never assume every call path has a transaction merely because an annotation is present.

### 4.3. Read-Only Transactions

Read-only use cases can use `@Transactional(readOnly = true)` to express intent and allow optimizations depending on the persistence provider or transaction manager. This is typically a hint, not a security mechanism or absolute guarantee against writes. If a query requires a specific snapshot consistency level, choose isolation appropriate to your DBMS and business needs.

## 5. Protecting Invariants with Database Constraints

Checks in Java are necessary but insufficient for every invariant. Multiple requests or processes may access data simultaneously. Database constraints act as the final line of defense for conditions expressible at the storage layer.

For example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CONSTRAINT ck_inventory_non_negative
        CHECK (available_quantity >= 0)
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT uq_orders_order_number UNIQUE (order_number)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_order_line_quantity CHECK (quantity > 0)
);
```

These constraints enforce non-negative inventory, unique order numbers, and positive line quantities even when writes originate outside the Java application. Constraint syntax and capabilities vary across DBMSs; verify the specifics of the database in use.

### 5.1. Pre-Checks and Constraints on Write

You can check beforehand for friendly user feedback while still relying on constraints to handle concurrency:

1. Read data and check conditions for early feedback.
2. Perform updates inside a transaction using locks or atomic conditions.
3. Database constraints reject invalid state under competing writes.
4. Translate constraint errors into suitable application errors instead of exposing raw SQL exceptions.

Do not rely on a single `SELECT` alone to guarantee uniqueness. Two transactions can both see no existing row and then both insert. A unique constraint is the final arbiter; the application maps violations to business errors like `DuplicateOrderReference`.

## 6. Contention Between Transactions

Transactions do not imply serial execution. Multiple requests can read and write the same records concurrently. Without choosing an appropriate concurrency control mechanism, invariants can still break.

### 6.1. Race Condition During Inventory Check

Suppose a product has only 1 unit left. Two requests both read `available_quantity = 1`, both see enough stock, and both create an order. If each request then decrements the quantity unsafely, the system can oversell stock or overwrite updates.

Dangerous flow:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT available = 1
    B->>DB: SELECT available = 1
    A->>A: Verify sufficient stock
    B->>B: Verify sufficient stock
    A->>DB: Create order and deduct stock
    B->>DB: Create order and deduct stock
    Note over A,B: Both decisions rely on the same stale value
```

The solution must ensure the check and update are coordinated atomically or protected by locks/versions.

### 6.2. Atomic Conditional Update

An effective approach for inventory is letting the database evaluate the condition and update in the same statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :productId
  AND available_quantity >= :quantity;
```

After the statement, inspect the updated row count:

- One row updated: reservation succeeded.
- Zero rows updated: either the product does not exist or inventory was insufficient at update time.

Distinguishing the two cases may require an extra query or a statement returning rows depending on the DBMS. Never ignore the affected row count. Keep this update inside the same transaction as order creation so that if creating the order fails, the stock deduction also rolls back.

### 6.3. Optimistic Locking

Optimistic locking works well when conflicts are relatively rare. The record includes a version field. On read, the application obtains the current version; on write, the database updates only if the version still matches the read value. If another transaction wrote first, the update affects zero rows and the ORM detects an optimistic lock conflict.

Example with JPA:

```java
@Entity
public class InventoryEntity {
    @Id
    private Long productId;

    private int availableQuantity;

    @Version
    private long version;
}
```

When updating the same record, JPA uses `version` to detect conflicts. The application can reload, perform bounded retries, or return a conflict error for the user to decide. Avoid infinite automatic retries, which can cause heavy load and mask persistent contention.

### 6.4. Pessimistic Locking

Pessimistic locking locks records when a transaction reads or updates them so other transactions wait or fail depending on lock type and database. In JPA, `LockModeType.PESSIMISTIC_WRITE` can be used on repository queries.

This approach fits high-contention scenarios where waiting for locks is acceptable. In return, prolonged locks reduce throughput and risk deadlocks. Access records in a consistent order, keep transactions short, and handle timeouts/deadlocks explicitly.

### 6.5. Choosing a Mechanism by Invariant

| Mechanism | Suitable When | Caveats |
|---|---|---|
| Check / unique / foreign key constraint | Condition can be expressed on stored data | Does not replace all business rules |
| Atomic conditional update | Condition and update apply to the same record | Must check updated row count |
| Optimistic locking | Conflicts are rare and can be detected/retried | Needs retry policy or conflict response |
| Pessimistic locking | Conflicts are frequent and operations need serialization | Watch out for deadlocks and lock duration |
| Higher isolation level | Rules depend on multiple reads or row sets | Cost and behavior vary by DBMS; may trigger serialization failures |

No single mechanism fits every case. Choose based on how the invariant is affected, contention frequency, retryability, and performance needs.

## 7. Isolation Levels and Concurrency Phenomena

Isolation levels govern how much one transaction sees changes from others. Database engines implement them differently, especially `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`.

Key phenomena to know:

- **Dirty read:** reading uncommitted data from another transaction.
- **Non-repeatable read:** reading the same row twice within one transaction and observing changed values after another transaction committed.
- **Phantom read:** running the same query condition multiple times and seeing a different set of rows due to inserts/deletes committed by another transaction.
- **Lost update:** two transactions update based on stale values, causing one update to overwrite the other.

Higher isolation levels reduce certain phenomena at the expense of more locking, retries, or overhead. `SERIALIZABLE` generally offers stronger guarantees, but the application must still handle rejected transactions or retries. Never assume isolation level names behave identically across all database engines.

### 7.1. Consistent Reads and Multi-Record Invariants

Suppose a customer has a credit limit of 10 million and two new orders each request 7 million. If two transactions both read an existing balance of 0, both may conclude there is enough credit. This is an invariant spanning an aggregate across multiple records.

Some ways to handle this:

- Store used credit on an account record and perform an atomic conditional update.
- Lock the credit-limit record before checking and recording the new charge.
- Use suitable isolation and handle serialization failures.
- Design aggregates or data models so the invariant can be protected inside one clear consistency boundary.

Raising the isolation level alone without understanding queries and DBMS behavior may not suffice. Verify concurrency scenarios with integration tests against the actual database engine.

## 8. Transactions and Operations Outside the Database

A database transaction only controls resources participating in the same transaction manager. It cannot automatically roll back sent emails, HTTP requests dispatched to a payment service, or messages published to an external message broker.

Unsafe example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = createAndSaveOrder(command);
    paymentGateway.charge(order.total());
    emailSender.sendConfirmation(order);
}
```

If payment succeeds and the database commit fails, the system may have charged money without saving any order. If an email is sent and the transaction rolls back, the user receives confirmation for a non-existent order. Transaction annotations cannot undo those external side effects.

### 8.1. Separating Side Effects After Commit

For operations that can run after database commit, emit events post-commit or use an appropriate callback. This prevents sending success notifications before data is confirmed. However, in-memory callbacks can be lost if the process crashes right after commit and before sending the event.

### 8.2. Transactional Outbox

The Transactional Outbox bridges the gap between committing data and emitting events. Within the same database transaction, the application writes business changes and an outbox record. A separate process reads the outbox and sends messages to the broker or external service.

```mermaid
flowchart TD
    S[Application Service] --> T[Database Transaction]
    T --> O[Save Order]
    T --> B[Insert Outbox Event]
    O --> C{Commit}
    B --> C
    C --> R[Outbox Publisher]
    R --> Q[Message Broker]
    Q --> W[Consumer]
```

Because the order and outbox event commit together, there is no case where an order commits without saving the outbox record due to a failure between the two statements in the same database transaction. The publisher may resend if uncertain whether the broker received a message, so consumers must process idempotently or deduplicate by event ID.

An outbox does not make the broker part of the database transaction. It provides reliable delivery under eventual delivery semantics; you need retries, backlog monitoring, and handling for failed records.

### 8.3. Saga for Multi-Service Workflows

If a use case spans multiple services or independent databases, a single ACID transaction cannot be assumed. Use a Saga: a workflow composed of locally committed steps paired with compensating actions when later steps fail.

Example order placement:

1. Create the order in `PENDING` state.
2. Reserve inventory.
3. Ask the payment service to capture funds.
4. If all steps succeed, transition the order to `CONFIRMED`.
5. If payment fails, release inventory and transition the order to `PAYMENT_FAILED`.

A compensating action is not a physical rollback like a database transaction. It is a new business operation to bring the system back to an acceptable state. Steps require idempotency, timeouts, bounded retries, workflow state persistence, and handling for ambiguous outcomes.

## 9. Idempotency and Duplicate Requests

Clients can resend requests due to timeouts, users clicking a button repeatedly, or gateway retries. For order creation, payments, or transfers, duplicate execution can cause duplicate effects.

An idempotency key is a unique identifier generated by the client for one intended operation. The server stores the key along with the outcome or processing state in the database. When receiving the same key again:

- If the operation completed, return the stored result per contract.
- If the operation is in progress, return an appropriate status or let the client poll again.
- If the key is reused with a different payload, reject it because one key must not represent two different intents.

Saving the idempotency record and applying business changes require a transaction or synchronization so two concurrent requests with the same key do not create two effects. A unique constraint on the key is a crucial part of this protection.

Idempotency does not replace invariants. It mitigates duplicate requests; database constraints, transactions, and domain rules must still protect valid state.

## 10. Integrating Controller, Service, and Repository

A typical breakdown of responsibilities:

| Component | Role in Transactions |
|---|---|
| Controller | Receive requests, validate structure, extract principal, and invoke use case |
| Application Service | Define transaction boundary and orchestrate the use case |
| Domain Model | Protect invariants and execute valid state transitions |
| Repository Port | Provide read/write contract in application or domain language |
| Persistence Adapter | Execute SQL/ORM, locks, mappings, and join transaction manager |
| Database | Enforce constraints, isolation, and commit/rollback |

Controllers should not open connections or commit directly. Repositories should not open independent transactions per write call when a use case needs multiple operations to be atomic. The application service defines the business unit of work; repositories join the active transaction per configuration.

### 10.1. Avoid Unintended Transaction Fragmentation

If each repository method opens and commits its own transaction, a use case making three writes could leave the first two persisted even if the third fails. Understand your transaction manager's propagation rules. In Spring, default `REQUIRED` propagation joins an existing transaction or creates a new one if none exists. Other propagation modes like `REQUIRES_NEW` have specific semantics and can commit data independently; use them only when business rules explicitly demand it.

Do not use `REQUIRES_NEW` merely to "make sure logs are saved" if doing so breaks business atomicity. If durable auditing is needed, design appropriate boundaries and audit storage policies, such as an outbox or transaction-aware auditing.

### 10.2. Transactions and Multiple Repositories

An application service can invoke multiple repositories within the same transaction if they share the same transaction manager and supported data source. If each repository uses a different database or transaction manager, plain `@Transactional` does not create an atomic commit across all sources. In that case, use a supported distributed transaction architecture or an appropriate Saga/outbox workflow.

## 11. Testing Invariants and Transactions

Transaction tests must verify persisted state across success, failure, and contention paths. Pure unit tests on Models verify rules, but do not prove database transactions or isolation behave as intended.

| Scope | What to Test | Example |
|---|---|---|
| Model unit test | Single-object invariants | Disallow order line quantity of 0 |
| Application service unit test | Orchestration and response to repository outcomes | Do not save order when product is ineligible |
| Transaction integration test | Commit/rollback across multiple operations | Failure saving order rolls back inventory deduction |
| Database constraint test | Constraints reject invalid state | Negative inventory or duplicate order numbers rejected |
| Concurrency test | Competing requests do not break invariants | Two customers ordering the last unit result in only one success |
| Outbox/Saga test | Replay, retry, and compensation | Consumer processes duplicate events without duplicate side effects |

### 11.1. Testing Rollbacks

An integration test can deliberately fail the order-save step after updating inventory, then re-read the database in a new transaction to verify inventory was not deducted. Ensure tests genuinely pass through the transaction manager and target database; tests that only mock repositories cannot verify real rollbacks.

### 11.2. Testing Concurrency

To test race conditions, run two transactions nearly concurrently against the same initial state. Synchronizing both threads right before the update helps reproduce contention reliably. Once both finish, assert the invariants: stock is non-negative and total reserved quantities do not exceed initial stock.

Concurrency tests can be sensitive to scheduling. Use barriers/latches and explicit synchronization rather than `sleep`. Run against the same database engine or matching Testcontainers to avoid discrepancies between test and production databases.

## 12. Common Mistakes

**Checking invariants only in the Controller.** Requests from other adapters can bypass the Controller. Enforce rules in application/domain layers and back them with suitable constraints.

**Placing transactions around individual repository calls.** Steps within a use case can commit separately and leave partial state. Wrap the boundary around the use case requiring atomicity.

**Assuming `@Transactional` automatically prevents all race conditions.** Default isolation may be insufficient for specific invariants. Choose conditional updates, optimistic/pessimistic locking, constraints, or appropriate isolation.

**Catching exceptions and returning a normal failure result.** The transaction may commit prior changes if not marked for rollback. Define explicit rollback policies.

**Calling external services inside long transactions.** Network calls can be slow or non-rollbackable, holding locks too long. Use an outbox, after-commit handlers, or Sagas where appropriate.

**Using `readOnly = true` as a write-prevention security control.** It is typically an optimization hint, not a security boundary. Do not rely on it to protect data integrity.

**Using locks without considering deadlocks.** Locking multiple rows in inconsistent orders can cause deadlocks. Keep transactions short, lock in consistent order, and handle deadlock/timeout errors.

**Failing to handle duplicate requests.** Client retries can create duplicate orders or double charges. Use idempotency keys and unique constraints for operations requiring deduplication.

**Treating an outbox or Saga as a cross-system ACID transaction.** They provide distributed delivery and coordination; you must account for eventual consistency, retries, and compensation.

## 13. Transaction Design Checklist for a Use Case

When designing a write operation, ask:

1. Which invariants must hold before and after the operation?
2. Which conditions belong in the business Model, application service, and database constraints?
3. Which writes must commit together or roll back together?
4. Is the transaction boundary placed around the use case in the application service layer?
5. Do all required repositories participate in the same transaction manager?
6. Does the rollback mechanism cover the exception types used by business logic?
7. Can concurrent requests read the same stale state and both decide to write?
8. Should we use conditional updates, optimistic locking, pessimistic locking, or a specific isolation level?
9. Are database constraints in place for uniqueness, foreign keys, checks, and required relationships?
10. Are there external side effects that should move to after-commit, an outbox, or a Saga?
11. Could client retries cause duplicate effects; is an idempotency key needed?
12. Do integration and concurrency tests prove invariants hold after commits and rollbacks?

## Conclusion

Business invariants are reliably protected only when placed at the right boundaries and tested under both normal and concurrent conditions. The application service defines the transaction boundary for the use case; the business Model protects rules and state; repositories and persistence adapters execute changes; database constraints, isolation, and locking protect data when multiple transactions operate concurrently. External side effects require appropriate mechanisms such as an outbox or Saga, while duplicate requests require idempotency. In MVC, the Controller only receives and dispatches requests; protecting invariants belongs to the coordinated work of the application, domain, and persistence layers.
