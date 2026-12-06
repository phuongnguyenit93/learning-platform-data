# Distinguishing Create, Update, and Upsert

When receiving a request to store information, an application must know precisely whether the intended operation is **creating a new record**, **modifying an existing record**, or **creating if absent and updating if present**. All three operations may produce the same final state when viewed afterward, yet they differ in preconditions, duplicate-key handling, concurrent updates, access control, and retry behavior after connection failures.

This lesson belongs to the **Data Operations** chapter of `DATA_PERSISTENCE_FUNDAMENTALS`. We use an example of storing user preferences to examine `INSERT`, `UPDATE`, and **upsert** in PostgreSQL, then compare with MongoDB and design persistence boundaries in Java. Examples emphasize data correctness, constraints, transactions, performance, and operations; exact SQL syntax may vary in other DBMSs.

## Learning objectives

After this lesson, you can:

- Distinguish the business contracts and outcomes of create, update, and upsert.
- Understand the impact of primary keys, `UNIQUE` constraints, `WHERE` clauses, and affected row counts.
- Write `INSERT`, conditional `UPDATE`, and `INSERT ... ON CONFLICT ... DO UPDATE` in PostgreSQL.
- Recognize *lost update* bugs, handle conflicts with versioning, and design safe retries.
- Choose the appropriate operation for orders, payments, settings, synced data, and counters.
- Define Java repository methods so they never hide differences between these operations.

## 1. All write data, yet three different contracts

Consider a preference record for user `user_id = 42` storing light/dark theme and notification opt-in.

| Operation | Initial intent | When row does not exist | When row already exists | Expectation on conflict |
|---|---|---|---|---|
| **Create / Insert** | Add a new entity | Creates row | Rejects if unique key collides | Report duplicate or handle per create contract |
| **Update** | Modify an existing entity | Does not create row | Modifies rows matching condition | Can detect stale version or insufficient permission |
| **Upsert** | Ensure row has target state | Creates row | Updates row matching conflict key | DBMS picks insert/update branch consistently per supported mechanism |

This distinction is **business semantics**, not merely method naming. For example, a payment-creation API must not silently update an old payment when it receives the same transaction key with a different amount. Conversely, a settings-sync job may be permitted to create default settings when absent and update them when present.

Simple decision flowchart:

```mermaid
flowchart TD
    A[Receive write command] --> B{What does the business command intend?}
    B -->|Create new entity| C["INSERT: key collision is a conflict"]
    B -->|Modify existing entity| D[UPDATE with key and conditions]
    B -->|Set state whether present or not| E[UPSERT by unique key]
    D --> F{Row and version match?}
    F -->|Yes| G[Updated]
    F -->|No| H[Not found or conflict]
```

Before choosing an operation, answer: **which identifier is considered unique**, is overwriting prior data permitted, must history be preserved, and what should be returned if the row does not exist?

## 2. Preparing schema and identity

The PostgreSQL example below stores one preference row per user. To keep the lesson self-contained, no `users` table is defined; in a real system with a users table in the same database, consider adding a foreign key on `user_id` referencing that table.

```sql
CREATE TABLE user_preferences (
    user_id           bigint PRIMARY KEY,
    theme             text NOT NULL DEFAULT 'SYSTEM',
    marketing_opt_in  boolean NOT NULL DEFAULT false,
    revision          bigint NOT NULL DEFAULT 0,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_user_preferences_theme
        CHECK (theme IN ('LIGHT', 'DARK', 'SYSTEM')),
    CONSTRAINT ck_user_preferences_revision
        CHECK (revision >= 0)
);
```

`PRIMARY KEY (user_id)` ensures each user has at most one row and provides the conflict-detection key. `CHECK` blocks invalid themes, and `NOT NULL` blocks missing required fields. `revision` detects two requests modifying the same stale state. `created_at` records creation time, while `updated_at` must be actively updated by the update command; `DEFAULT now()` **does not automatically refresh** on `UPDATE`.

