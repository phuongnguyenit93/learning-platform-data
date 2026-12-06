# JPA Standard Scope and Provider Extensions

In a Java application using an ORM, developers commonly see annotations such as `@Entity`, `@OneToMany`, and the `EntityManager` API. These components do not persist data on their own: they define a **standard contract** for an ORM implementation to perform Java object-to-relational database mapping.

A key point to master in JPA architecture is distinguishing:

- **JPA / Jakarta Persistence standard**: describes APIs, annotations, entity management semantics, query mechanisms, and behaviors that implementations must follow.
- **JPA provider**: the software implementing that standard, such as Hibernate ORM or EclipseLink. The provider determines how SQL is generated, how the persistence context is managed, lazy loading, caching, and many optimization details.
- **Provider extensions**: APIs, annotations, configurations, and optimizations outside the standard JPA contract, typically working only with a specific provider.

A project can **use JPA** while also **relying on Hibernate-specific features**. There is nothing wrong with that, but it is an architectural decision that must be recognized to avoid false expectations about portability across providers.

## 1. Where does JPA sit in application architecture?

JPA is the common name for the *Java Persistence API*. In the current Jakarta EE ecosystem, the official name is **Jakarta Persistence**, and newer packages use the `jakarta.persistence` prefix. Older projects may use `javax.persistence`, so you must identify the appropriate API version when reading examples or adding dependencies.

Layer diagram:

```text
┌────────────────────────────────────────────────────────┐
│  Java Application                                      │
│  OrderService, CheckoutService, domain entities        │
└───────────────────────────┬────────────────────────────┘
                            │ calls standard API
                            ▼
┌────────────────────────────────────────────────────────┐
│  Jakarta Persistence API / JPA Contract                │
│  @Entity, @Id, EntityManager, JPQL, Criteria API       │
└───────────────────────────┬────────────────────────────┘
                            │ implemented by
                            ▼
┌────────────────────────────────────────────────────────┐
│  JPA Provider                                          │
│  Hibernate ORM / EclipseLink / compatible provider     │
│  SQL generation, identity map, dirty checking, ...     │
└───────────────────────────┬────────────────────────────┘
                            │ JDBC, dialect, driver
                            ▼
┌────────────────────────────────────────────────────────┐
│  Relational Database Management System                 │
│  PostgreSQL, MySQL, Oracle, SQL Server, ...            │
└────────────────────────────────────────────────────────┘
```

**The standard API is not synonymous with a provider.** Adding the `jakarta.persistence-api` dependency provides interfaces and annotations for compilation, yet by itself it is not an ORM engine capable of executing `persist()`. The application needs an actual JPA implementation along with an appropriate connection configuration.

**A provider is also not synonymous with a database.** Hibernate can connect to many kinds of RDBMSs via JDBC and dialects; PostgreSQL or MySQL is not a JPA provider. Compatibility between a provider and a database also depends on the driver version, SQL syntax, column types, and capabilities of each DBMS.

### Example path of an operation

The application calls:

```java
entityManager.persist(order);
```

JPA defines the semantics of transitioning a new entity into the managed state. The provider tracks that entity and performs the SQL operations required to synchronize data. SQL may be sent at `flush()`, before a query under certain conditions, or at commit. Statement batching, execution ordering, how auto-generated keys are retrieved, and other optimizations depend on the implementation and configuration.

Therefore, the `persist()` call is standard API, whereas the concrete SQL statements emitted are not part of the interface JPA promises will be identical across providers.

## 2. What does JPA standardize?

The standard describes **how the application interacts with the persistence layer** and shared semantics. Below are the major functional groups.

