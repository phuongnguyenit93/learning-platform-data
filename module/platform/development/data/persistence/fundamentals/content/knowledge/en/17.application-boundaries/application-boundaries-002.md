# Roles of DAO, Repository, and the Data Access Layer

A Java application needs to save orders, query products, update payment status, and read reporting data. If every service writes its own SQL, manages connections, and interprets database columns, the codebase quickly becomes coupled to the storage structure: schema changes force edits across many places, business logic becomes hard to test, transactions are difficult to control, and bugs easily arise under concurrent execution.

**DAO, Repository, and the data access layer** help establish a clear boundary between business logic and persistence. However, these three terms are not strictly synonymous, and naming a class `Repository` does not automatically decouple the codebase from the database.

This lesson belongs to the **Application Boundaries** chapter in the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will connect concepts of data modeling, SQL, indexes, transactions, isolation, connection management, errors, and performance tuning to how Java code is organized in a maintainable system.

> **Key takeaway:** the application layer decides *what business operation needs to complete*; the domain decides *which business rules must hold*; the data access layer decides *how to read from and write to storage*. A Repository or DAO is a tool to express this boundary, not an automatic guarantee.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish **DAO (Data Access Object)**, **Repository**, and **data access layer/persistence adapter** by responsibility and level of abstraction.
- Place data access interfaces appropriately relative to the domain, application services, and database infrastructure.
- Design methods around business intent or query needs, avoiding unnecessary leakage of JDBC/JPA and table structures into the domain.
- Use JDBC/JdbcTemplate, Spring Data JPA, or an ORM as implementation choices rather than treating them as the domain definition.
- Identify which layer owns transactions, connections, data mapping, and error classification.
- Protect invariants and concurrency using constraints, atomic updates, optimistic locking, or appropriate isolation.
- Organize read flows, write flows, and reporting queries without creating an oversized repository.
- Test business logic separately and verify real persistence behavior against an appropriate database.
- Recognize anti-patterns such as overly generic repositories, query leaks, N+1 queries, Open Session in View, and pass-through services.

## 2. Big Picture of the Application Boundary

Consider an ordering application with these parts:

- **HTTP controller:** receives requests, validates input data, and delegates to a use case.
- **Application service:** orchestrates the ordering flow, defines the transaction boundary, and returns the result.
- **Domain model:** describes `Order`, valid states, and state-transition rules.
- **Repository port:** provides the operations needed to store/retrieve domain objects or state.
- **Persistence adapter / DAO:** maps those operations into SQL/JPA and manages database interactions.
- **Database:** enforces primary keys, foreign keys, `UNIQUE`, `CHECK`, transactions, and storage guarantees.

~~~mermaid
flowchart TD
    H["HTTP Controller"] --> A["Application Service / Use Case"]
    A --> D["Domain Model + Invariants"]
    A --> P["OrderRepository interface (port)"]
    P -. "implemented by" .-> J["JdbcOrderRepository / JpaOrderRepository"]
    J --> Q["SQL / JPA / DAO / Row Mapper"]
    Q --> DB[("Relational Database")]
    A --> O["Outbox / other ports when needed"]
~~~

The dashed arrow represents interface implementation; it does not mean the service bypasses the adapter at runtime. A small application may not need every one of these layers. The diagram aims to distinguish **responsibilities and dependency direction**, not mandate a Java class for every rectangle.

### 2.1. Distinguishing Three Questions

| Question | Component That Typically Answers | Example |
|---|---|---|
| "Is cancelling the order allowed right now?" | Domain or application policy | Only `PENDING` orders can be cancelled |
| "Which changes must be saved in the same transaction?" | Application service/transaction boundary | Change order status and write outbox event |
| "How is the UPDATE executed and how are columns mapped?" | Persistence adapter/DAO | SQL with `WHERE` on `tenant_id`, `id`, and `version` |

If a business-logic method directly imports `DataSource` and `PreparedStatement`, knows table names, and closes connections itself, boundaries are mixed. If a DAO decides when to issue a refund, send an email, or select a cancellation policy, the DAO is also taking on responsibilities outside persistence.

## 3. What Is a DAO?

A **DAO (Data Access Object)** is an object that encapsulates how an application accesses a specific data source. A DAO typically stays close to queries, SQL statements, tables, views, or query results.

Examples of appropriate responsibilities:

- Reading an `orders` row by `tenant_id` and `id`.
- `INSERT` or `UPDATE` of a record using a prepared statement.
- Mapping a `ResultSet`/JPA projection to a defined data type.
- Executing pagination, sorting, batch DML, and returning affected row counts.
- Translating infrastructure errors into error categories that callers can handle per contract.
- Avoiding complex business-condition decisions outside the data access contract.

A DAO commonly returns types like `OrderRow`, `InvoiceProjection`, `PageResult`, or reporting DTOs. Depending on the system, it may use JDBC, JPA, jOOQ, a mapper framework, or a REST storage API.

### 3.1. Example DAO Using JDBC

Suppose the `orders` table stores a UUID `id`, `tenant_id`, `status`, `total_amount`, and `version`:

~~~sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id bigint NOT NULL,
    status text NOT NULL
       CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    total_amount numeric(18, 2) NOT NULL CHECK (total_amount >= 0),
    version bigint NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_orders_tenant_created
    ON orders (tenant_id, created_at DESC, id DESC);
~~~

A DAO using `JdbcTemplate` can be as simple as:

~~~java
public record OrderRow(
        UUID id,
        long tenantId,
        String status,
        BigDecimal totalAmount,
        long version
) {}

@Repository
public class JdbcOrderDao {
    private final JdbcTemplate jdbc;

