# Concurrent Attribute Addition, Duplicate Keys, and Appropriate Update Queries

Spring Session JDBC stores each session in the session table and stores the session's attributes in a separate attributes table. When two requests use the same session simultaneously, they may both read the initial state and then both add or modify an attribute. If both assume an attribute does not exist yet, two `INSERT` operations can collide on the attributes table's primary key and one operation receives a duplicate key error. If both update an existing attribute, the outcome can depend on commit order and cause a lost update.

This is a critical concern when a Spring application runs multiple instances sharing a common database as the session store. A JDBC repository enables sharing sessions across servers, yet saving a session does not automatically turn every read–modify–write sequence into an exclusively locked business transaction. You need to understand the schema's unique keys, distinguish insert conflicts from update conflicts, choose queries appropriate for the database, and identify which data can accept a last-write-wins policy.

## 1. Attribute Storage Structure of Spring Session JDBC

The standard JDBC schema separates session information and session attributes into two main tables:

- `SPRING_SESSION` stores the internal identifier, session ID, creation timestamp, last access timestamp, max inactive interval, expiration timestamp, and principal name if indexed.
- `SPRING_SESSION_ATTRIBUTES` stores attributes row by row, containing the foreign key referencing the session, attribute name, and serialized data.

A general structure:

```sql
CREATE TABLE SPRING_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INT NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100),
    CONSTRAINT SPRING_SESSION_PK PRIMARY KEY (PRIMARY_ID),
    CONSTRAINT SPRING_SESSION_IX1 UNIQUE (SESSION_ID)
);

CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BLOB NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION (PRIMARY_ID)
);
```

This is illustrative DDL in a common form; binary column types, string lengths, constraint names, and syntax may vary by database and Spring Session version. Use the dialect-specific schema script included with your library version before customizing.

The composite primary key `(SESSION_PRIMARY_ID, ATTRIBUTE_NAME)` ensures a session has at most one row per attribute name. This is an essential invariant allowing the repository to look up, update, and delete attributes deterministically.

For example, session `PRIMARY_ID = P1` has three attributes:

| SESSION_PRIMARY_ID | ATTRIBUTE_NAME | Meaning |
|---|---|---|
| P1 | `app.user.context` | User context |
| P1 | `app.ui.locale` | UI language |
| P1 | `app.cart.id` | Cart ID |

If a request adds `app.checkout.draft`, the repository needs to create a new row. If another request also adds that same attribute name before the first request finishes, both can issue insert statements for the same composite key.

## 2. Duplicate Key When Two Requests Concurrently Add an Attribute

Suppose session `P1` does not yet have the `app.workflow.step` attribute. Two requests A and B receive the same session ID cookie and are routed to two threads or two Spring instances:

1. A reads the session and sees `app.workflow.step` does not exist.
2. B also reads the session and sees the attribute does not exist.
3. A calls `setAttribute("app.workflow.step", "ADDRESS")`.
4. B calls `setAttribute("app.workflow.step", "PAYMENT")`.
5. When saving, both A and B may take the insert path because each request's snapshot treats the attribute as new.
6. One transaction inserts successfully; the other hits the primary key `(P1, app.workflow.step)` and receives a duplicate key error.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as JDBC database
    A->>DB: Read session P1 (missing workflow.step)
    B->>DB: Read session P1 (missing workflow.step)
    A->>A: setAttribute(workflow.step, ADDRESS)
    B->>B: setAttribute(workflow.step, PAYMENT)
    A->>DB: INSERT (P1, workflow.step)
    DB-->>A: Success
    B->>DB: INSERT (P1, workflow.step)
    DB-->>B: Duplicate key
