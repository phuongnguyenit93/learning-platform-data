# SessionFactory, Session, and Transaction Across the Entire Data Access Lifecycle

## 1. The Big Picture: What Does a Single Data Access Pass Through?

In Hibernate ORM, accessing a database is not just issuing an `INSERT`, `SELECT`, or `UPDATE` statement. The application needs to know **who creates the ORM infrastructure**, **who manages the entities being manipulated**, and **who decides whether a group of changes is confirmed or discarded**. These three core roles belong respectively to `SessionFactory`, `Session`, and `Transaction`.

For example, a “borrow book” business operation typically follows this sequence:

1. The application has initialized the `SessionFactory` at startup.
2. When receiving a book-borrowing request, the business layer opens a `Session`.
3. Within that `Session`, the application begins a `Transaction`.
4. Hibernate loads the book from the database as a **managed** entity (managed by the `Session`).
5. The business logic modifies the entity's state. Hibernate detects the change through its *dirty checking* mechanism.
6. When `flush` runs, Hibernate synchronizes the required operations into SQL; when `commit` runs, the transaction is confirmed in the database.
7. The `Session` is closed and resources are released. The `SessionFactory` continues to live to serve other requests.

```text
APPLICATION STARTUP
    │
    └── Create SessionFactory ──────────────────────────────────┐
                                                                │
ONE DATA ACCESS BUSINESS OPERATION                              │
    │                                                           │
    ├── Open Session ◄──────────────────────────────────────────┘
    │      │
    │      ├── Begin Transaction
    │      │      ├── get / persist / query / remove ...
    │      │      ├── Track entities in persistence context
    │      │      ├── flush → emit SQL down to JDBC
    │      │      └── commit or rollback
    │      │
    │      └── Close Session
    │
    └── Return business result

APPLICATION SHUTDOWN
    └── Close SessionFactory
```

This is the common model when the application manages Hibernate itself using *resource-local transactions* (JDBC transactions). In Spring or a JTA environment, the framework can take over opening/closing and transaction binding; the essence of the three roles remains the same.

## 2. Distinguishing Responsibilities and Lifecycles

| Component | Primary responsibility | Typical lifetime scope | Shared across threads? |
|---|---|---|---|
| `SessionFactory` | Holds mapping metadata, ORM configuration, internal services; creates `Session`; integrates second-level cache if enabled | Nearly the entire application lifecycle, typically one instance per configuration/database | **Yes**; designed to be thread-safe |
| `Session` | Provides entity manipulation APIs, holds the *persistence context* (first-level cache), tracks changes, orders SQL operations | One unit of work or one managed transaction scope | **No**; not thread-safe |
| `Transaction` | Represents the boundary for confirming/canceling work; `begin`, `commit`, `rollback` | One business operation requiring consistency | Not shared independently across threads |
| JDBC `Connection` | Executes SQL statements against the database; performs physical commit/rollback when using JDBC transactions | Acquired and released according to connection handling/pool policy | Not used concurrently indiscriminately across threads |

### SessionFactory: Infrastructure Built Once

Creating a `SessionFactory` requires reading entity mappings, preparing metadata, Hibernate services, and related configurations. Because this is fairly expensive, an application usually creates one `SessionFactory` at startup and reuses it across many operations. Multiple factories can be created if the application intentionally uses multiple databases or independent configuration sets; that is an architectural decision, not creating a factory per request.

`SessionFactory` **is not** a working session for a user or an HTTP request. It does not replace `Session`, nor is it synonymous with a single JDBC `Connection`. When the application stops, the factory must be closed to release associated services and resources.

### Session: The Space for Managing Entities

`Session` represents a context for operating with the database. It contains the **persistence context**, where Hibernate remembers which entities have been loaded/managed, their identifier keys, and the state to track. Within the same `Session`, loading the same entity by primary key usually returns the same Java object:

```java
try (Session session = sessionFactory.openSession()) {
    Book first = session.get(Book.class, bookId);
    Book second = session.get(Book.class, bookId);
    System.out.println(first == second); // true if the record exists
}
```

