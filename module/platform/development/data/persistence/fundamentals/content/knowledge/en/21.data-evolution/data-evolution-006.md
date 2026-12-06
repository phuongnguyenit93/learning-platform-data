# Populating Missing Data with Controlled Backfill

A Java system had already stored millions of orders before adding `country_code_normalized` for shipping fee calculation. New orders can populate this field immediately, yet legacy data still contains `NULL`. If the application switches to assuming all records have a normalized country code, fee calculation may break or queries may fail. Running one massive `UPDATE` to fill all data looks simple, yet it can hold locks long, generate heavy WAL, slow down the database, collide with live write requests, and fail midway.

**Backfill** is the process of populating or recomputing existing data to bring legacy records to a new structure or meaning. **Controlled backfill** is not just running a script: it requires a deployment compatibility plan, load throttling, anti-overwrite write guards, resumable progress, outcome measurement, and stop/recovery plans.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners apply knowledge of Java persistence, schemas, queries/indexes, transactions, isolation, concurrency control, and durability to build a safe backfill pipeline while the app continues serving users.

**Overarching principle:** A backfill must be **safe to rerun, safe to run concurrently with active writers, pausable/resumable, and provably compliant with domain rules upon completion**. A job finishing its ID list does not by itself prove all data is accurate.

## 1. When Is Backfill Needed?

Common situations:

| Data Change | Initial State | Backfill Goal | Key Risk |
| --- | --- | --- | --- |
| Add required field | New `country_code_normalized` is `NULL` on old orders | Populate from trusted data source | Value cannot be inferred for some orders |
| Format change | Phone numbers in multiple formats | Normalize per agreed rule | Losing `+` or area codes, writing wrong numbers |
| Data type change | Money stored as string/float | Convert to decimal or minor units | Rounding and currency units |
| Add derived data | Total stored, breakdown missing | Recompute per business rules | Source data changed after read |
| Split/merge tables | Profiles stored in one old table | Move content to new structure | Keeping both structures synced during transition |
| Build read model/search index | Source of truth already holds data | Populate initial projection/index | New events arrive during backfill |
| Add canonical identifier | Legacy records only have legacy ID | Populate mappings and reference keys | Identifier collisions, uniqueness |

Backfill **differs** from daily business updates: it touches vast amounts of historical data, many rows may violate new assumptions, and execution must coexist with online traffic.

Backfill also **differs from schema migration**, though they often go together. Migration adds columns or constraints; backfill **populates the contents** of columns/collections. Creating a column successfully does not mean historical data has been converted.

## 2. The Expand → Backfill → Validate → Contract Pattern

Safe evolution is typically broken into independently deployable phases:

~~~mermaid
flowchart TD
    A[Expand: add compatible new schema] --> B[Deploy new writers: always write new field]
    B --> C[Batched backfill of legacy data]
    C --> D[Validate: coverage, rules, and drift]
    D --> E[Deploy readers switching to new data]
    E --> F[Contract: enforce constraints/remove legacy paths when safe]
~~~

**Expand:** add the new field as nullable/optional so old and new app versions continue operating. Do not add `NOT NULL` immediately while old data is missing.

**New writers:** every order write path must update the new field when creating or editing relevant sources. This is crucial to **stop generating new data debt** while the job runs.

**Backfill:** process missing records in small batches, validating source data and write preconditions at update time.

**Validate:** count missing records, check samples, inspect invalid/suspect data, and confirm all writers follow the new rules.

**Switch readers:** move use cases to require the new column only once missing-data policy is clear; a controlled fallback phase may be needed.

**Contract:** add constraints, remove fallbacks/old columns, or delete transitional code once proven safe. Not everything must happen in one deploy.

### Why Fix Writers First?

If backfill finishes up to ID 1,000,000 while an old app still creates an order with `country_code_normalized = NULL` at ID 1,000,001, switching readers or enforcing `NOT NULL` will fail. In multi-instance architectures, audit all **service versions, batch jobs, imports, and consumers** capable of writing data—not just one API.

## 3. Defining Data Sources and Transformation Rules

Running example throughout the lesson:

~~~text
orders
  id BIGINT
  shipping_country_raw TEXT
  country_code_normalized VARCHAR(2)  -- new column
  row_version BIGINT
~~~

Assume `shipping_country_raw` on most records holds a two-letter country code, possibly with whitespace, lowercase letters, or non-standard data. The target rules are:

- `" vn "` → `"VN"`;
- `"us"` → `"US"`;
- `NULL`, empty string, `"unknown"`, or invalid symbols → **do not guess**; route to triage list;
- two-letter codes are accepted only after checking against the application's supported country list, not merely checking two characters.

Transformation rules must be **versioned** and testable. If mapping definitions change tomorrow, a rerun batch must not arbitrarily rewrite data already verified under prior rules without a dedicated upgrade plan.

### Questions Before Running

1. Is there an **authoritative source of truth** sufficient to compute the new value for every record?
2. Does old data carry historical semantics different from today? For example, old shipping addresses cannot be inferred accurately from today's customer profile.
3. Is the new value a **historical snapshot** or a **derived field that must always stay synced** with the source?
4. Are there cases that cannot be auto-converted, and who approves remediation?
5. Does money, authorization, identity, or legal data require separate reconciliation?

If data is insufficient, define an explicit `UNKNOWN` state or keep `NULL` for triage rather than filling defaults "just to eliminate NULLs" and corrupting business logic. **100% non-null does not mean 100% accurate data**.

## 4. Expand the PostgreSQL Schema Before Running

