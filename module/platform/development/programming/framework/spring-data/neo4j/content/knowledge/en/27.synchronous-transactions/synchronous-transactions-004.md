# Coordinating Multiple Repositories, Templates, and Clients in the Same Transaction

A business workflow often requires multiple consecutive data operations. For example, when placing an order, the application must read the customer, check and deduct inventory, save the order, and then record the business event. If each operation opens its own separate transaction, an error in the final step can leave data modified in earlier steps.

Spring Data Neo4j (SDN) integrates Neo4j transactions with Spring's transaction management mechanism. You can place the transaction boundary at the service layer using **@Transactional**, then call multiple repositories, **Neo4jTemplate**, and **Neo4jClient** within the same synchronous transaction. When an error matching the rollback rules escapes the service method, the changes in the Neo4j transaction are undone together.

After this lesson, you will be able to:

- Explain the role of **Neo4jTransactionManager** in synchronous transactions.
- Place transaction boundaries at the service to coordinate multiple repositories.
- Use repositories, **Neo4jTemplate**, and **Neo4jClient** within the same transaction.
- Choose between **@Transactional** and **TransactionTemplate** based on code organization.
- Control rollback, propagation, and read-only transactions.
- Recognize operations that do not join a Spring transaction, especially direct Neo4j Java Driver access.
- Verify commit and rollback behavior in integration tests.

## 1. Why Is a Transaction Boundary Needed at the Service?

Suppose the order-placement workflow has four steps:

1. Find the customer and product.
2. Deduct the inventory quantity.
3. Save the order.
4. Record the order confirmation event.

If steps 2, 3, and 4 are executed in independent transactions, a failure in step 4 does not automatically undo the inventory deduction and order saving. Data can end up in an inconsistent state: inventory has decreased, yet the order has no confirmation event.

When a transaction boundary wraps the entire business operation, operations on the same Neo4j database are committed or rolled back as a unit. This boundary does not automatically make HTTP calls, sending emails, writing files, or updating another database an atomic part of the Neo4j transaction:

~~~mermaid
flowchart TD
    A["Start transaction"] --> B["Read CustomerRepository"]
    B --> C["Read ProductRepository"]
    C --> D["Update stock via Neo4jClient"]
    D --> E["Save order via OrderRepository"]
    E --> F["Read entity via Neo4jTemplate"]
    F --> G["Write OrderEvent via Neo4jClient"]
    G --> H{"Any error?"}
    H -->|No| I["COMMIT"]
    H -->|Yes| J["ROLLBACK"]
~~~

**@Transactional** is typically placed on a service method because the service coordinates a complete use case. Repositories can still have their own default transactions, but when invoked inside an existing transaction with the default **REQUIRED** propagation, those calls join the current transaction.

## 2. Neo4jTransactionManager and Spring Transactions

**Neo4jTransactionManager** is the **PlatformTransactionManager** implementation for native Neo4j transactions. It synchronizes a Neo4j Java Driver session/transaction pair with a Spring-managed transaction.

For imperative applications, the typical execution flow is:

1. Spring intercepts the call to a service method annotated with **@Transactional** through a proxy.
2. The transaction manager begins a Neo4j transaction and binds the transaction resource to the current execution context.
3. Repositories, **Neo4jTemplate**, and **Neo4jClient** use the managed transaction when executing operations.
4. When the method completes normally, Spring requests a commit.
5. When an exception triggers a rollback, Spring requests Neo4j to roll back and close the transaction.

Neo4j is a transactional database. Write operations must execute within a transaction. With SDN, the transaction manager lets the application coordinate transactions using annotations or programmatic APIs instead of opening and closing transactions for every statement manually.

### Configuration in Spring Boot

When using **spring-boot-starter-data-neo4j** in an imperative application, Spring Boot auto-configures the repository and transaction management infrastructure. Typically, you just inject the configured beans and place **@Transactional** on the service.

### Configuration Without Spring Boot

In plain Spring configuration, declare the transaction manager and enable annotation-driven transaction management:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;

@Configuration
@EnableTransactionManagement
public class Neo4jTransactionConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(Driver driver) {
        return new Neo4jTransactionManager(driver);
    }
}
~~~

The constructor taking a **Driver** creates a transaction manager for the default database. If the application selects databases dynamically, you can use the overload accepting **DatabaseSelectionProvider** so the transaction manager applies the same database selection policy.

