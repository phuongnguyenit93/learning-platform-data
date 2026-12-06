# Injecting `EntityManager` with `@PersistenceContext` in Managed Environments

In a Jakarta Persistence (JPA) application, you can create an `EntityManager` manually from an `EntityManagerFactory`. However, when running in a **managed environment** such as Jakarta EE or a Spring application with JPA integration, the more common approach is asking the container to supply an `EntityManager` via the **`@PersistenceContext`** annotation.

This injection does more than reduce initialization boilerplate. The container also coordinates the `EntityManager` with the **persistence unit**, **persistence context**, **transaction**, and component lifecycle. Therefore, to use `@PersistenceContext` properly, you need to understand what the injected object represents, when the context is created, how it behaves in each transaction, and who is responsible for closing resources.

## 1. Three Concepts to Distinguish Before Injecting

In JPA, these three concepts are closely related yet distinct:

| Concept | Meaning | Typical Lifecycle |
|---|---|---|
| **Persistence unit** | Persistence configuration unit: unit name, entity set, provider, datasource, and runtime properties | Established when the application initializes/deploys |
| **`EntityManager`** | Interface for operating on entities: `persist`, `find`, `merge`, `remove`, creating queries, `flush`, etc. | Depends on how it is created: application- or container-managed |
| **Persistence context** | Set of currently managed entities along with identity guarantees and change tracking | Usually bound to a transaction; can last longer in an extended context |

A **persistence unit** specifies *which configuration* is used. **`EntityManager`** is the API to *work* with data. A **persistence context** is the environment tracking *which entities are currently managed*.

For example, with the same `Book` entity and the same persistence unit `libraryPU`, two different transactions can still work with two different persistence contexts. Having an injected `EntityManager` field in a service does not mean all service calls throughout the application's runtime share one persistence context.

### What Roles Do the JPA API and Container Play?

- **JPA specification** defines `@PersistenceContext`, `EntityManager`, persistence context, and integration rules.
- **JPA provider** such as Hibernate ORM or EclipseLink implements entity mapping, change tracking, SQL generation, and JDBC communication.
- **Container/framework** identifies managed components, handles injection, manages transactions, and coordinates the provider with application resources.
- **JDBC driver and RDBMS** execute communication and storage at the database tier.

In Jakarta EE, `@PersistenceContext` is the mechanism for injecting a **container-managed entity manager**. In Spring, this annotation is also supported by the JPA integration infrastructure, typically through a proxy delegating the `EntityManager` to the active transaction.

## 2. What Does `@PersistenceContext` Do?

