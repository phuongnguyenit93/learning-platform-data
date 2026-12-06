# Spring Data JPA as a Repository Layer Over Hibernate

In Java applications using Spring Boot and relational databases, three names commonly appear together: **Spring Data JPA**, **Jakarta Persistence (JPA)**, and **Hibernate ORM**. They complement each other, yet are not the same technology.

- **Jakarta Persistence** is the specification of standard contracts such as `@Entity`, `EntityManager`, JPQL, the Criteria API, entity states, and relationship mappings.
- **Hibernate ORM** is a widely used JPA implementation. Hibernate manages the persistence context, dirty checking, lazy loading, Dialect-based SQL translation, flushing, locking, and ORM optimizations.
- **Spring Data JPA** adds a **repository layer** on top of JPA: automatic repository interface implementations, CRUD, query derivation from method names, `@Query`, pagination, projections, `Specification`, and Spring transaction integration.

Example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(OrderStatus status);
}
```

Spring Data JPA creates a repository bean to handle calls to `findByStatus`. It does not replace Hibernate: the final query still flows through the JPA provider and JDBC to execute on the database.

**Main idea of this lesson:** Spring Data JPA reduces boilerplate data access code, yet does not eliminate the responsibility to understand **transaction boundaries, entity lifecycle, fetch plans, dirty checking, SQL, concurrency, and schema migrations**.

This self-contained lesson explains everything from architecture to using `JpaRepository`, query derivation, DTOs, pagination, `Specification`, locking, auditing, Hibernate extensions, and performance testing in real applications.

## 1. Architecture from HTTP Request to SQL

```mermaid
flowchart TD
    A["Controller / Job"] --> B["Spring Service + Transaction"]
    B --> C["Repository interface"]
    C --> D["Spring Data JPA proxy"]
    D --> E["Jakarta Persistence EntityManager"]
    E --> F["Hibernate Session/Persistence Context"]
    F --> G["Hibernate HQL/SQL translator + Dialect"]
    G --> H["JDBC DataSource/Driver"]
    H --> I["Relational database"]
```

Suppose a service calls:

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<PurchaseOrder> paidOrders() {
        return repository.findByStatus(OrderStatus.PAID);
    }
}
```

Conceptual sequence:

1. Spring injects the repository proxy into the service.
2. Spring transaction infrastructure begins/joins a transaction per configuration.
3. The proxy selects the query strategy for `findByStatus`.
4. The JPA provider interprets mappings and the query expression.
5. Hibernate generates SQL matching the DBMS/Dialect.
6. JDBC sends the statement and receives a `ResultSet`.
7. Hibernate constructs managed entities or projections.
8. Spring returns the result through the repository/service to the caller.

A short `findBy...` call can still trigger `SELECT`s, joins, secondary lazy SQL, cache lookups, and transaction flushes. Never infer SQL behavior solely from a method name.

## 2. Division of Responsibilities Across Layers

| Need | Primary Component |
|---|---|
| Repository interfaces and auto-implementation | Spring Data JPA |
| Parsing method names like `findByStatus` | Spring Data JPA |
| `Pageable`, `Page`, `Slice` | Spring Data |
| Annotations `@Entity`, `@ManyToOne` | Jakarta Persistence |
| `EntityManager.persist`/`merge` | Jakarta Persistence API, executed by provider |
| Persistence context / identity map | Hibernate / JPA provider |
| Dirty checking and lazy proxies | Hibernate |
| Translating JPQL/HQL/Criteria to SQL | Hibernate |
| SQL dialect and JDBC mapping | Hibernate + JDBC driver |
| Commit/rollback from `@Transactional` | Spring transaction manager and DB resources |
| Versioned schema migrations | Flyway/Liquibase or DBA pipeline |
| Data access permissions | Service/security policies + DBMS constraints/roles |

**The repository is not the sole guardian of data correctness.** Database constraints, service business rules, transaction isolation, and ORM semantics remain essential.

## 3. Configuring with Spring Boot

Illustrative Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'org.postgresql:postgresql'
    implementation 'org.flywaydb:flyway-core'
}
```

With Maven, use the corresponding `spring-boot-starter-data-jpa` dependency. This starter brings Spring Data JPA components and a JPA provider—typically Hibernate—into the Spring Boot-managed dependency graph.

Example `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: from-secret-manager
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
  flyway:
    enabled: true
```

In production, never store real passwords in source code. The string `from-secret-manager` is only a placeholder; inject via environment or a secret manager in practice.

Key takeaways:

- `ddl-auto=validate` checks partial compatibility between entity mappings and schema; it does not create or alter the schema.
- Flyway manages migration history.
- `open-in-view=false` encourages intentional lazy association access in services instead of extending the persistence context through serialization.
- `hibernate.jdbc.batch_size` configures Hibernate JDBC batching; it does not turn every `saveAll` call into a single SQL statement.

### 3.1. Do Not Guess the Hibernate Version from the Starter Name

Spring Boot's BOM/dependency management determines the version. When you need to check, you can log:

```java
System.out.println(org.hibernate.Version.getVersionString());
```

Also inspect resolved dependencies, Spring Data/Jakarta Persistence versions, DBMS/driver versions, and Dialect. When using version-sensitive APIs, read the Javadoc for the exact release series.

## 4. End-to-End Entity Model

Suppose an e-commerce system has `Customer`, `PurchaseOrder`, and `OrderLine`.

```java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

```java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
}
```

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String code, Customer customer, Instant time) {
        this.orderCode = code;
        this.customer = customer;
        this.createdAt = time;
        this.status = OrderStatus.NEW;
        this.totalAmount = BigDecimal.ZERO;
    }

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can be paid"
            );
        }
        this.status = OrderStatus.PAID;
    }

    public void addLine(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        lines.add(new OrderLine(this, sku, quantity));
    }
}
```

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    OrderLine(PurchaseOrder order, String sku, int quantity) {
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }
}
```