```

A duplicate key here does not necessarily mean the schema is wrong. It can be a legitimate consequence of two requests racing on the same new attribute. However, you should not blindly ignore every duplicate key error: the error may stem from inserting a duplicate session row, reused IDs, migration data, or another constraint.

## 3. Distinguishing Conflicts on the Session Row vs. the Attribute Row

The two tables have different unique keys, so inspect the exact constraint in the exception:

| Conflict Location | Common Key | Causes to Check |
|---|---|---|
| `SPRING_SESSION` primary key | `PRIMARY_ID` | Creating the same internal record twice, non-idempotent insert retry, or reused ID |
| `SPRING_SESSION` unique session ID | `SESSION_ID` | Duplicate session ID, repeated session creation flow, or inconsistent restored/imported data |
| `SPRING_SESSION_ATTRIBUTES` primary key | `(SESSION_PRIMARY_ID, ATTRIBUTE_NAME)` | Two requests concurrently inserting the same attribute name for the same session |
| Foreign key attribute → session | `SESSION_PRIMARY_ID` | Attribute insert occurred when the parent session no longer exists or was not successfully created yet |

Do not catch every `DuplicateKeyException` and treat it as success. Before handling it, identify the table, constraint, related session ID (using a safe correlation ID rather than logging the cookie), and the failing SQL operation. Duplicates on the attribute table can be resolved with an upsert under a clear policy; duplicates on the session table may require checking creation and ID generation flows.

## 4. Updating an Existing Attribute Can Also Lose Data

Duplicate keys usually stand out when two requests concurrently add a new attribute. For an existing attribute, two requests can both read the old value and then write a new value. Example:

1. A and B both read `app.cart.count = 1`.
2. A computes the new value as `2`.
3. B also computes the new value as `2`.
4. A updates the attribute row to `2`.
5. B updates that row to `2`.

If business logic expects two increments to produce `3`, the result `2` is a lost update. The `UPDATE` statement succeeded in both requests, yet one logical operation was lost.

Another case is A deleting an attribute while B updates a stale snapshot. If B saves after A, the attribute may be recreated or overwritten back. If A saves after B, the value B just updated may vanish. `SaveMode` and `FlushMode` determine which attributes are saved and when; they do not provide an exclusive lock across the entire read–modify–write sequence.

For data where last-write-wins is acceptable, document that policy explicitly. For cart quantities, quotas, payment statuses, or access permissions, move updates into business tables and use transactions, optimistic locking, or atomic statements.

## 5. Attribute Insert, Update, and Delete Queries

A JDBC repository needs to perform basic operations on the attributes table. Conceptual SQL forms:

```sql
-- Add a new attribute
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?);

-- Update an existing attribute
UPDATE SPRING_SESSION_ATTRIBUTES
SET ATTRIBUTE_BYTES = ?
WHERE SESSION_PRIMARY_ID = ?
  AND ATTRIBUTE_NAME = ?;

-- Delete an attribute
DELETE FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?
  AND ATTRIBUTE_NAME = ?;
```

The statements above illustrate intent, not a guaranteed exact parameter order across every repository version. When replacing SQL used by Spring Session, preserve the parameter contract, data types, table/column names, and affected row counts expected by the implementation.

For a new attribute, insert creates a row keyed by the composite key. For an existing attribute, update replaces the serialized bytes. For removal, delete removes the attribute row. Foreign key and cascade behavior depend on the schema; the repository must also delete attributes when the parent session is deleted or expires.

## 6. When Should UPSERT Be Used?

UPSERT combines insert and update in a single logical statement: if the key does not exist, insert a row; if it already exists, update it. It is useful when two requests simultaneously try to add an attribute and the application wants to explicitly specify which value is kept.

For example, a **last writer wins** policy: if the row does not exist, insert; if it already exists, replace `ATTRIBUTE_BYTES` with the value from the running statement. When the second request hits the same key, it does not receive a duplicate key error and instead executes the update branch.

UPSERT resolves insert conflicts at the single-row level. It does not solve business-level lost updates if both requests computed their values from the same stale snapshot. If A and B both compute `count=2`, UPSERT can still write `2` twice. To increment a counter accurately, use an atomic operation on business data or appropriate locking/versioning.

## 7. UPSERT Syntax by Database

There is no single UPSERT syntax that works across all databases. Custom queries must follow the actual dialect.

### 7.1. PostgreSQL: ON CONFLICT

PostgreSQL supports `ON CONFLICT` with a constraint or list of conflicting columns:

```sql
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?)
ON CONFLICT (SESSION_PRIMARY_ID, ATTRIBUTE_NAME)
DO UPDATE SET ATTRIBUTE_BYTES = EXCLUDED.ATTRIBUTE_BYTES;
```

`EXCLUDED.ATTRIBUTE_BYTES` is the value the insert intended to write. When the composite key already exists, the statement updates the existing row. This syntax targets conflicts on the attribute key pair; you still need to ensure the parent session foreign key exists and handle other constraint errors.

If you want a **do not overwrite existing value** policy, you can use `DO NOTHING`, though the second request's new value will not be applied. Only choose this when the business semantics are truly "first writer wins" or the attribute is initialized once.

### 7.2. MySQL and MariaDB: ON DUPLICATE KEY UPDATE

MySQL/MariaDB supports `ON DUPLICATE KEY UPDATE`:

```sql
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?)
ON DUPLICATE KEY UPDATE
    ATTRIBUTE_BYTES = VALUES(ATTRIBUTE_BYTES);
