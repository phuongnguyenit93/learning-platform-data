# Distinguishing Entity Management and JDBC Connection Management

In JPA architecture, two concepts easily confused are **entity management** and **JDBC connection management**. Both participate in persisting data to a relational database, yet they manage different resources and solve different problems.

- **Entity management** answers: *Which Java objects are being tracked? How does their state change? When do changes need to be synchronized into SQL statements?*
- **JDBC connection management** answers: *Where does the application obtain database connections? Which connection executes SQL statements? How are transactions committed/rolled back and connections returned to the pool?*

Understanding this difference helps explain why changing a property on an entity can update the database without writing an `UPDATE` statement, why calling `flush()` is not yet `commit()`, and why closing an `EntityManager` does not mean closing the entire connection pool.

## 1. Two layers of responsibility in the same persistence flow

In an application using JPA, developers typically operate at the object layer. The JPA provider (e.g., Hibernate) manages the persistence context, generates the required SQL, and typically uses JDBC to communicate with the relational database.

~~~text
Application / business layer
    |
    | operates on Java objects
    v
JPA API: EntityManager
    |
    v
Persistence Context
    |  tracks entities, detects changes, decides synchronization
    v
JPA Provider / ORM (e.g., Hibernate)
    |  generates and executes SQL
    v
JDBC: DataSource -> Connection -> PreparedStatement
    |
    v
Relational database
~~~

If using JDBC directly, the path is shorter at the application layer:

~~~text
Application / business layer
    |
    | writes SQL manually, binds parameters, and reads results
    v
DataSource / Connection Pool
    |
    v
JDBC: Connection -> PreparedStatement -> ResultSet
    |
    v
Relational database
~~~

JPA and JDBC are not two competing connection types. **JPA is an API for persistence management and object-relational mapping; JDBC is an API for communicating with a database via SQL and connections.** In common relational JPA implementations, the JPA provider uses JDBC at a lower layer.

### Quick comparison table

| Perspective | Entity management with JPA | Connection management with JDBC |
|---|---|---|
| Central objects | `EntityManager`, persistence context, entity | `DataSource`, `Connection`, `Statement`, `ResultSet` |
| Managed resource | Java objects and their states | Database connections/sessions and JDBC resources |
| Way of working | `persist`, `find`, `remove`, modifying entity properties | Writing SQL, binding parameters, running statements, reading results |
| Object change tracking | Yes, for entities in the managed state | No; Java objects are plain objects |
| SQL generation | Provider can generate SQL from entity operations | Developer writes SQL explicitly |
| Unit of scope | Persistence context, typically tied to a transaction or `EntityManager` | Connection borrowed from `DataSource`/pool, typically serving a unit of work |
| Transactions | Via JPA/JTA/Spring; entity changes are flushed within the transaction | Via `Connection` or an external transaction manager |
| Resource release | Close `EntityManager`, end context per configuration | Close `ResultSet`/`Statement`/`Connection`; connection pool typically reclaims the connection |
| One-to-one link? | Cannot infer that each entity or `EntityManager` has its own connection | One connection can execute many SQL statements |
| Common risks | Detached entities, stale data, unexpected flush, N+1 queries | Connection leaks, forgotten rollback/close, SQL injection, wrong transaction scope |

## 2. Entity management: the persistence context tracks *objects*

### 2.1. What is an entity?

