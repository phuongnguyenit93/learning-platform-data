# JDBC Auto-Commit and Why Clear Transaction Boundaries Must Be Defined

A **database transaction** is a unit of work that must be **confirmed together** with `COMMIT` or **cancelled together** with `ROLLBACK`. In Java, when using plain JDBC, the **auto-commit** mode on `java.sql.Connection` determines whether the application controls the commit point manually or whether each SQL statement commits automatically upon completion.

Here is potentially dangerous code:

~~~java
updateAccountBalance(sourceId, minusAmount);
updateAccountBalance(targetId, plusAmount);
~~~

Two adjacent Java calls do not mean they belong to the same transaction. If each method opens a JDBC `Connection` with `autoCommit = true`, the debit may already have committed before the credit runs. If the second operation fails, account balances are left partially updated.

**JPA/Hibernate does not eliminate this problem.** `EntityManager`, `Session`, dirty checking, and flush all operate on top of JDBC and database transactions underneath. Even when the application does not write SQL manually, you must still clearly define **where a transaction starts, which steps it includes, who commits it, and when it rolls back**.

This lesson belongs to the **Transactions** chapter of the *Data Persistence Relational Access ORM Hibernate* module, illustrating standard JDBC, Jakarta Persistence (`jakarta.persistence.*`), Hibernate ORM, and Spring Data JPA where relevant. PostgreSQL is used for SQL illustrations; other DBMSs may have different transaction/DDL/isolation rules.

## 1. A Transaction Is a Business Unit, Not Just One SQL Statement

A business operation may involve multiple database actions:

~~~text
Place order:
  1. INSERT orders
  2. INSERT order_items
  3. UPDATE inventory
  4. INSERT order_history

All succeed → COMMIT
A required step fails → ROLLBACK everything
~~~

If a transaction wraps all four steps, the database can discard uncommitted changes when step three fails. If each SQL statement commits on its own, the first two steps may already be permanently stored in the database when the inventory deduction fails.

The **ACID** properties explain why:

| Property | Meaning | Relevance |
| --- | --- | --- |
| **Atomicity** | A group of operations commits or rolls back as one unit | No half-created orders |
| **Consistency** | Data adheres to enforced constraints and rules | FK, unique, check, business rules |
| **Isolation** | Concurrent transactions affect and see each other per isolation level | Prevents anomalies when multiple users edit inventory |
| **Durability** | Committed changes remain durable per database guarantees | Confirmed orders do not vanish within DB guarantees |

Disabling auto-commit helps **control atomicity across multiple statements**, yet does not automatically guarantee proper isolation, correct business logic, or immunity from concurrent conflicts.

## 2. Auto-Commit Lives on the JDBC Connection

JDBC defines key methods:

~~~java
boolean current = connection.getAutoCommit();

connection.setAutoCommit(false);

connection.commit();

connection.rollback();

connection.setAutoCommit(true);
~~~

In principle:

- When **`autoCommit = true`**, each completed SQL statement commits per JDBC rules. Separate statements are **never grouped into one business transaction** just by sitting in the same method.
- When **`autoCommit = false`**, statements run inside a transaction requiring application code to call `commit()` or `rollback()` to finish it.
- `commit()` confirms the changes belonging to the current transaction.
- `rollback()` cancels uncommitted changes of the current transaction.

Per JDBC, new connections typically default to auto-commit enabled. However, server applications use `DataSource`, connection pools, and transaction managers, so **the actual state when code receives a connection is not necessarily the driver default**.

When managing raw JDBC manually, call `connection.getAutoCommit()` to check the mode. When using Spring/JPA, never manually alter the auto-commit mode of a framework-managed connection.

### What Is Statement Completion?

For a normal `executeUpdate()`, auto-commit usually occurs when the statement finishes. For a `SELECT` returning a `ResultSet` or statements producing multiple results, JDBC defines statement completion after the associated result sets/results are processed and properly closed.

Therefore, never state unconditionally that "`executeQuery()` returning means the transaction immediately committed" for all query or cursor types. The essential point is that **each statement is treated as its own commit unit**, rather than spanning the full multi-statement business operation.

## 3. Consequences of Transferring Money with Auto-Commit Enabled

Consider an accounts table:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(15, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts(id, owner_name, balance)
VALUES (1, 'An', 1000.00),
       (2, 'Binh', 200.00);
~~~

The application wants to transfer 100 from account 1 to account 2.

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Assume getAutoCommit() returns true.

    try (PreparedStatement debit = connection.prepareStatement(
             "UPDATE accounts SET balance = balance - ? WHERE id = ?"
         )) {
        debit.setBigDecimal(1, new BigDecimal("100.00"));
        debit.setLong(2, 1L);
        debit.executeUpdate();
    }

    // If an exception occurs here, debit may already have committed.

    try (PreparedStatement credit = connection.prepareStatement(
             "UPDATE accounts SET balance = balance + ? WHERE id = ?"
         )) {
        credit.setBigDecimal(1, new BigDecimal("100.00"));
        credit.setLong(2, 2L);
        credit.executeUpdate();
    }
}
~~~

