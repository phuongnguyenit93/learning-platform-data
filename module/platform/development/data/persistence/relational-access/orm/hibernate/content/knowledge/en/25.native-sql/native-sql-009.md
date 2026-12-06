# Never Close or Manage Commits on a Connection Owned by Hibernate

When using raw SQL (native SQL) or direct JDBC alongside Hibernate, one seemingly minor detail can break an entire transaction: **who owns the JDBC connection being used?**

Suppose an application has a Hibernate `Session` and obtains a `java.sql.Connection` through `Session.doWork(...)`. A developer familiar with plain JDBC might write:

```java
try (Connection connection = dataSource.getConnection()) {
    // Execute SQL.
    connection.commit();
}
```

That pattern can be valid **if your code itself acquired and owns an independent Connection under an appropriately managed manual JDBC model**. However, when the `Connection` is **provided by Hibernate or a transaction manager for use inside an existing Session/transaction**, calling `connection.close()`, `connection.commit()`, `connection.rollback()`, or changing `autoCommit` violates ownership boundaries.

Core principle of this lesson:

> **Code receives a `Connection` from Hibernate to use, not to own its lifecycle.** Let Hibernate and the transaction manager decide when to open, reuse, commit, roll back, and release the connection. Inside a JDBC callback, close only the `Statement` and `ResultSet` objects created by your code.

This is especially critical when applications use Spring `@Transactional`, JTA, connection pools, multi-tenancy, Hibernate flushing, dirty checking, and Persistence Context caching.

---

## 1. Distinguishing Three Concepts: Usage, Ownership, and Transaction

A JDBC `Connection` is both a transport channel to the database and a carrier of JDBC-level session state—such as transaction status, auto-commit, isolation level, or current schema.

However, **holding a Java reference to a `Connection` does not mean having authority to close or commit it**.

There are three distinct roles:

1. **User:** code authorized to call `prepareStatement`, `executeQuery`, and `executeUpdate` within the granted scope.
2. **Lifecycle owner:** the component responsible for borrowing/returning the connection from the pool, closing/releasing it, and restoring required state.
3. **Transaction manager:** the component deciding commit or rollback for the unit of work.

In a Hibernate application:

- `Session`/`EntityManager` coordinates database access and the Persistence Context.
- Hibernate/JDBC connection providers coordinate connection acquisition/release.
- Spring's transaction manager, JPA `EntityTransaction`, Hibernate `Transaction`, or a JTA transaction coordinator manages the transaction depending on architecture.
- Connection pools like HikariCP may supply proxy `Connection`s and reclaim them upon release.
- Code inside `Session.doWork` uses a `Connection` **borrowed from Hibernate**, never replacing the transaction coordinator.

### Responsibility Assignment Table

| Operation | Who Should Perform It When Hibernate Owns the Connection? |
| --- | --- |
| `connection.prepareStatement(sql)` | JDBC code in the callback |
| `statement.executeQuery()` | JDBC code in the callback |
| `statement.executeUpdate()` | JDBC code in the callback |
| `resultSet.next()` | JDBC code in the callback |
| `resultSet.close()` | Code that created/received the `ResultSet` |
| `preparedStatement.close()` | Code that created the `PreparedStatement` |
| `connection.close()` | Hibernate/connection provider/transaction infrastructure |
| `connection.commit()` | Appropriate transaction manager, **not the callback** |
| `connection.rollback()` | Appropriate transaction manager, **not the callback** |
| `connection.setAutoCommit(...)` | Transaction infrastructure, do not change arbitrarily in callback |
| `Session.close()` | Component owning the `Session`; not an arbitrary JDBC helper |
| `EntityManager.close()` | Component owning the `EntityManager`; never close container-managed contexts manually |

Do not turn this table into a blanket rule that “no `Connection` anywhere may ever be closed.” In **plain JDBC**, when your code directly calls `dataSource.getConnection()` and owns the connection, it must release it properly. The issue here is **a `Connection` currently owned by Hibernate/the transaction manager**.

## 2. Why Can Closing the Connection Manually Cause Severe Failures?

Suppose a Spring service runs a transaction:

```java
@Transactional
public void placeOrder(PlaceOrderRequest request) {
    SalesOrder order = createAndPersistOrder(request);

    session.doWork(connection -> {
        insertAuditRow(connection, order.getId());
    });

    reserveInventory(order);
}
```

Intent: create the order, write the audit record, and reserve inventory—**all in one transaction**.

If `insertAuditRow` calls:

```java
connection.close();
```

what can happen?

- Hibernate tries to reuse a connection that was already closed/released.
- Subsequent statements fail because the connection is no longer valid.
- The connection pool receives the connection back early and hands it to another thread/transaction.
- The transaction manager loses the ability to coordinate rollback/commit properly.
- Exceptions surface late at `flush` or commit time rather than at the `close()` site.
- Hibernate `Session` state and connection state fall out of sync.

Actual symptoms depend on the pool's proxy, connection handling mode, and transaction integration. Some wrappers intercept `close`, some return the connection to the pool immediately, and some throw right away. **Never rely on one test environment “showing no error” as proof that `close()` is valid.**

### SQL Logs Can Mislead You

You may still see:

```sql
INSERT INTO orders ...;
INSERT INTO audit_events ...;
```

in logs before a connection failure is detected. That **does not prove the transaction committed successfully**. Verify transaction status and database rows after commit.

## 3. Why Is Calling `commit()` Manually Even More Dangerous?

Consider a unit of work:

```text
BEGIN transaction
  Hibernate persist Order
  JDBC insert Audit
  Hibernate update Inventory
COMMIT once at the transaction boundary
```

If the JDBC callback calls `connection.commit()` right after inserting the Audit row, it can terminate the physical transaction **before the remaining business steps finish**.

Wrong example:

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "insert into audit_events(order_id, event_type) " +
                "values (?, ?)"
            )) {

        ps.setLong(1, orderId);
        ps.setString(2, "CREATED");
        ps.executeUpdate();
    }

    connection.commit(); // WRONG: does not own the transaction!
});
```

Possible consequences:

- Audit commits prematurely while the inventory update fails afterward.
- The transaction manager still thinks it owns an active transaction.
- Hibernate flushes later data in a separate transaction or invalid context.
- An outer rollback cannot undo what was already committed earlier.
- Under JTA, the driver or container may forbid direct `commit` on managed connections.

**Atomicity is broken:** the operation no longer guarantees “either everything succeeds or nothing is saved.”

### Never Call `rollback()` Yourself

`connection.rollback()` inside the callback also violates ownership. It can wipe out prior Hibernate or service changes unknown to the callback, putting the transaction manager out of sync with actual state.

If a JDBC operation fails:

1. Let the exception escape the callback.
2. Let the transaction manager/Hibernate handle the failure and roll back the entire unit of work per policy.
3. Never roll back a Hibernate-managed connection manually and attempt to keep running the business transaction as if nothing happened.

## 4. Diagram of the Proper Lifecycle

```mermaid
sequenceDiagram
    participant Service
    participant Tx as Transaction manager
    participant Hibernate as Hibernate Session
    participant DB as JDBC Connection / Database
    Service->>Tx: Begin transaction
    Tx->>Hibernate: Bind/coordinate Session
    Service->>Hibernate: persist/update entity
    Service->>Hibernate: doWork(callback)
    Hibernate->>DB: Provide managed Connection
    Service->>DB: PreparedStatement / execute SQL
    DB-->>Service: Result / update count
    Service->>DB: Close ResultSet / Statement
    Service-->>Hibernate: Callback returns (no close/commit)
    Service->>Hibernate: Additional ORM operations
    Tx->>Hibernate: Flush as required
    Tx->>DB: Commit or rollback
    Tx->>Hibernate: Release resources per lifecycle
