# Resource-Local Transactions and JTA Integration

## 1. Why Does Transaction Management Directly Affect Hibernate?

Hibernate ORM maps Java objects to relational data, yet whether a change becomes durable data depends not only on `persist()`, `merge()`, `remove()`, or dirty checking. Those operations must also sit inside an appropriate **transaction boundary**.

Consider an e-wallet system transferring 500,000 VND from account A to account B:

```text
             Transfer request
                      │
                      ▼
                BEGIN TRANSACTION
                      │
                 ┌────┴────┐
                 ▼         ▼
          Account A     Account B
          -500.000      +500.000
                 │         │
                 └────┬────┘
                      ▼
                  FLUSH SQL
                      │
              ┌───────┴────────┐
              │                │
           Success           Error
              │                │
            COMMIT          ROLLBACK
              │                │
              ▼                ▼
        Both changes        No changes
        are confirmed       are committed
```

If the two writes happen in two independent transactions, the system can debit A yet fail when crediting B. An ORM cannot fix a poorly designed transaction boundary on its own.

In the Hibernate/Jakarta Persistence ecosystem, two transaction coordination models are commonly used:

- **Resource-local transaction:** the application directly controls transactions bound to the persistence/JDBC resource of a single persistence unit or session.
- **JTA transaction (Jakarta Transactions):** an external transaction manager coordinates the transaction boundary, and Hibernate enlists/participates in that transaction. JTA can coordinate multiple resources when properly configured.

Both approaches can guarantee atomicity for changes within **a single database**. JTA is not inherently "better" than resource-local; the choice depends on resources, runtime, coordination needs, and ownership responsibilities.

## 2. Understanding the Layers: Hibernate, JPA, JDBC, and Transaction Manager

A common write path:

```text
Application service
       │
       ├── Transaction boundary
       │     ├── Resource-local: EntityTransaction / JDBC
       │     └── JTA: transaction manager / interceptor
       │
       ▼
EntityManager (JPA) or Session (Hibernate)
       │
       ├── Persistence context / dirty checking
       ├── SQL generation
       └── Flush
             │
             ▼
       JDBC Connection(s)
             │
             ▼
       Relational database
```

The **persistence context** tracks entities, while the **transaction** determines the unit of commit/rollback. An entity can be managed while SQL has not yet been flushed. An SQL statement can be flushed into a transaction without being committed. When a transaction rolls back, the database undoes uncommitted changes, whereas Java object fields may still retain values modified in memory.

Definitions of easily confused terms:

| Term | Role |
|---|---|
| `Session` | Native Hibernate API managing the persistence context and connections/transactions per configuration |
| `EntityManager` | Jakarta Persistence (JPA) API, with Hibernate acting as provider |
| `EntityTransaction` | API for controlling resource-local transactions of an `EntityManager` |
| `UserTransaction` | JTA API for code permitted to control transactions programmatically |
| `TransactionManager` | Internal/runtime JTA service coordinating transactions and resources |
| `DataSource` | Source creating JDBC connections; enlistment/XA capability depends on configuration |
| `XAResource` | Interface for resources participating in the XA distributed transaction protocol |
| `flush()` | Synchronizes pending persistence context changes into SQL within the transaction |
| `commit()` | Confirms the transaction succeeded |
| `rollback()` | Cancels uncommitted changes belonging to the transaction |
| `@Transactional` | Declarative transaction directive/interceptor depending on framework; check exact package and runtime |

Several terms share the word "transaction" yet belong to **different layers**. For example, Hibernate's `org.hibernate.Transaction` is Hibernate's transaction facade; it is not synonymous with Jakarta's `jakarta.transaction.Transaction`.

## 3. Comparing Resource-Local and JTA

| Criterion | Resource-Local | JTA |
|---|---|---|
| Who manages the transaction | Application code / local transaction manager | JTA transaction manager of container/runtime/framework |
| JPA `persistence.xml` | `transaction-type="RESOURCE_LOCAL"` | `transaction-type="JTA"` |
| Direct JPA API | `em.getTransaction().begin()/commit()/rollback()` | Do not use `em.getTransaction()` for control |
| Control API | `EntityTransaction`, or Hibernate native transaction | JTA interceptor, `UserTransaction`, framework JTA transaction manager |
| Typical scope | Single persistence unit / JDBC transaction | One or more enlisted resources |
| Coordinating multiple JDBC resources | No default distributed transaction coordinator | Supported when transaction manager/resources are properly configured |
| XA / two-phase commit | Not a default feature | Available with multiple XA resources; does not happen automatically |
| Common runtimes | Java SE, Spring single-datasource applications | Jakarta EE server, Narayana/Atomikos, or JTA-integrated runtimes |
| Connection management | Hibernate/JPA manages the unit's JDBC connection; local transaction | Transaction manager and pool manage enlistment/connections per JTA |
| Common mistake | Opening multiple local transactions and assuming one commit | Using non-XA datasources and assuming multi-DB atomicity |

**Quick selection rule:** an application that only needs Hibernate to work with a single database and has no need to coordinate multiple transactional resources is usually well served by resource-local or a framework's local transaction manager. JTA is useful when the infrastructure already provides JTA or when a single transaction must coordinate multiple enlistment-capable resources by design.

## 4. What Is a Resource-Local Transaction?

A resource-local transaction is controlled at the local persistence resource layer, usually tied to a single JDBC connection for the unit of work. With Jakarta Persistence:

```java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    // find, persist, modify managed entities...
    tx.commit();
} catch (RuntimeException | Error failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
```

Here the application is explicitly responsible for:

1. Opening an `EntityManager` or `Session` with an appropriate lifecycle.
2. Starting the transaction.
3. Executing the business operation.
4. Committing on success; rolling back on failure.
5. Closing the resource it created.

`EntityTransaction` is valid only for resource-local persistence units. If the `EntityManager` belongs to a JTA persistence unit, calling `getTransaction()` to begin/commit can throw `IllegalStateException` per the JPA contract.

### 4.1. One Transaction Can Span Multiple Entities in the Same Database

"Resource-local" does not mean updating only one table or one entity. A single JDBC transaction on one database can `UPDATE` multiple tables, `INSERT` multiple rows, and keep them atomic.

Example:

```text
EntityManager (RESOURCE_LOCAL)
       │
       ├── UPDATE accounts SET balance = ...
       ├── UPDATE accounts SET balance = ...
       └── INSERT transfer_records(...)
       │
       ▼
  Same database JDBC transaction
       ├── COMMIT all
       └── ROLLBACK all
```

What is **not included out of the box** is a unified transaction coordinator to roll back *independent* connections to two databases or two local persistence units simultaneously. Placing them in the same Java method does not make two separate commits atomic together.

## 5. Configuring a Resource-Local Persistence Unit

An example `META-INF/persistence.xml` using Jakarta Persistence 3.1 with Hibernate as provider:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="library-local"
                      transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>com.example.library.Book</class>
        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/library"/>
            <property name="hibernate.hbm2ddl.auto"
                      value="validate"/>
            <property name="hibernate.show_sql"
                      value="false"/>
        </properties>
    </persistence-unit>
