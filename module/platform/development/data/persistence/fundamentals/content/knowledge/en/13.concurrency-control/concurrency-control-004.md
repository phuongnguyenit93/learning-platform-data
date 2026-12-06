# Version-Based Optimistic Locking

A user opens a document edit screen. While they are still reading and editing, a colleague updates the same document and saves it. If the first user's save overwrites the entire record, the colleague's new content may vanish without any error reported by the application. A similar situation arises when two requests simultaneously decrement stock or when multiple processes update the same business record.

**Version-based optimistic locking** solves this with a simple rule: **allow an update only if the record still has the exact version the task read**. If someone else modified it first, the later write is flagged as a conflict; the application gets an opportunity to reload the data, recompute, merge changes, or ask the user to decide.

This lesson belongs to the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, focusing on safe Java persistence design with SQL, JDBC, and JPA. Application-level conflict detection must be distinguished from database isolation levels and internal locking mechanisms: they complement each other rather than being identical.

## 1. From Lost Updates to Optimistic Locking

Suppose the `products` table contains a row:

```text
id = 42
stock = 10
version = 7
```

Two transactions A and B both read these values, each intending to ship 2 items. Both compute `newStock = 8`. If each only runs:

```sql
UPDATE products SET stock = 8 WHERE id = 42;
```

and the DBMS allows both updates to succeed, the final result is `stock = 8` despite confirming two shipments totaling 4 items. This is a **lost update**: the second write uses stale data and overwrites the effect of the first write.

Add a version check condition:

```sql
UPDATE products
SET stock = 8,
    version = version + 1
WHERE id = 42
  AND version = 7;
```

Now only the first task updates successfully and advances `version` from `7` to `8`. The second task using `version = 7` will no longer find a matching row once the first task's change is confirmed. B's write yields **0 rows**, or in some engines/isolation levels a transaction conflict error requiring rollback.

If B still wants to ship 2 items, it can reload `stock = 8, version = 8`, re-evaluate business rules, and attempt a new operation bringing stock down to `6`. For a document edit screen, automatically re-saving old text is usually inappropriate: notify the user or merge changes intentionally.

### Execution Schedule with Version Checking

```mermaid
sequenceDiagram
    participant A as Task A
    participant DB as Database
    participant B as Task B
    A->>DB: SELECT stock, version
    DB-->>A: 10, 7
    B->>DB: SELECT stock, version
    DB-->>B: 10, 7
    A->>DB: UPDATE ... WHERE version = 7
    DB-->>A: 1 row; version becomes 8
    A->>DB: COMMIT
    B->>DB: UPDATE ... WHERE version = 7
    DB-->>B: 0 rows or conflict error
    Note over B: Discard stale attempt; reload and decide handling
```

These steps only illustrate the logical outcome. When two updates are truly concurrent, the DBMS may make one operation wait on a lock or report a serialization error; do not assume every DB returns `0` under every isolation level. The key point is **never accepting both writes based on the same stale version**.

## 2. What Role Does the `version` Column Play?

`version` is a change marker for **a record or protected unit of data**. With each valid modification, the application or ORM advances the version. A write operation carries the version it observed; the database uses that version to decide whether the data is still eligible for modification.

Example table design:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0),
    version BIGINT NOT NULL DEFAULT 0
);
```

Principles to maintain:

1. **Every record has a valid initial version**, such as `0`, and `version` must not be `NULL` if matched with `=`.
2. **Every write path must be controlled**: when updating protected data, check the old version and increment it upon successful write. Admin scripts, native SQL, batch jobs, and ORMs must all follow the same rule.
3. **Comparing and updating must be an atomic operation at the database**. Having the application `SELECT version` and then run a separate `UPDATE` lacking `WHERE version = ?` is insufficient.
4. **Version is not real time**. The number `8` only means the record advanced one version beyond `7`; it cannot be used to deduce update timestamps across multiple tables or databases.
5. **Version scope must match the invariant being protected**. A version on a `products` row protects that row; it does not automatically protect multi-row constraints if transactions update different rows.

Choosing `BIGINT` provides a large version space for write-heavy systems. Have a policy for integer overflow or recreating records with old IDs; in practice, avoid resetting versions such that a stale request accidentally matches a newly created record's predicate.

### Why Not Just Use `updated_at`?

Some systems check `updated_at` instead of `version`, but timestamps carry risks: insufficient resolution to distinguish two close writes, clock drift/adjustments, and time representation/rounding differences between the application and database. Timestamps can work if comparison rules are strictly defined and the DB guarantees appropriate updates, yet an **integer version column** is generally clearer for concurrency control.

## 3. The Core Write: Compare-and-Swap at the Database

A general SQL pattern:

```sql
UPDATE documents
SET title = :newTitle,
    body = :newBody,
    version = version + 1
