# Relationship Between `EntityManagerFactory` and `SessionFactory`, and Between `EntityManager` and `Session`

## 1. Overview

When working with relational databases using Hibernate, developers commonly encounter four types: `EntityManagerFactory`, `SessionFactory`, `EntityManager`, and `Session`. They do not represent four independent systems. They are **two corresponding API pairs at two levels**:

- **Jakarta Persistence (JPA)** defines `EntityManagerFactory` and `EntityManager` as standard interfaces so applications can work with data with minimal coupling to a specific ORM provider.
- **Hibernate ORM** provides `SessionFactory` and `Session`, extending the corresponding standard interfaces and adding Hibernate-specific capabilities.

In modern Hibernate (Hibernate 6.x/7.x, using `jakarta.persistence`), the Java type relationship is:

```java
// Illustration of the inheritance relationship, not the library's full source code.
interface SessionFactory extends EntityManagerFactory { /* Hibernate API */ }
interface Session extends EntityManager { /* Hibernate API */ }
```

Key point: **`SessionFactory` is also an `EntityManagerFactory`; `Session` is also an `EntityManager`**. When Hibernate is the JPA provider, the same ORM engine can be used through either the standard API or Hibernate-specific APIs.

```mermaid
classDiagram
    direction TB
    class EntityManagerFactory {
        <<Jakarta Persistence>>
        +createEntityManager()
        +close()
    }
    class SessionFactory {
        <<Hibernate ORM>>
        +openSession()
        +getCurrentSession()
    }
    class EntityManager {
        <<Jakarta Persistence>>
        +persist(entity)
        +find(type, id)
        +flush()
        +close()
    }
    class Session {
        <<Hibernate ORM>>
        +byId(type)
        +doWork(work)
    }

    EntityManagerFactory <|-- SessionFactory : extends
    EntityManager <|-- Session : extends
    EntityManagerFactory "1" --> "0..*" EntityManager : creates
    SessionFactory "1" --> "0..*" Session : opens
```

Two perspectives should be distinguished:

1. **Interface inheritance relationship:** Hibernate extends the Jakarta Persistence contracts.
2. **Creation and usage relationship:** one long-lived factory creates many short-lived sessions, each managing a *persistence context*.

## 2. `EntityManagerFactory` and `SessionFactory`: The Factory Level

### 2.1. `EntityManagerFactory` in Jakarta Persistence

`jakarta.persistence.EntityManagerFactory` is the standard interface tied to a **persistence unit**: a set of entities, ORM mappings, and data access configuration. Its main roles are:

- Creating `EntityManager` instances via `createEntityManager()`.
- Providing model metadata and shared utilities via `getMetamodel()`, `getCriteriaBuilder()`, and `getCache()`.
- Managing factory resources; releasing them via `close()` when the application or persistence unit lifecycle ends.

In Java SE, it can be bootstrapped using the standard API:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("shopPU");
```

`shopPU` is the persistence unit name declared in configuration, such as `META-INF/persistence.xml`, with Hibernate selected as the JPA provider. That line is the factory initialization step, **not** a transaction or a fixed JDBC connection.

### 2.2. `SessionFactory` in Hibernate

`org.hibernate.SessionFactory` is Hibernate's extended factory interface. It serves the same foundational purpose while adding specific APIs, such as:

- `openSession()` to open an independent `Session` that the application is responsible for closing.
- `getCurrentSession()` to retrieve the session bound to the current context **when the application has configured an appropriate current-session mechanism**.
- Accessing Hibernate's services, metadata, statistics, and specialized features.

Because `SessionFactory extends EntityManagerFactory`, a `SessionFactory` can be passed anywhere an `EntityManagerFactory` is expected:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;

void inspectJpaFactory(EntityManagerFactory factory) {
    System.out.println(factory.isOpen());
}

void useHibernateFactory(SessionFactory sessionFactory) {
    inspectJpaFactory(sessionFactory); // Valid: subtype -> supertype.
}
```

Conversely, a variable typed as `EntityManagerFactory` does not directly allow calling `openSession()`. To use Hibernate APIs, ask the provider to return the corresponding interface:

```java
EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("shopPU");

SessionFactory sf = emf.unwrap(SessionFactory.class);
// Can now use sf.openSession(), sf.getStatistics(), ...
```

`unwrap` is the standard API supporting access to provider-specific objects. The example above works when the provider is Hibernate and supports the requested type; **it must not be treated as portable code** across another JPA provider. In applications with a framework or container, the injected object is sometimes a proxy, so `unwrap` usually communicates intent more clearly than direct casting.

### 2.3. Are Two Separate Factories Running Simultaneously?

**Not necessarily.** When Hibernate provides `EntityManagerFactory`, its implementation simultaneously fulfills the `SessionFactory` contract. Therefore, the two API names are usually **two views onto the same ORM infrastructure**: entity metadata, service management, connection configuration, and second-level cache (if enabled).