These are illustrative snippets. In a Java project, place each public class/enum in its own file and add imports for `jakarta.persistence.*`, `java.time.Instant`, `java.math.BigDecimal`, and `java.util.*`.

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--o{ ORDER_LINE : contains
    CUSTOMER {
        BIGINT id PK
        VARCHAR full_name
        VARCHAR email
    }
    PURCHASE_ORDER {
        BIGINT id PK
        BIGINT customer_id FK
        VARCHAR order_code
        VARCHAR status
        DECIMAL total_amount
    }
    ORDER_LINE {
        BIGINT id PK
        BIGINT order_id FK
        VARCHAR sku
        INT quantity
    }
```

**Mappings determine SQL**, not repositories. If an association is to-many, SQL joins can multiply rows; if mapped `LAZY`, accessing a getter can issue secondary SQL.

## 5. Declaring a Repository Interface

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

The generic `PurchaseOrder` is the entity type; `Long` is the ID type. When Spring Boot bootstraps JPA repositories, Spring Data generates a repository proxy/implementation bean for that interface.

Use via dependency injection:

```java
@Service
public class OrderLookupService {

    private final PurchaseOrderRepository orders;

    public OrderLookupService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public Optional<PurchaseOrder> findById(Long id) {
        return orders.findById(id);
    }
}
```

Never call `new PurchaseOrderRepository()`, as it is an interface. Spring Data wires the repository proxy to the Spring-managed `EntityManager`.

### 5.1. A Repository Is Not a Business Service

A repository answers "how do we save/load entities?" A service typically answers "can this order be paid?", "must inventory and payment be updated in the same transaction?", or "is this user permitted to view this order?"

Keep business workflows in the service/domain layer, avoiding stuffing business decisions into query methods or persistence callbacks.

## 6. Repository Abstractions to Know

| Interface | Purpose |
|---|---|
| `Repository<T, ID>` | Marker for repository methods |
| `CrudRepository<T, ID>` | Basic CRUD |
| `ListCrudRepository<T, ID>` | CRUD returning `List` in supporting series |
| `PagingAndSortingRepository<T, ID>` | Paging/sorting |
| `JpaRepository<T, ID>` | JPA-specific repository operations, including flush and batch delete APIs |
| `JpaSpecificationExecutor<T>` | Dynamic queries via `Specification` when additionally extended |

Exact inheritance relationships vary across some Spring Data versions. For example, some series separate `PagingAndSortingRepository` from `CrudRepository`. Check your actual version's Javadoc when designing custom base repositories.

In common Spring Data JPA apps, `JpaRepository` conveniently covers CRUD, pagination, and JPA operations.

### 6.1. Do Not Expose Unnecessary CRUD

A read-only module can define a smaller base repository, such as:

```java
@NoRepositoryBean
public interface ReadOnlyRepository<T, ID>
        extends Repository<T, ID> {

    Optional<T> findById(ID id);
    boolean existsById(ID id);
}
```

`@NoRepositoryBean` prevents Spring from trying to instantiate a repository bean directly for the generic interface. Restricting repository APIs helps shape boundaries, yet **does not replace database permissions and authorization**.

## 7. CRUD Semantics: `findById`, `existsById`, `deleteById`

```java
Optional<PurchaseOrder> maybe =
    repository.findById(42L);

boolean present =
    repository.existsById(42L);

long count =
    repository.count();

repository.deleteById(42L);
```

Avoid mechanical assumptions:

- `findById` may return an already-managed entity from the first-level cache, so it does not always emit a `SELECT`.
- `existsById` can use an existence/count query; it does not necessarily load the entity like `findById`.
- `deleteById` may follow entity load/remove semantics depending on implementation/version, not necessarily just a single SQL `DELETE`.
- `count` can be expensive on large tables.

Optimization requires inspecting SQL and execution plans, not just reading method names.

### 7.1. `getReferenceById` Differs from `findById`

```java
PurchaseOrder reference =
    repository.getReferenceById(42L);
```

`getReferenceById` normally follows `EntityManager.getReference` semantics. Hibernate may return a lazy proxy/reference instead of loading data immediately, depending on provider and mapping.

If the ID does not exist, an error may surface when the proxy initializes. Never use a reference as proof of existence or to bypass business authorization.

## 8. `save` Can Invoke `persist` or `merge`

A common misconception: "`save` always runs an SQL `INSERT`."

In practice, Spring Data JPA checks whether the entity is **new** or **existing** and then calls `EntityManager.persist` or `EntityManager.merge`:

```java
PurchaseOrder result = repository.save(order);
```

Basic semantics:

- `persist` registers a new entity into the persistence context and schedules an `INSERT`.
- `merge` copies state into a corresponding managed instance and **returns the managed instance**.
- The entity passed into `merge` (often detached) **does not become managed itself** simply because the method returns.

### 8.1. With Detached Entities, Always Use the Return Value

```java
PurchaseOrder managedCopy =
    repository.save(detachedOrder);
```

`managedCopy` may be a different reference from `detachedOrder`. Continuing to mutate `detachedOrder` afterward gives no guarantee Hibernate will dirty-check it. Manage lifecycles explicitly.

### 8.2. What Counts as a New Entity?

Spring Data JPA uses strategies provided by `EntityInformation` depending on version and entity model:

- Checking null vs. non-null identifier.
- Checking non-primitive `@Version` where applicable.
- Calling `Persistable.isNew()` when implemented by the entity.
- Using custom entity information.

For entities with assigned IDs (e.g., externally supplied UUIDs), a non-null ID does not mean the row exists. If choosing between `merge` and `persist` matters for performance/semantics, implement `isNew` properly.

## 9. `save`, `flush`, and `saveAndFlush`

```java
repository.save(order);

repository.flush();

repository.saveAndFlush(other);
```

- `save` puts state into the context per JPA lifecycle; SQL may not be sent immediately.
- `flush` synchronizes pending SQL to the database **within the current transaction**.
- `saveAndFlush` saves and then flushes via the repository implementation.

**Flush is not commit.** The transaction can still roll back after flush. If your goal is use-case atomicity, put a transaction boundary at the service rather than trying to "commit" via `saveAndFlush`.

### 9.1. Why Not Flush After Every Entity?

Calling `saveAndFlush` inside a loop of thousands of items destroys batching opportunities and multiplies round-trips. Hibernate normally flushes when needed or before transaction commit according to the flush mode. Flush explicitly only for specific reasons: early constraint detection, a query needing synchronized state, or memory management in batches.

## 10. Dirty Checking: Calling `save` Is Not Always Necessary

A managed entity modified inside a transaction:

```java
@Service
public class OrderCommandService {

    private final PurchaseOrderRepository orders;

    public OrderCommandService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void markPaid(Long orderId) {
        PurchaseOrder order =
            orders.findById(orderId).orElseThrow();

        order.markPaid();

        // Hibernate tracks the managed entity.
        // Calling orders.save(order) at the end is not required.
    }
}
```

At flush/commit, Hibernate compares state or uses enhanced dirty tracking to detect changes and send `UPDATE`.

Saying "no need to save" only holds while the entity **is managed** and inside a suitable transaction/persistence context. A detached object mutated outside a `Session` does not update the DB automatically.

### 10.1. Dirty Checking Belongs to Hibernate/JPA, Not Spring Data

Repository methods locate the entity; Hibernate is responsible for detecting changes. If you switch providers or use native SQL, behavior differs.

## 11. Transaction Boundaries at the Service Layer

A use case may involve multiple repositories:

```java
@Service
public class CheckoutService {

    private final PurchaseOrderRepository orders;
    private final InventoryReservationService inventory;

    public CheckoutService(
            PurchaseOrderRepository orders,
            InventoryReservationService inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void checkout(Long orderId) {
        PurchaseOrder order = orders.findById(orderId)
            .orElseThrow();

        inventory.reserve(order);
        order.markPaid();
    }
}
```

`InventoryReservationService` is an application business component. If it operates solely on the same database/transaction manager, changes commit/roll back together. If it calls external services, DB rollback **does not** undo side effects such as payments or emails; outbox/idempotency or distributed protocols are needed.

### 11.1. Repository Default Transactions Do Not Replace Business Transactions

Inherited CRUD methods normally carry transaction metadata supplied by Spring Data JPA. However, custom declared query methods do not always share the same transaction semantics. When a use case coordinates multiple operations or accesses lazy fields, put an explicit `@Transactional` on the service.

### 11.2. `readOnly = true` Is Not Absolute Read-Only Enforcement

`@Transactional(readOnly = true)` is a hint to Spring/the provider and can affect Hibernate flush behavior. It is not a mechanism blocking all database DML across all configurations. Never use it instead of read-only database roles or authorization.

## 12. Spring Proxies and Self-Invocation

Wrong expectation:

```java
@Service
public class BatchService {

    public void runAll() {
        for (...) {
            writeChunk(); // internal call inside the same bean
        }
    }

    @Transactional
    public void writeChunk() {
        // ...
    }
}
```

In typical proxy-based Spring transactions, calling `this.writeChunk()` bypasses the proxy, so the annotation does not create a new transaction boundary as expected.

Solutions:

- Extract the chunk writer into a separate Spring bean.
- Use `TransactionTemplate`.
- Place the transaction on the entry-point method invoked through the proxy.
- Understand propagation, especially if the runner already has an enclosing outer transaction.

Do not assume `@Transactional` activates on any method invoked internally.

## 13. Query Derivation: Querying from Method Names

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(OrderStatus status);

    Optional<PurchaseOrder> findByOrderCode(String orderCode);

    List<PurchaseOrder> findByStatusAndCreatedAtAfter(
        OrderStatus status,
        Instant after
    );

    long countByStatus(OrderStatus status);

    boolean existsByOrderCode(String orderCode);
}
```

Spring Data parses `findBy`, `And`, `After`, `countBy`, and `existsBy` against **Java persistent attribute names**, not SQL column names.

`findByCreatedAtAfter` works for `createdAt`; `findByCreated_atAfter` is not the standard way to address column `created_at`.

### 13.1. Query Derivation Is Powerful Yet Ignores Business Rules

A `findByStatus` method does not automatically:

- Add tenant/authorization guards.
- Limit result size.
- Fetch associations needed by the UI.
- Prevent N+1 during JSON serialization.
- Add pagination tie-breakers.
- Normalize inputs per policy.
- Guarantee effective index usage.

For complex criteria, `@Query` or `Specification` is easier to review than an overly long method name.

## 14. `@Query` with JPQL/HQL

```java
@Query("""
    select o
    from PurchaseOrder o
    where o.status = :status
      and o.totalAmount >= :minimum
    order by o.createdAt desc, o.id desc
    """)
List<PurchaseOrder> findLargeOrders(
    @Param("status") OrderStatus status,
    @Param("minimum") BigDecimal minimum
);
```

`PurchaseOrder` and `totalAmount` are Java entity/attribute names; they need not match SQL `purchase_order` and `total_amount`.

Named parameters separate query structure from user data:

```java
@Query("select o from PurchaseOrder o where o.orderCode = :code")
Optional<PurchaseOrder> lookup(
    @Param("code") String code
);
```

Never concatenate request inputs into query strings:

```java
String query = "from PurchaseOrder o where o.orderCode = '" +
    userInput + "'";
```

String concatenation invites injection and escaping bugs. For dynamic sort fields, bind parameters cannot replace identifiers; use an allowlist of valid fields.

### 14.1. Query Validation

Many repository queries are parsed/validated at bootstrap; exact timing depends on bootstrap mode, framework version, and lazy initialization. Integration tests executing queries against the target DBMS remain essential, especially for HQL extensions.

## 15. Native SQL in Repositories

```java
@Query(
    value = """
        SELECT o.*
        FROM purchase_order o
        WHERE o.status = :status
        ORDER BY o.created_at DESC, o.id DESC
        """,
    nativeQuery = true
)
List<PurchaseOrder> nativeOrders(
    @Param("status") String status
);
```

Native SQL uses actual table/column names. Note:

- Syntax/function support depends on the DBMS.
- Result mapping requires matching columns/types to construct entities.
- Native query counts and pagination have limitations depending on Spring Data version/query parser.
- Bulk native DML can leave the managed context stale.
- SQL injection can still arise if dynamic SQL structure is not allowlisted.

Prefer JPQL/HQL for portable queries; use native SQL when vendor-specific SQL advantages are clear and covered by integration tests.

## 16. Pagination with `Pageable`, `Page`, and `Slice`

```java
Page<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
```

Caller:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<PurchaseOrder> result =
    repository.findByStatus(OrderStatus.PAID, pageable);
```

- `Page` holds page content plus total row/page metadata when the framework can determine totals.
- `Slice` indicates whether a next page exists without necessarily counting total records.
- `List` with `Pageable` returns a bounded list without total metadata.

`Slice` example:

```java
Slice<PurchaseOrder> findSliceByStatus(
    OrderStatus status,
    Pageable pageable
);
```

For a "Load more" feed UI, `Slice` can avoid expensive count queries. When total page counts are needed for navigation, use `Page` or a separate total query.

### 16.1. Do Not Accept Arbitrary Sort/Page Values from Clients

Cap `size`, validate `page >= 0`, allowlist sort keys, and add a unique ID tie-breaker for deterministic ordering. Passing `Sort.by(userInput)` unvalidated can break queries or expose unintended attribute sorting.

## 17. Data Query and Count Query Must Share Semantics

For complex paginated `@Query` methods, define an explicit count query:

```java
@Query(
    value = """
        select o
        from PurchaseOrder o
        join o.customer c
        where lower(c.fullName) like :pattern
        """,
    countQuery = """
        select count(o)
        from PurchaseOrder o
        join o.customer c
        where lower(c.fullName) like :pattern
        """
)
Page<PurchaseOrder> searchCustomer(
    @Param("pattern") String pattern,
    Pageable pageable
);
```

The count query needs identical filtering semantics without unnecessary graph fetches or sorting.

If the data query joins to-many `lines`:

```hql
select o
from PurchaseOrder o
join o.lines l
where l.sku = :sku
```

an order with multiple matching lines produces duplicate SQL rows. Counting **orders** usually requires `count(distinct o.id)` or `exists`:

```hql
select count(o)
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.sku = :sku
)
```

Do not use the joined row count as `totalElements` when the API contract counts root orders.

### 17.1. Data and Count Can Observe Different Snapshots

Under certain isolation levels, inserts/deletes occurring between the data query and count query can cause totals not to match the returned list strictly. That is a transaction isolation phenomenon, not a bug specific to `Pageable`.

## 18. DTO Projection with Constructor Expressions

A read endpoint needs only ID, order code, total, and customer name. Use a DTO:

```java
package com.example.api;

public record OrderRow(
    Long id,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}
```

Repository:

```java
@Query(
    value = """
        select new com.example.api.OrderRow(
            o.id, o.orderCode, o.totalAmount, c.fullName
        )
        from PurchaseOrder o
        join o.customer c
        where o.status = :status
        """,
    countQuery = """
        select count(o)
        from PurchaseOrder o
        where o.status = :status
        """
)
Page<OrderRow> findOrderRows(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

With `new com.example.api.OrderRow(...)`, Hibernate constructs DTOs straight from query results without creating managed `PurchaseOrder` objects and reading associations just to render JSON.

DTOs are **not managed by the persistence context**, and do not dirty-check or lazy-load like entities.

### 18.1. Interface Projections

```java
public interface OrderSummaryView {
    Long getId();
    String getOrderCode();
    BigDecimal getTotalAmount();
}
```

Repository:

```java
List<OrderSummaryView> findAllProjectedByStatus(
    OrderStatus status
);
```

Spring Data can build projection proxies from query results. With nested projections or association properties, queries can still generate joins or load more than expected. Inspect SQL rather than assuming "projections only ever read interface columns."

### 18.2. Dynamic Projections

In supporting versions:

```java
<T> List<T> findByStatus(
    OrderStatus status,
    Class<T> projectionType
);
```

This lets callers pick the result type, though it can complicate repository contracts. Expose only projection types that are tested and genuinely needed.

## 19. N+1 Still Happens When Using Spring Data

Example:

```java
List<PurchaseOrder> orders =
    repository.findByStatus(OrderStatus.PAID);

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getFullName());
}
```

If lazy `customer` is uninitialized, Hibernate can send extra `SELECT`s per customer. Exact query counts depend on first-level cache, distinct customers, batching, and second-level cache.

Spring Data repositories do not eliminate N+1 automatically. Solutions:

- DTO projections selecting exact needed fields.
- `@EntityGraph` for specific queries.
- `JOIN FETCH` in HQL when appropriate.
- Hibernate batch fetching when access patterns fit.
- Multi-phase queries when large collections must be loaded.

## 20. `@EntityGraph` for Use-Case Fetch Plans

```java
@EntityGraph(attributePaths = "customer")
List<PurchaseOrder> findTop20ByStatusOrderByCreatedAtDesc(
    OrderStatus status
);
```

`EntityGraph` instructs the provider to load the `customer` association in this method's fetch plan. It does not strictly guarantee a single SQL `JOIN`, yet generally avoids N+1 when calling customer getters sequentially.

### 20.1. Why Not Set EAGER on Every Association?

`EAGER` binds broad fetching onto the entity mapping, forcing unrelated use cases to load unnecessary data. `LAZY` paired with explicit fetch plans/DTOs gives services better control.

### 20.2. Collection Fetch + Pagination Requires Care

A query paging orders while fetch-joining `lines` runs into trouble because each order spans multiple SQL rows. Depending on Hibernate version/Dialect, Hibernate may paginate in memory or warn/fail, so never assume root pagination stays accurate and fast.

Common strategy:

1. Query page order IDs with stable sorting.
2. Fetch lines for that group of IDs.
3. Reorder orders to match the page ID order.
4. If lines are huge, paginate children separately.

Never use a post-SQL list deduplicator to patch a broken root page, because truncated child rows cannot be recovered.

## 21. `JpaSpecificationExecutor` for Dynamic Filters

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
```

Filter record:

```java
public record OrderFilter(
    OrderStatus status,
    BigDecimal minTotal,
    Instant fromInclusive,
    Instant toExclusive
) {}
```

Building a `Specification`:

```java
public final class OrderSpecifications {

    private OrderSpecifications() {}

    public static Specification<PurchaseOrder> from(
            OrderFilter filter) {

        return (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (filter.status() != null) {
                predicates.add(cb.equal(
                    root.get("status"), filter.status()
                ));
            }

            if (filter.minTotal() != null) {
                predicates.add(cb.greaterThanOrEqualTo(
                    root.<BigDecimal>get("totalAmount"),
                    filter.minTotal()
                ));
            }

            if (filter.fromInclusive() != null) {
                predicates.add(cb.greaterThanOrEqualTo(
                    root.<Instant>get("createdAt"),
                    filter.fromInclusive()
                ));
            }

            if (filter.toExclusive() != null) {
                predicates.add(cb.lessThan(
                    root.<Instant>get("createdAt"),
                    filter.toExclusive()
                ));
            }

            return cb.and(predicates.toArray(Predicate[]::new));
        };
    }
}
```

Caller:

```java
Specification<PurchaseOrder> spec =
    OrderSpecifications.from(filter);

Page<PurchaseOrder> page =
    repository.findAll(spec, pageable);
```

Required imports: `org.springframework.data.jpa.domain.Specification`, `jakarta.persistence.criteria.Predicate`, `java.util.ArrayList`/`List`, and entity types.

### 21.1. Predicates Are Built Against Each Query's Root

`Specification` reuses a **predicate factory function**; every `toPredicate(root, query, cb)` invocation builds fresh `Predicate`s for the current query root. Never cache `Predicate`/`Path` nodes from a data query and attach them to a count query, as aliases/table groups will mismatch.

### 21.2. Do Not Put Fetches or Ordering Unconditionally Inside Specifications

An anti-pattern:

```java
Specification<PurchaseOrder> bad = (root, query, cb) -> {
    root.fetch("lines", JoinType.LEFT);
    query.orderBy(cb.desc(root.get("createdAt")));
    return cb.conjunction();
};
```

When Spring Data reuses the `Specification` to build a count query, collection fetching can fail because the owner is absent from `SELECT`, or counts get multiplied by joined rows. Separate filtering, sorting, selection, and fetch plans.

### 21.3. API Differences Across Versions

Method composition, nullable `Specification`s, fluent queries, and count-specific APIs differ across Spring Data versions. Never apply helpers from a newer Spring Data version to an older series without checking Javadoc.

## 22. Query by Example (QBE) for Simple Matching

Spring Data offers `Example`/`ExampleMatcher`:

```java
Example<Customer> example =
    Example.of(customerProbe);

List<Customer> matches =
    customerRepository.findAll(example);
```

`customerProbe` is an application-created sample entity holding desired match values. With primitive properties on entities, watch out for default `false`/`0` values accidentally becoming criteria.

QBE works well for simple property equality matching. It is unsuitable for:

- Range queries (`createdAt >= from AND createdAt < to`).
- Numeric comparisons.
- Complex `OR` groups.
- Correlated subqueries.
- Aggregates/grouping.
- Specialized fetch plans.

In those cases, `Specification`/Criteria or HQL is clearer.

## 23. `@Modifying` for Bulk UPDATE/DELETE

Example updating old order statuses:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    update PurchaseOrder o
    set o.status = :next
    where o.status = :current
      and o.createdAt < :cutoff
    """)
int changeStatuses(
    @Param("current") OrderStatus current,
    @Param("next") OrderStatus next,
    @Param("cutoff") Instant cutoff
);
```

Service needs a write transaction:

```java
@Transactional
public int cancelExpiredNewOrders(Instant cutoff) {
    return repository.changeStatuses(
        OrderStatus.NEW,
        OrderStatus.CANCELLED,
        cutoff
    );
}
```

**Bulk DML lacks per-managed-entity update semantics:**

- Bypasses per-entity setters/domain methods.
- Does not invoke per-entity lifecycle callbacks like managed updates.
- Previously loaded managed objects can become stale.
- Does not automatically increment optimistic `@Version` like normal entity updates unless designed explicitly.
- `cascade`/`orphanRemoval` do not run like a sequence of `entityManager.remove` calls.

`flushAutomatically` and `clearAutomatically` control flushing/clearing the persistence context; they do not open a new transaction. `clear` detaches entities, so make sure no pending changes are lost and understand how code holding references will behave.

## 24. `saveAll` Is Not a Single Bulk SQL INSERT

```java
repository.saveAll(orderBatch);
```

`saveAll` is a convenience method for saving multiple entities, yet usually applies `save` logic element by element without guaranteeing "one SQL `INSERT` containing all rows."

SQL batching depends on:

- `hibernate.jdbc.batch_size`.
- ID generation strategy; `IDENTITY` can inhibit insert batching.
- Transaction boundaries.
- Statement ordering and SQL shape.
- Driver/DBMS.
- Flush behavior.
- Cascades/associations.

### 24.1. Large Imports Should Split Transactions

For hundreds of thousands of records, avoid one transaction holding huge numbers of managed entities. A strategy:

1. Read source via keyset cursor.
2. Write at most N items per transaction.
3. Flush/clear at appropriate intervals.
4. Commit the chunk together with a checkpoint.
5. Retry in a new transaction on error.
6. Measure SQL batches, memory, and lock contention.

JDBC batch size 50 and chunk transaction 500 are independent layers. `saveAll` does not automatically make a job resumable or idempotent.

## 25. `deleteAllInBatch` and Regular Entity Deletion

Some `JpaRepository` APIs offer `deleteAllInBatch`/`deleteAllByIdInBatch`. Bulk deletes typically run DML directly, differing from `delete(entity)` through the JPA lifecycle.

Keep in mind:

- Does not run per-entity JPA callbacks/cascades like normal `remove`.
- Database foreign keys still apply.
- The persistence context may still hold entities deleted in the database.
- Soft-delete/auditing hooks may be bypassed.
- Version-based concurrency requires separate checks.

Use only when you understand affected data and transaction boundaries. Having "InBatch" in the name does not guarantee domain invariants stay intact.

## 26. Optimistic Locking with `@Version`

An entity with:

```java
@Version
private long version;
```

Two transactions both read `version=4`:

```text
Tx A -> reads version=4
Tx B -> reads version=4
A modifies and commits -> version=5
B modifies and commits -> UPDATE WHERE version=4 matches nothing
```

Hibernate detects the stale update and throws an optimistic locking exception per provider mechanics; Spring can translate it into the matching `DataAccessException`.

Handling strategy depends on business rules:

- User form: report conflict and ask to reload.
- Idempotent background job: bounded retry in a fresh transaction.
- Accounts/inventory: may also need locks/constraints to guard broader invariants.

Never retry every optimistic locking conflict infinitely.

## 27. Pessimistic Locking with `@Lock`

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findLocked(
    @Param("id") Long id
);
```

Service:

```java
@Transactional
public void updateUnderLock(Long id) {
    PurchaseOrder order =
        repository.findLocked(id).orElseThrow();

    // Update quickly and commit.
}
```

Locks are managed by the database according to transaction, isolation, and DBMS/Dialect. If a method acquires a lock and its transaction ends before the update, the lock is no longer held for subsequent steps.

Pessimistic locking increases contention/deadlock risk; use intentionally. `NOWAIT`, `SKIP LOCKED`, and timeout hints are not strictly portable.

## 28. Spring Data JPA Auditing

Spring Data JPA provides auditing annotations:

```java
@Entity
@EntityListeners(AuditingEntityListener.class)
public class AuditSample {

    @Id
    private Long id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;
}
```

Configuration:

```java
@Configuration
@EnableJpaAuditing
public class JpaAuditConfiguration {
}
```

Annotations such as `@CreatedDate` and `@LastModifiedDate` come from Spring Data; `AuditingEntityListener` comes from Spring Data JPA. `@CreatedBy`/`@LastModifiedBy` typically require an `AuditorAware`.

**Limitation:** Bulk DML and native SQL outside entity lifecycles can bypass auditing callbacks. Auditing fields do not replace immutable audit histories, event logs, or triggers when business rules demand complete provenance.

## 29. Lazy Loading, OSIV, and JSON Serialization

Controller returning entities directly:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

Serializers may invoke `getCustomer`, `getLines`, or other getters. When the `Session` has closed, `LazyInitializationException` can occur. When Open Session in View is enabled, the serializer may issue extra SQL outside the service's explicit control.

Return DTOs instead:

```java
public record OrderDetail(
    Long id,
    String code,
    BigDecimal total,
    String customerName
) {}
```

Service:

```java
@Transactional(readOnly = true)
public OrderDetail getDetail(Long id) {
    PurchaseOrder order =
        repository.findWithCustomerById(id).orElseThrow();

    return new OrderDetail(
        order.getId(),
        order.getOrderCode(),
        order.getTotalAmount(),
        order.getCustomer().getFullName()
    );
}
```

Repository:

```java
@EntityGraph(attributePaths = "customer")
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findWithCustomerById(
    @Param("id") Long id
);
```

The use case determines the fetch plan inside the transaction; DTOs carry no lazy proxies into the JSON layer.

## 30. Spring Exception Translation

Spring Data repositories can translate many persistence exceptions into the `DataAccessException` hierarchy:

- Data integrity/constraint violations.
- Optimistic locking failures.
- Lock acquisition/timeouts.
- Connection/resource failures.
- Query/mapping exceptions.
- Transaction rollback errors.

Avoid:

```java
try {
    return repository.findById(id);
} catch (Exception ex) {
    return Optional.empty();
}
```

This turns a database outage into "entity not found," hiding operational failures and wrongly returning HTTP 404.

`Optional.empty()` from `findById` represents absence. Connection failures must be handled as failures. After a JPA `PersistenceException` during flush/transaction, usually roll back and open a fresh transaction rather than reusing the broken `Session`.

## 31. Custom Repository Fragments for Complex Queries

Custom interface:

```java
public interface OrderAnalytics {
    List<OrderStats> salesByCustomer(Instant from, Instant to);
}
```

Main repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                OrderAnalytics {
}
```

Illustrative fragment implementation:

```java
@Repository
public class OrderAnalyticsImpl implements OrderAnalytics {

    @PersistenceContext
    private EntityManager em;

    @Override
    public List<OrderStats> salesByCustomer(
            Instant from,
            Instant to) {

        return em.createQuery(
            """
            select new com.example.api.OrderStats(
                c.id, count(o), sum(o.totalAmount)
            )
            from PurchaseOrder o
            join o.customer c
            where o.createdAt >= :from
              and o.createdAt < :to
            group by c.id
            """,
            OrderStats.class
        )
        .setParameter("from", from)
        .setParameter("to", to)
        .getResultList();
    }
}
```

DTO:

```java
package com.example.api;

public record OrderStats(
    Long customerId,
    Long orderCount,
    BigDecimal revenue
) {}
```

This assumes matching package/class organization and complete imports. `@Repository` on the fragment implementation supports exception translation/DI; fragment naming conventions must match your Spring Data version.

### 31.1. Why Not Write Every Repository Manually?

You retain built-in CRUD/query derivation for 90% of use cases while adding custom implementations for reports or queries needing fine-grained control. They complement each other rather than being mutually exclusive.

## 32. Hibernate-Specific Extensions via `EntityManager.unwrap`

When Hibernate-specific APIs are needed:

```java
Session session =
    entityManager.unwrap(Session.class);
```

This helps when you need Hibernate query transformers, filters, statistics, or features absent from standard JPA.

However:

- Code becomes tied to the Hibernate version.
- Not every JPA provider supports `Session`.
- Never open a separate `Session` outside the transaction merely to use an extension API.
- Native SQL/vendor features must be tested against the target DBMS.

Pragmatic mindset: stick to repository/JPA APIs when sufficient, and drop to Hibernate only for tangible benefits with explicit awareness of lock-in.

## 33. Repositories and Caching Layers

Within one transaction:

```java
PurchaseOrder first =
    repository.findById(10L).orElseThrow();

PurchaseOrder second =
    repository.findById(10L).orElseThrow();
```

If within the same persistence context without `detach`/`clear`, Hibernate usually returns the same managed instance from the **first-level identity map**.

Other caches to distinguish:

| Cache | Scope |
|---|---|
| Hibernate first-level cache | One `Session`/persistence context |
| Hibernate second-level cache | Entity/collection states shared across `Session`s when enabled |
| Hibernate query cache | Query result metadata per provider config |
| Spring Cache `@Cacheable` | Method results / application cache |
| DB buffer cache | Database pages/blocks |

Spring Data JPA does not automatically turn every repository query into a cross-transaction cache. When placing `@Cacheable` on tenant/user-scoped methods, cache keys must include the security context to avoid data leaks.

## 34. Security and Multi-Tenancy

Repository method:

```java
Optional<PurchaseOrder> findById(Long id);
```

does not verify whether the caller is permitted to read the order. If the entity has `tenantId`:

```java
Optional<PurchaseOrder> findByIdAndTenantId(
    Long id,
    Long tenantId
);
```

Yet `tenantId` must come from an authenticated server-side context. Never accept an arbitrary `tenantId` from the request and call it secure.

Beyond `findById`, also guard:

- Pagination/search/count/exists.
- Custom HQL/SQL.
- Exports/reports.
- Bulk `UPDATE`/`DELETE`.
- Association traversal.
- Background jobs/admin APIs.

Database row-level security or schema-per-tenant can be added when required. Repository naming patterns are one piece, not a complete authorization framework.

## 35. Soft Deletes and Provider-Specific Behavior

Suppose an entity has:

```java
@Column(nullable = false)
private boolean deleted;
```

A derived query:

```java
List<PurchaseOrder> findByDeletedFalse();
```

filters out soft-deleted rows, yet other repository methods might forget `deleted=false`.

Design options:

- Shared predicate/`Specification` guards.
- Domain-specific repository APIs.
- Provider-specific soft-delete/filters if supported by the Hibernate version.
- Database views/row-level policies.

Bulk `DELETE`, native queries, counts, and association fetches must all be tested against the soft-delete policy. Never pull an annotation from a newer Hibernate series without verifying runtime support.

## 36. Schema Migrations Remain a Separate Responsibility

Spring Data JPA does not track database upgrade history. In production, typically use:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
```

Workflow:

```mermaid
flowchart LR
    A["Versioned migration scripts"] --> B["Flyway/Liquibase"]
    B --> C["Database schema"]
    D["Entity mappings"] --> E["Hibernate validate"]
    C --> E
    E --> F["Repository queries + service"]
```

Never use Hibernate `update` instead of versioned migrations for column renames, backfills, constraint tightening, or rolling deployments. Hibernate cannot infer data migration intent across releases.

## 37. Unit Tests and JPA Slice Tests

Spring Boot supports `@DataJpaTest` in corresponding series:

```java
@DataJpaTest
class PurchaseOrderRepositoryTest {

    @Autowired
    PurchaseOrderRepository repository;

    @Test
    void queryByOrderCodeReturnsExpectedOrder() {
        // Insert fixtures and assert repository behavior.
    }
}
```

`@DataJpaTest` bootstraps the JPA slice and runs each test inside a transaction that rolls back on completion. Verify datasource replacement, SQL initialization, and migration settings for your Spring Boot version.

### 37.1. Why Testing on H2 Is Not Enough

H2 can differ from PostgreSQL/MySQL/Oracle in:

- Native SQL syntax.
- Enum/UUID/timezone mappings.
- Unique/null semantics.
- Locking/pagination.
- Schema migrations.
- Query execution plans.

Use Testcontainers or an integration DB matching production for critical features.

### 37.2. Test Fixtures with Realistic Cardinality

Seed:

- Customers with 0, 1, and many orders.
- Orders with 0, 1, and many lines.
- Multiple orders with identical timestamps.
- Different statuses.
- Distinct tenant IDs.
- Concurrent updates for `@Version`.
- Enough rows to expose N+1 and join multiplication.

Do not merely assert that a method returns a non-null list.

## 38. Test Transactions Can Hide Bugs

Many Spring tests run inside a transaction that rolls back at the end. While useful for isolation, this can hide:

- Exceptions raised only at commit.
- Lazy initialization failures after context close.
- Real service rollback behavior.
- Self-invocation bypassing transaction proxies.
- Stale state after bulk updates.

When real database state must be verified, intentionally `flush`/`clear` and query inside a fresh transaction.

```java
entityManager.flush();
entityManager.clear();
```

Do not treat querying the same persistence context and seeing the new value as proof that SQL committed.

## 39. SQL Logging, Hibernate Statistics, and Performance Measurement

In test/dev:

```properties
spring.jpa.show-sql=true
spring.jpa.properties.hibernate.format_sql=true
spring.jpa.properties.hibernate.generate_statistics=true
```

You can also use SQL loggers, JDBC proxies, and tracing/APM depending on version.

Metrics to inspect:

- Statements per request.
- Rows returned/scanned.
- Count query latency.
- Association lazy loads.
- JDBC batches during `saveAll`.
- Entity/collection fetch counts.
- Heap and transaction duration.
- Lock waits/deadlocks.
- DB execution plans and indexes.
- p50/p95 latency.

Never log sensitive bind values in production merely to tune queries. Apply masking/retention and restrict log access.

## 40. Common Anti-Patterns Table

| Mistake | Consequence | Improvement |
|---|---|---|
| Calling `save` after every setter on managed entity | Misunderstands dirty checking | Service transaction + managed state |
| Using `saveAndFlush` in large loops | Extra round-trips, breaks batching | Flush in chunks |
| Treating `saveAll` as a single `INSERT` | Actual SQL defies expectations | Check batch config and ID strategy |
| Controller returning entities directly | Lazy exceptions/N+1/graph leaks | DTOs and fetch plans |
| Marking all relations `EAGER` | Overfetching | `LAZY` + `EntityGraph`/projections |
| Fetching to-many collections with `Pageable` | Broken/slow pagination | Page IDs first, load children separately |
| Counting after to-many join without distinct | Wrong `totalElements` | `countDistinct` or `exists` |
| Reusing old `Predicate` in `Specification` | Wrong root/alias/table group | Build fresh predicates per query |
| `@Modifying` then reading old managed entity | Stale state | Flush/clear/refresh per policy |
| Using `readOnly` instead of authorization | Unauthorized reads/writes may still run | DB roles + service guards |
| Swallowing all DB exceptions | Turns DB outages into not-found | Classify errors, roll back |
| Concatenating requests into JPQL/SQL | Injection/escaping bugs | Bind parameters + allowlists |
| `ddl-auto=update` in production | Drift and uncontrolled migrations | Versioned migrations |
| Testing only on H2 | Production dialect differences | Testcontainers/real DB |
| Overly long derived method names | Hard to review and extend | `@Query`/`Specification`/custom fragments |

## 41. Practice Exercise A — Converting a Manual DAO to a Repository

Given DAO:

```java
@Repository
class CustomerDao {
    @PersistenceContext
    EntityManager em;

    Optional<Customer> find(Long id) {
        return Optional.ofNullable(
            em.find(Customer.class, id)
        );
    }
}
```

**Requirements:**

1. Create `CustomerRepository extends JpaRepository<Customer, Long>`.
2. Replace `find` with `findById`.
3. Add `Optional<Customer> findByEmail(String email)`.
4. Create a service with `@Transactional(readOnly=true)`.
5. Explain who executes the SQL and manages the persistence context.

**Hint:** Spring Data generates the proxy; Hibernate handles mappings and SQL. Repositories streamline DAOs without replacing the transaction/domain layers.

## 42. Practice Exercise B — Dirty Checking and `save`

```java
@Transactional
public void pay(Long id) {
    PurchaseOrder order =
        repository.findById(id).orElseThrow();
    order.markPaid();
}
```

**Questions:**

1. Why is `repository.save(order)` not mandatory?
2. When does SQL `UPDATE` execute?
3. Does `flush` mean commit?
4. If the object is detached, do setter changes save automatically?
5. How does `@Version` help when two requests update concurrently?

**Hint:** Managed entities are dirty-checked by Hibernate. Flush sends SQL, yet the transaction can still roll back. Detached objects require appropriate JPA operations or loading a managed instance before modifying.

## 43. Practice Exercise C — N+1 and Projections

An endpoint returns 100 orders, and code loops over `order.getCustomer().getFullName()`.

**Requirements:**

1. Enable SQL logging and measure statements.
2. Write a DTO containing only `orderId`, `code`, `total`, and `customerName`.
3. Use a `@Query` constructor projection.
4. Try `@EntityGraph(attributePaths="customer")` to compare.
5. Explain why query counts depend on caching and the number of distinct customers.

**Hint:** Never guess that query counts are always 101; build diverse fixtures and measure. DTOs decouple API contracts from entity graphs.

## 44. Practice Exercise D — Paging Orders by SKU

Find orders having at least one line with SKU `A-001` and return `Page<OrderRow>`.

**Questions:**

1. Why can a to-many join multiply rows?
2. Does `count(o)` count unique orders accurately?
3. When should `exists` vs. `distinct` be used?
4. Why avoid fetching all lines in the page query?
5. What sort tie-breaker is needed?

**Hint:** Count unique roots and select DTOs per use case. Watch SQL limits when joining lines. Sort by `createdAt DESC, id DESC` for deterministic ordering.

## 45. Practice Exercise E — Bulk UPDATE and Auditing

Suppose expired `NEW` orders must be cancelled using `@Modifying`.

**Questions:**

1. Does bulk DML invoke `markPaid` or entity callbacks?
2. Do already-loaded managed entities update their status automatically?
3. How does `clearAutomatically` affect pending changes?
4. Does `@Version` auto-increment like managed entity updates?
5. Why are a transaction and tenant scoping still necessary?

**Hint:** Bulk SQL goes straight to the database per the query, potentially leaving the persistence context stale; versioning/callbacks/domain invariants must be designed explicitly.

## 46. Practice Exercise F — Choosing Query Tools

| Use Case | Suitable Choice |
|---|---|
| Find customer by email | Derived query |
| Revenue report by customer | `@Query` or custom fragment |
| Search with 12 optional filters | `Specification` |
| Feed without total count | `Slice` |
| Export millions of rows | Streaming/chunking, never `findAll` into a `List` |
| Bulk import | Batched transactions and Hibernate/JDBC tuning |
| Update entity with invariants | Service transaction + managed state |
| Vendor-specific window function | Native/custom query with integration test |

Justify choices by **code clarity, correctness, and actual SQL**, not merely repository interface brevity.

## 47. Production Implementation Checklist

- [ ] Identified Spring Boot, Spring Data JPA, Hibernate, and DBMS versions.
- [ ] Understand Spring Data proxy sits over the JPA provider.
- [ ] Entity IDs, associations, and `@Version` clearly mapped.
- [ ] Services define proper transaction boundaries.
- [ ] Distinguished managed/detached and `persist`/`merge` in `save`.
- [ ] Do not confuse `flush` with commit.
- [ ] Derived queries stay readable; complex queries use appropriate tools.
- [ ] Parameters bound and sort/filter fields allowlisted.
- [ ] Pagination enforces size limits, tie-breakers, and accurate counts.
- [ ] Checked for N+1 using SQL/statistics.
- [ ] DTOs/projections/fetch plans chosen per use case.
- [ ] Avoided arbitrary pagination over to-many fetch joins.
- [ ] Bulk DML has clear flush/clear/version/audit policies.
- [ ] Measured `saveAll`/JDBC batching on real runtime.
- [ ] Authorization/tenant guards applied to every query.
- [ ] Migrations manage schemas; auto-update disabled in production.
- [ ] Tests run against target DBMS with diverse fixtures.
- [ ] Concurrency and rollback tests in place.
- [ ] Hibernate-specific extensions used intentionally with version dependencies documented.

## 48. Summary

**Spring Data JPA is a convenient repository layer over Jakarta Persistence and Hibernate**, not a new ORM replacing Hibernate.

Core principles:

1. Spring Data JPA implements repository interfaces, query derivation, projections, pagination, and `Specification`.
2. Hibernate manages the persistence context, lazy loading, dirty checking, flushing, SQL translation, caching, and locking.
3. `JpaRepository.save` can invoke `persist` or `merge`, so you must understand new/managed/detached states.
4. Managed entities can be `UPDATE`d on transaction commit without calling `save` again.
5. `@Transactional` should express use-case boundaries; avoid self-invocation and unintended outer transactions.
6. `Page`, `Slice`, and count queries carry distinct costs/semantics; to-many joins can duplicate roots.
7. DTO projections, `EntityGraph`, and per-use-case fetch plans avoid loading unneeded entity graphs.
8. `Specification` reuses filter factories, not scope-bound Criteria nodes.
9. Bulk `@Modifying`/`deleteAllInBatch` and `saveAll` do not automatically preserve all entity lifecycle/transaction/batching semantics.
10. Optimistic/pessimistic locking, auditing, security, and tenant scoping must be designed explicitly.
11. Migrations, integration tests, SQL logging, and execution plans remain necessary even when all data access looks like repository interfaces.
12. Pick **just enough** abstraction: use Spring Data for repetitive work, drop down to JPA/Hibernate/custom SQL when concretely needed and verified.

Once these boundaries are clear, Spring Data JPA keeps data access code concise and maintainable without obscuring the truth that **database transactions, entity lifecycles, and SQL ultimately govern correctness and performance**.
