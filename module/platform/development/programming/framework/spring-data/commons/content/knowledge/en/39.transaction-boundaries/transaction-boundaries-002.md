# Choosing a Unit of Work at the Service Layer

A business operation often requires multiple data reads and writes. When placing an order, the application may have to check the product, reserve inventory, and create the order. If each repository call is treated as an independent unit of work, an error in the final step can leave behind data modified by an earlier step.

In the **Transaction Boundaries** chapter of the **SPRING_DATA_COMMONS** module, this lesson explains how to choose a unit of work at the service layer: identify which data must remain consistent together, place a transaction around the corresponding processing, and recognize the limits of the store in use. Repository, CRUD, query, projection, and auditing abstractions help manipulate data; they do not by themselves decide the completion boundary of a business request.

## 1. A Unit of Work Starts from the Business Outcome

A **unit of work** in this lesson is the set of changes that the business wants to confirm as succeeding together or canceling together within the scope of resources capable of participating in that transaction.

It does not default to:

- A single SQL statement.
- A single `save()` call.
- A single repository.
- A single HTTP request.
- The entire lifecycle of a workflow spanning several minutes.

For example, the requirement "create an order awaiting payment and reserve sufficient stock for the order" might have the invariant:

> When the order placement operation commits successfully, the order awaiting payment exists and available stock has been reduced by the exact order quantity. When the operation fails before commit, neither change is kept on its own.

From this invariant, we define a local transaction comprising checking the relevant state, reserving stock, and saving the order. The buyer paying the next day is a separate business step, not a reason to keep a database transaction open overnight.

### 1.1. Distinguishing a Business Unit of Work from a Persistence Context

In JPA, the persistence context tracks entities and their changes; the term Unit of Work is also frequently used to refer to this change-tracking and synchronization mechanism. However, the existence of a persistence context does not by itself prove that the entire use case is enclosed in a proper transaction.

When designing the service layer, answer two questions separately:

1. Which changes must succeed together according to business rules?
2. How are those changes actually coordinated by the transaction manager and underlying resources?

Do not use "the entity is still accessible" as proof that a write transaction is still open.

## 2. Why the Service Layer Is Suited for Defining Boundaries

A repository expresses operations on a collection of stored objects: finding by ID, saving, deleting, or executing store-supported queries. The service layer typically sees enough context to coordinate those operations into a use case.

```text
Controller or adapter receives request
                |
                v
Application service: placeOrder
    +--------------------------------------+
    | Start transaction                    |
    | Read product                         |
    | Check and reserve inventory          |
    | Save product                         |
    | Save order awaiting payment          |
    | Commit if all work is valid          |
    +--------------------------------------+
                |
                v
Return result to caller
```

If two `save()` calls sit in two independent transactions, each write having its own transaction does not guarantee atomicity for the entire use case.

```text
Transaction A: decrement inventory -> COMMIT
Transaction B: create order -> error -> ROLLBACK

Result: stock was reserved without a corresponding order.
```

With a shared transaction, if both operations truly participate in the same transaction and an error causes a rollback, both the inventory decrement and the order creation are canceled.

This does not require putting all logic into one large service class. Calculation logic and domain rules can be separated into multiple objects; the service method still orchestrates the completion boundary of the use case.

## 3. Identifying the Boundary with Five Questions

Before adding `@Transactional`, write out the operation's contract explicitly.

| Question | Example for `placeOrder` | Impact on boundary |
| --- | --- | --- |
| When is it considered successful? | Order awaiting payment exists and sufficient stock is reserved | Must commit the two changes together |
| Which intermediate state must not exist after failure? | Stock reduced without an order | Do not split the two writes into independent transactions |
| Which data does the decision depend on? | Available quantity and product status | Reading and checking related data must pair with an appropriate concurrency strategy |
| Which resources participate? | Two tables in the same relational database | Can use a single local transaction if configured properly |
| Does it wait on a user or external system? | Payment and email | Separate into steps with persisted state, retries, and dedicated coordination |

### 3.1. Starting Early Enough

Reading inventory outside a transaction and opening a transaction only to save does not eliminate the fact that data may have changed between the two moments.

```text
Read stock = 5
      |
      | Another request reserved 4 items
      v
Open transaction, decision still based on stock = 5
```

