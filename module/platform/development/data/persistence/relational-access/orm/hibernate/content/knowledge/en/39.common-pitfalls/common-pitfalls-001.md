# Confusing Hibernate with Jakarta Persistence or Spring Data JPA

In a Spring Boot project, you may see `@Entity`, `@OneToMany`, `EntityManager`, `Session`, `JpaRepository`, `@Query`, and `@Transactional` appear within the same feature. Because these components are often used side by side, many people refer to all of them as "Hibernate", or assume that Spring Data JPA is Hibernate itself. That terminology easily causes confusion about responsibilities, especially when choosing dependencies, reading documentation, troubleshooting errors, writing queries, or upgrading versions.

Three layers must be distinguished:

1. **Jakarta Persistence** is the standard Java specification and API for object-relational persistence: entity lifecycle, `EntityManager`, mapping annotations, JPQL, Criteria, and transaction integration contracts.
2. **Hibernate ORM** is a popular persistence provider/implementation of Jakarta Persistence, while also providing many of its own APIs and extensions such as `Session`, HQL extensions, `@Filter`, `@SQLRestriction`, `@SoftDelete`, and provider-specific mechanisms.
3. **Spring Data JPA** is a repository abstraction within the Spring ecosystem. It builds repository interfaces, query derivation, projections, specifications, and transaction/exception translation integration on top of a Jakarta Persistence provider. It commonly uses Hibernate as the provider in Spring Boot, but it is not Hibernate itself.

~~~text
Application / Service / Domain
          |
          v
Spring Data JPA (optional repository abstraction)
          |
          v
Jakarta Persistence API
  EntityManager / JPQL / Criteria / mappings
          |
          v
Persistence Provider
  Hibernate ORM (or another provider)
          |
          v
JDBC Driver
          |
          v
Relational Database
~~~

**Core principle:** The specification defines the contract; the provider implements the contract and may extend it; the repository framework provides a way to organize data access at the application level. Just because APIs share similar names or are used together does not mean they belong to the same layer.

> **Scope:** Java 17+, Jakarta Persistence 3.x, Hibernate ORM 6.x, Spring Framework 6.x, and Spring Data JPA in the Spring Boot 3.x ecosystem serve as the illustrative context. Older versions may use `javax.persistence` and different integration APIs. Verify the dependency compatibility of the exact Spring Boot/Hibernate/Spring Data release rather than mixing versions arbitrarily.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish specification, API, implementation/provider, and repository abstraction.
2. Identify which annotation/API belongs to Jakarta Persistence, Hibernate, or Spring Data JPA.
3. Understand why `EntityManager` is not synonymous with Hibernate `Session`.
4. Distinguish standard JPQL, Hibernate HQL, and native SQL.
5. Know that `JpaRepository` relies on a JPA provider rather than being an independent ORM.
6. Understand transaction boundaries when combining Spring `@Transactional`, repository methods, and Hibernate flush/commit.
7. Avoid mixing `javax.persistence` with `jakarta.persistence`.
8. Read the right documentation, dependencies, and version compatibility matrices.
9. Know when to use standard APIs and when to use Hibernate extensions or Spring Data features.
10. Diagnose errors at the right layer and write tests that reflect the actual contract.

## 2. Three Concepts at Different Layers

| Component | Nature | Typical examples |
|---|---|---|
| Jakarta Persistence | Standard specification + API | `EntityManager`, `@Entity`, JPQL, Criteria |
| Hibernate ORM | Persistence provider + ORM framework | `Session`, HQL, Hibernate annotations, dirty checking implementation |
| Spring Data JPA | Spring repository abstraction | `JpaRepository`, derived queries, `@Query`, projections, Specifications |

A project typically uses all three:

- Source code may import `jakarta.persistence.EntityManager`.
- Spring Data JPA creates repository proxies and calls the persistence infrastructure.
- Hibernate implements `EntityManager` and emits SQL through JDBC.
- The database executes the SQL and returns results.

There is no conflict in using all three; the problem is **attributing a behavior to the wrong layer**.

## 3. Jakarta Persistence Is a Specification

Jakarta Persistence (formerly Java Persistence API/JPA) defines the contract for persistence in Java enterprise applications.

It defines concepts such as:

- Entities and entity identity.
- Mapping annotations.
- Persistence context.
- `EntityManager` and lifecycle operations.
- JPQL and Criteria API.
- Relationships, cascading, and fetch types.
- Locking/versioning.
- Persistence unit/provider integration.
- Certain transaction and cache contracts.

A specification does not connect to a database or execute SQL on its own. An application needs a **provider** that implements that API.

The specification documentation describes the standard behavior that a compliant provider must satisfy. If a behavior only appears in Hibernate Javadocs, it should not be called a "JPA standard" if it is not part of the Jakarta Persistence spec.

## 4. Hibernate ORM Is a Persistence Provider

Hibernate ORM implements the Jakarta Persistence interfaces and provides an ORM engine.

It handles:

- Mapping Java objects to relational tables.
- Persistence Context/Session implementation.
- Entity hydration and dirty checking.
- Dialect-specific SQL generation.
- Flush/action queue.
- JDBC integration.
- Caching integration.
- HQL query engine and extensions.
- Provider-specific annotations, APIs, and events.

When using Hibernate as the provider, calling:

~~~java
EntityManager entityManager = ...;
~~~

usually still uses Hibernate underneath if the persistence unit is configured with Hibernate. However, `EntityManager` is a Jakarta Persistence API; it does not become a Hibernate API just because the provider is Hibernate.

## 5. Spring Data JPA Is a Repository Abstraction

Spring Data JPA helps define repository interfaces:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    List<Order> findByStatus(OrderStatus status);

    Optional<Order> findByOrderNumber(String orderNumber);
}
~~~

