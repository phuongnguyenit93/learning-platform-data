# Coordinating Multiple Repositories in a Single Transaction

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Transactions and Consistency** chapter. The module focuses on organizing software using layered architecture, where presentation receives requests, application coordinates use cases, business/domain enforces rules, and data access performs storage operations. The focus here is coordinating multiple repositories within the same transaction so that a use case updates multiple pieces of data while preserving consistency.

A use case often writes to more than one table. For example, placing an order may need to save the order, update inventory, and record an event to be published. If each operation commits separately, a failure partway through can leave data in a partially completed state. The transaction boundary must cover the entire group of changes that must succeed or fail together.

## 1. Why Does a Use Case Need Multiple Repositories?

A repository provides a way to read and write a type of data or a collection of objects. A business process may coordinate multiple repositories because related data is organized by different responsibilities.

For example, when placing an order:

- Read product information or selling price.
- Read and reserve inventory quantity.
- Create the order and order lines.
- Record a business event to be emitted after the transaction finishes.

Each repository may manage a separate aggregate or group of tables. That does not mean each repository must open an independent transaction. If the operations belong to the same unit of work and share a transactional resource, the application service can invoke all of them within a single transaction.

Atomicity means the group of changes is committed together or rolled back together. For example, if sufficient stock cannot be reserved, the order must not be saved in a placed state; if saving the order fails after inventory has been updated, the inventory update must also be undone.

A transaction spanning multiple repositories is useful when:

- The changes together form an indivisible business outcome.
- The operations participate in the same transaction manager and a resource supporting transactions.
- The system must ensure related data is not partially committed.
- The application service can clearly define the start and end points of the use case.

Not every operation in a process belongs in the same transaction. Sending emails, calling a shipping service, or publishing messages to a broker often have separate characteristics and lifecycles; external side effects must be designed separately.

## 2. Placing Transaction Boundaries in the Application Service

An application service coordinates a use case, so it is usually the appropriate place to define transaction boundaries. It knows which steps must succeed together, which repositories must be called, and when the work can conclude.

The example below assumes `OrderRepository` and `InventoryRepository` use the same database and are managed by the same Spring transaction manager:

```java
@Service
public class PlaceOrderService {
    private final InventoryRepository inventoryRepository;
    private final OrderRepository orderRepository;

    public PlaceOrderService(
            InventoryRepository inventoryRepository,
            OrderRepository orderRepository) {
        this.inventoryRepository = inventoryRepository;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public OrderId place(PlaceOrderCommand command) {
        Inventory inventory = inventoryRepository
                .findForUpdate(command.productId())
                .orElseThrow(() -> new ProductNotFoundException(
                        command.productId()));

        inventory.reserve(command.quantity());

        Order order = Order.place(
                command.customerId(),
                command.productId(),
                command.quantity());

        inventoryRepository.save(inventory);
        orderRepository.save(order);

        return order.id();
    }
}
```

In this example:

1. Spring starts a transaction when the call passes through the `PlaceOrderService` proxy.
2. The application service reads inventory and instructs the domain to validate and reserve the quantity.
3. The application service persists the inventory and order changes via the two repositories.
4. When the method finishes normally, the transaction manager performs a commit.
5. If an error forces the transaction to roll back, both changes within the same transaction are undone.

The code illustrates the boundary and coordination order. A method like `findForUpdate` indicates a locking strategy covered later; the exact implementation depends on the storage technology.

Repositories do not need to create a new transaction for each call. With Spring's default `REQUIRED` propagation, a repository operation joins the existing transaction if a suitable one is already active. Spring Data JPA also provides transactions for certain repository methods when called standalone; when called inside an application transaction, they typically join the outer transaction according to the propagation configuration.

### 2.1. Why Not Place Transactions on Each Repository?

If each repository opens and commits its own transaction, the flow can become:

1. The inventory repository commits the reduced quantity.
2. The order repository starts a different transaction.
3. Saving the order fails.
4. Inventory remains decremented even though there is no corresponding order.

This is an inconsistent state. The application service must group operations that must succeed together under a shared transaction boundary.

A repository can still declare `@Transactional` for operations invoked standalone or set `readOnly = true` for certain queries. However, deciding how many repositories a use case spans belongs to the use-case coordinator. Avoid using `REQUIRES_NEW` arbitrarily inside repositories: this propagation can create an independent transaction and commit even when the outer transaction rolls back.

### 2.2. Dependency Flow and Layer Responsibilities

A common structure looks like this:

```text
HTTP Controller
      |
      v
PlaceOrderService  (@Transactional)
      |
      +------> InventoryRepository
      |
      +------> OrderRepository
      |
      +------> OutboxRepository
                    |
                    v
              Database
```