```

Exact details of when the connection is acquired and released depend on the transaction platform and Hibernate connection handling mode. The core principle stays unchanged: the callback uses the Hibernate-supplied JDBC connection, while the transaction infrastructure decides how the transaction ends.

## 5. Recommended API: `Session.doWork(...)`

Hibernate provides:

```java
void Session.doWork(Work work)
```

`Work` takes a callback receiving a JDBC `Connection`:

```java
@FunctionalInterface
public interface Work {
    void execute(Connection connection) throws SQLException;
}
```

This illustrates the Hibernate API concept; actual packages include `org.hibernate.jdbc.Work`, `org.hibernate.Session`, and `java.sql.Connection`.

### Correct Example

```java
import java.sql.PreparedStatement;
import org.hibernate.Session;

public void writeAudit(Session session, long orderId) {
    session.doWork(connection -> {
        String sql = """
            insert into audit_events(order_id, event_type)
            values (?, ?)
            """;

        try (PreparedStatement ps =
                connection.prepareStatement(sql)) {

            ps.setLong(1, orderId);
            ps.setString(2, "ORDER_CREATED");
            ps.executeUpdate();
        }

        // NO connection.commit().
        // NO connection.rollback().
        // NO connection.close().
    });
}
```

The code above:

- Receives a `Connection` supplied by Hibernate inside the callback.
- Creates its own `PreparedStatement`.
- Closes the `PreparedStatement` via try-with-resources.
- Does not dictate transaction boundaries.
- Does not retain the `Connection` for later use.

**This is the foundational way to run direct JDBC while respecting Hibernate's `Connection` ownership.**

### `doWork` Does Not Guarantee an Open Transaction

`Session.doWork` is a JDBC entry point through Hibernate, not an automatic `beginTransaction`. Invoke it inside an appropriate transaction when atomicity is needed, especially for DML.

Standard pattern:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        session.persist(order);
        writeAudit(session, order.getId());

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This is an example where the **application owns the Session and transaction using the Hibernate native API**. Because the code opened the Session/transaction, it also owns calling `tx.commit()/rollback()` and `session.close()` at the **outer boundary**—completely different from calling `connection.commit()/close()` inside `doWork`.

**Note on IDs:** if the entity uses an identifier generated on flush/insert, `order.getId()` may require Hibernate to have executed the insert before using it as a foreign key. Generator design and flush ordering must align; simple examples assume the ID already exists when `writeAudit` is called.

## 6. Reading Data with `Session.doReturningWork(...)`

When a callback must return a result, Hibernate provides `doReturningWork`.

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import org.hibernate.Session;

public long countAuditEvents(Session session, long orderId) {
    return session.doReturningWork(connection -> {
        String sql = """
            select count(*)
            from audit_events
            where order_id = ?
            """;

        try (PreparedStatement ps =
                connection.prepareStatement(sql)) {

            ps.setLong(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    });
}
```

`doReturningWork` accepts a `ReturningWork<T>` callback and returns `T`. The return value should already be materialized inside the callback, such as a `Long`, DTO, or DTO collection.

**Never return a `ResultSet` or `Connection` to be processed outside the callback.** Once the callback exits, the scope of the Hibernate-supplied `Connection` ends, and Statements/ResultSets must be closed.

### Unsafe Example

```java
ResultSet resultSet =
    session.doReturningWork(connection -> {
        PreparedStatement ps =
            connection.prepareStatement(
                "select * from audit_events"
            );

        return ps.executeQuery(); // WRONG: ResultSet escapes outside.
    });
```

This leaks the `Statement`/`ResultSet` and couples result reading to a connection the application does not own. Consume the entire result set inside the callback and return materialized DTOs.

## 7. Try-with-Resources: Close Only What You Are Permitted to Close

Many developers learn plain JDBC with:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps =
         connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    // ...
}
```

That pattern is **valid when your code owns the `Connection` returned by the `DataSource`** and no transaction infrastructure manages it separately under a different contract.

Inside Hibernate `doWork`, however, the following is wrong:

```java
session.doWork(connection -> {
    try (connection) { // WRONG: closes Hibernate's Connection.
        // ...
    }
});
```

Or:

```java
session.doWork(connection -> {
    try (Connection c = connection) {
        // WRONG even when aliased to variable c.
    }
});
```

### Correct Pattern

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "update inventory set quantity = quantity - ? " +
                "where product_id = ? and quantity >= ?"
            )) {

        ps.setInt(1, requestedQuantity);
        ps.setLong(2, productId);
        ps.setInt(3, requestedQuantity);

        int affected = ps.executeUpdate();

        if (affected != 1) {
            throw new IllegalStateException(
                "Insufficient stock or product does not exist"
            );
        }
    }
});
```

Here:

- `Connection`: owned by Hibernate; callback **does not close** it.
- `PreparedStatement`: created by callback; callback **closes** it.
- `ResultSet` (if any): created by callback; callback **closes** it.
- Transaction: caller/transaction manager decides commit or rollback.

### Does Closing a `Statement` Auto-Close Its `ResultSet`?

Per JDBC, closing a `Statement` normally closes any `ResultSet` created by that `Statement`. Nevertheless, using separate try-with-resources for `ResultSet` clarifies ownership, minimizes cursor hold times, and avoids relying on indirect closing.

## 8. Table Distinguishing Three Connection Management Models

| Scenario | Who Acquires the Connection? | Who Closes/Releases It? | Who Commits/Rolls Back? |
| --- | --- | --- | --- |
| Self-managed plain JDBC | Code calls `DataSource.getConnection` | Owning code, per DataSource contract | Code or transaction manager per architecture |
| Hibernate `Session.doWork` | Hibernate supplies it to callback | Hibernate/connection provider | Hibernate/Spring/JTA transaction coordinator |
| Spring transaction-bound JDBC via proper helper | Spring transaction infrastructure | Spring/helper per contract (never manually close bound connection) | Spring transaction manager |
| JTA-managed datasource | Container/JTA | Container/provider | JTA transaction manager |
| Native SQL via `EntityManager.createNativeQuery` | Hibernate/JPA internally | Hibernate/JPA | JPA/Hibernate/Spring/JTA boundary |

Each layer may sit atop a connection pool. The pool does not replace the transaction manager.

**Verify the contract at the point where the `Connection` is obtained; never infer ownership from the Java type `Connection`.**

## 9. Spring `@Transactional`: Who Manages Commit?

