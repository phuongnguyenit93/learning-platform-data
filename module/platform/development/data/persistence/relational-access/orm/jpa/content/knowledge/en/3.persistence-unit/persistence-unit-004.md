# Initializing EntityManagerFactory in Java SE

When building a standalone Java application using a `main()` method, you can use **Jakarta Persistence (JPA)** without an application server or Spring. The most important starting point is declaring a **persistence unit** and using `Persistence.createEntityManagerFactory(...)` to create an **`EntityManagerFactory`**. From this factory, the application creates `EntityManager` instances to read, write, and manage entities in each unit of work.

This lesson focuses on **how to initialize `EntityManagerFactory` in a Java SE environment**: preparing libraries, describing the persistence unit, bootstrapping, running a real transaction, managing resource lifecycles, and handling common configuration errors.

## 1. Concepts to Distinguish

| Component | Role |
|---|---|
| **Persistence unit (PU)** | A named JPA configuration defining the provider, managed entities, data source, transaction type, and operational properties. |
| **`persistence.xml`** | The standard configuration file to declare one or more persistence units. |
| **Persistence provider** | Software implementing the JPA specification, such as Hibernate ORM or EclipseLink. |
| **`Persistence`** | Standard bootstrap class in `jakarta.persistence`, providing `createEntityManagerFactory(...)`. |
| **`EntityManagerFactory` (EMF)** | Application-level object holding configuration and supplying `EntityManager` instances; relatively expensive to initialize, designed to be shared across threads. |
| **`EntityManager` (EM)** | Object interacting with the persistence context: `persist`, `find`, `merge`, `remove`, queries...; **not safe to share across threads**. |
| **`EntityTransaction`** | Interface for controlling transactions directly when using a `RESOURCE_LOCAL` persistence unit. |

In Java SE, there is no container automatically injecting `@PersistenceContext` or managing when `EntityManager` closes. The application must actively create, use, and close the corresponding objects.

A typical flow:

```mermaid
flowchart TD
    A["Java SE application / main()"] --> B["Read META-INF/persistence.xml"]
    B --> C["Persistence.createEntityManagerFactory('booksPU')"]
    C --> D["Provider initializes EntityManagerFactory"]
    D --> E["emf.createEntityManager()"]
    E --> F["em.getTransaction().begin()"]
    F --> G["persist / find / JPQL"]
    G --> H{"Succeeded?"}
    H -->|Yes| I["commit()"]
    H -->|Error| J["rollback()"]
    I --> K["em.close()"]
    J --> K
    D --> L["emf.close() when application ends"]
```

**Important distinction:** `EntityManagerFactory` and `EntityManager` are not the same object. Typically, create **one EMF per persistence unit** at application startup, while creating and closing **many EMs** per task or transaction.

## 2. Preparing a Complete Java SE Example

We will build a small book management application using:

- Java 17 or higher;
- Jakarta Persistence API 3.1;
- Hibernate ORM 6.x as the JPA provider;
- H2 to illustrate an in-memory relational database;
- Maven to manage dependencies and run the program.

The Maven versions below are a **consistent example of the same API generation**, not a claim that they are the latest versions. In a real project, choose provider versions compatible with your Jakarta Persistence API and Java version.

Project structure:

```text
jpa-java-se-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       ├── Book.java
        │       └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

### 2.1. Declaring Dependencies in `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>jpa-java-se-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>

        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>

        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why are both the API and the provider needed?** `jakarta.persistence-api` contains interfaces, annotations, and bootstrap classes per the specification; the API itself does not provide a complete ORM engine. Hibernate is an **implementation** of that API. H2 acts as the JDBC driver and database for the example.

Depending on packaging and the provider's transitive dependencies, declaring the API separately may not be necessary; here we declare it explicitly to see all three roles clearly.

### 2.2. Declaring the Persistence Unit with `persistence.xml`

