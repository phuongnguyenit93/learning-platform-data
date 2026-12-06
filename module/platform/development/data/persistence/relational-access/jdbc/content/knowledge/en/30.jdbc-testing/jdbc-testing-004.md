# Testing CRUD, Generated Keys, and Affected-Row Counts in JDBC

## Learning Objectives

When a Java application uses **JDBC** to talk to a relational database through a driver, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`, an SQL operation **not throwing an exception** is still not enough to prove the business logic worked. For example: an `UPDATE` can succeed normally while modifying **0 rows** because the key does not exist; an `INSERT` can create a row while the application reads the wrong **DBMS-generated primary key**; a `DELETE` can touch too many rows if a `WHERE` clause is missing or wrong.

This lesson in the **JDBC Testing** chapter focuses on how to properly test **CRUD (Create, Read, Update, Delete)**, **generated keys**, and **affected-row counts** using standard JDBC APIs. We separate whether a statement **executed** from whether data **actually changed**, was **read back accurately**, and was ultimately **committed**.

After this lesson, you will be able to:

- Design CRUD integration test cases with clear inputs, expected outcomes, and cleanup steps.
- Use `PreparedStatement.executeUpdate()` and `executeLargeUpdate()` to verify affected-row counts.
- Retrieve generated keys using `Statement.RETURN_GENERATED_KEYS` and `PreparedStatement.getGeneratedKeys()`.
- Read back newly written rows via `ResultSet` to confirm database state rather than trusting return values alone.
- Test **zero-row**, **duplicate-key**, **conditional-update**, and **double-delete** cases.
- Distinguish `executeBatch()` results, `SUCCESS_NO_INFO`, and `EXECUTE_FAILED` from ordinary update counts.
- Write transaction tests with rollback, verify commits using an independent connection, and avoid non-portable assumptions across DBMSs/drivers.

## 1. What Must JDBC Tests Verify?

A repository test should not confirm only that Java called the right method names. It must verify the **data contract** against a representatively configured database.

| Operation | JDBC Call | Key Question | Evidence to Verify |
| --- | --- | --- | --- |
| **CREATE** | `executeUpdate()` | Was the right row inserted? What key was generated? | Update count, `getGeneratedKeys()`, and `SELECT` back by key |
| **READ** | `executeQuery()` | Were rows and data types mapped properly? | `ResultSet` values, row count, `NULL`, ordering if `ORDER BY` is used |
| **UPDATE** | `executeUpdate()` | Did it modify only the target row and leave others intact? | Update count, `SELECT` back, version/condition checks |
| **DELETE** | `executeUpdate()` | Was the target row deleted and others preserved? | Update count and query confirming record is gone |
| **TRANSACTION** | `commit()/rollback()` | Were changes persisted or discarded properly? | Re-reading on an appropriate connection, especially after commit |
| **BATCH** | `executeBatch()` | What outcome was reported per element? | Update counts array, `BatchUpdateException`, and transaction state |

For example, a test written as:

```java
repository.updateStatus(42L, "DONE");
// Test ends with no assertions.
```

proves neither that row `42` existed, nor that `status` changed, nor that the SQL avoided updating other rows. **A good test has observable expectations and data verification independent of the write path.**

### Test Layers to Combine

- **Unit tests:** verify pure Java logic, affected-row handling branches, exception mapping, or SQL builders via stubs/fakes where suitable. Fast, though usually **unable to verify** how the driver/DBMS executes SQL.
- **JDBC integration tests:** connect to a test database, execute real `INSERT/SELECT/UPDATE/DELETE`, check generated keys, constraints, transactions, and data types. This is the core layer for this topic.
- **End-to-end tests:** exercise API/job → service/repository → database, verifying business flows and access permissions. Slower and harder to isolate root causes.
- **Multi-DBMS/driver contract tests:** needed when an application claims support for multiple engines or driver versions; the same contract may require different adapters or schemas.

Never use a mocked `ResultSet` to conclude a real database supports `RETURN_GENERATED_KEYS` or reports affected rows as assumed: a mock only returns whatever you programmed it to return.

## 2. Preparing Dedicated Test Schemas and Fixtures

Suppose a repository manages table `jdbc_test_accounts` with columns:

| Column | Role | Expected Conditions |
| --- | --- | --- |
| `account_id` | DBMS-generated primary key | `BIGINT` or equivalent numeric type; uniqueness |
| `external_ref` | Business key identifying the test | Non-null and unique string |
| `display_name` | Data to read/update | String potentially containing Unicode and quotes |
| `version` | Version for optimistic locking | Non-null integer, initially 0 |

A **conceptual** SQL declaration:

```sql
-- Illustrative DDL only; IDENTITY/SEQUENCE syntax must be adapted
-- to the DBMS used in integration testing.
CREATE TABLE jdbc_test_accounts (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_ref VARCHAR(100) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

Generated ID syntax differs across PostgreSQL, MySQL, Oracle, SQL Server, and other DBMSs. Do not assume every system accepts this exact DDL. Tests require **test-environment migrations** applied and verified beforehand.

**Do not execute DDL inside per-test rollback transactions** unless verified on your DBMS: several DDL statements commit implicitly or cannot roll back. Create the schema in a separate setup step, while test rows are created and cleaned within test boundaries.

### Test Environment Requirements

1. Use a **dedicated database/schema**; never run destructive tests on production.
2. Externalize `DataSource` configuration and credentials outside source code, granting least privilege.
3. Generate a unique `external_ref` per test case, e.g., `"it-" + UUID.randomUUID()`.
4. Know the exact transaction state, isolation level, and `autoCommit` setting.
5. Never depend on sequence/identity IDs being contiguous.
6. In parallel runs, do not share fixed rows modified by multiple tests unless intentionally testing concurrency.
7. When a test commits data, implement an independent cleanup strategy and handle cleanup failures.

**Do not use `SELECT MAX(account_id)` to find the key of the just-executed INSERT.** Another worker can insert a row right after you. Moreover, an uncommitted row may already have consumed a sequence/identity ID; the maximum value tells you nothing about ownership or commit status. Use `getGeneratedKeys()` on **the exact PreparedStatement that executed** or a DBMS/driver-verified key mechanism.

## 3. Interpreting Affected-Row Counts Properly

For normal DML, `PreparedStatement.executeUpdate()` returns an `int` describing the **affected-row count** per JDBC contract and DBMS/driver reporting. For statements that do not return a row count, the result may be `0` per JDBC rules for that statement type.

Example:

```java
String sql = """
    UPDATE jdbc_test_accounts
       SET display_name = ?
     WHERE account_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "New Name");
    ps.setLong(2, accountId);

    int affectedRows = ps.executeUpdate();
    if (affectedRows != 1) {
        throw new SQLException(
            "Expected exactly 1 updated row, actual=" + affectedRows
        );
    }
}
```

Cases to test:

| Value | Common Interpretation for Conditional UPDATE/DELETE | Recommended Action |
| ---: | --- | --- |
| `0` | No matching row, or DBMS/driver-specific update count semantics | Check row existence, version, and DBMS configuration |
| `1` | One row reported as affected | Re-read to verify the target column actually changed |
| `> 1` | Multiple rows reported as affected | Inspect the `WHERE` condition if business rules allow updating only one row |

**Do not compare update counts mechanically across all SQL types.** For example, updating a row with **the exact same old value** may be reported as *matched* rows by one DBMS/driver and as *changed* rows by another, depending on configuration. `UPSERT`/`MERGE`, triggers, cascades, and vendor-specific statements also have distinct rules. For tests requiring `affectedRows == 1`, pick input data that **genuinely changes** the value and document the verified DBMS/driver combination.

### What Update Counts Do Not Tell You

- `affectedRows == 1` **does not prove** data is committed when `autoCommit=false`.
- It **does not show** how many other rows triggers or cascades touched; the reported count generally covers the primary statement per DBMS/driver.
- It **does not guarantee** column values match your input if triggers or database logic transformed them.
- It **does not replace** business checks, such as whether an account is still allowed to update or whether the transaction can roll back.

When row counts can exceed `int`, JDBC provides `Statement.executeLargeUpdate()` returning `long`. Verify driver support and use it when actually required rather than assuming `int` fits multi-billion-row operations.

## 4. Testing INSERT and Retrieving Generated Keys

An `INSERT` often needs the new ID for subsequent steps. JDBC provides two parts:

- Prepare the statement to **request generated keys from the driver**.
- After execution, read the `ResultSet` from `getGeneratedKeys()`.

Example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static long insertAccount(
        Connection connection, String ref, String displayName)
        throws SQLException {

    String sql = """
        INSERT INTO jdbc_test_accounts(external_ref, display_name, version)
        VALUES (?, ?, 0)
        """;

    try (PreparedStatement ps = connection.prepareStatement(
            sql, Statement.RETURN_GENERATED_KEYS)) {

        ps.setString(1, ref);
        ps.setString(2, displayName);

        int affected = ps.executeUpdate();
        if (affected != 1) {
            throw new SQLException(
                "INSERT did not affect exactly one row: " + affected
            );
        }

        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (!keys.next()) {
                throw new SQLException(
                    "Driver did not return a generated key for INSERT"
                );
            }

            long accountId = keys.getLong(1);
            if (keys.wasNull()) {
                throw new SQLException("Generated key was SQL NULL");
            }

            if (keys.next()) {
                throw new SQLException(
                    "Single-row INSERT returned multiple key rows"
                );
            }
            return accountId;
        }
    }
}
```

### Requirements Before Declaring the Test Passed

1. The driver must support generated keys for **the statement kind and key-generation mechanism** in use.
2. The table must have `account_id` generated per the test schema.
3. `RETURN_GENERATED_KEYS` must be passed when **creating the PreparedStatement**, before `executeUpdate()`.
4. `getGeneratedKeys()` must be read after execution while the statement is still open.
5. For a single-row insert with one key, expect one key row. If the driver returns extra columns or a custom shape, verify the real driver mapping.
6. After fetching the key, still `SELECT` back by ID and `external_ref` to confirm it matches the inserted row.
7. An ID returned **before commit** does not prove the INSERT is durable; the transaction could still roll back.

In this example, `keys.getLong(1)` assumes the first field in the generated-key result is the numeric `account_id`. Some DBMSs/drivers return multiple columns or require explicit column names when preparing the statement. To make it explicit, you can test the overload:

```java
PreparedStatement ps = connection.prepareStatement(
    sql,
    new String[] { "account_id" }
);
```

Column-name support and identifier casing still depend on the driver. Some engines offer SQL `RETURNING`/`OUTPUT` clauses whose syntax and `executeQuery()` usage differ; do not treat one vendor-specific query as a universal JDBC rule.

### 4.1. Checking Support via Metadata

`DatabaseMetaData.supportsGetGeneratedKeys()` reports what the driver advertises:

```java
try (Connection c = dataSource.getConnection()) {
    boolean advertised =
        c.getMetaData().supportsGetGeneratedKeys();

    System.out.println("Generated keys advertised: " + advertised);
}
```

This information helps when designing tests, yet **never replaces a real INSERT test**. A driver may advertise support generally while returning keys only for certain tables, columns, or statements. If an environment lacks support, tests should report an **intentional contract difference** or use a verified compatibility path instead of silently falling back to `SELECT MAX(id)`.

### 4.2. Never Assert Sequential ID Increments

Do not write:

```java
// Non-portable and prone to failing under other transactions/rollbacks.
assertEquals(previousId + 1, newId);
```

Sequences/identities may allocate before commit, cache blocks, and typically do not reclaim rolled-back values. Concurrency, database restarts, replication, or custom generators can also introduce gaps. Tests should assert **non-null keys, expected type, querying back the exact row, and no duplicates**, rather than "new ID must equal old ID plus 1."

## 5. JUnit 5 Integration Test Example: CRUD and Generated Keys

This is a **contract test** using JUnit Jupiter and standard JDBC. The class is `abstract` so a project supplies a suitable test-database `DataSource`, keeping URLs/passwords out of the lesson. With Java 17+, this code compiles once JUnit Jupiter is in test dependencies and a subclass supplies the test `DataSource`.

Assume the Section 2 schema exists and `version` starts at `0`. The test uses **one manual transaction**, runs CRUD operations, and calls `rollback()` so no test rows stay behind. Because all statements share one connection, it verifies **pre-commit** mutations rather than post-commit durability.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

public abstract class JdbcCrudContractTest {

    protected abstract DataSource dataSource();

    record Account(long id, String ref, String name, long version) {}

    @Test
    void insertReadUpdateDeleteAndGeneratedKey() throws SQLException {
        try (Connection c = dataSource().getConnection()) {
            c.setAutoCommit(false);

            try {
                String ref = "jdbc-it-" + UUID.randomUUID();
                long id = insert(c, ref, "Nguyễn O'Neil");

                Account created = find(c, id);
                assertNotNull(created, "Must read back newly INSERTed row");
                assertEquals(id, created.id());
                assertEquals(ref, created.ref());
                assertEquals("Nguyễn O'Neil", created.name());
                assertEquals(0L, created.version());

                // Conditional update by version.
                assertEquals(1, updateName(c, id, 0L, "Updated Name"));
                // Stale version must no longer update.
                assertEquals(0, updateName(c, id, 0L, "Stale Overwrite"));

                Account updated = find(c, id);
                assertNotNull(updated);
                assertEquals("Updated Name", updated.name());
                assertEquals(1L, updated.version());

                assertEquals(1, delete(c, id));
                assertNull(find(c, id));
                assertEquals(0, delete(c, id));

            } finally {
                // No need to commit test fixtures.
                // If rollback fails, that failure must reach the runner.
                c.rollback();
            }
        }
    }

    private static long insert(Connection c, String ref, String name)
            throws SQLException {
        String sql = """
            INSERT INTO jdbc_test_accounts
                (external_ref, display_name, version)
            VALUES (?, ?, 0)
            """;

        try (PreparedStatement ps = c.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {

            ps.setString(1, ref);
            ps.setString(2, name);
            assertEquals(1, ps.executeUpdate());

            try (ResultSet keys = ps.getGeneratedKeys()) {
                assertTrue(keys.next(), "Generated key required");
                long id = keys.getLong(1);
                assertFalse(keys.wasNull(), "Key must not be NULL");
                assertFalse(keys.next(), "Single-row INSERT: only one key row");
                return id;
            }
        }
    }

    private static Account find(Connection c, long id)
            throws SQLException {
        String sql = """
            SELECT account_id, external_ref, display_name, version
              FROM jdbc_test_accounts
             WHERE account_id = ?
            """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return null;
                }

                Account account = new Account(
                    rs.getLong("account_id"),
                    rs.getString("external_ref"),
                    rs.getString("display_name"),
                    rs.getLong("version")
                );
                assertFalse(rs.next(), "Primary key must match at most one row");
                return account;
            }
        }
    }

    private static int updateName(Connection c, long id,
                                  long expectedVersion, String name)
            throws SQLException {
        String sql = """
            UPDATE jdbc_test_accounts
               SET display_name = ?, version = version + 1
             WHERE account_id = ? AND version = ?
            """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, name);
            ps.setLong(2, id);
            ps.setLong(3, expectedVersion);
            return ps.executeUpdate();
        }
    }

    private static int delete(Connection c, long id)
            throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "DELETE FROM jdbc_test_accounts WHERE account_id = ?")) {
            ps.setLong(1, id);
            return ps.executeUpdate();
        }
    }
}
```

