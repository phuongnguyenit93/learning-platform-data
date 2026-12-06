# Hibernate as a Specification Implementation and Its Proprietary Extensions

## 1. Where does Hibernate sit in the data-access layer?

When building Java applications that store data in a relational database, developers commonly encounter three names: **Jakarta Persistence (JPA)**, **Hibernate ORM**, and **JDBC**. They are closely related, yet play different roles:

- **JDBC** is the low-level API for sending SQL, passing parameters, processing `ResultSet`, and working with database connections.
- **Jakarta Persistence** is the **specification**: it defines the API, mapping annotations, and lifecycle management rules for storing objects in a relational database. The name **JPA** is still widely used; modern versions use the `jakarta.persistence.*` package.
- **Hibernate ORM** is a **persistence provider** implementing Jakarta Persistence. Hibernate fulfills the contracts defined by the specification while also offering additional APIs, annotations, query languages, optimization mechanisms, and integrations.

Typical execution flow:

```text
Java Application / service layer
           |
           | EntityManager, JPQL, @Entity, @OneToMany, ...
           v
   Jakarta Persistence API  <--- standard contract
           |
           v
       Hibernate ORM        <--- a concrete provider
           |  object mapping, SQL, dirty checking,
           |  persistence context management, caching, ...
           v
          JDBC
           |
           v
     Relational database
```

**Key point:** `EntityManager` is an interface defined by the specification; the object backing that interface may be created by Hibernate. Code calling `entityManager.persist(product)` uses the standard API, while Hibernate is responsible for computing and executing the appropriate `INSERT` statement.

Do not think of Hibernate as "JPA by another name." JPA specifies **what the application can expect** from a provider; Hibernate decides **how to execute it** and adds capabilities beyond the scope of the specification.

### Learning outcomes

After completing this lesson, you will be able to:

1. Distinguish what Jakarta Persistence guarantees from what belongs specifically to Hibernate.
2. Write a data-access layer based on `EntityManager` while still using Hibernate as the provider.
3. Intentionally switch to `Session`, HQL, or proprietary annotations when a practical need arises.
4. Evaluate the benefits, version constraints, provider portability, and operational risks of an extension.

## 2. What does the specification require, and what does Hibernate do?

A specification is valuable because multiple libraries can implement the same contract. Jakarta Persistence defines the following important concepts and behaviors:

| Standard concept | Meaning | Hibernate's role as provider |
|---|---|---|
| `@Entity`, `@Table`, `@Id`, `@Column` | Describe classes and attributes to persist | Reads metadata and creates mappings between Java classes and tables/columns |
| `@OneToMany`, `@ManyToOne`, `@JoinColumn` | Declare relationships between entities | Generates SQL joins, queries, and manages associations per mapping |
| `EntityManagerFactory` | Creates objects that manage persistence contexts | Hibernate provides the implementation and shared resources |
| `EntityManager` | `persist`, `find`, `merge`, `remove`, queries | Tracks entities, synchronizes changes, and interacts with the DB |
| Persistence context | Manages entity identity and state | Uses session-level memory, tracks changes, coordinates flushes |
| JPQL and Criteria API | Object-model querying | Parses queries and translates them into appropriate SQL |
| `@Version` and lock modes | Concurrency control, optimistic locking | Adds version check conditions on updates/deletes |
| `EntityGraph`, fetch join | Tune which related data to load | Chooses retrieval strategies and generates SQL |

For example, if two calls to `find(Product.class, 7L)` occur within **the same persistence context** and the entity is still managed, JPA requires them to represent the same managed entity instance. Hibernate uses the `Session` first-level cache to uphold this identity rule. That **does not** mean every query avoids SQL or that the cache is shared across requests.

Several Hibernate mechanisms become visible to developers through the standard API:

- **Dirty checking:** modify attributes of a managed entity; the provider detects and synchronizes them upon flush according to applicable rules.
- **Write-behind:** `persist()` or attribute changes do not necessarily send `INSERT`/`UPDATE` immediately; SQL may be deferred until flush.
- **Lazy loading:** related data may be loaded only when accessed. Accessing unloaded data after the persistence context closes can trigger a Hibernate-specific exception.
- **Dialect:** Hibernate chooses how to generate SQL according to the database management system, though portability still depends on the data types, functions, and SQL features used by the application.

