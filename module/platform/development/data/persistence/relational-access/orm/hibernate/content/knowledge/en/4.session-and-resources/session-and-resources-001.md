# SessionFactory Scope and Shareability in Hibernate

In Hibernate, `SessionFactory` is the **shared infrastructure object used to create `Session` instances**. An application typically builds a `SessionFactory` at startup, shares it across multiple services and multiple processing threads, and closes it when the application shuts down. In contrast, each `Session` holds the state of a single unit of work and is **not safe to be used concurrently by multiple threads**.

Distinguishing between these two scopes is fundamental to using Hibernate properly: creating factories too often wastes resources, while accidentally sharing a `Session` across requests causes data corruption, transaction errors, and concurrency issues.

This lesson explains the nature of `SessionFactory`, where it can be shared, how to organize the factory/session/transaction lifecycle, its relationship with the connection pool and cache, as well as Java and Spring implementation patterns.

## 1. Placing SessionFactory in the Hibernate Architecture

Hibernate operates between the Java object layer and the relational database. Common components have distinct roles:

| Component | Responsibility | Typical Usage Scope | Thread-safe across threads? |
| --- | --- | --- | --- |
| `SessionFactory` | Holds mapping configuration and Hibernate services; creates `Session` | Once per persistence configuration unit in the application lifecycle | **Yes** |
| `Session` | Manages entities in the Persistence Context; coordinates queries and changes | One unit of work/request/transaction, depending on design | **No** |
| `Transaction` | Defines commit or rollback boundaries | One business transaction | Should not be shared across threads |
| `DataSource` / connection pool | Allocates and reuses JDBC connections | Typically shared at application scope | The pool is designed to supply connections concurrently |
| JDBC `Connection` | JDBC communication channel with the database | Acquired and released by Hibernate according to the connection strategy | Should not be shared arbitrarily across multiple threads |

Overview diagram:

```mermaid
flowchart TD
    APP["Application"] --> SF["Shared SessionFactory"]
    SF --> METADATA["Mapping metadata and Hibernate services"]
    SF --> S1["Session A"]
    SF --> S2["Session B"]
    SF --> S3["Session C"]
    S1 --> PC1["Persistence Context A"]
    S2 --> PC2["Persistence Context B"]
    S3 --> PC3["Persistence Context C"]
    S1 --> POOL["Connection provider / DataSource"]
    S2 --> POOL
    S3 --> POOL
    POOL --> DB[("Database")]
```

All three `Session` instances created by the same factory know how to map entities into SQL, yet each session maintains **its own Persistence Context**. They can be used by three different requests without directly sharing the managed entities.

### Practical Example

An API handles 200 concurrent requests querying orders. The typical organization is:

- The application has **one `SessionFactory`** corresponding to the required connection and mapping configuration.
- Each request or transaction receives **a separate `Session`** according to the framework's management mechanism.
- Those sessions can obtain JDBC connections from **the same connection pool**.
- When the request ends, the session is released; the factory remains alive to serve the next request.

Do not assume that 200 concurrent requests require 200 factories. Creating multiple factories does not make sessions safer; instead, it duplicates metadata, caches, services, and sometimes connection pools.

## 2. What Is SessionFactory and Why Is It Usually Initialized Only Once?

`org.hibernate.SessionFactory` is Hibernate's central interface for opening sessions. Inside a fully initialized factory implementation, there are typically:

1. **Mapping metamodel:** information about entities, attributes, associations, primary keys, data types, and mapping strategies.
2. **Hibernate configuration:** dialect, naming rules, SQL handling, data loading mechanisms, limits, and related services.
3. **Data access services:** connection provider, transaction integration, JDBC components, and Hibernate services.
4. **Shared infrastructure:** second-level cache regions if configured, prepared/parsed query metadata, statistics if enabled, and other runtime services.

Building a factory requires Hibernate to read configuration, process mappings, prepare metadata, and initialize services. That is **much more expensive** than creating a `Session` from an existing factory.

Therefore, the common pattern is:

```text
Application startup
    |
    +--> Build SessionFactory once
             |
             +--> Open/close Session for unit of work 1
             +--> Open/close Session for unit of work 2
             +--> Open/close Session for unit of work 3
             |
Application shutdown
    |
    +--> Close SessionFactory
```

The `SessionFactory` object is designed to be **thread-safe**: multiple threads can call `openSession()` or use appropriate APIs on the same factory. This thread-safety does not mean all data produced by the factory is also thread-safe.