PostgreSQL example assuming `orders` already has `id`, `shipping_country_raw`, and `row_version`, where all existing writers increment `row_version` when editing related fields:

~~~sql
ALTER TABLE orders
    ADD COLUMN country_code_normalized VARCHAR(2);

-- This constraint only checks shape; valid code lists
-- must be checked against authoritative data/business logic.
ALTER TABLE orders
    ADD CONSTRAINT orders_country_code_shape
    CHECK (
        country_code_normalized IS NULL
        OR country_code_normalized ~ '^[A-Z]{2}$'
    ) NOT VALID;
~~~

`NOT VALID` in PostgreSQL allows adding certain `CHECK`/foreign key constraints without **immediately validating all existing rows**; new writes must still obey the constraint per DB mechanics. After backfill, run `VALIDATE CONSTRAINT` when ready. Do not equate `NOT VALID` with "constraint disabled".

**Do not add `NOT NULL` immediately** while legacy records remain incomplete; nor assume `ALTER TABLE` is lockless. DDL may need metadata locks or scans depending on operation, PostgreSQL version, and live load. On large tables, plan migrations and monitor lock waits; `lock_timeout` can guard sensitive steps.

If an index is needed for querying or filtering missing rows, consider a partial index:

~~~sql
CREATE INDEX CONCURRENTLY IF NOT EXISTS
    orders_missing_country_code_idx
ON orders (id)
WHERE country_code_normalized IS NULL;
~~~

`CREATE INDEX CONCURRENTLY` is designed to reduce write blocking compared to regular index creation, yet still consumes I/O/CPU and has operational limits. In PostgreSQL, **never run `CREATE INDEX CONCURRENTLY` inside a transaction block**. Create it only when query plans and workloads show benefit; scanning the whole PK in batches may not even need this index.

## 5. Update Writers to Stop Generating More Missing Data

After expanding, the new app should write both the source field and normalized field **in the same transaction**. For example, when a user updates shipping country:

~~~java
String source = input.countryCode();
String normalized = normalizeCountry(source);
if (normalized == null) {
    throw new IllegalArgumentException("Invalid country code");
}

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE orders " +
        "SET shipping_country_raw = ?, " +
        "country_code_normalized = ?, " +
        "row_version = row_version + 1 " +
        "WHERE id = ? AND row_version = ?")) {
    ps.setString(1, source);
    ps.setString(2, normalized);
    ps.setLong(3, orderId);
    ps.setLong(4, expectedVersion);
    if (ps.executeUpdate() != 1) {
        throw new OptimisticLockException("Order has changed");
    }
}
~~~

`normalizeCountry` and `OptimisticLockException` above are application-defined methods/types. In a real service, the SQL belongs to a transaction managed by the application layer or transaction manager.

**Important:** if a writer modifies `shipping_country_raw` without updating/clearing `country_code_normalized`, the derived field becomes **wrong while no longer NULL**. A backfill filtering only `country_code_normalized IS NULL` will **not** catch this bug. Ensure every writer keeps the pair consistent, or design constraints/generated columns/triggers when appropriate for semantics and performance.

When multiple Java versions run concurrently, compatibility phases may read both fields, but must not switch to requiring the new field until old apps stop writing stale values.

## 6. Why Can a Full-Table `UPDATE` Cause an Outage?

Naive approach:

~~~sql
UPDATE orders
SET country_code_normalized = upper(trim(shipping_country_raw))
WHERE country_code_normalized IS NULL;
~~~

Problems with one giant statement on a table with tens of millions of rows:

- The transaction can run long and hold locks on updated rows until commit; online writers wait or deadlock.
- Generates heavy WAL/redo, increasing I/O, replication lag, disk pressure, vacuum load, and recovery cost.
- Failing near the end rolls back massive changes; the next run starts from scratch.
- Conversion skips valid-code checks, potentially writing meaningless values.
- If source changes while the job runs, it can write a derived value from stale data.
- Very hard to pause cleanly because one transaction holds huge work.

Not every backfill needs a Java worker: batched set-based SQL suffices if transformation expresses cleanly and the DB handles the load. What matters is **commit unit size, correctness, and throttling**, not the implementation language.

## 7. Batching: Batches, Keysets, and Commit Boundaries

A common pattern scans along a **stable key**:

~~~sql
SELECT id, shipping_country_raw, row_version
FROM orders
WHERE id > :lastId
  AND id <= :maxId
ORDER BY id
LIMIT :batchSize;
~~~

After reading a batch, the worker computes new values, runs conditional updates, and **commits the batch**. Advance `lastId` to the last **scanned** ID, not merely the count of updated rows.

| Technique | Characteristics | Notes |
| --- | --- | --- |
| **Single full-table UPDATE** | Minimal code, very effective on small sets | Massive transaction/lock/WAL on large volume |
| **OFFSET/LIMIT** | Simple to write | Large offsets degrade; inserts/deletes shift positions |
| **Keyset by ID** | Fairly steady key-based cost; easy checkpoints | IDs need stable ordering; must handle late inserts/updates |
| **Range partitioning** | Multiple independent workers by ID/partition range | Prone to skew; must prevent overlap and monitor per range |
| **`FOR UPDATE SKIP LOCKED`** | Concurrent workers claim rows with less blocking | Needs claim/commit protocol and handling of persistently skipped locked rows |

**Batch size** caps the number of rows **scanned/processed** per transaction, not execution duration. If a row is heavy or DB experiences lock waits, a batch of 100 can still run slowly. Measure **duration per transaction**, lock waits, WAL, and impact on live requests.

