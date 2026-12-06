# How EntityManager Is Bound to a Transaction and Accessing Session via unwrap

## 1. Goal and Context

When working with Hibernate ORM in a Spring application, code typically looks like this:

~~~java
@Service
public class ProductService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void changePrice(Long id, BigDecimal price) {
        Product product = entityManager.find(Product.class, id);
        product.changePrice(price);
    }
}
~~~

There are no calls to `entityManager.getTransaction().begin()`, `commit()`, or `close()`. Yet Hibernate can still write the data when the transaction finishes.

This is not because Spring "skips" transactions. Rather, Spring **binds an EntityManager/persistence context to the transaction scope** and coordinates Hibernate through `PlatformTransactionManager`. In the typical model, the object injected via `@PersistenceContext` is a **proxy** representing the `EntityManager` appropriate for the current context, rather than a single `EntityManager` instance shared across all requests.

When an application needs Hibernate-specific APIs (such as `SelectionQuery`, `MutationQuery`, `Session.setJdbcBatchSize()`, filters, or JDBC work), you can obtain the underlying Hibernate `Session` from the `EntityManager`:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

The most important point: **`unwrap(Session.class)` does not open a new transaction, does not open an independent Session, and does not make the Session safe to retain across requests/threads.** It provides access to Hibernate's native API from the managed `EntityManager` within the appropriate context.

This lesson helps you:

1. Understand how `EntityManager`, `Session`, persistence context, transaction, and JDBC Connection differ.
2. Know how Spring manages `EntityManager` through `@PersistenceContext` and `@Transactional`.
3. Understand how a single `EntityManager` proxy is used across calls while its target changes per transaction/thread.
4. Use `entityManager.unwrap(Session.class)` at the right time and within the right scope.
5. Use Hibernate-specific APIs without manually closing or committing Spring-managed resources.
6. Handle propagation, read-only, flush, lazy loading, OSIV, and non-transactional cases.
7. Avoid errors involving cross-thread session misuse, self-invocation, and unactivated transactions.
8. Write integration tests proving entities/Sessions actually participate in a transaction.

**Version context:** examples use modern Spring Framework/Spring Data JPA, Hibernate ORM 6.x, and Jakarta Persistence (`jakarta.persistence.*`). In older Spring Boot 2/Hibernate 5 applications, you may encounter the `javax.persistence.*` namespace and different Hibernate APIs; consult the Javadoc and migration guide for your project's exact version.

## 2. Five Easily Confused Concepts

### 2.1. EntityManager: Standard JPA API

`jakarta.persistence.EntityManager` provides operations such as:

- `persist(entity)`: places a new entity into the persistence context.
- `find(Entity.class, id)`: looks up an entity by identity.
- `merge(detachedEntity)`: copies the state of a detached entity into a managed instance.
- `remove(managedEntity)`: marks a managed entity for deletion.
- `createQuery(...)`, `createNativeQuery(...)`: executes queries.
- `flush()`, `clear()`, `refresh()`, `detach()`: manages state.
- `unwrap(Class<T>)`: accesses a provider-specific interface if supported.

`EntityManager` belongs to the Jakarta Persistence specification, making code built on it more portable across JPA providers.

### 2.2. Hibernate Session: Native API

`org.hibernate.Session` is Hibernate's API. In Hibernate ORM, an `EntityManager` is typically implemented by a Hibernate `Session` or represented by a wrapper/proxy.

`Session` has many equivalents to JPA operations:

~~~java
Product product = session.find(Product.class, id);
session.persist(product);
session.remove(product);
~~~

as well as Hibernate-specific capabilities:

~~~java
SelectionQuery<Product> query =
    session.createSelectionQuery(
        "select p from Product p where p.active = true",
        Product.class
    );

List<Product> products = query.getResultList();
~~~

Because `Session` belongs to Hibernate, code that depends directly on it is no longer JPA provider-independent.

### 2.3. Persistence Context: Entity Management Region

The persistence context holds the identity map, managed entities, and state used for dirty checking. Within a single context, repeated `find` calls with the same identity typically return the same object:

~~~java
Product a = entityManager.find(Product.class, 42L);
Product b = entityManager.find(Product.class, 42L);

assert a == b;
~~~

If an entity changes within the context and the transaction permits, Hibernate can emit an `UPDATE` during flush. The context can contain data not yet flushed to the database; it is neither a transaction log nor a second-level cache shared across Sessions.

### 2.4. Transaction: Business Consistency Boundary

Spring `@Transactional` defines the logical transaction of a method/use case. Depending on configuration, `JpaTransactionManager` or `JtaTransactionManager` coordinates begin/commit/rollback and related resources.

One transaction can execute multiple SQL statements; a `flush()` does not equal a commit. The transaction boundary is where the application determines atomicity and error handling.

### 2.5. JDBC Connection: Database Connection

Hibernate `Session` interacts with the database via JDBC connections. **Do not equate an EntityManager with a fixed physical connection at all times**: how connections are acquired/released depends on the connection handling mode, transaction, Hibernate version, and pool.

Within an appropriate transaction, Spring/Hibernate typically coordinate JDBC operations on the corresponding resource; however, if multiple DataSources or transaction managers are used, you must verify they actually share the same transaction.

### 2.6. Summary Table

| Component | Role | Who Manages It in Common Spring JPA Setups? |
|---|---|---|
| `EntityManagerFactory` | Creates EntityManagers, provider bootstrap | Spring bean managed by auto-configuration/config |
| `EntityManager` | JPA API and persistence context | Spring transaction + shared proxy, target scoped accordingly |
| `Session` | Hibernate-native API to the persistence context | Hibernate; lifecycle tied to EntityManager/transaction |
| Persistence context (L1) | Managed entities, identity, dirty checking | EntityManager/Session |
| `PlatformTransactionManager` | Begin/commit/rollback, bind/unbind resources | Spring |
| `DataSource` / JDBC Connection | Database connectivity and queries | Pool/transaction manager/Hibernate |
| Second-level cache | Optional shared entity/collection cache | SessionFactory/cache provider, not L1 |

## 3. How Does Spring Bind EntityManager to a Transaction?

### 3.1. Typical Execution Flow

~~~text
HTTP Request / Scheduler / Message Consumer
                        |
                        v
         Call ProductService.changePrice(...)
                        |
                        v
            Spring transaction proxy
                        |
             @Transactional boundary
                        |
                        v
             JpaTransactionManager
          begin/join appropriate transaction
                        |
                        v
        Bind EntityManager-related resource
        to transaction/thread context
                        |
                        v
           Shared EntityManager proxy
           (@PersistenceContext field)
                        |
                        v
          Current target EntityManager
                        |
                        v
            Hibernate Session
                        |
                        v
           Persistence context (L1)
                        |
                        v
                 JDBC / Database
                        |
                        v
      flush (when appropriate) + commit/rollback
                        |
                        v
         Cleanup/unbind transaction resources
~~~

This is the conceptual flow for **Spring imperative transactions**. Do not use this diagram to infer that a thread-bound `EntityManager` works identically in a Reactive/R2DBC stack or when code spawns `new Thread(...)` manually.

### 3.2. Why Is @PersistenceContext Typically a Proxy?

With Spring, the field:

~~~java
@PersistenceContext
private EntityManager entityManager;
~~~

is normally processed by Spring's `PersistenceAnnotationBeanPostProcessor`; the object injected in a typical **transaction-scoped persistence context** is a *shared EntityManager proxy*.

This proxy:
- Routes calls to the `EntityManager` bound to the current transaction if one exists.
- If no suitable transactional `EntityManager` exists, some operations may use a temporary `EntityManager` for a single call, depending on Spring/operation semantics.
- Disallows certain invalid lifecycle/transaction control operations on the proxy.
- Allows a singleton service bean to hold an `EntityManager` field without sharing a single target `EntityManager` across all requests.

**Distinguish the proxy field from the actual EntityManager:** a singleton service bean can hold the proxy long-term; the actual target `EntityManager`/`Session` should generally not be held long-term and is not thread-safe.

### 3.3. Same Proxy, Target Per Transaction

~~~text
ProductService singleton
    entityManager field = SharedEntityManager proxy
                          |
     Transaction A -------+----> EntityManager A --> Session A
                          |
     Transaction B -------+----> EntityManager B --> Session B
                          |
     Transaction C -------+----> EntityManager C --> Session C
~~~

Therefore:

~~~java
private final EntityManager entityManager;
~~~

inside a Spring-managed service does not automatically mean three transactions share the same persistence context. However, **if you manually create an EntityManager with `entityManagerFactory.createEntityManager()` and store it in a singleton field**, you have changed the model; it does not automatically become a shared transaction-scoped proxy.

### 3.4. Role of JpaTransactionManager

In applications using JPA resource-local transactions, `org.springframework.orm.jpa.JpaTransactionManager` is typically the appropriate transaction manager. It integrates Spring transaction management with `EntityManagerFactory` and can expose a JDBC Connection for the corresponding `DataSource` based on configuration.

In Jakarta EE/JTA environments, `JtaTransactionManager` can be used to coordinate distributed/container transactions. **Do not assume two transaction managers or two DataSources share the same atomicity.**

### 3.5. What Does @Transactional Do?

~~~java
@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void rename(Long productId, String nextName) {
        Product product = em.find(Product.class, productId);
        product.rename(nextName);
    }
}
~~~

When `rename(...)` is called via the Spring proxy and an appropriate transaction manager:

1. A transaction is started or the method joins an existing transaction based on propagation.
2. A target `EntityManager` is bound to the transaction.
3. `find` returns a managed `Product` or `null` if no row exists.
4. The method mutates the object through a domain method.
5. At flush/commit, Hibernate can issue an `UPDATE` via dirty checking.
6. The transaction commits or rolls back according to policy.
7. Spring cleans up and unbinds resources when leaving the scope.

The code does not need to call `em.getTransaction().begin()` or `em.close()`.

### 3.6. Reads Without @Transactional May Work, But Lack the Same Guarantees