This is the **identity map/first-level cache**, which does not mean every subsequent HQL query skips SQL. `Session` holds object state; the database may still be queried to find matching results.

`Session` is not thread-safe. Do not store it in a singleton for concurrent use, do not share it across independent requests, and do not keep it indefinitely in a long-running application. A `Session` holding too many entities can increase memory usage, slow down dirty checking, and leave stale data compared to the database.

### Transaction: The Consistency Boundary

A `Transaction` wraps work that must be confirmed or canceled as a single unit. If an operation decreases inventory and creates an order, both changes must belong to the same transaction boundary if atomicity within the same database is required.

Hibernate's `Transaction` is an abstraction layer. With JDBC resource-local configuration, it coordinates the JDBC transaction. With JTA, it participates in the environment-managed transaction mechanism. `Transaction` **is not** the persistence context, nor does it provide entities by itself: that is the responsibility of `Session`.

## 3. Initializing SessionFactory at Application Startup

An example using Hibernate ORM with the native API, Jakarta Persistence annotations, and PostgreSQL. The examples below assume the application already has compatible dependencies for Hibernate ORM, the PostgreSQL JDBC driver, and a `demo` database. The example uses programmatic configuration to clearly show the lifecycle without tying into a specific framework.

The `Book` entity:

```java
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

    @Column(nullable = false, length = 255)
    private String title;

    @Column(nullable = false)
    private boolean available;

    @Version
    private Long version;

    protected Book() {
        // Constructor for Hibernate
    }

    public Book(String title) {
        this.title = title;
        this.available = true;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isAvailable() {
        return available;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newTitle) {
        this.title = newTitle;
    }

    public void markBorrowed() {
        this.available = false;
    }
}
```

If configured with `hibernate.hbm2ddl.auto=validate`, the table must already exist beforehand. Corresponding PostgreSQL DDL example:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    available BOOLEAN NOT NULL,
    version BIGINT NOT NULL
);
```

Initialization:

```java
import java.util.HashMap;
import java.util.Map;
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public final class HibernateBootstrap {
    private HibernateBootstrap() {}

    public static SessionFactory createSessionFactory() {
        Map<String, Object> settings = new HashMap<>();
        settings.put("hibernate.connection.driver_class", "org.postgresql.Driver");
        settings.put("hibernate.connection.url",
                     "jdbc:postgresql://localhost:5432/demo");
        settings.put("hibernate.connection.username", "demo");
        settings.put("hibernate.connection.password", "demo_password");
        settings.put("hibernate.hbm2ddl.auto", "validate");

        StandardServiceRegistry registry =
                new StandardServiceRegistryBuilder()
                        .applySettings(settings)
                        .build();

        try {
            return new MetadataSources(registry)
                    .addAnnotatedClass(Book.class)
                    .buildMetadata()
                    .buildSessionFactory();
        } catch (RuntimeException ex) {
            StandardServiceRegistryBuilder.destroy(registry);
            throw ex;
        }
    }
}
```

Then the application root holds the factory as a shared dependency:

```java
SessionFactory sessionFactory = HibernateBootstrap.createSessionFactory();
try {
    BookService service = new BookService(sessionFactory);
    // Handle multiple business operations through service ...
} finally {
    sessionFactory.close();  // When the application actually stops
}
```

In a real deployed application, connection details come from secure configuration/environment variables and a database connection pool; do not hard-code passwords like the illustrative values. Schemas are usually created and upgraded via migrations, while `validate` checks mappings at startup. Do not casually use `create` or `create-drop` on data that must be kept, because those modes can drop/recreate the schema.

> **A distinction to remember:** calling `sessionFactory.openSession()` does not necessarily acquire a physical JDBC connection immediately. Hibernate can acquire a connection when it needs to run SQL or begin a transactional operation, and then release it according to the resource management policy. The exact connection acquisition behavior depends on configuration and environment.

## 4. A Complete Transaction: Open, Operate, Commit or Rollback, Close

With resource-local transactions, the safe pattern usually looks like this:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public void renameBook(SessionFactory factory, Long id, String newTitle) {
    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            Book book = session.get(Book.class, id);
            if (book == null) {
                throw new IllegalArgumentException("Book not found: " + id);
            }

            book.rename(newTitle); // Entity is managed
            tx.commit();
        } catch (RuntimeException | Error ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
            }
            throw ex;
        }
    } // Automatically closes Session even when an exception occurs
}
```