Never raise batch size "to go faster" while the database is lagging; the goal of online backfill is **steady progress within a load budget**, not saturating DB resources.

### Pinning a High-Water Mark

With continuous inserts, scanning `WHERE id > lastId` may never catch up. Pin a bound:

~~~sql
SELECT COALESCE(MAX(id), 0) AS max_id
FROM orders;
~~~

The job scans `id <= max_id` from start time; **new writers** are responsible for populating the new column on records created afterward. Persist `max_id` alongside the checkpoint. This is a processing boundary, **not** an atomic snapshot of all data if rows still mutate. At job end, run a validation/reconciliation sweep for any remaining missing or drifted rows.

## 8. Write Conditions: Never Overwrite User Edits

Dangerous race:

~~~mermaid
sequenceDiagram
    participant B as Backfill worker
    participant DB as Database
    participant A as API writer
    B->>DB: SELECT id=42 raw='vn', version=7
    DB-->>B: Old data
    A->>DB: UPDATE raw='us', normalized='US', version=8
    A->>DB: COMMIT
    B->>DB: UPDATE normalized='VN' WHERE id=42
    Note over DB: Broken if UPDATE lacks source/version guard
~~~

Workers must never issue a blind `UPDATE ... WHERE id = ?`. Use **compare-and-set (CAS)** verifying the column is still missing and version/source remain unchanged:

~~~sql
UPDATE orders
SET country_code_normalized = :normalized,
    row_version = row_version + 1
WHERE id = :id
  AND country_code_normalized IS NULL
  AND row_version = :versionObserved
  AND shipping_country_raw IS NOT DISTINCT FROM :rawObserved;
~~~

In PostgreSQL, `IS NOT DISTINCT FROM` compares whether both sides match, **including when both are NULL**. When raw data is valid non-null, `=` works; the syntax above clarifies intent for nullable transitions.

If affected rows = `1`, the worker updated a record matching conditions at execution time. If = `0`, **do not treat it as a fatal error automatically**: an online request may have updated the row, another worker backfilled it, or it was deleted. Record a `conflict/skipped` metric; the reconciliation pass re-evaluates later.

Under different isolation levels/engines, the DB may throw serialization/deadlock errors instead of returning 0 rows; retry a **new transaction** per policy rather than repeating statements on stale state.

**Note on ORM `@Version`:** if writers use JPA optimistic locking on `row_version`, native SQL backfills must follow the same version-increment policy. Otherwise, previously loaded entities may overwrite backfilled data. Incrementing `row_version` during backfill can also increase conflicts on online traffic; weigh the trade-off and monitor.

## 9. Idempotency and Rerunning After Crashes

A safely rerunnable backfill satisfies:

> If a batch committed yet the worker crashed before saving progress, rerunning that batch does not turn valid data wrong or duplicate side effects.

For example, `country_code_normalized IS NULL` prevents rows already updated to `"VN"` from being rewritten repeatedly. To recompute rows holding wrong values, define a separate **correction job** with explicit conditions/versions rather than arbitrarily dropping the guard.

For cumulative operations, avoid:

~~~sql
-- Dangerous on crash/retry reruns:
UPDATE accounts SET reward_points = reward_points + 100
WHERE customer_id = :id;
~~~

Instead, use a **deterministic target value** or a marker/idempotency key inside the **same transaction** as the increment:

~~~sql
-- Example: target state derived from an authoritative source.
UPDATE accounts
SET reward_points_v2 = :derivedTotal
WHERE customer_id = :id
  AND reward_points_v2 IS NULL;
~~~

If computation spans multiple mutating tables, pick appropriate snapshots/versions/transactions. **Idempotency of a single UPDATE** does not protect results calculated from an inconsistent snapshot.

### Checkpoints Optimize Resumption, Not Proof of Completion

A progress table:

~~~sql
CREATE TABLE backfill_progress (
    job_name   VARCHAR(120) PRIMARY KEY,
    last_id    BIGINT NOT NULL DEFAULT 0,
    max_id     BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (last_id >= 0),
    CHECK (max_id >= 0),
    CHECK (last_id <= max_id)
);
~~~

Initialize once, pinning `max_id` at start time:

~~~sql
INSERT INTO backfill_progress(job_name, last_id, max_id)
SELECT 'orders-country-v1', 0, COALESCE(MAX(id), 0)
FROM orders
ON CONFLICT (job_name) DO NOTHING;
~~~

If `last_id` is saved **in the same transaction** as batch updates, progress and data commit atomically together, or roll back together. If the checkpoint is saved **after commit in a separate transaction**, crashing between the two commits causes the batch to rerun—hence writes must be idempotent.

In either design, `last_id = max_id` proves **scanning reached the boundary**, not that every row converted successfully, especially rows with invalid sources or CAS conflicts.

## 10. Java/JDBC Example: Keyset Worker Committing Each Batch

The example below implements a backfill step on PostgreSQL. It focuses on transactions and concurrency, **not** a complete job-scheduling framework.

Assumptions:

- `orders(id BIGINT PRIMARY KEY, shipping_country_raw TEXT, country_code_normalized VARCHAR(2), row_version BIGINT NOT NULL)`;
- `backfill_progress` initialized per section 9;
- all relevant API writers increment `row_version` and write/clear the new column properly;
- job processes only valid country codes in the example allowlist; invalid data goes to triage;
- runs under `READ COMMITTED` isolation so update statements check current conditions; adapter reuses the same connection across batch steps.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import javax.sql.DataSource;