Placing the related read step inside the transaction helps organize a more consistent unit of work, though you still must choose an appropriate concurrency control mechanism. Merely adding a transaction does not turn every isolation level into serializable.

Validations that depend only on inputs, such as quantity being positive, can run before accessing the data store. Validations that depend on mutable state must be protected with a mechanism suited to the store.

### 3.2. Ending Early Enough

A transaction should enclose only the part that needs to be confirmed together. Avoid holding connections and locks while:

- Waiting for an HTTP response from a payment gateway.
- Sending emails or uploading files to an external service.
- Waiting for user confirmation.
- Processing an overly large dataset without a requirement for whole-batch atomicity.

A well-chosen boundary both protects invariants and limits resource hold time and contention risk.

## 4. Example: Creating an Order and Reserving Stock in One Transaction

### 4.1. Assumptions of the Example

The example below chooses **Spring Data JPA with a transaction-capable relational database**. Both repositories use the same persistence unit and the same resource managed by the transaction manager `shopTransactionManager`. That transaction manager bean and the `@Transactional` processing infrastructure are already configured in the application.

These are assumptions of the JPA example, not a guarantee that every module inheriting Spring Data Commons abstractions has the same transaction capabilities.

The illustrative domain includes:

- `Product`: has an ID, available stock, and a version for concurrent update control.
- `PurchaseOrder`: stores product, quantity, and `PENDING_PAYMENT` status.
- `Product.reserve(quantity)`: validates the quantity, rejects if stock is insufficient, and decrements available stock.
- `PurchaseOrder.pending(productId, quantity)`: creates a new order in pending-payment state.

Entity classes and connection configuration are not fully shown here; the snippets focus on the service contract and transaction placement.

### 4.2. Repositories Acting as Data Access

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, Long> {
}
```

```java
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {
}
```

You do not need to create a single combined repository containing all ordering steps just to have a transaction. The service layer can coordinate multiple repositories, provided the operations properly participate in the same transaction.

### 4.3. Service Defining the Unit of Work

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {

    private final ProductRepository products;
    private final PurchaseOrderRepository orders;

    public PlaceOrderService(
            ProductRepository products,
            PurchaseOrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional(transactionManager = "shopTransactionManager")
    public OrderReceipt placeOrder(PlaceOrderCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Order quantity must be greater than 0");
        }

        Product product = products.findById(command.productId())
                .orElseThrow(() -> new IllegalArgumentException(
                        "Product not found"));

        product.reserve(command.quantity());
        products.save(product);

        PurchaseOrder order = PurchaseOrder.pending(
                product.getId(), command.quantity());
        PurchaseOrder savedOrder = orders.save(order);

        return new OrderReceipt(
                savedOrder.getId(), "PENDING_PAYMENT");
    }

    public record PlaceOrderCommand(long productId, int quantity) {
    }

    public record OrderReceipt(Long orderId, String status) {
    }
}
```

This method has one clear business goal: creating an order awaiting payment together with reserving stock. It does not collect payment, send email, or handle the entire fulfillment process.

In JPA, changes on a managed entity can be synchronized via dirty checking. The `save(product)` call in the example makes intent explicit via the repository API; do not infer that every store has dirty checking like JPA.

When called through a transactional proxy with no outer transaction, the transaction interceptor starts a transaction before running the method body and commits after the method body returns normally. If commit fails, the caller still receives an error. If the method joins an existing transaction, final commit belongs to that outer boundary.

Therefore, constructing an `OrderReceipt` in the method body or having an order ID is not enough to conclude that the data has committed successfully.

## 5. Transactions and Concurrency Control Solve Two Related Problems

A shared transaction ensures its changes commit or roll back together according to the data store's capabilities. It does not by itself ensure that two concurrent requests do not both sell the last remaining stock.

Suppose available stock is 3:

```text
Request A reads stock = 3, wants to buy 2
Request B reads stock = 3, wants to buy 2
A computes new stock = 1
B also computes new stock = 1
```

Without a concurrency control mechanism, both orders could be accepted while the total reserved quantity exceeds the initial stock.

### 5.1. One Option for the JPA Example: Optimistic Locking

In the JPA entity `Product`, a version field can be used. The following snippet illustrates only the relevant part inside the entity:

```java
import jakarta.persistence.Version;

// Fields and methods inside the Product entity:

@Version
private Long version;

private int available;

public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
    if (available < quantity) {
        throw new IllegalStateException("Insufficient inventory");
    }
    available -= quantity;
}
```

