# Bootstrapping Hibernate via Jakarta Persistence with a Persistence Unit

## 1. What Is Jakarta Persistence Bootstrap?

Hibernate ORM can be used through the **Jakarta Persistence API (JPA)**. With this approach, application code does not directly create `StandardServiceRegistry`, `Metadata`, or call `buildSessionFactory()` from Hibernate's native API. Instead, the application declares a **persistence unit** and asks Jakarta Persistence to locate the ORM provider and create an `EntityManagerFactory`.

A persistence unit is a named ORM configuration specifying which entities participate, which provider handles them, how to connect to the database, and transaction management options.

The bootstrap flow in a Java SE application is typically:

```mermaid
flowchart TD
    A["META-INF/persistence.xml"] --> B["Persistence unit: catalogPU"]
    C["Persistence.createEntityManagerFactory('catalogPU')"] --> D["Jakarta Persistence bootstrap"]
    B --> D
    D --> E["HibernatePersistenceProvider"]
    E --> F["EntityManagerFactory"]
    F --> G["EntityManager for task A"]
    F --> H["EntityManager for task B"]
    G --> I["Entities and persistence context A"]
    H --> J["Entities and persistence context B"]
```

Two object levels have different lifecycles:

- `EntityManagerFactory` is created when the application starts or when the persistence unit needs to be active. It has higher initialization cost and is shared by multiple threads.
- `EntityManager` is created from the factory for each unit of work; it manages a persistence context and **is not safe to share concurrently across threads**.

When Hibernate acts as the JPA provider, the corresponding objects also implement Hibernate-specific interfaces: `SessionFactory` extends `EntityManagerFactory` and `Session` extends `EntityManager`. However, this lesson focuses on bootstrapping through **Jakarta Persistence**.

## 2. Role of a Persistence Unit

A persistence unit is neither a database nor a session. It is a **named configuration definition** used by the provider to build an `EntityManagerFactory`.

Example:

```xml
<persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    <!-- Entity list, data source, and properties -->
</persistence-unit>
```

Key elements:

| Element | Role |
|---|---|
| `name="catalogPU"` | Identifies the persistence unit; passed to `Persistence.createEntityManagerFactory("catalogPU")`. |
| `transaction-type="RESOURCE_LOCAL"` | Transactions are managed by the application via `EntityTransaction`. |
| `<provider>` | Specifies the JPA provider; Hibernate uses `org.hibernate.jpa.HibernatePersistenceProvider`. |
| `<class>` | Declares an entity class belonging to the persistence unit. |
| `<exclude-unlisted-classes>` | Controls automatic discovery of unlisted entity classes, depending on the packaging/deployment environment. |
| `<properties>` | Configures JDBC, schema, logging, and other options. |
| `<jta-data-source>` / `<non-jta-data-source>` | References an environment-provided DataSource when using the corresponding configuration model. |

A single `persistence.xml` file can declare multiple persistence units, each with a **distinct name**. At bootstrap, the name passed to the API determines which configuration is selected.

### Required File Location

Providers locate the descriptor on the classpath at:

```text
META-INF/persistence.xml
```

In a standard Maven or Gradle project, the source location is:

```text
src/main/resources/META-INF/persistence.xml
```

During the build, `src/main/resources` is placed on the classpath; for example, with Maven, the descriptor appears at `target/classes/META-INF/persistence.xml`. Putting the file in `src/main/java` or a `config` directory not packaged onto the classpath usually prevents bootstrap from finding the persistence unit.

## 3. Self-Contained Example: Java SE, Maven, Hibernate, and H2

Let us build a Java SE application that persists a product into an in-memory H2 database. The goal is to trace **the full path from persistence unit to EntityManager** without installing a separate database server.

Project layout:

```text
jpa-bootstrap-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/catalog/
        │       ├── Product.java
        │       └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

This example uses Java 17, Hibernate ORM 6.6.0.Final (an illustrative version compatible with Jakarta Persistence 3.1), and H2 2.3.232. Other versions can be chosen, provided compatibility is maintained among Hibernate, Jakarta Persistence, the JDBC driver, and the JDK. You do not need to add another JPA provider when Hibernate is already selected.

### 3.1. Declaring Dependencies in `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>jpa-bootstrap-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Hibernate implements the Jakarta Persistence API. -->
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.0.Final</version>
        </dependency>

        <!-- Embedded database for the example. -->
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The `hibernate-core` library provides Hibernate's JPA provider and required dependencies, including the matching Jakarta Persistence API. `h2` is the JDBC driver and database for the demo. In projects with a BOM or dependency management, let that system determine compatible versions.

### 3.2. Defining the Entity

Create `src/main/java/com/example/catalog/Product.java`:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    // No-arg constructor for the provider to instantiate entities.
    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Note that the annotation namespace is **`jakarta.persistence`**. Projects using Hibernate 6.x with Jakarta Persistence should not mix `javax.persistence` annotations from older JPA generations.

In the example, `@Entity` marks a class managed by Hibernate; `@Id` defines the primary key; `@GeneratedValue` uses the database's identity generation capability.

### 3.3. Declaring `persistence.xml`

Create `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>com.example.catalog.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:catalogdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <!-- For example only: create then drop schema. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql"
                      value="true"/>
            <property name="hibernate.format_sql"
                      value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Configuration explanation:

- `xmlns`, `version="3.1"`, and `xsi:schemaLocation` specify the Jakarta Persistence XML format; this must align with the API/schema version in use. This is the **Jakarta** namespace, not the legacy `javax.persistence` JPA namespace.
- `catalogPU` is the unique persistence unit name in the example. This string must match the name passed to the bootstrap API.
- `RESOURCE_LOCAL` specifies transaction management via `EntityManager.getTransaction()`.
- `<provider>` explicitly selects Hibernate. If omitted, provider discovery searches available providers; when multiple providers are present, explicit declaration prevents unintended selection.
- `<class>com.example.catalog.Product</class>` registers the entity by its fully qualified Java class name.
- `<exclude-unlisted-classes>true</exclude-unlisted-classes>` makes the demo configuration explicit: entity classes to use are listed via `<class>`.
- `jakarta.persistence.jdbc.*` are standard JDBC connection properties for direct-JDBC bootstrap scenarios.
- `hibernate.hbm2ddl.auto=create-drop` is a **Hibernate-specific property** requesting schema creation when the factory starts and schema destruction when it closes; only appropriate for examples or temporary test data.
- `hibernate.show_sql` and `hibernate.format_sql` display and format SQL statements. These are not part of the JPA standard.

The URL `jdbc:h2:mem:catalogdb;DB_CLOSE_DELAY=-1` uses in-memory H2 for the demo; data exists only for the lifetime of the running application and is not persisted durably like PostgreSQL or MySQL. In production systems, configurations typically use a `DataSource` or connection pool and keep connection details external to source code.

### 3.4. Bootstrapping and Operating on Data with JPA

Create `src/main/java/com/example/catalog/Main.java`:

```java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("catalogPU");

        try {
            Long productId = insertProduct(emf, "Mechanical keyboard");
            printProduct(emf, productId);
        } finally {
            emf.close();
        }
    }

    private static Long insertProduct(
            EntityManagerFactory emf, String name) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Product product = new Product(name);
                em.persist(product);

                // Synchronize pending changes with the database.
                em.flush();
                Long id = product.getId();

                tx.commit();
                return id;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void printProduct(
            EntityManagerFactory emf, Long id) {

        EntityManager em = emf.createEntityManager();

        try {
            Product product = em.find(Product.class, id);
            if (product == null) {
                System.out.println("Product not found: " + id);
            } else {
                System.out.printf(
                        "Product[id=%d, name=%s]%n",
                        product.getId(),
                        product.getName()
                );
            }
        } finally {
            em.close();
        }
    }
}
```

Run from the project root directory with Maven:

```bash
mvn compile exec:java -Dexec.mainClass=com.example.catalog.Main
```

When startup succeeds, Hibernate reads metadata, builds the factory, handles schema according to configuration, and emits SQL corresponding to `persist`/`find`. The output includes a line equivalent to:

```text
Product[id=1, name=Mechanical keyboard]
```

ID values and SQL log lines may differ depending on the provider, database, and configuration. This example only illustrates a Java SE program with `RESOURCE_LOCAL` transactions.

## 4. What Happens When Calling `Persistence.createEntityManagerFactory(...)`?

The call:

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("catalogPU");
```