Do not declare an extra transaction manager if Spring Boot already provides the right bean for the application. When multiple transaction managers exist in the same application context, specify the manager a method should use via the **transactionManager** attribute of **@Transactional**.

## 3. Coordinating Multiple Repositories in One Transaction

For example, three repositories participating in the order-placement workflow:

~~~java
public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    Optional<Customer> findByCustomerCode(String customerCode);
}

public interface ProductRepository
        extends Neo4jRepository<Product, Long> {

    Optional<Product> findBySku(String sku);
}

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, Long> {
}
~~~

The service coordinating the repositories:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final CustomerRepository customerRepository;
    private final ProductRepository productRepository;
    private final PurchaseOrderRepository orderRepository;

    public OrderService(
            CustomerRepository customerRepository,
            ProductRepository productRepository,
            PurchaseOrderRepository orderRepository) {
        this.customerRepository = customerRepository;
        this.productRepository = productRepository;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public PurchaseOrder createOrder(
            String customerCode,
            String sku,
            int quantity) {

        Customer customer = customerRepository
            .findByCustomerCode(customerCode)
            .orElseThrow(() -> new CustomerNotFoundException(customerCode));

        Product product = productRepository
            .findBySku(sku)
            .orElseThrow(() -> new ProductNotFoundException(sku));

        if (quantity <= 0 || product.getStock() < quantity) {
            throw new InsufficientStockException(sku);
        }

        product.setStock(product.getStock() - quantity);
        productRepository.save(product);

        PurchaseOrder order = new PurchaseOrder(
            createOrderCode(),
            customer,
            product,
            quantity
        );

        return orderRepository.save(order);
    }
}
~~~

Repository methods can create their own transactions when called independently. When called inside **createOrder()**, the default **REQUIRED** propagation makes them join the transaction opened by the service. If saving the order fails and an exception rolls back the transaction, the inventory update saved earlier is rolled back as well.

In this example, stock checking and deduction are performed by reading and writing the entity to illustrate transaction orchestration. For systems with concurrent requests updating the same product, consider conditional updates via a single atomic Cypher statement to avoid lost updates or overselling stock.

## 4. Combining Repositories, Neo4jTemplate, and Neo4jClient

Repositories fit entity-based CRUD and query methods. **Neo4jTemplate** supports operations with explicit entity mapping. **Neo4jClient** provides a direct query API and custom result mapping. All three can join the same Spring transaction if they share the same Driver and transaction manager infrastructure.

An expanded example of the order-placement use case:

- **CustomerRepository** reads the customer.
- **ProductRepository** reads the product.
- **PurchaseOrderRepository** saves the order.
- **Neo4jTemplate** re-reads the entity using custom Cypher.
- **Neo4jClient** performs a conditional stock update and writes the event.

~~~java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final CustomerRepository customerRepository;
    private final ProductRepository productRepository;
    private final PurchaseOrderRepository orderRepository;
    private final Neo4jTemplate neo4jTemplate;
    private final Neo4jClient neo4jClient;

    public OrderApplicationService(
            CustomerRepository customerRepository,
            ProductRepository productRepository,
            PurchaseOrderRepository orderRepository,
            Neo4jTemplate neo4jTemplate,
            Neo4jClient neo4jClient) {
        this.customerRepository = customerRepository;
        this.productRepository = productRepository;
        this.orderRepository = orderRepository;
        this.neo4jTemplate = neo4jTemplate;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public PurchaseOrder placeOrder(
            String customerCode,
            String sku,
            int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        Customer customer = customerRepository
            .findByCustomerCode(customerCode)
            .orElseThrow(() -> new CustomerNotFoundException(customerCode));

        productRepository.findBySku(sku)
            .orElseThrow(() -> new ProductNotFoundException(sku));

        neo4jClient.query("""
            MATCH (p:Product {sku: $sku})
            WHERE p.stock >= $quantity
            SET p.stock = p.stock - $quantity
            RETURN p.stock AS remainingStock
            """)
            .bind(sku).to("sku")
            .bind(quantity).to("quantity")
            .fetchAs(Long.class)
            .mappedBy((types, record) ->
                record.get("remainingStock").asLong()
            )
            .one()
            .orElseThrow(() -> new InsufficientStockException(sku));

        PurchaseOrder order = new PurchaseOrder(
            createOrderCode(),
            customer,
            sku,
            quantity
        );
        PurchaseOrder saved = orderRepository.save(order);

        PurchaseOrder reloaded = neo4jTemplate.findOne(
            """
            MATCH (o:PurchaseOrder {orderCode: $orderCode})
            RETURN o
            """,
            Map.of("orderCode", saved.getOrderCode()),
            PurchaseOrder.class
        ).orElseThrow();

        neo4jClient.query("""
            MATCH (o:PurchaseOrder {orderCode: $orderCode})
            CREATE (o)-[:HAS_EVENT]->(
                :OrderEvent {
                    eventType: $eventType,
                    occurredAt: datetime()
                }
            )
            """)
            .bind(saved.getOrderCode()).to("orderCode")
            .bind("PLACED").to("eventType")
            .run();

        return reloaded;
    }
}
~~~