When an entity has a generated surrogate key (`id`) and a business code (`external_id`), place `UNIQUE` on the business code if duplicates are forbidden. UPSERT only detects conflicts on **the key or unique constraint specified in the statement**; an auto-incrementing surrogate key does not enforce business uniqueness.

## 3. Creating with INSERT

`INSERT` expresses the request to **add a new row**. If the key does not collide and all constraints pass, PostgreSQL adds the row; if `user_id` collides, it raises a unique-key violation.

```sql
INSERT INTO user_preferences
    (user_id, theme, marketing_opt_in)
VALUES
    (42, 'DARK', true)
RETURNING user_id, theme, revision, created_at;
```

Here `revision` receives the default `0`, and timestamp columns use `now()`. `RETURNING` hands back the persisted values so the app knows the identity and revision. Rerunning the statement with `user_id = 42` when the row already exists causes PostgreSQL to fail with a primary-key violation without **overwriting** old values.

Key points:

- **Checking existence beforehand is insufficient:** two concurrent sessions can both read "not found" and then both `INSERT`. Only a unique constraint prevents duplicate storage.
- **DB-generated IDs:** other examples may use `GENERATED ... AS IDENTITY` and read the key via `RETURNING`. Never compute a new ID via `MAX(id) + 1`, as concurrent sessions can choose the same number.
- **Duplicate request failures:** a client that loses the response after `INSERT` succeeds may resend the request. The retry hits a key collision; the app must distinguish a valid retry from a different request reusing the same key.
- **Invalid data:** violations of `CHECK`, `NOT NULL`, or `FOREIGN KEY` must still fail even when there is no primary-key collision.

### Is INSERT ... ON CONFLICT DO NOTHING an upsert?

```sql
INSERT INTO user_preferences (user_id, theme)
VALUES (42, 'DARK')
ON CONFLICT (user_id) DO NOTHING
RETURNING user_id;
```

This statement **creates if absent, keeps unchanged if present**. It is commonly called *insert-if-absent* or *insert-ignore*, distinct from an upsert with an update branch. On key collision, `RETURNING` returns zero rows; never conclude the user already has `'DARK'` because the existing row might be `'LIGHT'`. For idempotency, compare the request's data before treating a conflict as equivalent success.

## 4. Modifying with UPDATE

`UPDATE` modifies **rows satisfying the `WHERE` condition**. If no row matches, PostgreSQL does not automatically create a new row.

```sql
UPDATE user_preferences
SET theme = 'LIGHT',
    revision = revision + 1,
    updated_at = now()
WHERE user_id = 42
RETURNING user_id, theme, revision, updated_at;
```

If row `user_id = 42` exists, the statement updates the theme and increments the revision. If absent, `RETURNING` is empty and **the affected row count is 0**. Matching zero rows in `WHERE` does not raise a SQL error.

**Be careful with `WHERE`:** omitting conditions can overwrite every row in the table. In multi-tenant applications, `WHERE` must also enforce tenant/partition scope and appropriate access checks. Knowing an ID does not prove the caller is allowed to modify that row.

### Conditional updates to prevent lost updates

Suppose two browser sessions both read settings at `revision = 4`. Browser A changes theme to `'DARK'`, while B edits another field based on revision 4. If both overwrite the full row, the second write can erase the first change. Use **optimistic locking**:

```sql
UPDATE user_preferences
SET theme = 'DARK',
    revision = revision + 1,
    updated_at = now()
WHERE user_id = 42
  AND revision = 4
RETURNING user_id, theme, revision;
```

If A updates first, `revision` becomes 5. B's condition `revision = 4` updates **0 rows**, signaling that the data changed or the row is missing/inaccessible. The application can re-read to distinguish causes and either report a conflict, prompt the user to review, or merge changes per business rules. Never retry by dropping the revision condition, as that turns a conflict into a silent overwrite.

