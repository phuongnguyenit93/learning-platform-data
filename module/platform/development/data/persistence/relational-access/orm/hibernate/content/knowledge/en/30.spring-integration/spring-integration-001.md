# How Spring Boot, Jakarta Persistence, and Hibernate Coordinate Initialization

## 1. The Big Picture: Three Distinct Roles

When developing a Java application with relational data persistence, we typically declare a few Spring Boot dependencies, write an entity annotated with `@Entity`, create a repository, and then use `@Transactional`. Many infrastructure objects appear without the developer instantiating them using `new`: `DataSource`, `EntityManagerFactory`, `EntityManager`, transaction manager, Hibernate `SessionFactory`, and Spring Data repository proxies.

To understand that process, we need to distinguish three components:

| Component | Nature | Primary Responsibility |
|---|---|---|
| **Spring Boot** | Tool for configuring, bootstrapping, and integrating Spring applications | Reading configuration, detecting dependencies, creating appropriate Spring beans, managing lifecycle |
| **Jakarta Persistence (JPA)** | Standard persistence specification/API for Java | Defining `@Entity`, `EntityManager`, `EntityManagerFactory`, lifecycle, queries, persistence context |
| **Hibernate ORM** | An implementation/provider of Jakarta Persistence; also has its own API | Reading mapping metadata, creating `SessionFactory`, managing entities, dirty checking, SQL generation, JDBC, and caching |

Spring Data JPA typically plays a complementary role:

| Component | Responsibility |
|---|---|
| **Spring Data JPA** | Creating repository implementations/proxies, supporting derived queries, `@Query`, pagination, and data access operations |

**Key point:** Spring Boot does not replace Hibernate, and Jakarta Persistence does not execute SQL on its own. Spring Boot configures the beans; Hibernate implements the JPA specification; Spring Data JPA builds the repository layer on top of JPA.

Example:

```java
@Entity
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    private String name;
}
```

`@Entity` is a **Jakarta Persistence** annotation, not a Spring Boot annotation. Hibernate reads this annotation to map the entity. Spring Boot helps initialize and connect Hibernate to the database, while Spring Data can generate a repository to operate on `Product`.

## 2. Initialization Flow Diagram

A typical Boot application using JPA has the following conceptual initialization flow:

```text
Main / SpringApplication.run(...)
                 |
                 v
        Spring ApplicationContext
                 |
           Auto-configuration
                 |
         +-------+--------+
         |                |
         v                v
  Configuration         Classpath:
  application.yml       JDBC driver, Hibernate,
  profiles, env         Spring Data JPA...
         |                |
         +-------+--------+
                 |
                 v
            DataSource
       (connection pool, JDBC)
                 |
                 v
      Entity scanning + mapping
                 |
                 v
   LocalContainerEntityManagerFactoryBean
                 |
                 v
          Hibernate provider
                 |
                 v
     EntityManagerFactory / SessionFactory
                 |
         +-------+------------+
         |                    |
         v                    v
  JpaTransactionManager   Spring Data repositories
         |                    |
         +--------+-----------+
                  |
                  v
          Application services
          @Transactional
                  |
                  v
       EntityManager / Hibernate Session
                  |
                  v
               JDBC / DB
```

This is a **logical** order for understanding dependencies, not a guarantee that every startup creates beans in an exact linear sequence. Spring can initialize singletons according to the dependency graph, and auto-configurations/dependencies vary by version.

## 3. Which Dependencies Are Needed?

In a Spring Boot application using Hibernate through Spring Data JPA, the main dependency is typically:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

The starter usually pulls in the required components of:

- Spring Data JPA.
- Spring ORM and transaction infrastructure.
- Jakarta Persistence API.
- Hibernate ORM as the default provider when compatible with Spring Boot's dependency management.
- Spring JDBC and components needed to configure persistence.

At the same time, the application needs the JDBC driver for the chosen database, for example PostgreSQL:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

There is no need to manually add a different Hibernate version than the one managed by Spring Boot without a valid reason. Arbitrarily overriding the Hibernate or Jakarta Persistence API version can create classpath conflicts and startup errors.

If using Flyway/Liquibase, add the corresponding dependency and database support module when required by the library version.

### 3.1. Distinguishing the JPA Starter and the JDBC Starter

| Dependency | Primary Expectation |
|---|---|
| `spring-boot-starter-jdbc` | `DataSource`, JDBC, `JdbcTemplate`, and JDBC transactions |
| `spring-boot-starter-data-jpa` | ORM/JPA integration, Hibernate, JPA repositories, and JPA transactions |

The JDBC starter alone does not turn an `@Entity` class into a managed entity. To use JPA, a provider along with `EntityManagerFactory` configuration is required.

## 4. From SpringApplication to ApplicationContext

The entry point is usually:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

`SpringApplication.run()` builds and refreshes the Spring `ApplicationContext`, creates the configuration environment, and activates conditional auto-configuration.

`@SpringBootApplication` includes essential Spring Boot capabilities such as configuration, component scanning, and auto-configuration. However, this annotation does not mean "any entity anywhere will be found automatically": the package scanning scope still matters.

During startup, Spring reads multiple configuration sources:

- `application.properties` or `application.yml`.
- Profile-specific configuration.
- Environment variables and system properties.
- Command-line arguments and other configured property sources.

Properties are bound to configuration objects/beans if the corresponding auto-configuration is activated. Not every property appearing in a file is guaranteed to be used by a bean: classpath conditions and bean overrides still determine this.

## 5. Auto-configuration: Conditional Bean Creation, Not Magic

Spring Boot uses auto-configuration to create beans based on:

1. Classes/dependencies present on the classpath.
2. Currently configured properties.
3. Whether the developer has already provided a custom bean.
4. Conditions regarding the environment, web/non-web context, and technologies in use.

For example, if a JDBC driver and matching URL are present, Boot can create a `DataSource`. When Hibernate/JPA is present and appropriate conditions are met, Boot configures the `EntityManagerFactory`, transaction manager, and repository infrastructure.

Important auto-configuration groups across many Boot versions:

- `DataSourceAutoConfiguration`.
- Auto-configuration for Hibernate JPA (commonly known via `HibernateJpaAutoConfiguration`).
- `TransactionAutoConfiguration` and transaction-manager-related configuration.
- `JpaRepositoriesAutoConfiguration`.

Class names and internal details can change between Spring Boot versions. What matters is understanding **conditional configuration**: a custom-defined bean can cause the default configuration to "back off", or multiple `DataSource` beans can leave Boot unable to decide which bean to pick.

### 5.1. When Does Auto-configuration Not Activate?

For example:

- Missing JPA/Hibernate dependencies.
- A matching custom `EntityManagerFactory` or `DataSource` causes part of the default configuration to be skipped.
- Multiple candidate beans exist without a clear selection rule.
- Auto-configuration is intentionally excluded.
- Properties or profiles do not provide a JDBC URL/driver.

If a bean does not appear, do not assume by default that "Spring Boot is broken"; check the auto-configuration conditions and existing beans.

## 6. How Is DataSource Created?

`DataSource` is the JDBC API for obtaining a database connection. A common configuration:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/store
spring.datasource.username=store_app
spring.datasource.password=dev_password_only
spring.datasource.driver-class-name=org.postgresql.Driver
```

This is a local development example. Production should use secret management or appropriate environment/config injection, and never commit real passwords to the repository.

When the classpath and properties match, Spring Boot can create a connection pool, typically HikariCP in common starter setups.

```text
Application services
         |
         v
   EntityManager / Session
         |
         v
     DataSource
         |
         v
    Connection pool
      /   |    \
     C1   C2   C3  ...
         |
         v
      Database
```

Distinction:

- `DataSource` can be a singleton bean shared across the entire application.
- The pool manages JDBC connections.
- A Hibernate Session/Persistence Context **is not** a JDBC connection pool.
- Each transaction can borrow a connection from the pool when needed; acquisition/release timing depends on Hibernate and transaction configuration.

### 6.1. Pool Size Is Not the Maximum Number of Sessions

An application with 200 concurrent HTTP requests and a connection pool of 20 does not necessarily have 200 active database connections. The pool limits the number of connections lent out; other requests may wait.

If the pool is too small, latency increases due to waiting for connections. If it is too large, the DB can become overloaded by too many concurrently executing connections. When startup succeeds but runtime is slow, measure pool metrics, SQL duration, and transaction duration.

## 7. Entity Scanning: How Does Hibernate Know Which Classes Are Entities?

Suppose the package structure is:

```text
com.example.store
  ├── StoreApplication.java
  ├── domain
  │     ├── Product.java
  │     └── Order.java
  ├── persistence
  │     └── ProductRepository.java
  └── service
        └── ProductService.java
```

Placing the main class in the parent package usually helps Boot discover components, entities, and repositories in sub-packages by convention.

Entity:

```java
package com.example.store.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    private String sku;
    private String name;

    protected Product() {}
}
```

If an entity lies outside the scanned area, Hibernate may not know about that class. When a repository declares an unmanaged entity, startup or first use may report an error like:

```text
Not a managed type: class com.other.module.Product
```

You can define the entity scanning scope explicitly:

```java
@SpringBootApplication
@EntityScan(basePackages = "com.example.shared.domain")
public class StoreApplication {}
```

This illustrates the case when entities are in another package. When using multiple packages, list all required regions completely. `@EntityScan` controls entity scanning; it does not replace component scan or repository scan.

## 8. Repository Scanning Differs from Entity Scanning

Spring Data JPA searches for interfaces of the form:

```java
package com.example.store.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    Optional<Product> findBySku(String sku);
}
```

Through repository infrastructure, Spring Data creates an appropriate proxy/implementation for that interface. However, it does not turn the `Product` class into an entity; Hibernate must recognize `Product` from its own metadata.

Three easily confused scanning scopes:

| Scan Type | Searches For | Common Configuration |
|---|---|---|
| Component scanning | `@Service`, `@Repository` classes, `@Component`... | `@ComponentScan`, root package |
| Entity scanning | `@Entity`, `@Embeddable`, related `@MappedSuperclass` | `@EntityScan` or persistence unit config |
| Repository scanning | Spring Data repository interfaces | `@EnableJpaRepositories` |

For example, you can specify the repository package:

```java
@SpringBootApplication
@EntityScan("com.example.store.domain")
@EnableJpaRepositories("com.example.store.persistence")
public class StoreApplication {}
```

With a standard package structure, these annotations are usually unnecessary. Configure explicitly only when conventions do not fit or when multiple persistence units exist.

## 9. Jakarta Persistence Provides Standard Metadata

Jakarta Persistence defines the annotations and API:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @Column(nullable = false)
    private String orderNumber;

    protected PurchaseOrder() {}
}
```

JPA annotations describe:

- Identity and primary key.
- Table name, column, and constraint metadata.
- Associations between entities.
- Fetch semantics.
- Versioning, converters, and entity callbacks.
- Persistence lifecycle contract.

Jakarta Persistence is a **specification**. It does not itself decide what SQL a specific database will use. Hibernate acts as the provider interpreting the mapping and generating corresponding SQL.

### 9.1. Jakarta vs javax: Why Does It Matter?

Older Spring Boot/JPA generations used the `javax.persistence.*` package. Generations based on Jakarta Persistence use `jakarta.persistence.*`.

Modern code example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
```

Do not mix the legacy `javax.persistence.Entity` into an application where the Hibernate/Jakarta version expects `jakarta.persistence.Entity`. A class with an annotation from the wrong namespace may not be recognized as an entity or may cause dependency conflicts.

When upgrading from an older Spring Boot generation to a newer one using Jakarta, you must review imports, validation namespaces, dependencies, libraries, and runtime compatibility—not just change a single configuration line.

## 10. Who Builds EntityManagerFactory?

In a Spring Boot/Spring ORM environment using JPA, a key integration component is `LocalContainerEntityManagerFactoryBean`.

It is a Spring `FactoryBean` that builds and manages a container-suitable JPA `EntityManagerFactory`:

```text
DataSource
     |
