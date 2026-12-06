# Native Bootstrap with Service Registry, Metadata, and SessionFactory

## 1. How Is Hibernate ORM Bootstrapped?

When using Spring Boot or Jakarta Persistence, most of Hibernate's initialization work is handled by the framework. However, Hibernate ORM also allows an application to **bootstrap itself using the native bootstrap API**: declare configuration, build a service registry, supply entity mapping sources, build metadata, and create a `SessionFactory`. This approach makes clear what information Hibernate needs before executing queries, and is useful in standalone Java applications, CLI tools, batch jobs, or systems that manage the persistence lifecycle themselves.

The core bootstrap flow is:

```mermaid
flowchart TD
    A["Configuration: JDBC, dialect, Hibernate options"] --> B["StandardServiceRegistryBuilder"]
    B --> C["StandardServiceRegistry"]
    C --> D["MetadataSources + entity mapping sources"]
    D --> E["MetadataBuilder (optional)"]
    E --> F["Metadata"]
    F --> G["SessionFactoryBuilder (optional)"]
    G --> H["SessionFactory"]
    H --> I["Session + Transaction"]
    I --> J[("Relational database")]
```

Where:

- **`StandardServiceRegistry`** provides the infrastructure services Hibernate needs to operate, such as connection management, JDBC handling, and configured strategies.
- **`MetadataSources`** collects the sources describing the data model: annotated entities, XML mappings when supported, etc.
- **`Metadata`** is the mapping model interpreted and built by Hibernate from those sources.
- **`SessionFactory`** is the long-lived component used to create `Session` instances, coordinate persistence, execute queries, and perform data operations.
- **`Session`** represents a unit of work with a persistence context; typically bound to a transaction when writing data.

Do not confuse the **bootstrap phase** (which usually happens only at application startup) with the **working phase** (opening sessions and transactions repeatedly to handle requests). Building the registry, metadata, and factory should not be repeated for every request.

## 2. Role and Lifecycle of Each Object

| Object | Responsibility | When Created | Usage and Lifecycle |
|---|---|---|---|
| `StandardServiceRegistryBuilder` | Accepts settings and builds the service registry | At bootstrap | Used to configure and then call `build()` |
| `StandardServiceRegistry` | Provides services needed by Hibernate | At bootstrap | Used while building metadata/factory; resources must follow proper lifecycle management |
| `MetadataSources` | Collects mapping sources | At bootstrap | Registers entities and mapping resources |
| `MetadataBuilder` | Fine-tunes how metadata is interpreted | When mapping customization is needed | Used before calling `build()` |
| `Metadata` | Processed mapping model | After collecting mapping sources | Used to build `SessionFactory` |
| `SessionFactoryBuilder` | Customizes factory construction | When factory options are needed | Used before calling `build()` |
| `SessionFactory` | Creates sessions; holds Hibernate config/mappings and runtime internals | Usually once per persistence configuration | Reused across operations, **thread-safe for concurrent sharing** |
| `Session` | Manages persistence context and entity operations | When handling a unit of work | **Not thread-safe**; opened and closed per processing scope |

`SessionFactory` is relatively expensive to create. Closing and rebuilding a factory for each entity save defeats its design purpose; it also incurs unnecessary configuration, connection management, and cache overhead.

## 3. Step 1 — Creating a StandardServiceRegistry

Commonly used classes:

```java
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;
```

Example configuring PostgreSQL directly in code:

```java
StandardServiceRegistry registry = new StandardServiceRegistryBuilder()
    .applySetting(
        "hibernate.connection.driver_class",
        "org.postgresql.Driver"
    )
    .applySetting(
        "hibernate.connection.url",
        "jdbc:postgresql://localhost:5432/library"
    )
    .applySetting("hibernate.connection.username", "library_user")
    .applySetting("hibernate.connection.password", "change-me")
    .applySetting("hibernate.hbm2ddl.auto", "validate")
    .applySetting("hibernate.show_sql", "true")
    .build();
```

Meaning of these settings:

| Setting | Meaning |
|---|---|
| `hibernate.connection.driver_class` | JDBC driver class when using a matching connection mechanism |
| `hibernate.connection.url` | Database JDBC URL |
| `hibernate.connection.username`, `hibernate.connection.password` | Authentication credentials |
| `hibernate.hbm2ddl.auto=validate` | Validates existing schema against mappings when creating the factory; does not create tables |
| `hibernate.show_sql=true` | Prints SQL for learning and debugging; real applications typically configure structured logging |

In modern Hibernate ORM versions, the dialect can often be inferred from JDBC/database metadata. When explicit specification is needed, you can configure `hibernate.dialect` with a corresponding dialect class supported by the version in use.

**Practical note:** Do not store real passwords in source code. Read them from environment variables, a secret manager, or deployment configuration. When an application is managed by Spring/Jakarta EE, connection details usually come from a centrally managed `DataSource` rather than creating raw JDBC connection settings as in this example.

### What Does the Registry Hold?

The registry manages many internal services and strategies, such as `ConnectionProvider`, JDBC-related services, and strategy selection mechanisms. The builder supplies configuration; the registry is the built object used by Hibernate. A misconfiguration (such as an incompatible JDBC URL, driver, or database) can cause failures when building the registry or later during metadata/`SessionFactory` creation, depending on when the service is initialized and requires a connection.

### Configuring via hibernate.cfg.xml

In addition to `applySetting(...)`, you can place properties in `hibernate.cfg.xml` on the classpath and load them via:

```java
StandardServiceRegistry registry =
    new StandardServiceRegistryBuilder()
        .configure() // Reads the default hibernate.cfg.xml.
        .build();
```

Or pass a custom resource name to `configure("my-hibernate.cfg.xml")`. After loading the configuration, you can still call `applySetting(...)` to apply specific settings programmatically. Registering entities via `MetadataSources` in the next step clearly defines the active mapping sources.

## 4. Step 2 — Gathering Mapping Sources with MetadataSources

Suppose the application manages a `books` table via an entity:

```java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Book() {
        // Constructor required by JPA/Hibernate entity instantiation.
    }

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

Register the entity in `MetadataSources`:

```java
import org.hibernate.boot.MetadataSources;

MetadataSources sources = new MetadataSources(registry);
sources.addAnnotatedClass(Book.class);
```

`@Entity` only marks a class as mappable. In native bootstrap, you must ensure Hibernate **receives that class as a mapping source**. `addAnnotatedClass(Book.class)` accomplishes this. Depending on the project, multiple entities can be registered:

```java
MetadataSources sources = new MetadataSources(registry)
    .addAnnotatedClass(Book.class)
    .addAnnotatedClass(Author.class)
    .addAnnotatedClass(Category.class);
```

The `Author` and `Category` examples only make sense if those entities are actually defined in the project.

`MetadataSources` also provides methods to accept other mapping resources, such as `addResource("mappings/Book.hbm.xml")` for Hibernate XML mappings supported by the version in use. You do not need to mix annotations and XML; what matters is that mapping sources are registered before building metadata.

## 5. Step 3 — Building Metadata

After gathering mapping sources, instruct Hibernate to parse them and build `Metadata`:

```java
import org.hibernate.boot.Metadata;

Metadata metadata = sources.buildMetadata();
```

This is the shorthand when no build-option customization is needed. If you want to customize how mappings are interpreted, you can use `MetadataBuilder`:

```java
import org.hibernate.boot.MetadataBuilder;
import org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl;

MetadataBuilder metadataBuilder = sources.getMetadataBuilder();

metadataBuilder.applyImplicitNamingStrategy(
    ImplicitNamingStrategyJpaCompliantImpl.INSTANCE
);