A read-only `find` running outside `@Transactional` may still be executed by the Spring proxy via a temporary `EntityManager`. However:
- There is no clear business transaction boundary.
- The context may close after a single call; lazy associations may no longer be accessible.
- Multiple repository calls may not share the same persistence context/snapshot.
- `persist`/`flush`/`remove` require a suitable transaction and may throw `TransactionRequiredException`.
- If OSIV or another transaction has already opened a context, behavior may differ.

Therefore, **do not conclude "since find works outside @Transactional, update will surely work properly too."** Place transaction boundaries by use case.

## 4. Configuring Spring Boot + Spring Data JPA + Hibernate

### 4.1. Basic Dependencies

A Spring Boot application supporting JPA can use the starter:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

This is an example Gradle build snippet; dependency versions are normally coordinated by Spring Boot's dependency management/BOM. Do not mix in a Hibernate version incompatible with the project's Spring Boot/Jakarta Persistence version.

### 4.2. Illustrative application.properties

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/catalog
spring.datasource.username=catalog_app
spring.datasource.password=\${CATALOG_DB_PASSWORD}

spring.jpa.hibernate.ddl-auto=validate
spring.jpa.properties.hibernate.format_sql=true
spring.jpa.open-in-view=false
~~~

This is sample configuration, not real connection credentials. Enabling `ddl-auto=validate` requires the schema to already be properly created by migrations. In production, Flyway/Liquibase or a separate migration process is usually used instead of letting Hibernate alter DDL arbitrarily.

Spring Boot auto-configuration creates infrastructure beans when dependencies, `DataSource`, and conditions match; in projects with multiple `EntityManagerFactory` beans, configure beans and qualifiers accurately.

### 4.3. Simple Entity Definition

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }
    public long getVersion() { return version; }

    public void rename(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = nextName;
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must be >= 0");
        }
        this.price = nextPrice;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

The example uses a PostgreSQL/sequence-compatible database; MySQL and `IDENTITY` generators may require different mapping. The entity is intentionally kept simple to focus on transactions and `Session`.

### 4.4. Service Using Plain JPA

~~~java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;

@Service
public class ProductService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void changePrice(Long productId, BigDecimal nextPrice) {
        Product product = entityManager.find(
            Product.class, productId
        );

        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        product.changePrice(nextPrice);
        // No need to call update/merge while product is managed.
    }
}
~~~

**Key point:** a managed object is tracked by Hibernate. The Spring transaction boundary ensures flush/commit occur per policy. Calling a setter/domain method **does not** immediately mean the SQL `UPDATE` has run.

### 4.5. Transaction Boundary at the Service Instead of the Controller

A typical organization:

~~~text
Controller / API Handler
         |
         v
 ProductApplicationService  @Transactional
         |
         v
Repository / EntityManager
         |
         v
 Hibernate Session / JDBC
~~~

The service expresses a use case: multiple repository calls can participate in the same transaction. The controller should accept/return DTOs and not rely on entities remaining managed so JSON serialization triggers lazy loading.

## 5. Obtaining Hibernate Session via EntityManager.unwrap(Session.class)

### 5.1. Standard Syntax

~~~java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
~~~

`unwrap(Class<T>)` is the standard JPA method to obtain an implementation-specific interface from `EntityManager`. `Session.class` is Hibernate's type. When the JPA provider is Hibernate and the implementation supports unwrapping, this method grants access to the native API.

If the JPA provider is not Hibernate, `unwrap(Session.class)` has no portable contract; the provider may throw `PersistenceException` (or an exception from the proxy/provider path). Therefore, use it only in code layers intentionally coupled to Hibernate.

### 5.2. Why Not Cast Directly?

Do not do this:

~~~java
Session session = (Session) entityManager;
~~~

In a Spring application, the injected `entityManager` is usually a **shared EntityManager proxy**, not an object directly implementing Hibernate `Session`. Casting can throw `ClassCastException` even when the underlying provider is Hibernate.

Correct:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

`unwrap` goes through the JPA interface and lets the proxy/provider resolve the corresponding implementation.

### 5.3. Unwrap Does Not Create a New Transaction

~~~java
@Transactional
public void process() {
    Session session = entityManager.unwrap(Session.class);

    // Same transaction/persistence context
    // that the current EntityManager represents.
    Product product = session.find(Product.class, 42L);
    product.deactivate();
}
~~~

When the method is properly invoked through the Spring transaction proxy, the unwrapped `Session` is the Hibernate `Session` attached to the target `EntityManager` of the current transaction/context.

Key characteristics:
- Do not call `session.beginTransaction()`.
- Do not call `session.getTransaction().commit()`.
- Do not call `session.close()` just to close the unwrapped resource.
- Do not store the `Session` in a singleton field or pass it to another thread.
- All entity modifications must respect the Spring-managed transaction boundary.

If a service passes a `Session` reference outward and uses it after the transaction ends, the `Session` may already be closed or no longer in the persistence context the initial method expected.

### 5.4. Example Repository Using Session Only When Needed

~~~java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.hibernate.query.SelectionQuery;
import org.springframework.stereotype.Repository;
import java.util.List;

@Repository
public class HibernateProductReader {

    @PersistenceContext
    private EntityManager entityManager;

    public List<Product> findActiveProducts() {
        Session session = entityManager.unwrap(Session.class);

        SelectionQuery<Product> query =
            session.createSelectionQuery(
                """
                select p
                from Product p
                where p.active = true
                order by p.id
                """,
                Product.class
            );

        return query.getResultList();
    }
}
~~~

The repository above **does not create a transaction itself**. It should be called from an application service marked `@Transactional(readOnly = true)`, for example:

~~~java
@Service
public class CatalogQueryService {

    private final HibernateProductReader reader;

    public CatalogQueryService(HibernateProductReader reader) {
        this.reader = reader;
    }

    @Transactional(readOnly = true)
    public List<Product> loadActiveProducts() {
        return reader.findActiveProducts();
    }
}
~~~

In a real API, entities should usually be converted to DTOs inside the transaction, avoiding returning an uninitialized entity graph to the web layer.

### 5.5. Unwrap Inside the Transaction, Not in the Constructor

Do not do this:

~~~java
@Service
public class BadProductService {

    private final Session session;

    public BadProductService(EntityManager entityManager) {
        this.session = entityManager.unwrap(Session.class);
    }

    // Session is held for the entire singleton bean lifecycle: wrong approach.
}
~~~

A bean constructor typically runs when Spring bootstraps the context, **not** inside a request-processing transaction. Even if the proxy might create a temporary `EntityManager` to satisfy `unwrap`, the resulting `Session` is not safe to hold as a long-lived field.

Prefer:

~~~java
@Service
public class GoodProductService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void process(Long id) {
        Session session = entityManager.unwrap(Session.class);
        Product product = session.find(Product.class, id);
        // ...
    }
}
~~~

**Rule:** inject the `EntityManager` proxy into the bean; unwrap `Session` **where needed**, within the transaction/use case scope.

## 6. Do EntityManager and the Unwrapped Session Share Managed State?

### 6.1. One Shared Persistence Context

Within a transaction using a target `EntityManager`, both JPA and Hibernate-native APIs on that same target access a single persistence context:

~~~java
@Transactional
public void inspectIdentity(Long id) {
    Product viaJpa = entityManager.find(Product.class, id);

    Session session = entityManager.unwrap(Session.class);
    Product viaHibernate = session.find(Product.class, id);

    if (viaJpa != viaHibernate) {
        throw new IllegalStateException("Unexpected context boundary");
    }
}
~~~

For the same entity type/identifier and context, both variables reference the same managed Java instance. This is a manifestation of the identity map, not because `Session` and `EntityManager` are two "copies" synchronized by a separate service.

### 6.2. Mutations on Session Are Dirty-Checked by Hibernate Like JPA

~~~java
@Transactional
public void update(Long id) {
    Product product = entityManager.find(Product.class, id);

    Session session = entityManager.unwrap(Session.class);

    Product same = session.find(Product.class, id);
    same.changePrice(new BigDecimal("49.90"));

    // JPA find and Hibernate find see the same current managed state.
    // Hibernate flushes before/at commit depending on flush mode and transaction.
}
~~~

There is no need for `entityManager.merge(same)` if `same` is already managed in the same persistence context.

### 6.3. Flush via Session and EntityManager

~~~java
@Transactional
public void apply(Long id) {
    Product p = entityManager.find(Product.class, id);
    p.deactivate();

    Session session = entityManager.unwrap(Session.class);
    session.flush();
}
~~~

Both `session.flush()` and `entityManager.flush()` control flushing of the corresponding context; they push pending SQL down to the transaction, **without committing the transaction**.

Do not call flush after every setter without reason; doing so can break JDBC batching opportunities and generate many database round trips. Use explicit flush when business logic needs early constraint detection or when subsequent native SQL must read pending state.

### 6.4. Clear/Refresh Also Share Context Scope

~~~java
@Transactional
public void reload(Long id) {
    Product product = entityManager.find(Product.class, id);
    Session session = entityManager.unwrap(Session.class);

    session.refresh(product);

    // Refreshes the managed object in the same context.
}
~~~

`session.clear()` or `entityManager.clear()` detaches managed entities across the entire corresponding persistence context, **not only objects loaded via the Session API**.

Therefore, a Hibernate-native repository calling `session.clear()` can affect managed entities previously loaded through a Spring Data JPA repository within the same transaction.

## 7. Hibernate SelectionQuery Example: Typed Queries

### 7.1. JPQL via EntityManager

For standard JPQL queries:

~~~java
List<Product> products = entityManager.createQuery(
    """
    select p
    from Product p
    where p.active = true
    order by p.name, p.id
    """,
    Product.class
).getResultList();
~~~

This approach requires no unwrap. If standard JPQL suffices, prefer `EntityManager` or a Spring Data repository.

### 7.2. HQL via Session.createSelectionQuery

