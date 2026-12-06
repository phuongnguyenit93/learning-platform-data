# Representing Not Found, Duplicate Key, and Update Conflict in JDBC DAOs/Repositories

In the **DAO and Repository** chapter, the data access layer does more than run `SELECT`, `INSERT`, `UPDATE`, or `DELETE`. It must also answer an essential question for the business layer: **why did the operation not succeed?** A missing record, a unique-key violation, concurrent modification by someone else, and a database connectivity outage are completely different situations and should never be collapsed into a bare `false` or a vague generic exception.

For instance, an API updating a customer's email can see `UPDATE` affect 0 rows because the ID does not exist, because the record belongs to another tenant, or because the client's `version` is stale. Meanwhile, an `INSERT` can fail because the email collides with a `UNIQUE` constraint. If the repository returns `null` for all failures or catches every `SQLException` to report "not found," the app can display wrong messages, retry inappropriately, hide infrastructure failures, or accidentally leak data belonging to another tenant.

This lesson designs clear contracts between **DAO/Repository** and the service layer in JDBC applications: using `Optional` for missing lookups, classifying **duplicate key** via driver/DB-verified error codes, detecting **optimistic locking conflicts** through affected row counts and version columns, propagating SQL errors outside those three categories untouched, while managing transactions and testing real branches. Examples use standard JDBC APIs (`DataSource`, `Connection`, `PreparedStatement`, `ResultSet`); PostgreSQL SQLState codes are explicitly noted as **DBMS-dependent**.

## 1. Do not conflate three failure situations

Three cases commonly need distinct representation in a repository:

| Situation | Example | Common Signal | Business-Layer Response |
| --- | --- | --- | --- |
| **Not found** | `SELECT` by ID returns no row; `DELETE` removes no row | `ResultSet.next() == false` or `executeUpdate() == 0` under matching predicates | Return absent result; may map to HTTP 404 per API and security policy |
| **Duplicate key** | Creating a customer whose `(tenant_id,email)` already exists | DB rejects `INSERT`/`UPDATE` due to `UNIQUE` or `PRIMARY KEY` | Return duplicate-data error with clear business code; typically HTTP 409 |
| **Update conflict** | Two users read `version=5`; the second writes based on stale state | `UPDATE ... WHERE version=?` affects 0 rows | Ask caller to reload data and merge/retry; typically HTTP 409 |

Real systems also hit **connection drops, timeouts, foreign-key violations, `CHECK` violations, deadlocks, bad SQL, and driver misconfigurations**. Those are neither "not found" nor "duplicate key"; they must be classified separately or surfaced on the infrastructure error path for investigation.

### Why a `boolean` return API may not suffice

```java
boolean save(Customer customer); // What does false mean?
```

With that signature, `false` is ambiguous between not found, version conflict, and DB failure. Define named outcomes instead:

```java
enum CreateOutcome {
    CREATED,
    DUPLICATE_KEY
}

enum UpdateOutcome {
    UPDATED,
    STALE_OR_MISSING,
    DUPLICATE_KEY
}
```

`STALE_OR_MISSING` is **deliberately named**: when an `UPDATE` filtering on both `id` and `version` affects 0 rows, you cannot immediately tell whether the row was deleted or its version advanced. Section 6 explains how to distinguish them when business requirements truly demand it.

Outcome contracts should describe **verified facts**, not guessed root causes.

## 2. Define schema and invariants before writing the DAO

Assume a multi-tenant customer management schema on PostgreSQL:

```sql
-- Illustrative PostgreSQL DDL, applied via migration identity.
CREATE SCHEMA app;

CREATE TABLE app.customer (
    id           BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    email        VARCHAR(255) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_customer_tenant_email UNIQUE (tenant_id, email)
);
```

Here `id` is supplied by the caller to keep the example focused on error representation; real systems can use `IDENTITY` or generated keys after verifying driver support. `tenant_id` scopes authorization on every query. `version` increments on updates, enabling detection of stale reads.

Two key constraints:

- **`PRIMARY KEY(id)`:** no two customers share an ID. A duplicate-key error can originate from the ID, not solely the email.
- **`UNIQUE(tenant_id,email)`:** within a tenant, emails cannot repeat. Two different tenants **can** use the same email if business rules permit.

Do not rely solely on a `SELECT` checking whether an email exists before `INSERT`. When two transactions run concurrently, both can observe "not found" before either writes. **The DB unique constraint** is the final source of truth.

### Interleaving causing a duplicate key

```text
Transaction A                         Transaction B
-------------                         -------------
SELECT email -> not found             SELECT email -> not found
INSERT tenant=7,email=x@example.com
                                      INSERT same tenant/email
COMMIT succeeds                       DB rejects due to UNIQUE
```

Exact execution order, locking, and error timing vary by DB and isolation level. The rule remains: **uniqueness must be enforced by the DB**, and the DAO translates the right violation into a business-meaningful outcome.

## 3. Not found: use `Optional` for single-row queries

For keyed `SELECT`s, a clear contract is:

```java
Optional<Customer> findById(long trustedTenantId, long id)
        throws SQLException;
```

`Optional.empty()` means **no row matched the query criteria** at read time. It does not indicate a DB error, nor does it distinguish a missing ID from an ID belonging to another tenant.

Example:

```java
String sql = """
        SELECT id, tenant_id, email, display_name, version
        FROM app.customer
        WHERE tenant_id = ? AND id = ?
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, trustedTenantId);
    ps.setLong(2, id);

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            return Optional.empty();
        }
        return Optional.of(new Customer(
                rs.getLong("id"),
                rs.getLong("tenant_id"),
                rs.getString("email"),
                rs.getString("display_name"),
                rs.getLong("version")));
    }
}
```

This snippet is a **method body** inside a class with `dataSource` and proper imports; `Customer` is the record defined in Section 5's repository example.

**Never return `null` or `Optional.empty()` inside `catch(SQLException)`.** On dropped connections, bad table names, or permission errors, the caller must know the query failed rather than thinking "customer does not exist."

In multi-tenant systems, `trustedTenantId` must come from server-verified identity, never raw client-supplied values. Returning `Optional.empty()` for another tenant's record can be an intentional security choice to avoid revealing object existence; design that policy in the authorization layer.

## 4. Duplicate key: never inspect error message strings

In JDBC, `executeUpdate()` can throw `SQLException` when the DB rejects an operation due to a unique constraint. Signals typically used for classification:

- `SQLException.getSQLState()`: standard SQL state code; PostgreSQL uses `23505` for `unique_violation`.
- `SQLException.getErrorCode()`: vendor-specific code; for example, MySQL drivers typically report `1062` for duplicate entry.
- `SQLIntegrityConstraintViolationException`: an exception subclass for certain constraint failures, though **not** exclusively duplicate keys; drivers are not guaranteed to throw this exact subclass either.
- `SQLException.getNextException()`: SQL errors can be chained. Traverse the chain when drivers attach details on linked exceptions.

Do not write:

```java
// WRONG: messages change across DBs, drivers, versions, and locales.
if (error.getMessage().contains("duplicate key")) {
    return CreateOutcome.DUPLICATE_KEY;
}

// WRONG: not every SQLState starting with "23" is a unique violation.
if (error.getSQLState().startsWith("23")) {
    return CreateOutcome.DUPLICATE_KEY;
}
```

SQLState class `23` denotes **integrity constraint violations** broadly, including foreign keys, `NOT NULL`, `CHECK`, and more. Also, `error.getSQLState()` can return `null`, so calling `startsWith` directly can throw a `NullPointerException` masking the original failure.

### PostgreSQL-specific error classifier

```java
import java.sql.SQLException;

public final class PostgresSqlErrorClassifier {
    private PostgresSqlErrorClassifier() {}

    public static boolean isUniqueViolation(SQLException failure) {
        for (SQLException current = failure;
             current != null;
             current = current.getNextException()) {
            if ("23505".equals(current.getSQLState())) {
                return true;
            }
        }
        return false;
    }
}
```

