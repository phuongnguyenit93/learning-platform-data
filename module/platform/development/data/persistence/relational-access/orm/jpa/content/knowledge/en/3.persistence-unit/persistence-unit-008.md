# Choosing RESOURCE_LOCAL or JTA Transaction Type in a JPA Persistence Unit

## 1. Role of Transaction Type in a Persistence Unit

In **Jakarta Persistence (JPA)**, a *persistence unit* describes the set of entities, ORM provider configuration, database connection source, and properties used to create or supply `EntityManager` instances. When declaring a persistence unit in `META-INF/persistence.xml`, the **transaction-type** attribute specifies how `EntityManager` instances from that unit coordinate with transactions:

- **RESOURCE_LOCAL**: transactions are managed by the application or a framework using local transaction mechanisms on the persistence unit's database resource. In plain JPA, the application uses `EntityTransaction` to `begin()`, `commit()`, and `rollback()`.
- **JTA**: the `EntityManager` participates in transactions coordinated by **Jakarta Transactions (JTA)**. Transaction boundaries are created by the container, interceptors, a transaction manager, or JTA APIs outside `EntityManager`.

This choice selects the **transaction management mechanism**; it is not a choice of database engine, not an isolation-level configuration, and does not itself determine whether an operation uses `INSERT`, `UPDATE`, or `DELETE`.

For example, two applications using the same PostgreSQL database, Hibernate, and the same `Book` entity may configure this differently:

| Application | Suitable Transaction Type | Who Controls the Transaction? |
|---|---|---|
| Java SE program running a book import task | RESOURCE_LOCAL | Application code via `EntityTransaction` |
| Jakarta EE web app using application server transactions | JTA | Container/JTA transaction manager |
| Spring app using one database and `JpaTransactionManager` | Usually RESOURCE_LOCAL | Spring via its transaction manager, rather than manually calling `EntityTransaction` |
| Service coordinating two XA data sources in one atomic transaction | JTA, if infrastructure supports it | JTA manager coordinates participating resources |

> **Core distinction:** JPA's transaction type states how `EntityManager` participates in transactions. How business logic declares `@Transactional`, how connections are supplied, multi-resource coordination capability, and DB isolation levels are related concerns that must be configured and evaluated separately.

## 2. Where Is Transaction Type Placed?

A persistence unit is normally declared in:

~~~text
src/main/resources/
└── META-INF/
    └── persistence.xml
~~~

In a Jakarta EE WAR/JAR packaged application, the packaging path may vary by module structure, though the file must be discoverable by the provider/container per deployment rules. The `transaction-type` attribute sits on the `persistence-unit` element:

~~~xml
<persistence-unit name="libraryPu" transaction-type="RESOURCE_LOCAL">
    ...
</persistence-unit>
~~~

or:

~~~xml
<persistence-unit name="libraryPu" transaction-type="JTA">
    ...
</persistence-unit>
~~~

The valid values are **`RESOURCE_LOCAL`** and **`JTA`**. This is part of the *persistence unit* configuration, so every `EntityManager` created from or provided by this unit uses the transaction type configured for that unit.

Under JPA's deployment model, when `transaction-type` is omitted, the default depends on the environment: in a Jakarta EE container environment, the default is `JTA`; in a Java SE environment, the default is `RESOURCE_LOCAL`. **Declaring it explicitly** makes configuration easier to read and reduces confusion when moving between environments.

## 3. How Does RESOURCE_LOCAL Work?

### 3.1. Mechanism

With `RESOURCE_LOCAL`, an `EntityManager` performs JPA work within a local transaction bound to its data resource. In plain JPA, `EntityManager.getTransaction()` returns an `EntityTransaction` used to:

1. Start the transaction with `begin()`.
2. Read, insert, update, or delete entities in the persistence context.
3. Synchronize changes to the database on `flush()` or during commit.
4. Call `commit()` on success; call `rollback()` on failure.

~~~mermaid
sequenceDiagram
    participant App as Application code
    participant EM as EntityManager
    participant DB as Database
    App->>EM: getTransaction().begin()
    App->>EM: persist(entity)
    App->>EM: modify managed entity
    App->>EM: getTransaction().commit()
    EM->>DB: INSERT/UPDATE on sync
    EM->>DB: COMMIT
    DB-->>App: Transaction complete