public final class CountryBackfillWorker {
    private static final String JOB = "orders-country-v1";
    private static final Set<String> SUPPORTED = Set.of("VN", "US", "SG");
    private final DataSource dataSource;

    private record Progress(long lastId, long maxId) {}
    private record Candidate(
            long id, String raw, String normalized, long rowVersion) {}

    public CountryBackfillWorker(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // Returns scanned row count. Returns 0 once id <= maxId range is exhausted.
    public int processBatch(int limit) throws SQLException {
        if (limit <= 0 || limit > 500) {
            throw new IllegalArgumentException("limit must be between 1 and 500");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);
            try {
                // Lock checkpoint row so two workers cannot advance
                // this exact job's cursor at the same time.
                Progress progress = lockProgress(connection);
                if (progress.lastId() >= progress.maxId()) {
                    connection.commit();
                    return 0;
                }

                List<Candidate> batch = loadBatch(
                        connection, progress.lastId(),
                        progress.maxId(), limit);
                if (batch.isEmpty()) {
                    saveProgress(connection, progress.maxId());
                    connection.commit();
                    return 0;
                }

                long lastSeenId = progress.lastId();
                for (Candidate row : batch) {
                    lastSeenId = row.id();
                    if (row.normalized() != null) {
                        continue; // Already populated in new column.
                    }
                    String value = normalizeCountry(row.raw());
                    if (value == null) {
                        // Record metric/quarantine in a real system.
                        // Do not guess codes for missing/invalid data.
                        continue;
                    }
                    // 0 rows = changed by concurrent writer or
                    // already backfilled; reconciliation will rescan.
                    updateIfUnchanged(connection, row, value);
                }

                // Checkpoint and UPDATEs share the same transaction.
                saveProgress(connection, lastSeenId);
                connection.commit();
                return batch.size();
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

    private Progress lockProgress(Connection c) throws SQLException {
        String sql = "SELECT last_id, max_id FROM backfill_progress " +
                "WHERE job_name = ? FOR UPDATE";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, JOB);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException(
                            "Checkpoint not initialized for " + JOB);
                }
                return new Progress(
                        rs.getLong("last_id"), rs.getLong("max_id"));
            }
        }
    }

    private List<Candidate> loadBatch(
            Connection c, long lastId, long maxId, int limit)
            throws SQLException {
        String sql = "SELECT id, shipping_country_raw, " +
                "country_code_normalized, row_version FROM orders " +
                "WHERE id > ? AND id <= ? ORDER BY id LIMIT ?";
        List<Candidate> results = new ArrayList<>();
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, lastId);
            ps.setLong(2, maxId);
            ps.setInt(3, limit);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    results.add(new Candidate(
                            rs.getLong("id"),
                            rs.getString("shipping_country_raw"),
                            rs.getString("country_code_normalized"),
                            rs.getLong("row_version")));
                }
            }
        }
        return results;
    }

    private int updateIfUnchanged(
            Connection c, Candidate row, String value)
            throws SQLException {
        String sql = "UPDATE orders " +
                "SET country_code_normalized = ?, " +
                "row_version = row_version + 1 " +
                "WHERE id = ? AND row_version = ? " +
                "AND country_code_normalized IS NULL " +
                "AND shipping_country_raw IS NOT DISTINCT FROM ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, value);
            ps.setLong(2, row.id());
            ps.setLong(3, row.rowVersion());
            ps.setString(4, row.raw()); // Only called with valid raw.
            return ps.executeUpdate();
        }
    }

    private void saveProgress(Connection c, long lastId)
            throws SQLException {
        String sql = "UPDATE backfill_progress " +
                "SET last_id = ?, updated_at = CURRENT_TIMESTAMP " +
                "WHERE job_name = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, lastId);
            ps.setString(2, JOB);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to save checkpoint");
            }
        }
    }

    private static String normalizeCountry(String raw) {
        if (raw == null) {
            return null;
        }
        String code = raw.strip().toUpperCase(Locale.ROOT);
        return SUPPORTED.contains(code) ? code : null;
    }
}
~~~

A separate orchestrator (scheduler, worker process, or controlled operational command) calls `processBatch(200)` repeatedly, throttles rate, and stops when it returns 0. The sample **does not self-run in the background**, execute against real data, or replace production change approval.

### What Is Protected in This Code?

1. **One transaction per batch:** mid-batch failure rolls back all updates and the checkpoint of that batch.
2. **Checkpoint `FOR UPDATE` lock:** if two workers run the same `JOB`, only one advances the cursor at a time; the other waits. This is simple for a single job, **not an optimal parallel backfill architecture**.
3. **Keyset by ID:** avoids growing offsets. Batches read even already-populated rows so the cursor advances in stable ID order.
4. **CAS before writing:** if the API mutates a row after the worker reads it, `row_version` or the source column mismatches and the UPDATE affects 0 rows; the worker does not overwrite the user.
5. **Skips ineligible data:** invalid sources remain untouched for triage rather than getting guessed values.
6. **Idempotency:** reruns skip rows already having `country_code_normalized`; missing rows are updated only if source data matches what was read.

### Limitations of the Example

