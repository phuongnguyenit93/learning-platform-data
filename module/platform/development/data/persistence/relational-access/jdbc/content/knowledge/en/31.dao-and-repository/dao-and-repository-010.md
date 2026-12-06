# Keeping Business Rules Out of JDBC Resource Management Code

In Java applications using **JDBC**, data access code often starts simple: open a `Connection`, prepare a `PreparedStatement`, bind parameters, read a `ResultSet`, and close resources. Trouble begins when that same method gradually accumulates business rules: "each order can reserve at most 10 items," "cannot sell beyond available stock," "suspended customers cannot place orders," "paid orders cannot be canceled." Mixing policies with JDBC forces developers to edit SQL/transaction code for every business rule change, test domain logic with complex driver mocks, and easily introduce branches that leak connections.

This lesson belongs to the **DAO and Repository** chapter of the **JDBC** module. The goal is organizing code by responsibility: the **domain** defines business rules; the **application/service** orchestrates use cases and transaction boundaries; **repository ports** declare needed data operations; **JDBC adapters/DAOs** handle SQL, parameter binding, row mapping, and local resources; and a **transaction runner** uses one `Connection` for atomic multi-step operations. We build an inventory reservation example using `DataSource`, `PreparedStatement`, `ResultSet`, and `Connection`, handle failures/concurrency, and test business rules and real-DB integration separately.

Guiding principle: **separating business decision-making from I/O resource code does not mean removing data-safety guards from the database**. Invariants such as "non-negative stock" still belong in atomic updates or SQL constraints, while policy thresholds, messages, and workflows stay outside `Connection`-management code.

## 1. Recognizing the problem: the DAO is doing too much

Consider an example that looks convenient because everything sits in one method:

```java
// Condensed anti-pattern: SQL, transactions, order rules, and resources mixed together.
public long reserve(long productId, int quantity) throws SQLException {
    if (quantity <= 0 || quantity > 10) {
        throw new IllegalArgumentException("Each order may reserve 1..10 items");
    }
    Connection con = dataSource.getConnection();
    con.setAutoCommit(false);
    PreparedStatement check = con.prepareStatement(
            "SELECT available_qty FROM products WHERE id = ?");
    check.setLong(1, productId);
    ResultSet rs = check.executeQuery();
    if (!rs.next() || rs.getInt(1) < quantity) {
        throw new IllegalStateException("Insufficient stock"); // Leak and dangling transaction!
    }
    // ... UPDATE, INSERT, commit; easy to miss rollback/close branches.
    return 0;
}
```

This snippet has **two distinct kinds of flaws**:

1. **Responsibility design:** the "max 10 items" rule lives inside a DAO method, cannot be unit-tested without JDBC, and is hard to reuse across APIs, batch jobs, or other interfaces.
2. **Data and resource safety:** when stock is short, the exception exits before closing `ResultSet`, `PreparedStatement`, or `Connection` or ending the transaction. Furthermore, reading `available_qty` and updating afterward risks overselling under concurrent requests.

Merely adding a `finally` block fixes part of the leak, **not** the mixed responsibilities or race condition. Simply moving `quantity > 10` into a `Service` is not enough either if each repository opens its own connection when two writes must commit atomically.

## 2. Recommended responsibility map

| Component | Questions It May Answer | Should Not Do |
| --- | --- | --- |
| **Domain model / policy** | Is the quantity valid? Which state transitions are allowed? May this order cancel? | Open `Connection`s, write SQL, inspect SQLState or drivers |
| **Application service / use case** | Which steps run in what order? When does the transaction open? What is the business outcome? | Build SQL strings, iterate `ResultSet`, call `setString()` |
| **Repository port (interface)** | What find/save/stock-deduction capabilities does the app need? | Leak `SQLException`, `ResultSet`, or `Connection` if domain independence is desired |
| **JDBC repository adapter** | What SQL runs? How are parameters bound, update counts checked, and rows mapped? | Enforce "max 10 per order" or refund policies |
| **Transaction adapter / Unit of Work** | Which commands run on the same connection, and how are `commit/rollback` handled? | Decide whether a customer is permitted to place orders |
| **DB schema** | Do PK/FK, `CHECK`, `UNIQUE`, and atomic updates enforce data invariants? | Act as the sole holder of product policies and user-facing messages |
| **HTTP / controller / UI** | Parse inputs, enforce boundary auth, map outcomes to responses | Drive `ResultSet.next()` or hold connections across user wait times |

Target dependency direction:

```mermaid
flowchart TD
    HTTP[HTTP / Worker / CLI] --> APP[ReservationService]
    APP --> POLICY[ReservationPolicy]
    APP --> PORT[ReservationTransactions + Repository ports]
    TX[JdbcReservationTransactions] -. implements .-> PORT
    TX --> ADAPTER[JdbcStockRepository / JdbcReservationRepository]
    ADAPTER --> JDBC[Connection, PreparedStatement, ResultSet]
    JDBC --> DB[(Relational DB)]
```

Dependencies point toward **business interfaces/types**, rather than having the service construct JDBC adapters directly. Dependency injection or a composition root wires interfaces to implementations at startup. This is a clean design option, **not** a requirement to force a full ORM or heavy Clean Architecture onto every project.

## 3. Distinguishing business rules from technical rules

The boundary is not simply "every `if` belongs in the domain." Ask **why a condition exists**:

| Condition | Primary Home | Reason |
| --- | --- | --- |
| Each order can reserve 1–10 items | Domain policy | Product/business rule subject to change |
| Cannot reserve when stock is insufficient | Domain decides outcome; SQL protects atomicity | Both a business rule and a concurrent-write guard |
| `ResultSet.next()` must be `true` before reading columns | JDBC mapper | Technical API contract |
| `NOT NULL` column `owner_name` returns `null` from driver | Mapper / data contract, schema | Detects data corruption, not a promotional rule |
| Transaction rolls back on SQL failure | Transaction adapter | I/O and atomicity management |
| Whether to retry after deadlock | Application resilience policy using adapter error classification | Keeps SQLState codes out of domain entities |
| Suspended customer cannot place orders | Domain/application policy; SQL may add extra guard | Authorization/state rule, not cursor mechanics |
| `SELECT` uses `ORDER BY id` for stable pagination | Repository query design | Data retrieval mechanics |
| Never write passwords/PII into SQL logs | Infrastructure/security policy | Prevents data leaks without altering business logic |

**Intentional duplication is not mixed responsibility.** The domain can validate `quantity > 0` for friendly error reporting, while the DB enforces `CHECK(quantity > 0)` to guard against external writers. When an atomic `UPDATE` returns 0 rows, the adapter returns a defined outcome, and the application decides whether that means "out of stock" or warrants a follow-up check.

## 4. End-to-end example: transactional stock reservation

Use case: a user requests reserving `quantity` units of `productId`. Illustrative rules:

1. `productId` must be positive; each request reserves 1 to 10 units.
2. Reserve only when `available_qty >= quantity`.
3. If reserved, insert a matching `reservations` row **in the same transaction**.
4. If stock is insufficient or inserting the reservation fails, **no partial commit** may occur.

Illustrative **PostgreSQL** schema:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE reservations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

DB `CHECK` constraints protect data even if another batch job or script writes directly to the tables. Meanwhile, the "max 10" rule remains explicit in the domain so the app returns accurate validation errors and keeps one authoritative policy location. For other DBs, identity, timestamp, or constraint syntax may need adjustment.

Desired interaction flow:

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as ReservationService
    participant P as ReservationPolicy
    participant T as Transaction adapter
    participant D as JDBC repositories / DB
    C->>S: place(productId, quantity)
    S->>P: validate(request)
    P-->>S: valid / business error
    S->>T: execute(work)
    T->>D: BEGIN transaction
    T->>D: UPDATE products ... WHERE available_qty >= ?
    D-->>T: update count 1 or 0
    alt count = 0
        T->>D: ROLLBACK
        T-->>S: OutOfStockException
    else count = 1
        T->>D: INSERT reservations; getGeneratedKeys()
        D-->>T: reservationId
        T->>D: COMMIT
        T-->>S: reservationId
    end
    S-->>C: result
```

In practice, `ROLLBACK` runs in the transaction adapter when the callback throws; the diagram condenses branches for clarity. Also handle lost responses on `commit()` separately: never assume the transaction definitely rolled back.

## 5. Domain: pure Java policies with no `java.sql` imports

First define the model and policy. Each `public` type below can live in **its own `.java` file** inside a domain/port package.

```java
// PlaceReservation.java
public record PlaceReservation(long productId, int quantity) {}
```

```java
// InvalidReservationException.java
public final class InvalidReservationException
        extends IllegalArgumentException {
    public InvalidReservationException(String message) {
        super(message);
    }
}

// ReservationPolicy.java -- split into its own file in a real project.
public final class ReservationPolicy {
    public static final int MAX_QUANTITY_PER_REQUEST = 10;

    public void validate(PlaceReservation request) {
        if (request == null) {
            throw new InvalidReservationException("Missing reservation request");
        }
        if (request.productId() <= 0) {
            throw new InvalidReservationException("productId must be positive");
        }
        if (request.quantity() < 1
                || request.quantity() > MAX_QUANTITY_PER_REQUEST) {
            throw new InvalidReservationException(
                    "Each request must reserve between 1 and 10 items");
        }
    }
}
```

Both rules (`productId` and `quantity`) are **database-independent**. Boundary cases can be tested without configuring a `DataSource`, starting a DB container, or knowing SQLState codes. If limits later vary by customer tier, `validate()` can accept a verified `CustomerTier` or config object instead of opening SQL inside the policy.

Never put `SELECT available_qty` inside `ReservationPolicy`: stock is external mutable state that can change right after reading. "No overselling" must be **enforced atomically at write time**, with the application interpreting the outcome.

## 6. Repository ports: data contracts without leaking JDBC

These interfaces state **what the application needs**, not **how** `PreparedStatement` executes:

```java
// StockRepository.java
public interface StockRepository {
    // true iff stock was decremented for exactly one product.
    // false if no row satisfied the update condition.
    boolean decreaseIfAvailable(long productId, int quantity);
}
```

```java
// ReservationRepository.java
public interface ReservationRepository {
    // Returns ID of created reservation; storage failures must throw.
    long insert(long productId, int quantity);
}
```

```java
// ReservationTransactions.java
public interface ReservationTransactions {
    @FunctionalInterface
    interface Work<T> {
        T run(StockRepository stock, ReservationRepository reservations);
    }

    <T> T execute(Work<T> work);
}
```

Because `Work.run` receives two **repository ports** and declares no `SQLException`, the use case has no knowledge of `Connection`, `ResultSet`, JDBC drivers, or commit mechanics. Contract precondition: both repositories passed into the callback **share the same connection/transaction for one unit of work**. If an implementation opens two separate connections, atomicity breaks.

Sometimes ports should return richer outcomes than `boolean`, such as `NOT_FOUND`, `INSUFFICIENT_STOCK`, or `CONFLICT`. Still, never let an adapter guess causes when an `UPDATE` returns 0 without sufficient facts. Here a unified "unable to reserve" boolean fits; if UI messages must distinguish causes, the application needs a diagnostic query or tailored DB API while accounting for races across reads.

## 7. Application service: rules and orchestration in the right place

The service depends solely on the policy and transaction port:

```java
// OutOfStockException.java
public final class OutOfStockException extends RuntimeException {
    public OutOfStockException(String message) {
        super(message);
    }
}
```

```java
// ReservationService.java
import java.util.Objects;

