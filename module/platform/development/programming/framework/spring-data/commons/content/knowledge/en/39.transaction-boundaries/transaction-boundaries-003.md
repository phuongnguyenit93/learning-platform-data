# Coordinating Repositories, Fragments, and Templates in the Same Transaction

## 1. The Boundary Must Cover One Business Outcome

In the **Transaction Boundaries** chapter of the **SPRING_DATA_COMMONS** module, the key question is: when a business operation uses multiple data access paths, what guarantees that they succeed together or are canceled together?

Suppose placing an order consists of three steps:

1. Using a repository to save the order.
2. Using a repository fragment to reserve inventory quantity via conditional SQL.
3. Using a template to write an event into an internal database table.

The desired business outcome is:

~~~text
Order exists + stock reserved + internal event exists
or
No new order + inventory unchanged + no new event
~~~

If the second step fails after the first step has already committed, the application ends up with an order whose stock was not reserved. If the third step commits independently via another connection, a service-side rollback can still leave behind an event that corresponds to no order.

Repositories, fragments, and templates are ways of organizing data access. They do not automatically create three independent transactions, nor do they automatically guarantee the same transaction. You must examine the transaction manager, the managed resource, and the execution context.

## 2. Role of Each Component

| Component | Responsibility in the example | Inference to avoid |
| --- | --- | --- |
| Repository | Saves the order aggregate using the CRUD abstraction | One `save` call does not automatically cover other calls in the service |
| Fragment | Encapsulates the specialized stock reservation operation | Being part of a repository does not mean every resource inside automatically participates |
| Data access template | Runs SQL to write the event and SQL inside the fragment | Having "Template" in the name does not mean it has its own transaction manager |
| Service | Defines the entire order-placement unit of work | The annotation only takes effect when transaction infrastructure actually applies |
| Transaction manager | Starts, joins, commits, or rolls back the appropriate resource | A local manager does not automatically manage every database and every store |

In Spring Data Commons' fragment model, a repository extends an additional interface and uses a corresponding implementation. The implementation can receive dependencies via Spring, such as a `JdbcTemplate`. This is a repository extensibility mechanism, not a transaction guarantee across all stores. [Custom repository implementations documentation](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

Two meanings of "template" must be distinguished:

- **Data access template** such as `JdbcTemplate`, `MongoTemplate`, or `R2dbcEntityTemplate` executes data operations.
- **TransactionTemplate** is an API for defining transaction boundaries via callbacks in imperative flows.

Putting SQL into `JdbcTemplate` does not replace defining a boundary for the entire business operation.

## 3. Conditions for Participating Together

Before writing code, map out the resources:

| Question | Answer in the main example |
| --- | --- |
| Which data access module? | Spring Data JDBC |
| Which store? | A transaction-capable relational database |
| Which resource is managed by the manager? | A shared `DataSource` |
| Which manager? | Bean `ordersTransactionManager` |
| What does the fragment use? | `ordersJdbcTemplate` |
| What does the event-writing template use? | Also `ordersJdbcTemplate` |
| Execution model? | Synchronous calls in an imperative thread |
| Starting point of the unit of work? | Method `placeOrder` on a Spring-managed service |

With a local JDBC transaction manager, Spring binds the transactional connection to the thread context and the `DataSource` resource. `JdbcTemplate` uses Spring's transaction-aware connection acquisition mechanism. As a result, it can participate in an existing transaction instead of opening an independent write path. [DataSourceTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/datasource/DataSourceTransactionManager.html).

Two connection pools pointing to the same URL, account, and database can still hand out two independent connections. In this example, every access path must receive the exact `DataSource` configured for the manager; "same URL" is not enough.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant P as Service proxy
    participant S as OrderService
    participant R as OrderRepository
    participant F as Inventory fragment
    participant T as JdbcTemplate
    participant D as Database
    C->>P: placeOrder(...)
    P->>D: Start transaction T1
    P->>S: Invoke business logic
    S->>R: save order
    R->>D: INSERT in T1
    S->>F: reserveUnits(...)
    F->>T: Conditional UPDATE
    T->>D: UPDATE in T1
    S->>T: Write internal event
    T->>D: INSERT in T1
    S-->>P: Result
    alt All steps and commit succeed
        P->>D: COMMIT T1
        P-->>C: Return result
    else Error requiring rollback occurs
        P->>D: ROLLBACK T1
        P-->>C: Propagate error
    end