~~~

The provider may execute SQL earlier than `commit()` in certain cases, yet data is only confirmed when the transaction commits successfully. `RESOURCE_LOCAL` still relies on the **ACID guarantees of database transactions**; the word "local" does not mean changes are written unsafely or that transactions exist only in Java memory.

### 3.2. Example persistence.xml for Java SE

The example below uses the Jakarta Persistence 3.1 namespace and the PostgreSQL JDBC driver. `Book` is an illustrative entity; the application must include a compatible JPA provider and JDBC driver in its dependencies.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="libraryLocalPu"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.library.Book</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/library"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="library_app"/>
            <property name="jakarta.persistence.jdbc.password"
                      value="example_only"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The `jakarta.persistence.jdbc.*` properties tell the provider how to connect. The password here is only an illustrative value: real applications should fetch sensitive credentials from a secret manager, pool, or managed `DataSource`, rather than storing real passwords in source files.

If the environment already supplies a **non-JTA DataSource**, `<non-jta-data-source>` can be used instead of direct JDBC properties:

~~~xml
<persistence-unit name="libraryLocalPu"
                  transaction-type="RESOURCE_LOCAL">
    <non-jta-data-source>java:comp/env/jdbc/LocalLibraryDS</non-jta-data-source>
    <class>com.example.library.Book</class>
</persistence-unit>
~~~

The JNDI name must match the deployment infrastructure; this is an example of an environment-configured data source.

### 3.3. Entity Used in Examples

~~~java
package com.example.library;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String title;

    protected Book() {
        // Constructor for JPA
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

    public void rename(String newTitle) {
        this.title = newTitle;
    }
}
~~~

This entity can be used with either transaction type. **You do not need to change entity annotations merely because you changed the transaction type**; what changes is primarily connection configuration and transaction control.

### 3.4. Managing RESOURCE_LOCAL with EntityTransaction

~~~java
import com.example.library.Book;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public final class CreateBookApp {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("libraryLocalPu");
        try {
            createBook(emf, "Effective Java");
        } finally {
            emf.close();
        }
    }

    static void createBook(EntityManagerFactory emf, String title) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Book book = new Book(title);
            em.persist(book);

            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

Here:

- `EntityManagerFactory` is created for the persistence unit named `libraryLocalPu`. The factory is usually reused across many operations, whereas `EntityManager` is short-lived per task.
- `tx.begin()` opens a local transaction; entities managed by `em` are tracked in the persistence context.
- `em.persist(book)` puts the new entity into the context. SQL `INSERT` may be sent on flush or earlier depending on key generation strategy and provider.
- `tx.commit()` ends the transaction on success. On error, the catch branch rolls back an active transaction; finally closes `EntityManager`.

**Important limitation:** `EntityTransaction` controls this entity manager's local transaction. Creating two `EntityManager` instances with two independent connections and calling `commit()` sequentially **does not create a single atomic transaction across two resources**. If the second connection's commit fails after the first has already committed, JPA does not automatically undo the first commit.

### 3.5. RESOURCE_LOCAL in Framework Applications

Not every `RESOURCE_LOCAL` application has to write `tx.begin()` and `tx.commit()` manually. For instance, Spring can manage transactions of a resource-local persistence unit using `JpaTransactionManager`, letting the business layer use Spring's transaction annotation:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameBook(long id, String newTitle) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.rename(newTitle);
    }
}
~~~

This is a **Spring usage pattern**, not a Jakarta EE container-managed `@PersistenceContext` example. How the persistence unit and transaction manager are created in Spring must align with application configuration. The `org.springframework.transaction.annotation.Transactional` annotation **does not automatically make a transaction JTA**: Spring can use `JpaTransactionManager` for local transactions or `JtaTransactionManager` if JTA is configured.

## 4. How Does JTA Work?

### 4.1. Mechanism

**Jakarta Transactions** provides a transaction coordination mechanism external to `EntityManager`. With JTA, the JPA provider must integrate with the JTA manager so connections and SQL operations enlist in the active transaction. In a Jakarta EE application, transactions can be started, committed, or rolled back by the container; business code usually just declares transaction boundaries.

~~~mermaid
flowchart TD
    A[Business method] --> B[JTA transaction manager]
    B --> C[JTA EntityManager]
    C --> D[Persistence context]
    D --> E[JTA-enlisted DataSource]
    E --> F[(Database)]
    B --> G[Other data sources / resources if configured]