When you want Hibernate's explicit-intent API:

~~~java
Session session = entityManager.unwrap(Session.class);

SelectionQuery<Product> query =
    session.createSelectionQuery(
        "from Product p where p.active = :active order by p.id",
        Product.class
    );

List<Product> products = query
    .setParameter("active", true)
    .getResultList();
~~~

`SelectionQuery<T>` is Hibernate-specific, standard in Hibernate 6. It expresses a read query, not a bulk mutation. Resulting `Product` objects are managed entities if loaded into the persistence context.

### 7.3. Returning DTOs Instead of an Entity Graph

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductCard(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

~~~java
@Transactional(readOnly = true)
public List<ProductCard> cards() {
    Session session = entityManager.unwrap(Session.class);

    return session.createSelectionQuery(
        """
        select new com.example.catalog.ProductCard(
            p.id, p.name, p.price
        )
        from Product p
        where p.active = true
        order by p.name, p.id
        """,
        ProductCard.class
    ).getResultList();
}
~~~

DTO constructor projection returns objects that are not managed entities. When an application only needs data for an API response, this can use less memory/dirty-checking overhead than loading entities and traversing lazy graphs.

### 7.4. Bind Parameters; Do Not Concatenate User Input into HQL

~~~java
SelectionQuery<Product> query = session.createSelectionQuery(
    "from Product p where p.price >= :minPrice",
    Product.class
);

List<Product> products = query
    .setParameter("minPrice", new BigDecimal("20.00"))
    .getResultList();
~~~

Never concatenate user values directly into a query string. Dynamic field names or `ORDER BY` clauses should be built from an application-controlled allowlist.

### 7.5. Pagination

~~~java
List<Product> page = session.createSelectionQuery(
    "from Product p where p.active = true order by p.id",
    Product.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

On large datasets, high `OFFSET` can be slow; consider keyset pagination with appropriate predicates. Do not casually combine pagination with a collection fetch join because Hibernate/the DB may have to process many rows and limit in memory.

### 7.6. Read-Only Queries and Flush Mode

~~~java
SelectionQuery<Product> query = session.createSelectionQuery(
    "from Product p where p.active = true",
    Product.class
);

query.setReadOnly(true);

List<Product> products = query.getResultList();
~~~

`setReadOnly(true)` is a Hibernate hint for entity results per the version's contract. It can reduce dirty checking for entities loaded via the query, but it does not turn results into DTOs, does not make the transaction strictly DB read-only, and does not guarantee previously managed entities automatically change state.

## 8. Hibernate MutationQuery Example: Bulk Updates

### 8.1. JPQL Bulk UPDATE

With standard `EntityManager`:

~~~java
@Transactional
public int deactivateExpensive(BigDecimal threshold) {
    return entityManager.createQuery(
        """
        update Product p
        set p.active = false
        where p.price > :threshold
        """
    )
    .setParameter("threshold", threshold)
    .executeUpdate();
}
~~~

No `unwrap` is needed for an ordinary bulk JPQL statement.

### 8.2. Hibernate MutationQuery

~~~java
import org.hibernate.query.MutationQuery;

@Transactional
public int deactivateExpensiveHibernate(BigDecimal threshold) {
    Session session = entityManager.unwrap(Session.class);

    MutationQuery query = session.createMutationQuery(
        """
        update Product p
        set p.active = false
        where p.price > :threshold
        """
    );

    return query
        .setParameter("threshold", threshold)
        .executeUpdate();
}
~~~

`MutationQuery` expresses bulk mutations; `executeUpdate()` returns the number of affected entities/rows per provider semantics.

### 8.3. Bulk DML Does Not Synchronize All Managed Objects

~~~java
@Transactional
public void demonstrateStaleState(Long id) {
    Product product = entityManager.find(Product.class, id);

    Session session = entityManager.unwrap(Session.class);
    session.createMutationQuery(
        "update Product p set p.active = false where p.id = :id"
    )
    .setParameter("id", id)
    .executeUpdate();

    // Managed Product may still hold active=true.
    entityManager.refresh(product);
}
~~~

This risk applies to both `EntityManager.createQuery(...).executeUpdate()` and `Session.createMutationQuery(...)`. Bulk DML does not share the same semantics as loading an entity → calling a domain method → flushing.

When many managed entities are affected and the current object graph does not need to be retained, you can flush any local pending changes to preserve, execute bulk DML, and then call `clear()`. However, `clear()` detaches **the entire** context, not just the updated `Product` entities.

### 8.4. Do Not Call Mutations Outside a Transaction

Bulk HQL/JPQL `UPDATE`/`DELETE` requires an active transaction. Without one, `TransactionRequiredException` or an equivalent error may occur.

`unwrap(Session.class)` does not fix a missing `@Transactional`:

~~~java
public void badUpdate() {
    Session session = entityManager.unwrap(Session.class);

    session.createMutationQuery(
        "update Product p set p.active = false"
    ).executeUpdate();  // No guaranteed transaction boundary.
}
~~~

Fix this by establishing a valid transaction boundary on a service method called via a Spring proxy; do not manually call `session.beginTransaction()` on a Spring-managed `Session`.

## 9. Examples of Using Hibernate Session-Specific APIs

`unwrap` is useful when functionality has no standard JPA counterpart or when you want a Hibernate API with a clearer contract.

### 9.1. Tuning JDBC Batch Size at the Session Level

~~~java
@Transactional
public void importProducts(List<ProductInput> rows) {
    Session session = entityManager.unwrap(Session.class);

    Integer previous = session.getJdbcBatchSize();
    try {
        session.setJdbcBatchSize(25);

        for (ProductInput input : rows) {
            entityManager.persist(Product.from(input));
        }

        entityManager.flush();
    } finally {
        session.setJdbcBatchSize(previous);
    }
}
~~~

This is an illustrative example assuming `Product.from(input)` is implemented with an identifier generator that permits batching. Consider memory/flush-clear intervals, transaction size, and mappings. `setJdbcBatchSize` only adjusts the `Session`'s batch size; it does not turn Hibernate `IDENTITY` inserts into effective batches if the generator does not support it.

In Hibernate versions having `getJdbcBatchSize()/setJdbcBatchSize(Integer)`, `null` typically means using the `SessionFactory` configuration; verify the exact signature/semantics for your version.

### 9.2. Session-Scoped Hibernate Filter

~~~java
@Transactional(readOnly = true)
public List<Product> loadTenantProducts(Long tenantId) {
    Session session = entityManager.unwrap(Session.class);

    session.enableFilter("tenantFilter")
        .setParameter("tenantId", tenantId);

    try {
        return session.createSelectionQuery(
            "from Product p order by p.id",
            Product.class
        ).getResultList();
    } finally {
        session.disableFilter("tenantFilter");
    }
}
~~~

This example assumes the entity already declares appropriate filter definitions/mappings, such as `@FilterDef` and `@Filter`. `enableFilter` affects the current `Session`, not an application-wide setting.

However, Hibernate filters are not airtight security isolation across all access paths: direct ID fetches, native SQL, bulk DML, and special associations have version-specific behaviors and limitations. For multi-tenancy with strict security requirements, combine tenant predicates, schema/DB isolation, and access-path testing; do not rely solely on a filter.

### 9.3. Hibernate NativeQuery and Query Spaces

~~~java
@Transactional(readOnly = true)
public long countProductsNative() {
    Session session = entityManager.unwrap(Session.class);

    Object value = session.createNativeQuery(
        "select count(*) from products"
    )
    .addSynchronizedEntityClass(Product.class)
    .getSingleResult();

    return ((Number) value).longValue();
}
~~~

`addSynchronizedEntityClass(Product.class)` declares related entity/query spaces, helping Hibernate decide auto-flush/cache synchronization per version/API. It **does not** automatically refresh already managed `Product` objects after native DML.

### 9.4. Session.doWork for Direct JDBC

~~~java
@Transactional
public void callDatabaseStatement(Long id) {
    Session session = entityManager.unwrap(Session.class);

    entityManager.flush(); // If JDBC SQL needs to see pending changes.

    session.doWork(connection -> {
        try (PreparedStatement ps = connection.prepareStatement(
            """
            update products
            set active = false, version = version + 1
            where id = ?
            """
        )) {
            ps.setLong(1, id);
            ps.executeUpdate();
        }
    });

    // If the corresponding Product is already managed, state may be stale;
    // refresh/clear depending on scope and business conditions.
}
~~~

Hibernate provides the connection per its transaction/session handling. **Do not close, commit, or roll back this connection inside the callback**; close only the `PreparedStatement`/`ResultSet` created by your code. Let the Spring transaction manager handle the transaction.

### 9.5. Do Not Overuse Hibernate-Specific APIs

If a use case only needs:

~~~java
Product product = entityManager.find(Product.class, id);
~~~

then `Session session = entityManager.unwrap(Session.class)` brings no clear benefit. A codebase can keep most repositories on portable JPA/Spring Data and isolate specialized queries/filters/batching inside a Hibernate-specific adapter.

~~~text
Application Service
        |
        +--> Spring Data JpaRepository / EntityManager (portable JPA)
        |
        +--> Hibernate-specific adapter (unwrap Session)
                        |
                        v
                  Hibernate Session
~~~

This reduces vendor lock-in and makes it easier to identify places to inspect during a Hibernate upgrade.

## 10. Propagation Determines Which Transaction Is Used

### 10.1. Propagation.REQUIRED: Default

~~~java
@Transactional
public void processOrder(Long productId) {
    productRepository.doSomething(productId);
    productAuditRepository.record(...);
}
~~~

If inner repositories/services do not request a different propagation, they normally join the current transaction via `Propagation.REQUIRED`.

This means within one request they can share the transaction-bound `EntityManager`/persistence context and see the same loaded managed entities. Unwrapping from components called within the same transaction accesses the `Session` of the associated context rather than opening a separate `Session` per method.

### 10.2. Propagation.REQUIRES_NEW: Independent Transaction

~~~java
@Service
public class AuditService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAudit(AuditEvent event) {
        em.persist(event);
    }
}
~~~

When called through **another Spring proxy** from a method already in a transaction:
- Spring normally suspends the caller's transaction/resources.
- Starts a new physical transaction with an appropriate `EntityManager`/session resource.
- Commits/rolls back the audit transaction independently.
- Resumes the caller's transaction.

The `Session` unwrapped inside `AuditService.recordAudit` **is not necessarily the same Hibernate Session** as the caller's, even though both classes inject `EntityManager` from the same `EntityManagerFactory`.

~~~text
Transaction A (Product Service)
  EntityManager A --> Session A
        |
        | call AuditService via Spring proxy
        v
   SUSPEND Transaction A
        |
        v
Transaction B (REQUIRES_NEW)
  EntityManager B --> Session B
        |
      COMMIT B
        |
        v
   RESUME Transaction A
~~~

### 10.3. Connection Pool Warning When Using REQUIRES_NEW

Transaction B may require a new connection while Transaction A still holds its connection. If many threads simultaneously wait for `REQUIRES_NEW` and the pool is only sized to match the thread count, there is a risk of connection exhaustion or resource deadlock.

Do not pick `REQUIRES_NEW` for every helper method just "to be sure there is a transaction." Use it only when business semantics truly require independent commit/rollback, and size the pool and call scope appropriately.

### 10.4. Propagation.SUPPORTS

With `SUPPORTS`, the method joins an existing transaction; if none exists, it may run **without a business transaction**. In that case, do not assume the unwrapped Hibernate `Session` has the same lifecycle and lazy loading behavior as when called from a `REQUIRED` transaction.

### 10.5. Propagation.MANDATORY

`MANDATORY` requires the caller to already have an active transaction. Otherwise, Spring may reject the call right before entering the method. This is an option for repository adapters whose contract requires being called within a use-case transaction:

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public List<Product> loadWithSession() {
    Session session = entityManager.unwrap(Session.class);
    return session.createSelectionQuery(
        "from Product",
        Product.class
    ).getResultList();
}
~~~

This pattern helps catch invalid boundary calls, though it couples the adapter to Spring's transaction model.

### 10.6. Propagation.NESTED Does Not Mean a New Session

`NESTED` uses nested transactions/savepoints when supported by the transaction manager and database. With JPA, nested semantics have limitations; `JpaTransactionManager` does not support nested transactions for persistence contexts by default, and nested rollback does not automatically rewind Java managed entity state.

Do not treat `NESTED` as a safe way to get an independent `Session` within the same outer transaction. If phase-by-phase rollback is needed, understand transaction manager/JDBC savepoints and how to resynchronize the persistence context.

### 10.7. NOT_SUPPORTED / NEVER

`NOT_SUPPORTED` requests running outside a transaction; it may suspend the current transaction. `NEVER` rejects the call if the caller is in a transaction. Within these scopes, `unwrap` and entity operations may not have a transaction-bound target as you expect.

**Conclusion:** Java methods with the same `@PersistenceContext` annotation are not guaranteed to receive the same persistence context; propagation and transaction boundaries determine which resource is referenced.

## 11. @Transactional Does Not Activate Automatically on Every Call

### 11.1. Self-Invocation: Calling an Internal Method in the Same Bean

Example:

~~~java
@Service
public class ProductService {

    public void run() {
        updatePrice(42L); // this.updatePrice(...): internal call.
    }

    @Transactional
    public void updatePrice(Long id) {
        // ...
    }
}
~~~

With standard proxy-based Spring transaction management, `run()` calling `updatePrice()` via `this` does not go through the transaction proxy. Thus, `@Transactional` on `updatePrice()` **may not be activated** when invoked solely through this internal path.

Consequences:
- No transaction exists as the code expects.
- `EntityManager.flush()` or bulk DML may throw `TransactionRequiredException`.
- `unwrap(Session.class)` does not make a transaction appear.
- `EntityManager` may operate with a temporary target whose lifecycle is unsuitable.

**Structural fix:** move the transactional method into another injected service, or place the transaction boundary on a public entry point invoked through the Spring proxy. AspectJ transaction weaving has different semantics from proxy-based mode, but is not enabled by default.

### 11.2. Instantiating a Service with new

Incorrect:

~~~java
ProductService service = new ProductService();
service.updatePrice(42L);
~~~

This object is not managed by Spring; `@PersistenceContext` and `@Transactional` are not processed as for a Spring bean. If a service needs dependency injection and AOP, obtain the bean via DI/IoC instead of calling `new`.

### 11.3. @Transactional on a Private Method

A private method cannot normally be invoked by an external caller through a Spring proxy. Placing `@Transactional` only on a private helper and expecting it to start a transaction is incompatible with proxy-based transaction management.

Recent Spring versions have nuances with package-private/protected methods and class-based proxies, but the reliable rule is to **place the transaction boundary on a service method intercepted by the proxy**, rather than relying on self-invocation or private methods.

### 11.4. Checked Exceptions and Rollback Policy

By Spring transaction management defaults, unchecked `RuntimeException` and `Error` normally roll back the transaction; checked exceptions do not automatically roll back unless configured accordingly.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importCsv(...) throws IOException {
    // ...
}
~~~

If code catches an exception and does not rethrow it, the transaction interceptor may treat the method as returning normally and commit. When rollback is required, rethrow or mark rollback-only via the appropriate Spring mechanism.

### 11.5. Rollback-Only When an Inner Operation Fails

A transaction may be marked rollback-only due to a failure in an inner repository/service. Even if the outer method catches the exception and returns normally, Spring may throw `UnexpectedRollbackException` at commit time because the transaction has already been marked unable to commit.

Do not attempt to "rescue" a Hibernate `Session` that has entered a SQL error state by continuing uncontrolled queries/flushes. Roll back the use case or retry in a new transaction/session when appropriate.

### 11.6. Transaction State Is Determined by the Actual Call Path

A simple diagnostic check:

~~~java
boolean active =
    TransactionSynchronizationManager.isActualTransactionActive();
~~~

This method belongs to `org.springframework.transaction.support.TransactionSynchronizationManager` and reflects the Spring transaction status on the current thread. It helps diagnose issues, though `true` alone does not prove the `EntityManager` and a specific `DataSource` are in the exact same transaction, especially in multi-transaction-manager applications.

## 12. Do Not Pass EntityManager/Session Across Thread or Async Boundaries

### 12.1. Session Is Not Thread-Safe

Hibernate `Session` and JPA `EntityManager` **are not safe for concurrent sharing across multiple threads**. They manage a mutable persistence context, entity snapshots, flush state, and JDBC interactions.

Do not do this:

~~~java
@Transactional
public void wrongParallelAccess(List<Long> ids) {
    Session session = entityManager.unwrap(Session.class);

    ids.parallelStream().forEach(id -> {
        Product p = session.find(Product.class, id);
        // Wrong: multiple worker threads access the same Session concurrently.
    });
}
~~~

Likewise, do not store a `Session` in a static field, cache, HTTP session, `CompletableFuture`, or a singleton worker for later use.

### 12.2. @Async Changes Threads

~~~java
@Service
public class BackgroundWorker {

    @Async
    public CompletableFuture<Void> process(Long productId) {
        // On another thread, the caller's transaction/context
        // is not inherited by default.
        return CompletableFuture.completedFuture(null);
    }
}
~~~

Spring imperative transaction context is normally bound to the executing thread. `@Async` runs on a different thread, so it does not inherit the caller's transaction-bound `EntityManager` by default.

If an async job needs a DB transaction, put `@Transactional` on a method invoked via a Spring proxy **on that async thread** or use `TransactionTemplate`/the appropriate transaction manager in the right place. Do not pass a `Session` or managed entity expecting lazy loading/dirty checking to keep working.

### 12.3. Pass IDs/DTOs, Not Session

An appropriate approach:

~~~text
Request Transaction A
    |
    +--> Validate input
    +--> Publish job with productId
    +--> Commit
                    |
                    v
             Async Worker
                    |
             @Transactional
                    |
             Load Product by ID
                    |
             Apply updates
                    |
             Commit
~~~

The worker acquires/receives its own transaction and persistence context on its thread. Post-commit handling, idempotency, message retries, and eventual consistency must be designed system-wide, not by a single annotation.

### 12.4. Reactive Stack Is a Different Model

Spring WebFlux/R2DBC and Reactive Transactions have a different context propagation mechanism from the imperative thread-bound transaction model. Standard `EntityManager` and Hibernate ORM `Session` are blocking APIs. Do not assume they participate in a reactive transaction by calling `unwrap` inside a Reactor `Mono`/`Flux`.

If JPA must be used in a reactive web application, manage blocking execution and transactions at a dedicated boundary. Hibernate Reactive uses `Mutiny.Session`/other reactive APIs, not the standard `org.hibernate.Session` unwrapped from a JPA `EntityManager`.

## 13. Lazy Loading, Transaction Boundaries, and Open EntityManager in View

### 13.1. LazyInitializationException After the Context Closes

Entity with a lazy association:

~~~java
@Entity
public class Category {
    @Id
    private Long id;

    @OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
    private List<Product> products;
}
~~~

Service:

~~~java
@Transactional(readOnly = true)
public Category loadCategory(Long id) {
    return entityManager.find(Category.class, id);
}
~~~

If the controller receives `Category` and calls `category.getProducts().size()` **after the transaction and EntityManager have closed**, Hibernate may throw `LazyInitializationException`.

Calling `unwrap(Session.class)` in the service does not make a lazy association eager and does not keep the `Session` alive after the service returns.

### 13.2. Fetch Required Data Inside the Transaction

You can use a fetch join:

~~~java
@Transactional(readOnly = true)
public CategoryDetails getCategoryDetails(Long id) {
    Session session = entityManager.unwrap(Session.class);

    Category category = session.createSelectionQuery(
        """
        select c
        from Category c
        left join fetch c.products
        where c.id = :id
        """,
        Category.class
    )
    .setParameter("id", id)
    .getSingleResult();

    List<ProductCard> cards = category.getProducts().stream()
        .map(p -> new ProductCard(
            p.getId(), p.getName(), p.getPrice()
        ))
        .toList();

    return new CategoryDetails(category.getId(), cards);
}
~~~

Assuming `CategoryDetails` is an appropriately defined DTO; when the database has no matching `Category`, `getSingleResult()` may throw an exception that must be handled. Collection fetch joins can multiply SQL rows and should not be used carelessly with pagination.

Alternatives include DTO projections, entity graphs, or two queries by parent page.

### 13.3. Open EntityManager in View (OSIV)

In Spring web applications, **Open EntityManager in View** can keep the `EntityManager` open across the entire request lifecycle, including the controller/view serialization phase after the service transaction has ended.

This sometimes allows lazy access outside the service transaction to keep working, but introduces risks:
- SQL triggered silently in the view/serialization layer.
- N+1 queries from accessing associations object by object.
- Database reads occurring outside the service transaction, potentially under a different isolation/snapshot.
- An open `EntityManager` does not mean a unified business transaction is still active.
- Harder to control query counts and performance.

Sample configuration to disable OSIV in Spring Boot:

~~~properties
spring.jpa.open-in-view=false
~~~

Do not rely on "the request still works with lazy loading" to conclude the transaction boundary is sound. It is better to fetch needed data inside the service transaction and return DTOs.

### 13.4. Open Session ≠ Active Transaction

Even if OSIV keeps the `EntityManager`/`Session` open, the service's `@Transactional` may already have finished. The Hibernate `Session` still being accessible does not mean bulk writes are protected in the same transaction or that every lazy load sees the same snapshot.

This is an important distinction when debugging: **session lifecycle** and **transaction lifecycle** may not strictly coincide in every setup.

## 14. @Transactional(readOnly = true) and Hibernate Flush Modes

### 14.1. Read-Only Is Intent, Not an Absolute Barrier

~~~java
@Transactional(readOnly = true)
public List<ProductCard> listCards() {
    // Read-only query / DTO projection.
}
~~~

Spring can use the read-only flag as a hint to the transaction manager/JDBC connection and with Hibernate can adjust `FlushMode`/default read-only settings. Depending on the Spring/Hibernate version, these optimizations reduce flush/dirty-checking overhead.

**Do not treat `readOnly=true` as a guarantee that every database will forbid writes.** To enforce strict protection, use DB permissions/DB-supported read-only transactions and separate read/write APIs.

### 14.2. Do Not Modify Entities in a readOnly Transaction Expecting an UPDATE Commit

~~~java
@Transactional(readOnly = true)
public void wrongWrite(Long id) {
    Product p = entityManager.find(Product.class, id);
    p.deactivate();
}
~~~

If Spring/Hibernate sets a non-auto-flushing mode in a read-only transaction, changes may not be written. However, behavior depends on provider/config; if an explicit SQL write is issued, the DB might still accept it unless DB read-only transaction enforcement rejects it.

**Correct choice:** write operations must use an explicit write transaction; do not use `readOnly=true` for state-mutating use cases.

### 14.3. FlushModeType.AUTO and COMMIT

JPA provides `FlushModeType.AUTO` and `FlushModeType.COMMIT`:

~~~java
entityManager.setFlushMode(FlushModeType.AUTO);
~~~

In `AUTO` mode, the provider ensures query results appropriately reflect pending updates affecting the query per contract; in `COMMIT`, query visibility of pending changes prior to commit can differ and requires checking the specification.

Hibernate also has its own flush modes such as `AUTO`, `COMMIT`, `MANUAL`, and `ALWAYS` depending on version/API; do not assume JPA and Hibernate enums always map one-to-one.

When unwrapping `Session` and changing the flush mode:

~~~java
Session session = entityManager.unwrap(Session.class);
FlushMode previous = session.getHibernateFlushMode();

try {
    session.setHibernateFlushMode(FlushMode.MANUAL);
    // Intentional reads/writes...
} finally {
    session.setHibernateFlushMode(previous);
}
~~~

understand that this configures **the Session participating in the current transaction**, not a setting isolated to a single query. If you forget to restore it, other callers/repositories sharing that `Session` may experience unexpected flush behavior, leading to lost updates or queries missing pending state.

**Do not set MANUAL casually for performance optimization**; first use `@Transactional(readOnly = true)`, DTO projections, and query options with explicit contracts.

### 14.4. Explicit Flush Is Not Commit

~~~java
@Transactional
public void updateAndInspect(Long id) {
    Product p = entityManager.find(Product.class, id);
    p.deactivate();

    entityManager.flush(); // SQL sent to DB, but not yet committed.

    // Subsequent SQL in the same transaction can
    // observe the just-flushed result.
}
~~~

If the transaction subsequently rolls back, flushed SQL is also rolled back per DB transaction semantics. Do not use flush to "partially commit" a transaction.

## 15. Do Not Manually Manage the Lifecycle of an Unwrapped Hibernate Session

### 15.1. Calls to Avoid on a Spring-Managed Session

~~~java
@Transactional
public void badLifecycle() {
    Session session = entityManager.unwrap(Session.class);

    // Wrong approach for a managed Session:
    session.beginTransaction();
    session.getTransaction().commit();
    session.close();
}
~~~

Reasons:
- Spring already owns the transaction boundary.
- Manual commits can corrupt the transaction state tracked by the proxy/manager.
- Manual closing prevents subsequent callers/repositories from using the context.
- Under JTA, transaction semantics also differ from resource-local.

Do not manually open/close resources owned by the framework. If manual transaction handling is needed in a standalone Java SE program, that follows a different model.

### 15.2. Do Not Confuse unwrap with SessionFactory.openSession

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

differs from:

~~~java
Session session = sessionFactory.openSession();
~~~

`openSession()` creates a brand-new Hibernate `Session` with its own persistence context and lifecycle. It **does not automatically** join the current transaction just because it was called inside a Spring `@Transactional` method.

If code manually opens a `Session`, it must manage transactions/connections/cleanup according to the respective integration model. With Spring JPA, normally use the injected `EntityManager` proxy and unwrap when needed rather than opening a new `Session` that creates two contexts and state divergence.

### 15.3. SessionFactory.getCurrentSession Is Also Not Automatically Equivalent in All Setups

Hibernate provides `SessionFactory.getCurrentSession()` when a suitable `CurrentSessionContext` is configured. In some native Hibernate/Spring setups, it can return the current `Session` bound to the transaction.

However, when an application uses Spring Data JPA and `JpaTransactionManager`, **do not assume** calling `sessionFactory.getCurrentSession()` returns the exact `Session` used by `@PersistenceContext EntityManager`. That depends on integration/configuration/version.

In a JPA application that already has a transaction-bound `EntityManager`, `em.unwrap(Session.class)` is usually the less ambiguous path to obtain the corresponding `Session`.

### 15.4. Do Not Call em.getTransaction() on a Container-Managed Proxy

In plain Java SE, an application might use:

~~~java
EntityManager em = emf.createEntityManager();

EntityTransaction tx = em.getTransaction();
tx.begin();
try {
    // Operations...
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
} finally {
    em.close();
}
~~~

However, the above is an **application-managed EntityManager**; it differs from `@PersistenceContext` in Spring-managed JPA.

In Spring's declarative transaction model, use `@Transactional` or `TransactionTemplate`. Calling `em.getTransaction()` on a shared `EntityManager` proxy may be rejected by Spring because the transaction belongs to the transaction manager.

### 15.5. Do Not Reuse One EntityManager Across Requests

`EntityManagerFactory` is an infrastructure object that can be shared, whereas a target `EntityManager` is not thread-safe. If you manually call `emf.createEntityManager()`, you must manage its scope, thread confinement, and closing; do not store it in a singleton for use across HTTP requests.

## 16. Multiple EntityManagerFactories and Multiple Databases

### 16.1. Transaction Manager Must Match Persistence Unit

An application may have:
- `catalogEntityManagerFactory` / `catalogTransactionManager`.
- `billingEntityManagerFactory` / `billingTransactionManager`.

In this situation, you cannot assume an unqualified `@Transactional` will manage every `EntityManager` properly.

~~~text
Catalog service
  @PersistenceContext(unitName="catalogPU")
        |
        v
catalog EntityManagerFactory
        |
        v
catalog JpaTransactionManager
        |
        v
Catalog Database


Billing service
  @PersistenceContext(unitName="billingPU")
        |
        v
billing EntityManagerFactory
        |
        v
billing JpaTransactionManager
        |
        v
Billing Database
~~~

Example assuming the persistence units/beans are configured:

~~~java
@Service
public class CatalogService {

    @PersistenceContext(unitName = "catalogPU")
    private EntityManager catalogEntityManager;

    @Transactional("catalogTransactionManager")
    public void deactivate(Long id) {
        Session session =
            catalogEntityManager.unwrap(Session.class);

        Product product = session.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product missing");
        }
        product.deactivate();
    }
}
~~~