> **Distinguish outcome from mechanism:** the specification mandates observable behavior, not that every provider must use the same cache structure, dirty-checking algorithm, or internal SQL generation strategy.

## 3. Baseline example: using the standard API with Hibernate as provider

Suppose an application manages products. The following entity uses only Jakarta Persistence annotations:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 50)
    private String sku;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() { // Constructor for JPA
    }

    public Product(String sku, BigDecimal price) {
        this.sku = sku;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

A Java SE example can place its configuration at `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="demo-pu" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Product</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Here:

- `provider` specifies Hibernate to implement this persistence unit; if the environment automatically detects a suitable provider, explicit declaration may not be necessary.
- You need Hibernate ORM dependencies, the H2 JDBC driver, and a compatible Jakarta Persistence API version. With modern Hibernate, the main artifact is typically `org.hibernate.orm:hibernate-core`; manage versions consistently via a BOM or project dependency management.
- The `schema-generation.database.action=create` option is convenient for experiments. Production environments should use controlled migrations (such as Flyway or Liquibase) rather than letting the application recreate schemas arbitrarily.
- The XML file illustrates the Jakarta Persistence 3.1 namespace; choose the schema and dependencies matching the version in use. Legacy projects using `javax.persistence.*` cannot simply rename the package and assume compatibility.

The service layer can operate completely through the standard API:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.math.BigDecimal;
import java.util.List;

EntityManagerFactory emf = Persistence.createEntityManagerFactory("demo-pu");
try {
    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Product product = new Product("JAVA-101", new BigDecimal("199.00"));
        em.persist(product);

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }

    EntityManager reader = emf.createEntityManager();
    try {
        List<Product> products = reader.createQuery(
                "select p from Product p where p.price >= :min", Product.class)
            .setParameter("min", new BigDecimal("100.00"))
            .getResultList();
        products.forEach(p -> System.out.println(p.getSku()));
    } finally {
        reader.close();
    }
} finally {
    emf.close();
}
```

Note that this example uses **resource-local transactions**, suitable for Java SE. In Spring or Jakarta EE, transactions are typically managed by the container/framework via `@Transactional`; in that case, do not manually call `begin()`/`commit()` on a container-provided `EntityManager`. Read queries may also need consistent transactions depending on business rules and environment.

**Notable point:** the entity, CRUD operations, and JPQL in the example above all use the standard contract. Hibernate is present in dependencies and provider configuration, yet most business code has no dependency on `org.hibernate.*` class names.

## 4. Two API surfaces: `EntityManager` and `Session`

Hibernate has a native API centered around `SessionFactory`, `Session`, and `StatelessSession`:

| Jakarta Persistence | Hibernate | Relationship and usage |
|---|---|---|
| `EntityManagerFactory` | `SessionFactory` | Hibernate `SessionFactory` implements/extends the standard factory contract |
| `EntityManager` | `Session` | In modern Hibernate, `Session` extends `EntityManager` and adds proprietary operations |
| `TypedQuery<T>` | Hibernate query interfaces such as `SelectionQuery<T>` | Typed queries with proprietary utilities |
| No direct counterpart in standard JPA | `StatelessSession` | A session without a stateful first-level persistence context |

Therefore, you can start with `EntityManager` and unwrap only when needed:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.Session;
import org.hibernate.SessionFactory;

Session session = entityManager.unwrap(Session.class);
SessionFactory sessionFactory = entityManagerFactory.unwrap(SessionFactory.class);
```

`unwrap()` is a standard API allowing you to ask the provider to return a corresponding implementation interface. The snippet above **works only if the provider supports Hibernate's `Session`/`SessionFactory`**. If you switch to another provider, the call can fail.

When bootstrapping Hibernate directly, you can obtain a session with `sessionFactory.openSession()`; sessions are short-lived and bound to a single unit of work. `SessionFactory` is typically initialized once and shared; **`Session` is not thread-safe** and must not be shared across requests/threads. Do not leave a `Session` open indefinitely to dodge lazy-loading errors.

A native API example inside a transaction:

```java
Session session = sessionFactory.openSession();
org.hibernate.Transaction tx = null;
try {
    tx = session.beginTransaction();

    Product product = session.find(Product.class, 1L);
    if (product != null) {
        product.setPrice(new BigDecimal("219.00"));
    }

    tx.commit(); // Hibernate flushes changes that need synchronization
} catch (RuntimeException ex) {
    if (tx != null && tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    session.close();
}
```

There is no need to call `session.update(product)` to save attribute changes on a **managed** entity. State changes are detected and synchronized through the persistence context. A **detached** entity is a different case; understand `merge()` semantics before using it and avoid assuming every Java object is automatically tracked.

### How does `StatelessSession` differ?

`StatelessSession` is a Hibernate-specific option that operates without maintaining a first-level persistence context like a regular `Session`:

```java
try (org.hibernate.StatelessSession stateless =
         sessionFactory.openStatelessSession()) {
    Product product = stateless.get(Product.class, 1L);
    // Write operations use explicit StatelessSession APIs.
}
```

The main difference is the absence of automatic dirty checking as in a stateful `Session`: modifying a property on an object just read does not automatically generate an `UPDATE`. The application must use explicit write operations, such as `stateless.update(product)`, inside a transaction. The feature set, cache interaction, and relationship-loading behavior have evolved across Hibernate versions; consult the documentation for your exact version. It is an explicit processing model, useful when you want direct control over data operations or need to process large volumes of records.

## 5. Standard JPQL queries and HQL extensions

**JPQL** is the query language defined by Jakarta Persistence, using Java entity and property names instead of SQL table/column names. For example:

```java
List<Product> products = entityManager.createQuery(
        "select p from Product p where p.price >= :min order by p.price desc",
        Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

**HQL (Hibernate Query Language)** is Hibernate's query language. Hibernate supports JPQL while also providing additional syntax, expressions, functions, and query forms depending on version. For instance, HQL allows omitting the `select` clause in simple queries:

```java
Session session = entityManager.unwrap(Session.class);

List<Product> products = session.createSelectionQuery(
        "from Product p where p.price >= :min order by p.price desc",
        Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

Capabilities where HQL goes beyond JPQL—such as certain set operations, CTEs, window expressions, or advanced query features—depend on the Hibernate version and database support. **HQL is not SQL**: `from Product` in the example above refers to the `Product` entity, not the `products` table name.

When deciding how to write a query, you can follow this order:

1. Use JPQL or Criteria API if it expresses the requirement clearly.
2. Use extended HQL if the expression makes the query clearer or more efficient, after verifying behavior on the actual dialect.
3. Use native SQL when you need DB-specific syntax/hints/features that the object query layer cannot express adequately.

The `:min` parameter must be bound with `setParameter()`. Never concatenate user input directly into JPQL, HQL, or SQL strings. Measure actual SQL and execution plans before concluding that a Hibernate syntax is faster than its JPA equivalent.

## 6. Mapping: when standard annotations are not enough

Hibernate's most visible extensions are the annotations in `org.hibernate.annotations`. They can be placed on the same entity using `jakarta.persistence.*` annotations, though they **do not automatically become part of the specification**.

### 6.1. Creation and update timestamps: `@CreationTimestamp`, `@UpdateTimestamp`

```java
import java.time.Instant;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

@CreationTimestamp
@Column(name = "created_at", nullable = false, updatable = false)
private Instant createdAt;

@UpdateTimestamp
@Column(name = "updated_at", nullable = false)
private Instant updatedAt;
```

Hibernate can automatically populate creation and update timestamps using its timestamp mechanism. This is convenient for simple audit fields, with a few caveats:

- Whether timestamps are generated in the JVM or in the DB depends on configuration and the capabilities of the Hibernate version; align the clock source when multiple services write to the same database.
- Data written directly via SQL outside Hibernate will not pass through this application-level mechanism.
- JPA provides lifecycle callbacks (`@PrePersist`, `@PreUpdate`), and database defaults/triggers can also be used; the choice depends on consistency requirements.

### 6.2. Computed fields: `@Formula`

```java
import org.hibernate.annotations.Formula;

// Columns unit_price and quantity exist in the order_lines table.
@Formula("unit_price * quantity")
private BigDecimal lineTotal;
```

`@Formula` maps a read-only attribute from a **SQL expression** that Hibernate injects into the query. It works well for values derived from existing columns, though the expression depends on column names, SQL syntax, and DB capabilities. A `@Formula` attribute is typically evaluated at read time; it is not a value that automatically updates on every in-memory object right after other properties are modified.

If a calculation represents a business rule that must behave consistently across contexts, consider computing it in a domain service or designing an appropriate column/view rather than pushing all logic into `@Formula`.

### 6.3. JSON mapping: `@JdbcTypeCode(SqlTypes.JSON)`

```java
import java.util.Map;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "attributes")
private Map<String, Object> attributes;
```

Hibernate can map a Java property to a JSON column via its type system. Distinguish **mapping support** from **schema and JSON query portability**:

- The database/dialect determines the column type and available SQL JSON capabilities.
- A compatible JSON serialization/deserialization library and configuration are required.
- Querying deep inside JSON structures, indexing, and migrations can still differ across PostgreSQL, MySQL, Oracle, etc.
- Do not use JSON to replace relationships that need foreign keys and integrity constraints.

The Jakarta Persistence specification provides `AttributeConverter` for general value conversion, though not every JSON column type requirement can be solved cleanly using only a standard converter.

### 6.4. Business keys: `@NaturalId`

In the `Product` example, `id` is the surrogate key while `sku` can serve as a natural key. Hibernate supports declaring it:

```java
import org.hibernate.annotations.NaturalId;

@NaturalId
@Column(nullable = false, unique = true, length = 50)
private String sku;
```

It can then be looked up via Hibernate's specific API:

```java
Product product = session.bySimpleNaturalId(Product.class)
                         .load("JAVA-101");
```

The `@NaturalId` annotation adds Hibernate metadata and a lookup mechanism; it **does not replace** an actual `UNIQUE` constraint in the database. Natural keys should generally be immutable. If the value can change, you must explicitly consider the mutable option and its consequences for caching, lookups, and updates.

### 6.5. Context-based data filtering: `@FilterDef` and `@Filter`

A multi-tenant application may have a `tenant_id` column in each table. Hibernate supports filters enabled per `Session`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@Table(name = "purchase_orders")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(name = "tenantId", type = Long.class)
)
@Filter(name = "tenantScope", condition = "tenant_id = :tenantId")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    protected PurchaseOrder() {}
}
```

When handling a valid request for tenant `42`:

```java
Session session = entityManager.unwrap(Session.class);
session.enableFilter("tenantScope").setParameter("tenantId", 42L);

List<PurchaseOrder> orders = session.createSelectionQuery(
        "from PurchaseOrder", PurchaseOrder.class)
    .getResultList();
```

Filters are useful to avoid repeating conditions across many queries, yet **must not be the sole security boundary**. You must verify ID-based reads, associations, native SQL, bulk operations, and version-specific behavior; do not assume every access path is filtered identically. The tenant ID must come from an authenticated context, never trusting a value sent directly by the user. Sensitive systems often require additional service-layer checks, DB-level policies (if available), or a suitable multi-tenancy strategy.

### 6.6. Soft delete: `@SoftDelete`

Starting in Hibernate 6.4, `@SoftDelete` provides soft-delete mapping support for cases defined in that version's documentation. Conceptual example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.SoftDelete;

@Entity
@SoftDelete // Use in Hibernate versions supporting this annotation
public class Article {
    @Id
    private Long id;

    protected Article() {}
}
```

Instead of physical deletion, Hibernate can use a marker column to indicate a deleted record and exclude it from corresponding ORM queries. Options for column name, state representation strategy, and annotation placement should follow the documentation of the version in use.

Soft delete brings business concerns that **the annotation does not solve on its own**: unique constraints involving deleted records, restoration, cascades, data purging, reporting queries, and SQL outside the ORM. In particular, check bulk update/delete behavior and other systems accessing the same database.

### 6.7. Tuning fetching: `@BatchSize`, `@Fetch`

Hibernate also allows tuning related-data loading strategies:

```java
import java.util.List;
import jakarta.persistence.OneToMany;
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "customer")
@BatchSize(size = 32)
private List<PurchaseOrder> orders;
```

`@BatchSize` lets Hibernate group multiple lazy loads into appropriately sized batches, helping reduce round-trips in certain N+1 scenarios. `@Fetch(FetchMode.SUBSELECT)` is another option for certain collection mappings. However:

- They tune Hibernate's strategy rather than guaranteeing a fixed number of SQL statements for every query.
- Compare them against JPQL `join fetch`, `EntityGraph`, DTO projections, and appropriate batch queries.
- Over-fetching can produce Cartesian products, duplicate rows, higher memory usage, or unnecessary data transfer.

Fetch optimization must be grounded in SQL logs, statistics, dataset sizes, and actual queries—never pick an annotation simply because it is "faster" by rule of thumb.

## 7. Extension capabilities beyond entity annotations

Hibernate also provides numerous mechanisms beyond the core Jakarta Persistence contract:

| Capability | Hibernate example | Purpose and known limits |
|---|---|---|
| Session control | `Session`, `SessionFactory`, `StatelessSession` | Additional operations and distinct processing models; provider-specific |
| Advanced querying | HQL, Hibernate Criteria extensions, extra functions | Expresses queries standard JPQL does not cover; requires dialect checks |
| Data types | `@JdbcTypeCode`, Hibernate type system | Maps JSON and specialized types; depends on DB and type libraries |
| Fetch optimization | `@BatchSize`, `@Fetch`, batch fetching | Reduces round-trips under suitable conditions; must be measured |
| Second-level cache | Hibernate second-level cache with cache provider | Shares data across sessions when configured; requires consistency strategy |
| Statistics and monitoring | `SessionFactory.getStatistics()` and metrics integrations | Measures queries, entity loads, cache hits/misses; carries observation overhead |
| Events and interceptors | Event listeners, interceptors | Hooks into ORM lifecycle; easily creates deep coupling to internal lifecycle |
| Change history | Hibernate Envers and `@Audited` | Stores entity history via a separate module; needs audit tables and retention policy |
| Multi-tenancy | Tenant identifier, connection/provider integration | Partitions data access; choose strategy per architecture |
| Bytecode enhancement | Hibernate enhancement tooling | Adds tracking/lazy optimizations in some models; requires build setup |

### First-level cache and second-level cache are not the same

The **first-level cache** is the persistence context tied to each stateful `EntityManager`/`Session`; it is a foundational part of the entity management model. The **second-level cache** is an optional mechanism that can share data across sessions within the configured cache scope. Enabling the second-level cache does not automatically make all queries faster: you must decide which entities are suitable, eviction/invalidation policies, cache provider, concurrency strategy, and whether other applications write directly to the DB.

The **query cache** (if used) has its own mechanism and trade-offs; do not confuse it with the second-level entity cache. In particular, frequently changing data can turn caching into a liability rather than a benefit.

### Hibernate Envers is not `@Version`

JPA's `@Version` serves **optimistic locking**: detecting concurrent update conflicts on an entity. Envers is a separate **auditing module** capable of storing revisions for querying change history. For example, `@Audited` belongs to Envers and requires the corresponding dependency/configuration. The two tools solve different requirements: detecting write conflicts versus retaining history.

### Dialects handle SQL differences, but do not erase DB differences

Hibernate can generate SQL suited to the configured dialect and smooth over differences in pagination, column types, keys, functions, and statement syntax. Nevertheless, if an application uses JSON operators, full-text search, expression indexes, stored procedures, or proprietary SQL syntax, switching databases can still require changes to queries, schemas, and migrations. **Provider portability** and **database portability** are two distinct portability dimensions.

## 8. When to stay on the standard, and when to use extensions?

A useful rule of thumb: **start with the standard API to keep boundaries clean; use proprietary features when they solve an identified problem.** Not every dependency on Hibernate is bad. If a project has committed to Hibernate long term, a well-placed extension can be simpler and easier to operate than a complex homegrown workaround.

| Situation | Initial choice | Reason |
|---|---|---|
| CRUD, entity lifecycle, transactions, optimistic locking | JPA `EntityManager`, `@Entity`, `@Version` | The specification already provides a clear contract |
| Frequent natural-key lookups | Consider `@NaturalId` | Convenient Hibernate API, though a unique constraint is still needed |
| A property needs to be stored as JSON | Consider `@JdbcTypeCode(SqlTypes.JSON)` | Strong mapping support, though dialect- and version-dependent |
| Need a query expression absent from JPQL | HQL extension or native SQL | Trades portability for expressiveness and provider/DB coupling |
| Queries hit N+1 | `join fetch`/`EntityGraph` first, measure, then choose `@BatchSize` where appropriate | Choose based on actual data-loading patterns |
| Need consistent ORM soft delete | `@SoftDelete` if version and business rules fit | Must handle unique constraints, non-ORM SQL, and restoration |
| Need entity revision history | Envers or an intentional audit solution | An auditing requirement, not just entity synchronization |
| Large-volume processing with explicit writes | Consider `StatelessSession` | Avoids holding a large persistence context, trading off for a different workflow |

### Coupling can increase layer by layer

```text
Low Hibernate coupling
   |
   +-- Domain entities using Jakarta Persistence annotations
   |
   +-- Repositories/services calling standard EntityManager and JPQL
   |
   +-- A few entities with Hibernate mapping annotations
   |
   +-- Specific repositories unwrapping Session and using proprietary HQL
   |
   +-- System relying heavily on Hibernate events, cache, custom types,
       enhancement, and provider-specific behaviors
   |
High Hibernate coupling
```

The higher the coupling, the more costly switching providers tends to be. Yet low coupling **does not guarantee** you can swap providers merely by changing a dependency: lazy-loading behavior, DDL generation, query plans, flush ordering, data types, and performance still require real testing.

## 9. Keeping Hibernate usage boundaries clean in application architecture

A maintainable way to organize code is to have services work through business interfaces or `EntityManager`, while placing Hibernate-specific optimizations inside repository implementations.

```java
public interface ProductCatalog {
    List<Product> findAffordable(BigDecimal maximumPrice);
}
```

Standard JPA implementation:

```java
import jakarta.persistence.EntityManager;

public class JpaProductCatalog implements ProductCatalog {
    private final EntityManager em;

    public JpaProductCatalog(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<Product> findAffordable(BigDecimal maximumPrice) {
        return em.createQuery(
                "select p from Product p where p.price <= :max", Product.class)
            .setParameter("max", maximumPrice)
            .getResultList();
    }
}
```

When a specific HQL query is needed, an implementation can intentionally depend on Hibernate:

```java
import org.hibernate.Session;

public class HibernateProductCatalog implements ProductCatalog {
    private final EntityManager em;

    public HibernateProductCatalog(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<Product> findAffordable(BigDecimal maximumPrice) {
        Session session = em.unwrap(Session.class);
        return session.createSelectionQuery(
                "from Product p where p.price <= :max", Product.class)
            .setParameter("max", maximumPrice)
            .getResultList();
    }
}
```

The two implementations above deliberately illustrate the **dependency boundary**; this simple HQL query brings no automatic performance advantage. In a real project, a Hibernate-specific implementation is only warranted when there is a concrete reason, such as extended HQL constructs, filters, or native session operations that the standard API does not address well.

Architectural guidelines:

- Keep transaction boundaries at the service layer and align management with the framework.
- Do not pass an open `Session` or Hibernate proxies across public API/serialization boundaries and expect relationships to keep loading.
- Do not place SQL statements, dialect choices, or Hibernate session operations inside the domain model if they can stay in the infrastructure layer.
- Write integration tests against a **real database and provider** for specialized mappings/queries. In-memory mock databases are handy for learning, but do not reproduce every production DB behavior.
- Document required Hibernate versions when adopting newer annotations; avoid mixing `javax.persistence.*` and `jakarta.persistence.*` imports in code targeting a single library generation.

## 10. Common misconceptions

### "With Hibernate, there is no need to learn JPA"

In practice, Hibernate implements a great many core Jakarta Persistence concepts. Understanding entity states, persistence contexts, cascades, fetching, transactions, flushing, optimistic locking, and JPQL lets you explain Hibernate's behavior accurately. Learning only a handful of proprietary annotations without grasping entity lifecycle easily leads to update or query bugs.

### "`persist()` immediately executes SQL `INSERT`"

Not always. The provider can defer SQL until flush; ID generation strategies and other synchronization requirements can also cause SQL to execute earlier. What matters is understanding transactions and synchronization timing rather than predicting SQL counts from method call counts.

### "Using `FetchType.EAGER` eliminates N+1 errors"

`EAGER` expresses a requirement to load an association, not a guarantee that Hibernate will combine all queries into a single SQL statement. It can cause the application to load too much data and still trigger multiple queries. Optimization should begin from each use case and real dataset.

### "Once a tenant filter is enabled, every read/write path is isolated"

Filters are a session-scoped ORM mechanism, not a substitute for authorization checks and data isolation. Native SQL, key-based lookups, and non-ORM processing flows must be evaluated separately. Multi-tenant design requires end-to-end controls from authentication down to the database.

### "Having `@SoftDelete` immediately gives you a trash/restore system"

Soft delete is only one part of the workflow. Record restoration, data relationships, business-key uniqueness, hidden records in reports, and data purging must still be designed explicitly.

### "Hibernate supports many databases, so everything is portable"

An entity using plain `@Column` is generally more portable than one using `@Formula` with vendor-specific SQL functions, JSON columns with specialized expressions, or native queries. Evaluate three dimensions separately: **API/provider**, **schema/dialect**, and **business semantics**.

## 11. Practical scenario: adding extensions in a controlled way

Suppose an order management system using `EntityManager` needs three new features:

**Requirement A: find a product by `sku`.** First, create a unique constraint on the `sku` column and query using JPQL. If natural-key lookups occur frequently and Hibernate is a fixed provider, consider `@NaturalId` and its lookup API. Measure whether the extension actually helps.

**Requirement B: filter orders by tenant.** A straightforward solution is a `where o.tenantId = :tenantId` condition in each repository. If the system chooses `@Filter`, there must be a place that enables the filter properly on every session and integration tests verifying all sensitive access paths. Never let an incoming request arbitrarily dictate its own tenant.

**Requirement C: store flexible product attributes as JSON.** Consider `@JdbcTypeCode(SqlTypes.JSON)` and explicitly define supported databases, Java mappings, indexes, migrations, validation rules, and search strategies. If attributes require relational constraints or complex querying, a relational table model may be more suitable.

These three examples follow a shared decision flow:

```text
Business requirement
      |
      v
Can standard JPA/JPQL express it well?
      |                         |
     Yes                        No
      |                         |
Prefer standard        Evaluate Hibernate extension
                                |
                                v
                       Check version + dialect
                                |
                                v
                    Measure and run integration tests
                                |
                                v
                    Encapsulate coupling in proper layer
```

## 12. Takeaways and further reading

Hibernate plays **two roles simultaneously**: (1) executing the Jakarta Persistence contract and (2) offering a proprietary ORM toolkit beyond that contract. Thus, the key question is not "should we use JPA or Hibernate?" as an either/or choice. An application can **code against JPA and run on Hibernate**, selectively using Hibernate extensions where they add value.

Whenever you encounter a new feature, identify whether it belongs to `jakarta.persistence.*` or `org.hibernate.*`, understand its behavior within transactions and the persistence context, and check version support and database coupling. This approach lets the application benefit from Hibernate while keeping its structure understandable and adaptable.

Official documentation for checking version-specific behavior:

- [Jakarta Persistence — specifications and versions](https://jakarta.ee/specifications/persistence/).
- [Hibernate ORM User Guide 7.1](https://docs.hibernate.org/orm/7.1/userguide/html_single/): mapping, querying, fetching, session, caching, and extensions.
- [Hibernate ORM 7.1 Introduction](https://docs.hibernate.org/orm/7.1/introduction/html_single/): overview of JPA, Hibernate, sessions, and transactions.
- [Hibernate ORM Javadocs 7.1](https://docs.hibernate.org/orm/7.1/javadocs/): API signatures and semantics of specific classes and annotations.

> **Version note:** the examples favor modern Jakarta Persistence and Hibernate ORM; some APIs/annotations (`createSelectionQuery`, `@JdbcTypeCode`, `@SoftDelete`, `StatelessSession` features) do not exist or behave differently in older Hibernate versions. Always cross-check your project's actual documentation and dependencies before copying into production.