Metadata metadata = metadataBuilder.build();
```

**Key distinction:** `MetadataSources` is the *input*, whereas `Metadata` is the *processed mapping result*. Hibernate reads entities, columns, primary keys, associations, data types, and related declarations. During bootstrap, Hibernate may also need JDBC metadata or database structure depending on settings, so do not assume every metadata build step is purely in-memory.

### Implicit Naming and Physical Naming

Table/column names can be specified explicitly with `@Table(name = "...")` or `@Column(name = "...")`, or inferred when no explicit name is given.

- **Implicit naming strategy** determines the logical name when a mapping does not declare an explicit name.
- **Physical naming strategy** determines how a logical name is transformed into a physical name in the database, such as a convention converting uppercase/camelCase to snake_case.

Changing a naming strategy after `SessionFactory` is built does not retroactively update existing mappings. These policies must be finalized during bootstrap.

## 6. Step 4 — Creating SessionFactory from Metadata

Create the factory in shorthand form:

```java
import org.hibernate.SessionFactory;

SessionFactory sessionFactory = metadata.buildSessionFactory();
```

Or use the builder to configure additional options provided by the Hibernate API/version:

```java
SessionFactory sessionFactory =
    metadata.getSessionFactoryBuilder().build();
```

Both approaches move from built metadata to a usable `SessionFactory`. From here, Hibernate has all required mappings to open sessions, generate SQL, and interact with the database. If schema validation is enabled (e.g., `hibernate.hbm2ddl.auto=validate`), mismatches between mappings and tables may surface during factory initialization.

Keep `SessionFactory` at the application or persistence-unit level; multiple threads can open sessions from the same factory. **Do not** share a single `Session` instance concurrently across multiple requests/threads.

## 7. Complete Example: Manual Bootstrap and Persisting a Record

The following example illustrates Native Hibernate ORM using PostgreSQL without Spring or `persistence.xml`. Running it requires `org.hibernate.orm:hibernate-core` and the PostgreSQL JDBC driver `org.postgresql:postgresql` in compatible versions; the sample code uses `jakarta.persistence.*` annotations.

### 7.1. Preparing the Schema

Create the `library` database and matching user using PostgreSQL administration tools, then create the table:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);
```

Table creation is a one-time preparation step; Hibernate is configured with `validate`, so it checks mappings without creating tables automatically in this example.

### 7.2. The Book Entity

Use the `com.example.persistence.Book` class from Section 4.

### 7.3. Main Application

```java
package com.example.persistence;

import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;
import org.hibernate.boot.Metadata;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public class NativeHibernateApp {

    public static void main(String[] args) {
        // 1. Create the service registry from configuration.
        StandardServiceRegistry registry =
            new StandardServiceRegistryBuilder()
                .applySetting(
                    "hibernate.connection.driver_class",
                    "org.postgresql.Driver"
                )
                .applySetting(
                    "hibernate.connection.url",
                    "jdbc:postgresql://localhost:5432/library"
                )
                .applySetting(
                    "hibernate.connection.username",
                    "library_user"
                )
                .applySetting(
                    "hibernate.connection.password",
                    "change-me"
                )
                .applySetting("hibernate.hbm2ddl.auto", "validate")
                .applySetting("hibernate.show_sql", "true")
                .build();

        // 2-4. Build mapping metadata and SessionFactory.
        // Close the factory once work finishes.
        try {
            MetadataSources sources = new MetadataSources(registry);
            sources.addAnnotatedClass(Book.class);

            Metadata metadata = sources.buildMetadata();

            try (SessionFactory sessionFactory =
                     metadata.buildSessionFactory()) {
                saveBook(sessionFactory);
            }
        } finally {
            // Clean up the registry explicitly created by the program.
            StandardServiceRegistryBuilder.destroy(registry);
        }
    }

    private static void saveBook(SessionFactory factory) {
        // A Session is opened for a single unit of work.
        try (Session session = factory.openSession()) {
            Transaction transaction = session.beginTransaction();

            try {
                Book book = new Book("Hibernate native bootstrap");
                session.persist(book);

                transaction.commit();
                System.out.println("Saved book id: " + book.getId());
            } catch (RuntimeException ex) {
                if (transaction.isActive()) {
                    transaction.rollback();
                }
                throw ex;
            }
        }
    }
}
```

The example is kept minimal to highlight the bootstrap mechanism. The string `change-me` is strictly an illustrative value; when running, supply valid credentials and protect connection secrets.

