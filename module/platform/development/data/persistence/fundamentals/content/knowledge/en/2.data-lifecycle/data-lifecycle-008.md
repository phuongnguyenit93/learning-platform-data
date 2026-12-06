# Distinguishing Creating New Data, Overwriting, and Appending to a Log

In the data lifecycle, an application must not only know **where to store data**, but also determine **whether it is creating new data, mutating current state, or recording a trace of an event**. Those three behaviors are commonly called **creating new records (create/insert)**, **overwriting (overwrite/replace/updating state)**, and **appending to a log**.

This lesson belongs to the **Data Lifecycle** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Distinguishing these three write patterns is the starting point for choosing data models and schemas, designing queries and indexes, controlling transactions and concurrency in Java, handling connection failures, evolving schemas, securing data, backing up, and optimizing performance.

## 1. One Scenario, Three Write Patterns

Suppose an application manages customer loyalty points. Customer `101` opens an account with **100 points**, then earns **20 points** after a transaction.

The application can perform three distinct actions:

1. **Create new:** insert account record `101` with a balance of 100 points.
2. **Overwrite/update:** replace the account's current balance state from 100 to 120 points.
3. **Append to a log:** add an event "account 101 credited 20 points" to history without editing older events.

| Write Pattern | Data Appearing After Operation | What the Application Primarily Needs |
| --- | --- | --- |
| Create new | A record or resource that did not exist before | Generate identity, prevent duplicates, establish initial state |
| Overwrite | The current value at a location/identifier is replaced with a new value | Maintain latest state, prevent accidentally overwriting others' edits |
| Append to log | Add a new entry after existing entries; prior history remains logically intact | Capture progression, enable auditing, or reconstruct state in event order |

These three actions are not mutually exclusive. Within one transaction, an application can **update the current account record and simultaneously insert a history entry**. Conversely, an *event-sourced* system can keep the event log as its primary data source and derive the current balance from those events.

~~~mermaid
flowchart TD
    A["Data change request"] --> B{"What is the goal?"}
    B -->|"Entity does not exist yet"| C["Create new: INSERT / CREATE_NEW"]
    B -->|"Change current state"| D["Overwrite: UPDATE / REPLACE"]
    B -->|"Record another event"| E["Append: add log entry"]
    D --> F["Current state"]
    C --> F
    E --> G["Ordered history"]
    G -->|"Can recompute"| F
~~~

The diagram shows the **logical meaning of operations**. At the physical layer, a database management system may use write-ahead logs, data pages, row versions, or other storage structures even when the application invokes an `UPDATE`.

## 2. Creating New: Inserting a Record or Resource That Did Not Exist

**Creating new** writes data with a new identifier or creates a resource at an unoccupied location. In relational databases, the common mechanism is `INSERT`; with files, you can use create-new file modes.

Example accounts table:

~~~sql
CREATE TABLE point_accounts (
    account_id BIGINT PRIMARY KEY,
    points     BIGINT NOT NULL CHECK (points >= 0),
    version    BIGINT NOT NULL DEFAULT 0
);
~~~

Creating a new account:

~~~sql
INSERT INTO point_accounts (account_id, points, version)
VALUES (101, 100, 0);
~~~

If the table has no `account_id = 101` and constraints pass, the command creates one new row. Running the same command again with the same primary key is rejected by the `PRIMARY KEY` constraint. This is a vital mechanism preventing applications from accidentally creating two entities with the same identifier.

### Create New Differs from "Write If Absent"

A common mistake is:

1. Read data to check whether `account_id = 101` exists.
2. If not found, insert the record.

Between those two steps, another concurrent request can still insert the same key. Hence, application-level checks **do not replace** unique keys or conditional insert mechanisms at the data store.

Depending on the DBMS, applications can use `INSERT` with unique constraints, or *upsert* syntax such as `INSERT ... ON CONFLICT`. However, **upsert means "insert if absent, handle conflict if present,"** which is not strictly the same as "create new only." You must decide whether a duplicate key should raise an error, remain untouched, or update.

### Key Questions When Creating New Data

- **Who generates the identifier?** The application, the database, or an ID-issuing service?
- **Are initial values valid?** Are types, foreign keys, `NOT NULL`, `CHECK`, and business rules satisfied?
- **What if the request is re-sent?** Network errors after command success can trigger client retries; handle via unique keys or idempotency keys.
- **Must other operations accompany it?** Creating an account alongside a customer profile may require a single transaction if both reside in the same database.