### What Does Thread-Safe Mean Here?

Suppose two threads simultaneously execute:

```java
Session sessionA = sessionFactory.openSession(); // Thread A
Session sessionB = sessionFactory.openSession(); // Thread B
```

Both calls can occur concurrently on the same `sessionFactory`. Hibernate creates two independent sessions so each thread manages its own work.

Conversely, the following pattern is dangerous:

```java
public class UnsafeBookRepository {
    private final Session session;

    public UnsafeBookRepository(SessionFactory factory) {
        this.session = factory.openSession();
    }

    public Book find(Long id) {
        return session.find(Book.class, id); // Multiple requests share a single Session.
    }
}
```

If `UnsafeBookRepository` is a singleton serving multiple requests, requests will share the same Persistence Context and may interact concurrently with the same internal state. Hibernate does not guarantee this to be safe. **The shared field here should be `SessionFactory`, not `Session`.**

## 3. SessionFactory Ownership Scope and Lifecycle

The lifecycle has three phases:

### 3.1. Initialization

The application selects the entity/mapping set, connection settings, cache, dialect, and required services. Hibernate creates the `SessionFactory` from that configuration.

In an application using dependency injection, the container typically owns the factory or its equivalent (`EntityManagerFactory` in JPA) and provides it to components that need data access.

### 3.2. Active Operation

Threads can call `openSession()` repeatedly. The factory holds shared infrastructure, while each `Session` has its own entity management scope. Some data inside the factory can mutate at runtime, such as statistics or caches; thus, you should understand that **the underlying configuration/metadata is fixed for the factory**, rather than treating every part of the factory as a strictly immutable object.

### 3.3. Shutdown

When the application stops or the persistence unit is no longer needed, call `sessionFactory.close()` so Hibernate releases the services and resources owned by the factory. Resources managed by a container or an external `DataSource` may have their own lifecycle.

Do not close the factory at the end of each request; doing so prevents other requests from continuing to create sessions from that factory.

## 4. Creating SessionFactory Once with Native Hibernate

One way to bootstrap using Hibernate APIs is with `StandardServiceRegistryBuilder` and `MetadataSources`. The following example assumes configuration is placed in `hibernate.cfg.xml` and the `Book` entity already has mapping annotations:

```java
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

public final class HibernateBootstrap {
    private HibernateBootstrap() {}

    public static SessionFactory buildSessionFactory() {
        StandardServiceRegistry registry =
                new StandardServiceRegistryBuilder()
                        .configure("hibernate.cfg.xml")
                        .build();

        try {
            return new MetadataSources(registry)
                    .addAnnotatedClass(Book.class)
                    .buildMetadata()
                    .buildSessionFactory();
        } catch (RuntimeException failure) {
            // Factory was not built successfully;
            // clean up the service registry created during bootstrap.
            StandardServiceRegistryBuilder.destroy(registry);
            throw failure;
        }
    }
}
```

The `Book` class can be:

```java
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

    private String title;

    @Version
    private Long version;

    protected Book() {}

    public Book(String title) {
        this.title = title;
    }

    public Long getId() { return id; }

    public String getTitle() { return title; }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

At application startup:

```java
public final class Application {
    public static void main(String[] args) {
        try (SessionFactory sessionFactory =
                     HibernateBootstrap.buildSessionFactory()) {

            BookRepository repository =
                    new BookRepository(sessionFactory);

            repository.create("Hibernate Session");
            repository.create("Shared SessionFactory");

            // Other operations reuse this exact factory.
        } // close() when the application exits this scope.
    }
}
```

In a real server, the `try` wrapping the factory must span **the entire time the server is running**. The `main` snippet illustrates lifecycle ownership: build once, pass to multiple components, and close properly on shutdown. When using Spring, Jakarta EE, or another container, the framework usually handles this process.

**Do not run a bootstrap call inside every repository method.** When every call builds and closes a `SessionFactory`, the application loses the benefit of infrastructure reuse and can quickly run into performance and resource problems.

## 5. Sharing SessionFactory While Opening a Separate Session per Unit of Work

The following repository class **holds the factory in a field** and opens a session in each method. The example uses explicit transactions to manage rollback and commit:

```java
import java.util.NoSuchElementException;

