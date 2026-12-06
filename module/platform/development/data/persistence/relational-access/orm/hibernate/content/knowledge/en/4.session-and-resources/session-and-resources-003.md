# Opening, Using, and Closing a Session When a Transaction Succeeds or Fails

In Hibernate, `Session` is the central object for accessing and modifying data in the ORM model. An application uses `Session` to load entities, persist new entities, update state, delete, execute queries, and synchronize changes down to the database. At the same time, however, `Session` **holds state and owns resources within a defined working scope**. Therefore, a proper Hibernate task does not just need the right query or `persist()` call; it must open the session at the right time, manage the transaction explicitly, and always terminate the session, even when the transaction fails.

The common path when an application manages Hibernate directly is:

~~~mermaid
flowchart TD
    A["SessionFactory lives for the application lifecycle"] --> B["openSession(): creates Session for one unit of work"]
    B --> C["beginTransaction()"]
    C --> D["Read / persist / modify managed entity / remove / query"]
    D --> E{"Exception occurred?"}
    E -- "No" --> F["commit(): flush pending work and confirm transaction"]
    E -- "Yes" --> G["rollback() if transaction can still roll back"]
    F --> H["close(): release Session resources"]
    G --> H
    H --> I["End unit of work"]
~~~

The diagram depicts the desired flow, yet **`commit()` can also throw an exception**: when that happens, the application must transition to error handling and terminate the session. In Java, `try-with-resources` is particularly well suited to ensuring `close()` is invoked on every path.

> This lesson uses Hibernate ORM 6.x and `org.hibernate.Session`/`SessionFactory`. With Hibernate 5, lifecycle principles are similar, though API details, logging, and transaction behavior may differ. The section using `Session` directly fits **application-managed** styles; in Spring or Jakarta EE, the framework/container usually owns transactions and sessions, so usage patterns must adjust to the resource owner.

## 1. Distinguishing SessionFactory, Session, JDBC Connection, and Transaction

To avoid opening or closing resources mistakenly, first distinguish four objects:

| Component | Role | Desired Lifecycle |
|---|---|---|
| `SessionFactory` | Holds mapping metadata, Hibernate services, configuration, and the mechanism to create `Session`. | Created rarely, usually once at application startup; shared across threads; closed when the application stops. |
| `Session` | A persistence context, first-level cache, entity state, and API for performing ORM operations. | Short-lived, corresponding to a single unit of work; **not thread-safe**; closed when done. |
| `Transaction` | Coordinates the commit/rollback boundary of a transaction. | Starts before the DB unit of work and ends with commit or rollback. |
| JDBC `Connection` | The actual communication channel to the database via the driver, usually supplied by a connection pool. | Hibernate may acquire it when needed and return it per the connection handling mode; does not mean a connection is held for the entire time `Session` is open. |

Key distinctions:

- `SessionFactory` is **not** something to close after each request. Rebuilding the factory for every query wastes resources and forfeits the benefit of already-initialized metadata and pools/services.
- `Session` should not be held in a singleton field shared across multiple requests or multiple threads. Its identity map, dirty state, and transaction lifecycle are not designed for arbitrary concurrent access.
- `Session` is **not synonymous with a fixed JDBC connection**. Depending on the Hibernate version, connection handling mode, and transaction environment, a connection may only be acquired when SQL is actually needed and returned at different points.
- `Transaction` and `Session` are closely related but are not the same object. A session may exist before/after a transaction; that does not mean a session should be stretched across multiple independent operations without deliberate reason.

### What Is Inside a Session?

A `Session` typically manages:

1. **Persistence context**: maps entity identity to managed objects in memory.
2. **State/snapshots and dirty checking**: detects changes on entities or collections for synchronization.
3. **Pending write actions awaiting flush**: insert, update, delete, and association changes.
4. **Proxies and persistent collections**: supports lazy loading while the session remains active with an appropriate connection.
5. **Interaction with transaction/JDBC coordinator**: executes SQL, receives exceptions, and coordinates resources.

If a session stays open too long, managed objects/snapshots and related resources can accumulate. If a session closes too early, lazy loading or managed state modifications in subsequent steps cannot proceed. Thus, **a single unit of work boundary** is more important than trying to keep sessions open everywhere.

## 2. Basic Pattern: open → begin → work → commit or rollback → close

In a Java application managing sessions and transactions directly, the pattern should start with `try-with-resources`:

~~~java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class CustomerService {
    private final SessionFactory sessionFactory;

    public CustomerService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Long createCustomer(String email) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                Customer customer = new Customer(email);
                session.persist(customer);

                tx.commit();
                return customer.getId();
            } catch (RuntimeException failure) {
                rollbackIfPossible(tx, failure);
                throw failure;
            }
        }
    }

    private static void rollbackIfPossible(
            Transaction tx, RuntimeException originalFailure) {
        if (tx == null || !tx.isActive()) {
            return;
        }
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            originalFailure.addSuppressed(rollbackFailure);
        }
    }
}
~~~