### 7.4. Runtime Execution Sequence

1. `StandardServiceRegistryBuilder` loads connection settings and creates `registry`.
2. `MetadataSources` receives `Book.class`; Hibernate reads `@Entity`, `@Table`, `@Id`, `@GeneratedValue`, and `@Column`.
3. `buildMetadata()` constructs the mapping model.
4. `buildSessionFactory()` initializes the factory; the validation step checks required tables/columns in the database.
5. `openSession()` opens a session. `beginTransaction()` starts the transaction scope.
6. `persist(book)` transitions the new entity to the managed state and schedules it for persistence. With the IDENTITY strategy, Hibernate may need to execute INSERT early to obtain the database-generated key; do not assume every INSERT runs only at `commit()`.
7. `commit()` completes the transaction; `Session` is closed, and factory/registry resources are cleaned up when the application exits.

## 8. One SessionFactory, Many Sessions

After bootstrap, the typical usage pattern is:

```java
// The same factory is reused.
try (Session readSession = sessionFactory.openSession()) {
    Book first = readSession.find(Book.class, 1L);
    // Process result...
}

try (Session writeSession = sessionFactory.openSession()) {
    Transaction tx = writeSession.beginTransaction();
    try {
        // Write operations inside a transaction.
        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    }
}
```

`sessionFactory` in the snippet above is the instance initialized earlier and passed in by the application management layer; it is not recreated per operation. While an entity is managed within a session, Hibernate tracks changes to process at flush/commit via dirty checking.

Resource-closing rules:

- **Session:** close after completing a unit of work; do not store a session to reuse across multiple requests or concurrently across threads.
- **Transaction:** commit on success, roll back on failure if the transaction is still active; actual orchestration may be handled by a framework.
- **SessionFactory:** close when the application shuts down or when the persistence unit is no longer used. Do not close it inside a normal request handler.
- **Registry:** if built and managed by the application, ensure cleanup—especially when bootstrap fails; do not destroy it while the factory is still active.

Some integration layers also manage the service registry lifecycle alongside `SessionFactory`. When writing bootstrap manually as in the example, registry cleanup in `finally` happens only after the factory has closed.

## 9. What Is BootstrapServiceRegistry? Is It Mandatory?

Besides `StandardServiceRegistry`, Hibernate also provides **`BootstrapServiceRegistry`**. This is an early service registry layer in initialization that serves bootstrap-level services such as class loading, strategy selection, and extension/integration mechanisms.

Example of building a two-tier registry:

```java
import org.hibernate.boot.registry.BootstrapServiceRegistry;
import org.hibernate.boot.registry.BootstrapServiceRegistryBuilder;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

BootstrapServiceRegistry bootstrapRegistry =
    new BootstrapServiceRegistryBuilder().build();

StandardServiceRegistry registry =
    new StandardServiceRegistryBuilder(bootstrapRegistry)
        .applySetting("hibernate.connection.url",
                      "jdbc:postgresql://localhost:5432/library")
        .applySetting("hibernate.connection.username", "library_user")
        .applySetting("hibernate.connection.password", "change-me")
        .build();

// From here, proceed as before:
// new MetadataSources(registry).addAnnotatedClass(Book.class)
//     .buildMetadata().buildSessionFactory();
// And remember to close the factory and clean up registries per app lifecycle.
```

In typical applications, `new StandardServiceRegistryBuilder()` already provides a convenient bootstrap path; there is no need to construct `BootstrapServiceRegistry` manually unless you have special bootstrap-layer integration requirements. Two tiers exist because **services supporting the initialization process** and **services used by the ORM runtime** have distinct scopes of responsibility.

## 10. Native Bootstrap vs. Jakarta Persistence Bootstrap

Hibernate ORM provides both a native API and an implementation of **Jakarta Persistence (JPA)**. The two initialization approaches have different entry points:

| Aspect | Native Hibernate Bootstrap | Jakarta Persistence Bootstrap |
|---|---|---|
| Entry point | `StandardServiceRegistryBuilder`, `MetadataSources` | `Persistence.createEntityManagerFactory(...)` or container/framework |
| Common factory object | `SessionFactory` | `EntityManagerFactory` |
| Unit of work | `Session` | `EntityManager` |
| Persistence description | Hibernate settings and registered mapping sources | `persistence.xml` or framework-managed configuration |
| When to choose | Application needs direct control over Hibernate bootstrap | Application prefers standard JPA APIs or framework management |

Comparison JPA bootstrap example:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("library-unit");

try {
    // emf.createEntityManager(), transactions, and JPA queries...
} finally {
    emf.close();
}
```

The JPA example assumes a persistence unit named `library-unit` is declared and properly configured. Because Hibernate's `SessionFactory` also integrates with JPA abstractions, concepts such as entity mapping, persistence context, and transactions overlap; the difference here is mainly **who initializes, via which API, and who owns the resource lifecycle**.

If Spring Boot or a Jakarta EE container has already created a factory, you should normally use the factory managed by that system rather than manually creating an extra `SessionFactory` for the same datasource without a clear reason.

## 11. Common Mistakes When Bootstrapping Manually

### Forgetting to Register Entities in MetadataSources

Putting `@Entity` on a class is not enough if the class is not passed into the mapping sources used by Hibernate. Queries may report that the entity does not belong to the persistence model or is unmapped. Check `addAnnotatedClass(...)`, mapping resources, and how Hibernate loads metadata.

### Syntactically Valid JDBC Config That Fails to Connect

Wrong URLs, usernames/passwords, missing JDBC drivers, stopped databases, or missing permissions can all cause bootstrap to fail. Errors may surface when Hibernate tries to read JDBC metadata or validate the schema, not necessarily on the `applySetting(...)` call itself.

### Mappings Not Matching the Actual Schema

For example, mappings point to `books` while the database only has `book`, or column data types/primary keys do not match. With `hibernate.hbm2ddl.auto=validate`, Hibernate can catch part of these mismatches during factory creation. Manage schemas with migrations and test against real database environments.

### Unintentionally Using Schema-Modifying Modes

Values such as `create`, `create-drop`, or `update` control schema management behavior and can heavily alter database structures. The appropriate mode depends on the environment. For important data, manage schemas via migration tools such as Flyway/Liquibase and use `validate` or a policy-appropriate setting.

### Creating a SessionFactory Inside Every Request

Wrong lifecycle scope inflates overhead and makes connection and resource management hard to control. Initialize the factory when the application starts and close it when the application stops.

### Sharing a Single Session Across Threads

`Session` holds persistence context state and is not designed for concurrent sharing. Each unit of work needs an appropriate session/transaction scope.

### Forgetting Cleanup When Bootstrap Fails

If building the registry succeeds but metadata/factory construction throws an exception, resources managed by the registry still need cleanup. Wrap the bootstrap block in `try/finally` as shown in the example to clean up even on failure paths.

## 12. Practical Rules to Remember

1. **Configure first:** build `StandardServiceRegistry` from connection settings and Hibernate options.
2. **Load mappings next:** use `MetadataSources` to register entities; use `MetadataBuilder` if you need to adjust naming interpretation, mappings, or metadata options.
3. **Create one long-lived factory:** call `Metadata.buildSessionFactory()` or use `SessionFactoryBuilder`.
4. **Open short-lived sessions:** each group of operations gets an appropriate session and transaction; commit or roll back, then close the session.
5. **Clean up resources at the right time:** close the factory on shutdown and clean up any self-managed registry, including on bootstrap failure paths.

Mastering the sequence **`StandardServiceRegistry` → `MetadataSources` → `Metadata` → `SessionFactory` → `Session`** enables you to read Hibernate's initialization architecture even when a framework hides most of these steps.

### References

- [Hibernate ORM — Project Home](https://hibernate.org/orm/)
- [Hibernate ORM — Documentation](https://docs.jboss.org/hibernate/orm/)
- [Hibernate ORM — Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/)
- [Jakarta Persistence](https://jakarta.ee/specifications/persistence/)
