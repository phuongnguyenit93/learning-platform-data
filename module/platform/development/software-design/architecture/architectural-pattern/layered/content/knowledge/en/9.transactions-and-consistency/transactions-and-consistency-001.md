# Choosing Transaction Boundaries by Use Case and Consistency Requirements

In layered architecture, transaction boundaries should be chosen according to the **business unit of work that must maintain consistency**, which usually corresponds to a use case or a clearly defined part of a use case. When an operation must update multiple pieces of data together, the system needs to determine which changes must succeed or fail as a single unit. If the boundary is too small, data may only be partially updated; if it is too wide, the transaction holds locks for a long time, reducing concurrency and easily encompassing operations outside the database.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using layered architecture — this lesson focuses on how the application layer coordinates transactions per use case, how the domain protects invariants, and how the data layer enforces atomicity, isolation, and durability. There is no fixed transaction size for every application. The appropriate boundary depends on business rules, where data is stored, consistency requirements, concurrency levels, and external systems participating in the process.

## 1. What Does a Transaction Protect?

A database transaction groups a set of read/write operations into a single unit with a collectively managed outcome. For relational databases, ACID properties are commonly used to describe the expected behavior:

- **Atomicity:** either all changes within the transaction are committed, or they are rolled back. Half of the operations must not remain saved when the rest fail.
- **Consistency:** a transaction must transition data from one valid state to another valid state according to the constraints enforced by the system. The database enforces constraints; the application/domain enforces business rules.
- **Isolation:** concurrent transactions must not observe or cause intermediate states that violate the chosen isolation level. The specific isolation level determines which read anomalies can occur.
- **Durability:** after a successful commit, changes are persisted according to the guarantees of the database management system.

Transactions do not automatically make all business rules valid. For example, a transaction can successfully save an empty order if the application does not validate invariants and the database lacks appropriate constraints. A transaction guarantees the atomicity of the operations included within it; the domain must still determine which states are valid.

Consider an order placement operation that needs to:

1. Check the product and its current price.
2. Decrement inventory quantity.
3. Create the order and order lines.
4. Record the initial status of the order.

If decrementing inventory succeeds but saving the order fails, the system might lose inventory without a corresponding order. If creating the order succeeds but decrementing inventory fails, an order could be confirmed even when no stock remains. When these operations reside within a single transaction on the same database, they can be committed or rolled back as one unit.

## 2. Choosing Boundaries by Use Case

A use case describes a business goal such as placing an order, transferring money, canceling a reservation, or issuing a refund. The application layer is usually the right place to open and close a transaction because it knows the steps that must be coordinated to achieve that goal.

A reasonable transaction boundary typically includes:

- The reads needed to make decisions and perform changes.
- The domain behaviors that mutate business state.
- The write operations that must succeed or fail together.
- Recording internal events that must be saved alongside state if consistency requires it.

The boundary typically ends when the use case completes its atomic work on a single resource manager, such as a relational database. You should not stretch a transaction across an entire user session or keep it open while waiting for additional user input.

### Example: Placing an Order and Deducting Inventory

Suppose orders and inventory are stored in the same database. Creating an order and reserving/deducting inventory must be consistent: a confirmed order must not be created if updating inventory fails. The application layer coordinates the entire operation:

~~~java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    PlaceOrderService(
            ProductRepository products,
            OrderRepository orders,
            InventoryRepository inventory) {
        this.products = products;
        this.orders = orders;
        this.inventory = inventory;
    }

    @Override
    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        List<OrderLine> lines = command.items().stream()
            .map(item -> {
                Product product = products.findById(item.productId())
                    .orElseThrow(ProductNotFoundException::new);

                inventory.reserve(product.id(), item.quantity());

                return OrderLine.of(
                    product.id(), item.quantity(), product.price());
            })
            .toList();

        Order order = Order.place(command.customerId(), lines);
        orders.save(order);

        return order.id();
    }
}
~~~

This simplified example assumes `ProductRepository`, `InventoryRepository`, and `OrderRepository` participate in the same transaction manager and the same database. If a `reserve` call or saving the order throws an exception that triggers transaction rollback, the changes already made in that transaction are also rolled back. Reserving stock must genuinely check and update inventory safely under concurrent requests; simply reading the quantity first and writing it back later can cause overselling.