import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class BookRepository {
    private final SessionFactory sessionFactory;

    public BookRepository(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Long create(String title) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                Book book = new Book(title);
                session.persist(book);
                tx.commit();
                return book.getId();
            } catch (RuntimeException failure) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw failure;
            }
        }
    }

    public void rename(Long id, String title) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                Book book = session.find(Book.class, id);
                if (book == null) {
                    throw new NoSuchElementException(
                            "Book not found with id=" + id);
                }

                book.setTitle(title);
                // Managed entity is dirty-checked by Hibernate on flush.
                tx.commit();
            } catch (RuntimeException failure) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw failure;
            }
        }
    }
}
```

In this pattern:

- Each `create` or `rename` method obtains **a new session** from the same factory.
- `try-with-resources` guarantees `Session.close()` upon leaving the scope, even if an error occurs.
- `Transaction` defines when to commit/rollback. `commit()` synchronizes necessary changes according to flush rules.
- If the transaction fails, the code attempts a rollback and propagates the error upward; it does not continue using the broken session for other operations.
- The `BookRepository` class can be shared across multiple threads because it only holds a reference to a thread-safe factory, while the session resides in a local variable per invocation.

The entity creation example uses `IDENTITY`; Hibernate may execute `INSERT` early to obtain the ID key. Do not infer that all SQL statements must wait until the exact `tx.commit()` line.

### Should Session Be Stored as a Service Instance Variable?

A singleton service usually lives across many requests. Keeping a `Session` in a singleton's field causes multiple calls to access shared state:

```java
// Wrong if the object serves multiple requests concurrently:
private final Session sharedSession;

// More appropriate:
private final SessionFactory sessionFactory;
```

If a session is needed across several repository methods within **the same transaction**, let the transaction coordination layer manage it, or pass the session within a controlled unit of work scope. Do not turn a session into an application-wide singleton to force keeping the same Persistence Context alive.

## 6. How Is SessionFactory Shared Across Multiple Threads?

Suppose a web application receives three concurrent requests:

| Thread | Session received from factory | Persistence Context | Transaction |
| --- | --- | --- | --- |
| Request A | `Session A` | Context A | Transaction A |
| Request B | `Session B` | Context B | Transaction B |
| Request C | `Session C` | Context C | Transaction C |

The factory supports creating all three sessions; each request performs changes in its own transaction. If A and B both read `Book#42`, the two sessions can hold **two different Java objects** for that record.

```java
Book bookInA;
Book bookInB;

try (Session a = sessionFactory.openSession();
     Session b = sessionFactory.openSession()) {

    bookInA = a.find(Book.class, 42L);
    bookInB = b.find(Book.class, 42L);

    // If Book#42 exists:
    System.out.println(bookInA == bookInB); // false in the normal case
}
```

The snippet above opens two sessions sequentially to illustrate identity; the same conclusion applies when sessions are used on two independent threads. **Sharing the same `SessionFactory` does not cause two `Session` instances to share a Persistence Context.**

### Sharing a Factory Does Not Mean Sharing a Transaction

Request A committing does not automatically commit transaction B. A's rollback does not replace B's rollback. Two transactions modifying the same row concurrently still need database concurrency control mechanisms, such as:

- Transaction isolation levels;
- Optimistic locking using `@Version`;
- Pessimistic locking when appropriate;
- Business retry/conflict resolution rules.

Factory thread-safety guarantees safe sharing of **session creation infrastructure**, not that concurrent update operations will always yield the desired outcome.

## 7. SessionFactory and Persistence Context: First-Level Cache Scope

One common misconception is: "I share the `SessionFactory`, so all sessions share the entity cache."

In Hibernate, the **first-level cache (L1)** is part of the Persistence Context, usually bound to **one stateful `Session`**, not attached to the `SessionFactory` for application-wide sharing.

Consider two accesses within the same session:

```java
try (Session session = sessionFactory.openSession()) {
    Book first = session.find(Book.class, 42L);
    Book second = session.find(Book.class, 42L);

    System.out.println(first == second); // true, if Book#42 exists
}
```

The same ID within the same Context reuses the existing managed entity. However, when opening a new session, the entity can be instantiated as a new Java object, even though the factory is the same:

```java
Book first;
try (Session s1 = sessionFactory.openSession()) {
    first = s1.find(Book.class, 42L);
}

Book second;
try (Session s2 = sessionFactory.openSession()) {
    second = s2.find(Book.class, 42L);
}

// If both found Book#42:
System.out.println(first == second); // false, typically
```