The annotation resides in the `jakarta.persistence` package:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@PersistenceContext(unitName = "libraryPU")
private EntityManager entityManager;
```

This declaration sends a request to the managed environment:

> Provide this component with an `EntityManager` belonging to persistence unit `libraryPU`, using the persistence context management mode matching the requested configuration.

The container/framework handles the request when creating or configuring the component. It may inject an intermediary object (proxy/delegate) rather than a fixed physical `EntityManager`. When the application calls `entityManager.find(...)`, the infrastructure forwards the call to the `EntityManager` and persistence context appropriate for the current transaction.

This provides several key benefits:

1. Components do not have to call `Persistence.createEntityManagerFactory(...)` or `createEntityManager()` for every business operation.
2. `EntityManager` participates in transactions managed by the container/framework according to the integration model.
3. The persistence context can be shared and propagated across calls within **the same transaction**, per JPA and runtime rules.
4. Lifecycles of container-managed resources do not have to be closed manually inside every service method.
5. Business code works against the standard `EntityManager` API without directly calling provider-specific APIs.

Logical diagram:

```mermaid
flowchart TB
    A["Managed component: BookService"]
    B["@PersistenceContext: EntityManager injection point"]
    C["Container / framework: injection and transactions"]
    D["EntityManager + appropriate persistence context"]
    E["JPA provider: Hibernate / EclipseLink"]
    F["DataSource / JDBC"]
    G["Relational database"]
    H["Persistence unit: libraryPU"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    H -. "configuration" .-> C
    H -. "mapping" .-> E
```

**Note:** An injected field is not proof that a transaction has already started. Injection and opening a transaction are two separate responsibilities. For example, a transaction may be started automatically when a call enters an EJB method or a Spring service configured for transactions.

## 3. Preparing a Persistence Unit in Jakarta EE

For illustration, assume a book management application deployed in a Jakarta EE runtime supporting Jakarta Persistence, JTA transactions, and a `DataSource` named `java:app/jdbc/LibraryDS`.

A minimal structure might include:

```text
src/main/
├── java/
│   └── example/
│       ├── domain/
│       │   └── Book.java
│       └── service/
│           └── BookService.java
└── resources/
    └── META-INF/
        └── persistence.xml
```

### 3.1. Declaring the Persistence Unit

Example `META-INF/persistence.xml` configuration using the Jakarta Persistence namespace:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="libraryPU" transaction-type="JTA">
        <jta-data-source>java:app/jdbc/LibraryDS</jta-data-source>
        <class>example.domain.Book</class>
        <properties>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="none"/>
        </properties>
    </persistence-unit>
</persistence>
```

Explanation:

- `name="libraryPU"` identifies the persistence unit. This is the value referenced by `@PersistenceContext(unitName = "libraryPU")`.
- `transaction-type="JTA"` indicates the persistence unit uses transactions coordinated via JTA.
- `<jta-data-source>` references the `DataSource` supplied by the runtime environment. That datasource must actually be configured and accessible.
- `<class>example.domain.Book</class>` lists the entity managed by the provider in the example.
- `schema-generation.database.action=none` avoids having JPA automatically create/drop tables. The corresponding schema must be prepared via migrations or a DBA.

In real applications, a Jakarta EE container may support different ways to discover entities, select providers, and manage configuration. The example does not mandate a specific JPA vendor; the runtime must include a provider compatible with the Jakarta Persistence version used.

### 3.2. Defining the Entity

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Version
    private long version;

    protected Book() {
        // No-arg constructor for JPA.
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

    public void rename(String title) {
        this.title = title;
    }
}
```

The entity contains only standard JPA annotations and Java code. The provider reads the mapping, maps the `Book` class to the `books` table, and synchronizes column values with managed objects. Because `schema-generation` is set to `none`, the example assumes the `books` table has primary key `id`, `title`, and `version` columns matching the database's key-generation setup.

## 4. Injecting `EntityManager` in a Jakarta EE-Managed EJB

One of the clearest illustrations is a **stateless session bean**. The EJB container manages this object and by default applies container-managed transactions to business methods with the `REQUIRED` transaction attribute.

```java
package example.service;

import example.domain.Book;
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class BookService {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    public Long createBook(String title) {
        Book book = new Book(title);
        em.persist(book);
        return book.getId();
    }

    public Book findBook(Long id) {
        return em.find(Book.class, id);
    }

    public void renameBook(Long id, String newTitle) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found: " + id);
        }

        book.rename(newTitle);
        // Provider automatically detects changes on the managed entity.
    }

    public void deleteBook(Long id) {
        Book book = em.find(Book.class, id);
        if (book != null) {
            em.remove(book);
        }
    }
}
```

Here, `@Stateless` and `@PersistenceContext` perform two distinct jobs:

- `@Stateless` declares a container-managed EJB; with default configuration, EJB transaction `REQUIRED` creates or joins a JTA transaction for business methods.
- `@PersistenceContext` asks the container to inject an `EntityManager` belonging to persistence unit `libraryPU`.

When `createBook` is called through the EJB container, the transaction is established per EJB metadata; the provider tracks `book` after `persist` and synchronizes with the DB per flush/commit rules. In `renameBook`, the `book` returned by `find` is managed if found; modifying properties on that object is enough for the provider to detect changes during synchronization. In `deleteBook`, `remove` marks the entity for deletion.

The code **does not call** `em.getTransaction().begin()`, `commit()`, or `em.close()`, because `EntityManager` is container-managed and transactions are coordinated by the EJB container. Calling resource-local transaction methods on a container-managed JTA entity manager does not fit this model.

### Field Injection and Setter Injection

`@PersistenceContext` can be placed on a field or setter of a supported component:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

public class ReportService {
    private EntityManager em;

    @PersistenceContext(unitName = "libraryPU")
    public void setEntityManager(EntityManager em) {
        this.em = em;
    }
}
```

`ReportService` must be created and managed by an environment with an appropriate injection mechanism; declaring a setter alone does not automatically inject into an object instantiated via `new ReportService()`. Every business example must place the class inside a container/framework-supported component type.