Not every read needs locks or must sit inside a long transaction. Identify which data must be read consistently with the changes and choose an appropriate concurrency mechanism. Data used solely for display or that does not affect write decisions can be read outside the transaction or under a separate caching policy if the business permits.

### Why Not Place Transactions in Controllers or Repositories?

A controller belongs to the presentation layer and only knows about a single HTTP request. A use case may be invoked from REST, a CLI, a message consumer, or a background job; putting transactions in controllers leaves other channels without equal protection.

A repository typically represents data access operations. If each repository method opens its own transaction, a use case calling multiple repositories gets split into independent commit units. When the second repository fails, changes already committed by the first repository cannot be rolled back.

Transactions can be used on a repository method in specific technical cases, but the transaction wrapping a business unit of work should generally be coordinated in the application layer. The domain focuses on rules and state; it does not need to control Spring transactions or invoke commit/rollback directly.

## 3. A Transaction Boundary Does Not Necessarily Equal One Method or One Table

A use case may touch multiple tables and multiple repositories. If the changes must coexist to preserve an invariant, they should sit in the same transaction when the same database can guarantee atomicity.

Conversely, a method might only read data and not need a write transaction. A simple write operation might only update a single table. Transaction size is not dictated by the number of classes or SQL statements, but by the consistency conditions required by the business.

| Scenario | Usually Appropriate Boundary | Reason |
|---|---|---|
| Creating an order and deducting inventory in the same database | One transaction for the place-order use case | Both changes must succeed together to avoid creating understocked orders or losing inventory. |
| Transferring money between two accounts in the same database | One transaction covering debit, credit, and ledger entry | Only one account cannot be allowed to change on its own. |
| Simple profile update in a single table | Short transaction wrapping the write | The unit of change is small and clear. |
| Querying a list for display | Can use a read-only transaction or no explicit transaction depending on technology and requirements | No write changes to commit; consider consistency across multiple queries. |
| Sending an email after creating an order | Do not keep the database transaction open while waiting on SMTP | Email is an external side effect and cannot be undone by a database rollback. |
| Calling a remote payment service | Usually split into a multi-step stateful workflow with error handling | A local transaction cannot automatically undo a transaction committed by another service. |

Do not open a transaction as soon as a user starts filling out a form and hold it until they click confirm. Receive and validate input in the presentation layer first; only when the user submits a complete request should the application open a transaction for the processing that requires atomicity.

## 4. Consistency and Handling Concurrent Access

Even a properly defined transaction boundary still needs a strategy when multiple requests execute concurrently. For example, a warehouse has one unit of a product left. Two customers order that product at the same time. If both transactions read a quantity of one before either updates it, both may create an order and drive inventory negative if the operation is unprotected.

There are multiple ways to handle this; choose based on contention levels, locking overhead, and business requirements.

### Conditional Updates

An atomic update statement can decrement inventory only when sufficient quantity remains:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :productId
  AND available_quantity >= :quantity;
~~~

The application checks the number of affected rows. If no rows were updated, either the product does not exist or there is insufficient stock according to the statement's condition. This approach is useful because checking and updating occur in a single database operation. Distinguish between non-existence and out-of-stock if the business requires different error messages.

### Optimistic Locking

When conflicts are infrequent, optimistic locking allows multiple transactions to read ahead of time, while detecting conflicts at update time via a version. With JPA, you can use:

~~~java
@Entity
class InventoryJpaEntity {
    @Id
    private UUID productId;

    private int availableQuantity;

    @Version
    private long version;
}
~~~

If a transaction updates a record based on an old version after another transaction has already updated it, the ORM or database detects a mismatched updated row count and reports an optimistic lock error. The application can perform a bounded retry or return a conflict error for the caller to retry. Retrying must be considered carefully if the use case has external side effects or is not idempotent.

### Pessimistic Locking

When contention is high and the business requires serializing updates on a record, you can lock the record inside the transaction. For example, with Spring Data JPA:

~~~java
public interface InventoryJpaRepository
        extends JpaRepository<InventoryJpaEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from InventoryJpaEntity i where i.productId = :id")
    Optional<InventoryJpaEntity> findForUpdate(UUID id);
}
~~~

A write lock forces other transactions to wait or fail depending on the database and configuration. Locks must be held briefly; if a transaction performs slow work or network calls while holding a lock, throughput can drop and deadlock risk increases.

### Constraints and Isolation Levels

Constraints such as `UNIQUE`, `CHECK`, and foreign keys help the database reject invalid states even when multiple write paths exist. For instance, a `UNIQUE` constraint on a transaction code can prevent two transactions from creating the same business identifier.

The transaction isolation level determines which read/write phenomena can occur. Read committed, repeatable read, and serializable have different behaviors and costs depending on the DBMS. Do not pick the highest level for every operation out of habit; identify the invariant that needs protection, test under concurrent load, and consult the documentation for the DBMS in use. For some rules, conditional updates or optimistic locking may be a clearer choice than raising the global isolation level.

## 5. How Does Spring Manage Transactions?

In Spring, the `@Transactional` annotation is typically placed on an application service method so that Spring opens a transaction before invoking the method and commits it when the method completes normally. If an error matching the rollback policy occurs, the transaction is rolled back.

~~~java
@Service
class ConfirmOrderService {
    private final OrderRepository orders;

    ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirm(OrderId id) {
        Order order = orders.findById(id)
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        orders.save(order);
    }
}
~~~

Key points to keep in mind when using Spring transactions:

- The default mechanism is proxy-based in common configurations. An internal call from one method within the same object to another method annotated with `@Transactional` (self-invocation) usually bypasses the proxy and therefore does not trigger a new transaction from that annotation.
- By default, Spring rolls back on `RuntimeException` and `Error`; checked exceptions do not automatically trigger a rollback under default settings. You can configure `rollbackFor` when a use case must roll back on a specific checked exception.
- Propagation determines how a method joins or creates a transaction relative to an existing one. `REQUIRED` is usually suitable for steps belonging to the same use case; `REQUIRES_NEW` creates an independent transaction and should be used intentionally.
- Isolation and timeout can be configured as needed, but you must understand the behavior of the actual transaction manager and database.
- `@Transactional` on a read method can use `readOnly = true` as an optimization hint for certain platforms; it is not always an absolute mechanism blocking writes.
- A transaction is tied to a specific resource and transaction manager. Do not assume that a local Spring transaction automatically encompasses every database, message broker, or HTTP service called by the method.

Avoid relying on an annotation without understanding how calls actually pass through the Spring proxy. If you need a clear transaction boundary, place the use case's public method on a Spring bean called from another bean and verify the behavior via integration tests.

## 6. When a Use Case Involves Multiple External Systems

ACID transactions of a single database cannot roll back an email already sent, a payment already accepted by a payment gateway, or a message already processed by another system. If you keep a database transaction open while calling external services, connection and lock hold times increase, while network errors can still leave the external outcome ambiguous.

Example of placing an order and payment:

1. Create the order in the `PENDING_PAYMENT` state and record a payment request to process.
2. Commit the order state and request details in a short database transaction.
3. A worker sends the request to the payment gateway.
4. Upon receiving the result, the application updates the order to `PAID` or `PAYMENT_FAILED` in another transaction.
5. If payment succeeds but the status update fails, the system needs a reconciliation or retry mechanism based on the transaction identifier.

This is a multi-step workflow, often modeled as a saga or stateful orchestration process. Each step has its own local transaction. When a later step fails, the system can execute a compensation action if permitted by the business, such as canceling a reservation or issuing a refund. A compensating action is a new business action, not a physical rollback of the previous transaction.

### Transactional Outbox

A common mistake is updating an order in the database and then sending a message immediately afterward. If the database commit succeeds but sending the message fails, the system has a new order with no notification event. If the message is sent first and the database then rolls back, consumers may process an event for a change that was never saved.

The transactional outbox solves this gap by writing business state and an outbox record within the same transaction:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrderCommand command) {
    Order order = Order.place(command.customerId(), command.lines());
    orders.save(order);

    outbox.save(OutboxMessage.pending(
        "OrderPlaced",
        order.id().value(),
        orderPlacedPayload(order)
    ));

    return order.id();
}
~~~

