# Distinguishing the Lifecycle of Session, Transaction, and JDBC Connection

When working with Hibernate ORM, developers frequently see three concepts appear side by side: **`Session`**, **transaction**, and **JDBC `Connection`**. They are closely related, yet **do not share the same lifetime** and **do not share the same responsibilities**. Confusing these three concepts leads to common mistakes such as holding connections too long, assuming `flush()` permanently saved data, accessing lazy associations after `Session` closes, or mistakenly closing a connection managed by Hibernate.

In a Hibernate-based system, start with three independent questions:

1. **Which Java entities is the Session currently managing?** This is a question about the *persistence context* and object lifecycle.
2. **Which transaction do the current read/write operations belong to?** This is a question about *atomicity, commit, rollback, isolation*, and unit-of-work boundaries.
3. **Through which JDBC connection are SQL statements sent, and who currently holds that connection?** This is a question about database resources, pools, and how Hibernate acquires/releases connections.

A `Session` may live longer than a transaction; a transaction may require a JDBC connection for part or all of its duration; and a connection obtained from a pool may continue living physically after Hibernate "closes" or returns it to the pool.

## 1. Three Concepts, Three Responsibilities

| Component | Nature | Main Responsibility | Who Usually Manages It? |
|---|---|---|---|
| **Hibernate `Session`** | Hibernate API object and **persistence context** | Entity tracking, identity map, state changes, lazy loading, SQL coordination | Application, Hibernate, or a framework like Spring |
| **Transaction** | Consistency boundary of a unit of work | Commit/rollback, atomicity; interacts with database isolation mechanisms | JDBC/resource-local, JTA, or transaction manager |
| **JDBC `Connection`** | Database access channel via JDBC driver | Creating statements, binding parameters, executing SQL, receiving results | Hibernate via `ConnectionProvider`/`DataSource` and connection pool |

**A Session is not a connection.** A Session provides the ORM API and entity management context; it uses a JDBC connection when SQL execution is required.

**A Session is also not a transaction.** A Session can exist before a transaction starts, while a transaction is active, and after a transaction has committed. However, application design should pick clear boundaries, typically **one business unit of work corresponding to one transaction** and an appropriate persistence context.

**A transaction is not synonymous with a single `Connection` object in every configuration.** In standard resource-local applications, one database transaction attaches to one JDBC connection at a time. With JTA, transactions are coordinated by a transaction manager and may span multiple resources with environment-specific connection attachment details. How Hibernate acquires and releases connections also depends on connection handling mode and transaction coordination.

### Architecture Diagram

```mermaid
flowchart TB
    APP["Service / Repository / Application"] --> SESSION["Hibernate Session"]
    SESSION --> PC["Persistence Context\nEntity identity, snapshots, actions"]
    SESSION --> TX["Transaction coordination"]
    SESSION --> JDBC["JDBC coordination"]
    TX --> JDBC
    JDBC --> CP["ConnectionProvider / DataSource"]
    CP --> POOL["Connection Pool"]
    POOL --> CONN["JDBC Connection"]
    CONN --> DB["Database"]
```

This is a **responsibility** diagram, not a claim that Session holds a physical Connection object throughout its entire lifecycle. Internal execution objects may vary across Hibernate ORM 6.x/7.x, framework integrations, and configuration.

## 2. Visualizing with Three Timelines

Suppose the application processes an HTTP request updating an employee's salary:

```text
Time  ─────────────────────────────────────────────────────────────▶

Request   |---------------------- request in progress ------------------|

Session       open ========================================== close
                          | Persistence context |

Transaction          begin -------------------- commit
                                | flush SQL |

Connection            (not necessarily acquired yet)
                             acquire ========= release
                                 | JDBC |

Database                           UPDATE ...     COMMIT
```

Meaningful milestones:

- **`openSession()`** creates a Session with a persistence context. This **does not guarantee** Hibernate immediately borrows a JDBC connection from the pool.
- **`beginTransaction()`** starts transactional work. Depending on configuration and the connection provider, Hibernate may need to acquire a JDBC Connection immediately to prepare the transaction, or may delay until SQL is needed.
- **`find()`, `getResultList()`, `flush()`** are operations that can generate SQL and therefore require JDBC.
- **`commit()`** ends the transaction successfully; Hibernate typically flushes pending changes before committing. At which point the connection returns to the pool depends on the connection handling mechanism.
- **`close()`** ends the Session, releasing the context and remaining resources held by the Session. When a connection pool is used, "closing" a connection in pool semantics usually means **returning it to the pool**, not necessarily closing the TCP socket to the database.

Note that the diagram illustrates **one typical flow**, not a fixed rule for exact acquire/release timing in every configuration. Some systems acquire a connection when opening Session; some acquire at transaction start; others acquire when running the first SQL statement.

## 3. Lifecycle of a Hibernate Session

### 3.1. How Is a Session Created?

`SessionFactory` is the expensive-to-build Hibernate configuration and infrastructure object, usually initialized **once** and shared while the application runs. `SessionFactory` is designed for concurrent use across multiple threads.

In contrast, `Session` is a **stateful unit of work**, created for a specific operational scope:

```java
SessionFactory sessionFactory = /* pre-initialized infrastructure */;

try (Session session = sessionFactory.openSession()) {
    // Session is open.
    // Can begin transaction and operate on entities.
}
// AutoCloseable: Session is closed at the end of the try block.
```

In Spring/Jakarta EE applications, the framework typically manages `Session` or `EntityManager` per transaction/request; in that case, developers **do not manually call `close()`** on container-managed Sessions/EntityManagers.

