# Neo4j and Spring Application Transaction Boundaries

A business operation in an application typically consists of multiple graph operations: creating an order, linking the order to a customer, adding product line items, and updating the status. If only one operation succeeds while the others fail, the data can end up in an inconsistent, partial state. Transactions group operations belonging to the same business workflow into a single commit or rollback unit.

In Spring Data Neo4j (SDN), it is important to distinguish between two boundary layers. Neo4j manages transactions executed on the database; Spring manages transaction boundaries at the application method or use-case level. `Neo4jTransactionManager` bridges these two layers so that repositories and `Neo4jClient` participate in the same Neo4j transaction when properly configured.

## 1. What is a Neo4j Transaction?

A transaction is a unit of work on the database. A transaction can contain multiple Cypher statements and ensures that changes are committed together or rolled back together. Neo4j provides ACID properties:

- **Atomicity:** either all changes in the transaction are recorded, or no changes are retained upon rollback.
- **Consistency:** the transaction must transition the graph from one valid state to another valid state according to the database's rules.
- **Isolation:** concurrent transactions are controlled to avoid seeing uncommitted changes; Neo4j's default isolation level is read committed.
- **Durability:** after a successful commit, data is persisted durably according to the database's recovery mechanism.

For example, a place-order operation needs to create an `Order` node, link it to a `Customer`, and add relationships to `Product` nodes. If adding the last line item fails, the application should not leave behind an order with only a partial set of products.

```cypher
CREATE (o:Order {orderNumber: $orderNumber, status: "NEW"})
WITH o
MATCH (c:Customer {customerId: $customerId})
CREATE (c)-[:PLACED]->(o)
```

The Cypher snippet above is a single query. When a business workflow consists of multiple separate queries with Java logic in between, a transaction is needed to wrap all those queries so they commit or roll back together.

## 2. Distinguishing Driver, Session, and Transaction

The Neo4j Java Driver has three related but non-synonymous concepts:

| Component | Role |
| --- | --- |
| `Driver` | Object that manages connection configuration and the connection pool; typically shared across the application |
| `Session` | Context for communicating with the database, maintaining causal consistency, and creating transactions |
| `Transaction` | The actual unit of work on the server, containing one or more queries and being committed/rolled back |

A `Session` is not a transaction. A session can run multiple sequential transactions, but it can have at most one active transaction at a time. Sessions are not thread-safe; you can share a `Driver` across threads, but each thread needs its own session.

```mermaid
flowchart TD
    A[Shared Driver] --> B[Thread A Session]
    A --> C[Thread B Session]
    B --> D[Transaction A]
    C --> E[Transaction B]
    D --> F[Query 1]
    D --> G[Query 2]
    E --> H[Query 3]
    F --> I[Commit or rollback A]
    G --> I
    H --> J[Commit or rollback B]
```

Always close the session when finished. With the Java Driver, use try-with-resources so the session is returned to the connection pool even if an exception occurs.

## 3. Ways to Create Transactions with the Neo4j Java Driver

The Driver provides three common ways to run queries:

| Execution Mode | Characteristics | When Appropriate |
| --- | --- | --- |
| Implicit/auto-commit (`Session.run`) | A single query runs in an automatic transaction; the result must be consumed to ensure completion | Simple queries or special cases such as `CALL { ... } IN TRANSACTIONS` |
| Managed transaction (`executeRead`, `executeWrite`) | The Driver manages begin/commit/rollback and can retry transient errors | Multiple queries in one unit of work in applications using the Driver directly |
| Explicit transaction (`beginTransaction`) | The application manually calls `commit()` or `rollback()` | When fine-grained control over the transaction lifecycle is needed |