can be understood through the following conceptual steps:

1. The Jakarta Persistence API takes the name `catalogPU` and searches for persistence unit definitions across `META-INF/persistence.xml` descriptors available on the classpath/module path.
2. The bootstrap mechanism identifies the appropriate JPA provider. In this example, `<provider>` specifies `org.hibernate.jpa.HibernatePersistenceProvider`.
3. Hibernate reads the configuration and entity list, parses mappings for `Product`, and builds metadata along with the required ORM services.
4. The provider initializes `EntityManagerFactory` and returns it to the application.
5. The application calls `emf.createEntityManager()` whenever it needs to work with an isolated persistence context.
6. When the persistence unit is no longer needed, the application calls `emf.close()` to release factory resources.

```mermaid
sequenceDiagram
    participant App as Main
    participant API as Jakarta Persistence
    participant Provider as Hibernate provider
    participant Factory as EntityManagerFactory
    participant EM as EntityManager
    participant DB as H2

    App->>API: createEntityManagerFactory("catalogPU")
    API->>Provider: Initialize persistence unit
    Provider-->>API: Configured factory
    API-->>App: emf
    App->>Factory: createEntityManager()
    Factory-->>App: em
    App->>EM: getTransaction().begin()
    App->>EM: persist(product)
    App->>EM: flush() / commit()
    EM->>DB: INSERT / required SQL
    App->>EM: close()
    App->>Factory: close()
```

**Do not equate a factory with a JDBC connection.** Hibernate can use a connection provider or connection pool to acquire and release JDBC connections according to an appropriate strategy. Creating a factory, creating an entity manager, opening a transaction, and executing SQL are distinct actions; do not assume each action always opens a new physical connection.

### 4.1. Why Must Both `EntityManager` and `EntityManagerFactory` Be Closed?

The factory is normally shared application-wide and supports concurrent access. `EntityManager` is typically short-lived, managing entities and change state within a single persistence context.

In the demo:

- `emf` is created once in `main` and closed after all work completes.
- `insertProduct` and `printProduct` create **two separate entity managers** from the same factory.
- Each entity manager is closed in `finally` after use.
- The write transaction calls `commit` on success or `rollback` on error.

`EntityManager` should not be treated as a singleton shared across multiple requests. Conversely, do not create a new `EntityManagerFactory` for each insert or query because factory initialization is relatively expensive.

### 4.2. `flush()` and `commit()`

`em.persist(product)` transitions a new entity into the managed state; Hibernate decides when to execute SQL. Using `GenerationType.IDENTITY` may cause the insert to execute early to obtain the primary key.

`em.flush()` requests synchronization of pending persistence-context changes to the database, but **does not replace `commit()`**. A transaction can still `rollback()` after SQL has been sent. Only `commit()` completes the transaction successfully.

In the example, `flush()` is called to demonstrate this distinction and read the generated ID. In many everyday cases, developers do not need to call `flush()` manually before `commit()`.

## 5. Overriding Properties at Bootstrap Time

Jakarta Persistence provides an overload accepting a `Map` of configuration properties:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;

Map<String, Object> overrides = new HashMap<>();

String dbUrl = System.getenv("APP_DB_URL");
if (dbUrl != null && !dbUrl.isBlank()) {
    overrides.put("jakarta.persistence.jdbc.url", dbUrl);
}

String dbUser = System.getenv("APP_DB_USER");
if (dbUser != null) {
    overrides.put("jakarta.persistence.jdbc.user", dbUser);
}