A Session is **not safe for concurrent use**. Do not share one `Session` across requests, across threads, or store a Session as a singleton field. Each thread/unit of work requires a properly managed context.

### 3.2. Persistence Context Is the "Entity Management Memory"

A Session holds a **first-level cache** or persistence context. This is not merely a speedup cache: it also maintains entity identity and supports dirty checking, write-behind, and association management.

Consider the entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "employees")
public class Employee {
    @Id
    private Long id;

    private String name;

    @Version
    private long version;

    protected Employee() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

Within the same persistence context:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Employee first = session.find(Employee.class, 10L);
    Employee again = session.find(Employee.class, 10L);

    System.out.println(first == again); // true if entity is found.
    tx.commit();
}
```

Hibernate maintains **one managed object per entity identity** within a persistence context. A subsequent `find` is normally satisfied from the persistence context if the entity is already managed and loaded, without necessarily running a second SELECT.

**The first-level cache belongs to the Session.** Closing the Session or calling `clear()` ends management of those entities; this cache is neither the SessionFactory's second-level cache nor the query result cache.

### 3.3. Entity State Attaches to Session, Not Directly to Connection

Common states:

| State | Meaning | Example |
|---|---|---|
| **Transient/new** | Java object not yet managed by Session and not persistent in the current context | `new Employee()` |
| **Persistent/managed** | Object actively tracked by the persistence context | Result of `session.find(...)` or entity after `persist(...)` |
| **Detached** | Entity previously managed, currently not tracked by any Session | After `detach()`, `clear()`, or `close()` |
| **Removed** | Entity marked for deletion in the persistence context; actual SQL DELETE may wait for flush | `session.remove(employee)` |

A managed entity **does not need to hold a dedicated JDBC connection** while managed. Hibernate can hold entities and snapshots in memory even before acquiring a connection or after returning the connection to the pool.

Example:

```java
Employee employee;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    employee = session.find(Employee.class, 10L);
    tx.commit();
}
// Session is closed; employee becomes detached.

employee.setName("New Name"); // Mutates Java object.
                              // Not automatically written to DB at this point.
```

To save changes on a detached entity, a new unit of work is needed, such as reloading the managed entity and editing it, or using `merge()` with proper semantics. `merge(detached)` returns a **managed instance** in the receiving Session; the passed-in detached object does not turn into a managed object itself. Do not equate still holding a Java reference with the Session still managing the entity.

### 3.4. What Does Closing the Session Do?

`Session.close()` ends the persistence context and releases remaining resources owned by the Session. After closing:

- No further HQL/Criteria or Session operations may run on that Session object.
- Loaded entities remain Java objects, and **already-initialized** values can still be read.
- Uninitialized lazy associations/collections cannot arbitrarily issue SQL via the old Session; `LazyInitializationException` usually occurs if accessed outside an appropriate Session.
- Changes on detached entities are not automatically dirty-checked or flushed by the closed Session.

Closing a Session **does not mean committing**. If a transaction is left unfinished, cleanup/rollback behavior depends on the environment, so applications must **explicitly commit or roll back**. Never rely on `close()` to confirm a transaction succeeded.

## 4. Lifecycle of a Transaction

A transaction is the boundary ensuring a group of database operations is treated as **one consistent unit of work**. In typical resource-local Hibernate:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Employee employee = session.find(Employee.class, 10L);
        employee.setName("Lan");

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Main phases:

1. **Begin**: establishes the transaction boundary, preparing for read/write operations.
2. **Execute business logic**: read data, modify managed entities, invoke `persist()`, `remove()`, or queries.
3. **Flush (when needed)**: translates pending changes into SQL and executes via JDBC.
4. **Commit**: requests the database to confirm the transaction. After successful commit, data is accepted by the database under transaction guarantees.
5. **Rollback on error**: undoes the database effects of changes inside that transaction within its scope.

`tx.isActive()` in the example is a pragmatic check; when handling complex failures, transaction status or transaction manager exceptions may also need inspection. Once a Hibernate Session/transaction fails during flush or JDBC execution, **it is normally best to roll back, discard that Session, and create a new Session** for subsequent work. Do not expect the persistence context to automatically revert to an exact match with the database after rollback.

### 4.1. How Do Commit, Flush, and Close Differ?

| Operation | Acting Component | Direct Effect | Guarantees Data Committed? |
|---|---|---|---|
| `session.flush()` | Session | Synchronizes pending changes from persistence context to database via SQL | **No** |
| `tx.commit()` | Transaction | Ends transaction successfully, usually triggering flush prior to commit | **Yes**, if commit succeeds |
| `tx.rollback()` | Transaction | Requests database to abort uncommitted changes in the transaction | No, as its purpose is aborting |
| `session.close()` | Session | Releases persistence context and Session resources | **No** |
| `connection.close()` via pool | JDBC/Pool | Returns connection to pool when supplied by a pool | **No** |

The statement "calling `save/persist` means INSERT is already committed" is also inaccurate in general. For many identifier generation strategies, Hibernate defers DML until flush; for IDENTITY or operations needing database-generated values immediately, INSERT can happen early. **SQL having executed** and **transaction having committed** remain two distinct milestones.

### 4.2. Flush Is Not Commit

Suppose:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Employee employee = session.find(Employee.class, 10L);
    employee.setName("Trial Name");

    session.flush(); // May have executed UPDATE against the database.
    tx.rollback();   // UPDATE is rolled back in the database.
}
```

After `flush()`, the database may have received and processed the UPDATE within the current transaction, including constraint/lock checks. Whether other transactions see that change depends on isolation level and DBMS; either way, **no commit has occurred**.

`flush()` can happen:

- Before `commit()`.
- Before certain queries to ensure consistency with pending changes, depending on `FlushMode` and circumstances.
- When the developer explicitly invokes `session.flush()`.
- At points where Hibernate needs synchronization due to ID strategies or related actions.

Do not confuse flush mode with transaction boundaries. For instance, `FlushMode.MANUAL` can prevent changes from being flushed automatically; the assumption "commit always flushes all changes" only holds under standard configurations/operations allowing auto flush.

### 4.3. DB Rollback Does Not Automatically Revert Java Objects

```java
Employee reference;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    reference = session.find(Employee.class, 10L);
    reference.setName("Temporary Name");

    tx.rollback();
}
// Database may still contain the old name.
// Java object "reference" may still hold "Temporary Name".
```

Rollback affects the **database transaction**, not turning back time to undo every setter invoked on Java objects. After rollback, the persistence context may be out of sync with the DB; the common safe choice is terminating the Session and starting a new unit of work.

### 4.4. Read Transactions Matter Too

A `SELECT` query may run even if the application never called `beginTransaction()`, depending on Hibernate APIs, JDBC autocommit, transaction manager configuration, and DBMS. However, that **does not mean** transactions should be omitted from all read operations.

In many applications, related read queries in the same business flow need a transaction to:

- Provide a clear consistency boundary across consecutive queries.
- Apply expected isolation levels and locking behavior.
- Manage resource lifetimes properly.
- Conform to JPA/framework contracts and active transaction management.

A **read-only** transaction in Spring or Hibernate can supply optimizations and hints to frameworks/drivers, yet **should not be relied upon as an absolute security mechanism blocking writes** in every environment.

## 5. Lifecycle of a JDBC Connection

### 5.1. JDBC Connection Is a Database Resource

A `java.sql.Connection` represents a logical connection session at the JDBC layer to the DBMS. JDBC uses the connection to create `PreparedStatement`s, execute SQL, and read `ResultSet`s:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         "select name from employees where id = ?")) {

    ps.setLong(1, 10L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("name"));
        }
    }
}
```

The snippet above is **plain JDBC**, where the application directly owns the lifecycle of the connection borrowed from `DataSource`. In a Hibernate application, **Hibernate usually manages the JDBC Connection** for ORM operations, so usage and closing responsibilities differ.

If `DataSource` uses a connection pool such as HikariCP, calling `connection.close()` on the pool's wrapper typically **returns the logical connection to the pool** rather than closing the physical socket. Physical connections are reused or retired by the pool based on max lifetime, health, and pool policies.

### 5.2. Hibernate Can Acquire Connections Lazily

When calling:

```java
Session session = sessionFactory.openSession();
```

Hibernate creates a Session, yet **there is no universal rule** that the pool immediately loses a connection. Connection handling modes support **delayed acquisition**: Hibernate borrows a connection only when JDBC is genuinely required.

Operations that may require a connection include:

- Executing SELECT, UPDATE, INSERT, or DELETE.
- Retrieving database-generated identities/keys.
- Querying metadata or performing other JDBC calls.
- Configuring transaction state such as autocommit, isolation, or enlisting with a transaction manager, depending on driver/provider/configuration.

Therefore, "no SQL ran, so definitely no connection was acquired" is also too absolute. In a resource-local transaction, Hibernate may borrow a connection right at `beginTransaction()` if it needs JDBC to ensure `autoCommit=false`. If the connection provider guarantees autocommit is already disabled and is configured consistently, delayed acquisition may behave differently.

### 5.3. Connection Release Depends on Connection Handling Mode

Hibernate has connection handling modes, such as values in `org.hibernate.resource.jdbc.spi.PhysicalConnectionHandlingMode`:

| Behavior Group | Meaning |
|---|---|
| **Immediate acquisition** | Acquires connection early when Session/JDBC coordinator initializes per config |
| **Delayed acquisition** | Delays acquiring connection until JDBC is needed |
| **Release after transaction** | Typically releases connection once the transaction completes |
| **Release after statement** | May release after each JDBC statement when environment, transaction coordinator, and open resources allow |
| **Hold until Session close** | May hold connection until Session closes |

Specific enum names in modern Hibernate include `IMMEDIATE_ACQUISITION_AND_HOLD`, `DELAYED_ACQUISITION_AND_HOLD`, `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION`, and `DELAYED_ACQUISITION_AND_RELEASE_AFTER_STATEMENT`. Consult the documentation of the exact **Hibernate version and integration** you run to know the default mode and practical constraints.

A related configuration property is:

```properties
# Illustrative example; configure only when transaction integration is understood.
hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION
```

This illustrates **one mode option**, not a recommendation to change defaults across all applications. Systems using JTA, container-managed pools, or resource-local mechanics may need different modes.

### 5.4. One Session Can Use Multiple JDBC Connections Over Time

Imagine a Session opened, reading data in a first transaction, committing, and then executing a second transaction:

```text
Session        |========================== same Session ==========================|

Transaction 1      [begin ------- SELECT ------- commit]

Connection A              [borrow -------- return]

Transaction 2                                      [begin ---- UPDATE --- commit]