- `SUPPORTED` lists only three countries for illustration, **not a complete ISO list**. Real apps need managed, tested code catalogs.
- The job does not yet write per-row error details to a quarantine table, lacks backoff/rate limiting, does not classify deadlocks/serialization errors, has no kill switch, and lacks sharding support. Later sections explain these operational needs.
- When a row hits a CAS conflict or invalid data, the cursor still moves past it. **A post-job reconciliation pass is mandatory** to inspect skipped rows.
- Incrementing `row_version` for derived updates can trigger optimistic-locking conflicts for JPA requests; evaluate and measure under load.
- The checkpoint lock is held throughout the batch. If batches take long, other workers on the same job block; never hold locks across HTTP calls or external I/O.
- A commit failure due to connection loss leaves an **ambiguous outcome**; re-read the checkpoint and data on a new connection before resuming. Do not infer from an exception that the DB rolled back.

## 11. Batched Set-Based SQL When Transformation Lives in the DB

You do not always need to pull data into Java. If conversion rules are simple and DB-supported, update by ID range or bounded ID sets:

~~~sql
WITH candidates AS (
    SELECT id
    FROM orders
    WHERE country_code_normalized IS NULL
      AND shipping_country_raw IS NOT NULL
      AND upper(btrim(shipping_country_raw)) IN ('VN', 'US', 'SG')
    ORDER BY id
    LIMIT 200
    FOR UPDATE SKIP LOCKED
)
UPDATE orders o
SET country_code_normalized = upper(btrim(o.shipping_country_raw)),
    row_version = o.row_version + 1
FROM candidates c
WHERE o.id = c.id
  AND o.country_code_normalized IS NULL
RETURNING o.id;
~~~

This is a PostgreSQL example running inside **each batch's own short transaction**. `FOR UPDATE SKIP LOCKED` avoids waiting on rows held by other transactions, fitting multiple workers when completion sweeps are designed. However:

- Never assume `SKIP LOCKED` returning zero rows means "all done" while rows may be locked or invalid; reconciliation is required.
- Subsequent transactions may rescan ineligible rows; pay attention to indexes/query plans.
- With a `FOR UPDATE` CTE, the DB locks selected rows for the transaction's duration. Never hold transactions open across sleeps or API calls.
- If another writer fails to increment `row_version` or rules change mid-flight, derived data can still go wrong.
- This statement uses the row's own current source at UPDATE time; for single-row operations PostgreSQL honors locking/write semantics, yet **does not** protect multi-table calculations outside the transaction's isolation guarantees.

Choose set-based SQL when logic fits cleanly; choose Java for complex conversions or domain normalization libraries—either way, enforce the same **correctness and load-throttling requirements**.

## 12. Rate Limiting and Bounding Production Impact

The goal is not "finish as fast as possible", but **complete within the operational window without breaking application SLOs**.

Tuning knobs:

| Parameter | Effect | Risk When Set Too High |
| --- | --- | --- |
| `batchSize` | Rows scanned/written per commit | Long transactions, heavy locks/WAL |
| `maxWorkers` | Concurrent running batches | Hot rows, pool/CPU/I/O contention |
| `sleepBetweenBatches` | Reduces average pressure | Backfill takes longer yet stays steady |
| `statement_timeout` | Aborts overly slow queries | Frequent batch rollbacks if set too low |
| `lock_timeout` | Prevents long lock waits | Frequent batch retries during busy periods |
| `connection pool quota` | Caps job resource usage | Workers wait on pool, raising job's own latency |
| `max WAL/replica lag` | Pause threshold protecting replication | Requires DB/monitoring visibility |

Example starting policy **for experimentation only, not a universal default**:

~~~text
batchSize = 200
maxWorkers = 1
sleepBetweenBatches = 100-300 ms with jitter
pause if app p99 latency exceeds budget
pause if replication lag or disk/WAL exceeds operational threshold
~~~

Measure actual latency and lock waits, then ramp up gradually. With wide rows or complex indexes, even 200 rows may be too many. While running, maintain a **kill switch** to stop picking up new batches without blindly killing an important transaction mid-commit without inspecting outcomes.

## 13. Error Handling, Retries, and Checkpointing After Failures

A batch may encounter:

- **Lock timeout/deadlock:** transaction aborts; retry the **entire batch** in a new transaction with backoff.
- **Serialization failure:** re-read progress and data in a new transaction; do not reuse stale state.
- **Connection loss before sending write:** may retry per contract; still verify whether any statement was delivered.
- **Connection loss during commit:** outcome unknown; **re-read persisted checkpoint and written rows** over a fresh connection before deciding.
- **Data validation failure:** never retry infinitely; log the record for triage or fix rules/source quality.
- **Disk full/WAL spike/lagging replica:** pause the job and address infrastructure capacity instead of increasing retries.

A sound retry loop:

~~~text
for attempt in 1..maxAttempts:
    begin new transaction
    lock/read checkpoint
    load current rows
    transform and conditional update
    save checkpoint in same transaction
    commit

    on transient conflict/deadlock:
        rollback if possible
        backoff + jitter
        retry with NEW transaction and fresh reads

    on unknown commit outcome:
        reconnect and inspect persisted checkpoint/data
        continue from persisted state, never assume rollback

    on invalid source:
        record for triage; move on according to policy
~~~

**Never infinitely retry the whole job** on schema mismatches, DB permissions, invalid data, or exhausted infrastructure. Classify JDBC errors using SQLState/vendor codes tied to the specific database rather than matching `"timeout"` in exception messages.

## 14. Source Data Can Change During Backfill

Three distinct requirement classes:

1. **Derived from the same row**, like `country_code_normalized` from `shipping_country_raw`. CAS on `row_version`/source usually prevents writing from stale snapshots.
2. **Derived across multiple tables**, like order totals from `order_lines`, taxes, and promotions. Requires proper snapshots/transactions or an aggregate version, because rows can mutate between reads.
3. **Fetched from external systems**, like address enrichment from an external API. Responses may be slow, fail, or change mid-run; require request IDs, load caps, source-version caching, retries, and anti-overwrite rules.