The controller converts the request into a command and invokes the application service. The application service defines the scope of work. Repositories hide query and persistence details. Domain objects enforce rules such as quantities needing to be positive or not reserving more than available stock.

Transactions do not replace layer responsibilities. They protect the atomicity of storage operations; they do not turn a complex controller into a good application service, nor do they replace business invariants.

## 3. Conditions for Multiple Repositories to Share a Transaction

Having multiple repository calls in one method is not enough to guarantee they belong to the same transaction. Actual conditions must be checked.

### 3.1. Same Transaction Manager and Transactional Resource

In a Spring application using one relational database with JPA, repositories typically share the transaction managed by a single `JpaTransactionManager` if they use the same appropriate persistence unit/entity manager factory.

With JDBC, operations must use the same transaction-bound connection managed by the transaction manager. If each adapter creates its own connection or commits on its own, it may fall outside the application service's transaction.

Cases that warrant careful inspection:

- Two repositories access the same database but are configured with two different datasources or two different transaction managers.
- One repository uses JPA while another uses JDBC.
- An application connects to multiple independent databases.
- An operation writes over HTTP to another service.
- A repository calls a stored procedure or external system with its own commit mechanism.

JPA and JDBC can share a transaction if configured to share the right datasource and transaction manager. Simply seeing the same database name in configuration is not sufficient to conclude this.

If the application has multiple transaction managers, you can specify the appropriate one:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void place(PlaceOrderCommand command) {
    // Operations belonging to this transaction manager
}
```

The bean name in the example is illustrative. Choose the exact manager that the relevant repositories actually use.

### 3.2. Propagation and Calls Through Proxies

Spring typically applies `@Transactional` using proxies. External calls passing through the proxy activate the transaction according to configuration. An internal call from one method to another within the same object (self-invocation) usually does not go through the proxy, so the annotation on the called method may not be applied as expected.

Example:

```java
@Service
class OrderService {
    public void submit(PlaceOrderCommand command) {
        saveAll(command); // Internal call on the same object
    }

    @Transactional
    public void saveAll(PlaceOrderCommand command) {
        // ...
    }
}
```

Under default proxy configuration, calling `saveAll` this way does not start a new transaction from its annotation alone. A clearer approach is to place the transaction boundary on an application service method invoked from another bean, or extract a responsibility needing its own transaction into a separate bean when genuinely required.

Common propagation modes:

| Propagation | Behavior | Considerations for Use |
|---|---|---|
| `REQUIRED` | Joins existing transaction; creates a new one if none exists | Default suitable for multiple repositories in one use case |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent one | Use only when child data must commit independently per explicit requirement |
| `SUPPORTS` | Joins if active; runs non-transactionally otherwise | Suitable for certain read operations depending on context |
| `NOT_SUPPORTED` | Suspends current transaction and runs non-transactionally | Use when work should not hold a transaction open |
| `MANDATORY` | Requires an active transaction | Useful when an operation must never be called outside a transaction |

Do not pick a propagation mode merely to bypass an immediate technical error. Determine which data must commit together. If a repository uses `REQUIRES_NEW`, rolling back the outer transaction cannot undo what was committed independently.

## 4. Rollback When One Repository Fails

Suppose the application service updates inventory, and then saving the order hits a unique constraint violation. If both operations are in the same transaction, rollback undoes the inventory update when the error triggers a transaction rollback.

Spring marks rollback by default on `RuntimeException` and `Error`. Checked exceptions do not automatically trigger rollback under common `@Transactional` defaults; if a checked exception represents a failure requiring the entire use case to fail, declare it explicitly:

```java
@Transactional(rollbackFor = Exception.class)
public void place(PlaceOrderCommand command) throws Exception {
    // Read and update across multiple repositories
}
```

You can specify a particular checked exception type rather than rolling back on all `Exception` types, depending on the application's error policy.

### 4.1. Do Not Swallow Errors When Rollback Is Required

A common mistake is catching an exception, logging it, and continuing or returning normally:

```java
@Transactional
public void place(PlaceOrderCommand command) {
    inventoryRepository.reserve(command.productId(), command.quantity());

    try {
        orderRepository.save(buildOrder(command));
    } catch (DataAccessException exception) {
        log.error("Could not save order", exception);
        // Returning normally may prevent the transaction from rolling back
    }
}
```

If the exception is caught and the method returns normally, the transaction may commit unless it has already been marked rollback-only. Let the error propagate when the entire use case must fail, or explicitly mark the transaction rollback-only via the appropriate transaction API if there is a reason to handle the error locally.

Do not catch every exception and turn it into a success response. If an error must be converted into a business result, determine clearly whether the transaction can proceed and whether data state remains valid.

### 4.2. Errors May Surface at Flush or Commit

With JPA, some changes are tracked in the persistence context and SQL might only execute at flush or commit time. Therefore, `repository.save(entity)` returning does not mean the data has been committed successfully. Unique constraint violations, foreign key errors, or data write failures may only appear during flush/commit.

Spring's transaction interceptor handles commit after the invoked method returns. The caller only receives a successful result after commit completes. If you need to detect constraint errors inside the method body, you can call `flush()` deliberately, though you should not flush after every operation just for a false sense of security.

### 4.3. Rollback Does Not Undo All Side Effects

Database rollback cannot automatically recall a sent email, an HTTP request already delivered to another system, or a message already published to a broker. Actions outside the transaction must be deferred or backed by a compensation mechanism.

For example, if an order is saved but sending an email fails, order data might still commit. If the email is sent before commit and the transaction then rolls back, the customer may receive a notification about a nonexistent order. Therefore, do not assume every call inside a `@Transactional` method is rolled back by the database.

## 5. Maintaining Correctness When Multiple Requests Update the Same Data

An atomic transaction alone does not solve all contention problems. Two requests could both read stock as 5, each order 4 items, and both write results if there is no proper concurrency control.

Distinguish between:

- **Atomicity:** operations in a transaction commit or roll back together.
- **Isolation:** the extent to which one transaction sees changes from other transactions.
- **Concurrency control:** how concurrent threads are prevented from violating business rules.

For inventory, you can use optimistic locking via a version column or pessimistic locking to lock the record briefly.

### 5.1. Optimistic Locking

With JPA, adding a `@Version` field to an entity helps detect conflicting updates:

```java
@Entity
class InventoryEntity {
    @Id
    private UUID productId;