### `unitName` and `name` Attributes

For example, `@PersistenceContext(unitName = "libraryPU")` identifies the **persistence unit** that the entity manager should use. The annotation also has a `name` attribute, related to a reference name in the component's naming environment; it does not directly substitute for `unitName`.

When an application has only one persistence unit and the environment can resolve that unique unit, you may see `@PersistenceContext` without `unitName`. However, in systems with multiple units, specifying `unitName` prevents mixing up databases or entity groups.

Example:

```java
@PersistenceContext(unitName = "catalogPU")
private EntityManager catalogEm;

@PersistenceContext(unitName = "billingPU")
private EntityManager billingEm;
```

The two fields represent different persistence units. An entity from one unit does not automatically belong to the other unit's mapping model, even though both are declared in the same application.

## 5. What Actually Happens When Calling a Service?

With a **transaction-scoped persistence context** (the default for `@PersistenceContext`), a typical call sequence is:

```mermaid
sequenceDiagram
    actor Caller as Caller
    participant Container as EJB container
    participant Service as BookService
    participant EM as Injected EntityManager
    participant Provider as JPA provider
    participant DB as RDBMS

    Caller->>Container: Call createBook(...)
    Container->>Container: Start/join JTA transaction
    Container->>Service: Invoke business method
    Service->>EM: persist(book)
    EM->>Provider: Manage entity in transaction context
    Provider-->>EM: Complete JPA operation
    Service-->>Container: Return result
    Container->>Provider: Synchronize context when appropriate
    Provider->>DB: INSERT via JDBC when needed
    Container->>DB: Commit transaction via transaction infrastructure
    Container-->>Caller: Return result
```

The diagram only describes **responsibilities and logical flow**. Exact SQL emission timing depends on the provider and key-generation strategy; with `GenerationType.IDENTITY`, `INSERT` may need to execute early to retrieve the ID. Container/provider coordinate commit through the actual transaction infrastructure rather than necessarily executing step by step in the simplified sequence shown.

If an EJB method using `REQUIRED` calls another EJB method also using `REQUIRED`, the second call typically joins **the same JTA transaction**. When entity managers are compatible with the same persistence unit and context propagation rules, both methods can share the persistence context bound to that transaction.

This explains why an entity can be seen as managed across multiple business calls within the same transaction, even when components have separate injected `EntityManager` fields. **The identity of the injected field does not determine the identity of the persistence context.**

## 6. Default Persistence Context: `TRANSACTION`