Here, `Customer` is a valid `@Entity` with a configured constructor and identifier. The example focuses on resource management rather than entity details.

**How to read the code:**

1. `sessionFactory.openSession()` returns a new session and starts a new persistence context for the operation.
2. `session.beginTransaction()` opens a transaction boundary according to environment configuration.
3. `session.persist(customer)` makes the object managed; the SQL `INSERT` may execute at flush/commit, or earlier if the ID generation strategy requires it.
4. `tx.commit()` requests transaction completion. Normally Hibernate flushes necessary changes before committing.
5. If a business operation or commit throws a `RuntimeException`, the `catch` block attempts to roll back if the transaction is still active, then **rethrows the original error**.
6. `try-with-resources` calls `session.close()` upon exiting the block, regardless of whether commit succeeded, rollback succeeded, or an exception occurred.

The `rollbackIfPossible` helper preserves the original error if rollback also fails by adding the rollback failure as a `suppressed exception`. Checking `tx.isActive()` is a common guard, though transaction state after a commit failure may already be terminated or no longer rollbackable; in those cases, the session must still be closed and the failure left to upper layers to handle. Do not assume rollback always succeeds or magically "fixes" uncertain DB states.

This example handles normal ORM/DB errors belonging to `RuntimeException`. For severe JVM-level errors like `OutOfMemoryError`, `try-with-resources` still serves as a resource protection layer at the Java boundary when the stack can unwind; the application should not expect to resume normal business processing after such errors.

### Why Not Simply Write `session.close()` on the Last Line?

The following code has a flaw:

~~~java
Session session = sessionFactory.openSession();
Transaction tx = session.beginTransaction();
session.persist(customer);
tx.commit();
session.close(); // will not run if persist() or commit() throws an exception
~~~

If an error occurs before the last line, execution jumps out of the method and skips `close()`. If a transaction remains active without proper rollback, resources and transaction state can be held longer than expected. Putting `close()` in `finally` works too, but for `Session` (which is `AutoCloseable`), `try-with-resources` is cleaner and handles suppressed exceptions naturally.

## 3. Three Outcomes That Must All Terminate Properly

A request can end in three different ways:

| Scenario | Transaction | Session | Outcome |
|---|---|---|---|
| Business logic and commit succeed | `commit()` completes | Closed after commit | Changes are confirmed per DB guarantees. |
| Failure before commit | Rolled back if possible | Closed after rollback/error path | Changes in the transaction are undone when rollback succeeds. |
| Failure during commit | Attempt rollback if still valid; must consider unknown state | Always closed | Must not assume transaction succeeded or definitely rolled back; verification may be needed. |

**Closing a session does not replace rolling back a transaction.** Do not rely on closing a session to define the outcome while a transaction is open. Closing resources and ending a transaction are two separate responsibilities.

**Flushing does not replace committing a transaction.** `session.flush()` sends pending SQL to the database, yet changes remain inside the transaction and can still be rolled back.

**Committing does not replace closing a session.** Even after the DB confirms the transaction, the persistence context and resources managed by the session must still be terminated when the unit of work finishes.

### Viewing Along a Timeline

~~~mermaid
sequenceDiagram
    participant A as Application
    participant SF as SessionFactory
    participant S as Session
    participant DB as Database

    A->>SF: openSession()
    SF-->>A: Session
    A->>S: beginTransaction()
    A->>S: persist / query / modify
    Note over S: Managed entities, dirty state
    A->>S: commit()
    S->>DB: flush SQL if pending actions exist
    DB-->>S: Execute SQL
    S->>DB: commit transaction
    DB-->>S: commit completed
    S-->>A: Success
    A->>S: close() via try-with-resources
~~~

On the failure branch, the application catches the exception, rolls back if the transaction can still roll back, and then closes the session; if rollback fails, the application must preserve the error information so the calling layer can decide how to handle it.

## 4. What Happens When a Transaction Succeeds?

Consider an account update example:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Account account = session.find(Account.class, accountId);
        if (account == null) {
            throw new IllegalArgumentException("Account not found");
        }

        account.setDisplayName("New name"); // managed entity is mutated

        tx.commit(); // Hibernate can flush UPDATE before commit
    } catch (RuntimeException failure) {
        rollbackIfPossible(tx, failure);
        throw failure;
    }
}
~~~

Key moments:

- **At `find()`:** Hibernate checks the persistence context, then may execute a `SELECT` to load the entity.
- **At the setter call:** the Java object mutates; because the entity is managed, Hibernate tracks the change. No standalone `update()` call is needed.
- **At flush (typically before commit):** Hibernate performs dirty checking and executes SQL `UPDATE` via JDBC if needed.
- **At successful commit:** the database confirms the transaction.
- **At close:** the session and its first-level cache terminate; Java objects retained by code become detached relative to this session.