In terms of state, `first` became detached after `s1` closed, and `second` also became detached when `s2` closed. Both objects may carry the same primary key; they are not the same Java reference.

### Is the Second-Level Cache Shared?

Hibernate can be configured with a **second-level cache (L2)** at factory scope to reuse entity/collection state across sessions. If enabled and configured properly, a new session can retrieve data from L2 instead of issuing a `SELECT`.

However:

- L2 is a **configurable** mechanism; full L2 caching for all entities is not enabled by default.
- L2 stores state for hydrating entities; it does not merge independent sessions into a single Persistence Context.
- Each session still requires its own managed instance; sharing L2 **does not make `bookInA == bookInB` become `true`**.
- The query cache is a separate mechanism related to query results, and does not replace the L1 identity map.

| Scope | Stores | Purpose |
| --- | --- | --- |
| One `Session` | Managed entities and Persistence Context state | Preserves object identity and tracks changes |
| One `SessionFactory` | Mapping metadata and services; optionally L2 cache | Reuses infrastructure and cached data across multiple sessions |
| Database | Committed data according to transaction rules | Durable storage source |

## 8. Relationship Between Session, Transaction, and JDBC Connection

Three concepts need to be separated:

1. **`Session`:** the Hibernate session and Persistence Context for interacting with entities.
2. **`Transaction`:** the consistency scope with commit/rollback.
3. **JDBC `Connection`:** the physical or logical connection that Hibernate coordinates acquiring from the connection provider.

There is no universal rule that "opening a Session immediately claims a JDBC Connection and holds it until close." Hibernate can **acquire a connection on demand** and **release it according to its connection handling strategy**, depending on configuration, transaction, and environment. Even so, abnormally long sessions or transactions can still hold resources and impact the pool.

### Connection Pool Operates Independently from SessionFactory

A connection pool holds a set of reusable connections. Multiple sessions across multiple threads can borrow connections from the same pool and return them when finished.

```mermaid
flowchart LR
    SF["SessionFactory"] --> SA["Session A"]
    SF --> SB["Session B"]
    SF --> SC["Session C"]
    SA --> CP["Connection pool"]
    SB --> CP
    SC --> CP
    CP --> C1["Connection 1"]
    CP --> C2["Connection 2"]
    CP --> C3["Connection 3"]
```

The number of existing `Session` instances **does not necessarily equal** the number of open physical connections. The pool can limit concurrent connections; when all connections are busy, threads may have to wait or receive a timeout error.

Therefore, performance should be considered at two layers:

- **Factory:** should be reused; avoid unnecessarily initializing multiple sets of Hibernate metadata/services.
- **Session/transaction:** should be kept short-lived and closed promptly; avoid dangling transactions, connections held too long, and oversized Persistence Contexts.

A factory is not a replacement for a pool. Depending on the application model, the pool may be owned by HikariCP, the application server, or a Hibernate connection provider. Closing the factory only releases resources under its ownership; external resources have lifecycles managed by their respective components.

## 9. SessionFactory and EntityManagerFactory in Jakarta Persistence

Hibernate supports two common ways of working:

| Hibernate native API | Jakarta Persistence (JPA) | Meaning |
| --- | --- | --- |
| `SessionFactory` | `EntityManagerFactory` | Shared factory that creates persistence operation objects |
| `Session` | `EntityManager` | Persistence Context and entity operations |
| `Transaction` | `EntityTransaction` or container-managed transaction | Commit/rollback boundary |

In modern Hibernate versions, `SessionFactory` also implements the `EntityManagerFactory` interface, and `Session` is compatible with `EntityManager` by provider design. Conceptually for lifecycle:

- `EntityManagerFactory` is safe to share across threads per the JPA specification.
- `EntityManager` must not be used concurrently by multiple threads.
- `EntityManagerFactory` typically lives for the duration the persistence unit is used.
- `EntityManager` is typically created/obtained per transaction or unit of work.

There is no need to convert an entire application to the native API just to achieve factory shareability; JPA already provides the equivalent model.

### Using with Spring Boot and `@Transactional`