To execute the test, the project must provide a concrete subclass, for example:

```java
// Integration hook: TestDbConfig provides the DataSource
// dedicated EXCLUSIVELY to the project's test database.
final class TargetDatabaseCrudIT extends JdbcCrudContractTest {
    @Override
    protected javax.sql.DataSource dataSource() {
        return TestDbConfig.integrationDataSource();
    }
}
```

`TestDbConfig` is simply a project-implemented integration point, **not a built-in standard JDBC class**. Credential sources belong in runtime/test infrastructure rather than hard-coded in tests. The abstract class lets you run the same contract across multiple DBMSs by pointing each subclass at a corresponding environment.

### 5.1. What This Test Actually Verifies

- `INSERT` succeeds with an update count of `1` for one record.
- `getGeneratedKeys()` returns a non-null key for that insert.
- `SELECT` by ID returns the exact `external_ref` and Unicode string containing a single quote, confirming parameter binding is unaffected by quotes.
- `UPDATE ... WHERE account_id=? AND version=?` returns `1` when the version matches.
- A second UPDATE with the stale version returns `0` and does not overwrite the updated name.
- First `DELETE` returns `1`, the next query finds no row, and the second DELETE returns `0`.
- End-of-test `rollback()` avoids committing the fixture.

### 5.2. What This Test Does Not Yet Prove