If after `close()` the application calls `account.setDisplayName(...)` again, that change **is not automatically saved** because the object no longer belongs to an active persistence context. To perform a new business operation, an appropriate session/transaction is needed along with attaching/merging or reloading the entity as designed.

### Is Calling `flush()` Before `commit()` Mandatory?

For normal transactions with the default flush mode, there is no need to call `flush()` just to get inserts/updates/deletes executed before commit; Hibernate synchronizes when needed. Explicit calls can be made to:

- catch constraint errors earlier in the business flow;
- ensure a group of SQL statements is sent before the next batch of operations;
- control persistence context size during batch processing combined with `flush()` and `clear()`.

However, a `flush()` can trigger multiple SQL statements without confirming the transaction. Too many explicit flushes reduce JDBC batching opportunities and can increase round trips. With special flush modes like `MANUAL`, the application must understand the synchronization semantics of that mode.

## 5. What Happens When a Transaction Fails?

Errors can occur at different points:

1. Business validation errors, such as invalid input data.
2. Errors during load/query, such as SQL syntax, timeout, or connection issues.
3. Errors during `persist()`/`remove()` or cascade state processing.
4. Errors during flush, such as foreign key, unique, not-null constraint, optimistic locking, or JDBC exceptions.
5. Errors during commit, such as deferred constraints checked by the database at commit time, deadlocks, network errors, or transaction manager commit failures.
6. Errors during rollback/close; these are cleanup errors that may occur after the primary error.

With an active transaction, the primary handling strategy is **roll back and terminate the session**. Do not assume that catching an exception allows continuing to use that same session. A JDBC/ORM error can leave the action queue, persistence context, transaction, or connection in a state unsuitable for further work.

~~~mermaid
flowchart TD
    A["Start unit of work"] --> B["Open Session and Transaction"]
    B --> C["Perform Hibernate operations"]
    C --> D{"Error before commit?"}
    D -- "Yes" --> R["Attempt rollback if still valid"]
    D -- "No" --> E["Attempt commit"]
    E --> F{"Commit succeeded?"}
    F -- "No" --> R
    F -- "Yes" --> S["Successful outcome"]
    R --> L["Log/rethrow original error"]
    S --> Z["Close Session"]
    L --> Z
    Z --> X["End"]
~~~

### 5.1. Business Error Before Hibernate Sends SQL

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Account account = session.find(Account.class, accountId);

        if (account.getBalance().signum() < 0) {
            throw new IllegalStateException("Balance is invalid");
        }

        account.setDisplayName("Validated");
        tx.commit();
    } catch (RuntimeException failure) {
        rollbackIfPossible(tx, failure);
        throw failure;
    }
}
~~~

Even if no `UPDATE` appears in the logs, rollback still matters: it deliberately closes the transaction boundary and prevents changes in the transaction from being accidentally confirmed later. In a real system, check `account == null` before accessing attributes.

### 5.2. Constraint Violation During Flush

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(new Customer("taken@example.com"));
        session.flush(); // may throw a unique constraint error

        tx.commit();
    } catch (RuntimeException failure) {
        rollbackIfPossible(tx, failure);
        throw failure;
    }
}
~~~

Suppose `email` has a unique constraint and the value already exists; the database can reject the `INSERT` on flush. Hibernate usually throws a `ConstraintViolationException` (Hibernate) wrapped in or surfaced as an ORM/JPA exception depending on context. This is a failure of the current transaction: rolling back, closing the session, and returning an appropriate business message at the outer handling layer is the safe path.

Do not do this:

~~~java
try {
    session.flush();
} catch (RuntimeException e) {
    // Wrong direction: ignore DB error and keep using the same transaction/session.
    session.persist(anotherCustomer);
    tx.commit();
}
~~~

After a flush failure, transaction conditions and session state may no longer be consistent. If a retry is desired, terminate the failed transaction and start a new transaction in a new session, while addressing the root cause of the failure.

### 5.3. Errors Occurring at `commit()`

Some databases support constraints checked at commit time; additionally, connection or transaction manager failures can happen right when commit is requested. When `tx.commit()` throws an exception, the transaction outcome **cannot always be determined from the client side alone**: the database may have committed while the client never received the response.

Therefore:

- Attempt rollback only when the transaction manager still permits it; failed rollbacks should be logged.
- Always close the session that participated in the failed transaction.
- Do not blindly retry entire operations that could create duplicate data (payments, orders, notifications, unique record creation).
- For operations requiring retry, design an **idempotency key**, appropriate unique constraints, or an outcome verification step in a new transaction/connection.

In systems with message brokers or external service calls, a database rollback does not automatically revoke emails, HTTP requests, or messages already sent. Those side effects need business mechanisms like outbox or idempotent consumers.

### 5.4. If Rollback Also Fails