Entity packages / mapping metadata
     |
JPA and Hibernate properties
     |
     v
LocalContainerEntityManagerFactoryBean
     |
     v
Hibernate PersistenceProvider
     |
     v
EntityManagerFactory
     |
     v
SessionFactory implementation
```

The application does not need to call:

```java
Persistence.createEntityManagerFactory("myPersistenceUnit");
```

in a typical Boot configuration. Spring creates and manages `EntityManagerFactory` following the context lifecycle. Some multi-persistence-unit projects manually declare the `FactoryBean` and transaction manager, which is an advanced configuration.

### 10.1. Purpose of EntityManagerFactory

`EntityManagerFactory`:

- Is relatively expensive to create compared to an `EntityManager`.
- Holds mapping metadata and provider infrastructure.
- Is designed to be shared across multiple threads.
- Provides new `EntityManager` instances on demand.
- Is closed when the application context shuts down.

Do not create an `EntityManagerFactory` per HTTP request; doing so is very expensive and defeats the benefits of shared metadata and caching.

## 11. Hibernate Initializes SessionFactory and Mappings

When the Hibernate JPA provider is bootstrapped, it needs to:

1. Discover managed entity classes and mapping metadata.
2. Analyze `@Id`, generation strategies, associations, embeddables, converters...
3. Build the metamodel, entity persisters, and collection persisters.
4. Validate mapping correctness (e.g., an association pointing to an unmanaged entity).
5. Initialize services related to JDBC, Dialect, type system, cache, and event infrastructure.
6. Establish the foundation to open Hibernate Sessions/EntityManagers and translate queries at runtime.

For example, an error:

```text
Association targets an unknown entity
```

can occur when the related class is not scanned, uses the wrong annotation namespace, or has an invalid mapping declaration.

### 11.1. How Are EntityManagerFactory and SessionFactory Related?

With Hibernate as the JPA provider, `SessionFactory` is Hibernate's native API and serves as the underlying implementation of `EntityManagerFactory`. You can access the Hibernate API by unwrapping:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
```

When writing portable JPA, prefer the `EntityManagerFactory` and `EntityManager` interfaces. When Hibernate-specific features such as `StatelessSession`, native statistics, or proprietary query APIs are needed, you can unwrap intentionally.

Do not manually create an extra `SessionFactory` alongside the Boot-managed JPA `EntityManagerFactory` unless the architecture truly requires it. Two factories can create two separate caches, transaction boundaries, and connection usages.

## 12. Where Is Hibernate Dialect Determined?

Hibernate needs to know the DBMS to generate SQL, map types, and select driver/database capabilities.

In newer setups, Hibernate can determine the Dialect from JDBC metadata upon a successful connection. Some projects still configure it explicitly when specific environment requirements demand it.

Example:

```properties
spring.jpa.database-platform=org.hibernate.dialect.PostgreSQLDialect
```

Do not copy a Dialect class from a different Hibernate version without checking the classpath and version. A Dialect can be renamed, removed, or no longer require manual configuration.

If Hibernate cannot obtain JDBC metadata at startup, an "Unable to determine Dialect" error can be **a consequence of failing to connect to the DB or a missing JDBC URL**, rather than necessarily needing a Dialect class added.

Troubleshooting procedure:

- Verify the JDBC URL and username/password.
- Verify the driver is on the classpath.
- Verify network connectivity and database readiness.
- Inspect the root cause in the stack trace.
- Configure the Dialect explicitly only if needed, not to mask connection errors.

## 13. When Does the Database Schema Appear?

An important startup question is who is responsible for creating the schema:

| Management Approach | Who Creates or Alters Schema? | Guidance |
|---|---|---|
| Hibernate schema generation | Hibernate based on entity mappings | Suitable for demos/tests, use with care |
| Flyway | Versioned migration scripts | Typically suitable for production |
| Liquibase | Changesets and changelog | Typically suitable for production |
| External DBA/automation | Dedicated infrastructure workflow | Can fit enterprise setups |

Example Hibernate DDL setting in Boot:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Some common values:

| Value | General Meaning |
|---|---|
| `none` | Hibernate does not actively create/update the schema |
| `validate` | Compares the schema against mappings and throws an error on mismatch |
| `update` | Attempts to adjust the schema automatically; not a full-featured managed migration |
| `create` | Creates a new schema from mappings, potentially losing existing data |
| `create-drop` | Creates the schema and drops it when closing the factory per provider mechanism |

Do not use `create` or `create-drop` on databases containing data that must be preserved. Nor does `update` replace a migration system with versioning, reviews, and a rollback policy.

### 13.1. Default Values Are Not Fixed Across All Environments

Spring Boot may choose a different default DDL action depending on the database type (embedded vs. external), whether a schema manager like Flyway/Liquibase is present, and the version. Therefore, **do not rely on a default remembered from a tutorial**. Configure it explicitly:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

in environments where you need to ensure the database schema has already been created by migrations.

## 14. Boot Coordinates Flyway/Liquibase with JPA Startup

When an application uses a Boot-integrated migration tool, the intended order is typically:

```text
Create DataSource
        |
        v
Run Flyway/Liquibase migrations
        |
        v
Bootstrap / validate EntityManagerFactory
        |
        v
Initialize JPA repositories
        |
        v
Application ready to serve
```

Spring Boot has mechanisms to coordinate database initialization with beans that depend on the database. Bean ordering and auto-configuration details depend on the version, but in standard setups with Flyway/Liquibase, migrations should complete before schema-dependent JPA validation runs.

### 14.1. Why Should Multiple Schema Creation Approaches Not Be Mixed?

For example, simultaneously:

- Flyway alters the `order_status` column.
- Hibernate `ddl-auto=update` tries to alter the schema according to mappings.
- Another `schema.sql` file also runs on its own.

This mixture can cause schema drift and make it difficult to determine what created a table. Choose **one primary source of DDL management**, such as Flyway, and use Hibernate `validate` to detect mapping mismatches.

### 14.2. schema.sql and data.sql

