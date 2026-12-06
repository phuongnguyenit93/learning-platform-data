# Distinguishing DAO, Repository, and Business Service Layers

## 1. Three concepts participating in data access, but with different responsibilities

In a Java application using **JDBC**, a business request may need to read multiple tables, update multiple rows, and complete within a single transaction. If all SQL statements, `ResultSet` loops, business checks, and `commit()` calls are placed inside the controller, the code becomes hard to test, hard to reuse, and prone to transaction boundary errors.

Three concepts are commonly used to organize the code:

- **DAO (*Data Access Object*)**: focuses on **how** data is read from or written to the storage source, such as SQL, `PreparedStatement`, `ResultSet`, and row mapping.
- **Repository**: provides a **domain-language interface** for retrieving and persisting objects/aggregates; the JDBC part can **delegate to a DAO** or execute queries itself.
- **Business service layer (*service*)**: orchestrates **what needs to be done** for a use case, checks business conditions, coordinates repositories, and defines transaction boundaries.

Example use case of transferring 25.00 from account A to B:

```text
HTTP Controller
    |
    v
TransferService.transfer(A, B, 25.00)  <- use case, business rules
    |
    v
TransactionRunner / Unit of Work       <- single Connection, commit/rollback
    |
    v
AccountRepository                      <- domain language: debit, credit
    |
    v
JdbcAccountRepository + AccountDao     <- SQL, parameter binding, row mapping
    |
    v
DataSource -> Connection -> Database
```

**This is an intentional way of organizing code, not a rule forcing every project to have all three separate layers.** A small CRUD application can certainly use a DAO directly with a service; in many projects, a `JdbcAccountRepository` class **is the DAO in a broader sense**. The value of layering lies in **responsibility boundaries**, not in the number of interfaces or classes.

## 2. Quick comparison

| Criterion | DAO | Repository | Business Service |
| --- | --- | --- | --- |
| Question answered | "What technique reads/writes the data?" | "Which domain objects should be found/saved?" | "What steps must this use case perform?" |
| Typical API language | `selectById`, `insertRow`, `updateBalance` | `findAccountById`, `debitIfEnough`, `save` | `transferMoney`, `placeOrder`, `reserveStock` |
| JDBC dependency | Usually **yes** | Interface may have **none**; JDBC adapter does | Should be hidden behind a transaction abstraction when needed |
| Primary concern | SQL, binding, mapping, updated row counts | Identity, domain-driven retrieval, aggregates | Rules and operation ordering, outcomes, transactions |
| Does it manage transactions? | Usually **does not own** multi-step transactions | Usually **participates** in a transaction coordinated above | Defines the business boundary that requires atomicity |
| Suitable testing | Integration test with a real DBMS/driver | Contract test, adapter and mapping tests | Use-case unit tests; plus transaction integration tests |
| Common pitfalls | Embedding business rules arbitrarily in mappers/SQL | Becoming a pass-through layer with no added value | Writing SQL directly or calling multiple DAOs that each self-commit |

This definition is a **useful architectural convention**, not a JDBC class hierarchy: the standard `java.sql` library has no `Dao`, `Repository`, or `BusinessService` interface. JDBC provides `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and transaction APIs; the application defines the remaining layers itself.

## 3. DAO: keeping SQL and data mapping close to the storage source

A DAO should encapsulate infrastructure details that the business layer does not need to know:

1. SQL statements and table/column names.
2. Binding parameters via `PreparedStatement.setXxx(...)`, never concatenating input data into SQL.
3. Reading `ResultSet.getXxx(...)`, handling SQL `NULL`, and converting types (such as `DECIMAL` to `BigDecimal`).
4. Checking that `executeUpdate()` affected the expected number of rows.
5. Closing `PreparedStatement`/`ResultSet` promptly and reporting `SQLException` with context.

Example DAO for reading an account:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public final class AccountDao {
    public Optional<Account> findById(
            Connection connection, long accountId) throws SQLException {
        String sql = """
                SELECT account_id, balance
                FROM accounts
                WHERE account_id = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, accountId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Account(
                        rs.getLong("account_id"),
                        rs.getBigDecimal("balance")));
            }
        }
    }

    public int debitIfEnough(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    public int credit(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            return ps.executeUpdate();
        }
    }
}
```

