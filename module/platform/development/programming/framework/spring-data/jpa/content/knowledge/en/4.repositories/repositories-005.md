# Dynamic proxy generation and the role of SimpleJpaRepository

When you declare an interface extending `JpaRepository`, you can inject and call the repository without writing a separate implementation class. This does not mean every method is converted by Spring Data JPA into a new Java method body. The repository infrastructure creates a proxy, combining a base implementation, query methods, and custom fragments according to the interface metadata.

`SimpleJpaRepository` is an important default base implementation in that mechanism. It provides many shared CRUD behaviors and JPA operations, and works with `EntityManager`. Methods you declare such as `findByStatus(...)` do not need to exist directly in this class; they are handled through the repository's query infrastructure.

This lesson uses Spring Data JPA 3.5 as the reference for class names and examples. Interceptor names, assembly details, and initialization timing may vary by version or configuration. The goal is to understand the roles and execution paths in order to design the persistence layer, without relying on random proxy class names at runtime.

## 1. A repository has multiple kinds of methods

Suppose an application manages purchase orders with the following entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String status) {
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public void changeStatus(String status) {
        this.status = status;
    }
}
```

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(String status);

    boolean existsByStatus(String status);

    @Query("""
            select o
            from PurchaseOrder o
            where o.status = :status
            order by o.id
            """)
    List<PurchaseOrder> findOrderedByStatus(@Param("status") String status);

    default boolean hasPendingOrders() {
        return existsByStatus("PENDING");
    }
}
```

Within the same interface, there are different execution paths:

| Method | Primary source of behavior |
|---|---|
| Inherited `save`, `findById`, `findAll`, `delete` | JPA base implementation, typically `SimpleJpaRepository` by default. |
| `findByStatus`, `existsByStatus` | Query method infrastructure deriving queries from the name. |
| `findOrderedByStatus` | Query method infrastructure handling the `@Query` declaration. |
| `hasPendingOrders` | Default method body written in the interface. |
| Method from a custom fragment | Fragment implementation provided by the application. |

This is the classification under typical configuration. A custom fragment or base class can alter the handling path of certain signatures, so inspect the actual composition when the project has extended the repository.

## 2. Where does the repository proxy sit in the application?

General flow:

```text
Service nghiệp vụ
       |
       v
Bean repository được inject: proxy
       |
       +--> Hạ tầng advice: transaction, metadata, exception translation...
       |
       +--> Chọn đường thực thi phương thức
                |
                +--> Base implementation: SimpleJpaRepository
                |
                +--> RepositoryQuery cho query method
                |
                +--> Custom fragment
                |
                +--> Default method của interface
                         |
                         v
              EntityManager / persistence provider
                         |
                         v
                       JDBC
                         |
                         v
                    Database
```

The diagram illustrates roles, not a fixed interceptor order for all configurations. Paths do not necessarily pass through every branch.

The proxy implements the repository interface requested by the service. For interface-based repositories, the mechanism typically uses interface-based proxies; the application may also have additional proxy layers due to AOP configuration or lazy initialization.

The contract the service should use remains `PurchaseOrderRepository`. Do not cast that bean to `SimpleJpaRepository`, do not depend on a name like `$Proxy123`, and do not treat the proxy as a JPA-managed entity.

## 3. From interface to repository bean

### Step 1: discover interfaces within the configured scope

The repository infrastructure finds eligible interfaces in the configured packages. A Spring Boot application can auto-configure repository scope according to its conditions; explicit configuration uses `@EnableJpaRepositories` when needed.