- Does not verify that data **committed and became visible from another connection**.
- Does not test unique constraint violations, foreign keys, `NULL`, or transaction isolation.
- Does not test SQL batching or handling `BatchUpdateException`.
- Does not prove concurrency safety when two transactions truly run simultaneously.
- Does not verify generated keys with multi-row INSERTs, stored procedures, or other identity types.

**One combined CRUD test never replaces targeted test cases.** The next sections expand the contract by risk area.

## 6. Testing Rollback and Commit with an Independent Connection

Rolling back inside a single transaction is convenient for fixture cleanup, yet verifying **durability and post-commit visibility** requires separate tests.

### 6.1. Rollback Test: Data Is Gone After Rollback

Workflow:

1. Acquire connection A, `setAutoCommit(false)`.
2. `INSERT` a row with a unique `external_ref`; read it back on **A itself** to confirm the insert executed.
3. Call `A.rollback()` and close A.
4. Open a fresh connection B, `SELECT` by `external_ref`.
5. Expect **no rows** if the table/engine and operation support transactions per contract.

```mermaid
sequenceDiagram
    participant Test as Test runner
    participant A as Connection A
    participant DB as Database
    participant B as Connection B
    Test->>A: setAutoCommit(false)
    A->>DB: INSERT account(ref=X)
    DB-->>A: affectedRows=1; generatedKey
    Test->>A: rollback()
    Test->>B: getConnection()
    B->>DB: SELECT WHERE external_ref=X
    DB-->>B: No rows (expected)
```