In Spring, the standard pattern delegates transaction orchestration to the service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void recordOrderAndAudit(SalesOrder order) {
        em.persist(order);
        em.flush(); // When ensuring INSERT/ID already exists.

        Session session = em.unwrap(Session.class);

        session.doWork(connection -> {
            try (PreparedStatement ps =
                    connection.prepareStatement(
                        "insert into audit_events(order_id, event_type) " +
                        "values (?, ?)"
                    )) {

                ps.setLong(1, order.getId());
                ps.setString(2, "CREATED");
                ps.executeUpdate();
            }
        });

        // Spring decides commit when the method finishes normally.
    }
}
```

The Spring transaction manager:

- Begins or joins a transaction per configuration.
- Coordinates the corresponding Hibernate `EntityManager`/`Session`.
- Commits when the transaction boundary completes normally.
- Rolls back per policy on exceptions.
- Releases appropriate resources afterward.

The JDBC callback does not make any of those decisions.

### Do Not Call `Session.getTransaction().commit()` Inside `@Transactional`

Even after unwrapping `Session` from `EntityManager`, **Spring already owns the transaction boundary**. Never call `session.getTransaction().commit()` inside a helper merely because you have a `Session`.

Two transaction coordination layers can collide, or native `commit` may be forbidden when JTA/container management is active.

### Avoid Closing a Spring-Injected `EntityManager`

`@PersistenceContext` typically injects a container/Spring-managed `EntityManager` proxy. Never call `em.close()` in ordinary business services; the container manages its lifecycle.

## 10. Why Never Call `setAutoCommit`?

`Connection.setAutoCommit(boolean)` changes how the database commits statements.

In JDBC:

- `autoCommit=true`: each statement can commit automatically per JDBC semantics.
- `autoCommit=false`: multiple statements stay in one transaction until commit/rollback.

Once Hibernate/the transaction manager has established a transaction, code inside a callback must never call:

```java
connection.setAutoCommit(true);  // WRONG.
connection.setAutoCommit(false); // Also should not be changed arbitrarily.
```

Reasons:

1. It can break the transaction boundary established by the manager.
2. Switching from `autoCommit=false` to `true` can commit an active transaction under the JDBC contract.
3. Connection state may not be restored properly before pool reuse.
4. Some managed datasources/JTA prohibit changing auto-commit.
5. Hibernate maintains its own assumptions and settings regarding auto-commit and connection providers.

Do not think only `commit()` is dangerous. **Flipping auto-commit can also cause unintended commits.**

### What Is `hibernate.connection.provider_disables_autocommit`?

Some Hibernate configurations allow optimizing connection acquisition when the provider/pool disables auto-commit upfront, via `hibernate.connection.provider_disables_autocommit` in supported versions.

That is a **configuration contract between Hibernate and the connection provider**, not an invitation for callbacks to call `setAutoCommit`. Misconfiguring it can run statements outside expected transactions; verify it at the infrastructure level and in integration tests.

## 11. Do Not Arbitrarily Alter Isolation, Schema, or Session State

Beyond `commit` and `close`, a `Connection` holds other session state:

```java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);

connection.setReadOnly(true);
connection.setSchema("tenant_a");
connection.setCatalog("catalog_a");
```

These calls can mutate state on a connection reused by Hibernate and the pool.

### Transaction Isolation

If you need `READ_COMMITTED`, `REPEATABLE_READ`, or another isolation level, configure it on the transaction manager or use-case boundary:

```java
@Transactional(
    isolation = Isolation.REPEATABLE_READ
)
public ReportResult loadReport() {
    // ...
}
```

Support depends on the database and transaction manager. Never raise or lower isolation inside a JDBC callback unless the infrastructure supports it and restores state explicitly.

### Connection Read-Only Flag

`connection.setReadOnly(true)` can act as a hint to the JDBC driver/database, not a security guarantee. For read-only transactions, use proper transaction configuration:

```java
@Transactional(readOnly = true)
public List<OrderSummary> listOrders() {
    // ...
}
```

To strictly prohibit writes, enforce database permissions/authorization rather than relying solely on a read-only hint.

### Schema/Catalog in Multi-Tenancy

Hibernate can use `ConnectionProvider`/`MultiTenantConnectionProvider` to select a tenant schema/database and reset state upon release.

Calling `connection.setSchema(...)` manually inside `doWork` can cause subsequent Hibernate queries to hit the wrong tenant or leak state into a pooled connection. For multi-tenancy, use the designed tenant-routing mechanism and test isolation; never switch schemas ad-hoc in a DAO.

## 12. Never Retain the `Connection` Past the Callback

A lifecycle bug:

```java
private Connection savedConnection;

public void prepare(Session session) {
    session.doWork(connection -> {
        savedConnection = connection; // WRONG.
    });
}

public void later() throws SQLException {
    savedConnection.prepareStatement("select 1");
}
```

At `later()`:

- Hibernate may already have released or swapped the connection.
- The transaction may have committed or rolled back.
- The connection pool may have handed the connection to someone else.
- `savedConnection` may be closed or bound to another transaction.
- The current thread may differ from the thread owning the Session.

**The `Connection` is supplied to the callback for use within that callback, not as an independent handle.**

### Never Hand the `Connection` to Asynchronous Tasks

```java
session.doWork(connection -> {
    executor.submit(() -> {
        // WRONG: uses connection after callback completes.
        runSql(connection);
    });
});
```

Hibernate `Session`s are normally not thread-safe, and a JDBC `Connection` should not be used concurrently without strict coordination. For async jobs, open a separate unit of work/transaction inside the worker and acquire a `Connection` from that worker's infrastructure.

## 13. Never Return `Connection` from `doReturningWork`

The following compiles, yet violates ownership:

```java
Connection connection =
    session.doReturningWork(c -> c); // WRONG.
```

The returned reference is not a resource the caller may close or hold long-term. Instead, return data materialized into independent Java types:

```java
record AuditEventRow(long id, String type) {}

List<AuditEventRow> events =
    session.doReturningWork(connection -> {
        List<AuditEventRow> result =
            new ArrayList<>();

        try (PreparedStatement ps =
                connection.prepareStatement(
                    "select id, event_type from audit_events " +
                    "where order_id = ?"
                )) {

            ps.setLong(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(
                        new AuditEventRow(
                            rs.getLong("id"),
                            rs.getString("event_type")
                        )
                    );
                }
            }
        }

        return result;
    });
```

`List<AuditEventRow>` has no dependency on the JDBC cursor once the callback finishes.

## 14. JDBC Exceptions: Let Errors Propagate to the Transaction Boundary

`Work`/`ReturningWork` callbacks can throw `SQLException`.

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(sql)) {

        ps.executeUpdate();
    }
});
```

If `SQLException` occurs:

- Hibernate can translate the exception into `JDBCException` or an appropriate runtime exception per version.
- Spring transaction boundaries normally roll back on unchecked exceptions by default policy.
- JTA/container transaction coordinators react according to their rules.

Crucially, **never silently swallow the error and let the service commit**.

