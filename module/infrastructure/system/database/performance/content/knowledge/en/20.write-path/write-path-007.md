# Upsert, Duplicate Checking, and Unique Key Contention

Applications frequently need to create a record if it does not yet exist, or update an existing record if the business key is already in use. This pattern is called an upsert (update or insert). Examples include syncing products from an external system, recording the latest device state, storing profiles by customer code, or re-ingesting an event that may be delivered multiple times.

An intuitive approach is checking first with `SELECT`, then issuing `INSERT` if absent or `UPDATE` if present. That pattern can fail under concurrent transactions: two sessions both check, find no row, and both issue `INSERT`. Without a unique constraint, duplicate data slips in; with a unique constraint, one session hits a duplicate error or blocks waiting on the other. Checking first does not replace database-enforced uniqueness.

Within `DATABASE_PERFORMANCE`, this lesson focuses on designing safe upserts, the role of unique constraints/indexes, behavior under same-key contention, syntax differences across PostgreSQL, MySQL, SQL Server, and Oracle, and measuring write-path costs. The goal is to guarantee correctness under concurrency while avoiding unnecessary updates and logging.

## 1. What Is an Upsert and When Should It Be Used?

An upsert combines two actions:

- If no row carries the target business key, create a new row.
- If a row already exists, update the attributes allowed to change.

For example, a system receives device status updates keyed by `tenant_id` and `device_id`. Each device has only one current state record per tenant:

```sql
CREATE TABLE device_state (
    tenant_id BIGINT NOT NULL,
    device_id BIGINT NOT NULL,
    state VARCHAR(30) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, device_id)
);
```

The composite primary key ensures each device has at most one state row within a tenant. An upsert creates the initial row or updates the state when a new event arrives.

Common use cases:

- Syncing records from external sources by `external_id`.
- Storing settings by user and configuration type.
- Updating current aggregated values by group key.
- Handling webhooks or messages carrying an idempotency key.
- Maintaining a durable cache or latest-state table.

Upsert fits when the true business rule is "one current row per key." If each incoming message must create a history record, ledger entry, or new event, `INSERT` a dedicated event row rather than overwriting prior data.

## 2. Unique Constraints Are the Final Safeguard

A unique constraint guarantees that no two rows share the same key value under the DBMS's comparison rules. The DBMS typically enforces the constraint using a unique index or equivalent index structure.

Example:

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_tenant_external
UNIQUE (tenant_id, external_id);
```

This constraint enforces uniqueness of `external_id` within each tenant. If the business requires `external_id` to be globally unique across the entire system, the key must be designed differently:

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_external
UNIQUE (external_id);
```

The scope of uniqueness must accurately mirror business rules. Including `tenant_id` in the key allows tenants to reuse the same `external_id`; omitting `tenant_id` creates a single shared namespace.

### Constraints and Indexes Serve Different Roles

- **Unique constraint** expresses the rule that data must be unique.
- **Unique index** is the structure helping the database enforce and look up unique keys efficiently.
- **Non-unique index** speeds up queries but does not prevent duplicate rows.

Never create a plain non-unique index and assume data uniqueness is protected. Use `PRIMARY KEY`, `UNIQUE` constraints, or unique indexes matching your DBMS model.

### Normalizing Business Keys

Values that look equivalent to humans are not always treated as duplicates by the database. Decide on:

- Case sensitivity vs. case insensitivity.
- Whether leading/trailing whitespace is trimmed.
- Unicode or diacritic normalization.
- Handling of hyphens, separators, and formatting.
- Whether keys are scoped by tenant, country, entity type, or data source.

For instance, if an external code is case-insensitive, `AbC-12` and `abc-12` must be normalized or compared using an appropriate collation. You can store a `normalized_key` column and place the unique constraint on it. Normalization must be consistent across inserts, updates, lookups, and legacy data cleanup.

### NULLs in Unique Keys

