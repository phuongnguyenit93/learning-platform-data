# Decoupling the Domain Model from Storage Technology Details

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between a **domain model**, a **persistence model**, a **data access contract (port)**, and a **technology implementation component (adapter)**.
- Explain why business rules must exist independently of JDBC, JPA, ORM, SQL statements, and table structures.
- Design a domain object, a repository interface, and a JDBC adapter for an order confirmation workflow in Java.
- Identify where to place transaction boundaries, concurrency control, error mapping, and data integrity constraints without leaking persistence details into business logic.
- Evaluate the trade-offs between strict separation and simpler organization, enabling controlled testing and schema evolution.

## 1. Why Decouple the Domain Model from How Data Is Stored?

An order system has a rule: **only orders in the `DRAFT` status can be confirmed**. This rule belongs to the business domain; it remains true whether the data lives in PostgreSQL, MySQL, a remote service, or the memory of a test suite.

If the `confirm()` method calls `EntityManager.persist()` directly or contains `UPDATE sales_order ...`, the business rule becomes tied to a specific technology and connection lifecycle. When switching ORMs, adjusting the schema, adding a cache, or testing without starting a database, developers have to touch the order confirmation logic as well. This is unnecessary **coupling**.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, learners study everything from data modeling, schemas, queries, and indexes to transactions, isolation, connections, security, and durability. **Application boundaries** connect those topics to Java code: the domain states *what must be true*, while the persistence layer decides *by what mechanism data is read, written, and recovered*.

Example of mixing responsibilities, shown solely to illustrate the problem:

```java
// ANTI-PATTERN (DO NOT COPY): one object handles both domain logic and persistence.
public void confirm(EntityManager entityManager) {
    if (!"DRAFT".equals(status)) {
        throw new IllegalStateException("Order is not draft");
    }
    status = "CONFIRMED";
    entityManager.merge(this);
}
```

This method both makes a business decision and requires an `EntityManager`, entity state, and JPA persistence semantics. If a persistence error occurs, the domain object also has to know how to handle part of the infrastructure. A better design keeps the state transition inside the domain while placing data writes in a separate component.

**Separation does not mean dropping database constraints.** `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` constraints, and transaction mechanisms must still exist where data is written. The domain keeps business rules expressive, while the database protects integrity against concurrent writers, stale data, or write paths outside the application.

## 2. Four Core Roles at the Application Boundary

| Component | What It Knows | What It Should Not Depend On Directly |
| --- | --- | --- |
| **Domain model** | Identity, state, behavior, and business invariants | `Connection`, `ResultSet`, `@Entity`, table names, HTTP requests |
| **Application service / use case** | Workflow sequence: load aggregate, invoke domain behavior, save, publish post-commit events | How SQL is executed and table columns |
| **Repository port** | Capabilities needed from storage, such as finding or updating an order | `DataSource`, specific SQL, schema names |
| **Persistence adapter** | JDBC/JPA, mapping, queries, transaction binding, errors, and resources | Re-deciding business rules already owned by the domain |

A **port** is an interface defined by the domain/application side according to its needs; an **adapter** is a component that implements that interface using a concrete technology. Source-code dependency arrows point from the adapter toward the interface:

```mermaid
flowchart LR
    API[HTTP Controller] --> APP[Use case: ConfirmOrder]
    APP --> DOM[Domain: Order]
    APP --> PORT[Port: OrderRepository]
    JDBC[JDBC Adapter] -. implements .-> PORT
    JDBC --> DB[(PostgreSQL)]
    JPA[Another JPA Adapter] -. implements .-> PORT
    JPA --> DB
```

In an application, dependency injection configuration selects the right adapter at startup. The domain and application **do not need to instantiate** a `JdbcOrderRepository` or read a connection URL themselves. The port definition can live in the `application.port` or `domain.repository` package depending on the architecture; what matters is the **dependency direction**.

### The Domain Model Is Not the API Response Model

An `Order` may contain the `confirm()` behavior and total amount invariant; an HTTP API, meanwhile, needs JSON like `{"orderId":"...", "status":"CONFIRMED"}`. That is a **response DTO**, not a direct database or domain contract. Similarly, a JPA entity or a row from a `ResultSet` is a representation for storage, not automatically an object that should be sent externally.

