# Create, Read, Update, and Delete in the Lifecycle of a Record

## 1. Viewing CRUD as a Data Lifecycle

In Java applications, CRUD represents the four foundational operations on persistent data:

- **Create:** generate a valid record and store it so other sessions can use it.
- **Read:** retrieve an existing record by an identifier or search criteria.
- **Update:** change state in a controlled manner while preserving the record's identity.
- **Delete:** remove the record from the active dataset, or physically delete it from storage if policy allows.

Key point: these four operations are **actions**, whereas the *data lifecycle* is the entire process by which a record is created, used, modified, retired, and eventually archived long-term or removed. A sound application must be able to explain the state of a record **before and after each action**, as well as its behavior when requests fail, are duplicated, or execute concurrently.

This lesson belongs to the **Data Lifecycle** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Starting from a minimal CRUD example, learners will see how it connects to data modeling and schema choices, queries and indexes, persistence boundaries in Java, transactions, isolation, concurrency, connection failures, schema evolution, security, backups, and performance. These aspects appear at the exact points where they affect the lifecycle of **a single record**.

### Running Example: A Task in a Task Management Application

A task has a title, description, status, and update timestamp. Users can create tasks, view them, rename them, mark them as completed, and delete them. The system needs to answer:

1. On create, how do we ensure two different requests do not accidentally get the same primary key?
2. On read, should a soft-deleted task be returned or not?
3. When two people edit the same task, how do we prevent the later writer from overwriting the earlier writer's changes?
4. If deletion is only a marker, what data still remains in the database?
5. If the connection drops right after a write operation, can the client be certain the operation failed?

We will use a relational database, SQL close to **PostgreSQL**, and Java/JDBC to answer these questions. Syntax such as `GENERATED ALWAYS AS IDENTITY`, `TIMESTAMPTZ`, `RETURNING`, and partial indexes may differ in other database management systems.

## 2. Business State and Storage State Are Two Different Dimensions

A task record can move through business states:

```text
TODO ──start──> IN_PROGRESS ──complete──> DONE
  └────────────────mark complete──────────┘
```

Meanwhile, the record has a storage lifecycle:

```text
Does not exist --CREATE--> Active --soft DELETE--> Hidden
                             ^                       |
                             └---------restore-------┘
                                 (if policy allows)

Hidden --permanent delete per policy--> No record remains in the table
```

A task with `status = 'DONE'` **does not mean** it has been deleted. A completed task can still be searched, included in statistics, and edited according to permissions. Conversely, `deleted_at IS NOT NULL` typically means it is hidden from normal business queries, even though it still remains on disk.

To design CRUD accurately, define the following upfront:

| Aspect | Questions to Finalize |
| --- | --- |
| Identity | Which identifier remains unchanged when the name/status is edited? |
| Required data | Which fields cannot be empty, and which values are forbidden? |
| State | Which business state transitions are allowed? |
| Access control | Who is allowed to create, view, edit, delete, or restore? |
| Deletion | Soft delete or hard delete; is there a data retention period? |
| Concurrency | Which lock, version, or condition protects updates? |
| Auditability | Do we need to know who did what, when, and to which data? |
| Failures | When an operation does not complete cleanly, what must the client do? |

## 3. Designing the Table and Invariants from the Start

The schema below holds one row per task. `id` is the primary key; `version` supports concurrent update control; `deleted_at` supports soft deletion.

```sql
CREATE TABLE tasks (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title       VARCHAR(200) NOT NULL,
    description TEXT,
    status      VARCHAR(20) NOT NULL DEFAULT 'TODO',
    version     BIGINT NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at  TIMESTAMPTZ,

    CONSTRAINT ck_tasks_title_not_blank CHECK (length(btrim(title)) > 0),
    CONSTRAINT ck_tasks_status CHECK (
        status IN ('TODO', 'IN_PROGRESS', 'DONE')
    ),
    CONSTRAINT ck_tasks_version CHECK (version >= 0)
);
```

These are the foundational principles:

- **Immutable primary key:** use `id` to identify the record. Titles can be changed or duplicated across multiple tasks, making them unsuitable as identifiers.
- **Rules directly in the DB:** `NOT NULL`, `CHECK`, and the primary key protect data even when a write path bypasses the Java interface.
- **Intentional defaults:** a new status is `TODO`; a new version is `0`; creation/update timestamps are initialized by the DB.
- **Soft delete as a data state:** an empty `deleted_at` means active; a populated value means soft-deleted.
- **Timestamps do not replace versions:** `updated_at` aids observability, but timestamp comparisons may not be reliable enough to detect all conflicts; `version` is the dedicated signal.
- **Table constraints alone are not enough for all rules:** `CHECK` validates allowed `status` values, but cannot by itself validate whether transitioning from `DONE` back to `TODO` is permitted by business rules. Transition rules must be enforced by appropriate logic, taking concurrency into account.

In multi-user systems, `owner_id` or `tenant_id` and corresponding filters/access controls may be required. This example omits them to focus on the lifecycle of a single record; real code must include user scoping in queries or use a consistent access control mechanism.

## 4. Create — Creating a New Record

### Input, Validation, and Result

When receiving a create request, the application should:

1. Verify permission to create a task and validate that the title is non-blank and within length limits.
2. Normalize data if required by business rules, such as trimming leading/trailing whitespace from the title.
3. Only allow the client to supply valid fields such as `title` and `description`. Do not let the client set `id`, `version`, `created_at`, or `deleted_at`.
4. Insert one row using a parameterized statement.
5. Retrieve the DB-generated identifier and return the created resource or at least its `id`.

Example with PostgreSQL:

```sql
INSERT INTO tasks (title, description)
VALUES ('Write JDBC documentation', 'Complete CRUD examples for the team')
RETURNING id, title, status, version, created_at;
```

After creation, the record has `status = 'TODO'`, `version = 0`, and `deleted_at = NULL`. Because the DB generates the ID, two independent create requests must not rely on an in-memory counter in Java. When **one logical request must create only one record**, a unique ID alone is insufficient: a client retry could create two rows with different IDs. Use an idempotency key (`idempotency_key`) with a `UNIQUE` constraint and store the result within the same transaction scope if the business requires duplicate-creation prevention.

### Failures to Account For

| Scenario | How to Handle |
| --- | --- |
| Blank or overly long title | Return an input validation error; the DB remains the final line of defense |
| DB constraint violation | Translate into a meaningful error; do not return raw SQL or secrets to the client |
| Unable to acquire a connection | Return a transient error, monitor the pool/DB; retry only in a controlled manner |
| Lost response after DB write succeeds | Treat the outcome as potentially unknown; reconcile via idempotency key or business code |

**Practice:** create two tasks with the same title. Verify that they have two different `id` values and both have an initial version of `0`.

## 5. Read — Reading the Right Record, Scope, and State

There are two common read patterns:

**Read by identifier:** returns a specific task.

```sql
SELECT id, title, description, status, version, created_at, updated_at
FROM tasks
WHERE id = 42 AND deleted_at IS NULL;
```

**List read:** applies filters, stable ordering, and pagination.

```sql
SELECT id, title, status, version, updated_at
FROM tasks
WHERE deleted_at IS NULL
  AND status = 'TODO'
ORDER BY updated_at DESC, id DESC
LIMIT 20;
```

A record may not appear for several reasons: it does not exist, it has been soft-deleted, or the user lacks permission to view it. An API may intentionally return the same `404` response for these cases to avoid disclosing the existence of the resource.

**Reads should not cause side effects on the record being read.** If the business genuinely needs to record views, treat that as a separate write action rather than letting a `getById` operation silently mutate state.

Key points to note:

- Queries must filter by the proper permission scope; `WHERE id = ?` alone is insufficient in a multi-account system.
- Fetch only the columns needed. Sensitive data should not be returned merely because it exists in the table.
- Set an explicit `LIMIT` and deterministic ordering for lists; for large datasets, consider cursor-based pagination, for example using the `(updated_at, id)` pair.
- The primary key typically already has an index; list filters may need a dedicated index once slow queries are measured.
- A read reflects only the state permitted by the DB's isolation level at the moment of the read. Data may change immediately after the `SELECT` statement finishes.

**Practice:** read the newly created task by `id`, read the `TODO` list, and check the response for a nonexistent `id`.

## 6. Update — Changing Data Without Unintended Overwrites

### Conditional Modification

A simple update statement:

```sql
UPDATE tasks
SET title = 'Write complete JDBC documentation',
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42;
```

This statement is syntactically valid, but it fails to solve two problems: it can modify a soft-deleted record, and it can **overwrite** someone else's changes. A record read at version `3` should only be updated if the DB still holds that version.

