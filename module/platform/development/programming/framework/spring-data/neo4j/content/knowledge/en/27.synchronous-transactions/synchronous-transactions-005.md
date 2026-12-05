# Neo4jTransactionManager and Thread-Bound Resources

This lesson belongs to the **Synchronous Transactions** chapter of the **SPRING_DATA_NEO4J** module. In an imperative (synchronous) Spring Data Neo4j application, a service can call multiple repositories, `Neo4jTemplate`, or `Neo4jClient` within the same business operation. For these calls to read and write within the same Neo4j transaction, Spring must manage and share the active session and transaction properly.

`Neo4jTransactionManager` is Spring's `PlatformTransactionManager` implementation for native Neo4j transactions. It synchronizes a Neo4j Java Driver session/transaction pair with a Spring transaction. In the imperative model, Spring holds transaction resources in a context bound to the current execution thread. SDN components using the same `Driver` can find and join that transaction.

The key point to remember is that **the Driver can be shared across threads, whereas a Session and Transaction belong to a specific transaction**. Do not store a session in a singleton service, pass a session to another thread, or assume that a direct Java Driver call automatically participates in a Spring-managed transaction.

## 1. Role of Neo4jTransactionManager

`Neo4jTransactionManager` implements `PlatformTransactionManager` and manages native transactions through the Neo4j Java Driver. When Spring starts a transaction, the manager creates or retrieves an appropriate session, starts a native transaction, and synchronizes their lifecycle with the Spring transaction.

In an imperative transaction, the main resources can be visualized as follows:

| Resource | Role | Lifecycle |
|---|---|---|
| `Driver` | Connects to Neo4j, manages the connection pool, and creates sessions | Typically a shared bean in the application context |
| `Session` | Channel for working with the database and managing native transactions | Bound to a transaction; closed upon completion |
| Native `Transaction` | Groups Cypher statements that must commit or roll back together | Started, committed, or rolled back by the transaction manager |
| Spring transaction context | Stores transaction state and resources for the current thread | Exists within the Spring transaction boundary |

The `Neo4jTransactionManager` class synchronizes a native session/transaction pair with a Spring transaction. When an active transaction exists, `Neo4jClient` can obtain the corresponding native transaction from the SDN infrastructure. If no Spring transaction is running, there is no managed native transaction to reuse through this mechanism.

## 2. What Is a Thread-Bound Resource?

In Spring's imperative transaction model, transaction resources are stored in `TransactionSynchronizationManager` keyed to the current thread's context. This mechanism is commonly called a **thread-bound resource**.

With SDN, `Driver` is the key synchronization object used to locate the corresponding Neo4j resources. When `Neo4jTransactionManager` opens a transaction, it registers the associated resources with Spring. SDN calls using the same `Driver` within the same thread and transaction context can join the active transaction.

The execution flow can be visualized as follows:

```text
Thread T1
  |
  +-- Spring @Transactional begins
  |      |
  |      +-- Neo4jTransactionManager opens Session S1
  |      +-- Starts native Transaction TX1
  |      +-- Binds Neo4j resources to T1's transaction context
  |
  +-- PersonRepository.save(...)
  |      +-- Uses TX1
  |
  +-- Neo4jTemplate.findAll(...)
  |      +-- Uses TX1
  |
  +-- Neo4jClient.query(...)
  |      +-- Uses TX1
  |
  +-- Spring commits or rolls back
         +-- Ends TX1
         +-- Closes Session S1 and releases resources
```

This is the conceptual model of transaction sharing. The application does not need to manually fetch `Session` or `Transaction` from the thread context. Repositories, templates, and clients configured with the same SDN infrastructure handle joining the transaction.

## 3. Why Do the Same Thread and Same Driver Matter?

Transaction reuse relies on the active context. Key factors include:

- The call executes on the same imperative thread that holds the Spring transaction.
- SDN components use the same `Driver` instance managed by the transaction manager.
- The client's database selection and user selection match the opened transaction.
- Calls go through Spring/SDN transaction-integrated infrastructure.

If a service calls a repository and then calls a `Neo4jClient` configured with the same Driver and database, both operations can participate in the same native transaction. If you create a different `Driver` or manually open a session with a standalone Driver, that operation will not automatically use the Spring-managed transaction.