**Reading the timeline from top to bottom:**

| Point in time | What is Hibernate/JDBC doing? | Key points to note |
|---|---|---|
| `openSession()` | Creates a new `Session` and persistence context | Not yet synonymous with a new transaction |
| `beginTransaction()` | Starts the transaction boundary via the transaction coordinator | Resource scope depends on JDBC/JTA |
| `get(Book.class, id)` | Checks persistence context; if needed, issues `SELECT` | Returned entity is managed if it exists |
| `book.rename(...)` | Modifies Java object state | No need to call `update()` to save an already managed entity |
| `flush` (typically on commit) | Dirty checking; generates and executes necessary `UPDATE` | Executed SQL does **not** yet mean committed |
| `tx.commit()` | Flushes according to active flush mode, then confirms the transaction | Success here is the milestone that commits changes transactionally |
| `tx.rollback()` on error | Discards changes made inside the transaction at the database | Does not automatically revert field values of Java objects |
| `session.close()` | Ends the persistence context and releases session resources | Still-referenced entities become detached |

Calling only `session.close()` does not replace `tx.commit()` or `tx.rollback()`. The application must manage the transaction explicitly; do not leave it to connection closing. After a Hibernate error or severe JDBC error, roll back and discard that `Session`—do not continue using it for another business operation.

### Reusable Transaction Boundary Pattern

The same lifecycle can be encapsulated for multiple business operations so each business function focuses on data:

```java
import java.util.function.Function;
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class Transactions {
    private Transactions() {}

    public static <T> T execute(
            SessionFactory factory,
            Function<Session, T> work) {
        try (Session session = factory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                T result = work.apply(session);
                tx.commit();
                return result;
            } catch (RuntimeException | Error ex) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackEx) {
                        ex.addSuppressed(rollbackEx);
                    }
                }
                throw ex;
            }
        }
    }
}
```

Example of a `BookService` performing create, read, update, and delete:

```java
import java.util.List;
import org.hibernate.SessionFactory;

public final class BookService {
    private final SessionFactory factory;

    public BookService(SessionFactory factory) {
        this.factory = factory;
    }

    public Long create(String title) {
        Book saved = Transactions.execute(factory, session -> {
            Book book = new Book(title); // transient
            session.persist(book);       // managed
            return book;
        });
        // Transaction committed; session closed; saved is now detached.
        return saved.getId();
    }

    public List<String> listTitles() {
        return Transactions.execute(factory, session ->
                session.createQuery(
                        "select b.title from Book b order by b.title",
                        String.class)
                        .getResultList());
    }

    public void borrow(Long id) {
        Transactions.execute(factory, session -> {
            Book book = session.get(Book.class, id);
            if (book == null) {
                throw new IllegalArgumentException("Book not found: " + id);
            }
            if (!book.isAvailable()) {
                throw new IllegalStateException("Book is already borrowed");
            }
            book.markBorrowed(); // dirty checking at flush
            return null;
        });
    }

    public void delete(Long id) {
        Transactions.execute(factory, session -> {
            Book book = session.get(Book.class, id);
            if (book != null) {
                session.remove(book);
            }
            return null;
        });
    }
}
```

Here each call to `BookService` is an independent transaction. If there is a “create loan record **and** update book” business operation that must be atomic, those two operations must run inside **a single** `Transactions.execute(...)` call and the same `Session`, rather than chaining two service methods that each commit separately.

## 5. Entity Lifecycle Inside a Session

To understand why Hibernate automatically writes `UPDATE`, you need to distinguish the **`Session` lifecycle** from **entity states**.