```text
Persistence unit: shopPU
          |
          v
    Hibernate factory
       /         \
      v           v
EntityManagerFactory    SessionFactory
  (JPA view)         (Hibernate view)
```

However, an application **can still intentionally bootstrap multiple factories**; each newly created factory has its own lifecycle and resources. Avoid calling both `Persistence.createEntityManagerFactory(...)` and another `buildSessionFactory()` method just to obtain both interfaces. Doing so easily creates two independent, unnecessary sets of resources.

### 2.4. How Long Does a Factory Live?

`EntityManagerFactory`/`SessionFactory` typically:

- **Has significant startup cost:** reads metadata, builds mappings, initializes ORM services and mechanisms.
- **Is designed to be safely shared across multiple threads**; typically one factory is created per persistence unit for the application's lifetime.
- **Is not a JDBC `Connection` or connection pool.** The factory uses connection/`DataSource` configuration and may interact with a pool; borrowing or returning connections depends on integration and execution timing.
- Should only be closed at application shutdown or when deliberately stopping the persistence unit; never close it after every request.

## 3. `EntityManager` and `Session`: The Session Level

### 3.1. What Does `EntityManager` Do?

`jakarta.persistence.EntityManager` is the standard API entry point for working with entities:

| Operation | JPA API example | Meaning |
|---|---|---|
| Add a new entity | `em.persist(order)` | Places a new entity into the persistence context to be written to the DB upon synchronization. |
| Find by primary key | `em.find(Order.class, id)` | Finds an entity; prefers an object already managed by the context if present. |
| Get reference | `em.getReference(Order.class, id)` | Obtains a reference by identifier, potentially loading data lazily. |
| Remove | `em.remove(order)` | Marks a managed entity for deletion upon synchronization. |
| Query | `em.createQuery("select o from Order o", Order.class)` | Creates a JPQL query. |
| Synchronize | `em.flush()` | Pushes pending changes to the DB within an appropriate transaction scope. |
| Clear managed state | `em.clear()` | Detaches entities from the persistence context. |
| End session | `em.close()` | Closes an application-managed entity manager. |

Each `EntityManager` works with a **persistence context**: a set of managed entity instances together with their initial/current state so Hibernate can perform identity mapping and dirty checking. A persistence context usually corresponds to one working session and may span a single transaction or longer depending on how it is managed.

### 3.2. What Does `Session` Add?

`org.hibernate.Session` extends `EntityManager`. Consequently, a session has operations like `persist`, `find`, `createQuery`, `flush`, `remove`, etc. just like JPA, alongside Hibernate-specific capabilities such as `byId(...)` access, working directly with JDBC via `doWork(...)`, or managing Hibernate filters.

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

void saveWithJpa(EntityManager em, Order order) {
    em.persist(order);
}

void saveWithHibernate(Session session, Order order) {
    saveWithJpa(session, order); // Session is an EntityManager.
}
```

If you already have a Hibernate-managed `EntityManager` and need a native feature:

```java
EntityManager em = /* EntityManager provided by Hibernate */;
Session session = em.unwrap(Session.class);

// session shares the ORM operation context of this EntityManager.
// No need to create a new session just to use the native API.
```

This snippet only illustrates `unwrap`; the `em` variable must come from the application's configuration or framework and must be in a valid lifecycle state. When using Spring/Jakarta EE, `em` may be a proxy forwarding to the current session rather than a direct Hibernate object.

### 3.3. Is `Session` a JDBC `Connection`?

**No.** `Session` is the object that manages the persistence context, entities, and queries; `Connection` is the JDBC resource that executes SQL. Hibernate can acquire a connection when needed and release it according to the connection management strategy. Opening a session **does not automatically mean** immediately opening a physical connection or starting a transaction.

### 3.4. Sessions Are Not Safe for Concurrent Sharing

A factory can be shared across threads, but **`EntityManager`/`Session` is not thread-safe**. Do not place a session in a `static` field or singleton for multiple requests to operate on concurrently. Instead, each thread of work or unit of processing gets its own context and closes/releases it at the right time.

For example, two `EntityManager` instances created from the same `EntityManagerFactory`:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Order a = em1.find(Order.class, 1L);
    Order b = em2.find(Order.class, 1L);

    // a and b may represent the same DB row,
    // but they belong to two independent persistence contexts.
} finally {
    em1.close();
    em2.close();
}
```

Within the **same** persistence context, an entity identifier usually maps to a single managed Java instance. Across **two** contexts, Hibernate does not guarantee that two entity references will be the same Java object. Second-level cache (if enabled) can share cached data, **not merge two persistence contexts**.

## 4. Lifecycle Relationship: One Factory, Many Sessions