WHERE id = :documentId
  AND version = :expectedVersion;
```

This is the **compare-and-swap (CAS)** idea: check the expected version, and only apply new data and advance the version while the condition holds. The database evaluates `WHERE` and applies the update in one SQL statement, leaving no gap for another Java operation to slip between the two steps.

| Affected Rows | Interpretation | What the Application Should Do |
| --- | --- | --- |
| `1` | Updated exact one row matching ID and version | Continue business steps in transaction and commit when all succeed |
| `0` | Record missing, version changed, or secondary condition failed | Treat as not updated; diagnose cause if needed, then report conflict / not found / business rule failure |
| Greater than `1` | Abnormal when `id` is a unique key | Inspect schema or SQL statement; never silently treat as success |

A business-conditional `UPDATE` can also guard inventory:

```sql
UPDATE products
SET stock = stock - :quantity,
    version = version + 1
WHERE id = :productId
  AND version = :expectedVersion
  AND stock >= :quantity;
```

If the `UPDATE` affects `0` rows, you cannot immediately conclude "someone else edited it": it could be out of stock or a missing ID. To return a detailed error, the application can load the current state after rollback or inside an appropriate transaction, then interpret it. The re-read state can still change right afterward; the **CAS result** is the authoritative decision on whether that write was accepted.

### Does Optimistic Locking Mean Using No Locks?

No. An `UPDATE` still uses the database's internal synchronization mechanisms (typically write locks or conflict detection). "Optimistic" means **the application does not proactively lock the record at read time to reserve write rights for itself**; it assumes conflicts are rare and checks the condition when actually writing.

## 4. Comparing Three Ways to Update the Same Data

| Approach | Behavior Under Competing Requests | Suitable When |
| --- | --- | --- |
| **Read then write absolute value**, no version check | Can lose updates depending on isolation/engine | Only when business rules accept "last write wins" or another safeguard exists |
| **Atomic update**: `SET counter = counter + 1` | Database coordinates increments/decrements without relying on stale Java reads | Counters, conditional stock, simple increments/decrements |
| **Version-based optimistic locking** | Detects when someone else edited since read; stale write must be rejected | Form edits, interdependent fields, state that must not be overwritten |

For example, incrementing view counts usually only needs:

```sql
UPDATE articles SET view_count = view_count + 1 WHERE id = :id;
```

Adding a version check to **every** view count update can cause unnecessary failures on hot records. Conversely, if a user viewed a form and edited multiple fields, an `UPDATE` based on `expectedVersion` detects changes made while they were working.

The best approach depends on **business semantics**, not just writing fewer SQL statements.

## 5. Java/JDBC Example: Updating a Document with Version Checking

Suppose `documents(id, title, version)` has `id` as primary key and `version BIGINT NOT NULL`. An API supplied the document's version when the user opened the edit screen. Upon saving, the user sends back `id`, `newTitle`, and `expectedVersion`.

The following uses **a conditional update**, then records change history **within the same transaction**. Recording history illustrates how versioning fits inside a multi-statement transaction. The history table structure is assumed to be `document_history(document_id, title, resulting_version)`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class DocumentService {
    private final DataSource dataSource;

    public DocumentService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void rename(long id, String newTitle, long expectedVersion)
            throws SQLException {
        if (id <= 0 || expectedVersion < 0 ||
                newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid request data");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE documents " +
                        "SET title = ?, version = version + 1 " +
                        "WHERE id = ? AND version = ?")) {
                    update.setString(1, newTitle);
                    update.setLong(2, id);
                    update.setLong(3, expectedVersion);
                    if (update.executeUpdate() != 1) {
                        throw new OptimisticConflictException(
                                "Document is no longer at the version read");
                    }
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO document_history " +
                        "(document_id, title, resulting_version) VALUES (?, ?, ?)")) {
                    insert.setLong(1, id);
                    insert.setString(2, newTitle);
                    insert.setLong(3, expectedVersion + 1);
                    insert.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    public static final class OptimisticConflictException
            extends RuntimeException {
        public OptimisticConflictException(String message) {
            super(message);
        }
    }
}
```