When updating only submitted fields, distinguish **omitting a field** from **sending `null` to clear a value**. A PATCH-style API can preserve omitted fields, whereas a full-replacement request needs an explicit contract. Using `COALESCE(:param, existing_value)` indiscriminately prevents the application from intentionally setting a column to `NULL`.

### Incremental UPDATE vs. assignment UPDATE

```sql
-- Running twice increments by 2: not idempotent.
UPDATE counters SET value = value + 1 WHERE counter_id = 7;

-- Running twice may yield the same final value, yet still trigger
-- side effects if there are triggers, revision increments, or updated_at.
UPDATE counters SET value = 10 WHERE counter_id = 7;
```

For counters, inventory deductions, or balance credits, define a duplicate-request policy. An atomic increment in the database prevents client-side read-modify-write lost updates, **but does not prevent adding twice** when the same event is replayed.

## 5. Upsert: create if absent, update if present

**Upsert** combines both business branches in a single storage-supported statement or API: create if no row has the unique key, or update if an appropriate conflict occurs. PostgreSQL uses `INSERT ... ON CONFLICT ... DO UPDATE`.

```sql
INSERT INTO user_preferences
    (user_id, theme, marketing_opt_in)
VALUES
    (42, 'DARK', true)
ON CONFLICT (user_id) DO UPDATE
SET theme = EXCLUDED.theme,
    marketing_opt_in = EXCLUDED.marketing_opt_in,
    revision = user_preferences.revision + 1,
    updated_at = now()
RETURNING user_id, theme, marketing_opt_in, revision;
```

In PostgreSQL syntax, `EXCLUDED.theme` and `EXCLUDED.marketing_opt_in` refer to the values **proposed for insertion** that caused the conflict. When no row exists, the DB inserts with `revision = 0`; when a row with `user_id` exists, it overwrites the listed fields and increments `revision`. Columns omitted from `SET`, such as `created_at`, stay unchanged on the update branch.

With an appropriate unique constraint, PostgreSQL executes the insert/update choice atomically under `ON CONFLICT DO UPDATE` even across concurrent sessions. That does not mean a **multi-table** business workflow is transactional by itself, nor does it ensure user intent is preserved if multiple clients submit stale states. This upsert uses **last-writer-wins semantics for content** across consecutive writes to the same key; it does not check `expectedRevision`.

### Avoiding updates when data has not changed

The upsert above increments `revision` and changes `updated_at` even when the user resends identical values. To skip unnecessary writes:

```sql
INSERT INTO user_preferences
    (user_id, theme, marketing_opt_in)
VALUES
    (42, 'DARK', true)
ON CONFLICT (user_id) DO UPDATE
SET theme = EXCLUDED.theme,
    marketing_opt_in = EXCLUDED.marketing_opt_in,
    revision = user_preferences.revision + 1,
    updated_at = now()
WHERE (user_preferences.theme, user_preferences.marketing_opt_in)
      IS DISTINCT FROM (EXCLUDED.theme, EXCLUDED.marketing_opt_in)
RETURNING user_id, theme, marketing_opt_in, revision;
```

`IS DISTINCT FROM` compares values while treating `NULL` cleanly as distinct from non-NULL, avoiding surprises from `<>`. With this clause:

- Row absent: inserts and returns one row.
- Row present with different values: updates and returns one row.
- Row present with identical values: skips the update branch; `RETURNING` **returns zero rows**.

Thus, `0` rows returned here **does not indicate failure**; the state may already match what was requested. If the caller needs the current settings returned, add an appropriate read path with proper authorization and data checks. The `WHERE` on `DO UPDATE` only filters the update branch after a conflict; it does not replace a version guard when an edit requires overwrite protection.

### Upsert is not the same as SELECT/UPDATE then INSERT

Error-prone pattern:

```text
if (SELECT by key finds no row) {
    INSERT new row;
} else {
    UPDATE existing row;
}
```

Sessions A and B can both see "absent" and both insert. Without `UNIQUE`, the result is **two business-duplicate rows**; with `UNIQUE`, one session errors out. Trying `UPDATE` first, seeing 0 rows, and then running `INSERT` suffers from a similar race. In PostgreSQL, prefer `ON CONFLICT` when true unique-key upsert is desired. On other DBMSs, check the specific upsert/MERGE behavior, isolation level, and retry semantics; never assume every API named `upsert` shares the same concurrency guarantees.

## 6. When should you not choose upsert?

Upsert is convenient, yet it can **hide business errors** when an entity must not be auto-created or old data must not be overwritten.

| Scenario | Better operation | Reason |
|---|---|---|
| Create a new order with a unique request key | `INSERT`, unique constraint, and idempotency key | Duplicate key with differing content must conflict, not overwrite the order |
| Edit shipping address of an unsubmitted order | `UPDATE ... WHERE order_id = ? AND status = 'DRAFT'` | Must not create a new order on wrong ID or locked order |
| Sync UI preferences from a client | Upsert by `user_id` when overwrite is accepted | Allows initial creation and setting desired state |
| Change balance or increment counter | Conditional transformation command, transaction/idempotency | State-setting upsert can wipe concurrent changes; repeated adds double-count |
| Record payment result from external gateway | Unique event key and valid state transition | Same ID with differing amount/outcome is an anomaly requiring reconciliation |
| Update a document opened for editing by a user | `UPDATE` with `expectedRevision` | Prevents stale saves from overwriting newer edits |

Even for upserts that are allowed on settings, ask: **Who owns the final value?** If two devices edit offline and sync later, last-writer-wins can drop updates. You may need versioning, server-validated timestamps, per-field merge rules, or user conflict resolution.

## 7. Idempotency, retries, and connection failures

An **idempotent** operation yields the same observable state when executed multiple times as when executed once, within its defined contract. Idempotency cannot be inferred from the command name alone.

| Command | Replay same request | Remarks |
|---|---|---|
| `INSERT` with same primary key | Second attempt usually hits unique conflict | Can be the right create policy; must distinguish duplicate retries |
| `UPDATE SET theme = 'DARK'` | Final `theme` value matches | Triggers, timestamps, versions, or logs can still change |
| `UPDATE SET total = total + 100` | Adds again each time | Not idempotent; needs deduplication |
| Upsert `SET theme = EXCLUDED.theme` | Target values match | Can touch metadata repeatedly without a no-change guard |
| Upsert incrementing `revision` every time | Revision changes on every replay | Not idempotent with respect to full row state |

Suppose a client requests order creation, the server executes `COMMIT`, and the connection drops before the client receives the response. The client **does not know** whether the order was created. It must not issue a new command generating a new ID and assume creating a second order is fine.

The standard solution is a client-supplied **idempotency key** per business intent, backed by a database unique constraint and request-matching data. When the same key arrives again, the server returns the stored result if the payload matches; if the key is reused with different content, it returns a conflict. Recording the result and processing state must sit inside a clear transaction boundary or recovery workflow.

Example constraining an external order request key to be unique:

```sql
CREATE TABLE orders (
    order_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key      text NOT NULL UNIQUE,
    customer_id      bigint NOT NULL,
    amount_vnd       bigint NOT NULL CHECK (amount_vnd >= 0),
    status           text NOT NULL DEFAULT 'CREATED'
);

-- Each request_key creates at most one row.
INSERT INTO orders (request_key, customer_id, amount_vnd)
VALUES ('req-8301', 42, 150000)
ON CONFLICT (request_key) DO NOTHING
RETURNING order_id;
```

If no row returns, the app must read the row where `request_key = 'req-8301'` and compare `customer_id`, `amount_vnd`, and other idempotency-covered fields rather than assuming the request is identical. Real systems also define key scoping by user/tenant, key retention, security, and handling for any downstream async work.

