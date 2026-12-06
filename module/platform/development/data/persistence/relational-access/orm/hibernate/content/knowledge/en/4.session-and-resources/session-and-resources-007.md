# Current Session and Execution Context Binding in Hibernate

In Hibernate ORM, a `Session` is where the application performs persistence operations such as saving, finding, querying, updating, or deleting entities. A frequent question is: **when multiple classes access data together, how do they use the right Session serving the same unit of work?**

Hibernate provides the method:

```java
Session session = sessionFactory.getCurrentSession();
```

However, a "current Session" is **not simply the most recently created Session**, not a single global Session for the entire application, nor does it magically appear on any thread. Hibernate requires a **mechanism to determine the execution context** (*current-session context*) to know which Session is "current."

This lesson clarifies what current Session means, how `getCurrentSession()` differs from `openSession()`, ways to bind a Session to a thread or transaction, resource lifecycle ownership, and pitfalls when using this mechanism in multi-threaded applications.

## 1. Session, SessionFactory, and Persistence Context

Three concepts have distinct scopes:

- **`SessionFactory`**: the object creating and managing Sessions, holding mapping metadata and shared configuration. Typically built once per persistence configuration and safely shared across threads.
- **`Session`**: the object handling persistence for a bounded duration, enabling entity operations and queries. It is Hibernate's native API, closely matching the role of Jakarta Persistence's `EntityManager`.
- **Persistence context**: the set of entities managed within a Session, along with an identity map and pending state changes needing synchronization. In standard Hibernate ORM, a Session wraps one persistence context bound to that Session's lifecycle.

Example:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;

public final class ProductReader {
    private final SessionFactory sessionFactory;