```text
new Book(...)           session.persist(book)
    │                          │
    ▼                          ▼
TRANSIENT ─────────────────► MANAGED ◄──── session.get(...) from database
                              │ │
      session.remove(book)    │ └── Modify field → dirty checking → flush
                 │            │
                 ▼            │ session.close() / session.clear()
              REMOVED         ▼
                            DETACHED
                               │
              session.merge(detached) → returns a MANAGED instance
```

| State | Meaning | Common operations |
|---|---|---|
| **Transient** | New Java object, not yet attached to a persistence context | `new Book(...)` |
| **Managed/Persistent** | `Session` is tracking the entity by identifier; changes can be written on flush | `persist()`, `get()`, entity query results |
| **Removed** | Entity is marked for deletion in the persistence context | `remove(managedEntity)`; SQL `DELETE` on synchronization |
| **Detached** | Entity has an identifier but no longer belongs to the current persistence context | After `close()`, `clear()`, `detach()`, or `evict()` |

**Dirty checking example:**

```java
Transactions.execute(sessionFactory, session -> {
    Book book = session.get(Book.class, 10L); // managed
    if (book != null) {
        book.rename("Advanced Hibernate");
        // No need for session.update(book)
    }
    return null;
}); // commit → Hibernate flushes UPDATE if there are actual changes
```

Modifying a field of a **detached** entity does not automatically generate SQL:

```java
Book detached = Transactions.execute(sessionFactory,
        session -> session.get(Book.class, 10L));

if (detached != null) {
    detached.rename("New Title"); // Old session is closed; no automatic UPDATE

    Transactions.execute(sessionFactory, session -> {
        Book managedCopy = session.merge(detached);
        // managedCopy belongs to the new session; detached remains a detached object.
        return null;
    });
}
```

With `merge()`, Hibernate copies state onto a managed instance and **returns the managed instance**; do not assume the passed-in object itself becomes managed. On the other hand, while inside a transaction, you can reload the entity and update allowed fields from input data. This approach gives clearer control over updated values and entity versions.

`persist()` places a new entity into the persistence context, but the timing of the physical `INSERT` depends on the ID generation strategy and synchronization operations. For example, `GenerationType.IDENTITY` often needs an early `INSERT` to obtain the ID from the database. An `INSERT` already executed within a transaction can still be rolled back if not yet committed.

### Persistence Context Is Not a Transaction

The two concepts are closely related but not identical:

- The persistence context determines **which objects are managed**, the first-level cache, dirty checking, and the sequence of ORM operations to synchronize.
- The transaction determines **which changes are confirmed/discarded** in the database according to the active transaction mechanism.

A `Session` can span multiple transactions if deliberately designed to do so, but that complicates handling stale data, post-rollback state, and memory. For most typical web business operations, define one clear transaction per unit of work and use a short-lived session matching that scope.

## 6. Flush, Commit, and Rollback: Three Commonly Confused Actions

**Flush** is the process of synchronizing changes in the persistence context into the necessary SQL statements. **Commit** is confirming the transaction at the transaction/database layer. **Rollback** is instructing the database to discard uncommitted changes in that transaction.

```text
Java: book.rename("B")    ← Change in persistence context
              │
              ▼
        session.flush()
              │
              └── JDBC UPDATE books SET title = 'B' ...
                      │
                      ├── tx.rollback() → database discards UPDATE
                      └── tx.commit()   → database confirms UPDATE
```

Manual flush example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Book book = session.get(Book.class, 10L);
        if (book != null) {
            book.rename("Experimental");
            session.flush(); // SQL UPDATE may already have run in transaction
        }

        tx.rollback();        // Database does not keep uncommitted changes
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

After `rollback`, the `book` object in Java memory may still hold the value `"Experimental"`; Hibernate does not automatically restore every Java field value to its pre-transaction state. End the session and fetch the data in a new session if you need the confirmed database state.