The `rollbackIfPossible(tx, failure)` pattern attaches the rollback exception to `failure.getSuppressed()`. This protects the original cause while preserving the cleanup error for logging/monitoring investigation.

Avoid letting a rollback exception mask the first exception, for example:

~~~java
catch (RuntimeException original) {
    tx.rollback();  // if rollback throws too, original is lost
    throw original;
}
~~~

With `try-with-resources`, if the try block throws an error and `session.close()` also throws an error, Java automatically adds the close error to the original error's suppressed list. This is a clear advantage over manually closing resources in `finally` without proper exception handling.

## 6. Distinguishing `close()`, `clear()`, `flush()`, and `disconnect()`

State/resource-related APIs have easily confused names:

| API | Primary Effect | Does Not Mean |
|---|---|---|
| `session.flush()` | Synchronizes pending changes into SQL operations within the transaction. | Not a commit or session close. |
| `session.clear()` | Removes managed entities/collections from the persistence context; objects become detached. | Does not commit, does not close the session; calling before flush can drop pending changes. |
| `session.detach(entity)` | Detaches a specific entity from the context. | Does not end the transaction/session. |
| `session.close()` | Ends the session and releases session-owned resources. | Not a substitute for rollback or a guarantee that data was saved. |
| `session.disconnect()` / `reconnect()` (API/availability varies by version) | Controls JDBC linkage in special cases. | Not a normal substitute for closing/reopening a session. |

Example:

~~~java
session.persist(order);
session.flush(); // SQL may have run, yet transaction is still active
session.clear(); // managed objects are detached from context
tx.commit();     // confirms SQL already executed
// try-with-resources goes on to close the session
~~~

Calling `clear()` **before flush** when unsynchronized changes exist can forfeit Hibernate's chance to write those changes. Using `flush()`/`clear()` in batches must be designed alongside transactions and entity associations, avoiding detaching objects that later steps still need to lazy-load or dirty-check.

## 7. What Happens to Objects and Lazy Loading After the Session Closes?

An entity retrieved in a session remains a Java object after the session closes, but is no longer managed by that persistence context. Fully loaded attributes can still be read from the object; accessing uninitialized lazy proxies/collections after the session closes usually leads to `LazyInitializationException`.

~~~java
Order order;
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        order = session.find(Order.class, orderId);
        tx.commit();
    } catch (RuntimeException failure) {
        rollbackIfPossible(tx, failure);
        throw failure;
    }
}

// Session is closed:
String code = order.getCode(); // works if attribute was loaded
int count = order.getLines().size(); // may throw LazyInitializationException
~~~

Intentional solutions:

1. **Access required data while the session/transaction is open**, then transform it into a DTO before returning.
2. **Fetch join** or `EntityGraph` on the needed query to load intended associations; guard against Cartesian products or over-fetching too many relationships.
3. Write a **query projection** selecting directly the fields needed for the API.
4. If business logic needs additional data in another step, open a new transaction/session and query again by ID.

Example of returning a DTO outside the session boundary:

~~~java
public OrderView getOrderView(long orderId) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Order order = session.createSelectionQuery(
                "select distinct o from Order o " +
                "left join fetch o.lines where o.id = :id", Order.class
            ).setParameter("id", orderId)
             .getSingleResult();

            OrderView view = new OrderView(
                order.getId(),
                order.getCode(),
                order.getLines().stream()
                    .map(line -> new OrderLineView(line.getSku(), line.getQuantity()))
                    .toList()
            );
            tx.commit();
            return view;
        } catch (RuntimeException failure) {
            rollbackIfPossible(tx, failure);
            throw failure;
        }
    }
}

public record OrderLineView(String sku, int quantity) {}
public record OrderView(Long id, String code, List<OrderLineView> lines) {}
~~~

This is an illustrative example; it assumes `Order`, `OrderLine`, and corresponding getters are defined, and the program uses Java 17+. Materializing the DTO while the context is open clarifies what data the API requires and avoids relying on a session surviving through the web layer.

### Why Not Keep the Session Open Until JSON Serialization Finishes?

In web apps, keeping a session open across view/rendering may make lazy loading "work by accident," yet easily causes N+1 queries, queries occurring outside the service transaction, and unpredictable connection usage. **Open Session in View (OSIV)** may be supported by frameworks; understand the trade-offs and decide architecturally. Service transaction boundaries combined with DTOs/projections usually make SQL easier to control.

## 8. Ending Transactions for Read-Only Operations

Reading data can also use a transaction to obtain consistent database isolation semantics. Do not infer that because there is no `INSERT`/`UPDATE`, session or transaction resources do not matter.

~~~java
public CustomerView loadCustomer(Long id) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Customer customer = session.find(Customer.class, id);
            if (customer == null) {
                tx.commit();
                return null;
            }

            CustomerView view =
                new CustomerView(customer.getId(), customer.getEmail());
            tx.commit();
            return view;
        } catch (RuntimeException failure) {
            rollbackIfPossible(tx, failure);
            throw failure;
        }
    }
}