Dangerous example:

~~~text
Backfill reads order_lines of order #42 at T1
API updates quantity of order #42 and commits at T2
Backfill writes order.total_v2 from old quantity at T3
~~~

Checking only `order.id` without an aggregate version or suitable transaction still corrupts data. One approach maintains an `order_version` incremented whenever **any total-affecting part** changes, reading a versioned snapshot and using CAS on write. Another computes/writes inside the DB transaction with appropriate locks/constraints. **Do not treat isolation levels as magic spells**: explicitly specify invariants, which sources sync together, and write preconditions.

### Concurrent Deletes, Inserts, and Reparenting

- Row deleted after worker read: `UPDATE` returns 0; handle per policy.
- New rows inserted with IDs **above high-water mark**: new writers must populate the column; validation checks if missed.
- Legacy imports inserting IDs **below the already-passed cursor**: a forward keyset scan will not revisit them; use a reconciliation sweep or policy disallowing such imports.
- Reused identifier keys: require generation/versioning or stable ID policies so data is never attached to the wrong entity.

## 15. Reconciliation Pass: Completion Must Be Proven with Data

After workers report reaching `max_id`, inspect **the entire conversion scope**, not just rows updated by the job:

~~~sql
-- Rows still missing the new value.
SELECT COUNT(*) AS missing_count
FROM orders
WHERE country_code_normalized IS NULL;

-- Cases where source is a valid supported code
-- yet target remains NULL: eligible for retry/reconciliation.
SELECT COUNT(*) AS retryable_missing
FROM orders
WHERE country_code_normalized IS NULL
  AND upper(btrim(shipping_country_raw)) IN ('VN', 'US', 'SG');

-- Rows with a value that mismatches current source.
SELECT id, shipping_country_raw, country_code_normalized
FROM orders
WHERE country_code_normalized IS NOT NULL
  AND upper(btrim(shipping_country_raw)) IN ('VN', 'US', 'SG')
  AND country_code_normalized
      IS DISTINCT FROM upper(btrim(shipping_country_raw))
ORDER BY id
LIMIT 100;
~~~

**Note:** `upper(btrim(NULL))` is `NULL`; SQL should separate "invalid/NULL source" from "missing target because unprocessed". Full-table scans can be expensive, so schedule them, index appropriately, or run partition/sampling checks first—but **never substitute sampling for full final verification** when quality standards require full checks.

Categories needing triage:

| Category | Example | Action |
| --- | --- | --- |
| **Valid and populated** | `raw=' vn '`, `normalized='VN'` | No further edits |
| **Missing yet computable** | `raw='SG'`, `normalized=NULL` | Re-run CAS-guarded reconciliation backfill |
| **Missing and invalid source** | `raw='unknown'` | Find other source/manual review; never guess |
| **Populated yet wrong** | `raw='US'`, `normalized='VN'` | Investigate writer/race; fix via controlled job |
| **New source added past scan mark** | `id > max_id` with missing target | Fix writer, run sweep |
| **Deleted or hidden** | Record no longer needs conversion | Apply retention/deletion policy properly |

You can run **multiple passes**: an initial pass fills straightforward rows, subsequent passes resolve conflicts or late arrivals, and a final pass verifies completeness. A fully checkpointed pass does not certify migration completion.

## 16. Validation and Schema Constraints After Backfill

Once data meets conditions, tighten constraints step by step:

~~~sql
-- Re-validate the shape constraint previously added as NOT VALID.
ALTER TABLE orders
    VALIDATE CONSTRAINT orders_country_code_shape;

-- Apply only when certain zero NULLs remain
-- in the required scope and all writers comply.
ALTER TABLE orders
    ALTER COLUMN country_code_normalized SET NOT NULL;
~~~

**Caution:** `SET NOT NULL` may scan the table/acquire locks depending on PostgreSQL version and existing constraints; schedule separately, benchmark on equivalent staging, and use controlled migrations. Optimizations relying on a validated `CHECK ... IS NOT NULL` can reduce scans in supporting versions/configs, yet never assume every DB version behaves identically.

Adding constraints too early breaks writes on undeployed app instances. Conversely, keeping old and new write modes indefinitely creates technical debt. **Contract phase** begins only when writers, backfills, validation, and rollback plans are all ready.

Beyond `NOT NULL`, if converted data requires uniqueness, add unique constraints/indexes after removing duplicates. Never assign one shared default value to all rows to "clean NULLs" when uniqueness carries business meaning.

## 17. Deploying Java Application Changes Safely

An illustrative release sequence:

| Phase | Database | Java Writer | Java Reader | Backfill |
| --- | --- | --- | --- | --- |
| **A. Baseline** | Old data only | Writes old field | Reads old field | Not started |
| **B. Expand** | Add nullable column | Remains compatible | Still reads old field | Not started |
| **C. Single-DB dual write** | New column exists | Writes both fields in same transaction | Can fall back to old field | Starts after confirming writers deployed |
| **D. Backfill** | Old and new columns | Keeps writing both properly | Tolerates missing new data per policy | Batched + checkpointed + rate-limited |
| **E. Verify / switch reads** | Data complete and reconciled | Maintains new-column writes | Reads new column as preferred source | Reconciliation |
| **F. Contract** | Constraints and drop old schema if suitable | Writes only new model | Reads only new model | Job stopped |