String dbPassword = System.getenv("APP_DB_PASSWORD");
if (dbPassword != null) {
    overrides.put("jakarta.persistence.jdbc.password", dbPassword);
}

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("catalogPU", overrides);

try {
    // Perform work with emf...
} finally {
    emf.close();
}
```

Thus, `persistence.xml` provides baseline configuration while the application can supply specific properties at initialization time. This approach is useful when changing environments, connection URLs, or credentials without editing the descriptor.

Note the distinction:

- `jakarta.persistence.jdbc.*` are Jakarta Persistence standard property names.
- `hibernate.*` are extension property names provided by Hibernate, such as `hibernate.show_sql` and `hibernate.hbm2ddl.auto`.
- Provider-specific properties may not be supported by other providers or may have different semantics.

In real deployments, avoid committing passwords into `persistence.xml`, Java source, or Git; manage them via environment configuration or a secret manager. In applications with a framework/container, a centrally configured `DataSource` is usually more suitable than passing JDBC details on every bootstrap call.

## 6. Multiple Persistence Units in One Application

A descriptor can contain multiple units with distinct names:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">

    <persistence-unit name="catalogPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>com.example.catalog.Product</class>
        <!-- Connection properties for catalog... -->
    </persistence-unit>

    <persistence-unit name="auditPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>com.example.audit.AuditEvent</class>
        <!-- Connection properties for audit... -->
    </persistence-unit>
</persistence>
```

This is an **illustrative structural snippet**, not a complete runnable descriptor: each unit still needs valid connection/`DataSource` configuration.

The application selects a unit by name:

```java
EntityManagerFactory catalogFactory =
        Persistence.createEntityManagerFactory("catalogPU");

EntityManagerFactory auditFactory =
        Persistence.createEntityManagerFactory("auditPU");

try {
    // Each factory creates EntityManagers for its respective unit.
} finally {
    auditFactory.close();
    catalogFactory.close();
}
```

These are **two explicitly created independent factories**, each with its own metadata/persistence contexts and configuration. Having two persistence units does not mean their transactions automatically coordinate with each other; if distributed transactions across multiple resources are needed, appropriate transaction management must be designed, typically in an environment with JTA.

In an application using a single database and a single set of entities, one persistence unit is sufficient for most needs.

## 7. Distinguishing `RESOURCE_LOCAL` and `JTA`

The `transaction-type` attribute determines how transactions integrate with a transaction manager and changes how business code is written.

| Characteristic | `RESOURCE_LOCAL` | `JTA` |
|---|---|---|
| Where commonly seen | Standalone Java SE, console tools, application-managed transactions | Jakarta EE, environments integrating a JTA transaction manager |
| Transaction mechanism | `em.getTransaction().begin()`, `commit()`, `rollback()` | Transactions managed by container/framework or JTA manager |
| Obtaining database resource | Usually JDBC properties or non-JTA datasource | Usually `<jta-data-source>` provided by the environment |
| Calling `em.getTransaction()` | Appropriate for resource-local entity managers | Not used to manage JTA transactions; may throw `IllegalStateException` |
| Allocating/closing entity manager | Java SE examples call `createEntityManager()` and close manually | Can inject `@PersistenceContext` for container-managed context |

Example descriptor of a persistence unit running in a JTA environment:

```xml
<persistence-unit name="enterprisePU" transaction-type="JTA">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    <jta-data-source>java:comp/env/jdbc/CatalogDS</jta-data-source>
    <class>com.example.catalog.Product</class>
</persistence-unit>
```

`java:comp/env/jdbc/CatalogDS` is an illustrative JNDI name: the application must actually have a DataSource configured under that name in the container. Simply copying the snippet above into a Java SE application without a JTA container will not make JTA work automatically.

In Jakarta EE, a container-managed persistence context can be used:

```java
package com.example.catalog;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class CatalogService {

    @PersistenceContext(unitName = "enterprisePU")
    private EntityManager em;

    @Transactional
    public void createProduct(String name) {
        em.persist(new Product(name));
        // Container / transaction interceptor manages the transaction.
    }
}
```