With auto-commit true, the sequence can become:

~~~text
Initial:  Account 1 = 1000, Account 2 = 200

Debit SQL succeeds:
  Account 1 = 900, Account 2 = 200
  COMMIT

Error before credit SQL:
  Account 1 = 900, Account 2 = 200

No open transaction remains to roll back the debit.
~~~

That is a **transaction boundary definition bug**, not JDBC malfunctioning. The debit statement above also lacks sufficient-balance checks and concurrency control; transactions are essential yet not sufficient on their own for production financial operations.

### Why Can't a Later Rollback Save It?

Once the debit SQL has committed, a subsequent `rollback()` **cannot undo the earlier commit**. To cancel both changes together, they must be placed inside the same transaction **before the first step executes**.

## 4. Disabling Auto-Commit When the Application Directly Manages the Connection

In plain JDBC, when application code directly owns the connection with no external transaction manager, you can set:

~~~java
connection.setAutoCommit(false);
~~~

and then commit or roll back based on the business outcome:

~~~java
connection.setAutoCommit(false);

try {
    debitAccount(connection);
    creditAccount(connection);
    writeTransferHistory(connection);

    connection.commit();
} catch (SQLException | RuntimeException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        ex.addSuppressed(rollbackFailure);
    }
    throw ex;
}
~~~

Here `debitAccount`, `creditAccount`, and `writeTransferHistory` are assumed to use **the exact connection passed in**. If one helper secretly opens another connection, you lose the guarantee that all SQL runs in the same transaction.

~~~mermaid
flowchart TD
    A["connection.setAutoCommit(false)"] --> B["SQL debit"]
    B --> C["SQL credit"]
    C --> D["SQL transfer history"]
    D --> E{"All succeeded?"}
    E -- "Yes" --> F["connection.commit()"]
    E -- "No" --> G["connection.rollback()"]
~~~

Do not confuse "sharing the same transaction" with "calling functions that happen to have transaction in their names": they must actually execute on the same coordinated connection or transaction context.

## 5. A More Complete JDBC Example: Money Transfer with Validation

The snippet below illustrates using **one `Connection`, one transaction, prepared statements**, and checking updated row counts.

~~~java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(
        long fromId,
        long toId,
        BigDecimal amount
    ) throws SQLException {
        if (fromId == toId) {
            throw new IllegalArgumentException("Both accounts must differ");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            boolean finished = false;

            try {
                connection.setAutoCommit(false);

                try (PreparedStatement debit = connection.prepareStatement(
                         "UPDATE accounts " +
                         "SET balance = balance - ? " +
                         "WHERE id = ? AND balance >= ?"
                     )) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);

                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Source account missing or insufficient balance"
                        );
                    }
                }

                try (PreparedStatement credit = connection.prepareStatement(
                         "UPDATE accounts " +
                         "SET balance = balance + ? WHERE id = ?"
                     )) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);

                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Target account does not exist"
                        );
                    }
                }

                connection.commit();
                finished = true;
            } catch (SQLException | RuntimeException ex) {
                if (!finished) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        ex.addSuppressed(rollbackError);
                    }
                }
                throw ex;
            } finally {
                // Only restore connection state once the transaction
                // has ended or rollback has been attempted.
                if (connection.getAutoCommit() != originalAutoCommit) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }
}
~~~

This example intentionally uses an application-owned `DataSource` via plain JDBC. **Do not copy this pattern directly into a Spring/JPA transaction already managed by the framework.** There, the transaction manager owns the lifecycle and state of the JDBC `Connection`.

Nor is this a complete production transfer design. Production requires currency/precision definitions, retry handling, idempotency, deadlock handling, an audit ledger, authorization, and an appropriate locking strategy. If `rollback()` fails, transaction state may become uncertain; restoring auto-commit could throw another error and should never be relied upon to rescue a transaction.

**Key characteristic:** When updating the target account fails, the exception reaches `catch` and triggers rollback, cancelling the uncommitted debit at the same time.

## 6. `PreparedStatement` Does Not Create a Shared Transaction

`PreparedStatement` binds typed parameters and avoids concatenating user input directly into SQL:

~~~java
PreparedStatement ps = connection.prepareStatement(
    "UPDATE accounts SET balance = balance + ? WHERE id = ?"
);

ps.setBigDecimal(1, amount);
ps.setLong(2, accountId);
ps.executeUpdate();
~~~

However, `PreparedStatement` **does not control auto-commit mode**. With the exact same statement, if the connection has `autoCommit = true`, the statement commits on its own; if false, it joins the open transaction on the connection.

Likewise, reusing one `Statement` object for consecutive `executeUpdate()` calls does not give them shared atomicity. The boundary belongs to the **connection's transaction**, not the number of Java objects created.

## 7. What Happens After `commit()` or `rollback()` When Auto-Commit Is Off?