`NULL` semantics in unique constraints vary across DBMSs and may depend on version. PostgreSQL treats `NULL` values as distinct by default in unique constraints, with an optional `NULLS NOT DISTINCT` clause in supported versions. MySQL typically permits multiple `NULL`s in a unique index. SQL Server and Oracle follow their own rules for `NULL`s and composite keys.

If a business key must always have a value, declare every key column `NOT NULL`. Do not rely on default `NULL` behavior to model uniqueness without verifying your DBMS's exact semantics.

## 3. Why Check-Then-Insert Has a Race Condition

Common pattern:

```sql
SELECT customer_id
FROM customers
WHERE tenant_id = :tenant_id
  AND external_id = :external_id;

-- If no row found, INSERT
INSERT INTO customers (tenant_id, external_id, name)
VALUES (:tenant_id, :external_id, :name);
```

Suppose sessions A and B concurrently process key `(7, 'C-100')`:

1. A runs `SELECT` and sees no row.
2. B runs `SELECT` and also sees no row.
3. A runs `INSERT` for the new row.
4. B runs `INSERT` with the same key.
5. If a unique constraint exists, B may wait for A to commit and then receive a duplicate-key error; if A rolls back, B can succeed.
6. If no unique constraint exists, both rows get saved and data is duplicated.

This is a race condition between the check and the write. Two separate statements do not form an atomic action simply because they sit adjacent in application code.

### Why SELECT FOR UPDATE Does Not Solve Every Case

`SELECT FOR UPDATE` locks existing rows in many DBMSs. If the row does not yet exist, there is no concrete row to lock. Some DBMSs and isolation levels can lock key ranges or index gaps, but behavior depends on engine, indexes, and predicates.

Never assume `SELECT FOR UPDATE` on a non-existent key prevents another transaction from inserting the same key. A unique constraint remains essential; when using locking reads or `SERIALIZABLE`, understand lock scope and retry behavior thoroughly.

### Pre-Checks Are Useful Only for Application UX

An application may `SELECT` first to display a "code already exists" message or check extra business rules. However, the check result can become stale the instant it returns. At write time, the database must still enforce the unique constraint and resolve conflicts.

For critical data, treat the database as the final arbiter of uniqueness. Have the application translate duplicate errors into appropriate business responses rather than relying on a preliminary `SELECT`.

## 4. PostgreSQL: INSERT ... ON CONFLICT

PostgreSQL offers native upsert syntax via `ON CONFLICT`. The database uses a unique constraint or unique index as an arbiter to detect conflicts and execute either `DO NOTHING` or `DO UPDATE`.

### DO UPDATE

Example:

```sql
INSERT INTO device_state (
    tenant_id,
    device_id,
    state,
    observed_at
)
VALUES (
    :tenant_id,
    :device_id,
    :state,
    :observed_at
)
ON CONFLICT (tenant_id, device_id)
DO UPDATE SET
    state = EXCLUDED.state,
    observed_at = EXCLUDED.observed_at;
```

`EXCLUDED` represents the row proposed for insertion that hit a conflict. When a row with the same key already exists, PostgreSQL updates that existing row using values from `EXCLUDED`.

You can name a constraint explicitly:

```sql
INSERT INTO customers (tenant_id, external_id, name)
VALUES (:tenant_id, :external_id, :name)
ON CONFLICT ON CONSTRAINT uq_customers_tenant_external
DO UPDATE SET name = EXCLUDED.name;
```

The `ON CONFLICT` target must match an eligible unique constraint/index. For partial unique indexes, you may need to specify the matching predicate. Certain constraints or indexes carry restrictions; for instance, `DO UPDATE` cannot use a deferrable constraint as its arbiter.

### DO NOTHING

When an existing row needs no update:

```sql
INSERT INTO processed_messages (message_id, processed_at)
VALUES (:message_id, CURRENT_TIMESTAMP)
ON CONFLICT (message_id) DO NOTHING
RETURNING message_id;
```

If the insert succeeds, `RETURNING` yields the created key. On conflict with `DO NOTHING`, no row is returned. The application can treat that as an already-recorded message after confirming which constraint caused the conflict.