This code requires a container supporting injection and transaction integration. The application **does not call `em.close()`** on a container-managed entity manager injected via `@PersistenceContext`, and does not use `EntityTransaction` as in the `RESOURCE_LOCAL` example.

When using Spring Boot/Spring Data JPA, the framework typically auto-configures `EntityManagerFactory`, `DataSource`, and the transaction manager. In that setup, Spring's `@Transactional` and repositories use the factory/context managed by Spring. Bootstrapping another factory via `Persistence.createEntityManagerFactory(...)` should only be done when a truly independent configuration is required.

## 8. What Other Configurations Can `persistence.xml` Contain?

Besides the core elements, a persistence unit can also include:

- `<mapping-file>`: specifies XML mappings (such as `META-INF/orm.xml`), commonly used when defining or adjusting mappings outside annotations.
- `<jar-file>`: adds archives containing persistent classes to the unit according to Jakarta Persistence packaging rules.
- `<shared-cache-mode>`: controls shared cache usage under JPA; check cache provider settings when enabling caching in practice.
- `<validation-mode>`: controls Bean Validation integration (`AUTO`, `CALLBACK`, or `NONE`).
- `<non-jta-data-source>`: references a non-JTA DataSource in supported environments.

These extra declarations should only be added when clearly needed. A simple Java SE demo can start with `<class>` and a few basic JDBC properties as shown in Section 3.

### 8.1. Standard JPA Schema Generation and Hibernate Options

Besides `hibernate.hbm2ddl.auto`, Jakarta Persistence defines its own schema-generation options, for example:

```xml
<property
    name="jakarta.persistence.schema-generation.database.action"
    value="drop-and-create"/>
```

This is an **alternative** to Hibernate's schema-creation configuration in demos; do not simultaneously specify multiple schema-generation mechanisms with conflicting directives. Automatic schema generation helps with learning ORM, but in production database structural changes should be managed via controlled migrations such as Flyway or Liquibase. With Hibernate, you can select an appropriate schema validation mode instead of having it automatically create/drop tables.

### 8.2. Is Declaring a Hibernate Dialect Required?

With modern Hibernate and a compatible JDBC driver, the ORM usually infers the dialect from the database's JDBC metadata when a connection is available. In the H2 example, `hibernate.dialect` does not need to be added. If the environment requires it or auto-detection fails, any explicit dialect configuration must match the database and Hibernate version in use.

## 9. Common Bootstrap Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `No Persistence provider for EntityManager named catalogPU` | Unit not found, name mismatch, missing provider, or descriptor not packaged | Check `META-INF/persistence.xml` on classpath, exact `name`, Hibernate JPA provider dependency |
| `PersistenceException` when creating factory | Malformed XML, invalid entity mapping, or Hibernate cannot initialize a service | Inspect root cause (`caused by`), cross-check XML/entity config and provider logs |
| `@Entity` not recognized | Mixing `javax.persistence` and `jakarta.persistence`, unlisted entity, or scan misses class | Check imports, `<class>`, `<exclude-unlisted-classes>`, and packaged class location |
| `ClassNotFoundException: org.h2.Driver` or similar driver error | Missing JDBC driver on runtime classpath or wrong driver class | Add driver dependency and verify exact driver class name for the database |
| `Connection refused` / invalid credentials | Wrong URL, port, username, password, or database server; network blocking connection | Test connectivity independently from the runtime environment; do not assume it is a JPA bug |
| `TransactionRequiredException` or inactive transaction | Writing data without a required transaction | For `RESOURCE_LOCAL`, wrap `persist`/`remove` and writes in `begin`/`commit`; for JTA, check transaction manager |
| `IllegalStateException` calling `getTransaction()` in JTA | Using resource-local transaction API in a JTA environment | Delegate transactions to the JTA manager/container or switch the unit to resource-local if appropriate |
| Data disappears after application exits | Using in-memory H2 and `hibernate.hbm2ddl.auto=create-drop` | Use a persistent database with a proper migration strategy when data must be retained |
| Entity table not auto-created | Schema generation not enabled or entity not included in unit | Check entity list, schema strategy setting, and database permissions |
| Multiple factories or resource errors | Calling `createEntityManagerFactory` per request, or failing to close application-created factory/session | Create factory once for app lifecycle, close entity manager after each unit of work |