The code above intentionally **receives `Connection` from outside**, rather than calling `dataSource.getConnection()` inside each method. That allows the orchestration layer to use **the same connection** across multiple DAO calls within one transaction. The DAO only closes the resources **it creates**—`PreparedStatement` and `ResultSet`—and **does not close the connection owned by the caller**.

The `Account` type will be declared in Section 8. The DAO returns `Optional.empty()` when no row exists and `int` from `executeUpdate()` so upper layers can distinguish a successful update from "missing account or insufficient balance."

**Do not let the DAO decide "if balance is insufficient, send a rejection email"**: that is not a data access responsibility. Conversely, checking `balance >= ?` **inside the UPDATE statement** is reasonable to protect atomicity against concurrent updates. The boundary between data-protecting SQL logic and business rules is explained in Section 11.

## 4. Repository: a domain-model perspective

A Repository typically uses names and objects reflecting the **domain**, not the physical database structure. In the spirit of Domain-Driven Design (DDD), it can provide the feel of operating over a collection of aggregates: finding, adding, saving, and removing objects according to defined rules.

Example:

```java
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.Optional;

public interface AccountRepository {
    Optional<Account> findById(long id) throws SQLException;

    boolean debitIfEnough(long id, BigDecimal amount)
            throws SQLException;

    boolean credit(long id, BigDecimal amount)
            throws SQLException;
}
```

In this JDBC learning example, `AccountRepository` keeps `throws SQLException` so learners can see JDBC errors propagating through the calling layer. In a more infrastructure-independent domain design, it can be replaced with an **application-defined persistence exception**, preserving `SQLException` as the cause in the adapter layer. Services and the domain do not necessarily need to import `java.sql`.

A JDBC implementation:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Optional;

public final class JdbcAccountRepository implements AccountRepository {
    private final Connection connection;
    private final AccountDao dao;

    public JdbcAccountRepository(
            Connection connection, AccountDao dao) {
        this.connection = connection;
        this.dao = dao;
    }

    @Override
    public Optional<Account> findById(long id) throws SQLException {
        return dao.findById(connection, id);
    }

    @Override
    public boolean debitIfEnough(long id, BigDecimal amount)
            throws SQLException {
        return dao.debitIfEnough(connection, id, amount) == 1;
    }