    private int availableQuantity;

    @Version
    private long version;
}
```

If two transactions read the same version and both update it, one transaction can succeed; the other receives an optimistic locking error when updating a version that no longer matches. The application can retry the entire use case under an appropriate policy or return a conflict error to the client.

Do not automatically retry every error. Retrying is only appropriate when the operation can be safely re-executed, has bounded attempts, and does not repeat external non-transactional side effects.

### 5.2. Pessimistic Locking

For inventory reservation requiring serialization, the repository can lock the record on read:

```java
public interface SpringDataInventoryRepository
        extends JpaRepository<InventoryEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select i
        from InventoryEntity i
        where i.productId = :productId
        """)
    Optional<InventoryEntity> findForUpdate(UUID productId);
}
```

The transaction holds the lock until commit or rollback. This approach works well when contention is high and the update section is short, though it reduces parallelism and can cause waiting or deadlocks. Keep transactions short, acquire locks in a consistent order when updating multiple records, and handle timeout/lock exceptions.

Choosing optimistic or pessimistic locking depends on conflict frequency, retry cost, and database capabilities. There is no single strategy right for every domain.

## 6. When Can Multiple Repositories Not Share One Local Transaction?

A local transaction typically protects a single transactional resource, such as one database through one transaction manager. If two repositories access tables in the same database and same transactional resource, a single transaction can cover both.

However, if the first repository writes to database A and the second writes to database B, a standard local transaction manager cannot automatically ensure both commit or roll back together. Similarly, calling an inventory service over HTTP does not become part of a JPA transaction just because the call sits inside a `@Transactional` method.

Some systems can use distributed transactions/XA with JTA and resources supporting the corresponding standard. This brings configuration and operational overhead as well as availability impacts; do not assume Spring `@Transactional` provides distributed transactions out of the box.

For architectures with multiple independent databases or services, consider the following patterns:

### 6.1. Transactional Outbox

If a transaction must both save data and request event publication, you can write the event to an outbox table in the same database and same transaction as the business data:

```java
@Transactional
public OrderId place(PlaceOrderCommand command) {
    Order order = createAndSaveOrder(command);

    outboxRepository.save(
            OutboxMessage.orderPlaced(order.id()));

    return order.id();
}
```

A separate process reads outbox records and publishes them to the message broker. If the transaction rolls back, neither the order nor the outbox record is committed. If the transaction commits, the information to publish is durably stored alongside the data.

The dispatcher may republish on failure, so consumers typically need idempotent handling or deduplication. An outbox does not make the database and broker commit in one transaction; it ensures the intent to emit the event is not lost once business data commits.

### 6.2. Sagas and Compensating Actions

When a workflow spans multiple services with separate databases, each service typically commits its own local transaction. A saga orchestrates that sequence of steps and defines compensating actions when a later step fails.

For instance, placing an order may create the order in the Order service, reserve stock in Inventory, and then request payment in Payment. If payment fails after stock has been reserved, the system issues a command to release the reservation and transitions the order to an appropriate status. A compensating action is a new business operation, not a physical rollback of the earlier transaction.

Do not use a saga merely because an application has multiple repositories. If all repositories share one database and transaction manager, a local transaction is usually simpler and stronger. Sagas fit when service or resource boundaries prevent a shared atomic transaction.

## 7. Designing Short, Well-Scoped Transactions

Long transactions hold connections and locks longer, increasing timeout risk, deadlocks, and reduced throughput. Application services should confine transactions to the portion needing consistent reads/writes.

Practical guidelines:

- Do not call external APIs, send emails, or wait for user responses while holding a transaction.
- Do not run heavy computations or large file processing inside a transaction if they can be separated.
- Read needed data and perform related changes within a short window.
- Only use locks when necessary and hold them for minimal duration.
- Do not open new transactions in individual repositories if they must commit together.
- Set `readOnly = true` on read-only flows when appropriate for the technology and transaction manager; this is an optimization hint, not a guarantee that all writes are blocked across every configuration.

For multi-step use cases, identify which part is an atomic data change and which work can happen after commit. Clear boundaries avoid holding transactions during slow tasks.

## 8. Testing Multi-Repository Coordination

Unit tests with mocks can verify that an application service calls the right repositories and handles results, but they do not prove the repositories actually share the same transaction. Integration tests with real transaction configuration are needed to verify rollback and mapping.

An important test scenario:

1. Seed initial inventory data.
2. Invoke the use case that updates inventory and saves an order.
3. Force the order save operation to fail after inventory has been modified in the transaction.
4. Read the data again in a new transaction.
5. Verify inventory retains its initial value and no order was saved.

Illustrative skeleton:

```java
@SpringBootTest
class PlaceOrderTransactionTest {
    @Autowired
    PlaceOrderService placeOrder;

    @Autowired
    InventoryRepository inventoryRepository;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void rollsBackInventoryWhenOrderCannotBeSaved() {
        // Prepare inventory and the condition causing order save to fail.

        assertThrows(DataIntegrityViolationException.class,
                () -> placeOrder.place(invalidCommand()));

        // Re-read using a new transaction or after the transaction has ended.
        assertEquals(10,
                inventoryRepository.findAvailableQuantity(productId()));
        assertFalse(orderRepository.existsById(expectedOrderId()));
    }
}
```

This is an illustrative outline; how failures are triggered and transactions managed in tests depend on schema, repositories, and application configuration. If a test itself runs inside a transaction opened by the test framework, note that the test transaction can obscure when the service commits/rolls back. You can use a new transaction to verify state after the call completes.

In addition to rollback, you should test:

- Whether the two repositories actually share the same transaction manager/resource.
- Whether checked exceptions are configured to roll back as expected.
- Whether any repository accidentally uses `REQUIRES_NEW` or commits on its own.
- Whether optimistic/pessimistic locking errors are translated into appropriate outcomes.
- Whether outbox records are written alongside business data and consumers can handle duplicate messages.

## 9. Checklist for Coordinating Multiple Repositories

Before adding or modifying a transaction, answer these questions:

1. Which data changes must succeed or fail together?
2. Do the repositories share the same transaction manager and transactional resource?
3. In which application service does the transaction boundary reside?
4. Do repository calls join the current transaction or create separate ones?
5. Which exceptions must trigger rollback? Are any checked exceptions or errors caught and swallowed?
6. Is there a risk of concurrent updates causing lost data or invariant violations?
7. Are network calls, email sending, or message publishing occurring inside the transaction?
8. If multiple independent databases or services are involved, is an outbox, saga, or other distributed mechanism needed?
9. Have integration tests verified rollback against actual storage state?

If you cannot yet answer questions about the transaction manager, resources, and propagation, do not assume multiple repository calls automatically form an atomic transaction.

## 10. Key Takeaways

- The application service is usually the right place to define the transaction boundary for a use case calling multiple repositories.
- Multiple repositories only commit/roll back together when they actually participate in the same transaction manager and transactional resource.
- Default `REQUIRED` propagation usually lets repositories join the current transaction; `REQUIRES_NEW` can commit independently and alters rollback semantics.
- Spring rolls back by default on unchecked exceptions and `Error`; checked exceptions require configuration if they must also trigger rollback.
- JPA may only execute SQL at flush or commit time, so `save()` returning does not prove a transaction has committed.
- Atomicity does not automatically resolve concurrency conflicts; consider optimistic locking, pessimistic locking, and appropriate isolation levels.
- Local transactions do not automatically cover other databases, HTTP services, email, or message brokers. For distributed systems, consider outbox, sagas, or distributed transactions when clearly justified.
- Keep transactions short, avoid external side effects inside transactions, and use integration tests to verify real rollback behavior.