</persistence>
```

Credentials and production datasource settings should be supplied through a configuration system or secret manager rather than hard-coded in source. This example illustrates properties and transaction type, not a complete deployment configuration. Driver, URL, connection pool, Hibernate/JPA versions, and schema must match the target environment.

For resource-local, you can configure a non-JTA `DataSource` instead of putting the JDBC URL/driver directly in the persistence unit. If the container provides a non-JTA datasource:

```xml
<persistence-unit name="library-local"
                  transaction-type="RESOURCE_LOCAL">
    <non-jta-data-source>java:comp/env/jdbc/LibraryLocalDS</non-jta-data-source>
</persistence-unit>
```

JNDI names and datasource declarations depend on the runtime. Do not mix a datasource managed/enlisted in JTA with a resource-local persistence unit without understanding provider semantics and requirements.

## 6. Complete Resource-Local Example via EntityManager

Suppose a `Book` entity has a `rename()` method and `@Version` mapping:

```java
package com.example.library;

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

    @Column(nullable = false)
    private String title;

    @Version
    private Long version;

    protected Book() {}

    public Book(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = title;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Long getVersion() { return version; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle;
    }
}
```

A service managing `EntityManager` itself:

```java
package com.example.library;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.util.Objects;

public final class BookService {
    private final EntityManagerFactory emf;

    public BookService(EntityManagerFactory emf) {
        this.emf = Objects.requireNonNull(emf);
    }

    public void renameBook(Long bookId, String newTitle) {
        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();
            try {
                Book book = em.find(Book.class, bookId);
                if (book == null) {
                    throw new IllegalArgumentException(
                            "Book not found: " + bookId);
                }
                book.rename(newTitle);
                tx.commit();
            } catch (RuntimeException | Error failure) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            }
        } finally {
            em.close();
        }
    }
}
```

In Java SE:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public final class Main {
    public static void main(String[] args) {
        try (EntityManagerFactory emf =
                     Persistence.createEntityManagerFactory(
                             "library-local")) {
            BookService service = new BookService(emf);
            service.renameBook(42L, "Advanced Hibernate");
        }
    }
}
```

The example uses a Jakarta Persistence API version supporting `EntityManagerFactory` in try-with-resources; you can also call `emf.close()` in `finally` for older lifecycle compatibility. Never create/close the factory per request: `EntityManagerFactory` is expensive to initialize and usually lives for the application's lifetime. Conversely, `EntityManager` is **not** meant to be arbitrarily shared across threads.

The key point is that **commit and rollback are controlled by `BookService` itself**. After `em.close()`, the loaded `Book` is no longer managed by that `EntityManager`. Modifications made to the detached `Book` afterward will not be flushed automatically.

## 7. Resource-Local with Native Hibernate Session

When using native Hibernate, `org.hibernate.Session` and `org.hibernate.Transaction` provide the transaction API:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public void createBook(SessionFactory factory, String title) {
    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Book book = new Book(title);
            session.persist(book);

            tx.commit();
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        }
    }
}
```

With a JDBC/resource-local transaction coordinator, `session.beginTransaction()` controls the corresponding connection's transaction. Hibernate can also coordinate with JTA when the transaction coordinator is configured for JTA; **do not infer** from the `session.beginTransaction()` syntax that every `Session` is always resource-local.

### 7.1. Do Not Share a Session Across Requests or Threads

A `SessionFactory` is normally long-lived and shared, whereas `Session` is not designed for concurrent sharing across threads. With resource-local, the standard pattern is one `Session` and one transaction per unit of work:

```text
SessionFactory (application scope)
       │
       ├── Request A → Session A + Transaction A
       ├── Request B → Session B + Transaction B
       └── Background job → Session C + Transaction C
```

Do not open a transaction and hold it while a user interacts with a screen; locks, connections, and snapshots may be held far too long.

## 8. Flush Is Not Commit: True for Both Models

Hibernate tracks changes on managed entities and usually schedules SQL at flush time:

```java
Book book = em.find(Book.class, 42L);
book.rename("New Title");

em.flush();
// SQL UPDATE may have executed.
// The transaction has not committed yet.
```

Distinguish:

| Action | Effect |
|---|---|
| `persist(entity)` | Puts a new entity into managed lifecycle and schedules row creation; IDENTITY may require early INSERT for key generation |
| Modify managed entity | Changes state in memory; dirty checking determines updates at flush |
| `flush()` | Pushes pending SQL down to the database within the transaction |
| `commit()` | Confirms the transaction; provider may flush before committing |
| `rollback()` | Reverts uncommitted SQL within the transaction scope |
| `clear()` | Evicts managed entities from the persistence context; does not roll back already-flushed SQL |

Example:

```text
BEGIN
  Book.title = "B"
  FLUSH → UPDATE books SET title='B' ...
  ROLLBACK → database returns to title='A'
```

After rollback, the Java object may still hold title `B` in memory. Never reuse a persistence context that encountered a transaction failure expecting Hibernate to automatically "undo" all Java fields. In normal workflows, roll back, close/discard the broken session, and use a new transaction/session to re-read data.

A JPQL/HQL query or other action may trigger an early auto-flush depending on flush mode. Therefore, never assume "no explicit `flush` was called, so definitely no SQL ran."

## 9. Exceptions, Rollback, and Resource Lifecycle

Failures can occur during:

- Command validation or domain method invocation.
- SQL flush: not-null, unique, foreign key, or check constraints.
- Connection acquisition, timeout, deadlock, network failure.
- Optimistic locking when entity version no longer matches.
- Transaction commit, even when an earlier flush reported no errors.

With resource-local, the application is responsible for rolling back within the open transaction. Do not wrap only `persist()` in a `try-catch`; wrap `commit()` too because Hibernate may flush there.

A handling pattern:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();
try {
    performBusinessOperation(em);
    tx.commit();
} catch (RuntimeException | Error error) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            error.addSuppressed(rollbackError);
        }
    }
    throw error;
}
```

If `commit()` fails at the network layer after the database has processed it, the client sometimes cannot tell whether the transaction committed or not (*uncertain outcome*). Never auto-retry a non-idempotent command merely upon seeing an exception; you could create duplicate transactions. Use business/idempotency keys, status re-reads, and domain-level reconciliation.

In JTA, rollback is usually decided by the transaction manager/interceptor, yet the application must still report errors properly and define its rollback-only policy. This is covered in the JTA sections.

## 10. Who Owns the JDBC Connection in Resource-Local?

JPA/Hibernate typically borrows connections from a pool or `DataSource` and manages usage via `Session`/`EntityManager`. A resource-local transaction normally commits/rolls back on the associated JDBC resource.

An architectural mistake:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Book book = em.find(Book.class, 42L);
book.rename("A");

