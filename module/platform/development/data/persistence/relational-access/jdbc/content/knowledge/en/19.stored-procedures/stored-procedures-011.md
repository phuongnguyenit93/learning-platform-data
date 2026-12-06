# Evaluating Portability and Maintenance Cost When Using Stored Procedures in JDBC

**Stored procedures** allow placing part of data-manipulation logic inside the database and invoking it from a Java application. In **JDBC**, we typically use `CallableStatement` to pass parameters, execute the procedure, and receive results. This organization can reduce round trips between the application and the database, group tightly coupled data operations together, and support execution-permission control. In return, business code gains a component running inside the DBMS: procedural languages, transaction handling, data type definitions, deployment pipelines, and testing can differ substantially across products.

This lesson belongs to the **Stored Procedures** chapter. The focus is on **evaluating portability and total maintenance cost** when using stored procedures in a Java system accessing relational databases through drivers, `DataSource`, `PreparedStatement`, `CallableStatement`, and `ResultSet`. The goal is to establish decision criteria grounded in business requirements, rather than treating stored procedures as universally good or universally bad.

## 1. Viewing Stored Procedures as a Placement Choice for Logic

Suppose an inventory management system must deduct a product quantity conditionally: deduct only if enough stock remains. There are at least two options.

**Option A — Parameterized SQL directly in Java:**

```java
String sql =
        "UPDATE inventory " +
        "SET available = available - ? " +
        "WHERE product_id = ? AND available >= ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, quantity);
    statement.setLong(2, productId);
    statement.setInt(3, quantity);

    int affectedRows = statement.executeUpdate();
    boolean reserved = affectedRows == 1;
}
```

This `UPDATE` expresses a direct conditional mutation at the database. If `product_id` is unique, the affected row count tells whether stock was deducted. Validate `quantity > 0` before running and consider a non-negative constraint on the table. When an order involves multiple operations, the transaction-owning layer still manages `commit()`/`rollback()`.

**Option B — Calling a procedure deployed in the database:**

```text
Java service
    │ reserveStock(productId, quantity)
    ▼
InventoryRepository
    │ CallableStatement.execute()
    ▼
Database procedure reserve_stock
    ├─ Check condition
    ├─ Update inventory
    └─ Return result code
```

A stored procedure can bundle check and update steps on the database side. Yet **moving logic into a procedure does not automatically guarantee atomicity, consistency, or performance**: you still must examine the SQL inside, isolation levels, locks, transactions, and constraint design.

When a business action needs only **a single atomic `UPDATE` statement**, Option A already has an advantage in simplicity and does not inherently cause extra network round trips. Stored procedures are usually more worth considering when **multiple SQL steps are tightly coupled** or when multiple applications need to share a stable data API.

## 2. JDBC Standardizes the Call Interface, Not the Entire Procedure

JDBC provides a relatively uniform communication layer:

| JDBC API | Role |
| --- | --- |
| `Connection.prepareCall(sql)` | Creates a `CallableStatement` to call a routine |
| `CallableStatement.setXxx(index, value)` | Passes `IN` parameters or the input side of `INOUT` |
| `CallableStatement.registerOutParameter(index, sqlType)` | Registers `OUT`/`INOUT` parameters before execution |
| `execute()` | Runs a procedure that may yield rows, affected row counts, or multiple results |
| `getXxx(index)` | Retrieves output parameters according to type and driver contract |
| `getResultSet()`, `getUpdateCount()`, `getMoreResults()` | Iterates through results of a multi-result statement |
| `DatabaseMetaData` | Inspects advertised support for procedures, parameters, and JDBC capabilities |

Common *JDBC escape syntax* form:

```java
// Procedure taking three parameters: IN, IN, OUT.
String call = "{call reserve_stock(?, ?, ?)}";
```

For functions with a return value, escape syntax commonly uses `{? = call function_name(?)}`. However, **procedures and functions are not the same kind of routine across all DBMSs**; exact call syntax and how drivers translate escape syntax can depend on driver, configuration, and version.