~~~

The diagram assumes the caller has no enclosing transaction. If the method joins a caller's transaction, ending the physical transaction belongs to that outer boundary.

## 4. Schema for the Order Placement Problem

The example uses a schema with identity syntax compatible with PostgreSQL or an appropriately configured H2 database:

~~~sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    item_id BIGINT NOT NULL REFERENCES inventory_item(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    customer_ref VARCHAR(120) NOT NULL
);

CREATE TABLE order_event (
    event_id VARCHAR(36) PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    event_type VARCHAR(40) NOT NULL
);
~~~

DDL should be adjusted to the actual dialect. The example requires these tables and statements to participate in the transaction; do not put DDL in the middle of business logic and assume it rolls back like DML on every database.

An initial dataset:

~~~sql
INSERT INTO inventory_item(id, available) VALUES (101, 10);
~~~

The `order_event` table is internal data in the same database. It does not represent sending an email or publishing a message to an external system. A database transaction does not automatically undo those external side effects.

## 5. Configuration So All Access Paths Share the Same Resource

The manual configuration example below assumes a `DataSource` bean named `ordersDataSource` already exists. The repositories and illustrative classes reside in the scanned package; the service and fragment must be component-scanned or declared as beans.

~~~java
import javax.sql.DataSource;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jdbc.repository.config.AbstractJdbcConfiguration;
import org.springframework.data.jdbc.repository.config.EnableJdbcRepositories;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcOperations;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@EnableJdbcRepositories(
    basePackageClasses = {
        PurchaseOrderRepository.class,
        InventoryRepository.class
    },
    transactionManagerRef = "ordersTransactionManager"
)
public class OrdersPersistenceConfig extends AbstractJdbcConfiguration {

    @Bean("ordersTransactionManager")
    PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }

    @Bean("ordersJdbcTemplate")
    JdbcTemplate ordersJdbcTemplate(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    NamedParameterJdbcOperations namedParameterJdbcOperations(
            @Qualifier("ordersJdbcTemplate") JdbcTemplate jdbcTemplate) {
        return new NamedParameterJdbcTemplate(jdbcTemplate);
    }
}
~~~

Here:

- Repositories use the Spring Data JDBC infrastructure provided by `AbstractJdbcConfiguration`.
- `NamedParameterJdbcOperations` uses the same `JdbcTemplate` as the fragment and service.
- The transaction manager receives the exact `ordersDataSource`.
- `transactionManagerRef` selects the manager for the repositories.
- The service method will also explicitly select the `ordersTransactionManager` bean.

The setup structure for JDBC repositories and mapping beans is covered in the [Spring Data JDBC configuration guide](https://docs.spring.io/spring-data/relational/reference/jdbc/getting-started.html); selecting a manager for repositories is described in the [EnableJdbcRepositories API](https://docs.spring.io/spring-data/relational/reference/api/java/org/springframework/data/jdbc/repository/config/EnableJdbcRepositories.html).

`JdbcTransactionManager` is a JDBC transaction manager that adds exception translation during commit/rollback. [JdbcTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/support/JdbcTransactionManager.html).

This is an illustrative configuration for a single group of JDBC repositories. When an application uses Spring Boot auto-configuration, coordinate with existing configuration instead of registering duplicate beans with the same function. With multiple store groups, verify which mapping infrastructure and manager each repository group receives.

## 6. Example Repositories and Fragment

The public types below are intended to reside in separate Java files when placed in a project.

### 6.1. Order Aggregate and Repository

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("purchase_order")
public record PurchaseOrder(
    @Id Long id,
    @Column("item_id") Long itemId,
    int quantity,
    @Column("customer_ref") String customerRef
) {
}
~~~

~~~java
import org.springframework.data.repository.CrudRepository;

public interface PurchaseOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {
}
~~~

Using `record` requires an appropriate Java version. Constructors, mapping, and ID generation mechanisms must be configured according to the project version in use. In the following flow, the code always uses the instance returned by `save` to obtain the ID of the immutable entity.

### 6.2. Inventory Repository Extending a Fragment

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("inventory_item")
public record InventoryItem(@Id Long id, int available) {
}
~~~

~~~java
public interface InventoryReservation {
    void reserveUnits(long itemId, int units);
}
~~~

~~~java
import org.springframework.data.repository.CrudRepository;

public interface InventoryRepository
        extends CrudRepository<InventoryItem, Long>,
                InventoryReservation {
}
~~~

### 6.3. Fragment Implementation Using JdbcTemplate

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class InventoryReservationImpl
        implements InventoryReservation {

    private final JdbcTemplate jdbcTemplate;

    public InventoryReservationImpl(
            @Qualifier("ordersJdbcTemplate")
            JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Override
    public void reserveUnits(long itemId, int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be greater than 0");
        }

        int updated = jdbcTemplate.update(
            """
            UPDATE inventory_item
               SET available = available - ?
             WHERE id = ?
               AND available >= ?
            """,
            units, itemId, units
        );

        if (updated != 1) {
            throw new InsufficientStockException(itemId);
        }
    }
}
~~~

~~~java
public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(long itemId) {
        super("Unable to reserve inventory for item " + itemId);
    }
}
~~~