Connection B                                            [borrow ----- return]
```

Depending on configuration, `Connection A` and `Connection B` may be:

- The same physical connection lent out again by the pool.
- Two different physical connections.
- Different logical wrappers over the same DB-side resource.

Hence, **do not design business logic assuming "opening a Session once gives one pinned connection."** If an application needs connection-level state such as temporary tables, session variables, or connection-scoped advisory locks, it must understand exact release/reacquire behavior and transaction boundaries.

### 5.5. Pooled Connections Must Not Be Held Indefinitely

Pools have finite size. Suppose a pool has 10 connections and 10 concurrent requests hold transactions/connections while making HTTP calls to another service that take several seconds. An 11th request may wait for a connection and time out. The issue lies in **resource hold duration**, not just HQL/SQL count.

A pragmatic principle: **keep transactions open only for work that genuinely needs a transaction, avoid network I/O or unrelated slow processing inside transactions**, and ensure commit/rollback finishes so the pool can reclaim connections.

## 6. A Complete Three-Lifecycle Example

Suppose we have a `BankAccount` entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "bank_accounts")
public class BankAccount {
    @Id
    private Long id;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal balance;

    @Version
    private long version;

    protected BankAccount() {}

    public BigDecimal getBalance() { return balance; }

    public void debit(BigDecimal amount) {
        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        balance = balance.add(amount);
    }
}
```

Minimal money transfer service:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

import java.math.BigDecimal;

public final class TransferService {
    private final SessionFactory sessionFactory;

    public TransferService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void transfer(Long fromId, Long toId, BigDecimal amount) {
        if (fromId.equals(toId)) {
            throw new IllegalArgumentException("Source and destination accounts match");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                BankAccount from = session.find(BankAccount.class, fromId);
                BankAccount to = session.find(BankAccount.class, toId);
                if (from == null || to == null) {
                    throw new IllegalArgumentException("Account not found");
                }
                if (from.getBalance().compareTo(amount) < 0) {
                    throw new IllegalArgumentException("Insufficient balance");
                }

                from.debit(amount);
                to.credit(amount);
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }
}
```

In this example:

- **Session** lives from `openSession()` to the end of the `try` block; it manages two `BankAccount` instances and tracks changes to their `balance` attributes.
- **Transaction** starts at `beginTransaction()`. Both balance updates reside in one transaction; if commit succeeds, both updates are accepted. If failure happens before commit and rollback succeeds, uncommitted DB changes are aborted.
- **Connection** is borrowed by Hibernate from the provider/pool when JDBC operations need it. Two SELECTs and UPDATEs generated at flush/commit run via JDBC. Exact borrow/return points depend on connection handling.
- **`@Version`** enables optimistic locking to detect certain conflicting concurrent updates; transaction isolation and business rules remain necessary to protect other invariants.

This example clarifies lifecycles rather than representing a complete banking implementation: a real transfer system must consider reconciliation, ledgers, idempotency, locking/concurrency, currencies, transaction limits, retries, and auditing. In particular, if commit ends with a connection failure yielding an **uncertain outcome** (unknown whether the database committed), do not blindly retry transfers without idempotency mechanisms.

### When Do Certain Operations Occur?

| Line of Code | Persistence Context | Transaction | JDBC Connection |
|---|---|---|---|
| `openSession()` | Newly created | Not started | May not be acquired yet |
| `beginTransaction()` | Ready to manage entities | Started | May need to be acquired/prepared |
| `session.find(...)` | Entity becomes managed | Active | Needed if SELECT actually runs |
| `from.debit(amount)` | Managed entity mutates state | Active | May **not** emit SQL yet |
| `tx.commit()` | Flushes relevant changes | Requests commit | Uses JDBC for DML and commit |
| `session.close()` | Context released | Must already be explicitly terminated | Releases held resources per mode |

The phrasing "may" in the JDBC column is intentional: Hibernate has multiple connection handling modes and might not need a SELECT if the entity is already in the persistence context/cache; exact connection timing cannot be deduced solely from a few lines of Java.

## 7. Must a Session Match Exactly One Transaction?

**Not at the API level**, though spanning a Session across multiple transactions must be designed cautiously.

Example of a formally valid Session executing multiple sequential transactions:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx1 = session.beginTransaction();
    Employee e = session.find(Employee.class, 10L);
    tx1.commit();

    // Session remains open, e may still be a managed entity.

    Transaction tx2 = session.beginTransaction();
    e.setName("Next Name");
    tx2.commit();
}
```

Here, `Session` lives across `tx1` and `tx2`. **The persistence context may retain data read from the first transaction** when entering the second transaction. That is why long-lived Sessions risk stale data, memory consumption, and hard-to-reason-about business boundaries.

For ordinary requests/commands, **Session-per-unit-of-work** or transaction-scoped persistence context is the easier model to control. If an extended persistence context is genuinely required (e.g., multi-step interactive flows), you must explicitly manage detached/managed records, stale data, memory, conflicts, and transaction boundaries.

Conversely, a transaction in a JTA environment can encompass multiple data access units and multiple properly enlisted persistence contexts/resources. That is the transaction manager's responsibility; do not arbitrarily call `openSession()` yourself and assume it automatically joins the container transaction.

## 8. How Do Resource-Local Transactions and JTA Differ?

Hibernate can operate in different transaction management environments.

### 8.1. Resource-Local / JDBC Transaction

With resource-local, the application or framework uses transactions tied to a single database resource, typically via a JDBC transaction coordinator.

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        // ORM operations.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

When Hibernate actively manages a JDBC connection in this transaction, `begin` and `commit/rollback` coordinate with the appropriate JDBC transaction lifecycle. In raw JDBC, corresponding actions might be `setAutoCommit(false)`, `commit()`, and `rollback()` on `Connection`; Hibernate and the provider manage that on the application's behalf.

### 8.2. JTA Transaction

In a Jakarta Transactions environment, a **transaction manager** coordinates the transaction lifecycle; database resources can be enlisted in an active transaction. Hibernate participates via a JTA transaction coordinator instead of directly owning all commit logic as an isolated local transaction.

Conceptual example in a container-managed environment:

```java
import jakarta.transaction.Transactional;

public class EmployeeService {
    @Transactional
    public void renameEmployee(Long id, String newName) {
        // EntityManager/Session is injected and container-managed.
        // Operate on entities; container manages commit/rollback.
    }
}
```

A real environment requires properly configured transaction manager and DI/container infrastructure; an annotation alone does not start a transaction without runtime processing.

| Question | Resource-Local | JTA |
|---|---|---|
| Who coordinates the transaction? | Application/Hibernate/resource-local framework | JTA transaction manager |
| Typical scope | Single database resource | Can coordinate multiple resources depending on environment |
| Who terminates the transaction? | Code/framework managing local transaction | Container/transaction manager or JTA boundary |
| Connection release | Per JDBC coordination and handling mode | Per JTA/pool/transaction synchronization integration |
| Automatically distributed transaction? | No | Not by default; depends on resources and XA/coordination setup |

Do not assume simply enabling JTA makes every external system roll back together. An HTTP call or message publish does not automatically become part of a distributed transaction just because a method has `@Transactional`.

## 9. In Spring, What Does `@Transactional` Manage?

When using Spring Data JPA/Hibernate, Spring typically creates or reuses a persistence context, binding the EntityManager/Session and related resources to the transaction thread per integration. Example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeService {
    private final EmployeeRepository repository;

    public EmployeeService(EmployeeRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(Long id, String newName) {
        Employee employee = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));

        employee.setName(newName);
        // Dirty checking; flushes to DB before/at commit if appropriate.
    }