This is a **PostgreSQL adapter**, not universally portable logic. To support MySQL, SQL Server, or Oracle, write separate adapters based on **verified combinations of SQLState, vendor codes, and driver docs**. Never copy one DBMS's error code blindly to all databases.

Crucially, `23505` only tells you **some unique constraint failed**, not that it was definitely `uq_customer_tenant_email`. Because the table also has `PRIMARY KEY(id)`, an ID collision triggers it too. When business logic needs "email already exists" rather than generic "duplicate data," inspect the **constraint name** via vendor-specific APIs/metadata (if supported) matched against an allowlist of known constraints. Never guess constraint names by parsing `getMessage()`.

## 5. Repository example: three typed outcomes with infrastructure errors kept separate

The repository below targets **PostgreSQL** and `app.customer` from Section 2. It is a self-contained Java class relying only on standard JDBC APIs plus `PostgresSqlErrorClassifier`. Business outcomes use `Optional` or enums; **unrecognized SQL errors** continue propagating as `SQLException`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerJdbcRepository {
    public record Customer(
            long id, long tenantId, String email,
            String displayName, long version) {}

    public record NewCustomer(
            long id, long tenantId, String email, String displayName) {}

    public enum CreateOutcome {
        CREATED,
        DUPLICATE_KEY
    }

    public enum UpdateOutcome {
        UPDATED,
        STALE_OR_MISSING,
        DUPLICATE_KEY
    }

    private final DataSource dataSource;

    public CustomerJdbcRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Customer> findById(long trustedTenantId, long id)
            throws SQLException {
        String sql = """
                SELECT id, tenant_id, email, display_name, version
                FROM app.customer
                WHERE tenant_id = ? AND id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, trustedTenantId);
            ps.setLong(2, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        rs.getLong("id"),
                        rs.getLong("tenant_id"),
                        rs.getString("email"),
                        rs.getString("display_name"),
                        rs.getLong("version")));
            }
        }
    }

    public CreateOutcome create(NewCustomer customer)
            throws SQLException {
        Objects.requireNonNull(customer);
        Objects.requireNonNull(customer.email());
        Objects.requireNonNull(customer.displayName());

        String sql = """
                INSERT INTO app.customer (
                    id, tenant_id, email, display_name, version
                ) VALUES (?, ?, ?, ?, 0)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customer.id());
            ps.setLong(2, customer.tenantId());
            ps.setString(3, customer.email());
            ps.setString(4, customer.displayName());
            try {
                int count = ps.executeUpdate();
                if (count != 1) {
                    throw new SQLException(
                            "INSERT must affect exactly one row: " + count);
                }
                return CreateOutcome.CREATED;
            } catch (SQLException failure) {
                if (PostgresSqlErrorClassifier.isUniqueViolation(failure)) {
                    return CreateOutcome.DUPLICATE_KEY;
                }
                throw failure;
            }
        }
    }

    public UpdateOutcome updateEmail(
            long trustedTenantId,
            long id,
            long expectedVersion,
            String newEmail) throws SQLException {
        Objects.requireNonNull(newEmail);

        String sql = """
                UPDATE app.customer
                SET email = ?, version = version + 1
                WHERE tenant_id = ? AND id = ? AND version = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, newEmail);
            ps.setLong(2, trustedTenantId);
            ps.setLong(3, id);
            ps.setLong(4, expectedVersion);

            try {
                int count = ps.executeUpdate();
                if (count == 1) {
                    return UpdateOutcome.UPDATED;
                }
                if (count == 0) {
                    return UpdateOutcome.STALE_OR_MISSING;
                }
                throw new SQLException(
                        "UPDATE must not affect more than one row");
            } catch (SQLException failure) {
                if (PostgresSqlErrorClassifier.isUniqueViolation(failure)) {
                    return UpdateOutcome.DUPLICATE_KEY;
                }
                throw failure;
            }
        }
    }
}
```

The example uses Java 16+ for `record` and SQL text blocks; older Java versions can use standard data classes and regular string literals. `DataSource` here is assumed to supply fresh connections with `autoCommit=true`: each `INSERT` or `UPDATE` runs as **a single statement** within its own transaction boundary. When a workflow needs to write audit history, secondary rows, or update multiple tables together, the service must own **one transaction spanning all steps**, rather than calling per-method connection borrowers and assuming they share a transaction.

**Intentional contract boundaries:**

- `DUPLICATE_KEY` means PostgreSQL reported some unique constraint violation. It **does not assert the email collided** unless the specific constraint is verified.
- `STALE_OR_MISSING` means no row matched `tenant_id`, `id`, and `expectedVersion` **simultaneously** during the update. It does not distinguish "missing" from "stale version."
- Other `SQLException`s propagate upward. Timeouts, SQL errors, permission failures, lost connections, and other constraint failures are never masked behind either enum.
- For `UPDATE`, even if `newEmail` equals the current email, `version = version + 1` still modifies the row when matched; thus `count=0` is not confused with "unchanged values" on drivers configured to report changed rows. Always test affected-row semantics on your chosen DB/driver.
- The example does not verify tenant authorization itself; `trustedTenantId` must originate from server-side authentication context.

## 6. Update conflict: why `UPDATE count = 0` is not enough for 404

**Optimistic locking** avoids holding database locks while a user reads and edits data. When loading a record, the application reads `version`; on write, it asks the DB to apply the change only if `version` still matches:

```sql
SELECT id, email, version
FROM app.customer
WHERE tenant_id = ? AND id = ?;

-- After the user edits, send back the expectedVersion that was read:
UPDATE app.customer
SET email = ?, version = version + 1
WHERE tenant_id = ? AND id = ? AND version = ?;
```

Suppose both A and B read `version=7`:

| Step | Request A | Request B | DB State |
| --- | --- | --- | --- |
| 1 | `SELECT` → version 7 | | version 7 |
| 2 | | `SELECT` → version 7 | version 7 |
| 3 | `UPDATE ... WHERE version=7` → 1 row | | version 8 |
| 4 | | `UPDATE ... WHERE version=7` → 0 rows | version 8 |

If B ran `UPDATE ... SET email=? WHERE id=?` without checking `version`, B could silently overwrite A's email edit. With the version predicate, B learns **the update could not be applied against stale state**.

Yet 0 affected rows can stem from any of these cases:

| Situation | Result of `UPDATE ... WHERE tenant_id=? AND id=? AND version=?` |
| --- | --- |
| ID does not exist | 0 |
| ID exists under another tenant | 0 |
| ID in same tenant was deleted | 0 |
| ID in same tenant has higher version | 0 |
| ID in same tenant, version matches | Usually 1, if SQL/driver and constraints permit |

Accordingly, an honest repository contract returns **`STALE_OR_MISSING`** or a similar `NOT_APPLIED` outcome, **never turning every 0-row result into 404 automatically**.

### Can you re-read to tell them apart?

The service can run `findById(...)` after `UPDATE` returns 0:

- If re-reading finds the record within the tenant, the version likely changed.
- If missing, the record was deleted, never existed, or belongs to another tenant.

However, **this is not strictly atomic**: another transaction can delete or insert rows between the `UPDATE` and the follow-up `SELECT`. If the business requires an exact 404 vs. 409 decision within one atomic check, design the transaction, locking/conditions, and isolation level for your DB—for example, locking the row with `SELECT ... FOR UPDATE` (if supported) within the same transaction and verifying record and version before writing. Even then, account for tenant permissions, timeouts, deadlocks, and concurrent error handling.

For public APIs, not distinguishing cross-tenant records from non-existent IDs is often an intentional **security choice** to prevent existence disclosure. Never run an unfiltered cross-tenant query just to craft a "more accurate" 404/409 message.

## 7. Unique keys and versions can conflict at the same time

These two mechanisms guard **two different invariants**:

1. `UNIQUE(tenant_id,email)` ensures an email is not assigned to two different rows in the same tenant.
2. `WHERE version = ?` ensures a write does not overwrite concurrent edits to **the same row**.

For example, A and B edit **two different customers** to the same email. Both have matching versions, yet one `UPDATE` is rejected by `UNIQUE`. That is a **duplicate key**, not an optimistic conflict.

Conversely, A and B edit the same customer using the same `expectedVersion`: the later writer receives `STALE_OR_MISSING` without necessarily hitting a unique violation.

### Why pre-checking "does email exist?" before writing is not enough

```java
// Pre-checks only serve early user feedback:
if (!emailAlreadyExists(tenantId, email)) {
    insertCustomer(tenantId, email);
}
```

This snippet has a **race condition**: another request can insert the same email after `emailAlreadyExists` returns false. Keep the DB `UNIQUE` constraint and still handle duplicate errors when `INSERT/UPDATE` executes. Likewise, reading `version` before updating without including `version` in `WHERE` fails to prevent lost updates.

**Avoid blind retries:** when an email duplicates a business invariant, retrying the same payload immediately will keep failing. When `version` is stale, **reload, recompute the business decision, and resolve the conflict** rather than re-submitting stale writes automatically.

## 8. Designing error contracts from DAO to service and HTTP API

A clean repository separates three tiers of information:

```text
PostgreSQL / JDBC
   |
   +-- ResultSet has no rows -------------------> Optional.empty()
   |
   +-- executeUpdate() == 0 with version check -> STALE_OR_MISSING
   |
   +-- SQLState 23505 --------------------------> DUPLICATE_KEY
   |
   +-- Other SQLException ----------------------> technical error channel
                                                     |
                                                     v
DAO/Repository clear typed outcomes -------> Service: business policy
                                                     |
                                                     v
                                      API: public error code, safe message
```

In the service layer, map to named codes instead of leaking raw JDBC exceptions to HTTP clients:

| Repository Signal | Service Decision | Common HTTP Status (Reference) |
| --- | --- | --- |
| `findById` returns `Optional.empty()` | Record absent within authorized scope | 404 or non-disclosing representation |
| `create` returns `DUPLICATE_KEY` | Classify constraint; report business conflict if genuine duplicate | 409; sometimes 422 per API contract |
| `updateEmail` returns `STALE_OR_MISSING` | Reload state or return general conflict; distinguish 404/409 only when warranted | 409 or 404 per policy |
| `updateEmail` returns `DUPLICATE_KEY` | Report unique field conflict once constraint is identified | 409/422 |
| `SQLException` from lost connection, timeout | Controlled logging, monitoring, conditional retry | 500/503/504 depending on context |
| `SQLException` from bad SQL, schema, permissions | Deployment/ops bug to fix; never report "not found" | 500 with internal alert |

Example public error payload with a stable code:

```json
{
  "code": "CUSTOMER_UPDATE_CONFLICT",
  "message": "The record changed or is no longer available. Please reload.",
  "requestId": "example-correlation-id"
}
```

Never return `SQLException.getMessage()` directly in HTTP responses: driver messages can expose table names, SQL text, data values, constraint names, or connection details. Internal logs should record correlation ID, operation name, SQLState, vendor code, and stack trace under proper access control, masking personal data and credentials.

**Other return styles beyond enums:** Java can use `sealed interface`/`record` variants carrying payloads, such as `Created(id)`, `DuplicateKey(constraintCode)`, and `Conflict(currentVersion)`. Attach `currentVersion` only if legitimately read within tenant scope and safe to disclose; never fabricate a fake version from a 0-row update count. What matters is that callers do not parse error messages.

## 9. Infrastructure errors, other constraints, and retry policy

JDBC provides subclasses like `SQLIntegrityConstraintViolationException`, `SQLTransientException`, `SQLTransactionRollbackException`, and `SQLTimeoutException`. However, actual mapping depends on the driver and conditions. Never adopt naive rules like "all `SQLException`s are retryable" or "all `SQLIntegrityConstraintViolationException`s are duplicate keys."

### Error categories to keep distinct

| Indicator | Likely Meaning | Appropriate Action |
| --- | --- | --- |
| PostgreSQL `23505` | Unique violation | Return duplicate for identified constraint; do not blindly retry same data |
| PostgreSQL `23503` | Foreign-key violation | Distinguish invalid reference from duplicate |
| PostgreSQL `23502` | Not-null violation | Inspect validation or schema contract |
| PostgreSQL `23514` | Check violation | Handle unsatisfied invariant |
| PostgreSQL `40001` | Serialization failure | Can retry **entire transaction** per policy |
| PostgreSQL `40P01` | Deadlock detected | Roll back and consider retrying entire transaction |
| Network/connection/timeout error | Operation outcome may be unknown | Investigate; check idempotency and commit state |

The PostgreSQL codes above are **examples for one specific DB**. For other DBs, consult actual SQLStates and vendor codes and capture them in contract tests. Broad classes like `23` or `40` help narrow diagnostics but are insufficient for fine-grained business policy.

To avoid missing chained exceptions:

```java
static void logSqlErrors(SQLException first) {
    for (SQLException current = first;
         current != null;
         current = current.getNextException()) {
        System.err.printf(
                "SQLState=%s vendor=%d type=%s%n",
                current.getSQLState(),
                current.getErrorCode(),
                current.getClass().getSimpleName());
    }
}
```

This illustration omits raw SQL and parameter values; real applications should use a proper logger, correlation IDs, and log-sanitization policies. Never allow a failing logger to mask the original business/database exception.

### Retries must be conditional

- **Optimistic conflict:** never retry the exact write with the stale `expectedVersion`; reload fresh data and recompute, with bounded retries or user resolution.
- **Serialization/deadlock:** when the DB aborts the transaction, you may rerun **the entire transaction** from fresh reads, provided operations have no unprotected external side effects.
- **Duplicate key:** retry only when business logic has a valid path such as generating a new key or reconciling a controlled idempotency key; never silently mutate data.
- **Connection loss during `commit()`:** you may not know whether the transaction committed. Never automatically reissue transfers or order creations without deduplication keys or status lookup.

Special note on **PostgreSQL**: after a SQL statement errors inside a manual transaction, the transaction usually enters an aborted state until `ROLLBACK`. Thus catching `23505` in a repository and returning an enum **does not mean** the service can keep executing more statements in the same transaction as if nothing failed. To recover and continue within one transaction, design explicit `Savepoint`s or separate units of work and test them on the DB.

## 10. Transaction ownership determines error representation

The methods in `CustomerJdbcRepository` borrow their own connection for **a single statement**. That works for independent operations with `autoCommit=true`, whereas creating a customer and writing an audit event needs **one shared transaction**:

```text
Service owns transaction
        |
        v
DataSource.getConnection()
        |
        +-- setAutoCommit(false)
        |
        +-- customerDao.insert(connection, ...)
        |
        +-- auditDao.insert(connection, ...)
        |
        +-- commit() if all steps valid
        |
        +-- rollback() if any step fails/conflicts
        |
        v
Connection.close() -> return to pool
```

A DAO receiving `Connection` from a service **must never close** that connection and must never self-`commit`/`rollback`. The transaction owner controls those steps. With Spring/JTA or a transaction manager, never toggle `autoCommit` or close framework-managed connections.

Manual transaction pattern for a multi-step unit of work:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void runUnitOfWork(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Example requires a fresh connection with autoCommit=true");
        }
        connection.setAutoCommit(false);
        boolean transactionEnded = false;

        try {
            // Run operations using this exact connection.
            // Each DAO borrows from caller; never closes or commits.
            performCustomerMutation(connection);
            insertAuditRecord(connection);

            connection.commit();
            transactionEnded = true;
        } catch (SQLException | RuntimeException failure) {
            if (!transactionEnded) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        } finally {
            if (transactionEnded) {
                connection.setAutoCommit(true);
            }
            // If rollback failed, DB state may be unclear;
            // do not re-enable autoCommit as it could commit unintentionally.
        }
    }
}
```

`performCustomerMutation` and `insertAuditRecord` are **illustrative application methods**. They must inspect `INSERT/UPDATE` results and throw or signal errors so the service rolls back when needed. When `commit()` throws due to lost connection, commit state may be unknown; that is never proof nothing persisted.

**Never return `DUPLICATE_KEY` as a success and commit an audit record for a failed operation.** Even if the service turns a duplicate into a normal business outcome, it must still roll back the unit of work or use a well-designed savepoint. Transaction ownership is part of the error contract, not an optional detail.

## 11. Integration testing not-found, duplicate, and stale branches

Unit tests with mocks can check mappers and enum mapping, yet cannot prove the DB emits the right error codes or updates `version` under multiple connections. Write integration tests running against the **exact PostgreSQL and driver versions** in an isolated environment.

### Test case matrix

| Case | Setup Condition | Expected Result |
| --- | --- | --- |
| Find existing customer | Valid ID and tenant | `Optional.of(Customer)` with expected email/version |
| Find missing ID | Non-existent ID | `Optional.empty()` |
| Find ID of another tenant | Existing ID, wrong tenant | `Optional.empty()`, no data disclosed |
| Create new customer | Unused `(tenant_id,email)` | `CREATED`, re-read shows 1 row |
| Create duplicate primary key | Different email, existing ID | `DUPLICATE_KEY`, existing record untouched |
| Create duplicate email in same tenant | New ID, existing email | `DUPLICATE_KEY`, no new row created |
| Same email in different tenant | New ID, different tenant | Succeeds if schema/authorization permit |
| Update with matching version | `expectedVersion` equals DB | `UPDATED` and `version` increments by 1 |
| Update with stale version | `expectedVersion` from older read | `STALE_OR_MISSING` and newer value preserved |
| Update missing ID | Non-existent ID | `STALE_OR_MISSING` |
| Update email to colliding email | Matching version, target email already taken | `DUPLICATE_KEY`, transaction handled per policy |
| Schema/permission/connection failure | DB fails for non-unique reason | `SQLException` preserved, not turned into 404 |

### JUnit 5 stale-version test example

Assume a fixture created `CustomerJdbcRepository dao` and customer `(tenant_id=7, id=42, version=0)`. This test verifies protection **when reusing a stale version**:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void staleVersionDoesNotOverwriteNewerEmail() throws Exception {
    var before = dao.findById(7L, 42L).orElseThrow();
    long oldVersion = before.version();

    assertEquals(
            CustomerJdbcRepository.UpdateOutcome.UPDATED,
            dao.updateEmail(7L, 42L, oldVersion, "first@example.com"));

    assertEquals(
            CustomerJdbcRepository.UpdateOutcome.STALE_OR_MISSING,
            dao.updateEmail(7L, 42L, oldVersion, "second@example.com"));

    var after = dao.findById(7L, 42L).orElseThrow();
    assertEquals("first@example.com", after.email());
    assertEquals(oldVersion + 1, after.version());
}
```

This is an **illustrative test method** inside a JUnit 5 test class with `dao` and its own fixture. Two sequential updates suffice to prove `WHERE version=?` rejects a stale version. To test real concurrency, let two independent requests read the same version and use two connections/threads under controlled coordination. Use `CountDownLatch` and timeouts rather than relying on arbitrary `Thread.sleep` to claim no race condition exists.

### Testing uniqueness and driver error reporting

Test two customers sharing `tenant_id` and email with different IDs. The first `create` must succeed; the second must return `DUPLICATE_KEY` via the PostgreSQL classifier. Create another customer with the same email under a different tenant to verify `UNIQUE(tenant_id,email)` scope. Also insert a duplicate ID with a distinct email to demonstrate `DUPLICATE_KEY` **alone does not identify which field collided**.

Tests should not run under admin credentials except for migrations/fixtures; the runtime account should mirror production privileges. Isolate test cleanup via transaction rollbacks or dedicated schemas/databases rather than sharing rows across tests. On PostgreSQL, do not continue running statements on the same transaction after a unique violation without rolling back or using a savepoint.

## 12. Common DAO/Repository design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch(SQLException) { return null; }` | Masks connection/schema errors as not found | Return `Optional.empty()` only when `ResultSet` truly has no rows |
| `UPDATE` affecting 0 rows ⇒ always 404 | Confuses optimistic conflict with missing record | Return `STALE_OR_MISSING` or perform transactional follow-up check |
| `SELECT` duplicate check then `INSERT` without handling errors | Race condition between concurrent requests | Enforce `UNIQUE` in DB and translate constraint failures |
| Treating all `23xxx` SQLStates as duplicates | Confuses FK/`NOT NULL`/`CHECK` violations | Match vendor-specific codes/states per DB adapter |
| Classifying errors via `getMessage().contains(...)` | Fragile across locales and driver versions | Use reliable SQLState/vendor codes/constraint metadata |
| Mapping every `SQLException` to HTTP 409 | Hides timeouts, bad SQL, and outages | Separate business outcomes from infrastructure errors |
| Failing to increment `version` on every write path | Optimistic lock misses concurrent edits | Enforce version policy on all valid `UPDATE`s |
| Retrying stale payloads on conflict | Overwrites newer edits if version check is skipped | Reload and recompute business logic with bounded retries |
| Exposing raw SQL messages to HTTP clients | Leaks table names, data, and infrastructure details | Use safe public codes; keep secure internal logs |
| DAO closes `Connection` passed from service | Breaks multi-step transactions | Clarify connection/transaction ownership |
| Catching `23505` inside a transaction and continuing | PostgreSQL leaves transaction in aborted state | Roll back or use explicit savepoints |
| Testing only with mocks to verify SQLState mapping | Real driver/DB may emit different codes or classes | Run integration/contract tests on target driver |
| Cross-tenant lookup query omitting tenant filter | May disclose records client cannot access | Enforce authorization and maintain tenant scoping |

## 13. Practice exercise: designing an error contract for orders

Given `orders(id, tenant_id, external_code, status, version)` where `id` is primary key, `(tenant_id, external_code)` is unique, and `version` starts at 0:

1. Design `Optional<Order> findById(tenantId,id)`. Separate absent rows from SQL errors; ensure tenant comes from a trusted context.
2. Design `createOrder(...)` returning `CREATED` or `DUPLICATE_KEY`. Test the same `external_code` across two tenants and two distinct codes within the same tenant.
3. Write `UPDATE orders SET status=?, version=version+1 WHERE tenant_id=? AND id=? AND version=?`. When update count is 0, return a clearly named not-applied outcome instead of assuming the ID is missing.
4. Read the same `version` twice; let the first request update successfully, and let the second update with the stale version. Assert the newer record is not overwritten.
5. Intentionally violate `UNIQUE` while changing `external_code` and verify this produces duplicate key **distinct from** stale version.
6. Trigger a `CHECK` or foreign-key failure. Confirm the classifier does not misidentify it as a duplicate merely because SQLState starts with `23`.
7. Add an `order_audit` write in the same transaction; force an error on the second step and verify both steps roll back.
8. Build a mapping table from DAO outcomes to API error codes. Never expose raw SQL messages; verify 404/409 responses never leak existence of another tenant's orders.
9. Record the SQLState/vendor codes of your target DB/driver, and run matching contract tests if supporting additional drivers.

**Self-check questions:**

- Why does `Optional.empty()` differ from catching `SQLException` and returning `null`?
- What does `UNIQUE(tenant_id,email)` protect against that a `SELECT` before `INSERT` cannot?
- Does SQLState `23505` prove the email collided, or only that some unique constraint was violated?
- Why isn't `UPDATE ... WHERE id=? AND version=?` affecting 0 rows enough to conclude 404?
- How does a `23505` error inside a manual PostgreSQL transaction affect subsequent statements?
- When connection drops during commit, why shouldn't you retry an order-creation command lacking idempotency?
- Why must a DAO never close a `Connection` passed by the service layer for a multi-step transaction?

**Remember:** In JDBC DAOs/Repositories, represent **not found** with an intentional absence type such as `Optional.empty()`; **duplicate key** with DB-enforced uniqueness and a driver-accurate error classifier; and **update conflict** with version predicates in `WHERE` plus affected row counts. Never lump those together with `SQLException`s from connectivity, SQL bugs, or transaction failures. Clear named outcomes, explicit transaction ownership, and real-DB integration tests enable the service layer to respond accurately without losing data or hiding outages.