You declare methods; Spring Data creates the implementation/proxy and uses Jakarta Persistence to execute queries.

Spring Data JPA does not define an alternative entity lifecycle to replace JPA. It relies on `EntityManager`, the persistence provider, the transaction manager, and the application's database configuration.

If Hibernate is the provider, the call path typically looks like:

~~~text
Controller
  -> Application Service
      -> OrderRepository proxy
          -> Spring Data JPA repository implementation
              -> EntityManager (Jakarta Persistence API)
                  -> Hibernate provider
                      -> JDBC
                          -> Database
~~~

## 6. The Name "JPA" in Spring Data JPA Does Not Mean the Provider Is Hibernate

Spring Data JPA is designed around Jakarta Persistence. The provider can be Hibernate or another compatible implementation, depending on configuration and dependencies.

Therefore:

- `JpaRepository` is not `HibernateRepository`.
- Spring Data JPA's `@Query` is not a Hibernate annotation.
- `EntityManager` is not `Session`.
- A specification-compliant JPQL query generally has better portability than an HQL-specific query.
- A Hibernate extension can be used in a Spring Data JPA application, but that is a provider-specific choice.

If you switch providers, parts that rely on Hibernate-specific behavior may need to change; the repository abstraction does not erase differences between providers.

## 7. Dependency Example in Spring Boot

In Spring Boot 3.x, dependencies are typically declared via a starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

The Data JPA starter pulls in the required Spring Data JPA components and a default provider managed by Spring Boot's dependency management, usually Hibernate ORM.

Do not manually add an arbitrary Hibernate version just because you want to "use a newer Hibernate." The Spring Boot BOM manages a compatible set of versions. If you override the provider version, you must verify compatibility across Spring Data, Jakarta Persistence API, bytecode enhancement, dialect, and driver.

With Maven, the same principle applies: use the Spring Boot parent/BOM and only override versions when you have a clear reason and a verified compatibility matrix.

## 8. Why Shouldn't Versions Be Mixed Arbitrarily?

A runtime involves many related dependencies:

~~~text
Spring Boot
  |
  +-- Spring Framework
  +-- Spring Data JPA
  +-- Jakarta Persistence API
  +-- Hibernate ORM
  +-- Hibernate bytecode/enhancement components
  +-- JDBC driver
  +-- Transaction manager
~~~

A version mismatch can cause:

- `NoSuchMethodError`.
- `ClassNotFoundException`.
- `NoClassDefFoundError`.
- Linkage errors.
- Missing annotations/APIs.
- Different behavior between compile time and runtime.
- Incompatible Boot auto-configuration.

When encountering errors, inspect the dependency tree and BOM before adding a JAR manually. Do not fix errors by pulling an arbitrary version of `jakarta.persistence-api` into the runtime if the provider already manages that dependency.

## 9. javax.persistence and jakarta.persistence

Before Jakarta EE 9, the JPA API used the package:

~~~java
import javax.persistence.Entity;
import javax.persistence.EntityManager;
~~~

Starting with Jakarta Persistence, the package changed to:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityManager;
~~~

This is a major namespace change across the Java EE/Jakarta EE ecosystem. It is not merely renaming a dependency; bytecode references and libraries must be compatible with the corresponding namespace.

Common contexts:

| Stack | Commonly used namespace |
|---|---|
| Spring Boot 2.x + Hibernate 5.x | `javax.persistence` |
| Spring Boot 3.x + Hibernate 6.x | `jakarta.persistence` |
| Spring Boot 4.x / newer stacks | According to the Jakarta namespace and corresponding compatibility matrix |

This table is a historical/common orientation, not a substitute for release notes of each version. Hibernate 5.6 had Jakarta artifacts/variants during the transition period; do not lump every Hibernate 5.x version into a single absolute rule.

## 10. Do Not Mix Two Namespaces in the Same Persistence Model

Mistake:

~~~java
import javax.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {
    @Id
    private Long id;
}
~~~

These annotations can be two different classes even though their simple names match. The provider may fail to recognize the mapping as expected or throw compatibility errors at runtime.

When migrating:

1. Choose a compatible stack version.
2. Update imports consistently.
3. Upgrade integrated libraries to the same namespace.
4. Check validation/provider/transaction APIs.
5. Run compilation and integration tests against a real database.
6. Do not keep two persistence APIs in parallel just to "make it compile" if the runtime does not support them.

## 11. Which Annotations Belong to Jakarta Persistence?

Examples of standard annotations:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import jakarta.persistence.Id;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Column;
import jakarta.persistence.OneToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.FetchType;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Version;
import jakarta.persistence.Enumerated;
import jakarta.persistence.EnumType;
~~~

These annotations describe mapping and lifecycle according to the specification.

Example:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Version
    private long version;
}
~~~

Hibernate is the provider that executes that mapping, but the annotation contract belongs to Jakarta Persistence.

## 12. Which Annotations Belong to Hibernate?

Some provider-specific examples:

~~~java
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.SQLRestriction;
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.BatchSize;
import org.hibernate.annotations.Formula;
~~~

These annotations extend Hibernate's mapping/query capabilities and are not automatically portable to another provider.

Example:

~~~java
@Entity
@SQLRestriction("deleted = false")
public class Document {
    @Id
    private Long id;
}
~~~

`@SQLRestriction` is Hibernate-specific; another JPA provider is not required to understand this annotation.

If the application uses extensions, document the provider requirement in architecture/dependency docs and test when upgrading Hibernate.

## 13. Which Annotations Belong to Spring Data JPA?

Examples:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.domain.Specification;
~~~

`@Query` here is a Spring Data JPA annotation, even though the string content is usually JPQL:

~~~java
@Query("""
    select o
    from Order o
    where o.status = :status
    """)
List<Order> findOrders(@Param("status") OrderStatus status);
~~~