Spring Boot also has mechanisms for executing SQL initialization scripts depending on configuration. The execution order of `schema.sql`/`data.sql` relative to JPA/Flyway should not be guessed. Properties such as `spring.jpa.defer-datasource-initialization` can affect the sequence in some versions.

In systems with migrations, manage seed/reference data with explicit versioning rather than letting multiple script initializers modify the schema without a transparent order.

## 15. How Is the Transaction Manager Created?

Spring transaction abstraction defines `PlatformTransactionManager`. For a typical single JPA persistence unit, Boot/Spring ORM can configure `JpaTransactionManager`.

```text
@Transactional service call
          |
          v
Spring transaction interceptor
          |
          v
JpaTransactionManager
          |
          +--> Bind EntityManager to transaction
          |
          +--> Participate in JDBC transaction
          |
          +--> Flush / commit or rollback
          |
          v
Database commit / rollback
```

`JpaTransactionManager` coordinates the JPA `EntityManager` and transactions through Spring transaction infrastructure. If the application uses JTA or multiple datasources, the transaction manager may differ; do not assume every transaction uses `JpaTransactionManager`.

### 15.1. Why Is the Right Transaction Manager Needed?

If there are multiple persistence units or multiple transaction managers, `@Transactional` must select the right manager. Otherwise, code may use an `EntityManager` belonging to a different factory than the currently open transaction.

Example of explicit specification:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void createOrder(...) {
    // Operate with the orders EntityManager.
}
```

The bean name in the example is illustrative; the project must configure the managers properly. A typical single-datasource/single-EMF setup does not need such complex configuration.

## 16. @PersistenceContext Is Not the Same as new EntityManager()

In Spring, code often looks like:

```java
@Repository
public class ProductDao {
    @PersistenceContext
    private EntityManager entityManager;
}
```

Spring does not necessarily inject a fixed concrete `EntityManager` that lives for the entire lifetime of the singleton repository. With the default transaction-scoped persistence context, Spring uses a **shared EntityManager proxy** mechanism to route calls to the `EntityManager` bound to the current transaction or create an `EntityManager` for the operation per framework rules.

```text
Singleton ProductDao
       |
       v
Injected EntityManager proxy
       |
       +--- Transaction A ---> EntityManager A
       |
       +--- Transaction B ---> EntityManager B
       |
       +--- Outside transaction ---> framework-managed behavior
```

This is why a singleton repository can still be used concurrently by multiple threads without sharing the same concrete `EntityManager`.

**A concrete EntityManager is not thread-safe.** Do not manually store a created `EntityManager` in a static field and share it across requests. The Spring proxy can be shared, but the underlying persistence context must follow transaction/thread boundaries.

## 17. How Does a @Transactional Request Execute?

Example:

```java
@Service
public class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void renameProduct(Long id, String newName) {
        Product p = products.findById(id)
            .orElseThrow();
        p.rename(newName);
    }
}
```

Conceptual sequence:

```text
HTTP request / job
      |
      v
Spring proxy intercepts @Transactional method
      |
      v
Transaction manager begins/joins transaction
      |
      v
EntityManager associated with transaction
      |
      v
Repository uses EntityManager
      |
      v
Hibernate SELECT -> managed Product
      |
      v
Business method changes managed state
      |
      v
Transaction commit triggers flush
      |
      v
Hibernate dirty checking -> UPDATE SQL
      |
      v
JDBC commit, cleanup thread-bound resources
```

This code does not need to call `products.save(p)` after modifying a managed entity within a transaction, because dirty checking can automatically write changes on flush/commit. However, if the entity is detached or the transaction is not applied as expected, the behavior will differ.

### 17.1. @Transactional Works Through a Spring Proxy

In the common proxy mode:

- Calls into the method through the Spring-managed proxy are handled by the interceptor.
- Calling another `@Transactional` method within the same object (*self-invocation*) may bypass the proxy.
- A method not managed by Spring does not automatically become transactional just by having the annotation.
- Visibility, final classes/methods, and proxy mode can affect interception depending on version and configuration.

Therefore, when a transaction does not open, inspect how the method is called and the bean proxy, not just the annotation.

## 18. Dirty Checking Is Hibernate's Job

Hibernate maintains a snapshot/tracking of managed entity state. On flush, Hibernate identifies changed properties and generates the corresponding SQL.

```java
@Transactional
public void changePrice(Long productId, BigDecimal newPrice) {
    Product p = entityManager.find(Product.class, productId);
    p.changePrice(newPrice);
}
```

If `Product` is managed and the change is permitted:

```sql
UPDATE product
SET price = ?
WHERE id = ?;
```

The SQL is illustrative; in practice it may include a version column, other columns, or a different SQL statement depending on mappings and Hibernate configuration.

Spring is not the component comparing individual entity fields; Hibernate/the provider manages dirty checking. Spring manages the transaction boundary and the `EntityManager` lifecycle.

### 18.1. Flush Does Not Mean Commit

`entityManager.flush()` synchronizes pending operations to the database within the transaction, but it does not commit. An exception after flush can still cause the transaction to roll back.

```text
persist()/change entity
        |
        v
flush() -> SQL sent
        |
        v
rollback -> uncommitted changes are undone
```

This point is important when interpreting SQL logs: seeing an `INSERT`/`UPDATE` does not prove the data was committed.

## 19. When Are Spring Data JPA Repositories Initialized?

Repository interface:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    Optional<Product> findBySku(String sku);
}
```

Spring Data infrastructure scans the interface, inspects the domain type/ID, and creates a repository proxy with a suitable implementation. It executes CRUD methods or derived queries based on the `EntityManager` and provider mappings.

```text
ProductRepository interface
          |
          v
Spring Data repository factory
          |
          v
Repository proxy
          |
          +-- findById() --> EntityManager.find()
          |
          +-- save() --> persist() or merge()
          |
          +-- findBySku() --> generated query
          |
          v
Hibernate/JPA provider -> JDBC/DB
```

This is a conceptual model. Methods may apply repository-level transaction defaults, query strategies, and other behaviors depending on the Spring Data version.

### 19.1. Save Does Not Mean "Always INSERT"