The name `InventoryReservationImpl` follows the fragment name with the `Impl` suffix. Place it within the corresponding discovery scope; fragment wiring is still part of the configuration that must be verified in the application.

The `available >= ?` condition places the quantity check directly inside the update statement. The code does not use an earlier inventory read as the sole basis for deciding the write. If two requests contend, you must also consider isolation, locking, and the possibility of the database raising concurrency errors; this lesson does not claim that a transaction automatically resolves all contention.

In the example, "item does not exist" and "insufficient inventory" are combined into failure to reserve stock. If your API needs to distinguish them, design an explicit error contract. Any extra read must also be evaluated in the context of data contention.

The fragment intentionally does not start a new transaction on its own. It joins the transaction opened by the service via the `JdbcTemplate` sharing the same resource. If the fragment is allowed to be called standalone, define a separate transaction contract for that call path.

## 7. Service Coordinating All Three Operations

~~~java
import java.util.Objects;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PurchaseOrderRepository orders;
    private final InventoryRepository inventory;
    private final JdbcTemplate jdbcTemplate;

    public OrderService(
            PurchaseOrderRepository orders,
            InventoryRepository inventory,
            @Qualifier("ordersJdbcTemplate")
            JdbcTemplate jdbcTemplate) {
        this.orders = orders;
        this.inventory = inventory;
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public Long placeOrder(
            long itemId, int quantity, String customerRef) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }
        if (customerRef == null
                || customerRef.isBlank()
                || customerRef.length() > 120) {
            throw new IllegalArgumentException("Invalid customerRef");
        }

        PurchaseOrder saved = orders.save(
            new PurchaseOrder(null, itemId, quantity, customerRef)
        );
        Long orderId = Objects.requireNonNull(
            saved.id(), "ID must be assigned after saving"
        );

        inventory.reserveUnits(itemId, quantity);

        int inserted = jdbcTemplate.update(
            """
            INSERT INTO order_event(event_id, order_id, event_type)
            VALUES (?, ?, ?)
            """,
            UUID.randomUUID().toString(),
            orderId,
            "ORDER_PLACED"
        );

        if (inserted != 1) {
            throw new IllegalStateException("Failed to record event");
        }

        return orderId;
    }
}
~~~

Saving the order first and then reserving inventory was chosen to demonstrate rollback of an already-executed operation. A different order can be chosen based on business rules and locking strategy, but every mandatory step must still reside inside the defined boundary.

In Spring Data JDBC, CRUD methods have default transaction configuration. A service with an enclosing transaction is how you organize a unit of work consisting of multiple repository calls; you cannot rely solely on each CRUD method's transaction to achieve a whole-business outcome. [Transactionality in Spring Data JDBC](https://docs.spring.io/spring-data/relational/reference/jdbc/transactions.html).

The caller must invoke the service bean through an active proxy mechanism. In default proxy mode, an internal call like `this.placeOrder(...)` does not trigger the method's interceptor; the annotation also requires transaction infrastructure to be enabled. [How to apply @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

### 7.1. Expected Outcomes