## 8. Transaction boundaries and concurrency control

`INSERT`, `UPDATE`, and upsert are single-statement database writes, yet business workflows often span **multiple atomic steps**. Creating an order and deducting inventory do not become safe merely because the order write uses upsert.

```sql
BEGIN;

UPDATE products
SET available_qty = available_qty - 2
WHERE product_id = 10
  AND available_qty >= 2;

-- The app must verify exactly one row was updated;
-- only then create the order and order lines.

COMMIT;
```

This is an **illustrative skeleton**, not a full order transaction: it omits order/line `INSERT`s, rollback handling, idempotency keys, status checks, and payment. If `UPDATE` affects 0 rows, the application must reject or roll back per contract. When concurrent correctness spans multiple tables in the same database, steps must be coordinated within the same transaction and verified before committing.

Concepts to keep separate:

- **Atomicity:** changes inside a transaction apply together or none apply, within the scope supported by the DB and transaction engine.
- **Isolation:** how concurrent transactions observe one another's changes; governs risks of lost updates, write skew, phantoms, and retries.
- **Durability:** when data is confirmed durably persisted, depending on engine/write configuration and replication.
- **Conflict detection:** unique keys, version conditions, or row locks protect different invariants; no single mechanism resolves every business conflict automatically.

A single upsert **cannot atomically update** an operational database, caches, queues, and external payment services all at once. When publishing post-commit events, consider an outbox/event-driven flow and consumer idempotency; committed operations may also be replayed during recovery.

## 9. Implementing the persistence boundary in Java

Repository method names should reflect clear contracts: `createPreference`, `updatePreferenceIfRevision`, `setPreference`, or `upsertPreference`. A generic name like `save` obscures whether the system will create, overwrite, or ignore conflicts.

JDBC with PostgreSQL example for a version-checked update:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

final class PreferenceRepository {
    private final DataSource dataSource;

    PreferenceRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean updateThemeIfRevision(
        long userId, String nextTheme, long expectedRevision
    ) throws SQLException {
        String sql = """
            UPDATE user_preferences
            SET theme = ?, revision = revision + 1, updated_at = now()
            WHERE user_id = ? AND revision = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, nextTheme);
            statement.setLong(2, userId);
            statement.setLong(3, expectedRevision);
            return statement.executeUpdate() == 1;
        }
    }
}
```

The example uses **Java text blocks** (Java 15+), a `DataSource` managing connections, and `PreparedStatement` for parameter binding. Returning `true` means one row was updated; `false` can mean **not found**, **revision mismatch**, or exclusion by access filters in a real query. The service layer decides whether to re-read or return a conflict. Constraints like `CHECK` are still enforced by PostgreSQL and can raise `SQLException`.

JDBC upsert example with a *set latest configuration* policy where stale-version detection is not required:

```java
int setPreference(
    DataSource dataSource, long userId, String theme, boolean optIn
) throws SQLException {
    String sql = """
        INSERT INTO user_preferences (user_id, theme, marketing_opt_in)
        VALUES (?, ?, ?)
        ON CONFLICT (user_id) DO UPDATE
        SET theme = EXCLUDED.theme,
            marketing_opt_in = EXCLUDED.marketing_opt_in,
            revision = user_preferences.revision + 1,
            updated_at = now()
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, userId);
        statement.setString(2, theme);
        statement.setBoolean(3, optIn);
        return statement.executeUpdate();
    }
}
```

This illustrative method could live in a repository. The update branch also increments `revision`, so any client holding an older revision will be rejected by `updateThemeIfRevision` if an interleaved write occurs. However, this upsert itself **does not verify the version the client read**: a late sync command can still overwrite newer values. In real systems, every write path must follow a consistent versioning policy; use this kind of upsert only when business rules truly permit resetting state in write arrival order.

### Interpreting SQLSTATE in PostgreSQL

| SQLSTATE | Common meaning | Action |
|---|---|---|
| `23505` | `UNIQUE` or `PRIMARY KEY` violation | Treat as duplicate/conflict; reconcile if idempotency key is present |
| `23503` | `FOREIGN KEY` violation | Verify referenced relationship/ID; do not retry blindly |
| `23514` | `CHECK` violation | Report out-of-domain data |
| `23502` | `NOT NULL` violation | Report missing required field |
| `40001` | Serialization failure | May retry **the entire transaction** under a safe policy |
| `40P01` | Deadlock detected | May perform bounded retries when idempotency holds |

Use `SQLException.getSQLState()` and, when supported by the driver, constraint names to classify errors. Do not expose raw SQL or error messages containing sensitive data to clients. Losing connectivity right after a command can leave an **uncertain outcome**; before resending side-effecting operations, the application must be able to detect whether the prior attempt succeeded.

## 10. Comparing with MongoDB and other systems

In MongoDB, the same three ideas have different APIs:

```javascript
// CREATE: duplicate key error if _id already exists.
db.user_preferences.insertOne({
  _id: "user-42",
  theme: "DARK",
  marketingOptIn: true
});