    @Transactional(readOnly = true)
    public String readName(Long id) {
        return repository.findById(id)
            .map(Employee::getName)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));
    }
}
```

`EmployeeRepository` here is understood as a Spring Data repository declared in the project, such as an interface extending `JpaRepository<Employee, Long>`.

In typical configurations:

1. A call passing **through the Spring proxy/interceptor** into `rename(...)` starts or joins a transaction.
2. The repository accesses the Spring-managed EntityManager; the underlying Hibernate Session tracks the managed `Employee`.
3. Changes from `employee.setName(...)` are recorded by Hibernate in the persistence context.
4. When the method finishes normally, the transaction manager handles flush/commit; when an eligible exception occurs, rollback is triggered per configured rules.
5. Resources/session/connection are cleaned up when the corresponding scope ends.

Points to remember:

- In common Spring proxy mode, **self-invocation** (a method in the same class directly calling a `@Transactional` method) may bypass the interceptor because the call does not go through the proxy.
- Spring's default normally rolls back on `RuntimeException` or `Error`; checked exceptions do not automatically trigger rollback without suitable `rollbackFor` configuration. Rules can be customized.
- `@Transactional(propagation = ...)` adjusts transaction boundaries, **not necessarily creating a new Hibernate Session** in every case.
- `@Transactional(readOnly = true)` is a read-only/optimization hint; database-level enforcement varies.
- Do not manually close an EntityManager/Session whose transaction is managed by Spring.

### `REQUIRES_NEW` May Use an Additional Connection

If an outer method already has an active transaction holding a connection, calling a method with `Propagation.REQUIRES_NEW` may suspend the outer transaction and create a new transaction. The new transaction may require **an additional connection** while the outer connection remains held. Under high concurrency, the pool can exhaust if connection count is insufficient and nested calls compete for resources.

```text
Outer @Transactional     [---------- TX-A ----------]
                                | suspended |
Inner REQUIRES_NEW             [--- TX-B ---]
                               ^ another connection may be needed
```

This is a practical illustration of why "one request only needs one JDBC connection" is not a safe assumption.

## 10. Transaction Isolation and Hibernate Session Do Not Replace Each Other

The persistence context provides identity and object tracking, but **is not a database transaction isolation mechanism**.

Standard isolation levels commonly referenced:

| Isolation | General Description |
|---|---|
| `READ UNCOMMITTED` | May allow observing uncommitted data, depending on DBMS |
| `READ COMMITTED` | Prevents dirty reads per standard; repeated reads in the same transaction may see different values |
| `REPEATABLE READ` | Adds guarantees for re-reading the same rows, though phantom/snapshot details vary by DBMS |
| `SERIALIZABLE` | Strong isolation level aiming for equivalence to a serial execution schedule; may produce serialization failures requiring suitable retries |

Distinguish clearly:

- **Database isolation:** What are concurrent transactions allowed to observe and modify?
- **Hibernate persistence context:** Which objects does a Session hold in memory, and does it return the same managed entity on subsequent lookups?

For example, an external transaction commits an `Employee` name change. In a long-lived Session, `session.find(Employee.class, id)` may return **the existing managed instance** without issuing a SELECT to read the new name. That is a persistence context/stale state issue, even when the database uses proper isolation. `refresh()`, `clear()`, or opening a new persistence context can be used as required.

### Optimistic Locking and Transactions

`@Version` helps detect conflicts when two transactions modify the same entity based on a previously read version. Hibernate typically includes the version in the UPDATE condition and checks the affected row count; if the version has changed, it may throw an optimistic locking exception.

```sql
-- Illustrative SQL, not a verbatim string guaranteed by Hibernate.
update employees
set name = ?, version = ?
where id = ? and version = ?
```

Optimistic locking **does not extend Session lifetime** or pin a connection. It is a concurrency mechanism complementing transactions and mappings. If a conflict occurs, the transaction must handle rollback and retry in a deliberate new unit of work; never arbitrarily retry based on stale entity state.

## 11. Lazy Loading and Session Boundaries

A well-known error in Hibernate is `LazyInitializationException`. It typically happens when code attempts to access an unloaded association after the relevant Session has closed.

Example:

```java
Employee employee;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    employee = session.find(Employee.class, 10L);
    tx.commit();
}