When two transactions modify the same version of a product simultaneously, optimistic locking can cause one update to fail. In that case, both the inventory reservation and the order creation in the failed transaction must roll back. The conflict may only surface at flush or commit time, not necessarily immediately at `reserve()` or `save()`.

If retrying, you must re-run the entire unit of work in a new transaction: re-read stock, re-check the condition, and then write. Do not reuse a decision computed from stale data or continue writing in a failed transaction.

### 5.2. Other Store-Dependent Options

You can consider pessimistic locking, a conditional update checking the affected row count, or an appropriate isolation level. Example of a conditional update idea:

```sql
UPDATE product
SET available = available - :quantity
WHERE id = :productId
  AND available >= :quantity;
```

In this approach, only when exactly one record is updated is the stock reservation considered successful; afterward, the order must still be created in the same transaction. How the affected row count is declared, executed, and mapped depends on the data access module.

Do not arbitrarily mix a direct SQL update with an already-loaded JPA entity while ignoring persistence context synchronization and version state. This is an alternative design choice that must be implemented consistently.

## 6. Choosing Behavior When a Step Fails

A unit of work is only meaningful when its failure contract is explicit.

| Scenario | Desired outcome in the example |
| --- | --- |
| Product does not exist | Reject; do not create order, do not modify stock |
| Insufficient stock | Reject; do not keep any partial change |
| Saving the order fails after updating the product | Roll back both changes |
| Version conflict at flush or commit | Roll back; decide on retry outside the failed transaction |
| Commit succeeds but sending email afterward fails | Order remains persisted; handle resending via a separate mechanism |

### 6.1. Do Not Swallow Errors and Return Success

A dangerous handling pattern:

```java
try {
    orders.save(order);
} catch (RuntimeException ex) {
    log.warn("Failed to save order", ex);
}

return successResult;
```

If the error is swallowed, the calling layer may receive an incorrect success result. Depending on the error and persistence infrastructure, the transaction might still commit or may already be marked rollback-only and fail when ending. Both possibilities must be handled by an explicit contract, not by relying on execution reaching the `return` statement.

Normally, let errors that require rollback escape the transactional boundary, then translate them into an appropriate response at an outer layer. Only catch errors internally when there is a specific reason and you understand the transaction state after the error.

### 6.2. Declaring Rollback Rules to Match Error Types

Under Spring's standard `@Transactional` defaults, `RuntimeException` and `Error` trigger rollback, whereas checked exceptions do not automatically follow the same rule. Applications can also reconfigure the rules, so check the actual configuration in use.

If a service uses a checked exception to signal a business operation failure that requires rollback, declare it explicitly:

```java
@Transactional(
    transactionManager = "shopTransactionManager",
    rollbackFor = OrderPlacementException.class
)
public OrderReceipt placeOrder(PlaceOrderCommand command)
        throws OrderPlacementException {
    // Read, validate, and write within the same unit of work.
    // Throw OrderPlacementException when the entire operation must be canceled.
    throw new OrderPlacementException("Example business error");
}
```

This illustrates how to declare the rule; it is not a complete replacement for the order placement method above. `OrderPlacementException` in this example is an application-defined checked exception.

## 7. Ensuring Calls Actually Cross the Transactional Boundary

### 7.1. Calling Through a Spring Bean

In the commonly used proxy mode, `@Transactional` takes effect when the call is handled by the transaction interceptor. A straightforward design is placing the annotation on a public method of a Spring-managed service and calling that service through an injected bean.

Cases to watch out for:

- Manually instantiating with `new PlaceOrderService(...)` does not receive Spring's transaction proxy.
- A method in the same object calling `this.placeOrder(...)` usually bypasses the proxy in proxy mode.
- Placing the annotation on a `private` method does not create a proxy boundary in that manner.
- Offloading the write to another thread does not automatically carry the imperative transaction bound to the current thread.

If a separate boundary is needed, move that method to another bean or use the appropriate programmatic transaction API. Do not rely on self-invocation as a default way to start a new transaction.

### 7.2. Multiple Services Can Still Share One Unit of Work

Service A can call service B through a bean. When both use `REQUIRED` propagation, the same transaction manager, and a compatible active transaction exists, B usually joins the current transaction. Having two annotations does not automatically mean two independent commits.