    public ProductReader(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Product find(Long id) {
        Session session = sessionFactory.getCurrentSession();
        return session.find(Product.class, id);
    }
}
```

This example assumes `Product` is a mapped entity **and the environment has configured an appropriate current-session context**. Simply calling `getCurrentSession()` without configuring a context can fail; later sections explain when this method works.

One crucial point: **a Session is not safe to share concurrently across threads**. Multiple services can share one `SessionFactory`, yet each unit of work should use a scoped Session and proper transaction management.

## 2. What Does "Current Session" Mean?

`SessionFactory.getCurrentSession()` asks Hibernate to look up the Session belonging to the **active context**. The context can be determined by:

- An active JTA transaction;
- The executing thread, under the `thread` strategy;
- A Session explicitly bound to the context by the application or framework, under the `managed` strategy;
- A custom mechanism via a `CurrentSessionContext` implementation.

Mental model:

```text
                SessionFactory
                     |
          getCurrentSession()
                     |
                     v
             CurrentSessionContext
                     |
          lookup by active context
               /      |       \
             JTA    Thread   Managed
               \      |       /
                     |
                     v
          Session for unit of work
                     |
                     v
             Persistence context
                     |
                     v
                 JDBC / DB
```

If two calls happen within **the same configured context** and the Session remains valid, they typically receive the same Session managed for that context:

```java
Session first = sessionFactory.getCurrentSession();
Session second = sessionFactory.getCurrentSession();

// Within the same active context:
boolean same = first == second; // normally true
```

That **does not mean** every call to `getCurrentSession()` everywhere gets the same Session. Different transactions, threads, or bound contexts can hold different Sessions.

Example of two independent requests:

```text
Request A / Transaction A -> Session A -> persistence context A
Request B / Transaction B -> Session B -> persistence context B
                               ^
                               |
                       shared SessionFactory
```

Session A and Session B may read the same data row yet hold two distinct entity instances in two persistence contexts. A Session-level identity map does not create a shared application-wide entity cache.

## 3. How Does `openSession()` Differ from `getCurrentSession()`?

Both methods return a Session, yet represent **two different ownership models**.

| Aspect | `sessionFactory.openSession()` | `sessionFactory.getCurrentSession()` |
|---|---|---|
| Purpose | Opens a brand-new Session | Retrieves the Session of the current context |
| Context relationship | Does not automatically place the new Session into the current-session context | Delegates to `CurrentSessionContext` |
| Return value across calls | Each call creates a new Session | Can return the same Session while the same context remains valid |
| Requires current-session context config? | No | Yes, via configuration or equivalent integration |
| Who manages closing the Session? | Whoever opened it, unless ownership is explicitly transferred | Depends on the context strategy and managing framework |
| Best suited for | Standalone tasks where resources are directly controlled by the caller | Multiple components participating in the same unit of work |
| Typical risks | Forgetting `close()`, opening multiple Sessions for one business flow | No bound Session, misconfigured context, misunderstanding who closes it |

Example of manually opening and closing a Session:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

public Product loadProduct(SessionFactory sessionFactory, Long id) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Product product = session.find(Product.class, id);
            tx.commit();
            return product;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

This demonstrates clear ownership: the caller opens the Session with `openSession()`, runs the transaction, and closes the Session via `try-with-resources`. The method returns an entity detached from the Session once the function exits; accessing unloaded lazy associations at that point can throw an error.

If replacing `openSession()` with `getCurrentSession()` in the snippet above, **do not mechanically retain `try-with-resources`**. The current Session may belong to a transaction manager or integration layer; closing it mid-transaction would break the managed lifecycle.

## 4. Core Extension Point: `CurrentSessionContext`

Hibernate uses the `org.hibernate.context.spi.CurrentSessionContext` contract to implement how a current Session is resolved for a `SessionFactory`. Standard context strategies are configured via the property:

```properties
hibernate.current_session_context_class=...
```

The value can be a Hibernate-supported strategy such as `jta`, `thread`, `managed`, or the class name of a suitable custom context implementation provided by the application.

Comparison:

| Context | Logical binding key | Who binds/resolves the Session? | Key Notes |
|---|---|---|---|
| `jta` | Active JTA transaction | Hibernate relies on JTA infrastructure and synchronization | Use in environments with genuine JTA |
| `thread` | Current thread | `ThreadLocalSessionContext` | Useful for Session-per-thread/unit-of-work; never equate thread with request |
| `managed` | Session bound to active thread | `ManagedSessionContext` and code/framework calling bind/unbind | Application must explicitly manage opening, binding, unbinding, and closing |
| Custom context | Implementation-dependent | Custom `CurrentSessionContext` | Must understand lifecycle, concurrency, and transaction integration |

Distinguish two concepts sometimes named similarly:

- **Current-session context** determines *which Session* binds to the context.
- **Transaction context** determines *which transaction* wraps SQL statements and when commit/rollback occurs.

They often travel together, yet are not identical. A Session can exist before a transaction begins or for a shorter duration than a transaction depending on the integration model. Having a current Session **does not guarantee** a valid active transaction exists.

### Hibernate Version Considerations

The property name above is a familiar Hibernate ORM configuration mechanism. How contexts initialize, defaults when JTA infrastructure is present, interaction with transaction managers, and lifecycle details can vary across versions/frameworks. Before picking a strategy, consult documentation for the **exact Hibernate version** and transaction mechanism your project uses. Especially in Spring Boot applications, standard JPA setup usually relies on a transaction-scoped `EntityManager` rather than requiring applications to configure this property directly.

## 5. `jta` Context: Session Bound to a JTA Transaction

JTA (*Jakarta Transactions*) provides transaction coordination in environments with a transaction manager. With a `jta`-style context, Hibernate resolves the Session associated with the current JTA transaction and uses appropriate synchronization to tie flushing/cleanup into the transaction lifecycle.

Conceptual flow:

```text
Transaction manager starts JTA transaction T1
    |
    +--> Service A -> getCurrentSession() -> Session S1
    |
    +--> Service B -> getCurrentSession() -> Session S1
    |
    +--> transaction commit / rollback
                         |
                         +--> flush/cleanup per integration
                         +--> end S1 scope
```

Within an active JTA transaction, participating components can share the current Session corresponding to that transaction. Once the transaction finishes, that transaction's current Session is no longer treated as an active session for the next transaction.

**Do not infer** that Hibernate "automatically creates a JTA transaction" when calling `getCurrentSession()`. A JTA transaction must be started by infrastructure such as a container, `@Transactional` interceptor, or equivalent transaction management code.

A business method running in a properly configured JTA environment might look like:

```java
import jakarta.transaction.Transactional;
import org.hibernate.Session;
import org.hibernate.SessionFactory;

public final class InventoryService {
    private final SessionFactory sessionFactory;