Do not force a single class to serve simultaneously as **domain entity, JPA entity, request DTO, response DTO, and cache model**. That approach may be quick at first, but it gradually creates hard-to-control reverse dependencies when the schema or API changes.

## 3. Domain Example: An Order Can Be Confirmed Exactly Once

Suppose an application processes orders for multiple tenants, with the requirements:

1. An order has an `id` and `tenantId`; access must be scoped by tenant.
2. The order total must be greater than 0.
3. Only `DRAFT` can transition to `CONFIRMED`; calling confirm a second time must raise a business error.
4. When two requests modify the same version, the system must not **silently overwrite** the previously committed decision.

Choose a pure Java model (for example using Java 17+). No ORM annotations, connections, or SQL statements:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id,
        UUID tenantId,
        OrderStatus status,
        BigDecimal total,
        long version) {

    public Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(total, "total");
        if (total.signum() <= 0) {
            throw new IllegalArgumentException("Order total must be positive");
        }
        if (version < 0) {
            throw new IllegalArgumentException("Version must not be negative");
        }
    }

    public Order confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        // Return a new object; the current version is used to detect concurrent writes.
        return new Order(id, tenantId, OrderStatus.CONFIRMED, total, version);
    }

    public Order withVersion(long newVersion) {
        return new Order(id, tenantId, status, total, newVersion);
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED
}
```

`Order.confirm()` contains the **domain rule**. It does not know who called it, where the data came from, or what SQL will persist it. You can invoke this method directly in a unit test without opening a connection.

Here `version` is a **concurrency control token**, containing no storage-technology API. It can be kept in the domain model to support optimistic concurrency. If the team wants the domain completely unaware of storage versions, another option is to let the adapter or application port carry `expectedVersion` separately. The important thing is choosing a consistent contract rather than turning the domain into a mindless copy of the schema.

### Aggregate Invariants vs. Database Invariants

`Order.confirm()` protects the state transition for an already-loaded object. However, two requests can load the draft at version 4 simultaneously, both call `confirm()`, and both try to write. The domain cannot lock the database on its own with just an `if` statement. **Coordinating concurrent writes** belongs to the persistence contract and transaction mechanism; we will handle it using `WHERE version = ?` in the adapter.

Moreover, if a business rule spans **multiple orders** (for example, total open orders cannot exceed a credit limit), a single `Order` object cannot protect the set-wide invariant on its own. In that case, you must define the aggregate boundary, conditional updates/constraints, locking, or isolation appropriate to the transaction.

## 4. Repository Port: Defining Capabilities Instead of Technology

On the application side, create an interface that expresses the exact needs of the use case:

```java
import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {
    Optional<Order> findById(UUID tenantId, UUID orderId);

    // order.version() is the current expected version;
    // returns an object with the new version when the update succeeds.
    Order update(Order order);
}
```

The interface does not return `ResultSet`, `EntityManager`, or `JpaRepository`, does not accept SQL strings, and does not require the caller to manage a `Connection`. It says *read an order by tenant* and *update an order with version control*.

An application service can use the repository via its constructor:

```java
import java.util.UUID;

public final class ConfirmOrderUseCase {
    private final OrderRepository orders;