public record CustomerView(Long id, String email) {}
~~~

Different environments have different read-only transaction handling, transaction managers, connection auto-commit settings, or release policies. Even for read-only transactions, the session should still be closed promptly. If a framework provides `@Transactional(readOnly = true)`, it is a *hint/policy handled by the framework* with provider-specific optimizations; do not treat it as an infallible safeguard against every write SQL across all DBs.

## 9. Who Owns the Session? Application-Managed vs. Framework-Managed

The `openSession()` / `close()` pattern applies when **your code owns the lifecycle**. However, many systems already have a transaction manager providing sessions bound to the current transaction.

### 9.1. Native Hibernate: Application-Owned

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        // Work with session
        tx.commit();
    } catch (RuntimeException failure) {
        rollbackIfPossible(tx, failure);
        throw failure;
    }
}
~~~

This code layer decides when to open, commit/rollback, and close. Each independent unit of work typically gets a new session. Never store `Session` in a static field or share a session across requests.

### 9.2. `getCurrentSession()`: Context-Bound Session

`sessionFactory.getCurrentSession()` returns the session bound to the *current session context* if the application has configured such a mechanism (e.g., JTA integration or framework context). How the session is bound/unbound, opened/closed, and attached to transactions **depends on the context implementation**. Never assume `getCurrentSession()` behaves identically to `openSession()` or is always pre-created.

~~~java
// Illustrative only when a current-session context is already configured.
Session session = sessionFactory.getCurrentSession();
Customer customer = session.find(Customer.class, id);
// The context/transaction owner is responsible for ending the session.
~~~

If Hibernate is integrated with a transaction manager, manually closing a context-bound session can break the rest of the operation. Clearly determine **who creates and owns the session** before deciding whether to call `close()`.

### 9.3. Spring: Framework Usually Owns Session and Transaction

In a Spring application with `@Transactional` and a Spring-provided `EntityManager`, typical usage is:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringCustomerService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public Long createCustomer(String email) {
        Customer customer = new Customer(email);
        entityManager.persist(customer);
        return customer.getId();
    }
}
~~~

The Spring transaction interceptor typically opens/binds the appropriate transaction and persistence context, committing when the method completes successfully or rolling back per policy when an exception occurs. Application code **does not call** `entityManager.close()` on a shared transaction-scoped persistence context, nor does it manually call `beginTransaction()`/`commit()` inside a framework-managed method.

Important notes:

- By Spring's default, unchecked exceptions (`RuntimeException` and `Error`) normally trigger rollback; checked exceptions require explicit configuration, such as `@Transactional(rollbackFor = Exception.class)` if desired.
- Proxy-based `@Transactional` has a limitation with self-invocation: calling an annotated method from another method on the same bean may bypass the transaction proxy.
- Catching an exception without rethrowing can make the transaction interceptor think the method succeeded, unless the transaction has already been marked rollback-only.
- Exact timing of persistence context creation/closure also depends on Spring configuration (including OSIV). Do not mechanically apply native Hibernate manual open/close patterns inside Spring-managed transactions.

### 9.4. Jakarta EE/JTA: Container Owns the Transaction

In a container-managed transaction environment, an injected `EntityManager` may be bound to a JTA transaction; applications usually drive logic through boundaries/container annotations instead of calling `getTransaction()` on a transaction-scoped `EntityManager`. When Hibernate-specific APIs are needed, `unwrap(Session.class)` can be used within the appropriate scope, yet ownership remains with the container.

| Context | Obtaining Session/EntityManager | Who ends the transaction? | Who closes the resource? |
|---|---|---|---|
| Native Hibernate, application-managed | `openSession()` | Application via `Transaction` | Application via `try-with-resources`. |
| `getCurrentSession()` with context | `getCurrentSession()` | Depends on transaction manager/context | Owner of the current-session context. |
| Spring `@Transactional` | Inject `EntityManager` or repository | Spring transaction manager | Spring / persistence context lifecycle. |
| Jakarta EE container-managed | Inject `EntityManager` | JTA/container | Container. |

## 10. One Request, Multiple Operations: Deciding Session and Transaction Scope

Suppose a "place order and deduct stock" operation involves reading the product, creating an order, creating order lines, and deducting stock quantity. If all must **succeed together or fail together**, execute them inside a single business transaction:

~~~java
public Long placeOrder(long productId, int quantity) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Product product = session.find(Product.class, productId);
            if (product == null) {
                throw new IllegalArgumentException("Product not found");
            }
            if (quantity <= 0 || product.getStock() < quantity) {
                throw new IllegalStateException("Insufficient stock");
            }

            product.setStock(product.getStock() - quantity);
            PurchaseOrder order = new PurchaseOrder(product, quantity);
            session.persist(order);

            tx.commit();
            return order.getId();
        } catch (RuntimeException failure) {
            rollbackIfPossible(tx, failure);
            throw failure;
        }
    }
}
~~~