| Scope | Standard capability | Examples |
| --- | --- | --- |
| Entity definition | Mapping classes, properties, primary keys | `@Entity`, `@Table`, `@Id`, `@Column` |
| Relationship mapping | One-to-one, many-to-one, one-to-many, many-to-many | `@OneToOne`, `@ManyToOne`, `@OneToMany`, `@ManyToMany` |
| Data modeling | Embedded values, enums, converters, inheritance | `@Embeddable`, `@Embedded`, `@Enumerated`, `@Converter`, `@Inheritance` |
| Entity lifecycle | Create, find, update, delete, detach, merge | `EntityManager.persist()`, `find()`, `remove()`, `merge()` |
| Persistence context | Tracking managed entities and synchronizing state | `EntityManager`, `flush()`, `clear()`, `detach()` |
| Querying | JPQL, Criteria API, native queries via JPA interface | `createQuery()`, `CriteriaBuilder`, `createNativeQuery()` |
| Fetch planning | Fetch types, fetch joins, entity graphs | `FetchType.LAZY`, `JOIN FETCH`, `EntityGraph` |
| Transactions and concurrency | Transaction integration, lock modes, versioning | `EntityTransaction`, `LockModeType`, `@Version` |
| Entity events | Lifecycle callbacks and entity listeners | `@PrePersist`, `@PostLoad`, `@EntityListeners` |
| Second-level cache (interface) | APIs for controlling and specifying caching behavior | `EntityManagerFactory.getCache()`, `@Cacheable`, `SharedCacheMode` |

Some capabilities such as second-level caching and certain optimizations may be **optional, provider-dependent, or deployment-environment-dependent**. Having a standard API does not mean every provider has the same algorithms, the same performance, or supports all optional features identically.

### 2.1. Mapping entities and relationships

Model example using Java/Jakarta Persistence:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Version
    private long version;

    protected PurchaseOrder() {
        // No-argument constructor for JPA.
    }

    public Customer getCustomer() {
        return customer;
    }
}
```

`@Entity`, `@Table`, `@ManyToOne`, `@JoinColumn`, and `@Version` belong to the JPA standard. Their meaning is not tied to the name of a single provider. A provider must interpret these mappings according to the rules of the specification version it implements.

That **does not guarantee** every database shares the same identifier naming, auto-increment IDs, foreign keys, or data types. If the schema does not match the mapping, the application can still fail even when using only standard annotations.

### 2.2. Entity lifecycle management API

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 100L);
entityManager.persist(newOrder);
entityManager.remove(order);
entityManager.flush();
```

The application uses `EntityManager` instead of internal Hibernate or EclipseLink classes. The standard specifies entity states (new, managed, detached, removed), persistence context semantics, and primary operations.

A managed entity is normally tracked by the provider to synchronize changes to the database; the exact tracking mechanism may use snapshots, bytecode enhancement, or another technique. **Dirty checking is expected behavior under entity management semantics, not a separate API the application must call.**

One important note: `merge(detachedEntity)` returns a managed instance. You should not assume the detached object passed in becomes the managed object itself.

### 2.3. Relatively database-independent query language

JPQL expresses queries in terms of **entities and properties**, unlike SQL written against table/column names:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer " +
    "WHERE o.id >= :minId",
    PurchaseOrder.class
).setParameter("minId", 100L)
 .getResultList();
```

Here, `PurchaseOrder` and `customer` are entity class/property names, not the `purchase_orders` table or `customer_id` column. `JOIN FETCH` is **standard JPQL syntax**; how a provider translates the statement into SQL can vary.

JPA also standardizes the Criteria API, enabling structured query construction in Java rather than string concatenation:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq = cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

cq.select(root).where(cb.greaterThan(root.get("id"), 100L));

List<PurchaseOrder> result = entityManager.createQuery(cq).getResultList();
```

The Criteria API is standard; however, property names, data types, supported SQL functions, and query optimizations still affect practical portability. For stronger type checking, the static metamodel can be used.

### 2.4. Standard entity graphs and fetch plans

Not every way of optimizing relationship loading is a Hibernate extension. JPA includes entity graphs to describe relationships to load for a given use case.

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("customer");

Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph", graph
);

PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 100L, hints);
```

`EntityGraph` and the `jakarta.persistence.fetchgraph` hint are part of Jakarta Persistence. The provider still chooses the concrete SQL and must interpret the graph according to standard semantics.

Distinguish three aspects:

1. **Functional correctness:** whether the needed entities are loaded as requested.
2. **Standard semantic correctness:** whether the provider processes the graph/hint in compliance with the specification.
3. **Actual performance:** query count, `JOIN` types, row count, and memory used to load the graph.

The third aspect must be measured against the running provider and database.

## 3. What JPA does not guarantee will be identical

The JPA standard does not prescribe every operational detail of the ORM and RDBMS. Two applications with identical entities and JPQL can produce very different SQL or resource usage.

| Topic | Shared JPA contract | Provider / database-dependent part |
| --- | --- | --- |
| SQL generation | Standard query results and semantics | `JOIN` ordering, aliases, SQL pagination, subqueries, optimizations |
| Lazy loading | Fetch semantics described via mappings and queries | Proxies vs enhancement, batching, secondary bytecode behavior |
| Dirty checking | Managed entities synchronized per rules | Snapshot/enhancement mechanism, `UPDATE` statement optimizations |
| JDBC batching | No unified portable API to control batch details | Batch size, grouping of `INSERT`/`UPDATE`, statement ordering |
| Caching | `Cache` API and related metadata/settings | Cache provider, eviction policy, concurrency strategy, key format |
| Schema | Standard mapping metadata and schema generation mechanism | Concrete DDL, migrations, specialized indexes, data types, ID allocation strategies |
| Logging/metrics | No unified SQL logging system defined for all providers | Log categories, statistics, event hooks, tracing |
| DB-specific SQL capabilities | Native queries via standard API | JSON syntax, window functions, locking, index types, vendor stored procedures |
| Timeouts, hints | Certain hints and hint-passing mechanisms | Enforcement vs ignoring, DB/driver query cancellation behavior |
| Multi-tenancy | No single unified tenant discriminator config for all cases/providers | Tenant resolvers, filters, schema/database switching, cache scoping |

A syntactically valid JPQL expression can still hit provider or dialect limits when mapped to SQL for a particular DBMS. Portability must be tested across **provider version, database, driver, and configuration**.

### Native queries are an important intersection

Example:

```java
List<?> rows = entityManager.createNativeQuery(
    "SELECT * FROM purchase_orders WHERE id = ?"
).setParameter(1, 100L)
 .getResultList();
```

`createNativeQuery()` belongs to standard JPA. However, **the SQL inside does not become portable SQL merely by being sent through `EntityManager`**. If it uses `jsonb`, `ILIKE`, `UPSERT` syntax, or PostgreSQL-specific operators, moving to Oracle/MySQL may force rewriting the query.

Similarly, a project may use only standard JPA APIs yet still be heavily coupled to a database through native SQL, DDL, stored procedures, and specialized indexes.

## 4. What are provider extensions?

A JPA provider typically offers three groups of extensions:

- **Proprietary annotations or APIs** placed directly in application code.
- **Proprietary configuration properties** controlling optimizations, SQL dialects, caching, logging, schema handling, or transaction integration.
- **Additional query languages / hooks**, such as query syntax extensions, events, filters, or custom types not defined by the JPA specification.

These capabilities can be very useful when standard JPA cannot adequately express a requirement. The trade-off is that source code or behavior becomes tied to the provider and even to a specific **provider version**.

### 4.1. Hibernate example: batch fetching

JPA has no direct standard annotation equivalent to Hibernate's `@BatchSize`. When needing to reduce the number of queries loading lazy collections, an extension can be used:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.BatchSize;

@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @BatchSize(size = 32) // Hibernate-specific
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}
```

Idea: when the application sequentially accesses multiple uninitialized collections, Hibernate can load them in batches instead of issuing one query per collection. `size = 32` is a batching configuration hint; the actual SQL statement count still depends on loading patterns, caching, and pending collections.

Switching providers to EclipseLink raises two issues:

1. The `org.hibernate.annotations.BatchSize` annotation is not part of Jakarta Persistence. The source code depends on Hibernate artifacts to compile.
2. EclipseLink has no obligation to understand this annotation or apply the same batch fetching algorithm.

This example illustrates a **source-code-level extension**, distinct from merely configuring a property in a deployment file.

### 4.2. EclipseLink example: batch fetching via proprietary API

EclipseLink provides batch fetching with its own annotation, such as:

```java
import org.eclipse.persistence.annotations.BatchFetch;
import org.eclipse.persistence.annotations.BatchFetchType;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchFetch(BatchFetchType.IN) // EclipseLink-specific
private List<OrderLine> lines = new ArrayList<>();
```

Both providers solve the problem of batch-loading relationships, yet **they do not share a common JPA annotation**, and their implementation strategies do not completely overlap.

Do not treat these two annotations as one-to-one translations guaranteeing identical performance. When changing providers, you must re-evaluate fetch strategies and measure actual SQL.

### 4.3. Hibernate example: accessing the Session API

When capabilities unavailable on `EntityManager` are needed, Hibernate allows obtaining the native session:

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
// From here on, the code uses Hibernate APIs outside standard JPA.
```

`EntityManager.unwrap(Class<T>)` is a **standard JPA method**. However, the `Session` type requested by the code is a **Hibernate-specific API**. On another provider, unwrapping to Hibernate `Session` may not be supported.

Conversely, if code accepts only `EntityManager` and avoids casting to a native session, the provider dependency surface remains thinner. When extensions are unavoidable, keep them isolated in a dedicated infrastructure layer.

### 4.4. Standard hints vs. proprietary hints

JPA provides `setHint()` for queries. **The hint name determines** whether the hint is standard or provider-specific.

```java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

// Hint named in the Jakarta Persistence namespace.
query.setHint("jakarta.persistence.query.timeout", 2000);

// Example of a Hibernate-specific hint:
query.setHint("org.hibernate.readOnly", true);
```

The timeout hint is in milliseconds per the Jakarta Persistence contract; actual timeout enforcement may be constrained by the database, JDBC driver, and provider. The `org.hibernate.readOnly` hint carries Hibernate-specific semantics, not a universal standard across implementations.

By design of the JPA API, unrecognized hints may be ignored. Therefore, do not rely solely on the application starting up cleanly to conclude a hint took effect. Verify actual configuration and runtime behavior.

## 5. Distinguishing JPA extensions from technologies at other layers

In the Java persistence ecosystem, similar names easily lead to misunderstandings.

| Component | Role | Part of the JPA standard? |
| --- | --- | --- |
| **Jakarta Persistence** | ORM/persistence specification and API | **Yes** |
| **Hibernate ORM** | A JPA implementation with extension APIs | Provider, not the specification itself |
| **EclipseLink** | A JPA implementation with its own extensions | Provider, not the specification itself |
| **Spring Data JPA** | Repository and query abstraction layer over JPA | **No**; a Spring library |
| **Spring `@Transactional`** | Transaction coordination via Spring | **No**; belongs to Spring transaction management |
| **Jakarta Transactions (JTA)** | Coordinated transaction API integrating with JPA | Separate standard, not identical to JPA |
| **Bean Validation** | Bean constraints such as `@NotNull`, `@Size` | Separate standard, integrable with JPA |
| **Flyway / Liquibase** | Database migration management | **No** |
| **JDBC** | SQL communication with databases | Separate Java standard, used by providers |

For example, the following repository interface belongs to **Spring Data JPA**, not the JPA specification:

```java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
    List<PurchaseOrder> findByCustomerId(Long customerId);
}
```

Methods such as `save()`, `findByCustomerId()`, query derivation from method names, and Spring Data's `@Query` annotation are utilities from that library. `EntityManager.persist()` is directly part of the standard JPA API.

A Spring Boot application typically uses Spring Data JPA, Jakarta Persistence, and Hibernate ORM together. To diagnose bugs or assess portability, you must identify **which layer** a feature belongs to.

## 6. Standard configuration vs. provider-specific configuration

### 6.1. Standard persistence unit

In a Java SE environment, a persistence unit can be declared in `META-INF/persistence.xml` and bootstrapped via standard APIs:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.0">
    <persistence-unit name="shopPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.domain.PurchaseOrder</class>
        <class>com.example.domain.Customer</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/shop"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="shop_app"/>
        </properties>
    </persistence-unit>
</persistence>
```