Under PostgreSQL `Read Committed`, an `INSERT ... ON CONFLICT DO NOTHING` can skip insertion because a conflicting row was just created by another transaction yet is not yet visible in the statement's own snapshot. If you need to read the existing row, run a subsequent `SELECT` statement to obtain a fresh snapshot. Under `Repeatable Read` or `Serializable`, you may need to retry the whole transaction on serialization failures.

### Avoiding Unnecessary UPDATEs

An upsert can encounter an existing row whose stored data is identical to the incoming payload. Still running `UPDATE` creates a new row version, writes WAL, updates dependent indexes, fires triggers, and adds replication traffic.

PostgreSQL permits a `WHERE` clause in `DO UPDATE`:

```sql
INSERT INTO device_state (
    tenant_id, device_id, state, observed_at
)
VALUES (
    :tenant_id, :device_id, :state, :observed_at
)
ON CONFLICT (tenant_id, device_id)
DO UPDATE SET
    state = EXCLUDED.state,
    observed_at = EXCLUDED.observed_at
WHERE
    (device_state.state, device_state.observed_at)
    IS DISTINCT FROM
    (EXCLUDED.state, EXCLUDED.observed_at)
RETURNING tenant_id, device_id, state, observed_at;
```

If values have not changed, the `UPDATE` branch performs no row update and `RETURNING` emits nothing. Still, conflict checking and required locking carry cost; the `WHERE` filter does not completely eliminate contention on the same key.

## 5. MySQL: INSERT ... ON DUPLICATE KEY UPDATE

MySQL supports upserts via `ON DUPLICATE KEY UPDATE`. When `INSERT` violates a `PRIMARY KEY` or `UNIQUE` index, MySQL executes the `UPDATE` branch.

Example using row alias syntax in MySQL 8.0.19 and later:

```sql
INSERT INTO device_state (
    tenant_id,
    device_id,
    state,
    observed_at
)
VALUES (
    ?, ?, ?, ?
) AS incoming
ON DUPLICATE KEY UPDATE
    state = incoming.state,
    observed_at = incoming.observed_at;
```

The alias `incoming` represents the proposed new row. The older `VALUES(column)` syntax still appears in many examples, but has been deprecated since MySQL 8.0.20; prefer row alias syntax on newer versions.

### Conflicts Can Come From Any Unique Key

Unlike PostgreSQL, this MySQL syntax does not explicitly target a single conflict column list. Any violated `PRIMARY KEY` or `UNIQUE` index can trigger the `UPDATE` branch.

Be careful when a table has multiple unique keys. For example, a new row might match one record on `external_id` while matching another record on `email`. The `UPDATE` branch can modify whichever conflicting row is encountered per the detected unique key, yielding unintended outcomes if key modeling is unclear.

Before using it, inspect every unique index on the table and verify that every possible conflict produces safe update semantics.

### Affected Rows Count

MySQL typically reports different affected-row counts for fresh inserts, updates, and updates that change no values; the `CLIENT_FOUND_ROWS` client flag can also alter reporting. Do not treat affected rows as a portable signal to distinguish every business outcome reliably. If you must know whether an insert or update occurred, use an explicit return mechanism or status column.

The `ON DUPLICATE KEY UPDATE` branch can still acquire locks and write logs even when target values remain unchanged. Use conditional expressions when needed to avoid unnecessary updates, verifying exact syntax and behavior for your MySQL version.

## 6. SQL Server: Safe UPDATE/INSERT and MERGE

SQL Server lacks PostgreSQL-style `ON CONFLICT` syntax. You can implement an upsert by running `UPDATE` first, then `INSERT` if no row was found, inside a transaction with appropriate locking.

Example:

```sql
SET XACT_ABORT ON;
BEGIN TRANSACTION;

UPDATE dbo.DeviceState WITH (UPDLOCK, HOLDLOCK)
SET
    State = @state,
    ObservedAt = @observed_at
WHERE TenantId = @tenant_id
  AND DeviceId = @device_id;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.DeviceState (
        TenantId, DeviceId, State, ObservedAt
    )
    VALUES (
        @tenant_id, @device_id, @state, @observed_at
    );
END;

COMMIT TRANSACTION;
```