Creating new does not mean data can never be edited later. It simply describes the action of **creating a new unit of data at execution time**.

## 3. Overwriting: Replacing the Current Value of Existing Data

**Overwriting** replaces the content currently stored at a location or identifier with new content. From a business standpoint, the goal is holding the **current state** rather than keeping every past state inside the same record.

Example of adding 20 points and storing the new balance:

~~~sql
UPDATE point_accounts
SET points = 120
WHERE account_id = 101;
~~~

If the account exists, `points` becomes 120. However, that statement **does not automatically record change history**, and it can accidentally overwrite if another transaction just updated the account.

In SQL, distinguish between:

- **Replacing the whole record logically:** current values are reconstructed from a new object/version.
- **Updating specific columns:** `UPDATE` modifies only specified columns; other columns remain logically unchanged.
- **Delta updates:** `SET points = points + 20` updates relative to the current database value, generally safer than reading into Java, adding locally, and writing back an absolute number.
- **Overwriting files:** replaces an existing file's entire contents; if a failure happens mid-write, the file can be truncated or partially written without a safe replacement protocol.

### Overwrites and Lost-Update Risk

Consider two requests both reading 100 points:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Read 100 points | Read 100 points |
| 2 | Compute 100 + 20 = 120 | Compute 100 + 30 = 130 |
| 3 | Write `points = 120` | Not yet written |
| 4 | Completed | Write `points = 130` |

If both write values calculated from stale data without concurrency control, the final result may be **130** when the business expects **150**. This is the *lost update* anomaly.

One protection mechanism is **optimistic locking** with a version column:

~~~sql
UPDATE point_accounts
SET points = points + 20,
    version = version + 1
WHERE account_id = 101
  AND version = 0;
~~~

The application must inspect the updated row count:

- **1 row:** updated successfully at the expected version.
- **0 rows:** account does not exist or version changed; re-read, report conflict, or retry per business rules—never treat 0 rows as success.

This is one example; databases also offer row locks and various transaction isolation levels. Regardless of mechanism, the goal remains preventing current state from being wrongly overwritten by a request acting on stale data.

### Overwriting Does Not Mean Old Data Completely Vanishes

After an `UPDATE`, normal readers see the new value according to isolation rules. Yet the DBMS may still retain **older row versions**, **WAL/redo logs**, **backups**, or replica data for some time. Hence, "overwriting" in this lesson refers to **mutating visible logical state**, not a guarantee that every byte of the old state has been physically erased.

Similarly, overwriting business values does not by itself address personal-data deletion rights, retention deadlines, or backup cleanup.

## 4. Appending to a Log: Adding New Entries While Preserving Prior Ones

**Appending to a log** adds a new entry to the end of an existing sequence of stored entries. Logically, prior entries are never modified when adding a new entry. A log entry typically captures **the event that occurred**, **timestamp**, **source identifier**, **sequence**, and **data enabling verification or state reconstruction**.

Example account history:

~~~text
Event 1: ACCOUNT_OPENED      account=101, initialPoints=100
Event 2: POINTS_ADDED        account=101, delta=+20
Event 3: POINTS_REDEEMED     account=101, delta=-30
~~~

If these events are interpreted in the right order, the balance computes as:

~~~text
100 + 20 - 30 = 90 points
~~~

There is no need to edit Event 1 to "balance 90." Instead, the application appends a new event. That is the core idea of an **append-only event log**.

### Append-Only Logs and Business Events

A history table can be defined as follows:

~~~sql
CREATE TABLE point_events (
    event_id      VARCHAR(64) PRIMARY KEY,
    account_id    BIGINT NOT NULL REFERENCES point_accounts(account_id),
    delta_points  BIGINT NOT NULL CHECK (delta_points <> 0),
    points_after  BIGINT NOT NULL CHECK (points_after >= 0),
    occurred_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Inserting an event:

~~~sql
INSERT INTO point_events
    (event_id, account_id, delta_points, points_after)
VALUES
    ('earn-101-001', 101, 20, 120);
~~~

Each event is saved as **a new record** in `point_events`. That table uses `INSERT` to implement **business-level appending**; the application must enforce conventions restricting updates/deletes on recorded events if immutable history is required.

Note: **an insert-only SQL table does not automatically guarantee global chronological ordering**. Query order is deterministic only with an `ORDER BY` on a suitable field. Concurrent events also require version locks, per-account sequence numbers, or explicit ordering mechanisms. `occurred_at` alone is not a reliable ordering key in all cases.

### Logs Serve Many Different Purposes

The word "log" can be misleading because at least four distinct kinds exist:

| Log Type | Who Manages It, What Does It Contain? | What Is It Used For? |
| --- | --- | --- |
| **Business event log** | App stores events like "credit points," "confirm order" | Records business progression; can be used to rebuild state |
| **Audit log** | App/system records "who did what, when, to which object" | Traceability, change investigation, control compliance |
| **Write-ahead log (WAL)/redo log** | DBMS stores recovery and durability data | Supports crash recovery and transactions; not a business event API |
| **Application/diagnostic log** | App emits info, warnings, errors, timings | Operational observability and diagnostics; usually has separate rotation and retention |

**Do not conclude** "we have a WAL, so we have an audit log," or "calling `logger.info()` persisted the business transaction." These log types have different structures, lifecycles, access rights, guarantees, and queryability.

## 5. Combining Overwriting Current State and Appending History

A very common design maintains both simultaneously:

- Table `point_accounts` holds the **current balance** for fast reads.
- Table `point_events` holds **change history** for reconciliation and traceability.

For a request adding 20 points to account 101 currently holding 100 points at `version = 0`, you can use a single transaction:

~~~sql
BEGIN;

UPDATE point_accounts
SET points = points + 20,
    version = version + 1
WHERE account_id = 101
  AND version = 0;
-- The application must verify exactly 1 row was updated.

INSERT INTO point_events
    (event_id, account_id, delta_points, points_after)
VALUES
    ('earn-101-001', 101, 20, 120);

COMMIT;
~~~

**This is an illustrative flow, not a script safe to run blindly.** After the `UPDATE`, the application must confirm exactly one row was affected. If not, it must **`ROLLBACK`** without inserting the event or committing. If inserting the event fails (for example, duplicate `event_id`), it must roll back the transaction too. Initial state, expected version, and `points_after` must be computed consistently under the same business logic.

When **both updating state and recording history happen in one database transaction**, the DBMS's atomicity confirms or cancels both together. Do not commit the current-state update and then append the log on a separate connection/transaction if strict synchronization is required: a mid-way connection failure can leave balance and history out of sync.

### Transactions, Retries, and Idempotency

Two details are easily overlooked:

1. If the client loses connectivity right at `COMMIT`, it may **not know** whether the transaction was confirmed. Re-sending the add-20-points request risks crediting twice.
2. If logs can be appended multiple times for the same request, history data can duplicate even though each append succeeded individually.

A **unique request/event ID** such as `earn-101-001`, paired with a **unique constraint** and state-checking flow, helps make operations *idempotent* (repeating them causes no extra business effects). Adding a unique key only on the log table does not fully fix the problem if the balance update and log insert occur outside the same transaction.

### Be Careful Saying "Overwrite and Append Always Go Together"

That is **one design choice**, not a universal requirement. An application needing only the latest state may store only current records. An event-sourced system may use **events as the source of truth** and maintain snapshots/projections rebuilt from the log. Each model carries different query, recovery, and consistency costs.

## 6. The Same Three Write Modes Through Java File APIs

Not just databases—Java NIO also provides modes for creating new files, replacing content, and appending content. The example below illustrates the syntax, assuming the current directory is writable and files start in the described state:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

class WriteModesDemo {
    public static void main(String[] args) throws Exception {
        Path snapshot = Path.of("account-101.txt");

        // 1. Create new: succeeds only if the file does not exist yet.
        Files.writeString(
            snapshot,
            "100",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW
        );

        // 2. Overwrite: replace existing file content with "120".
        Files.writeString(
            snapshot,
            "120",
            StandardCharsets.UTF_8,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING
        );

        // 3. Append to log: append a JSONL line to the end of the file.
        Path journal = Path.of("account-events.jsonl");
        Files.writeString(
            journal,
            "{\"eventId\":\"earn-101-001\",\"delta\":20,\"pointsAfter\":120}\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
    }
}
~~~

Meaning of options:

| Option | Key Behavior |
| --- | --- |
| `CREATE_NEW` | Creates a new file, failing if it already exists; avoids overwriting existing files on initialization |
| `WRITE` | Opens for writing |
| `TRUNCATE_EXISTING` | Truncates existing file when opening for write, then writes new content |
| `CREATE` | Creates file if absent; opens existing file if present |
| `APPEND` | Writes data to the end of the file in append mode |

**Important limitation of the example:** independent NIO operations on two files **do not form an atomic transaction**. If the application crashes after writing the snapshot but before appending the log, the two sources diverge. With multiple concurrent writer processes, do not assume every `writeString` call guarantees intact, non-interleaved JSONL records in the desired order. A crash mid-write can leave a half-written log line.

When building real file-based storage, consider writer locking/coordination, partial-record detection, flush/sync guarantees, writing to a temporary file followed by atomic rename where the platform supports it, and recovery procedures. `Files.writeString` returning also does not automatically mean **fsync** completed on every filesystem.

### JSON Lines Logs and Replayability

The JSONL format (one JSON object per line) is convenient for appending and sequential reading:

~~~json
{"eventId":"open-101","kind":"ACCOUNT_OPENED","initialPoints":100}
{"eventId":"earn-101-001","kind":"POINTS_ADDED","delta":20}
{"eventId":"spend-101-001","kind":"POINTS_REDEEMED","delta":-30}
~~~

When replaying, the processor must recognize event types, validate payloads, deduplicate, and apply in a **deterministic order**. If the file is corrupted halfway through the last line or misses an event, reconstructed state can be wrong. Therefore, logs meant for long-term replay also need schema conventions, versioning, identifiers, ordering, integrity checks, and recovery.

## 7. Is an Append-Only Log Always the Primary Data Source?

No. There are at least three models:

### Model A — Store Current State Only

~~~text
account 101 -> points=120
~~~

On every change, the system updates the current record. This is simple and fast to read, yet history of how changes happened is lost unless stored elsewhere.

### Model B — Current State Plus History

~~~text
Current state: account 101 -> points=120

History:
  opened at 100
  added 20
~~~

The current table is updated and the log is appended in the same transaction. Well suited when features need fast balance reads alongside audit traceability.

### Model C — Event Sourcing

~~~text
Event stream:
  ACCOUNT_OPENED(100)
  POINTS_ADDED(+20)

Projection / snapshot:
  points=120
~~~

The event stream is the **primary data source**; current state is computed from the events. Replaying everything from scratch can be expensive, so applications commonly build projections and periodic snapshots. When event-handling logic or schemas change, you must ensure old events can still replay compatibly.

### Snapshots vs. Append Logs

A **snapshot** captures state at a point in time to accelerate reads or recovery. New snapshots typically replace or supplement older snapshots per retention policy. A **log** describes changes/events over time. To reconstruct state, you can load a snapshot at version `N` and replay events from `N+1`.

A snapshot **does not replace** recording changes occurring after the snapshot was taken; nor should you assume any log suffices for recovery without ordering rules, retention, backups, and integrity verification.

## 8. Comparing Correctness, Concurrency, and Retries

| Criterion | Create New | Overwrite | Append to Log |
| --- | --- | --- | --- |
| Success condition | Creates valid new entity without key/constraint violation | Correct entity, matching version, valid new value | Valid new event with unique ID and proper ordering |
| Common conflicts | Duplicate keys or concurrent creation | Lost updates, writes from stale state | Duplicate events, out-of-order writes, partial writes |
| Database controls | Primary key, unique, foreign key, transactions | `WHERE` conditions, versions, locks, transactions | Unique event ID, transactions, version/sequence |
| On retry | May hit "already exists"; distinguish already-processed from true conflict | `SET x = 10` can be state-idempotent, while `x = x + 10` is not | Appending the same event twice is typically not idempotent without deduplication |
| Typical query | Look up newly created record | Fetch latest state | Inspect history, audit trail, or replay |
| Old data | Did not exist at the new identifier | No longer logical current state | Usually retained per log retention policy |
| Operational cost | ID management, growing record count | Change propagation, index updates, lock contention | Unbounded log growth requiring retention, partitioning, and cleanup |

**Idempotency depends on semantics**, not merely the operation name. For instance, overwriting `points = 120` repeatedly may produce the same final balance, yet can still emit multiple audit events or trigger side effects unless explicitly handled. Conversely, re-running `UPDATE points = points + 20` is a brand-new business mutation.

## 9. Performance, Storage Size, and Data Lifecycle

The three write patterns have different impacts:

**Create new:** increases record count and can grow index size. As data grows, design suitable keys, partitions, or pagination. Inserting rows can incur foreign-key checks and index maintenance costs.

**Overwrite:** convenient for "latest state" queries, yet hot records edited by many users face lock contention. Updating indexed columns increases index maintenance costs. In MVCC engines, old row versions must be cleaned up via engine-specific mechanisms.

**Append to log:** sequential writes can benefit throughput and auditing, yet logs grow continuously over time. Computing "current balance" by replaying full history can become slow; consider projections, snapshots, partitions, indexes, and retention. Business-level append-only does not mean never compacting, archiving, or deleting data per policy.

Lifecycle decisions should be made early:

1. **Retention:** how long are current states and logs retained, and who may delete/hide them?
2. **Schema evolution:** can older events still be read after renaming fields or changing business rules?
3. **Backup/restore:** how are current tables, logs, and projections restored consistently?
4. **Operational observability:** how are write counts, version conflicts, retries, log growth, append lag, and projection drift monitored?
5. **Security:** is sensitive data duplicated into logs/audits, who has access, and how is it encrypted or masked?

Choose write patterns based on business requirements and operational capabilities. Do not adopt an event log just to "keep everything": determine which events carry real value, their retention cost, and how data correctness is guaranteed.

## 10. Common Misconceptions

- **"`INSERT` is an append, so every create-new is logging."** No. `INSERT` creates a row; only when the row lives in a structure with history/event semantics is it business-level log appending.
- **"`UPDATE` always physically erases old data."** No. Storage engines can retain old row versions, transaction logs, and backups.
- **"With a log, transactions are no longer needed."** False. Updating balances and recording events in two separate places without consistency coordination can cause data drift.
- **"Appending is always fast and contention-free."** False. Multiple writers on the same stream, maintaining order and indexes, disk syncs, or replication all carry costs.
- **"`logger.info()` is an audit log or event sourcing."** No. Diagnostic logs serve operations and usually lack transactional guarantees, schemas, and retention needed for authoritative business truth.
- **"Adding points can be retried just like overwriting with a fixed value."** False. Cumulative additions and event appends can both duplicate effects; idempotency must be enforced.
- **"Timestamps alone suffice to order all events."** No. Timestamps can collide, have limited precision, and arrive out of order. Define per-account/stream sequence or commit order explicitly when business rules require it.

## 11. Exercises and Self-Assessment Questions

**Question 1.** The application has no order `order-42` yet and runs `INSERT` to create it. Which write pattern is this?

**Answer:** **Create new**. If it simultaneously inserts a history row "order created," that history row is a separate append operation.

**Question 2.** An API reads balance 100, adds 20 in Java, and runs `UPDATE points = 120`. Meanwhile, another request added 30. What is the risk?

**Answer:** **Lost update**. You need version conditions, atomic database-side increments, or appropriate locks/transactions to avoid overwriting newer state.

**Question 3.** The application appends `POINTS_ADDED(+20)` to the log. Can you conclude the current balance in the accounts table increased by 20?

**Answer:** Not yet. If the log is the source of truth, a projection must apply the event; if the log is history alongside a state table, the update and append must be executed consistently per design.

**Question 4.** File `account-events.jsonl` already has one line, and `Files.writeString(..., APPEND)` is called again. Does the operation automatically guarantee duplicate-event prevention and atomic writes when two processes append concurrently?

**Answer:** No. Append mode only specifies write position; the application still needs coordination, partial-record checks, deduplication, and suitable durability guarantees.

**Question 5.** Why might a database that already has a WAL still need a `point_events` table?

**Answer:** The WAL serves the DBMS's internal transaction recovery mechanisms. `point_events` represents application-designed business events with explicit identifiers, access controls, data models, and retention periods.

**Question 6.** A customer re-sends an add-20-points request after the client received no response. Outline a minimal design to avoid crediting twice.

**Answer:** Attach a **unique request ID**, store a processed marker with a unique constraint, and update the balance plus write the marker/event within **one transaction**. On retry, return the stored result for that request ID instead of crediting again. Also define behavior if an existing request ID arrives with a different payload.

**Hands-on Exercise:** Design features for "change shipping address" and "view change history." Specify the new record created when a customer first adds an address, which columns are updated when editing the address, and what details must be appended to the audit log. Then describe transaction boundaries, lost-update prevention rules, and how to handle a service sending the same request twice. If using Java NIO files instead of a database, identify how the snapshot and log could fall out of sync.

Remember that **creating new** expresses creating a unit of data, **overwriting** expresses replacing current state, and **appending to a log** expresses recording progression over time. When building persistence in Java, decide explicitly whether you need **current state**, **history**, or **both**, then pick matching transactions, concurrency controls, and recovery mechanisms.