Key points to note:

- `expectedVersion` comes from **the data the user read earlier**, not a fresh version lookup that ignores when the user started editing. If the service always reads the latest version and writes immediately, it may fail to notice the user's form was stale.
- Checking `executeUpdate()` is mandatory. Ignoring the updated row count lets the service write history or return success even when the document did not change.
- Incrementing `version` inside the `UPDATE` itself performs checking and updating together.
- The history row and main record must commit/roll back together. If writing history fails, the title change is rolled back too.
- `try-with-resources` closes statements and the connection. With a connection pool, ensure connections return in a clean state for reuse.
- The example assumes version is nowhere near the `BIGINT` limit, the history table is appropriately designed, and `rename` is only called after authorization checks.

If the database returns a serialization or deadlock error instead of `0` rows, the `SQLException` branch rolls back as well. The program must classify errors to decide whether to report a conflict, retry, or propagate an infrastructure failure. An error occurring right at `commit()` can leave the commit status **indeterminate**; critical operations need unique request IDs and reconciliation before retrying.

## 6. JPA/Hibernate: `@Version` Automatic Version Management

Jakarta Persistence provides the `@Version` annotation so the ORM tracks and verifies versions when updating or deleting managed entities.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Document {
    @Id
    private Long id;

    private String title;

    @Version
    private Long version;

    protected Document() { } // For JPA

    public Long getVersion() { return version; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle;
    }
}
```

When a managed entity is modified, the provider typically generates a conditional update equivalent to:

```sql
UPDATE documents
SET title = ?, version = ?
WHERE id = ? AND version = ?;
```

If no row matches, the JPA provider detects a version conflict and may throw `OptimisticLockException` (or a corresponding framework-translated exception). The exception may surface **at flush or commit time**, not necessarily at the field-assignment line.

### Distinguishing Two-Request Contention from Stale Browser Form Data

Suppose a user opens a form on Monday morning at `version = 12`, but someone else edits the document to version `13` in the afternoon. In the evening, the first user hits save. If the service calls `find()` to fetch the latest `version = 13` and applies the old title from the form, the ORM may see no competing transaction during **the brief save request** and let the commit succeed.

Therefore, to protect **user editing time**, the endpoint must pass the version read on the form and the service must verify it:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;
import java.util.Objects;

public class DocumentApplicationService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void rename(long id, String title, long expectedVersion) {
        Document document = em.find(Document.class, id);
        if (document == null) {
            throw new IllegalArgumentException("Document not found");
        }
        if (!Objects.equals(document.getVersion(), expectedVersion)) {
            throw new IllegalStateException("Form data is stale");
        }
        document.rename(title);
        // Provider checks version once more on flush/commit.
    }
}
```

In this snippet, `@Transactional` is `jakarta.transaction.Transactional`; with Spring, you can use `org.springframework.transaction.annotation.Transactional` and a suitable transaction manager. The service class must be properly container-managed. Comparing the client-supplied version catches stale forms, while the ORM's version predicate at flush/commit blocks concurrent transactions during the request.

**Never manually increment `@Version` in Java code on a managed entity**, unless using a mechanism explicitly permitted by the provider. The ORM owns that column. When using native SQL or bulk updates separately, do not assume the provider will increment versions or synchronize entities currently held in the persistence context.