In phase C, "dual writing" both columns **inside one same-DB transaction** is atomic. If transferring data from PostgreSQL to another store, both systems commit independently: design **outbox/CDC, idempotent consumers, ordering, and reconciliation**; two write calls in the same Java method are not atomically coordinated.

If legacy data forms part of an API contract, plan multi-version client compatibility, not just DB schemas.

### Feature Flags and Rollbacks

Maintain separate flags for:

- Whether to write the new field (turn off only after assessing generated-data consequences).
- Whether readers prefer the new field or still fall back.
- Whether backfill workers may accept new batches.

Application rollback from new readers to old readers is usually fast while the old schema exists. However, **rolling back backfilled data is not simply running `UPDATE field = NULL`**, because the new field may already serve new records written with valid values. Prefer **roll-forward** migrations, backups/restores, or corrective jobs when needed instead of mass-clearing valid values.

## 18. Backfilling Across Multiple Databases, Shards, or Search Indexes

When scope extends beyond one DB:

- **Sharding:** track checkpoints and high-water marks per shard/partition; throttle per shard to prevent hotspots; avoid one global cursor assuming total ordering.
- **Multi-tenant:** separate progress by tenant or tenant group; enforce tenant isolation/permissions and never mix tenant data in caches/checkpoints.
- **Document stores:** use bulk updates or checkpointed cursors; verify per-document atomicity and CAS/etag/versioning.
- **Search indexes/read models:** full backfills can take hours while new data keeps changing. Design snapshot + change stream/outbox/CDC ordering, offset/version checkpoints, and alias switches only after validation.
- **External enrichment:** handle quotas/429s, timeouts, rate limits, personal data, and source consent; track `PENDING/FAILED/VERIFIED` states for reconciliation.

For instance, when building a new search index: merely scanning the whole database and switching reads to the index **is not guaranteed accurate**, because updates happening after a row was scanned and before the index went live can be missed. Capture or replay the change stream during backfill and resolve **event/version ordering** before switching traffic.

## 19. Observability: Measuring Progress, Impact, and Quality

Never judge a job complete from a `"processed 1 million rows"` log line. A minimal dashboard:

| Metric | Meaning |
| --- | --- |
| `backfill_scanned_rows_total` | How many rows were scanned |
| `backfill_updated_rows_total` | How many rows were actually updated |
| `backfill_skipped_existing_total` | How many rows already had the target populated |
| `backfill_invalid_source_total` | How many rows could not be validly computed |
| `backfill_conflict_total` | CAS mismatches because data changed |
| `backfill_retry_total` | Retries from deadlocks/serialization/timeouts |
| `backfill_batch_duration` p95/p99 | Whether transactions hold resources too long |
| `backfill_checkpoint_last_id` / `max_id` | Scan progress per job/shard |
| `backfill_missing_count` | Rows still missing after reconciliation |
| `backfill_mismatch_count` | Rows whose derived value mismatches source |
| `db_lock_wait`, `wal_rate`, `replica_lag` | Infrastructure impact of backfill |
| Production API latency/error rate | Whether the job breaks user SLOs |

Progress computed as `last_id / max_id` is a **key-position estimate**, not an accurate percentage of processed rows when IDs have large gaps. Combine scanned counts, remaining missing counts, throughput, and data quality.

Never attach raw order IDs, emails, tenant IDs, or personal names as high-cardinality metric labels. Error logs should include job name, checkpoint, error type, batch ID, and correlation ID without logging unnecessary sensitive data.

## 20. Testing Before Running on Real Data

| Case | Expectation |
| --- | --- |
| New column NULL, valid source | Populates normalized value and increments revision per rule |
| New column already populated | Does not overwrite when backfilling only missing data |
| Blank/invalid source | Skips/triages; does not fabricate dummy codes |
| Job reruns same batch | No duplicate side effects and no data corruption |
| Crash before batch commit | Data and progress roll back together |
| Crash after batch commit | Checkpoint persisted; restart does not corrupt via rewrite |
| Source modified after SELECT before UPDATE | CAS returns 0 or conflict; does not write stale value |
| Two workers on same job | Checkpoint lock/lease prevents overlapping progress per design |
| Row deleted mid-run | Skipped; does not recreate deleted data |
| New insert past high-water mark | New writer populates properly; validation checks |
| Import inserts ID below checkpoint | Reconciliation detects skipped row |
| Row source updated without target update | Mismatch query catches broken writer |
| Batch spikes WAL/replica lag | Rate limiter or kill switch pauses |
| Connection lost at commit | Job inspects checkpoint/data rather than assuming rollback |
| Mapping version changes between runs | Does not silently overwrite outside migration policy |

### Two-Independent-Transaction Concurrency Test

1. Initial DB state has `order.id=42, raw='vn', normalized=NULL, version=7`.
2. Transaction A (backfill) reads the row and **pauses before UPDATE** via a test latch/barrier.
3. Transaction B (API) updates `raw='us', normalized='US', version=8` and commits.
4. Resume A to execute CAS with `expectedVersion=7`; result must be `0` or an appropriate concurrency error.
5. Verify DB finally holds `raw='us', normalized='US'`; backfill did not turn it into `'VN'`.

Never rely solely on `Thread.sleep()` hoping a race triggers. Integration tests should use production-like DB engines and isolation; mock repositories cannot verify locking, affected row counts, or real commit ordering.

### Mapping Quality Tests

