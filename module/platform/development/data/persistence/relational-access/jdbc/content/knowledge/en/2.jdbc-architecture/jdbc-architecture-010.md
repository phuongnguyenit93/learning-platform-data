# Setting Boundaries Between Data Access and Business Logic in JDBC

## 1. Architectural Problem: Who Decides *What to Do*, Who Decides *How to Store It*?

**JDBC (Java Database Connectivity)** is Java's API for working with relational databases: acquiring a `Connection`, executing SQL, reading `ResultSet`, and managing transactions. JDBC provides the technical tools, yet it does not dictate how source code should be split into classes. In the **JDBC Architecture** chapter, an essential boundary separates:

- **Business logic:** system rules, such as transfer amounts must be positive, the user is authorized to act, source and destination accounts must differ, and which steps must succeed together.
- **Data access layer:** how read/write requests become SQL statements, parameter binding, mapping data rows back to Java objects, checking affected row counts, and managing statement resources.

For example, a request to "transfer 200,000 VND from account A to B" involves two sets of decisions:

| Question | Layer That Should Be Responsible |
| --- | --- |
| Is a negative, zero, or self-transfer amount valid? | **Service / business logic** |
| Must the debit and credit occur in the same transaction? | **Service / business orchestration** |
| Which SQL updates the `balance` column? | **DAO / repository** |
| How is `PreparedStatement.setBigDecimal` called? | **DAO / repository** |
| If zero rows were debited, what does that mean in business terms? | DAO reports result; **service interprets** it into an appropriate business error |
| When to `commit()` or `rollback()` both steps? | **Transaction-owning layer** (service or transaction manager) |

The goal is that changing a business rule does not force rewriting `ResultSet` reading code, and changing tables/SQL does not spill across ordering, payment, or user-handling logic.

## 2. Layered Diagram: Controller → Service → DAO → Database

A simple Java application can follow this flow:

~~~mermaid
flowchart TD
    A["Controller / API / CLI"] -->|"Request, input DTO"| B["Application Service"]
    B -->|"Invoke business data operations"| C["DAO / Repository"]
    C -->|"JDBC: PreparedStatement, ResultSet"| D[("Relational database")]
    D --> C
    C -->|"Result records/objects"| B
    B -->|"Business result or error"| A
~~~

The **controller or API adapter** receives HTTP inputs and handles validation/response formatting per the transport layer's conventions. The **service** applies business rules to orchestrate one or more DAOs. The **DAO** knows storage structure and JDBC operations. The **database** executes SQL and enforces constraints and transaction properties per the DBMS.

This is a *responsibility* diagram, not a mandate that every program have exactly three classes or one DAO per table. Small programs can consolidate parts, as long as the boundary between **business decisions** and **JDBC details** remains clear.

### Are DAO and Repository Different?

- **DAO (Data Access Object)** typically describes a set of data-manipulation methods closer to tables and queries, such as `findById`, `insert`, and `updateBalance`.
- **Repository** is typically modeled around domain concepts, such as `AccountRepository`, and may completely hide the underlying storage mechanism behind an interface.

In practice, the two names are sometimes used interchangeably. Naming does not determine design quality; **method contracts and dependency direction** determine whether business logic gets mixed with data access.

## 3. Signs of Misplaced Boundaries

Look at the method below:

~~~java
// Anti-pattern to avoid: mixing business logic and JDBC in one method.
public void transfer(Connection connection, long fromId, long toId,
                     BigDecimal amount) throws SQLException {
    if (amount.signum() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    try (PreparedStatement debit = connection.prepareStatement(
            "UPDATE account SET balance = balance - ? WHERE id = ?")) {
        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromId);
        debit.executeUpdate();
    }

    // Continue checking business rules, crediting, deciding commit...
}
~~~

This snippet does not enforce all transfer rules and is prone to missing row-count, balance, or transaction checks. More importantly, when services directly contain many `PreparedStatement`s, SQL, and data mapping, schema changes force edits inside business orchestration classes.

Common warning signs:

1. **Controller contains SQL**: changing a URL or API requires reading/editing an `UPDATE`.
2. **DAO dictates full business workflows**: a single DAO sends emails, calculates promotions, calls payments, and decides business exceptions.
3. **DAO opens and commits connections per step**: the service cannot combine two updates into one shared transaction.
4. **Service depends on `ResultSet`**: business code must know column names and keep connections open.
5. **One method iterates a cursor while building HTTP responses**: database errors, mapping, and user transport become tightly coupled.

Proper boundaries let these parts evolve relatively independently and make them easier to test.

## 4. Designing the Contract Between Service and Data Layer

Instead of returning `ResultSet` outside a DAO, return **mapped data objects** or simple values with clear meaning:

~~~java
// Java 16+ record; can be replaced with a POJO in older Java projects.
public record Account(long id, BigDecimal balance) {}

public interface AccountReader {
    Optional<Account> findById(long id);
}
~~~

A service using `Optional<Account>` or `Account` does not need to know column names in `ResultSet`. If data access needs to report failures, the contract should standardize how technical errors (`SQLException`, network errors, timeouts...) translate into data-layer exceptions or business errors at the appropriate layer.

Suggested boundary examples:

| Input / Output | Benefit |
| --- | --- |
| `findById(id) -> Optional<Account>` | Clearly distinguishes presence/absence; prevents `ResultSet` from leaking out. |
| `debitIfEnough(id, amount) -> int` | DAO reports **updated row count**; service interprets the outcome in business terms. |
| `create(order) -> OrderId` | Isolates generated keys / insert details. |
| `listByCustomer(customerId) -> List<Order>` | Converts multi-row results into a Java collection; returns data usable after JDBC closes. |

Contracts do not need to mirror individual SQL statements one-to-one. For instance, `debitIfEnough` can be a valid DAO method even though the underlying `UPDATE` includes `balance >= ?`: that condition performs the debit **atomically in the database**, reducing race risks under concurrent balance updates. Whether to allow the transfer remains the service's decision based on the result.

### Choosing Types That Cross the Boundary

Prefer self-contained Java types such as `long`, `BigDecimal`, `String`, `record`, `List<...>`, `Optional<...>`, or domain types. Be cautious when passing outside a DAO:

- `ResultSet`, `Statement`: depend on open JDBC cursors and resources.
- `Connection`: an infrastructure detail; if it appears in a service, the service must understand its lifecycle and transactions.
- Column name strings, column indices, SQL strings: couple business logic directly to the schema.

Passing `Connection` through a service is not always forbidden. When **managing transactions with plain JDBC**, it can be a pragmatic choice. However, recognize it as a technical dependency and confine it to the transaction-coordinating layer.

## 5. Java Example: Service Orchestrates, DAO Handles SQL

Suppose the account table has this structure:

~~~sql
CREATE TABLE account (
    id      BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL,
    CONSTRAINT account_balance_nonnegative CHECK (balance >= 0)
);
~~~

The example uses `javax.sql.DataSource` and standard JDBC. The classes below can live in separate Java files in the same package. To focus on layer boundaries, the example omits user authentication or off-database payments.

### 5.1. DAO Only Performs Data Operations

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class AccountDao {
    // The balance >= ? condition is checked atomically with the update.
    // 0 rows: account missing or insufficient balance at UPDATE time.
    public int debitIfEnough(Connection c, long id, BigDecimal amount)
            throws SQLException {
        String sql = "UPDATE account SET balance = balance - ? "
                   + "WHERE id = ? AND balance >= ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    // 0 rows: destination account does not exist.
    public int credit(Connection c, long id, BigDecimal amount)
            throws SQLException {
        String sql = "UPDATE account SET balance = balance + ? WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }
}
~~~

The DAO knows only SQL and parameter binding. It **does not call** `dataSource.getConnection()`, `commit()`, `rollback()`, or `Connection.close()` because in this example, operations can belong to the same transaction managed by the service. The DAO closes only the `PreparedStatement`s it creates.

Returning `int` instead of throwing an "insufficient funds" exception directly lets the service decide how to interpret the outcome. If other calls have distinct semantics, a dedicated result type can make the contract even clearer.

### 5.2. Service Defines Rules and Transaction Boundaries

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;
    private final AccountDao accountDao;

    public TransferService(DataSource dataSource, AccountDao accountDao) {
        this.dataSource = dataSource;
        this.accountDao = accountDao;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        // Business rules live in the service, not in SQL/JDBC.
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }
        if (fromId == toId) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must differ");
        }

        // One Connection is used throughout the entire transaction.
        try (Connection c = dataSource.getConnection()) {
            // Assumes the pool returns a clean Connection with autoCommit enabled.
            if (!c.getAutoCommit()) {
                throw new SQLException(
                        "Expected a fresh connection with autoCommit enabled");
            }
            c.setAutoCommit(false);
            boolean finished = false;

            try {
                int debited = accountDao.debitIfEnough(c, fromId, amount);
                if (debited != 1) {
                    throw new IllegalStateException(
                            "Source account does not exist or has insufficient funds");
                }

                int credited = accountDao.credit(c, toId, amount);
                if (credited != 1) {
                    throw new IllegalStateException(
                            "Destination account does not exist");
                }

                c.commit();
                finished = true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                    finished = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Only re-enable autoCommit once the transaction has ended.
                // If rollback fails, avoid an implicit commit when toggling modes.
                if (finished) {
                    c.setAutoCommit(true);
                }
            }
        }
    }
}
~~~