    public InventoryService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    @Transactional
    public void renameProduct(Long id, String name) {
        Session session = sessionFactory.getCurrentSession();
        Product product = session.find(Product.class, id);
        product.rename(name);
        // The transaction manager decides commit/rollback.
    }
}
```

The example assumes `@Transactional` is actually processed by a supporting container/framework and that Hibernate `SessionFactory` participates in that JTA transaction. Placing the annotation on a plain Java object instantiated via `new` **does not enable JTA** without interception infrastructure.

## 6. `thread` Context: Session per Execution Thread

The `thread` strategy uses `ThreadLocalSessionContext` to bind the current Session to the thread calling `getCurrentSession()`.

In a suitable native Hibernate configuration:

```properties
hibernate.current_session_context_class=thread
```

A simple Hibernate-managed session-per-transaction pattern can be:

```java
Session session = sessionFactory.getCurrentSession();
Transaction tx = session.beginTransaction();

try {
    Product product = session.find(Product.class, productId);
    product.rename("New Name");
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

With `ThreadLocalSessionContext`, Hibernate manages the current Session per thread and ties lifecycle cleanup to the transaction per this context's mechanism. Exact Session closing/cleanup behavior must be checked against the active version and integration. This example illustrates **usage in an environment specifying the `thread` strategy**, not a general rule that every `getCurrentSession()` caller is entitled to start transactions and close Sessions itself.

### Why Thread Is Not Synonymous with Request

Servers typically run on thread pools:

```text
Thread #12 -> Request A -> finishes
Thread #12 -> Request B -> finishes
Thread #12 -> Request C -> finishes
```

One thread can be reused across many requests. Conversely, one request can hop across multiple threads during asynchronous processing. If you write a custom ThreadLocal without cleaning it up at the right time, session data can leak into another request or be accessed by an unauthorized thread.

Therefore:

- Do not write an ad-hoc `static ThreadLocal<Session>` just to have a "thread-global Session."
- Always define when the transaction/unit of work ends and how cleanup occurs.
- With `CompletableFuture`, executors, or event loops, **do not assume** a thread-bound current Session automatically follows work onto another thread.
- Never use the same Session concurrently across multiple threads, even if those threads belong to one request.

The `thread` context is one specific Hibernate strategy, not a universal standard for every web or reactive application.

## 7. `managed` Context: Application Explicitly Binds and Unbinds

With `managed`, Hibernate does not arbitrarily pick a new Session for the caller. Integration code is responsible for **binding an open Session** into the context upon entering the unit of work, then **unbinding and closing** upon completion.

Configuration:

```properties
hibernate.current_session_context_class=managed
```

The utility/interface typically used is `org.hibernate.context.internal.ManagedSessionContext`. Although the package name contains `internal`, this is a binding control mechanism provided by Hibernate for the `managed` context in versions containing this class; limit direct coupling to bootstrap/infrastructure layers and check version-specific docs.

Illustrative example of a synchronous boundary on a single thread:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;
import org.hibernate.context.internal.ManagedSessionContext;

public final class HibernateUnitOfWork {
    private final SessionFactory sessionFactory;

    public HibernateUnitOfWork(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void execute(Runnable work) {
        Session session = sessionFactory.openSession();
        Transaction tx = null;

        try {
            ManagedSessionContext.bind(session);
            tx = session.beginTransaction();

            work.run(); // Repositories can use getCurrentSession().

            tx.commit();
        } catch (RuntimeException | Error ex) {
            if (tx != null && tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
            }
            throw ex;
        } finally {
            ManagedSessionContext.unbind(sessionFactory);
            session.close();
        }
    }
}
```

Repository used inside the boundary:

```java
public final class ProductRepository {
    private final SessionFactory sessionFactory;

    public ProductRepository(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Product get(Long id) {
        return sessionFactory.getCurrentSession().find(Product.class, id);
    }

    public void saveNew(Product product) {
        sessionFactory.getCurrentSession().persist(product);
    }
}
```

And usage:

```java
unitOfWork.execute(() -> {
    Product product = repository.get(42L);
    product.rename("Laptop");
    // No need to pass Session through every method.
});
```

Meaning of the example:

1. `execute` is the **lifecycle owner**: opens Session, binds, starts transaction, decides commit/rollback, unbinds, and closes.
2. The repository only fetches the current Session to query and modify entities; it must not close the Session itself.
3. Because `managed` does not create transactions automatically, the boundary must coordinate the transaction.
4. Calling the repository outside `execute` or after `unbind` can fail to retrieve a current Session.
5. The example uses a synchronous callback. Never share this single Session across parallel tasks.

An architectural note: `ManagedSessionContext` is a manual integration option for understanding or building native Hibernate boundaries. Applications already using Spring/JTA should normally rely on the framework's transaction manager, avoiding running two competing Session management mechanisms without clear design.

### When to Watch Out for Nested Units of Work

If `execute` is called recursively on the same thread, the inner boundary could bind a different Session, leaving outer business logic without the Session it expects. The example assumes **non-nested boundaries**. Real systems must explicitly define a policy: join the active transaction, start a new one via framework mechanisms, or reject nested calls. That is why an established transaction manager is usually preferable to hand-rolling overly simple abstractions.

## 8. Current Session in Spring and Jakarta Persistence

Many projects use Spring Data JPA or Spring Boot with Hibernate as the provider. In standard JPA setups, the API called directly by application code is **`EntityManager`**, managed by Spring alongside transactions and persistence contexts.

Service example with Spring:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void renameProduct(Long productId, String newName) {
        Product product = entityManager.find(Product.class, productId);
        product.rename(newName);
    }
}
```

In this model:

- `@Transactional` starts or joins a transaction according to the configured transaction manager.
- `@PersistenceContext` provides access to an EntityManager tied to the Spring-managed persistence context.
- Managed entity mutations are flushed with the transaction.
- The service does not need `SessionFactory.getCurrentSession()` and must not manually call `close()` on a container/framework-managed EntityManager.

To access the native Hibernate API from `EntityManager`:

```java
import org.hibernate.Session;

Session hibernateSession = entityManager.unwrap(Session.class);
```

This is the standard way to reach the underlying `Session` under a Hibernate provider. It requires neither writing custom `ThreadLocal`s nor calling `ManagedSessionContext.bind`.

### Can `SessionFactory.getCurrentSession()` Be Used in Spring?

Yes, **when the SessionFactory and transaction manager are integrated with the corresponding current-Session mechanism**. For instance, native Spring Hibernate configurations can organize Sessions per transaction. However, do not assume any `SessionFactory` bean unwrapped from a JPA `EntityManagerFactory` supports calling `getCurrentSession()` without additional configuration/integration.

When an application primarily uses Spring Data JPA, a transaction-scoped `EntityManager` offers a clearer boundary. When choosing native Spring Hibernate, configure Hibernate/Spring's transaction manager and current-session context consistently instead of mixing two lifecycles.

### Notes on Proxies and `@Transactional`

Spring usually applies transactions via AOP proxies. Calling a method directly from another method in the **same object** (*self-invocation*) can bypass the transaction proxy. In that case, placing `@Transactional` without an actual active transaction can leave code accessing Sessions under false assumptions. Similarly, work spawned via `new Thread(...)` or another executor does not automatically inherit the caller thread's transaction.

## 9. Relationship Between Current Session, Transaction, and JDBC Connection

Three concepts are often lumped together:

```text
Execution context
    |
    v
Current Session
    |
    +--> Persistence context (managed entities, dirty checking)
    |
    +--> participates in transaction when configured/started
                    |
                    v
             JDBC connection(s)
                    |
                    v
                 Database
```

A Session **does not necessarily hold one JDBC connection from open until close**. Hibernate can delay acquiring connections until SQL is needed and uses connection release strategies governed by configuration and transactions. Accordingly:

- "Having a Session" does not mean "a physical connection is already open."
- "Having a Session" does not mean "a transaction has started."
- "Having called `flush()`" does not mean "having `commit()`ted."
- A separate EntityManager/Session still has its own persistence context, even when connecting to the same database.

Transactions remain essential for guaranteeing atomicity across multi-entity updates and controlling writes. Trying to keep one Session alive too long can cause the persistence context to retain many entities, increasing memory and making flushes costly.

### Example: Same Transaction, Multiple Repositories

```text
@Transactional placeOrder()
    |
    +--> customerRepository.findById(...) --\
    |                                      |
    +--> orderRepository.persist(...) -----+--> Session/Persistence context
    |                                      |    for the current transaction
    +--> stockRepository.decrease(...) ----/
    |
    +--> commit or rollback
```

When repositories share the persistence context mechanism integrated with the transaction manager, they operate within the same transaction and persistence context. If repository A independently calls `openSession()`, it may create a separate Session and fail to participate in the intended transaction model.

## 10. Who Is Responsible for Closing the Current Session?

**The most important rule is identifying the Session's owner before writing `close()`.**

| How Session is obtained | Typical Owner | When closed? |
|---|---|---|
| Application calls `openSession()` | The code opening the Session | In `finally` or `try-with-resources` after unit of work completes |
| `getCurrentSession()` with JTA | Hibernate/transaction integration | Per transaction lifecycle managed by integration |
| `getCurrentSession()` with `thread` | Hibernate context alongside transaction lifecycle | Per strategy mechanism; do not close manually from repository |
| `getCurrentSession()` with `managed` | Code/framework that bound the Session | Unbound and closed at the corresponding boundary |
| `@PersistenceContext EntityManager` in Spring/Jakarta EE | Framework/container | Never manually closed inside business services |

Do not write the following inside a repository when the Session belongs to the framework:

```java
// Wrong in a framework-managed current Session model:
try (Session session = sessionFactory.getCurrentSession()) {
    return session.find(Product.class, id);
}
```

When the block exits, `close()` can close the Session needed by other repositories in the same transaction. Instead:

```java
// In the repository, simply use the current Session:
Session session = sessionFactory.getCurrentSession();
return session.find(Product.class, id);
```

**Whoever opens or binds the Session** is responsible for completing its lifecycle at the appropriate boundary; repositories must not seize ownership of transaction-wide resources.

## 11. Execution Contexts with Async, Thread Pools, and Reactive

Many bugs stem from falsely assuming "current" means usable anywhere at any time.

### 11.1. Switching to Another Thread

Example:

```java
@Transactional
public void processProduct(Long id) {
    Product product = entityManager.find(Product.class, id);

    CompletableFuture.runAsync(() -> {
        // Do not reuse the current entityManager / Session here.
        // The calling thread's transaction does not move to the worker thread.
    });
}
```

In standard infrastructure using thread-bound transaction contexts, an async task executing on another thread **does not inherit the caller's Session/transaction**. Even if the application explicitly passes the Session into the callback, a Session is not designed for concurrent access.

The usual solution is letting the async task **create its own transaction and persistence context** via the transaction manager at the task boundary. Pass IDs or required immutable data rather than passing a Session or managed entities carrying lazy associations.

### 11.2. HTTP Request Flow Is Not the Default Session Lifecycle

One request may invoke multiple services, yet a transaction typically covers only part of the request. A transaction-scoped Session may therefore terminate before response serialization. If a serializer later attempts to access unloaded `LAZY` associations, the application can hit `LazyInitializationException`.

The solution is deciding what data to return **inside the transaction**, such as via appropriate fetch joins or DTO projections. Extending the Session to request end via Open Session in View (OSIV) is a choice with trade-offs, not an automatic guarantee of sound query structure or transaction semantics.

### 11.3. Traditional Hibernate ORM Differs from Hibernate Reactive

Traditional Hibernate ORM relies on blocking APIs and JDBC. Hibernate Reactive uses asynchronous/non-blocking mechanics and binds sessions to reactive-compatible execution contexts. Do not apply `ThreadLocalSessionContext`, blocking Session calls, or traditional `@Transactional` models verbatim to reactive pipelines.

Remember: **the context mechanism must match the runtime's concurrency model**.

## 12. Common Errors and How to Diagnose Causes

### 12.1. `No CurrentSessionContext configured`

Typical symptom: calling `sessionFactory.getCurrentSession()` when Hibernate lacks a configured context strategy.

Causes:
- Using native Hibernate without configuring `hibernate.current_session_context_class`.
- Switching transaction/bootstrap mechanisms without updating how Sessions are obtained.
- Calling `getCurrentSession()` where only `openSession()` Sessions exist without binding.

Resolution: decide ownership/session pattern. If callers manually open/close Sessions, use `openSession()`. If current Session is desired, choose and configure an appropriate context along with matching transaction integration.

### 12.2. `No session currently bound to execution context`

Often seen when using the `managed` context without binding a Session or after unbinding before a repository runs. Can also result from calling a repository from a worker thread different from the bound thread.

Resolution: establish clear boundaries, verify where open/bind/transaction and unbind/close occur. Avoid secretly opening a new Session inside a repository to mask a missing context, as that silently creates an unintended unit of work.

### 12.3. `Session is closed` or Lazy Loading Errors

Can occur because:
- A repository manually closed the current Session.
- Code retained an entity and accessed a lazy association after the Session ended.
- An async unit of work used a Session or entity past its original lifecycle.

Resolution: return populated DTOs, fetch needed associations within the transaction, and let the owner manage the Session.

### 12.4. No Active Transaction When Writing Data

A current Session exists without an active transaction; update operations may fail or lack expected semantics. Important write operations should always reside inside an explicit transaction.

Check the transaction manager and `@Transactional` interception, not just `session.isOpen()`.

### 12.5. Connection Leaks or Persistence Context Retaining Too Many Entities

Using `openSession()` without `close()`, or `managed` without unbinding/closing in `finally`, can keep Sessions alive longer than needed. Managed entities retained in the persistence context can also pile up during huge batches.

Resolution: reliable resource-closing boundaries, suitably short transactions; for large batches, chunk work and apply flush/clear per task.

## 13. Choosing the Mechanism per Architecture

| Environment | Usually Appropriate Session Usage |
|---|---|
| Simple app with native Hibernate, standalone tasks | Caller-managed `openSession()` + transaction + `close()` |
| Native Hibernate needing multiple repositories in one synchronous unit of work | Configured current-session context with clear transaction boundaries |
| Jakarta EE/JTA infrastructure | Transaction-scoped persistence and JTA-integrated context |
| Spring Boot + Spring Data JPA | Spring-managed `@Transactional` and `EntityManager` |
| Custom-configured Spring + native Hibernate | Use `getCurrentSession()` when SessionFactory/transaction manager integration supports it |
| Async workers or parallel batches | Each task has its own transaction and Session; never share Sessions across workers |
| Reactive applications | Use the API/session context supported by the reactive stack |

### When Should Session Be Passed as a Parameter?

Not every application needs `getCurrentSession()`. For small modules or query-focused utilities, a method accepting `Session` directly is transparent:

```java
public Product findProduct(Session session, Long id) {
    return session.find(Product.class, id);
}
```

The caller owns the Session and transaction; the repository does not depend on a current-session context. This fits well when resource boundaries should remain explicit in method signatures.

Conversely, in applications with many repositories, threading `Session` through every layer can be cumbersome. When a transaction manager and context are properly set up, `getCurrentSession()` or an injected `EntityManager` lets components join a unified unit of work.

No single approach is mandatory for all systems. What matters is **consistency in ownership and lifecycle**.

## 14. Combined Scenario: Same Business Operation, Two Management Styles

Suppose the *rename product* operation consists of:

1. Starting a transaction.
2. Finding the product.
3. Updating the attribute.
4. Committing; rolling back on error.
5. Closing or releasing resources.

**Approach A: Code Manages Session Directly**

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product product = session.find(Product.class, id);
        product.rename(newName);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This block directly controls the transaction and Session; there is no concept of "current" outside it.

**Approach B: Framework Manages Transaction**

```java
@Transactional
public void renameProduct(Long id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.rename(newName);
}
```

In Approach B, valid Spring/JTA infrastructure wraps the method and supplies the persistence context. Business code does not manually begin transactions, commit, or close the EntityManager.

Both approaches share the same business goal, yet **resource ownership differs**. Mixing both models without clearly separating boundaries can lead to prematurely closed Sessions, unsynchronized transactions, or two persistence contexts for one business flow.

## 15. Key Takeaways

- **`SessionFactory`** is shareable; **`Session`** is short-lived and not safe for concurrent access across threads.
- **`openSession()`** creates a new Session and places closing responsibility on the opener.
- **`getCurrentSession()`** fetches a Session per the configured `CurrentSessionContext`; "current" means *context-bound*, not a global variable.
- Contexts `jta`, `thread`, and `managed` differ in how they resolve Sessions and handle lifecycle responsibilities.
- **Current Session, persistence context, transaction, and JDBC connection are related concepts but not synonymous.**
- Repositories using a framework/transaction-manager-owned Session must never call `close()` themselves.
- With async code, thread pools, or reactive stacks, re-evaluate execution contexts instead of assuming Sessions propagate implicitly.
- With standard Spring Data JPA, `@Transactional` plus an injected `EntityManager` is the clearest integration; use native Hibernate context only when the architecture truly needs it.

The core point: **a current Session is a Session resolved by a rule binding it to an execution context**. To use it safely, an application must understand whether that context is a transaction, a thread, or manual binding; who creates the Session; who starts the transaction; and who is responsible for cleaning up resources when work completes.