try (Connection other = dataSource.getConnection()) {
    // If this is an independent connection outside the same transaction,
    // this INSERT may commit/roll back under a different boundary.
    insertAuditRow(other);
}

tx.commit();
```

Do not assume every `Connection` obtained from the same pool automatically joins the resource-local transaction managed by JPA. With an independent connection, `autoCommit` and separate commit boundaries can break atomicity.

If direct JDBC is needed within the same unit of work, you can:

- Use Hibernate's `Session.doWork()/doReturningWork()` to operate on the connection bound to that Session inside the active transaction boundary.
- Use a framework transaction manager that supports sharing the same connection/resource in a local transaction.
- Avoid mixing multiple persistence frameworks/connection APIs in one method without an explicit transaction synchronization mechanism.

Hibernate example:

```java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Book book = session.get(Book.class, 42L);
        book.rename("A");

        session.doWork(connection -> {
            try (PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO audit_events(event_type) VALUES (?)")) {
                ps.setString(1, "BOOK_RENAMED");
                ps.executeUpdate();
            }
        });

        tx.commit();
    } catch (RuntimeException | Error error) {
        if (tx.isActive()) tx.rollback();
        throw error;
    }
}
```

This snippet assumes the `audit_events` table exists, `PreparedStatement` is imported, and Hibernate uses a connection participating in the local transaction. Never call `connection.commit()` or `connection.close()` inside a `doWork()` callback; Hibernate manages the connection lifecycle.

## 11. What Is JTA in Hibernate Architecture?

**JTA (Jakarta Transactions)** provides a runtime transaction coordination API and model. A JTA transaction can be started and ended by a container, interceptor, framework, or code authorized to use `UserTransaction`.

Hibernate configured with a JTA coordinator **participates** in the transaction driven by the JTA transaction manager, rather than having the application manually drive each connection via `EntityTransaction`.

```text
                  Application / CDI / EJB / Spring
                                │
                      Transaction interceptor
                                │
                                ▼
                        JTA Transaction Manager
                          /       │       \
                         /        │        \
                Hibernate/JPA   JDBC DS     JMS/XA
                    │             │          │
                    ▼             ▼          ▼
                ORM SQL      Direct SQL    Message
                         \      │         /
                          \     │        /
                       same JTA transaction
                        when properly enlisted
                                │
                          COMMIT/ROLLBACK
```

JTA is a **coordination protocol and API**, not a new database or a Hibernate cache. Details such as transaction timeout, synchronization, enlistment, XA, and recovery are determined by the transaction manager and actual resources.

### 11.1. JTA Does Not Mean You Must Use Multiple Databases

JTA can still manage a single database. When only one resource is enlisted, the manager can often commit more simply without full two-phase commit. JTA is useful even if you merely want unified container-managed transaction demarcation.

### 11.2. JTA Does Not Make Arbitrary Operations Atomic

If a JTA method invokes:

```text
UPDATE database
HTTP POST to payment gateway
COMMIT JTA
```

a standard HTTP POST is **not** an XA resource coordinated by the transaction manager. If the HTTP call succeeds yet the DB rolls back, JTA has no way to automatically "recall" the HTTP request. You need patterns like transactional outbox, idempotency, sagas, or compensation according to business requirements.

## 12. Configuring a JTA Persistence Unit

With Jakarta Persistence, declare JTA and a runtime-managed datasource:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="library-jta"
                      transaction-type="JTA">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <jta-data-source>java:comp/env/jdbc/LibraryJtaDS</jta-data-source>
        <class>com.example.library.Book</class>
        <properties>
            <property name="hibernate.hbm2ddl.auto"
                      value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
```

Here `java:comp/env/jdbc/LibraryJtaDS` is just a JNDI example. The actual container must supply a datasource with that name integrated with the transaction manager. Outside a Jakarta EE container, you must configure an appropriate JTA provider and Hibernate JTA platform.

Be sure to distinguish:

- **JTA-aware DataSource:** a pool/container capable of participating in a JTA transaction via a supported mechanism.
- **XA DataSource:** a JDBC resource supporting the XA protocol to participate in distributed two-phase commit when properly configured.

The two concepts are related but not synonymous. A JTA transaction with a single non-XA datasource may be supported by some runtimes through one-phase/local enlistment, yet you must never conclude that two non-XA datasources get distributed atomic commit.

### 12.1. Hibernate JTA Coordinator and JtaPlatform

In native Hibernate bootstrapping, a JTA-compatible coordinator is typically configured via a setting such as:

```properties
hibernate.transaction.coordinator_class=jta
```

Hibernate needs to know how to locate the runtime's transaction manager, user transaction, and synchronization hooks. This is integrated through an appropriate `JtaPlatform`, which may be auto-detected by the container/provider or explicitly configured, for example with:

```properties
hibernate.transaction.jta.platform=...JtaPlatformImplementation...
```

The value containing `...` is a **placeholder**, not a valid class you can copy and run. The exact class name or integration depends on Hibernate version, application server, and transaction manager (such as Narayana or Atomikos). Do not merely add `coordinator_class=jta` and assume the runtime magically supplies a working transaction manager.

When creating an `EntityManagerFactory` via a Jakarta EE container, platform/enlistment details are usually handled by the integration. When bootstrapping manually in Java SE, the implementer must ensure the JTA manager is initialized, datasources are compatible, Hibernate resolves the right platform, and transaction boundaries are created properly.

## 13. Container-Managed JTA: Recommended Model in Jakarta EE

In an environment with CDI/Jakarta Transactions interceptors, an application can declare transactions at the service boundary:

```java
package com.example.library.service;

import com.example.library.Book;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class BookCommandService {
    @PersistenceContext(unitName = "library-jta")
    private EntityManager em;

    @Transactional(Transactional.TxType.REQUIRED)
    public void renameBook(Long bookId, String newTitle) {
        Book book = em.find(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException(
                    "Book not found");
        }
        book.rename(newTitle);
        // Do not call em.getTransaction().commit().
        // Container/interceptor decides commit or rollback.
    }
}
```

This is `jakarta.transaction.Transactional`, not Spring's annotation of the same name. A matching CDI/JTA runtime is required for the interceptor to actually start/join transactions. Running a plain Java SE class with the annotation and no interceptor causes the annotation to do nothing.

With `TxType.REQUIRED`:

- If the caller already has a JTA transaction, the method joins it.
- If no transaction exists, the interceptor starts one for the method.
- When the method completes normally and it is the boundary that created the transaction, the manager commits.
- If an exception matching rollback rules occurs, the transaction may be marked rollback-only and rolled back.

`jakarta.transaction.Transactional` rollback rules can be customized via `rollbackOn`/`dontRollbackOn`. By default, runtime exceptions normally lead to rollback, while checked exceptions depend on specific rules; never assume all Java exceptions roll back identically across all frameworks.

### 13.1. Do Not Use EntityTransaction Here

Incorrect pattern for a JTA persistence unit:

```java
@PersistenceContext(unitName = "library-jta")
EntityManager em;

@Transactional
public void wrong() {
    em.getTransaction().begin(); // Invalid on a JTA EntityManager.
    // ...
    em.getTransaction().commit();
}
```

The container's transaction manager is the owner. Calling `EntityManager.getTransaction()` on a JTA `EntityManager` is not a valid control path per JPA.

### 13.2. Container-Managed EntityManager Also Has an Owner

`@PersistenceContext` usually injects a container-owned proxy/`EntityManager`. Do not call `em.close()` after every method. The runtime manages when the PC and resources are created/closed; the application must still avoid holding references to managed entities across inappropriate boundaries.

## 14. JTA with UserTransaction: When Is Manual Control Allowed?

Some runtimes support **bean-managed transactions** or code authorized to access `jakarta.transaction.UserTransaction`:

```java
import jakarta.annotation.Resource;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnit;
import jakarta.transaction.UserTransaction;

@ApplicationScoped
public class ProgrammaticJtaBookService {
    @Resource
    private UserTransaction userTransaction;

    @PersistenceUnit(unitName = "library-jta")
    private EntityManagerFactory emf;

    public void createBook(String title) {
        EntityManager em = emf.createEntityManager();
        boolean began = false;
        try {
            userTransaction.begin();
            began = true;

            em.joinTransaction();
            em.persist(new Book(title));

            userTransaction.commit();
            began = false;
        } catch (Exception failure) {
            if (began) {
                try {
                    userTransaction.rollback();
                } catch (Exception rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw new IllegalStateException(
                    "Failed to complete JTA transaction", failure);
        } finally {
            em.close();
        }
    }
}
```

This example demonstrates the programmatic pattern and must run inside a **runtime context that permits `UserTransaction`**. Specifically, do not manually begin/commit inside a method whose transaction is already container-managed via CMT/`@Transactional` interceptor or in contexts where the specification forbids it.

Notes:

- `UserTransaction.begin()/commit()/rollback()` are **JTA manager** operations, not `EntityTransaction`.
- `em.joinTransaction()` requires the `EntityManager` to be JTA-configured and an appropriate active transaction to exist; with synchronized container-managed `EntityManager` instances, joining is usually automatic.
- An application-created `EntityManager` should be closed by the application, whereas an injected container-managed `EntityManagerFactory` must not be closed.
- After a commit failure, the transaction state may no longer be active; rollback may fail and the secondary exception should be recorded rather than masking the original cause.
- Different containers may provide injection via alternative annotations/mechanisms; use the API and permissions appropriate for your environment.

In normal JTA services, **declarative transactions** at application boundaries are usually easier to maintain than programmatic code. Use `UserTransaction` only when there is a clear reason, such as specialized bean-managed workflows.

## 15. EntityManager.joinTransaction() and Enlistment

Two related yet distinct actions:

1. **Persistence context joining the transaction:** the JPA `EntityManager` joins the active JTA transaction so Hibernate synchronizes state at the right time.
2. **JDBC resource enlistment:** the datasource connection/resource is recognized by and bound to the transaction manager; with XA, an `XAResource` participates in the protocol.

Calling `joinTransaction()` does not automatically give your application XA 2PC; the datasource, pool, and transaction manager still must be properly configured.

Diagram:

```text
JTA manager already executed BEGIN
        │
        ├── EntityManager.joinTransaction() (when needed)
        │            │
        │            ▼
        │       Hibernate Session
        │            │
        │       DataSource → Connection
        │            │
        └──────── ENLIST ─────────► JTA transaction
                                     │
                                flush SQL
                                     │
                               COMMIT/ROLLBACK
```

With a resource-local `EntityManager`, calling `joinTransaction()` does not convert it into a JTA `EntityManager`. Transaction type and coordinator must be selected at bootstrap; you cannot switch a persistence unit via a single API call.

### 15.1. Can a Query Run Outside a JTA Transaction?

Depending on provider, query type, and environment, read operations may be allowed outside a transaction, whereas write/flush operations require an active transaction. Some connections/JTA datasources enforce an active transaction for all access; loading outside a transaction also affects PC lifecycle and consistency.

Do not build multi-step business operations relying on isolated SELECTs and UPDATEs "automatically sharing a transaction." Define intentional boundaries at the service layer.

## 16. How Does a Single-Resource JTA Transaction Differ from Multi-Resource?

Three scenarios are often conflated:

### 16.1. One Database, Managed Connection

```text
JTA Transaction T
    └── Database A
         ├── UPDATE table_1
         └── INSERT table_2
    → commit or roll back as one resource
```

The JTA manager can apply a one-phase commit optimization when appropriate, avoiding distributed two-phase commit for a single resource.

### 16.2. Two XA Resources

```text
JTA Transaction T
    ├── XA Database A
    └── XA Database B
          │
          ▼
    Two-phase commit (when needed and supported)
       Phase 1: PREPARE
       Phase 2: COMMIT or ROLLBACK
```

The transaction manager coordinates enlisted resources, requiring durable logs/recovery and handling in-doubt transactions after crashes. Cross-resource atomic commit depends on XA drivers, datasources, the transaction manager, and application error handling.

### 16.3. Two Local/Non-XA Resources Placed in the Same Method

```text
Service method
    ├── Database A via local Connection A
    └── Database B via local Connection B
        │
        ▼
    No automatic distributed atomicity
```

Some transaction managers support *last resource commit optimization* or best-effort one-phase for a single non-XA resource, though this brings trade-offs and recovery risks. Do not treat it as equivalent to XA 2PC in all cases.

**Conclusion:** JTA is a coordination tool; **distributed atomicity requires compatible resources and protocols**, not merely a transaction annotation.

## 17. How Much Should You Know About XA and Two-Phase Commit?

XA (eXtended Architecture) lets multiple resources expose a distributed transaction interface to a transaction manager. Two-phase commit (2PC) conceptually consists of:

**Phase 1 — Prepare**

The manager asks all enlisted XA resources to prepare to commit, recording whether each can commit or not.

**Phase 2 — Decision**

If all resources report ready, the manager decides to commit; if any resource cannot prepare, the manager decides to roll back, barring special failure cases that may produce heuristic/in-doubt outcomes.

```text
             Transaction Manager
              /             \
             ▼               ▼
        XA Database A    XA Database B
             │               │
         PREPARE           PREPARE
             │               │
           YES              YES
              \              /
               ▼            ▼
                 COMMIT
              /            \
             ▼              ▼
        A commits        B commits
```

XA solves atomic commit under suitable conditions, yet brings:

- Drivers, pools, and resources must support and be properly configured for XA.
- The transaction manager must store durable transaction logs for recovery.
- Additional network round trips, lock duration, and prepare/commit overhead.
- Crashes mid-protocol require recovery mechanisms; applications can encounter complex errors or uncertain states.
- Not all external services (REST, email, object storage, payment gateways) are XA resources.

If only one database is needed, configuring XA for every transaction may not justify the overhead. When multiple databases truly require atomicity, evaluate infrastructure and operational cost rather than merely changing code from `EntityTransaction` to `@Transactional`.