```sql
UPDATE tasks
SET title = 'Write complete JDBC documentation',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42
  AND version = 3
  AND deleted_at IS NULL
RETURNING id, version, updated_at;
```

If one row is updated, the operation succeeded and the version becomes `4`. If zero rows are updated:

- The record may not exist.
- The record may have been soft-deleted.
- Another request may have changed the version.

The application should perform further checks according to permissions and policy to distinguish `404` from a `409` conflict error (or `412 Precondition Failed` when using HTTP `If-Match`). **Do not treat a 0-row result as success** when the API contract requires conflict detection.

### Why Is `version` Needed?

Suppose A and B both read the record at `version = 3`:

```text
A reads v3: title = "Write guide"
B reads v3: title = "Write guide"
A changes title -> "Write JDBC guide", UPDATE WHERE version = 3 -> succeeds, v4
B changes title -> "Write JPA guide",  UPDATE WHERE version = 3 -> 0 rows
B is notified that the data has changed, and must re-read and decide
```

This is **optimistic locking**: it does not lock the row while the user is editing, but it requires checking the version at write time. Checking the version with a separate `SELECT` and then running an unconditional `UPDATE` is not enough, because the data can change between the two statements. The `version = ?` condition must be part of the write statement itself (or use an equivalent locking/transaction mechanism).

When a state transition has business rules, check the input state **together with the update operation**:

```sql
-- Only allow starting a task currently in TODO at version 4.
UPDATE tasks
SET status = 'IN_PROGRESS',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42
  AND status = 'TODO'
  AND version = 4
  AND deleted_at IS NULL;
```

The order of states and which steps may be skipped are business decisions. The example code allows moving from `TODO` to `IN_PROGRESS`; real applications need to define other transitions explicitly.

### Full or Partial Update?

For APIs, distinguish between:

- `PUT` typically represents **replacing the resource representation** according to the API contract; the client must send all fields that the API considers replaceable.
- `PATCH` represents a **partial modification**; an omitted field and a field sent with `null` may carry different meanings.
- `UPDATE tasks SET title = ?` updates a single column in the DB; it does not by itself dictate the HTTP method or the meaning of `null`.

Do not turn a request object into an arbitrary list of updated columns. Only accept allowed editable fields and validate business rules; avoid *mass assignment* vulnerabilities that let a client modify ownership, version, or deletion markers.

**Practice:** read a task at `version = 0`, update it to `version = 1`, and then attempt to update it again using `version = 0`. The second attempt must not modify the record.

## 7. Delete — Soft Delete, Hard Delete, and Restore

### Soft Delete

Soft deletion keeps the row in the DB while excluding it from normal active queries:

```sql
UPDATE tasks
SET deleted_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = 42
  AND version = 4
  AND deleted_at IS NULL;
```

With soft deletion:

- Read/list queries must **consistently** filter `deleted_at IS NULL`.
- Normal active updates must also reject deleted records.
- Only users with appropriate permissions may read deleted records or restore them.
- The data still remains in the DB, still consumes storage, and is still subject to security/data retention rules.
- Unique constraints must be designed intentionally: a soft-deleted record can still occupy a `UNIQUE` value. Some DBs support partial unique indexes for non-deleted rows; you must examine the impact if recreating data with the same business key is allowed.

Restoring (if business requirements allow) is a separate storage-state change:

```sql
UPDATE tasks
SET deleted_at = NULL,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = 42
  AND version = 5
  AND deleted_at IS NOT NULL;
```

The application must verify whether restoring violates constraints with data created after the deletion.

### Hard Delete

```sql
DELETE FROM tasks
WHERE id = 42;
```

After a hard delete, the row is no longer in the table. However, that **does not mean** every copy of the data has immediately vanished: backups, logs, replicas, caches, or downstream systems may still retain the information according to their own mechanisms. If other tables reference the record, foreign keys may block the delete or apply the defined `ON DELETE` behavior. Choosing `CASCADE` must be based on data ownership relationships and business impact, not used indiscriminately just to "make the delete go through."

Soft deletion fits scenarios requiring a trash bin, restore capability, or change investigation; hard deletion fits cases where records must actually be removed per policy or when retention periods expire. Retention periods and cleanup procedures must originate from specific requirements, not an arbitrary default number.