`JpaRepository.save(entity)` typically relies on newness detection to choose `persist()` or `merge()`. If an entity has an assigned ID, a version, or a custom `Persistable.isNew()`, newness detection must be designed accurately.

Do not treat `save()` as "immediately commit a row"; commit is determined by the transaction boundary. `saveAndFlush()` requests an earlier flush, but also does not mean commit.

## 20. Open EntityManager in View (OSIV)

In some Spring Boot web applications, the Open EntityManager in View mechanism may be enabled or configured by default.

OSIV keeps the `EntityManager` open across the request/view processing scope so lazy associations can be accessed after the service transaction has ended. This sometimes avoids `LazyInitializationException`, but easily masks poor fetch plan design and triggers SQL in the controller/serialization layer.

```text
OSIV disabled:
HTTP request
  -> @Transactional service (EntityManager managed)
  -> commit/close transaction persistence context
  -> serialize DTO

OSIV enabled:
HTTP request
  -> EntityManager remains open in web scope
  -> @Transactional service
  -> transaction ends
  -> view/serialization can still trigger lazy SQL
  -> EntityManager closes only when request ends
```

Do not confuse an **open EntityManager** with an **active database transaction**; OSIV can allow lazy reads outside the service transaction boundary.

In many REST APIs, a proactive design choice is often:

```properties
spring.jpa.open-in-view=false
```

Then load sufficient data within the service transaction using a fetch join, entity graph, or DTO projection. However, the decision to enable or disable OSIV should be based on application architecture; no single default applies to all versions or application types.

## 21. Lazy Loading, Session, and When the Transaction Ends

An association:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

may be a proxy or backed by a corresponding lazy loading mechanism. When code calls:

```java
order.getCustomer().getName();
```

Hibernate may need to execute an additional query. If the entity is detached and no valid persistence context remains to load it, a `LazyInitializationException` may occur.

The solution is usually not turning on `EAGER` for every association:

- Identify the data the API needs to return.
- Use query projections to fetch only the required fields.
- Use controlled `JOIN FETCH` / `EntityGraph`.
- Avoid serializing entity graphs directly.
- Place database work inside clear transaction/service boundaries.

Understanding Spring Boot startup shows where the `Session` comes from; understanding the transaction lifecycle shows how long the `Session` remains usable.

## 22. A Read-Only Transaction Is a Hint, Not a Write Firewall

Example:

```java
@Transactional(readOnly = true)
public ProductView getProduct(long id) {
    return repository.findViewById(id);
}
```

`readOnly=true` can influence flush mode, hints, or how transaction infrastructure interacts with the provider. However, it **is not a security guarantee that all SQL writes will be blocked by the DBMS** across every configuration.

When you need to guarantee a connection cannot write, use database permissions/read-only database roles or appropriate transaction/database configuration and test it. Do not use `@Transactional(readOnly = true)` as an authorization mechanism.

## 23. Validation Integration and Entity Callbacks

Hibernate handles the JPA lifecycle and can integrate Bean Validation when the provider/dependency is properly configured:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @NotBlank
    private String email;

    @PrePersist
    void beforeInsert() {
        // Lifecycle callback.
    }
}
```

In the Jakarta ecosystem, validation annotations are in `jakarta.validation.*` when using Jakarta Validation. Depending on dependencies/configuration, validation may be invoked at lifecycle events by the provider.

Distinctions:

- Spring MVC validation on request DTOs is not the same as JPA entity validation.
- Hibernate ORM persistence provider is not the same as the Hibernate Validator library.
- Database constraints remain the final line of defense for many data invariants.
- Bulk HQL/native DML does not execute full per-entity callbacks/validation like managed object operations.

Do not rely on a `@PreUpdate` callback to guarantee auditing for every bulk update executed via JDBC/native SQL.

## 24. How Do JPA/Hibernate Properties Flow Through Spring Boot?

Spring Boot has property groups:

| Group | Example | Effect |
|---|---|---|
| `spring.datasource.*` | URL, username, Hikari pool | JDBC DataSource |
| `spring.jpa.*` | show-sql, open-in-view, database-platform | JPA integration |
| `spring.jpa.hibernate.*` | ddl-auto | Integrated Hibernate schema management |
| `spring.jpa.properties.*` | hibernate.jdbc.batch_size | Provider-specific Hibernate properties |

Example:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/store
spring.datasource.username=store_app
spring.datasource.password=dev_password_only

spring.jpa.hibernate.ddl-auto=validate
spring.jpa.open-in-view=false
spring.jpa.properties.hibernate.format_sql=true
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

This configuration assumes the database and schema have already been created via migrations/appropriate DDL. Do not use the example's placeholder password outside local environments.

### 24.1. Be Careful with Property Names

Some Hibernate properties differ across major versions. Use only properties documented for your project's runtime version. Do not dump settings from multiple tutorials into configuration and assume all of them are applied.

### 24.2. Environment Profiles

Example:

```text
application.yml
application-dev.yml
application-test.yml
application-prod.yml
```

In development, SQL logging can be enabled. In production, restrict SQL/bind logs, use secrets, and configure connection pool, migrations, timeouts, and observability appropriately.

## 25. Notes on Logging SQL and Parameters

When investigating startup or queries:

```properties
spring.jpa.show-sql=true
spring.jpa.properties.hibernate.format_sql=true
```

This configuration is suitable for illustration in a local environment, but `show-sql` output is not a full tracing/metrics system and can add overhead.

For real debugging, consider Hibernate SQL and bind logger categories **matching your version**:

- Log SQL templates to understand query shape.
- Log bind parameters only when genuinely needed and with test data.
- Use connection pool/DB metrics to monitor wait times.
- Never log passwords, tokens, PII, or sensitive raw payloads in production.

A slow request can be caused by waiting for a connection, query plan, N+1, locks, or serialization; seeing a SQL statement in the log is not enough to identify the bottleneck.

## 26. Complete Example: Spring Boot + Hibernate Application

### 26.1. Entity

```java
package com.example.store.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name required");
        }
        this.name = newName;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

### 26.2. Repository