Spring Data reads the annotation, creates the query through the persistence infrastructure, and Hibernate executes it if Hibernate is the provider.

Do not confuse `org.springframework.data.jpa.repository.Query` with the HQL engine API or the Jakarta Persistence `Query` interface.

## 14. EntityManager and Session

Jakarta Persistence:

~~~java
EntityManager entityManager;
~~~

Hibernate:

~~~java
Session session;
~~~

`EntityManager` is the standard interface. Hibernate `Session` is Hibernate's native API and provides corresponding functionality along with many extensions.

When using the Hibernate provider, you can unwrap it:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

Or check provider-specific access through the appropriate API. `unwrap()` is the explicit way to transition from the abstraction to the provider API.

Do not cast directly to an internal Hibernate implementation class from `EntityManager`; implementation classes can change between versions.

## 15. Use EntityManager When Portability Is Needed

Standard example:

~~~java
@Transactional
public void renameCustomer(Long id, String name) {
    Customer customer = entityManager.find(Customer.class, id);

    if (customer == null) {
        throw new CustomerNotFoundException(id);
    }

    customer.setName(name);
}
~~~

Operations such as `find`, `persist`, `remove`, `flush`, `clear`, `detach`, and `merge` are Jakarta Persistence APIs.

If the application only needs standard contracts, using `EntityManager` helps reduce direct coupling to Hibernate. However, the provider still determines SQL, dialect, and certain implementation behaviors.

Portability does not mean every database/query plan is identical; it only limits the degree of dependency on provider-specific APIs.

## 16. Use Session When Hibernate-Specific Features Are Needed

HQL/Session API example:

~~~java
Session session = entityManager.unwrap(Session.class);

List<Order> orders = session.createSelectionQuery(
    "from Order o where o.status = :status",
    Order.class
)
.setParameter("status", OrderStatus.PENDING)
.getResultList();
~~~

Hibernate `Session` has its own APIs for:

- HQL selection/mutation queries.
- Scrollable results.
- Filters.
- Stateless sessions.
- Hibernate-specific lock/fetch/cache controls.
- Session event and statistics integration.

There is no reason to unwrap `Session` for every simple CRUD query. Only use it when a specific feature requires the Hibernate API or when the project architecture intentionally commits to Hibernate.

## 17. How Are JPQL and HQL Related?

**JPQL** is the query language defined by the Jakarta Persistence specification. It queries the entity model, not SQL tables/columns directly.

**HQL** is Hibernate Query Language. Hibernate supports HQL and in modern versions extends/updates language features; JPQL is an important subset/compatibility target in applicable cases.

Common JPQL example:

~~~java
select o
from Order o
where o.status = :status
order by o.createdAt desc
~~~

This query generally runs on compliant JPA providers.

Hibernate HQL may support additional features not present in the JPQL version targeted by the application. When using extensions, the query is no longer as portable as standard JPQL.

## 18. JPQL Queries Entities, Not Tables

JPQL:

~~~java
select c
from Customer c
where c.email = :email
~~~

It uses the entity name and persistent attributes (`Customer`, `email`).

SQL:

~~~sql
SELECT c.id, c.email
FROM customer c
WHERE c.email = ?;
~~~

Hibernate translates JPQL/HQL to SQL according to the mapping/dialect.

Do not write SQL table/column names in JPQL unless it is a native query. A common mistake is using `customer` instead of `Customer` or `email_address` instead of the `email` property.

## 19. Native SQL Is a Different Layer

Jakarta Persistence:

~~~java
List<?> rows = entityManager.createNativeQuery(
    "select id, email from customer where active = true"
).getResultList();
~~~

This is SQL written by the application. The database/dialect is responsible for parsing and executing it. The ORM can map results according to configuration, but native SQL is not automatically converted into JPQL.

Native SQL is useful when you need:

- Window functions/CTEs or DB-specific syntax.
- Stored procedures.
- Vendor-specific hints.
- Specialized bulk operations.
- Reporting/query tuning requiring SQL control.

In return, code depends more explicitly on schema/dialect and must manually handle predicates, tenant/security filters, soft deletes, result mapping, and appropriate cache synchronization.

## 20. Criteria API Belongs to Jakarta Persistence

The Criteria API allows building queries via an object model:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Order> cq = cb.createQuery(Order.class);

Root<Order> order = cq.from(Order.class);

cq.select(order)
  .where(cb.equal(order.get("status"), OrderStatus.PENDING));

List<Order> result =
    entityManager.createQuery(cq).getResultList();
~~~

This is the Jakarta Persistence Criteria API. Hibernate implements the query engine and has its own extensions depending on version.

Criteria is useful when the query structure is dynamic, though string-based attribute paths can still fail at runtime. Static metamodel generation can increase type safety.

## 21. Spring Data Query Derivation Is Not a JPQL Parser Provided by Hibernate

Method:

~~~java
List<Order> findByStatusAndCustomerId(
    OrderStatus status,
    Long customerId
);
~~~

Spring Data parses the method name and builds the query according to repository metadata/property paths. Hibernate does not parse that method name itself.

Conceptual steps:

~~~text
findByStatusAndCustomerId(...)
        |
Spring Data repository infrastructure
        |
derive query from entity properties
        |
EntityManager / query API
        |
Hibernate provider generates SQL
~~~

If the method name becomes long, ambiguous, or the query is complex, use `@Query`, `Specification`, or a custom repository implementation.

## 22. JpaRepository Is an Interface, Not an ORM Implementation

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long> {
}
~~~

Spring Data creates a proxy and supplies implementations for repository operations. A common implementation in Spring Data JPA is `SimpleJpaRepository`, though details can change by version/configuration.

It uses `EntityManager` to perform persistence operations. Hibernate only participates if Hibernate is configured as the provider.

You can write custom repository fragments to use Criteria, native SQL, Hibernate `Session`, or JDBC when needed.