Assuming item 101 has 10 units and there is no enclosing transaction:

| Scenario | New order | Stock after completion | New event |
| --- | --- | --- | --- |
| Order 3 units and commit succeeds | Yes | 7 | Yes |
| Order 11 units, fragment throws error | No | 10 | No |
| Reserve 3 units succeeds but event insert fails | No | 10 | No |
| Input validation fails | No | 10 | No |

If the method body completes normally but commit fails, the caller can still receive an exception from the proxy. Do not use execution reaching the `return` statement inside the method to conclude that it committed.

An ID already assigned before rollback also does not prove the record still exists. The database may not reclaim consumed sequence/identity values; ID gaps are not proof of broken atomicity.

## 8. REQUIRED, Rollback, and Inner Configuration

With `REQUIRED`, a call can open a transaction if none exists or join an existing one. When joining, it does not perform its own physical commit merely because the repository method returned. `REQUIRES_NEW` creates an independent transaction, so it can break the all-or-nothing requirement of the example. Attributes such as isolation and read-only on an inner joining scope do not automatically override the outer transaction's configuration. [Transaction propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

Therefore, do not add `REQUIRES_NEW` to the stock reservation fragment or the event-writing step to "make sure data is saved." If inventory commits on its own and a later step rolls back, a customer could have stock reserved even though no order exists.

When a helper is only valid inside a transaction, you can design it as a Spring bean intercepted with `Propagation.MANDATORY`. That configuration must select the right manager and be invoked through an active proxy; it does not verify on its own whether a template uses the right resource.