## 18. Using JTA with a Database and a Message Broker

A business operation may both:

1. Persist an `Order` in the DB.
2. Send an `OrderCreated` message via a message broker/JMS.

With JTA and a properly XA-configured JMS resource, both can join the same transaction:

```text
JTA T
    ├── Hibernate/JPA → INSERT orders
    └── JMS XA session → send OrderCreated
            │
            ▼
      JTA coordinator
      COMMIT or ROLLBACK both
```

However, if the message client is non-XA or sends HTTP to Kafka/REST via a library outside enlistment, message delivery can succeed even when the DB rolls back.

In microservices architectures, many teams choose the **transactional outbox**:

```text
Local DB transaction:
    ├── INSERT orders
    └── INSERT outbox_events
          │
          ▼
        COMMIT
          │
          ▼
 Outbox relay reads committed events
          │
          ▼
      Publish to broker
          │
          ▼
     Mark event delivered
```

Outbox does not guarantee absolute once-only publishing at every layer; the relay may retry after failures, so consumers need idempotency/deduplication. Still, it avoids requiring XA between the DB and broker in many architectures. JTA/2PC and outbox solve the same problem space with different trade-offs; neither is universally right for every system.

## 19. Spring Framework and Local Transactions

In Spring, `@Transactional` normally defines transactions declaratively without manually calling `EntityTransaction`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookService {
    private final BookRepository repository;

    public BookService(BookRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(Long id, String title) {
        Book book = repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Not found"));
        book.rename(title);
        // Spring transaction manager commits/rolls back.
    }
}
```

The example assumes `BookRepository` is a Spring Data JPA repository for `Book`. The annotation used is `org.springframework.transaction.annotation.Transactional`, **not** Jakarta Transactional.

If a Spring Boot application uses one database with Hibernate/JPA, it usually has a JPA-specific local transaction manager such as `JpaTransactionManager`. It drives the `EntityManager`/JDBC resource transaction within Spring's context. Business code must not simultaneously rely on Spring transaction management and manually call `em.getTransaction().begin()`.

### 19.1. JpaTransactionManager and DataSourceTransactionManager Are Not the Same

`JpaTransactionManager` specializes in integrating JPA `EntityManager` transactions and can coordinate JDBC access on the same `DataSource` when properly configured. `DataSourceTransactionManager` manages local JDBC transactions on a `DataSource`. Using an incompatible manager or two separate managers for two write paths will not automatically put them into the same physical transaction.

In an application mixing JPA and JDBC, verify that:

- JPA and JDBC use the same transaction-managed `DataSource`/connection properly bound by the framework.
- Business code never manually calls `Connection.commit()/setAutoCommit(true)`.
- Only one accurate transaction boundary governs that unit of work.
- Direct DB access libraries obtain connections via the framework mechanism rather than opening independent out-of-transaction connections.

## 20. Spring Integrating with JTA: Delegating Responsibility to the JTA Manager

Spring provides `JtaTransactionManager` to bridge `@Transactional` to the runtime's JTA transaction manager. When an application already runs on JTA, services can still follow the model:

```java
@Service
public class TransferService {
    @PersistenceContext(unitName = "payment-jta")
    private EntityManager em;

    @Transactional
    public void transfer(...) {
        // JPA operations via EntityManager already participating in JTA transaction.
    }
}
```

In this case, however, Spring's `@Transactional` must be configured to use a **JTA-capable PlatformTransactionManager**, and the `EntityManagerFactory`/datasources must have JTA configured in sync with that manager.

It is not enough to simply write:

```java
@Transactional
public void transfer(...) { ... }
```

and assume "we now have multi-DB XA transactions." Check the persistence unit type, JTA manager, `DataSource`, XA drivers, and resource enlistment.

### 20.1. Avoid Having Two Transaction Managers Both Assume They Own an Operation

An application with a local `JpaTransactionManager` for database A and a `JtaTransactionManager` for another system may define multiple transaction managers. If a method fails to specify the right manager, the framework may pick a default manager different from what the developer expected.

If a use case needs atomicity across JTA resources, every involved write path must join **the same JTA transaction**. Placing two transaction annotations on the same method will not make two managers coordinate automatically.

### 20.2. Spring @Transactional vs. Jakarta @Transactional

| Annotation | Namespace | Primarily Handled By |
|---|---|---|
| Spring `@Transactional` | `org.springframework.transaction.annotation.Transactional` | Spring transaction AOP/interceptor |
| Jakarta `@Transactional` | `jakarta.transaction.Transactional` | Jakarta Transactions/CDI interceptor; Spring may recognize certain configurations |

The two annotations differ in attributes and semantics, notably `propagation`, isolation, rollback rules, and runtime activation. When reading code, always check **imports**, not just the `@Transactional` name.

## 21. Propagation: REQUIRED, REQUIRES_NEW, and Practical Boundaries

One operation can invoke another:

```text
CheckoutService.placeOrder()
    ├── OrderService.persistOrder()
    └── AuditService.recordEvent()
```

Propagation decides whether the child method shares the caller's transaction or establishes a different boundary.

| Meaning | Jakarta TxType | Closest Spring Propagation |
|---|---|---|
| Join existing transaction, or create if none | `REQUIRED` | `REQUIRED` |
| Always run in a new transaction, suspending existing if any | `REQUIRES_NEW` | `REQUIRES_NEW` |
| Run only when a transaction already exists | `MANDATORY` | `MANDATORY` |
| Do not create transaction; join if present | `SUPPORTS` | `SUPPORTS` |
| Run outside transaction, suspending if present | `NOT_SUPPORTED` | `NOT_SUPPORTED` |
| Disallow execution if a transaction is active | `NEVER` | `NEVER` |

Jakarta `TxType` also has specific interceptor/exception rules; Spring adds options such as `NESTED` subject to support.

### 21.1. REQUIRES_NEW Can Break "All-or-Nothing"

If `recordEvent()` runs under `REQUIRES_NEW` and commits, and `placeOrder()` subsequently rolls back, the audit event can still exist even though the Order never committed:

```text
Outer T1: placeOrder()
     │
     ├── suspend T1
     ├── T2: recordEvent() → COMMIT
     └── resume T1 → ROLLBACK

Result: T2 committed independently.
```

This may be intentional for independent failure auditing, yet wrong if the event must strictly match committed Order state. Never use `REQUIRES_NEW` merely to "make sure logs get saved" while ignoring business consistency.

### 21.2. Nested Transactions Do Not Exist by Default in JTA

JTA normally does not provide nested transactions in the sense of JDBC local savepoints. Spring's `Propagation.NESTED` depends on the transaction manager and JDBC savepoint support; do not treat it as equivalent to `REQUIRES_NEW` or assume it works under JTA.

With resource-local JDBC, savepoints can help in certain workflows, yet Hibernate's persistence context will not automatically rewind to pre-savepoint state if a JDBC rollback-to-savepoint occurs behind the ORM's back. If partial rollback is needed, synchronize ORM state and define clear semantics.

### 21.3. Self-Invocation and Proxies

In Spring AOP proxy-based transactions, a `@Transactional` method called by another method in the same object via `this.someMethod()` may **bypass the proxy** and fail to activate new propagation. Design service boundaries and bean injection explicitly so annotations take effect.

## 22. Rollback-Only and Exceptions in JTA

In JTA, a transaction can be marked **rollback-only**. Once marked, the application cannot make the transaction commit successfully simply by catching an exception and continuing.

Example:

```text
JTA Transaction T
   ├── Hibernate flush → constraint violation
   ├── Transaction marked rollback-only
   ├── Application catches exception, keeps computing
   └── Method exits → COMMIT rejected / rolled back
```

If code does:

```java
try {
    repository.save(invalidEntity);
} catch (RuntimeException ignored) {
    // Continue as if the transaction were still healthy.
}
```

there is no guarantee the transaction can still commit. In JTA and framework transaction managers, serious persistence failures can render the transaction invalid.

### 22.1. Explicitly Marking Rollback When Business Logic Detects Failure

In a supporting container environment:

```java
import jakarta.annotation.Resource;
import jakarta.transaction.TransactionSynchronizationRegistry;

@Resource
private TransactionSynchronizationRegistry registry;

public void rejectCurrentTransaction() {
    registry.setRollbackOnly();
}
```

This illustrates using JTA APIs to mark rollback-only in an appropriate context; it is not a generic exception handler you can drop into Java SE without a JTA runtime. With CDI `@Transactional`, rollback rules can also be configured on the annotation, and in Spring, exceptions or `TransactionStatus` are normally used per transaction manager mechanics.

If you need to report a business error **without** rolling back, design that condition into the transaction contract upfront instead of catching a DB error and trying to salvage a corrupted persistence context.

## 23. Timeout, Isolation, and Locking Are Not "Auto-Fixed" by JTA

Sound transactions require accounting for concurrency, yet choosing resource-local vs. JTA **does not determine the isolation level**. Common database isolation levels:

- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

Implementation details, phantom reads, and serialization failures depend on the database. Hibernate can use optimistic locking via `@Version` or pessimistic locking via `LockModeType.PESSIMISTIC_WRITE`.

Example updating an entity protected by an optimistic version:

```java
@Version
private Long version;
```

Logical SQL may resemble:

```sql
UPDATE books
SET title = :new_title,
    version = :new_version
WHERE id = :id
  AND version = :old_version;
```

If another transaction already updated the row, the affected row count can be 0 and Hibernate reports an optimistic lock conflict. This holds true whether transactions are managed locally or via JTA.

### 23.1. JTA UserTransaction Timeout

JTA provides an API to set timeout for new transactions:

```java
userTransaction.setTransactionTimeout(30); // seconds
userTransaction.begin();
```

Effective behavior, limits, and rollback on timeout depend on the transaction manager/container. Do not call `setTransactionTimeout()` inside a container-managed method whose transaction was already opened by an interceptor expecting it to alter the active timeout.

### 23.2. Transaction Timeout vs. Query Timeout

| Timeout Type | Meaning |
|---|---|
| Transaction timeout | Limits transaction duration per manager/runtime |
| JDBC statement/query timeout | Limits duration of a single SQL statement/query |
| Connection acquisition timeout | Limits wait time to borrow a connection from pool |
| Database lock timeout | Limits wait time for a lock |
| HTTP client timeout | Limits calls to external services |

Setting only a transaction timeout does not guarantee every network/driver call aborts immediately. Configure appropriate timeouts at multiple layers and define retry strategies, especially for uncertain transaction outcomes.

### 23.3. Who Manages Isolation in JTA?

In local JDBC transactions, connections/databases can have isolation configured per datasource/driver and transaction manager. In JTA, isolation is typically configured at the datasource/container/transaction integration layer; the `UserTransaction` API has no standard method to set per-transaction isolation like some Spring local transaction managers do.

Spring's `@Transactional(isolation=...)` is not supported identically by every JTA manager. If a specific isolation level is mandatory, verify provider and database support rather than just writing the annotation.

## 24. A Transfer Problem in One Database: Resource-Local Is Enough

To see why JTA is unnecessary just because a transaction touches multiple rows, consider these tables:

```sql
CREATE TABLE wallet_accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE wallet_transfers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    transfer_key VARCHAR(80) NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL REFERENCES wallet_accounts(id),
    to_account_id BIGINT NOT NULL REFERENCES wallet_accounts(id),
    amount NUMERIC(19, 2) NOT NULL CHECK (amount > 0)
);
```

Account entity:

```java
@Entity
@Table(name = "wallet_accounts")
public class WalletAccount {
    @Id
    private Long id;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal balance;