// Session is closed.
String departmentName = employee.getDepartment().getName();
// If department was not initialized and requires the database,
// this operation may throw LazyInitializationException.
```

With mapping:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

The problem here is **there is no longer a valid persistence context to handle lazy access**, rather than merely "the connection closed." You cannot fix this properly by keeping an arbitrary JDBC Connection alive and expecting Hibernate proxies to work.

Normally suitable design approaches:

**Fetch the required data inside the transaction:**

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Employee employee = session.createSelectionQuery("""
        select e from Employee e
        join fetch e.department
        where e.id = :id
        """, Employee.class)
        .setParameter("id", 10L)
        .getSingleResult();

    String departmentName = employee.getDepartment().getName();
    tx.commit();
}
```

**Return a complete DTO to the presentation layer:**

```java
public record EmployeeView(Long id, String name, String departmentName) {}

EmployeeView view = session.createSelectionQuery("""
    select new com.example.EmployeeView(e.id, e.name, d.name)
    from Employee e
    left join e.department d
    where e.id = :id
    """, EmployeeView.class)
    .setParameter("id", 10L)
    .getSingleResult();
```

**Use an entity graph** to load associations per use case when you do not want to embed fetch joins directly in every HQL query.

These techniques design **the data to retrieve before the Session ends**. Keeping Sessions open longer solely to avoid lazy exceptions can introduce memory overhead, N+1 queries, and harder-to-control transactions.

## 12. Why Can Open Session in View Be Risky?

**Open Session in View (OSIV)** or **Open EntityManager in View** keeps the persistence context open through the response rendering phase. The advantage is that the view layer can access lazy associations while the Session remains open.

However, look at all three lifecycles together:

```text
HTTP request:       |-------------------------------------------|
Business transaction:    [---- begin ---- commit ----]
Persistence context: |============================== close =====|
Lazy access at view:                              [SELECT?]
Connection:         may acquire/release multiple times depending on config
```

After the business transaction commits, the view layer may cause Hibernate to run extra SQL for lazy loading. Depending on JDBC autocommit and transaction configuration, that SQL may run outside the original business transaction. This makes query counts, data consistency, and connection hold durations hard to predict.

OSIV **does not necessarily hold a JDBC connection for the entire HTTP request**; that still depends on connection handling mode and when SQL executes. Nevertheless, keeping the Session open still permits queries during rendering, where they are difficult to control and measure.

In many JSON APIs, defining clear transactions in services and returning complete DTOs/response models reduces reliance on OSIV. Enabling or disabling OSIV depends on architecture and framework; if disabled, ensure all data needed for the response is loaded within the transaction.

## 13. Using Direct JDBC While Session Manages the Connection

Sometimes an application needs a specialized JDBC statement inconvenient to express in HQL. Hibernate `Session` provides `doWork` or `doReturningWork` to use the connection coordinated by Hibernate.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        int count = session.doReturningWork(connection -> {
            String sql = "select count(*) from employees where department_id = ?";

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, 7L);

                try (ResultSet rs = ps.executeQuery()) {
                    rs.next();
                    return rs.getInt(1);
                }
            }
        });

        System.out.println("Count: " + count);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Inside the callback:

- `connection` is the JDBC Connection supplied by Hibernate in the current context.
- Code **must close any Statement/ResultSet it creates** using try-with-resources.
- Code **must not arbitrarily call `connection.close()`**, because Hibernate/the transaction manager owns this connection's lifecycle.
- Do not change `autoCommit`, `commit()`, `rollback()`, isolation, or schema on the connection if doing so breaks transaction coordination.
- When mixing pending ORM changes with JDBC reads on the same table, establish proper ordering: if needed, call `session.flush()` **before** running JDBC so database rows reflect unsynchronized ORM changes.

### ORM Write-Behind Skews Expectations When Mixing JDBC

```java
Employee e = session.find(Employee.class, 10L);
e.setName("Minh");

// Without flushing, Hibernate's UPDATE may still sit in the action queue.
session.doWork(conn -> {
    // A JDBC SELECT here may still read the old name,
    // depending on whether Hibernate has flushed yet.
});

session.flush(); // Sends ORM changes to the database within the transaction.
```

Conversely, when JDBC directly updates a row already loaded as a managed entity by Hibernate, the persistence context **does not automatically know** that direct SQL modified that row. `refresh()`, `clear()`, or a different access boundary design may be needed to prevent stale state.

### Do Not Grab a Separate `Connection` from the Pool in the Same Business Flow and Assume It Shares the Transaction

Dangerous assumption example:

```java
// ORM is already operating inside transaction A...
Connection other = dataSource.getConnection();
// Execute SQL with "other" assuming it belongs to transaction A.
```

Acquiring another connection uncoordinated by the transaction manager may run in a separate transaction or independent autocommit. When ORM rolls back, SQL on the separate connection might still commit. In Spring/JTA applications, mixing JDBC with JPA requires proper integration, such as JDBC utilities participating in Spring's transaction manager with a suitably configured DataSource.

## 14. Connection Pools and Common Resource Failures

### 14.1. "Session Leak" vs. "Connection Leak"

- **Session leak:** Code fails to close a manually created Session or keeps a Session too long, leaving the persistence context and related resources alive beyond the unit of work.
- **Connection leak:** A borrowed connection is not returned to the pool within expected time, reducing available connections; causes may be unclosed resources, long transactions, or direct JDBC code holding connections.
- **Long-running transaction:** A transaction remains uncommitted/unrolled-back while waiting on network, user input, or slow tasks; it can hold connections, locks, snapshots, and database resources.
- **Pool exhaustion:** Requests needing connections exceed available connections within the wait timeout; caused by high load, slow SQL, long-held transactions, or genuine leaks.

