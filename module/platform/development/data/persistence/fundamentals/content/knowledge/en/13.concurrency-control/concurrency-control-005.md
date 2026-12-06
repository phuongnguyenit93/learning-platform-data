# Conditional Updates and Version Checks

In the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, we explore two foundational techniques when multiple requests modify the same data concurrently: **conditional updates** and **version checks** (commonly used for *optimistic locking*). Both allow a Java application to push a critical part of the write decision down to the database, where checking and modifying a row can execute as **one atomic operation**.

Choosing the right data model and writing valid SQL is not enough to guarantee correctness. When two users concurrently place an order, withdraw funds, or edit a document, the data may have changed **after the application read it but before the application wrote it**. You must specify clearly when an update is allowed, when a conflict must be reported, and when the entire transaction must be retried.

## 1. The Problem: Read, Compute, and Overwrite

Suppose a product has **5 units in stock**. Two independent order requests arrive, each needing **4 units**. An unsafe implementation is:

```text
available = SELECT available FROM inventory WHERE sku = 'BOOK-1';
if (available >= 4) {
    UPDATE inventory SET available = available - 4
    WHERE sku = 'BOOK-1';
}
```

The pseudocode looks reasonable, yet the check and update happen at **two separate points in time**. In between, another transaction may have purchased items.

| Time | Transaction T1 | Transaction T2 | Committed Stock |
| --- | --- | --- | --- |
| T0 | | | 5 |
| T1 | Read stock = 5, decide to buy 4 | | 5 |
| T2 | | Read stock = 5, decide to buy 4 | 5 |
| T3 | Deduct 4 and commit | | 1 |
| T4 | | Deduct 4 again and commit, without a guarding condition | **−3** |

If the table allows negative stock, the final result violates the `available >= 0` invariant. With a `CHECK (available >= 0)` constraint, the database may reject the second update; that is a vital safeguard, yet the application still needs to translate the failure into a clear business outcome.

Another equally dangerous variant is Java computing the new number and writing a constant:

```sql
-- Both requests read 5.
UPDATE inventory SET available = 1 WHERE sku = 'BOOK-1';
```

Two writes of the same number 1 can cause the system to **accept two orders** while inventory only decreased once: this is a form of *lost update* or stale-data decision. What needs protection is **that the condition holds at write time**, not merely at the earlier read time.

## 2. Conditional Update: Checking and Modifying in One SQL Statement

A **conditional update** places business criteria directly inside the `WHERE` clause of the `UPDATE` statement. The database updates only rows satisfying the condition when the operation executes under its concurrency mechanism.

PostgreSQL example:

```sql
CREATE TABLE inventory (
    sku       TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version   BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

INSERT INTO inventory (sku, available, version)
VALUES ('BOOK-1', 5, 0);

-- A request needs to purchase 4 units:
UPDATE inventory
SET available = available - 4,
    version = version + 1
WHERE sku = 'BOOK-1'
  AND available >= 4;
```

**You must check the updated row count.** With primary key `sku`, expected outcomes are:

- **1 row:** the request satisfied the condition at update time; if inside a transaction with further steps, the final outcome is only considered complete **after a successful commit**.
- **0 rows:** no matching row, because the product does not exist or stock was insufficient when evaluated; must not treat stock as reserved.
- **SQL error:** handle by error type; lock errors, timeouts, deadlocks, or connection failures are not equivalent to 0 rows.

In PostgreSQL, you can retrieve the updated result in the same statement:

```sql
UPDATE inventory
SET available = available - 4,
    version = version + 1
WHERE sku = 'BOOK-1'
  AND available >= 4
RETURNING sku, available, version;
```

If the condition is not met, `RETURNING` yields **no rows**. Note that `RETURNING` is PostgreSQL syntax (other DBMSs may have similar or different syntax); do not treat it as portable SQL across all engines.

### Why Can't Two Concurrent Requests Both Buy 4 Units?