    public JdbcOrderDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderRow> findById(long tenantId, UUID id) {
        List<OrderRow> rows = jdbc.query(
            """
            SELECT id, tenant_id, status, total_amount, version
            FROM orders
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getObject("id", UUID.class),
                rs.getLong("tenant_id"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount"),
                rs.getLong("version")
            ),
            tenantId, id
        );

        return rows.stream().findFirst();
    }

    public int changeStatus(
            long tenantId, UUID id, String expectedStatus,
            String newStatus, long expectedVersion) {
        return jdbc.update(
            """
            UPDATE orders
            SET status = ?, version = version + 1
            WHERE tenant_id = ?
              AND id = ?
              AND status = ?
              AND version = ?
            """,
            newStatus, tenantId, id, expectedStatus, expectedVersion
        );
    }
}
~~~

The DAO knows SQL and column names; the application service does not need to know them. The `changeStatus` method returns the updated row count so the caller can detect missing records or mismatched status/version. Distinguishing between causes may require re-reading or a clear error contract.

**Note:** Spring's `@Repository` annotation marks a stereotype and can participate in exception translation. It does **not** automatically turn every annotated class into a DDD Repository, nor does it create a transaction around an entire use case.

### 3.2. DAO per Table or per Task?

A DAO does not have to correspond strictly one-to-one with a table. An `OrderReadDao` may JOIN `orders`, `order_items`, and `customers` to return `OrderDetailsProjection`; a `PaymentLedgerDao` may write to related ledger tables in the same transaction. Balance reusability with business boundaries.

Overly generic DAO names like `DatabaseDao` or `CommonSqlHelper` often obscure contracts. Conversely, creating hundreds of DAOs that each contain a single pass-through method wrapping `JdbcTemplate` without adding meaning bloats the architecture.

## 4. What Is a Repository?

In domain-oriented design, a **Repository** represents a collection of domain objects—typically **aggregate roots**—as if they were an in-memory collection that can be searched, added to, and saved; callers do not need to care which table an object resides in or whether it is mapped via SQL/JPA.

An interface might declare:

~~~java
public interface OrderRepository {
    Optional<Order> findById(TenantId tenantId, OrderId orderId);

    void save(Order order);
}
~~~

Here `Order` is a domain object, not a `ResultSet` or a table. The Repository helps the application stay focused on `Order` and its invariants. The implementation may read multiple tables (`orders`/`order_items`), write audit/outbox records per design, or use ORM mapping; the interface needs no knowledge of those details.

However, **a Repository is not magic that eliminates all storage dependencies**. If a persistence adapter cannot execute a contract efficiently or atomically, the interface design must be revisited.

### 4.1. Repository per Aggregate, Not Necessarily per Table

An `Order` aggregate might consist of:

~~~text
Order
 ├── orderId, tenantId, status, version
 ├── OrderLine #1
 ├── OrderLine #2
 └── Rule: cannot confirm without line items
~~~

`Order`'s Repository can save the `Order` and its line items in a single local transaction, even though the data spans two tables. You do not necessarily create an `OrderLineRepository` for application services to update lines directly if doing so would allow breaking invariants managed by `Order`.

In DDD, an aggregate is a **consistency boundary**: invariants belonging to the aggregate must be protected within an appropriate transaction and concurrency mechanism. Do not merge every related object into one giant aggregate; otherwise, every simple operation will load or lock far too much data.

### 4.2. A Repository Interface Can Be Behavior-Oriented

~~~java
public interface OrderRepository {
    Optional<Order> findById(TenantId tenantId, OrderId id);

    boolean confirmPending(
        TenantId tenantId,
        OrderId id,
        long expectedVersion
    );
}
~~~

For a use case that only transitions `PENDING` to `CONFIRMED` by version, a conditional update method can be better than loading the entire aggregate, mutating the entity, and saving it back. Using the name `Repository` remains reasonable here if the interface expresses an operation on a domain object and preserves the proper boundary.

The critical requirement is not turning domain policies into scattered, uncontrolled SQL. If `confirmPending` requires multiple invariants, ensure the adapter or application service checks them within the same transaction and under appropriate isolation.

## 5. How Do DAO, Repository, and the Data Access Layer Differ?

| Aspect | DAO | Repository | Data Access Layer / Persistence Adapter |
|---|---|---|---|
| Typical abstraction level | Close to queries, records, SQL results | Close to entities/aggregates and domain language | The entire implementation component connecting to storage |
| Who does the interface typically serve? | Query services or repository implementations | Application/domain use cases | Ports/interfaces and infrastructure needs |
| SQL/JDBC dependency? | Usually present in implementation | Should not appear in domain-facing interface | May be present in implementation |
| Return types | Rows, DTOs, projections, row counts | Domain objects, aggregates, or business outcomes | Depends on adapter type |
| Data mapping | Row-to-object, DTOs | Storage representation ↔ domain | Mapping, conversion, caching, drivers |
| Transaction control | Usually joins an externally opened transaction | Contract must fit consistency boundaries | Integrates with transaction manager/pool |
| Example | `JdbcOrderDao` | `OrderRepository` | `JdbcOrderRepository`, `JpaOrderRepository` |

There is no universal rule that "DAOs always use JDBC and Repositories always use JPA." In practice, Spring Data names interfaces like `JpaRepository` and provides CRUD/query methods. That is a **persistence API**; to achieve domain repository decoupling, you can wrap it behind a port independent of Spring Data.

**How to read class names:** look at inputs/outputs, dependencies, and where logic lives—do not judge solely by the `Dao`/`Repository` suffix.

## 6. Dependency Inversion: Interface Belongs to the Consumer, Adapter Belongs to Infrastructure

A simple organization:

~~~text
application/
  PlaceOrderService.java
  CancelOrderService.java

domain/
  Order.java
  OrderId.java
  OrderRepository.java

infrastructure/
  persistence/
    JdbcOrderRepository.java
    JdbcOrderDao.java
    OrderRowMapper.java

api/
  OrderController.java
~~~

This is a suggested structure, not a strict package mandate. When the domain owns the abstraction definition, **the domain does not import `org.springframework.jdbc.*`, `java.sql.*`, or JPA repositories just to exist**.

~~~mermaid
flowchart LR
    A["Application service"] --> P["OrderRepository (domain port)"]
    I["JDBC/JPA adapter"] -->|implements| P
    I --> B[("Database")]
~~~

Infrastructure code depends on the domain-side contract. At runtime, dependency injection wires `OrderRepository` to the configured implementation. Thus, the domain does not call infrastructure by importing a concrete class.

### 6.1. A Small Domain Model

~~~java
public record TenantId(long value) {
    public TenantId {
        if (value <= 0) throw new IllegalArgumentException("Invalid tenant");
    }
}

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public enum OrderStatus {
    PENDING, CONFIRMED, CANCELLED
}

public final class Order {
    private final TenantId tenantId;
    private final OrderId id;
    private OrderStatus status;
    private long version;

    public Order(TenantId tenantId, OrderId id,
                 OrderStatus status, long version) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.id = Objects.requireNonNull(id);
        this.status = Objects.requireNonNull(status);
        this.version = version;
    }

    public void confirm() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException("Only PENDING can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public TenantId tenantId() { return tenantId; }
    public OrderId id() { return id; }
    public OrderStatus status() { return status; }
    public long version() { return version; }
}
~~~

`Order.confirm()` holds the state-transition condition. It builds no SQL, knows nothing about the `orders` table, and closes no connections. This pattern makes testing business conditions easy with a fast unit test.

### 6.2. Port for Conditional Updates

~~~java
public interface OrderRepository {
    Optional<Order> findById(TenantId tenantId, OrderId id);

    boolean updateStatusIfVersionMatches(
        TenantId tenantId,
        OrderId id,
        OrderStatus expectedStatus,
        OrderStatus newStatus,
        long expectedVersion
    );
}
~~~

The interface can reside in `domain` or `application` depending on architectural style and use-case ownership. What matters is that **the side needing the capability defines the contract**, avoiding coupling to concrete query details.

In this case, the interface exposes `version` so the caller can handle concurrent updates. That is acceptable if `version` is a concurrency concept in the application contract; otherwise, you can define a business method like `confirmPending` and let the adapter own the concurrency strategy and conflict reporting.

## 7. Adapter: Connecting the Domain Port to a JDBC DAO

An adapter can pair a SQL-adjacent DAO with conversion from `OrderRow` to `Order`:

~~~java
@Repository
public class JdbcOrderRepository implements OrderRepository {
    private final JdbcOrderDao dao;

    public JdbcOrderRepository(JdbcOrderDao dao) {
        this.dao = dao;
    }

    @Override
    public Optional<Order> findById(TenantId tenant, OrderId id) {
        return dao.findById(tenant.value(), id.value())
            .map(row -> new Order(
                new TenantId(row.tenantId()),
                new OrderId(row.id()),
                OrderStatus.valueOf(row.status()),
                row.version()
            ));
    }

    @Override
    public boolean updateStatusIfVersionMatches(
            TenantId tenant,
            OrderId id,
            OrderStatus expectedStatus,
            OrderStatus newStatus,
            long expectedVersion) {
        return dao.changeStatus(
            tenant.value(),
            id.value(),
            expectedStatus.name(),
            newStatus.name(),
            expectedVersion
        ) == 1;
    }
}
~~~

In this example:

- `OrderRepository` is the business-facing contract.
- `JdbcOrderRepository` is the adapter converting domain types to storage-friendly types.
- `JdbcOrderDao` executes SQL, handles row mapping, and participates in the transaction.
- `JdbcTemplate` uses connections managed by the Spring transaction manager when properly configured.

**Having both `JdbcOrderRepository` and `JdbcOrderDao` is not mandatory** if both merely perform redundant pass-through work. In a small system, a single `JdbcOrderRepository` can both implement the port and use `JdbcTemplate` directly. Separate out a DAO when it groups complex queries, serves reusable read projections, or reduces coupling between mapping and the domain.

### 7.1. Do Not Return Infrastructure Objects Across a Domain Port

Avoid interfaces like:

~~~java
// Unsuitable as a domain-facing repository contract.
ResultSet findOrderResultSet(UUID orderId);
EntityManager getEntityManager();
Connection borrowConnectionForBusinessLogic();
JpaSpecificationExecutor<OrderJpaEntity> getQueryExecutor();
~~~

This forces application services to manage JDBC resources, know JPA entities, or assemble infrastructure queries themselves. It blurs boundaries and increases the risk of connection leaks or queries running outside transactions.

For genuine dynamic querying needs, use an **application-owned query object/criteria** with allowlisted fields rather than exposing a persistence-specific DSL into the domain unnecessarily.

## 8. Transaction Boundary: Where Should It Live?

An application service typically knows **which operations must commit atomically**. Therefore, the transaction boundary usually lives at the use case, not inside individual small DAOs.

Example: cancelling an order requires updating status and recording an outbox event:

~~~java
@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CancelOrderService(OrderRepository orders,
                              OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void cancel(TenantId tenant, OrderId id) {
        Order order = orders.findById(tenant, id)
            .orElseThrow(() -> new NoSuchElementException("Order not found"));

        if (order.status() != OrderStatus.PENDING) {
            throw new IllegalStateException("Only PENDING orders can be cancelled");
        }

        boolean changed = orders.updateStatusIfVersionMatches(
            tenant, id, OrderStatus.PENDING,
            OrderStatus.CANCELLED, order.version()
        );
        if (!changed) {
            throw new ConcurrentModificationException(
                "Order changed; reload before cancelling"
            );
        }

        outbox.appendOrderCancelled(tenant, id);
    }
}
~~~

Assume both repositories use the same `DataSource` and transaction manager, the method is invoked through the Spring transactional proxy, and the outbox is written within the **same database transaction**. If `UPDATE` fails, throwing before the outbox call rolls back the transaction; if writing the outbox fails, the order update also rolls back. If a message were published directly over HTTP/broker inside the method, the DB transaction **would not automatically protect** that send.

### 8.1. Why Shouldn't Each DAO Open/Commit Its Own Transaction?

If `OrderDao.cancel()` commits once and `OutboxDao.append()` commits independently, a crash between the two calls can leave the order cancelled without the required event. Operations meant to be atomic were split into two transactions.

A DAO should participate in the use case's **current transaction**; the owner of the use case decides commit/rollback. Exceptions exist: an independent single-SQL task can rely on autocommit, or an adapter may have a clearly defined separate transaction boundary. What matters is making that choice intentionally.

### 8.2. Having `@Transactional` Does Not Automatically Coordinate Every Resource

- Spring `@Transactional` takes effect only according to the actual transaction manager and propagation.
- Two independent `DataSource`s do not automatically share a global transaction.
- A child method joining an existing transaction does not normally commit upon returning.
- Internal calls via `this.method()` within the same bean can bypass the proxy.
- A raw JDBC `Connection` borrowed outside transaction-aware mechanisms may execute outside the Spring-managed transaction.
- An HTTP API, message broker, or email does not automatically roll back with the database. Use outbox/Saga/idempotency when workflows cross resource boundaries.

These boundaries directly affect business correctness and error handling, not merely package organization.

## 9. Spring Data JPA Repository vs. Domain Repository

Spring Data JPA provides interfaces like `JpaRepository<T, ID>` for CRUD and convention-based queries. This is a useful persistence tool, but **a framework repository is not necessarily a domain repository port**.

Example mapping class:

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private Long version;

    // Constructor and getters/setters suitable for JPA.
}

public interface SpringOrderJpaRepository
        extends JpaRepository<OrderJpaEntity, UUID> {
    Optional<OrderJpaEntity> findByIdAndTenantId(UUID id, Long tenantId);
}
~~~

In this example, `SpringOrderJpaRepository` is a framework **persistence repository**. If the application service calls it directly, the service becomes coupled to JPA entities, the persistence context, lazy loading, and ORM semantics. When greater domain independence is needed, wrap it in an adapter:

~~~java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringOrderJpaRepository jpa;

    public JpaOrderRepositoryAdapter(SpringOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public Optional<Order> findById(TenantId tenantId, OrderId id) {
        return jpa.findByIdAndTenantId(id.value(), tenantId.value())
            .map(entity -> new Order(
                tenantId,
                id,
                entity.getStatus(),
                entity.getVersion()
            ));
    }

    // Implement remaining methods per OrderRepository contract.
}
~~~

This example only illustrates the port/adapter seam. Real projects must provide complete mappings and update implementations, especially for version conflicts and transactions.

### 9.1. Is Separating JPA Entities and Domain Objects Mandatory?

No. For simple CRUD, using JPA entities as the application model can be more sensible than writing two classes solely to copy fields. When the domain has complex rules, many value objects, or a legacy schema misaligned with business concepts, separating the domain from JPA reduces framework coupling and aids testing.

Weigh mapping costs against complexity. **The goal is a sufficiently clear boundary**, not maximizing abstractions.

### 9.2. Lazy Loading and `EntityManager` Lifecycle

A lazy JPA association can query the DB when a getter is called. If a controller returns an entity and the JSON serializer accesses getters after the transaction/persistence context closes, a lazy initialization error can occur. Conversely, keeping the session open through HTTP rendering can stretch connections or queries beyond the use case scope.

Better approaches generally include:

- Having the application/query adapter fetch exactly the needed data within a valid scope.
- Returning DTOs/projections independent of the ORM session.
- Using join fetch, entity graphs, or batch fetching case-by-case to avoid N+1 queries.
- Avoiding setting every association to `EAGER` as a blanket fix.
- Avoiding returning bidirectional entities straight to JSON without addressing circular references and sensitive data exposure.

## 10. Separating Read Query Models from Write Models

An admin screen needs a list of orders with customer name, amount, and creation time. Meanwhile, the order confirmation use case only needs a conditional update on a single order.

If `OrderRepository` always loads the full aggregate just to render a list, the system can incur unnecessary SQL and memory overhead. Contracts can be split:

~~~java
public interface OrderRepository {
    Optional<Order> findById(TenantId tenant, OrderId id);

    boolean updateStatusIfVersionMatches(
        TenantId tenant, OrderId id,
        OrderStatus expected, OrderStatus next,
        long version
    );
}

public interface OrderQueryService {
    List<OrderListItem> listRecentOrders(TenantId tenant, int limit);
}

public record OrderListItem(
    UUID id,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) {}
~~~

`OrderQueryService` can use `JOIN`s and a read projection optimized for the screen without reconstructing full aggregates. **This is merely separating read/write paths in code**, not yet a requirement for full-blown CQRS, two databases, or event sourcing.

A query DAO might implement it as:

~~~java
public List<OrderListItem> listRecentOrders(long tenantId, int limit) {
    int safeLimit = Math.min(Math.max(limit, 1), 100);

    return jdbc.query(
        """
        SELECT o.id, c.display_name, o.status,
               o.total_amount, o.created_at
        FROM orders o
        JOIN customers c
          ON c.id = o.customer_id
         AND c.tenant_id = o.tenant_id
        WHERE o.tenant_id = ?
        ORDER BY o.created_at DESC, o.id DESC
        LIMIT ?
        """,
        (rs, index) -> new OrderListItem(
            rs.getObject("id", UUID.class),
            rs.getString("display_name"),
            OrderStatus.valueOf(rs.getString("status")),
            rs.getBigDecimal("total_amount"),
            rs.getTimestamp("created_at").toInstant()
        ),
        tenantId, safeLimit
    );
}
~~~

This query assumes the schema adds a `customers` table and an `orders.customer_id` key; not all of these columns appeared in the minimal DDL earlier. In real implementations, align the schema and tenant constraints.

### 10.1. Pagination and Data Volume

- `Page` with `COUNT` works when the UI needs page totals, though `COUNT` over large sets can be expensive.
- `Slice` or row-limited pages avoid `COUNT` when only knowing whether more data exists is needed.
- Keyset pagination fits large sets with a stable order, such as `created_at` plus `id`.
- Streaming/cursors reduce memory but hold connections and transactions open long if callers process slowly.

**Never return a raw `ResultSet` or lazy `Stream` across an interface assuming controllers will consume it safely.** For exporting millions of records, consider batch jobs or callbacks executed within an explicitly managed scope.

## 11. A Good Data Access Contract

### 11.1. Methods Express Clear Intent

These methods force callers to know SQL details or technical state:

~~~java
Object execute(String sql, Object[] args);
Map<String, Object> getData(int type, String where);
Connection borrowConnection();
~~~

A clearer contract:

~~~java
Optional<Order> findById(TenantId tenant, OrderId id);
boolean confirmPending(TenantId tenant, OrderId id, long expectedVersion);
List<OrderListItem> listRecentOrders(TenantId tenant, int limit);
~~~

Inputs/outputs express the problem accurately, include tenant scope, bound query size, and reflect contention possibilities.

### 11.2. Not-Found Results vs. Write Failures

| Case | Suggested Contract | Watch Out For |
|---|---|---|
| Single order absent | `Optional.empty()` | Do not overuse `null` |
| Empty list | Empty list | Do not treat as an error automatically |
| Conditional `UPDATE` affects 0 rows | `false` or conflict result | May be missing, wrong status, or stale version |
| `UNIQUE` conflict | Meaningful conflict error | Do not blindly retry the whole business flow |
| Network error on commit | Unknown outcome | Do not assume the transaction rolled back |
| DB temporarily out of connections | Transient infrastructure unavailability | Bounded retry with backoff |

Not every `SQLException` should be translated into `IllegalArgumentException`: doing so loses critical information needed to distinguish business errors, transient errors, and unknown commit outcomes.

### 11.3. Contracts Must State Consistency Guarantees

If a read adapter queries an asynchronous read replica, `findLatestBalance` cannot promise to see every latest commit on the primary. Document the consistency required by each use case. Critical decisions like checking balances and confirming payments may require reading the authoritative source or executing atomic operations directly.

## 12. Security at the Persistence Boundary

Unless properly guarded, data access methods can accidentally leak cross-tenant records or inject user input into SQL.

### 12.1. Parameterized Queries

Do not do:

~~~java
// Dangerous: concatenating untrusted input into SQL syntax.
String sql = "SELECT * FROM orders WHERE customer_email = '"
           + emailFromRequest + "'";
~~~

Use `PreparedStatement`/`JdbcTemplate`:

~~~java
jdbc.query(
    """
    SELECT id, status
    FROM orders
    WHERE tenant_id = ? AND customer_email = ?
    """,
    rowMapper,
    tenantId, customerEmail
);
~~~

Parameters separate data from query syntax. However, column lists, table names, or `ORDER BY` directions cannot be bound like normal values; if dynamic sorting is needed, use an **allowlist** of permitted fields rather than concatenating arbitrary user expressions.

### 12.2. Tenant Scope and Authorization Checks

A method querying by ID without `tenant_id` can return another tenant's data if a caller guesses the UUID:

~~~sql
UPDATE orders
SET status = 'CANCELLED'
WHERE tenant_id = :tenantId
  AND id = :orderId
  AND status = 'PENDING';
~~~

`TenantId` must originate from a trusted authentication context, not merely a self-declared JSON field from the client. When appropriate, consider database row-level security and test with multiple tenants. The DAO is responsible for applying access scoping in queries; the application/domain determines **who is allowed to perform which business action**.

### 12.3. Data Minimization and Logging

Do not `SELECT` full payment details, addresses, tokens, or private data when a screen only needs `id` and `status`. Do not carelessly log raw entities, connection strings containing passwords, or inlined SQL with sensitive parameters.

## 13. Concurrency and Invariants at the Write Boundary

`Repository.save()` alone does not prevent lost updates or write skew. Under concurrent requests, protect invariants using constraints, atomic SQL, versions, locks, or suitable isolation.

### 13.1. Optimistic Locking

~~~sql
UPDATE orders
SET status = :newStatus,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :orderId
  AND status = :expectedStatus
  AND version = :expectedVersion;
~~~

When 0 rows are affected, the application service must reject or reload. Do not emit `OrderCancelled` if the DB updated nothing. With JPA `@Version`, the ORM can perform version checks when updating entities through its managed mechanism; bulk SQL statements bypassing version checks will break protection unless handled explicitly.

### 13.2. Single Row: Atomic SQL

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
~~~

`Repository.reserveStock` can use the update count to return the outcome. Reading `available`, computing the new value in Java, and writing a fixed number invites lost updates when two requests run concurrently.

### 13.3. Multi-Row: Isolation and Consistent Locking

For the rule "every shift must keep at least one doctor on call", two transactions could both count 2 and let two different doctors leave, causing **write skew** under PostgreSQL `REPEATABLE READ`. Protections include:

- A constraint capable of expressing the invariant, if available.
- A shift-level guard row that all writers lock before counting and updating.
- `SERIALIZABLE` combined with retrying the **entire transaction** on serialization failure.

The repository and application service must agree on the boundary so background workers do not bypass the mechanism.

### 13.4. Short Transactions and Lock Ordering

When a use case updates multiple rows, maintaining consistent operation order reduces deadlock risk. Never hold a transaction open while waiting on HTTP, email, or file uploads. A long-running use case, even with minimal SQL, can exhaust the connection pool by holding connections and snapshots/locks too long.

## 14. Data Access Errors and Retry Policies

The persistence layer directly touches `SQLSTATE`, connection failures, locks, timeouts, and constraints. However, the decision of **whether to retry the whole use case** typically belongs to the application boundary, as only that layer knows whether the flow triggers non-database side effects.

### 14.1. Meaningful Error Classification

| Error Group | Example | Typically Appropriate Policy |
|---|---|---|
| Invalid data | `NOT NULL`, `CHECK`, format | Do not retry; validate request/schema |
| Identity conflict | `UNIQUE` constraint | Handle duplicate/idempotency or return conflict |
| Record not found | `UPDATE` 0 rows | Follow business contract; do not treat automatically as infra outage |
| Optimistic conflict | Stale `expectedVersion` | Reload and decide, or return 409 |
| Serialization failure | PostgreSQL `40001` | Retry whole transaction if workload and business logic permit |
| Deadlock | PostgreSQL `40P01` | Bounded retry of whole transaction when safe |
| Pool exhausted | Timeout waiting on `getConnection` | Investigate pool, shed/limit load, and retry with backoff |
| Network error on COMMIT | Lost ACK though DB may have committed | Unknown outcome; use idempotency and verify state |
| Config/permission error | Credentials, access denied | Fix root cause; do not continuously retry |

**A timeout does not prove the write did not happen.** A client can lose the response after the database has already committed. If code catches any error and generates a fresh `orderId` to retry, a single request can create two orders.

### 14.2. Placing Idempotency at the Right Boundary

For example, an order-creation endpoint accepts a stable `requestKey`:

~~~sql
CREATE TABLE order_requests (
    tenant_id bigint NOT NULL,
    request_key uuid NOT NULL,
    request_hash text NOT NULL,
    order_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, request_key),
    UNIQUE (tenant_id, order_id)
);
~~~

Within the same transaction, the application service asks the repository to:

1. Attempt to insert `requestKey` (and payload fingerprint) protected by `UNIQUE`.
2. If the key already exists, verify payload match and return the existing `orderId`.
3. If the key is new, create the order and related records.
4. `COMMIT` once for both the key and the order.
5. If the commit ACK is lost, retries reuse the **same key**, allowing safe lookup or replay per contract.

Do not store keys solely in RAM if multiple instances or restarts can occur. Do not purge keys before the realistic retry window expires. If the API also calls an external payment gateway, corresponding idempotency is needed at the payment gateway; the DB transaction does not cover it.

### 14.3. Retries Must Wrap the Entire Transaction

If `@Transactional` is placed on an inner proxied method, the outer retry wrapper must start a **fresh transaction per attempt**. Retrying only a single `UPDATE` statement after a transaction suffers a serialization failure is wrong because previously read data may already be stale.

Do not bury scattered retry policies inside a DAO aiming to "automatically re-run every `SELECT`/`UPDATE` a few times": this obscures the fact that those SQL calls belong to **a larger transaction** and risks triggering non-DB side effects.

## 15. Designing a Repository API Does Not Equal Optimizing SQL

A clean interface can still be backed by slow SQL. Separating boundaries clarifies where to optimize queries, rather than making performance problems vanish automatically.

### 15.1. Recognizing N+1

One query fetches 100 orders, and a loop calls `repository.findItems(orderId)` for each order, issuing 100 extra queries—101 queries total when the screen only needs one list page.

Options:

- Create a `JOIN` read projection with the required fields.
- Use batch fetching or query by the set of order IDs, then group-map in memory.
- Use an appropriate JPA fetch plan; avoid `JOIN FETCH` across multiple collections causing row multiplication.
- Measure actual query counts via logs/metrics in test environments.

### 15.2. Indexes Must Match Real Predicates

If the primary query is:

~~~sql
SELECT id, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

An index starting with `tenant_id` followed by the sort columns can support efficient access instead of full table scans, depending on data and the planner. Verify with `EXPLAIN (ANALYZE, BUFFERS)` on representative data and weigh index maintenance overhead; do not add indexes for every column simply because a repository has a search method.

### 15.3. Batching and Query Limits

- Batch inserts/updates reduce round trips, though transaction size and per-batch error handling must be controlled.
- Projections load only required columns, reducing network traffic and object mapping.
- `LIMIT` and keyset pagination avoid pulling millions of rows into the JVM.
- Query timeout and connection acquisition timeout are two distinct settings.
- Cache only with proper invalidation, TTL, and consistency policies; caching does not create a shared transaction boundary with the DB.

### 15.4. Prevent Abstractions from Hiding Expensive Queries

`GenericRepository<T>` with `findAll(Specification<T>)` is not always a good use-case contract. It can let upper layers construct arbitrary queries, complicating tenant scoping, N+1 prevention, and performance targets. For complex queries, a narrow, explicitly named interface like `findOrdersReadyForSettlement()` is usually easier to test and tune.

## 16. Testing by Boundary of Responsibility

### 16.1. Domain Unit Tests Without a Database

~~~java
@Test
void cannotConfirmCancelledOrder() {
    Order order = new Order(
        new TenantId(10),
        new OrderId(UUID.randomUUID()),
        OrderStatus.CANCELLED,
        3
    );

    assertThrows(IllegalStateException.class, order::confirm);
}
~~~

This test proves `Order`'s state transition rule; it does not prove SQL mapping or transactions. It is fast, simple, and requires no test containers.

### 16.2. Application Service Unit Tests with a Fake Repository

~~~java
public final class InMemoryOrderRepository implements OrderRepository {
    private final Map<UUID, Order> data = new HashMap<>();

    @Override
    public Optional<Order> findById(TenantId tenant, OrderId id) {
        return Optional.ofNullable(data.get(id.value()))
            .filter(order -> order.tenantId().equals(tenant));
    }

    @Override
    public boolean updateStatusIfVersionMatches(
            TenantId tenant, OrderId id,
            OrderStatus expected, OrderStatus next, long version) {
        Order existing = data.get(id.value());

        if (existing == null
                || !existing.tenantId().equals(tenant)
                || existing.status() != expected
                || existing.version() != version) {
            return false;
        }
        data.put(id.value(), new Order(tenant, id, next, version + 1));
        return true;
    }

    public void put(Order order) {
        data.put(order.id().value(), order);
    }
}
~~~

A fake repository verifies that the application service makes the right decisions on missing orders or version mismatches, but it **does not replace integration tests**: a `HashMap` has no isolation, row locks, SQL constraints, JDBC connections, or PostgreSQL behavior.

Mocks can verify that the application calls `appendOutbox` after a successful update, yet interaction tests do not prove both operations truly commit atomically in real deployment.

### 16.3. Persistence Adapter Integration Tests Against a Real Database

Test with a database close to production and real migrations, via Testcontainers or dedicated staging infrastructure:

- `INSERT` and `SELECT` properly map `UUID`, `DECIMAL`, timestamps, and enums.
- Queries strictly require `tenant_id` and never read cross-tenant.
- `UNIQUE`/`CHECK`/`FK` constraints are enforced by the DB.
- Two concurrent requests with the same `expectedVersion` cannot both overwrite successfully.
- The use-case method writes order and outbox in the same transaction; if appending outbox fails, the order rolls back.
- Transactions spanning multiple repositories share the same `DataSource`/transaction manager.
- Lazy associations and proxy mappings work within the proper scope.
- List queries bound row counts and avoid unexpected N+1 queries.
- When SQL throws an exception, connections/statements are released without leaving dangling transactions.

Do not rely on H2 as sole proof for concurrency and PostgreSQL-specific SQL. The two databases differ in isolation, locking, `SQLSTATE`, and syntax.

### 16.4. Coordinated Concurrency Testing

Use two separate connections and a barrier so both transactions read the old version before updating. Assert after commit that invariants and versions are right. This catches lost updates/write skew missed by single-threaded unit tests.

When simulating lost `COMMIT` responses, verify `requestKey` prevents a second side effect. Do not merely assert "an exception was thrown"; assert the database state after system recovery.

## 17. Common Anti-Patterns

| Anti-Pattern | Why It Is Problematic | Alternative |
|---|---|---|
| Controller directly creates JDBC `Connection` | Couples HTTP to SQL/resource lifecycle | Controller invokes application service |
| Service accepts `Connection` and returns `ResultSet` to UI | Leaks resources and persistence details | Map inside adapter, return DTO/domain |
| One `GenericDao` holds all SQL in the system | High coupling, unclear ownership | Organize DAOs/repositories by feature or aggregate |
| Repository decides to send email or charge payment | Mixes external I/O with persistence and transactions | Application orchestration + ports/outbox |
| Domain entity knows `JdbcTemplate` or `EntityManager` | Hard to test and locked to framework | Domain model + adapter |
| Each DAO auto-commits in a multi-step use case | Breaks atomicity | Transaction boundary at use case |
| `@Transactional` applied across rendering and HTTP calls | Holds connections/locks too long | Short transactions around DB operations |
| Returning JPA entities directly from controller | Lazy loading, N+1, data leaks | Query projections/DTOs |
| `SELECT` then `INSERT` to prevent duplicates | Two requests can both observe nothing | `UNIQUE` constraint and conflict handling |
| Catching every `SQLException` and retrying with a new ID | Can duplicate operations on lost ACK | Idempotency + error classification |
| Only mocking DAOs without testing SQL | Mapping/constraint/transaction bugs slip through | Integration tests on real DB |
| Creating pass-through layers purely to fit a diagram | Adds overhead without adding responsibility | Keep abstractions where they solve real problems |

**A right-sized architecture** usually has few seams, with each seam crystal clear: application service, repository interfaces where needed, DB adapters, domain invariants, and integration tests. Additional layers appear only when driven by real requirements.

## 18. Design Case Study: Cancelling an Order with History

Requirement: a user cancels a `PENDING` order; the system must record `CANCELLED` status, add an audit entry, and emit an event for the warehouse service. No event may be emitted if the DB transaction rolls back.

One division of responsibilities:

| Component | Responsibility |
|---|---|
| Controller | Authenticate request, extract tenant/actor from security context, forward command |
| `CancelOrderService` | Check authorization, establish transaction boundary, coordinate order and outbox updates |
| Order/domain policy | Rules for whether status allows cancellation |
| `OrderRepository` | Read order, perform conditional update with version |
| `AuditDao` | Insert audit record in the same transaction |
| `OutboxRepository` | Record `OrderCancelled` emission intent in the same DB |
| Outbox dispatcher | After commit, publish event to broker with retries and stable event ID |
| Warehouse consumer | Process idempotently without releasing reservation twice |

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant A as CancelOrderService
    participant R as OrderRepository
    participant U as AuditDao
    participant O as OutboxRepository
    participant DB as Database
    C->>A: cancel(tenant, orderId)
    Note over A,DB: BEGIN one local transaction
    A->>R: findById(...)
    R->>DB: SELECT
    DB-->>R: Order PENDING, version=4
    A->>R: updateStatusIfVersionMatches(..., 4)
    R->>DB: UPDATE ... version=4
    A->>U: appendAudit(...)
    U->>DB: INSERT audit
    A->>O: appendOrderCancelled(...)
    O->>DB: INSERT outbox
    Note over A,DB: COMMIT or ROLLBACK all three changes
    A-->>C: Commit outcome via transaction manager
~~~

The dispatcher runs **afterward**, outside the DB transaction above. If the broker ACK is lost, the dispatcher may resend the event; the consumer must tolerate duplicate messages. Thus data, business, and external-resource boundaries are cleanly stated without promising atomicity across two separate systems.

### 18.1. How to Evaluate the Design

Ask yourself:

1. If the order `UPDATE` affects 0 rows, are `AuditDao`/`OutboxRepository` still called?
2. If the audit `INSERT` fails, does the order status roll back?
3. If DB commit succeeds but the HTTP response is lost, does retrying with the same `requestKey` create a duplicate audit/event?
4. If the dispatcher crashes right after the broker ACK, does a duplicate event release inventory twice?
5. If a customer from another tenant guesses an `orderId`, does the DAO accidentally return data?
6. If the order row lock is contended, does the repository method signal conflict so the application layer handles it properly?

Answers must be grounded in actual SQL, the transaction manager, and real tests—not just class names.

## 19. Self-Check Exercises

### Exercise A — Misplaced Boundaries

A Controller opens a transaction, calls `Repository.saveOrder()`, sends an HTTP payment request, writes `AuditDao`, and renders a PDF inside the same transaction.

**Question:** Where is the problem? How should responsibilities be redistributed?

**Hint:** The Controller is handling orchestration and holding a DB transaction across network calls/rendering. Place the use case in an application service; keep transactions short around atomic DB writes; handle payment via a port and an appropriate state machine/idempotency.

### Exercise B — DAO or Repository?

One interface has `findInvoiceRowsByDateRange` returning `List<InvoiceReportRow>` for a dashboard. Another has `findById(OrderId)` and `save(Order aggregate)`.

**Question:** Which naming best expresses each role?

**Hint:** The first interface leans toward a query DAO/read model; the second is a domain-facing repository. Actual names can vary, but inputs/outputs and ownership determine the abstraction level.

### Exercise C — N+1

An API lists 100 orders and calls `getCustomer()` for each order, generating 101 SQL statements.

**Question:** Should you change the controller, domain, or adapter?

**Hint:** Design a read projection/query adapter that retrieves display data via an appropriate query or batch fetch; avoid forcing the UI to traverse lazy JPA entities outside a transaction.

### Exercise D — Two Use Cases Updating the Same Version

Two requests read `Order` at `version=4`. Both want to change status. One commits first.

**Question:** How do you prevent the second request from blindly overwriting?

**Hint:** Conditional `UPDATE` with `version=4`, incrementing version on success; the second request sees 0 rows and reports conflict/reloads. For JPA, consider `@Version` and watch out for bulk writes.

### Exercise E — DAO Closing a Passed-In `Connection`

An application service opens a transaction and passes `Connection` to two DAOs. The first DAO calls `connection.close()` after `INSERT`.

**Question:** Why shouldn't it close the connection?

**Hint:** The first DAO does not own the `Connection`; the transaction coordinator owns it. The DAO should only close the `PreparedStatement`/`ResultSet` it creates. Closing early can break multi-step transactions.

### Exercise F — Cross-Service Transaction

An `OrderRepository` updates the DB and then calls `emailClient.send()` inside `save()`.

**Question:** If the email sends and the DB rolls back, is the email rolled back?

**Hint:** No. A persistence repository must not disguise an irreversible side effect as part of an ACID transaction. Use application orchestration/outbox and design idempotency if sending the email is mandatory.

### Exercise G — Are Unit Tests Enough?

A team creates `FakeOrderRepository` over a `HashMap`; all use-case tests pass, yet production still hits unique constraint errors and deadlocks.

**Question:** Which testing layer is missing?

**Hint:** Adapter integration tests against a real DB, migrations, and concurrent transaction schedules. Fake repositories do not reproduce SQL constraints, MVCC, locks, or transaction managers.

## 20. Data Boundary Implementation Checklist

- [ ] Distinguished domain policies, application orchestration, and storage operations.
- [ ] DAOs or adapters have clear contracts and do not expose `Connection`/`ResultSet` to controllers.
- [ ] Domain-oriented repositories express use-case or aggregate needs.
- [ ] Additional interfaces/adapters are introduced only when separation brings real benefits.
- [ ] Method contracts express tenant, ownership, status preconditions, and versions when needed.
- [ ] SQL uses parameter binding, bounds result sets, and avoids returning unneeded sensitive data.
- [ ] Transactions wrap all DB changes requiring atomicity on the same transaction manager.
- [ ] Repositories do not silently start separate transactions that break use-case atomicity.
- [ ] `UNIQUE`/`CHECK`/`FK` constraints and invariants are protected under concurrent access.
- [ ] Clear policies exist for conflicts, not-found, retryable errors, and ambiguous commits.
- [ ] Non-DB side effects are coordinated through appropriate ports/outbox/idempotency.
- [ ] Read projections avoid loading oversized aggregates, lazy loading, and N+1 queries.
- [ ] Result limits, pagination, and indexes are verified via execution plans.
- [ ] JDBC resources, persistence contexts, and connections have clear lifecycles.
- [ ] Domain tests, application tests, and database integration tests complement one another.
- [ ] Production metrics track SQL, connection pools, lock waits, retries, and request latency.

**Takeaway:** DAO, Repository, and the data access layer are not completely interchangeable names. A DAO usually stays close to queries and records; a Repository can represent a collection of aggregates/domain objects; a persistence adapter is the implementation connecting to a database or storage source. Good boundaries place **rules in the domain, orchestration and transactions in the application service, and SQL/mapping in the adapter**, while directly accounting for constraints, concurrency, connection failures, and real-DB performance.