### Managed Transaction with `executeWrite`

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public class DriverOrderWriter {

    private final Driver driver;

    public DriverOrderWriter(Driver driver) {
        this.driver = driver;
    }

    public void createOrder(String orderNumber, String customerId) {
        try (Session session = driver.session(
                SessionConfig.builder().withDatabase("neo4j").build())) {

            session.executeWrite(tx -> {
                tx.run("""
                    CREATE (o:Order {orderNumber: $orderNumber})
                    """, Map.of("orderNumber", orderNumber)).consume();

                tx.run("""
                    MATCH (c:Customer {customerId: $customerId})
                    RETURN c.customerId AS customerId
                    """, Map.of("customerId", customerId)).single();

                tx.run("""
                    MATCH (c:Customer {customerId: $customerId})
                    MATCH (o:Order {orderNumber: $orderNumber})
                    CREATE (c)-[:PLACED]->(o)
                    """, Map.of(
                        "customerId", customerId,
                        "orderNumber", orderNumber
                    )).consume();

                return null;
            });
        }
    }
}
```

The `executeWrite` callback contains three queries. Calling `.single()` requires a customer record to exist; if the customer is not found, it throws an exception and rolls back the transaction, including the order node created in the first query. If the callback completes normally, the Driver commits the transaction. The Driver can also re-run the transaction function when encountering certain transient errors.

Because the callback can be executed multiple times, it must be retry-safe. Do not send emails, call payment services, or mutate state outside the database directly inside the callback if those operations lack an idempotency mechanism. Perform only database operations inside the callback; handle side effects after commit or use the outbox/event pattern.

### Explicit Transaction

```java
import java.util.Map;

import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;

try (Session session = driver.session();
     Transaction tx = session.beginTransaction()) {

    tx.run("CREATE (:AuditEvent {eventId: $id})", Map.of("id", eventId))
        .consume();

    if (shouldKeepEvent) {
        tx.commit();
    } else {
        tx.rollback();
    }
}
```

If an explicit transaction is closed without committing, the Driver rolls back the transaction. This approach provides explicit control over when to commit, but the application must handle errors, resource closing, and appropriate retries on its own.

## 4. Transaction Boundaries at the Spring Application Level

A business operation often spans multiple repositories and services. If each repository opens and closes its own transaction, the application has difficulty guaranteeing that the entire use case is atomic. Spring solves this with its transaction abstraction: the service declares boundaries using `@Transactional`, while a concrete `PlatformTransactionManager` performs begin, commit, and rollback on the corresponding resource.

For imperative SDN, the transaction manager is `Neo4jTransactionManager`. It is a `PlatformTransactionManager` implementation that synchronizes a native Neo4j session/transaction pair with a Spring transaction. `@Transactional` thus describes the boundary at the application level, while Neo4j executes the actual transaction on the database.

```mermaid
sequenceDiagram
    participant API as Controller
    participant S as Spring Service
    participant TM as Neo4jTransactionManager
    participant R as Repository
    participant C as Neo4jClient
    participant DB as Neo4j
    API->>S: placeOrder(...)
    S->>TM: start transaction via proxy
    TM->>DB: open session and transaction
    S->>R: save(order)
    R->>DB: query in current transaction
    S->>C: query(...).run()
    C->>DB: query in same transaction
    S-->>TM: method completes
    TM->>DB: commit
    TM-->>API: return result
```

Operations through repositories and `Neo4jClient` can share a Spring transaction if they are configured with the same `Driver` instance and the same transaction context.

## 5. Using `@Transactional` at the Service Boundary

Place `@Transactional` on a service method representing a complete business operation. For example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.neo4j.core.Neo4jClient;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final Neo4jClient neo4jClient;

    public OrderService(
        OrderRepository orderRepository,
        Neo4jClient neo4jClient
    ) {
        this.orderRepository = orderRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public String placeOrder(PurchaseOrder order, String customerId) {
        orderRepository.save(order);

        neo4jClient.query("""
                MATCH (c:Customer {customerId: $customerId})
                MATCH (o:Order {orderNumber: $orderNumber})
                MERGE (c)-[:PLACED]->(o)
                RETURN o.orderNumber AS orderNumber
                """)
            .bind(customerId).to("customerId")
            .bind(order.getOrderNumber()).to("orderNumber")
            .fetch().one()
            .orElseThrow(() -> new IllegalStateException(
                "Customer or order was not found"
            ));

        return order.getOrderNumber();
    }
}
```

If `save(order)` succeeds but the query in `Neo4jClient` fails with an exception that causes the transaction to roll back, the changes from both operations will be rolled back together. This only holds when the repository and client participate in the same Neo4j transaction; creating a separate Driver or opening an independent transaction manually can break that synchronization.

A query that finds no node typically simply returns no records rather than throwing an exception on its own. Therefore, the example calls `.fetch().one().orElseThrow(...)` to turn a missing customer or order into a business error, thereby triggering a rollback.