The example assumes entities and mappings exist. To prevent overselling under concurrent requests, real business logic also needs **concurrency control**, such as `@Version` optimistic locking or appropriate locks/atomic updates; having one transaction alone does not guarantee prior stock checks are safe against race conditions.

If instead of one transaction you open two sessions and commit the stock deduction before saving the order, and saving the order fails, the database could end up with deducted stock and no order. Separate transactions do not automatically link rollbacks. Therefore, identify the **atomic unit of work** first before placing session/transaction boundaries.

### Session-per-Operation, Session-per-Request, and Session-per-Conversation

| Scope Pattern | When Appropriate | Risks to Manage |
|---|---|---|
| Small session-per-operation | Independent jobs/scripts with short operations, not needing atomicity across operations. | No atomicity if actual business logic spans multiple separately committed operations. |
| Session-per-service-transaction | Multiple DB operations of one business use case grouped in a clear transaction. | Must prepare return data before context closes, handle lazy loading properly. |
| Session-per-request | Can be convenient if each HTTP request aligns with one transaction/unit of work. | Requests may include external service calls, I/O waits, view rendering; keeps transactions/sessions too long. |
| Long conversation / extended context | Certain complex stateful workflows with dedicated designs. | First-level cache bloat, stale state, concurrency, non-thread-safe session; requires strict reconnect/merge/version management. |

Pragmatic rule: a session should serve **a clearly bounded unit of work** and be short-lived; transaction duration should be as short as possible while preserving atomicity.

## 11. Connection Pool and Resource Release Considerations

Many Hibernate applications use a DataSource/connection pool such as HikariCP. In that scenario:

~~~text
Application
    -> SessionFactory
         -> Session (persistence context)
              -> when SQL is needed: borrow JDBC Connection from pool
              -> PreparedStatement / ResultSet / SQL
              -> at appropriate stage end: return connection to pool
    -> close Session
~~~

"Returning a connection to the pool" does not mean closing the physical TCP connection every time. The pool manages connections and decides whether to keep or recreate them. Closing the session promptly helps return any resources the session still holds, though the actual moment a JDBC connection is returned also depends on the connection handling mode, JTA, and transaction boundaries.

Do not manually call `connection.close()` on a connection managed by Hibernate/the session, unless the API/contract permits it and the code understands exact ownership. To execute direct JDBC within a Hibernate transaction, consider:

~~~java
session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "update audit_counter set total = total + 1 where id = ?")) {
        ps.setLong(1, 1L);
        ps.executeUpdate();
    }
});
~~~

Inside the `doWork` callback, the application owns the `PreparedStatement` it creates and must close it; the JDBC `Connection` supplied by Hibernate remains managed by Hibernate/transaction infrastructure. This raw SQL is sent immediately when the callback runs; it is not an entity action in the persistence context and may require considering a flush to avoid ordering/stale issues when mixing ORM DML and JDBC DML.

### How Do Resource Leaks Manifest?

An unclosed session/transaction can cause:

- the connection pool running out of connections for new requests, causing borrow timeouts;
- transactions holding locks or snapshots longer than expected, affecting concurrency and VACUUM/undo depending on the DB;
- the persistence context holding many entities, snapshots, and collections, increasing memory usage;
- the application continuing to execute with stale entity state, causing inconsistencies when other transactions have modified data.

Not every "connection leak" stems from an unclosed session. Use pool metrics, transaction logs, thread dumps, and DB queries to pinpoint the true cause before fixing.

## 12. Common Implementation Mistakes

### 12.1. Using a Session as a Singleton

~~~java
// Wrong: multiple requests/threads share one Session.
class SharedRepository {
    private final Session session;
    SharedRepository(SessionFactory factory) {
        this.session = factory.openSession();
    }
}
~~~

Because a session is not thread-safe and holds a persistence context, concurrent calls can mix up state and transactions. Keep `SessionFactory` or pool/repository components as singletons, but acquire sessions per transaction/unit of work.

### 12.2. Forgetting Rollback When Operations Fail

~~~java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    session.persist(customer);
    tx.commit(); // if an exception is thrown, try-with-resources closes Session...
}
// ...but there is no explicit rollback branch.
~~~

This pattern has the benefit of still closing the session, but it does not proactively handle an active transaction or failure details. Include a `catch` block with rollback-if-possible, log/rethrow the original error, and terminate the session.

### 12.3. Swallowing Exceptions and Committing

~~~java
Transaction tx = session.beginTransaction();
try {
    doBusinessWork(session);
} catch (RuntimeException e) {
    logger.warn("Problem", e); // error is swallowed
}
tx.commit(); // may commit partial state
~~~