In PostgreSQL under `READ COMMITTED`, an `UPDATE` modifying a row coordinates via row-level locking. When two transactions concurrently update the same row, the later transaction may have to wait for the earlier one. After the first transaction commits, `WHERE available >= 4` is **re-evaluated** against the appropriate row version before updating.

```text
Initial stock: 5

T1: UPDATE ... WHERE available >= 4
    ⇒ 1 row; stock 5 → 1; COMMIT

T2: UPDATE ... WHERE available >= 4
    ⇒ waits if needed, then re-checks available = 1
    ⇒ 0 rows; reservation denied
```

In PostgreSQL under `REPEATABLE READ` or `SERIALIZABLE`, a competing write schedule can lead to a **serialization failure** rather than returning 0 rows. Handling must depend on the actual error state and isolation level. In other DBMSs, lock-wait details, condition re-evaluation, and error reporting may differ; always verify the behavior of the deployed DBMS/driver.

**There is no need to read stock beforehand just to decide whether you can deduct.** A single `UPDATE ... WHERE available >= ?` does both, eliminating the gap between checking and writing. If the UI needs to display stock, the display read is informational only; the ordering decision must still rely on the conditional update result.

### Common Conditional Update Patterns

| Business Invariant | Representative Statement | What to Check |
| --- | --- | --- |
| Non-negative stock | `UPDATE inventory SET available = available - ? WHERE sku = ? AND available >= ?` | One row updated |
| Non-negative balance | `UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?` | One row updated |
| Valid state transition only | `UPDATE orders SET status = 'PAID' WHERE id = ? AND status = 'PENDING'` | One row updated |
| Claim a waiting job | `UPDATE jobs SET status = 'RUNNING' WHERE id = ? AND status = 'READY'` | One row updated |
| Consume remaining quota | `UPDATE quotas SET remaining = remaining - 1 WHERE id = ? AND remaining > 0` | One row updated |

These examples express invariants on **the same row**. They fit when both the condition and the data to modify belong to one write. If a rule spans **multiple rows**, a single `UPDATE` may not offer enough protection; later sections analyze this limit.

## 3. Version Check: Detecting Changed Data

The condition `available >= 4` protects a business boundary. For document editing, however, the problem is typically **preventing a user from accidentally overwriting content someone else already modified**.

Suppose two people open a document, both reading `version = 7`. The first edits the title; the second edits the body on the stale copy. If both send `UPDATE documents SET body = ? WHERE id = ?`, the later update can silently overwrite the earlier result.

A **version check** adds a monotonically increasing version column and requires each write to carry the version the editor read:

```sql
CREATE TABLE documents (
    id      BIGINT PRIMARY KEY,
    title   TEXT NOT NULL,
    body    TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

INSERT INTO documents (id, title, body, version)
VALUES (42, 'Plan', 'Initial draft', 7);

-- User reads data:
SELECT id, title, body, version
FROM documents
WHERE id = 42;
-- version = 7
```

When writing, the statement must compare against the read `version` and **increment the version in the same `UPDATE`**:

```sql
UPDATE documents
SET body = 'Edited content',
    version = version + 1
WHERE id = 42
  AND version = 7;
-- 1 row: edit accepted, version becomes 8.
-- 0 rows: document does not exist or version changed.
```

This is a form of row-level **compare-and-set (CAS)**: "set the new value only if the control state still equals the value I observed." In applications, it is commonly called **optimistic locking**, even though it normally does not hold a long-lived exclusive lock **for the entire time the user is editing**.

### Schedule of Two Concurrent Editors

| Time | User A | User B | Version in DB |
| --- | --- | --- | --- |
| 1 | Reads document version **7** | | 7 |
| 2 | | Reads document version **7** | 7 |
| 3 | `UPDATE ... WHERE version = 7` → 1 row; commit | | **8** |
| 4 | | `UPDATE ... WHERE version = 7` → 0 rows | **8** |
| 5 | Changes saved | B must load new version / resolve conflict | **8** |

B's write is rejected cleanly. B can still fetch the latest copy and decide to **merge edits**, re-edit on version 8, or prompt the user for confirmation. The application should not blindly repeat the exact `UPDATE` with the new version if that would erase what A just changed.