### Wrong Example: Ignoring Errors

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(sql)) {

        ps.executeUpdate();
    } catch (SQLException ex) {
        log.warn("Ignore JDBC error", ex);
        // WRONG if business rules require this SQL to succeed.
    }
});
```

If the callback does not rethrow, the transaction manager may proceed to commit other updates, leaving inconsistent data.

### Proper Policy-Based Handling

- If the SQL step is mandatory: let the exception propagate/mark the transaction rollback-only.
- If the step is genuinely optional: design an explicit failure policy accounting for database transaction state and run it independently; never assume you can proceed after an arbitrary `SQLException`.
- If retries are needed: normally roll back the current unit of work and retry in a fresh transaction with appropriate backoff and idempotency.

Some DBMSs (e.g., PostgreSQL after an errored statement in a transaction) put the transaction into an aborted state requiring rollback. Therefore, never catch `SQLException` assuming you can keep writing in the same transaction.

## 15. Native SQL via Hibernate Instead of `doWork`

Many raw SQL needs do not require touching the JDBC `Connection` directly.

Jakarta Persistence supports:

```java
int affected = em.createNativeQuery(
    "update inventory " +
    "set quantity = quantity - :amount " +
    "where product_id = :id and quantity >= :amount"
)
.setParameter("amount", requestedQuantity)
.setParameter("id", productId)
.executeUpdate();
```

Benefits:

- Hibernate manages the `Connection`/JDBC statement.
- Uses the transaction already attached to `EntityManager`.
- Binds parameters through the query API.
- Less risk of accidentally calling `connection.close`/`commit`.

`Session.createNativeQuery(...)` also fits when Hibernate APIs are desired.

### When Is `doWork` Genuinely Needed?

Some tasks require direct JDBC capabilities:

- Driver-specific APIs.
- JDBC batching with `PreparedStatement.addBatch()`.
- `CallableStatement` with specialized out-parameter protocols.
- Streaming or specialized binary/LOB JDBC handling.
- JDBC libraries that accept only `Connection` while honoring non-owning contracts.
- Reading driver metadata/capabilities lacking an HQL API.

For a simple SELECT/UPDATE/DELETE, start with the native query API first.

## 16. Native SQL Must Still Respect the Persistence Context

Using `doWork` or native DML can modify database data **outside entity dirty checking**.

Suppose:

```java
SalesOrder order = em.find(
    SalesOrder.class,
    orderId
);

// JDBC updates status directly.
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "update sales_orders set status = ? where id = ?"
            )) {

        ps.setString(1, "CANCELLED");
        ps.setLong(2, orderId);
        ps.executeUpdate();
    }
});

// order.getStatus() may still be the previously loaded value.
```

Hibernate's Persistence Context holds managed entities in an identity map. JDBC code updating a row directly does not automatically update `status` on the loaded Java object.

### `flush` Before JDBC When Ordering Matters

If Hibernate has pending INSERT/UPDATE statements not yet sent to the DB and the JDBC call depends on them, flush at the **Session/EntityManager layer**, never commit manually:

```java
em.flush();

session.doWork(connection -> {
    // JDBC processes rows Hibernate just flushed.
});
```

**Flush differs from commit:**

- `flush` syncs pending changes to the DB inside the transaction.
- `commit` ends the transaction via the coordinator and persists changes on success.

Flushing before JDBC may be necessary because `doWork` does not always auto-flush pending ORM changes the way HQL queries do.

### `refresh` After JDBC

If JDBC updates a row belonging to a managed entity:

```java
session.doWork(connection -> {
    // UPDATE sales_orders ...
});

em.refresh(order);
```

`refresh` reloads entity state from the database per provider semantics. Call it in a valid context, especially after handling pending changes so you do not overwrite unflushed edits.

### `clear` May Also Be Needed, With Caveats

```java
em.flush();
session.doWork(connection -> {
    // Bulk UPDATE/DELETE ...
});
em.clear();
```

`clear` detaches **all** managed entities in the Persistence Context, not just rows touched by JDBC. If the caller holds references expecting dirty checking afterward, they are no longer managed. Design clear unit-of-work boundaries rather than calling `clear` indiscriminately.

## 17. JDBC DML Does Not Automatically Run Entity Lifecycle Callbacks

When updating/deleting via direct SQL:

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "delete from order_lines where order_id = ?"
            )) {

        ps.setLong(1, orderId);
        ps.executeUpdate();
    }
});
```

Hibernate does not run the per-entity removal lifecycle on each `OrderLine` the way `EntityManager.remove` does.

Mechanisms that can be bypassed include:

- `@PreRemove` and `@PostRemove` on individual entities.
- Entity-level JPA cascade `REMOVE`/`orphanRemoval`.
- Hibernate entity event listeners.
- Audit/Envers integrations driven by ORM events.
- Automatic `@Version` checks if the SQL omits version predicates.
- Hibernate filters/tenant predicates if not written into the SQL.

Database triggers and FK cascades still run because they live inside the database, which is a different mechanism.

**Therefore, choose direct SQL for specific reasons, not merely because it looks quick to write.** Evaluate all business rules, constraints, caches, and audit requirements.

## 18. A JDBC Update Count Does Not Guarantee Transaction Commit

`PreparedStatement.executeUpdate()` returns the statement's update count per JDBC driver.

```java
int updated = session.doReturningWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "update inventory " +
                "set quantity = quantity - ? " +
                "where product_id = ? and quantity >= ?"
            )) {

        ps.setInt(1, amount);
        ps.setLong(2, productId);
        ps.setInt(3, amount);

        return ps.executeUpdate();
    }
});
```

If `updated == 1`, the statement affected one row per JDBC semantics. That **does not prove** the outer transaction committed. A later exception can still trigger a rollback undoing the change.

### Manual Optimistic Concurrency

If direct JDBC updates a versioned entity:

```sql
UPDATE sales_orders
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
```

An update count of 0 means either the row does not exist or the version no longer matched. Hand-written version predicates also require synchronizing Hibernate's managed state/cache. Unless specialized JDBC is required, letting Hibernate handle `@Version` via the entity lifecycle is usually safer.

## 19. JDBC Batching Without Taking Ownership

`Session.doWork` can execute JDBC batches:

```java
session.doWork(connection -> {
    String sql = """
        insert into order_audit(order_id, action)
        values (?, ?)
        """;

    try (PreparedStatement ps =
            connection.prepareStatement(sql)) {

        for (AuditItem item : auditItems) {
            ps.setLong(1, item.orderId());
            ps.setString(2, item.action());
            ps.addBatch();
        }

        int[] counts = ps.executeBatch();
        // Inspect counts if business logic needs them.
    }

    // DO NOT commit the batch with connection.commit().
});
```

The entire batch remains part of the transaction coordinated by the caller/transaction manager.

### Batching Does Not Change Transaction Boundaries

`executeBatch` sends multiple executions to the database via JDBC; it does not auto-commit. If the outer transaction rolls back, all batch changes in that transaction follow database rollback semantics.

### Batch Counts Are Not Always Exact Row Counts

Under JDBC, `executeBatch` can return:

- Affected row counts per execution.
- `Statement.SUCCESS_NO_INFO`.
- `Statement.EXECUTE_FAILED` under drivers that continue on error.

Do not assume `counts.length` equals total committed rows.

## 20. Never Call `rollback` to “Reset a Batch” Inside a Callback