If the business operation is not allowed to partially succeed, roll back and throw the error or return an explicit failure result. Ignoring an exception does not automatically roll back a transaction in the application-managed model.

### 12.4. Forgetting to Close the Session on Early Return

~~~java
Session session = factory.openSession();
if (session.find(Customer.class, id) == null) {
    return null; // session is not closed
}
session.close();
~~~

Use `try-with-resources` for every return branch; within transactional blocks, commit/rollback according to the outcome before exiting the block.

### 12.5. Using a Session After Close

~~~java
Session session = factory.openSession();
session.close();
session.find(Customer.class, 1L); // invalid
~~~

A closed session cannot be reused. Open a new session from the factory; do not try to "restart" a closed session with `beginTransaction()`.

### 12.6. Relying on Lazy Loading After the Service Returns

~~~java
// Service returns Order entity, but Session is already closed.
return order;
// External JSON serializer accesses order.getLines(), which may fail.
~~~

Prepare required data inside the transaction and return a DTO or query projection. Do not keep sessions open across the entire HTTP request as a default band-aid for unclear fetch designs.

### 12.7. Calling `session.clear()` Thinking It Committed

`clear()` primarily mutates the persistence context. Flushed but uncommitted data can still be rolled back; pending unflushed data can be discarded by clear. Distinguish the entity management unit in RAM from the transaction unit in the DB.

### 12.8. Closing `SessionFactory` After Every Method

~~~java
try (SessionFactory factory = buildFactory()) {
    try (Session session = factory.openSession()) {
        // ...
    }
}
~~~

This snippet might fit a one-off console program, but it is very expensive if repeated per request. In backends, the factory should be created at startup and closed at shutdown via appropriate dependency injection/lifecycle management.

## 13. What Needs to Happen When Multiple Sessions Exist in One Business Flow?

Two sessions accessing an entity with the same ID still have **two independent persistence contexts**. If session A modifies an object in memory, session B does not automatically see session A's Java object change. DB isolation, flush/commit, second-level cache, and optimistic/pessimistic locking determine visibility of written data.

~~~java
try (Session first = sessionFactory.openSession();
     Session second = sessionFactory.openSession()) {
    Customer a = first.find(Customer.class, customerId);
    Customer b = second.find(Customer.class, customerId);
    // Same database row, yet normally a != b.
}
~~~

The example only illustrates identity per context; real code should use proper transactions when querying. Opening two sessions must not be treated as "two steps in the same transaction" unless a transaction manager has linked them under a specific configuration. For business operations needing atomicity, one consistent session/transaction is usually easier to control.

### Can a Session Be Passed to Another Thread?

Do not share a `Session` across threads. A session may carry transaction state and persistent collections, making it unsafe for concurrent access. When processing async/jobs:

- Pass an ID or immutable DTO across queue/thread boundaries.
- Create an appropriate transaction and session on the worker thread.
- Reload required entities inside the worker's session.

Do not pass an entity managed on thread A and assume it remains properly tracked by Hibernate inside thread B's session. The entity may be a valid Java object, but its context and lazy loading belong to a different scope.

## 14. Transaction Wrapper Utility Pattern and Its Limits

When writing many native Hibernate services, the try/commit/rollback/close structure easily repeats. It can be wrapped in a small helper to reduce the risk of forgetting cleanup:

~~~java
import java.util.function.Function;
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class HibernateUnitOfWork {
    private final SessionFactory sessionFactory;

    public HibernateUnitOfWork(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public <T> T inTransaction(Function<Session, T> work) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                T result = work.apply(session);
                tx.commit();
                return result;
            } catch (RuntimeException failure) {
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
}
~~~

Usage:

~~~java
Long id = unitOfWork.inTransaction(session -> {
    Customer customer = new Customer("sample@example.com");
    session.persist(customer);
    return customer.getId();
});
~~~

The helper defines a new session/transaction boundary per call. It suits **independent** operations, but does not automatically provide transaction propagation, rollback rules for checked exceptions, nested transactions, JTA, timeouts, transaction synchronization, or distributed tracing like a mature transaction manager. If the application already uses Spring/Jakarta EE, prefer the framework's transaction mechanism. Newer Hibernate versions also offer transaction utility APIs on `SessionFactory` depending on version; check the version's API before building custom abstractions.

### Should You Retry Directly Inside the Helper?

Do not automatically retry inside the same `Session` after an SQL error. If retries are needed due to deadlocks or optimistic locking, each attempt must have a new transaction/session, and retries are only suitable for operations designed to be idempotent or with clear recovery policies. With uncertain commit outcomes, you also cannot assume for certain that the previous attempt rolled back.

## 15. Monitoring Resources and Errors in Practice

When debugging session lifecycles, logs should help answer:

| Question | Where to Check |
|---|---|
| How many sessions did a request/job open? | Hibernate metrics or instrumentation at the application/repository layer. |
| Which transactions committed, rolled back, or timed out? | Transaction manager logs, tracing, and database monitoring. |
| Is a session holding too many entities? | Hibernate statistics, heap profiling, persistence context scope. |
| Is the connection pool exhausted? | Pool active/idle/pending/timeout metrics, stack traces where connections are borrowed. |
| Did SQL run before the exception occurred? | `org.hibernate.SQL` logs, bind logs, and traces per transaction/request. |
| Did the error occur at flush or at commit? | Stack trace, transaction logging, and DB constraints. |
| Is lazy loading happening outside session boundaries? | `LazyInitializationException` stack trace, fetch mappings, and serialization layer. |

With Hibernate 6, common loggers are:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

This is an example of Spring Boot `application.properties` syntax; exact logger configuration depends on the framework and Hibernate version. Bind parameter logs may contain sensitive data, so enable selectively in test environments or per system security policy.

To observe connection returns, monitor active connection counts on the pool and connection wait timeouts. Do not diagnose a "leak" merely from seeing many sessions or many SQL statements; correlate with transaction durations and pool release behavior.

## 16. Four Practical Scenarios to Clarify Boundaries

### Scenario A — Commit Succeeds, Session Closes

~~~java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(new Customer("a@example.com"));
        tx.commit();
    } catch (RuntimeException e) {
        rollbackIfPossible(tx, e);
        throw e;
    }
}
~~~