## 23. `save()` Is Not Synonymous with Hibernate `persist()` in Every Case

Spring Data JPA's `save(entity)` typically decides whether an entity is new or already exists based on new-state detection, then calls:

- `EntityManager.persist(entity)` if identified as new.
- `EntityManager.merge(entity)` if identified as existing/detached.

Therefore, `save()` is a Spring Data abstraction, not another name for `Session.persist()`.

With `merge()`:

~~~java
Order managed = entityManager.merge(detachedOrder);
~~~

The returned object is the managed instance. The passed-in object does not necessarily become managed.

When using Spring Data:

~~~java
Order saved = repository.save(detachedOrder);
~~~

if you continue operating on it, use the return value. Do not assume `save()` always issues an INSERT or always issues an UPDATE.

## 24. `saveAndFlush()` Is Also Not a Commit

~~~java
Order saved = repository.saveAndFlush(order);
~~~

This method saves and requests a flush of the Persistence Context via `EntityManager`. It does not necessarily commit the transaction.

If the transaction is still managed by an outer `@Transactional`, the commit occurs at that transaction's boundary. After flush, constraint errors may appear; the transaction can still roll back afterward.

Do not call `saveAndFlush()` after every `save()` out of habit; flushing too frequently can reduce batching and increase round trips.

## 25. `@Transactional` Can Belong to Spring or Jakarta

Spring:

~~~java
import org.springframework.transaction.annotation.Transactional;
~~~

Jakarta Transactions:

~~~java
import jakarta.transaction.Transactional;
~~~

Both annotations may be supported by Spring in corresponding configurations, but they belong to two different APIs and have different attributes/semantics. Spring `@Transactional` has many of its own options such as propagation, isolation, timeout, and rollback rules.

Do not import the wrong annotation just because their names are identical. In a traditional Spring application, choose the Spring transaction annotation following project conventions.

## 26. Transaction Boundaries Do Not Sit at Every Repository Call

Example:

~~~java
@Service
public class OrderService {

    private final OrderRepository orders;
    private final HistoryRepository histories;

    @Transactional
    public void confirm(Long id) {
        Order order = orders.findById(id).orElseThrow();
        order.confirm();
        histories.save(OrderHistory.confirmed(id));
    }
}
~~~

Both repository calls typically participate in the same transaction opened by the service proxy, assuming appropriate transaction manager and propagation settings.

Each repository method does not need to commit separately. `@Transactional` on the service usually expresses the unit of work more clearly when multiple repositories must be atomic together.

## 27. Repository Methods May Have Transaction Defaults

Spring Data JPA base repository methods typically have appropriate transaction configuration for read/write operations according to framework defaults. However, custom-declared query methods should not be assumed to have identical transaction semantics in all cases.

Best practices:

- Place the transaction boundary at the use case/service level.
- Only use read-only transactions for appropriate read workflows.
- Understand propagation when a repository is called from an outer transaction.
- Do not keep long remote HTTP calls inside a DB transaction unless necessary.
- Verify commit/rollback at the proper proxy boundary.

`@Transactional(readOnly=true)` is a hint/configuration for transaction integration; it does not by itself guarantee the DB cannot be written to or that entities cannot be mutated in Java.

## 28. Dirty Checking Belongs to the Persistence Provider

Jakarta Persistence specifies that managed entity state is synchronized with the database during the persistence context lifecycle. Hibernate implements dirty checking using its internal mechanism.

Example:

~~~java
@Transactional
public void rename(Long id) {
    Order order = entityManager.find(Order.class, id);
    order.setOrderNumber("ORD-NEW");
    // Calling save() is not required if the entity is still managed.
}
~~~

Spring Data `save()` is not required to tell Hibernate that a managed entity has changed. Flush/commit of the persistence context will synchronize according to provider semantics.

However, if the entity is detached, field changes are not automatically flushed. You need to merge or load a managed entity and apply the command.

## 29. Cascade Is a Mapping Contract, Not a Repository Feature

Jakarta Persistence defines:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

Hibernate implements the cascade/lifecycle behavior. The Spring Data repository `save(order)` does not define a new cascade graph on its own; it relies on the JPA provider and the mapping.

You need to distinguish:

- `CascadeType.PERSIST`.
- `CascadeType.MERGE`.
- `CascadeType.REMOVE`.
- `orphanRemoval`.
- Database FK `ON DELETE CASCADE`.

They are not equivalent. Repository `save` does not mean every child will always be INSERTed/UPDATEd/DELETEd as intended if the cascade mapping is wrong.

## 30. FetchType LAZY/EAGER Belongs to Jakarta Persistence Mapping

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

`FetchType` is a JPA annotation enum. The provider decides how to execute fetching according to its contract and capabilities.

Hibernate uses proxies/bytecode enhancement/SQL strategies to implement lazy loading. Spring Data can add a fetch plan via `EntityGraph` or query definitions.

`EAGER` does not mean it will always JOIN in a single SQL statement. The provider may issue secondary selects. `LAZY` also does not guarantee that every provider/association/field behaves identically. Measure actual SQL and inspect the exact mapping/version.

## 31. EntityGraph Is a Jakarta Persistence API; Spring Data Can Declare It

Jakarta Persistence has `@NamedEntityGraph`/`EntityGraph` APIs. Spring Data JPA provides the repository `@EntityGraph` annotation to apply a fetch graph to query methods.

Example:

~~~java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<Order> findWithDetailsById(Long id);
~~~

The annotation on the repository belongs to Spring Data JPA; the entity graph concept/API belongs to Jakarta Persistence; Hibernate performs the SQL fetch.

This is a classic example of three layers participating in one feature. Do not call the entire annotation a Hibernate annotation.

## 32. Cache: Specification Contract and Provider Behavior