```mermaid
sequenceDiagram
    participant App as Application
    participant Factory as EMF / SessionFactory
    participant Context as EM / Session
    participant DB as Database

    App->>Factory: Bootstrap once
    App->>Factory: createEntityManager() / openSession()
    Factory-->>App: Dedicated session
    App->>Context: Begin transaction
    App->>Context: persist / find / modify entity
    Context->>DB: SQL as needed, flush or commit
    DB-->>Context: Result
    App->>Context: commit or rollback
    App->>Context: close()
    Note over App,Factory: Subsequent units of work get their own sessions
    App->>Factory: close() on application shutdown
```

A common pattern in resource-self-managed applications:

1. At startup: create one `EntityManagerFactory`/`SessionFactory`.
2. When handling a unit of work: create an `EntityManager`/`Session` and start the appropriate transaction.
3. Operate on entities. Hibernate tracks state and emits SQL on `flush`, queries, or `commit` depending on configuration.
4. `commit` on success, `rollback` on failure; close the session to release resources.
5. When the application shuts down: close the factory.

**Note:** `flush()` does not replace `commit()`. `flush()` synchronizes changes with the database within the transaction scope, whereas `commit()` decides transaction completion. Transaction management can be handled by the application, Spring, or Jakarta EE.

## 5. Complete Jakarta Persistence (JPA) Example

Assume the application has configured persistence unit `shopPU` and mapped the following entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String code;

    protected Order() { }

    public Order(String code) {
        this.code = code;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
}
```

The following code uses a persistence unit with `RESOURCE_LOCAL` transaction type, such as a simple Java SE application:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class JpaExample {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("shopPU");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    Order order = new Order("ORD-001");
                    em.persist(order);

                    tx.commit();
                    System.out.println("Created order id = " + order.getId());
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

**Step-by-step explanation:**

- `Persistence.createEntityManagerFactory("shopPU")` asks the JPA provider to initialize the factory. If Hibernate is the provider, this factory can be `unwrap`ped to `SessionFactory`.
- `emf.createEntityManager()` creates a unit for managing entities. With Hibernate, this entity manager can be `unwrap`ped to `Session`.
- `tx.begin()` opens an application-managed (`RESOURCE_LOCAL`) transaction.
- `em.persist(order)` marks the new entity as managed and schedules an insert operation; when SQL runs can depend on the ID generation strategy, flush, and Hibernate.
- `tx.commit()` synchronizes required changes and commits the transaction. `rollback()` handles the error path, `em.close()` closes the session, and `emf.close()` closes the factory when no longer needed.

In environments using **JTA** or framework-managed transactions, do not use `em.getTransaction()` the same way as the `RESOURCE_LOCAL` example; let the transaction manager handle the transaction lifecycle.

## 6. Hibernate API Example and Conversion

### 6.1. Using `SessionFactory.openSession()`

In the next example, we obtain Hibernate's factory from the JPA bootstrap to avoid creating two separate factories:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class HibernateExample {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("shopPU");

        try {
            SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);

            try (Session session = sessionFactory.openSession()) {
                Transaction tx = session.beginTransaction();
                try {
                    session.persist(new Order("ORD-002"));
                    tx.commit();
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }
            }
        } finally {
            emf.close();
        }
    }
}
```

`Session` can be used with `try-with-resources` because it supports `close()`. **Do not also call `sessionFactory.close()`** in this example because `sessionFactory` was unwrapped from `emf` and belongs to the same factory managed by `emf.close()`.

### 6.2. Accessing Native Features from JPA Code

If most of the application is designed around JPA, yet some places need Hibernate-specific APIs:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.Session;
import org.hibernate.SessionFactory;

// Assume emf and em were created by the application and are open.
SessionFactory hibernateFactory = emf.unwrap(SessionFactory.class);
Session hibernateSession = em.unwrap(Session.class);

// Continue operating on the same persistence context as em.
Order found = hibernateSession.find(Order.class, 1L);
```

The two `unwrap` calls operate at **two different levels**:

- `emf.unwrap(SessionFactory.class)` switches the view at the factory level.
- `em.unwrap(Session.class)` switches the view at the session level, allowing continued use of the existing persistence context.

Do not open a separate `sessionFactory.openSession()` just to work with entities already managed by `em`: a new session has its own context, increasing synchronization and transaction management complexity.

### 6.3. How Does `openSession()` Differ from `getCurrentSession()`?

| Method | Meaning | Lifecycle notes |
|---|---|---|
| `sessionFactory.openSession()` | Creates a new independent session. | Application typically manages transactions and closes the session itself. |
| `sessionFactory.getCurrentSession()` | Returns the session bound to the current context. | Requires current-session integration/configuration; management/closing depends on the environment. |
| `emf.createEntityManager()` | Creates an application-managed entity manager using the JPA API. | Application closes via `em.close()` when work completes. |
| Inject `EntityManager` via framework/container | Receives a handle to a framework/container-managed context. | Framework/container is responsible for transaction binding and resource release. |

Do not assume `getCurrentSession()` always works right after `openSession()`, or that every call creates a new session; the mechanisms of the two methods differ.

## 7. How This Works in Spring and Jakarta EE

In applications with dependency injection and a transaction manager, developers usually do not directly create/close factories or sessions inside each method. Example with Spring JPA integration:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void createOrder(String code) {
        em.persist(new Order(code));

        // Only when Hibernate's native API is genuinely needed:
        Session session = em.unwrap(Session.class);
        // Session extensions can be used here.
    }
}
```