    @Override
    public boolean credit(long id, BigDecimal amount)
            throws SQLException {
        return dao.credit(connection, id, amount) == 1;
    }
}
```

In this example:

- **The DAO** knows the `UPDATE accounts SET balance ...` statement and how to count affected rows.
- **The Repository** knows the domain-meaningful operation **debit when balance is sufficient**; it translates the technical `int` result into a `boolean` for the use case.
- **The Service** in Section 8 decides when to debit and credit, and whether to abort the entire operation if one step fails.

A Repository **does not have to** sit on top of a separate DAO class. In a small project, you can write SQL directly inside `JdbcAccountRepository` and omit the intermediate `AccountDao`. Split them only when doing so genuinely helps isolate mapping/SQL, reuse code, or improve testability.

### Repository is different from "one CRUD class per table"

An `Order` aggregate may span the `orders`, `order_lines`, and `order_addresses` tables. `OrderRepository.findById(orderId)` can load **the entire aggregate** to enforce order invariants, even if it requires multiple SQL queries and multiple row mappers underneath.

Conversely, a revenue reporting screen may only need a `RevenueSummary` projection from several tables. You do not need to turn a projection into an aggregate or cram every reporting query into a domain repository. A dedicated `ReportDao` or read-only **query service** can be much clearer.

Do not confuse the **Repository pattern** with using a framework's `@Repository` annotation or an ORM's auto-generated repository interface. Those technologies have their own conventions; **plain JDBC requires no framework** to apply the pattern.

## 5. Service: where a use case is orchestrated

A business service (especially an **application service**) should accept a meaningful request, validate use-case-level preconditions, and orchestrate the required operations.

Example `TransferService.transfer(source, destination, amount)`:

1. Validate that both accounts are valid and distinct, and that the amount is positive with the proper precision/scale.
2. Request debiting the source account **if the balance is sufficient**.
3. If the debit succeeds, credit that exact amount to the destination account.
4. Ensure **both updates form a single atomic unit** or neither is persisted.
5. Translate the outcome into an appropriate business result or exception.

**The service should not need to know** the `balance` column name, `?` parameter positions, or how to call `ResultSet.next()`. When manual JDBC transactions are needed, a `TransactionRunner` / *Unit of Work* object can handle `Connection.commit/rollback` on behalf of the service.

Further distinction:

| Component Type | Role | Example |
| --- | --- | --- |
| **Application service** | Orchestrates use cases, transactions, repositories, and external systems | `TransferService.transfer(...)` |
| **Domain service** | Expresses a domain rule that does not naturally belong to a single entity/aggregate | `TransferFeePolicy.calculate(...)` |
| **Infrastructure service** | Provides technical operations such as email, files, clock, or event publishing | `SmtpNotificationSender` |

Not every application needs all three service types. A fee calculation rule that is just a pure computation can live in a domain class; a controller should not double as a transaction service merely to reduce class count.

## 6. `Connection` ownership and transaction boundaries

This is what drives how DAO, Repository, and Service are separated in **JDBC**.

**Error-prone design:**

```java
// AccountDao opens its own Connection in each method:
accountDao.debit(sourceId, amount);  // autoCommit: already committed
accountDao.credit(targetId, amount); // fails here!
```

If the first statement commits independently while the second fails, money has been debited without being credited. Having `try-with-resources` inside each DAO does not fix the atomicity bug.

**Proper design:**

```text
One money transfer use case
    -> borrow one Connection
    -> setAutoCommit(false)
    -> call debit DAO/Repository on that Connection
    -> call credit DAO/Repository on that Connection
    -> if both succeed: COMMIT
    -> if error before COMMIT: attempt ROLLBACK
    -> close statements/result sets and return Connection to pool
```

Whoever **opens** a connection must clearly determine who **closes** it. When a DAO receives a connection provided by an upper layer, the DAO does not call `close()` on that connection. Once a transaction scope ends, a repository bound to that connection **should not be retained for calls in another request**.

In an application using a framework transaction manager, let the framework own commit/rollback boundaries; do not open a new connection inside a repository and break the transaction the framework is managing.

## 7. Sample model: account data and money transfer logic

To see the distinction clearly, we build a standalone JDBC example with **PostgreSQL** and **Java 17+**. The SQL below is fairly standard across relational DBMSs, though DDL/driver syntax may need adjustments per system.

### 7.1. Schema and sample data

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_accounts_balance CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 100.00), (2, 50.00);
```

Initial balances:

| Account | Balance |
| --- | ---: |
| `1` | 100.00 |
| `2` | 50.00 |

If transferring `25.00` from account 1 to account 2 succeeds, the balances must become **75.00** and **75.00**, respectively. If the destination account does not exist, the earlier debit step must also be rolled back.

### 7.2. Domain model

File `Account.java`:

```java
import java.math.BigDecimal;

public record Account(long id, BigDecimal balance) {}
```

`Account` only models a simple domain value; it **has no knowledge of** JDBC, `PreparedStatement`, or table names. In a larger system, the domain object can have methods enforcing invariants, a `Money` type holding currency, a version for optimistic locking, and specific balance adjustment rules.

### 7.3. DAO and Repository