When a batch fails, this pattern is dangerous:

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(sql)) {

        ps.executeBatch();
    } catch (SQLException ex) {
        connection.rollback(); // WRONG: rolls back the whole Hibernate transaction!
        // ...
    }
});
```

Rolling back directly can undo earlier ORM INSERTs/UPDATEs while leaving the `Session` holding out-of-sync in-memory/pending state.

Proper approach:

- If the batch is mandatory, propagate the exception.
- Let the caller/transaction manager roll back the entire transaction.
- To process chunks independently, define separate transaction boundaries outside the callback—e.g., one transaction per chunk.
- If savepoints are needed, use transaction manager APIs and check support rather than manipulating the raw connection ad-hoc.

### Are Savepoints Allowed?

JDBC offers `Connection.setSavepoint` and `rollback(savepoint)`, yet in Hibernate/JTA/Spring this can conflict with the transaction coordinator or be unsupported.

With Spring, code can use `TransactionStatus`/`SavepointManager` or nested transactions depending on manager support; some transaction managers support savepoints and others do not. Never sneak savepoints into a JDBC helper behind the outer unit of work's back.

## 21. JTA / Container-Managed Transactions

In JTA environments, the connection can be enlisted into a container-managed global transaction.

Conceptual example:

```java
@Transactional
public void submitBusinessOperation() {
    // Both ORM and JDBC run inside a single transaction
    // managed by JTA/the container.
}
```

Under JTA, calling:

```java
connection.commit();
connection.rollback();
connection.setAutoCommit(true);
```

on a managed connection can be prohibited or corrupt the transaction coordinator.

When coordinating multiple resources or distributed transactions, use proper transaction/outbox/saga architectures rather than trying to “commit per connection” inside a JTA transaction.

### Rollback-Only Transactions

An exception can mark a JTA transaction rollback-only. Even if the callback handles something afterward, the outer commit will still fail. Never treat the absence of an exception inside `doWork` as proof the transaction is healthy.

## 22. Connection Pools: Why `close` May Not Close the Socket Yet Still Be Wrong

Many pools return **proxy `Connection`s**. Calling:

```java
connection.close();
```

may return the physical connection to the pool rather than closing the TCP socket.

In plain JDBC, that is proper release if your code owns the borrowed connection. Inside Hibernate `doWork`, however:

- Hibernate still considers the connection bound to the current session.
- The pool considers the connection returned.
- The two management layers now disagree on state.
- Further use can throw “connection is closed” or erratic errors.
- In severe cases, the connection is leased out to another request prematurely.

Never try to “patch” it by checking `connection.isClosed()` after closing or relying on protective proxies. **Fix ownership**, do not treat symptoms.

### Pool Leak Detection

Connection pools log leak warnings when connections are held too long. Never react by blindly adding `connection.close()` inside `doWork`.

Instead, inspect:

- Is the transaction running too long?
- Is a query hanging or waiting on a lock?
- Are `ResultSet`/`Statement` objects being closed?
- Are `Session`/`EntityManager` instances released properly per lifecycle?
- Did a reference to `Connection` escape the callback?
- Did a background job forget to end its transaction?

Pool leak detection is a diagnostic signal, not instructions on who owns `close()`.

## 23. Hibernate Connection Acquisition/Release Modes

Hibernate has several modes for acquiring and releasing JDBC connections, shaped by transaction strategy, Session lifecycle, and physical connection handling configuration.

Modes include:

- Acquiring a connection only when SQL/JDBC is actually needed.
- Holding the connection across the transaction.
- Releasing after the transaction.
- In some JTA setups, releasing per statement or per supported mode.

Never write code assuming a `Session` always holds the **exact same physical JDBC `Connection`** from start to finish across all configurations.

### Consequences for Callbacks

- Use only the `Connection` passed into the callback.
- Never cache or compare physical `Connection` identity to infer correctness.
- Never retain the `Connection` after the callback exits.
- Never try to override release mode by calling `close()`.

If using connection-scoped state like temporary tables, session variables, or vendor cursors, understand your real connection handling mode and transaction boundaries; some modes are incompatible with connection-sticky state.

## 24. Do Not Confuse `Session.close()` with `Connection.close()`

When an application opens a `Session` itself:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        // ORM/JDBC work inside session.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

`try (Session session = ...)` is right because the code opened and owns the `Session`; exiting the block closes the `Session` and lets Hibernate release underlying resources per contract.

Inside `Session.doWork`, never extrapolate that `try (Connection c = connection)` is equally valid. Those are two ownership scopes at different layers.

### Self-Managed `EntityManager` in Java SE

If your code calls `EntityManager em = emf.createEntityManager()`, it is responsible for `em.close()` at the appropriate boundary. However, if `EntityManager` is injected and managed by a container/Spring, services must never close it.

Single rule: **whichever component creates/owns a resource's lifecycle per contract is responsible for releasing it**.

## 25. Is `DataSource.getConnection` Outside Hibernate Really “Same Transaction”?

Common anti-pattern:

```java
@Transactional
public void updateOrder() throws SQLException {
    em.find(SalesOrder.class, orderId)
        .markPaid();

    try (Connection c = dataSource.getConnection()) {
        // Guaranteed same transaction as EntityManager?
    }
}
```

The answer depends on integration:

- Is the datasource bound to the transaction manager?
- Does `getConnection` return a raw connection or a transaction-aware proxy?
- Is Spring `DataSourceUtils` or `TransactionAwareDataSourceProxy` used?
- Do Hibernate and JDBC share the same `DataSource` and transaction manager?
- Does the application use JTA or local transactions?
- Do they share the same tenant/schema?

Never assume every connection from the same `DataSource` automatically shares the transaction. An independent connection may auto-commit separately, preventing its SQL from rolling back alongside ORM work.

### When You Need to Be Sure You Use Hibernate's Connection

Use:

```java
Session session = em.unwrap(Session.class);

session.doWork(connection -> {
    // JDBC runs through the current Session's Connection.
});
```

This makes ownership and binding to the active `Session` explicit.

### When Using Spring JDBC Alongside Hibernate

Spring provides `DataSourceUtils.getConnection` and `DataSourceUtils.releaseConnection` to participate in transaction-bound connections under proper configuration; `JdbcTemplate` normally manages acquisition/release for application code.

Never call `close()` directly on a connection acquired via `DataSourceUtils.getConnection`; release it using `DataSourceUtils.releaseConnection` per Spring's contract. Still, ensure the transaction manager and `DataSource` are wired so Hibernate and Spring JDBC actually share the transaction; merely using the same datasource name is not enough.

## 26. Third-Party Libraries Accepting a `Connection`

Some SDKs, bulk loaders, or legacy libraries expose APIs like:

```java
library.importData(Connection connection, List<Row> rows);
```

Checklist before passing a Hibernate-managed `Connection`:

1. Does the library call `connection.close()`?
2. Does the library call `commit()/rollback()`?
3. Does the library modify `autoCommit`, isolation, or schema/catalog?
4. Does the library retain the `Connection` after the method returns?
5. Does the library spawn threads for async processing?
6. Does the library close every `Statement`/`ResultSet` it creates?
7. Does the library assume the connection is not inside a JTA transaction?

If the library commits or closes connections itself, **never pass a Hibernate-managed `Connection` directly** without a safe adapter or contract.

### Should You Write a Wrapper Blocking `close` and `commit`?

A `Connection` adapter exposing needed JDBC operations while blocking lifecycle calls can work for libraries supporting non-owning connections. Proceed carefully:

- The wrapper must implement many JDBC methods.
- Libraries may call `unwrap` to reach the underlying physical `Connection`.
- Avoid swallowing exceptions or corrupting transaction state.
- Driver-specific APIs may not be compatible.

First look for a **caller-managed transaction / non-owning connection** mode in the library. Otherwise, run the library in its own unit of work/connection owned at a separate boundary with explicit data-consistency design.

## 27. When Is Code Allowed to Close a `Connection` Itself?

Not every `connection.close()` call is wrong.

### Plain JDBC Where Code Owns the Connection

```java
public long countOrders(DataSource dataSource)
        throws SQLException {

    String sql = "select count(*) from sales_orders";

    try (Connection connection =
            dataSource.getConnection();
         PreparedStatement ps =
            connection.prepareStatement(sql);
         ResultSet rs = ps.executeQuery()) {

        rs.next();
        return rs.getLong(1);
    }
}
```

Here code acquires a `Connection` from `DataSource` in an independent scope. If the `DataSource` contract grants caller-managed connections, code must release it via `close`. The example uses default DataSource auto-commit for a simple SELECT; do not manage multi-step write transactions this way without explicit transaction handling.

### Plain JDBC Managing Its Own Local Transaction

```java
try (Connection connection =
        dataSource.getConnection()) {

    boolean oldAutoCommit =
        connection.getAutoCommit();

    try {
        connection.setAutoCommit(false);

        executeBusinessStatements(connection);

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        connection.rollback();
        throw ex;
    } finally {
        connection.setAutoCommit(oldAutoCommit);
    }
}
```

This pattern fits only **caller-owned plain JDBC local transactions**, never Hibernate-managed connections or JTA/Spring transaction-bound connections. Even in plain JDBC, rolling back or restoring state in `finally` can throw `SQLException`; production code needs proper suppressed-exception and pool handling.

### Comparing the Two Cases

```text
A. Code calls DataSource.getConnection() to manage it itself
   -> code is responsible for release/transactions per contract.