### Idempotency of Delete

Repeating a request to delete an already deleted resource should not accidentally delete a different object. An API may return `204` for both the first delete request and repeated delete requests, or return `404` on subsequent calls depending on its contract; idempotency is about the **final state**, not requiring every HTTP response to be identical. With optimistic locking, a request carrying an old version may receive a conflict response to inform the client that the record has changed.

**Practice:** soft-delete a task, verify that the normal read API does not return it while an admin query still sees `deleted_at`. Then try restoring it with the matching version.

## 8. Implementing CRUD in Java Across the Persistence Boundary

Java applications typically separate at least three responsibilities:

```text
Controller / API
    ↓ receives request, authenticates, validates input
Application service
    ↓ business rules, permissions, transaction boundary
TaskRepository (persistence boundary)
    ↓ JDBC, SQL, row mapping, DB errors
DataSource / Connection pool
    ↓
Database
```

The following JDBC example uses `DataSource`, `PreparedStatement`, and optimistic locking. This is a minimal repository to illustrate operations and results; production code must add authentication, authorization, DTOs, error classification, and a transaction manager when a business flow involves multiple steps.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;
import javax.sql.DataSource;

record Task(long id, String title, String status, long version) {}

public final class TaskRepository {
    private final DataSource dataSource;

    public TaskRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long create(String title, String description) throws SQLException {
        String sql = "INSERT INTO tasks (title, description) VALUES (?, ?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     sql, Statement.RETURN_GENERATED_KEYS)) {
            statement.setString(1, title);
            statement.setString(2, description);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to create record");
            }
            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException("DB did not return generated key for new record");
                }
                return keys.getLong(1);
            }
        }
    }

    public Optional<Task> findActive(long id) throws SQLException {
        String sql = "SELECT id, title, status, version FROM tasks "
                   + "WHERE id = ? AND deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Task(
                        rows.getLong("id"),
                        rows.getString("title"),
                        rows.getString("status"),
                        rows.getLong("version")));
            }
        }
    }

    public boolean rename(long id, long expectedVersion, String newTitle)
            throws SQLException {
        String sql = "UPDATE tasks "
                   + "SET title = ?, version = version + 1, "
                   + "updated_at = CURRENT_TIMESTAMP "
                   + "WHERE id = ? AND version = ? AND deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, newTitle);
            statement.setLong(2, id);
            statement.setLong(3, expectedVersion);
            return statement.executeUpdate() == 1;
        }
    }

    public boolean softDelete(long id, long expectedVersion)
            throws SQLException {
        String sql = "UPDATE tasks "
                   + "SET deleted_at = CURRENT_TIMESTAMP, "
                   + "updated_at = CURRENT_TIMESTAMP, "
                   + "version = version + 1 "
                   + "WHERE id = ? AND version = ? AND deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setLong(2, expectedVersion);
            return statement.executeUpdate() == 1;
        }
    }
}
```

**Read the code by contract, not just by statements:**

- `create` returns the DB-assigned ID. The example assumes the driver supports retrieving generated keys and creates one row at a time. Some DBMSs/drivers require a different key-retrieval approach.
- `findActive` returns `Optional.empty()` when no active row exists; do not turn this normal case into a connection error.
- `rename` and `softDelete` return `false` when no row is updated. **The service must distinguish** nonexistent, already deleted, or version mismatch before returning an API result; a boolean alone does not state the reason.
- `PreparedStatement` passes values as parameters, avoiding direct string concatenation of inputs into SQL.
- `try-with-resources` guarantees closing `ResultSet` and statements and returning the connection to the pool when the operation finishes.
- For a single write statement with auto-commit enabled on the connection, the DB treats the statement as a single transaction unit. When a business flow involves multiple related write steps, the service must coordinate **the same transaction** and roll back when needed; calling repository methods that each acquire their own connection will not automatically form a shared transaction.

JPA/Hibernate can be used instead of JDBC, but the contract and invariants must still be explicit: which records are allowed to be read, version conditions on updates, and deletion policy. When using an ORM, you must understand how it generates SQL, flushes, maps `@Version`, and manages transactions.

## 9. Transactions, Connection Failures, and Consistency in CRUD

An `INSERT` or `UPDATE` may look standalone, yet a business flow often requires updating a change log table, actor details, or notifications for other systems to process. If a "create task" request must insert into both `tasks` and `task_audit`, both changes should reside **in the same transaction** if both are in a single DB:

```text
BEGIN
  INSERT tasks ...
  INSERT task_audit ...