If the application has only one transaction manager, `@Transactional` uses that manager by default. When there are multiple managers, explicitly specify the appropriate manager using `@Transactional(transactionManager = "neo4jTransactionManager")` or the corresponding qualifier.

## 6. Configuring `Neo4jTransactionManager`

Spring Boot with the SDN starter usually auto-configures the necessary beans. If the application uses custom configuration or needs to specify database selection explicitly, you can declare the transaction manager:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class Neo4jTransactionConfiguration {

    @Bean("neo4jTransactionManager")
    PlatformTransactionManager neo4jTransactionManager(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider
    ) {
        return new Neo4jTransactionManager(driver, databaseSelectionProvider);
    }
}
```

The transaction manager bean must receive the same `Driver` that SDN uses to create repositories and `Neo4jClient`. If you manually create a `Neo4jClient` from a different Driver, that client cannot synchronize with the transaction managed by the manager.

When specifying databases dynamically or using multiple databases, the transaction manager and the client need to use the same database selection rules. If a transaction is open for one database while a query runs against another database, you should not expect the two operations to be in the same native transaction.

## 7. Do `Neo4jClient` and Raw Driver Participate in Spring Transactions?

Not every way of accessing Neo4j automatically participates in a Spring transaction.

| Access Method | Integration with Spring Transaction |
| --- | --- |
| SDN repository | Yes; uses the configured SDN transaction manager |
| `Neo4jClient` / `ReactiveNeo4jClient` | Yes; the client must use the same Driver as the corresponding transaction manager |
| Neo4j Java Driver manually opening a `Session` and calling `executeWrite` | Manages the Driver's own transaction; does not automatically join an open Spring transaction |
| Another manually created Driver instance | Does not synchronize with a transaction manager using a different Driver |

SDN `Neo4jClient` is designed to integrate with Spring's application-level transactions. The raw Driver is still useful when low-level control is needed, but `session.executeWrite(...)` opens its own managed transaction. Do not call this inside `@Transactional` and assume it acts as a child transaction of Spring. If you need low-level queries inside a Spring transaction, use `Neo4jClient` or the mechanism for obtaining a synchronized transaction according to the SDN documentation.

## 8. Method Boundaries and Spring's Proxy Mechanism

In the default proxy mode, Spring creates a proxy around a bean that has `@Transactional`. Transaction advice is only applied when a call from another bean goes through the proxy.

```java
@Service
public class ImportService {

    public void importAll() {
        importOneBatch(); // self-invocation
    }

    @Transactional
    public void importOneBatch() {
        // Database operations here
    }
}
```

In this example, `importAll()` calls a method on the same object directly. This internal call does not go through the proxy, so `@Transactional` on `importOneBatch()` does not create a new transaction. A simple solution is to place the transaction on a public method called from outside or move the transactional logic to another Spring bean.

Place the annotation on concrete service classes/methods for easier control. With interface proxies, the method must be public and present on the proxied interface. Do not call transactional methods inside a constructor or `@PostConstruct`, because the proxy is not ready yet.

Spring's imperative transactions are bound to the current thread of execution. Do not offload part of the work to `@Async`, a thread pool, or a parallel stream and expect operations on another thread to automatically join the open transaction. If work runs on another thread, design a separate transaction and pass the necessary data across that boundary.

## 9. Commit and Rollback Rules of `@Transactional`

When a transactional method completes normally, Spring instructs the transaction manager to commit. When an exception matching the rollback rules escapes the method, Spring rolls back the transaction.

Spring defaults:

- `RuntimeException` and `Error` trigger a transaction rollback.
- Checked exceptions do not trigger a rollback automatically.
- `rollbackFor` adds exception types that should trigger a rollback.
- `noRollbackFor` specifies exception types that should not trigger a rollback.

Example requiring rollback for checked exceptions as well:

```java
@Transactional(rollbackFor = Exception.class)
public void placeOrder(PurchaseOrder order) throws OrderValidationException {
    orderRepository.save(order);

    if (!inventoryIsValid(order)) {
        throw new OrderValidationException("Inventory is not valid");
    }
}
```

If an exception is caught inside the method and not rethrown, Spring may consider the method to have completed normally and commit. If you want a rollback after catching an error, rethrow the exception or mark the transaction as rollback-only using the appropriate API. Do not swallow an exception and expect the transaction to roll back automatically.

## 10. Transaction Propagation: Methods Participating in the Same Use Case

Propagation determines how a transactional method behaves when a current transaction already exists:

| Propagation | Behavior |
| --- | --- |
| `REQUIRED` | Joins the current transaction; creates a new one if none exists. This is the default. |
| `REQUIRES_NEW` | Suspends the current transaction and creates an independent new transaction. |
| `MANDATORY` | Requires an existing transaction; throws an error if none exists. |
| `SUPPORTS` | Joins a transaction if one exists; otherwise executes without a transaction opened by this method. |
| `NOT_SUPPORTED` | Suspends the current transaction and executes outside a transaction. |

Example of two services participating in one business workflow:

```java
@Service
public class OrderService {