Jakarta Persistence has cache-related APIs/hints at the standard level. Hibernate provides second-level/query cache integration and its own cache concurrency strategies. Spring Data JPA does not create a replacement cache engine for Hibernate.

When debugging caching:

- Identify the L1 Persistence Context.
- Identify JPA shared cache settings.
- Identify Hibernate L2/query cache settings.
- Identify the cache provider (if used).
- Check transaction isolation and invalidation.
- Identify repository/query cache behavior.

Do not confuse Spring Cache (`@Cacheable`) with Hibernate L2 cache. Spring Cache typically caches method results by key; Hibernate L2 cache caches entity/collection state according to provider mapping. They have different lifecycles and consistency concerns.

## 33. `@Cacheable` Can Be Two Different Annotations

Jakarta Persistence:

~~~java
import jakarta.persistence.Cacheable;
~~~

Spring Cache:

~~~java
import org.springframework.cache.annotation.Cacheable;
~~~

Two annotations share the same name but have different packages and purposes:

- JPA `@Cacheable` controls entity participation in shared cache semantics.
- Spring `@Cacheable` caches method invocation results via the Spring Cache abstraction.

Hibernate also has:

~~~java
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE
)
~~~

This is Hibernate-specific second-level cache mapping. Always check imports when code has multiple annotations with the same name.

## 34. Filters and Soft Delete Are Examples of Provider Extensions

Jakarta Persistence does not define Hibernate `@Filter` or `@SQLRestriction`.

~~~java
@FilterDef(
    name = "activeOnly",
    parameters = @ParamDef(name = "enabled", type = Boolean.class)
)
@Filter(
    name = "activeOnly",
    condition = "active = :enabled"
)
@Entity
class Account {
}
~~~

~~~java
@Entity
@SQLRestriction("deleted = false")
class Document {
}
~~~

These are Hibernate annotations. A Spring Data JPA repository can query these entities, but the behavior comes from provider mapping and SQL generation.

If portability is needed, consider JPQL predicates, Specifications, DB views, or application-level repository contracts. If Hibernate features are needed, document the provider dependency and test all loading paths.

## 35. `@SoftDelete` Is Not a Jakarta Persistence Annotation

Hibernate ORM 6.4+ provides:

~~~java
@SoftDelete(columnName = "deleted")
@Entity
class Document {
    @Id
    private Long id;
}
~~~

This is a Hibernate-specific soft-delete mapping. Spring Data `delete()` may call JPA `EntityManager.remove()` and the Hibernate provider applies soft-delete semantics according to mapping/version.

However, bulk repository methods such as `deleteAllInBatch()` may follow the bulk DML path and not necessarily invoke per-row entity removal. Do not assume all repository delete methods have the same soft-delete behavior; test each API.

## 36. `@Modifying` Is a Spring Data JPA Annotation

Example:

~~~java
@Modifying
@Query("""
    update Order o
    set o.status = :status
    where o.createdAt < :cutoff
    """)
int archiveOldOrders(
    OrderStatus status,
    Instant cutoff
);
~~~

`@Modifying` tells Spring Data that the query method performs a mutation rather than a SELECT. The query body here is JPQL, and Hibernate executes it as SQL.

Bulk updates bypass per-entity dirty checking/callbacks and can make the persistence context stale. Spring Data provides options like `clearAutomatically`/`flushAutomatically` on `@Modifying` depending on version. Understand the exact semantics before enabling them; `clear` can detach other entities in the same context.

## 37. Specifications Belong to Spring Data JPA

Spring Data JPA has `Specification<T>` to build dynamic predicates based on JPA Criteria:

~~~java
public static Specification<Order> hasStatus(OrderStatus status) {
    return (root, query, cb) ->
        status == null
            ? cb.conjunction()
            : cb.equal(root.get("status"), status);
}
~~~

Repository:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long>,
                JpaSpecificationExecutor<Order> {
}
~~~

`Specification` is a Spring Data abstraction; `CriteriaBuilder`, `Root`, and `Predicate` are Jakarta Persistence APIs; Hibernate translates the Criteria query into SQL.

Do not call `Specification` "Hibernate Criteria." Hibernate has its own legacy/native query APIs, whereas Spring Data `Specification` is typically built on JPA Criteria.

## 38. Query Derivation, @Query, and HQL/JPQL

Spring Data method:

~~~java
findByStatusAndCustomerId(...)
~~~

Spring Data derivation.

Spring Data:

~~~java
@Query("select o from Order o where o.status = :status")
~~~

Spring Data annotation, query string is usually JPQL.

Hibernate:

~~~java
session.createSelectionQuery("from Order o", Order.class)
~~~

Hibernate `Session` API, query string is HQL.

Native SQL:

~~~java
@Query(
    value = "select * from orders where status = :status",
    nativeQuery = true
)
~~~

Spring Data method, but native SQL string.

**You need to read both the package/imports and the query language**, not just the method name.

## 39. Criteria API and Legacy Hibernate Criteria

Jakarta Persistence Criteria:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Order> query = cb.createQuery(Order.class);
~~~

This is the standard API.

Hibernate used to have its own legacy Criteria API in older versions; it is not Jakarta Criteria. When reading legacy code or migrating Hibernate, verify the exact imports.

Do not use the word "Criteria" generically while ignoring packages; the two APIs can have different class/method names and different compatibility.

## 40. Which Layer Do Exceptions Come From?

A persistence error may travel through several layers:

~~~text
Database constraint / SQL error
        |
JDBC SQLException
        |
Hibernate exception conversion
        |
Jakarta Persistence exception (if applicable)
        |
Spring exception translation
        |
Repository/service caller
~~~

Examples you might encounter:

- `SQLException` from the driver.
- Hibernate `ConstraintViolationException`.
- JPA `PersistenceException`.
- Spring `DataIntegrityViolationException`.
- Spring `JpaSystemException`.