Look at this snippet:

~~~java
connection.setAutoCommit(false);

statement1.executeUpdate();
statement2.executeUpdate();

connection.commit();

statement3.executeUpdate();
connection.rollback();
~~~

In manual commit mode, you can picture it as:

~~~text
Transaction A:
  statement1
  statement2
  COMMIT

Transaction B:
  statement3
  ROLLBACK
~~~

After commit/rollback, subsequent operations on the connection still have `autoCommit = false` and belong to a new transaction per JDBC/driver behavior. `setAutoCommit(false)` does not mean "exactly one transaction for the entire lifetime of the connection."

Always end the active transaction before returning the connection to a pool or passing it to other code.

## 8. `setAutoCommit(true)` Can Commit the Current Transaction

A subtle bug:

~~~java
connection.setAutoCommit(false);

doPartA(connection);
doPartB(connection);

// Trying to clean up state?
connection.setAutoCommit(true);
~~~

Under the JDBC contract, **changing auto-commit mode** while a transaction is active can **commit that transaction**. Thus, `setAutoCommit(true)` is neither a rollback nor a harmless cleanup step.

Safe rules when driving JDBC manually:

1. Choose the mode before running business operations.
2. Commit when all work succeeds.
3. Roll back when the business operation cannot finish.
4. Restore the mode only after the transaction has ended intentionally.
5. Never let a helper inside a transaction alter the connection's mode.

Calling `setAutoCommit(...)` with the mode already active does not necessarily count as a mode transition to the driver; still, never use it assuming transactions can be arbitrarily managed through a setter.

## 9. Connection Pool and Transaction Manager Are Two Different Layers

Server applications normally use a pool like HikariCP:

~~~text
Request A → borrow Connection #7 → query → return to pool
Request B → borrow Connection #7 again
~~~

The pool handles **connection reuse**, connection counts, and resource management. The transaction manager handles **starting, committing, rolling back, scoping transactions, and coordinating connections**.

When a connection left in `autoCommit = false` returns to the pool with an unfinished transaction, systems behave differently: pools provide reset mechanisms, yet you should never expect the pool to decide proper rollback logic on the application's behalf. A broken or improperly cleaned-up connection can also cause hard-to-trace bugs.

Some pools allow a default setting:

~~~properties
spring.datasource.hikari.auto-commit=true
~~~

This is an **example of a configuration property**, not a blanket recommendation to set it to true. Inside a Spring-managed transaction, the transaction manager temporarily adjusts auto-commit at transaction start and end.

**Never obtain Hibernate's underlying JDBC `Connection` directly and toggle auto-commit inside a repository when Spring/Hibernate manages that transaction.**

## 10. Hibernate Still Uses JDBC Transactions Underneath

Simple model:

~~~text
Business service
       ↓
JPA EntityManager / Hibernate Session
       ↓
Persistence context
  - managed entities
  - snapshots
  - dirty checking
       ↓
Flush → INSERT / UPDATE / DELETE
       ↓
JDBC Connection and transaction coordinator
       ↓
Relational database
~~~

Hibernate determines which entities need `INSERT`, `UPDATE`, or `DELETE`, yet the SQL must still run inside an appropriate **database transaction**.

Example:

~~~java
Product product = em.find(Product.class, 10L);
product.changePrice(new BigDecimal("500000.00"));
em.flush();
~~~

`flush()` may issue an SQL `UPDATE`, yet **it is not a commit**. If the transaction later rolls back, the database discards the flushed change.

| Action | Role |
| --- | --- |
| `persist` | Places a new entity in managed state for lifecycle insertion |
| Dirty checking | Detects changes on persistent properties of managed entities |
| `flush` | Synchronizes pending SQL operations with the database |
| `commit` | Confirms the transaction |
| `rollback` | Discards uncommitted transaction changes |

Do not treat repository `save()`, `flush()`, and `commit()` as three interchangeable terms.

## 11. Resource-Local JPA: Managing `EntityTransaction`

With a `RESOURCE_LOCAL` persistence unit, an application can write:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new IllegalArgumentException("Customer does not exist");
    }

    PurchaseOrder order = new PurchaseOrder(orderCode, customer);
    em.persist(order);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Assuming `Customer` and `PurchaseOrder` are valid mapped entities and `emf` is properly bootstrapped, with resource-local transactions `tx.begin()/commit()/rollback()` form **the boundary the application must control**.

There is no need to call:

~~~java
connection.setAutoCommit(false);
~~~

inside this JPA block. The transaction coordinator/provider handles the JDBC `Connection` per configuration.

### Can You Rely on Auto-Commit to `persist` Outside a Transaction?

You should not. Jakarta Persistence/Hibernate defines its own transaction and flush contract; write/flush operations outside a transaction are typically disallowed or lack expected behavior, potentially throwing `TransactionRequiredException`.

**JDBC `autoCommit = true` does not replace ORM's `EntityTransaction.begin()`.**

### JTA Differs from Resource-Local