By default, `@PersistenceContext` uses `PersistenceContextType.TRANSACTION`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@PersistenceContext(
    unitName = "libraryPU",
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
```

You do not need to declare `type` if you want the default.

A **transaction-scoped persistence context** binds the lifecycle of managed entities to the active transaction:

1. When the transaction begins and the entity manager participates, the provider sets up/uses a persistence context for the transaction.
2. Entities queried or passed to `persist` within the transaction become managed in that context.
3. Changes on managed entities are synchronized according to flush mode and transaction rules.
4. When the transaction finishes, the transaction-scoped context ends; Java objects may still remain in memory, but they are no longer managed by the old context.

Example:

```text
Transaction A:
    em.find(Book.class, 1L) -> Book A (managed in context A)
    modify Book A
    commit -> context A ends

Transaction B:
    em.find(Book.class, 1L) -> Book B (managed in context B)
    commit -> context B ends
```

Both `Book A` and `Book B` may represent **the same data row** but belong to different persistence contexts. Do not rely on reference equality `==` between entities received from different transactions to determine whether they refer to the same record.

### Why Does Transaction-Scoped Context Matter?

A transaction establishes a clear boundary for change tracking, rollback, locking, and data synchronization. For independent requests or business operations, giving each transaction its own context avoids holding too many managed objects in memory.

If an entity becomes **detached** after a context ends and the application wants to update it in a new transaction, a common approach is reloading the entity in the new transaction and updating it there. In cases where detached state must be handled directly, `em.merge(detachedEntity)` copies state into **a returned managed object**; the original detached argument does not become managed itself.

### How Do Queries Outside a Transaction Differ?

Some read operations may be permitted outside a transaction, but a transaction-scoped container-managed context does not persist across multiple business methods without a transaction. Returned entities may become detached immediately after the operation, and changes are not automatically saved.

Operations requiring a transaction, such as updates/deletes and data synchronization, can throw `TransactionRequiredException` if called without an active suitable transaction. When a business flow needs to read and modify entities, define clear transaction boundaries.

## 7. Extended Persistence Context: When Entities Must Stay Managed Longer

Besides `TRANSACTION`, JPA defines `PersistenceContextType.EXTENDED`. An extended context outlives a single transaction, typically serving a multi-step **conversation**.

In Jakarta EE, an extended container-managed persistence context is tied to a **stateful session bean**; it is not applied arbitrarily to stateless beans.

Illustrative example:

```java
package example.service;

import example.domain.Book;
import jakarta.ejb.Remove;
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class BookEditingSession {
    @PersistenceContext(
        unitName = "libraryPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    private Book editingBook;

    public void start(Long bookId) {
        editingBook = em.find(Book.class, bookId);
        if (editingBook == null) {
            throw new IllegalArgumentException("Book not found: " + bookId);
        }
    }

    public void changeTitle(String newTitle) {
        editingBook.rename(newTitle);
    }

    @Remove
    public void finish() {
        em.flush();
    }
}
```

This code illustrates the purpose of an extended context: the entity can remain tracked across calls to the same stateful bean. **Do not assume changes will always be written to the DB only at `finish()`.** With container-supplied JTA transactions per call, the extended context can join a transaction and be synchronized at the transaction boundaries of earlier calls. If a multi-step workflow must persist data only when the user confirms, design appropriate transaction boundaries and draft/commit flows; an extended context by itself does not provide a "commit everything at the end" mechanism.

Quick comparison:

| Criterion | `TRANSACTION` | `EXTENDED` |
|---|---|---|
| Context scope | Bound to a transaction | Bound to a stateful conversation lifecycle |
| Entity after transaction ends | No longer managed by old context | Can remain managed in the extended context |
| Typical component | Stateless EJB, request/transaction operations | Multi-step stateful session bean |
| Operational risks | Lazy access out of scope; detached entities between transactions | Retaining many entities long, stale data, concurrency conflicts, large resource footprint |
| When to choose | Most ordinary CRUD operations | Only when a long-lived persistence context is genuinely required |

In common stateless API systems, transaction-scoped context is usually the simpler choice. Extended context requires considering stateful bean lifecycle management, memory, data consistency, and concurrency.

## 8. Synchronizing the Persistence Context with JTA Transactions

The `@PersistenceContext` annotation also has a `synchronization` attribute using `SynchronizationType`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.SynchronizationType;

@PersistenceContext(
    unitName = "libraryPU",
    synchronization = SynchronizationType.SYNCHRONIZED
)
private EntityManager em;
```

`SYNCHRONIZED` is the standard mode: the persistence context synchronizes with the transaction it has joined. When a context should not join synchronization immediately, JPA supports `UNSYNCHRONIZED` in the JTA model:

```java
@PersistenceContext(
    unitName = "libraryPU",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;

public void submitChanges() {
    // Method must execute inside an appropriate JTA transaction.
    em.joinTransaction();
    em.flush();
}
```

Meaning:

- `UNSYNCHRONIZED` allows a persistence context to exist/hold changes without automatically synchronizing with an ongoing JTA transaction.
- `joinTransaction()` instructs the context to join the current transaction, after which changes can synchronize per JPA rules.
- This mode cannot be used as a substitute for transactions to write data safely. `flush` requires the context to have joined a matching transaction.

This is an advanced capability, primarily useful when exact control over when a context synchronizes with a transaction is needed. For normal CRUD, start with the default `SYNCHRONIZED`.

## 9. Transaction Management: How Far Does the Container's Responsibility Go?

The core of injection in managed environments is coordination between the **entity manager** and the **transaction manager**.

### 9.1. Transactions in Jakarta EE EJBs

An EJB can declare transaction attributes:

```java
import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class LendingService {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void registerLoan(Long bookId) {
        Book book = em.find(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        // Perform entity updates or create Loan here.
    }
}
```

`REQUIRED` means join the current transaction if one exists; otherwise, the container starts a new transaction for calls entering through the EJB container. `REQUIRES_NEW`, `MANDATORY`, `SUPPORTS`, `NOT_SUPPORTED`, and `NEVER` each have their own semantics. Changing the transaction attribute can change persistence context scope and when data synchronizes.

When using CDI-managed beans in Jakarta EE, you may encounter `jakarta.transaction.Transactional` to declare transaction boundaries on interceptor-managed methods:

```java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class InventoryService {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    @Transactional
    public void updateBook(Long id, String title) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.rename(title);
    }
}
```

This example assumes a Jakarta EE runtime supporting injection and transactional interceptors for the component above. Unlike EJB `@Stateless`, a CDI scope such as `@ApplicationScoped` **does not automatically mean** every method is transactional: the method must be invoked through the corresponding managed/interceptor mechanism.

### 9.2. Rollback Is Not `clear()` or `close()`

When a transaction fails, the container/transaction manager handles rollback based on applicable rules. The EntityManager and provider adjust persistence context state per JPA semantics. In EJB container-managed transactions, rollback rules for system exceptions versus application exceptions can differ; if you want explicit rollback, use the container's transaction mechanism.

Do not call `em.clear()` or `em.close()` to "roll back". `clear()` only detaches entities from the persistence context; `close()` manages entity manager lifecycle in the application-managed model and is not a transaction-termination operation.

### 9.3. `flush()` Differs from `commit()`

`em.flush()` asks the provider to synchronize managed entity state with the database within the transaction. `commit` is the step confirming the transaction, performed by the transaction infrastructure. SQL may have already been sent to the database before commit and still be rolled back if the transaction ends unsuccessfully.

Example:

```java
@Stateless
public class BookCommandService {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    public void renameAndCheck(Long id, String title) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.rename(title);
        em.flush(); // Synchronizes SQL in the transaction; not a commit yet.
    }
}
```

`flush()` is useful when you need to catch certain DB constraint errors early in a transaction, but should not be called at every step without a clear reason.

## 10. How Does Spring Support `@PersistenceContext`?

In Spring applications integrating JPA, `@PersistenceContext` is also supported on Spring-managed beans. Typically, Spring injects a **shared EntityManager proxy**; when a method is invoked inside a transaction, the proxy delegates operations to the `EntityManager` bound to that transaction.

Example:

```java
package example.service;

import example.domain.Book;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringBookService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long create(String title) {
        Book book = new Book(title);
        em.persist(book);
        return book.getId();
    }

    @Transactional(readOnly = true)
    public Book get(Long id) {
        return em.find(Book.class, id);
    }

    @Transactional
    public void rename(Long id, String title) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.rename(title);
    }
}
```

Differences to recognize:

- `@PersistenceContext` still belongs to `jakarta.persistence`, though the injection mechanism is handled by Spring.
- `@Transactional` in the example belongs to `org.springframework.transaction.annotation.Transactional`, not the EJB annotation.
- Spring Boot can auto-configure `EntityManagerFactory`, `DataSource`, and the JPA provider from dependencies and application configuration; many projects do not need to write `persistence.xml`.
- In configurations with multiple `EntityManagerFactory` beans, selecting the right persistence unit/`EntityManagerFactory` and transaction manager must be configured explicitly.

With Spring using proxy-based transactions, calling a `@Transactional` method from another method **within the same instance** may bypass the transaction proxy. If a transaction is not established as expected, the error during JPA operations is a consequence of how the call was made, not necessarily a `@PersistenceContext` failure.

Spring Data JPA offers a more convenient repository layer while still using the JPA provider underneath. Injecting `EntityManager` directly makes sense when you need JPQL, Criteria, dynamic queries, or intentional persistence context management.

## 11. Distinguishing `@PersistenceContext` and `@PersistenceUnit`

Two annotations are easily confused because of their similar names:

| Annotation | Object Typically Injected | Role |
|---|---|---|
| `@PersistenceContext` | `EntityManager` | Operates against an environment-managed persistence context |
| `@PersistenceUnit` | `EntityManagerFactory` | Accesses the persistence unit's factory; can create `EntityManager` in an appropriate model |

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceUnit;

public class ExampleComponent {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    @PersistenceUnit(unitName = "libraryPU")
    private EntityManagerFactory emf;
}
```

When using `@PersistenceContext`, the container owns the lifecycle of the container-managed `EntityManager`. When **the application creates** an `EntityManager` itself via `emf.createEntityManager()`, that instance is an **application-managed entity manager**; the application must close it and manage transactions according to the active model.

This is a difference in resource ownership and lifecycle, not merely syntax.

### Do Not Manually Close an Injected `EntityManager`

Do not write:

```java
@PersistenceContext(unitName = "libraryPU")
private EntityManager em;

public void doWork() {
    // ...
    em.close(); // Incorrect for a container-managed EntityManager.
}
```

The container manages the injected resource and handles its lifecycle appropriately. In a managed environment, manually creating/closing entity managers can also break context participation and transaction propagation if done improperly.

### Do Not Manually Use `EntityTransaction` for a JTA Entity Manager

The following snippet fits some Java SE programs using a resource-local `EntityManager`, **not** the default transaction pattern in Jakarta EE JTA:

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();
    // ...
    em.getTransaction().commit();
} finally {
    em.close();
}
```

If the persistence unit is configured for JTA and the entity manager is container-managed, let EJB transactions, JTA, or the framework's transaction infrastructure coordinate it.

## 12. Lifecycle and Concurrency Safety

Some managed classes can be long-lived, even application-scoped, but that **does not mean** a single persistence context is kept for the entire lifetime of the class.

In the transaction-scoped model, the container/framework can inject a stable proxy. Each thread or transaction is routed to the appropriate entity manager/persistence context. **Actual `EntityManager` instances and managed entities must not be treated as thread-safe objects to share arbitrarily across threads.**

For instance, an `@ApplicationScoped` bean or Spring singleton service can hold an infrastructure-injected `EntityManager` field, but should not:

- Store a self-created `EntityManager` instance in a `static` variable and call it concurrently from multiple threads.
- Keep managed entities as global state shared across independent HTTP requests.
- Pass an entity manager participating in a transaction to a manually spawned thread and keep using it.
- Treat an entity read in a prior transaction as automatically managed in a later transaction.

To avoid confusion, treat an injected `EntityManager` field as an **entry point** to the environment-managed persistence service, while the actual data context depends on the transaction and context scope.

## 13. Common Errors and How to Identify Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `em` field is `null` | Component was created with `new`, bypassing injection; component type not supported by runtime | Let container/framework create the component and verify injection config |
| Persistence unit not found | Wrong `unitName` or unit config not loaded into runtime | Match `libraryPU` name against persistence unit declaration; check packaging/deployment |
| `DataSource` not found | Mismatched JNDI name; datasource not configured | Check JDBC resource in runtime and `<jta-data-source>` name |
| No transaction during write | Method called outside transaction boundary; interceptor/proxy not triggered | Set up EJB/JTA/Spring transactions properly |
| `TransactionRequiredException` | Operation requires a transaction, but none is currently active | Place operation inside a managed transaction |
| Error when calling `em.close()` | Attempting to close a container-managed entity manager | Remove manual close; let container manage it |
| Entity changes not saved | Entity is detached, transaction rolled back, or context unsynchronized | Check entity state, transaction, `merge`/reload, and synchronization mode |
| Accessing lazy relationship fails | Entity is outside the required persistence context | Load needed data inside transaction using fetch join/entity graph/DTO |
| Same key but Java objects are not identical | Loads occurred in different persistence contexts | Compare business/primary identifiers by design rather than relying on `==` |
| Multiple units configured, wrong data accessed | Injection selected wrong persistence unit or transaction manager | Specify `unitName` and verify infrastructure links the right datasource |

### Error Example: Creating a Service Manually with `new`

```java
BookService service = new BookService();
service.createBook("JPA");
```

If `BookService` is the EJB from the example above, this call creates an ordinary Java object, bypassing the container. The `em` field is not injected and EJB transactions are not established. Clients must obtain the EJB reference via a container-supported mechanism, such as injection into another managed component.

### Error Example: Treating a Detached Entity as Managed

Suppose `findBook` was called in transaction A, returned a `Book`, and the caller kept that object and modified it in transaction B without bringing it into B's persistence context. Simply modifying a Java object does not force the provider to update the DB.

One way to handle this in transaction B is reloading:

```java
@Stateless
public class BookUpdater {
    @PersistenceContext(unitName = "libraryPU")
    private EntityManager em;

    public void updateTitle(Long id, String newTitle) {
        Book managed = em.find(Book.class, id);
        if (managed == null) {
            throw new IllegalArgumentException("Book not found");
        }
        managed.rename(newTitle);
    }
}
```

This pattern also lets you explicitly decide what to read, lock, and version-check inside the update transaction.

## 14. Complete Flow Example: Two Calls, Two Transactions

Suppose an application receives two separate HTTP requests to create a book and then rename it. At the persistence tier, the two calls are handled as follows:

```text
HTTP Request 1
  -> Container calls BookService.createBook("JPA")
  -> JTA Transaction T1
  -> @PersistenceContext accesses context C1 of libraryPU
  -> persist(Book)
  -> provider INSERTs and transaction commits
  -> context C1 ends

HTTP Request 2
  -> Container calls BookService.renameBook(id, "Jakarta Persistence")
  -> JTA Transaction T2
  -> @PersistenceContext accesses context C2 of libraryPU
  -> find(Book, id), then rename(...)
  -> provider UPDATEs and transaction commits
  -> context C2 ends
```

Across both requests, business code can use the same `em` field of `BookService`. Yet **C1** and **C2** are different persistence contexts. The context existing in T1 does not create a "global entity memory" surviving across T2.

In each transaction, the provider tracks managed entities, checks `@Version` when needed, and synchronizes SQL. If a transaction fails, the container/transaction manager handles rollback per applicable rules. Organized this way, the service focuses on business logic; the container manages lifecycle and transactions; and the provider executes ORM work.

## 15. When Should You Inject `EntityManager` Directly?

Direct injection usually makes sense when a service needs finer control over queries or the persistence context than a pre-built repository layer provides. For example:

- Writing dynamic JPQL or Criteria API queries across many filters.
- Calling `flush()` at an intentional point inside a transaction.
- Using `lock()` with standard lock modes to address concurrency requirements.
- Querying with entity graphs, projections, pagination, and bulk queries.
- Using `detach()`, `clear()`, `refresh()`, and `merge()` when managing entity state explicitly.

However, injecting `EntityManager` does not automatically make transaction boundaries, lazy loading, or query performance correct. Those decisions remain the application's design responsibility. For Spring Data JPA applications, you can start with repositories and use `EntityManager` directly only where needed.

## 16. Self-Check Questions

1. **What does `@PersistenceContext(unitName = "libraryPU")` select?** It references the persistence unit named `libraryPU` and asks the managed environment to supply an `EntityManager` associated with that unit.
2. **Does an injected `EntityManager` field correspond to a single permanent context?** No. With the default transaction-scoped context, the context is normally bound to the active transaction.
3. **Who calls `begin()`, `commit()`, and `close()` in the `@Stateless` + `@PersistenceContext` pattern?** The container/transaction manager coordinates transactions and the managed entity manager's lifecycle; business methods neither close it nor use `EntityTransaction` themselves.
4. **Why can `em.find(...)` followed by editing a property generate an `UPDATE`?** Because the entity is managed, so the provider can detect changes and synchronize them on flush/commit.
5. **What is the main difference between `TRANSACTION` and `EXTENDED`?** A transaction-scoped context is bound to a transaction; an extended context is maintained across a stateful conversation and can span multiple transactions.
6. **Why does `new BookService()` cause injection to fail?** Because it bypasses the container's instantiation and injection processing.
7. **What does `@PersistenceUnit` inject compared to `@PersistenceContext`?** The first injects `EntityManagerFactory`; the second injects an environment-managed `EntityManager`.
8. **Is `flush()` the same as `commit()`?** No. Flush synchronizes changes within the transaction; commit confirms the transaction's outcome.

## Conclusion

`@PersistenceContext` is the mechanism connecting business code with a **container-managed `EntityManager`** in JPA architecture. It lets components work with entities through a standard API, while the container/framework handles injection and transaction coordination, and the provider handles persistence context, mapping, and SQL.

Mastering the differences between **persistence unit**, **`EntityManager`**, **persistence context**, and **transaction** is key to using this annotation correctly. For most CRUD logic, use the default transaction-scoped context, define clear transaction boundaries, and let the managed environment own the injected entity manager's lifecycle. Switch to extended or unsynchronized contexts only when the problem genuinely requires their advanced semantics.