An entity is a Java class mapped to persistent data. For example:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {
        // Constructor for JPA
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

`@Entity` indicates that the class can be managed by JPA and mapped to a table. However, **an object instantiated from an entity class is not necessarily being tracked by JPA**. This depends on the object's state in the persistence context.

### 2.2. What is a persistence context?

A *persistence context* is the environment a JPA provider uses to manage a set of entities. An `EntityManager` works with a persistence context; that context holds the identity information and state of managed entities.

Key properties:

1. **Identity within context:** for the same entity type and primary key, the context maintains one corresponding managed instance. Two `find` calls in the same context typically return the exact same Java object.
2. **Dirty checking:** the provider detects modified properties on managed entities and schedules update SQL upon synchronization.
3. **First-level cache:** an already-managed entity can be returned directly from the context without re-running `SELECT`, depending on the operation.
4. **Unit of work:** multiple changes across entities can be synchronized into SQL at flush time rather than sending a SQL statement on every setter call.

This is **object state management at the application layer**, not allocating or maintaining database connection sockets.

### 2.3. Four common entity states

| State | Meaning | Example |
|---|---|---|
| **New / transient** | Newly created object, not yet in a persistence context | `new Customer("Lan")` |
| **Managed / persistent** | Tracked by a context; changes can be synchronized | Result of `em.find(Customer.class, id)` or entity passed to `persist` |
| **Detached** | Previously managed, but currently outside that context | After `em.detach(entity)`, `em.clear()`, or closing the context |
| **Removed** | Managed entity marked for deletion in the context | `em.remove(entity)` before deletion completes |

Some state transitions to remember:

~~~text
new -- persist() ----------> managed
managed -- remove() -------> removed
managed -- detach()/clear()
        or close context --> detached
detached -- merge() -------> returns a managed instance
~~~

Note that `merge(detached)` **returns a managed instance** containing the merged state; the detached object passed in does not automatically become managed. Afterward, continue working with the returned value:

~~~java
Customer managed = em.merge(detachedCustomer);
managed.setName("Updated name");
~~~

`remove()` requires a managed object; if you want to delete a detached entity, first obtain the corresponding managed instance in the context.

### 2.4. Dirty checking: why is there no need to write UPDATE?

Suppose `customer` is already a managed entity within a transaction:

~~~java
Customer customer = em.find(Customer.class, 42L);
customer.setName("Lan Nguyen");
~~~

There is no `em.update(customer)` in standard JPA. On flush, the JPA provider can detect that `name` changed and generate corresponding SQL:

~~~sql
UPDATE customer
SET name = ?
WHERE id = ?;
~~~

The SQL above illustrates the idea; actual SQL depends on the provider, mapping, update strategy, and configuration. If `@Version` is present, the SQL may also participate in optimistic locking.

**Important condition:** the entity must be managed, and the write operation must take place inside a valid transaction. Modifying a detached entity does not automatically trigger an update in the database.

## 3. JPA example: updating via object state

The following example uses JPA's **resource-local transaction**. `EntityManagerFactory` (`emf`) is initialized and configured at the application level and should not be recreated per method call.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class CustomerJpaService {
    private final EntityManagerFactory emf;

    public CustomerJpaService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void renameCustomer(long id, String newName) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Customer customer = em.find(Customer.class, id);
            if (customer == null) {
                throw new IllegalArgumentException("Customer not found: " + id);
            }

            customer.setName(newName); // Managed entity: JPA tracks change
            tx.commit();               // Provider flushes when needed, then commits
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

Proper mental sequence:

1. `emf.createEntityManager()` creates an `EntityManager` and an appropriate entity management context.
2. `tx.begin()` starts a resource-local JPA transaction.
3. `em.find(...)` fetches `Customer` and puts the entity into the managed state (if found).
4. `customer.setName(...)` only mutates the Java object; the provider marks or detects the difference via dirty checking.
5. When flushing is needed (usually before or during commit), the provider translates changes into SQL and executes them via JDBC.
6. `tx.commit()` requests transaction completion. `em.close()` ends the `EntityManager`; providing and releasing physical connections belong to the underlying infrastructure.

This example assumes the JPA configuration uses `RESOURCE_LOCAL`. With JTA or a framework-managed transaction manager, do not call `getTransaction()` manually like this.

## 4. JDBC connection management: resources and SQL statements

### 4.1. Roles of JDBC components

- `DataSource`: connection provider; usually configured with a connection pool.
- `Connection`: represents a JDBC connection/session where SQL statements and transaction control are performed.
- `PreparedStatement`: SQL statement with safely bound parameters, avoiding direct string concatenation from user data.
- `ResultSet`: query results that the developer must read and map into data/objects.
- Connection pool: reuses physical connections, reducing the overhead of opening new connections.

`Connection` **does not know** which `Customer` object is managed or detached. It only executes SQL commands and other transaction/JDBC operations.

### 4.2. Same business task, written in plain JDBC

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class CustomerJdbcService {
    private final DataSource dataSource;

    public CustomerJdbcService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void renameCustomer(long id, String newName) throws SQLException {
        String sql = "UPDATE customer SET name = ? WHERE id = ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement stmt =
                             connection.prepareStatement(sql)) {
                    stmt.setString(1, newName);
                    stmt.setLong(2, id);

                    int rowsUpdated = stmt.executeUpdate();
                    if (rowsUpdated != 1) {
                        throw new SQLException(
                            "Expected one customer, updated: " + rowsUpdated
                        );
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }
}
~~~

Here, the developer directly specifies:

1. When to borrow a `Connection` from `DataSource`.
2. When to disable auto-commit and start the transaction scope.
3. Which SQL runs, what parameters are bound, and how many rows are affected.
4. When to call `commit()` or `rollback()`.
5. When to close `PreparedStatement` and `Connection` via `try-with-resources`.

If `DataSource` uses a connection pool, `connection.close()` typically **returns the connection to the pool** instead of closing the physical connection permanently. This remains essential to prevent pool exhaustion. The example above uses standalone JDBC; in Spring, you can let the transaction manager control transactions and use `JdbcTemplate` or an appropriate JDBC mechanism rather than manually committing/closing a framework-managed connection.

### 4.3. Clearest difference between the two examples

The business requirement is the same: rename a customer by ID.

- **JPA:** retrieve `Customer` -> modify Java property -> persistence context tracks -> provider generates/executes `UPDATE`.
- **JDBC:** acquire connection -> prepare `UPDATE` -> bind name and ID -> call `executeUpdate()` -> commit.

JPA reduces object mapping and state synchronization boilerplate. JDBC gives direct control over SQL and how it runs. At the execution layer, both must respect database transaction boundaries.

## 5. Flush, commit, and connection are not one concept

The three actions below often appear close together yet mean different things:

| Action | Meaning | Does it immediately commit data durably? |
|---|---|---|
| `em.flush()` | Synchronizes pending changes in the persistence context into SQL statements sent to the DB | **No.** The transaction can still roll back |
| `tx.commit()` / transaction manager commit | Requests successful completion of the transaction, usually triggering needed flushes | **Yes**, if commit succeeds per DB transaction semantics |
| `connection.close()` | Releases JDBC resources/returns connection to pool | **Does not replace commit.** Never rely on close to commit |

Example:

~~~java
tx.begin();

Customer customer = em.find(Customer.class, 42L);
customer.setName("Lan");

em.flush();    // SQL UPDATE may have run inside the transaction
tx.rollback(); // UPDATE is discarded by rollback
~~~

After `flush()`, changes may have reached the database within the current transaction, yet the transaction is still unconfirmed. Visibility to other transactions depends on the isolation level and DBMS.

Conversely, `persist()` or setters **do not guarantee** SQL only runs at commit. The provider may execute SQL earlier to fetch DB-generated IDs (such as some `IDENTITY` usages), when a query requires data synchronization, or when `flush()` is called. Do not build logic around a fixed SQL emission point that JPA does not guarantee.

### Flush mode

In JPA, `FlushModeType.AUTO` allows the provider to synchronize when needed so query results stay consistent with context changes; `COMMIT` shifts synchronization focus to commit time, with certain limitations/differences in visibility of changes to queries executed prior to commit. Regardless of mode, **flush is still not equivalent to commit**.

## 6. Entity, persistence context, and connection lifecycles can differ

There are at least four lifecycles to distinguish:

~~~text
Java Entity:
    instantiated with new -> managed -> detached / removed

Persistence context:
    created -> manages multiple entities -> cleared / closed

Transaction:
    begin -> execute / flush -> commit or rollback

JDBC Connection:
    acquired from pool -> executes SQL -> close handle / returned to pool
~~~

These lifecycles may overlap partially, but do not assume they always start and end at the same time.

**Example 1: multiple entities share one context.** One `EntityManager` can manage dozens of `Customer` instances within a single transaction; that does not mean one connection is needed per entity.

**Example 2: context exists before SQL is needed.** In some configurations, a JPA provider can create an `EntityManager` but acquire a JDBC connection only when querying or flushing is actually needed. Exactly when connections are borrowed/returned depends on the provider, connection handling mode, transaction, and pool.

**Example 3: closing a context does not close the pool.** `em.close()` ends the lifecycle of the `EntityManager` and its context. `EntityManagerFactory` and the pool have longer lifetimes, typically closed on application shutdown. Do not assume `em.close()` directly triggers a specific socket-close operation.

**Example 4: context spanning multiple points in time.** JPA supports transaction-scoped and extended persistence contexts. In some scopes, context lifetime may not match a single transaction one-for-one; configuration and container rules determine concrete behavior.

### Concurrency rules

`EntityManagerFactory` is designed to be shared across threads and typically lives for the lifetime of the application. **`EntityManager` is not thread-safe**; do not share an application-managed instance across multiple requests/threads. Likewise, do not share an active JDBC `Connection` across independent processing threads without an explicitly designed coordination mechanism.

## 7. Who controls transactions?

Entity management does not automatically solve all transaction responsibilities. When JPA uses JDBC, actual transactions still must be coordinated at the transaction manager and database layers.

| Environment | Who typically opens/closes transactions? | What does application code typically do? |
|---|---|---|
| Plain JPA `RESOURCE_LOCAL` | `EntityTransaction` | `begin()`, `commit()`, `rollback()` |
| JPA with JTA/container | JTA/container | Declares/coordinates transactions per container model |
| Spring + JPA | Spring transaction manager | Typically uses `@Transactional` |
| Plain JDBC without framework | Code using `Connection` | `setAutoCommit(false)`, `commit()`, `rollback()` |
| Spring JDBC | Spring transaction manager | Uses `@Transactional`, `JdbcTemplate`/`DataSourceUtils` as appropriate |

One transaction can span multiple entity changes and multiple SQL statements. Each `EntityManager` or each `UPDATE` statement **is not automatically a separate transaction**.

### Spring Boot + JPA example

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void renameCustomer(Long id, String newName) {
        Customer customer = entityManager.find(Customer.class, id);
        if (customer == null) {
            throw new IllegalArgumentException("Customer not found: " + id);
        }

        customer.setName(newName);
    }
}
~~~

In the typical case, Spring opens/joins a transaction around the method call via a proxy, provides an `EntityManager` aligned with the transaction, and commits/rolls back according to configuration. Thus, business code does not need to call `entityManager.close()` or `getTransaction().commit()` itself.

Note: `@Transactional` takes effect via AOP/proxy mechanisms and transaction configuration; for instance, an internal call to another method on the same instance (*self-invocation*) typically bypasses the proxy. Also, Spring's rollback rules can depend on exception types and configuration.

## 8. Combining JPA and JDBC in the same application

Combining both APIs is valid: using JPA for domain entities and JDBC for specialized queries/batch SQL. However, you must understand that the two systems manage state differently.

### 8.1. Transaction synchronization

If one business operation uses both `EntityManager` and `JdbcTemplate`, and you want them to participate in **the same transaction**, you must properly configure the `DataSource`, transaction manager, and connection acquisition. In a suitable Spring setup, `JpaTransactionManager` can coordinate JDBC accesses against the same `DataSource`, and `JdbcTemplate` uses the Spring-managed connection.

Manually calling `dataSource.getConnection()` and `commit()` while Spring is managing a transaction can create an independent transaction or break synchronization assumptions, depending on configuration. Never assume that pointing to the same database URL guarantees sharing the same transaction.

### 8.2. The persistence context may not know about JDBC changes

Example within the same transaction:

1. JPA has already `find`-loaded a `Customer`; the `customer` instance is managed.
2. Direct JDBC SQL runs `UPDATE customer SET name = ... WHERE id = ...`.
3. The `customer` object in the persistence context **does not automatically update its properties** simply because JDBC changed the DB record.

When you need to re-read DB state, consider `em.refresh(customer)`, `em.clear()` followed by re-querying, or redesigning update ordering. You must also account for a late JPA flush overwriting values just changed by JDBC if both paths write the same column.

Conversely, if JDBC needs to see data JPA just modified that still resides in the persistence context, you may need `em.flush()` before running JDBC SQL, provided both truly participate in the same transaction and same database per configuration.

### 8.3. Bulk JPQL also requires attention

Not only direct JDBC: JPQL bulk `UPDATE`/`DELETE` statements can operate directly against the database and **bypass synchronizing individual managed entities in the context**. After a bulk operation, proactively manage context state to avoid reading stale data.

## 9. Common misconceptions

| Claim | What to understand |
|---|---|
| "Each entity holds a JDBC connection." | False. An entity is an object managed by a context; it does not own a connection. |
| "EntityManager is the Connection." | False. `EntityManager` is a persistence API; `Connection` is a JDBC resource. |
| "Calling a setter on any `@Entity` saves to DB." | False. Dirty checking applies to **managed** entities under proper conditions; detached entities do not auto-sync. |
| "`persist()` always INSERTs immediately." | Not guaranteed; SQL execution timing depends on provider, flush, and ID generation. |
| "`flush()` means committed." | False. Flush sends SQL, but the transaction can still roll back. |
| "`em.clear()` returns the connection to the pool." | Not the semantics of `clear()`; it detaches entities in the context. |
| "Closing `Connection` destroys Java objects." | No. Objects remain on the heap; JDBC does not track entity lifecycles. |
| "JDBC cannot have transactions." | False. JDBC has `setAutoCommit`, `commit`, `rollback`, or participates in a transaction manager. |
| "Once using JPA, you don't need to know JDBC." | Unwise. Debugging connection pools, timeouts, isolation, locks, and SQL still requires understanding the JDBC/DB layer. |
| "JPA always runs fewer SQL statements than JDBC." | Not necessarily. Lazy loading, N+1 queries, and flushes can generate many SQL statements; measure and optimize based on actual queries. |

## 10. Choosing an approach and troubleshooting at the right layer

**Prefer JPA** when the domain model has many entities and relationships and needs change tracking, mapping, first-level caching, cascades, or optimistic locking. It is the natural choice for most CRUD and domain model workflows, provided transaction boundaries and actual query counts are understood.

**Prefer direct JDBC or `JdbcTemplate`** when you need direct control over complex SQL, specialized batch operations, result shapes poorly suited to entity mapping, or tight control over driver/database behavior. There is no rule that an application may use only one approach.

When troubleshooting, ask questions at the right layer:

- **Object modified but DB unchanged?** Check whether the entity is still managed, whether the transaction committed, whether the provider flushed, and whether a rollback occurred.
- **Reading stale values after SQL already updated?** Check the first-level cache/persistence context, bulk/JDBC operations, and whether refresh/clear is needed.
- **Pool exhausted or requests hanging waiting on DB?** Check the pool, long-running transactions, unclosed connections/statements, timeouts, and DB locks.
- **Unexpectedly many SQL statements running?** Check fetching, lazy loading, N+1, queries called in loops, and flush points.
- **JPA and JDBC don't see each other's changes?** Check whether they share the same transaction and framework-managed connection; then examine flush and cached context data.

## 11. Consolidation scenario

Suppose a method opens a transaction and calls:

~~~java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);

a.setName("New name");
em.flush();
~~~

**Question 1: Is `a == b` true?** Within the same persistence context, for the same entity type and primary key, **yes**: JPA preserves managed entity identity.

**Question 2: Has `em.flush()` saved permanently yet?** **No.** SQL may have run inside the transaction, but only a successful transaction commit finalizes it; a rollback can still discard the change.

**Question 3: Can we conclude two JDBC connections were opened because `find()` was called twice?** **No.** Connection count and acquisition timing are resource management responsibilities at the provider/JDBC layer, not inferred from the number of entity lookups.

**Remember:** JPA manages *entity identity, lifecycle, and changes* within the persistence context; JDBC manages *the SQL execution channel and connection resources* to the database. Transactions are the boundary deciding which changes commit or roll back, linking the two layers when data is actually persisted.