A separate process reads unsent outbox records and publishes messages to the broker. After successful delivery, it marks the record as processed. Because publishing can be duplicated if the worker crashes after sending but before marking, consumers must process messages idempotently. The outbox guarantees that business state and the intent to publish an event are saved together; it does not turn the database and broker into a single distributed transaction.

## 7. Choosing a Strategy by Consistency Requirements

Before placing `@Transactional` or choosing a locking level, determine what must be true and over what time span.

| Business Requirement | Design Question | Approaches to Consider |
|---|---|---|
| All changes succeed together | Which records must be committed as a single unit? | One local transaction covering the use case on the same resource manager. |
| Prevent overselling inventory | Can two concurrent requests consume the same unit of stock? | Conditional updates, optimistic/pessimistic locking, or appropriate constraints. |
| Transfer money without loss or duplication | Are debit, credit, and ledger entry atomic together? | Single transaction on the same database; unique identifiers and concurrency control. |
| Read data can lag slightly | Can users tolerate seeing stale state briefly? | Read model/cache or asynchronous processing with intentional eventual consistency. |
| Emit events after saving | How to avoid committing data while losing the event? | Transactional outbox and idempotent consumers. |
| Process spanning multiple services | How to handle one service failing after another has already committed? | Saga, progress state, retries, timeouts, and appropriate compensating actions. |

Not every application needs eventual consistency or sagas. If all data belongs to one database and requires atomicity, a local transaction can be the simplest solution. If a process spans multiple independent services, trying to force a long-running transaction across the network usually increases coupling and makes failure recovery harder.

## 8. Common Mistakes When Placing Transaction Boundaries

- **Transaction too small:** every repository method commits on its own, leaving a use case with multiple changes unable to roll back together.
- **Transaction too wide:** holding a transaction across user wait times, HTTP calls, sending emails, or processing large files; locks and connections are held for too long.
- **Relying on check-then-act:** reading a balance or stock level and then updating without locks, versions, or conditional statements; two transactions can both pass the check.
- **Assuming database rollback undoes everything:** sent emails, HTTP requests, or published messages do not vanish when the database rolls back.
- **Swallowing exceptions:** catching an exception and returning normally can allow the transaction to commit even though the business operation failed. If an error requires rollback, let it propagate or explicitly mark the transaction rollback-only.
- **Using `REQUIRES_NEW` indiscriminately:** an inner transaction can commit independently even if the outer transaction rolls back, causing data to no longer reflect the intended unit of work.
- **Confusing `readOnly` with a consistency guarantee:** `readOnly` is typically a hint to the platform; it does not replace proper query design and isolation levels.

## 9. Process for Choosing Transaction Boundaries for a Use Case

When designing a new feature, walk through these steps in order:

1. **Describe the desired business outcome.** Identify what state must be created or modified when the action succeeds.
2. **List the changes that must succeed together.** Include main records, child records, balances, inventory, history, or outbox entries if they belong to the same atomic unit.
3. **Identify resource managers.** Are the changes within the same database/transaction manager? If multiple systems are involved, clearly identify the local transaction for each step.
4. **Identify concurrency conditions.** Can two requests update the same data? Do you need constraints, optimistic locking, pessimistic locking, or conditional updates?
5. **Place the transaction at the use-case orchestration layer.** Keep consistent reads/writes within a short scope, avoiding user waits and slow network calls while holding locks.
6. **Design error recovery.** Determine which errors trigger rollback, which steps can be retried, and which external side effects require idempotency or compensating actions.
7. **Test under failure and concurrency scenarios.** Verify there are no partial updates, no invariant violations, and that the system can recover when messaging or external services fail.

A good transaction boundary protects the exact business unit requiring consistency while keeping lock duration and dependency scope manageable. The application layer defines the steps belonging to the use case; the domain protects invariants; data adapters execute storage operations; and cross-service workflows need explicit state, retries, and compensating actions. Choosing boundaries based on actual consistency requirements makes systems easier to understand and better equipped to handle failures.