What JDBC **does not fully standardize**:

- The language used to write the procedure body: PL/pgSQL, PL/SQL, T-SQL, SQL/PSM, or proprietary variants.
- `CREATE PROCEDURE` syntax, variable declarations, branching, loops, exception catching, returning `ResultSet`s, or cursors.
- SQL types accepted/returned by procedures, especially arrays, objects/records, table-valued parameters, `REF CURSOR`, and user-defined types.
- Privileges to create/alter/execute routines, `DEFINER`/`INVOKER` models, role inheritance, and schema placement.
- Rules on whether `COMMIT`/`ROLLBACK` is allowed inside a procedure.
- Count, ordering, and handling of update counts/result sets when one call produces multiple results.

Therefore, **having Java code using `CallableStatement` compile does not mean a procedure can be moved intact from database A to database B**.

## 3. A Stored Procedure Contract from the Java Perspective

To visualize maintenance costs at the boundary between Java and the database, suppose the database has a routine with the following **illustrative** contract:

```text
reserve_stock(
    p_product_id  IN  BIGINT,
    p_quantity    IN  INTEGER,
    p_status      OUT INTEGER
)

p_status = 1: stock reserved
p_status = 0: insufficient stock or product not found
```

This is a **conceptual contract**. Before running, the routine must be created using valid syntax for the target DBMS; `OUT` definitions and driver type mappings must be tested individually.

Java example:

```java
import javax.sql.DataSource;
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

public final class InventoryProcedureGateway {
    private final DataSource dataSource;

    public InventoryProcedureGateway(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        String call = "{call reserve_stock(?, ?, ?)}";

        try (Connection connection = dataSource.getConnection();
             CallableStatement statement = connection.prepareCall(call)) {

            statement.setLong(1, productId);
            statement.setInt(2, quantity);
            statement.registerOutParameter(3, Types.INTEGER);

            statement.execute();

            // Illustrative contract assumes the driver has made OUT
            // available here and the procedure returns no result sets.
            int status = statement.getInt(3);
            if (statement.wasNull()) {
                throw new SQLException(
                        "reserve_stock returned NULL status");
            }

            if (status == 1) {
                return true;
            }
            if (status == 0) {
                return false;
            }
            throw new SQLException(
                    "Unexpected reserve_stock status: " + status);
        }
    }
}
```

Points to verify during integration:

1. **Parameter indices start at 1**, and `IN`/`OUT` positions must match the actual database definition. For functions with a return value, parameter positions shift due to the return slot.
2. `registerOutParameter(3, Types.INTEGER)` describes the expected JDBC type; the actual output column/type must be compatible with the driver.
3. The example works with a single `OUT` code, with **no `ResultSet` or update count to iterate**. If a procedure returns multiple results, consume them per JDBC and driver requirements before reading `OUT` when needed.
4. `try-with-resources` closes `CallableStatement` and then `Connection`. With a pool, closing the logical connection typically returns usage rights to the pool.
5. The question "does the procedure commit itself?" must have an explicit answer in the contract. The example acquires its own connection and does not open a multi-step transaction; if called inside a service's transaction, accept `Connection` from the owner instead of borrowing another connection.
6. Returning `0` for both "product does not exist" and "insufficient stock" discards distinguishing information. If the service needs to handle them differently, that becomes a **versioned contract change** for the procedure, not merely an internal SQL rewrite.

This is where maintenance cost arises: **a database change can simultaneously require updating Java code, JDBC tests, and business behavior**.

## 4. Layers of Portability

Saying "JDBC supports multiple databases" is true at the API layer, yet dependency layers must be separated.