With multi-database configurations or impersonation, `DatabaseSelectionProvider` and `UserSelectionProvider` must be shared consistently between `Neo4jClient` and `Neo4jTransactionManager`. A transaction started for a specific database/user cannot be treated as a shared transaction for all databases or all users.

## 4. Configuring the Transaction Manager

### With Spring Boot

When using `spring-boot-starter-data-neo4j`, Spring Boot auto-configures `Driver`, `Neo4jClient`, `Neo4jTemplate`, and the transaction manager based on connection settings. In standard cases, there is no need to create a second `Neo4jTransactionManager`.

Example connection configuration:

```yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: secret
  data:
    neo4j:
      database: graphdb
```

The application can use `@Transactional` on the service to open transaction boundaries. Spring Boot manages the transaction infrastructure and uses the configured driver.

### Explicit Configuration Without Boot Auto-Configuration

For manual configuration, declare the transaction manager using the exact `Driver` and `DatabaseSelectionProvider` used for the client:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class Neo4jTransactionConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(
            Driver driver,
            DatabaseSelectionProvider databaseSelectionProvider) {
        return new Neo4jTransactionManager(driver, databaseSelectionProvider);
    }
}
```

This example assumes `Driver` and `DatabaseSelectionProvider` are already declared in the application context. If extending `AbstractNeo4jConfig`, the base configuration class already provides the required SDN beans; do not declare a duplicate transaction manager bean unless actively replacing the configuration.

## 5. Repositories, Template, and Client Participating in One Transaction

A service can coordinate multiple SDN abstractions in a single method:

```java
import com.example.graph.domain.Order;
import com.example.graph.repository.OrderRepository;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final Neo4jTemplate neo4jTemplate;
    private final Neo4jClient neo4jClient;

    public OrderService(
            OrderRepository orderRepository,
            Neo4jTemplate neo4jTemplate,
            Neo4jClient neo4jClient) {
        this.orderRepository = orderRepository;
        this.neo4jTemplate = neo4jTemplate;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void placeOrder(Order order) {
        orderRepository.save(order);

        neo4jTemplate.save(order.getCustomer());

        neo4jClient.query("""
                MATCH (c:Customer {id: $customerId})
                SET c.lastOrderAt = datetime()
                """)
            .bind(order.getCustomer().getId()).to("customerId")
            .run();
    }
}
```

Because all three abstractions use the same SDN infrastructure within a `@Transactional` service call, the operations can participate in the same Neo4j transaction. If the last statement fails and an exception rolls back the transaction, the earlier changes in the transaction are rolled back as well.

`Neo4jClient` is the integration point between SDN and Spring transactions. It allows running custom Cypher while still joining the active transaction. You do not need to call `Neo4jTransactionManager.retrieveTransaction(...)` directly; that method is an internal mechanism SDN uses to provide the native transaction to the client.

## 6. TransactionTemplate for Programmatic Synchronous Operations

When you do not want to use annotations, or need to open a transaction inside a private method, you can use `TransactionTemplate`:

```java
import com.example.graph.repository.InventoryRepository;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class InventoryService {

    private final TransactionTemplate transactionTemplate;
    private final InventoryRepository inventoryRepository;
    private final Neo4jClient neo4jClient;

    public InventoryService(
            PlatformTransactionManager transactionManager,
            InventoryRepository inventoryRepository,
            Neo4jClient neo4jClient) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.inventoryRepository = inventoryRepository;
        this.neo4jClient = neo4jClient;
    }

    public void reserve(String sku, int quantity) {
        transactionTemplate.executeWithoutResult(status -> {
            inventoryRepository.decreaseAvailable(sku, quantity);

            neo4jClient.query("""
                    MATCH (p:Product {sku: $sku})
                    SET p.reserved = coalesce(p.reserved, 0) + $quantity
                    """)
                .bind(sku).to("sku")
                .bind(quantity).to("quantity")
                .run();
        });
    }
}
```

`TransactionTemplate` uses the same `PlatformTransactionManager` as `@Transactional`. Repository and client operations inside the callback join the transaction opened by the template. If the callback throws an exception, the transaction is rolled back according to Spring's rules.

If the application has multiple transaction managers, inject the right manager with `@Qualifier` when creating `TransactionTemplate`; otherwise, Spring may pick a default manager that does not manage Neo4j.

## 7. Lifecycle of Transaction Resources

An imperative transaction typically goes through these stages:

1. **Begin:** Spring invokes `Neo4jTransactionManager` when a transactional method is called.
2. **Open resources:** The manager creates a session and native transaction matching the Driver, database, and user selection.
3. **Bind resources:** Resources are registered in the current thread's transaction context so SDN operations can reuse them.
4. **Execute:** Repositories, templates, and clients use the active native transaction.
5. **Complete:** Spring requests commit or rollback on the native transaction.
6. **Cleanup:** The session is closed and resources are released from the transaction context.

The application does not manually close sessions managed by `Neo4jTransactionManager`. If you open a session manually, the application is responsible for closing the session with try-with-resources and managing the transaction independently.

## 8. Thread-Bound Resources Do Not Propagate to Other Threads

Imperative transactions are bound to the current thread. If code switches to another thread, the new thread does not automatically inherit the original thread's transaction resources.

Example where the transaction is not shared as expected:

Suppose a service has injected both repositories and has `person` and `movie` variables to save:

```java
import java.util.concurrent.CompletableFuture;