```mermaid
sequenceDiagram
    participant A as User A
    participant DB as Database
    participant B as User B
    A->>DB: SELECT document (version = 7)
    DB-->>A: Content, version 7
    B->>DB: SELECT document (version = 7)
    DB-->>B: Content, version 7
    A->>DB: UPDATE ... WHERE version = 7
    DB-->>A: 1 row, version 8
    B->>DB: UPDATE ... WHERE version = 7
    DB-->>B: 0 rows (conflict)
    B->>DB: Fetch latest content and version
    DB-->>B: Version 8 to compare/merge
```

### Why Must the Version Increment?

If you only compare a content field, you can encounter the **ABA** problem:

```text
User B reads status = 'DRAFT' (version 4)
User A changes DRAFT → REVIEW → DRAFT (version 6)
B checks status is still DRAFT and thinks nothing changed
```

Comparing `status` alone misses the intermediate change history. Comparing `version = 4` will fail because it is now 6, **provided every relevant update increments the version**. Never reset version back to 0 during edits, imports, or migrations. Choose a sufficiently wide integer type, monitor overflow in long-lived systems, and define explicit increment rules.

**Per-row version is not a database-wide global sequence number.** It is solely a change marker for a single object followed by the update protocol.

## 4. How Are Conditional Updates and Version Checks Similar and Different?

Both share the same pattern:

```text
UPDATE table
SET new_data = ...
WHERE primary_key = ...
  AND guarding_condition;

If rows = 1: write passed the condition
If rows = 0: condition no longer holds, or record does not exist
```

The main difference lies in the **guarding condition**:

| Criterion | Business Condition in `WHERE` | Version Check in `WHERE` |
| --- | --- | --- |
| Question | "Does **current** data allow this operation?" | "Is the data **still identical to when I read it**?" |
| Example | `available >= requestedQuantity` | `version = expectedVersion` |
| Best suited for | Stock reservation, quota deduction, state transitions | Document edits, config updates, long-lived edit forms |
| Info sent from client | Quantity, target ID, business request | Edited payload **and read version** |
| When 0 rows | Condition unmet or row not found | Stale version or row not found |
| Conflict handling | Can return out-of-stock / quota-exceeded result | Typically requires conflict notice and reloading data |

Both techniques can be **combined** to protect both operation validity and writes grounded in a known state:

```sql
-- Example checking both stock and expected version:
UPDATE inventory
SET available = available - 2,
    version = version + 1
WHERE sku = 'BOOK-1'
  AND available >= 2
  AND version = 8;
```

Combining them makes sense when the business requirement **strictly depends on the exact version read**. For simple stock deduction, `version = ?` can cause **unnecessary conflicts**: stock is still sufficient, yet another request updated the row. In that case, checking current quantity alone may fit better. Choose conditions based on the invariant, rather than automatically piling every mechanism onto every statement.

## 5. How SQL Must Be Used to Avoid Check–Write Gaps

### 5.1. Do Not Emulate Conditions with Two Independent Statements

Error-prone pattern:

```sql
SELECT available FROM inventory WHERE sku = 'BOOK-1';
-- Java checks available >= 4.
UPDATE inventory SET available = available - 4 WHERE sku = 'BOOK-1';
```

Under `READ COMMITTED`, these two statements can observe different points in time. Placing them in the same transaction **still does not automatically preserve the read value** without additional locking, suitable isolation, or a write-time check.

Pattern that can protect a row invariant:

```sql
UPDATE inventory
SET available = available - 4
WHERE sku = 'BOOK-1' AND available >= 4;
```

### 5.2. Put the Condition in the Same `UPDATE`

Write conditions relative to **the current value in the database**, such as `available = available - ?`, rather than computing a new number from a potentially stale copy in Java. If you must read first to prepare values, add `version = expectedVersion` or suitable locking to detect changes.

For state transitions, encode the source state:

```sql
UPDATE orders
SET status = 'PAID'
WHERE id = 9001
  AND status = 'PENDING';
```