**Actual flow** when calling `transfer(1, 2, new BigDecimal("200000.00"))`:

1. Service validates amount and both accounts.
2. Service acquires **one `Connection`** and disables `autoCommit`.
3. Service calls `AccountDao.debitIfEnough(c, ...)` then `AccountDao.credit(c, ...)` with **the same object `c`**.
4. DAO manages each SQL statement's `PreparedStatement` and returns affected row counts.
5. Service decides to `commit()` if both succeed; on error, attempts `rollback()`.
6. Once the transaction ends, service restores `autoCommit` and closes/returns the connection via `try-with-resources`.

If the debit ran yet the destination account does not exist, the service throws an exception and triggers rollback. Uncommitted changes on that connection are undone if rollback succeeds.

**Limitations of the example:** `DataSource` must return a valid, clean connection free of externally managed transactions. Recovering broken connections or transactions in an indeterminate state belongs to the connection pool policy; do not return such a connection to service if the driver/pool cannot guarantee its state. When `commit()` fails due to network loss, the commit result may be indeterminate; monetary workflows also need idempotency safeguards and proper concurrency control.

### 5.3. Controller Does Not Write SQL

For the HTTP controller layer (conceptual code):

~~~java
// HTTP handling omitted to illustrate responsibility.
void handleTransfer(long fromId, long toId, BigDecimal amount)
        throws SQLException {
    transferService.transfer(fromId, toId, amount);
    // HTTP layer chooses appropriate status code/message.
}
~~~

The controller knows nothing of the `UPDATE` statement, receives no `ResultSet`, and never decides `commit/rollback`. It only accepts input, invokes the service, and translates outcomes/errors into the transport format.

## 6. Connection Ownership: Transaction Boundaries Cross DAOs

This is the easiest mistake to make in plain JDBC. **A local JDBC transaction is tied to a `Connection`**, not to a service name, DAO name, or HTTP call.

If you write:

~~~java
class AccountDaoWrong {
    private final DataSource dataSource;