import com.example.graph.domain.Movie;
import com.example.graph.domain.Person;
import com.example.graph.repository.MovieRepository;
import com.example.graph.repository.PersonRepository;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void updateGraph() {
    personRepository.save(person);

    CompletableFuture.runAsync(() -> {
        movieRepository.save(movie);
    });
}
```

The call inside `CompletableFuture` runs on a different thread. It does not automatically join the transaction open on the thread calling `updateGraph()`. Committing or rolling back the outer method does not control the independent transaction created on the new thread.

Similar scenarios include:

- `@Async` or an executor service.
- `CompletableFuture` and callbacks running on a thread pool.
- `parallelStream()` or parallel processing.
- Manually spawning a `Thread`.
- Dispatching work to a scheduler or another worker.

If work on another thread needs a transaction, call a public service method annotated with `@Transactional` through a Spring proxy inside that worker. A new transaction is opened on the worker thread. If a single atomic business unit is required, do not split database operations across independent threads; run them sequentially in the same transaction or design an appropriate coordination mechanism.

Example of a worker opening its own transaction:

```java
import com.example.graph.domain.Movie;
import com.example.graph.repository.MovieRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieWorker {

    private final MovieRepository movieRepository;

    public MovieWorker(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public void saveMovie(Movie movie) {
        movieRepository.save(movie);
    }
}
```

The worker must be invoked through the proxied Spring bean. `@Transactional` relies on proxies; calling another transactional method via `this.saveMovie(...)` within the same object does not create a new transaction or apply that method's own propagation.

### Difference from Reactive Transactions

Thread-bound resources are the model for imperative transactions. With `ReactiveNeo4jTransactionManager`, Spring manages transactions in the publisher's Reactor Context rather than binding them to a fixed thread. A reactive chain can switch threads while the transaction context still propagates with the reactive subscription. Therefore, do not apply imperative `ThreadLocal` rules to reactive flows, and do not mix imperative repositories with reactive clients expecting them to join the same transaction.

## 9. Drivers Can Be Shared, Sessions Cannot Be Shared Arbitrarily

The Neo4j Java Driver is designed to be shared across threads. `Session` is not thread-safe; each thread needs its own session. `Transaction` is also tied to a session and should not be passed across threads for concurrent use.

In an SDN application:

- Inject and share the Spring-managed `Driver` bean.
- Let `Neo4jTransactionManager` manage the session/transaction of Spring transactions.
- Do not store a `Session` or `Transaction` in a singleton service field.
- Do not pass a Spring-managed native transaction to an executor or callback running on another thread.
- If using the Driver directly outside a Spring transaction, open the session within method scope and close it with try-with-resources.

Example of standalone Driver usage:

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("CREATE (:AuditEvent {name: $name})", Map.of("name", "import"));
        return null;
    });
}
```

This snippet opens its own Driver-managed session and transaction. It does not automatically join an active Spring transaction in the same method. If the same Spring transaction is needed, use `Neo4jClient`, repositories, or templates; these abstractions already integrate transaction management.

## 10. Propagation and Joining the Active Transaction

`@Transactional` defaults to `Propagation.REQUIRED`. If the current thread already has a transaction managed by the same transaction manager, the next call joins that transaction. If none exists, Spring opens a new transaction.

```java
import com.example.graph.domain.Customer;
import com.example.graph.domain.Order;
import com.example.graph.repository.CustomerRepository;
import com.example.graph.repository.OrderRepository;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void createCustomerAndOrder(Customer customer, Order order) {
    customerRepository.save(customer);
    orderRepository.save(order);
}
```

Both repository calls share the transaction opened by the service. If `createOrder()` on another service also uses `REQUIRED` and is invoked through a Spring proxy, that method joins the active transaction.

`REQUIRES_NEW` requests an independent transaction. Spring suspends the current transaction, opens a new transaction, and restores the outer transaction after the inner transaction completes:

This method should reside on a separate Spring bean and be invoked through its proxy for `REQUIRES_NEW` propagation to take effect:

```java
import com.example.graph.domain.AuditEvent;
import com.example.graph.repository.AuditRepository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditEvent(AuditEvent event) {
    auditRepository.save(event);
}
```

If the outer transaction rolls back after the audit transaction has committed, the audit record in the independent transaction can still be retained. Only use this propagation when that is the desired business behavior.

`NESTED` does not mean Neo4j creates a nested native transaction or a savepoint inside the same transaction. Check transaction manager support and do not use `NESTED` as a way to partially roll back part of the graph without an explicitly supported mechanism.

## 11. Selecting the Right Transaction Manager with Multiple Data Sources

An application may use both Neo4j and a relational database simultaneously. Each resource needs its own transaction manager, such as `neo4jTransactionManager` and `transactionManager` for the relational database.

When multiple transaction managers exist, explicitly specify the manager for the method:

This example assumes the `PersonRepository` bean is injected into the service and the Neo4j transaction manager is registered under the specified name:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import org.springframework.transaction.annotation.Transactional;

@Transactional(transactionManager = "neo4jTransactionManager")
public void updateGraph() {
    personRepository.save(person);
}
```

The Neo4j `PlatformTransactionManager` bean must be registered under the name `neo4jTransactionManager` for the qualifier in the annotation to match. If the configuration uses a different bean name, specify the actual name.

A method using `@Transactional` with one transaction manager does not automatically create a distributed transaction across all other databases. If a method calls both a Neo4j repository and a relational repository, each manager may manage its own transaction. Rolling back one manager does not automatically roll back resources controlled by another manager.

If multiple systems must be coordinated, choose a solution suited to your resource and infrastructure capabilities, or use outbox/saga with retries and compensating actions. Do not assume a Neo4j thread-bound resource covers resources outside Neo4j.

## 12. Read-Only Transactions and Bookmarks

`@Transactional(readOnly = true)` describes a read-only transaction. In a Neo4j cluster, marking read-only helps SDN and Driver infrastructure route read queries appropriately for primary/secondary architecture. This is metadata about transaction intent, not a security authorization mechanism; custom queries with write operations must still be declared and controlled properly.

```java
import java.util.List;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public List<Person> findPeople() {
    return personRepository.findAll();
}
```

Bookmarks are a separate mechanism from thread-bound resources. The transaction manager/SDN uses bookmarks to maintain causal consistency across transactions, especially in a cluster. A subsequent transaction can use a bookmark from a committed transaction to observe earlier changes. A bookmark is not a session and does not keep a transaction open.

In operations on the same thread, SDN manages transactions and bookmarks so subsequent calls read written data as expected. When switching to a new thread or transaction, the old transaction is not carried over; causal consistency across transactions is handled via the bookmark manager.

## 13. Using the Driver Directly Inside a Spring Transaction

This is the mistake most likely to cause data divergence. Example:

Suppose the service has injected `Driver` and `PersonRepository`:

```java
import java.util.Map;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void updatePerson(Person person) {
    personRepository.save(person);

    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run("CREATE (:Log {message: 'person updated'})");
            return null;
        });
    }

    throw new IllegalStateException("force rollback");
}
```

The repository save joins the Spring transaction. However, the session/transaction opened directly via the Driver is an independent transaction. When the method throws an exception, Spring rolls back the repository part; the `Log` creation already committed by the Driver may still remain.

If the goal is to roll back both operations, move the `CREATE (:Log ...)` query to `Neo4jClient` within the same service transaction. Only use the Driver directly when you intentionally want to manage a separate transaction and understand its commit boundary.

## 14. Testing Transactions and Thread-Bound Resources

You should verify both data outcomes and how abstractions participate in transactions. Key scenarios:

1. Call a repository, template, and client in the same `@Transactional` service method; after commit, verify all changes exist.
2. Trigger an exception after multiple operations; verify all changes belonging to the same transaction roll back.
3. Use `TransactionTemplate` to verify operations in the callback join the transaction opened by the template.
4. Call a `REQUIRES_NEW` method; verify the inner transaction can commit independently of the outer transaction.
5. Run work in an executor; verify the worker thread does not inherit the caller thread's imperative transaction.
6. Compare queries via `Neo4jClient` with queries via a standalone Driver session to observe two distinct transaction boundaries.
7. Test multi-database or multi-Driver configurations to ensure the client and transaction manager use the matching provider/Driver.
8. With a cluster, verify bookmark/causal consistency across consecutive transactions if the use case depends on read-your-writes.

In integration tests, inspect data after the transaction ends using a new read transaction. Do not inspect using an independent session that is still open or assume that a query running on another thread will see an uncommitted transaction.

## 15. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Repository and `Neo4jClient` do not roll back together | Client uses a different Driver or transaction manager | Use the same Driver/provider and transaction-integrated SDN abstractions |
| Query in async worker does not join outer transaction | Imperative transactions are bound to the current thread | Open a new transaction in the worker or keep operations sequential |
| Direct Driver data remains after Spring rollback | Driver opens an independent transaction | Use `Neo4jClient` if the same transaction is needed |
| Session errors when shared across threads | Session is not thread-safe | Each thread uses its own session; let SDN manage sessions |
| Calling `REQUIRES_NEW` but result still rolls back with outer | Call bypasses proxy or propagation is not applied | Call through bean proxy and check the transaction manager |
| Client and transaction manager select different databases | Inconsistent provider/database selection | Use the same `DatabaseSelectionProvider` |
| Neo4j transaction does not roll back relational database | Two independent local transaction managers | Use multi-resource coordination or saga/outbox |
| Newly written data not immediately readable in cluster | Causal bookmark not passed/preserved properly | Use SDN's built-in bookmark manager; do not disable bookmarks arbitrarily |

## 16. Rules to Remember

- `Neo4jTransactionManager` is the `PlatformTransactionManager` for native Neo4j transactions.
- The manager synchronizes a Driver session/transaction with a Spring transaction.
- In imperative applications, transaction resources are bound to the current thread and shared via Spring infrastructure.
- Repositories, `Neo4jTemplate`, and `Neo4jClient` using the same infrastructure can participate in one transaction.
- Use the same Driver instance, database selection, and corresponding user selection.
- Drivers can be shared across threads; Sessions are not thread-safe and must not be passed across threads arbitrarily.
- Thread-bound transactions do not propagate automatically across `@Async`, executors, `CompletableFuture`, or parallel streams.
- Calling the Driver directly creates its own transaction; it does not automatically join a Spring transaction.
- Use `TransactionTemplate` when opening an imperative transaction programmatically.
- Bookmarks maintain causal consistency across transactions; they are not open session/transaction resources.
- With multiple transaction managers, specify the manager explicitly and do not assume automatic distributed transactions.

In synchronous Spring Data Neo4j, thread-bound resources are the mechanism that lets multiple SDN operations on the same execution thread share the right native transaction. When keeping the Driver, transaction manager, and thread boundaries consistent, repositories, templates, and clients can work together as a single ACID unit of work. When switching threads or calling the Driver directly, re-establish the transaction boundary to avoid operations executing outside the intended transaction.

## References

- [Spring Data Neo4j 8.1.2 – Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j 8.1.2 – Building blocks](https://docs.spring.io/spring-data/neo4j/reference/introduction-and-preface/building-blocks.html)
- [Spring Data Neo4j 8.1.2 – FAQ: transactions, TransactionTemplate and Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Java Driver Manual – Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