If the statement affects 0 rows, the order may already be paid, canceled, or nonexistent. Never emit a "paid" event merely because SQL ran **without throwing an error**; you must know a valid update happened and committed.

### 5.3. Database Constraints Remain Necessary

`CHECK (available >= 0)`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` let the database reject invalid states from write paths that fail to use conditional updates properly. A constraint is the **data protection layer**, whereas `UPDATE ... WHERE ...` is the **business protocol** deciding which operations are allowed.

You cannot rely solely on a single-row `CHECK` to maintain multi-row invariants. Rules like "each shift has at least one doctor on call," "a class has at most 30 students," or "the sum of a group of transactions does not exceed a limit" require additional data design and concurrency strategies.

## 6. JDBC Example: Placing an Order with One Conditional `UPDATE`

To inspect the outcome, JDBC provides `PreparedStatement.executeUpdate()`, returning the **number of affected rows** (for `UPDATE`), while `SQLException` is handled separately.

Example repository with a single update statement:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Standalone outside framework transactions; connection configured with auto-commit.
    public boolean reserve(String sku, int quantity) throws SQLException {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }

        String sql = """
            UPDATE inventory
            SET available = available - ?,
                version = version + 1
            WHERE sku = ? AND available >= ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            int affected = statement.executeUpdate();
            return affected == 1;
        }
    }
}
```

The example uses Java *text blocks*. This method assumes **the connection returned by `DataSource` has `autoCommit = true`**, making each statement its own transaction. If the connection participates in a framework-managed transaction, never arbitrarily change `autoCommit` or conclude an update is durable before the parent transaction commits. Transaction ownership must be aligned consistently across your architecture.

With a schema where `sku` is the primary key, an `UPDATE` should affect 0 or 1 row. If business code expects **at most one row** and receives anything else, treat it as a query scope or schema bug rather than ignoring it.

**Limitation of this example:** `false` means **no matching row**, without distinguishing a missing SKU from out-of-stock. A follow-up read can supply a detailed user message, yet the reservation decision must remain anchored to the earlier update outcome. If a network error leaves the client uncertain whether commit succeeded, never equate that error with `false`.

### What If an Order Also Needs to Be Inserted?

Reserving stock and creating an order normally must **commit together or roll back together**. The transaction boundary must encompass both changes:

```text
BEGIN
  UPDATE inventory
    SET available = available - :qty
    WHERE sku = :sku AND available >= :qty;
  check updated row count = 1
  if not: ROLLBACK, return out-of-stock / not-found result

  INSERT INTO orders (request_id, sku, qty, status)
    VALUES (:requestId, :sku, :qty, 'PENDING');
  COMMIT
```

If the `INSERT` fails, the stock deduction must roll back too. In JDBC, you typically use `connection.setAutoCommit(false)`, `commit()` on success, and `rollback()` on failure, closing connections via `try-with-resources`. If `commit()` loses its response due to a dropped connection, the client may **not know** whether the transaction committed; you need a unique `request_id`, a status lookup mechanism, and idempotency rules before resending the request.

## 7. JDBC Example: Editing a Document with `expectedVersion`

For an edit form, the client must retain the version read alongside the user's edited content. For example:

```json
{
  "documentId": 42,
  "expectedVersion": 7,
  "newBody": "Edited content"
}
```