    public ConfirmOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    public Order confirm(UUID tenantId, UUID orderId) {
        Order current = orders.findById(tenantId, orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found for tenant"));

        Order confirmed = current.confirm();
        return orders.update(confirmed);
    }
}
```

One adapter can fetch data from PostgreSQL, a test adapter can hold data in a `Map`, and another adapter can use JPA. The use case does not need to change when swapping implementations, provided the **port semantics are preserved**.

**Point for caution:** returning `Optional.empty()` for both non-existent records and records belonging to another tenant can be an appropriate security decision to avoid leaking cross-tenant identifiers. Concurrent write errors, lost connections, or constraint violations **must not be swallowed into `Optional.empty()`**, because they require different handling.

## 5. Persistence Model and Schema Are Details of the Adapter

Example PostgreSQL schema:

```sql
CREATE TABLE sales_order (
    id        UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status    VARCHAR(20) NOT NULL
              CHECK (status IN ('DRAFT', 'CONFIRMED')),
    total     NUMERIC(18, 2) NOT NULL
              CHECK (total > 0),
    version   BIGINT NOT NULL DEFAULT 0
              CHECK (version >= 0)
);

CREATE INDEX idx_sales_order_tenant_status
    ON sales_order (tenant_id, status);
```

The table name `sales_order`, the `UUID` type, how status is represented, the `NUMERIC` precision, the index, and the version numbering are **persistence choices**. The domain cares that an order has an identifier, a positive total, and a valid status; it does not need to know which `CREATE TABLE` statement was executed.

| Domain | Persistence | Mapping Policy |
| --- | --- | --- |
| `Order.id` | `sales_order.id UUID` | Keep identity stable across writes |
| `Order.tenantId` | `tenant_id UUID` | Every query/write is scoped to the tenant |
| `OrderStatus.CONFIRMED` | `status = 'CONFIRMED'` | Adapter converts enum ↔ storage code |
| `Order.total` | `NUMERIC(18,2)` | Explicit rounding rules, precision/scale |
| `Order.version` | `version BIGINT` | Used for compare-and-set, incremented on write |

This is a minimal example. If totals involve currencies, the domain should have `Money(amount, currency)` and currency constraints; the adapter will map that to multiple columns. Do not infer that `BigDecimal` and a single `NUMERIC` column suffice for all financial rules.

In real systems, the schema may also include foreign keys, unique constraints, audit timestamps, or query-support columns. Do not pull every audit column, index column, and table name into the domain merely because they appear in the database.

## 6. JDBC Adapter: Map at the Boundary, Close Resources Where Owned

An implementation can use `DataSource` and `PreparedStatement`. The following snippets assume `Order` and `OrderRepository` are already defined as above; separate classes into their corresponding Java files in actual implementation.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<Order> findById(UUID tenantId, UUID orderId) {
        String sql = """
            SELECT id, tenant_id, status, total, version
            FROM sales_order
            WHERE tenant_id = ? AND id = ?
            """;
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, tenantId);
            statement.setObject(2, orderId);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Order(
                        rows.getObject("id", UUID.class),
                        rows.getObject("tenant_id", UUID.class),
                        OrderStatus.valueOf(rows.getString("status")),
                        rows.getBigDecimal("total"),
                        rows.getLong("version")));
            }
        } catch (SQLException error) {
            throw new PersistenceFailure("Cannot load order", error);
        }
    }

    @Override
    public Order update(Order order) {
        String sql = """
            UPDATE sales_order
               SET status = ?, total = ?, version = version + 1
             WHERE id = ? AND tenant_id = ? AND version = ?
            RETURNING version
            """;
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.status().name());
            statement.setBigDecimal(2, order.total());
            statement.setObject(3, order.id());
            statement.setObject(4, order.tenantId());
            statement.setLong(5, order.version());
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new ConcurrentOrderModification(
                            "Order changed, removed, or is not accessible");
                }
                return order.withVersion(rows.getLong(1));
            }
        } catch (SQLException error) {
            throw new PersistenceFailure("Cannot update order", error);
        }
    }
}

class PersistenceFailure extends RuntimeException {
    PersistenceFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

class ConcurrentOrderModification extends RuntimeException {
    ConcurrentOrderModification(String message) {
        super(message);
    }
}
```

**Why does this approach work?**

- The adapter closes `ResultSet`, `PreparedStatement`, and `Connection` via `try-with-resources`, even if SQL fails or the mapper throws an exception. With a connection pool, `close()` normally returns the logical connection to the pool.
- `WHERE tenant_id = ? AND id = ?` enforces tenant scope even on writes. Do not rely solely on authorization checks in the controller.
- `WHERE version = ?` combined with `version = version + 1` is an atomic **optimistic concurrency** operation on the row. If another request has already written and incremented the version, the stale update will not modify the row.
- The new version value is returned via **PostgreSQL's** `RETURNING` syntax; other DBMSs may need a different API/SQL. The use case still only sees a new `Order`.
- `SQLException` is wrapped in a persistence-layer error; the use case is not forced to know `SQLSTATE`, connection pools, or table names.

**Limitations to understand:** Each method in the sample adapter borrows its own connection, so `findById` and `update` are not automatically inside one larger transaction. For a use case that only updates a single row conditionally by version, the atomic `UPDATE` protects against concurrent overwrites. If the business flow requires multiple steps to **commit together or roll back together**, a separate transaction boundary must be designed at the application/infrastructure level (Section 8). In Spring, to participate in a transaction managed by `@Transactional`, use a transaction-integrated JDBC API such as `JdbcTemplate` or connections obtained through properly configured `DataSourceUtils`; calling `dataSource.getConnection()` directly as in this standalone sample **does not automatically reuse the connection bound by Spring**.

A production adapter must also consider null/invalid enum errors, rollbacks, retries, timeouts, query plans, conversion precision, unique constraints, and appropriate logging. Do not translate **every** database error into "not found": connection failures and concurrent writes require different response policies.

## 7. When Using JPA: Should the Domain Also Be the Entity?

JPA has its own object model: `@Entity`, `@Id`, `@Column`, `@OneToMany`, persistence context, lazy loading, and dirty checking. One choice is to make the domain entity also the JPA entity; another choice is to keep a **separate JPA entity** and map it to the domain.

### Two Common Approaches

| Approach | Benefits | Limitations and Trade-offs |
| --- | --- | --- |
| **Shared domain/JPA class** | Fewer classes, less mapping code, fast for simple CRUD | Domain depends on JPA annotations and lifecycle requirements; lazy proxies, constructors, and data relationships can dictate the model |
| **Separate domain and JPA entity** | Pure Java domain, easy-to-test rules; schema can evolve with the adapter | More mapping code; must decide how to handle identity, versions, and collection changes |

A separate JPA entity might start like this (structural illustration, not a complete implementation):

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "sales_order")
public class OrderJpaEntity {
    @Id
    UUID id;