~~~

For example, a service transaction can perform JPA work within an existing JTA transaction. When coordinating **multiple independent resources**, the JTA manager can use mechanisms like XA/2-phase commit with compatible resources to coordinate commits. However:

- Setting `transaction-type="JTA"` **does not create** a JTA transaction manager by itself.
- JTA **does not automatically guarantee** every data source or message broker supports XA distributed transactions.
- Having JTA does not mean 2-phase commit always runs; that depends on resource count, resource types, and the transaction manager.
- An application using **only one DB** can still choose JTA to fit container architecture; JTA is not exclusively for multiple databases.

### 4.2. Example persistence.xml Using a JTA DataSource

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="libraryJtaPu"
                      transaction-type="JTA">
        <jta-data-source>java:app/jdbc/LibraryDS</jta-data-source>
        <class>com.example.library.Book</class>
    </persistence-unit>
</persistence>
~~~

`<jta-data-source>` points to a DataSource managed by the environment under JTA integration rules. DataSource declaration, connection pooling, credentials, and XA capabilities are configured in the application server or deployment platform. `java:app/jdbc/LibraryDS` is an example; real applications must use a JNDI name present in their environment.

Do not merely change `RESOURCE_LOCAL` to `JTA` in XML while leaving all `EntityTransaction` code untouched. The two types have different control mechanisms; when switching, review the transaction manager, DataSource, and transaction APIs.

### 4.3. Declarative Transactions in Jakarta EE

In an application with CDI/transaction interceptors supporting Jakarta Transactions:

~~~java
package com.example.library;

import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class LibraryService {

    @PersistenceContext(unitName = "libraryJtaPu")
    private EntityManager em;

    @Transactional(Transactional.TxType.REQUIRED)
    public void createAndRename(String original, String updated) {
        Book book = new Book(original);
        em.persist(book);
        book.rename(updated);
    }
}
~~~

When the call passes through the Jakarta EE environment's transaction interceptor:

1. If no JTA transaction exists, `REQUIRED` creates a new transaction; if a suitable transaction already exists, the method joins it.
2. The persistence context is used inside the transaction; `persist()` and the title change are tracked by JPA.
3. When the method finishes under interceptor rules, the JTA manager decides to commit. If an error causes the transaction to be marked for rollback, changes are not confirmed.

In the code above, `em.getTransaction()` is not called: for a **JTA EntityManager**, that method is not the right API for controlling transactions and can throw `IllegalStateException`.

`@Transactional` in the example is `jakarta.transaction.Transactional`, different from Spring's annotation of the same name. It takes effect only when the method is invoked in an environment with managed interceptors; creating the object manually with `new LibraryService()` in plain Java SE will not automatically create a JTA transaction.

### 4.4. Controlling JTA with UserTransaction

In Jakarta EE environments allowing **bean-managed transactions**, the `jakarta.transaction.UserTransaction` API provides `begin()`, `commit()`, and `rollback()` for JTA. This is a JTA API, not `jakarta.persistence.EntityTransaction`.

~~~java
import jakarta.annotation.Resource;
import jakarta.transaction.UserTransaction;

public class ExampleBeanManagedTransaction {

    @Resource
    private UserTransaction userTransaction;

