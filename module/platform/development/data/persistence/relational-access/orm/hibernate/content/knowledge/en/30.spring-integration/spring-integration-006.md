# readOnly Is an Optimization Hint and Requires Verifying Actual Impact

In Spring applications using Hibernate, `@Transactional(readOnly = true)` appears very frequently on query methods. The name can easily mislead developers into assuming **every write operation inside that method will always be rejected**. That assumption is not true as a universal guarantee.

**Core idea:** In Spring, `readOnly` is primarily a **signal of transaction intent**. The Spring transaction manager and underlying components *may* use that signal to optimize flushing/dirty checking, propagate the flag down to the JDBC connection, or enforce a read-only transaction at the database if configured and supported. Actual impact, write-prevention capability, and cost depend on the specific **Spring + Hibernate + JDBC driver + DBMS** version stack, transaction manager, propagation, and workload.

Example of a query service:

~~~java
@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    @Transactional(readOnly = true)
    public ProductView find(Long id) {
        Product product = products.findById(id)
            .orElseThrow();

        return new ProductView(
            product.getId(),
            product.getName(),
            product.getPrice()
        );
    }
}
~~~

The method expresses read-only intent; it does not automatically make SQL `SELECT` faster, does not add `LIMIT` or prevent N+1 queries, and **must not be treated as a security mechanism forbidding writes**.

> **Scope:** This lesson uses Spring Framework 6.x, Spring Data JPA, Hibernate ORM 6.x, Jakarta Persistence, and Java 17+ as context. Some behaviors have changed across Spring/Hibernate versions. `@Transactional` here refers to `org.springframework.transaction.annotation.Transactional` — the Spring annotation with the `readOnly` attribute, not `jakarta.transaction.Transactional`.

## 1. Goals and Practical Problems

After this lesson, you will be able to:

- Explain why `readOnly` is a transaction hint rather than a guarantee that SQL DML is always blocked.
- Distinguish read-only across Spring, Hibernate `Session`, Hibernate `Query`, JDBC, and the database.
- Understand possible optimizations for **flush mode, dirty checking, and loaded-state snapshots**.
- Predict the effects of **transaction propagation**, self-invocation, and multiple transaction managers.
- Know when to use `@Transactional(readOnly = true)` in Spring Data JPA.
- Design measurements/tests verifying real behavior on a production-like DB.
- Avoid confusing the annotation with database permissions, isolation levels, or read-replica routing.

## 2. Illustrative Domain Model

Entity:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public long getVersion() { return version; }

    public void rename(String value) { this.name = value; }
    public void changePrice(BigDecimal value) { this.price = value; }
}
~~~

Repository:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
~~~

DTO:

~~~java
public record ProductView(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

Example database table:

~~~sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(15,2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

Read/write operations in this lesson are based on this entity. In real schemas, columns/ID generators/auditing may differ; the goal is clarifying transaction semantics.

## 3. What Does @Transactional(readOnly=true) Mean?

Spring defines `readOnly` in transaction metadata. When a method is handled by the transaction interceptor, the transaction manager receives a `TransactionDefinition` with the read-only flag set.

~~~java
@Transactional(readOnly = true)
public ProductView show(Long id) {
    Product p = products.findById(id).orElseThrow();
    return new ProductView(p.getId(), p.getName(), p.getPrice());
}
~~~

Participating components may:

1. Adjust the flush mode of the Hibernate `Session`.
2. Put the Hibernate `Session`/default entity loads into read-only mode.
3. Call JDBC `Connection.setReadOnly(true)`.
4. Set a read-only database transaction on supporting DBs.
5. Use the flag to route to a read replica — **only if the application configured routing**.

There is no guarantee all of these happen together. One transaction manager may handle only a subset, one driver may treat the flag merely as a hint, and an already-open transaction may keep the outer transaction's configuration.

## 4. Read-Only Layers Are Not Identical

| Layer | Example | Meaning |
|---|---|---|
| Spring Transaction | `@Transactional(readOnly = true)` | Transaction intent, passed to the transaction manager. |
| Hibernate Session | `session.setDefaultReadOnly(true)` | Newly loaded entities can skip part of dirty checking/snapshots. |
| Hibernate Query | `query.setReadOnly(true)` | Applies read-only semantics to query entity results. |
| JDBC Connection | `connection.setReadOnly(true)` | Flag/hint on driver connection; enforcement depends on DB. |
| Database transaction | `BEGIN TRANSACTION READ ONLY` | DBMS can reject DML per read-only rules. |
| Database privileges | User only granted `SELECT` | DB-level authorization, independent of annotations. |
| Entity mapping | `@Immutable` | Restricts updates via Hibernate entity mapping. |

**Do not extrapolate from one layer to another.** Hibernate `defaultReadOnly=true` does not prove a PostgreSQL transaction is `READ ONLY`; Spring `readOnly=true` does not prove the DB user lacks `UPDATE` privileges.

## 5. Integration Chain Diagram

~~~mermaid
flowchart TD
    A["@Transactional(readOnly=true)"] --> B["Spring transaction proxy/interceptor"]
    B --> C["PlatformTransactionManager"]
    C --> D["Hibernate JpaDialect/Session"]
    C --> E["JDBC Connection.setReadOnly"]
    D --> F["Flush mode/defaultReadOnly"]
    E --> G["JDBC driver"]
    G --> H["Database transaction mode"]
    F --> I["ORM dirty checking/SQL flush"]
    H --> J["DB allows or rejects DML"]
    I --> J
~~~

This diagram shows **possible integration paths**, not a contract that every arrow executes in all configurations.

## 6. Normal Sessions Track Managed Entities

Valid write example:

~~~java
@Transactional
public void rename(Long id, String name) {
    Product p = products.findById(id)
        .orElseThrow();

    p.rename(name);

    // Calling save() on a managed entity is not required.
}
~~~

With a stateful Hibernate `Session`:

~~~text
SELECT -> hydrate entity -> managed in persistence context
                              |
                              v
                         loaded-state snapshot
                              |
                         field modification
                              |
                         dirty checking at flush
                              |
                              v
                         UPDATE product ...
~~~

Hibernate can detect property changes and update the DB at an appropriate flush/commit. `@Version` is typically used to prevent lost updates on managed-entity updates.

## 7. readOnly Can Optimize at the Hibernate Layer

When Spring uses `JpaTransactionManager` with `HibernateJpaDialect`, a new read-only transaction can cause the Hibernate `Session` to alter its flush mode and default read-only behavior. This can reduce the cost of:

- Tracking loaded-state snapshots of newly loaded entity results.
- Dirty checking during flush.
- Unnecessary auto-flush work on read-only paths.

Conceptual model:

~~~text
Read/write entity:
  SELECT -> managed + loaded state -> dirty check -> possible UPDATE

Read-only optimized load:
  SELECT -> entity may be marked read-only
         -> reduced snapshot/dirty check per Hibernate behavior
         -> application consumes data for reading
~~~

**Do not turn it into an absolute rule** that every `readOnly=true` always produces `FlushMode.MANUAL` or skips all snapshots. Results also depend on Spring version, transaction manager, whether a new transaction was started, and previously loaded entities/queries.

## 8. What Is Flush Mode?

Flushing is the process by which the ORM synchronizes pending persistence context changes down to the database.

Hibernate flush modes include:

| Mode | Conceptual Meaning |
|---|---|
| `AUTO` | Hibernate decides to auto-flush before certain queries and when the transaction finishes. |
| `COMMIT` | Generally avoids many pre-query flushes, synchronizing at commit per provider semantics. |
| `MANUAL` | Flushes only when explicitly requested in appropriate cases. |
| `ALWAYS` | Hibernate-specific, attempts to flush more aggressively before queries. |

Spring/Hibernate may use `MANUAL` in read-only transactions. This **does not mean the database enforces READ ONLY**. A JDBC `UPDATE`, native SQL, or explicitly invoked mutation can behave differently.

JPA has `FlushModeType.AUTO` and `COMMIT`; Hibernate offers extra flush modes. Thus, the JPA API `getFlushMode()` does not necessarily describe all internal Hibernate flush behavior.

## 9. Dirty Checking Differs Completely from Forbidding UPDATE

In a normal transaction, Hibernate compares a managed entity's snapshot against its current state to decide if an `UPDATE` is needed. In read-only entity mode, Hibernate can skip part of that tracking.

Yet a service can still invoke:

~~~java
entityManager.createNativeQuery(
    "UPDATE product SET name = :name WHERE id = :id"
)
.setParameter("name", "New name")
.setParameter("id", 42L)
.executeUpdate();
~~~

This is **explicit DML**, requiring no dirty checking. If the database transaction does not enforce read-only, the statement can still execute.

Therefore:

- "No automatic dirty-check UPDATE" is an ORM property.
- "No SQL DML is permitted to run" is a DB/authorization enforcement requirement.
- "Method has no side effects" is an application/business logic requirement.

These three are not equivalent.

## 10. readOnly Does Not Automatically Make SELECT Faster

A query:

~~~java
@Transactional(readOnly = true)
public List<Product> list() {
    return products.findAll();
}
~~~

returning one million rows will still:

- Read one million rows from the DB.
- Transfer data over JDBC/network.
- Hydrate one million objects.
- Hold a huge `List` on the heap.
- Occupy a connection for a long read duration.

If the bottleneck is a large sort or a missing index, the `readOnly` annotation does not solve it.

The optimizations that matter most are usually **pagination, DTO projections, trimming columns, indexes, query plans, avoiding N+1, and bounding transaction lifetimes**.

## 11. readOnly Does Not Automatically Add LIMIT/Pagination

If an API only needs one page:

~~~java
@Transactional(readOnly = true)
public Page<ProductView> list(Pageable pageable) {
    return products.findAll(pageable).map(
        p -> new ProductView(
            p.getId(),
            p.getName(),
            p.getPrice()
        )
    );
}
~~~

This illustrates service/repository pagination. Direct DTO projection is often even better if the full entity is unneeded.

`readOnly=true` does not replace `setMaxResults`, does not replace `Pageable`, and does not guarantee result ordering. Pagination requires a stable `ORDER BY`, especially when multiple records share the same sort key.

## 12. readOnly Does Not Solve N+1

Suppose:

~~~java
@Transactional(readOnly = true)
public List<String> customerNames() {
    return orders.findAll().stream()
        .map(o -> o.getCustomer().getName())
        .toList();
}
~~~

If `customer` is `LAZY`, each `Order` can trigger an extra `SELECT`. A read-only transaction can still execute huge numbers of SQL statements.

Choose DTO projections, appropriate `join fetch`, entity graphs, or batch fetching; verify actual SQL counts. Do not use the annotation as a fix for fetch plans.

## 13. What Are the Risks of Mutating an Entity in a Read-Only Transaction?

~~~java
@Transactional(readOnly = true)
public void renameButNotACommand(Long id) {
    Product p = products.findById(id).orElseThrow();
    p.rename("Renamed");
}
~~~

Across many Spring/Hibernate integrations, the change might not automatically sync due to flush mode/read-only entity state. However, **never rely on that as a write-prevention contract**:

- The entity might already have been managed earlier.
- An outer transaction might be a write transaction.
- Flush mode behavior can differ across versions.
- Explicit flushes/other mutations can still emit SQL.
- The DB may or may not enforce read-only.

If you intend to write, use an explicit write transaction:

~~~java
@Transactional
public void renameProduct(Long id, String name) {
    Product p = products.findById(id).orElseThrow();
    p.rename(name);
}
~~~

## 14. @Transactional(readOnly=true) Is Not Security

A read-only method still requires proper authorization even when annotated.

The read-only flag does not replace:

- User permission checks.
- `SELECT`-only privileges on the database account.
- Database transaction enforcement if needed.
- Validation/domain constraints.
- Audit logging.
- SQL injection protection.
- System data protection policies.

A method with `readOnly` can send emails, write files, call external APIs, or emit events — all non-database side effects that the annotation does not prevent.

## 15. JDBC Connection.setReadOnly(true)

JDBC provides:

~~~java
connection.setReadOnly(true);
~~~

Drivers can use this flag as a hint/setting, yet behavior varies by DBMS and driver:

- Passes read-only transaction mode to the database.
- Adjusts how the connection is used.
- Enables driver-specific optimizations.
- Does not enforce as strictly as applications assume.

The transaction manager/pool must manage preparing and restoring connection state. **Do not manually toggle JDBC connection readOnly mid-flight inside a Spring-managed transaction** without clear ownership and transaction lifecycle awareness.

Drivers may refuse changing the flag while a transaction is active; pools must also properly reset state when returning connections.

## 16. Database Read-Only Transactions Are a Different Layer

PostgreSQL illustrates a truly `READ ONLY` transaction:

~~~sql
BEGIN TRANSACTION READ ONLY;

SELECT id, name
FROM product
WHERE id = 42;

UPDATE product
SET name = 'X'
WHERE id = 42;
-- PostgreSQL rejects mutations inside a READ ONLY transaction.

ROLLBACK;
~~~

This is PostgreSQL transaction enforcement, not a guarantee of Spring's annotation across all providers/DBs.

Other DBs have their own capabilities, syntax, and quirks regarding temporary tables, sequences, stored procedures, and session variables. When "cannot write" is required, verify DB-level semantics on the actual DB.

## 17. DataSourceTransactionManager Can Enforce It

Spring's `DataSourceTransactionManager` can prepare a JDBC connection as read-only; in eligible versions it has `setEnforceReadOnly(true)` to emit read-only transaction statements on supporting DBs.

~~~java
@Bean
DataSourceTransactionManager transactionManager(
        DataSource dataSource) {

    DataSourceTransactionManager manager =
        new DataSourceTransactionManager(dataSource);

    manager.setEnforceReadOnly(true);

    return manager;
}
~~~

This is a **JDBC transaction manager** and configuration example for a compatible datasource. Do not automatically infer that it applies verbatim when a project uses Spring Data JPA with `JpaTransactionManager`. Multi-transaction-manager apps must identify which bean manages each service.

## 18. JpaTransactionManager and HibernateJpaDialect

Spring Data JPA applications normally use `JpaTransactionManager`. When Hibernate is the JPA provider, `HibernateJpaDialect` can:

- Adjust the Hibernate flush mode.
- Set `defaultReadOnly` for entity loads in certain versions.
- Prepare JDBC connection state when connection handling mode permits.
- Restore session/connection state when the transaction ends.

Thus, conclusions about `readOnly` require full context:

~~~text
Spring Framework version
+ Spring Boot transaction configuration
+ PlatformTransactionManager implementation
+ HibernateJpaDialect/provider version
+ Hibernate ORM version
+ JDBC driver + connection pool
+ DBMS and transaction mode
+ Propagation/call path
~~~

Do not look at an annotation alone and declare all layers optimized.

## 19. What Defaults Does Spring Data JPA Have?

For repositories extending `JpaRepository`, CRUD read operations from `SimpleJpaRepository` are normally configured read-only; mutation methods like `save`/`delete` typically carry write transactions.

However, **declared query methods**, including custom ones you define, do not necessarily carry the same transaction configuration as inherited CRUD methods. Define explicit transactions when methods require a clear scope.

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select p
        from Product p
        where p.price >= :min
        """)
    List<Product> findExpensive(
        @Param("min") BigDecimal minimum
    );
}
~~~

When a service calls multiple repositories, a **service-level transaction boundary** usually expresses the use case better than relying on individual repository method defaults.

## 20. Placing Transactions at the Service Layer

~~~java
@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional(readOnly = true)
    public ProductView get(Long id) {
        Product p = products.findById(id).orElseThrow();
        return new ProductView(
            p.getId(), p.getName(), p.getPrice()
        );
    }

    @Transactional
    public void rename(Long id, String name) {
        Product p = products.findById(id).orElseThrow();
        p.rename(name);
    }
}
~~~

This helps reviewers distinguish read vs. write intent, prevents accidentally calling commands from query services, and eases transaction/metric observability.

You do not need a full CQRS architecture to get clean service boundaries; clear separation here suffices for many projects.

## 21. REQUIRED Propagation: Outer Transaction Usually Wins

By default Spring `@Transactional` uses `Propagation.REQUIRED`.

~~~java
@Transactional
public void placeOrder(Long productId) {
    pricingService.currentPrice(productId);
    // Other write operations.
}
~~~

~~~java
@Transactional(readOnly = true)
public BigDecimal currentPrice(Long id) {
    return products.findById(id).orElseThrow().getPrice();
}
~~~

If `currentPrice` is called via a Spring-managed bean and an outer transaction exists, the inner method normally **joins the existing transaction**. The inner `readOnly` flag **does not turn the outer write transaction into read-only**.

Conversely, a write `@Transactional` (`REQUIRED`) method called from an outer `readOnly` transaction normally **does not automatically upgrade** that transaction into a write transaction.

## 22. Outer readOnly Calling Inner Write

~~~java
@Transactional(readOnly = true)
public void showAndRename(Long id) {
    productCommandService.rename(id, "New name");
}
~~~

~~~java
@Transactional
public void rename(Long id, String name) {
    Product p = products.findById(id).orElseThrow();
    p.rename(name);
}
~~~

If the inner method uses `REQUIRED`, it normally joins the outer transaction that already has read-only semantics. There is no guarantee the inner mutation will auto-flush or that the DB will allow writes.

Do not build business workflows around the idea that "an inner annotation overrides the outer annotation." Design the outer command scope as a write transaction when the use case truly mutates state.

## 23. REQUIRES_NEW Has Its Own Transaction

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAudit() {
    // Write data in a new transaction.
}
~~~

When called through a proxy and supported by the transaction manager, Spring can suspend the outer transaction and open a new one with its own flags.

However, `REQUIRES_NEW`:

- Can borrow an extra connection.
- Commits independently of outer rollback.
- Can cause connection pool contention.
- Does not fix self-invocation.
- Changes consistency semantics.

Do not use `REQUIRES_NEW` merely to "bypass" `readOnly` without designing transaction boundaries.

## 24. validateExistingTransactions and Mismatches

Some Spring transaction managers support checking whether a method joining an existing transaction carries incompatible transaction attributes. `validateExistingTransaction` on `AbstractPlatformTransactionManager` can help catch isolation/`readOnly` mismatches depending on implementation.

This **does not mean every default configuration blocks nested write-in-readOnly**. To catch mismatches early, enable appropriate validation and write integration tests along real call paths.

## 25. Self-Invocation Prevents the Annotation from Running

In standard Spring proxy mechanics:

~~~java
@Service
public class ReportService {

    public void export() {
        this.loadProducts();
    }

    @Transactional(readOnly = true)
    public List<Product> loadProducts() {
        return products.findAll();
    }
}
~~~

`this.loadProducts()` does not go through the AOP proxy; transaction advice normally **does not activate**. Call through a suitable Spring-managed bean/proxy or put the transaction boundary on a public method invoked from outside.

Having `@Transactional` on a method does not prove the transaction interceptor ran. If `readOnly` flags do not seem to apply, inspect the proxy/call path first.

## 26. Proxy Methods and Bean Lifecycle

Other cases can prevent the annotation from having the expected effect:

- Object instantiated via `new` instead of the Spring container.
- Method/call path not intercepted by proxy.
- Certain `final`/private/non-public methods under incompatible proxy modes.
- `@Transactional` imported from the wrong package.
- Method runs on a new thread outside the transaction context.
- AspectJ/proxy strategies differing across projects.

Do not apply a simplistic rule like "no non-public method is ever supported" across all Spring versions; class-based proxies in modern Spring have their own capabilities. What matters is **verifying the interceptor actually runs**.

## 27. Thread Boundaries and @Async

~~~java
@Transactional(readOnly = true)
public void exportAsync() {
    CompletableFuture.runAsync(() -> {
        queryService.loadProducts();
    });
}
~~~

Imperative Spring transaction context is normally bound to the thread. Tasks running on other threads do not inherit the caller's transaction by default, including the `readOnly` flag.

If an async task needs a transaction, open a transaction scope on the worker thread itself via an appropriate service/proxy/transaction manager. Do not keep the caller's `EntityManager` and share it across threads.

Reactive transaction management propagates context differently from imperative; do not blindly apply ThreadLocal assumptions to every reactive flow.

## 28. OSIV Is Not a Solution for readOnly

Open Session/EntityManager in View can keep the persistence context open across the request so lazy associations load during view/controller serialization.

`@Transactional(readOnly=true)` does not disable OSIV and does not prevent lazy `SELECT`s after the service transaction. This can hide N+1 queries or make database access hard to control.

For APIs, retrieve DTOs or projections inside a service with an explicit transaction rather than returning entity graphs to controllers expecting `readOnly`/OSIV to guarantee performance.

## 29. Hibernate Session.setDefaultReadOnly(true)

Hibernate provides:

~~~java
Session session = entityManager.unwrap(Session.class);
session.setDefaultReadOnly(true);
~~~

Per Hibernate semantics, subsequently loaded entities, when eligible, enter read-only state to reduce dirty checking/snapshots.

Keep in mind:

- Previously managed entities do not automatically become read-only.
- Collection/association operations may follow separate rules.
- Read-only entity state does not forbid JDBC writes.
- Do not enable if you later expect Hibernate to persist entity changes automatically.
- Toggling `defaultReadOnly` back off does not replay skipped changes.

Spring/Hibernate integration can leverage this mechanism, yet you must check flags within the actual scope.

## 30. Hibernate Query.setReadOnly(true)

Hibernate supports read-only at the query level:

~~~java
Session session = entityManager.unwrap(Session.class);

List<Product> rows = session.createQuery(
    "select p from Product p where p.price >= :min",
    Product.class
)
.setParameter("min", new BigDecimal("100000"))
.setReadOnly(true)
.getResultList();
~~~

Comparison:

- `@Transactional(readOnly=true)`: Spring transaction intent.
- `Session.setDefaultReadOnly(true)`: session-level default entity-load behavior.
- `Query.setReadOnly(true)`: query-result behavior.
- `@Immutable`: entity mapping-level mutability.

These are not four interchangeable ways of saying the same thing.

## 31. @Immutable Differs from a readOnly Transaction

Hibernate mapping:

~~~java
@Entity
@org.hibernate.annotations.Immutable
@Table(name = "report_snapshot")
public class ReportSnapshot {
    @Id private Long id;
    private String title;
}
~~~

`@Immutable` marks an entity mapping as immutable under Hibernate dirty-checking/`UPDATE` semantics. It does not make the DB table immutable against native SQL, JDBC, or external tools.

If data must truly be read-only for a role, DB privileges/row-level policies and ingestion workflows are still necessary.

## 32. @Column(updatable=false) Differs from readOnly

~~~java
@Column(updatable = false)
private Instant createdAt;
~~~

This attribute controls Hibernate entity-generated `UPDATE` statements for a mapped column; it does not make the transaction read-only.

| Mechanism | Scope |
|---|---|
| `@Transactional(readOnly=true)` | Transaction intent/hint |
| `Session.setDefaultReadOnly(true)` | Entity-load behavior |
| `Query.setReadOnly(true)` | Query results |
| `@Immutable` | Entity mapping |
| `@Column(updatable=false)` | Single column in ORM-generated updates |
| DB SELECT-only user | Authorization |
| DB transaction READ ONLY | Database enforcement |

Choose the exact mechanism matching your requirement.

## 33. Calling save() Inside a readOnly Transaction

~~~java
@Transactional(readOnly = true)
public void notAReadOperation(Product p) {
    products.save(p);
}
~~~

Do not judge solely by whether an exception is thrown or not:

- `save()` may call `persist`/`merge` depending on entity state.
- `IDENTITY` generators may require an early `INSERT` to get the ID.
- Flush mode/`MANUAL` may delay/skip automatic flush.
- A `READ ONLY` database transaction may reject DML.
- In nested calls, an outer transaction may govern the flags.
- `save()` returning an object does not prove the DB committed.

**Convention:** Methods that genuinely write must use write transactions. Read-only services should never invoke mutation paths.

## 34. @Modifying Is Explicit DML

Spring Data JPA:

~~~java
@Modifying
@Query("""
    update Product p
    set p.name = :name
    where p.id = :id
    """)
int renameProduct(
    @Param("id") Long id,
    @Param("name") String name
);
~~~

This bulk update does not rely on per-entity dirty checking. If invoked inside a `readOnly` transaction, the outcome depends on database enforcement and the transaction manager.

Options `@Modifying(flushAutomatically=true, clearAutomatically=true)` can flush/clear the context yet **are not a reliable workaround around readOnly**. Clearing detaches managed entities and can discard pending changes if not flushed.

## 35. readOnly and Automatic Flush Before Queries

Example:

~~~java
Product p = entityManager.find(Product.class, id);
p.rename("B");

Long total = entityManager.createQuery(
    "select count(x) from Product x",
    Long.class
).getSingleResult();
~~~

Under `AUTO` flush mode, Hibernate may flush before relevant queries to preserve result semantics. If a Spring `readOnly` transaction alters the flush mode, that behavior may change.

Do not assume "`readOnly=true` skips flushing for every query" across all providers. If a use case requires read-after-write consistency, declare a clear write transaction and test flush behavior.

## 36. readOnly Does Not Equal Isolation

~~~java
@Transactional(
    readOnly = true,
    isolation = Isolation.READ_COMMITTED
)
public ProductView get(Long id) {
    // Read data.
}
~~~

`readOnly` expresses mutation/optimization intent; `isolation` governs visibility of concurrent transactions. `readOnly` does not automatically create a repeatable snapshot.

| Attribute | Controls |
|---|---|
| `readOnly` | Hint/optimization or DB enforcement where available |
| `isolation` | Visibility of concurrent changes |
| `propagation` | Join existing transaction or open new |
| `timeout` | Transaction lifetime limit |
| `rollbackFor` | Exceptions triggering rollback per policy |

A report requiring a consistent snapshot must configure appropriate isolation/versioning/cutoffs, not just `readOnly`.

## 37. Read-Only Transactions Still Consume Resources

A large `SELECT` inside a `readOnly` transaction still:

- Holds a JDBC connection for a long time.
- Holds an MVCC snapshot.
- Can pressure vacuum/cleanup depending on DB.
- Consumes CPU, I/O, and network.
- Can trigger query timeouts.
- Creates connection pool contention.

Read-only does not mean "zero-cost transaction." For long-running tasks, consider keyset pagination and short batched transactions.

## 38. Read-Replica Routing Requires Dedicated Configuration

An application might use the `readOnly` flag to pick a read datasource:

~~~text
Query service @Transactional(readOnly=true)
    |
    +--> custom routing datasource --> read replica

Command service @Transactional
    |
    +--> primary writer
~~~

This is **application-configured architecture**; it does not happen automatically just by adding the annotation.

Issues to address:

- Replica lag and read-your-writes.
- Selecting the datasource before a connection is acquired.
- Ordering of AOP advices and the transaction manager.
- `LazyConnectionDataSourceProxy` if used to defer acquisition.
- Nested `readOnly` inside an outer write transaction.
- Never routing mutations to a replica via misrouting.

A report needing consistency with a write just performed may need to read from primary despite being read-only.

## 39. ReadOnly Does Not Disable the First-Level Cache

Hibernate `Session` still maintains a persistence context when queries read entities. `readOnly` can reduce state tracking, yet does not convert `Session` into `StatelessSession`.

~~~java
@Transactional(readOnly = true)
public List<Product> all() {
    return products.findAll();
}
~~~

If the list is large, the application still holds many entities, collections, and `List` references. Use DTO/scalar projections, pagination, properly closed streams/cursors, and controlled lazy loading as needed.

## 40. Streaming and readOnly

~~~java
@Transactional(readOnly = true)
public void export(CsvWriter writer) {
    TypedQuery<Product> query = entityManager.createQuery(
        "select p from Product p order by p.id",
        Product.class
    );

    try (Stream<Product> stream = query.getResultStream()) {
        stream.forEach(p -> writer.write(
            p.getId(), p.getName(), p.getPrice()
        ));
    }
}
~~~

`CsvWriter` is an illustrative component.

- The `Stream` must be closed with try-with-resources.
- The transaction must remain active while consuming the cursor if required by the driver.
- Fetch size depends on the JDBC driver.
- Never return a `Stream` for the controller to consume after the service transaction closes.
- Never call `toList()` on a huge stream and consider it memory-saving streaming.

For very long jobs, batched keyset pagination may be safer than holding a transaction/cursor open for extended periods.

## 41. Observing Hibernate Flags

In test/dev with the Hibernate provider:

~~~java
@Transactional(readOnly = true)
public void inspect() {
    Session session = entityManager.unwrap(Session.class);

    System.out.println(
        session.getHibernateFlushMode()
    );
    System.out.println(
        session.isDefaultReadOnly()
    );
}
~~~

Observe:

- Actual `FlushMode`.
- Session default read-only status.
- Entity load status if needed.

These two values only describe **Hibernate session state**, not whether the DB transaction is `READ ONLY`.

## 42. Observing Spring Transaction Metadata

~~~java
boolean active =
    TransactionSynchronizationManager
        .isActualTransactionActive();

boolean readOnly =
    TransactionSynchronizationManager
        .isCurrentTransactionReadOnly();
~~~

Inside a Spring-managed transaction, these flags show whether the transaction interceptor manages the scope and what `readOnly` metadata Spring sees.

This **is not** a check on the JDBC connection or DB enforcement. Under self-invocation or across threads, results may differ from the annotation visible in source code.

## 43. Checking PostgreSQL Transaction Mode

PostgreSQL provides:

~~~sql
SHOW transaction_read_only;
~~~

Or:

~~~sql
SELECT current_setting('transaction_read_only');
~~~

Inside the same transaction, you can inspect via JPA native SQL:

~~~java
@Transactional(readOnly = true)
public String readOnlyAtDatabase() {
    return (String) entityManager.createNativeQuery(
        "SELECT current_setting('transaction_read_only')"
    ).getSingleResult();
}
~~~

The result typically shows `on` or `off`. This comes from the **actual database transaction**, not just Spring/Hibernate flags. Use this SQL only on PostgreSQL, not verbatim on other DBMSs.

## 44. Test by Re-Reading the DB, Not Just Java Objects

Suppose inside a `readOnly` method you write:

~~~java
Product p = products.findById(id).orElseThrow();
p.rename("Temp name");

assertEquals("Temp name", p.getName());
~~~

The assertion only proves the Java field changed. It **does not prove** whether the DB was updated or not.

A real test should:

1. Create fixture data in a separate transaction.
2. Call the scenario under test via the Spring proxy.
3. Wait for the transaction to close/commit or roll back per test policy.
4. Open a new `EntityManager`/transaction.
5. Re-read the DB, avoiding reusing cached entities from the old context.
6. Inspect SQL/update counts and database transaction flags when needed.

Spring Test `@Transactional` rolls back at the end of tests by default; an unchanged DB might simply be due to test rollback, **not because readOnly blocked writes**.

## 45. Integration Test Matrix

| Scenario | What to Verify |
|---|---|
| Normal transaction, mutate managed entity | Does `UPDATE` happen on commit? |
| `readOnly` transaction, mutate managed entity | Does auto-flush occur or not? |
| `readOnly` + native `UPDATE` | Does the DB reject DML? |
| `readOnly` + `JdbcTemplate.update` | Do connection/database flags enforce? |
| Outer write + inner `readOnly` `REQUIRED` | Does inner join outer transaction? |
| Outer `readOnly` + inner write `REQUIRED` | Does it upgrade to a write transaction? |
| Inner write `REQUIRES_NEW` | Does it open a new transaction as expected? |
| Self-invocation | Does the interceptor run? |
| Spring Data declared `@Query` | Where does the transaction scope come from? |
| Hibernate Session flags | What are `FlushMode` and `defaultReadOnly`? |
| PostgreSQL `transaction_read_only` | Is the DB genuinely `READ ONLY`? |
| Read-only export | Are stream/connection closed in the right scope? |

This matrix is a guide for **technical integration testing** of Spring/Hibernate mechanics, not mandatory execution during documentation authoring.

## 46. Hibernate Statistics and SQL Logging

You can inspect Hibernate statistics (when enabled appropriately):

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long startFlushes = stats.getFlushCount();
long startUpdates = stats.getEntityUpdateCount();

runScenario();

long flushes =
    stats.getFlushCount() - startFlushes;

long updates =
    stats.getEntityUpdateCount() - startUpdates;
~~~

`SessionFactory` statistics are factory-wide and can be affected by other threads. When benchmarking, isolate the workload or use higher-resolution instrumentation.

Common SQL logging for Hibernate 6/Spring Boot:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Avoid exposing PII/secrets when enabling bind logging. SQL logs help detect `SELECT`/`UPDATE` and N+1, yet do not directly measure entity snapshot counts or all JDBC driver buffer costs.

## 47. Benchmarks of readOnly Must Have a Control

To measure actual impact:

1. Use the same dataset, schema/indexes, DB server, JVM, and pool.
2. Warm up and run enough iterations to reduce noise.
3. Compare the exact same query in a write transaction vs. a `readOnly` transaction.
4. Do not change query shape/DTO in one variant while keeping entities in the other and attribute all gains to `readOnly`.
5. Record exact Spring/Hibernate/JDBC/DB versions.
6. Measure throughput/latency and heap/allocations/GC, not just single-run wall time.

| Metric | Reason |
|---|---|
| SQL execution time | Did the DB query get faster? |
| Flush count | Did auto-flush frequency change? |
| Entity update count | Was there unintended DML? |
| Allocated heap / snapshots | Did `readOnly` reduce tracking overhead? |
| GC pause/CPU | Resource savings in the JVM? |
| p50/p95 latency | Did users observe a difference? |
| JDBC connection hold time | Are transactions lingering? |
| DB `transaction_read_only` | Is enforcement real? |
| SQL statement count | Any N+1 or redundant queries? |

A single-row `findById` may show negligible difference; reading tens of thousands of entities may reveal state-tracking overhead more clearly. Draw conclusions only after measuring.

## 48. Which Workloads Benefit from readOnly?

| Workload | Potential Benefit | What Matters More |
|---|---|---|
| Single-entity `findById` | Slight overhead reduction possible | Network/connection/index |
| Querying many managed entities | Can reduce dirty checking/snapshots | DTOs, pagination, fetch plan |
| DTO projection | Little managed state to optimize | SQL plan/index |
| `COUNT`/`SUM` scalars | Usually little gain from snapshots | Aggregate query plan |
| N+1 association loads | Does not solve N+1 | Join/projection/batch fetch |
| Native `UPDATE` | Not a read-only workflow | Write transaction/locking |
| Large stream export | Helpful for Session | Cursor/fetch size/connection lifetime |
| Read replica query | Flag can drive routing | Replica lag/consistency |

There is no universal percentage improvement across all projects.

## 49. When Should readOnly Be Used?

Normally suitable for:

- Query services returning DTOs/projections.
- List and search pages.
- Read-only reports.
- Fetching information for display.
- Export flows where transactions/sessions close properly.
- Use cases needing clear expression of **no mutation**.

Do not slap it onto:

- Methods calling `save`, `delete`, bulk updates, or native DML.
- Methods calling command services that mutate the DB.
- Transactions needing read-after-write in the same unit of work.
- Logic creating new entities or updating managed entities.
- Use cases needing DB-level enforcement that has not been verified.

Apply the flag based on **business intent first**, then measure optimization gains.

## 50. Common Misconceptions Table

| Inaccurate Statement | More Accurate Understanding |
|---|---|
| `readOnly` always blocks `UPDATE` | Hint; only proper DB enforcement/permissions give hard guarantees. |
| `readOnly` is always faster | Depends on workload, stack, and bottlenecks. |
| `readOnly` disables first-level cache | Hibernate `Session` remains a stateful `Session`. |
| `readOnly` automatically routes to replicas | Routing datasource must be configured separately. |
| `readOnly` guarantees a consistent snapshot | Isolation/cutoffs determine that. |
| Inner `@Transactional` changes outer transaction | `REQUIRED` normally joins the existing transaction. |
| `save()` without exception means committed | Must verify transaction/flush/DB state. |
| Java object renamed means DB changed | Must read DB after transaction/context clear. |
| Rollback test proves `readOnly` forbids writes | Rollback and `readOnly` are distinct mechanisms. |
| `readOnly` suffices for authorization | Authentication, authorization, and DB policies are still needed. |

## 51. Designing a Clear Service

~~~java
@Service
public class ProductApplicationService {

    private final ProductRepository products;

    public ProductApplicationService(ProductRepository products) {
        this.products = products;
    }

    @Transactional(readOnly = true)
    public ProductView show(Long id) {
        Product p = products.findById(id).orElseThrow();
        return new ProductView(
            p.getId(), p.getName(), p.getPrice()
        );
    }

    @Transactional
    public void changeName(Long id, String newName) {
        Product p = products.findById(id).orElseThrow();
        p.rename(newName);
    }
}
~~~

Separating Query/Command helps:

- API names express intent.
- Readers immediately see transaction boundaries.
- Prevents write paths from creeping into read-only scopes.
- Makes benchmarking accurate per workload.
- Simplifies identifying queries eligible for replicas when consistency allows.

You do not need a complex CQRS system to get these benefits.

## 52. Practice Exercises

**Exercise 1 — Hibernate flags.** Write two methods: `@Transactional` and `@Transactional(readOnly=true)`. In each scope, inspect `Session.getHibernateFlushMode()` and `Session.isDefaultReadOnly()`.

**Exercise 2 — Dirty checking.** Load a `Product`, modify `name`, and end the write transaction. Re-read from a fresh `EntityManager`. Repeat with `readOnly` and explain the result.

**Exercise 3 — Explicit DML.** Run a native `UPDATE` inside a `readOnly` transaction on a test database. Check whether it is rejected; do not guess from the annotation.

**Exercise 4 — Propagation.** Call an inner `readOnly` `REQUIRED` inside outer write, and inner write `REQUIRED` inside outer `readOnly`, across two Spring beans. Observe transaction metadata.

**Exercise 5 — Self-invocation.** Compare `this.read()` against calling a read method on another bean marked `@Transactional(readOnly=true)`.

**Exercise 6 — Spring Data defaults.** Compare an inherited repository `findById` with a declared query method when no outer service transaction exists.

**Exercise 7 — Memory.** Read many managed entities with `readOnly` true/false; measure heap, flushes, and DTO projection. Separate the benefit of `readOnly` itself from changing the query shape.

**Exercise 8 — PostgreSQL.** Inside the same transaction, run `SELECT current_setting('transaction_read_only')`; test an explicit `UPDATE` inside a DB `READ ONLY` transaction.

**Exercise 9 — Read replicas.** Design rules deciding which queries can hit a replica and which must read primary to preserve read-your-writes.

**Exercise 10 — Slow endpoint.** Take a real API, measure query count, execution plan, returned payload, heap, and p95 before deciding whether adding `readOnly` helps.

## 53. Verification Workflow in a Project

~~~mermaid
flowchart TD
    A["@Transactional(readOnly=true) method"] --> B{"Did proxy/interceptor run?"}
    B -- "No" --> C["Fix bean/call path"]
    B -- "Yes" --> D["Read Spring transaction flags"]
    D --> E["Identify PlatformTransactionManager"]
    E --> F["Observe Hibernate flush mode/defaultReadOnly"]
    F --> G["Observe JDBC/DB read-only status"]
    G --> H["Test SELECT + explicit DML"]
    H --> I["Measure SQL/flush/heap/latency"]
    I --> J["Record findings by version and workload"]
~~~

A reliable conclusion should be recorded along this template:

> On Spring version X, Hibernate version Y, JDBC driver Z, DBMS D, and transaction manager M, `@Transactional(readOnly=true)` gives Hibernate `Session` flush mode F and `defaultReadOnly` R when opening a new transaction. Database transaction mode has value V. Under workload W and dataset N, flushes/allocations/latency change per the benchmark metrics. This result **applies only to the tested configuration**.

Writing it this way lets teammates reproduce measurements and catch regressions during framework upgrades.

## 54. Code Review Checklist

**Intent and Spring transactions**

- [ ] Is the method genuinely read-only?
- [ ] Is the right Spring annotation used?
- [ ] Does the transaction proxy/interceptor run?
- [ ] Are outer transaction and propagation as expected?
- [ ] Is there any self-invocation outside the proxy?
- [ ] Does the read-only scope avoid calling command services?
- [ ] Are Streams/lazy entities prevented from leaking outside the transaction?

**Hibernate/JPA**

- [ ] Are Hibernate flush/`defaultReadOnly` verified on the current version?
- [ ] Is code not relying on reduced dirty checking as a way to forbid DB writes?
- [ ] Does the query use sensible DTO/projection/pagination/fetch plans?
- [ ] Are there no N+1 queries or unintended auto-flushes?
- [ ] Are `@Immutable`/`@Column(updatable=false)` not misunderstood?

**Database and operations**

- [ ] If writes must be forbidden, are DB permissions/`READ ONLY` enforcement really in place?
- [ ] Are connection flags and driver behavior verified?
- [ ] Does read-replica routing handle lag/transaction timing?
- [ ] Are isolation/snapshot requirements designed separately?
- [ ] Do large transactions avoid causing pool/DB contention?
- [ ] Do independent tests verify rollback, auto-flush, and DB enforcement?

## 55. FAQ

**1. Does readOnly prevent repository.save()?**  
There is no universal guarantee. Behavior depends on ORM flush mode, persistence state, JDBC driver, and DB read-only enforcement. Methods that write should use a write transaction.

**2. Does readOnly always enable FlushMode.MANUAL?**  
That is common in some Spring/Hibernate integrations, not a rule across every JPA provider/transaction manager/version. Inspect the actual `Session`.

**3. Does readOnly always make SELECT faster?**  
No. It may reduce snapshots/dirty checking, yet query plan, indexes, row counts, and network usually dominate.

**4. Does readOnly clear the first-level cache?**  
No. Hibernate `Session` still maintains a persistence context. `StatelessSession` is a different API.

**5. Why doesn't an inner readOnly change an outer write transaction?**  
With `REQUIRED`, the inner method joins the existing transaction instead of creating a new one.

**6. Should the annotation sit on the repository or the service?**  
Inherited repository CRUD methods have defaults; the service is a clearer boundary when a use case calls multiple repositories.

**7. Does readOnly automatically pick a read replica?**  
No. Separate datasource routing and consistency handling are required.

**8. Can the annotation replace a DB read-only user?**  
No. Database permissions/enforcement are stronger when writes truly must be blocked.

**9. Does readOnly guarantee a repeatable snapshot?**  
No. Isolation/snapshot semantics are a separate concern.

**10. What is the most important test?**  
Observe Spring flags, Hibernate `Session` state, database transaction mode, and SQL/DB state from a fresh transaction; benchmark against a controlled workload.

## 56. Summary

**`@Transactional(readOnly = true)` expresses read-only intent and can deliver significant optimizations in Spring/Hibernate, yet does not turn the database into a write-proof vault, does not automatically optimize SQL, and does not guarantee all mutations fail.**

Before claiming a benefit or enforcement level, ask:

1. **Did Spring actually start a new read-only transaction?** Check proxies, propagation, and outer transactions.
2. **What did Hibernate change?** Check flush mode, `defaultReadOnly`, and dirty checking.
3. **Did JDBC/the database enforce it?** Check connection/DB transaction mode and explicit DML in integration tests.
4. **Is the workload actually faster?** Measure SQL statements, heap, CPU/GC, flush counts, latency, and connection lifetime.

Use `readOnly` to **communicate clear intent**, combine it with sound query design and DTOs/pagination/indexes for real optimization, use database permissions/read-only transactions when data protection is genuinely required, and **verify by measuring on the exact Spring, Hibernate, driver, and DBMS deployed**.