Example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(basePackages = "com.example.orders.persistence")
class RepositoryConfiguration {
}
```

The example assumes `DataSource`, `EntityManagerFactory`, transaction manager, and entity scanning are already prepared. This annotation does not replace the entire persistence configuration. With multiple persistence units, you must also select the right factory and transaction manager for the repository group. [Spring Data JPA: Repository Configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html).

You do not need to add `@Repository` on every interface just for Spring Data to create an implementation if the interface is already detected by repository scanning. A regular stereotype annotation and repository scanning are not two names for the same operation.

### Step 2: register factory infrastructure for each repository

For JPA, `JpaRepositoryFactoryBean` is the adapter participating in Spring's `FactoryBean` mechanism to create repositories. It receives the interface and necessary JPA components, then coordinates with the repository factory.

Distinguish similar names:

| Component | Role |
|---|---|
| `JpaRepositoryFactoryBean` | Integrates repository creation into Spring's bean lifecycle and configuration. |
| `JpaRepositoryFactory` | JPA-specific factory creating metadata/target/composition for the repository. |
| `RepositoryFactorySupport` | Common Spring Data infrastructure for creating repository proxies. |

`JpaRepositoryFactoryBean` is not the business repository that regular services should inject. Services receive the repository product of the factory. [JpaRepositoryFactoryBean API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactoryBean.html).

### Step 3: analyze metadata

From `JpaRepository<PurchaseOrder, Long>`, the infrastructure determines domain type `PurchaseOrder` and ID type `Long`. It also needs to know:

- Which methods belong to the base implementation.
- Which methods require the query lookup mechanism.
- Which fragments are added.
- Entity and identifier information in the JPA metamodel.
- Metadata related to locks, hints, transactions, or other configurations.

The JPA factory works with `EntityManager`, provides entity information, selects the base class, and creates JPA-specific fragments. [JpaRepositoryFactory API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactory.html).

### Step 4: create target, composition, and proxy

Under suitable default configuration, the base target is a `SimpleJpaRepository` supplied with entity information and `EntityManager`. The infrastructure combines that target with fragments and query handlers, then creates a proxy for the repository interface.

The result is a bean that services can use as the interface. There does not need to be a `PurchaseOrderRepositoryImpl.java` file generated in the project for all methods.

## 4. What does SimpleJpaRepository do?

`SimpleJpaRepository<T, ID>` is a reusable base implementation for many domain types. It knows the entity it manages via the metadata passed in, rather than having hardcoded logic for `PurchaseOrder`.

Typical behavior groups:

- Saving, finding, deleting, and counting according to the repository contract.
- Pagination and sorting for supported operations.
- Flushing and JPA operation variants.
- Working with capabilities like Specification or Example when the repository interface exposes them as configured.
- Applying appropriate metadata to JPA operations.

The class API shows the shared JPA implementation and constructors accepting a domain class or `JpaEntityInformation` along with `EntityManager`. [SimpleJpaRepository API](https://docs.spring.io/spring-data/jpa/docs/3.5.0/api/org/springframework/data/jpa/repository/support/SimpleJpaRepository.html).

Having a capability in the implementation does not mean every repository interface automatically exposes that entire API. For example, for a service to use `JpaSpecificationExecutor` methods, the interface must declare the corresponding contract.

Nor is this class a persistence provider. Hibernate or another provider remains responsible for the persistence context, dialect-specific SQL, dirty checking, and ORM execution as configured. `SimpleJpaRepository` uses JPA; it does not replace JPA.

## 5. Tracing a save call

Suppose the service calls:

```java
PurchaseOrder saved = repository.save(new PurchaseOrder("PENDING"));
```

General flow of the base implementation:

```text
repository proxy
       |
       v
metadata và transaction theo cấu hình
       |
       v
SimpleJpaRepository.save
       |
       v
EntityInformation xác định entity có mới hay không
       |
       +--> mới: EntityManager.persist
       |
       +--> không được coi là mới: EntityManager.merge
```

The following pseudocode illustrates only the main decision, not a full copy of the implementation:

```text
nếu entityInformation xác định entity là mới:
    persist entity
    trả entity
ngược lại:
    trả kết quả merge entity