    private final AuditService auditService;

    @Transactional
    public void placeOrder(PurchaseOrder order) {
        orderRepository.save(order);
        auditService.recordOrderCreated(order.getOrderNumber());
    }
}

@Service
public class AuditService {

    @Transactional(propagation = Propagation.REQUIRED)
    public void recordOrderCreated(String orderNumber) {
        auditRepository.save(new AuditEvent(orderNumber, "ORDER_CREATED"));
    }
}
```

Because `REQUIRED` joins the current transaction, writing the audit record and saving the order commit or roll back together. If the audit needs to persist independently even when the order fails, that is a different requirement; `REQUIRES_NEW` can be considered, but keep in mind that the new transaction commits independently and is not rolled back with the outer transaction.

Do not assume `NESTED` creates a savepoint inside a Neo4j transaction. Nested/savepoint support depends on the transaction manager and resource; use propagation modes supported by the manager and test the actual behavior.

## 11. Isolation, Locking, and Concurrent Updates

Neo4j uses read committed as its default isolation level. A transaction reading a node does not hold a read lock preventing another transaction from updating that node. Therefore, if two transactions both read a value, compute in Java, and write it back later, a lost update can occur.

Unsafe example when two requests update a balance concurrently:

```java
Account account = accountRepository.findById(accountId).orElseThrow();
account.setBalance(account.getBalance() + amount);
accountRepository.save(account);
```

Two transactions can both read the old balance before either commits. Depending on how the query is generated and how locks are acquired, the final result might not reflect both additions.

For direct arithmetic on a property, let the read and write happen in the same Cypher statement:

```cypher
MATCH (a:Account {accountId: $accountId})
SET a.balance = a.balance + $amount
RETURN a.balance AS balance
```

When a write expression depends directly on the property being read, Cypher can acquire a write lock before reading the value, helping prevent lost updates in this case. For complex logic spanning multiple queries, evaluate explicit locking or an appropriate update design. `@Transactional` ensures an atomic boundary, but it does not automatically make every read-modify-write operation serializable.

Neo4j manages write locks on nodes and relationships automatically when needed. A transaction holds locks until commit or rollback. When multiple transactions write to the same nodes/relationships, they may have to wait for each other; deadlocks can also occur if transactions acquire locks in different orders. You can reduce contention by updating in a consistent order, avoiding long transactions, and not holding transactions while calling external services.

## 12. Keep Transactions Short and Do Not Mix External Side Effects

A transaction should encompass the work requiring atomicity in Neo4j, but it should not span slow non-database operations:

- Avoid calling HTTP services or sending emails while holding a transaction whenever possible.
- Do not wait for user input or confirmation inside a transaction.
- Do not perform heavy computation while holding locks.
- Do not use a retried transaction callback to call external services without idempotency.
- Put events that need to be emitted after commit into an outbox or a reliable processing mechanism.

If the application writes to both Neo4j and a relational database, a single `@Transactional` does not automatically create an atomic transaction across both systems. Spring selects the transaction manager by configuration/qualifier; a Neo4j manager and a separate JDBC manager are two distinct boundaries. Only use global transactions when all resources and the coordinator are configured to support them; otherwise, design a saga, outbox, or compensating workflow suitable for the business requirements.

## 13. Using `TransactionTemplate` for Programmatic Control

If you do not want to place annotations on service methods, you can use `TransactionTemplate` to create an explicit Spring-managed transaction boundary:

```java
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class OrderBatchService {

    private final TransactionTemplate transactionTemplate;
    private final OrderRepository orderRepository;

    public OrderBatchService(
        PlatformTransactionManager transactionManager,
        OrderRepository orderRepository
    ) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.orderRepository = orderRepository;
    }

    public String createOrder(PurchaseOrder order) {
        return transactionTemplate.execute(status -> {
            orderRepository.save(order);
            return order.getOrderNumber();
        });
    }
}
```

`TransactionTemplate` uses the injected transaction manager. When the callback returns normally, Spring commits; when an exception escapes, Spring applies the transaction manager's rollback rules. This approach is useful when the transaction boundary wraps only a small block of code or requires programmatic control.

## 14. Reactive Transactions Differ from Imperative Transactions

This article focuses on synchronous/imperative transactions. SDN has two separate transaction managers:

| Model | Transaction Manager | Client |
| --- | --- | --- |
| Imperative | `Neo4jTransactionManager` | `Neo4jClient` |
| Reactive | `ReactiveNeo4jTransactionManager` | `ReactiveNeo4jClient` |

Do not mix `Neo4jTransactionManager` with `ReactiveNeo4jClient` and expect the transaction context to be shared. Reactive transactions are bound to the Reactor context and require methods returning reactive types such as `Mono` or `Flux`; imperative transactions are bound to Spring's synchronous call thread. Use the right client/manager pair for the application model.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Repository wrote data but client query did not roll back together | Client uses a different Driver or opens its own transaction | Use the same Driver and Spring-managed `Neo4jClient` |
| `@Transactional` has no effect | Self-invocation or method call does not go through proxy | Call through the bean proxy; place the transaction at the outer service boundary |
| Checked exception thrown but data still committed | Spring does not roll back checked exceptions by default | Declare `rollbackFor` or configure appropriate rollback rules |
| Exception caught but data still committed | Exception swallowed, method ends normally | Rethrow the exception or mark the transaction as rollback-only |
| Two concurrent updates lose one change | Separate read-modify-write under read committed | Use an atomic Cypher update or appropriate locking |
| Transaction holds locks too long | HTTP calls, waiting, or heavy processing inside the transaction | Shorten the transaction and move side effects outside |
| Deadlock when updating multiple nodes | Transactions acquire locks in different orders | Update in a consistent order, with bounded retries |
| Annotation used for both Neo4j and JDBC but they do not roll back together | Multiple independent transaction managers | Choose a supported global transaction or use outbox/saga |

## 16. Transaction Boundary Design Checklist

1. Identify which use cases need to commit/roll back as a single unit.
2. Place `@Transactional` on the service method representing that use case.
3. Ensure the transaction manager is `Neo4jTransactionManager` for imperative SDN.
4. Ensure repositories, `Neo4jClient`, and the manager use the same Driver instance.
5. Use the default `REQUIRED` propagation so child services participate in the current transaction when appropriate.
6. Define rollback rules for checked exceptions and avoid swallowing exceptions.
7. Do not mix independent Driver-managed transactions into a Spring transaction unintentionally.
8. Check concurrency, lost updates, lock contention, and deadlocks for frequently written nodes.
9. Keep transactions short; move external side effects after commit or use an outbox.
10. Test actual rollback behavior using integration tests against Neo4j, not just checking for the annotation's presence.

## Conclusion

A Neo4j transaction is the ACID unit executed on the database; a Spring transaction is the business boundary declared by the application. `Neo4jTransactionManager` bridges these two layers so repositories and `Neo4jClient` share the same transaction when sharing a Driver and transaction context. Placing `@Transactional` at the service boundary allows multiple graph operations to commit or roll back together. Understanding propagation, rollback rules, proxies, read-committed isolation, and locking helps prevent partial data, lost updates, and deadlocks. For raw Driver operations, multiple resources, or reactive flows, choose the right transaction model instead of assuming all database calls automatically join the same transaction.

## References

- [Spring Data Neo4j 8.1.2 — Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j 8.1 — Neo4jClient and Spring transaction integration](https://docs.spring.io/spring-data/neo4j/reference/8.1/appendix/neo4j-client.html)
- [Spring Framework 6.2 — Using `@Transactional`](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html)
- [Neo4j Java Driver Manual — Run your own transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Operations Manual — Database internals and transactional behavior](https://neo4j.com/docs/operations-manual/current/database-internals/)
- [Neo4j Operations Manual — Concurrent data access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