## 7. Handling Conflicts: Notify, Merge, or Retry?

Detecting a conflict is only **the first step**. The response must follow business semantics.

| Business Case | Appropriate Handling When Version Changes | Why |
| --- | --- | --- |
| User editing a long description | Show latest data, allow compare/merge and confirmation | Automatically re-saving stale text could wipe out someone else's edits |
| Deducting inventory quantity | Load latest quantity and version, re-verify stock, and recompute | New value depends on the latest state |
| Updating order status | Re-check whether the state transition is still valid | Status may have moved from `PENDING` to `CANCELLED` |
| Incrementing a counter | Consider atomic SQL update instead of version CAS | Retrying under constant contention can cost more than a simple increment |
| Payment or email request | Look up by request ID and handle idempotently before retrying | Must not create duplicate side effects |

A typical decision flow:

```mermaid
flowchart TD
    A[Read record and version] --> B[Compute changes]
    B --> C[UPDATE with expectedVersion]
    C --> D{Update succeeded?}
    D -- Yes --> E[Commit and confirm]
    D -- No --> F[Rollback and identify conflict]
    F --> G{Safe to recompute automatically?}
    G -- No --> H[Return 409/412 or conflict resolution UI]
    G -- Yes --> I{Retry budget remaining?}
    I -- No --> J[Return conflict error for later handling]
    I -- Yes --> K[Re-read in a new transaction]
    K --> B
```

**Never** swap `WHERE version = :expectedVersion` with the latest version just to force a stale operation to "succeed." Doing so defeats the purpose of optimistic locking.

### Retries Must Be Conditional

For recomputable operations like "deduct 1 unit of stock" without external side effects, a bounded retry loop can be used:

1. Start a **new transaction** for each attempt.
2. Re-read current data and version, and re-verify business invariants.
3. Execute the CAS write and related updates; commit if valid.
4. On a retryable conflict error, roll back, wait briefly with *jitter* if needed, and retry.
5. Stop after the configured limit and return a handleable error; never retry infinitely.

In Spring, avoid retrying via a loop **inside an already-failed `@Transactional` method**: the current transaction may already be marked rollback-only or the persistence context may be inconsistent. Retries should be orchestrated outside the transaction boundary, with each invocation entering a new transaction.

Some lock/serialization errors may be returned by the DB as exceptions rather than a 0-row version mismatch. Classify by DB engine and driver/framework rather than treating every `SQLException` as a retry signal.

## 8. Interaction with Isolation Levels and Database Locks

Optimistic locking runs **on top of** database transaction mechanisms. When multiple sessions run concurrently, a conditional update still interacts with engine locks, snapshots, and conflict-detection rules.

| Context | Behavior to Understand |
| --- | --- |
| `READ COMMITTED` | `UPDATE ... WHERE version = ?` can often wait for a transaction editing the same row, then re-evaluate the predicate per engine rules; a stale writer can update 0 rows |
| `REPEATABLE READ` | Conflict handling differs across DBs; PostgreSQL can raise a serialization failure while other engines follow different snapshot/locking rules |
| `SERIALIZABLE` | The DB protects outcomes equivalent to a serial schedule of committed transactions, yet may abort transactions, requiring application retries |
| `SELECT ... FOR UPDATE` | Pessimistic locking at read time; produces wait/lock behavior different from checking version at write time |

Crucially, **do not rely on isolation level names to skip version checks** when a use case must detect edits made since the user opened a form. A `SERIALIZABLE` transaction on save can still read the latest version and be perfectly serializable, while the user's form has been stale for minutes. `expectedVersion` preserves which version the user actually saw.

Likewise, never call optimistic locking a distributed transaction guarantee. A `version` row in database A cannot stop another service from updating database B without a coordination protocol.

## 9. Scope of Protection: Single Record, Multiple Fields, Multiple Records

### Updating Two Different Fields on the Same Record