```

By default, Spring Data JPA checks a non-primitive version when present, then the ID according to the appropriate strategy. An entity implementing `Persistable` can provide its own `isNew()` decision. Therefore, do not reduce every situation to "a non-null ID definitely means an existing record." [Spring Data JPA: Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

### save does not mean SQL has committed

`persist` and `merge` affect persistence context state according to JPA. SQL may be emitted at times depending on ID strategy, flush, queries, and provider. Transaction commit is a separate milestone.

Therefore:

- Do not treat `save` as a provider- and database-independent UPSERT statement.
- Do not assume every `save` call always emits an UPDATE immediately.
- Do not treat `saveAndFlush` as committing the transaction.
- Use the return value of `save`, especially because the merge path can return a managed instance different from the input object.

If an entity is already managed in a transaction, state changes can be detected by dirty checking without calling save to "notify" JPA of every change. However, the project's API design and repository abstraction should be consistent rather than scattering different assumptions across services.

## 6. Tracing findById and a query method

### Inherited findById

`findById(id)` is a base operation provided by the JPA implementation. This path uses `EntityManager`'s capability to find an entity by identifier, along with appropriate metadata.

It is not a derived query simply because its name starts with `findBy`. Repository interfaces have reserved methods with their own contract semantics.

Nor can you claim every `findById` call necessarily issues a new SELECT. The persistence context, cache, and provider can affect actual database access.

### findByStatus declared by the interface

`SimpleJpaRepository` does not need a Java method named `findByStatus`. The query lookup infrastructure parses the method and creates a query representation corresponding to the domain model. When the proxy receives the call, the query method handler executes the resolved query.

```text
findByStatus("PENDING")
       |
       v
Query method metadata
       |
       v
Truy vấn dựa trên thuộc tính status của PurchaseOrder
       |
       v
JPA query / provider / database
```

Property names in derived queries are properties of the entity model, not arbitrary SQL column names. If a property is misspelled, an error may appear when the repository initializes or when it is actually checked according to the bootstrap mode.

### Methods with @Query

For `findOrderedByStatus`, the framework handles the declared query instead of expecting the base class to have a method of the same name. JPQL references entities and entity properties; final translation to SQL still goes through the provider.

A repository proxy can provide both base CRUD and query methods, but that does not mean every path goes through a method body in `SimpleJpaRepository` before hitting the database.

## 7. Interface default methods have their own role

In the example:

```java
default boolean hasPendingOrders() {
    return existsByStatus("PENDING");
}
```

The body of `hasPendingOrders` was written by the developer in the interface. The framework needs to support invoking default methods on the proxy; it does not derive JPQL from the name `hasPendingOrders` when the method is handled via that default body.

The call inside continues to use the repository contract to check `existsByStatus`. This is a simple way to compose, but not the default place for a long use case involving multiple repositories, external services, and complex transaction boundaries.

Do not infer that a default method automatically has a transaction just because it resides in an interface extending `JpaRepository`. Transaction configuration for declared methods must be explicitly determined according to the actual contract.

## 8. How are custom fragments composed into a repository?

Fragment interface:

```java
public interface OrderStatistics {
    long countPendingOrders();
}
```

Implementation following fragment convention:

```java
import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

public class OrderStatisticsImpl implements OrderStatistics {

    private final EntityManager entityManager;

    public OrderStatisticsImpl(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public long countPendingOrders() {
        return entityManager.createQuery("""
                select count(o)
                from PurchaseOrder o
                where o.status = :status
                """, Long.class)
                .setParameter("status", "PENDING")
                .getSingleResult();
    }
}
```

Repository extending the fragment:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>, OrderStatistics {

    List<PurchaseOrder> findByStatus(String status);
}
```

The example assumes the interface and implementation are placed within the proper discovery scope; imports for repository types and `List` are as in the previous section. A simple count query could be expressed as a derived method, but here it clearly illustrates the custom implementation branch.

When `countPendingOrders()` is called, the proxy can route to the composed fragment. It does not need to derive `countPendingOrders` as an entity property path.

Spring Data uses repository composition, where custom fragments can take precedence over the base implementation and corresponding aspects. When signatures overlap, composition order and configuration matter. [Spring Data JPA: Custom Implementations](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html).

A fragment discovery error can cause a method to be recognized as a query method, resulting in a confusing property error. Therefore, before renaming an entity property, check the fragment interface, implementation name, package, and active convention.

## 9. Transactions are infrastructure behavior, not from method names

Inherited CRUD operations obtain transaction configuration from the base implementation according to Spring Data rules. Read operations are typically read-only; write operations use appropriate write transaction configuration. User-declared query methods and default methods do not by default carry the same transaction configuration merely by being in the repository interface. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html).