B. Hibernate invokes callback doWork(connection)
   -> Hibernate owns the Connection; callback only borrows it.
   -> do not close/commit/rollback/change autoCommit.
```

The distinction lies not in the SQL or the `Connection` class, but in **who owns the transaction/lifecycle at the moment of access**.

## 28. JDBC Cases Where You Should Not Try to Control Commits Yourself

### DDL

Some DBMSs issue an **implicit commit** for DDL statements such as `CREATE TABLE` or `ALTER TABLE`. Even without calling `connection.commit()`, running DDL inside a business transaction can break atomicity on certain databases.

For schema migrations:

- Use Flyway, Liquibase, or an equivalent migration tool.
- Run them in a dedicated deploy/migration step.
- Never embed random DDL inside `Session.doWork` during business transactions.
- Check your DBMS's transactional DDL support.

### Self-Committing Stored Procedures

A stored procedure or trigger can have DBMS-specific side effects or transaction behavior. Invoking it via `CallableStatement` does not guarantee all effects roll back on error. Understand the procedure contract before calling it from a Hibernate transaction.

### Autonomous Transactions

Some DBMSs support autonomous transactions. If a procedure writes audit logs inside an autonomous transaction, it can commit independently of the calling transaction. That is a **database transaction design**, not fixed by omitting `Connection.commit` from the callback. Ensure that behavior is acceptable to the business.

## 29. Never Use Hibernate's Connection for Long Asynchronous Work

Wrong example:

```java
session.doWork(connection -> {
    startLongRunningExport(connection);
    // Export function returns before background job finishes reading.
});
```

If the job reads cursors after the callback exits, it can access invalidated resources.

### Better Designs

- Small exports: read the `ResultSet` and produce the DTO/file inside the callback or a clearly bounded unit of work.
- Large exports: use supported streaming/scrolling APIs within an active Session/transaction lifecycle, closing cursors properly.
- Background exports: run a separate background job with its own Session/transaction on the worker thread; never retain the request's `Connection`.
- Never share a `Session` across threads to save session-creation overhead.

Connection pools are shared resources; holding connections too long starves the pool even without explicit close bugs.

## 30. Integration Testing: JDBC and ORM Must Roll Back Together

A vital test verifies that direct SQL and Hibernate operations share the same transaction.

Example test assuming transaction-management helpers:

```java
@Test
void jdbcWorkAndOrmWorkRollbackTogether() {
    Long orderId = seedOrder();

    assertThrows(
        BusinessFailure.class,
        () -> service.changeOrderAndThenFail(orderId)
    );

    // Re-read in a fresh EntityManager/transaction.
    assertOrderUnchanged(orderId);
    assertNoAuditEventForFailedOperation(orderId);
}
```

Service:

```java
@Transactional
public void changeOrderAndThenFail(Long orderId) {
    SalesOrder order = em.find(
        SalesOrder.class,
        orderId
    );

    order.markCancelled();

    Session session = em.unwrap(Session.class);

    session.doWork(connection -> {
        try (PreparedStatement ps =
                connection.prepareStatement(
                    "insert into audit_events(order_id, event_type) " +
                    "values (?, ?)"
                )) {

            ps.setLong(1, orderId);
            ps.setString(2, "CANCEL_ATTEMPT");
            ps.executeUpdate();
        }
    });

    throw new BusinessFailure("Intentional failure");
}
```

`BusinessFailure` is an unchecked exception defined by the app/test. Under Spring defaults, unchecked exceptions trigger rollback.

After rollback, expected results:

- The Order's status was not persisted as changed.
- The audit event inserted via JDBC does not exist.
- No connection leaks occur.
- A subsequent request can query the database normally.

If the Audit row survives rollback, investigate separate connection/transactions, autonomous stored procedures, pool/transaction manager mismatches, or similar causes.

## 31. Testing That `doWork` Does Not Close the Connection

Use a datasource proxy or instrumentation to observe:

- Which JDBC `Connection` Hibernate assigns.
- How many `PreparedStatement`s are opened/closed.
- How many `ResultSet`s are opened/closed.
- When Hibernate releases the `Connection`.
- Transaction commit/rollback at the outer boundary.

Test outline:

```text
1. Open transaction.
2. Persist an entity.
3. Run doWork with PreparedStatement.
4. Continue using Hibernate in same transaction.
5. Commit transaction.
6. Open a new transaction and verify data.
7. Confirm no pool leak warnings.
```

Do not call `connection.isClosed()` just to assert ownership. Proxy/physical connection flags may not reflect what actually needs testing. What must be proven is that the transaction completes end-to-end, resources release per lifecycle, and the connection pool stays healthy.

## 32. Testing Failed Transactions

Another test simulates `SQLException` or constraint violations inside the callback:

```text
BEGIN
Hibernate INSERT parent
JDBC INSERT duplicate unique key -> failure
Application transaction -> rollback
New transaction -> parent is absent
```

If the parent remains present after failure, an unintended commit or split transaction occurred.

Tests must run on a DB whose transaction behavior matches deployment targets. In-memory databases can differ from PostgreSQL/MySQL/Oracle/SQL Server in DDL, isolation, constraint enforcement, and post-error transaction state.

## 33. Reviewing Code to Prevent Out-of-Callback Connection Usage

During code review, look for red flags:

```java
this.connection = connection;
return connection;
CompletableFuture.runAsync(() -> use(connection));
new Thread(() -> use(connection)).start();
```

Ban these inside `doWork`/`doReturningWork`.

If a library must hold a cursor/stream, it needs an outer lifecycle wrapper owned at the transaction boundary keeping the `Session` open; never extract raw `Connection`s out of callbacks as standalone handles.

## 34. Common Real-World Mistakes

### Mistake 1: Putting `Connection` in try-with-resources inside `doWork`

```java
session.doWork(c -> {
    try (Connection connection = c) { // WRONG.
        // ...
    }
});
```

**Fix:** place only `PreparedStatement`/`ResultSet` in try-with-resources.

### Mistake 2: Committing Yourself After a JDBC Insert

```java
connection.commit(); // WRONG in doWork.
```

**Fix:** let the Spring/Session/JTA transaction boundary commit.

### Mistake 3: Rolling Back Manually When Catching `SQLException`

```java
connection.rollback(); // WRONG in doWork.
```

**Fix:** propagate failure so the coordinator rolls back the whole unit of work.

### Mistake 4: Turning On Auto-Commit Before a SELECT

```java
connection.setAutoCommit(true); // Can alter transaction boundaries.
```

**Fix:** let the provider/transaction manager govern auto-commit.

### Mistake 5: Changing Isolation Inside a DAO

```java
connection.setTransactionIsolation(...);
```

**Fix:** configure isolation at the transaction boundary when genuinely needed.

### Mistake 6: Switching Tenant Schema on the Connection

```java
connection.setSchema(requestTenant);
```

**Fix:** use verified multi-tenant routing/context and configured providers.

### Mistake 7: Saving `Connection` in a Static or Member Field

```java
cachedConnection = connection;
```

**Fix:** use `Connection` only inside the callback; never store references.

### Mistake 8: Returning `ResultSet` from `doReturningWork`

Reading the `ResultSet` after the callback ends risks leaks and dropped connections.

**Fix:** materialize DTOs/lists inside the callback.

### Mistake 9: Passing `Connection` to an SDK That Closes It

The SDK releases a resource Hibernate still needs.

**Fix:** inspect the SDK contract, use non-owning connection mode or a separate boundary.

### Mistake 10: Calling `dataSource.getConnection` Assuming It Shares Hibernate's Transaction

It may yield an independent connection with separate auto-commit.

**Fix:** use `Session.doWork` or properly configured Spring transaction-aware JDBC integration.

### Mistake 11: Forgetting to Close `PreparedStatement`

When the callback finishes, not all drivers immediately close statements.

**Fix:** use try-with-resources on resources your code creates.

### Mistake 12: Forgetting to Close `ResultSet`

Cursors can hold driver/server resources.

**Fix:** close `ResultSet` promptly, ideally with try-with-resources.

### Mistake 13: Running Native JDBC UPDATE Then Reading Stale Entity from L1

The Persistence Context holds unrefreshed state.

**Fix:** flush before if needed, then `refresh`/`clear` per unit of work.

### Mistake 14: Running JDBC Before Hibernate Flushes Required INSERTs

Parent foreign-key row does not exist in DB yet.

**Fix:** flush Hibernate when SQL ordering requires it, without committing manually.

### Mistake 15: Deleting via Native JDBC While Expecting JPA Cascades/Listeners

Raw SQL skips `EntityManager.remove` entity lifecycles.

**Fix:** use ORM lifecycle if cascades/callbacks are required, or implement side effects explicitly.

### Mistake 16: Ignoring Second-Level Cache / Query Cache

Direct SQL outside entity management can leave caches stale.

**Fix:** design cache invalidation/eviction/refresh; never assume caches detect arbitrary JDBC changes.

### Mistake 17: Swallowing `SQLException` to Keep Committing

The transaction may be aborted or data may lack audit records.

**Fix:** roll back per policy and retry in a fresh unit of work if needed.

### Mistake 18: “Fixing” Pool Leak Warnings by Closing Hibernate's Connection

Early closing breaks ownership without solving long transactions.

**Fix:** investigate Session/transaction/Statement/ResultSet lifetimes and pool metrics.

### Mistake 19: Service Calling `session.close()` on a Managed Session

Can prematurely close a context owned by Spring/JTA.

**Fix:** close a `Session` only when the application itself opened and owns it.

### Mistake 20: Starting Native Transactions Inside `@Transactional`

`session.getTransaction().commit()` or `connection.commit()` collides with the coordinator.

**Fix:** keep a single consistent transaction owner.

### Mistake 21: Checking Only That SQL `INSERT` Appeared in Logs and Assuming Commit

SQL may have flushed before a rollback.

**Fix:** verify persisted data after commit using a new transaction/context.

### Mistake 22: Running DDL Inside Business Transactions

DBMSs may issue implicit commits or take schema locks.

**Fix:** run migrations via dedicated tools and deployment lifecycles.

### Mistake 23: Concatenating User Input into Dynamic SQL

`Statement.execute("... " + userInput)` risks injection.

**Fix:** use `PreparedStatement` parameter placeholders; whitelist table/column names if structure must be dynamic.

### Mistake 24: Doing Async Work on a Callback Connection

Another thread may use the connection after release or concurrently with Hibernate.

**Fix:** async workers must have their own transactions/Sessions.

### Mistake 25: Assuming `doWork` Auto-Commits JDBC Batches

`executeBatch` is not commit.

**Fix:** the outer transaction boundary commits/rolls back the entire batch.

## 35. How to Review JDBC Code Inside Hibernate

When reviewing a `Session.doWork` callback, ask:

1. Where does the `Connection` come from? Is it actually supplied by Hibernate?
2. Who opened the transaction, and who will end it?
3. Does the callback call `close/commit/rollback/setAutoCommit` on the `Connection`?
4. Does the callback alter `schema`/`isolation`/`readOnly` on the `Connection`?
5. Does `Connection`, `ResultSet`, or `Statement` escape the callback?
6. Are all `Statement` and `ResultSet` objects closed?
7. Does SQL use `PreparedStatement` to bind values?
8. Must JDBC see pending ORM INSERT/UPDATEs? If so, is flushing handled?
9. Does JDBC alter rows of managed entities? Is refresh/clear/cache handling needed?
10. Does direct JDBC bypass versioning, cascades, callbacks, or auditing required by business rules?
11. Could swallowed exceptions cause partial commits?
12. Are rollback tests present covering both ORM and JDBC together?
13. Is connection pool health checked after execution?
14. Under multi-tenancy, does SQL run on the right tenant without mutating shared connection state?

Use this as a checklist during code review and troubleshooting, never as justification to put commit/rollback inside callbacks.

## 36. Exercise 1: Fixing Broken Code

Snippet:

```java
session.doWork(connection -> {
    try (Connection c = connection;
         PreparedStatement ps =
             c.prepareStatement(
                 "insert into audit_events(message) values (?)"
             )) {

        ps.setString(1, "created");
        ps.executeUpdate();
        c.commit();
    }
});
```

**Problems:** closes the `Connection` via try-with-resources and commits the transaction itself.

Fixed version:

```java
session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "insert into audit_events(message) values (?)"
            )) {

        ps.setString(1, "created");
        ps.executeUpdate();
    }
});
```

Outside the callback, the application or transaction manager manages the transaction:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        // Invoke the corrected callback.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Inside Spring `@Transactional`, omit this native `tx.commit` block; Spring already owns the transaction.

## 37. Exercise 2: Reading Data and Closing Resources Properly

Requirement: fetch a user's email via native JDBC under Hibernate, returning `String` or `null`.

```java
String email = session.doReturningWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement(
                "select email from users where id = ?"
            )) {

        ps.setLong(1, userId);

        try (ResultSet rs = ps.executeQuery()) {
            if (rs.next()) {
                return rs.getString("email");
            }

            return null;
        }
    }
});
```

The result is materialized as a `String`. The `Connection` is neither closed nor returned out of the callback.

## 38. Exercise 3: JDBC Bulk Update and Entity Cache

Requirement: clear an `archived` flag in a table using native JDBC while the Session may already hold loaded entities.

Suggested steps:

1. Define the transaction boundary.
2. Call `em.flush()` if ORM edits need syncing before JDBC.
3. Run the JDBC UPDATE inside `doWork`.
4. Check the update count to verify predicates.
5. If already-managed entities will still be used, `refresh` specific entities or `clear` per design.
6. Consider L2/query cache invalidation when data changes via direct JDBC.
7. Commit via the transaction manager.
8. Verify data from a fresh transaction.

**Never call `connection.commit()` at step 3.**

## 39. Exercise 4: Batching and Rollback

Requirement: insert 500 audit rows using JDBC batching, rolling back all of them if a later business step fails.

Solution:

- Start one transaction outside the callback.
- Call `Session.doWork` and `executeBatch` inside the callback.
- Close the `PreparedStatement`.
- Continue ORM business logic in the same transaction.
- On exception, the transaction manager rolls back.
- Never commit after each batch.
- Write a test confirming none of the 500 audit rows exist after rollback.

If processing 500 rows in independent transactions is desired, design chunked transactions at the service/coordinator level rather than calling `commit` inside a JDBC loop on Hibernate's `Connection`.

## 40. Self-Check Questions

**1. Why does having a `Connection` reference not grant permission to `close()` it?**

Because the `Connection` may be managed by Hibernate/the transaction manager; callback code receives only temporary usage rights.

**2. Should `Connection` be placed in try-with-resources inside `Session.doWork`?**

No. Close only resources created by the callback, such as `PreparedStatement` and `ResultSet`.

**3. Who commits when using Spring `@Transactional`?**

The Spring transaction manager at the transaction boundary, not JDBC code inside the callback.

**4. When the application opens a `Session` and `Transaction` itself, may it call `tx.commit()`?**

Yes, at the outer boundary owned by the application. Still, never call `connection.commit()` inside `doWork`.

**5. Why is `connection.setAutoCommit(true)` dangerous?**

Switching from `false` to `true` can commit an in-flight transaction and break state controlled by the transaction manager.

**6. How do `Session.doWork` and `doReturningWork` differ?**

`doWork` executes a JDBC callback returning no result; `doReturningWork` lets the callback return a materialized result.

**7. Should you return a `ResultSet` from `doReturningWork`?**

No. `ResultSet` depends on `Statement`/`Connection` and must be consumed and closed inside the callback.

**8. Does direct SQL automatically update managed entities in L1?**

No. Entities in the Persistence Context can stay stale and require `refresh`/`clear` per unit of work.

**9. Is `em.flush()` equivalent to commit?**

No. `flush` sends pending SQL to the DB inside the transaction; `commit` concludes the transaction via the coordinator.

**10. If JDBC needs to see a row Hibernate just persisted, what should you do?**

Ensure flush has occurred per transaction/fetch strategy—never call commit manually.

**11. Does raw JDBC DELETE invoke JPA `@PreRemove` or cascades?**

Not via normal entity lifecycles. Use ORM `remove` if business logic depends on callbacks/cascades.

**12. Does JDBC `executeBatch` commit rows?**

No. It runs the batch within the current transaction; commit/rollback belongs to the transaction owner.

**13. Why might `DataSource.getConnection` not share Hibernate's transaction?**

It may return an independent connection or proxy with different enlistment; proper transaction-aware integration is required.

**14. When using Spring JDBC, how do you receive a transaction-aware connection?**

Spring `DataSourceUtils` or `JdbcTemplate` with matching transaction manager/`DataSource` configuration.

**15. What can `connection.close()` do on a pool proxy?**

It normally returns/releases the connection back to the pool even without closing the physical socket—still wrong while Hibernate hasn't released it.

**16. If a third-party library commits/closes `Connection`, is passing Hibernate's `Connection` directly safe?**

No; verify contracts, use non-owning mode/adapters, or isolate in a separate transaction boundary.

**17. If SQL inside a callback errors, should you call `connection.rollback()` directly?**

No. Propagate the failure so the transaction manager rolls back the whole unit of work.

**18. Can a callback `Connection` be used on another thread?**

No. Session/`Connection` follow transaction/thread lifecycles; async workers need separate units of work.

**19. Does native SQL automatically apply Hibernate tenant filters?**

Do not assume so; direct SQL must enforce tenant predicates/routing per system design.

**20. Why never switch the `Connection` schema inside a callback?**

Subsequent queries may hit the wrong tenant or leak state across pooled connections.

**21. If `executeUpdate` returns 1, is the row guaranteed committed?**

No. The outer transaction can still roll back afterward.

**22. Why shouldn't DDL be placed casually in business transactions?**

Some DBMSs perform implicit commits on DDL or take schema locks that break atomicity.

**23. When Spring injects an `EntityManager`, should the service `close` it?**

No. The container/Spring owns the lifecycle of managed `EntityManager`s.

**24. In self-managed plain JDBC, is `close()` always forbidden?**

No. When the caller truly owns the connection and the datasource contract expects it, it must release it properly, usually with try-with-resources.

**25. What proves ORM and JDBC roll back together?**

Triggering an intentional failure, then reading in a fresh transaction and confirming neither the Hibernate row nor the JDBC row was committed.

**26. What is the main goal of this lesson?**

Separating **Connection usage rights**, **lifecycle ownership**, and **transaction coordination** so direct SQL never breaks Hibernate's atomicity or consistency.

## 41. Core Takeaways

- **`Session.doWork`/`doReturningWork` lend a `Connection` for use; they do not transfer `Connection` ownership to the callback.**
- **Never call `Connection.close/commit/rollback/setAutoCommit` on a Hibernate-managed `Connection`.**
- **Close only `PreparedStatement`, `Statement`, `ResultSet`, and JDBC resources created inside the callback.**
- **Transaction boundaries must have one clear owner:** Spring `@Transactional`, JPA `EntityTransaction`, Hibernate `Transaction`, or JTA.
- **Never retain `Connection`, `Statement`, or `ResultSet` past the callback**, especially never in fields or async tasks.
- **Never alter isolation/schema/catalog arbitrarily**, because the connection is reused by pools and transaction infrastructure.
- **Flush differs from commit:** call `em.flush()` when JDBC needs to see ORM changes, never `connection.commit()`.
- **Direct JDBC bypasses entity lifecycle/cascades/dirty checking**, which can make the Persistence Context and caches stale.
- **Native SQL via `EntityManager`/`Session` often suffices** for many use cases without managing raw JDBC resources directly.
- **Timeouts, JDBC errors, and rollbacks must be handled at the transaction boundary**, never swallowing `SQLException` to commit partial data.
- **JTA, Spring, connection pools, and multi-tenancy** amplify the damage of unauthorized `close`/`commit` calls.
- **Only when your own code owns the `Connection` in plain JDBC** should it release the connection and manage local transactions per contract.
- **Testing joint ORM + JDBC rollbacks** verifies both participate in the same unit of work.

Conclusion: **being allowed to run direct JDBC does not mean being allowed to manage the JDBC `Connection`'s lifecycle**. In Hibernate, a `Connection` passed into `doWork` is borrowed for the scope of the callback. Manage the `Statement`/`ResultSet` you create, let the transaction owner decide commit/rollback, and test ORM + native SQL together under one transaction boundary. Doing so preserves data atomicity, prevents connection pool bugs, and keeps Hibernate's persistence machinery intact.