```java
package com.example.store.persistence;

import com.example.store.domain.Product;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {
    Optional<Product> findBySku(String sku);
}
```

### 26.3. Service

```java
package com.example.store.service;

import com.example.store.domain.Product;
import com.example.store.persistence.ProductRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long createProduct(String sku, String name) {
        Product product = new Product(sku, name);
        repository.save(product);
        return product.getId();
    }

    @Transactional
    public void renameProduct(Long id, String name) {
        Product product = repository.findById(id)
            .orElseThrow();
        product.rename(name);
    }

    @Transactional(readOnly = true)
    public String findName(Long id) {
        Product product = repository.findById(id)
            .orElseThrow();
        return product.getName();
    }
}
```

`createProduct()` may require an early flush for the ID to be available depending on the generator; many generators assign IDs before `INSERT`, but do not assume all generators/DBMSs behave identically. `renameProduct()` relies on dirty checking while `Product` is managed.

### 26.4. Schema Configuration

Example SQL migration:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(128) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL
);
```

This is merely DDL illustrating structure. If using a sequence/identity ID generator, the schema must have an ID generation mechanism matching `@GeneratedValue` and the DBMS. Do not use this DDL as a complete production migration without defining the ID generator.

### 26.5. Example Application Initialization Flow

```text
Spring Boot starts
  -> DataSource from datasource configuration
  -> Migration creates products table
  -> Hibernate scans Product
  -> Hibernate validates mapping against schema
  -> EntityManagerFactory ready
  -> Spring Data creates ProductRepository proxy
  -> Spring wires ProductService
  -> @Transactional service methods use Hibernate
```

This example illustrates the architecture; actual startup involves many additional beans and conditional logic.

## 27. Why Can the Same Entity "Not Exist" in Hibernate?

A Java class annotated with `@Entity` can still fail to be managed if:

- It resides outside the entity scanning packages.
- It mistakenly uses `javax.persistence.Entity` in a Jakarta runtime.
- JPA/Hibernate dependencies are missing.
- Multiple persistence units exist, and the class is registered with a different factory.
- It is excluded by a custom mapping configuration.
- The class does not satisfy the provider's entity/mapping rules.

Common errors:

```text
Not a managed type
Unknown entity
Unable to locate persister
Association targets an unknown entity
```

Diagnostic method:

1. Check annotation imports.
2. Check the entity package and the Boot application root package.
3. Check `@EntityScan`/persistence unit configuration.
4. Check which `EntityManagerFactory` the repository uses.
5. Check mapping diagnostics.

Do not fix this by creating a second `SessionFactory` inside a service: doing so usually complicates the architecture and does not fix the root cause.

## 28. Database Connection Errors at Startup

Example errors:

```text
Connection refused
Authentication failed
Could not obtain JDBC Connection
Unable to determine Dialect
```

Possible causes:

- The database is not running or not ready.
- Incorrect JDBC URL/port/hostname.
- Incorrect username/password.
- Blocked by network/firewall/DNS.
- The JDBC driver is not on the classpath.
- An application container uses `localhost` referring to itself rather than the DB container.
- Pool timeout during initialization.

When running Docker Compose, the JDBC hostname is usually the service name on the internal network, not `localhost` of the host machine; check the actual network architecture.

When Hibernate reports that it cannot determine the Dialect, read the **root cause** of JDBC metadata acquisition before forcing a Dialect class into configuration.

## 29. Schema Validation Errors and SQL

If enabled:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

and the schema is missing a table/column or has a type mismatch with the mapping, startup may fail with a schema validation message.

Example:

```text
Schema-validation: missing table [products]
```

This is a good signal in migration-controlled environments: the application should not serve traffic when important mappings and the schema do not match.

Steps:

1. Check whether migrations ran on the expected database/schema.
2. Check whether `DataSource` uses the expected URL/user/schema.
3. Check table/column names and schema qualifiers.
4. Check naming strategy, quoted identifiers, and JDBC types.
5. Do not change `validate` to `update` in production just to get past startup.

## 30. When Multiple DataSources or Multiple Persistence Units Exist

An application might read from a reporting DB and write to a primary DB. In that case:

```text
Primary DB                          Reporting DB
    |                                    |
DataSource A                         DataSource B
    |                                    |
EntityManagerFactory A               EntityManagerFactory B
    |                                    |
TransactionManager A                 TransactionManager B
    |                                    |
Repositories A                       Repositories B
```

Typically, explicit configuration is needed for:

- Bean names/qualifiers for DataSources.
- `LocalContainerEntityManagerFactoryBean` for each persistence unit.
- Entity packages belonging to each EMF.
- Repository scan bound to the right `entityManagerFactoryRef` and `transactionManagerRef`.
- Transaction boundaries and distributed consistency strategy.

Conceptual example:

```java
@EnableJpaRepositories(
    basePackages = "com.example.orders.repo",
    entityManagerFactoryRef = "ordersEntityManagerFactory",
    transactionManagerRef = "ordersTransactionManager"
)
class OrdersJpaConfiguration {
    // Required @Bean definitions for orders DataSource/EMF/TM.
}
```

This is an illustrative declaration snippet, not a complete multi-datasource configuration. Do not expect a regular `@Transactional` to automatically create a distributed transaction across two independent DBs; JTA/distributed transactions or an eventual consistency/outbox design is required when business logic demands it.

## 31. Spring Transaction Proxy and Rollback Exceptions

A method:

```java
@Transactional
public void placeOrder(...) {
    // Persist Order and update inventory.
}
```

in default Spring configuration usually rolls back on unchecked exceptions (`RuntimeException` and `Error`), while checked exceptions have different rules unless configured otherwise. You can use:

```java
@Transactional(rollbackFor = Exception.class)
public void importData() throws Exception {
    // Execute persistence operations.
}
```

Do not reflexively put `rollbackFor=Exception.class` on every method; determine which exceptions truly require rollback.

A subtle bug is catching an exception inside a transaction and neither rethrowing nor marking rollback:

```java
@Transactional
public void doWork() {
    try {
        repository.save(...);
    } catch (RuntimeException ex) {
        // If swallowed, the transaction interceptor may
        // not know it needs to roll back as expected.
    }
}
```

The transaction may still be marked rollback-only by the infrastructure in some situations, leading to `UnexpectedRollbackException`. Understand transaction state and error propagation rather than looking only at the annotation.

## 32. When Does Hibernate Actually Open a JDBC Connection?

Opening an `EntityManager`/Hibernate `Session` does not always mean immediately borrowing a JDBC connection.

Depending on connection handling mode and transaction:

- A `Session` may be created before accessing the DB.
- When SQL is needed, Hibernate obtains a connection from the `DataSource`.
- The connection is used for the transaction and can be returned to the pool per the corresponding mode.
- Flush/commit may require a connection if SQL is pending.

Therefore:

```text
@Transactional method starts
        |
        v