Under standard default rollback configuration, `RuntimeException` and `Error` trigger rollback, whereas checked exceptions must be evaluated against the configured rules. A project can change the defaults; when using a checked business exception, declare the policy explicitly, such as `rollbackFor = ReservationRejectedException.class`. [Rollback rules](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

In particular, avoid handling like this:

~~~java
try {
    inventory.reserveUnits(itemId, quantity);
} catch (InsufficientStockException ex) {
    return orderId; // Turns a failed business operation into a normal result.
}
~~~

If no component has marked the transaction rollback-only, swallowing an error like this can let the order commit. If a scope has already marked the transaction rollback-only, catching the error does not restore the transaction's ability to commit either. Error handling contracts must preserve business semantics instead of merely making exceptions disappear.

## 9. Using TransactionTemplate When a Callback Boundary Is Needed

Another option for imperative flows is `TransactionTemplate`. The example below reuses the business dependencies `orders`, `inventory`, and `jdbcTemplate`, along with the manager injected with the matching qualifier:

~~~java
import java.util.Objects;
import java.util.UUID;

import org.springframework.transaction.support.TransactionTemplate;

// ordersTransactionManager is a bean injected with the matching qualifier.
// Initialize and configure the boundary once when constructing the bean.
TransactionTemplate boundary =
    new TransactionTemplate(ordersTransactionManager);

// Inside a business method, after input validation:
Long orderId = boundary.execute(status -> {
    PurchaseOrder saved = orders.save(
        new PurchaseOrder(null, itemId, quantity, customerRef)
    );

    Long savedId = Objects.requireNonNull(saved.id());
    inventory.reserveUnits(itemId, quantity);

    int inserted = jdbcTemplate.update(
        """
        INSERT INTO order_event(event_id, order_id, event_type)
        VALUES (?, ?, ?)
        """,
        UUID.randomUUID().toString(), savedId, "ORDER_PLACED"
    );

    if (inserted != 1) {
        throw new IllegalStateException("Failed to record event");
    }

    return savedId;
});
~~~

This is an illustrative body, not a standalone compilation unit. Validation still follows `placeOrder`'s contract; all data calls must reside inside the callback.

`TransactionTemplate` uses the manager passed to it, while `JdbcTemplate` executes SQL. With default propagation, the callback can also join an outer transaction; finishing the callback does not always mean the physical transaction has committed. Spring provides `TransactionalOperator` for programmatic boundaries in reactive flows. [Programmatic transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

Choose one primary way to express the boundary for a given business segment so readers can easily identify its scope. Wrapping multiple layers of annotations and callbacks does not make data more atomic if they still use the wrong resource.

## 10. Ways Operations Slip Outside the Transaction

### 10.1. Opening a Native Connection Manually

A misleading pattern:

~~~java
try (var connection = dataSource.getConnection()) {
    // Execute SQL using the newly acquired connection.
}
~~~

If `dataSource` is an ordinary pool, this snippet cannot be assumed to use the connection Spring bound to the transaction. Just because a method carries `@Transactional` does not mean every connection created inside is automatically managed.

Prefer `JdbcTemplate` or a Spring transaction-integrated API. When forced to use low-level JDBC, use the proper transaction-aware connection acquisition and release mechanism; do not manually commit or close a transactional resource managed by the manager. [Managing JDBC connections](https://docs.spring.io/spring-framework/reference/data-access/jdbc/connections.html).

### 10.2. Switching DataSource in a Fragment

Suppose the repository uses `ordersDataSource`, while the fragment injects a default template pointing to `reportingDataSource`. Both classes may still run normally; the bug only appears in consistency upon rollback.

The way to find the bug is to trace dependencies:

~~~text
Repository -> JDBC operations -> DataSource A
Fragment   -> JdbcTemplate   -> DataSource B
Service    -> Manager       -> DataSource A
~~~

Fix the wiring so they use the same resource if that is the business goal. If A and B genuinely need to be independent, design multi-resource coordination within infrastructure capabilities instead of treating this as a local transaction.

### 10.3. Moving Work to Another Thread

Offloading event writing to `@Async`, `CompletableFuture`, or an executor does not preserve the assumptions of the imperative example. The new task needs its own transaction and error handling contract.

For example:

~~~text
Main thread:    save order -> reserve stock -> commit
Other thread:                 write event -> error
~~~

An error on the other thread does not revert the already-committed transaction on the main thread. Even when awaiting the future, you must still determine by what mechanism the task's resources participate; waiting for completion does not create a transaction link.

### 10.4. Returning Lazy Results After the Boundary Ends

If a helper only prepares work to run later, check when SQL actually executes. In reactive code, creating a publisher differs from subscribing and completing the operation. With lazy-reading resources, also ensure the resource's lifetime matches the time of use.

Method call scope on a diagram cannot replace determining actual data execution scope.

## 11. Applying According to Each Store's Capabilities

Spring Data Commons provides shared abstractions, while transaction participation mechanisms belong to Spring Framework and each store module.

| Stack | Resources to reconcile | What to watch out for when coordinating |
| --- | --- | --- |
| Spring Data JDBC + JdbcTemplate | Same DataSource and JDBC transaction manager | Keep repository and template on the same Spring-managed connection path |
| Spring Data JPA + fragment using EntityManager | Same EntityManagerFactory and JpaTransactionManager | Use an EntityManager integrated with the transaction context |
| JPA + JdbcTemplate | DataSource corresponding to the EntityManagerFactory | Requires JpaDialect support and an appropriate connection acquisition mechanism |
| Spring Data MongoDB + MongoTemplate | MongoDatabaseFactory and corresponding transaction session | Requires transaction manager and MongoDB infrastructure supporting transactions |
| Spring Data R2DBC + reactive template | ConnectionFactory and reactive transaction manager | Keep operations within the same reactive transaction context |

### 11.1. JPA: Sharing a Transaction Does Not Replace State Synchronization

`JpaTransactionManager` can coordinate JPA with JDBC on the same DataSource when provider/dialect configuration and connection access meet requirements. Do not replace a JPA manager with a JDBC manager just because a business flow adds SQL. [JpaTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html).

Beyond transactions, consider state managed by the persistence context. For example, if a SQL statement updates inventory while subsequent code uses an entity loaded earlier, verify whether that entity reflects the update. Similarly, SQL that depends on an unsynchronized JPA change needs an appropriate execution order.

Do not add `flush`, `refresh`, or `clear` to every method out of habit. Use them only when there is a specific synchronization requirement and you have evaluated the impact on managed entities. The main JDBC example does not rely on a JPA persistence context.

### 11.2. MongoDB: Same Session Is a Condition to Check

For MongoDB, repositories and `MongoTemplate` must be configured to operate in the appropriate transaction context; server topology must also support transactions. Calling the native collection API from a template does not guarantee that the session is automatically passed to every native operation. [Sessions and transactions in Spring Data MongoDB](https://docs.spring.io/spring-data/mongodb/reference/mongodb/client-session-transactions.html).

Therefore, a fragment using the native driver must be checked for session parameters and actual call paths. Renaming `JdbcTemplate` to `MongoTemplate` in a service does not port JDBC mechanics intact to MongoDB.

### 11.3. Reactive: Coordinating a Complete Pipeline

In an R2DBC flow, design the operation chain accordingly:

~~~text
Save order via reactive repository
    -> flatMap receives saved order
    -> reserve stock via reactive fragment
    -> then write event via reactive template
    -> complete under one reactive transaction boundary
~~~

Collaborators must have truly reactive APIs, with matching ConnectionFactory and manager configuration. The `void reserveUnits` fragment from the JDBC example is not a reactive fragment.

Do not call `subscribe()` inside the service and return another publisher. Doing so detaches the work from the completion/error chain that the outer boundary needs to observe. Also do not use an imperative JDBC transaction to claim coverage over R2DBC I/O; each access path needs its corresponding management mechanism.

With coroutines, verify the adapters and transaction APIs supported by the stack. `suspend` describes suspension capability, not proof that every operation lies inside the same transaction.

## 12. Same-Database Event Logging vs. External Side Effects

In the example, `order_event` is an internal table so it can roll back together with the order. That creates a durable trail in the database when commit succeeds.

If this step is replaced with an HTTP call to an email service, the scenario could be:

1. Email is already sent.
2. Database encounters an error on commit.
3. The order is not recorded, yet the customer still receives the email.

A design to consider is writing the outgoing payload to an outbox table in the same transaction, then having a separate process forward it to the destination. You then also need to address retries, marking as processed, error monitoring, and duplicate handling on the receiver side. Writing to the same database solves one boundary; it does not by itself prove the entire event-publishing pipeline runs exactly once.

The current `order_event` table does not yet have the columns and operational mechanics of a complete outbox. Add them as required if you intend to use that pattern.

Similarly, auditing metadata such as creator and modification timestamp is updated by the module's auditing mechanism. It does not automatically replace a business event, and a separate event log does not guarantee auditing is configured.

## 13. Verifying by State After the Transaction Ends

A mock confirming that `save`, `reserveUnits`, and `update` were called only proves call orchestration. It does not prove the statements share a physical transaction.

Integration tests against a real store and transaction manager in an isolated test environment are needed. A minimal matrix for the example:

| Failure point | Outcome to observe after the service finishes |
| --- | --- |
| No error | Order exists, stock decremented properly, event exists |
| Fragment rejects due to insufficient stock | No new order/event, inventory remains unchanged |
| Event insert rejected by database | Order and inventory change already executed are both rolled back |
| Commit-time failure if infrastructure can reproduce it | Caller must not receive a false success conclusion |
| Fragment intentionally pointed to another resource in a configuration test | Test detects that data is no longer atomic |

The last case is a configuration check in a dedicated test suite, not a production deployment pattern.

### 13.1. Avoid Letting a Test Transaction Mask the Service Boundary

If a test opens its own transaction, a `REQUIRED` service may join that transaction. A test could then pass even if the service annotation is missing, because the test harness supplied the outer boundary.

To verify that the service creates and ends a transaction on its own, use a test with no outer test transaction, call the service bean, and then re-read the data after the call returns or throws. Distinguish test-managed transactions from application transactions. [Transaction management in Spring TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

The example below assumes the test application is configured with Spring Boot, has the schema above, and uses a database dedicated solely to this test suite:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderTransactionTest {

    @Autowired
    OrderService service;

    @Autowired
    @Qualifier("ordersJdbcTemplate")
    JdbcTemplate jdbc;

    @BeforeEach
    void resetData() {
        // Run only on an isolated test database, not shared in parallel.
        jdbc.update("DELETE FROM order_event");
        jdbc.update("DELETE FROM purchase_order");
        jdbc.update("DELETE FROM inventory_item");
        jdbc.update(
            "INSERT INTO inventory_item(id, available) VALUES (?, ?)",
            101L, 10
        );
    }

    @Test
    void successfulOrderCommitsAllThreeEffects() {
        Long id = service.placeOrder(101L, 3, "customer-A");

        assertNotNull(id);
        assertEquals(1L, count("purchase_order"));
        assertEquals(1L, count("order_event"));
        assertEquals(7, available());

        Long eventOrderId = jdbc.queryForObject(
            "SELECT order_id FROM order_event",
            Long.class
        );
        assertEquals(id, eventOrderId);
    }

    @Test
    void insufficientStockRollsBackOrderInsert() {
        assertThrows(
            InsufficientStockException.class,
            () -> service.placeOrder(101L, 11, "customer-B")
        );

        assertEquals(0L, count("purchase_order"));
        assertEquals(0L, count("order_event"));
        assertEquals(10, available());
    }

    private long count(String table) {
        // table only accepts constant table names in this test code.
        Long result = jdbc.queryForObject(
            "SELECT COUNT(*) FROM " + table,
            Long.class
        );
        return result.longValue();
    }

    private int available() {
        Integer result = jdbc.queryForObject(
            "SELECT available FROM inventory_item WHERE id = ?",
            Integer.class, 101L
        );
        return result.intValue();
    }
}
~~~

This test has no `@Transactional` on the class or methods. Fixture data must be managed explicitly; when running in parallel, use an isolated database/schema or isolated key set.

The two tests above do not yet cover a failure after stock has already been decremented. Add a scenario where the database rejects the `order_event` insert, such as a constraint or trigger present only in a specialized fixture, and confirm both the order and stock revert to their initial state. The failure mechanism must fit the test database.

Do not replace the real template with a mock and merely assert an exception to conclude that SQL operations rolled back. To prove resource participation, observe persisted state in the right store after the boundary.

The test snippets in this lesson are verification design guidance; they are not reports of runs in a specific project.

## 14. Diagnosing by Symptoms

| Symptom | Hypothesis to examine | Useful evidence |
| --- | --- | --- |
| Order still exists after insufficient-stock error | Service lacks an active boundary or error was swallowed | Proxy call path, exception policy, data after method exits |
| Stock still decreases even though order rolled back | Fragment uses an independent transaction/resource | Qualifier, actual DataSource, propagation configuration |
| Event exists while order does not in another store | Event step is outside the manager's resource | Dependency diagram and actual write target |
| Only integration tests with an outer transaction pass | Test is supplying the boundary instead of the service | Run the service scenario without an outer test transaction |
| An ID was returned in debug yet caller still receives an error | Commit or post-body interceptor failed | Exception outside proxy and database state |
| Reactive service returns early while work continues separately | Subscription was detached | Where subscribe is called, completion/error chain |
| Results differ between JPA and SQL access styles | Persistence context state is out of sync | Executed SQL, flush order, and managed entities |

Logs saying "transaction active" or checking a flag on a thread are only diagnostic leads. A thread having a transaction for resource A does not prove a template writing to resource B participated. Persisted state after commit/rollback remains the required behavioral evidence.

When enabling transaction/SQL logs in tests, use them to identify operation ordering, managers, and connections. Do not log sensitive data merely to trace transactions.

## 15. Self-Check Questions

1. Why is the default transaction of each CRUD method insufficient for a three-step business operation?
2. What must match across the JDBC repository, the fragment using JdbcTemplate, and the transaction manager?
3. Are two DataSources with the same URL enough to conclude they share a transaction?
4. If a fragment calls a native connection or offloads work to an executor, which assumptions must be rechecked?
5. Why can adding `REQUIRES_NEW` to the inventory reservation step break the order placement contract?
6. When an error is caught and a normal result is returned, what conditions determine whether the transaction can still commit?
7. Why does a test without an enclosing test transaction evaluate the service boundary more clearly?
8. What must be observed to prove that an error in the event-writing step rolled back inventory as well?
9. What is the difference between `JdbcTemplate` and `TransactionTemplate`?
10. When switching to JPA, MongoDB, or R2DBC, which resources and contexts must be re-verified?

The decisive point is defining a clear unit of work so every data access path participates in the right resource and the right management mechanism of the store. Repositories hold the abstraction, fragments encapsulate specialized operations, templates provide the access mechanism; the transaction boundary must coordinate all three under the same business contract.