`unitName` identifies the persistence unit represented by the `EntityManager` proxy. The transaction manager name identifies the resource managed by the Spring transaction. **Unwrap cannot fix an EntityManagerFactory/transaction manager that was chosen incorrectly.**

### 16.2. One Local Transaction Does Not Span Two Independent Databases

~~~java
@Transactional("catalogTransactionManager")
public void updateCatalogAndBilling() {
    // Catalog write...
    // Billing write using a different manager...
}
~~~

`JpaTransactionManager` for Catalog does not automatically make the Billing DB part of an atomic transaction. If business logic requires cross-resource atomicity, design JTA/XA where appropriate, or saga/outbox/compensation with eventual consistency.

Do not believe that two repositories using Hibernate and both calling `unwrap(Session.class)` share the same JDBC transaction.

### 16.3. Select the Right Tenant and Data Source

If the application uses multi-tenancy, the `Session` corresponds to the tenant/connection/schema established by the provider when creating the context. Do not pass a `Session` from tenant A to a request for tenant B or switch tenant context mid-`Session` without dedicated design.

A Hibernate `@Filter` for tenants is not an automatic security barrier for all native SQL/direct lookups/bulk operations. Verify all access paths together with DB isolation policies.

## 17. Transaction-Scoped and Extended Persistence Contexts