COMMIT
```

If the second operation fails, rolling back avoids creating a task without its mandatory audit event. By contrast, sending an email or calling an external service outside the DB **is not** automatically rolled back with the DB transaction; an outbox mechanism and an idempotent consumer can be used when high reliability is needed.

Distinguish operation outcomes:

| Observed Outcome | Interpretation and Response |
| --- | --- |
| `INSERT` returns key, `commit` is confirmed | Safe to return the created record information |
| `SELECT` returns no rows | Return not-found according to contract and access scope |
| Conditional `UPDATE` affects 0 rows | Check nonexistent / already deleted / version conflict |
| SQL violates `CHECK` or another constraint | Data error; translate into a business error message |
| Deadlock or serialization failure | May retry the **entire transaction** if business logic allows, with a bounded limit |
| Timeout/connection drop at `commit` | Write state may be unknown; require reconciliation/idempotency mechanism |
| DB temporarily unreachable | Bound timeouts and retry counts; never create an infinite loop |

**Common pitfall:** an HTTP request returning an error or timeout does not guarantee the DB rolled back. The DB may have committed while the response was lost on the network. Especially with Create, blind retries can produce duplicate records. With an Update like `SET title = ?`, repeating on an old version is blocked by the `version` condition, though the client still needs to re-read to understand the final outcome.

## 10. Isolation and Concurrency: Records Do Not Stand Still Between Operations

Operations can interleave in sequence:

```text
Time →
A: READ(v7) ---------------- UPDATE WHERE version = 7 → 1 row, v8
B: ------- READ(v7) -------- UPDATE WHERE version = 7 → 0 rows
```

Thanks to the version condition in the write statement, the application detects concurrent modifications and avoids *lost updates*. Without that condition or an equivalent locking mechanism, user B could inadvertently overwrite user A's edit.

Choose protection mechanisms based on the scenario:

| Mechanism | Meaning | Suitable When |
| --- | --- | --- |
| Optimistic locking (`version`) | Detects conflicts at write time; client decides whether to retry or merge | Many readers, few concurrent writers on the same record |
| Conditional update in a single SQL | DB checks invariants directly inside the write statement | State/counters/quantities belonging to a single row |
| Pessimistic locking such as `SELECT ... FOR UPDATE` | Holds row lock within the transaction while deciding | Multi-step coordination is required and waiting on locks is acceptable |
| Higher isolation level | Prevents certain anomalies under concurrent transactions | Complex multi-row rules, requiring evaluation of cost and retries |

A specific DBMS's isolation level affects what a transaction sees, but it does not automatically replace well-designed update conditions. Do not rely on having "just read it" to assume the record is still unchanged.

## 11. Indexes, Auditing, Security, and Record Evolution

### Optimizing Queries for Actual Needs

Lookup by `id` usually leverages the primary key index. Lists filtered by status and update time can consider the following index on PostgreSQL when `EXPLAIN` shows it is needed:

```sql
CREATE INDEX idx_tasks_active_status_updated
ON tasks (status, updated_at DESC, id DESC)
WHERE deleted_at IS NULL;
```

This index better matches queries filtering active tasks by `status`, sorted by `updated_at` and `id`. However, it consumes disk space and adds overhead to `INSERT`/`UPDATE`/`DELETE`; every change to `updated_at` may require updating the index. Measure both read and write workloads before and after adding it.

### Auditing Is Not Just a Timestamp Column

`created_at` and `updated_at` describe points in time; they do not tell who modified which field, what the old value was, or why. If business requirements demand history, design an audit table or event mechanism aligned with retention policy, access permissions, and transactions. Do not treat application logging as a reliable data history when logs can be lost or are not transactional with the record.

### Security at Every CRUD Step

- **Create/Update:** restrict writable fields, use parameterization, validate input data, and enforce role-based permissions.
- **Read:** filter by owner/tenant where applicable, return only necessary fields, and avoid leaking the existence of unauthorized records.
- **Delete:** clearly separate permissions for delete/restore/permanent purge; consider data retention and deletion obligations.
- **Connections:** grant least-privilege DB permissions, protect credentials, configure TLS, and monitor abnormal errors.

### Changing the Schema When Old Data Exists

For example, adding a `priority` column. A safe change must account for older application versions, default values, existing data, and deployment strategy:

1. Add the column in a backward-compatible way with older application versions, potentially allowing `NULL` temporarily.
2. Update the new application to write/read the new column; backfill old rows in batches.
3. Verify the data and transition all application instances to the new version.
4. Once compatibility is guaranteed, tighten `NOT NULL`, add constraints, or drop old structures.

This is expand-and-contract schema evolution. For large tables, lock duration and backfill cost must be tested on a DB matching the production environment.

### Backups and Recovery

Accidental deletions or faulty migrations may require recovery. Define acceptable data loss (**RPO**) and recovery time (**RTO**) targets, perform backups according to policy, and **test restores** using a repeatable procedure. Soft deletion is a business feature, not a substitute for backups; backups likewise do not replace access control and operation correctness checks.

## 12. Mapping CRUD to an API Contract

If implementing REST, a consistent design choice could be:

| Purpose | Method and Path | Common Success Result | Key Conditions |
| --- | --- | --- | --- |
| Create task | `POST /tasks` | `201 Created`, returns `id`/Location | Input validation; idempotency support if needed |
| Read single task | `GET /tasks/{id}` | `200 OK` or `404` | Do not expose deleted/unauthorized records |
| List tasks | `GET /tasks?status=TODO` | `200 OK`, paginated list | Filters and stable ordering |
| Partial update | `PATCH /tasks/{id}` | `200 OK` or `204` | Use version/`If-Match` to prevent overwrites |
| Soft delete | `DELETE /tasks/{id}` | `204 No Content` | Delete permission, idempotency, version policy |
| Restore | `POST /tasks/{id}/restore` | Per contract | Permissions and invariants upon restoration |

The table above is one design choice, not a mandatory rule for every API. In particular, standardize error codes for not-found/conflict/invalid-input, and how clients pass record versions (for example, a `version` field or HTTP `ETag` and `If-Match`).

## 13. Comprehensive Lab: Walking Through a Task's Full Lifecycle

Execute this on a real test DB with a small Java application. At minimum, implement create, read, update, and soft-delete operations, plus an admin query to inspect deleted rows.

| Step | Action | Expected Verification |
| --- | --- | --- |
| 1 | Create a valid task | Has `id`, `status = TODO`, `version = 0`, creation timestamp |
| 2 | Create a task with a blank title | Rejected; no invalid row is inserted |
| 3 | Read by `id` and list | Accurate data, accurate filters, pagination applied |
| 4 | Two clients read the same version and edit | Only one `UPDATE WHERE version` succeeds |
| 5 | Attempt to edit with an old version | Record unchanged; service returns a conflict error |
| 6 | Soft-delete with the correct version | `deleted_at` is populated, `version` increments |
| 7 | Normal read/update after soft delete | Hidden row cannot be read or modified |
| 8 | Restore per policy | Row returns to active list, version increments |
| 9 | Simulate connection drop or timeout | Application classifies error; does not retry infinitely |
| 10 | Verify indexes and backups | Evidence of query measurement and reading from a restored backup |

To verify data, in addition to API responses, query the test table directly:

```sql
SELECT id, title, status, version, created_at, updated_at, deleted_at
FROM tasks
ORDER BY id;
```

Do not judge success solely by receiving HTTP `200`. Compare data before and after each operation, especially after errors, conflicts, or retries.

### Self-Assessment Questions

1. Why is `title` not a good choice for a task's primary key?
2. Why must soft deletion be enforced consistently in both `SELECT` and `UPDATE`?
3. Two users both read `version = 5`. Which SQL statement prevents a stale update from overwriting the newer update?
4. Why can an `UPDATE` affecting 0 rows carry multiple different meanings?
5. When `POST` times out, what do you rely on to know whether it is safe to create the record again?
6. Can `updated_at` replace an audit trail or `version`? Why or why not?
7. When should hard deletion be used, and what must be considered regarding backups, foreign keys, and related data?
8. How can an index make read queries faster while making write operations slower?

If you can explain each step in terms of **precondition → action → postcondition**, point out how the DB preserves invariants, and independently reproduce failure/concurrency cases, you have a solid foundation to move from CRUD to deeper persistence topics: transaction design, multi-record concurrency control, schema migrations, and operating reliable data systems.