A service is typically where use-case boundaries are placed:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void approve(Long id) {
        PurchaseOrder order = repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));

        order.changeStatus("APPROVED");
    }
}
```

In the example, the service call must go through Spring's transaction mechanism for the annotation to take effect. The entity is fetched within the same unit of work and updated via the managed entity mechanism; there is no requirement for every setter to call the repository.

When a repository participates in an outer transaction, the actual configuration and propagation determine the active transaction. Do not infer that `findById` creates an independent read-only transaction inside every service transaction.

Nor is `readOnly=true` an authorization mechanism forbidding all writes in Java. It is a transaction attribute with effects and optimizations dependent on the underlying layers. Business rules still need separate design.

## 10. A singleton repository does not mean a single shared persistence context

Repositories are usually singleton beans. That does not mean all concurrent requests share a single mutable JPA session.

In standard Spring integration, the `EntityManager` provided via infrastructure can resolve to the entity manager bound to the current transaction or context. This differs from manually creating a raw `EntityManager` and holding it as shared state across multiple threads.

Therefore:

- Repositories can be injected into singleton services as designed by Spring.
- Do not store managed entities in fields shared across requests.
- Do not use the repository proxy as proof that a raw `EntityManager` is thread-safe.
- For custom fragments, receive the infrastructure-managed `EntityManager`, especially when multiple persistence units exist.

The repository proxy handles routing and integration; it does not automatically make arbitrary mutable state inside a custom implementation safe for concurrent use.

## 11. Customizing the base class vs adding a fragment

If only one group of features needs custom code, a fragment usually expresses the scope clearly. If you want to change a base behavior shared across many repositories, you can configure a base class extending `SimpleJpaRepository`.

Illustrative constructor skeleton:

```java
import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;