**Why is B needed?** Assertions on A can read uncommitted changes from that very transaction. Reading via an independent connection **after rollback** observes the discarded state.

### 6.2. Commit Test: Data Is Visible from a New Connection

Workflow:

1. Open A with `autoCommit=false`; INSERT a test row.
2. Verify ID and values on A.
3. Call `A.commit()`, wait for confirmation, and close A.
4. Open B, SELECT by ID or `external_ref`; exact data must be visible.
5. Clean up the committed fixture in a separate cleanup transaction and confirm deletion succeeded.

**Note:** if `commit()` throws `SQLException` due to a lost connection, **you cannot conclude the transaction definitely rolled back**. Tests should use unique `external_ref` values to reconcile from a new connection. Real applications also need idempotency when retrying mutating business operations.

### 6.3. Cleaning Up Committed Test Data

Tests using `rollback()` clean up naturally. Commit tests genuinely commit, so they require explicit cleanup:

```java
String ref = "jdbc-it-" + java.util.UUID.randomUUID();

// ... Test transaction INSERT and COMMIT completed.

try (Connection cleanup = dataSource.getConnection();
     PreparedStatement ps = cleanup.prepareStatement(
         "DELETE FROM jdbc_test_accounts WHERE external_ref = ?")) {
    ps.setString(1, ref);
    ps.executeUpdate();
}
```

This is an **illustrative fragment**: place cleanup inside a `finally` block in commit tests even when assertions fail, and make sure the cleanup connection targets the test database/schema. If tests must clean multiple tables with FK relationships, delete in safe order or use a verified teardown mechanism.

Never execute `DELETE FROM jdbc_test_accounts` without a `WHERE` clause in an environment shared by others. Use unique prefixes/keys and dedicated test tables to avoid deleting unrelated data.