    @Version
    private Long version;

    protected WalletAccount() {}

    public BigDecimal getBalance() { return balance; }

    public void debit(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0
                || balance.compareTo(amount) < 0) {
            throw new IllegalArgumentException(
                    "Insufficient balance or invalid amount");
        }
        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        balance = balance.add(amount);
    }
}
```

The example uses `BigDecimal` and Jakarta Persistence annotations that need to be imported in a project. Resource-local service:

```java
public void transfer(EntityManagerFactory emf,
                     Long fromId,
                     Long toId,
                     BigDecimal amount) {
    if (fromId.equals(toId)) {
        throw new IllegalArgumentException(
                "Cannot transfer to the same account");
    }

    EntityManager em = emf.createEntityManager();
    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();
        try {
            WalletAccount from = em.find(
                    WalletAccount.class, fromId,
                    LockModeType.PESSIMISTIC_WRITE);
            WalletAccount to = em.find(
                    WalletAccount.class, toId,
                    LockModeType.PESSIMISTIC_WRITE);

            if (from == null || to == null) {
                throw new IllegalArgumentException(
                        "Account does not exist");
            }

            from.debit(amount);
            to.credit(amount);

            tx.commit();
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        }
    } finally {
        em.close();
    }
}
```

This is an atomic example for **two accounts in the same database**. With `PESSIMISTIC_WRITE`, the transaction holds row locks per database semantics and prevents certain conflicts. To reduce deadlock risk when concurrent transfers run in opposite directions, production code should lock accounts in a deterministic ID order; idempotency records, auditing, retry policies, and handling uncertain commit outcomes are also required before treating this example as a production e-wallet solution.

The need for a transaction is dictated by the single transfer operation; JTA is not inherently required for multiple rows in one database.

## 25. When Two Independent Databases Participate in One Business Operation

Suppose a service updates both `billing_db` and `loyalty_db`:

```text
Local transaction A: UPDATE billing_db → COMMIT
Local transaction B: UPDATE loyalty_db → FAIL
```

If the two local transactions are independent, there is no coordinator to automatically roll back commit A. Placing code in the same method, thread, or request does not create atomicity.

With a JTA manager and two properly configured XA datasources:

```text
JTA transaction
    ├── JPA Persistence Unit billing-jta → XA BillingDS
    └── JPA Persistence Unit loyalty-jta → XA LoyaltyDS
          │
          ▼
    Transaction manager coordinates prepare/commit