Conversely, `REQUIRES_NEW` opens an independent transaction when supported by the infrastructure. If B has already committed in its own transaction, A rolling back afterward does not automatically undo B's commit.

Therefore, do not arbitrarily put `REQUIRES_NEW` on stock reservation or order creation if the invariant requires them to succeed together.

## 8. Distinguishing Local Transactions from Multi-System Workflows

Suppose the application uses:

```text
Orders database
Separate inventory database
HTTP payment gateway
Email system
```

A single annotation on a service does not automatically turn these four resources into one atomic transaction. The transaction manager must actually manage the participating resources; a local transaction manager does not automatically coordinate all external databases and APIs.

For a distributed workflow, define stateful steps and dedicated recovery mechanisms, such as:

1. Create the order and reserve stock within the transactional scope that can be guaranteed.
2. Record the request for follow-up processing.
3. Perform payment using the external system's protocol.
4. Update the order to paid, or cancel and release stock depending on the outcome.

If you need to reliably publish an event after creating an order, you can write an outbox record in the same transaction as the order, then let another process send the event and retry. The outbox must reside within the same guaranteed transaction scope; an outbox on an independent resource is not automatically atomic with the order.

Sending email after commit avoids sending notifications for a rolled-back order, but an after-commit callback itself is not a durable storage mechanism to guarantee delivery. When reliability is required, you need persisted state, retries, and proper duplicate handling.

## 9. Choosing Boundaries for Common Operation Types

| Operation type | Typically appropriate boundary | Additional points to decide |
| --- | --- | --- |
| Creating or updating an aggregate | One transaction for the business operation on the aggregate | Version, constraints, and edit permissions |
| Coordinating multiple repositories on the same resource | One transaction at the service if atomicity is needed | All must join the right transaction |
| Fetching simple display data | Required read scope, optionally read-only where appropriate | Store capabilities, mapping, and consistency needs |
| Reading multiple pages of data | Usually end each read rather than holding a transaction across user interactions | Pages may reflect data from different points in time |
| Importing millions of records | Chunk into batches if the business accepts partial commits | Checkpoints, retries, idempotency, and progress reporting |
| Waiting for payment or approval | Multiple short steps with persisted state | Timeouts, compensation, and duplicate message handling |

`readOnly = true` can express read intent and allow certain optimizations depending on the infrastructure. Do not treat it as an authorization mechanism that strictly blocks writes or a promise that every read sees the same snapshot.

Projections can help fetch only the needed data and avoid leaking entities outside an inappropriate persistence scope. However, projections, derived queries, pagination, and sorting do not by themselves alter the store's transaction guarantees. Auditing records metadata such as modifier and modification time; it also does not replace designing commit boundaries.

With reactive APIs, transactions must be applied to the execution chain using the corresponding reactive infrastructure; with coroutines, check the integration capabilities of the store and transaction manager in use. Do not copy thread-bound imperative transaction assumptions onto every asynchronous repository.

## 10. Evaluating a Boundary Design with Concrete Scenarios

Before accepting a design, describe the expected outcomes for the following scenarios:

1. The second write fails after the first write has executed: which data is retained?
2. An error only occurs at commit: can the caller mistakenly receive a success response?
3. Two requests try to claim the last remaining stock: what mechanism prevents overselling?
4. The caller retries a request after losing connection: how do you determine whether the previous request already committed?
5. The email or payment system is unresponsive: is a database transaction being held open?
6. One repository is moved to another data store: does the original atomicity guarantee still hold?

For duplicate requests, an idempotency key or a unique constraint on a request identifier may be needed. A transaction helps coordinate changes within a single execution; it does not automatically recognize that two HTTP requests represent the same business request.

A boundary contract can be written concisely as follows:

```text
Use case: place order awaiting payment

Local success:
- Order awaiting payment is saved.
- Available stock is reduced by the exact quantity.

Failure before commit:
- Neither change is retained on its own.

Resources:
- Same store database and transaction manager.

Concurrency:
- Controlled via version or an update mechanism chosen for the store.

Outside this transaction:
- Payment collection, sending email, and waiting on the user.

Duplicate requests:
- Request identification strategy if the business must prevent duplicate orders.
```

Choosing a unit of work at the service layer means turning this contract into program structure: a method orchestrating the business goal, a transaction boundary matching the resources, and error handling that accurately reflects what the system has or has not committed.