## 7. Testing 0-Row, 1-Row, and Multi-Row Cases

A solid test suite covers more than existing IDs. Include at least:

| Scenario | SQL / Condition | Expectation and Verification |
| --- | --- | --- |
| UPDATE exactly one ID | `WHERE account_id=? AND version=?` | `1`, and name/version updated |
| UPDATE nonexistent ID | `WHERE account_id=?` with verified absent ID | `0`, and other rows unchanged |
| UPDATE stale version | Existing ID, incremented version | `0`, server data intact |
| DELETE existing ID | `WHERE account_id=?` | `1`, subsequent read finds nothing |
| DELETE same ID twice | Same conditional statement | `0` |
| DELETE wrong ID | Another controlled row created | Target row must not be deleted |
| Intentional multi-row UPDATE | `WHERE external_ref LIKE ?` or fixture-scoped filter | Reported count matches seeded rows and re-read values |
| Unconditional UPDATE (counterexample) | Missing `WHERE` | Risks modifying multiple records; tests should detect via count |

**Why check for multi-row updates?** A repository contracted to "update one account" must treat `affectedRows > 1` as a severe failure, not a better success. Conversely, a batch job updating multiple valid records may expect counts greater than one, yet the test must seed and count the exact affected subset.

When testing SQL with `LIKE`, `NULL`, Unicode, collations, or multiple schemas, avoid assuming every DBMS compares strings identically. For a test asserting "row count equals 3," seed three rows tagged with a specific group ID/ref and reconcile those exact three rows rather than relying on shared data.

## 8. Testing Constraint Errors: Do Not Continue a Failed Transaction

A test should verify **duplicate unique key** rejection:

1. Start a transaction on the test connection.
2. Insert a row with a unique `external_ref`; confirm success.
3. Attempt to insert another row with **the same `external_ref`**.
4. Expect `SQLException` when the unique constraint is enforced immediately.
5. Roll back the transaction and do not keep using that connection for unrelated SQL assertions before rolling back.

JUnit example:

```java
@Test
void duplicateExternalReferenceIsRejected() throws SQLException {
    try (Connection c = dataSource().getConnection()) {
        c.setAutoCommit(false);
        try {
            String ref = "jdbc-it-" + java.util.UUID.randomUUID();

            insert(c, ref, "First Record");
            assertThrows(SQLException.class,
                () -> insert(c, ref, "Duplicate Record"));
        } finally {
            c.rollback();
        }
    }
}
```

This method **belongs inside `JdbcCrudContractTest` from Section 5**, using the `insert(...)` helper and existing imports. It assumes `UNIQUE(external_ref)` is checked at INSERT time. If a constraint is **deferrable** and deferred until commit, the error only surfaces at commit; adapt the test scenario to the real schema.

**Be careful with PostgreSQL and DBMSs with similar transaction rules:** after an `SQLException` caused by an SQL error inside a transaction, the transaction enters an aborted state until rolled back. Do not keep querying and expect normal execution. To test multiple independent errors, use a **separate transaction per case** or verified savepoints.

### Inspect SQLState Without Hardcoding Error Messages

`SQLException.getSQLState()` can indicate the constraint class (often class `23`), and `getErrorCode()` holds the vendor code. Still, exact SQLState and message wording vary across DBMSs, drivers, and constraint kinds.

A portable test separates:

- **Generic contract:** duplicate unique key is rejected; no second row exists.
- **DBMS-specific contract:** expected SQLState/vendor code for the specific constraint if the application classifies errors.
- **Avoid:** `exception.getMessage().contains("duplicate")` as a general business check.

When a test uses `assertThrows(SQLException.class, ...)`, confirm the first INSERT succeeded and the schema defines the constraint, preventing a "false green" triggered by a broken connection or bad SQL syntax.

## 9. Generated Keys: Common Pitfalls

### 9.1. Generated Keys Are Not Business Keys

A DBMS-assigned `account_id` identifies a table row. An application-assigned `external_ref` identifies the business entity or request. Their roles differ:

- Generated IDs may have gaps and carry no business ordering guarantees.
- Business keys support idempotency and reconciliation after commit failures.
- A failed INSERT can still consume a sequence value.
- Concurrent transactions receive interleaved IDs; never infer anything from the maximum value.

### 9.2. Do Not Assume Multi-Row INSERTs Return Keys in Input Order

With multi-row INSERTs or `PreparedStatement.executeBatch()`, the number and ordering of returned generated keys vary by driver, syntax, and configuration. Some drivers return multiple keys, others only a subset, or refuse in certain modes.

**Proper testing approach:**

1. Verify whether your driver/DBMS guarantees per-row keys in batches.
2. Test 1, 2, and multiple rows with inputs carrying unique `external_ref` values.
3. Match each returned key back to the persisted row via its business key.
4. Never guess mappings with `firstId + index`.
5. Without a stable contract, consider single-row inserts for rows needing keys, or verified vendor-specific `RETURNING/OUTPUT` syntax.

### 9.3. Null Columns and Non-Numeric Keys