If the `EntityManager` is managed by an application server, JTA, or framework container, applications normally do not call `em.getTransaction().begin()`. Transaction boundaries are opened and closed through JTA or the corresponding framework.

## 12. Hibernate Session Also Has Its Own Transaction Boundary

In the Hibernate native API:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Product product =
            session.find(Product.class, productId);

        product.changePrice(new BigDecimal("500000.00"));

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

`Session` manages the persistence context, while `Transaction` represents the commit/rollback boundary. **Opening a `Session` does not automatically create a complete business transaction.**

Hibernate may delay acquiring a JDBC `Connection` until SQL is actually needed. Do not infer from `session.beginTransaction()` that the provider immediately opens a new physical connection or prints a `BEGIN` SQL statement in logs at that exact line.

What matters is that changes are written inside a transaction with a clear owner for commit/rollback.

## 13. Spring `@Transactional`: Placing Boundaries at the Service Layer

In Spring Data JPA, transactions are typically declared at the **business entry point**:

~~~java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final OrderItemRepository items;
    private final InventoryRepository inventory;

    public CheckoutService(
        OrderRepository orders,
        OrderItemRepository items,
        InventoryRepository inventory
    ) {
        this.orders = orders;
        this.items = items;
        this.inventory = inventory;
    }

    @Transactional
    public Long placeOrder(PlaceOrderCommand command) {
        Order order =
            orders.save(Order.newOrder(command.customerId()));

        for (OrderLineCommand line : command.lines()) {
            items.save(OrderItem.forOrder(order, line));

            int affected = inventory.reserve(
                line.productId(),
                line.quantity()
            );

            if (affected != 1) {
                throw new IllegalStateException(
                    "Insufficient stock remaining"
                );
            }
        }

        return order.getId();
    }
}
~~~

Classes `Order`, `OrderItem`, `PlaceOrderCommand`, and the repositories in this example are illustrative Spring application components; add imports, entity mappings, validation logic, and appropriate reserve SQL in a real project.

With a properly configured transaction manager:

~~~text
CheckoutService.placeOrder()
  ├── orders.save(...)
  ├── items.save(...)
  ├── inventory.reserve(...)
  └── method finishes
        ├── success → commit
        └── rollback-triggering error → rollback
~~~

**One service transaction spans multiple repositories.** Without this boundary, each repository call may run its own transaction per configuration, causing the order to commit even when the subsequent inventory call fails.

### Default Rollback in Spring

With standard transaction interceptors, Spring rolls back by default when a `RuntimeException` or `Error` exits the method, whereas checked exceptions do not always trigger rollback by default.

If the business requires rolling back on checked exceptions too:

~~~java
@Transactional(rollbackFor = Exception.class)
public void performWork() throws Exception {
    // ...
}
~~~

This is a deliberate choice, not required in every service. Establish clear agreement on which exceptions represent business failures that must abort the transaction.

### Swallowing Exceptions Can Cause the Transaction to Commit

~~~java
@Transactional
public void placeOrder() {
    orders.save(...);

    try {
        inventory.reserve(...);
    } catch (RuntimeException ex) {
        log.warn("Inventory reservation failed", ex);
        // Method still ends normally.
    }
}
~~~

If there is no rollback-only flag or other failure, the transaction **may commit** the `orders.save` change. Conversely, if a persistence failure already marked the transaction rollback-only, `UnexpectedRollbackException` can appear at commit.

Therefore, never catch and ignore exceptions when the business demands every step succeed. Rethrow the exception, handle rollback-only, or restructure the business flow clearly.

## 14. Self-Invocation Can Prevent `@Transactional` from Working

Proxy-based Spring transaction management typically intercepts calls passing **through the proxy**. Example:

~~~java
@Service
public class PaymentService {
    public void processPayment() {
        writePayment(); // this.writePayment(), bypasses proxy.
    }

    @Transactional
    public void writePayment() {
        // DB write.
    }
}
~~~

In standard proxy-based setups, an internal call from `processPayment` to `writePayment` can **fail to trigger the transaction interceptor** for the inner method.

Common solutions:

- Place `@Transactional` on the public service entry point invoked through the proxy.
- Or extract the transactional method into another bean and invoke it through the Spring proxy.
- Verify transaction management is enabled and the proper transaction manager is configured.

AspectJ weaving or other interception modes have their own rules. Never assume an annotation creates a transaction solely because it appears on a Java method.

## 15. Transaction Propagation Can Split a Business Flow into Multiple Commits