```

In newer MySQL versions, the `VALUES(column)` function in the update clause has been marked deprecated; inserted-row alias syntax can be used depending on the version. MariaDB has its own syntax support differences. Check your server version and write the statement in the exact dialect.

`ON DUPLICATE KEY UPDATE` is triggered by any conflicting unique key. With the standard attributes table, the composite primary key is the expected conflict. If the table has additional unique constraints, verify that the statement cannot accidentally update a different row when an unintended constraint collides.

### 7.3. Oracle: MERGE

Oracle supports `MERGE` to update matching rows or insert when absent:

```sql
MERGE INTO SPRING_SESSION_ATTRIBUTES target
USING (
    SELECT ? AS SESSION_PRIMARY_ID,
           ? AS ATTRIBUTE_NAME,
           ? AS ATTRIBUTE_BYTES
    FROM dual
) source
ON (
    target.SESSION_PRIMARY_ID = source.SESSION_PRIMARY_ID
    AND target.ATTRIBUTE_NAME = source.ATTRIBUTE_NAME
)
WHEN MATCHED THEN
    UPDATE SET target.ATTRIBUTE_BYTES = source.ATTRIBUTE_BYTES
WHEN NOT MATCHED THEN
    INSERT (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
    VALUES (source.SESSION_PRIMARY_ID,
            source.ATTRIBUTE_NAME,
            source.ATTRIBUTE_BYTES);
```

`MERGE` expresses an upsert in a single statement, yet its behavior when multiple concurrent transactions touch the same key must still be tested under your isolation level and Oracle version. Do not assume `MERGE` is always immune to duplicate keys or deadlocks.

### 7.4. SQL Server: Locking UPDATE/INSERT or Retry

SQL Server supports `MERGE`, but in many systems operators choose an update-then-insert pattern with explicit transactions and locking to control races. Illustrative example:

```sql
BEGIN TRANSACTION;

UPDATE SPRING_SESSION_ATTRIBUTES WITH (UPDLOCK, SERIALIZABLE)
SET ATTRIBUTE_BYTES = @attributeBytes
WHERE SESSION_PRIMARY_ID = @sessionPrimaryId
  AND ATTRIBUTE_NAME = @attributeName;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO SPRING_SESSION_ATTRIBUTES
        (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
    VALUES (@sessionPrimaryId, @attributeName, @attributeBytes);
END;

COMMIT TRANSACTION;
```

This is an illustrative SQL pattern; evaluate indexes, isolation, deadlocks, and how Spring Session binds parameters before using it as a custom query. Retry handling for deadlocks or duplicate races may be needed depending on configuration and workload.

## 8. Choosing a Policy When Two Requests Add the Same Attribute

Before replacing the insert SQL with UPSERT, decide on the desired outcome:

| Policy | Handling When Key Already Exists | When Suitable |
|---|---|---|
| First writer wins | Ignore the later insert value (`DO NOTHING` or equivalent) | One-time initialized attribute where the first value is authoritative |
| Last writer wins | Update with the later writer request's payload | UI attributes or transient state where overwriting is acceptable |
| Reject conflict | Return a conflict error so the caller re-reads and decides | Need to detect racing requests instead of silently overwriting |
| Optimistic concurrency | Compare version and update only if the version still matches | Data requiring detection of updates based on stale snapshots |
| Atomic business operation | Use a business statement like `count = count + ?` inside a transaction | Counters, quotas, or quantities that must not lose updates |

No single policy fits every attribute. For `app.ui.locale`, last writer wins may be reasonable. For `app.checkout.payment-status`, overwriting based on request arrival order can produce invalid states; such data should be managed in a business store with explicit state transition rules.

## 9. Customizing SQL of JdbcIndexedSessionRepository

Spring Session JDBC provides `JdbcIndexedSessionRepository` and extension points to customize the schema or SQL queries per database. In Spring Boot, you can use `SessionRepositoryCustomizer<JdbcIndexedSessionRepository>` to adjust the repository after it is configured. A common example is changing the table name or the queries used by the repository.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.springframework.session.config.SessionRepositoryCustomizer;

@Configuration
public class JdbcSessionRepositoryConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository>
            jdbcSessionRepositoryCustomizer() {
        return repository -> {
            repository.setTableName("APP_SESSION");
            // You can customize queries supported by the repository version.
        };
    }
}
```

The example above illustrates the extension point; packages, setters, and the ability to replace individual SQL queries depend on the Spring Session JDBC version. Before implementing, check the exact version's API and the source/schema scripts bundled with the dependency. Do not assume every version allows replacing an attribute query independently.

When customizing attribute insert/update/delete queries, make sure to:

- Preserve the exact column semantics and bind parameter order expected by the repository.
- Use table and schema names consistent with the table prefix/table name configuration.
- Do not bypass required foreign keys or constraints.
- Return row counts matching repository logic if the implementation relies on updated row counts.
- Ensure updates cannot accidentally modify multiple rows.
- Keep session deletion, attribute deletion, and expiration cleanup compatible with the new schema.
- Test new inserts, updates of existing rows, deletes, nonexistent sessions, and concurrent conflicts.

If a custom upsert only replaces the attribute insert query while the repository still uses a separate update query when the attribute already exists, verify both code paths. If custom SQL changes the affected row count or fails to report errors as the repository expects, in-memory state can diverge from database state.

## 10. Retrying Duplicate Keys Properly

Another way to handle racing inserts is to catch the duplicate key error and then attempt an update. This is the insert-first, update-on-conflict pattern:

1. Attempt to insert the attribute.
2. If it succeeds, finish.
3. If the database reports that the specific attribute key constraint already exists, update that row.
4. If the update finds no row or the error belongs to another constraint, propagate the error for handling.

Do not catch a generic `DataIntegrityViolationException` and run an update without identifying the constraint. The error could be a foreign key violation, data truncation, a missing non-null column, or a unique error on the session table. Only retry when the error is classified as a duplicate of the exact attribute key.

Retries must occur within appropriate transaction boundaries. Some databases mark the current transaction as failed after a constraint error; PostgreSQL, for instance, requires rolling back to a savepoint or ending the transaction before running the next statement. Consequently, you cannot always catch an exception and continue updating inside the same transaction. Use a native upsert or a new-transaction retry mechanism according to database characteristics.

If retrying the entire save operation, determine whether the operation is idempotent. Never loop indefinitely; use bounded retry counts, appropriate backoff, and metrics to detect rising contention.

## 11. Transaction Isolation and Locking

Isolation levels determine how transactions observe one another's changes. With session attributes, the typical issue is two requests both reading a stale snapshot and both writing. `READ COMMITTED` does not automatically prevent lost updates; `REPEATABLE READ` or `SERIALIZABLE` should likewise not be chosen based solely on the isolation level name without testing against the real database.

Several options:

- **Unique constraint:** mandatory to prevent two rows with the same session and attribute name. This is the last line of defense for uniqueness.
- **UPSERT:** handles insert/update on a single key according to database semantics.
- **Row-level lock:** locks the session or attribute row inside a transaction when operations must be serialized. Locking can increase wait times and deadlocks.
- **Optimistic locking:** adds a version and updates conditioned on the old version still matching. Requires custom schema/repository; not an automatic feature of every session attribute.
- **Serializable transaction:** can detect or prevent certain anomalies but increases the likelihood of serialization failures and retries.
- **Atomic business SQL:** performs calculations in the database rather than reading old values into the application and writing them back.

Avoid locking the entire session for a long duration just to protect a small attribute. If strong consistency is needed for business data, place transactions and locks on business tables instead of turning the session into a transactional store.

## 12. Checking Row Counts and Actual State

When customizing SQL statements, row counts can carry meaning. For example, updating a single attribute is expected to affect one row. If the update returns `0`, the attribute may not exist yet, the session may have been deleted, or the `WHERE` condition did not match. If it affects more than one row, there is a problem with constraints or query predicates.

For an upsert, a database driver may report different row counts depending on the insert/update branch and JDBC configuration. Do not assume every dialect returns the same number. Read how the repository uses the `update()` result and write integration tests against the real driver.

After a duplicate key or retry occurs, verify the final state by querying the repository or reloading the session in a new transaction/request. Do not rely solely on the absence of exceptions to conclude the data is correct.

## 13. Interaction with SaveMode and FlushMode

`SaveMode` determines which attributes are saved, while `FlushMode` determines when the repository writes the session. With JDBC, these policies affect when and how many SQL statements are generated, but they do not replace database locks or optimistic concurrency.

- `ON_SET_ATTRIBUTE` fits when the application explicitly uses `setAttribute` and `removeAttribute`. If two requests both add a new attribute, the repository can still issue two competing inserts.
- `ON_GET_ATTRIBUTE` can cause more attributes to be included in the save set after reading, increasing updates/inserts in requests that access the session.
- `ALWAYS` can write more attributes and increase contention on the attributes table.
- `ON_SAVE` batches changes until the save point in the request lifecycle.
- `IMMEDIATE` can push writes earlier, but it does not turn multiple writes into a single atomic operation.

When investigating duplicate keys, record `SaveMode`, `FlushMode`, the number of concurrent requests, and the actual SQL. Changing modes may make the error appear less often or at a different time, yet the underlying contention must be addressed at the repository/database layer.

## 14. Testing Attribute Contention

Single-threaded tests cannot detect race conditions. Use a real database or container of the exact engine and run concurrent requests sharing the same session ID.

| Case | How to Test | What to Verify |
|---|---|---|
| Insert new attribute | Two transactions concurrently add the same attribute name | Duplicate is handled according to the chosen policy |
| Insert different names | Two requests add two different attributes | Both attributes are saved with no unrelated data loss |
| Update same attribute | Two requests write different values | Last-writer, conflict, or versioning policy is clear |
| Delete and update | One request deletes while another updates | Outcome matches policy with no unexpected state |
| Duplicate on session row | Create/retry session with duplicate ID in test | Error is classified separately from attribute duplicates |
| Foreign key conflict | Delete parent session during attribute insert | Transaction fails cleanly without leaving orphan rows |
| Native upsert | Run on the target dialect and JDBC driver | Insert and update both work; row count is interpreted properly |
| Retry duplicate | Simulate specific constraint violation | Only the matching constraint error is retried; transaction recovers properly |
| Different SaveModes | Run tests with `ON_SET_ATTRIBUTE` and `ALWAYS` | Generated SQL and results are verified |
| Multiple instances | Two app contexts sharing database and session cookie | Behavior is consistent across instances |
| Deadlock/serialization failure | Generate controlled contention | Bounded retries without duplicating side effects |

Use a barrier/latch in tests to synchronize two requests right after both read the same snapshot, then let them write concurrently. This reproduces races much more reliably than firing two HTTP requests randomly.

Do not check only the response status. After both requests finish, reload the session via the repository in a new transaction and verify every attribute, principal index, expiration, and parent session state.

## 15. Diagnosing Errors in Production

When duplicate keys or lost attributes occur, gather evidence before changing SQL:

1. Identify the database engine/version, JDBC driver, and Spring Session JDBC version.
2. Identify the failing constraint and table from `SQLState`, vendor error code, and the exception chain.
3. Check whether the error occurred during session insert, attribute insert, attribute update, or delete.
4. Record the request correlation ID, instance, timestamp, `SaveMode`, and `FlushMode`; avoid logging full session IDs/cookies.
5. Check the number of concurrent requests on the same session and any retries.
6. Re-read the session via the repository to determine the final state.
7. Compare row counts and custom SQL queries against the actual schema.
8. If needed, enable controlled SQL logging in staging; do not log `ATTRIBUTE_BYTES` or sensitive session data in production.

A spike in duplicate keys may indicate an endpoint creating the same attribute across multiple requests, a non-idempotent retry, or an SQL change that broke the insert/update branching. Lost updates are usually harder to spot because the SQL still succeeds; business metrics and concurrency tests are needed to catch them.

## 16. Common Errors and Remedies

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `DuplicateKeyException` on attribute PK | Two requests concurrently insert the same attribute name | Use dialect-specific upsert or constraint-classified retry |
| Duplicate key on `SESSION_ID` | Repeated session creation flow or ID collision | Investigate session creation, retries, and imported data; do not treat as an attribute conflict |
| Attribute lost despite no SQL error | Lost update due to two requests writing stale snapshots | Use versioning or move the update to a business table |
| Attribute recreated after deletion | Stale request saves its snapshot after a delete operation | Define delete/update policy and synchronize with versioning/transactions |
| Upsert fails on another database | Uses dialect-specific syntax | Provide engine-specific queries and test with the exact driver |
| Retry keeps failing in the same transaction | Database marked the transaction rollback-only/failed | Use native upsert, savepoints, or new-transaction retries per engine |
| Custom query updates 0 rows | Wrong `WHERE`, missing session/attribute, or wrong bind order | Check placeholders, parameter types, and row-count contract |
| Multiple rows updated | `WHERE` clause missing session ID or attribute name | Constrain the full composite key and preserve the unique constraint |
| `ALWAYS` causes high database load | Rewriting all session attributes too frequently | Choose an appropriate `SaveMode` and shrink session size |
| Test fails to reproduce race | Sequential tests or mocked repository | Use a real database and synchronize requests with a barrier/latch |

## 17. Workflow for Choosing Queries and Update Policies

When customizing Spring Session JDBC to handle attribute contention, proceed in order:

1. Confirm the actual schema and unique keys on `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`.
2. Determine whether the conflict occurs on session insert, attribute insert, update, or delete.
3. Define attribute semantics: first writer wins, last writer wins, reject conflict, or optimistic concurrency.
4. Keep the unique constraint as a safeguard; never drop constraints just to avoid duplicate keys.
5. Select a dialect-appropriate query: `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE`, or locking update/insert.
6. When customizing SQL, preserve the placeholders, bind order, table/column mappings, and row-count contract of the repository.
7. Do not catch all `DuplicateKeyException`s; only retry errors for the right constraint and respect the database's transaction state.
8. Use transactions/versioning or atomic SQL for business data that must avoid lost updates.
9. Test two concurrent requests against the target database engine, then re-read the session via the repository.
10. Monitor duplicates, deadlocks, retries, latency, and custom query errors after deployment.

Duplicate keys on the attributes table are usually a sign that two requests concurrently created a `(session, attribute name)` key. UPSERT can resolve competing inserts under a chosen write policy, but it does not automatically prevent all lost updates. Custom SQL statements must honor `JdbcIndexedSessionRepository`'s contract, the target dialect, and transaction boundaries. Separating insert, update, and delete conflicts lets a Spring Session application store sessions reliably across multiple instances without weakening database integrity.