public final class ReservationService {
    private final ReservationPolicy policy;
    private final ReservationTransactions transactions;

    public ReservationService(
            ReservationPolicy policy,
            ReservationTransactions transactions) {
        this.policy = Objects.requireNonNull(policy);
        this.transactions = Objects.requireNonNull(transactions);
    }

    public long place(PlaceReservation request) {
        // DB-independent rules; avoid borrowing a connection on invalid input.
        policy.validate(request);

        return transactions.execute((stock, reservations) -> {
            boolean reserved = stock.decreaseIfAvailable(
                    request.productId(), request.quantity());
            if (!reserved) {
                throw new OutOfStockException(
                        "Insufficient stock available for product");
            }
            return reservations.insert(
                    request.productId(), request.quantity());
        });
    }
}
```

Reading the service top to bottom reveals **pure business flow**: validate, try to reserve stock, throw out-of-stock if unsuccessful, otherwise save the reservation. There is no `SQLException`, `setAutoCommit(false)`, `try-with-resources`, table name, or SQL syntax here.

**Why run the policy before the transaction?** Input-only validations that do not read mutable state run early to shorten connection hold times. By contrast, checks against **mutable DB state** must synchronize with the write via atomic SQL, locking, or versioning—never checked once beforehand assuming nothing changes.

When more rules apply (permissions, customer quotas, order status), the service can invoke domain policies or domain objects loaded by repositories. Separating concerns does not mean stuffing every `if` into one giant `Policy` class: **single-aggregate invariants** belong on the aggregate itself, while cross-aggregate/port coordination belongs in the application service.

## 8. JDBC adapter: mapping only SQL, parameters, and outcomes

To avoid leaking `SQLException` into the domain, define an infrastructure exception preserving `cause`:

```java
// PersistenceFailure.java
public class PersistenceFailure extends RuntimeException {
    public PersistenceFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The adapter deducts stock with **one atomic SQL statement**:

```java
// JdbcStockRepository.java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcStockRepository implements StockRepository {
    private final Connection connection;

    public JdbcStockRepository(Connection connection) {
        this.connection = Objects.requireNonNull(connection);
    }

    @Override
    public boolean decreaseIfAvailable(long productId, int quantity) {
        String sql = """
                UPDATE products
                SET available_qty = available_qty - ?
                WHERE id = ? AND available_qty >= ?
                  AND ? > 0
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, quantity);
            ps.setLong(2, productId);
            ps.setInt(3, quantity);
            ps.setInt(4, quantity);

            int affected = ps.executeUpdate();
            if (affected == 0) {
                return false;
            }
            if (affected != 1) {
                throw new PersistenceFailure(
                        "Unexpected update count while reserving stock", null);
            }
            return true;
        } catch (SQLException error) {
            throw new PersistenceFailure(
                    "Unable to update inventory", error);
        }
    }
}
```

Technical details of this adapter:

1. Receives the **connection from the transaction owner**; never calls `DataSource.getConnection()` inside repository methods.
2. Uses `PreparedStatement` with `?` parameters, never concatenating inputs into SQL.
3. Uses `try-with-resources` so statements close even when bind, execute, or close errors occur.
4. Verifies `executeUpdate()` returns 0 or 1 given **`PRIMARY KEY(id)`**. If a driver reports unexpected counts or semantics, test on the real DB.
5. `available_qty >= ?` enforces non-negative stock **inside a single UPDATE**, avoiding the "SELECT then UPDATE" race.
6. Knows nothing about the max-10 limit, customer permissions, or business error messages. `false` is a contractual technical signal that the service turns into `OutOfStockException`.

**Special note:** `AND ? > 0` in SQL acts as an extra data guard so negative quantities cannot accidentally **increment** stock if another caller bypasses the service. It **does not replace** `ReservationPolicy.validate()`: the domain still owns error messages and the 10-item cap while the DB protects stock integrity. Never rely on a single validation layer for critical data invariants.

## 9. JDBC adapter inserting reservations and reading generated keys

Inserting a reservation:

```java
// JdbcReservationRepository.java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Objects;

public final class JdbcReservationRepository
        implements ReservationRepository {
    private final Connection connection;

    public JdbcReservationRepository(Connection connection) {
        this.connection = Objects.requireNonNull(connection);
    }

    @Override
    public long insert(long productId, int quantity) {
        String sql = """
                INSERT INTO reservations(product_id, quantity)
                VALUES (?, ?)
                """;

        try (PreparedStatement ps = connection.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setLong(1, productId);
            ps.setInt(2, quantity);

            if (ps.executeUpdate() != 1) {
                throw new PersistenceFailure(
                        "INSERT reservation did not affect exactly one row",
                        null);
            }
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new PersistenceFailure(
                            "Driver did not return reservation ID", null);
                }
                long id = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new PersistenceFailure(
                            "Reservation ID was unexpectedly NULL", null);
                }
                return id;
            }
        } catch (SQLException error) {
            throw new PersistenceFailure(
                    "Unable to save reservation", error);
        }
    }
}
```

Here `getGeneratedKeys()` opens an additional `ResultSet` that must be closed. This SQL and generated-key retrieval fit **PostgreSQL JDBC in this illustrative setup**; auto-generated key support, column types, column order, and behavior differ across drivers. On DBs supporting `INSERT ... RETURNING`, an adapter can use that tested dialect feature instead.

Never log `PreparedStatement.toString()` or customer values during error handling: many drivers/proxies include bound values. `PersistenceFailure` retains the SQL exception as `cause` for authorized diagnostics, while logging/API layers must sanitize messages and causes before output.

## 10. Transaction adapter: one Connection for the entire use case

Here is where **JDBC resource management** genuinely belongs. `JdbcReservationTransactions` acquires one connection, disables `autoCommit`, passes adapters sharing that connection, `commit`s when the callback succeeds, attempts `rollback` on failure, and closes the connection upon exiting scope.

Dedicated exception marking unknown commit outcomes:

```java
// CommitOutcomeUnknown.java
public final class CommitOutcomeUnknown extends PersistenceFailure {
    public CommitOutcomeUnknown(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Implementation:

```java
// JdbcReservationTransactions.java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcReservationTransactions
        implements ReservationTransactions {

    private final DataSource source;

    public JdbcReservationTransactions(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    @Override
    public <T> T execute(Work<T> work) {
        Objects.requireNonNull(work);

        try (Connection con = source.getConnection()) {
            boolean originalAutoCommit = con.getAutoCommit();
            boolean started = false;
            boolean ended = false;
            boolean commitAttempted = false;
            Throwable primary = null;

            try {
                con.setAutoCommit(false);
                started = true;

                T result = work.run(
                        new JdbcStockRepository(con),
                        new JdbcReservationRepository(con));

                commitAttempted = true;
                con.commit();
                ended = true;
                return result;

            } catch (SQLException | RuntimeException | Error failure) {
                primary = failure;
                if (started && !ended) {
                    try {
                        con.rollback();
                        ended = true;
                    } catch (SQLException | RuntimeException | Error rollbackError) {
                        if (rollbackError != failure) {
                            failure.addSuppressed(rollbackError);
                        }
                    }
                }

                // COMMIT may already have succeeded even though JDBC threw SQLException.
                if (commitAttempted && failure instanceof SQLException) {
                    throw new CommitOutcomeUnknown(
                            "Commit outcome unknown", failure);
                }
                if (failure instanceof SQLException) {
                    throw new PersistenceFailure(
                            "JDBC transaction error", failure);
                }
                if (failure instanceof Error error) {
                    throw error;
                }
                throw (RuntimeException) failure;

            } finally {
                if (started && ended) {
                    try {
                        con.setAutoCommit(originalAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetError) {
                        if (primary != null) {
                            if (primary != resetError) {
                                primary.addSuppressed(resetError);
                            }
                        } else {
                            throw new PersistenceFailure(
                                    "Unable to restore autoCommit",
                                    resetError);
                        }
                    }
                }
            }

        } catch (SQLException openOrCloseError) {
            throw new PersistenceFailure(
                    "Unable to open or close JDBC connection", openOrCloseError);
        }
    }
}
```

**Important points when reading the code:**

- `Connection` is opened and closed solely in the **transaction adapter**; individual repositories never open connections. Thus `UPDATE products` and `INSERT reservations` share one transaction.
- `try-with-resources` guarantees `Connection.close()` runs even when the service throws `OutOfStockException`, mapping fails, or commit throws.
- When `work.run(...)` throws `OutOfStockException`, the adapter attempts rollback and **rethrows the business exception** instead of masking it.
- If rollback or state restoration fails, secondary exceptions are attached via `getSuppressed()` when a primary exception exists, preserving the initial cause.
- If rollback fails, `ended` stays `false`, avoiding resetting `autoCommit(true)` on a potentially uncommitted transaction. Pools/drivers still need policies to evict broken connections.
- If `con.commit()` throws `SQLException`, the adapter wraps it in `CommitOutcomeUnknown`. Attempting rollback after a commit error **does not prove** the DB did not commit: callers must never blindly retry writes.
- If commit succeeded yet restoring state or `close()` throws, the caller still sees an exception despite persisted data. Critical workflows need IDs/idempotency to reconcile outcomes.

This is a **teaching pattern** for separating responsibilities and cleanup, not a general-purpose transaction framework. Production systems with connection pools, drivers, or unreliable networks should use thoroughly tested transaction helpers capable of quarantining/evicting unsafe connections. Handling `setAutoCommit(false)` throwing after driver state partially mutated also depends on your provider; never assume connection state stays pristine after every `SQLException`.

## 11. Wiring components at the composition root

At application startup, where `DataSource` is configured, wire the implementations together:

```java
// dataSource is configured and owned at application scope.
ReservationPolicy policy = new ReservationPolicy();
ReservationTransactions transactions =
        new JdbcReservationTransactions(dataSource);
ReservationService service =
        new ReservationService(policy, transactions);

long reservationId = service.place(new PlaceReservation(101L, 3));
```

This can live in bootstrap code, a controller factory, or an integration test, assuming `dataSource` is initialized with `id = 101` present and sufficient stock. Classes can reside in separate packages; package declarations and DI frameworks are omitted for brevity.

**Never pass pool lifecycle ownership down to the service.** `ReservationService` must not call `dataSource.close()`; standard `DataSource` does not even declare `close()`. Pool lifecycle belongs to the application/container. Per operation, `JdbcReservationTransactions` owns the logical connection and closes it with `try-with-resources`.

## 12. Why not let each repository open its own Connection?

A widespread architectural mistake:

```java
// Same use case, yet two methods borrow two Connections.
stockDao.decreaseIfAvailable(productId, quantity); // Connection A, autoCommit.
reservationDao.insert(productId, quantity);         // Connection B, autoCommit.
```

If deducting stock commits and inserting the reservation fails, **data becomes inconsistent**. Even adding `@Transactional` on the service fails if adapters do not pull connections from the transaction manager binding both repositories to **the same connection**.

Section 10's structure:

```text
ReservationService.place()
    └─ transactions.execute(work)
         ├─ borrow Connection C
         ├─ autoCommit false
         ├─ JdbcStockRepository(C).decreaseIfAvailable(...)
         ├─ JdbcReservationRepository(C).insert(...)
         ├─ commit / rollback on C
         └─ close C
```

Other valid variations:

- Application service uses a tested `UnitOfWork`/`TransactionManager` and obtains transaction-bound repositories from its context.
- A framework manages transactions and JDBC adapters acquire the **ambient transaction's connection** via framework mechanisms rather than raw `dataSource.getConnection()`.
- For a single standalone SQL statement with an explicit single-operation contract, a repository can borrow and close its own connection.

What matters is **aligning transaction boundaries with business boundaries**, not forcing one specific class style.

## 13. Concurrency: a SELECT before UPDATE is not enough

Suppose available stock is 5, and two requests simultaneously want to reserve 4:

```text
T1: SELECT available_qty = 5  -> enough for 4
T2: SELECT available_qty = 5  -> enough for 4
T1: UPDATE available_qty = 1
T2: UPDATE available_qty = 1 (overwrite / lost update)

Stock shows 1, yet two reservations of 4 exist.
```

Exact behavior varies with transaction isolation and SQL, yet **reading then writing from stale reads** risks lost updates or overselling. Moving `if (stock >= requested)` into a domain service cannot fix this; the flaw lies in **write synchronization under contention**.

`JdbcStockRepository` uses:

```sql
UPDATE products
SET available_qty = available_qty - ?
WHERE id = ?
  AND available_qty >= ?;
```

One SQL statement checks the condition and updates atomically server-side, letting the DB serialize conflicting writes under its transaction/locking rules. With a primary key, update count is 1 when sufficient stock exists or 0 when short or missing. **Integration-test two concurrent transactions on your target DB/driver**; never treat a mocked `executeUpdate()` returning 1 as proof against overselling.

Other techniques:

- **Optimistic locking:** `UPDATE ... WHERE id = ? AND version = ?`, incrementing version and handling 0 rows as a conflict.
- **Pessimistic locking:** `SELECT ... FOR UPDATE` in the same transaction when DB-supported and appropriate for lock contention.
- **DB constraints:** `CHECK (available_qty >= 0)` and foreign keys—not a substitute for concurrency design, yet a vital last line of defense.
- **Isolation level:** raise isolation when business rules require it, understanding contention, retry, and deadlock/serialization costs.

The **domain** defines *do not oversell stock*, while **infrastructure** implements *how to enforce that safely under concurrent load*. That is collaboration, not mixing concerns.

## 14. May mappers contain `if` statements?

**Yes**, strictly for mapping and data-contract enforcement. Example read repository:

```java
public record ProductSnapshot(
        long id, int availableQuantity, long version) {}

private static ProductSnapshot mapProduct(ResultSet rs)
        throws SQLException {
    long id = rs.getLong("id");
    int quantity = rs.getInt("available_qty");
    if (rs.wasNull()) {
        throw new SQLException("available_qty must not be NULL");
    }
    long version = rs.getLong("version");
    if (rs.wasNull()) {
        throw new SQLException("version must not be NULL");
    }
    return new ProductSnapshot(id, quantity, version);
}
```

This snippet illustrates a mapper inside a JDBC adapter; it assumes `SELECT` fetches `id, available_qty, version` from a schema having a `version` column. **Section 4's schema has no `version` column**: using this mapper requires adding `version BIGINT NOT NULL DEFAULT 0` in a migration. The goal is demonstrating mapping/`NULL` checks, not running a mismatched query on Section 4's schema.

Draw the distinction:

- `if (rs.wasNull())`, row-count checks, verifying column presence, converting `Timestamp` to Java time types → **JDBC mapper**.
- `if (product.isDiscontinued())`, `if (customer.canReserve())`, tier pricing, per-order quantity limits → **domain/application**.
- `if (SQLException.getSQLState().startsWith("23"))` to classify constraint violations → **infrastructure error translator**, never leaking SQLState into domain entities.

Never send customer emails, call payment APIs, or publish external events inside a `ResultSet` mapper. Mappers may run thousands of times during streaming, so keep them **focused purely on data conversion**, short, testable, and side-effect-free.

## 15. Persistence errors, business errors, and HTTP responses

Not all exceptions carry the same meaning:

| Category | Example | Origin / Handling Point |
| --- | --- | --- |
| **Validation/domain** | `InvalidReservationException` when quantity is 0 or > 10 | Policy; service/controller maps to bad input error |
| **Unsatisfied business outcome** | `OutOfStockException` when atomic UPDATE returns 0 | Service throws from port outcome |
| **SQL/driver error** | Timeout, deadlock, syntax error, connection drop | JDBC adapter catches `SQLException`, wraps preserving cause |
| **Ambiguous commit failure** | Lost response right after sending `commit()` | Transaction adapter throws `CommitOutcomeUnknown`; business layer reconciles |
| **Cleanup failure** | `ResultSet.close()` or `Connection.close()` fails | `try-with-resources`/suppressed; never swallow |
| **Unsupported capability** | Driver lacks generated keys or batch option | Adapter/configuration, caught in integration tests |

Never **`catch SQLException` in the service and pretend "out of stock."** A DB outage is not insufficient stock; misclassifying errors leads to wrong business actions.

Conversely, adapters should not inspect `SQLState` to emit HTTP `409 Conflict` or `400 Bad Request` directly. The API layer owns HTTP contracts and messages; domain/ports hold only business concepts. For `UNIQUE`/`FOREIGN KEY` violations, infrastructure can translate into structured storage error codes while the application interprets the business situation. Never depend on vendor SQLState values inside domain policies.

Illustrative HTTP mapping:

| Service Outcome | Common HTTP Consideration | Notes |
| --- | --- | --- |
| Invalid input | 400 | Return controlled error message |
| Unable to reserve stock | 409 | Fits 409 depending on API contract |
| DB unreachable | 503 or 500 | Never expose raw exception message/SQL |
| Unknown commit outcome | Pending/lookup status or designed error code | Never auto-retry writes creating duplicate reservations |

Exact HTTP codes depend on your API contract; the table highlights **which layer makes the decision**.

## 16. Idempotency, retries, and single-database transaction limits

Sections 4–11 guarantee both SQL statements run in one transaction when the DB behaves normally. However, the design **still lacks an idempotency key**. If a client retries after a timeout whose first request actually committed, it can create **two reservations** and deduct stock twice.

When deduplication is required:

1. Callers supply a stable `request_id` for **one** reservation intent (never generate a fresh ID when retrying the same intent).
2. DB stores `request_id` with `UNIQUE` alongside status/result in the same transaction.
3. Upon seeing the same `request_id`, the app queries recorded completed or in-progress state rather than deducting stock again.
4. When `commit()` fails, **never treat an attempted rollback succeeding as proof** the transaction did not commit; look up by `request_id`.
5. For retryable deadlocks/serialization failures, retry **the entire transaction** under bounded retries and idempotency rules—never retry an isolated `PreparedStatement`.

Illustrative schema extension:

```sql
-- Extension must be planned as a dedicated migration;
-- assumes reservations already exists and request_id is backfilled
-- for legacy rows before enforcing NOT NULL.
ALTER TABLE reservations ADD COLUMN request_id UUID;
CREATE UNIQUE INDEX ux_reservations_request_id
    ON reservations(request_id);
```

This DDL alone **is not a full idempotency workflow**: you still need request intake, state transitions, race handling between concurrent identical keys, and result storage; on PostgreSQL, a `UNIQUE` error aborts the active transaction until rollback. Never catch a unique error and keep running statements on that same transaction as if nothing happened.

Separating business rules from resource code also does not turn a DB transaction into an atomic transaction across DB plus email/payments/message brokers. To emit reliable events after creating a reservation, consider a **transactional outbox**: write the event to an outbox table in the same transaction and relay externally via an idempotent worker.

## 17. Never let JDBC resources escape the boundary

A dangerous repository port:

```java
public interface BadOrderRepository {
    ResultSet findOrders(long customerId) throws SQLException;
}
```

It forces callers to handle `SQLException`, `ResultSet.next()`, and closing both `Statement` and `Connection`. When the service returns early or throws, statement/cursor ownership breaks down. Returning a `Stream<T>` wrapping `ResultSet` without close management carries the same risk; Java stream terminal operations do not auto-close streams.

Return instead:

- **Plain entities/records/DTOs** for small datasets or single-record queries.
- **Pages / seek results** holding DTOs and checkpoints for scanning large tables.
- **In-scope callbacks/visitors** when streaming many rows, letting the adapter keep `try-with-resources` and stop when the callback returns false or throws.

Example visitor accepting plain data only:

```java
@FunctionalInterface
public interface ProductVisitor {
    // false: stop consuming; JDBC adapter still closes all resources.
    boolean visit(ProductSnapshot product);
}
```

An adapter implementing `withProducts(visitor)` opens and closes `ResultSet` inside its own method; never let visitors capture `ResultSet` or `Connection`. For callbacks doing slow HTTP/network I/O, enforce timeouts, cancellation, and backpressure—never pin connections indefinitely when clients hang.

## 18. Testing business rules without a DB

Because policies are pure Java, boundary tests need no JDBC:

```java
// JUnit Jupiter 5
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReservationPolicyTest {
    private final ReservationPolicy policy = new ReservationPolicy();

    @Test
    void acceptsBoundaryQuantities() {
        assertDoesNotThrow(
                () -> policy.validate(new PlaceReservation(5L, 1)));
        assertDoesNotThrow(
                () -> policy.validate(new PlaceReservation(5L, 10)));
    }

    @Test
    void rejectsInvalidQuantitiesAndProductIds() {
        assertThrows(InvalidReservationException.class,
                () -> policy.validate(new PlaceReservation(5L, 0)));
        assertThrows(InvalidReservationException.class,
                () -> policy.validate(new PlaceReservation(5L, 11)));
        assertThrows(InvalidReservationException.class,
                () -> policy.validate(new PlaceReservation(0L, 1)));
        assertThrows(InvalidReservationException.class,
                () -> policy.validate(null));
    }
}
```

These tests are fast, deterministic, and require no PostgreSQL, drivers, pools, or schema migrations. If policy changes from 10 to 8 items, tests pinpoint the affected domain rule immediately.

### Unit testing the service with a fake transaction

The service can be tested with a fake implementation of the transaction port:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    private static ReservationTransactions fake(
            StockRepository stock,
            ReservationRepository reservations) {
        return new ReservationTransactions() {
            @Override
            public <T> T execute(Work<T> work) {
                return work.run(stock, reservations);
            }
        };
    }

    @Test
    void invalidInputDoesNotTouchRepositories() {
        StockRepository stock = mock(StockRepository.class);
        ReservationRepository reservations = mock(ReservationRepository.class);
        ReservationService service = new ReservationService(
                new ReservationPolicy(), fake(stock, reservations));

        assertThrows(InvalidReservationException.class,
                () -> service.place(new PlaceReservation(1L, 99)));

        verifyNoInteractions(stock, reservations);
    }

    @Test
    void noStockDoesNotInsertReservation() {
        StockRepository stock = mock(StockRepository.class);
        ReservationRepository reservations = mock(ReservationRepository.class);
        when(stock.decreaseIfAvailable(7L, 3)).thenReturn(false);
        ReservationService service = new ReservationService(
                new ReservationPolicy(), fake(stock, reservations));

        assertThrows(OutOfStockException.class,
                () -> service.place(new PlaceReservation(7L, 3)));

        verify(stock).decreaseIfAvailable(7L, 3);
        verifyNoInteractions(reservations);
    }

    @Test
    void successReturnsReservationId() {
        StockRepository stock = mock(StockRepository.class);
        ReservationRepository reservations = mock(ReservationRepository.class);
        when(stock.decreaseIfAvailable(7L, 3)).thenReturn(true);
        when(reservations.insert(7L, 3)).thenReturn(501L);
        ReservationService service = new ReservationService(
                new ReservationPolicy(), fake(stock, reservations));

        assertEquals(501L,
                service.place(new PlaceReservation(7L, 3)));
        verify(stock).decreaseIfAvailable(7L, 3);
        verify(reservations).insert(7L, 3);
    }
}
```

`ReservationServiceTest` relies on **JUnit 5 + Mockito**; configure test dependencies accordingly. This fake transaction **does not really commit or roll back**, as it tests **business orchestration**. It does not prove both SQL statements are atomic or that the DB prevents overselling: those require JDBC integration tests.

## 19. Testing JDBC adapters and transactions on a real database

Never mock `PreparedStatement.executeUpdate()` returning 1 and claim oversell protection works under concurrent transactions. Run integration tests with production-like DBs, drivers, and pools (such as **Testcontainers PostgreSQL**, **HikariCP**, and JUnit Jupiter).

| Scenario | What to Verify |
| --- | --- |
| Product has 10, reserve 3 | Stock becomes 7, exactly one reservation with quantity 3 |
| Product has 2, request 3 | Service reports out of stock, stock stays 2, no reservation created |
| Product does not exist | Adapter returns 0 update count, service creates no reservation |
| Input quantity 0 or 11 | Policy rejects before borrowing a connection |
| `INSERT reservations` violates FK/CHECK | Stock deduction rolls back in the same transaction |
| `PreparedStatement.executeUpdate()` throws | Connection/statement close, error preserves cause |
| `getGeneratedKeys()` returns no row | Stock deduction not committed; rolls back and reports error |
| Two concurrent requests exceeding stock | Only valid request(s) commit; stock never turns negative |
| Deadlock/serialization failure | Never reports fake success; retries whole transaction per policy |
| `commit()` drops connection | Reconciles via request ID, no blind write retry |
| Broken pool connection | Pool/driver does not hand out unsafe connections |
| Service scope completes | Active borrowed connections return to baseline, no open transactions left |

Real transaction test outline:

```text
Given: products(id=101, available_qty=5)
When: service.place(productId=101, quantity=3)
Then: available_qty=2 and reservations has 1 row

Given: products(id=102, available_qty=2)
When: service.place(productId=102, quantity=3)
Then: OutOfStockException; available_qty=2; no new reservation

Given: products(id=103, available_qty=5)
When: two transactions concurrently request quantity=4
Then: both reservations cannot succeed;
      available_qty stays non-negative; zero connection leaks
```

For concurrency tests, use `CountDownLatch`/barriers and finite timeouts so threads start together rather than relying on `Thread.sleep()`. Assert **final DB data** and active pool counts, not just repository call counts. Fault-injection tests dropping connections or forcing timeouts belong strictly in sandbox/test DBs, never production.

**Separate two levels of evidence:** unit tests can assert `ResultSet.close()`, `PreparedStatement.close()`, and `Connection.close()` were called; integration tests actually observe the pool reclaiming logical connections, real DB rollbacks, and zero lingering DB locks or cursors.

## 20. When is this model overkill?

Not every two-query utility needs dozens of interfaces. For a simple read-only lookup, a concise DAO with `try-with-resources` and clear mapping is enough:

```java
public Optional<String> findName(DataSource source, long id)
        throws SQLException {
    String sql = "SELECT name FROM customers WHERE id = ?";
    try (Connection con = source.getConnection();
         PreparedStatement ps = con.prepareStatement(sql)) {
        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            return rs.next()
                    ? Optional.ofNullable(rs.getString("name"))
                    : Optional.empty();
        }
    }
}
```

This snippet assumes imports for `java.sql.*`, `javax.sql.DataSource`, and `java.util.Optional`. It merely reads data with no policies; using `Optional.empty()` when `name` is `NULL` cannot tell a missing row from a `NULL` column. If the schema enforces `name NOT NULL`, the mapper should detect unexpected nulls and throw.

Pragmatic triggers for adding layers:

- A business rule is shared across use cases or changes often.
- One transaction coordinates two or more repositories.
- Service code contains `SQLException`, `setLong()`, `rs.next()`, or `Connection`.
- Business unit tests have to stub complex `ResultSet`/driver mocks just to test an `if`.
- You need to swap storage or run batch/background jobs while reusing business rules.

Layering exists to **reduce coupling and improve clarity**, not to create interfaces for every SQL query at all costs.

## 21. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Putting "max 10 per order" inside `JdbcStockRepository` | Domain coupled to SQL, hard to unit-test | Pure Java `ReservationPolicy` |
| Service calling `ResultSet.next()` directly | Leaks JDBC API into business logic | Adapter maps to DTOs/domain objects |
| Each DAO borrows its own connection in a multi-step use case | Separate transactions, partial commits | Unit of Work sharing one connection |
| `SELECT` stock then unconditional `UPDATE` | Race / overselling | Atomic UPDATE, versioning, or locking |
| Catching every `SQLException` as "out of stock" | Masks outages/SQL bugs as business outcomes | Ports return typed outcomes; errors retain cause |
| Running DB-dependent policies solely before transactions | Acts on stale reads | Check and write inside same transaction / atomic SQL |
| Domain entities inspecting vendor SQLState | Loses independence, hard to test | Error translator in adapter |
| Repository sending email after `INSERT` | External side effects do not roll back | Service / outbox and idempotency |
| Returning unclosed `ResultSet`/`Stream` | Early caller exit leaks connections | Scoped DTOs, pages, or callbacks |
| Relying on transactions without PK/FK/CHECK | Other writers can corrupt data | Add DB constraints |
| Treating `commit()` timeout as guaranteed failure | Retries can duplicate records | Stable request IDs and reconciliation |
| DAO shutting down the entire pool after a SQL error | Breaks all other requests | Only the lifecycle owner closes the pool |
| Logging full `PreparedStatement`/bind values | Leaks PII and secrets | Log query IDs and safe metadata |
| Creating fake abstractions whose implementations still open separate connections | Looks "clean" while atomicity is broken | Test real transaction contracts |
| Building 12 wrapper classes for simple CRUD | Needless complexity | Layer proportionally to change rate and real responsibilities |

## 22. Practice exercises

**Exercise 1 — Classify responsibilities.** A `createOrder()` method includes "check if customer is suspended," "max 10 line items," "`ps.setLong(1, id)`," "`rs.next()`," "rollback on error," "compute discounted total," and "insufficient stock." Assign each to domain, application, repository adapter, transaction runner, or database constraint. Explain why some invariants belong in two layers.

**Exercise 2 — Refactor a policy-mixing DAO.** Refactor Section 1's anti-pattern into `ReservationPolicy`, `StockRepository`, `ReservationRepository`, `ReservationService`, and `JdbcReservationTransactions`. Explain which rules test without a DB and which SQL guards concurrent writes.

**Exercise 3 — Verify atomicity.** When `UPDATE products` succeeds yet `INSERT reservations` fails due to an FK/constraint error, what must the transaction do? Write an integration test verifying both stock and reservation counts. Why isn't a Mockito test verifying `rollback()` was invoked sufficient?

**Exercise 4 — Inventory race.** Two requests each reserve 4 items from stock of 5. Write a concurrency test and explain why `UPDATE ... WHERE available_qty >= ?` is safer than `SELECT available_qty` followed by a Java-side check before updating.

**Exercise 5 — Ambiguous commit failure.** Connection drops after sending `COMMIT`. Design an API accepting `request_id` plus `UNIQUE(request_id)` in the DB to reconcile status on retry. Explain the boundary between JDBC transactions and external side effects.

**Exercise 6 — Mapper vs. policy.** If `ResultSet.getBigDecimal("price")` returns `null` contrary to schema, does handling it belong in the mapper or policy? Where does a business rule capping maximum discount belong?

**Exercise 7 — Large streams.** A repository returns `Stream<Order>` backed by `ResultSet`, and the caller invokes `findFirst()` and forgets to close. Redesign using an in-scope callback/visitor with early termination and timeouts without leaking `ResultSet` to the service.

**Exercise 8 — Evaluate complexity.** Does a daily batch job executing a single `UPDATE` need full repository ports and a transaction adapter? State decision criteria based on business volatility, atomicity needs, and testability.

## 23. JDBC DAO/Repository design checklist

- [ ] Do domain policies express **business rules** without importing `java.sql` or depending on driver names/SQLState?
- [ ] Does the application service orchestrate use cases rather than iterating `ResultSet` or binding `PreparedStatement`?
- [ ] Do repository ports return DTOs/domain values or explicit outcomes rather than `Connection`/`ResultSet`?
- [ ] Do JDBC adapters use parameterized SQL, map types/`NULL` accurately, and close statements/result sets with `try-with-resources`?
- [ ] Does only the transaction owner open/close the `Connection` for multi-step use cases while repositories share that connection?
- [ ] Are `commit/rollback` and primary/suppressed exception preservation handled on cleanup errors?
- [ ] Do you avoid blindly resetting `autoCommit` when rollback failed or connection state is unsafe?
- [ ] Are concurrency-sensitive writes guarded via atomic SQL, optimistic locking, locks, or proper isolation?
- [ ] Does the database enforce PK/FK/UNIQUE/CHECK constraints for critical data invariants?
- [ ] Are validation/out-of-stock outcomes cleanly separated from `SQLException`/timeouts/ambiguous commits?
- [ ] Do write retries or event publications have contractual idempotency/checkpoints/outboxes?
- [ ] Are there DB-free domain/service unit tests alongside real-driver/DB integration tests for concurrency and transactions?
- [ ] Do you avoid logging PII/secrets in SQL logs or leaking raw DB exceptions over HTTP?
- [ ] Are JDBC resources kept inside scope and never used by async callbacks after connections close?
- [ ] Is abstraction complexity proportional to actual rule count, repository count, and maintenance needs?

In **JDBC**, a DAO's quality is measured by more than valid SQL or closing resources. Data access code should do **one narrow job** well: execute parameterized SQL, convert types and outcomes, and guard local resources; the transaction adapter manages `Connection` and atomicity; the application/domain holds **business intent and decisions**. Keeping these three responsibilities distinct minimizes JDBC edits when business rules change, speeds up unit tests, and lets integration tests focus on true database risks: concurrency, rollbacks, ambiguous commits, driver quirks, and connection leaks.