Session/persistence context available
        |
        +--> no SQL yet? JDBC connection acquisition may be deferred
        |
        v
First DB access / flush
        |
        v
Borrow connection from pool
```

This model depends on configuration/provider. When measuring pool wait times or connection leaks, check JDBC instrumentation and the Hibernate connection handling strategy for your running version.

## 33. Differences Between EntityManager, Session, and JDBC Connection

| Object | Provided By | Meaning |
|---|---|---|
| `EntityManager` | Jakarta Persistence API, Hibernate implementation | Manages persistence context and JPA operations |
| `Session` | Hibernate API | Native ORM session, supports additional Hibernate features |
| `Connection` | JDBC DataSource/driver | Physical/logical connection to the database to execute SQL |

In code:

```java
@PersistenceContext
private EntityManager em;

public void inspectHibernateSession() {
    Session session = em.unwrap(Session.class);
    // Use Hibernate-specific API when needed.
}
```

Do not confuse `EntityManager.close()` with `Connection.close()` or `SessionFactory.close()`:

- `EntityManager`/`Session` is unit-of-work scoped.
- `Connection` can be returned to the pool when closed/finished.
- `EntityManagerFactory`/`SessionFactory` lives long-term with the application context.

Do not arbitrarily close an `EntityManager` injected by Spring via a shared proxy; let the framework manage its lifecycle within the appropriate transaction/request.

## 34. Caching Integration Through Hibernate vs Spring Cache Defaults

Spring has the `@Cacheable` abstraction for method caching:

```java
@Cacheable("productView")
public ProductView loadProductView(long id) {
    // ...
}
```

Hibernate also has a second-level cache and query cache for entity/query state.

| Cache Type | What Is Cached | Managed By |
|---|---|---|
| Spring Cache | Method return value by key | Spring Cache abstraction/provider |
| Hibernate L2 | Entity/collection state across sessions | Hibernate and cache provider |
| Hibernate query cache | Cacheable query results | Hibernate and cache provider |
| First-level cache | Managed entities within persistence context | EntityManager/Session |

Do not equate the two mechanisms just because they use the same cache backend. Enabling Spring `@Cacheable` does not enable Hibernate L2 by default, and enabling Hibernate L2 does not make service methods cached by Spring.

When combining multiple layers, design invalidation clearly; otherwise, Spring method cache may return a stale DTO even though Hibernate L2 was invalidated properly.

## 35. @DataJpaTest: Testing Bootstrap with Test Configuration

Spring Boot supports slice tests like `@DataJpaTest` for JPA/repositories:

```java
@DataJpaTest
class ProductRepositoryTest {

    @Autowired
    ProductRepository products;

    @Test
    void findsProductBySku() {
        Product p = products.save(new Product("SKU-1", "Book"));

        Optional<Product> found = products.findBySku("SKU-1");

        assertThat(found).isPresent();
    }
}
```

This is an illustrative test example assuming the project has appropriate JUnit/assertion dependencies. `@DataJpaTest` focuses on JPA components, usually runs inside a transaction that rolls back at the end of the test, and may replace the `DataSource` with an embedded database when appropriate.

If production is PostgreSQL but tests use H2, tests can miss differences in DDL, types, sequences, JSON, locking, and transactions.

### 35.1. Using Testcontainers with the Target Database

Example:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class ProductRepositoryPostgresIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("store_test");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);
    }
}
```

This code is an illustrative skeleton; appropriate Testcontainers, JUnit, and Spring Boot test imports/dependencies are required. In Boot versions supporting service connections, you can use the built-in annotation instead of `DynamicPropertySource`. The core principle is testing repositories and migrations on **the exact database type** to be deployed.

## 36. Practical Startup Checks

When an application fails to initialize JPA, inspect along the dependency chain:

```text
1. Does the Spring Boot application context load?
             |
             v
2. Is the DataSource bean created?
             |
             v
3. Can a JDBC connection be opened?
             |
             v
4. Are migrations/schema present?
             |
             v
5. Can EntityManagerFactory be built?
             |
             v
6. Are entities/associations mapped validly?
             |
             v
7. Is the right TransactionManager selected?
             |
             v
8. Do repository proxies initialize?
             |
             v
9. Do @Transactional service methods work?
```

An error saying "cannot inject ProductRepository" may originate from a failure to build `EntityManagerFactory`, and the EMF build failure may stem from an inability to connect to the database. Read the **root cause** and exception chain of the startup failure before fixing bean injection at higher layers.

### 36.1. Conditions Evaluation Report

Spring Boot has a debug mechanism reporting auto-configuration conditions, typically enabled during development runs:

```text
java -jar app.jar --debug
```

The report shows which auto-configurations matched/unmatched and why. Combine it with startup logs to determine why `DataSource`, Hibernate JPA, or Spring Data repository configuration is not active.

Do not leave broad debug logging running continuously in production unnecessarily; logging adds overhead and may expose sensitive configuration information.