In a Spring JPA application, the common approach is to let Spring manage `EntityManagerFactory`, the transaction manager, and the `EntityManager` scope:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void rename(Long bookId, String newTitle) {
        Book book = entityManager.find(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }
        book.setTitle(newTitle);
        // Spring completes the transaction; Hibernate flushes when appropriate.
    }

    @Transactional(readOnly = true)
    public String findTitle(Long bookId) {
        Book book = entityManager.find(Book.class, bookId);
        return book == null ? null : book.getTitle();
    }
}
```

`BookService` can be a Spring singleton. Understand that the `EntityManager` injected via `@PersistenceContext` in the standard Spring model is **a proxy/handle routing to the EntityManager bound to the current transaction/context**, not a claim that "one real EntityManager is shared by all threads."

When using `@Transactional`, the framework handles opening/closing or binding/unbinding the persistence context according to configuration, commit/rollback, and connection management. Manually opening an extra `Session` inside a service already managed by Spring transactions can create an unintended independent session and transaction.

### When to Use `getCurrentSession()`?

Hibernate provides `SessionFactory.getCurrentSession()` to obtain a session bound to a **current-session context**. It differs from `openSession()`:

| API | Meaning |
| --- | --- |
| `openSession()` | Opens a new session; the calling code is responsible for closing it or explicitly transferring ownership |
| `getCurrentSession()` | Obtains the current session from a configured and appropriately bound context |

`getCurrentSession()` **does not automatically work in every Java program**. It requires a current-session context mechanism, such as framework transaction management integration or appropriate Hibernate configuration. Do not rely on a "global" session magically appearing on every thread.

Conceptual example in an environment with a properly configured current-session context:

```java
@Transactional
public void updateWithHibernateSession() {
    Session session = sessionFactory.getCurrentSession();
    Book book = session.find(Book.class, 42L);
    if (book != null) {
        book.setTitle("Updated in transaction");
    }
}
```

This example only applies if Spring/Hibernate has bound the corresponding `SessionFactory` to the context and transaction; for applications using the Spring JPA-provided `EntityManager`, the direct approach in the `BookService` example above is usually clearer.

## 10. How Many SessionFactories Should an Application Have?

There is no rigid rule of "always exactly one factory for every application." The pragmatic rule is **one factory per independent persistence configuration set that needs to be maintained**.

Some common cases:

| Scenario | Common Approach |
| --- | --- |
| One database, one entity/mapping set, one Hibernate configuration | One shared `SessionFactory` |
| Multiple modules in the same application accessing one persistence unit | Share the factory via dependency injection |
| Two independent databases with different configurations, credentials, or mappings | May require two factories |
| Multiple distinct JPA persistence units | Each persistence unit typically has one `EntityManagerFactory` |
| Multi-tenant application | Can use one factory with multi-tenancy support, or multiple factories depending on architecture |
| A specialized batch job | Usually still reuses the factory; consider `StatelessSession` if the operation model allows |

### Multi-Tenancy: Do Not Mix Up Data Scopes

If Hibernate is configured for multi-tenancy, one `SessionFactory` can serve multiple tenants while **each session is bound to the appropriate tenant context**. How tenants are resolved, connections are routed, and isolation is enforced depends on the implemented multi-tenancy strategy.

Sharing the factory **does not allow omitting the tenant identifier**. A session handling tenant A must not be arbitrarily handed over to a task for tenant B. Furthermore, if each tenant has distinct schemas, mappings, or configurations beyond what can be shared in common, the architecture may require separate persistence units/factories.

### Why Not Mechanically Create a Factory per Tenant or per Request?

Each factory adds metadata, caches/services, and initialization overhead. With a large number of tenants, multiplying factories per tenant can significantly increase memory usage and the number of connection pools. Before using multiple factories, verify whether the differences genuinely require configuration isolation or can be solved using Hibernate's standard multi-tenancy mechanism.

## 11. Session Lifecycle: Short-Lived Yet Sufficient for the Unit of Work

A session should normally live for the scope of a well-designed business operation, for example:

```text
HTTP request -> Service -> Transaction
                          |
                          +-> Session / Persistence Context
                          |      +-> find(entity)
                          |      +-> modify managed entity
                          |      +-> flush
                          |
                          +-> commit/rollback
                          +-> release Session