Not every generated key is a `BIGINT`; some schemas use UUIDs, strings, or composite keys. `getLong(1)` works only when the test schema **actually generates numeric keys**. For UUIDs or strings, `getObject()` or `getString()` with driver-appropriate adapters may be needed.

In tests, call `keys.wasNull()` after primitive getters; otherwise SQL `NULL` can be misread as 0. For composite keys, do not assume the generated-keys result set contains only one column.

## 10. Batch Testing: Affected Rows Are Not Commit Outcomes

A `PreparedStatement` can collect multiple parameter sets via `addBatch()` and invoke `executeBatch()`. The result is normally an `int[]` of update counts per entry according to JDBC rules. On failure, the driver may throw `BatchUpdateException`.

```java
String sql = """
    UPDATE jdbc_test_accounts
       SET display_name = ?
     WHERE account_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "A");
    ps.setLong(2, firstId);
    ps.addBatch();

    ps.setString(1, "B");
    ps.setLong(2, secondId);
    ps.addBatch();

    int[] counts = ps.executeBatch();
    // Apply assertions suited to the driver and fixture data.
}
```

Status code table:

| Value in `int[]` | Meaning |
| --- | --- |
| `0` or positive integer | Number of affected rows reported by the driver for that entry |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Executed successfully, exact row count unknown |
| `Statement.EXECUTE_FAILED` (`-3`) | Batch entry failed as reported by driver error handling |

When `executeBatch()` throws:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

try {
    int[] counts = ps.executeBatch();
    // Inspect each result.
} catch (BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        if (counts[i] == Statement.EXECUTE_FAILED) {
            System.err.println("Batch entry " + i + " failed");
        } else if (counts[i] == Statement.SUCCESS_NO_INFO) {
            System.err.println("Batch entry " + i + " succeeded, count unknown");
        }
    }

    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {
        System.err.printf(
            "sqlState=%s, vendorCode=%d%n",
            current.getSQLState(), current.getErrorCode()
        );
    }
    throw error;
}
```

This snippet belongs **inside a scope where `PreparedStatement ps` is declared**. In production, replace `System.err` with controlled logging that avoids printing SQL parameters or sensitive data.

Some drivers stop at the first failing item; others continue processing. The length of `getUpdateCounts()` and placement of `EXECUTE_FAILED` must be interpreted according to JDBC and driver behavior. For huge batches, `executeLargeBatch()` and `getLargeUpdateCounts()` offer `long`-based variants.

**Important:** even if an item reports success, under `autoCommit=false` all rows can still roll back. On batch errors, do not look only at update counts to determine what committed; check transaction boundaries and reconcile database state.

## 11. Testing Transactions and Commit Boundaries

A CRUD test can pass when every SQL statement runs alone yet fail if a service needs multiple DML operations inside one transaction.

Example business flow creating an order and order items:

```text
BEGIN (autoCommit=false)
  INSERT orders -> generated order_id
  INSERT order_items using order_id
  UPDATE inventory
COMMIT
```

Tests to include:

| Scenario | Evidence |
| --- | --- |
| All statements succeed then commit | Order, items, and inventory match on a new connection |
| Final statement fails before commit | Rollback discards all uncommitted transactional DML |
| Constraint fails mid-sequence | Service does not accidentally commit earlier steps |
| `commit()` returns normally | Data is readable from a fresh connection |
| Connection error during `commit()` | Do not assume transaction failed; reconcile by business key |
| `rollback()` also throws | Preserve primary exception and record rollback error as suppressed |
| Multiple services use separate connections | Do not assume a shared local transaction |

Transaction management pattern:

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        insertOrder(c);
        insertOrderItems(c);
        updateInventory(c);
    } catch (SQLException | RuntimeException error) {
        try {
            c.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }

    // Placed outside the preceding rollback catch block.
    c.commit();
}
```

This is an **illustrative skeleton**: `insertOrder`, `insertOrderItems`, and `updateInventory` are hypothetical methods and all must share **the same Connection**. If `c.commit()` throws `SQLException`, the commit outcome may be indeterminate; do not blindly create a new request "just in case."

Do not use a rollback test to conclude that DDL or external side effects also roll back. In many DBMSs, DDL commits implicitly; sequences/identities and external side effects follow their own lifecycles. Transaction tests must stick strictly to what the DBMS guarantees.

## 12. Testing Concurrency and Optimistic Locking

A sequential `UPDATE ... WHERE version=?` test proves a stale version cannot update **after version has already incremented**. Yet another risk exists: two connections both read version 0 and both attempt to update.

A concurrency test needs two independent sessions:

```mermaid
sequenceDiagram
    participant A as Connection A
    participant B as Connection B
    participant DB as DBMS
    A->>DB: SELECT version=0
    B->>DB: SELECT version=0
    A->>DB: UPDATE ... WHERE version=0
    DB-->>A: affectedRows=1
    A->>DB: COMMIT
    B->>DB: UPDATE ... WHERE version=0
    DB-->>B: affectedRows=0 or appropriate concurrency error
    Note over A,B: B must re-read or report conflict; never blindly overwrite
```