With the usual flush mode (`AUTO`), Hibernate may flush before commit and before certain queries so those queries see required changes. `session.flush()` lets you request early synchronization, for instance to detect a constraint violation right inside the transaction. Flushing does not guarantee that the final commit will succeed: deadlocks, constraints, timeouts, or connection errors can still cause the transaction to fail.

Do not call `flush()` after every `persist()` or field edit. Doing so can increase round trips and reduce Hibernate's opportunity to batch statements efficiently. Flush mode `MANUAL` or read-only configurations can change the default behavior; when using them, you must clearly understand their impact on dirty checking and commit.

## 7. The Path from Hibernate Down to JDBC and the Database

An architectural slice sufficient to locate the three components:

```text
Controller / API
      │
      ▼
Application Service ─── defines a unit of business work
      │
      ▼
Repository / DAO ────── Session API (get, persist, createQuery...)
      │                          │
      │                          ▼
      │                Persistence context
      │                (identity map, dirty checking)
      │                          │
      └──── Transaction ────────┼── flush → SQL
                                 ▼
                         Hibernate JDBC layer
                                 │
                         DataSource / Connection pool
                                 │
                                 ▼
                          Database / ACID
```

`SessionFactory` sits above `Session` creation, metadata, and Hibernate services for the entire application. When database access is needed, `Session` uses these services to acquire an appropriate connection and execute SQL. When a pool is used, closing the `Session` / ending the transaction leads to returning the connection to the pool according to the resource management strategy; it does not always mean closing the physical TCP connection.

Two important conclusions:

1. **One request does not have to equal one transaction.** A request may only compute in memory, or invoke multiple distinct business operations; transaction boundaries are chosen based on desired consistency. However, grouping changes that must be atomic requires the same transaction boundary.
2. **A database transaction does not cover every side effect.** If the same business operation commits to the database and also sends an email or calls an external service, a JDBC `rollback` cannot “recall” that email/API call. When consistency between database and messaging is required, an appropriate mechanism such as transactional outbox, idempotency, or saga is needed.

## 8. Queries, Lazy Loading, and Session Boundaries

When a query returns entities, those entities are managed by the current `Session`:

```java
List<Book> books = Transactions.execute(sessionFactory, session ->
        session.createQuery(
                "from Book b where b.available = :available",
                Book.class)
                .setParameter("available", true)
                .getResultList());
// Here List<Book> still exists, but the Book instances are already detached.
```

With a simple `Book`, reading scalar fields that were already loaded may still work after the session closes. However, with a lazy-loaded association, accessing uninitialized data after the session closes can cause `LazyInitializationException`:

```java
// Example assuming Author has a LAZY-mapped books collection.
Author author = Transactions.execute(sessionFactory,
        session -> session.get(Author.class, authorId));

author.getBooks().size(); // May fail: collection not initialized,
                          // Session already closed.
```

Proactive solutions include:

- Fetch the exact data needed **inside the transaction**, transforming it into a DTO before closing the `Session`.
- Use `join fetch` or an entity graph when specific relationships must be retrieved with the query.
- Tailor queries and fetch plans per use case instead of mechanically changing all associations to `EAGER`.

For example, with `Author` and `Book` entities having an appropriate relationship, an HQL query can eagerly load the association on purpose:

```java
Author author = Transactions.execute(sessionFactory, session ->
        session.createQuery(
                "select a from Author a " +
                "left join fetch a.books " +
                "where a.id = :id",
                Author.class)
                .setParameter("id", authorId)
                .getSingleResult());
```

The `Author` snippet is an extended example **assuming an existing mapping**; it is not part of the minimal `Book` model in Section 3. When fetching collections, you must also consider large result sets, pagination, and N+1 repeated queries; `join fetch` is not the optimal choice for every case.

### Why Not Keep the Session Open Until the UI Finishes Rendering?

The *Open Session in View* technique can make lazy loading work in the presentation layer, but it also causes SQL to be emitted late, obscures transaction boundaries, and makes the number of queries hard to predict. For applications requiring performance control, load response data inside the service/transaction and return DTOs. If a framework enables OSIV by default, evaluate it against your specific architecture.