| Layer | Relative Portability | Parts Likely to Change |
| --- | --- | --- |
| Java calling JDBC | Fairly high with standard APIs | Driver/DataSource config, proprietary types, SQLStates |
| Standard relational SQL | Medium | SQL functions, data types, quoting, pagination, `RETURNING`, upsert syntax |
| Procedure call syntax | Medium to low | `CALL`/`EXEC`, function vs. procedure, OUT/INOUT, how driver interprets escape syntax |
| Procedure body code | Usually low | Language, exception handlers, cursors, dynamic SQL, transactions, privileges |
| Special data types and multi-results | Usually low | `REF CURSOR`, `ARRAY`, user-defined types, table-valued parameters |
| Deployment and operations | Infrastructure-dependent | Migration privileges, schema-versioning tools, monitoring, DDL rollback |

**Portability has multiple levels:**

- **Portable Java interface:** code calling `DataSource` and `CallableStatement` changes little.
- **Portable routine contract:** names, parameter types, errors, and results remain equivalent when changing databases.
- **Portable routine implementation:** the stored procedure body runs nearly unchanged on the new product.

These three levels are not equivalent. An application may keep the same Java interface while rewriting every procedure and integration test suite when switching DBMSs.

### Examples of differences across DBMSs

| DBMS | Specifics Affecting Migration Cost |
| --- | --- |
| **PostgreSQL** | Has both `CREATE FUNCTION` and `CREATE PROCEDURE` (procedures/`CALL` since PostgreSQL 11). PL/pgSQL, set-returning types, cursors, and transaction rules differ from other products. How the driver translates procedure/function escape syntax requires checking configuration. |
| **Oracle Database** | PL/SQL, packages, overloading, `OUT`/`IN OUT`, and `REF CURSOR` often produce feature-rich interfaces. PL/SQL transactions and errors follow distinct rules. |
| **SQL Server** | T-SQL, `EXEC`, `OUTPUT`, return status, result sets/update counts, and table-valued parameters have specific conventions; one routine can emit multiple results. |
| **MySQL** | `CREATE PROCEDURE`, `IN`/`OUT`/`INOUT`, and MySQL's stored-program syntax; transaction behavior depends on storage engine. `DELIMITER` seen in guides is a CLI client directive, not SQL to send over JDBC. |

This table highlights **areas requiring testing**. Do not assume every case across products or versions works identically. For example, calling a procedure, calling a function, and receiving a cursor on one driver may require special syntax or settings even though JDBC code uses `CallableStatement`.

### How can coupling be contained?

Define a clear Java interface:

```java
public interface InventoryGateway {
    boolean reserve(long productId, int quantity);
}
```

And two implementations, one using `PreparedStatement` and one using `CallableStatement`:

```text
       InventoryService
             │
        InventoryGateway
             │
       ┌─────┴─────┐
       ▼           ▼
   SqlGateway  ProcedureGateway
       │           │
 PreparedStatement CallableStatement
       └─────┬─────┘
             ▼
          Database
```

When switching DBMSs or strategies, the service still communicates through the **business contract**. Yet this adapter layer only **isolates the dependency**; it does not eliminate the effort of porting DDL, data, transaction semantics, concurrency correctness, and tests.

## 5. Where Do Maintenance Costs Lie?

The total cost of ownership of a procedure is not just SQL line count. Factor in the work of developers, DBAs, operations, and QA throughout the feature's lifecycle.

| Category | Easily Overlooked Costs | Questions When Evaluating |
| --- | --- | --- |
| Contract design | Routine name, parameter count/order/types, error codes, result shape | Does Java depend directly on parameter order or vendor types? |
| Development | Writing proprietary procedural languages and reviewing SQL | Does the team have strong skills to debug PL/SQL, PL/pgSQL, or T-SQL? |
| Schema changes | Procedure body depends on tables, columns, indexes | Renaming a column breaks how many procedures? |
| Deployment | Database migrations must coordinate with app releases | Can two versions of the application run simultaneously? |
| Testing | Java unit tests do not execute real routine bodies | Are there integration tests against the exact DB version and concurrency errors? |
| Debugging | Java stack traces stop at the routine call | Are there database-side logs, tracing, plans, and metrics? |
| Operations | `EXECUTE` rights, roles, locks, timeouts, deadlocks | Are there privilege policies and performance observability for routines? |
| DBMS migration | Rewriting routines and data-processing rules | Must two implementations be maintained in parallel? |
| Recoverability | DDL, procedure versioning, deployment rollback | Is there a safe rollback path if the new app version fails? |

