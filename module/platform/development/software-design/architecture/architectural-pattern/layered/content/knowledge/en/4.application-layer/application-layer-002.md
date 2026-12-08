# Orchestrating Data Loading, Invoking Business Behavior, and Persisting Results

> Chapter: **Application Layer**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. This lesson focuses on the core work of the Application layer: receiving a use case request, loading required data, invoking business behaviors on the Domain model, persisting changed state, and returning the result to the caller.

The Application layer acts as an orchestrator. It knows what steps a use case needs to perform and how components work together. Rules that decide what is valid still belong to the Domain; SQL queries, JPA mappings, and communication with storage systems belong to Infrastructure. Keeping these three responsibilities distinct allows a use case to execute consistently and be tested independently.

## 1. How Should a Use Case Be Orchestrated?

Consider the order placement feature. When a customer sends a request to create an order, the system typically must:

1. Identify the requested customer and product.
2. Check whether the required data exists and can be used.
3. Invoke business behavior to create the order and preserve order invariants.
4. Invoke business behavior to reserve or deduct inventory quantity according to system rules.
5. Persist the necessary changes within the same data consistency boundary.
6. Return the order ID and result details to the caller.

This is a **use case**: a goal that a user or external system wants to achieve. The Application layer organizes the sequence of steps to reach that goal.

If all these steps sit inside the controller, the controller will have to know how to load data, invoke multiple business objects, persist state, and manage transactions. If the entire sequence is placed inside a Domain entity instead, that entity might have to know about repositories or infrastructure details. An Application service provides the right place to coordinate components while keeping each responsibility where it belongs.

## 2. Orchestration Flow from Request to Result

A typical order placement flow can be depicted as follows:

```mermaid
flowchart TD
    A[PlaceOrderCommand] --> B[PlaceOrderService<br/>Application]
    B --> C[CustomerRepository]
    B --> D[ProductRepository]
    B --> E[InventoryRepository]
    C --> B
    D --> B
    E --> B
    B --> F[Order.create<br/>Domain behavior]
    B --> G[Inventory.reserve<br/>Domain behavior]
    F --> B
    G --> B
    B --> H[OrderRepository.save]
    B --> I[InventoryRepository.save]
    H --> J[(Database)]
    I --> J
    B --> K[PlaceOrderResult]
```

The sequence may vary with actual business logic, yet the role of Application remains similar:

- **Load data:** retrieve the objects or data the use case needs to make decisions.
- **Invoke business behavior:** ask Domain objects to execute operations and protect their own invariants.
- **Persist results:** ask repositories to save new state or let the persistence mechanism synchronize changes within the transaction.
- **Return results:** provide the needed information to the caller without exposing storage details.

Application does not need to know concrete SQL queries. It only needs to know the contracts it uses, such as `ProductRepository.findById(...)` or `OrderRepository.save(...)`.

## 3. Loading Required Data Before Invoking Business Logic

The Application service needs to identify what data is input to the use case. For order placement, the command may contain the customer ID, product ID, and quantity:

```java
public record PlaceOrderCommand(
    UUID customerId,
    UUID productId,
    int quantity
) {}
```

Repositories express the retrieval capabilities Application needs:

```java
public interface CustomerRepository {
    Optional<Customer> findById(UUID customerId);
}

public interface ProductRepository {
    Optional<Product> findById(UUID productId);
}

public interface InventoryRepository {
    Optional<Inventory> findByProductId(UUID productId);
    Inventory save(Inventory inventory);
}

public interface OrderRepository {
    Order save(Order order);
}
```

These are contracts on the Application or Domain side depending on project conventions. Adapters in Infrastructure implement them using JPA, JDBC, an external service, or another storage mechanism.

When loading data, distinguish two kinds of checks:

- **Existence/lookup checks:** whether the customer or product exists, whether the account is locked, or whether related data is available. Application typically coordinates data lookup and decides how the use case handles not-found cases.
- **Business rule checks:** whether the order quantity is valid, whether the product is sellable, whether inventory is sufficient, or whether the customer can place orders in their current state. These rules should be protected by the corresponding Domain behavior rather than scattered `if` statements in Application.

For example, `Optional.empty()` can be translated into an application `CustomerNotFoundException` or `ProductNotFoundException`. That represents a situation where the use case cannot proceed; it is not a pricing rule or an inventory rule.

Load only the data the use case genuinely needs. If displaying a list of orders, do not load the full history and every relationship of each order just to return one page of results. For read queries, an appropriate projection or read model can be used. For state-changing use cases, loading the aggregate or data with enough information for the Domain to execute behavior safely is usually required.

## 4. Invoking Business Behavior Instead of Rewriting Rules in Application

After loading data, Application hands business decision-making over to the Domain model. For example, `Order.create(...)` can check whether the product is sellable, whether the quantity is valid, and compute the total based on the price at order time. `Inventory.reserve(...)` can check available stock and update the reserved quantity.