The example omits a password because supplying credentials belongs to deployment configuration. DTD/schema, XML namespace, attributes, and property names must match the Jakarta Persistence version used by the project. If container/JTA transaction management is needed, the transaction type and datasource configuration will differ.

Java side:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("shopPU");

EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();
    PurchaseOrder order = em.find(PurchaseOrder.class, 100L);
    em.getTransaction().commit();
} finally {
    em.close();
    emf.close();
}
```

`Persistence`, `EntityManagerFactory`, `EntityManager`, and `EntityTransaction` are standard APIs. Here `getTransaction()` is used for **resource-local transactions**; in a JTA/container-managed environment, applications normally do not start transactions directly with this method.

The application must still have a JPA provider on the runtime classpath. If multiple providers are present, configure/select the provider explicitly; if you only change one configuration line while code imports `org.hibernate.Session` or `@BatchSize`, switching providers is incomplete.

### 6.2. Proprietary properties can strongly affect performance

An example of Hibernate-specific configuration:

```properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.show_sql=false
```

These properties are not standardized by Jakarta Persistence. Their actual effect depends on the Hibernate version, JDBC driver, ID generation strategy, and operation types. Other providers may use different property names or lack a direct equivalent.

Some properties with the `jakarta.persistence.*` namespace are standard, such as JDBC and schema generation settings. Other properties passed through the same configuration mechanism with `hibernate.*` or `eclipselink.*` namespaces are extensions. **Where a property is placed does not automatically make it standard.**

### 6.3. How providers choose to emit SQL

Given the same `@ManyToOne` or `@GeneratedValue`, Hibernate and EclipseLink can:

- Generate different aliases and `JOIN` structures.
- Choose different valid SQL strategies to load relationships.
- Have different batching, caching, enhancement, and proxy mechanisms.
- Generate different DDL when using schema generation features.
- Support dialect-specific SQL types, functions, or hints.

Do not write business logic depending on an unguaranteed ordering of emitted SQL or internal provider query counts. If performance guarantees are needed, turn them into measurable requirements verified by integration tests.

## 7. "In the standard" differs from "guaranteed fully portable"

A feature can use standard APIs and still have environmental constraints.

### 7.1. `@GeneratedValue` and ID strategies

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

`@GeneratedValue` and `GenerationType` belong to JPA. However, `IDENTITY` relies on the database's identity generation capability and can affect how the provider batches `INSERT` statements into JDBC batches. `SEQUENCE` requires a database and schema supporting suitable sequences. Changing databases can necessitate changing ID generation strategies and schema migrations.

### 7.2. `@Version` and optimistic locking

```java
@Version
private long version;
```

`@Version` is standard. It provides optimistic locking for managed entities. Nonetheless, column types, query counts, conflict detection timing, and the impact of SQL updates outside JPA may require separate configuration or control. A SQL script updating rows without maintaining the `version` column can break the locking mechanism's assumptions.

### 7.3. Lazy/eager and performance

`FetchType.LAZY` and `FetchType.EAGER` are JPA elements. However:

- `LAZY` has deferred-loading semantics and is not necessarily a guarantee that every provider defers loading identically.
- `EAGER` requires the necessary data to be loaded, **not necessarily via a single SQL JOIN**.
- Proxy styles, bytecode enhancement, query batching, and caching mechanisms can differ across providers.
- Once the persistence context is closed, accessing unloaded lazy data may fail depending on provider and circumstances.

Thus, **annotation-level fetch strategy** and **per-use-case data fetching plan** are two related yet distinct levels of decisions.

### 7.4. DDL and migrations

JPA has mapping metadata and schema generation mechanisms, useful for learning environments or prototypes. However, JPA does not replace full database migration management when releasing applications:

- Adding or altering columns may require transforming legacy data.
- Indexes, constraints, partitioning, and triggers may require custom DDL.
- Data types such as JSON, full-text search, vector, or spatial types are often database-dependent.
- Production systems require ordered, controlled migration processes with appropriate rollback strategies.

Flyway or Liquibase is typically used for migrations because schema lifecycle management is a broader problem than standard ORM functionality.

## 8. Designing code to control provider dependencies

The practical goal is not necessarily "never use extensions", but rather **clearly knowing dependency points and limiting their blast radius**.

### 8.1. Keeping business logic dependent on stable interfaces

For example, a service only needs an operation to find orders by criteria:

```java
public interface OrderLookup {
    List<PurchaseOrder> findForCustomer(long customerId);
}