Spring offers propagation modes such as `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.

| Propagation | Common Meaning |
| --- | --- |
| `REQUIRED` | Join existing transaction; create a new one if none exists |
| `REQUIRES_NEW` | Open an independent transaction, suspending the old one per manager support |
| `NESTED` | Use a nested boundary/savepoint when supported by the transaction manager and database |

Suppose:

~~~java
@Transactional
public void placeOrder() {
    orderRepository.save(...);
    auditService.recordAuditInNewTransaction();
    inventoryService.reserve(...);
}
~~~

If `recordAuditInNewTransaction` uses `REQUIRES_NEW` and is truly called through the proxy, the audit record can **commit independently**. Afterward, if `reserve` fails and rolls back the outer transaction, the audit record still exists.

Sometimes that is the exact business requirement—such as logging a failed attempt. Yet if the entire workflow must be atomic, splitting with `REQUIRES_NEW` breaks expectations.

`NESTED` is not synonymous with an independent transaction; it can rely on a JDBC savepoint inside the outer transaction. Support depends on the transaction manager and database.

## 16. `flush` Is Not `commit`

An example:

~~~java
@Transactional
public void updatePrice(long productId, BigDecimal price) {
    Product p = em.find(Product.class, productId);

    p.changePrice(price);
    em.flush(); // May issue UPDATE within the transaction.
}
~~~

Execution flow:

~~~text
Transaction begins
   ↓
find → SELECT
   ↓
changePrice → object dirty
   ↓
flush → UPDATE
   ↓
method returns
   ↓
transaction manager COMMIT
~~~

If an error occurs after `flush` yet before `commit` and the transaction rolls back, the UPDATE also rolls back. **Seeing an SQL UPDATE in logs does not mean data has committed.**

Conversely, without manual `flush()`, Hibernate usually flushes modified managed entities needing synchronization before commit. Flush mode `AUTO` can also cause the provider to flush before certain queries to keep query results consistent with pending changes.

Do not add `flush` after every setter just to "be sure it saves." That increases round trips and reduces batching without solving a missing transaction boundary.

## 17. For a Single Standalone SQL Statement, Auto-Commit Can Fit

Not every JDBC scenario requires manually disabling auto-commit. For example, a standalone operation:

~~~sql
UPDATE products
SET stock_quantity = stock_quantity - 1
WHERE id = 10 AND stock_quantity > 0;
~~~

If the entire business operation truly consists of **one standalone statement**, statement-level auto-commit may be appropriate. The database must still enforce proper constraints and concurrency.

However, if deducting inventory accompanies creating an order, writing history, and processing payment in one business unit, a single auto-commit statement provides no atomicity for the remaining steps.

| Need | Assessment of Auto-Commit per Statement |
| --- | --- |
| Single standalone SELECT | Usually sufficient if snapshot consistency across multiple queries is not needed |
| Single standalone UPDATE with full constraints | Can be appropriate in plain JDBC |
| Debit and credit using two UPDATEs | Inappropriate |
| Place order, add order lines, and deduct stock | Inappropriate |
| Multiple SELECTs needing the same snapshot | May require a read-only transaction with suitable isolation |
| Write DB and send email/message | One DB transaction is not enough to roll back external side effects |

**The transaction unit should match business atomicity**, not arbitrarily match one Java method or one SQL statement.

## 18. Atomicity Does Not Solve All Concurrent Updates

Two transactions can both observe stock equal to 1 and both accept an order if read-check-write logic lacks concurrency protection.

~~~text
Transaction A           Transaction B
SELECT stock = 1        SELECT stock = 1
Accept order            Accept order
UPDATE stock = 0        UPDATE stock = 0
~~~

To avoid "read then overwrite" based on stale state, you can use conditional SQL:

~~~sql
UPDATE products
SET stock_quantity = stock_quantity - :quantity
WHERE id = :productId
  AND stock_quantity >= :quantity;
~~~

Verify the affected row count equals 1 before considering the reservation successful. If this operation is part of a multi-step order, it still belongs inside the shared transaction.

Coordinating tools:

- **UNIQUE, CHECK, and FOREIGN KEY** constraints in the DB.
- **Optimistic locking** with `@Version` in JPA/Hibernate.
- **Pessimistic locking** when row locks need to be held.
- **Transaction isolation** such as READ COMMITTED or SERIALIZABLE per DB.
- **Conditional UPDATE**, checking row count and bounded retries.

Disabling auto-commit addresses **atomicity**, not every race condition.

## 19. `SELECT FOR UPDATE` Must Sit Inside a Long-Enough Transaction

An SQL statement:

~~~sql
SELECT balance
FROM accounts
WHERE id = 1
FOR UPDATE;
~~~

locks the row according to database rules. If the connection has `autoCommit = true`, completing the statement ends its individual transaction; the lock may be released before the application computes and executes the next UPDATE statement.

~~~text
Unintended behavior:
  SELECT ... FOR UPDATE → auto-commit, lock released
  compute
  UPDATE ...            → different transaction
~~~

Better when business logic must hold the lock across multiple SQL statements:

~~~text
BEGIN TRANSACTION
  SELECT ... FOR UPDATE
  compute
  UPDATE ...
COMMIT
~~~

In JPA:

~~~java
Account account = em.find(
    Account.class,
    accountId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

There must be an active transaction and database locking support. References, getters, or a `Session` on its own will not hold locks without a transaction.

## 20. Overly Long Transactions Are Also Dangerous

Do not hold a transaction open while waiting for user confirmation or slow network tasks unnecessarily:

~~~text
BEGIN TRANSACTION
  read a few rows
  call external API taking 15 seconds
  wait for user input
  hold locks
  update DB
COMMIT
~~~

Long transactions can hold JDBC connections, locks, or snapshots too long, increasing contention, deadlocks, and reducing throughput.

Usually suitable design:

1. Perform pure Java input validation upfront if DB access is unnecessary.
2. Open the transaction right before manipulating data that requires consistency.
3. Perform related DB steps and required locking.
4. Commit or roll back decisively.
5. Close context/connection per framework lifecycle.

**A short transaction does not mean auto-committing each SQL statement.** It is a transaction free of unnecessary waits, yet wide enough to cover the atomic business unit.

## 21. External Side Effects Do Not Automatically Roll Back

Example:

~~~java
@Transactional
public void placeOrder(...) {
    orderRepository.save(...);
    emailSender.sendConfirmation(...);
    inventoryRepository.reserve(...); // Fails.
}
~~~

When the DB transaction rolls back, the email already sent **is not recalled**. An HTTP request or external message broker likewise does not participate in a JDBC transaction by default.

A common solution for emitting events after DB writes is the **transactional outbox**:

~~~text
Inside one DB transaction:
  INSERT orders
  INSERT order_items
  INSERT outbox_events
COMMIT

After commit:
  Worker reads outbox_events
  → sends message
  → retries on failure
~~~

Thus the intent to publish a message is saved atomically alongside the DB business data. To avoid duplicate processing on retries, the system needs idempotent consumers and appropriate delivery rules. Outbox does not automatically guarantee end-to-end "exactly once."

Nor does a single local database transaction span two distinct databases; distributed transactions/XA or orchestration/compensation must be evaluated separately.

## 22. Commit/Rollback Errors and State After Exceptions

In plain JDBC:

~~~java
connection.setAutoCommit(false);

try {
    performFirstStep(connection);
    performSecondStep(connection);
    connection.commit();
} catch (SQLException | RuntimeException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
}
~~~

Do not catch only `SQLException` if application logic can also throw runtime exceptions requiring rollback.

In resource-local JPA:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    performJpaWork(em);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

A failed transaction must be explicitly terminated; after a serious persistence error, close/discard the broken persistence context instead of reusing it as if nothing happened.

**Rollback does not revert Java variables:** if a `Product` object had its price changed and the transaction rolls back, the object may still hold the new price. To continue working with verified database state, reload it in a fresh context.

### If Commit Fails, Did the Database Definitely Roll Back?

If a network connection drops right as the client awaits the commit result, an **uncertain commit outcome** can occur—the client does not know whether the server committed. Never blindly retry creating an order or debiting money, as that risks creating duplicates. Use an idempotency key or unique request identifier for reconciliation.

## 23. Savepoints Do Not Create Independent Transactions

JDBC offers savepoints:

~~~java
connection.setAutoCommit(false);

Savepoint point = connection.setSavepoint("optional_step");

try {
    performOptionalStep(connection);
} catch (SQLException ex) {
    connection.rollback(point);
}

performRequiredStep(connection);
connection.commit();
~~~

`rollback(point)` undoes changes after the savepoint, yet the remainder still belongs to the **outer transaction**. If the outer transaction rolls back, all uncommitted changes are still cancelled.

Use savepoints only when business rules allow an optional step to fail while still committing the remaining steps. Savepoint support and post-error transaction handling depend on the driver/database.

When using Spring/JTA/Hibernate transaction managers, do not manipulate savepoints directly on a framework-managed JDBC `Connection`; use the corresponding nested/transaction API.

## 24. Read-Only Transactions Differ from Auto-Commit

JDBC provides:

~~~java
connection.setReadOnly(true);
~~~

Spring provides:

~~~java
@Transactional(readOnly = true)
public List<ProductDto> report() {
    // ...
}
~~~

Read-only is a **hint/mode interpreted by the framework and DB per configuration**, not a replacement for commit/rollback. A read-only transaction can still be needed when multiple SELECTs must see a consistent snapshot or require locking.

An application should never annotate a write method with `@Transactional(readOnly = true)` expecting entity modifications to commit normally. In Spring + Hibernate, read-only can affect flush mode and dirty checking depending on version/configuration.

Likewise, a connection with `autoCommit = true` **does not guarantee two consecutive SELECTs see the same data snapshot**. If a report requires consistency across multiple queries, inspect database transaction isolation.

## 25. DDL May Commit Differently from DML

Databases do not share uniform behavior for transactional DDL. Some DBMSs issue an implicit commit when executing `CREATE TABLE` or `ALTER TABLE`; PostgreSQL supports transactional DDL for many operations, though exceptions remain.

Therefore, never assume:

~~~text
setAutoCommit(false)
CREATE TABLE ...
INSERT ...
rollback()
~~~

will always drop the newly created table on every database. Schema management should rely on migration tools/DBA workflows and an understanding of DDL commit rules on the target DBMS.

The atomicity examples in this lesson focus mainly on business DML such as `INSERT`, `UPDATE`, and `DELETE`.

## 26. Auto-Commit Configuration in Hibernate Requires Extreme Caution

Hibernate has connection provider properties related to auto-commit. An advanced option:

~~~properties
hibernate.connection.provider_disables_autocommit=true
~~~

When enabled, Hibernate **trusts that the connection provider already supplies connections with auto-commit disabled**, and may skip certain mode-adjustment steps at transaction start.

**Never enable this if your pool/provider actually returns connections with `autoCommit = true`.** If configuration falsely asserts that state, SQL can auto-commit per statement even while ORM code believes it is inside a broader transaction. This is a **data correctness bug**, not merely a performance tweak.

Different Hibernate versions handle connection acquisition/auto-commit and setting names differently. With Spring Boot/HikariCP, keep the transaction manager and Hibernate consistently configured; optimize this flag only when you are certain of the connection provider's guarantee.

### Why Not Change Connection Settings Inside `Session.doWork`?

Code such as:

~~~java
session.doWork(
    connection -> connection.setAutoCommit(false)
);
~~~

is not a valid way to define transactions when a Hibernate `Session` already has a transaction coordinator. Interfering with the underlying JDBC `Connection` can desynchronize provider state from the transaction manager. Use `session.beginTransaction()` or the framework's transaction management instead.

## 27. Common Mistakes

| Symptom | Cause Worth Checking | Fix |
| --- | --- | --- |
| First step committed before next step failed | `autoCommit = true` or fragmented transactions | Place boundary around the business unit |
| `rollback()` did not undo earlier step | Earlier step already committed | Open transaction before the first step |
| Calling `commit()` when `autoCommit = true` fails | Mixing manual transaction API with auto-commit | Choose clear mode and owner |
| `@Transactional` creates no transaction | Self-invocation / proxy / configuration | Place boundary at entry point invoked through proxy |
| Exception caught yet DB still has data | Swallowed error, unsuitable rollback rule | Rethrow or mark rollback explicitly |
| Hibernate logs SQL UPDATE yet data is gone | Flush ran but transaction rolled back | Distinguish flush from commit |
| `SELECT FOR UPDATE` does not hold lock long enough | Statement auto-committed separately | Wrap read and update in one transaction |
| Connection returns to pool and next request fails | Connection state/transaction not properly ended | Let pool/manager own lifecycle |
| Using `REQUIRES_NEW` causes audit to commit alone | Propagation splits transaction | Choose based on business rules |
| Enabled `provider_disables_autocommit` yet SQL commits individually | Provider does not actually disable auto-commit | Fix pool configuration and flag |
| Flush/commit reports constraint violation | Schema rejects invalid change | Roll back and handle data/logic |
| Email sent then DB rolls back | Email lies outside JDBC transaction | Outbox / after-commit processing |
| Repeated read query sees different data | Unsuitable isolation/snapshot | Consider read-only transaction and isolation |
| Commit exception with unknown outcome | Connection dropped at commit boundary | Idempotency and status reconciliation |

Seeing SQL in logs **is not enough to confirm a commit completed**. Verify the transaction manager, boundaries, and final database state after commit or rollback.

### Observing Transactions During Development

Spring can log transaction activity:

~~~properties
logging.level.org.springframework.transaction=DEBUG
logging.level.org.hibernate.SQL=DEBUG
~~~

Exact logger names may vary by Spring/Hibernate version. Avoid enabling sensitive bind parameter logging in production; attach request/correlation IDs to SQL and transaction logs to trace a single workflow accurately.

## 28. Scenario for Verifying Atomicity

An order creation service runs:

~~~text
1. INSERT orders
2. INSERT order_items
3. UPDATE inventory
~~~

To confirm the boundary is truly right, force step 3 to **fail deliberately in a test environment**. After the exception is handled and the transaction ends, read the database using a fresh context/transaction to check:

- Is there any `orders` row from step 1?
- Are there any `order_items` rows from step 2?
- Was inventory partially deducted?
- Were FK/unique/check constraints preserved?

If the business requires all three steps to succeed, all uncommitted changes must roll back when step 3 fails.

A **unit test with mocked repositories** only verifies method calls; it does not prove JDBC connections, the transaction manager, and database rollback work. Testing atomicity requires integration tests with real database and transaction infrastructure.

This section describes verification methodology and does not require executing tests while authoring Markdown.

## 29. Scenario Exercises

**1. Do two consecutive `executeUpdate` calls automatically share one transaction?**

No. Sharing a transaction depends on connection auto-commit and the transaction owner. With `autoCommit = true`, each statement normally commits separately.

**2. A debit auto-committed, then the credit failed. Can calling `rollback()` save it?**

No, because the debit already committed. You need one transaction wrapping both from the start.

**3. Is `setAutoCommit(false)` followed by switching back to `true` without commit/rollback safe?**

No. Changing modes can commit the active transaction. End the transaction intentionally before restoring connection settings.

**4. If `em.flush()` runs with no exception, has data committed?**

Not necessarily. Flush may send SQL while the transaction can still roll back.

**5. A service method calls three repositories without `@Transactional`. Is there shared atomicity?**

Not guaranteed. You need a boundary at the business layer or appropriate transaction API.

**6. Why does `@Transactional` on a method called via `this` sometimes fail to take effect?**

In Spring proxy mode, internal calls bypass the transaction proxy so the interceptor may not open the expected transaction.

**7. Is a read-only transaction useful for two SELECTs?**

Possibly. When a consistent snapshot per DB isolation is required, a boundary for a group of read-only queries still matters.

**8. Can `SELECT ... FOR UPDATE` followed by an UPDATE in a separate statement hold locks when `autoCommit = true`?**

Do not expect it to. The first statement's lock may be released as soon as its auto-commit transaction ends.

**9. Does `@Transactional(REQUIRES_NEW)` inside an outer transaction always roll back when the outer rolls back?**

No. The inner transaction can commit independently when propagation works as designed.

**10. Why shouldn't you call `setAutoCommit(false)` directly inside a Spring JPA repository?**

Because the JDBC `Connection` is already managed by Hibernate/the transaction manager. Declare boundaries through the framework's transaction API.

**11. Does disabling auto-commit prevent all concurrency bugs?**

No. You still need isolation, locking, unique constraints, versioning, or conditional updates per business needs.

**12. Does a database rollback recall a sent email?**

No. Email is outside the local JDBC transaction; consider outbox and retries/reconciliation.

**13. Does modifying a single column with one standalone SQL statement strictly require a manual transaction?**

Not necessarily in plain JDBC; a single auto-commit statement can be fine if the entire operation is truly just that statement with no broader isolation/atomicity needs.

**14. Does enabling `hibernate.connection.provider_disables_autocommit=true` when the pool returns `autoCommit = true` connections cause problems?**

Yes. Hibernate may skip mode adjustments and statements will auto-commit unexpectedly. This is a data integrity risk.

## 30. Transaction Boundary Decision Process

~~~mermaid
flowchart TD
    A["Workflow needs database access"] --> B{"Must multiple operations succeed together?"}
    B -- "Yes" --> C["Choose one business transaction"]
    B -- "No" --> D{"Need snapshot or lock across multiple SQLs?"}
    D -- "Yes" --> C
    D -- "No" --> E["Standalone statement may fit; keep DB constraints"]
    C --> F{"Who manages the transaction?"}
    F -- "Plain JDBC" --> G["setAutoCommit(false), commit, rollback"]
    F -- "Resource-local JPA" --> H["EntityTransaction"]
    F -- "Native Hibernate" --> I["Session Transaction"]
    F -- "Spring / JTA" --> J["@Transactional / transaction manager"]
    G --> K["Verify isolation, rollback, and connection cleanup"]
    H --> K
    I --> K
    J --> K
    K --> L["Keep boundary just wide enough; test both failure and success"]
~~~

Each branch selects one **transaction manager owner**. Never mix `@Transactional`, manual `setAutoCommit(false)` on Hibernate's JDBC connection, and manual `commit()` outside the framework.

## 31. Summary

**JDBC auto-commit governs how SQL statements are confirmed on a `Connection`.** When auto-commit is enabled, each completed statement generally commits as its own transaction. Consecutive Java statements **do not automatically possess atomicity for the whole business operation**. When auto-commit is disabled, the application is responsible for explicit commit/rollback.

In JPA/Hibernate, **dirty checking** determines which managed entities changed, **flush** sends the necessary SQL, and **transaction commit/rollback** determines whether changes are confirmed or cancelled. Spring `@Transactional`, JPA `EntityTransaction`, or Hibernate `Transaction` must be used consistently with the active connection management mechanism.

Principles to remember:

1. **Choose transaction boundaries by business unit**, not merely per repository method or SQL statement.
2. **Auto-commit true can cause multi-step workflows to partially commit**.
3. **Auto-commit false is insufficient if rollback/exception handling is broken**.
4. **Switching auto-commit mode mid-transaction can trigger commit**, so finish the transaction before resetting the connection.
5. **A connection pool does not replace a transaction manager**.
6. **Flush is not commit**; emitted SQL can still roll back.
7. **Atomicity differs from isolation**; concurrency requires dedicated solutions.
8. **Avoid overly long transactions**, yet do not slice them so small that atomicity is lost.
9. **HTTP, emails, and messages do not automatically roll back** alongside the database.
10. **Verify with failure scenarios**, not merely successful SQL logs.

Only when you clearly define **where the transaction begins, which steps must commit together, who rolls back, and who manages the JDBC `Connection`**, can a JDBC/JPA/Hibernate application safeguard the consistency of an entire business operation rather than just individual SQL statements.