    AccountDaoWrong(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void debit(/* ... */) throws SQLException {
        try (Connection c1 = dataSource.getConnection()) {
            // UPDATE source account on c1
        }
    }

    void credit(/* ... */) throws SQLException {
        try (Connection c2 = dataSource.getConnection()) {
            // UPDATE destination account on c2
        }
    }
}
~~~

then the two methods can use two different connections. `c1.rollback()` cannot undo data already committed on `c2`. Even though both use the same `DataSource` and same DBMS, that **does not create** a shared transaction.

Common coordination patterns:

| Design Approach | Transaction Sharing Mechanism | Notes |
| --- | --- | --- |
| **Plain JDBC, passing `Connection`** | Service acquires `Connection` and passes it to DAOs | Simple, explicit; service sees part of the JDBC API. |
| **Transaction manager / Unit of Work** | Transaction coordinator provides context; repositories use managed connections | Reduces JDBC footprint in services; requires consistent config and conventions. |
| **Frameworks like Spring + `@Transactional`** | Transaction manager holds connection/resource in transaction context and data access components join it | Must use the right transaction manager and data access APIs; manually acquiring an unmanaged connection can bypass the transaction. |

In the **plain JDBC** approach in Section 5, the service owns `Connection` because it owns the business boundary. Another architectural option puts opening/closing connections and `commit/rollback` into a dedicated `TransactionRunner` class. The service then passes *the atomic business action* to the transaction runner, while DAOs receive the same connection within that context. This adds an abstraction and pays off when multiple services repeat transaction boilerplate.

Never "fix" a system using a transaction manager by having a DAO call `commit()` itself: doing so can terminate the transaction before the service completes remaining business steps.

## 7. Error-Handling Boundary: Technical vs. Business

`SQLException` represents an error when JDBC works with SQL or the database. It may contain `SQLState`, vendor error codes, or chained exceptions. By contrast, "insufficient funds," "order already locked," and "customer unauthorized" are **business meanings**.

A sensible division:

| Situation | What Does the DAO Know? | What Does the Service Decide? |
| --- | --- | --- |
| `UPDATE` returns 0 rows | No row matched the condition when SQL ran | Does this mean "not found," "insufficient balance," or a business conflict? |
| Unique key violation | DBMS returned the corresponding error code/constraint | Should we report "code already exists" or treat it as a duplicate-handling outcome? |
| Database connection lost | Driver threw `SQLException` | Which business step failed; can it be safely retried? |
| Input has `amount <= 0` | No need to hit the DB | Reject request before calling DAO. |

You can write a **data access error adapter** to normalize database errors into `DataAccessException`, while services use business exceptions such as `InsufficientFundsException`. Avoid catching every `SQLException` and blindly treating it as a business error: timeouts, driver failures, and constraint violations have different remedies.

In educational JDBC examples, services declare `throws SQLException` to keep technical control flow transparent. In larger layered architectures, it is usually better to shield public business APIs from JDBC exception types via a suitable translator, preserving the root cause for diagnostics.

Never "swallow errors" like this:

~~~java
// Avoid: causes business layer to mistake an SQL failure for empty data.
try {
    return loadAccounts();
} catch (SQLException error) {
    return java.util.List.of();
}
~~~

An empty list is a **valid query result** and means something completely different from a database access failure. Conflating the two creates hard-to-find business bugs.

## 8. Testing Boundaries: Testing Service and DAO by Responsibility

Separating layers produces two complementary test types:

**Service tests (unit tests):** pass a fake `AccountDao` or an `AccountStore` interface with controlled behavior. Verify rules such as "negative amount rejected before calling data layer," "0 updated rows produces business error," or "when step two fails, transaction runner is asked to roll back." If the service still owns `Connection` directly, also substitute `DataSource/Connection` with test doubles or extract transaction logic for cleaner testing.

**DAO tests (integration tests):** use an appropriate test DBMS to verify SQL, column names, constraints, `ResultSet` mapping, `NULL` values, updated row counts, and behavior under concurrent transactions. Run against the same DBMS product as production whenever possible, since SQL syntax, isolation, and drivers differ.

**Transaction tests:** seed two accounts, force the second operation to fail, verify neither balance changed after rollback; then test both succeeding and verify total balance is preserved. This tests *the full service + DAO + database flow*, which cannot be proven solely by a unit test mocking `PreparedStatement`.

Testing diagram:

~~~mermaid
flowchart LR
    U["Unit test: service rules"] --> S["Service"]
    I["Integration test: SQL and mapping"] --> D["DAO"]
    E["Integration test: business + rollback"] --> S
    S --> D
    D --> DB[("Test database")]
~~~

## 9. Design Scenarios and Choices

### 9.1. A Simple SELECT

For "find product by ID," a repository `findById()` method may borrow and close its own connection if used **standalone** without needing to join a larger transaction. If it must be callable inside a service-managed transaction, the design needs a way to share connections or transaction context; mixing the two approaches ad hoc blurs boundaries.

### 9.2. Multiple Write Operations That Must Succeed Together

For "create order and deduct inventory," the service must own a single transaction boundary spanning both `OrderDao` and `InventoryDao`. Neither DAO may commit independently before the service validates all business conditions.

### 9.3. External APIs Outside the Database

If a workflow inserts an order, calls a payment gateway, and sends an email, JDBC rollback **cannot undo** an already-sent API request or dispatched email. Layer separation helps identify which actions are SQL within the same DB and which need separate coordination patterns (outbox, saga, idempotency, compensating actions...). Avoid holding a DB transaction open while waiting on a slow network service when a better design exists.

### 9.4. Should Complex Logic Live in SQL Statements?

Some conditions belong **directly in SQL** to preserve atomicity, such as `UPDATE ... WHERE balance >= ?`. Some rules must be enforced by database constraints, such as `CHECK (balance >= 0)`, `UNIQUE`, and foreign keys. This does not contradict the service owning business rules: **the service defines rules and orchestrates**, while the DAO/DBMS implements operations so data stays consistent under concurrent access.

Do not insist on moving every check into Java `if` statements. For example, "read balance first, check in Java, then update later" creates race conditions under concurrent connections; atomic SQL, proper locking/isolation, or concurrency control strategies are required.

## 10. Checklist for Reviewing Your JDBC Design

- **Controller/API:** Does it only translate requests and responses, avoiding SQL and transaction decisions?
- **Service:** Can you read business methods without understanding individual SQL statements or column names?
- **DAO/repository:** Is it responsible for creating `PreparedStatement`, binding parameters, mapping `ResultSet`, and closing statement resources?
- **Contracts:** Does the DAO return meaningful objects/values and separate data errors from "not found"?
- **Transactions:** Does an atomic operation use **the exact same `Connection` or transaction manager**, with only one owner of `commit/rollback`?
- **Resources:** Does whoever opens the connection close/return it on time? Does whoever creates `Statement`/`ResultSet` clean them up?
- **Concurrency:** Are critical checks protected by appropriate SQL/constraints/isolation?
- **Testing:** Can service rules, DAO SQL, and an integration rollback case each be tested?

**Conclusion:** in JDBC architecture, **the service answers "what business outcome is needed and how steps combine"**, while **the DAO/repository answers "how data is read/written using JDBC"**. Consistent boundaries give SQL, error handling, connection lifecycles, and transactions clear owners, making the application easier to change and test.