A condensed Domain model excerpt:

```java
public class Order {
    private final UUID id;
    private final UUID customerId;
    private final UUID productId;
    private final BigDecimal unitPrice;
    private final int quantity;
    private final BigDecimal total;

    private Order(UUID id, UUID customerId, UUID productId,
                  BigDecimal unitPrice, int quantity) {
        this.id = id;
        this.customerId = customerId;
        this.productId = productId;
        this.unitPrice = unitPrice;
        this.quantity = quantity;
        this.total = unitPrice.multiply(BigDecimal.valueOf(quantity));
    }

    public static Order create(Customer customer, Product product,
                               int quantity) {
        if (quantity <= 0) {
            throw new InvalidOrderQuantityException();
        }
        if (!product.isSellable()) {
            throw new ProductNotSellableException(product.getId());
        }
        return new Order(UUID.randomUUID(), customer.getId(),
            product.getId(), product.getPrice(), quantity);
    }

    public UUID getId() { return id; }
    public BigDecimal getTotal() { return total; }
}
```

```java
public class Inventory {
    private int availableQuantity;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new InvalidReservationQuantityException();
        }
        if (availableQuantity < quantity) {
            throw new InsufficientInventoryException();
        }
        availableQuantity -= quantity;
    }
}
```

The examples omit constructors, mappings, and some accessors to keep the focus on behavior. The key point is that order-creation and reservation rules reside inside the business objects. Application calls these methods in the sequence required by the use case, without needing to know the pricing formula or how inventory checks work internally.

If the same rule is used across multiple use cases, keeping it in the Domain ensures all callers share the same behavior. Repeating conditions in multiple Application services easily leads to one place being updated while another is missed.

## 5. Persisting Changed State

After the Domain executes its behavior, Application must ensure related changes are persisted within the use case's consistency boundary. In the order placement example, the result may include a new order and a reduced inventory quantity.

```java
public record PlaceOrderResult(
    UUID orderId,
    BigDecimal total
) {}
```

An Application service in Spring can orchestrate the entire process:

```java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final InventoryRepository inventories;
    private final OrderRepository orders;

    public PlaceOrderService(CustomerRepository customers,
                             ProductRepository products,
                             InventoryRepository inventories,
                             OrderRepository orders) {
        this.customers = customers;
        this.products = products;
        this.inventories = inventories;
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(CustomerNotFoundException::new);
        Product product = products.findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);
        Inventory inventory = inventories.findByProductId(product.getId())
            .orElseThrow(InventoryNotFoundException::new);

        Order order = Order.create(customer, product, command.quantity());
        inventory.reserve(command.quantity());

        Order savedOrder = orders.save(order);
        inventories.save(inventory);

        return new PlaceOrderResult(savedOrder.getId(), savedOrder.getTotal());
    }
}
```

In this example, Application properly performs its orchestration role:

1. Loads customer, product, and inventory via repositories.
2. Calls `Order.create(...)` so the Domain validates and creates the order.
3. Calls `inventory.reserve(...)` so the Domain validates and updates inventory.
4. Requests persistence of the order and modified inventory.
5. Returns the order ID along with the total amount.

Application does not compute the total itself and does not deduct stock via direct assignment. Nor does it build SQL queries or manipulate `EntityManager` to write data. Those details belong to the Domain or persistence adapter.

In a JPA application, if `Inventory` is an entity managed in the transaction's persistence context, field changes may be saved automatically via dirty checking when the transaction flushes. In that case, calling `inventories.save(inventory)` may be unnecessary depending on how the adapter is designed. The example uses explicit `save` to clarify the persistence contract; follow your project's actual persistence mechanism and avoid calling save redundantly by rote.

## 6. Setting Transaction Boundaries for a Use Case

A use case may consist of multiple reads and writes. If creating the order succeeds but updating inventory fails, the system could end up in an inconsistent state. With data living in the same relational database, a transaction wrapping the operations that belong together ensures they commit or roll back as a single unit.

In Spring, `@Transactional` is commonly placed on the Application service method because that is where the full scope of use case operations is known:

```java
@Transactional
public PlaceOrderResult execute(PlaceOrderCommand command) {
    // Load -> invoke Domain behavior -> persist -> return result
}
```

When the method completes normally, Spring commits the transaction. If an error matching the rollback rules occurs, changes are rolled back. By Spring's default, `RuntimeException` and `Error` trigger rollback; checked exceptions do not automatically roll back unless `rollbackFor` or an equivalent mechanism is configured. Therefore, if a project uses checked exceptions for use case errors, an explicit rollback policy must be configured.

Several considerations when designing transactions:

- Keep transactions short enough to avoid holding database locks too long.
- Never span user think time or data entry across a long-running transaction.
- Identify which updates must succeed together and set boundaries accordingly.
- For read-only operations, consider `@Transactional(readOnly = true)` when appropriate for the persistence mechanism.
- A database transaction does not automatically cover emails, HTTP calls, or operations on an independent system.