If no error occurs, the transaction commits and the session closes upon exiting the block. Querying again from a new session sees the record per normal isolation/mapping.

### Scenario B — Flush Sent SQL, Then Rollback

~~~java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(new Customer("b@example.com"));
        session.flush(); // INSERT may have already run
        throw new IllegalStateException("Simulated business failure");
    } catch (RuntimeException e) {
        rollbackIfPossible(tx, e);
        // In an exercise, you can log and verify the failure scenario.
    }
}
~~~

If rollback succeeds, the insert is not committed despite SQL appearing in logs. If the identifier uses a sequence, the fetched sequence number might not be returned after rollback; that does not compromise transaction atomicity for the inserted record.

### Scenario C — Unique Constraint Error, Retry in a New Session

~~~java
try {
    unitOfWork.inTransaction(session -> {
        session.persist(new Customer("existing@example.com"));
        session.flush();
        return null;
    });
} catch (RuntimeException failure) {
    // The failed session was already closed by unitOfWork.
    // Decide to return a duplicate email message, or retry per business rules.
    log.warn("Customer creation failed", failure);
}
~~~

Do not switch to `persist()` another entity inside the same failed session/transaction. If the failure is a duplicate email, retrying identical data will not resolve the root cause.

### Scenario D — Handle Lazy Loading Before Close

~~~java
List<String> skus = unitOfWork.inTransaction(session -> {
    Order order = session.createSelectionQuery(
        "select distinct o from Order o " +
        "left join fetch o.lines where o.id = :id", Order.class
    ).setParameter("id", orderId).getSingleResult();

    return order.getLines().stream()
        .map(OrderLine::getSku)
        .toList();
});

// Using skus after the session closes remains safe
// because this is a materialized List<String>, not a lazy collection.
~~~

In practice, observe when SQL is sent, when transactions commit/rollback, when sessions close, and how accessing entities/collections after close behaves. What matters is **setting resource boundaries according to business logic**, not making `Session` live as long as possible.

## 17. Operational Principles to Remember

When managing Hibernate directly, a basic unit of work always has **a clear session owner**, a **clear transaction boundary**, and **cleanup paths for both success and failure**. Code should read in sequence: obtain session from factory, begin transaction, perform ORM operations, commit or roll back, and close session.

Decisive points:

1. **Create `SessionFactory` once at application scope** and share it thread-safely; **do not share `Session` across threads**.
2. **Open sessions for a short unit of work**; use `try-with-resources` when the application itself owns the session.
3. **Begin/commit/rollback transactions deliberately**; specifically do not use `close()` instead of rollback and do not use `flush()` instead of commit.
4. **After a flush/JDBC/transaction error, terminate the failed session**; retry if needed in a new transaction/session following idempotency policies.
5. **Preserve the original exception**, while recording rollback/close failures using suppressed exceptions and appropriate logging.
6. **Load required return data before closing the session**, or use DTOs/projections to avoid relying on lazy loading in downstream layers.
7. **Respect framework ownership**: in Spring/JTA container-managed environments, let the transaction manager handle session/persistence context lifecycles per its contract.

In summary, `Session` is where Hibernate tracks entities within a unit of work; `Transaction` determines whether those SQL operations are confirmed or aborted; `SessionFactory` provides shared infrastructure; and `close()` terminates the session's resource lifecycle. Designing all four boundaries correctly prevents resource leaks, prevents operating on broken contexts after exceptions, and preserves data consistency whether business operations succeed or fail.