    public void doWork() throws Exception {
        userTransaction.begin();
        try {
            // Invoke JPA operations already enlisted in the JTA transaction.
            performJpaOperations();
            userTransaction.commit();
        } catch (Exception ex) {
            // Illustrative example: real code should check transaction status
            // before rolling back and handle rollback failures separately.
            try {
                userTransaction.rollback();
            } catch (Exception rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
            throw ex;
        }
    }

    private void performJpaOperations() {
        // Use a validly supplied JTA EntityManager.
    }
}
~~~

Injecting `UserTransaction`, permission to control transactions, and transaction participation depend on component/container type; the example only illustrates the API boundary. In typical service projects, declarative transactions via interceptors/containers are easier to maintain than manually handling every commit/rollback branch.

### 4.5. When Must `joinTransaction()` Be Used?

A normal **synchronized JTA EntityManager** can automatically join an active JTA transaction per environment/provider rules. Advanced scenarios such as an **unsynchronized persistence context** or certain application-managed `EntityManager` instances may require calling `em.joinTransaction()` to join the current transaction:

~~~java
// Use only when a JTA transaction is active
// and the EntityManager model requires explicit joining.
em.joinTransaction();
~~~

Do not call `joinTransaction()` as a substitute for **creating a transaction**. This method does not start a transaction, and it will not turn a `RESOURCE_LOCAL` `EntityManager` into JTA. With a normal container-managed synchronized persistence context, do not add join calls out of habit.

## 5. Comparing RESOURCE_LOCAL and JTA

| Criterion | RESOURCE_LOCAL | JTA |
|---|---|---|
| Unit of management | Local transaction bound to the persistence unit's resource | Transaction coordinated by the JTA transaction manager |
| Direct JPA API | `em.getTransaction()`, `EntityTransaction` | `EntityManager` joins JTA; not controlled via `EntityTransaction` |
| How transactions start and end | Application code or framework local transaction manager | Container, JTA interceptor, JTA manager, or `UserTransaction` |
| Typical DataSource config | JDBC properties or `<non-jta-data-source>` | `<jta-data-source>` |
| Common environments | Java SE, batch jobs, single-DB microservices, Spring with local manager | Jakarta EE containers, apps needing JTA coordination |
| Atomic commit across multiple independent resources | Not guaranteed by multiple separate `EntityTransaction` instances | Achievable when JTA manager and resources support proper coordination |
| Operational complexity | Usually lower if using a single DB | Requires transaction manager infrastructure and enlistment config |
| Dirty checking, persistence context | Yes | Yes |
| Rollback of operations inside DB transaction | Yes | Yes |
| Automatically resolves concurrent update conflicts? | No | No |

**Do not read the table as "JTA is stronger so it is always better".** Both rely on DB transactions to guarantee atomicity within the scope they manage. The deciding difference is **who coordinates the transaction and whether multiple resources must be grouped into a single atomic unit**.

## 6. Which Type Should You Choose for Each Scenario?

### Case A: Java SE/CLI Importing Data into One Database

A command-line program reads CSV files, validates records, and inserts batches into a single DB. The application controls when to begin, confirm, and roll back.

**Choose RESOURCE_LOCAL.** Clean configuration requiring only a provider and driver/DataSource; use `EntityTransaction` or a framework local transaction manager.

### Case B: Jakarta EE App with Container-Managed JPA

A WAR application has CDI/EJB, `@PersistenceContext`, a JNDI DataSource, and container-supplied transaction boundaries.

**Choose JTA.** This is the natural integration model for persistence contexts to join container-coordinated transactions; business code can use `jakarta.transaction.Transactional` or EJB transaction mechanisms.

### Case C: Spring Boot Accessing Only One Relational DB

Services use Spring Data JPA and `org.springframework.transaction.annotation.Transactional`. When using `JpaTransactionManager` and distributed transactions are not required, **RESOURCE_LOCAL is usually suitable**. Spring still opens/commits/rolls back transactions; developers do not need to call `EntityTransaction` manually.

If the project already integrates a JTA manager per infrastructure requirements, JTA can be chosen. **Do not infer transaction type merely from seeing `@Transactional`**; check the actual transaction manager and persistence unit.

### Case D: Needing to Write to Two Independent Databases

A business operation must update DB A and DB B so that neither side commits alone. Two sequential `RESOURCE_LOCAL` commits do not guarantee this.

**Consider JTA with XA DataSources and a transaction manager supporting proper coordination.** Also examine crash recovery, timeouts, transaction logs, and driver/DB limitations. If the resources do not support distributed transactions, choose business patterns such as saga, outbox, or compensation mechanisms instead of thinking enabling JTA alone suffices.

### Case E: Writing to a DB and Sending a Message

Writing an order to a DB and publishing an event to a message broker is a dual-resource consistency problem. JTA/XA can be chosen if DB, broker, driver, transaction manager, and infrastructure all support it; many modern systems instead choose **transactional outbox**: write the order and event in the same DB transaction, then have a separate process reliably publish the event.

**Do not automatically pick JTA just because a message broker exists.** Base the decision on actual resource guarantees, fault tolerance, and operational requirements.

### Decision Flowchart

~~~mermaid
flowchart TD
    A[Application needs JPA transaction management] --> B{In a container with a JTA transaction manager?}
    B -- Yes --> C{Want EntityManager to join container transactions?}
    C -- Yes --> J[JTA]
    C -- No --> D[Review local management needs and runtime config]
    B -- No --> E{Single DB / single transactional resource?}
    E -- Yes --> L[RESOURCE_LOCAL is usually suitable]
    E -- No --> F{Need atomic commit across multiple resources?}
    F -- Yes --> G{Do JTA manager and XA resources support it?}
    G -- Yes --> J
    G -- No --> H[Design outbox/saga/compensation or change infrastructure]
    F -- No --> I[Design separate transactions per resource]
~~~

The diagram is a guide. If the architecture uses a framework transaction manager, verify what capabilities the framework and actual runtime support before deciding.

## 7. How Does Transaction Type Relate to Persistence Context?

Both types use persistence contexts to manage entities, yet **context lifecycle and transaction boundaries do not always coincide**:

| Concept | Function | Note |
|---|---|---|
| Persistence Unit | JPA configuration set: mappings, provider, data source, transaction type | An application can contain multiple persistence units |
| EntityManager | API to access entities and the unit's context | Lifecycle managed by application/framework/container |
| Persistence Context | Manages entity identity, managed state, and dirty checking | Can be short- or long-lived depending on scope |
| Transaction | Boundary to commit/roll back DB changes | RESOURCE_LOCAL or JTA is how it is controlled/joined |

Example with `RESOURCE_LOCAL`:

~~~java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();
    Book book = em.find(Book.class, 1L);
    if (book != null) {
        book.rename("New Name");
    }
    em.getTransaction().commit();
} finally {
    em.close();
}
~~~