Depending on isolation and DBMS, connection B may wait on a lock, receive `0`, or receive a serialization/deadlock exception rather than identical behavior across every engine. **What must be proven is that committed updates are never lost**, not that every driver returns the exact same error code sequence.

### Keeping Concurrency Tests Flake-Free

- Use explicit synchronization between the two test threads to align interleaving; avoid relying solely on `Thread.sleep()` and hoping for the right order.
- Configure finite timeouts so tests cannot hang while holding locks.
- Once both transactions finish, query the **server** back and verify business invariants.
- Never share the same `Connection` between two threads; each thread borrows its own connection.
- Keep tests from contending on another test's fixtures.
- Verify isolation configuration; some DBMSs signal conflict via exceptions rather than `affectedRows=0`.

Concurrency tests cost more time than basic CRUD tests; run them in an integration suite backed by a real DBMS and repeat runs to detect flakiness.

## 13. Testing CRUD with SQL NULL, Numeric Types, and Real-World Data

Even with accurate affected-row counts, mapping can fail on boundary values.

### 13.1. SQL NULL vs. Java Default Values

With `ResultSet.getInt(...)`, when a column is SQL `NULL`, the primitive getter returns 0; call `rs.wasNull()` immediately after the getter whenever NULL must be distinguished from 0.

```java
int quantity = rs.getInt("quantity");
boolean missingQuantity = rs.wasNull();
```

With `ResultSet.getString(...)`, SQL NULL becomes `null`. With `PreparedStatement.setNull(...)`, supply the SQL type code matching the column; do not assume `setObject(index, null)` is always inferred accurately by every driver in every context.

### 13.2. DECIMAL and BigDecimal

If a table has `DECIMAL(19, 2)`, tests should compare numeric values as required:

```java
java.math.BigDecimal actual = rs.getBigDecimal("amount");
java.math.BigDecimal expected = new java.math.BigDecimal("10.00");

assertNotNull(actual);
assertEquals(0, expected.compareTo(actual));
```

`BigDecimal.equals(...)` distinguishes scale, so `10.0` and `10.00` are unequal despite identical numeric value. If **scale** is part of the contract, test scale and DBMS rounding rules explicitly rather than hiding differences behind `compareTo`.

### 13.3. String Data and Unicode

Include fixtures containing:

- Accented Vietnamese text, e.g., `"Đơn hàng Nguyễn Ánh"`.
- Single quotes, e.g., `"O'Neil"`.
- Empty strings, if the DBMS distinguishes them from SQL NULL.
- Supplementary characters outside the BMP when the app supports full Unicode.
- Boundary column-length inputs and invalid inputs.

Some DBMSs have specific collation rules, byte/character length semantics, or special empty-string behavior. **Choose assertions matching your schema's contract** rather than imposing one DBMS's expectations on every database.

## 14. Avoiding "False Green" Tests and Flaky Failures

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Mocking `executeUpdate()` to return 1 and claiming SQL works | Mocks do not run a real DBMS | Use integration tests to verify SQL |
| Not running `SELECT` after INSERT/UPDATE | Might misread keys, miss trigger mutations, or have wrong WHERE | Re-read by key/ref |
| Using `SELECT MAX(id)` for generated keys | Race across connections; sequences don't imply commit | `getGeneratedKeys()` |
| Asserting IDs increment sequentially | Rollbacks, caches, and concurrency leave gaps | Check validity/uniqueness, not continuity |
| Asserting only `executeUpdate() >= 0` | A 0-row UPDATE still passes | Assert exact count per contract |
| Treating `executeUpdate()==1` as committed | Transaction could still roll back | Test commit with a fresh connection |
| Testing on shared mutable rows | Ordering/identities and counts get noisy | Dedicated schema and unique ref tokens |
| Running DDL inside rollback tests | DDL may commit implicitly | Separate migration setup |
| Catching any `SQLException` as a duplicate key | Connection or syntax errors still pass the test | Verify valid fixture first and check error category |
| Continuing queries after unique violation | Transaction may be aborted | Roll back or use proper transaction/savepoint |
| Testing concurrency with `Thread.sleep()` | No guarantee on scheduler/lock ordering | Barriers/latches and timeouts |
| Cleaning fixtures via DELETE without WHERE | Risk of deleting external data | Unique ref and dedicated test tables |
| Increasing timeouts to ignore slow tests | Masks slow queries, pool contention, or deadlocks | Investigate latency/locks and control load |
| Logging full JDBC URLs/passwords on failure | Exposes credentials in CI/test reports | Log only safe metadata |
| Skipping tests on real driver/DBMS versions | Compatibility differences surface only on deploy | Contract tests on supported combinations |

### 14.1. Observing a Failing Test

When an assertion fails, diagnostic output should capture:

- Test name, operation kind, and the **safe test fixture** ID/ref.
- SQLState and vendor error code when `SQLException` occurs.
- **Expected** vs. **actual** row counts.
- Column values safe to expose in the test environment after checking access/logging policies.
- Driver version and DBMS version when analyzing behavioral differences.
- Whether the transaction was committed, rolled back, or unknown.