public class CheckoutService {
    private final OrderLookup orders;

    public CheckoutService(OrderLookup orders) {
        this.orders = orders;
    }

    public void checkout(long customerId) {
        List<PurchaseOrder> customerOrders =
            orders.findForCustomer(customerId);
        // Business logic in Java.
    }
}
```

The infrastructure layer implements it using standard `EntityManager`:

```java
public class JpaOrderLookup implements OrderLookup {
    private final EntityManager em;

    public JpaOrderLookup(EntityManager em) {
        this.em = em;
    }

    @Override
    public List<PurchaseOrder> findForCustomer(long customerId) {
        return em.createQuery(
            "SELECT o FROM PurchaseOrder o " +
            "WHERE o.customer.id = :customerId",
            PurchaseOrder.class
        ).setParameter("customerId", customerId)
         .getResultList();
    }
}
```

If provider-specific optimizations are needed, keep customizations inside the infrastructure implementation. That way, business logic does not import Hibernate `Session` directly or know proprietary query hint names.

### 8.2. Avoiding overuse of `unwrap()`

For a specific provider, `unwrap()` is very handy for accessing advanced APIs, but the more business classes call `unwrap(Session.class)`, the higher the cost of switching providers or upgrading versions.

Design direction:

```text
Application / Domain
        │
        ▼
   Repository interface
        │
        ▼
JPA adapter (EntityManager, JPQL)
        │
        ├── Prefer standard features
        └── Provider-specific adapter if truly needed
                    │
                    ▼
                 Hibernate
```

This reduces dependency sprawl rather than guaranteeing you can swap ORM providers without touching any code or configuration.

### 8.3. Documenting why extensions are used

Every significant extension should answer:

1. **What problem** was not solved well enough by standard JPA?
2. **Which provider and version** supplies the feature?
3. **What impact** occurs when switching providers or upgrading versions?
4. **How is it measured** that the feature actually improves performance or meets requirements?
5. **What is the alternative** if the extension is changed or removed?

For example: using Hibernate `@BatchSize(size = 32)` to reduce N+1 queries when an admin page renders 50 orders with their order lines. Technical documentation should record query counts, total query duration, and before/after test datasets, rather than assuming adding an annotation is always better.

## 9. Comparing approaches to the same problem

Problem: an admin UI needs to display **a list of orders and customer names**.

### Approach A: using standard JPQL

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer " +
    "WHERE o.status = :status",
    PurchaseOrder.class
).setParameter("status", OrderStatus.CREATED)
 .getResultList();
```

**Pros:** uses standard JPA `JOIN FETCH` syntax; the query clearly expresses the relationship to load. Works across compatible providers.

**Cons:** you must watch row count, loaded data volume, page size, and the database execution plan. Using `JOIN FETCH` with collections and pagination requires special care because it can produce multiple rows per root entity.

### Approach B: using provider-specific batch fetching

Keep the relationship lazy and use Hibernate `@BatchSize` or a provider equivalent for grouped loading.

**Pros:** can reduce query count when business flows read many lazy relationships without wanting a fetch join on the root query.

**Cons:** provider-dependent; how providers batch and generate SQL can differ; does not guarantee a single query; code and behavior must be retested when changing providers.

### Approach C: DTO projection via standard JPQL

If the screen only needs the ID and customer name, you can avoid loading the full entity graph:

```java
public record OrderRow(Long id, String customerName) {}

List<OrderRow> rows = em.createQuery(
    "SELECT NEW com.example.OrderRow(o.id, o.customer.fullName) " +
    "FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    OrderRow.class
).setParameter("status", OrderStatus.CREATED)
 .getResultList();
```

The `SELECT NEW` constructor expression is a standard JPQL feature. `OrderRow` must have a constructor accepting matching types and field count; this example uses a Java record with its canonical constructor.