```

This is a typical model, not an absolute uniformity. In some systems:

- One request may execute multiple independent transactions.
- One transaction may coordinate multiple repository operations on the same session/context.
- An application-managed session may live across more than one transaction, though stale data and Context size must be controlled.
- Spring can configure Open Session/EntityManager in View to keep the context alive for the remainder of a web request. That affects lazy loading and database access scope.

**A session is not synonymous with a transaction.** Opening a session does not implicitly start a transaction; transactions can start and end within the lifecycle of a session. However, in standard CRUD, session and transaction boundaries are usually tightly aligned for clarity and easy resource release.

### Should a Session Be Kept Open Across Multiple Screens?

Some long-running workflows may use an extended Persistence Context or a session spanning multiple steps. This requires considering:

- Entities managed for a long time cause the Context to grow, consuming memory.
- Loaded state may become stale relative to the database.
- Transaction boundaries must be clearly defined; do not hold a database transaction open while waiting for user thinking or input.
- Do not use the same stateful session concurrently on two threads.
- A strategy is needed for handling detached data, merging, and optimistic locking when workflows span long durations.

For most short APIs, storing IDs or DTOs between requests and creating a session/context for the next transaction is usually simpler and easier to control.

## 12. Resource Management and Error Handling

### Close the Session Where It Is Owned

The most important rule for native Hibernate code:

```java
try (Session session = sessionFactory.openSession()) {
    // Query or process inside a transaction.
} // session.close() is called automatically
```

If a repository calls `openSession()` itself, the repository or an enclosing unit-of-work must be responsible for closing the session. If the framework provides a transaction-scoped session, **let the framework close it**. Do not manually close a container-managed current session mid-way while other components in the same transaction still need it.

### Rollback When a Transaction Fails

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        // Business operations that may throw an error.
        tx.commit();
    } catch (RuntimeException error) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw error;
    }
}
```

After a Hibernate/JDBC-related error, do not assume the session and managed state remain consistent to continue handling other business logic. The safe path is typically to roll back, release the session, and start a new unit of work.

In systems with framework-managed transactions, handle rollbacks according to the framework's rules (such as `@Transactional` and rollback rules in Spring). Do not manually call `commit()` or `close()` on resources owned by the container without a clear reason.

### Close the Factory on Application Shutdown

Native applications must ensure they call:

```java
sessionFactory.close();
```

Ideally, the component owning the factory performs this during the shutdown sequence. With Spring, if the factory is a Spring-managed bean, the container can invoke the appropriate destroy method when the application context closes.

During shutdown, coordinate stopping new incoming work and letting in-flight work complete according to application policy before releasing the factory. Closing the factory while threads are still using sessions can cause active operations to fail.

## 13. Common Design Mistakes

### 13.1. Building a Factory on Every Query Call

```java
public Book find(Long id) {
    try (SessionFactory factory = HibernateBootstrap.buildSessionFactory();
         Session session = factory.openSession()) {
        return session.find(Book.class, id);
    }
}
```

This approach repeats very expensive mapping and service bootstrapping. Additionally, returning `Book` directly after the session closes leaves it detached; if there are unloaded lazy associations, accessing them outside the session can fail. Build the factory for the application lifecycle and clearly define the return data of repositories/services.

### 13.2. Using One Session for All Requests

```java
private static Session session; // Should not be shared this way.
```

A session contains a Persistence Context and internal state, and is not meant for concurrent access. Even if synchronized locks force requests to take turns, a long-lived session still causes stale state, memory growth, and mixed transaction boundaries. Replace it with a shared factory and a dedicated session per unit of work.

### 13.3. Assuming a Shared Factory Means Shared Entity Objects

Using the same `SessionFactory` does not mean sessions will manage the same Java object. The results of `sessionA.find(Book.class, 42L)` and `sessionB.find(Book.class, 42L)` normally do not satisfy `==`, even though both objects represent the same record.

If an entity needs to be identified across multiple requests, use a **stable identifier** and appropriate business key, not Java object reference equality.

### 13.4. Opening a Session Without Closing It

The bug might not appear immediately, but gradually causes Persistence Context bloat and holds related resources longer than needed. In framework-based applications, the equivalent symptom is manually creating sessions without managing their lifecycle or inconsistently binding transactions.

### 13.5. Treating SessionFactory as a "Single JDBC Connection"

One factory typically coordinates multiple connections from a pool; each session can use different connections at different times. Sharing a factory does not force all requests to run sequentially through a single connection. Actual concurrency also depends on pool size, the database, and transactions.

### 13.6. Confusing Thread Safety with Concurrent Update Safety