Suppose two tasks both open customer profile `version = 4`. A edits the name; B edits the phone number. Even though the fields differ, if both use the same `version`, only one task succeeds immediately while the other hits a conflict. That is **coarse row-level contention**: safe against full-record overwrites, yet potentially reducing concurrent updates.

If independent fields must be updatable without conflicting, you can:

- Update only the actually changed columns using appropriate conditional SQL.
- Split independent data groups into separate rows or aggregates with their own version boundaries.
- Apply an explicit merge policy for parallel edits.

Every choice must preserve cross-field rules. If `startDate <= endDate`, allowing those two fields to update completely independently could violate the invariant.

### Constraints Spanning Multiple Records

Two doctors share an on-call schedule. Each sees the other still on call and updates **their own** status to off call. If each row has its own `version`, both updates can succeed because they touch **two different rows**, breaking the rule "at least one doctor must stay on call." This is an example of **write skew**.

To protect multi-row invariants, add an appropriate mechanism: check at a single contention point (such as a row representing the shift schedule), lock related rows, expressible DB constraints, or `SERIALIZABLE` transactions with retry handling. A row-level version protects only that row's scope.

### Deleting Records

If you want to avoid deleting a document someone else edited, you can also apply CAS:

```sql
DELETE FROM documents
WHERE id = :documentId
  AND version = :expectedVersion;
```

Check the deleted row count just like `UPDATE`. For soft deletes, update `deleted = TRUE, version = version + 1` with the matching version check. If using an ORM, verify `@Version` semantics for `remove` operations per your provider.

## 10. Bulk Updates, Non-ORM SQL, and Migrations

A frequent cause of broken versioning is **a write path that does not increment version**.

For example, in a JPA app with `@Version`, a batch job runs SQL:

```sql
UPDATE documents SET title = 'Normalized Title' WHERE id = 42;
```

If this statement **leaves `version` untouched**, a user still holding `expectedVersion = 5` can execute a CAS write with `version = 5` successfully, even though the batch job altered the data. The protection was bypassed.

Write paths outside the ORM must honor the version rule:

```sql
UPDATE documents
SET title = :newTitle,
    version = version + 1
WHERE id = :documentId
  AND version = :expectedVersion;
```

If an administrative job intentionally overwrites data by policy, it must at least **increment `version`** so stale clients learn the data changed. Avoid half the system using versions while the other half ignores them.

Common deployment pitfalls:

| Situation | Risk | Mitigation |
| --- | --- | --- |
| JPQL bulk `UPDATE` or native SQL | Can bypass entity dirty checking and `@Version` checks | Explicitly add version predicates/increments; manage persistence context |
| Batch jobs updating many rows | Skip versions or trigger mass conflicts | Define clear update and retry policies per job type |
| Caches holding stale entities | Cache serves outdated values/versions | Sync/invalidate cache per app mechanism; CAS remains final guard |
| Importing existing data | `NULL` or inconsistent version columns | Migration adds column, backfills, sets `NOT NULL`, audits write paths |
| Recreating records with same ID | Stale task can match newly initialized version | Consider non-reusable IDs, generation tokens, or tombstone strategies |
| Manually editing `@Version` on managed entity | ORM managed state can become inconsistent | Let provider manage version through JPA; handle external SQL separately |

When adding a `version` column to a live table, consider rolling migrations across application versions. A window where older instances still update without incrementing version can undermine the new guarantee. Plan compatibility and audit all writers before considering optimistic locking fully rolled out.

## 11. APIs and User Experience When Data Is Stale

When users edit data over several minutes, the version must travel from data read through update submission.

For example, a custom API returns:

```json
{
  "id": 42,
  "title": "Draft",
  "version": 7
}
```

On save, the client sends back `expectedVersion = 7`. The server puts it in the `WHERE` predicate; on conflict, the server returns an appropriate error status plus data for the client to reload. Do not "fix" conflicts by having the server read the latest version and overwrite it with stale content.

HTTP also offers **conditional requests** using `ETag` and `If-Match`. For example:

```http
GET /documents/42

HTTP/1.1 200 OK
ETag: "document-42-v7"
```

Then:

```http
PUT /documents/42
If-Match: "document-42-v7"
Content-Type: application/json

{"title":"New proposal"}
```

The server maps the issued strong ETag to the corresponding resource state and accepts the update only while the precondition holds. When `If-Match` no longer matches, the standard HTTP response is **`412 Precondition Failed`**; when an API uses custom version fields, **`409 Conflict`** is also commonly appropriate for business conflicts. If the API requires preconditions on every update, **`428 Precondition Required`** can indicate missing conditions.

ETag is a validator for an **HTTP resource representation**; mapping it to database versions requires careful design. An ETag may depend on version, permissions, representation content, or encoding per API design, and `If-Match` uses strong comparison rules. Do not treat the example string above as a mandatory universal format.

For collaboratively edited documents, the UI should clearly present **what the user edited**, **the latest version**, and sensible actions (reload, copy edits, resolve conflicts). Returning a 409/412 while discarding the user's draft keeps data safe at the expense of poor user experience.

## 12. Monitoring Conflicts and Performance

Optimistic locking avoids holding long locks from the moment a user reads data until they click save. Still, it has costs:

- Storing the version column and incrementing it on writes.
- Stale-version requests must handle failure, reload, or recompute.
- Hot records can experience high conflict rates; repeated retries increase SQL load and latency.
- Transactions still need to be short. A CAS write does not remove the need to release connections, roll back errors, and monitor lock waits.

Metrics to track per use case:

| Metric | Question It Helps Answer |
| --- | --- |
| Optimistic lock conflict count & rate | Are users/tasks frequently colliding on the same records? |
| Retry counts & retry success rate | Are retries resolving conflicts or merely adding load? |
| Update p95/p99 latency | How do conflicts and extra attempts affect users? |
| `UPDATE` 0-row count | Are there many stale reads, unmet business conditions, or bad IDs? |
| Deadlocks, serialization failures, lock waits | Is there DB-level contention beyond version checks? |
| Edit completion rate after conflicts | Can users recover/merge drafts or do they usually abandon? |

Not every 0-row `UPDATE` is a version conflict; measuring conflict rates accurately requires classifying causes. Logs should include correlation ID, operation type, resource ID, expected version, error code, and timing while avoiding sensitive payloads.

## 13. Properly Testing Version-Based Optimistic Locking

A unit test checking that a SQL string contains the word `version` is not enough. You need at least an integration test against a real database, using two independent connections or transactions, to verify competing write behavior.

### Scenario: Two Tasks Editing the Same Row

1. Initialize `documents(id=42, title='A', version=7)`.
2. Tasks T1 and T2 both read `version=7`.
3. T1 updates with `WHERE version=7`, writes `title='B'`, and commits.
4. T2 tries to update with `version=7` to write `title='C'`.
5. T2 must be rejected (`0` rows, optimistic lock exception, or serialization failure depending on engine/isolation), then rolled back if needed.
6. Re-read: data must retain `title='B'`, with new version `8` under a +1-per-write model.

### Scenario: Conflict with a Stale Form

A user opened `version=7`. Another request then updates it to `8` and commits. The user's save request enters a **brand-new transaction** still passing `expectedVersion=7`. The result must be a conflict. This scenario is vital for JPA services because it tests **passing version from the client**, not just the ORM catching two overlapping requests within milliseconds.

### Scenario: Failure Mid-Transaction

If updating the main record and writing an audit row share a transaction, deliberately force the audit `INSERT` to fail. After rollback, both `title` and `version` must remain unchanged. The main record must never advance its version while related business steps failed to complete.

### Scenario: Write Path Bypassing ORM

Have a batch/native SQL query modify the record, then try updating with the old version. If the batch job is a valid writer, the version must have incremented so the stale request fails. This catches gaps often missed when testing only JPA repositories.

### Scenario: Retries

Induce a controlled conflict and verify retry behavior:

- Open a **new transaction** for the next attempt.
- Re-read version and data before recomputing.
- Stop at the retry limit and return an appropriate error under sustained contention.
- Never create duplicate business records or trigger duplicate external side effects due to retries.