In this setup, Spring holds the shared factory and supplies an entity manager/session matching the active transaction through its integration mechanism. The injected `EntityManager` may be a proxy, so **do not store the underlying session for use outside transaction boundaries**, and do not manually close a container/framework-managed `em`.

Jakarta EE applies a similar idea via `@PersistenceContext` and container-managed transactions. Applications can choose `@PersistenceUnit` if they genuinely need access to the factory; most business code only needs `EntityManager`.

## 8. Important Misconceptions

| Misconception | Correct understanding |
|---|---|
| `EntityManagerFactory` and `SessionFactory` are two separate ORM layers that must both be initialized. | `SessionFactory` extends `EntityManagerFactory`; Hibernate can serve both APIs through the same factory. |
| `EntityManager` is only for JPA, while `Session` is an unrelated persistence mechanism. | `Session` extends `EntityManager` and uses Hibernate's same persistence context mechanism. |
| `EntityManagerFactory` creates one `EntityManager` used across the entire application. | The factory is typically long-lived; entity managers/sessions are provisioned per unit of work and not shared concurrently across threads. |
| Opening a session means starting an SQL transaction. | A session manages the context; a transaction must be started explicitly or bound by a framework/container. |
| Every session always holds one JDBC connection from open to close. | Acquiring, holding, and releasing connections depends on configuration and SQL execution timing. |
| `flush()` is equivalent to `commit()`. | `flush` synchronizes pending SQL; `commit` completes the transaction. |
| `unwrap` keeps code independent of Hibernate. | `unwrap(Session.class)` accesses Hibernate-specific APIs, thereby coupling that code to the provider. |
| Closing a session also closes the factory or pool. | Closing a session releases session resources; the factory has a longer lifecycle and is closed separately when the application stops using it. |
| Two sessions from the same factory share managed entities. | Each session has its own persistence context; second-level cache data does not merge two contexts into one. |

## 9. Which API to Choose for Which Situation?

**Prefer `EntityManagerFactory`/`EntityManager`** when developing applications following the Jakarta Persistence standard, writing domains/services/repositories using standard JPA operations, or wanting to limit coupling to a specific ORM provider. This is usually the right starting point when using Spring Data JPA, Spring JPA, or Jakarta EE.

**Use `SessionFactory`/`Session`** when the application intentionally targets Hibernate or needs native extensions not provided by JPA. You can keep the overall structure JPA-based and call `unwrap` only where specialized features are genuinely needed.

The lifecycle rule applies to both: **create the factory once and share it; create/bind sessions per unit of work; give transactions clear boundaries; close the exact resources you own**.

## 10. Self-Check Questions

**Question 1.** Can you call `createEntityManager()` on a `SessionFactory`?

**Yes.** Because `SessionFactory extends EntityManagerFactory`, inherited APIs remain usable.

**Question 2.** Given a Hibernate-provided `EntityManager em`, how do you call `Session` APIs?

**Use `em.unwrap(Session.class)`** when supported by the provider; this uses the working session corresponding to the current entity manager.

**Question 3.** Should two threads share one `EntityManager`?

**No.** Entity managers/sessions and persistence contexts are not designed for concurrent access; each unit of work thread needs its own appropriate context.

**Question 4.** Why shouldn't you create an `EntityManagerFactory` for every read/write?

Because the factory is ORM infrastructure with initialization overhead designed for long-lived reuse; `EntityManager`/`Session` are the short-lived objects.

**Question 5.** Do you need to initialize two factories to use both JPA and Hibernate APIs?

**No.** When Hibernate is the provider, you can initialize one factory via JPA and then call `unwrap(SessionFactory.class)`; similarly, a JPA session can call `unwrap(Session.class)`.

---

### References

- [Hibernate ORM JavaDoc — Hibernate native API extending JPA API](https://docs.jboss.org/hibernate/orm/current/javadocs/index.html)
- [Jakarta Persistence `EntityManagerFactory` API](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entitymanagerfactory)
- [Jakarta Persistence `EntityManager` API](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html)
- [Jakarta Persistence Specification — managing entity managers and persistence contexts](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