## 37. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Thinking Spring Boot executes ORM SQL itself | Confusion of responsibility layers | Spring configures; Hibernate implements JPA |
| Thinking JPA is an ORM implementation | Unclear which provider is running | Distinguish Jakarta Persistence API and Hibernate provider |
| Mixing `javax.persistence` with `jakarta.persistence` | Entity not recognized or dependency errors | Use the namespace matching the stack |
| Placing entity outside scan area | `Not a managed type` | Fix packages or `@EntityScan` |
| Repository outside scan area | Missing repository bean | Configure `@EnableJpaRepositories` appropriately |
| Creating an extra SessionFactory | Two factories/caches/transaction boundaries | Use the Spring-managed EMF |
| Missing JDBC driver/URL | DataSource/metadata error | Check driver and datasource |
| Forcing a Dialect to hide connection errors | Root cause remains | Fix JDBC connection first |
| Using `ddl-auto=create` in production | Risk of data loss | Migrations + validate |
| Mixing Flyway and Hibernate update | Schema drift | One primary DDL management source |
| Using concrete EntityManager as singleton | Not thread-safe | Use Spring shared proxy/transaction scope |
| Calling `@Transactional` via self-invocation | Interceptor does not run as expected | Call via Spring bean proxy or redesign |
| Catching and swallowing exceptions | Unexpected rollback semantics | Manage propagation/rollback explicitly |
| Calling `save()` assuming commit | Data not yet committed | Define transaction boundary |
| Enabling EAGER on all associations | Huge SQL / N+1 elsewhere | Design fetch plans |
| Enabling OSIV to hide lazy issues | SQL outside service transaction | Use DTO/projections and clear boundaries |
| Confusing Spring Cache with Hibernate L2 | Broken invalidation | Design each cache layer separately |
| Testing on H2 and assuming Postgres is right | SQL/DDL differences | Testcontainers with target DB |
| Two DataSources without selecting EMF/TM | Ambiguous bean or wrong transaction | Explicit qualifiers/config |

## 38. Step-by-Step Application Setup Workflow

**Step 1 — Choose a compatible stack/versions.** Spring Boot, Spring Data, Jakarta Persistence, Hibernate, and the JDBC driver must belong to a compatible dependency set. Prefer Boot's dependency management.

**Step 2 — Add the JPA starter and JDBC driver.** Do not add multiple unnecessary JPA providers.

**Step 3 — Configure DataSource.** Ensure database/connection pool operation and secure credential management.

**Step 4 — Create entities with the right Jakarta namespace.** Place under scanned packages; define identifiers and associations.

**Step 5 — Manage migrations.** Use Flyway/Liquibase or the chosen DDL mechanism; in production, validate mappings instead of auto-altering the schema.

**Step 6 — Create repositories.** Spring Data scans interfaces and uses the right `EntityManagerFactory`.

**Step 7 — Place transactions at the service layer.** Write domain methods and define sensible rollback/propagation rules.

**Step 8 — Design fetch plans.** Do not let views/APIs arbitrarily traverse lazy graphs outside transactions.

**Step 9 — Test against the target DBMS.** Repository integration tests, migrations, concurrency, and schema alignment.

**Step 10 — Observe at runtime.** SQL counts, JDBC pool, transaction duration, database locks, p95 latency, and startup failures.

## 39. How to Reason About a Spring Boot/JPA Application

When reading code:

```java
@SpringBootApplication
class Application {}

@Entity
class Customer { ... }

interface CustomerRepository
    extends JpaRepository<Customer, Long> {}

@Service
class CustomerService {
    @Transactional
    public void register(...) { ... }
}
```

ask these questions:

- **Boot:** Which dependencies/properties activate DataSource, JPA, and repository auto-configuration?
- **Jakarta Persistence:** With which annotations is `Customer` mapped? What are its ID, associations, and lifecycle contract?
- **Hibernate:** How is `EntityManagerFactory` built by the provider? When is SQL generated? How do mapping/dirty checking/versioning work?
- **Spring Data:** Which `EntityManager` does the repository proxy use to execute methods?
- **Spring transaction:** Is `register` called through a proxy? What are the transaction manager and persistence context scope?
- **Database:** Who manages the schema? Are connections, transaction isolation, indexes, and constraints right?

Answering these questions usually helps pinpoint the exact layer when an issue occurs instead of changing annotations or properties blindly.

## 40. Decision Diagram for Initialization Failures

```text
                Application startup failed
                           |
                           v
                Which layer holds the root cause?
                  /        |         \
                 /         |          \
                v          v           v
          DataSource    Entity mapping  Repository
             |             |              |
             v             v              v
         URL, driver,   Entity scan,    Repo scan,
         credentials,   annotation,     EMF reference,
         network        ID/relation     query methods
             |             |              |
             +-------------+--------------+
                           |
                           v
                 Schema/migrations match?
                        /       \
                      NO        YES
                      |          |
                      v          v
               Run migrations   Check tx manager,
               or fix mapping   proxy, lifecycle
                      \          /
                       \        /
                        v      v
                    Re-run startup
                    with DB integration test
```

## 41. Summary

Spring Boot, Jakarta Persistence, and Hibernate collaborate across three clear layers of responsibility:

- **Spring Boot** reads configuration, applies conditional auto-configuration, and creates and manages beans such as `DataSource`, `EntityManagerFactory`, transaction manager, and repository infrastructure.
- **Jakarta Persistence** defines the entity model, persistence context, and `EntityManager`/`EntityManagerFactory` API used by the application.
- **Hibernate** acts as the JPA provider, parsing mappings, creating the Hibernate `SessionFactory`, and managing entity lifecycle, lazy loading, dirty checking, caching, and SQL/JDBC.
- **Spring Data JPA** creates repository proxies on top of `EntityManager`; **Spring transaction** ensures those operations use the appropriate persistence context and transaction.

The conceptually important sequence is: **configuration → DataSource → database initialization/migration → EntityManagerFactory/Hibernate → transaction/repository infrastructure → service methods**. Actual startup follows the `ApplicationContext` dependency graph and may vary by version or custom configuration.

Knowing who creates beans, who manages transactions, who determines SQL, and who manages schema helps resolve common errors such as `Not a managed type`, missing repository beans, Dialect errors caused by failed DB connections, inactive transactions, `LazyInitializationException`, and schema validation failures. In production, combine versioned migrations, clear transaction boundaries, proactive fetch plans, and integration tests on the target DBMS.