### 17.1. Transaction-Scoped Is the Common Choice

~~~java
@PersistenceContext
private EntityManager em;
~~~

In typical stateless Spring services, this is a transaction-scoped `EntityManager` proxy. The target persistence context is coordinated with the transaction; after the scope ends and the context closes, entity references become detached.

The proxy field is safe to inject into a singleton Spring bean; the target `EntityManager`/`Session` is not an object shared concurrently across requests.

### 17.2. Extended Persistence Context

JPA supports:

~~~java
@PersistenceContext(type = PersistenceContextType.EXTENDED)
private EntityManager extendedEntityManager;
~~~

An extended context can live across multiple transactions, fitting certain stateful/conversation-scoped components designed specifically for it.

However:
- `EntityManager` is not thread-safe.
- Do not unconditionally inject an extended target into a concurrently accessed singleton.
- Managed entities can stay in memory for a long time and become stale.
- Transaction participation and flushing have distinct semantics.
- Consult Spring/JPA provider guides on scoped bean support.

For REST/stateless services, a transaction-scoped context is generally easier to understand and maintain.

### 17.3. Unsynchronized Persistence Context

Jakarta Persistence provides `SynchronizationType.UNSYNCHRONIZED` for a persistence context that does not automatically join a transaction until requested per JPA rules. This is an advanced feature, not the default for typical `@PersistenceContext` services.