A session leak can **lead to** a connection leak, yet the two phenomena are not identical. An open Session may have already returned its connection to the pool depending on handling mode. Conversely, a connection leak can happen from plain JDBC without any Hibernate Session involved.

### 14.2. Symptoms Worth Measuring

| Symptom | Likely Cause | What to Observe |
|---|---|---|
| `LazyInitializationException` | Lazy access after Session/persistence context closed | Fetch plans, transaction/service boundaries |
| Timeout waiting for a connection from pool | Pool exhaustion or connections held too long | Active/idle/pending connections, transaction durations |
| Extended lock waits | Long-open transactions or contention | DB lock views, active transactions, running SQL |
| Called `flush()` but data later "disappeared" | Transaction rolled back | Commit/rollback logs, exceptions |
| SQL sees different data than managed object | First-level cache or ORM/JDBC out of sync | `refresh`/`clear`, flush order, isolation |
| N+1 queries when serializing responses | Lazy loading outside service layer, OSIV | SQL logs per request, fetch plans, DTOs |
| Detached entity modified without DB changing | No longer managed | Session boundaries, merge/load-and-update |
| `TransactionRequiredException` | Operation requires a transaction without an active one | Service boundaries and transaction manager |

For pools like HikariCP, monitor active, idle, pending, and timeout metrics; for Hibernate, SQL logging and SessionFactory statistics help count queries and entity actions. On the database, measure execution time, lock waits, and transaction age. Correlate metrics along the same request/trace to locate where resources are held too long.

### 14.3. Do Not Hold a Session Open for Large Batches Without Managing Persistence Context

Processing 100,000 entities in one Session can cause the first-level cache to track huge numbers of objects and snapshots, driving up memory.