The factory is thread-safe, yet two transactions can still read the same old version and both attempt to modify a record. Use `@Version` or appropriate locking to prevent lost updates, rather than relying on both requests using the same factory.

### 13.7. Creating Multiple Factories Without Managing Accompanying Resources

Two factories can create two sets of services, caches, and even separate pools if configured that way. Inside a container, verify who owns the `DataSource`, pool, and factory so everything is closed in the right place, avoiding leaked connections after a module is unloaded or an application context is reinitialized.

## 14. Combined Scenario: Three Requests and One Factory

Suppose an application has a singleton `BookService`, one shared `SessionFactory`, and separate transactions:

```text
T0: Application starts
    -> creates SessionFactory F

T1: Request A arrives
    -> opens Session SA from F
    -> loads Book#10 in Context A

T2: Request B arrives
    -> opens Session SB from F
    -> loads Book#10 in Context B
    -> Book object in B is different from A's object

T3: Request A modifies Book#10
    -> flushes and commits Transaction A
    -> closes SA

T4: Request B also attempts to modify Book#10
    -> depending on version/isolation and changes, a conflict may occur
    -> processes commit or rollback for Transaction B
    -> closes SB

T5: Request C arrives
    -> still opens Session SC from F
    -> SessionFactory F has not been closed

T6: Application shuts down
    -> closes F
```

Sharing boundaries derived from this:

- `F` is safe when A, B, and C concurrently call it to create sessions.
- `SA`, `SB`, and `SC` are three independent sessions and must not be passed to one another for concurrent use.
- Each session has its own L1 cache, dirty checking, and entity management lifecycle.
- Commit results depend on transactions, the database, and locking mechanisms; the factory does not automatically synchronize all Java objects across sessions.
- The factory maintains infrastructure between requests and is closed when the application terminates.

## 15. Practical Implementation Rules

| When you need… | Appropriate Approach |
| --- | --- |
| Multiple repositories/services operating on one database | Inject and reuse one `SessionFactory` or `EntityManagerFactory` |
| Handling multiple concurrent requests | Each unit of work uses its own session/context provided by the framework or application |
| Sharing the same transaction across repositories | Use a transaction manager and current context, or pass the session with a clear scope |
| Reducing database connection overhead | Configure an appropriate `DataSource` and connection pool |
| Reusing entity state across sessions | Consider configuring an L2 cache based on data characteristics |
| Automatic commit/rollback in Spring | Use `@Transactional` and a Spring-managed session/entity manager |
| Avoiding resource leaks in native Hibernate | Use `try-with-resources` for sessions; close the factory at shutdown |
| Accessing multiple databases or multiple tenants | Design appropriate persistence units/tenant routing, determining factory count from actual configuration |

### Self-Check Questions

**1. Can a Spring singleton service inject a `SessionFactory`?**  
Yes. The factory is designed to be shared across threads. If the service opens a session for each task, it must coordinate transactions properly and close the session accordingly.

**2. Can a Spring singleton service hold a real `Session` in a field for all requests to use?**  
No. A stateful `Session` is not thread-safe and holds a Persistence Context belonging to a specific unit of work.

**3. If two sessions share a factory and load the same `Book#42`, is `bookA == bookB` true?**  
Normally no. Each session has its own managed instance. Even if an L2 cache is enabled, this rule does not change.

**4. Is a new `SessionFactory` needed for each transaction?**  
No. Normally each transaction obtains an appropriate session/context from the existing factory.

**5. Does opening a Session always acquire a JDBC Connection immediately?**  
Not necessarily. When connections are acquired and released depends on configuration and Hibernate's connection handling strategy.

**6. Must there be exactly one SessionFactory for the entire system?**  
Not necessarily. If there are multiple persistence units or independent database/mapping configurations, the system may use multiple factories. The decision is based on configuration and resource boundaries, not the number of requests.

## Conclusion

`SessionFactory` is **long-lived Hibernate infrastructure with significant initialization cost that is safe to share** across multiple components, requests, and threads within the same persistence configuration. `Session` is a **stateful working context that requires a clear usage scope and must not be used concurrently**. Transactions govern commit/rollback; the connection pool manages JDBC connections; the Persistence Context and first-level cache belong to the session rather than being shared simply because they come from the same factory.

The most suitable design is typically to **build the factory once for the application lifecycle, create or obtain a session per unit of work, complete the transaction, close the session where it is owned, and close the factory when the application shuts down**.