If the use case needs to send notifications after saving an order, it is usually better to publish an event after the transaction commits or use a transactional outbox when reliable delivery is needed. Calling an email service inside a transaction does not make the email roll back along with the database.

## 7. Handling Concurrency and Retries

`@Transactional` protects a group of operations under database transaction policies, but it does not make all data races disappear automatically. Two customers may order a product at the same time when only one unit remains in stock. If both requests read quantity 1 before updating, the result could oversell inventory if there is no concurrency control.

Depending on requirements, the persistence adapter can use appropriate locking, such as optimistic locking with a `@Version` field, or pessimistic locking when locks must be held during updates. The Domain remains responsible for expressing the `reserve` behavior and rejecting insufficient stock; Application determines when the use case runs and handles conflict outcomes according to system policy.

Requests can also be retried when a client fails to receive a response even though the server already committed. For order-creation operations at risk of duplication, an idempotency key or unique request ID can be used to recognize the execution attempt and avoid creating two orders for the same intent. This is a use case requirement and needs to be designed alongside appropriate persistence boundaries.

## 8. What an Application Service Should and Should Not Do

| Do in Application | Delegate to Domain or Infrastructure |
|---|---|
| Receive the use case command | Check invariants and core business rules: Domain |
| Load required objects through repositories | SQL, JPQL, JPA mappings, and connections: Infrastructure |
| Invoke behavior on aggregates or domain services | Business formulas and valid state transitions: Domain |
| Orchestrate multiple operations in sequence | Technical details of HTTP calls, file access, or message brokers: Infrastructure |
| Define transaction boundaries for the use case | Transaction execution and storage mechanisms: framework/Infrastructure |
| Return the use case result | JSON formatting, HTTP statuses, and headers: Presentation |

An Application service should not become a dumping ground for all logic simply because it orchestrates. A long method packed with conditions about pricing, order status, limits, and stock is usually a sign that business rules are misplaced. Move those decisions into the Domain object that has the data needed to protect the invariants.

Conversely, the Domain should not call repositories directly or depend on Spring to orchestrate an entire use case itself. When an entity loads other objects from the database on its own, testing and understanding the business lifecycle become harder. Application is responsible for loading data and passing the necessary objects or values to Domain behaviors.

## 9. Testing the Orchestration Sequence

Because an Application service handles coordination, it can be tested using fake or mock repositories without spinning up a real database. Tests focus on whether the use case loaded the right data, invoked business behavior, saved changes, and returned the expected result.

Illustrative example with Mockito:

```java
@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CustomerRepository customers;
    @Mock ProductRepository products;
    @Mock InventoryRepository inventories;
    @Mock OrderRepository orders;

    @Test
    void createsOrderAndPersistsReservedInventory() {
        // Arrange: configure repositories to return customer, product, and inventory.
        // Act: call service.execute(command).
        // Assert: verify OrderRepository.save and InventoryRepository.save
        // were called with updated objects; verify result.
    }
}
```

This is a test skeleton, with fixture setup omitted to highlight the goal. Cases should include customer not found, product not found, Domain rejecting the quantity, and save failure. Application tests verify which steps were invoked; separate Domain tests verify specific rules such as disallowing negative quantities or preventing reservations beyond available stock.

Integration tests are still needed for adapters and transactions. For example, verify against a test database that inventory updates and order creation roll back together when a save fails. Unit tests with mocks cannot prove that JPA mappings, concurrency locks, or database commit/rollback behavior are correct.

## 10. A Checklist When Designing a Use Case

When implementing an Application service, answer these in order:

1. What is the goal of the use case, and what data must the command contain?
2. Which objects or read models need to be loaded? Is too much data being loaded?
3. Which rules must be checked by Domain behaviors?
4. What is the significance of the call order? Does any step need to happen before another?
5. Which changes must be saved together? Where is the transaction boundary?
6. What information does the return value need for the caller, and does it expose entities or persistence details?
7. Under what policy are errors, duplicate requests, and concurrent updates handled?

If you can answer these questions clearly, the Application service will usually have a readable structure: load data, invoke behavior, persist changes, and return the result. When a method starts accumulating many rules or technical details, revisit responsibility boundaries before adding more logic to it.

## Key Takeaways

- The Application layer orchestrates a use case by loading data, invoking Domain behavior, persisting changes, and returning results.
- Repositories are retrieval/storage contracts used by Application; SQL, JPA mappings, and connections belong to Infrastructure.
- Rules and invariants should be enforced by Domain behavior; Application decides the sequence coordinating those behaviors.
- `@Transactional` boundaries typically wrap use cases needing data consistency; database transactions do not automatically cover external systems.
- Concurrency locking, idempotency, and rollback policies must be considered when use cases perform critical updates.
- Application tests focus on orchestration sequence; Domain tests and integration tests verify rules and persistence behavior.