### Cost of contract changes

Suppose `reserve_stock` currently takes `(product_id, quantity, status OUT)`. New requirements ask to also return a batch ID and distinguish three states: reserved, out of stock, and product missing. A small business change may entail:

1. Modifying the routine definition and body in the database.
2. Updating `CallableStatement`: placeholder count, `registerOutParameter(...)`, `getXxx(...)`, and result mapping.
3. Adjusting interfaces/repositories/services and tests.
4. Coordinating the database version with older Java instances still running.
5. Preparing a recovery plan if the migration or new app release hits errors.

If you alter an existing signature while older instances are still calling it, old calls may fail immediately. A safer rollout is creating a **new versioned routine** or adding a compatibility wrapper per DBMS capabilities, deploying the new app, shifting traffic, and dropping the old routine once verified unused. Never assume all products handle routine overloading or default parameters the same way.

## 6. Transactions and Errors: Portability Is Also Correctness

Putting multiple SQL commands inside a stored procedure does not automatically set the right transaction boundary. You must clearly answer **who owns `commit()` and `rollback()`**.

Two models must be distinguished:

- **Application owns the transaction:** the service borrows a `Connection`, sets `autoCommit=false`, calls multiple DAOs or procedures on the same connection, and calls `commit()` or `rollback()`. The procedure is designed **not to terminate the caller's transaction itself**.
- **Procedure owns the transaction:** transaction logic lives in the database subject to DBMS rules; calling the routine inside an outer transaction may be forbidden or behave unexpectedly.

These two models cannot automatically substitute for each other. For example, some DBMSs only permit transaction control inside a procedure under specific calling contexts, while other products behave differently. Therefore, the routine contract must state clearly **whether it may be called inside an application transaction**.

### Java code when the service owns the transaction

```java
// Illustrates a service method that has established
// ownership of Connection and the transaction.
try (Connection connection = dataSource.getConnection()) {
    boolean oldAutoCommit = connection.getAutoCommit();
    if (!oldAutoCommit) {
        throw new SQLException(
                "Expected a connection outside an active transaction");
    }

    connection.setAutoCommit(false);
    boolean ended = false;
    Throwable primary = null;

    try {
        // Helpers inside use this exact connection.
        reserveUsingProcedure(connection, productId, quantity);
        insertReservation(connection, orderId, productId, quantity);

        connection.commit();
        ended = true;
    } catch (SQLException | RuntimeException | Error failure) {
        primary = failure;
        try {
            connection.rollback();
            ended = true;
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    } finally {
        if (ended) {
            try {
                connection.setAutoCommit(oldAutoCommit);
            } catch (SQLException restoreFailure) {
                if (primary != null) {
                    primary.addSuppressed(restoreFailure);
                } else {
                    throw restoreFailure;
                }
            }
        }
    }
}
```

This is an **illustrative snippet** where `reserveUsingProcedure(...)` and `insertReservation(...)` are application-implemented helpers sharing the same connection without committing themselves. It assumes the procedure **does not alter the transaction itself**. If rollback fails, connection state may be uncertain; **do not re-enable `autoCommit=true` out of habit**, because doing so could commit un-reverted changes. With a pool, maintain a policy to **discard suspect connections** per pool API. `commit()` failing due to a dropped connection can also leave the server outcome indeterminate.

### Business errors vs. JDBC errors

Routines can report results via `OUT` codes, SQL exceptions, return statuses, or result sets. These mechanisms are not equivalent across DBMSs. Design clear conventions:

| Event | Representation to Consider |
| --- | --- |
| Insufficient stock | Defined business result code or structured result |
| Product does not exist | Distinct result if the service needs to differentiate |
| Unique/foreign key violation | `SQLException` translated into a DAO data-access error |
| Deadlock or serialization failure | Transaction rolled back; application may perform bounded retries of the whole transaction |
| Connection error during run or commit | Investigate whether the operation already completed; require idempotency if retrying |
| Routine signature changed | Integration/deployment bug; do not blindly retry |

Never use `SQLException.getMessage()` or unverified vendor codes as a public business contract. For critical data, preserve `SQLState`, driver error code, `getNextException()`, and cause for internal diagnostics.

## 7. Are Stored Procedures Faster Than Java SQL?

**There is no universal guarantee.** You must measure with identical data, indexes, workloads, and isolation levels. A procedure can help when:

- Reducing multiple network round trips for a workflow composed of several SQL statements.
- Moving computations close to large datasets, avoiding pulling many rows to Java only to send results back to the database.
- Reusing identical data logic across multiple applications, reducing the risk of divergent implementations.
- Granting table access through a scoped set of routine execution permissions per a tested security design.

Yet stored procedures also carry costs:

- SQL inside can still suffer from poor query plans, missing indexes, or long-held locks.
- Multi-step sequential logic in the database can lengthen transactions and increase resource contention.
- Round-trip savings are negligible if the business operation is already a single `UPDATE` as in Section 1.
- Plan caching, parameter sniffing, recompilation, and profiling tools differ across DBMSs.
- Returning multiple `ResultSet`s or large payloads may not reduce data transfer as expected.

**How to benchmark properly:** compare the procedure option against a `PreparedStatement` option with identical transaction semantics, inputs, indexes, row counts, and concurrency conditions. Measure end-to-end time (including network), CPU/database load, round-trip count, p95/p99 latency, lock wait, and error rates. Test under concurrent load; a single run on a developer laptop is insufficient to conclude.

Avoid concluding "logic in the database is always faster than logic in Java." If the database is already the most constrained resource, shifting more work onto the database can reduce overall throughput.

## 8. Security, Privileges, and Observability

Stored procedures allow granting **EXECUTE** privileges on a routine without granting direct table privileges to callers, depending on the database's permission model. This can be advantageous when encapsulating sensitive data operations. Still, verify:

- Does the routine run with **invoker** or **definer** rights, and can it switch roles/schemas?
- Does dynamic SQL inside the procedure concatenate input data? Stored procedures **do not automatically prevent SQL injection** if they unsafely build SQL strings internally.
- Does `EXECUTE` permission expose broader data access than intended?
- Can you monitor routine execution time, updated row counts, lock waits, timeouts, and internal errors?
- Do logs contain sensitive data, raw SQL text, or user parameters?

For example: Java calling `CallableStatement` with `?` placeholders is good practice. Yet if the procedure uses unsafe string interpolation in dynamic SQL, injection risks still exist **inside the database**.

In tracing, a `reserve_stock` span in Java only shows the duration of the call. To see individual sub-queries, lock waits, or execution plans, database-side monitoring tools are required. This operational overhead must be counted when deciding to place logic in stored procedures.

## 9. Source Control, Schema Migrations, and Safe Deployment

Procedure code must be treated as **versioned application code**, not ad-hoc statements edited manually by DBAs outside change history.

Practical workflow:

1. **Store routine definitions in version control** alongside ordered migrations.
2. **Test migrations from older database states** and on fresh databases, not just manually on an already-patched environment.
3. **Define deployment privileges** for routines, `EXECUTE` rights for the application account, and how they are preserved after replacing a routine.
4. **Specify the parameter/result contract** (names, order, types, `NULL`, return codes, exceptions, transaction ownership).
5. **Deploy backward-compatibly** when old and new Java instances coexist: add the new routine first, gradually migrate applications, and remove the old routine later.
6. **Monitor post-release:** missing-routine errors, signature mismatches, locks, timeouts, wrong outputs, and impacts on related SQL.
7. **Prepare rollback** for both application and database within DBMS limits; a migration cannot always be undone cleanly via reverse DDL.