The example above illustrates sharing a transaction, not a complete production blueprint for every ordering system. The entity classes, exceptions, and order code generator represent domain components of the application. The stock update statement checks the quantity within the same Cypher command to make the deduction conditional.

If an operation after deducting stock fails—for instance, saving the order or writing **OrderEvent** throws a runtime exception—the Neo4j transaction rolls back the stock reduction, the order node, and the event node together. Re-reading via **Neo4jTemplate** also uses the current transaction, so it sees the data just written in the same transaction.

### Condition for Neo4jClient to Join a Transaction

**Neo4jClient** is designed by SDN to integrate with Spring's transaction management. If you create a client manually with **Neo4jClient.create(driver)**, you must use the exact same **Driver** instance used to create **Neo4jTransactionManager**. If a different Driver is used, the client cannot synchronize transactions with that manager.

In a Spring Boot application, inject the preconfigured **Neo4jClient** bean. Do not manually create an additional Driver or separate client unless there is a special configuration need.

### Why Not Use the Driver Directly in a Service?

The Neo4j Java Driver is a low-level API, and transactions opened directly via **driver.session()** do not automatically integrate with an active Spring transaction. For example, if a service has **@Transactional** but a piece of code manually opens a session and calls **executeWrite()**, that operation has its own transaction and will not roll back with the Spring transaction.

When custom Cypher queries are needed inside a Spring transaction, prefer **Neo4jClient**. Only use an independent Driver session/transaction when you intentionally design a separate transaction boundary and understand the consequences.

## 5. Using TransactionTemplate for Programmatic Control

**@Transactional** fits declarative transaction boundaries on public methods of Spring beans. When you need to create a transaction inside a private method, an internal helper, or a code block with dynamic boundaries, use **TransactionTemplate**.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ManualOrderService {

    private final TransactionTemplate transactionTemplate;
    private final PurchaseOrderRepository orderRepository;
    private final Neo4jClient neo4jClient;

    public ManualOrderService(
            PlatformTransactionManager transactionManager,
            PurchaseOrderRepository orderRepository,
            Neo4jClient neo4jClient) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.orderRepository = orderRepository;
        this.neo4jClient = neo4jClient;
    }

    public PurchaseOrder saveOrderAndEvent(PurchaseOrder order) {
        return transactionTemplate.execute(status -> {
            PurchaseOrder saved = orderRepository.save(order);

            neo4jClient.query("""
                MATCH (o:PurchaseOrder {orderCode: $orderCode})
                CREATE (o)-[:HAS_EVENT]->(
                    :OrderEvent {eventType: $eventType}
                )
                """)
                .bind(saved.getOrderCode()).to("orderCode")
                .bind("CREATED").to("eventType")
                .run();

            return saved;
        });
    }
}
~~~

**TransactionTemplate.execute()** starts a transaction according to the template's configuration, executes the callback, and commits when the callback finishes normally. If the callback throws an exception, the transaction is rolled back according to the transaction manager's rules. You can also call **status.setRollbackOnly()** when you want to mark for rollback without throwing an exception outward.

TransactionTemplate uses **REQUIRED** propagation by default. Attributes such as read-only, timeout, or propagation can be configured before calling **execute()**:

~~~java
TransactionTemplate readOnlyTemplate =
    new TransactionTemplate(transactionManager);

readOnlyTemplate.setReadOnly(true);
~~~

Use the template when transaction boundaries are inconvenient to express with annotations. For ordinary public service methods, **@Transactional** is usually easier to read and requires less boilerplate.

## 6. Propagation: Which Transaction Does an Inner Call Join?

Propagation determines how Spring handles transactions when a method is invoked while a transaction already exists or does not yet exist.