One batch-oriented pattern:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        int processed = 0;
        for (Employee employee : employeesToUpdate) {
            session.merge(employee);
            processed++;

            if (processed % 50 == 0) {
                session.flush();
                session.clear();
            }
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Periodic `flush()/clear()` helps limit managed entity counts, **but does not split the transaction itself**. The entire example still runs in one transaction, which can run long and hold locks/connections. For very large batches, consider splitting into smaller transactions with suitable checkpoints/idempotency, or using Hibernate `StatelessSession`/bulk operations as appropriate; evaluate business atomicity when splitting transactions.

## 15. Choosing Operational Scopes in Applications

### 15.1. Session-per-Operation

Each small operation opens a Session, starts a transaction, commits, and closes. This is simple, yet if a business flow spans multiple related operations, splitting into independent Sessions/transactions can break atomicity.

Flawed transfer design example:

```java
debitInItsOwnTransaction(from, amount);
creditInItsOwnTransaction(to, amount);
```

If debit commits and credit fails, the overall business operation cannot roll back together.

### 15.2. Session-per-Request / per-Unit-of-Work

One request or business use case uses one appropriate Session and a transaction encompassing all operations needing atomicity.

```text
Service method:    |-------------------------------|
Transaction:          [begin --------- commit]
Session:            [open ============= close]
Connection:             [borrow --- return]
```

This is usually the easiest design to reason about in synchronous applications. However, avoid extending transactions across asynchronous work, remote calls, or user interaction unless strictly necessary.

### 15.3. Extended Persistence Context

A persistence context can be kept across multiple transactions to support multi-step workflows. This requires explicit control over stale entities, memory pressure, transaction participation, concurrency, and context lifecycle. It is a specialized architectural choice and must never implicitly turn a Session into a singleton.

### 15.4. Database Connections May Be Released Before Session Closes

This is frequently overlooked in Session-per-request: an application can close its transaction, return the connection to the pool, while the Session stays open. Still holding a persistence context does not mean a connection is actively occupied. If a lazy query triggers later, Hibernate may need to re-borrow a connection; whether that is permitted under the active API/transaction is a separate matter.

## 16. Designing Resource Boundaries in Practice

A service flow handling a unit of work should generally follow this order:

```mermaid
flowchart TD
    IN["Receive input, perform initial validation"] --> TX["Open transaction / use @Transactional"]
    TX --> READ["Query required entities"]
    READ --> LOGIC["Validate business rules, mutate managed entities"]
    LOGIC --> SAVE["Flush/commit (framework or code)"]
    SAVE --> DTO["Build result containing needed data"]
    DTO --> OUT["Close persistence scope and return response"]
    LOGIC -->|Error| RB["Rollback, terminate unit of work"]
```

Specific scenarios:

**Querying an entity to update.** Open transaction, load entity, update managed fields, commit, close Session. On error, roll back and create a new Session when retrying.

**Querying a list for display.** Identify needed response fields upfront; use targeted DTO projections/entity graphs/fetch joins; prevent serialization layers from triggering dozens of implicit queries.

**Calling external services.** Separate remote calls from DB transactions when business rules allow. When coordinating data and messages, consider transactional outbox or appropriate consistency mechanisms instead of holding an SQL transaction open while waiting on the network.

**Batch processing.** Control persistence context size, SQL count, batch size, transaction duration, and error recovery; `flush()/clear()` only solves part of it.

**Mixing Hibernate and JDBC.** Use callbacks provided by Hibernate/framework or transaction-aware connections to stay in the right transaction; never close connections owned by Hibernate.

## 17. Confusing Questions and Accurate Answers

### "Does opening a Session open a database connection?"

**Not necessarily.** Depending on connection handling mode, provider, autocommit, and JDBC demand at that moment, a Session can be open without having borrowed a connection yet.

### "Does committing a transaction automatically close the Session?"

For a `Session` created by `sessionFactory.openSession()`, **`tx.commit()` is not equivalent to `session.close()`**. In try-with-resources examples, the Session closes upon exiting the `try` block. For framework/container-managed Sessions/EntityManagers, context lifecycle depends on configured scope.

### "Does closing a Session automatically commit?"

**Do not expect or rely on that.** Applications must complete transactions via explicit commit or rollback per rules.

### "Can one Session have multiple transactions?"

**Yes**, though entity state retained across transactions can become stale and complicate unit-of-work management. Never share a Session across threads.

### "Can one transaction use multiple Sessions?"

Under JTA or framework orchestration, multiple persistence contexts may participate in one shared managed transaction. However, opening a separate Session manually **does not prove** it joined the right transaction. Check the environment's transaction coordinator and integration.

### "Once `session.flush()` finishes, can other transactions see the data?"

**You cannot infer that.** Flush only emits SQL inside the current transaction. Visibility depends on database isolation; uncommitted data can still be rolled back.

### "Does closing a JDBC Connection close the Session?"

**No.** Connection and Session have separate lifecycles. Do not manually close a connection supplied by Hibernate inside `doWork`, as it disrupts resource coordination. If a connection was manually opened by the application via plain JDBC, the application must close it per the DataSource contract.

### "Does `LazyInitializationException` mean the pool ran out of connections?"

**No.** It primarily indicates a lazy proxy/collection no longer has an appropriate Session to initialize from; pool exhaustion is a distinct resource error.

### "Can SessionFactory, Session, and Connection all live throughout one request?"

It may happen coincidentally under a specific configuration, yet they have no 1:1 relationship or forced identical lifecycles. `SessionFactory` typically lives with the application, `Session` with a unit of work, and connections according to JDBC demand and pool/transaction policies.

## 18. Combined Diagnostic Case

Suppose API `GET /employees/10` exhibits:

- Inside the service, `find(Employee.class, 10L)` runs fast.
- The service returns the `Employee` entity to the JSON serializer.
- The JSON layer accesses `employee.getDepartment().getName()`.
- Occasionally `LazyInitializationException` occurs; in an environment with OSIV enabled, the API succeeds but generates extra SQL after the service finishes.

Three-layer analysis:

**Session:** If the persistence context closed before the serializer accessed the association, lazy loading cannot execute. If OSIV kept the context open, Hibernate can keep querying.

**Transaction:** The service transaction typically already committed before serialization. Queries triggered by the serializer (if any) may run outside the business transaction the service intended.

**Connection:** When the serializer triggers lazy SQL, Hibernate may need to borrow a connection to run SELECT, or be blocked by Session/transaction state. Having connections available in the pool does not fix transaction consistency or fetch planning issues.

Targeted adjustment is replacing the response with a DTO or explicitly fetching needed associations **within the business query boundary**:

```java
public record EmployeeResponse(Long id, String name, String department) {}

@Transactional(readOnly = true)
public EmployeeResponse findEmployee(Long id) {
    return entityManager.createQuery("""
        select new com.example.EmployeeResponse(e.id, e.name, d.name)
        from Employee e
        left join e.department d
        where e.id = :id
        """, EmployeeResponse.class)
        .setParameter("id", id)
        .getSingleResult();
}
```

This assumes `entityManager` is properly injected and `EmployeeResponse` resides in package `com.example`. The response contains the needed scalar values, so the JSON layer does not touch lazy associations. This clarifies boundaries and eliminates unexpected queries.

## 19. Quick Reference Table

| Action | Session | Transaction | JDBC Connection |
|---|---|---|---|
| Open | `openSession()` or framework-provided | `beginTransaction()` or `@Transactional` | Borrowed by Hibernate/provider when needed |
| Managed artifacts | Entities + persistence context | Changes of a single unit of work | Statements, SQL, ResultSets |
| Can exist before SQL runs? | Yes | Yes | May not be borrowed yet |
| Can remain after commit? | Yes | That transaction no longer exists | May be returned, held, or reused depending on mode |
| Responsible for dirty checking? | Yes | Not directly | No |
| Responsible for commit/rollback? | Coordinates via transaction API | Yes | JDBC provides low-level operations in local transactions |
| Usable concurrently across threads? | No | Do not share context arbitrarily | Do not use concurrently on same JDBC Connection without an explicit contract |
| Termination | `close()`/container cleanup | `commit()` or `rollback()` | Returned to pool/closed per ownership |
| Symptoms when mismanaged | Lazy exceptions, stale entities, memory growth | Partial updates, lock timeouts, wrong rollbacks | Pool timeouts, connection leaks, resource exhaustion |

## Architectural Conclusion

In Hibernate ORM, **Session is the scope managing object state**, **Transaction is the scope ensuring database consistency and confirming changes**, and **JDBC Connection is the resource used to transmit SQL**. These three scopes must coordinate, yet they are not one and the same:

```text
Session     : "Which objects am I managing?"
Transaction : "Which database changes will commit or roll back together?"
Connection  : "Which JDBC resource am I using to send SQL right now?"
```

A solid design typically binds Session to a unit of work, opens explicit transactions covering data operations requiring atomicity, and lets Hibernate/the transaction manager together with the connection pool manage borrowing and returning JDBC Connections. When issues arise, identify the exact layer: **detached/lazy entities** are persistence context issues, **flush/rollback/isolation** are transaction issues, and **pool exhaustion/leaks** are connection resource issues. Properly distinguishing these three lifecycles is the foundation for using Hibernate safely and operating resilient applications.