Migration tools help track history and change ordering, yet require proper configuration for the DBMS's routine syntax (such as statement delimiters and escapes). Never assume running multiple DDL statements rolls back atomically on every database.

### Backward compatibility in practice

Suppose `reserve_stock` v1 has one numeric `OUT` parameter; v2 needs to add warehouse details and estimated delivery date. You can deploy as follows:

```text
DB v1:
    reserve_stock_v1(...)

Deploy expanded DB:
    reserve_stock_v1(...)
    reserve_stock_v2(...)

Deploy new Java:
    Old Java → reserve_stock_v1(...)
    New Java → reserve_stock_v2(...)

After verifying no old Java remains:
    remove reserve_stock_v1(...) per release process
```

This "expand → migrate → contract" pattern avoids breaking older running applications with abrupt signature changes. You can choose versioned routine names, schema versions, or compatibility adapters depending on DBMS features and project naming conventions.

## 10. Testing Strategy to Keep Maintenance Costs Measurable

Mocking `CallableStatement` in unit tests alone is insufficient to prove a routine works properly. At least three test layers are needed:

| Test Layer | What Must Be Verified |
| --- | --- |
| Java unit tests | Parameter mapping, `OUT`/`NULL` handling, repository contract, behavior on `SQLException` |
| Integration tests with a real database | Routine exists, exact signature, data types, privileges, transactions, and results on the specific driver and version |
| Concurrency/performance tests | Locks, deadlocks, serialization failures, network round trips, timeouts, throughput, and correctness under concurrent requests |

Core test cases for `reserve_stock`:

- Product has sufficient stock → updates exact quantity and returns success.
- Insufficient stock → does not decrease stock; returns proper business outcome.
- Product does not exist → returns status per contract, not confused with out-of-stock if the service distinguishes them.
- `quantity=0` or negative → consistent validation in both Java and database.
- Two transactions concurrently reserving the last units → no overselling, given real constraints and isolation levels.
- Calling the procedure in the same transaction as another write → if the later write fails, both roll back per contract.
- Routine signature changed or privilege revoked → DAO detects the integration error and alerts the right team.
- Driver returns unexpected `OUT` or `NULL` → Java handles it according to contract.
- Database slows down or drops connection → application does not retry a side-effecting call when commit state is unknown.
- If a second database is supported → **the exact same behavioral test suite** must run against both implementations.

For routines returning `ResultSet`, cursors, or multiple results, add tests for reading order, resource closing, update counts, and when the driver permits reading `OUT` parameters. For `CALL` statements with multiple side-effecting steps, test mid-execution failures and transaction behavior rather than only the "happy path."

## 11. Decision Matrix: When Is a Stored Procedure Worth Using?

Use the criteria below to evaluate each case. Any 1–5 rating is a **qualitative discussion aid**, not an objective score or benchmark result.

| Criterion | Favors `PreparedStatement` and SQL in Java | Favors Stored Procedure |
| --- | --- | --- |
| Data logic | A few clear SQL statements easily grouped in a Java transaction | Many tightly coupled data steps reused across multiple applications |
| Portability | Plans to support multiple DBs or frequently switch products | Willing to commit long-term to a single DBMS |
| Team skills | Java/SQL are primary strengths; limited routine code-review support | Strong procedural SQL, DBA, and monitoring expertise |
| Rate of change | Business rules evolve frequently with Java releases | Data rules are relatively stable; strong migration pipeline |
| Performance | A single SQL statement or batch already meets latency goals | Real benchmarks show substantial reductions in round trips/CPU/data transfer |
| Access control | Existing table privileges and APIs provide sufficient control | Need a database-side execution interface under strict permission policies |
| Testing & ops | Lacks DB integration testing and routine observability | Has CI with real databases, versioned migrations, tracing, and rollback |