Create **`src/main/resources/META-INF/persistence.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="booksPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.Book</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:booksdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Analyzing the key elements:

| Configuration | Meaning |
|---|---|
| `META-INF/persistence.xml` | Standard location for JPA to locate the file when it is on the **runtime classpath**. |
| `name="booksPU"` | Persistence unit identifier; must match the string passed to `createEntityManagerFactory("booksPU")` exactly. |
| `transaction-type="RESOURCE_LOCAL"` | Application controls transactions itself via `EntityTransaction`, suitable for standalone Java SE examples. |
| `<provider>` | Selects Hibernate as the provider; when only one properly configured provider exists, provider discovery can select it automatically. |
| `<class>demo.Book</class>` | Specifies the managed entity class. |
| `<exclude-unlisted-classes>true</exclude-unlisted-classes>` | Does not rely on auto-discovery of unlisted entities, giving the Java SE example predictable behavior. |
| `jakarta.persistence.jdbc.*` | Standard JDBC properties used for DB connection. |
| `schema-generation.database.action` | Requests schema generation; `drop-and-create` is only suitable for demo/test environments because it **can erase existing data**. |

Maven normally places `src/main/resources` onto the runtime classpath automatically. After building, the corresponding resource typically resides at `target/classes/META-INF/persistence.xml`. If the XML is placed next to `Main.java` or `META-INF` is misspelled, JPA may fail to find the persistence unit.

The URL `jdbc:h2:mem:booksdb;DB_CLOSE_DELAY=-1` creates an in-memory H2 database in the process. `DB_CLOSE_DELAY=-1` keeps the database alive after the last connection closes until the JVM exits. For a real database, replace the JDBC settings with actual connection details and **do not use** `drop-and-create` on production data.

### 2.3. Defining the `Book` Entity

Create `src/main/java/demo/Book.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    protected Book() {
        // No-arg constructor required by JPA.
    }

    public Book(String title) {
        this.title = Objects.requireNonNull(title, "title");
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

`@Entity` marks `Book` as a JPA-managed object; `@Id` identifies the primary key; `@GeneratedValue` instructs the provider to generate identifier values using the chosen strategy; `@Column` adds mapping constraints. The fully qualified class name is `demo.Book` and must match the `<class>` element in XML.

You cannot substitute an arbitrary Java class without `@Entity` and expect JPA to map it automatically. Entities must satisfy the specification/provider requirements regarding class type, constructor, and identifier.

## 3. Initializing EntityManagerFactory in `main()`

Create `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import java.util.List;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("booksPU");

        try {
            saveBook(emf, "Effective Java");
            printBooks(emf);
        } finally {
            emf.close();
        }
    }

    private static void saveBook(EntityManagerFactory emf, String title) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Book book = new Book(title);
                em.persist(book);

                tx.commit();
                System.out.println("Saved book ID = " + book.getId());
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

    private static void printBooks(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            List<Book> books = em.createQuery(
                    "SELECT b FROM Book b ORDER BY b.id",
                    Book.class
            ).getResultList();

            for (Book book : books) {
                System.out.println(book.getId() + " - " + book.getTitle());
            }
        } finally {
            em.close();
        }
    }
}
```

Run from the project directory:

```bash
mvn compile exec:java
```

With the right dependencies and configuration, Hibernate initializes the persistence unit, H2 gets the `books` table, a record is saved, and the query returns the newly created book. The program prints output similar to:

```text
Saved book ID = 1
1 - Effective Java
```

Additional log lines and exact ID values depend on the provider, database, and prior data. This is **illustrative** output; initializing the EMF may emit schema-generation SQL before `persist` runs.

### What Happens at the Bootstrap Call?

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("booksPU");
```

Conceptually, this step:

1. Searches the classpath for persistence unit information, specifically `META-INF/persistence.xml`.
2. Locates the persistence unit named `booksPU`.
3. Finds a provider capable of handling that unit (Hibernate in the example).
4. Initializes mapping metadata, JDBC access configuration, and services needed by the provider.
5. Returns an `EntityManagerFactory` ready to create `EntityManager` instances.

Exact classpath scanning, metadata construction, connection opening, or schema creation details depend on the provider and configuration; do not assume `createEntityManagerFactory` merely allocates a cheap Java object.

**Bootstrapping EMF is usually an application-level task** and should not be repeated for every query, request, or record processed.

## 4. How Do `RESOURCE_LOCAL` Transactions Work?

With `transaction-type="RESOURCE_LOCAL"`, the application explicitly calls:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    em.persist(new Book("Domain-Driven Design"));
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Milestones to understand:

- **`begin()`:** starts a transaction for data changes.
- **`persist()`:** places a new entity into the persistence context. SQL `INSERT` may be emitted immediately or deferred depending on ID generation strategy, provider, and flush timing.
- **`flush()`:** synchronizes pending JPA changes into SQL statements; **not yet committed**.
- **`commit()`:** finishes the transaction successfully; the provider usually flushes pending changes before committing.
- **`rollback()`:** discards the transaction's changes on error. Do not keep using old entity state as if the transaction succeeded.

`RESOURCE_LOCAL` fits Java SE when no JTA environment exists. Conversely, a `JTA` persistence unit is driven by a transaction manager; you cannot simply change `RESOURCE_LOCAL` to `JTA` in the example and continue calling `em.getTransaction()` as before. Choose the transaction strategy to match the actual runtime environment.

### Why Close `EntityManager` in `finally`?

`EntityManager` holds a persistence context and may use provider/database resources. Closing it when work finishes releases the appropriate resources and ends the context's lifecycle. If code throws an exception, the `finally` block still executes `close()`.

`EntityManager` is **not thread-safe**: do not use the same `em` from multiple threads. Instead, create a separate `EntityManager` for each independent unit of work.

### Why Close `EntityManagerFactory` as Well?

EMF holds configuration and application-level resources; `emf.close()` returns those resources to the provider. After closing EMF, do not call `createEntityManager()` on it again. For long-running applications, manage EMF in an application-level component or tie closing to the shutdown lifecycle.

In the `main()` example, `try/finally` ensures the factory is closed even if writes or reads fail. In a custom Java SE server program, do not create and close an EMF on every request: keep one factory for the server's lifetime and close it when the server stops.

## 5. Initializing with Overridden Configuration in Java

Beyond XML, JPA provides an overload accepting a `Map` of properties:

```java
Map<String, Object> overrides = new HashMap<>();

String jdbcUrl = System.getenv("APP_JDBC_URL");
String jdbcUser = System.getenv("APP_JDBC_USER");
String jdbcPassword = System.getenv("APP_JDBC_PASSWORD");

if (jdbcUrl != null && !jdbcUrl.isBlank()) {
    overrides.put("jakarta.persistence.jdbc.url", jdbcUrl);
}
if (jdbcUser != null) {
    overrides.put("jakarta.persistence.jdbc.user", jdbcUser);
}
if (jdbcPassword != null) {
    overrides.put("jakarta.persistence.jdbc.password", jdbcPassword);
}

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("booksPU", overrides);

try {
    // Create EntityManager and perform work.
} finally {
    emf.close();
}
```

Corresponding imports:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;
```

Passing properties allows tuning bootstrap configuration per deployment environment without duplicating XML for every environment. However, **a discoverable provider and persistence unit definition are still required** to use this standard bootstrap mechanism; a `Map` does not mean creating an entirely undeclared persistence unit works across all providers.

For production, store sensitive credentials in a secret manager or an appropriate secure configuration mechanism. Avoid hard-coding passwords in source code, XML checked into git, or startup logs. Passing values from environment variables above merely illustrates one way of reading configuration.

### Choosing Between XML and Java Properties

| Configuration Approach | Suitable When | What to Watch Out For |
|---|---|---|
| `persistence.xml` | Configuring PU name, provider, entities, and transactions consistently for a module | Correct classpath location, namespace, and version |
| `createEntityManagerFactory(name, properties)` | URL/user/password or certain options vary per environment | Only overrides properties for a PU recognized by the provider |
| Hibernate/EclipseLink-specific bootstrap APIs | Need to construct metadata or provider configuration purely in Java | Less portable across providers; API is no longer pure JPA |

When the goal is **initializing `EntityManagerFactory` using standard JPA in Java SE**, the fundamental approach remains `persistence.xml` and `Persistence.createEntityManagerFactory("unitName")`.

## 6. Managing Multiple Persistence Units

An application can declare multiple persistence units, for example when two parts of the application have separate data sources or entity models:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="mainPU" transaction-type="RESOURCE_LOCAL">
        <!-- Provider, classes, and primary DB config -->
    </persistence-unit>

    <persistence-unit name="auditPU" transaction-type="RESOURCE_LOCAL">
        <!-- Provider, classes, and audit DB config -->
    </persistence-unit>
</persistence>
```

The XML snippet above illustrates structure and does not yet include enough configuration to connect and run.

In Java:

```java
EntityManagerFactory mainEmf =
        Persistence.createEntityManagerFactory("mainPU");
EntityManagerFactory auditEmf =
        Persistence.createEntityManagerFactory("auditPU");

try {
    // Each factory creates EntityManagers belonging to its own persistence unit.
} finally {
    auditEmf.close();
    mainEmf.close();
}
```

An `EntityManager` does not arbitrarily manage entities belonging to another persistence unit. If two units use different databases/transaction managers, two ordinary `RESOURCE_LOCAL` transactions **do not form a single atomic transaction**; dedicated coordination must be designed if business requirements demand cross-datasource consistency.

Do not create extra persistence units just because there are many tables. Usually, a single PU can manage many entities/tables sharing a data source.

## 7. Common Errors When Creating EntityManagerFactory

### 7.1. `No Persistence provider for EntityManager named ...`

Example:

```text
jakarta.persistence.PersistenceException:
No Persistence provider for EntityManager named booksPU
```

Causes to check:

1. The file is not located at `META-INF/persistence.xml` on the **runtime classpath**.
2. The `booksPU` name in XML does not match the string passed to the bootstrap method.
3. The provider dependency is missing at runtime, or service provider metadata was not packaged properly.
4. XML has the wrong namespace, version, or structure for the JPA/provider version.
5. The application uses `jakarta.persistence.*` but pulls in a provider or config file from the old `javax.persistence.*` line.

First, verify the build actually includes `META-INF/persistence.xml` and the runtime classpath includes Hibernate. For instance, with Maven, check `target/classes/META-INF/persistence.xml` after `mvn compile`.

### 7.2. JDBC Driver Not Found or Cannot Connect to DB

Symptoms typically involve `ClassNotFoundException`, `Unable to load class`, `SQLException`, invalid URL, wrong username/password, or a stopped DB.

Check:

- Driver dependency is on the runtime classpath (H2 in the example).
- `jakarta.persistence.jdbc.driver` matches the driver and URL.
- Database is running and endpoint is reachable.
- Credentials and DB account permissions are valid.
- The provider is actually using the declared JDBC settings.

If using a `DataSource` instead of driver properties, connection configuration and pool lifecycle work differently. In real deployments, a dedicated connection pool such as HikariCP is usually more appropriate than the minimal default connection mechanism used in examples.

### 7.3. `Not a managed type` or `Unknown entity`

If queries or `persist` report that `Book` is not recognized:

- Check `@Entity` and `import jakarta.persistence.Entity`.
- Check `<class>demo.Book</class>` for the exact package/class name.
- Check that the entity is on the classpath and belongs to the right persistence unit.
- If `exclude-unlisted-classes=true` is set, entities must be listed explicitly.
- In JPQL, `FROM Book` is the **entity name**, not the SQL table name `books` (unless the entity is renamed via `@Entity(name = "...")`).

### 7.4. Table Does Not Exist or Schema Differs from Expectations

Creating an EMF successfully does not mean all tables were automatically created. That depends on schema generation settings, database account privileges, and existing schema state.

In the example, `drop-and-create` is enabled for demonstration. In production, manage migrations using tools like Flyway/Liquibase or your chosen schema deployment process; avoid initializing EMF with a table-dropping configuration.

### 7.5. Application "Hangs" or Consumes Excessive Resources

Repeatedly creating EMFs, failing to close EMs/EMFs, leaving transactions open for long periods, or holding large queries/results can exhaust connections, memory, and database locks. Inspect the lifecycle of each resource, transaction duration, connection pool, and amount of data loaded.

### 7.6. Mixing `javax.persistence` and `jakarta.persistence`

Older documentation often uses:

```java
import javax.persistence.Persistence;
```

In this example, Jakarta Persistence 3.1 API and Hibernate 6 use:

```java
import jakarta.persistence.Persistence;
```

When upgrading, ensure dependencies, imports, XML namespaces, and providers belong to the same Jakarta Persistence generation. Do not update only some imports while keeping an incompatible runtime provider.

## 8. Design Principles for Real Applications

### Initialize Once, Reuse Many Times

One way to organize application-level EMF management:

```java
public final class JpaContext implements AutoCloseable {
    private final EntityManagerFactory factory;

    public JpaContext(String persistenceUnitName) {
        this.factory =
                Persistence.createEntityManagerFactory(persistenceUnitName);
    }

    public EntityManager createEntityManager() {
        return factory.createEntityManager();
    }

    @Override
    public void close() {
        factory.close();
    }
}
```

Imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
```

Usage:

```java
try (JpaContext context = new JpaContext("booksPU")) {
    EntityManager em = context.createEntityManager();
    try {
        // Read or write data; manage transactions when writing.
    } finally {
        em.close();
    }
}
```

`JpaContext` here merely illustrates grouping lifecycle responsibility; creating a wrapper is not mandatory if `main()` and service lifecycles are already clear. In applications with a dependency injection framework, let a dedicated component manage the EMF lifecycle.

### Keep Transactions Short and Consistent

Every write should have clear transaction boundaries, roll back on error, and never stay open while waiting on user input or slow network calls. Larger business services can encapsulate `EntityManager` operations to avoid boilerplate, provided boundaries and error handling are preserved.

### Separate Test and Production Configurations

In-memory H2 with `drop-and-create` is very convenient for learning or quick tests. However, H2 does not fully replicate the SQL syntax, isolation levels, indexes, and behavior of every production database. Include integration tests against the actual DB engine when the application relies on specific features or transaction concurrency.

### Do Not Make EntityManager a Global Variable

Wrong approach:

```java
// Do not share a singleton EntityManager like this across multiple threads.
static EntityManager em;
```

Recommended approach: keep a reference to `EntityManagerFactory` in an application-level component, and create a separate `EntityManager` for each unit of work.

### Observe Initialization

When errors occur, examine the provider's root exception, inspect the classpath and XML, JDBC settings, and DB permissions. You can enable SQL logging in development to observe schema generation and SQL statements, while avoiding printing passwords or sensitive data into logs.

## 9. Practice Exercises

**Exercise 1 — Verify the Persistence Unit Lookup Mechanism**

Change `name="booksPU"` in XML to `libraryPU` while keeping the old bootstrap call. Run and observe the error. Then change it to:

```java
Persistence.createEntityManagerFactory("libraryPU");
```

Goal: understand that the **PU name is a contract** between configuration and the bootstrap call.

**Exercise 2 — Add an Entity**

Create `Author` with `id` and `name`, add `@Entity`, and declare `<class>demo.Author</class>` in `persistence.xml`. Create a transaction persisting an author, then read it back via `em.find(Author.class, id)`. Goal: understand that an entity must be managed by the persistence unit before use.

**Exercise 3 — Create Two Distinct EntityManagers**

Using the same `EntityManagerFactory`, use one `EntityManager` to save a book and commit, then close it. Create a new `EntityManager` to read the book. Goal: distinguish the factory lifecycle from each manager's persistence context.

**Exercise 4 — Test Rollback**

Begin a transaction, call `persist(new Book("Uncommitted"))`, then call `rollback()`. Use a new `EntityManager` to verify that the record was not committed. Goal: distinguish `persist`, `flush`, and `commit`.

**Exercise 5 — Override Configuration at Bootstrap**

Pass a different H2 URL via `createEntityManagerFactory("booksPU", properties)` and observe data being stored in the new database. Goal: understand combining XML configuration with property overrides.

## 10. Knowledge Self-Check

1. **Why shouldn't `EntityManagerFactory` be created before every query?** Because bootstrapping the provider, metadata, and related services is relatively expensive; the factory is meant for long-lived reuse.
2. **Can `EntityManagerFactory` replace `EntityManager` for calling `persist`?** No. The factory creates managers; the manager performs CRUD and manages the persistence context.
3. **How does JPA know to pick `booksPU`?** Through persistence unit metadata with the matching name on the classpath, typically declared in `META-INF/persistence.xml`.
4. **In Java SE using `RESOURCE_LOCAL`, who starts and ends transactions?** The application calls `em.getTransaction().begin()/commit()/rollback()`.
5. **Does calling `flush()` mean data has been committed?** No. Flush synchronizes pending SQL; the transaction can still roll back.
6. **Can one `EntityManager` be shared across multiple threads?** No. Create a dedicated manager per unit of work/thread by design.
7. **Where should `EntityManagerFactory` be closed?** At the end of the application's lifecycle or the component owning the persistence unit, after related work has completed.

**Remember:** With Java SE and a `RESOURCE_LOCAL` persistence unit, the standard flow is **place `META-INF/persistence.xml` on the classpath → call `Persistence.createEntityManagerFactory("unitName")` once → create an `EntityManager` per task → manage transactions → close `EntityManager` → close `EntityManagerFactory` at application shutdown**. Following the right lifecycle keeps JPA programs stable and prevents resource leaks.