`UPDLOCK` requests an update lock during probing/updating; `HOLDLOCK` applies `Serializable` semantics to the table reference in that statement. With a unique index on `(TenantId, DeviceId)`, proper range locking prevents two transactions from both concluding the key does not exist and inserting concurrently.

Validate this pattern for your isolation level, indexes, and SQL Server version. Never omit the unique constraint even when using lock hints: the constraint remains the ultimate safeguard against all other write paths.

If triggers, audit logic, or multiple statements might overwrite `@@ROWCOUNT`, capture the affected row count immediately after `UPDATE` before executing another statement. Handle errors with `TRY/CATCH` and ensure rollback on transaction failure. `SET XACT_ABORT ON` ensures many runtime errors abort the transaction per SQL Server rules; the application must still inspect transaction state and returned errors.

### MERGE

SQL Server provides `MERGE` to combine `INSERT`, `UPDATE`, and `DELETE` based on match criteria:

```sql
MERGE dbo.DeviceState WITH (HOLDLOCK) AS target
USING (
    SELECT
        @tenant_id AS TenantId,
        @device_id AS DeviceId,
        @state AS State,
        @observed_at AS ObservedAt
) AS source
ON target.TenantId = source.TenantId
AND target.DeviceId = source.DeviceId
WHEN MATCHED THEN
    UPDATE SET
        State = source.State,
        ObservedAt = source.ObservedAt
WHEN NOT MATCHED THEN
    INSERT (TenantId, DeviceId, State, ObservedAt)
    VALUES (source.TenantId, source.DeviceId, source.State, source.ObservedAt);
```

`HOLDLOCK` applies `Serializable`-range locking on the target table, addressing certain race conditions when the row does not yet exist. Even so, `MERGE` has a history of version-dependent behavioral quirks and issues involving triggers, concurrency, and statement structure. Check documentation and known issues for your release, test real concurrency, and consider the explicit `UPDATE`/`INSERT` pattern if easier to reason about.

`MERGE` does not automatically make operations safe if the `ON` predicate fails to match a unique key or the source contains duplicate target keys. Unique constraints remain mandatory.

## 7. Oracle: MERGE

Oracle provides `MERGE` to update matched rows and insert unmatched rows. Example:

```sql
MERGE INTO device_state target
USING (
    SELECT
        :tenant_id AS tenant_id,
        :device_id AS device_id,
        :state AS state,
        :observed_at AS observed_at
    FROM dual
) source
ON (
    target.tenant_id = source.tenant_id
    AND target.device_id = source.device_id
)
WHEN MATCHED THEN
    UPDATE SET
        target.state = source.state,
        target.observed_at = source.observed_at
WHEN NOT MATCHED THEN
    INSERT (
        tenant_id, device_id, state, observed_at
    )
    VALUES (
        source.tenant_id, source.device_id,
        source.state, source.observed_at
    );
```

The `ON` clause must uniquely identify the target row. Oracle forbids updating columns referenced in the `ON` clause of `MERGE` under its rules; identifier keys should generally stay immutable.

When two sessions simultaneously `MERGE` a non-existent key, both can evaluate the `NOT MATCHED` branch before either inserts. The unique constraint protects data integrity; one session may receive `ORA-00001`. The application must distinguish legitimate concurrency races from other unique errors, then re-read or retry per policy. Never assume `MERGE` handles every race as an atomic `UPSERT` equivalent to PostgreSQL `ON CONFLICT`.

With multi-row sources, guarantee each target key appears at most once in `source`. If multiple source rows match a single target row, `MERGE` can fail attempting to update the same row repeatedly or behave unexpectedly per version rules.

## 8. Comparing Upsert Mechanisms