```

Required conditions:

1. Both persistence units participate in the same active JTA transaction.
2. Each `DataSource`/resource is properly enlisted.
3. XA drivers and pools are configured for distributed transactions.
4. The transaction manager has proper logging and recovery.
5. The application does not sneakily open local/autocommit connections outside the transaction.

If any condition is unmet, actual atomicity guarantees may fail expectations. Weigh XA cost against eventual consistency, sagas, or outbox depending on business needs.

## 26. Reading Data, Read-Only Hints, and Transaction Boundaries

A read-only query still benefits from a transaction when consistency is required or the runtime expects explicitly managed connections/sessions:

```java
@Transactional(readOnly = true)
public BookSummary loadSummary(Long id) {
    return em.createQuery(
            "select new com.example.library.BookSummary(" +
            "b.id, b.title) from Book b where b.id = :id",
            BookSummary.class)
            .setParameter("id", id)
            .getSingleResult();
}
```

Here the example uses Spring `@Transactional`; `BookSummary` is a DTO record with constructor `(Long, String)`. With pure Jakarta interceptors, read configuration and annotations differ; `jakarta.transaction.Transactional` has no `readOnly` attribute like Spring's.

**A read-only hint is neither authorization nor a database security boundary.** Depending on the transaction manager, it can affect flush mode or JDBC connection read-only status; yet an explicit native SQL/DML statement may still be allowed in some environments.

Similarly, when Hibernate loads an entity with a read-only flag, scalar dirty checking may be skipped, yet collection/cascade changes might still write. When writes must strictly be forbidden, separate read/write paths and configure database permissions properly.

### 26.1. Open Session in View Does Not Replace Proper Transaction Placement

Some applications keep `EntityManager`/`Session` open into the web view layer to allow lazy loading. This does not mean the whole request shares one consistent transaction. Lazy access outside the business transaction can issue uncontrolled SQL SELECTs and hide N+1 queries.

Prefer clear service transaction boundaries and query exact fetch plans/DTOs for APIs. Do not prolong transactions across client waits merely to keep entities managed.

## 27. Threads, Async, and Transaction Context

In JTA runtimes, transactions are normally attached to the thread's execution context and container propagation mechanisms. A method running inside a JTA transaction does not automatically propagate the transaction to arbitrary threads:

```java
@Transactional
public void process() {
    CompletableFuture.runAsync(() -> {
        // Does not automatically join the calling thread's JTA transaction.
        // EntityManager is also not safe for concurrent sharing.
    });
}
```

When async processing is needed, use container/framework-supported executor/context propagation or design messages/jobs with separate transactions. Never share an `EntityManager` or Hibernate `Session` concurrently across threads.

This also applies to resource-local: each `Session`/`EntityManager` manages state bound to a unit of work and must never be used as a shared mutable singleton.

### 27.1. Schedulers and Background Jobs

A background job processing 1 million records should normally use chunked transactions to bound lock and persistence context lifetimes. With JTA, scheduler timeouts and transaction propagation must be configured; with local transactions, code or the framework must open/commit a transaction per chunk.

Atomicity across multiple chunks never happens automatically under any transaction type. You need checkpoints, idempotency, and retry policies.

## 28. TransactionSynchronization and Post-Commit Actions

In some workflows, an application only wants to perform work **after the transaction succeeds**, such as invalidating a cache or sending notifications. JTA provides synchronization hooks for pre/post-completion runtime callbacks.

Overview:

```text
JTA Transaction T
   ├── ORM work / flush
   ├── beforeCompletion callbacks
   ├── COMMIT or ROLLBACK
   └── afterCompletion(status)