If a project uses an unsynchronized context, understand `joinTransaction()` and flush rules before applying default transaction-scoped examples.

### 17.4. Checking Joined Status

~~~java
@Transactional
public void inspect() {
    boolean joined = entityManager.isJoinedToTransaction();

    if (!joined) {
        throw new IllegalStateException(
            "EntityManager not joined to transaction"
        );
    }
}
~~~

`isJoinedToTransaction()` is helpful for diagnostics, though it does not replace verifying the right transaction manager/`EntityManagerFactory` or transaction visibility on the DB.

## 18. Spring Data JpaRepository and EntityManager in One Transaction

Suppose the repository is:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
~~~

Service:

~~~java
@Service
public class ProductWorkflow {

    private final ProductRepository repository;

    @PersistenceContext
    private EntityManager em;

    public ProductWorkflow(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void process(Long id) {
        Product fromRepo = repository.findById(id)
            .orElseThrow();

        Product fromEm = em.find(Product.class, id);

        if (fromRepo != fromEm) {
            throw new IllegalStateException(
                "Expected the same managed entity"
            );
        }

        Session session = em.unwrap(Session.class);
        Product fromSession = session.find(Product.class, id);

        fromSession.deactivate();
        // No need to save/merge a still-managed entity
        // for Hibernate to dirty-check on flush.
    }
}
~~~

When the repository and `EntityManager` use **the same EntityManagerFactory and persistence context** inside a transaction, loads of the same entity identity usually return the same object.

If propagation creates a new transaction, the repository uses a different EMF, or code calls `clear()/detach()`, the identity scope may differ. Do not infer from two Java variables not being `==` that "Hibernate created two DB rows."

### 18.1. Spring Data save Does Not Necessarily Flush Immediately

`JpaRepository.save` typically calls `persist` or `merge` depending on entity state/newness. It does not force SQL to be sent immediately at the time of the call:

~~~java
@Transactional
public void createAndReadBySql(Product product) {
    repository.save(product);
    em.flush(); // If subsequent SQL needs to read pending changes.

    Session session = em.unwrap(Session.class);
    // Native SQL/query...
}
~~~

With an `IDENTITY` generator, `INSERT` may execute early to obtain the identifier; with `SEQUENCE` and other generators, timing may differ. Do not equate `save` with `saveAndFlush`.

### 18.2. A Service Calling Both Spring Data and a Hibernate-Specific Adapter

~~~text
CatalogUseCase @Transactional
            |
            +-- ProductRepository (Spring Data JPA)
            |
            +-- HibernateProductReader
                     @PersistenceContext EntityManager
                     unwrap(Session.class)
            |
            v
     Transaction-bound context (if same EMF)
~~~

This is a valid organization: most code uses portable APIs, while a small portion requiring Hibernate-specific features resides in an infrastructure adapter.

## 19. TransactionTemplate: Creating Explicit Transactions in Code

`@Transactional` fits most service methods. When programmatic transaction control is needed (e.g., job workers or methods that cannot be invoked through a transaction proxy), Spring provides `TransactionTemplate`.

### 19.1. Programmatic Transaction Example

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ProgrammaticProductReader {

    private final TransactionTemplate txTemplate;

    @PersistenceContext
    private EntityManager em;

    public ProgrammaticProductReader(
        PlatformTransactionManager transactionManager
    ) {
        this.txTemplate = new TransactionTemplate(transactionManager);
    }

    public ProductCard loadCard(Long id) {
        return txTemplate.execute(status -> {
            Product product = em.find(Product.class, id);

            if (product == null) {
                return null;
            }

            // Can unwrap here if Hibernate Session is needed.
            Session session = em.unwrap(Session.class);

            return new ProductCard(
                product.getId(), product.getName(), product.getPrice()
            );
        });
    }
}
~~~

The `session` variable illustrates when to unwrap; if the method only uses JPA `find`, unwrapping is unnecessary. The code assumes Spring injects the `PlatformTransactionManager` matching this `EntityManagerFactory`.

### 19.2. Do Not Return Session Out of a Transaction Callback

Wrong direction:

~~~java
Session leaked = txTemplate.execute(
    status -> em.unwrap(Session.class)
);

// Transaction callback has ended; Session may already be cleaned up.
// Do not use leaked here.
~~~

Instead, return a DTO, scalar, or a result processed/materialized inside the callback.

### 19.3. TransactionTemplate Does Not Turn Multiple Databases into One Transaction

A `TransactionTemplate` uses a specific transaction manager. It does not coordinate two local resources into an XA transaction merely by having them appear inside the same lambda. Proper configuration/resource management is required if a workflow touches multiple DBs.

## 20. Complete Use Case: Updating via JPA and Reading with Hibernate

Suppose an API receives a request to update a price and return product details.

### 20.1. Response DTO

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductCard(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

### 20.2. Application Service

~~~java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;

@Service
public class CatalogApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public ProductCard updateAndRead(
            Long id,
            BigDecimal nextPrice) {

        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        product.changePrice(nextPrice);

        // Intentional flush so the DTO query's SQL reads the new DB state.
        // Not required for every service operation.
        em.flush();

        Session session = em.unwrap(Session.class);

        return session.createSelectionQuery(
            """
            select new com.example.catalog.ProductCard(
                p.id, p.name, p.price
            )
            from Product p
            where p.id = :id
            """,
            ProductCard.class
        )
        .setParameter("id", id)
        .getSingleResult();
    }
}
~~~

Mechanism:
1. Spring intercepts the method and begins/joins a transaction.
2. `em.find` loads a managed `Product` into the context.
3. `product.changePrice` mutates Java state.
4. `em.flush()` emits pending SQL inside the transaction, **without committing**.
5. `em.unwrap(Session.class)` accesses the `Session` of the same context.
6. The HQL constructor query returns a DTO, avoiding returning a managed entity to the controller.
7. Spring's transaction manager decides commit/rollback when the method ends.

The `flush` in the example illustrates clearly when a query must see pending DB state; in a use case that only needs a response from the managed `Product`, you could construct the DTO directly from getters and let flush happen at commit. Avoid needless early flushes if they reduce batching.

### 20.3. Optimistic Locking Does Not Disappear on Unwrap

If `Product` has `@Version`, Hibernate-managed entity updates through JPA or `Session` still participate in version checking per entity mapping. However, `Session.createMutationQuery(...)` performs bulk mutations and native SQL has different semantics; do not assume they check per-entity versions the same way entity-level dirty checking does.

### 20.4. Hibernate-Specific Adapter Instead of Overusing Unwrap

An upgrade-friendly architecture:

~~~text
Controller
    |
    v
CatalogUseCase / Domain Service
    |
    +-- ProductRepository (portable JPA)
    |
    +-- ProductReadPort (application interface)
              |
              v
      HibernateProductReadAdapter
              |
       EntityManager.unwrap(Session.class)
~~~

Isolating HQL extensions and Session-specific APIs in an adapter reduces provider coupling in core domain/application layers.

## 21. Debugging Transactions and Session: Symptom Checklist

When code throws errors or data looks wrong, determine:
- Was the method actually called through a Spring transaction proxy?
- Does the transaction manager match the `EntityManagerFactory`/`DataSource`?
- Is the current transaction active/joined?
- Is there an appropriate target `Session`/`EntityManager`?
- Is the entity managed, detached, or new?
- Was SQL flushed or was only Java state mutated?
- Has the context/transaction already closed?
- Is there an async/thread switch or new propagation?
- Is an OSIV or read-only flush policy affecting behavior?

### 21.1. Common Errors Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `TransactionRequiredException` on flush | No active/joined transaction | Place `@Transactional` on proxy-invoked entry point; check manager |
| `@Transactional` does nothing | Self-invocation, manual `new` of bean, proxy not intercepting | Call via Spring bean/proxy, redesign boundary |
| `ClassCastException` casting EntityManager to Session | Injected EM is a shared proxy | Use `em.unwrap(Session.class)` |
| `PersistenceException` unwrapping Session | JPA provider is not Hibernate or unsupported | Check provider and dependencies |
| `Session is closed` after service method | Session leaked outside scope or manually closed | Unwrap and use immediately within transaction |
| `LazyInitializationException` when returning entity | Accessing lazy association after context closed | Fetch inside transaction, return DTO |
| Lazy SQL runs during JSON serialization | OSIV enabled or session still open | Disable/evaluate OSIV, design DTO/fetch plan |
| New Session does not see entity changes | Transaction not flushed/committed, isolation/cache | Verify commit and context/cache |
| `readOnly=true` and no UPDATE seen | Hibernate/Spring flush/read-only semantics | Use a proper write transaction per contract |
| `getTransaction()` rejected | Shared JPA EntityManager managed by Spring | Use `@Transactional`/`TransactionTemplate` |
| Repository A and EntityManager B don't return same entity instance | Different EMF/context/propagation or cleared | Check persistence unit and transaction |
| `getCurrentSession()` finds no Session | `CurrentSessionContext` not configured appropriately | In Spring JPA, prefer `em.unwrap(Session.class)` |
| `REQUIRES_NEW` causes connection exhaustion | Outer transaction holds connection, inner needs another | Evaluate pool and propagation |
| Outer commit fails with `UnexpectedRollbackException` | Inner operation marked rollback-only | Inspect root exception and rollback handling |
| `@Async` fails reading Session | Thread does not inherit transaction/context | Transaction in worker, pass IDs/DTO |
| Hibernate Query changes L1 state unexpectedly | Bulk DML does not sync managed entities | Refresh/clear/new context intentionally |
| Calling `session.clear()` detaches objects | Clear affects entire context, including JPA entities | Consider refresh/detach or different boundary |
| Custom flush mode affects other repository | Changed mode on shared Session without restoring | Restore in `finally`; avoid overuse |
| JDBC SQL does not see pending changes | Not flushed or using different resource/connection | Flush intentionally, verify transaction sharing |
| Database B commits even though A rolled back | Independent transaction managers/resources | JTA/XA or saga/outbox design |
| `NoResultException` on `getSingleResult` | No entity matches predicate | Handle absence or use optional/list method |
| Hibernate API fails to compile after upgrade | Hibernate 5/6/7 API/namespace differences | Check migration guide and imports |
| L1 retains stale state after native SQL | Native mutation does not auto-refresh entities | Refresh/clear/new context |

### 21.2. Checking Active Transaction in Spring

~~~java
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Transactional
public void diagnostic() {
    boolean active =
        TransactionSynchronizationManager.isActualTransactionActive();

    boolean joined = entityManager.isJoinedToTransaction();

    Session session = entityManager.unwrap(Session.class);

    System.out.println("springTxActive=" + active);
    System.out.println("entityManagerJoined=" + joined);
    System.out.println("sessionOpen=" + session.isOpen());
}
~~~

This is a diagnostic check; do not log session internals or sensitive data unnecessarily in production. `session.isOpen()` does not prove a transaction is active; OSIV or other Session scopes can keep a Session open outside a transaction.

### 21.3. Transaction Logger and SQL Logger

When debugging, you can enable Spring transaction and Hibernate SQL log categories appropriate for your version:

~~~properties
logging.level.org.springframework.transaction=TRACE
logging.level.org.springframework.orm.jpa=DEBUG
logging.level.org.hibernate.SQL=DEBUG
~~~

SQL logs show statement execution/flush timing, while Spring transaction logs reveal begin/join/commit/rollback. Avoid enabling bind parameter logging (especially PII or sensitive values) in production without proper safeguards.

## 22. Integration Tests: Proving Shared Context and Correct Transactions

### 22.1. Testing Shared Entity Identity Across JPA and Session

A test with a real database and Spring context:

~~~java
@SpringBootTest
class EntityManagerSessionIntegrationTest {