**Pros:** represents the exact data needed for return; typically reduces the amount of entity state the provider must manage.

**Cons:** DTOs are not managed entities, so they cannot be used as entities for dirty checking or `persist()`. Specific projections must be written for each output shape.

No single solution fits every use case. The JPA standard provides general tools; providers add optimizations tailored to specific workloads.

## 10. When should extensions be used?

| Need | Consider first in standard JPA | When an extension may be justified |
| --- | --- | --- |
| Loading relationships needed for a screen | `JOIN FETCH`, `EntityGraph`, DTO projection | Batch fetching, subselect fetching, proprietary fetch tuning |
| Saving many records | Properly scoped transactions, `persist()`, deliberate `flush()` | JDBC batching, ordered inserts, batch statistics |
| Concurrency control | `@Version`, `LockModeType` | Specialized locks and concurrency strategies when required |
| Domain value types | `@Embeddable`, `AttributeConverter` | Custom JDBC/SQL types, specialized JSON/spatial support |
| Complex queries | JPQL, Criteria API, projections, native queries | HQL extensions, SQL function integration, proprietary query hints |
| Caching | `@Cacheable`, `Cache` API, standard cache modes | Cache region settings, concurrency strategies, cache providers |
| Performance inspection | Application-layer metrics, database SQL logs | Provider statistics, event listeners, metrics extensions |
| Multi-tenancy | Explicit schemas and tenant boundaries in app/DB | Proprietary multi-tenancy APIs if matching the model |

Start from **required semantics**, identify a measurable issue, and only then choose an extension. If the requirement is merely displaying two columns, a DTO projection can solve it more simply than configuring multiple cache and fetch strategy layers.

If requirements strictly mandate specialized database features, using extensions or native SQL can be justified. Maintenance scope must then cover the provider, database, and upgrade path.

## 11. Technical cost of switching providers

Suppose an application currently runs on Hibernate and wants to migrate to EclipseLink. Considerations include:

1. **Dependencies and bootstrap:** corresponding JPA provider implementation, provider selection, `persistence.xml` or Spring configuration.
2. **Standard mappings:** entity classes, primary keys, converters, inheritance, embedded values, entity graphs, and lifecycle callbacks.
3. **Proprietary annotations:** `@BatchSize`, `@Filter`, custom types, or annotations imported directly from `org.hibernate.*`.
4. **Native APIs and queries:** `Session`, HQL extensions, `org.hibernate.*` query hints, database-dependent native SQL.
5. **Configuration:** dialects, JDBC batching, caching, multi-tenancy, enhancement, logging, schemas.
6. **Runtime behavior:** lazy loading, transactions, flush timing, locking, caching, N+1 patterns, query counts, and actual exceptions.
7. **Testing:** integration tests for read/write operations, transactions, concurrency, constraints, and key queries on the target database.

Switching providers is not just changing a dependency name. Code that compiles with purely JPA annotations does not prove the system will preserve identical performance and edge-case behavior.

### Portability should be understood across multiple levels

- **Source code portability:** code imports only `jakarta.persistence.*` and general Java APIs.
- **Mapping/query portability:** entity mappings, JPQL, and Criteria use only standardized constructs.
- **Runtime portability:** how the provider implements features meets business requirements accurately.
- **Database portability:** schemas, data types, DDL, native SQL, and transactions fit the new DBMS.
- **Operational portability:** batching, caching, logging, metrics, and deployment settings are reconfigured appropriately.

A project may achieve the first level while lacking subsequent levels. Therefore, assessing portability must rely on the real runtime environment, not just counting Hibernate imports.

## 12. Versions and compatibility

An important architectural factor is **three related but non-identical version lines**:

```text
Jakarta Persistence API Version
                  │  provider must be compatible
                  ▼
Hibernate ORM / EclipseLink Version
                  │  driver and dialect support
                  ▼
Database / JDBC Driver Version
```

Do not mix arbitrarily:

- Legacy JPA code importing `javax.persistence.*` with an implementation supporting only the `jakarta.persistence.*` namespace, or vice versa.
- A Jakarta Persistence API version newer than the capabilities implemented by the provider.
- Hibernate extensions copied from one version's guide into an artifact of a different Hibernate version.
- Dialects/drivers lacking support for the database version or column types in use.

Migrating namespaces from `javax` to `jakarta` is not just renaming in examples; dependencies, the provider, and related framework libraries must all align. Reading documentation for the **exact version in use** is especially critical when handling extension APIs not bound by the JPA standard.

When consulting documentation, categorize sources:

| Documentation type | Read when needing |
| --- | --- |
| Jakarta Persistence specification and API Javadoc | Standard contract, annotations, lifecycle, JPQL |
| Version-matched Hibernate ORM/EclipseLink guide | Proprietary configuration, extension annotations, runtime behavior |
| JDBC driver and database docs | SQL, column types, locks, performance, transactions |
| Spring/Spring Data docs if used | Transaction boundaries, repository abstraction, integration |

These documentation sources answer different questions. Do not take behavior described in a Hibernate guide and present it as a guarantee of the entire JPA standard.

## 13. Practical scenario: distinguishing standard from extension

Consider an optimization proposal for an order list:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    @org.hibernate.annotations.BatchSize(size = 20)
    private List<OrderLine> lines;

    @Version
    private long version;
}
```

The elements are classified as follows:

| Element | Classification | Consequence |
| --- | --- | --- |
| `@Entity`, `@Id` | Standard JPA | Compliant providers must understand them |
| `@ManyToOne`, `@OneToMany` | Standard JPA | Standard relationship mapping semantics |
| `FetchType.LAZY` | Standard JPA | Must understand the provider's lazy execution mechanism |
| `@Version` | Standard JPA | Used for optimistic locking |
| `@BatchSize` | Hibernate extension | Ties source code to a Hibernate annotation |
| `size = 20` | Extension parameter | Batching effectiveness depends on environment |

Suppose we then add:

```java
entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o JOIN FETCH o.customer",
    PurchaseOrder.class
).getResultList();
```

`JOIN FETCH` is standard JPQL, whereas `@BatchSize` remains a Hibernate-specific configuration. Both techniques can coexist in the same use case while addressing different data loading segments: the customer is requested alongside the order, while the `lines` collection can be batch-loaded if accessed later while still lazy.

If a team member says "this entire example is standard JPA", that statement is inaccurate. Most of the mapping and query is standard, yet the batch fetching strategy depends on Hibernate.

### Applied questions

1. Why does code calling `EntityManager.unwrap(Session.class)` include a standard JPA method yet remain coupled to Hibernate as a whole?
2. Why is `createNativeQuery()` a standard method while the SQL executed inside may not be portable?
3. If a use case suffers from N+1 when loading customers, must `@BatchSize` be used immediately or can `JOIN FETCH`/`EntityGraph` solve it?
4. When changing databases while keeping Hibernate, what still needs verification outside JPA code?
5. If Hibernate and EclipseLink both implement the same API, does that guarantee identical SQL query counts and speed?

These questions help evaluate **the standard's commitment boundaries** and **provider implementation decisions**, rather than merely memorizing annotation names.

## Conclusion

**JPA/Jakarta Persistence standardizes how Java applications describe entities, manage persistence lifecycles, and execute queries under a shared contract.** Hibernate ORM, EclipseLink, and other providers are implementations of that contract that also supply extra APIs, annotations, and configuration options for real-world needs.

Using standard JPA features reduces direct coupling to a single ORM provider, yet does not automatically guarantee identical SQL, performance, or database behavior. Extensions often help solve specialized issues such as batching, custom types, or multi-tenancy, in exchange for requiring explicit management of dependencies and upgrade risks.

When reading persistence code, ask three things: **"Is this a Jakarta Persistence contract, a provider-specific feature, or an external framework/database feature?"**, **"If we switch providers or upgrade versions, what must be re-verified?"**, and **"Is there a standard API approach sufficient for the requirement before reaching for an extension?"**. Seeing these three boundaries clearly is the foundation for designing a persistence layer that is easy to understand, verify, and maintain.