We use `AccountDao` from Section 3 and `AccountRepository`/`JdbcAccountRepository` from Section 4. Every DAO method accepts a `Connection` from the caller, allowing the service to use them inside **one transaction**.

Operations are divided as follows:

| Method | Class responsible for SQL | Class providing business API |
| --- | --- | --- |
| Read account | `AccountDao.findById(connection,id)` | `AccountRepository.findById(id)` |
| Debit if sufficient | `AccountDao.debitIfEnough(connection,id,amount)` | `AccountRepository.debitIfEnough(id,amount)` |
| Credit account | `AccountDao.credit(connection,id,amount)` | `AccountRepository.credit(id,amount)` |

The critical business detail here is **checking the row count**: `UPDATE ... WHERE balance >= ?` returning `1` means one account was updated; returning `0` means the account does not exist or has insufficient balance. Do not try to distinguish the two causes solely from `executeUpdate()` if the SQL has not provided enough information; if more detailed error reporting is needed, use a dedicated query or error model.

## 8. Complete example: a service that writes no SQL

We add a small abstraction so the service can coordinate transactions **without calling `Connection.commit()` itself**.

### 8.1. Interface for running a use case in a transaction

File `AccountTransaction.java`:

```java
import java.sql.SQLException;

public interface AccountTransaction {
    @FunctionalInterface
    interface Work<T> {
        T apply(AccountRepository repository) throws SQLException;
    }

    <T> T run(Work<T> work) throws SQLException;
}
```

This contract supplies an `AccountRepository` **already bound to the current transaction's connection**. In complex use cases requiring multiple repositories, the callback parameter can be changed to a `UnitOfWork` exposing `accounts()`, `orders()`, `reservations()`, etc.—all sharing the same transaction.

### 8.2. Implementing `AccountTransaction` with JDBC