### Applying to two sample problems

**Scenario 1: updating an order's status.** One statement:

```sql
UPDATE orders
SET status = ?
WHERE id = ? AND status = ?;
```

`PreparedStatement` keeps code concise, uses placeholders, and checks affected rows. If this is the entire operation, a dedicated stored procedure adds files to maintain without noticeable performance gain.

**Scenario 2: processing large data reconciliation involving multiple aggregations and updates.** If pulling large datasets to Java and pushing updates back creates excessive round trips and network traffic, a routine may be worth testing. Still compare it against alternatives like `INSERT ... SELECT`, joined `UPDATE`, batching, or chunked queries. If choosing a procedure, mandate a migration plan, integration tests, lock/timeout monitoring, and explicit transaction management.

Do not build routines merely to wrap every single `SELECT` query; nor force **all** multi-step data logic into Java when the database offers sound mechanisms to protect data invariants. Base the decision on concrete requirements and measured evidence.

## 12. Practice Exercise: Evaluating Cost Instead of Only Writing a Procedure

A suitable team exercise for the JDBC module:

1. Create table `inventory(product_id BIGINT PRIMARY KEY, available INTEGER NOT NULL)` with a non-negative constraint if appropriately supported by the database.
2. Implement `InventoryGateway` using `PreparedStatement` with a conditional `UPDATE`; check the affected row count.
3. Write an equivalent `reserve_stock` routine in your DBMS, calling it with `CallableStatement` using two `IN` and one `OUT` parameter per appropriate syntax/driver.
4. Design two concurrency tests reserving the last items, verifying no overselling and determining how the transaction rolls back when another operation fails.
5. Compare JDBC call count, network round trips, latency, lock waits, number of files touched on contract changes, and migration effort for both approaches.
6. Suppose you must migrate from the current DB to another DBMS. List every concrete item needing changes: DDL, routine body, call syntax, `OUT` types, errors, and integration tests.
7. Write a short *architecture decision record*: which option you choose, supporting metrics, accepted risks, and conditions for revisiting the decision.

### Self-Assessment Questions

- `CallableStatement` is a standard API; why does that not guarantee a procedure body ports intact between SQL Server and PostgreSQL?
- When `execute()` succeeds and `getInt(3)` returns `0`, how does the application distinguish a valid status code from SQL `NULL`?
- If a procedure is renamed or its parameter order changes, which layers must be updated and tested?
- When a procedure executes `COMMIT` itself, what can happen to a service transaction spanning multiple DAOs?
- Does a procedure running faster in a single-threaded benchmark guarantee higher system throughput under concurrent write load?
- When app and database deployments are not simultaneous, what versioning approach is safer than directly modifying the signature of an actively used procedure?

## 13. Summary of Principles

1. **JDBC portability differs from procedure portability.** The `CallableStatement` API standardizes Java invocation, while procedure bodies, data types, and transactions remain heavily product-dependent.
2. **Evaluate the full lifecycle, not just lines of code.** Count migration overhead, schema coupling, testing, privileges, error observability, multi-version rollouts, and rollbacks.
3. **Keep contracts stable between services and DAOs.** A business interface isolates dependencies yet still requires verifying implementations on the target DB.
4. **Ensure proper transactions and error handling.** Clarify who commits/rolls back, preserve original `SQLException`s, and retry only under safe conditions.
5. **Measure with realistic workloads.** Compare procedures against parameterized SQL, batching, and set-based SQL before choosing them for performance.
6. **Bring routine code into the engineering workflow.** Version control, code review, migrations, integration testing against real databases, and backward-compatible deployments are essential maintenance practices.

**Conclusion:** stored procedures are a sound tool when keeping logic close to data, sharing across applications, enforcing privilege boundaries, or reducing round trips delivers verified benefits. With **JDBC**, a good choice balances those benefits against DBMS lock-in, contract-change overhead, testing, and long-term operations.