The repository can return the updated row count or a status result type. Simple example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DocumentRepository {
    private final DataSource dataSource;

    public DocumentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // false: no row matched id + version.
    public boolean replaceBody(long id, long expectedVersion, String newBody)
            throws SQLException {
        if (expectedVersion < 0 || newBody == null) {
            throw new IllegalArgumentException("Invalid input");
        }

        String sql = """
            UPDATE documents
            SET body = ?, version = version + 1
            WHERE id = ? AND version = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, newBody);
            statement.setLong(2, id);
            statement.setLong(3, expectedVersion);

            return statement.executeUpdate() == 1;
        }
    }
}
```

This snippet also assumes an independent connection's auto-commit configuration. If editing the document also requires writing history, checking update permissions against DB data, or creating an outbox event, place them in **the same transaction**. When adding reads and conditions spanning multiple rows, re-evaluate the isolation/locking of the whole transaction rather than only the versioned `UPDATE`.

At the application layer:

1. The client sends `expectedVersion` obtained when loading the document.
2. The repository executes `UPDATE` filtering on primary key **and** version.
3. If it returns **1**, commit the transaction and return the updated data/version.
4. If it returns **0**, check whether the document still exists; if so, it is a **version conflict**—return info so the client can reload and compare.
5. If SQL throws an error, handle it according to its cause; do not equate exceptions with version conflicts.

In HTTP APIs, edit conflicts can be represented by **`409 Conflict`**. When using HTTP conditional protocols such as **`If-Match`** with an ETag, a stale precondition is typically expressed as **`412 Precondition Failed`**. Map ETags and verify versions consistently at the persistence layer; checking headers only at the web layer without guarding SQL still leaves a race condition.

## 8. When Using JPA/Hibernate and Spring

JPA supports optimistic locking via the **`@Version`** annotation. When a managed entity changes and flushes, the provider uses the version to detect conflicts and manages the version value per its rules.

Example entity declaration:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "documents")
public class Document {
    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String body;

    @Version
    private long version;

    protected Document() {
    }

    public void replaceBody(String newBody) {
        if (newBody == null) {
            throw new IllegalArgumentException("Body cannot be null");
        }
        this.body = newBody;
    }
}
```

Example service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void replaceBody(long documentId, String newBody) {
        Document document = entityManager.find(Document.class, documentId);
        if (document == null) {
            throw new IllegalArgumentException("Document not found");
        }
        document.replaceBody(newBody);
        // Provider flushes when needed and checks version on update.
    }
}
```

This illustrates **two concurrent transactions modifying the same loaded entity**, such as two service calls reading the same version before either commits. For **edit forms spanning multiple HTTP requests**, loading the **latest version** and overwriting it **will not automatically know** which version the client originally read. In that case, the API must accept **`expectedVersion`** from the client and verify it inside the transaction, or use explicit merge/optimistic-lock checks, to avoid overwriting newer edits with stale content.

Points to watch:

- `@Version` controls changes **managed by the persistence provider**. JPQL/SQL bulk updates or direct SQL can **bypass** automatic version checking/incrementing; handle those write paths explicitly if used.
- Conflicts may only surface at `flush()` or `commit()`, not necessarily when calling a setter. JPA typically throws `OptimisticLockException`; Spring may translate it into a corresponding data-access exception.
- A transaction failed due to optimistic locking generally must roll back; to retry, start a **new transaction** and re-read state before deciding.
- Never manually alter a `@Version` property like an ordinary business field; let the provider manage version lifecycle per convention.
- When using Hibernate/Spring, know your exact framework version and transaction management mechanics. Never assume an annotation alone resolves invariants spanning multiple entities.

## 9. Handling Outcomes, Conflicts, and Retries

The key rule is **never collapse every unsuccessful outcome into an infinite retry branch**:

| Outcome | Possible Meaning | Reasonable Action |
| --- | --- | --- |
| `UPDATE` affects **1 row** | Condition held at update time | Complete transaction steps, commit, then confirm success |
| `UPDATE` affects **0 rows** with stock predicate | Insufficient stock or missing SKU | Return business outcome; query further if needed to distinguish causes |
| `UPDATE` affects **0 rows** with version predicate | Record deleted or version changed | Inspect current state; report conflict or let user merge edits |
| PostgreSQL SQLSTATE **`40001`** | Transaction rejected to guarantee serializability | Roll back and retry **the entire transaction** with bounded attempts and delay |
| PostgreSQL SQLSTATE **`40P01`** | Deadlock | Roll back; optionally retry transaction depending on business semantics |
| Connection lost while sending `COMMIT` | Outcome may be **indeterminate** to client | Reconcile by unique request ID before replaying |
| `UNIQUE` or `CHECK` violation | Data constraint rejected the change | Classify as business error or programming bug; do not retry blindly |

### When Should You Retry?

**Consider retrying** on transient conflicts where the operation can be safely recomputed: serialization failures, deadlocks, or contended updates with an explicit retry policy. A retry must re-run **reads, checks, computations, and writes in a fresh transaction**, not just repeat the final statement.

**Do not auto-retry by ignoring a stale version** for user document edits. If A changed the text, auto-retrying B's write with the new version can wipe out A's edits. Instead, return a conflict or apply a well-defined merge algorithm.

**Never retry unboundedly:** heavy contention on a hot row can amplify load across the system. Cap attempt counts, apply backoff with jitter, track conflict metrics, and return a clear failure once attempts are exhausted.

### Idempotency Differs from Optimistic Locking

An order request might be resent after a timeout. If the client missed the response, the first attempt **may have already committed**; sending another conditional stock deduction will deduct inventory a second time if stock remains.

**Optimistic locking only detects edits based on a stale version.** It does not know whether two submissions represent **the same purchase intent**. To prevent duplicate actions, use a unique `request_id`, store the business outcome in the same transaction, and check it before executing again. When publishing events to a message broker, consider a transactional outbox and idempotent consumers.

## 10. Limitations: Multi-Row Invariants and Write Skew

Predicates inside one `UPDATE` and per-row version columns **do not automatically protect every system-wide rule**.

For instance, every shift must have **at least one doctor on call**. Two doctors both read on-call count = 2, and each updates **their own** status to off call:

```text
T1: reads An + Binh both on call
T2: reads An + Binh both on call

T1: UPDATE doctor SET on_call = false, version = version + 1
    WHERE doctor_id = An AND version = 7;    -- 1 row

T2: UPDATE doctor SET on_call = false, version = version + 1
    WHERE doctor_id = Binh AND version = 3;  -- 1 row

T1 and T2 can both commit ⇒ zero doctors on call
```

This is **write skew**: the two transactions update **two different rows**, so both version checks **can succeed**. To protect multi-row invariants, you can:

- Use true `SERIALIZABLE` transactions with full-transaction retries on rejection.
- Lock **the same representative row** for the shift before counting on-call doctors, then decide/update in the same transaction under a suitable isolation level.
- Restructure data so the invariant is expressed via an aggregate row, e.g., a counter with `UPDATE ... WHERE count > 1`, ensuring every write path follows the counter protocol.
- Use appropriate DB constraints, triggers, or controlled procedures if the rule permits.

Distinguish **single-row scope** from **multi-row scope**, as well as **single DB** from **multiple services**. A local transaction does not automatically guarantee atomic updates across external systems.

## 11. Performance, Indexes, and Operations

Conditional updates typically reduce round trips compared to "`SELECT` then `UPDATE`" and clarify the success point. Yet they do not mean locks are absent or bottlenecks cannot form:

1. **Filter by primary key or a suitable index.** Clauses like `WHERE sku = ?` or `WHERE id = ?` narrow down the target row. Lacking key criteria can accidentally update many rows.
2. **Keep transactions short.** Updated rows normally undergo locking/write coordination for the transaction duration. Avoid HTTP calls or user waits while a transaction is open.
3. **Identify hot rows.** Stock for a bestselling item, remaining-slot counters, or summary rows can attract heavy contention and increase waits.
4. **Monitor conflicts.** Track 0-row `UPDATE` counts by reason, deadlocks, serialization failures, lock timeouts, and transaction duration.
5. **Do not mix write protocols.** If Java uses `version` while a SQL job updates rows without incrementing `version`, optimistic locking can miss changes.
6. **Be cautious with batch/bulk updates.** Batch update counts report differently; inspect per-record counts if business rules require per-row CAS. ORM bulk updates can bypass `@Version`.
7. **Guard data in the schema.** `CHECK`, `UNIQUE`, `FOREIGN KEY`, exact currency types, and safe migrations curb bugs from unexpected update paths.

For durability, a statement reporting "1 row" inside an open transaction only means **the `UPDATE` succeeded within that transaction**. Only after a successful commit—under your configured storage guarantees—should the application treat the operation as finalized. Lost commit responses require reconciling by request identifier rather than guessing from an error code.

## 12. Testing Two Competing Transactions

Sequential tests often miss bugs hiding between read and write times. To verify these techniques, use **two independent connections** and control execution ordering.

### Scenario A: Reserving 4 Units Out of Stock 5

Initialize `available = 5` for the same SKU, then concurrently submit two operations:

```sql
UPDATE inventory
SET available = available - 4,
    version = version + 1
WHERE sku = 'BOOK-1' AND available >= 4;
```

After both transactions finish:

- **Only one request is confirmed successful**; the other returns 0 rows or handles a conflict error depending on isolation level.
- Final stock must be **1**, not −3 and not still 5 if one request was confirmed.
- Two successful orders must not be recorded when both requests required 4 units.

If testing under PostgreSQL `READ COMMITTED`, the later operation usually waits and re-evaluates the condition. If testing under higher isolation, expect and handle serialization failures properly; never write tests assuming every DBMS throws the exact same error type.

### Scenario B: Two Editors Modifying Version 7

Initialize a document with `version = 7`, have two threads read that version, and both run:

```sql
UPDATE documents
SET body = 'User edit',
    version = version + 1
WHERE id = 42 AND version = 7;
```

Expected outcome: one update succeeds, the other returns 0 rows or encounters a contention error to handle; **two edits never silently overwrite each other**. Final version is 8 if one operation was accepted.

### Scenario C: Catching a Write Path That Bypasses Version

Execute a direct SQL statement altering content **without incrementing version**:

```sql
UPDATE documents
SET body = 'Change from external job'
WHERE id = 42;
```

A client holding `expectedVersion = 7` can still write successfully because the DB version remained 7. This test proves **correctness requires every write path to obey versioning**. Fix the job's update protocol, not just the main application repository.

### Scenario D: Multi-Step Operation

Let stock reservation succeed, then deliberately fail order insertion inside **the same transaction**. Verify stock rolls back to its initial value. If order creation and stock reservation used separate transactions, the test should reveal data drift—an atomicity boundary bug alongside concurrency control.

## 13. Self-Assessment Questions

**1.** Two requests both read stock 5, and each wants to buy 4. Why can `SELECT available` followed by `UPDATE available = available - 4` fail under `READ COMMITTED`?

Because after the second request's `SELECT`, the first request may commit and invalidate the condition to buy 4. Checking and updating must be protected together, such as `UPDATE ... WHERE available >= 4`.

**2.** `UPDATE ... WHERE id = 42 AND version = 7` affects 0 rows. Can you be certain it was a version conflict?

No. The record may not exist or may have been deleted. Inspect current state to distinguish the cause and return the appropriate business result.

**3.** Why doesn't JPA `@Version` always protect a form a user opened 30 minutes ago?

If the update request reloads the **latest** entity without comparing against the version the client originally opened, the provider only sees the freshly loaded entity's version. You must carry `expectedVersion` across the request boundary and check it on update.

**4.** Why can two doctors both going off call bypass two `UPDATE ... WHERE version = ?` statements?

Because each transaction updates **a different row**. Per-row versions do not detect violations of a shared rule like "at least one person on call"; multi-row invariants need broader protection.

**5.** When a payment request loses its connection at commit time, should you immediately retry the entire operation?

Never assume the first attempt failed. First reconcile via a unique request ID or durable transaction state to avoid performing the business operation twice.

## Conclusion

**Conditional updates** answer: *"Does the current data permit this operation?"* **Version checks** answer: *"Is the object still at the version I read?"* Both use a conditional `UPDATE` and require the application to verify **updated row counts**, handle SQL errors separately, and confirm business success only after the transaction commits.

In Java's persistence layer, choose conditions from **true business invariants**, maintain versions consistently across all write paths, define proper transaction boundaries, and test concurrent requests. Invariants spanning multiple rows or multiple systems require additional transaction, locking, isolation, and idempotency strategies; a single version column cannot replace the entire concurrency control design.