```

Hibernate and transaction managers use synchronizations to coordinate flush/lifecycle. Applications can register callbacks via appropriate APIs/runtimes, keeping in mind:

- An `afterCompletion` callback must never assume it can roll back an already-finished commit.
- A process crash after commit does not make the committed database transaction roll back automatically.
- Sending HTTP inside a callback does not provide exactly-once delivery.
- If events must never be lost after a crash, a transactional outbox is usually far more durable than an in-memory callback.

Never build synchronization hooks as a replacement for proper transaction boundaries; they only offer transaction-layer lifecycle callbacks.

## 29. Testing Resource-Local and JTA

### 29.1. Testing Resource-Local

An integration test can:

1. Create an `EntityManagerFactory` against a test database.
2. Open `EntityManager`, begin transaction.
3. Persist/update entities.
4. Flush/commit or roll back.
5. Close the `EntityManager` and reload via a new `EntityManager` to verify durable persistence.

If you only inspect managed entity state **before clearing**, a test can observe expected in-memory values even when SQL never committed or mappings are wrong. To verify database state, commit and reload in a fresh persistence context under an appropriate transaction.

### 29.2. Testing JTA

For JTA, you need an integration environment with a real transaction manager. Plain Java SE tests without a JTA provider cannot prove:

- Datasources are properly enlisted.
- Two-phase commit/recovery works.
- Transaction interceptors actually create boundaries.
- Rollback-only and timeouts are enforced as in production.

Tests can simulate exceptions in services and verify DB rollback. With multiple XA resources, test failures mid-prepare/commit and recovery procedures if production requires them; mocked unit tests do not substitute for this.

### 29.3. `@Transactional` in Tests Can Mask Missing Configuration

If an entire test method opens a transaction and rolls back at the end, a service missing a transaction annotation may still appear to work by joining the test-opened transaction. Include tests executing the service at boundaries matching production runtime so missing transaction configuration is not overlooked.

## 30. Common Errors When Integrating Hibernate and Transaction Managers

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `EntityManager.getTransaction()` throws `IllegalStateException` | Persistence unit is JTA | Use JTA transaction manager/interceptor |
| `@Transactional` method commits nothing | Annotation not intercepted or wrong transaction manager | Check runtime, imports, proxy, boundaries |
| SQL runs yet commits outside another JDBC transaction | Obtained independent connection outside managed resource | Configure datasource/resource enlistment properly |
| Two databases do not roll back together | Two local transactions, no XA coordinator | Choose proper XA/JTA or saga/outbox |
| Rollback-only even though application caught error | Persistence failure marked transaction uncommittable | Roll back and start a new transaction |
| `LazyInitializationException` after service | Session/PC closed before lazy access | Query DTOs/fetch plans inside service transaction |
| Data not updated despite running setters | Detached entity or read-only/flush mode | Check PC, mappings, and transaction boundary |
| `TransactionRequiredException` | Write/flush with no active transaction | Start/join transaction before DML |
| Connection pool exhausted | Long transactions or session/connection leaks | Bound transactions, close resources, monitor pool |
| Transaction timeout | Slow queries, lock waits, slow external calls | Indexes, short transactions, timeout/lock policy |
| Deadlock updating multiple accounts | Inconsistent lock acquisition order | Order locks before updating, bounded retries |
| DataSource in JTA still autocommits independently | Pool/driver not enlisted properly | Configure transaction-aware datasource and XA if needed |
| Commit exception causes duplicate retry | Uncertain outcome, non-idempotent command | Business key, idempotency key, reconciliation |
| Two nested `@Transactional` yet inner commits separately | `REQUIRES_NEW` instead of `REQUIRED` | Select propagation per invariant |
| Inner annotation has no effect in Spring | Self-invocation bypassing proxy | Extract service / proper proxy boundary |
| JTA transaction missing in async thread | Does not propagate across arbitrary executor | Use managed context or separate transaction |
| Configured JTA provider yet still running local PU | Transaction type/coordinator mismatch | Align persistence unit, manager, and DS |
| XA recovery fails after crash | Misconfigured logs/recovery IDs/resources | Configure durable recovery, test failure scenarios |
| DB constraint error surfaces at commit, not persist | Hibernate flush defers SQL | Catch/roll back at commit boundary |
| `clear()` after flush before commit | PC cleared yet SQL unconfirmed | Understand flush/commit/rollback differences |

## 31. Choosing the Model by Use Case

| Context | Usually Suitable Option | Notes |
|---|---|---|
| Java SE CLI using Hibernate with one PostgreSQL DB | Resource-local `EntityTransaction` or Hibernate `Transaction` | Manage begin/commit/rollback/close properly |
| Spring Boot REST API with one JPA DataSource | Local transactions via Spring `JpaTransactionManager` and `@Transactional` | Do not manually begin JPA transactions in services |
| Jakarta EE server with `@PersistenceContext` | Container-managed JTA | Let container manage transaction and `EntityManager` lifecycle |
| Two SQL resources requiring atomic commit and both XA-capable | JTA + XA datasources + transaction recovery | Accept 2PC overhead, test failure modes |
| DB and HTTP payment gateway | Local/JTA for DB, saga/outbox/idempotency for external calls | HTTP does not auto-enlist into JTA |
| Event publishing that must not be lost when DB commits | Transactional outbox | Idempotent relay/consumer |
| Multi-million-row batch | Chunked transactions, appropriate flush/clear/streaming | Define partial success/retry semantics |
| Read-only reports | Read-only transaction/DTO projection | Do not confuse hint with DB permissions |
| Microservices with database-per-service | Usually local transactions + asynchronous consistency | Cross-service XA is usually hard to operate |

"Use JTA for everything to be safer" is not a default optimum. If resources are non-XA, the system still must design consistency; if there is only one database, local transactions are often simpler and easier to operate.

## 32. Resource-Local Configuration Checklist

Before deploying a resource-local unit of work, verify:

1. Does the persistence unit have `transaction-type="RESOURCE_LOCAL"` or equivalent configuration?
2. Are the JDBC datasource/connection pool compatible with the local transaction coordinator?
3. Does every business operation have clear begin/commit/rollback boundaries?
4. Are exceptions in business logic, flush, and commit rolled back and never swallowed?
5. Are `EntityManager`/`Session` closed per owner lifecycle and never shared concurrently across threads?
6. Is any direct JDBC work using a **different** connection outside the transaction?
7. Are `@Version`, locks, or constraints in place against domain race conditions?
8. Are HTTP/messaging calls mistakenly assumed to be in "the same transaction" as the DB?
9. Is there an idempotency policy for retries after timeout/network failure?
10. Are correlation logs and metrics for transaction duration, rollback rate, and pool usage in place?

These are architectural questions, not reasons to always open the largest possible transaction. Longer transactions hold more locks and resources; a unit of work should be just wide enough to protect invariants.

## 33. JTA Configuration Checklist

For a JTA application:

1. Does the runtime have an active JTA transaction manager configured with recovery when needed?
2. Is the persistence unit declared `JTA` and does Hibernate resolve the proper `JtaPlatform`/coordinator?
3. Does the datasource used by Hibernate support transaction-aware enlistment?
4. If distributed 2PC is needed, are **all involved resources** XA-capable and properly configured?
5. Does the application use a unified transaction boundary instead of manually beginning local `EntityTransaction`?
6. Is `@Transactional` actually activated by an interceptor/framework rather than sitting inert on an unmanaged class?
7. Is any code calling `UserTransaction` inside a forbidden CMT context?
8. Is `EntityManager.joinTransaction()` called when an application-managed JTA `EntityManager` needs to participate?
9. Are any JDBC connections or message sends unenlisted yet assumed to share the transaction?
10. Are `REQUIRED`/`REQUIRES_NEW` propagation, rollback-only, timeouts, and isolation properly controlled?
11. Are crash recovery and heuristic outcomes tested for critical XA flows?
12. Are idempotency, correlation IDs, transaction logs, and reconciliation workflows in place for uncertain outcomes?

## 34. Architectural Decision Diagram

```text
                    A business operation needs to write data
                               │
                    Which resources require atomicity?
                               │
                 ┌─────────────┴─────────────┐
                 │                           │
           One database                Multiple resources
                 │                           │
                 ▼                           ▼
      Resource-local or          Can all participate in
      framework local tx         the same JTA/XA?
                 │                    ┌──────┴──────┐
                 │                   YES            NO
                 │                    │              │
                 │                    ▼              ▼
                 │               JTA + XA      Local transaction
                 │               and recovery  + outbox / saga /
                 │                    │         compensation
                 │                    │              │
                 └───────────┬────────┴──────────────┘
                             ▼
                    Design transaction boundary
                    + rollback/timeout/locking
                    + idempotency/retry policy
                             │
                             ▼
                  Hibernate Session/EntityManager
                   joins transaction properly
                             │
                             ▼
                     FLUSH → COMMIT/ROLLBACK
```

## 35. Summary of Distinctions Never to Confuse

**Resource-local** is how the application or local framework drives persistence resource/JDBC transactions. It can atomically update multiple tables within a single database. In JPA, use `EntityTransaction`; in native Hibernate, use `Session`/Hibernate `Transaction` per configured coordinator.

**JTA** is a runtime transaction manager mechanism coordinating transactions that Hibernate joins. With a JTA persistence unit, never manually call `EntityManager.getTransaction()` to commit. Use container/framework interceptors or `UserTransaction` in permitted contexts.

**XA/2PC** does not appear automatically simply by enabling JTA or adding `@Transactional`. It requires protocol-capable resources, proper enlistment, a transaction manager, and recovery. HTTP calls and most external APIs do not become transactional resources automatically.

**Flush** synchronizes SQL yet does not commit. **Persistence context** manages entity state yet does not replace transactions. **Rollback** undoes uncommitted database changes yet does not revert every Java object field to its prior value.

Therefore, when integrating Hibernate, start from **business boundaries and the exact atomicity scope actually needed**, then select resource-local or JTA to fit the infrastructure. A tightly designed transaction with clear ownership, rollback, and consistency matters far more than choosing an API that merely sounds "more powerful."