Test `"vn"`, `" VN "`, `"us"`, `NULL`, `""`, `"??"`, and unsupported codes. For money, datetimes, or identifiers, add tests for rounding, time zones/DST, Unicode, overflow, and zero precision loss. A single mapping bug can propagate across millions of records, so use representative fixtures and obtain sign-off before wide execution.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding `NOT NULL` before old data is populated | Deployment/new writes fail | Expand nullable, backfill/validate, then contract |
| Running an unbounded full-table `UPDATE` | Long locks, heavy WAL, expensive rollbacks | Batches/short transactions, rate limits, and monitoring |
| Using growing `OFFSET` on continuously changing sets | Skipped/duplicated rows and slow queries | Keysets/partitions/checkpoints |
| Changing only backfill, forgetting API writers | `NULL`s keep appearing | Deploy new writers and audit all write paths |
| Writing from stale snapshot via `UPDATE WHERE id` | Overwrites concurrent edits | CAS on version/source and missing-column guard |
| Advancing checkpoint past invalid rows and claiming done | Unhandled records dropped silently | Triage and reconciliation pass |
| Seeing `row count=0` and retrying infinitely with same data | Row changed, creating contention | Re-read, classify conflict, bounded retry |
| Using dummy `"UNKNOWN"` default without semantics | Data looks complete yet is wrong | Clarify nullable/unknown policy and get approval |
| Not pinning scan bound while inserts continue | Job lacks clear stopping point | High-water mark + new writers + sweep |
| Treating checkpoint as data proof | Mismatches/invalid rows go unnoticed | Full post-job validation |
| Running parallel workers without claim/shard rules | Duplicate updates, lock contention | Checkpoint locks, leases, or partition ownership |
| Running concurrent index inside a transaction | PostgreSQL DDL error | Execute in a separate non-transactional migration |
| Using JPA `@Version` while native backfill skips incrementing it | Old entities may overwrite target | Honor optimistic-lock contract |
| Disabling writers or rolling back data by dropping new column | Loss of valid data | Application rollback plan and roll-forward corrections |
| Watching throughput only, ignoring API latency | Backfill degrades user experience | Resource budgets and kill switches |

## 22. Practice Exercise: Backfilling Order Country Codes

Suppose a table has 5 million orders, and you need to populate `country_code_normalized` while the API writes 300 orders/sec. Initial data:

| id | shipping_country_raw | country_code_normalized | row_version |
| ---: | --- | --- | ---: |
| 10 | `vn` | `NULL` | 2 |
| 11 | ` US ` | `NULL` | 8 |
| 12 | `unknown` | `NULL` | 3 |
| 13 | `SG` | `SG` | 5 |
| 14 | `vn` | `NULL` | 7 |

A worker reads id 14 at `row_version=7`. Immediately afterward, the API updates `shipping_country_raw` to `"US"`, sets `country_code_normalized='US'`, and increments version to 8.

**Questions:**

1. In what order do you deploy schema and writers so the new column stops receiving NULLs?
2. If backfill uses `UPDATE ... WHERE id=14`, how can the final data go wrong?
3. Write a `WHERE` clause so backfill does not overwrite the new update from the API.
4. Why does the checkpoint passing id 12 not mean backfill is finished?
5. Should id 12 be assigned `"VN"` because the system operates in Vietnam?
6. If backfill crashes right after batch commit yet before writing progress to an external file, what enables safe restart?
7. If replication lag spikes and API p99 exceeds threshold, should you increase batch size to finish quickly or pause?
8. Once the job reaches max ID, what do you measure before adding `NOT NULL`?

**Suggested Answers:** Expand nullable, deploy all writers populating both fields accurately in the same transaction, then backfill. `WHERE id=14` can overwrite `US` with `VN`; guard with `country_code_normalized IS NULL AND row_version=7` and compare observed source. Id 12 cannot be auto-derived and must go to triage. Checkpoints track scan position; use atomic/durable checkpoints and idempotent updates for retries. Under overload, **throttle down or pause** and investigate. Finally check missing, invalid, mismatch, writer consistency, and constraints before switching readers/enforcing the column.

## 23. Checklist Before Signing Off a Backfill

1. **Scope:** listed tables/collections, row counts, missing percentage, and bad data patterns.
2. **Source of truth:** know where each new value derives from and which conversion rules are approved.
3. **Deploy compatibility:** schema expanded, all writers write accurately, readers do not require the new field prematurely.
4. **Backfill contract:** idempotent writes, CAS/source and version guards, properly scoped transactions.
5. **Checkpointing:** high-water mark, durable progress storage, and recovery plan for ambiguous commit failures.
6. **Throttling:** batch size, parallelism, lock/statement timeouts, rate limiting, stop/pause/resume.
7. **Observability:** scanned/updated/skipped/conflict/invalid metrics alongside API p95/p99, WAL, disk, and replica lag.
8. **Exceptions:** triage/quarantine list, resolution owner, and policy for unknown values.
9. **Validation:** missing/mismatch/constraint checks, not just checkpoint or scanned row counts.
10. **Recovery:** feature flags for readers/jobs, backups/application rollback, roll-forward correction procedure.
11. **Testing:** tested writer-backfill races, restarts, ambiguous commit outcomes, and multi-worker runs.
12. **Contract phase:** add `NOT NULL`/unique constraints or drop old columns only after data and writers conform.

**Conclusion:** Controlled backfill is an **online data evolution process**, not just an `UPDATE` script. To stay safe, update writers first to stop generating missing data, scan in checkpointed batches, guard writes against overwriting concurrent updates, throttle load, and observe quality. Declare completion only when **reconciliation and validation** prove data matches its intended semantics; only then tighten constraints and remove legacy compatibility paths.