If `book` exists, JPA can detect changes on the managed entity and generate `UPDATE` during synchronization. With JTA, dirty checking works similarly; only how the transaction is established differs. Hence switching transaction types **does not make a detached entity automatically managed**, does not change the nature of `merge()`, and does not turn `flush()` into `commit()`.

### 7.1. Transaction-Scoped and Extended Contexts Are Not Transaction Types

In a Jakarta EE container, the persistence context can be managed per transaction scope:

~~~java
@PersistenceContext(
    unitName = "libraryJtaPu",
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
~~~

Or in supported components, an **extended persistence context** can span multiple transactions:

~~~java
@PersistenceContext(
    unitName = "libraryJtaPu",
    type = PersistenceContextType.EXTENDED
)
private EntityManager em;
~~~

This configures **persistence context scope**, not the XML `transaction-type` attribute. An extended context keeps entities managed across multiple transactions, while transactions still start and end via the appropriate JTA mechanism. Extended contexts require a container-supported component type and lifecycle.

### 7.2. Flush and Commit

For both `RESOURCE_LOCAL` and `JTA`:

- **`flush()`** synchronizes pending state in the persistence context to the database within an active transaction; it may trigger SQL or constraint errors.
- **`commit`** confirms the transaction on success. With plain `RESOURCE_LOCAL`, the application calls `EntityTransaction.commit()`. With JTA, the transaction manager performs the commit.
- **`rollback`** cancels the transaction's changes in the DB. Java entity references held after rollback may still contain modified in-memory state and must not be treated as accurate DB representations for new work.

Suppose `UPDATE` was sent due to `flush()`, and then the transaction rolls back: DB changes are still rolled back. **`flush()` does not replace commit** in any transaction type.

## 8. Understanding JTA, XA, and Distributed Transactions Properly

These three names often appear together, yet they are not synonymous:

**JTA (Jakarta Transactions)** is the Java transaction coordination API and model. A JTA transaction can coordinate one or multiple properly enlisted resources.

**XA** is a resource protocol/capability—such as an XA DataSource—for participating in distributed commit coordination. If a system wants atomic commits across two independent DBs via JTA, it generally needs XA resources, a supporting transaction manager, and corresponding configuration.

**Two-phase commit (2PC)** is the protocol coordinating transaction participants: a prepare phase, followed by a commit or rollback decision. 2PC carries overhead, requires recovery and logging, and can face availability constraints during failures.

| Statement | True or False? | Explanation |
|---|---|---|
| Using JTA always requires two databases | False | A single JTA DataSource is a completely normal setup |
| Using JTA guarantees XA | False | XA depends on driver, DataSource, manager, and configuration |
| With two RESOURCE_LOCAL EntityManagers, calling two commits is atomic | False | The first commit can succeed while the second commit fails |
| JTA can combine multiple resources into one transaction | Conditional | Participating resources and infrastructure must support coordination properly |
| Using JTA solves all concurrent update issues | False | Isolation, locking/versioning, and business constraints are still required |

When multiple independent systems exist (DBs, queues, HTTP services), decisions also depend on resource compatibility. An HTTP call to another service normally does not automatically join the caller's JTA transaction.

## 9. Transactions and Error Handling

### 9.1. Missing Transaction Error

Many data-modifying operations require an active transaction. Calling `flush()`, `remove()`, or bulk updates in an environment requiring a transaction without an active one can throw `TransactionRequiredException`.

Incorrect `RESOURCE_LOCAL` example:

~~~java
EntityManager em = emf.createEntityManager();
try {
    em.persist(new Book("Java"));
    em.flush(); // Transaction not begun: can throw TransactionRequiredException.
} finally {
    em.close();
}
~~~

Fix: open an `EntityTransaction` and finish with commit/rollback, or use a framework transaction manager matching the persistence unit configuration.

### 9.2. Calling EntityTransaction on a JTA EntityManager

~~~java
// Incorrect for a JTA EntityManager:
EntityTransaction tx = jtaEntityManager.getTransaction();
tx.begin();
~~~

Once the application chooses JTA, transaction boundaries must be opened with an appropriate JTA mechanism, such as container-processed `@Transactional` or `UserTransaction` where permitted.

### 9.3. No Actual JTA Manager Present

Changing XML to JTA while running in Java SE without a transaction manager, platform integration, and a JTA DataSource can cause provider initialization failures, inability to join transactions, or missing active transactions. **JTA is an infrastructure integration**, not just an enum value. In a self-managed Java SE application, `RESOURCE_LOCAL` is usually easier to set up.

### 9.4. Rollback on Error in a Unit of Work

With `RESOURCE_LOCAL`, code should call `rollback()` if the transaction is still active. With container/JTA declarative transactions, rollback depends on interceptor rules and exception types:

- `jakarta.transaction.Transactional` has different defaults for runtime exceptions and checked exceptions; adjustable via `rollbackOn`/`dontRollbackOn`.
- Spring `@Transactional` also has its own rollback rules, such as configuring `rollbackFor`.
- An error occurring after JPA sends SQL but before commit can cause the entire transaction to roll back.

Therefore check **the exact annotation type**, transaction manager, and rollback policy in use. Do not assume every Java exception automatically triggers rollback in every framework.

### 9.5. Multithreaded Contexts

`EntityManager` is not designed for concurrent sharing across threads. With `RESOURCE_LOCAL`, each processing flow typically gets its own `EntityManager`. With container-managed JTA, injection and context scoping are resolved by the container. Do not pass an active `EntityManager` into multiple asynchronous tasks expecting them to share a transaction safely.

## 10. Two Persistence Units in the Same Application

Configuration-wise, an application can have multiple persistence units, each with a different name and transaction type:

~~~xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit name="reportingLocalPu"
                      transaction-type="RESOURCE_LOCAL">
        <non-jta-data-source>java:comp/env/jdbc/ReportDS</non-jta-data-source>
        <class>com.example.reporting.Report</class>
    </persistence-unit>

    <persistence-unit name="ordersJtaPu"
                      transaction-type="JTA">
        <jta-data-source>java:app/jdbc/OrdersDS</jta-data-source>
        <class>com.example.orders.Order</class>
    </persistence-unit>
</persistence>
~~~

This is a structural example: each DataSource/JNDI name must be configured in its corresponding environment, and both entity groups and transaction managers must be wired to the right persistence unit. Do not interpret "same `persistence.xml` file" as meaning two units automatically share one transaction.

In a JTA application, if a method running inside a JTA transaction accesses an independent `RESOURCE_LOCAL` persistence unit, the `RESOURCE_LOCAL` operations **do not automatically** join the JTA transaction. To achieve atomicity across independent resources, design the appropriate coordination mechanism rather than simply placing two persistence units side by side.

## 11. Questions to Answer Before Configuring

Before choosing `RESOURCE_LOCAL` or `JTA`, determine:

1. **Runtime environment**: Java SE bootstrapping `EntityManagerFactory` itself, Spring, or a Jakarta EE application server? Is there a real JTA transaction manager?
2. **Use-case boundary**: Must a business operation commit/roll back one DB, or must multiple data sources/resources commit atomically together?
3. **Connection source**: JDBC URL/driver, non-JTA DataSource, or JTA DataSource? Who manages connection pooling and enlistment?
4. **Transaction creation API**: Calling `EntityTransaction`, using Spring's transaction manager, CDI/JTA interceptors, or `UserTransaction`?
5. **Infrastructure capabilities**: If XA is needed, do the DB driver, message broker, DataSource, and transaction manager properly support XA?
6. **Failure strategy**: If part of the operation fails, does rollback cover all intended changes? Are retries, version checks, outbox, or compensation needed?

You can document the architectural decision as:

~~~text
Persistence Unit: libraryLocalPu
Transaction type: RESOURCE_LOCAL
Runtime: Java SE
Transaction manager: EntityTransaction
Database resources per unit of work: 1 PostgreSQL connection
Boundary: one batch data import
Rollback: roll back entire batch on error
~~~

or:

~~~text
Persistence Unit: ordersJtaPu
Transaction type: JTA
Runtime: Jakarta EE application server
Transaction manager: container JTA
Datasource: JTA-managed OrdersDS
Boundary: @Transactional business method
Rollback: per Jakarta Transactions policy and business errors
~~~

Explicitly documenting these points helps the team understand who owns transactions and avoids two layers trying to start or commit the same transaction.

## 12. Practice Exercises

### Exercise 1: Choose Transaction Type

Given four scenarios:

1. A Java SE CLI tool migrating data from a file into one table of one database.
2. A Jakarta EE app that already has a JNDI DataSource and container transaction interceptors.
3. A service using only one PostgreSQL database with Spring `JpaTransactionManager`.
4. A service requiring atomic commits across two independent databases with XA drivers and a supporting JTA manager.

**Suggested answers:** (1) RESOURCE_LOCAL; (2) JTA; (3) usually RESOURCE_LOCAL; (4) JTA/XA with proper coordination config. Scenario (4) still requires evaluating operations and alternatives if distributed transactions are unsuitable.

### Exercise 2: Identify the Wrong API

~~~java
// persistence.xml sets transaction-type="JTA".
EntityManager em = ...;
em.getTransaction().begin();
em.persist(new Book("JPA"));
em.getTransaction().commit();
~~~

**Issue:** `EntityTransaction` is not the API to control a JTA EntityManager. Transactions must be created via interceptors/container or `UserTransaction` in a supporting environment.

### Exercise 3: Distinguish Flush and Commit

~~~java
tx.begin();
Book book = em.find(Book.class, 10L);
book.rename("Changed Title");
em.flush();
tx.rollback();
~~~

**Expected outcome:** Even though `UPDATE` may have been sent to the DB on flush, rolling back the same transaction prevents changes from committing. The name in the Java object may still reflect the new title until the object is discarded/reloaded; do not reuse that entity as authoritative state after rollback.

### Exercise 4: Non-Atomic Two Commits

~~~java
txA.begin();
txB.begin();

// Write data to two different databases.
txA.commit();
txB.commit(); // Fails here.
~~~

**Question:** Why does using `RESOURCE_LOCAL` as above not guarantee atomicity? **Answer:** `txA` already committed independently before `txB` failed. There is no coordinator ensuring both commit or both roll back. A proper coordination mechanism or another business design like outbox/saga is required.

## 13. Takeaways When Designing a Persistence Unit

**Choose RESOURCE_LOCAL** when a Unit of Work can be handled safely by a local transaction on a single data resource, especially in Java SE or applications using a framework's local transaction manager.

**Choose JTA** when the application already has JTA infrastructure and needs `EntityManager` instances to join container/manager-coordinated transactions, or when the architecture genuinely needs to coordinate multiple compatible resources. When distributed transactions are needed, verify XA capability and recovery mechanisms across the entire system.

After choosing a transaction type, stay consistent in **three places**: `persistence.xml` configuration, runtime DataSource/transaction manager setup, and code defining transaction boundaries. Getting just one of the three wrong or mismatched can cause runtime failures, partial commits, or execution outside the intended transaction.