## 9. How Do Transactions Handle Concurrency?

Transactions establish commit/rollback boundaries, but **do not automatically solve all race conditions** between requests. Database isolation levels, locking mechanisms, and business requirements determine the outcome.

For example, two people borrowing the same book simultaneously:

```text
Transaction A              Transaction B
      │                          │
  Read available=true        Read available=true
      │                          │
  Set available=false        Set available=false
      │                          │
     COMMIT                    COMMIT ?
```

Without concurrency control, both operations might conclude “borrowed successfully.” The `@Version` annotation in `Book` illustrates **optimistic locking**: on update, Hibernate checks the record's version; a transaction updating a stale version can receive an optimistic locking error instead of silently overwriting. Conceptual SQL form:

```sql
UPDATE books
SET available = FALSE, version = version + 1
WHERE id = :id AND version = :old_version;
```

If the updated row count is not as expected, Hibernate can detect the conflict. Business guarantees also depend on check order, error handling, and retry mechanisms. Do not blindly retry an entire transaction if the operation has external side effects.

Another option is **pessimistic locking**, such as locking the row when loading the entity:

```java
import org.hibernate.LockMode;

Transactions.execute(sessionFactory, session -> {
    Book book = session.get(Book.class, 10L, LockMode.PESSIMISTIC_WRITE);
    if (book != null && book.isAvailable()) {
        book.markBorrowed();
    }
    return null;
});
```

Locking capabilities, wait times, and generated SQL depend on the database/dialect. Pessimistic locking also does not replace choosing tight transaction boundaries and handling deadlocks/timeouts. If multiple tables need to be written, keep all related changes in one transaction and choose an appropriate isolation level for consistency requirements.

## 10. openSession(), getCurrentSession(), and @Transactional

### openSession(): The Application Owns the Lifecycle

`sessionFactory.openSession()` creates a new session and generally requires the caller to close it explicitly. It fits CLIs, small batch jobs, self-managed Hibernate applications, or standalone code like the examples above. The caller must also define transaction boundaries.

### getCurrentSession(): Contextual Session

`sessionFactory.getCurrentSession()` looks up the session bound to the environment's *current session context*. It **does not automatically mean** “get the most recently opened session from `openSession()`.” Using it requires an appropriate context mechanism, such as a configured transaction manager/framework; when the session is opened, bound, and closed is controlled by that mechanism. Without a matching context, the call can fail.

Do not arbitrarily mix these two approaches in the same execution flow: manually opening a session and then calling `getCurrentSession()` can result in two different sessions or an error due to a missing context.

### Spring: Letting the Transaction Manager Manage Boundaries