    @PersistenceContext
    private EntityManager em;

    @Test
    @Transactional
    void jpaAndHibernateSeeSameManagedInstance() {
        Long id = /* ID of Product already in fixture */ 42L;

        Product viaJpa = em.find(Product.class, id);
        assertNotNull(viaJpa);

        Session session = em.unwrap(Session.class);
        Product viaSession = session.find(Product.class, id);

        assertSame(viaJpa, viaSession);
        assertTrue(em.contains(viaJpa));
    }
}
~~~

This example uses JUnit 5 assertions and a `Product#42` fixture; import `@SpringBootTest`, `@Test`, `@Transactional`, `assertSame`, and `assertTrue` per your dependencies. Standard test-managed transactions usually roll back after the test, so avoid inferring that the test verified an actual commit to the database.

### 22.2. Testing Proxy Interception on Services

A `@Transactional` annotation wrapping a test method can **mask a bug** where the service is missing `@Transactional`, because the service automatically joins the existing test transaction.

To verify a service transaction boundary truly works:
1. Call the service bean via the Spring context.
2. Avoid test-level `@Transactional` wrapping the call under test.
3. Have the service perform a write.
4. Read from a new transaction/`EntityManager` after the service returns.
5. Verify commit/rollback per contract.

If tests require database isolation, use fixture cleanup or `TransactionTemplate`/`TestTransaction` as appropriate; do not assume test rollback automatically includes `REQUIRES_NEW` transactions committed by the service.

### 22.3. Testing Exception Rollback

A use case:

~~~java
@Transactional
public void createAndFail(Product product) {
    entityManager.persist(product);
    throw new IllegalStateException("Force rollback");
}
~~~

An integration test calls the service through the Spring proxy, catches the exception, and queries in a new transaction to confirm the row was not committed. Even if SQL was flushed before the exception, transaction rollback must undo it per DB semantics.

### 22.4. Testing REQUIRES_NEW

Set up bean A with a `REQUIRED` transaction and bean B with `REQUIRES_NEW`. In the test, verify:
- When B commits, B's changes can persist even if A rolls back (by design).
- A's `EntityManager`/persistence context does not automatically share managed identities with B.
- Do not rely on comparing `Session` object identity with `==` to prove transaction correctness; observing SQL/results/rollback alongside context behavior is more appropriate.

### 22.5. Testing Read-Only and Flush

A test can verify that a `readOnly` service does not rely on entity dirty checking to perform writes. However, do not assume every driver/DB blocks DML under `readOnly`; tests must match the project contract and exact Spring/Hibernate/DB versions.

### 22.6. Testing @Async

Have the async worker receive a `Product` ID and load/update it inside the worker transaction. Do not pass a `Session`/managed entity from the caller. Verify that the callback/future completes, the transaction commits, and no `LazyInitializationException` occurs from cross-thread access.

### 22.7. Why Mocking EntityManager Is Insufficient

A mock can return a fake `Session` from `unwrap`, but it cannot verify:
- Whether the shared `EntityManager` proxy has a real transaction-bound target.
- Whether dirty checking and flushing occur.
- Whether Hibernate `Session` and JPA `EntityManager` share an identity map.
- Whether transaction propagation suspends/resumes correctly.
- Lazy loading/OSIV and SQL driver behavior.
- Commit/rollback on the database.

These behaviors require integration tests with Spring transaction infrastructure, the Hibernate provider, and an appropriate database.

## 23. Practice Exercises and Self-Check Questions

### Exercise 1 — Distinguishing Proxy and Target EntityManager

A singleton Spring service has:

~~~java
@PersistenceContext
private EntityManager em;
~~~

**Question:** Do all requests use the same target `EntityManager`?

**Answer:** No. In Spring's transaction-scoped model, the field is normally a shared `EntityManager` proxy routing to the target bound to the current transaction/context. Sharing the proxy does not mean sharing a single persistence context across requests.

### Exercise 2 — Obtaining Session

~~~java
Session session = (Session) em;
~~~

**Question:** Should you cast directly?

**Answer:** No. Spring may inject a proxy that does not implement `Session`. Use `em.unwrap(Session.class)` when Hibernate is the provider.

### Exercise 3 — Who Opens the Transaction?

A service method is annotated with `@Transactional`, and code calls `em.unwrap(Session.class)`.

**Question:** Do you need to call `session.beginTransaction()` and `session.getTransaction().commit()`?

**Answer:** No, not in the Spring-managed transaction model. The Spring transaction manager owns begin/commit/rollback.

### Exercise 4 — @Transactional Self-Invocation

~~~java
public void run() {
    update(42L);
}

@Transactional
public void update(Long id) {
    // ...
}
~~~

**Question:** Is the transaction proxy guaranteed to intercept the call to `update` from `run`?

**Answer:** No, not in typical proxy-based Spring AOP. Route the transactional entry point through a bean/proxy or redesign the boundary.

### Exercise 5 — Shared Context Between JpaRepository and Session

A repository and `EntityManager` use the same EMF/transaction; both load `Product#42`.

**Question:** Can you expect the same Java instance?

**Answer:** Yes, if the entity type/identifier and persistence context are the same, per the identity map. If propagation or EMF differs, this does not apply.

### Exercise 6 — Unwrapping Outside a Transaction

~~~java
public List<Product> findAll() {
    Session session = em.unwrap(Session.class);
    return session.createSelectionQuery(
        "from Product", Product.class
    ).getResultList();
}
~~~

**Question:** Is the `Session` guaranteed to be retained across multiple repository calls outside a transaction?

**Answer:** No. The shared `EntityManager` proxy may use a temporary target or a different context; the safe approach is placing a read transaction on the application service and using the `Session` within that scope.

### Exercise 7 — Manually Closing Session

Inside a `@Transactional` method, a developer calls `session.close()` after a query.

**Question:** What is the risk?

**Answer:** The Spring-managed `Session` may be closed while the transaction/caller still needs it; cleanup must remain with the framework.

### Exercise 8 — Lost UPDATE in a readOnly Transaction

~~~java
@Transactional(readOnly = true)
public void changePrice(Long id, BigDecimal value) {
    em.find(Product.class, id).changePrice(value);
}
~~~

**Question:** Should you rely on commit to write the price?

**Answer:** No. Spring/Hibernate may optimize read-only by altering flushing/dirty checking. Declare a proper write transaction for the intended purpose.

### Exercise 9 — Flush Differs from Commit

~~~java
em.flush();
~~~

**Question:** Are other transactions guaranteed to see the just-flushed data?

**Answer:** No. Flush sends pending SQL within the current transaction; visibility still depends on commit and isolation.

### Exercise 10 — Bulk HQL and Stale Managed Entities

A service has loaded `Product#42`; a `MutationQuery` updates `active=false`.

**Question:** Is `product.isActive()` guaranteed to return `false` automatically?

**Answer:** No. Bulk DML does not update individual Java managed objects; refresh/clear within the necessary scope.

### Exercise 11 — @Async

An outer method in a transaction calls an `@Async` worker and passes a Hibernate `Session`.

**Question:** Is this appropriate?

**Answer:** No. `Session` is not thread-safe; transaction context does not automatically propagate across threads. Pass an ID/DTO and open a transaction/`EntityManager` in the worker.

### Exercise 12 — Lazy Loading Outside the Service

A service returns a `Product` with `@ManyToOne(fetch = LAZY)`, and the controller accesses the association after the `EntityManager` has closed.

**Question:** What error might occur?

**Answer:** `LazyInitializationException`. Query the required data and map to a DTO inside the transaction, or design an appropriate fetch plan.

### Exercise 13 — OSIV

An application has Open EntityManager in View enabled; the controller/serializer can still lazy-load even after the service transaction has finished.

**Question:** Does that mean all SQL runs inside a single business transaction?

**Answer:** No. The `Session`/context lifetime can outlive the transaction lifetime, triggering lazy SQL outside the service boundary.

### Exercise 14 — REQUIRES_NEW

Transaction A calls `AuditService` (`REQUIRES_NEW`) through a Spring proxy.

**Question:** Is the `Session` unwrapped inside B guaranteed to be A's `Session`?

**Answer:** No. B typically receives its own transaction/resource/context; A is suspended and resumed.

### Exercise 15 — Multiple Databases

`@Transactional("catalogTransactionManager")` is used, yet code unwraps from `@PersistenceContext(unitName="billingPU")`.

**Question:** What needs to be checked?

**Answer:** Does the transaction manager manage the billing `EntityManager`/DB? `unwrap` does not bridge into a different transaction. Specify the matching unit/manager or design cross-resource transactions explicitly.

### Exercise 16 — Modified Flush Mode

A repository calls `session.setHibernateFlushMode(FlushMode.MANUAL)` and does not restore it.

**Question:** What is the risk to other repositories in the same transaction?

**Answer:** The shared `Session` may run with an unexpected flush mode, causing pending changes not to flush as callers expect. Only change the mode when you understand the contract, and restore it intentionally.

### Exercise 17 — SessionFactory.openSession

A developer calls `sessionFactory.openSession()` inside a `@Transactional` service that already has an injected `EntityManager`.

**Question:** Does the new `Session` automatically share its context with the `EntityManager`?

**Answer:** No. It creates a separate `Session`/persistence context and does not automatically join the current transaction merely by being called inside an annotated method.

### Exercise 18 — Test Masked by Test Transaction

A `@SpringBootTest @Transactional` test calls a service missing `@Transactional`; everything still passes.

**Question:** What was missed?

**Answer:** The test already started a transaction beforehand, so the service could join the test transaction even though the production entry point has none. Verify with an integration test calling the service **outside a test-managed transaction** and inspecting commit/rollback.

### Exercise 19 — Portable JPA or Hibernate-Specific?

The requirement is only `find` and a JPQL `select`.

**Question:** Is unwrapping `Session` necessary?

**Answer:** No. `EntityManager`/`TypedQuery`/Spring Data repositories are more appropriate if no Hibernate-specific API is needed.

### Exercise 20 — Resource Leak

A service saves an unwrapped `Session` into a field and reuses it on the next request.

**Question:** Which principle is violated?

**Answer:** A target `Session` is stateful, not thread-safe, and tied to a transaction/context lifecycle; only hold the Spring-injected shared `EntityManager` proxy, never a target `Session` across requests.

### Exercise 21 — @Version After Bulk SQL

Entity `Product` has `@Version`; a native SQL updates `price` without updating `version`.

**Question:** Is Hibernate guaranteed to detect all lost updates?

**Answer:** No. Native SQL must participate in the same version/locking strategy; also handle stale persistence contexts.

### Exercise 22 — TransactionTemplate

`TransactionTemplate.execute(...)` returns a `Session` object for later use.

**Question:** Should you do this?

**Answer:** No. The transaction scope has already ended; execute queries inside the callback and return scalar/DTO results.

### Exercise 23 — @PersistenceContext EXTENDED

A singleton service uses `PersistenceContextType.EXTENDED` and is accessed concurrently by multiple requests.

**Question:** What is the risk?

**Answer:** An extended target `EntityManager` is not thread-safe; it can retain managed state for long periods and cause races/stale data. Use an appropriate scope/stateful component or the transaction-scoped default.

### Exercise 24 — Choosing Where to Place the Transaction

A workflow reads a `Product`, updates its price, saves an audit record, and returns a DTO.

**Question:** Should `@Transactional` be placed on a repository getter or on the application use case?

**Answer:** The application service/use-case boundary is usually clearer because it expresses an atomic unit of business work; repositories participate in that transaction. If the audit needs an independent commit, define its propagation and failure semantics separately.

## 24. Summary

### 24.1. Three Things Always to Distinguish

**(1) An injected EntityManager proxy is not always a single target EntityManager.** In transaction-scoped Spring JPA, the proxy delegates to the target bound to the current transaction/context.

**(2) Session unwrap is a Hibernate-native view into the target EntityManager.** It does not create a new transaction, does not open a separate persistence context, and does not transfer lifecycle ownership to the caller.

**(3) Transaction boundaries do not equal Session lifecycles in all configurations.** OSIV, extended persistence contexts, propagation, async execution, and multi-EMF setups each have distinct boundaries.

### 24.2. Quick API Selection

| Need | Tool to Consider |
|---|---|
| CRUD, portable JPQL | `EntityManager` or Spring Data JPA |
| Unit of work with multiple repository operations | `@Transactional` at application service |
| Explicit programmatic transactions | `TransactionTemplate` |
| HQL `SelectionQuery`/`MutationQuery` | `em.unwrap(Session.class)` |
| Hibernate filters, JDBC batch overrides, native query spaces | Hibernate `Session` via unwrap |
| JDBC needing the Session's connection | `Session.doWork(...)` with proper transaction ownership |
| Opening an independent Session in a Java SE program | `SessionFactory.openSession()` with full lifecycle management |
| Read responses avoiding lazy loading after transaction | DTO projection/fetch inside transaction |
| Async/background jobs | Open transaction in worker, pass IDs/DTOs |
| Multi-EMF / multi-DB | Match persistence unit and transaction manager; design cross-DB atomicity separately |

### 24.3. Code Pattern to Remember

~~~java
@Service
public class ExampleService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<ProductCard> execute() {
        Session session = entityManager.unwrap(Session.class);