    @Column(name = "tenant_id", nullable = false)
    UUID tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    OrderStatus status;

    @Column(nullable = false, precision = 18, scale = 2)
    BigDecimal total;

    @Version
    long version;

    protected OrderJpaEntity() { } // Required by JPA.
}
```

The adapter is responsible for **mapping** `OrderJpaEntity` ↔ `Order`. Do not let the domain call `EntityManager` or `JpaRepository`. With `@Version`, the JPA provider can detect concurrent writes via optimistic locking; the adapter translates the corresponding error into a stable signal for the application instead of letting `OptimisticLockException` leak everywhere.

**Version mechanisms must be consistent:** if the adapter uses `@Version`, let JPA manage version increments; if a JDBC adapter uses `version = version + 1`, the increment rule lives in SQL. Do not manually increment version in the domain while also configuring JPA to auto-increment it without reconciling the result.

Do not treat class separation as a mandatory rule for every application. For small CRUD apps, a JPA entity with simple business rules can be a balanced choice. When domain rules grow complex, ORM independence is needed, or multiple storage paths exist, separate mapping usually creates clearer boundaries.

### Why Not Expose JPA Entities Directly to the API?

If a controller serializes a JPA entity, it can encounter **lazy loading outside a transaction**, N+1 queries, circular references during serialization, or accidental exposure of sensitive columns. The API also becomes coupled to the schema/entity lifecycle. Use a DTO tailored to the use case, and map at the HTTP boundary:

```java
public record ConfirmOrderResponse(String orderId, String status) {
    public static ConfirmOrderResponse from(Order order) {
        return new ConfirmOrderResponse(
                order.id().toString(), order.status().name());
    }
}
```

The DTO here contains only the information needed by the client; it excludes `DataSource`, JPA entities, internal tenant details, or the full database record.

## 8. Transaction Is a Use-Case Boundary, Not a Per-SQL-Function Boundary

A use case may need to **update an order, insert an outbox event, and deduct a quota** within one transaction. If each repository method opens its own connection, runs one SQL statement, and auto-commits independently, the first step can succeed while a later step fails, leaving an inconsistent state.

**Principle:** the application/use case decides *which changes must succeed together*. Infrastructure decides *how to start and end a transaction on the underlying DBMS*.

```mermaid
sequenceDiagram
    participant UC as Use case
    participant TX as Transaction boundary
    participant OR as Order adapter
    participant OB as Outbox adapter
    participant DB as Database
    UC->>TX: Run one business unit of work
    TX->>DB: BEGIN
    UC->>OR: update(Order)
    OR->>DB: UPDATE sales_order ...
    UC->>OB: enqueue(OrderConfirmed)
    OB->>DB: INSERT outbox_event ...
    TX->>DB: COMMIT if all succeed
    Note over TX,DB: On error, ROLLBACK all changes in the same DB transaction