// UPDATE: affects only if a matching document already exists.
db.user_preferences.updateOne(
  { _id: "user-42" },
  { $set: { theme: "LIGHT" } }
);

// UPSERT: creates document if unmatched, updates if present.
db.user_preferences.updateOne(
  { _id: "user-42" },
  {
    $set: { theme: "DARK", marketingOptIn: true },
    $setOnInsert: { createdAt: new Date() }
  },
  { upsert: true }
);
```

In `updateOne`, `matchedCount` reports whether a document matched the filter, `modifiedCount` reports how many documents were actually changed, and `upsertedId` is populated when an upsert inserted a new document. `matchedCount = 1` and `modifiedCount = 0` can mean the record already had the desired values; do not equate it with not found. `$setOnInsert` sets fields only on creation; `$set` applies on both update and insert branches.

MongoDB provides **single-document** atomicity, whereas consistency across multiple documents/collections requires transactions or coordination patterns. If an upsert filter targets a field lacking an appropriate unique index, concurrent upserts can create duplicate business documents. Use unique indexes and conditional filters for concurrency requirements.

Also distinguish **replace** from **partial update**. In MongoDB, `replaceOne` replaces the matched document with a new document (with special rules for `_id`); in SQL, `UPDATE` alters only the columns named in `SET`. Full replacement can accidentally delete older fields omitted from the payload. Do not assume `save`, `replace`, `update`, and `upsert` across ORMs/drivers share identical semantics; always read the exact library documentation.

## 11. Performance, schema evolution, security, and observability

### Optimizing write paths

- **Index the right keys:** `ON CONFLICT (user_id)` needs a matching unique key/index; excessive indexes increase write overhead. Add read indexes based on real workloads rather than indexing every new field automatically.
- **Conditional writes:** `UPDATE ... WHERE revision = ?` and `IS DISTINCT FROM` prevent unwanted writes. Complex predicates or triggers still carry cost, so benchmark realistically.
- **Batching:** many small `INSERT`s can be batched when appropriate, while handling per-row constraint errors and transaction behavior. A multi-row `ON CONFLICT DO UPDATE` in PostgreSQL cannot affect the same target row twice in a single statement; deduplicate keys within the batch first.
- **Telemetry:** track new inserts, updates, zero-match updates, unique conflicts, and p95/p99 latencies. Rising conflict rates can reveal client bugs or a need for different locking/coordination.

### When schemas evolve

Suppose you add a `locale` column with a default. Decide the policy for legacy rows and legacy payloads: on create, `DEFAULT` applies when omitted; on update, columns omitted from `SET` stay unchanged. In upserts, explicitly choose whether the update branch modifies `locale`. Referencing `EXCLUDED.locale` when older clients omit it may write defaults or unintended values depending on the statement and schema. During multi-version rollouts, establish a clear contract before enabling new writers and backfilling legacy data.

**Migrations** must preserve `UNIQUE`/foreign-key constraints, historical data, and update semantics. Adding `revision` to a live table requires initializing values, updating all write paths, and rolling out version-compatible readers/writers. Never enable optimistic locking partway while legacy jobs can still update rows without incrementing `revision`.

### Authorization and auditing

APIs must verify the user is allowed to modify the exact record/tenant. An unchecked upsert can create records in another tenant or overwrite out-of-scope data. Apply proper access conditions, Row-Level Security if applicable, and verify results against the authenticated context. Audit critical changes: who requested them, when, which key, what values changed, and which transaction or trace ID applied. Audits may need to share the transaction or flow via an outbox to avoid losing events on failure.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using upsert for every `save` call | Creates rows on wrong IDs, or overwrites old data | Choose create/update/upsert per business contract |
| `SELECT` to check absence then `INSERT` | Concurrent requests create duplicates or fail | Unique constraints and error handling; upsert only when intended |
| `UPDATE` without `WHERE` or missing tenant | Updates too many rows or wrong scope | Enforce key/tenant filters, authorization, and affected row counts |
| Ignoring `UPDATE` count = 0 | API reports success despite missing record or conflict | Distinguish not found / conflict / no-op per contract |
| Upsert overwriting the entire payload | Loses changes from other clients | Use versions, intentional merges, or restrict updated fields |
| Retrying balance credits, counters, or new IDs | Duplicate transactions or doubled side effects | Idempotency keys and transactions/reconciliation |
| Incrementing version in some write paths but not others | Optimistic locking misses conflicts | Enforce version increments across **all** writers |
| Treating `DO NOTHING` as a successful update | Stale data remains even when new payload differs | Read/compare or return an explicit conflict |
| Assuming single-row upsert syncs external systems | API, cache, queue, and reports diverge | Local transactions, outbox, eventual consistency, and reconciliation |

## 13. Applied exercise

A personal notes application provides APIs to create new notes and edit note content, while syncing across two devices that may work offline. Each note has `note_id`, `owner_id`, `title`, `body`, `revision`, `created_at`, and `updated_at`. Requirements: no duplicates, no lost edits, and safe retries when clients lose connectivity.

1. Design the `PRIMARY KEY`, a create-request idempotency key, and authorization constraints using `owner_id`.
2. Write `INSERT ... RETURNING` SQL to create a note and define responses when `note_id` or the idempotency key already exists.
3. Write an `UPDATE` with `WHERE note_id = ? AND owner_id = ? AND revision = ?`, returning the new revision; explain how to distinguish not found, unauthorized, and conflict.
4. Evaluate using upsert to sync two offline edits sharing the same `note_id`. If devices A and B both edit from `revision = 3`, explain why last-writer-wins upsert can lose data and propose a handling rule.
5. Describe how to handle a server commit where the client lost the response, and how to measure retries/conflicts without logging note content.

**Hint:** creating a new note with clear identity and duplicate policy should use **create with unique constraints and idempotency**. Editing an existing note uses **update with `expectedRevision`**. Upsert fits only if business policy truly allows auto-creation or overwriting; multi-device content sync usually needs revisions, diffing, and sometimes user conflict resolution.

## Takeaways

**Create** protects the intent to add a new entity and must handle identity collisions; **update** modifies only existing rows and should check conditions, affected counts, and revisions; **upsert** combines create/update branches when business rules allow it, but can mask conflicts or overwrite data if used carelessly. In Java applications, combine explicit repository contracts with unique keys, transactions, concurrency control, idempotency, connection-error handling, and authorization checks so data is persisted durably, accurately, and recoverably.