public class ApplicationJpaRepository<T, ID>
        extends SimpleJpaRepository<T, ID> {

    public ApplicationJpaRepository(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {
        super(entityInformation, entityManager);
    }
}
```

Declaring the base class choice:

```java
@EnableJpaRepositories(
        basePackages = "com.example.orders.persistence",
        repositoryBaseClass = ApplicationJpaRepository.class)
class RepositoryConfiguration {
}
```

The skeleton above only shows the extension point; it does not alter CRUD behavior yet. When actually overriding methods, you must preserve the contract, transaction annotations, and required JPA semantics.

Merely placing an `ApplicationJpaRepository` class in a package does not make all proxies use it automatically. The factory must be configured to select the base class. The constructor must also match how the factory creates targets. [Spring Data JPA: Customize Base Repository](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html#repositories.customize-base-repository).

Do not override `save` system-wide just to enforce a rule belonging to a single use case. Changing the base class has a broad impact, including on repositories that do not yet use the new feature.

## 12. What the proxy does not solve automatically

A repository proxy does not automatically:

- Ensure queries use good indexes.
- Prevent N+1 when traversing lazy relationships.
- Choose the optimal projection for every screen.
- Make `findAll()` safe for any data size.
- Create proper transaction boundaries for a sequence of multiple business operations.
- Replace locking or concurrency control when needed.
- Ensure bulk updates synchronize all entities already in the persistence context.
- Resolve all database mappings and constraints.

Therefore, understanding the proxy mechanism is the foundation for knowing where to place behavior, not a reason to skip SQL, fetch strategies, locking, or persistence testing.

For example, `findByStatus` running successfully only proves the framework understands the method and domain model at the required level. When data grows, you still need to evaluate pagination, stable ordering, projections, indexes, and the actual number of queries.

## 13. Observing the proxy when diagnosing

You can inspect via AOP utilities in a development environment:

```java
import org.springframework.aop.support.AopUtils;

System.out.println(AopUtils.isAopProxy(repository));
System.out.println(AopUtils.getTargetClass(repository).getName());
```

This information helps orient debugging, but runtime class names should not become a business contract. An outer proxy layer can wrap the repository proxy, and a custom base class can make the target differ from the default.

Do not extract the target and call it directly to "speed up" or bypass the proxy. Doing so can bypass transactions, metadata, and advice that the application relies on.

If you manually instantiate `new SimpleJpaRepository(...)`, you can create a base implementation object with an `EntityManager`, but the class annotations do not automatically give a plain Java object outside Spring's infrastructure a full transaction proxy. Derived queries and fragments of the business interface do not appear automatically just because the base object exists.

## 14. Diagnosing errors by stage

| Symptom | Layer to check first |
|---|---|
| Repository bean not found | Scan scope, repository interface, auto-configuration conditions, and persistence unit. |
| Entity not managed | Entity scanning, JPA annotations, right EntityManagerFactory. |
| Property error when declaring a query method | Entity property name, method signature, query lookup, or undiscovered fragment. |
| Custom method does not run implementation | Fragment composition, convention, package, and overlapping signatures. |
| Save unexpectedly goes to merge | Entity information, version/ID, Persistable, and object state. |
| Changes made but no SQL seen | Persistence context, flush, transaction, and ID strategy. |
| SQL seen but data missing afterward | Commit/rollback, outer transaction, and errors at completion. |
| Transaction annotation has no effect | Call path through proxy, whether bean is managed, and selected transaction manager. |
| Cast to SimpleJpaRepository fails | Injected object is a repository proxy, not a concrete class API. |
| Error appears late after startup | Bootstrap mode or lazy initialization deferred repository creation/validation. |

Spring Data JPA has bootstrap modes such as DEFAULT, LAZY, and DEFERRED. They affect when repositories are initialized and verified, without turning an invalid method into a valid one. [Spring Data JPA: Bootstrap Mode](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html#jpa.bootstrap-mode).

When analyzing a stack trace, look for the root cause and the type of method being called. An error from the query parser, a database constraint error, and a proxy cast error are three categories requiring different fixes.

## 15. Check your understanding

**Why can the interface be injected without writing PurchaseOrderRepositoryImpl?**

The repository infrastructure creates a proxy bean and composes the appropriate implementation sources. Base CRUD, query methods, and custom fragments do not all need to reside in one class you write.

**Does SimpleJpaRepository have a findByStatus method for every entity?**

No. Query methods are handled through metadata and the query lookup mechanism; the base class provides shared JPA operations.

**Is a repository proxy a Hibernate proxy of an entity?**

No. A repository proxy is the call entry point for data access functionality. An entity proxy or reference relates to representing and loading a domain object according to the provider.

**Does save always emit INSERT or UPDATE and commit immediately?**

No. It uses persist or merge based on the determined newness state, and is then subject to flush and transaction mechanisms. SQL timing and commit are not identical to the save call.

**Can a fragment be added to override a base method?**

Possibly via repository composition, but signatures, precedence, transactions, and contracts must be clear. Do not assume the base method always wins over every customization.

**Is creating SimpleJpaRepository with new the same as the injected bean?**

Not completely. It does not automatically possess the full factory, query methods, fragments, and advice of a repository bean in the application.

**Why should the unit of work be placed in the service when calling multiple repositories?**

So that the sequence of operations has a business-appropriate transaction boundary rather than each individual call having a lifecycle unable to represent the required overall consistency.

A Spring Data JPA repository is a contract executed by infrastructure via proxies and composition. `SimpleJpaRepository` serves as the base implementation; query infrastructure and fragments complete the rest. Understanding how they coordinate helps you place customizations, transactions, and diagnostics at the right layer.