Use `CountDownLatch` or barriers in Java to control read/write ordering; avoid relying solely on `Thread.sleep()` to induce races. Testcontainers or an integration database matching your deployment engine helps verify exact engine semantics.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `SELECT version` then `UPDATE` without `WHERE version` | Gap exists between checking and writing | Combine version comparison directly into the write statement |
| Ignoring updated row count | Conflicts reported as success | Handle `0` rows and roll back / classify explicitly |
| Using `@Version` without accepting form version from client | Can overwrite edits made while user was editing | Pass `expectedVersion` and compare before mutating the entity |
| Native SQL / bulk jobs updating data without incrementing version | Stale clients still pass CAS | Standardize write rules across all writers |
| Retrying conflict without re-reading | Repeats stale operation and keeps failing | Start a new transaction, re-read, and recompute |
| Retrying payments, emails, or external calls inside retry loop | External side effects can duplicate | Idempotency, outbox, or separate coordination |
| Using one version to guard invariants across unrelated rows | Write skew can still happen | Add locks/constraints/Serializable or a shared contention point |
| Treating version as a clock or system-wide sequence | Wrongly inferring timing/ordering across records | Understand version applies only to the protected unit of data |
| Incrementing version only on certain update types | Other write paths go undetected | Unify protection scope and all write paths |
| Raising isolation to `SERIALIZABLE` to replace form versions | Adds cost without tracking what form the user read before the request | Use `expectedVersion` for edit history; choose transaction isolation separately |

## 15. Practice Exercise

Suppose a table:

```sql
CREATE TABLE tickets (
    id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO tickets(id, available, version) VALUES (100, 5, 3);
```

Two requests U1 and U2 both want to reserve **4 tickets**, and both read `available=5, version=3`.

**Questions**

1. Write an `UPDATE` statement ensuring tickets are reserved only if `version` still matches and enough tickets remain.
2. If U1 updates and commits first, what are the remaining tickets and version?
3. When U2 uses `expectedVersion=3`, what happens?
4. Should U2 fetch the new version and try reserving 4 tickets again while ignoring the remaining ticket condition?
5. When inserting into `reservations` after deducting tickets, how must the operations be placed inside transaction boundaries?

**Solution Hints**

```sql
UPDATE tickets
SET available = available - :quantity,
    version = version + 1
WHERE id = :ticketId
  AND version = :expectedVersion
  AND available >= :quantity;
```

U1 passes `quantity=4, ticketId=100, expectedVersion=3` and updates exactly one row: `available=1, version=4`. U2 with the stale version cannot be accepted and must receive a conflict or equivalent error. After reloading, U2 sees only **1** ticket left; the request for 4 tickets is no longer valid, so it must report sold out / insufficient tickets. Deducting tickets and creating the reservation must share **one transaction**, paired with a unique request ID constraint to prevent duplicate reservations on replayed requests.

## 16. Things to Remember

- **Version marks the record as read.** Update only when `expectedVersion` still equals the current version.
- **CAS in a single SQL statement** (`UPDATE ... WHERE id = ? AND version = ?`) closes the gap between checking and writing; you must increment version and check affected rows.
- **JPA `@Version`** manages entity versions, yet long-lived forms must pass client versions to detect stale data **from before the save request**.
- **A detected conflict is not a successful update.** Report the error, merge changes, or re-read and retry safely in a fresh transaction.
- **All write paths** (ORM, JDBC, native SQL, jobs, migrations) must follow the same versioning policy.
- **A version protects its matching data scope**, without automatically maintaining invariants across multiple rows or systems.
- **Pick the right tool:** prefer atomic SQL for simple increments/decrements; prefer version checks for edits based on prior reads; use pessimistic locking when locks must be held; use suitable isolation strategies for multi-row rules.

Optimistic locking lets Java applications detect and handle changes occurring **since data was read**, without holding locks the entire time a user or process is thinking. Design quality hinges on defining the right version scope, propagating versions across layers, handling conflicts deliberately, and verifying behavior under real concurrent transactions.