When encountering bootstrap errors, always start from the **root cause in the stack trace**. Hibernate may wrap configuration, JDBC, or mapping errors inside `PersistenceException`; the outermost exception line is rarely the real cause.

## 10. Implementation Principles

1. **Place the descriptor in the right location:** `src/main/resources/META-INF/persistence.xml` so the build tool packages it onto the classpath.
2. **Keep the Jakarta ecosystem consistent:** use `jakarta.persistence.*` with Hibernate 6.x and the matching Jakarta Persistence version; avoid mixing legacy dependencies.
3. **Use an explicit persistence unit name:** `catalogPU` in XML must exactly match the argument to `createEntityManagerFactory`.
4. **Choose transaction type based on environment:** simple Java SE uses `RESOURCE_LOCAL`; Jakarta EE with a transaction manager typically uses `JTA`.
5. **Scope factory to application lifecycle:** safely share `EntityManagerFactory`, create/close `EntityManager` per unit of work, and do not share entity managers across threads.
6. **Distinguish standard vs. Hibernate-specific properties:** `jakarta.persistence.*` properties aim for portability; `hibernate.*` are provider extensions.
7. **Keep real passwords and schema-destroying options out of production config:** externalize credentials via environment/secrets and manage schemas via migrations.

## 11. Extended Practice Exercises

After running the example, try the following modifications yourself:

**Exercise A — Rename the unit.** Change `catalogPU` to `inventoryPU` in both `persistence.xml` and `Persistence.createEntityManagerFactory(...)`. Then change only one side to observe why the provider cannot locate the unit.

**Exercise B — Add an entity.** Create a `Category` class with `@Entity` and a primary key, add `<class>com.example.catalog.Category</class>` to the XML, and persist a record. Because the demo sets `<exclude-unlisted-classes>true</exclude-unlisted-classes>`, registering the new class with `<class>` clarifies the persistence unit's entity set.

**Exercise C — Separate persistence contexts.** Create two `EntityManager` instances from one factory, find the same product, and check object identity across the two persistence contexts. They represent data from the same database row, but are not necessarily the same Java object.

**Exercise D — Replace H2 with PostgreSQL.** Add the PostgreSQL JDBC driver and adjust `jakarta.persistence.jdbc.driver`, `url`, `user`, and `password`. Use a dedicated test database and remove `create-drop` to avoid unintentionally destroying data.

**Exercise E — Override at runtime.** Move the JDBC URL to an environment variable and pass it via the `createEntityManagerFactory(name, properties)` overload.

## 12. Mechanism Summary

```text
src/main/resources/META-INF/persistence.xml
    └─ persistence-unit name="catalogPU"
         ├─ HibernatePersistenceProvider
         ├─ Product entity
         ├─ JDBC/H2 properties
         └─ transaction-type="RESOURCE_LOCAL"
                    │
                    ▼
Persistence.createEntityManagerFactory("catalogPU")
                    │
                    ▼
             EntityManagerFactory
                    │
                    ├─ createEntityManager() ──> EntityManager #1
                    │                            ├─ transaction
                    │                            ├─ persistence context
                    │                            └─ close()
                    │
                    └─ createEntityManager() ──> EntityManager #2
                                                 ├─ separate persistence context
                                                 └─ close()
                    │
                    ▼
             emf.close() on application shutdown
```

**Core takeaway:** a persistence unit is a named configuration; `Persistence.createEntityManagerFactory(...)` is the standard API that uses that name to bootstrap the JPA provider; Hibernate provides the factory implementation; and the application uses entity managers created from the factory to work with entities and transactions.

### References

- [Jakarta Persistence Specification 3.1](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence — EntityManagerFactory API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanagerfactory)
- [Jakarta Persistence — Persistence API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistence)
- [Hibernate ORM User Guide — Jakarta Persistence bootstrap](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html)