| Propagation | Behavior | Scenario |
|---|---|---|
| **REQUIRED** | Joins the current transaction; creates a new one if none exists | Default, suitable for repositories/services in the same use case |
| **REQUIRES_NEW** | Suspends the current transaction and opens a new one | An operation that must commit independently of the outer use case |
| **SUPPORTS** | Joins a transaction if one exists; otherwise runs without a transaction | Operations that can read independently, though writes require care |
| **MANDATORY** | Requires an existing transaction; throws an error if none exists | Internal functions that must only be called within a transactional use case |
| **NOT_SUPPORTED** | Suspends the current transaction and executes non-transactionally | Work that should not execute inside the existing transaction |
| **NEVER** | Throws an error if a transaction is currently active | Explicitly forbids calling inside a transaction |

Example:

~~~java
@Transactional
public void placeOrder() {
    inventoryService.reserve();       // REQUIRED: join current transaction
    auditService.recordSeparately();  // REQUIRES_NEW: independent transaction
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordSeparately() {
    // Operation committed or rolled back independently.
}
~~~

If **recordSeparately()** commits successfully and the outer transaction then rolls back, the audit record still remains. This is the intentional behavior of **REQUIRES_NEW**; do not use it for data that needs to roll back synchronously with the order.

## 7. Rollback and Exception Handling

By Spring's default, a transaction rolls back when a method exits with a **RuntimeException** or **Error**. Checked exceptions do not trigger rollback by default.

Example configuring rollback for a checked exception as well:

~~~java
@Transactional(rollbackFor = OrderValidationException.class)
public PurchaseOrder placeOrder() throws OrderValidationException {
    // Graph write operations.
    throw new OrderValidationException("Order is invalid");
}
~~~

A few principles:

- Let the exception escape the transactional method if you want Spring to apply rollback rules.
- If an exception is caught inside and not rethrown, Spring may consider the callback to have completed normally and commit.
- If you must catch an error to translate it into a business result, mark the transaction as rollback-only before returning.
- Do not use **noRollbackFor** for an exception where graph changes should be undone.

If an exception is caught and handled, decide explicitly whether the business operation can continue or the entire transaction must roll back. Do not swallow an exception after partial write operations and assume Spring will roll back automatically.

If external work such as sending emails or publishing messages is required outside Neo4j, consider writing an outbox event within the same Neo4j transaction and handling delivery after commit. This avoids keeping a graph transaction open while waiting on external systems and makes retry handling cleaner.

## 8. Read-Only Transactions and Neo4j Clusters

With a Neo4j Causal Cluster, read-only transactions allow the system to route read operations to read replicas when appropriate, reducing load on the primary. Explicitly mark read-only use cases:

~~~java
@Transactional(readOnly = true)
public Optional<CustomerSummary> getCustomer(String customerCode) {
    return customerRepository.findByCustomerCode(customerCode)
        .map(this::toSummary);
}
~~~

Built-in finder methods such as **findById**, **findAllById**, **findAll**, and predefined existence methods on repositories are marked read-only by SDN. However, SDN and the Neo4j Java Driver do not parse Cypher contents to infer whether a custom query writes or not. Therefore, custom queries or repository methods that might execute write statements should be marked read-only only when you are certain they do not modify data.

Do not place **readOnly = true** on a service that performs **save**, **MERGE**, **CREATE**, **DELETE**, or property updates. A read-only transaction is unsuitable for use cases that both read and write.

## 9. Boundaries of Synchronous Transactions

Spring's imperative transactions are bound to the current synchronous execution thread. This leads to several boundaries:

- Calling repositories, templates, and clients sequentially in the same **@Transactional** method joins the current transaction.
- Calling another **@Transactional** method through a Spring proxy can join or control the transaction according to the declared propagation.
- Calling another method on the same instance (self-invocation) does not go through the proxy, so annotations on the called method do not create a new boundary.
- Invoking operations via **@Async**, a new thread, parallel streams, or asynchronous callbacks does not automatically join the original thread's synchronous transaction.
- Calling transactions directly via the Neo4j Driver creates independent transactions not managed automatically by Spring.

If asynchronous or reactive processing is needed, use **ReactiveNeo4jClient**, **ReactiveNeo4jTemplate**, reactive repositories, and **ReactiveNeo4jTransactionManager** under the Reactor model. Reactive transactions are propagated via the Reactor Context, not as thread-bound synchronous transactions.

## 10. Testing Rollback

An integration test should verify that changes across multiple components roll back together on failure. With Spring Boot, **@DataNeo4jTest** supports SDN test infrastructure, and imperative tests run in a transaction by default and roll back at the end of the test.

Example checking inventory state after a failed business workflow:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class OrderTransactionTests {

    @Autowired
    private ProductRepository productRepository;

    @Autowired
    private OrderApplicationService orderService;

    @Test
    void shouldRollbackStockAndOrderWhenAuditFails() {
        // Prepare a product with stock = 10 and a valid customer.

        assertThatThrownBy(() ->
            orderService.placeOrder("C-100", "SKU-01", 3)
        ).isInstanceOf(RuntimeException.class);

        Product product = productRepository.findBySku("SKU-01")
            .orElseThrow();

        assertThat(product.getStock()).isEqualTo(10);
        // Verify no PurchaseOrder or OrderEvent was committed.
    }
}
~~~

To test rollback caused by a failure in the final step, you can use a test double for the event writer component or deliberately trigger a query error. When using **@DataNeo4jTest**, note that tests already have their own transaction by default and roll back when finished. If you want to test the service's independent transaction, disable the test's enclosing transaction with **@Transactional(propagation = Propagation.NOT_SUPPORTED)**. The service call will then open its own transaction; after the exception escapes, the test can re-read data committed prior to the use case to verify that changes inside the use case were rolled back.

Tests should cover various boundaries:

- Success: stock decreases, and both the order and event exist.
- Failure before saving the order: no stock change is committed.
- Failure after saving the order: stock, order, and event all roll back together.
- Call with **REQUIRES_NEW**: verify independent data still commits if the outer transaction rolls back.

Do not rely on tests that only invoke individual repositories in isolation to conclude that service orchestration is atomic. Invoke the actual public service method through the Spring proxy in integration tests.

## 11. Common Pitfalls

**Placing @Transactional on each repository instead of the service boundary.** Each repository can run its own transaction when called individually, but separate calls do not automatically belong to the same transaction. Place the annotation on the service to encompass the entire use case.

**Creating Neo4jClient with a different Driver.** The client cannot synchronize transactions with a manager using another Driver. Inject the preconfigured bean or use the same Driver instance.

**Using the raw Driver inside @Transactional.** Transactions opened directly via session/executeWrite are separate transactions. Use Neo4jClient when participating in a Spring transaction.

**Catching an exception and continuing as if no error occurred.** If an exception is swallowed, the transaction may commit. Rethrow it or mark the transaction as rollback-only.

**Assuming checked exceptions always roll back.** By default, Spring rolls back on RuntimeException and Error. Use rollbackFor for checked exceptions that require rollback.

**Using REQUIRES_NEW for every call.** Every use of this propagation creates an independent transaction. Data may be committed even if the outer use case fails.

**Setting readOnly on use cases that write.** Read-only is intended for read-only flows, especially when using clusters with read replicas.

**Calling transactional methods via self-invocation.** Internal calls within the same instance do not pass through the proxy. Place boundaries on public service methods called from other beans or use TransactionTemplate.

**Switching to another thread mid-transaction.** Synchronous transactions do not propagate automatically to new threads or async tasks. Design a separate transaction boundary for that work.

## 12. Self-Check

1. Which resources does **Neo4jTransactionManager** synchronize with a Spring transaction?
2. Why should **@Transactional** be placed on the service when a use case calls multiple repositories?
3. What condition enables **Neo4jClient** to join a Spring-managed transaction?
4. Why do transactions opened directly via the Neo4j Java Driver not roll back automatically with a Spring transaction?
5. How do **REQUIRED** and **REQUIRES_NEW** propagation differ?
6. Which exception types does Spring roll back by default?
7. When should **TransactionTemplate** be used instead of the annotation?
8. Why should a read-only custom query be explicitly marked read-only when running on a Neo4j cluster?

**Practice exercise:** Build an order-placement use case with three repositories to read a customer, read a product, and save an order. Use **Neo4jClient** to perform a conditional stock update and create an event node; use **Neo4jTemplate** to re-read the order by code. Place **@Transactional** on the public service method. Write tests for the success case and for intentionally throwing an exception after saving the order to prove that stock, order, and event roll back together. Then replace one secondary operation with **REQUIRES_NEW** and observe which data remains when the outer transaction fails.

## References

- [Spring Data Neo4j — FAQ: Transaction orchestration, TransactionTemplate and read-only transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — Neo4jTransactionManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j — Neo4jClient and transaction integration](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Boot — Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Framework — @Transactional settings](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — Rolling back a declarative transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