In a Spring application using JPA with Hibernate as the provider, the common pattern is injecting `EntityManager` and placing `@Transactional` on the service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringBookService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void rename(Long id, String title) {
        Book book = entityManager.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found: " + id);
        }
        book.rename(title); // Managed: flushed when transaction completes
    }
}
```

If Hibernate-specific APIs are truly needed inside a Spring transaction, you can obtain `Session` via `entityManager.unwrap(Session.class)` when Hibernate is the provider. Normally you do not manually `close()` a Spring-managed entity manager/session, nor call `session.beginTransaction()` alongside `@Transactional`. The transaction manager is responsible for commit/rollback according to configuration.

Note that `@Transactional` works via proxy/AOP in typical Spring configurations; a direct call from one method to another on the **same object** may bypass the proxy. Additionally, Spring's default rollback typically applies to `RuntimeException` and `Error`; checked exceptions require configuring `rollbackFor` if business rules demand it.

With JTA or container-managed transactions, APIs and session/connection closing responsibilities differ from the resource-local pattern. Follow the active transaction manager rather than copying code that manually calls commit/rollback.

## 11. Common Design Mistakes and How to Handle Them

| Symptom | Possible cause | Focused solution |
|---|---|---|
| Rebuilding `SessionFactory` on every request | Confusing factory with session | Initialize factory once at application startup; close at shutdown |
| Two requests sharing one `Session` | Storing session in a singleton/static field | Give each unit of work an appropriate session/context; never share a session across threads |
| Entity modified but database unchanged | Detached entity; transaction not committed; appropriate flush mode not applied | Verify whether entity is managed, transaction boundaries, and flush mode |
| Calling `flush()` thinking data is permanently saved | Confusing SQL execution with transaction commit | Commit the transaction; handle errors up through commit |
| Business error yet partial data was confirmed | Multiple services committing independently | Place related operations inside a single transaction |
| `LazyInitializationException` when rendering response | Accessing unloaded association after session closed | Prepare DTOs or appropriate fetch plan inside the transaction |
| Session holds many entities and slows down | Persistence context lives too long, especially during bulk imports | Batch in chunks, controlled flush/clear, and redefine transaction boundaries |
| Updates overwritten or both requests “succeed” | Lack of concurrency control | Use `@Version`, locking, or conditional updates per business rules |
| Continuing to use the same session after a Hibernate exception | Persistence context may no longer be consistent | Roll back, close, and create a new session for the next attempt |
| Connections exhausted even after requests finish | Session/transaction/stream unclosed, or pool misconfigured | Close resources in proper scope, inspect execution flow and pool |

### What Is Different About Batch Processing?

When writing tens of thousands of entities, the first-level cache grows with the number of managed entities. You can flush and clear in batches if the design allows:

```java
Transactions.execute(sessionFactory, session -> {
    for (int i = 0; i < input.size(); i++) {
        session.persist(new Book(input.get(i)));
        if ((i + 1) % 50 == 0) {
            session.flush();
            session.clear();
        }
    }
    return null;
});
```

The example above assumes `input` is an existing `List<String>` and one transaction covers the entire batch; `clear()` causes prior entities to become detached. Flushing per batch **does not** make batches commit independently, so a long transaction can still hold locks and consume resources. If you want per-chunk commits, design transactions per chunk and explicitly account for partial success. With `IDENTITY`, JDBC insert batching capabilities may be limited because Hibernate needs the ID from the database.

### Should You Open a Transaction for SELECT?

Reading data also requires an intentional transaction policy. For many applications, a short read transaction keeps queries and loading of related data within a consistent scope with clear resource management. However, actual consistency depends on database isolation; `@Transactional(readOnly = true)` alone does not guarantee that the transaction always reads an immutable snapshot, nor does it mean the database forbids every `UPDATE` statement. Depending on the framework and provider, `readOnly` may only serve as a flush optimization hint.

## 12. Putting It Together as a Complete Lifecycle

Consider a book-borrowing request involving a status check and persisting the change:

```text
T0  Application starts up
    └── Bootstrap metadata, mappings → SessionFactory

T1  Request calls BookService.borrow(id)
    └── SessionFactory.openSession() → new Session

T2  Session.beginTransaction()
    └── Begin resource-local JDBC transaction

T3  Session.get(Book.class, id)
    ├── Look up in persistence context
    └── If needed: JDBC SELECT → managed Book

T4  Business logic checks book.isAvailable()
    └── book.markBorrowed() → managed object changes state

T5  Transaction.commit()
    ├── Hibernate flushes changes → JDBC UPDATE
    ├── Check version/constraints and process SQL
    └── Database COMMIT (if everything succeeds)
        OR error → rollback along exception-handling path

T6  Session.close()
    └── End persistence context; return/release resources

T7  Next request
    └── Reuse SessionFactory, open a new Session

T8  Application shutdown
    └── SessionFactory.close()
```

From this, three architectural questions can be clearly separated:

- **“Where does the Hibernate infrastructure for creating access sessions live?”** — `SessionFactory`, typically living alongside the application.
- **“Which entities are tracked and when is SQL emitted?”** — `Session`, persistence context, dirty checking, and flush.
- **“Which group of changes is saved or discarded as one unit?”** — `Transaction` combined with the database's transaction mechanism.

Keeping these three boundaries intact gives data access code predictable performance, clear error handling, avoids improper session sharing, and protects business consistency.