Exception translation depends on exception type, provider, translator, and repository proxy. Do not catch only Hibernate exceptions if the code aims for portability; nor should you catch `Exception` and swallow the root cause.

Log the root cause, safe SQLState/constraint metadata, and the transaction outcome.

## 41. Repository Exception Translation Does Not Completely Remove Provider Details

Spring `@Repository`/persistence exception translation can convert provider exceptions into the Spring `DataAccessException` hierarchy.

Benefits:

- Service code can handle error categories in a relatively portable way.
- Not every business service is forced to import Hibernate exceptions.
- Separates persistence implementation from business logic.

Even so, the root cause may still be a Hibernate/JDBC exception and is useful for diagnosis. Preserve the causal chain and log enough context; do not turn an error into a generic untraceable message.

## 42. Locking: Standard API and Implementation

Jakarta Persistence defines optimistic/pessimistic lock modes and `@Version`.

~~~java
@Entity
class InventoryItem {
    @Id
    private Long id;

    @Version
    private long version;
}
~~~

~~~java
entityManager.lock(
    item,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Hibernate implements locking according to dialect/DB capabilities. Spring Data can declare locks on repositories:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select i from InventoryItem i where i.id = :id")
Optional<InventoryItem> lockById(Long id);
~~~

Here `@Lock` belongs to Spring Data JPA, `LockModeType` belongs to Jakarta Persistence, and Hibernate emits the appropriate SQL lock for the DB. Read the generated SQL and test timeout/deadlock behavior on a real database.

## 43. Pagination: Spring Data Abstraction, JPA Query, Provider SQL

Spring Data:

~~~java
Page<Order> page = repository.findByStatus(
    OrderStatus.PENDING,
    PageRequest.of(0, 50, Sort.by("createdAt").descending())
);
~~~

`Page`, `Pageable`, and `Sort` belong to Spring Data Commons. The repository uses JPA query APIs; Hibernate/dialect generates pagination SQL.

`Page` may require a count query. `Slice` or keyset `Window` APIs depending on version can reduce count overhead. Do not call the pagination API "Hibernate pagination" if referring to the Spring Data abstraction.

## 44. Projections: Spring Data, JPQL, and Hibernate

Spring Data interface projection:

~~~java
interface OrderView {
    Long getId();
    String getOrderNumber();
}
~~~

Spring Data creates the projection view.

JPQL constructor projection:

~~~java
select new com.example.OrderViewDto(o.id, o.orderNumber)
from Order o
~~~

The JPQL query is executed by the provider.

Hibernate HQL projections may offer additional features depending on version. Distinguish projection result shapes from entity hydration; a DTO does not automatically become a managed entity.

## 45. Auditing: Spring Data Feature and Entity Listener Integration

Spring Data JPA auditing commonly uses:

~~~java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;

@CreatedBy
private String createdBy;
~~~

The auditing annotations belong to Spring Data Commons/JPA integration. You must enable the auditing infrastructure and provide an `AuditorAware` if using created/modified by.

JPA entity lifecycle callbacks are a different mechanism. Hibernate event listeners are provider-specific. Do not equate all three mechanisms just because they run around persist/update.

Test auditing with actual transactions/lifecycle and verify timestamp/user values after reload.

## 46. Validation: Jakarta Bean Validation Is Distinct from Persistence

~~~java
@NotNull
@Size(max = 100)
private String orderNumber;
~~~

`@NotNull`/`@Size` typically belong to Jakarta Bean Validation (`jakarta.validation`), not Jakarta Persistence. Hibernate Validator is a popular implementation of Bean Validation; the name "Hibernate" here can cause readers to confuse it with Hibernate ORM.

There are three different products/layers:

- Hibernate ORM: persistence provider.
- Hibernate Validator: Bean Validation provider.
- Jakarta Validation: validation specification/API.

Spring integrates validation into requests/services and the JPA lifecycle when configured. Database constraints remain independent enforcement.

## 47. Hibernate ORM Differs from Hibernate Validator

Sharing the Hibernate organization/name does not mean the same library:

| Component | Responsibility |
|---|---|
| Hibernate ORM | Object-relational mapping/persistence |
| Hibernate Validator | Bean Validation implementation |
| Jakarta Validation | Standard validation API/spec |
| Spring Validation integration | Connects validation with Spring applications |

If a stack trace contains `org.hibernate.validator`, it is not automatically a Hibernate ORM/SQL error. Check the package/class before diagnosing.

## 48. Spring Transaction Manager and Hibernate Transaction

Spring manages transaction boundaries via `PlatformTransactionManager` or a reactive transaction manager. With JPA, `JpaTransactionManager` is commonly used; Spring Boot auto-configures appropriately for the application setup.

The Hibernate Session/JDBC connection is bound to the transaction via integration. Do not manually open a native Hibernate transaction inside a Spring-managed JPA transaction unless you understand resource coordination.

If you unwrap `Session`, continue using the same transaction-bound resource:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

Do not arbitrarily call `session.beginTransaction()` when Spring already manages the transaction. Use Spring `@Transactional` or `TransactionTemplate` according to the architecture.

## 49. Open Session in View Is Not a JPA Specification Feature

Spring has OSIV integration that keeps the persistence context/session open across a web request to support lazy loading during view/serialization. This is a framework/provider integration pattern.

OSIV can mask a service returning entities with lazy associations; the serializer accesses them after the service transaction ends and issues late SQL.

DTO responses and explicit fetch plans usually make API behavior more predictable. If OSIV is enabled, understand transaction/connection behavior and monitor SQL emitted during serialization.

Do not attribute OSIV to Hibernate/Jakarta Persistence as a standard lifecycle requirement.

## 50. `@DataJpaTest` and Provider Behavior

Spring Boot `@DataJpaTest` is a test slice focused on JPA components, repositories, and entity mappings. It typically configures a test database based on project dependencies.

It does not prove application behavior on a production DB if tests use H2 while production uses PostgreSQL.

Use:

- `@DataJpaTest` for repository/mapping-focused tests.
- Testcontainers with a production-like DB for dialect/constraint/locking tests.
- `@SpringBootTest` for broader transaction/security/service integration.
- Provider-specific tests if using Hibernate extensions.

Tests must also manage the slice's default transaction rollback so flush is not confused with commit.

## 51. Testing Provider Portability When Needed

If the application wants to support multiple JPA providers, some tests should run on another provider or a compatibility test module:

- JPQL queries.
- Standard mapping annotations.
- Entity lifecycle.
- Cascade/locking.
- Criteria API.
- Standard converters.
- Entity graphs.
- Transaction semantics per specification.

Tests using `Session`, `@Filter`, `@SQLRestriction`, HQL extensions, or `@SoftDelete` are provider-specific; do not expect them to run on another provider without a corresponding compatibility layer.

There is no need to test multiple providers if the architecture intentionally commits to Hibernate; what matters is documenting that decision clearly.

## 52. Inspecting the Dependency Tree and Classpath

Maven:

~~~bash
mvn dependency:tree
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Look for:

- Are there multiple versions of Hibernate ORM?
- Are `javax.persistence-api` and `jakarta.persistence-api` both present?
- Is Spring Data JPA compatible with Spring Boot/Framework?
- Is the JDBC driver the right version?
- Is Hibernate Validator being confused with Hibernate ORM?
- Is there an older library that only supports the `javax` namespace?
- Does the bytecode enhancement plugin match the Hibernate version?

Do not exclude a dependency solely based on similar names; inspect the dependency path and which module actually uses which package.

## 53. Reading Documentation at the Right Layer

When you need to answer a question:

| Question | Documentation to check first |
|---|---|
| What are the semantics of `EntityManager.find()`? | Jakarta Persistence spec/API |
| Can `@SQLRestriction` be disabled? | Hibernate ORM Javadocs/User Guide |
| How does `JpaRepository.save()` handle new/detached? | Spring Data JPA reference |
| Which functions/extensions does HQL have? | Hibernate Query Language guide |
| How does `@EntityGraph` work on a repository? | Spring Data JPA + Jakarta Persistence docs |
| What is Spring's transaction propagation? | Spring Framework transaction docs |
| What is SQL type/lock/index behavior? | DBMS docs + JDBC driver docs |
| `@NotNull` validation? | Jakarta Validation + Hibernate Validator docs |

Reading the right docs saves time and avoids misapplying a guarantee from another layer.

## 54. Stack Upgrade Process

When upgrading Spring Boot/Hibernate:

1. Check Spring Boot release notes and supported versions.
2. Identify the Jakarta Persistence version implemented by the provider.
3. Identify the Spring Data JPA version aligned with the Boot BOM.
4. Check `javax` -> `jakarta` namespace migration if crossing that boundary.
5. Check whether used Hibernate extensions/APIs have changed or been deprecated.
6. Check HQL parser/query behavior and generated SQL.
7. Run migrations and schema validation on a real DB.
8. Run repository/transaction/cache/locking tests.
9. Verify driver and dialect compatibility.
10. Inspect the dependency tree after the upgrade.

Do not upgrade Hibernate ORM alone beyond Spring Boot's compatibility range just because a new annotation appeared in Javadocs.

## 55. Common API Classification Table

| API/annotation | Layer | Notes |
|---|---|---|
| `@Entity`, `@Id`, `@OneToMany` | Jakarta Persistence | Standard mapping |
| `EntityManager` | Jakarta Persistence | Standard persistence API |
| `Query`, `TypedQuery`, `CriteriaBuilder` | Jakarta Persistence | Standard query APIs |
| JPQL | Jakarta Persistence | Standard query language |
| `Session`, `StatelessSession` | Hibernate ORM | Native provider APIs |
| HQL extensions | Hibernate ORM | May not be portable |
| `@Filter`, `@SQLRestriction` | Hibernate ORM | Provider-specific |
| `@SoftDelete` | Hibernate ORM | Version-specific extension |
| `JpaRepository` | Spring Data JPA | Repository abstraction |
| `@Query`, `@Modifying` | Spring Data JPA | Repository query metadata |
| `Specification` | Spring Data JPA | Built on JPA Criteria |
| `Pageable`, `Page`, `Slice` | Spring Data Commons | Repository paging abstraction |
| Spring `@Transactional` | Spring Framework | Declarative transaction management |
| JPA `@Cacheable` | Jakarta Persistence | Shared cache participation |
| Spring `@Cacheable` | Spring Framework | Method-result cache abstraction |
| `@NotNull` | Jakarta Validation | Validation constraint |
| Hibernate Validator | Validation provider | Not Hibernate ORM |

## 56. Misleading Phrasings

| Ambiguous phrasing | More accurate phrasing |
|---|---|
| "Hibernate annotation `@Entity`" | Jakarta Persistence `@Entity`, processed by Hibernate |
| "JPA is a database" | Jakarta Persistence is a persistence API/specification |
| "Spring Data JPA is an ORM" | Spring Data JPA is a repository abstraction using a JPA provider |
| "Hibernate `EntityManager`" | Jakarta Persistence `EntityManager` implemented by Hibernate |
| "`save()` calls persist" | Spring Data `save()` may call `persist` or `merge` |
| "`saveAndFlush()` commits" | Save + flush; commit is controlled by the transaction boundary |
| "`@Query` is HQL" | Spring Data `@Query` usually contains JPQL; can be configured for native SQL |
| "Hibernate Criteria" | Specify whether JPA Criteria or Hibernate legacy/native API |
| "Hibernate cache" | Distinguish L1, L2, query cache, and Spring Cache |
| "Hibernate validation" | May refer to Hibernate Validator, distinct from Hibernate ORM |
| "JPA transaction" | Specify Spring/JTA/Jakarta transaction manager/provider integration |

## 57. Common Pitfalls When Mixing Layers

| Pitfall | Why it's wrong | How to handle |
|---|---|---|
| Importing `javax.persistence` in Boot 3 | Incompatible namespace | Use `jakarta.persistence` |
| Calling `JpaRepository` a Hibernate API | Wrong abstraction layer | Read Spring Data JPA contract |
| Using `Session` everywhere | Increases provider coupling | Use `EntityManager` when sufficient |
| Writing table/column names in JPQL | JPQL queries the entity model | Use entity/property names or native SQL |
| Assuming `save()` always INSERTs | Spring Data may `merge` | Understand new-state detection |
| Assuming `saveAndFlush()` commits | Flush does not commit | Check outer transaction |
| Using Hibernate annotations while wanting to switch providers | Extensions are not portable | Standard mapping or adapter |
| Using Spring Cache instead of L2 cache | Two different cache abstractions | Identify the cache layer |
| Catching only Hibernate exceptions in services | Provider coupling, bypassing translation | Spring `DataAccessException` when appropriate |
| Adding an arbitrary Hibernate version | BOM mismatch | Use dependency management |
| Calling `beginTransaction()` inside Spring tx | Wrong resource coordination | Let Spring manage it |
| Using native SQL and expecting `@Filter` to apply | Raw SQL may bypass ORM mapping | Explicit predicates/DB policies |

## 58. Practice Exercises

1. Create an entity with Jakarta Persistence annotations and run it with the Hibernate provider; identify the package/API on each line.
2. Write the same use case using `EntityManager` and using `JpaRepository`; trace the call path.
3. Unwrap Hibernate `Session` from `EntityManager` and use a Hibernate-specific feature in a controlled manner.
4. Write a JPQL query and an HQL-specific query; classify their portability.
5. Write a Spring Data derived query, `@Query` JPQL, and native query; enable SQL logs and compare.
6. Test `repository.save()` for a new entity and a detached entity; observe the persist/merge path.
7. Use `saveAndFlush()` inside an outer transaction and then throw an exception; prove that flush does not commit.
8. Create `@SQLRestriction`/`@Filter` and identify that it is a Hibernate extension.
9. Compare JPA `@Cacheable` with Spring `@Cacheable` in two separate tests.
10. Create a `@DataJpaTest` with H2 and then run the same mapping tests on PostgreSQL Testcontainers.
11. Inspect the dependency tree for both `javax.persistence` and `jakarta.persistence`.
12. Migrate an older project from `javax.persistence` to `jakarta.persistence` using a version-compatible stack.
13. Create a validation constraint and a database `NOT NULL`; identify which layer throws the exception.
14. Read a stack trace and classify whether the exception originates from JDBC, Hibernate ORM, Jakarta Persistence, or Spring translation.

## 59. Decision Diagram: Which Layer's API Should You Choose?

~~~mermaid
flowchart TD
    A["Persistence operation needed"] --> B{"Need repository abstraction?"}
    B -- "Yes" --> C["Spring Data JPA Repository"]
    B -- "No" --> D["Jakarta Persistence EntityManager"]
    C --> E["JPA API / query metadata"]
    D --> E
    E --> F{"Need Hibernate-specific feature?"}
    F -- "No" --> G["Keep standard JPA contract"]
    F -- "Yes" --> H["Unwrap Session / Hibernate extension"]
    G --> I["Persistence provider"]
    H --> I
    I --> J["JDBC + Database"]
    J --> K["Test with actual DB, provider, and versions"]
~~~

## 60. Official References

- [Jakarta Persistence](https://jakarta.ee/specifications/persistence/) — specification, API, entity lifecycle, JPQL, and Criteria.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — provider behavior, mappings, Session, HQL, fetching, cache, and extensions.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/) — verify exact packages and versions of Hibernate-specific APIs.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repositories, query derivation, projections, specifications, and `@Modifying`.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — Spring transaction boundaries, propagation, and proxy semantics.
- [Spring Boot Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html) — BOM/starters and dependency alignment.
- [Jakarta Validation](https://jakarta.ee/specifications/bean-validation/) — validation specification, distinct from persistence.
- [Hibernate Validator](https://hibernate.org/validator/) — Bean Validation implementation, distinct from Hibernate ORM.

Pages marked `current` may describe newer versions than your project. Always consult release notes, BOMs, and Javadocs for the exact Spring Boot/Hibernate/Spring Data versions in use.

## 61. Summary

**Jakarta Persistence, Hibernate ORM, and Spring Data JPA are closely related, but they are not the same product or the same layer.**

- **Jakarta Persistence** defines the standard specification/API: entity mappings, `EntityManager`, JPQL, Criteria, and lifecycle contracts.
- **Hibernate ORM** is a provider that implements that API, generates SQL, and offers extensions/native APIs such as `Session`, HQL features, filters, and soft delete.
- **Spring Data JPA** provides the repository abstraction, query derivation, projections, Specifications, and integration with a JPA provider.
- **Spring Framework** manages declarative transactions via `@Transactional` and transaction managers; it coordinates with persistence resources.
- **JDBC/Database** executes SQL and enforces physical constraints, types, locks, and transaction durability.

When encountering a behavior, identify whether it belongs to the **specification, provider, repository framework, transaction integration, or database** before looking for a fix. Use standard APIs when standard contracts suffice; use Hibernate extensions when needed and accept the provider coupling; use Spring Data repositories to organize data access without confusing them with the ORM engine.

Properly distinguishing these layers helps you choose compatible dependencies, read the right documentation, write portable queries when needed, and diagnose issues at the right place instead of blaming "Hibernate" for everything.