```

### A Transaction Coordination Port When Framework Independence Is Needed

The application can declare a small contract:

```java
import java.util.function.Supplier;

public interface TransactionRunner {
    <T> T inTransaction(Supplier<T> work);
}
```

The application service calls `transactionRunner.inTransaction(() -> { ... })` to wrap multiple port operations. In Spring, the adapter can use `TransactionTemplate`:

```java
import java.util.function.Supplier;
import org.springframework.transaction.support.TransactionTemplate;

public final class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    public SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T inTransaction(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
```

**Mandatory requirement:** JDBC/JPA adapters participating in the transaction must use connections/contexts coordinated by the same transaction manager. With Spring JDBC, use properly configured `JdbcTemplate` or `DataSourceUtils`, rather than each adapter calling `getConnection()` and committing independently as in the minimal JDBC example in Section 6. Having `TransactionRunner` in an interface **does not create atomicity by itself** if the adapters do not share the same underlying transaction.

For applications already depending on Spring, a thin service method annotated with `@Transactional` can also be a practical choice. In that case, the annotation lives in an application adapter or a service layer near the framework boundary; the team should accept and understand that level of coupling. With default Spring AOP, internal calls via `this.method()` can bypass the proxy and fail to trigger the transaction as expected.

### Limits of a Single-Database Transaction

A PostgreSQL transaction does not automatically cover email, HTTP APIs, Kafka, or files written outside the database. If a use case needs to send a notification after confirming an order, it can write an **outbox event in the same DB transaction**, and a worker can send it externally after commit. Consumers still need idempotency because retries can produce duplicate notifications. Do not call external services while holding locks/connections for too long without a clear business reason.

## 9. Mapping Is More Than Renaming Fields

The adapter is where mismatches between the domain and the storage model are handled:

| Issue | What the Domain Expects | What the Adapter Must Handle |
| --- | --- | --- |
| Status code | `OrderStatus.CONFIRMED` | Convert column codes, support historical data and enum changes |
| Currency | Valid monetary values with proper units | Precision, scale, rounding, and currency types stored in schema |
| Missing data | `Optional.empty()` or an appropriate domain error | Distinguish non-existent, wrong tenant, and connection errors |
| Concurrent writes | Never overwrite newer state with an older version | `@Version` or `WHERE version = ?`, interpret conflicts |
| List reads | Result set matching a business criterion | Paging, sorting, indexes, query plans, and row limits |
| Storage errors | Signals for the application to decide retry/response | Map `SQLSTATE` and driver/ORM exceptions |
| Legacy data | Domain always receives valid values | Validation and policies for handling invalid records |

Not every conversion is safe. For example, converting `NUMERIC(18,2)` to `double` can introduce decimal rounding inaccuracies; converting enums with `valueOf()` can throw errors when encountering old unmigrated codes; reading timestamps stored in the DB without clarifying timezones easily causes bugs in multi-region deployments.

Keep mapping inside the adapter with a consistent policy and verify real data before changing schemas. Do not let isolated converters silently alter business values.

### Distinguishing Three Model Groups to Avoid Dependency Leaks

```text
HTTP request DTO
    -> input data and format validation
Application command / use case
    -> business orchestration, authorization, and transaction
Domain Order
    -> confirm() behavior, state/total invariants
Repository port
    -> read/write requirements in domain language
JDBC/JPA persistence model
    -> tables, columns, keys, SQL, mapping, and driver
Database
```

A malformed DTO can be rejected at the HTTP layer; an invalid state transition is rejected in the domain; a stale update is rejected at persistence; connection loss is handled per infrastructure and application policies. Assigning responsibilities properly makes logs and error responses clearer.

## 10. Security and Multi-Tenancy Must Hold Across the Boundary

A pure Java domain **does not mean all security checks belong only in the controller**. In our example, the repository port requires `tenantId` and every SQL query filters by tenant. If the adapter forgets `tenant_id = ?` in the `UPDATE` statement, a guessed or leaked ID could allow modifying another tenant's data.

Practical principles:

- **Never trust tenant data from an arbitrary body:** derive the tenant from the authenticated identity or authorization context, and verify caller permissions at the application boundary.
- **Keep tenant conditions on both reads and writes:** use parameterized SQL, check row counts, and consider Row Level Security if the system requires a database-level defense layer.
- **Never concatenate user input directly into SQL:** adapters use `PreparedStatement`/typed bindings; queries with dynamic `ORDER BY` need a column-name allowlist instead of arbitrary string concatenation.
- **Hide internal details in errors:** never return raw `SQLException`, connection strings, stack traces, SQL containing PII, or sensitive table names to the client.
- **Resource limits:** timeouts, connection pools, page sizes, and returned row limits are responsibilities of persistence/adapters and the application, not the domain entity.
- **Appropriate auditing:** record who confirmed an order and when according to system policy; if the audit record must commit with the primary data, place it in the same transaction.

The adapter does not decide on its own which user has permission to confirm an order; that is the responsibility of the application/authorization layer. Still, the adapter can and should **enforce tenant guardrails** on every access to avoid relying on a single layer of defense.

## 11. Evolving the Schema Without Pulling Changes into Domain Rules

Suppose the `sales_order` table needs to change `status VARCHAR` into a different status code or split payment data into a new table. If the domain already uses `OrderStatus` and a stable repository port, we can update the adapter's mapping/SQL while `confirm()` behavior remains unchanged.

A safe migration in a running system typically involves these steps:

1. **Identify the domain and application contracts that must remain supported.** For instance, `DRAFT` → `CONFIRMED` remains a mandatory rule.
2. **Add compatibility:** create new columns/tables or new status codes with appropriate defaults/constraints; avoid immediately dropping columns still read by older application versions.
3. **Deploy an adapter capable of reading/writing the new format:** a controlled transition phase may be needed, ensuring a single source of truth at any given time.
4. **Backfill and verify data:** compare row counts, checksums/key sets, integrity constraints, nulls/enums, and invalid values.
5. **Switch reads/writes to the new schema:** monitor latency, queries, indexes, WAL, replication lag, and mapping errors.
6. **Remove the old path once no application version depends on it.** Use controlled Flyway/Liquibase migrations and prepare an appropriate rollback plan.

This is the **expand–migrate–contract** pattern; specifics depend on the DBMS and zero-downtime requirements. Altering columns or indexes can hold table locks, cause I/O, slow transactions, or trigger replica errors. Decoupling the domain does not eliminate these operational costs, but it **helps confine the area of code that must change**.

### Maintaining Performance Still Belongs to the Adapter

The domain should say "fetch draft orders for tenant", not "use index `idx_sales_order_tenant_status`". When workloads change, adapters and migrations can tune SQL, indexes, pagination, batching, or caching mechanisms. However, technical choices must still satisfy the promised business semantics and result ordering.

If switching reads to a cache, define staleness and invalidation; never silently serve stale cache data for decisions requiring the latest state. A cache adapter must not weaken state or version invariants promised by the port.

## 12. Testing Each Boundary with the Right Kind of Test

### 12.1. Testing the Domain Without a Database

A unit test can construct an `Order` and invoke behavior directly:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.UUID;

class OrderTest {
    @Test
    void confirmDraftPreservesIdentityAndChangesStatus() {
        Order draft = new Order(
                UUID.randomUUID(), UUID.randomUUID(),
                OrderStatus.DRAFT, new BigDecimal("120.00"), 3);

        Order confirmed = draft.confirm();

        assertEquals(OrderStatus.CONFIRMED, confirmed.status());
        assertEquals(draft.id(), confirmed.id());
        assertEquals(3, confirmed.version()); // Not yet written to DB, so not incremented.
        assertEquals(OrderStatus.DRAFT, draft.status()); // Original remains immutable.
    }

    @Test
    void cannotConfirmAnAlreadyConfirmedOrder() {
        Order confirmed = new Order(
                UUID.randomUUID(), UUID.randomUUID(),
                OrderStatus.CONFIRMED, new BigDecimal("120.00"), 4);

        assertThrows(IllegalStateException.class, confirmed::confirm);
    }
}
```

This is a JUnit 5 example. It verifies **business invariants** without starting PostgreSQL, initializing an `EntityManager`, or mocking a `ResultSet`.

### 12.2. Testing the Application with a Fake Adapter

The port allows creating an in-memory adapter scoped to tests:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<UUID, Order> orders = new HashMap<>();

    void seed(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(UUID tenantId, UUID id) {
        Order order = orders.get(id);
        return Optional.ofNullable(order)
                .filter(item -> item.tenantId().equals(tenantId));
    }

    @Override
    public Order update(Order candidate) {
        Order current = orders.get(candidate.id());
        if (current == null
                || !current.tenantId().equals(candidate.tenantId())
                || current.version() != candidate.version()) {
            throw new ConcurrentOrderModification("Stale order");
        }
        Order saved = candidate.withVersion(candidate.version() + 1);
        orders.put(saved.id(), saved);
        return saved;
    }
}
```

This adapter helps test `ConfirmOrderUseCase` flows such as "not found", "wrong tenant", "confirmation succeeds", and "stale version". It only serves to test **application behavior** on a single thread; this `HashMap` does not simulate transactions, SQL isolation, connections, or database concurrency. Do not use in-memory test results to claim that the JDBC adapter handles race conditions properly.

### 12.3. Testing the Adapter Against a Real Database

A proper integration test with PostgreSQL must verify:

- `NUMERIC` ↔ `BigDecimal` mapping preserves precision/scale; enums/timestamps/nulls follow the chosen contract.
- `findById` always enforces tenant scope; tenant A's ID cannot be accessed via tenant B.
- Updating version 4 once returns version 5; a second attempt using version 4 is rejected.
- When `UPDATE` hits a constraint error or database disconnect, the adapter does not report "not found" or mask critical failures.
- JDBC resources are closed/returned to the pool on success paths, SQL failures, and mapper failures.
- Schema migrations, indexes, and actual SQL are compatible with the running PostgreSQL version.

Concurrency tests must coordinate **two independent connections/transactions** and execution schedules, rather than hoping two threads happen to write at the exact same moment. If a use case has multiple repository calls that must commit together, verify that an error in the final step rolls back **all** prior changes.

## 13. Signs That Boundaries Are Breaking Down

| Sign in Code | Potential Problem | How to Fix |
| --- | --- | --- |
| Domain method takes `Connection`/`EntityManager` | Domain knows storage technology | Move reads/writes to an adapter via a port |
| Controller returns JPA entity directly | Exposes schema, lazy relations, and unneeded data | Create a response DTO matching API requirements |
| Application service concatenates SQL strings | Use case depends on schema and DBMS | Move SQL statements into the adapter |
| Repository interface has `ResultSet`/`Pageable` on every method | Business contract pulled toward technology | Use application-owned paging/criteria objects if needed; adapter converts |
| Repository auto-commits each SQL statement in a multi-step use case | No atomic boundary for the whole business operation | Coordinate one shared transaction and have adapters participate |
| SQL exceptions caught and turned into `Optional.empty()` | Infrastructure error disguised as "no data" | Classify not found, conflict, transient failure, and permanent failure |
| Validating only in Java, dropping DB constraints | Other writers or races can break invariants | Keep constraints and concurrency control in the DB |
| Domain mirrors every column/index and join table | Model dictated by physical schema | Only include domain-meaningful concepts in the domain |
| Schema change forces edits across many business classes | Dependencies leaking across boundaries | Place mapping and queries behind a stable port |

### Do Not Turn Every Class Into an Abstraction Just for Architecture's Sake

Separation has real costs: more interfaces, mappers, DTOs, exception classes, and semantic synchronization work. If an application is purely simple CRUD with few business rules and no need for ORM independence, using JPA entities in services can be a suitable choice. When introducing abstractions, design them around the **capabilities the application genuinely needs** rather than creating one-to-one interfaces for every table or method just to satisfy a diagram.

Signals that justify investing in clearer boundaries include: growing business rules, multiple data sources, needing fast DB-free tests, complex transaction lifecycles, frequent schema changes, or separate teams developing domain and infrastructure.

## 14. Scenario Exercises

**Scenario A — Replacing PostgreSQL with another storage service.** `ConfirmOrderUseCase` calls `OrderRepository.findById()` and `update()`. Identify which classes must change when switching from JDBC to an adapter calling an internal API, and which contracts must remain unchanged.

**Scenario B — Two requests confirm an order concurrently.** Both load the `DRAFT` order at version 7. T1 updates it to `CONFIRMED` and increments version to 8. T2 also attempts to update with version 7. What result must T2 receive, and why is the check inside `Order.confirm()` insufficient to resolve concurrency?

**Scenario C — Multiple changes in one use case.** Confirming an order requires updating `sales_order` and inserting `outbox_event`. The two repositories each open their own connection and commit separately. What can go wrong when the second step fails? At which boundary should this be fixed?

**Scenario D — Cross-tenant data leak.** An adapter has a `SELECT` query filtering by `tenant_id`, but `UPDATE` only has `WHERE id = ?`. Which layer's responsibility is this bug, and what guardrails must be added?

**Scenario E — Status column renamed.** A migration renames `status` to `order_state`. The domain uses `OrderStatus`. Which classes typically need edits, and what deployment strategy allows old and new application versions to coexist during the transition?

**Scenario F — Domain and ORM.** A small CRUD system uses JPA entities directly with minimal business logic. Is it mandatory to create a separate domain record for every table? When is adding separate layers worthwhile?

### Suggested Answers

1. Create a new adapter implementing `OrderRepository`, along with mapping and error handling for the new technology. The `Order` domain, `confirm()` rule, and use case stay unchanged **if** the port's tenant, version, error, and consistency contracts are preserved. If the new storage cannot satisfy the same semantics, re-evaluate the design rather than pretending full interchangeability.
2. T2 must receive a **conflict/stale version** error; T2's `UPDATE ... WHERE version = 7` updates no rows after T1 has incremented it to 8. The `confirm()` method only checks the loaded object snapshot and does not coordinate across transactions.
3. The order could become `CONFIRMED` without a corresponding event. Both changes must be placed inside **one DB transaction**, ensuring the adapters truly participate in the same transaction manager. A worker delivers the event externally after commit, handling retries and idempotency.
4. The adapter omitted the tenant boundary in the write statement. Keep tenant conditions on both reads and writes, use parameter binding, and consider Row Level Security if required. The application still needs authorization checks based on authenticated identity.
5. Prefer changing migrations/SQL/mapping inside the adapter while keeping `OrderStatus` and the use case intact. Use expand–migrate–contract phases, backfill, data verification, and compatible rollouts before dropping the old column.
6. **Not necessarily.** For small CRUD, a JPA entity can be an appropriate choice. Separate when the domain has complex behavior/invariants, requires ORM independence, has multiple storage paths, or when schema-change costs are leaking into business logic.

## 15. Persistence Boundary Design Checklist

- [ ] Business rules and states are expressed in **domain language**, not table names or JDBC/JPA details.
- [ ] Application services orchestrate use cases through interfaces with concrete contracts; adapters implement the technology.
- [ ] `ResultSet`, `EntityManager`, JPA entities, or driver exceptions are not returned to the domain/API unnecessarily.
- [ ] Mapping between domain, persistence model, and HTTP DTOs lives at the appropriate boundary.
- [ ] Every read/write path enforces tenant scoping and corresponding access permissions.
- [ ] Concurrent operations use optimistic locking, row locks, conditional updates, or appropriate isolation levels.
- [ ] Updates that must succeed together execute inside **one real transaction** sharing connection management.
- [ ] Integrity constraints are still enforced at the database and errors are meaningfully classified.
- [ ] Schema migration plans account for version compatibility, legacy data, indexes, locks, and rollbacks.
- [ ] Domain tests run without a DB; adapters are verified via integration tests on a real DBMS.
- [ ] Connections, transactions, query durations, retries, and sensitive logging are managed at the right boundaries.
- [ ] The number of abstraction layers matches actual complexity, avoiding mappers/interfaces created solely for architectural formality.

**Takeaway:** The **domain model** describes business rules; the **application service** decides workflow order and boundaries; the **repository port** declares needed storage capabilities; and the **persistence adapter** implements JDBC/JPA, SQL, mapping, and transaction participation. Proper separation enables swapping technologies and evolving schemas with smaller impact, while still protecting consistency, concurrency, durability, resources, and security where data actually resides.