Avoid printing sensitive parameters, connection strings with credentials, or real user data. Test runs must be reproducible without turning logs into a secret leak.

## 15. Minimum Test Matrix Before Accepting a Repository

| Test Group | Test Case | Core Expectation |
| --- | --- | --- |
| CREATE | INSERT one valid row | Count 1; valid generated key; `SELECT` matches |
| CREATE | INSERT duplicate business key | DB rejects per constraint; no second row added |
| CREATE | INSERT with Unicode and quotes | Parameters stored and read back accurately |
| READ | Find by existing ID | Exactly one row; accurate mapping |
| READ | Find by nonexistent ID | No rows; contract return value matches |
| UPDATE | Modify one column by ID/version | Count 1; new value and version match |
| UPDATE | Stale version | Count 0 or conflict per contract; no lost update |
| UPDATE | Non-matching WHERE / other rows | Unselected rows remain unchanged |
| DELETE | Delete existing ID | Count 1; row no longer present |
| DELETE | Delete already-deleted ID again | Count 0 |
| DELETE | Delete another ID | Main fixture row stays intact |
| TRANSACTION | Rollback INSERT/UPDATE | Data is not committed after rollback |
| TRANSACTION | Commit INSERT | Fresh connection observes exact data |
| BATCH | All items valid | Counts match driver and committed rows |
| BATCH | One failing item | Analyze `BatchUpdateException`, rollback/partial per contract |
| KEY | Multi-row/batch INSERT | Generated-key mapping proven or fallback applied |
| CONCURRENCY | Two competing writers | Committed update not silently overwritten |
| ERROR | Connection loss during commit | State reconciled / idempotent, no blind retry |

A solid test suite clearly states **which DBMS/driver combinations are supported**, the isolation/transaction mode, and how data is reset. "Passing on an embedded database" is not enough if production uses a DBMS with different generated-key, type-mapping, or update-count semantics.

## 16. Practice Exercises

**Exercise 1 — 0-row UPDATE.** `executeUpdate()` returns `0` for `UPDATE ... WHERE account_id=?`. Can you conclude the SQL failed?

*Answer:* No. The SQL may have executed normally with no matching rows. Check the contract and data; for updates setting the exact existing value, understand how your driver/DBMS reports matched vs. changed counts.

**Exercise 2 — Generated keys.** Two requests concurrently INSERT into an identity table. Why is `SELECT MAX(account_id)` unsafe for obtaining request A's ID?

*Answer:* Request B may insert concurrently; sequences/identities allocate IDs prior to commit. Read `getGeneratedKeys()` from statement A itself or a verified DBMS mechanism.

**Exercise 3 — Rollback test.** A test INSERTs on connection A, reads the row back on A, then rolls back. Does that prove the INSERT was committed?

*Answer:* No. A can see its own uncommitted writes; you need a separate commit test and an independent connection B to verify durability.

**Exercise 4 — Stale version.** An UPDATE by `id` and `version=0` returns `1`, and retrying with version 0 returns `0`. What does this prove?

*Answer:* One update incremented version and a second update using the old version was rejected by the SQL predicate. Real concurrency tests are still needed if the contract requires thread-safe concurrency.

**Exercise 5 — Deleting twice.** Deleting an existing ID returns `1`, and deleting the same ID again returns `0`. Should the second call be considered a success meaning "the row is guaranteed gone"?

*Answer:* Possibly, if an idempotent business contract allows it. If the contract requires "deleted exactly one existing row," `0` is an outcome that must be distinguished explicitly.

**Exercise 6 — Batch counts.** `executeBatch()` returns `Statement.SUCCESS_NO_INFO` for an element. Can that element be considered failed?

*Answer:* No; this constant means success with an unknown row count. Commit status still needs separate verification.

**Exercise 7 — Constraint test.** Why might `assertThrows(SQLException.class, () -> insertDuplicate())` be a "false green"?

*Answer:* If the connection fails or the SQL is malformed, it also throws `SQLException`. Confirm the initial insert succeeded, the constraint exists, and check the error class within your driver/DBMS scope.

**Exercise 8 — Commit error.** `getGeneratedKeys()` already returned an ID, yet `commit()` throws a network error. Can you conclude the row does not exist and retry with a fresh business key?

*Answer:* No. The commit outcome may be indeterminate; use a stable business key to reconcile state and avoid creating duplicate records.

## Conclusion

**Testing CRUD in JDBC must verify affected-row counts, generated keys, and real data state—not merely that SQL threw no exceptions.** Use parameterized `PreparedStatement`s to create, read, update, and delete; validate update counts against the contract; obtain IDs with `RETURN_GENERATED_KEYS`/`getGeneratedKeys()` and `SELECT` back by key; and explicitly test 0, 1, and multi-row scenarios. For transactions, distinguish executed DML from committed rows, use rollback for fixture isolation, and use fresh connections to prove commits. Testing constraints, batching, versioning, and concurrency uncovers failures CRUD happy paths never reveal. Finally, always verify critical contracts against **your actual supported DBMS, JDBC driver, and schema**, since generated keys, update counts, and transaction behavior are not identical across environments.