        return session.createSelectionQuery(
            """
            select new com.example.catalog.ProductCard(
                p.id, p.name, p.price
            )
            from Product p
            where p.active = true
            order by p.id
            """,
            ProductCard.class
        ).getResultList();
    }
}
~~~

With this pattern:
- Spring provides the `EntityManager` proxy.
- Spring controls the transaction.
- `Session` is unwrapped where used.
- Do not call `beginTransaction()`/`commit()`/`close()` on the `Session`.
- Return DTOs to avoid relying on lazy loading after the transaction ends.

### 24.4. Anti-Checklist

- Do not cast a shared `EntityManager` directly to `Session`.
- Do not unwrap `Session` in a constructor and hold it in a singleton field.
- Do not manually close/commit a Spring-managed `Session`.
- Do not rely on self-invocation for `@Transactional` to be proxy-intercepted.
- Do not use the same `Session` concurrently in `@Async`/parallel streams.
- Do not assume `readOnly=true` equals a DB write lock.
- Do not assume OSIV keeps the same transaction open until the serializer finishes.
- Do not conclude `flush()` equals commit.
- Do not confuse Hibernate bulk mutations with managed-entity dirty checking.
- Do not call `openSession()` when the goal is simply continuing the current transaction-bound context.
- Do not let a multi-EMF application pick the wrong transaction manager.
- Do not return a target `Session`/`EntityManager` outside the use-case scope.

## Official Documentation

- [Spring Framework — ORM / JPA](https://docs.spring.io/spring-framework/reference/data-access/orm/jpa.html) — `EntityManagerFactory`, `@PersistenceContext`, shared `EntityManager`, and transaction integration.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html) — `@Transactional` and proxy interception.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html) — `REQUIRED`, `REQUIRES_NEW`, `NESTED`.
- [Spring Framework — TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — programmatic transaction management.
- [Spring Framework — JpaTransactionManager Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/JpaTransactionManager.html) — JPA transaction resource coordination.
- [Spring Framework — SharedEntityManagerCreator Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/SharedEntityManagerCreator.html) — shared transaction-aware `EntityManager` proxy.
- [Spring Boot — Data JPA](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.jpa-and-spring-data) — JPA auto-configuration/OSIV and Spring Data integration.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — choose the User Guide/Javadocs for your exact version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — Session/persistence context, flushing, HQL, lazy loading, and native APIs.
- [Hibernate ORM 6.6 Session Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html) — native `Session` API and lifecycle.
- [Hibernate ORM 6.6 SelectionQuery Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/SelectionQuery.html) — Hibernate selection queries.
- [Hibernate ORM 6.6 MutationQuery Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/MutationQuery.html) — HQL bulk mutations.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `EntityManager`, persistence context, `unwrap`, transaction contracts.

> The primary mechanisms apply to Spring **imperative** transaction management and Hibernate ORM/Jakarta Persistence in typical applications. Details of proxies, read-only optimizations, OSIV, transaction propagation, native APIs, and namespaces vary by Spring/Hibernate version, transaction manager, and configuration. In a real project, verify against your exact dependency versions, database, and Spring transaction setup with integration tests.