File `JdbcAccountTransaction.java`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcAccountTransaction implements AccountTransaction {
    private final DataSource dataSource;
    private final AccountDao dao = new AccountDao();

    public JdbcAccountTransaction(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public <T> T run(Work<T> work) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();

            if (!originalAutoCommit) {
                throw new SQLException(
                        "Example requires a Connection without an active transaction");
            }
            connection.setAutoCommit(false);

            boolean commitInvoked = false;
            boolean transactionEnded = false;
            Throwable originalFailure = null;

            try {
                AccountRepository accounts =
                        new JdbcAccountRepository(connection, dao);
                T result = work.apply(accounts);

                // Commit has been entered: if no response arrives,
                // do NOT assume the prior transaction rolled back.
                commitInvoked = true;
                connection.commit();
                transactionEnded = true;
                return result;
            } catch (SQLException | RuntimeException | Error failure) {
                originalFailure = failure;

                if (!commitInvoked) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                // Only restore autoCommit when the transaction is confirmed
                // to have ended via commit/rollback.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Key points to understand:

- `DataSource` belongs to the application lifecycle; the transaction runner only **borrows** a `Connection`.
- `AccountRepository` is created **inside** the transaction and used only within the callback. The DAO opens no extra connections.
- If the service throws **before calling commit**, the runner attempts `rollback()`; if rollback fails, the original exception carries the secondary error via `addSuppressed`.
- If `commit()` is invoked and then throws `SQLException`, the outcome may be **unknown**. The runner must not claim rollback succeeded or retry automatically.
- `close()` on the handle is guaranteed by `try-with-resources`, even when the transaction fails. With a connection pool, whether the physical connection is evicted on severe errors depends on the driver and pool.

**Example boundary:** The runner illustrates how to manage transactions in plain JDBC; it does not yet provide full policies for *commit outcome unknown*, connection eviction, timeouts, nested transactions, savepoints, or idempotent retries. If `commit()` succeeded but resetting attributes or `close()` fails, the caller may still receive a `SQLException` even though the data committed. Production systems need to track **transaction phase** information to avoid treating every exception from the runner as "not persisted" and blindly retrying.

### 8.3. Business service

File `TransferService.java`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.SQLException;

public final class TransferService {
    private final AccountTransaction transaction;

    public TransferService(AccountTransaction transaction) {
        this.transaction = transaction;
    }

    public void transfer(
            long sourceId, long destinationId, BigDecimal rawAmount)
            throws SQLException {

        if (sourceId <= 0 || destinationId <= 0
                || sourceId == destinationId
                || rawAmount == null || rawAmount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid transfer details");
        }

        // Do not use double for money; require exactly two decimal
        // places and reject values needing rounding.
        BigDecimal amount =
                rawAmount.setScale(2, RoundingMode.UNNECESSARY);

        transaction.run(accounts -> {
            if (!accounts.debitIfEnough(sourceId, amount)) {
                throw new IllegalStateException(
                        "Source account does not exist or has insufficient funds");
            }
            if (!accounts.credit(destinationId, amount)) {
                throw new IllegalStateException(
                        "Destination account does not exist");
            }
            return null;
        });
    }
}
```

The service knows the **business rule: debit first, credit second, and make both atomic**. It does not know SQL `UPDATE`, does not read `ResultSet` directly, and makes no `Connection.rollback()` calls because the transaction runner handles that part.

In a real financial system, you would also need currency rules, amount limits, authorization, transaction ledgers, duplicate-submission protection via request IDs, deadlock handling, and reconciliation when commit outcome is unknown. This example **only aims to explain responsibilities across layers** and should not be used verbatim as a production money-transfer system.

### 8.4. Wiring the components

```java
import java.math.BigDecimal;
import javax.sql.DataSource;

// Assume dataSource is connected to PostgreSQL and schema is created.
AccountTransaction transaction =
        new JdbcAccountTransaction(dataSource);
TransferService service = new TransferService(transaction);

service.transfer(1L, 2L, new BigDecimal("25.00"));
// accounts(1) = 75.00; accounts(2) = 75.00.
```

The example demonstrates **dependency direction**: `TransferService` only knows `AccountTransaction` and `AccountRepository` at the contract level; using `PostgreSQL`, `DataSource`, `Connection`, and `PreparedStatement` resides in the JDBC adapter.

## 9. Failure scenarios and why transactions belong to the service scope

| Scenario | What happens | Expected outcome |
| --- | --- | --- |
| Transfer `25.00` from 1 to 2 | Both debit and credit affect one row | Both commit; total funds unchanged |
| Transfer `200.00` when source has 100.00 | `debitIfEnough` returns `false` | Service reports error, transaction rolls back |
| Destination account does not exist | Debit succeeds but credit returns `false` | Debit rolls back, no money lost |
| `UPDATE` statement deadlocks | DBMS/driver throws `SQLException` | Roll back per DBMS; bounded retry at use-case level |
| Network drops during `commit()` | Java receives no confirmation | Outcome may be UNKNOWN; do not rerun blindly |
| Two opposite concurrent transfers | Lock contention/deadlock possible | Requires consistent lock ordering and bounded retry policy |

**Do not let DAOs silently commit step by step.** When a use case involves multiple repositories—for example, deducting inventory, creating an order, and recording a request—all repositories must participate in **a single transaction scope**, rather than calling `dataSource.getConnection()` in each method and committing independently.

With manual transactions, a `SQLException` can leave the connection alive while the transaction is in an aborted state. Continuing to run SQL on that transaction is unsafe; the service/runner must explicitly decide to roll back. Furthermore, **rollback only undoes DB changes within that transaction**: emails, HTTP requests, or notifications already sent externally do not automatically revert.

## 10. Choosing layering granularity based on complexity

Do not turn "DAO → Repository → Service" into three mandatory layers that merely forward a single method call. There are at least three reasonable architectural styles:

### 10.1. Small CRUD application

```text
Controller -> ProductService -> ProductDao -> JDBC
```

The DAO accepts/returns clear DTOs, and the service validates requests and coordinates transactions when present. There is no need to add a `ProductRepository` just to forward `ProductDao.findById()` with the same name and types.

### 10.2. Application needing an infrastructure-independent domain model

```text
Application Service -> OrderRepository (interface)
                            ^
                            |
                     JdbcOrderRepository
                            |
                     JDBC / Row Mapper
```

The repository interface can express `findOrder`/`saveOrder` in domain objects. The JDBC adapter manages joining multiple tables or delegates to helper DAOs for reading. Suitable when business logic involves aggregates, testing with fakes, or needing replaceable storage adapters.

### 10.3. System with complex reporting reads

```text
ReportService -> RevenueQueryDao -> JDBC -> Projection
OrderService  -> OrderRepository -> JDBC -> Aggregate
```

Reporting reads and aggregate writes can use different models (*CQRS-style separation*) without adopting full CQRS. Avoid turning a single repository into a "dumping ground for every SQL query" for both domain operations and reports, which bloats the API and blurs responsibilities.

**Design rule:** split a layer when it establishes a meaningful boundary: API language, connection ownership, mapping strategy, testability, dependency constraints, or genuine reuse.

## 11. Where do business rules live?

Some conditions appear in SQL yet still serve the business domain. Do not mechanically assume that "every `WHERE` clause belongs to the DAO and cannot relate to business logic."

Example:

```sql
UPDATE accounts
SET balance = balance - ?
WHERE account_id = ?
  AND balance >= ?;
```

The `balance >= ?` condition expresses the **non-negative** invariant at the atomic update level. If the service reads the balance first and decides in Java:

```text
Transaction A: SELECT balance = 100.
Transaction B: SELECT balance = 100.
A subtracts 80; B also subtracts 80 based on the stale value.
=> Can go wrong if UPDATE lacks proper concurrency control.
```

Checking the condition directly inside `UPDATE` and inspecting `executeUpdate()` prevents that kind of race condition in many relational DBMSs. The service remains responsible for **deciding the behavior** when the update returns 0, such as reporting insufficient funds and rolling back the use case.

We can draw the line as follows:

- **Domain/service** defines the rule: "do not overdraw balance", "two accounts must differ", "must record history if transfer succeeds."
- **DAO/SQL** implements a **concurrency-safe** data operation enforcing that rule: conditional updates, unique constraints, optimistic locking, and appropriate transaction/row locks.
- **DB schema** can guard foundational invariants via `CHECK`, `UNIQUE`, and `FOREIGN KEY` so data remains valid even when modified via other code paths.

This is **defense in depth**, not an architectural violation.

## 12. How DTO, row mapper, entity, and aggregate differ

Not every Java object returned from a `ResultSet` needs to be an entity or aggregate:

| Object Kind | Role | Example |
| --- | --- | --- |
| **Row/DTO** | Data shape for reading/writing or API responses | `AccountRow(id,balance)`, `OrderSummaryDto` |
| **Domain entity** | Object with identity and its own rules | `Account`, `Order` |
| **Value object** | Value defined by its attributes, typically immutable | `Money(currency, amount)` |
| **Aggregate** | Cluster of entities/value objects with an invariant and transaction boundary | `Order` with its line items |
| **Projection** | Aggregated read result, not necessarily matching source tables | `MonthlyRevenueReport` |

A DAO can map a `ResultSet` to a row DTO and let the repository convert it into a domain object, or map directly if that is simpler and leaks no infrastructure details. There is no mandatory "one entity per table" rule in JDBC.

For example, reading total revenue via `SUM(...) GROUP BY ...` does not require instantiating hundreds of `Order` objects just to sum them in the service. A `RevenueQueryDao` can return an aggregated projection.

If a repository loads an aggregate across multiple tables, avoid the **N+1** pattern: loading a parent list and then running a separate `SELECT` for each parent. Strategies like `JOIN`, batched `WHERE id IN (...)` queries, or dedicated projections may fit better; measure query counts rather than looking solely at class structure.

## 13. Handling SQL errors and business errors

`SQLException` carries technical information such as `SQLState`, vendor error code, exception chains, and causes. In a layered architecture:

| Error Type | Where it arises | How service/API expresses it |
| --- | --- | --- |
| Record not found | DAO `SELECT` returns no rows | Repository returns `Optional.empty()`; service decides Not Found |
| Insufficient funds | Conditional `UPDATE` affects 0 rows | Service translates to a business error in context |
| Unique key collision | DBMS/DAO reports constraint violation | Repository/service treats as conflict or reconciles idempotency key |
| SQL syntax/schema error | Driver throws `SQLException` | Infrastructure error; log and fix code/schema |
| Deadlock/serialization | DBMS reports transaction error | Retry **entire transaction** when safe, with bounds |
| Network error on commit | `commit()` returns no confirmation | Outcome unknown; do not assume rollback |

Do not convert **every `SQLException` into `IllegalArgumentException`** or return HTTP 400. Infrastructure, concurrency, and invalid-input errors are fundamentally different.

In projects wanting SQL-independent domains, the adapter can create an application `DataAccessException`/`PersistenceException` keeping `SQLException` as its cause. However, do not hide `SQLState`, vendor code, and transaction phase when conditional error handling is needed.

### Idempotency for write use cases

The transfer example above **does not retry automatically**. If a client can resend a request after a timeout, you must design a **unique request ID** persisted in the same transaction as the updates and compare payloads when the request ID already exists. In particular, when `commit()` returns a connection error, closing `Connection` does not imply rollback succeeded. The service or reconciliation workflow must distinguish `COMMIT_CONFIRMED`, `ROLLBACK_CONFIRMED`, and `UNKNOWN`.

This is a joint responsibility of the use-case layer, transaction scope, and infrastructure; it cannot be solved by a single `updateBalance(...)` DAO method.

## 14. Testing at the right boundary

A practical benefit of layering is **choosing the right test type**.

### 14.1. Unit tests for the service

Because `TransferService` only depends on `AccountTransaction`, you can create a fake implementation that runs the callback with a fake repository:

```java
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.Optional;

public final class FakeAccountRepository implements AccountRepository {
    private final java.util.Map<Long, BigDecimal> balances =
            new java.util.HashMap<>();

    public FakeAccountRepository add(long id, String amount) {
        balances.put(id, new BigDecimal(amount));
        return this;
    }

    @Override
    public Optional<Account> findById(long id) {
        BigDecimal balance = balances.get(id);
        return balance == null
                ? Optional.empty()
                : Optional.of(new Account(id, balance));
    }

    @Override
    public boolean debitIfEnough(long id, BigDecimal amount) {
        BigDecimal old = balances.get(id);
        if (old == null || old.compareTo(amount) < 0) {
            return false;
        }
        balances.put(id, old.subtract(amount));
        return true;
    }

    @Override
    public boolean credit(long id, BigDecimal amount) {
        BigDecimal old = balances.get(id);
        if (old == null) {
            return false;
        }
        balances.put(id, old.add(amount));
        return true;
    }
}
```

This fake verifies **call ordering, amount validation, and error messages** without a DBMS. However, it **does not automatically simulate rollback**, because mutations write straight to the map. To test "credit failure reverts debit," `FakeAccountTransaction` must snapshot the map and restore it when the callback throws, or you need an **integration test with real JDBC**.

Do not treat unit tests with fakes as proof that `UPDATE` statements behave correctly under concurrency or that transactions roll back properly.

### 14.2. Integration tests for DAO/Repository and transactions

On a PostgreSQL test database with the schema from Section 7, verify:

| Test Case | Expectation |
| --- | --- |
| `findById(1)` | Correct `Account` and `BigDecimal` |
| `findById(999)` | `Optional.empty()` |
| Debit sufficient funds | `executeUpdate()` affects one row |
| Debit exceeding balance | Returns `false`, balance stays non-negative |
| Credit non-existent account | Returns `false`, transaction can roll back |
| Transfer 25.00 | Balances 75.00 / 75.00 |
| Transfer to non-existent account | After rollback, source balance remains unchanged |
| Two concurrent transfers | No negative balance; locks/deadlocks handled per DBMS |
| Error after `commit()` | No automatic retry when outcome is unknown |
| DAO closes statement | Connection remains usable for next step in same transaction |
| Service via transaction runner | No extra per-DAO-method connections opened |

For concurrency tests, use **two independent `Connection`s**, a barrier/`CountDownLatch`, and inspect post-commit data via a third connection. Avoid relying solely on `Thread.sleep` and guessing which transaction holds a lock.

## 15. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Controller runs SQL and calls `commit` directly | Mixes HTTP, business logic, and infrastructure | Move use case to service, SQL to DAO/adapter |
| Each DAO method opens/commits/closes its own connection | Cannot guarantee atomicity for multi-step operations | Transaction runner/service owns a shared scope |
| Service iterates `ResultSet` and knows SQL column names | Coupled to schema/driver | Mapper/DAO converts data before returning |
| Repository just forwards every DAO method with no abstraction | Extra classes and edit points, no added value | Merge layers or define genuine domain API |
| Repository contains email sending or HTTP role checks | Leaks external business concerns into persistence | Service orchestrates; ports for external integrations |
| DAO silently rolls back a caller-owned transaction | Can undo unrelated steps | DAO throws; transaction management layer decides rollback |
| Service reads balance then writes absolute value without locking | Lost updates / race conditions | Conditional UPDATE / locking / optimistic version |
| `SELECT *` in every DAO | Reads excess data, fragile to schema changes | Select needed columns and proper projections |
| Querying parent list then querying children per row | N+1, extra round-trips | JOIN/batch fetch or query projections |
| Catching every `SQLException` and retrying individual DAO calls | Duplicate side effects, breaks transaction boundary | Retry the entire use case when safe and idempotent |
| Holding `ResultSet/Connection` beyond scope | Connection leaks, expired cursors | Materialize DTOs within scope and close resources |

## 16. DAO–Repository–Service design checklist

Before implementing a new JDBC feature:

1. **Describe the use case first:** what needs to be read/written, what rules apply, and which operations must be atomic?
2. **Define data contracts:** which DTOs, aggregates, or projections need to be returned?
3. **Keep SQL and row mapping in the infrastructure layer:** use `PreparedStatement`, check `ResultSet` and `executeUpdate()`.
4. **Decide whether a Repository abstraction is needed:** if the interface adds nothing beyond the DAO and does not reduce coupling, consider skipping the middle layer.
5. **Let the service orchestrate business flow:** validation, rules, coordinating multiple repositories, and reporting results.
6. **Have a clear transaction owner:** one `Connection` for the entire unit to commit/rollback; DAOs never close a caller-borrowed connection.
7. **Separate SQL errors from business errors:** preserve the `SQLException` cause when translating errors across adapters.
8. **Protect concurrency and data integrity:** DBMS constraints, conditional updates, locking/optimistic locking where needed.
9. **Be careful with retries:** unknown commit outcomes must be reconciled using an idempotency key.
10. **Measure queries and test by layer:** fakes/unit tests for services; real DBMS for SQL, transactions, mapping, and concurrency.

**Remember:** **DAO** owns *how* data is accessed via JDBC; **Repository** presents *which objects/domain operations* are retrieved or saved and may hide the DAO; **Service** owns *what the use case does* and which operations share a transaction. The three concepts support one another without requiring three physical classes in every project. The best structure is the one where **SQL is centrally managed, business logic is clear, transaction boundaries are accurate, and both data and behavior are testable**.