| DBMS | Common Syntax | Concurrency Notes |
|---|---|---|
| PostgreSQL | `INSERT ... ON CONFLICT DO NOTHING/DO UPDATE` | Specifies conflict target; resolves conflicts via unique arbiter; `DO UPDATE` supports `WHERE` |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE` | Any matching `PRIMARY`/`UNIQUE` key can trigger update; watch tables with multiple unique keys |
| SQL Server | `UPDATE` then `INSERT` in a transaction with `UPDLOCK`/`HOLDLOCK`; or `MERGE` | Requires unique index and proper range locking; verify version-specific semantics |
| Oracle | `MERGE` | Unique constraint remains final safeguard; concurrent inserts can raise `ORA-00001` and require handling |

Do not port statements verbatim across DBMSs. The same term "upsert" differs in conflict targeting, affected rows, triggers, row returning, `NULL` handling, and multi-unique-key conflict behavior.

## 9. Unique Key Contention

When multiple transactions write the same unique key, the database must serialize deciding which row is created or updated. A unique index is not just a lookup structure; it is also a synchronization point preventing two sessions from creating duplicate keys.

For instance, multiple workers concurrently update the state of one `device_id`. If all write to the same key, operations wait on one another even if the table holds millions of other keys. This is hot key contention.

### What Happens on Uncommitted Duplicate-Key Inserts?

One session may be inserting a key without having committed yet. Another session attempting to insert the same key must wait on the first transaction's outcome:

- If the first transaction commits, the waiting session sees the conflict and follows the upsert branch or receives a duplicate error.
- If the first transaction rolls back, the waiting session proceeds with its insert because the conflicting key no longer exists.
- If the first transaction drags on, sessions targeting the same key queue up behind it.

Wait duration depends on the first transaction, unique index mechanics, and isolation level. Keep transactions touching unique keys short and avoid external service calls while holding write state.

### Same-Key vs. Different-Key Contention

- **Same logical key:** multiple transactions write one business key; they wait on unique conflict resolution or row locks.
- **Different logical keys in the same index region:** concurrent inserts can contend on page latches, buffers, or internal index structures depending on engine.
- **Monotonically increasing keys:** heavy inserts at the B-tree trailing edge can create a last-page hotspot in some workloads.

If waits are row/key locks on identical values, mitigate the hot key or reduce writes to that key. If waits are index latch/page contention, examine index layout, insert rate, partitioning, and engine characteristics. The two problems require different remedies.

## 10. Hot Keys, Idempotency, and Reducing Write Frequency

A hot key emerges when many requests concurrently update:

- A shared aggregate account or balance.
- A continuously updated device status row.
- A global counter.
- A frequently retried idempotency key.
- A shared configuration row across many workers.

Before altering schemas, ask whether every single event truly needs to be written to the same row.

### Coalescing Updates

If business logic only requires the latest state, coalesce multiple updates before writing. For example, a worker buffers the latest reading per `device_id` briefly and performs a single upsert instead of writing every arriving message.

Coalesce only when intermediate states can be discarded. If auditing or per-event history is required, append separate event rows and build a current-state projection.

### Idempotency Keys

For operations that may be resent due to timeouts or retries, create a unique idempotency key scoped to the business boundary:

```sql
CREATE TABLE processed_requests (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    response_code INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

Inside the request-handling transaction:

1. Attempt to insert the idempotency key.
2. If the insert succeeds, apply business changes and store the outcome.
3. Commit both business changes and the idempotency record together.
4. If the key already exists, read the stored response and return it.
5. If the key matches but `request_hash` differs, reject the request because the key was reused for a different payload.

If the business write and idempotency record live in separate transactions, a failure between them can execute the request twice or leave results unrecoverable. Keep them in the same DB transaction whenever possible.

Across multiple services, a single DB transaction cannot atomically span external systems. Use a transactional outbox, saga, or stateful workflow with per-step idempotency.

### Key-Based Sharding or Partitioning

If a hot key is a genuine bottleneck, sharding by tenant, resource type, or shard key can reduce concentration. However, you cannot split one logical key across independent rows if the business requires a single globally consistent value. When aggregating across shards, define consistency, update ordering, and conflict handling explicitly.

## 11. Avoiding Unnecessary Updates in the Conflict Branch

Upserts can trigger an `UPDATE` even when the payload is unchanged. This causes:

- Transaction log/WAL or undo writes.
- New row versions or updated modification timestamps.
- Secondary index updates if indexed columns change.
- Triggers, CDC, auditing, or replication traffic.
- Longer lock holds and hot-row contention.
- Higher vacuum/purge or version-store workload.

Compare old and new values before `UPDATE` when business rules allow. PostgreSQL provides `IS DISTINCT FROM`; SQL Server supports type-appropriate null-safe comparisons; MySQL and Oracle have corresponding operators/syntax. Across multiple columns, handle `NULL` semantics, collations, and data types accurately.

Do not skip `UPDATE` based solely on a hash without analyzing collision risk and hashing logic. For critical data, compare columns directly or pair reliable digests with checks where needed.

When updating a subset of columns, do not overwrite newer state with stale payloads. For instance, a delayed status event must not overwrite a newer state. Add a timestamp or version guard:

```sql
-- PostgreSQL example
INSERT INTO device_state (
    tenant_id, device_id, state, observed_at
)
VALUES (
    :tenant_id, :device_id, :state, :observed_at
)
ON CONFLICT (tenant_id, device_id)
DO UPDATE SET
    state = EXCLUDED.state,
    observed_at = EXCLUDED.observed_at
WHERE EXCLUDED.observed_at > device_state.observed_at;
```

This guard accepts only strictly newer events by timestamp. If timestamps are unreliable or events can share timestamps, use an authoritative sequence/version or another deterministic ordering rule. Never treat application-host clocks as strict ordering if clock skew is possible.

## 12. Handling Duplicate Errors and Retrying Properly

Not every write error should be retried. Classify failures carefully:

| Situation | Appropriate Action |
|---|---|
| Unique conflict represents an already-existing business entity | Execute upsert/`DO NOTHING` branch or read existing row |
| Unexpected duplicate key | Inspect which constraint failed and review key logic |
| Deadlock | Roll back full transaction and retry with bounded attempts |
| Serialization failure | Retry full transaction per isolation semantics |
| Lock timeout | Check blockers and load; retry with backoff if transient |
| Connection lost during commit | Commit outcome may be uncertain; query status via idempotency key |
| Validation/foreign key error | Fix data or rules; do not retry indefinitely |

Common error codes:

- PostgreSQL: `SQLSTATE 23505` for unique violation; `40001` for serialization failure; `40P01` for deadlock detected.
- MySQL: error `1062` for duplicate entry; deadlock and lock wait timeout have engine/driver-specific codes.
- SQL Server: `2601` or `2627` for unique index/constraint violation; deadlock victim is typically error `1205`.
- Oracle: `ORA-00001` for unique constraint violation; deadlocks and serialization errors have distinct codes.

Identify the exact constraint/index that failed. A table might have unique keys on `external_id`, `email`, and `username`; catching every duplicate identically as "already exists" can mask real business errors.

### Retries Must Be Bounded

A retry policy should define:

- Maximum attempt count.
- Exponential backoff with jitter.
- Overall operation timeout.
- Retryable error classification.
- Idempotency key or double-application guard.
- Logging of attempts, constraints, transactions, and correlation IDs.

Retrying immediately on a contended hot key causes worker herds to collide repeatedly and lengthen queues. Jittered backoff desynchronizes retries.

### Timeouts During COMMIT

If the client loses connectivity right while sending `COMMIT`, the application cannot tell whether the transaction committed. Never blindly re-send a non-idempotent write. Use an idempotency key to query stored state or ensure a retry recognizes the request was already processed.

## 13. Designing Unique Indexes for Upsert Performance

A unique index both protects data and serves as the lookup path for conflict detection. Design it around the business key:

- Exact columns and exact uniqueness scope.
- Suitable data types and reasonable key widths.
- Collations and normalization aligned with semantics.
- Avoid mismatched expressions or implicit type casts between writes and queries.
- Avoid redundant duplicate unique indexes without clear purpose.
- Consider partial/filtered unique indexes when uniqueness applies only to a subset.

For example, each tenant has at most one active account per `external_ref`:

```sql
-- PostgreSQL
CREATE UNIQUE INDEX uq_active_account_external
ON accounts (tenant_id, external_ref)
WHERE status = 'ACTIVE';
```

Upserts must target the exact unique index and predicate. Rows with statuses other than `'ACTIVE'` sit outside this uniqueness scope. If business rules require one account across all statuses, a partial index is wrong.

### Column Order and Secondary Queries

For composite unique constraints, uniqueness applies across the full tuple. Column order generally does not change which combinations count as duplicates, yet it controls whether the index supports prefix-only queries.

For instance, `(tenant_id, external_id)` supports lookups by `tenant_id` and by the full pair. If the workload often searches `external_id` globally without `tenant_id`, this index is not ideal for those queries. Do not add extra indexes speculatively; base them on real workload queries.

### Cost of Updating Unique Indexes

Updating a column belonging to a unique key forces the database to validate the new key and potentially relocate the index entry. Changing keys can collide with another row or cause deadlocks if concurrent transactions swap keys in opposite orders.

If an external key is a stable identifier, avoid modifying it routinely. When re-keying is required, define a safe update flow, collision handling, and foreign-key impact management.

## 14. Measuring Upsert Performance and Unique-Key Contention

Upsert benchmarks must simulate key distribution and conflict rate, not just total row count. Two workloads both doing 10,000 writes/sec behave completely differently:

- Every request hits a distinct key: row-level contention stays low.
- Every request hits the same key: transactions serialize on the hotspot.
- Most requests are duplicates/no-ops: CPU and locks go into conflict checking.
- Skewed key distribution: a few hot keys absorb most traffic.

### Metrics to Collect

| Metric | Purpose |
|---|---|
| Inserts/s and updates/s | Distinguish insert path vs. update path |
| Conflict rate | Share of keys that already exist |
| No-op rate | Share of payloads changing no stored values |
| p50/p95/p99 latency | Measure per-operation latency distribution |
| Lock waits and deadlocks | Detect same-key contention |
| Unique violation count | Distinguish handled conflicts from duplicate errors |
| WAL/log bytes | Measure write and recovery cost |
| Index size and write amplification | Evaluate index overhead |
| CPU and I/O | Locate execution bottlenecks |
| Retry count and timeouts | Detect contention or transient failures |

### Benchmark Design

1. Populate data with production-like scale and distribution.
2. Prepare key mixes: unique, low-duplicate, high-duplicate, and hot-key.
3. Sweep increasing concurrency levels.
4. Measure pure inserts, mutating updates, and no-op updates separately.
5. Run concurrent read/write traffic on the same table.
6. Compare latency, throughput, lock waits, logs, and CPU.
7. Verify correctness: exactly one row per key and final values obeying intended ordering rules.

Never measure aggregate throughput alone. One upsert pattern might achieve higher ops/sec while driving p99 sharply higher on hot keys or inflating table-wide write amplification.

## 15. End-to-End Example: Idempotent Webhook Ingestion

A system receives partner webhooks. Partners may resend the same `event_id` if no response arrives. Requirements:

- Each partner event must be processed at most once.
- Duplicate requests must return the previously processed result.
- Same `event_id` with a different payload must be detected.
- Recording the event and updating order state must remain consistent in the DB.

### Data Design

```sql
CREATE TABLE webhook_events (
    partner_id BIGINT NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (partner_id, event_id)
);
```

The composite primary key namespaces `event_id` per partner. `payload_hash` detects reused IDs with altered payloads.

### Processing Flow

1. Begin a transaction.
2. Attempt to `INSERT` the event with status `'RECEIVED'`.
3. If the insert succeeds, validate and update the order, record the outcome, and update the event status to `'COMPLETED'`.
4. Commit both the event and order updates together.
5. On conflict, read the existing event. If `payload_hash` matches, return the saved result or in-progress status per protocol. If the hash differs, return a payload-conflict error.

In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING RETURNING` tells you which request won initial processing rights. If nothing is returned, read the existing record in the next statement. If `'PENDING'` state must span multiple transactions or workers, add a lease/owner/timeout and dead-worker recovery rules.

Never write an idempotency key and call an external service inside the same DB transaction. If the external call succeeds yet the DB transaction rolls back, retries may invoke the external service again. Use a transactional outbox and idempotent consumers when coordinating DB state with external systems.

## 16. Common Mistakes

- **Running SELECT then INSERT without a unique constraint:** creates race conditions and duplicate rows.
- **Using SELECT FOR UPDATE on a non-existent key expecting a lock:** there is no row to lock; range locking depends on DBMS and isolation.
- **Catching and ignoring all duplicate-key errors:** can hide violations on unrelated unique keys.
- **Scoping a unique index incorrectly:** omitting tenant/namespace keys, or making uniqueness overly broad.
- **Skipping key normalization:** formatting variants create logical duplicates.
- **Using MySQL ON DUPLICATE KEY UPDATE on multi-unique-key tables without analysis:** conflicts can trigger from a different key than intended.
- **Assuming MERGE is always race-free:** understand concurrency semantics and keep unique constraints.
- **Updating every column on every conflict:** generates needless logs, row versions, triggers, and index maintenance.
- **Overwriting newer data with stale events:** missing version or ordering guards.
- **Retrying duplicate errors as transient failures:** duplicates can be legitimate business state, not transient errors.
- **Retrying non-idempotent transactions:** risks duplicating side effects or double-counting.
- **Adding workers against a hot key:** grows waiting queues without improving throughput.
- **Benchmarking only fresh inserts:** ignores update, no-op, and unique-conflict costs.

## 17. Upsert Design Checklist

| Question | What to Confirm |
|---|---|
| What are the business key and uniqueness scope? | Proper primary key/unique constraint exists |
| Are key columns `NOT NULL` where required? | `NULL` semantics explicitly defined |
| Are casing, accents, and normalization clear? | Indexes and application follow the same rules |
| Are you doing `SELECT` before `INSERT`? | Database still enforces uniqueness via constraints |
| Which upsert syntax does the DBMS support? | Version-specific semantics verified |
| Does the table have multiple unique keys? | Every conflict path evaluated |
| Does the `UPDATE` branch rewrite unchanged values? | No-op suppression condition added if appropriate |
| Can stale events overwrite newer state? | Reliable version/timestamp guard in place |
| Are there hot keys? | Key distribution and lock waits measured |
| Do retries separate duplicate vs. transient errors? | Error code classification and bounded retries exist |
| Can requests be resent? | Idempotency key and stored result implemented |
| Does the upsert impact other workloads? | p95/p99, logs, CPU, I/O, and write amplification measured |

## 18. Decision-Making Principles

An upsert is a concurrent operation, not just an `if` branch in application code. A preliminary `SELECT` cannot stop another transaction from inserting the same key. Unique constraints/indexes must enforce the data rule, while each DBMS's upsert syntax governs conflict resolution and update handling.

Define business keys, uniqueness scope, `NULL` behavior, and normalization rules before choosing a statement. Use the appropriate upsert mechanism for PostgreSQL, MySQL, SQL Server, or Oracle; keep transactions short; skip no-op `UPDATE`s; handle duplicates, deadlocks, and serialization failures by error class; and attach idempotency keys to retryable requests.

When multiple transactions hit a hot key, the database must serialize them. To improve performance, measure conflict rates, lock waits, p95/p99 latency, logs, and key skew; then eliminate unnecessary writes or adjust batching and distribution where semantics permit. The final design must ensure each key holds valid data while maintaining target throughput and latency across the entire workload.
