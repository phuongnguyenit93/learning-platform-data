# Progress Tracking, Re-Runnability, and Validating Migrated Data

## 1. Why Does Cassandra Data Migration Need More Than a Copy Command?

In **Spring Data Cassandra**, applications access Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL queries. When product requirements change, Cassandra tables often must be redesigned **around queries**: changing partition keys, adding clustering keys, bucketing by time, or splitting one table into multiple tables serving distinct read patterns.

For example, suppose a system currently uses `event_by_account` storing all events of an account inside a single partition. To avoid overly wide partitions and read history efficiently by day, the team creates a new table `event_by_account_day` with partition key `(account_id, event_day)`. The program must read data from the old table, transform the keys, write into the new table, and switch read queries to the new table.

If the process is interrupted at 63% and restarted from scratch without a plan, the system can run into these problems:

- Not knowing which accounts or token ranges have finished migrating.
- Some writes succeeding while their responses timed out, leading to duplicate writes.
- Events created, updated, or deleted during backfill not being transferred.
- Row totals differing between the two tables without knowing whether it is a bug, TTL expiration, or valid live mutation.
- Switching the read path too early, causing screens to miss data or serve stale versions.

The goal of this lesson in the **Evolution and Migration** chapter is to structure a migration around three pillars: **observable progress**, **safe re-runnability**, and **source-to-target data validation**. Never assume Cassandra supports atomic transactions spanning two tables, multiple partitions, and external systems.

After this lesson, you will be able to design checkpoints, shard work by partition/token range, write data using stable keys, handle concurrent writes, reconcile discrepancies, and establish cutover/rollback criteria.

## 2. Defining What "Done" Means

"Finished scanning all source rows" is only one technical milestone. A migration can read 100% of the old table and still miss new data emitted during the copy or assign wrong keys.

Define four levels of completion:

| Level | Question to Answer | Evidence |
|---|---|---|
| **Backfill completed** | Have all planned source data ranges been processed? | Job manifest, `DONE` checkpoints, rows read/written, and error counts. |
| **Catch-up completed** | Have creates/updates/deletes during backfill reached the new table? | Change-tracking offsets/watermarks, backlog, dual-write/CDC mechanism, and reconciliation. |
| **Validated** | Does the new table return the expected business results after model transformation? | Key, count, value, TTL, missing/extra event checks, sampling, and required full scans. |
| **Cutover accepted** | Does the API reading from the new table meet correctness and SLOs? | Canary/shadow reads, latency, error rates, completeness, and rollback plan. |

These levels are related, yet **they do not substitute for one another**. Copy progress hitting 100% does not mean target data is consistent with ongoing updates.

### 2.1. State Business Invariants Before Writing Code

For example, migrating event history requires a clear definition:

> For every source event still valid at the reconciliation watermark, the target table must contain exactly one row with the same `account_id`, `event_id`, `occurred_at`, and `payload`, placed in the UTC day bucket of `occurred_at`. Deleted or expired events must be handled per published retention policy.

If an event can be edited, the definition also needs a **logical version** or update timestamp to tell which state is newer. If `event_id` might not be unique within an account, specify the full identifying key. You cannot reconcile without agreeing on what "two equivalent records" means.

## 3. Sample Source and Target Models

Suppose the legacy schema stores events by account:

```sql
CREATE TABLE app.event_by_account (
    account_id uuid,
    event_id uuid,
    occurred_at timestamp,
    payload text,
    PRIMARY KEY ((account_id), event_id)
);
```

The new table serves "read an account's events by day, newest first":

```sql
CREATE TABLE app.event_by_account_day (
    account_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((account_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The same `event_id` is mapped to an `event_day` computed from `occurred_at` in **UTC**. Re-writing the same event with the same `account_id`, day, timestamp, and ID causes Cassandra to upsert the exact same target primary key row; this is the basis for building re-runnable operations.

However, if migration code regenerates `event_id` or computes the date using the worker machine's local time zone, re-runs may create different keys. If an existing `event_id` is allowed to change `occurred_at`, moving buckets can leave behind a row in the old bucket. Such cases require explicit deletion/reconciliation rules; upserts alone cannot solve them.

### 3.1. Which Scope Must Be Migrated?

Before deploying, document explicitly:

- **Source data:** keyspace, table, schema version, partitioner, read consistency, and which accounts are in scope.
- **Target:** new primary key, column types, mapping rules, retention/TTL, date calculation, and delete handling.
- **Time scope:** full history, last 90 days, or only unexpired records.
- **Transformed data:** renamed fields, type changes, normalization, defaults, and dropped fields.
- **Concurrent operations:** inserts, updates, deletes, TTL expirations, and any writers outside the primary app.

Do not move to the backfill step until these rules are concrete enough to write verification checks against.

## 4. Phased Migration Architecture

A common strategy is **expand -> backfill -> catch up -> validate -> cut over -> contract**:

```mermaid
flowchart TD
    A[Inspect data and define mapping rules] --> B[Create target table and checkpointing]
    B --> C[Backfill historical data by shard]
    C --> D[Catch up updates, deletes, and live events]
    D --> E[Reconcile source and target data]
    E --> F{Meets data correctness criteria?}
    F -->|No| G[Classify discrepancies, repair, and re-run shard]
    G --> D
    F -->|Yes| H[Canary/shadow read then switch read path]
    H --> I[Monitor and maintain rollback path]
    I --> J[Stop old write path, retain, then clean up old schema as planned]
```

**Expand:** create the new schema without removing the old table. **Backfill:** read old data and write to the new table with checkpoints. **Catch-up:** apply changes occurring during backfill. **Validate:** reconcile contents, not just row counts. **Cutover:** switch read or write paths via reversible configuration flags. **Contract:** stop and clean up the old path once zero dependencies remain proven.

No single catch-up mechanism fits every application. Options include reconciled dual-write, CDC/event logs, or a very brief write pause to capture a consistent watermark. Each option carries costs and failure windows that must be controlled.

## 5. Measuring Progress in Resumable Work Units

Do not merely log "processed 18 million rows." If the job is interrupted, that number does not tell you **which slice** needs re-running.

Divide data into independent **shards**; each shard must have a deterministic source selection predicate and its own status. Two common ways:

1. **Known key/bucket manifest:** assign work by `account_id`, `event_day`, or business key groups when a reliable input list exists.
2. **Token range:** split the source partition key's token space into non-overlapping intervals when backfilling an entire table without a complete key list.

With Cassandra using `Murmur3Partitioner`, tokens are typically 64-bit signed integers. Example query for a source token interval:

```sql
SELECT account_id, event_id, occurred_at, payload
FROM app.event_by_account
WHERE token(account_id) > ?
  AND token(account_id) <= ?;
```

How `token()` and boundary types are used must match your partitioner and Cassandra version. Intervals must cover the entire token ring, including the **wrap-around point**; an interval crossing the token numeric boundary typically must be split into non-wrapping queries. Adjacent intervals must follow the same `(start, end]` convention to prevent gaps or boundary overlaps.

**Never assume equal token ranges contain equal row counts.** A massive partition can represent substantial work despite occupying a single token. If a shard is too large, split it smaller or process by clustering-key slices within the partition.

### 5.1. Defining a Unit of Completion

A shard reaches `DONE` if and only if:

- The shard's source range has been read in full per migration policy.
- Every corresponding target write has received **success acknowledgment** or been processed/reconciled per error policy.
- Shard counters and errors have been recorded.
- The `DONE` checkpoint is durably persisted.

If a shard finishes 90% of target writes and crashes, re-running the whole shard is acceptable **when target writes are safe to repeat**. This avoids building an overly complex per-row checkpointing mechanism upfront.

### 5.2. Recommended States

| State | Meaning | Handling |
|---|---|---|
| `PENDING` | Not yet claimed by any worker | Eligible to be claimed. |
| `RUNNING` | Worker actively executing with a lease/attempt ID | Monitor heartbeat and lease expiration. |
| `DONE` | Shard processed and completion confirmed | No re-backfill needed unless running targeted verification/repair. |
| `FAILED` | Error recorded, needs retry or manual intervention | Classify error and reset to `PENDING` once eligible. |

Also record `attempt_id`, `lease_until`, start/end timestamps, total rows read/written, retry count, and sanitized error messages. With multiple workers, use **conditional shard claiming** and fencing to block an old worker from completing a checkpoint after its lease passed to another worker.

## 6. Storing Checkpoints Outside the Data Stream

An external checkpoint table lets workers restart without depending on RAM or console logs. Illustrative schema:

```sql
CREATE TABLE migration_control.shard_checkpoint (
    run_id text,
    shard_id int,
    start_token bigint,
    end_token bigint,
    state text,
    attempt_id uuid,
    lease_until timestamp,
    read_rows bigint,
    written_rows bigint,
    failed_rows bigint,
    updated_at timestamp,
    last_error text,
    PRIMARY KEY ((run_id, shard_id))
);
```

`run_id` identifies the migration run/version; `shard_id` identifies the slice declared in the manifest. The composite partition key gives each shard its own checkpoint row; enumerating all shards should read the **input manifest** rather than scanning the entire checkpoint table with an unkeyed query.

When multiple workers contend for the same shard, LWT can claim a `PENDING` row:

```sql
UPDATE migration_control.shard_checkpoint
SET state = 'RUNNING',
    attempt_id = ?,
    lease_until = ?,
    updated_at = ?
WHERE run_id = ?
  AND shard_id = ?
IF state = 'PENDING';
```

On completion, condition on the active attempt so a worker that lost its lease cannot mark `DONE`:

```sql
UPDATE migration_control.shard_checkpoint
SET state = 'DONE',
    read_rows = ?,
    written_rows = ?,
    failed_rows = 0,
    updated_at = ?
WHERE run_id = ?
  AND shard_id = ?
IF state = 'RUNNING'
   AND attempt_id = ?;
```

Always check `[applied]` on LWT statements. The snippet illustrates **fencing on the checkpoint row**; recovering from expired leases requires a verifiable claim/reclaim rule ensuring the new attempt supersedes the old one. A `lease_until` value only matters if the system enforces it in a consistent reclaim rule; merely storing a timestamp column does not prevent two workers from running the same shard.

### 6.1. Checkpoints and Target Writes Do Not Share a Transaction

Cassandra does not provide a general atomic transaction spanning one checkpoint update and all writes across multiple target partitions. Therefore, the safe order is:

```text
claim shard
  -> read source data
  -> write and acknowledge each target data item
  -> record metrics/results
  -> mark checkpoint DONE (if attempt is still valid)
```

If the process dies **after target writes but before marking DONE**, the shard remains incomplete and will be re-run. This is **at-least-once execution**. Correctness relies on repeatable target writes or deduplication.

If you mark `DONE` before target writes are acknowledged, a subsequent failure can leave a shard marked finished while missing data. Never do this.

### 6.2. Paging State Is Not a Default Durable Checkpoint

The Java Driver uses **paging state** to continue a multi-page query, but paging state is tied to the statement and driver/server conditions. It should not be treated as a permanent cursor arbitrarily resumable across schema, query, or infrastructure changes.

For a large migration:

- Keep paging state within **a single execution pass** to bound memory and network usage.
- Checkpoint durably by **small replayable shards** or a logical cursor key proven stable.
- If resuming within an enormous partition is necessary, define boundaries by concrete clustering keys and verify ordering rules instead of saving a paging state string expecting it to survive every restart.
- Test mid-page process termination to verify unwritten rows are never skipped.

## 7. Estimating Progress Percentage Without Misleading Anyone

No single automatic percentage is accurate for every Cassandra migration.

Suppose a manifest has 200 shards:

```text
shards_total = 200
shards_done = 120
shards_running = 4
rows_read = 18,400,000
rows_written = 18,399,900
rows_failed = 100
```

You can report `shards_done / shards_total = 60%` labeled **"ranges completed"**, but **do not** conclude that 60% of rows or 60% of runtime is done. Shards vary drastically in size. `rows_written` can also include retries if it counts write requests rather than unique primary keys.

### 7.1. Metrics to Separate

| Metric | Meaning | Note |
|---|---|---|
| `shards_done / shards_total` | Fraction of ranges completed | Know whether shard sizing is balanced. |
| `rows_read` | Total source rows read across attempts | Can rise when shards re-run. |
| `writes_acknowledged` | Target writes acknowledged successfully | Does not equal unique target rows. |
| `unique_keys_validated` | Keys reconciled per definition | Requires validation and deduplication logic. |
| `retry_count` / `failed_shards` | Migration stability | Track root causes, not just totals. |
| `backfill_lag` / `cdc_lag` | Progress catching up with live changes | Cannot be inferred from % of shards done. |
| `rows_per_second` / `bytes_per_second` | Windowed throughput | View alongside CPU, network, and read/write P95/P99. |
| `estimated_remaining_time` | Forecast of remaining duration | Estimate shifts with data skew and cluster load. |

Display **"backfill 100%"**, **"catch-up N events remaining"**, and **"validation pass/fail"** separately. A dashboard with only a single progress bar easily tempts operators into cutting over before data has caught up.

## 8. Principles of Safe Re-Runnability

**Idempotency** means replaying the same logical request yields the same desired outcome as executing it once. In Cassandra, `INSERT` on the same primary key usually acts as an upsert; however, not every write operation is idempotent.

| Target Write Type | Retry Assessment | Example Risk |
|---|---|---|
| Assigning same values to same primary key | Usually safe if data and version order are stable | Concurrent live writer can be overwritten by backfill if backfill carries a newer timestamp. |
| `INSERT` regenerating `event_id` each attempt | Unsafe | Creates extra rows. |
| Counter `SET views = views + 1` | Not idempotent | Replay increments twice. |
| Appending to a `list` | Not idempotent | Introduces duplicates; list grows unboundedly. |
| `USING TTL 3600` | Not strictly idempotent over time | Retry extends data lifetime. |
| `INSERT ... IF NOT EXISTS` | Prevents duplicate key creation, yet must handle conditional responses | First attempt succeeded but response was lost; retry sees `applied = false`. |
| Calling email/payment APIs per copied row | Unsafe | External side effects repeat. |

### 8.1. Preserve Keys and Payloads

If `event_id` was generated at the original source write, the migration must **reuse the source ID**. `event_day` must be computed with a fixed UTC rule; `occurred_at` and `payload` must retain the exact values selected for that source version.

Do not write:

```java
// Unsafe: every retry may generate a brand-new primary key.
UUID targetEventId = UUID.randomUUID();
```

Instead:

```java
// eventId is read from the source record, stable across attempts.
UUID targetEventId = row.getUuid("event_id");
```

If data is concurrently modified, "same key" **is not enough** to avoid overwriting newer versions; a dedicated ordering/versioning policy is required.

### 8.2. Timestamps and Last-Write-Wins

Cassandra resolves multi-mutation conflicts using cell-level timestamps. If backfill reads an old value and writes to the target with a **newer timestamp**, it can overwrite a newer change already synced to the target table.

Options depending on the problem:

1. **Controlled write-pause window:** create a stable source snapshot, finish backfill, and cut over before resuming writes.
2. **Logical version/sequence with matching conditional writes:** accept updates only for permitted versions; clearly design LWT scope and other write paths.
3. **Ordered events from a reliable change stream:** process CDC/event logs by key and use version/offset to reject stale updates after newer ones.
4. **Strictly managed original timestamps:** where appropriate, preserve original write timestamps while ensuring timestamp rules do not scramble ordering; account for deletes/tombstones, clock skew, and partition moves.

Never assume `writetime()` of a single column serves as a universal business version for every row. Cell-level timestamps, TTLs, and tombstones have distinct semantics; columns in the same row can carry different timestamps.

### 8.3. TTL and Expired Data

Data written with a TTL needs an **expiration preservation** policy. For example, if a source row has 5 minutes of TTL left, writing to the target with `USING TTL 3600` extends its lifetime to one hour.

If the application needs an absolute deadline, persist a business `expires_at` timestamp, compute remaining TTL from that deadline at write time, and skip already-expired records. When exact cell-level TTL preservation is required, understand how Cassandra stores TTL/timestamps and how `TTL(column)` reads work; reading TTL is not an atomic snapshot across all cells. Be especially careful with concurrent writes, columns with differing TTLs, and deleted data.

If the new table's retention is **intentionally different**, document it as a business transformation and validate against the **new expected state** rather than comparing raw TTL equality.

## 9. Backfill Example Using Java Driver Alongside Spring Data Cassandra

Spring Data Cassandra normally builds and uses a `CqlSession` beneath repositories and `CassandraTemplate`. For high-volume migrations, you can use `CqlSession` directly to control statements, paging, and write rate. Never create a new session per row; reuse the application-managed session and close it per lifecycle.

The following snippet illustrates **processing one token range** when the source has no concurrent writes or already has version-order protection. It **omits** checkpoints, retries, and throttling; those must wrap the method as shown in Sections 6 and 10.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public final class EventBackfill {

    private final CqlSession source;
    private final CqlSession target;
    private final PreparedStatement writeEvent;

    public EventBackfill(CqlSession source, CqlSession target) {
        this.source = source;
        this.target = target;
        this.writeEvent = target.prepare("""
            INSERT INTO app.event_by_account_day
                (account_id, event_day, occurred_at, event_id, payload)
            VALUES (?, ?, ?, ?, ?)
            """);
    }

    public long copyRange(long startToken, long endToken) {
        SimpleStatement read = SimpleStatement.builder("""
                SELECT account_id, event_id, occurred_at, payload
                FROM app.event_by_account
                WHERE token(account_id) > ?
                  AND token(account_id) <= ?
                """)
            .addPositionalValues(startToken, endToken)
            .setPageSize(500)
            .setIdempotent(true)
            .build();

        long copied = 0L;

        // Synchronous ResultSet fetches next pages as you iterate.
        // Do not collect all records into an in-memory List.
        for (Row row : source.execute(read)) {
            UUID accountId = row.getUuid("account_id");
            UUID eventId = row.getUuid("event_id");
            Instant occurredAt = row.getInstant("occurred_at");
            String payload = row.getString("payload");

            LocalDate eventDay =
                LocalDate.ofInstant(occurredAt, ZoneOffset.UTC);

            target.execute(writeEvent.bind(
                    accountId, eventDay, occurredAt, eventId, payload)
                .setIdempotent(true));

            // Increment only after the driver acknowledges the write.
            copied++;
        }

        return copied;
    }
}
```

**Preconditions of the example:**

- Both `app.event_by_account` and `app.event_by_account_day` exist; `occurred_at` and `event_id` are valid and non-null per business rules.
- Each token-range shard has `startToken < endToken` within a non-wrapping segment; split the token wrap-around boundary into separate segments.
- No TTLs, increments, or uncontrolled concurrent writes occur in this simplified example. If they do, add the corresponding logic before issuing target writes.
- `setIdempotent(true)` **declares** idempotency to the driver; the driver does not prove your data is truly idempotent. If adding TTLs, generating new IDs, or triggering side effects, reconsider.
- `setPageSize(500)` sets the fetch page size only, **not** `LIMIT 500` for the entire shard.
- Single-threaded synchronous execution is easy to follow but may be too slow for large datasets; optimize with async/backpressure/bounded concurrency only after measuring and securing error handling.

The caller loop should follow this pattern:

```text
if claim(shard, attemptId) was applied:
    try:
        count = copyRange(shard.start, shard.end)
        if every target write was acknowledged:
            markDone(shard, attemptId, count)  // conditional LWT
    catch recoverableError:
        recordFailure(shard, attemptId, error)
        retry later with bounded policy
    catch invalidRecord:
        quarantine record + mark shard blocked by policy
```

Never mark a shard `DONE` in a `finally` block; doing so records success even when an exception was thrown mid-way.

## 10. Retries, Backpressure, and Handling Bad Records

A long-running migration program can hit timeouts, `Unavailable`, network glitches, overload, malformed data, or mapping bugs. Classify errors before deciding to retry:

| Error | Recommended Response |
|---|---|
| Transient network error reading shard | Bounded retry per policy and deadline; if uncertain whether the full read succeeded, re-run the shard. |
| Write timeout when write might have succeeded | For idempotent upserts, bounded replay is fine; for non-idempotent writes, reconcile first. |
| `Overloaded`, `Unavailable`, load-induced timeouts | Reduce concurrency, backoff with jitter, monitor cluster; never worsen load with retry storms. |
| Missing required field, invalid timestamp, unmapped value | Route record to an error stream with a stable identifier; never infinitely retry identical bad data. |
| Unplanned source or target schema change | Halt or pause the run; verify schema versions and mapping rules before resuming. |
| Cassandra returns `[applied] = false` on checkpoint LWT | Worker lost expected ownership; never mark success anyway. |

**Never chase "exactly-once" by assuming two Cassandra writes across two partitions form a transaction.** The practical approach is *at-least-once* replay with a stable key, handling duplicate writes, and reconciling results.

### 10.1. Bounded Concurrency

Adding threads does not increase throughput indefinitely. Issuing too many queries can trigger hot partitions, saturate node CPU/IO, spike production latency, and cause the migration itself to time out.

A control mechanism should bound:

- Concurrent active shards.
- In-flight read/write requests.
- Throughput in records or bytes per second.
- Buffer memory for pages and batches.
- Maximum retries and backoff durations.

Tune based on **P95/P99 read/write latency, timeout rates, CPU/IO, pending compactions, and user load**, rather than raw migration speed alone. Never use cross-partition `LOGGED BATCH` as a throughput optimization; multi-partition batches add overhead.

### 10.2. Error Quarantine

One malformed payload should not paralyze the entire migration for hours. Persist **record ID, shard, error type, attempt count, and mapper version** to a controlled error sink. Avoid logging sensitive data or full payloads. After fixing the mapper or data, re-run the shard or record using the same stable key.

If policy requires **zero skipped rows**, the shard must remain `FAILED` or `BLOCKED` until the error is resolved. Never mark `DONE` merely because the bad row was detected and skipped.

## 11. Changes Occurring During Backfill: Dual-Write and CDC

If the application continues writing to the old table during migration, backfill captures only each row's state at the moment it was read. Subsequent mutations may be missing from the new table.

Three main strategies exist:

### 11.1. Temporary Write Pause

Suitable for small datasets or when the business permits a maintenance window. The application stops accepting writes, drains in-flight commands, performs the snapshot/backfill, validates, and cuts over. This simplifies the consistency model at the cost of downtime; **sequentially scanning a live Cassandra table under active writes** is not a global snapshot merely because the migration began at a fixed time.

### 11.2. Reconciled Dual-Write

During transition, the application writes to both the old and new tables. Because Cassandra does not guarantee atomic transactions across two arbitrary tables/partitions, failures can leave:

- Old write succeeds, new write fails.
- New write succeeds, response drops, and the app retries.
- Old backfill arrives after a new write and overwrites fresher data.
- Another code path or batch job writes to only one of the two tables.

Consequently, dual-write requires **stable record IDs, retry/outbox or controlled queues, drift monitoring, and reconciliation**. Never just add two `save()` calls and assume the migration is safe.

### 11.3. CDC or Event Log as Catch-Up Source

When a complete CDC/event log captures `insert`, `update`, and `delete` with clear ordering rules, the migration can backfill history and then apply changes from a defined watermark. Crucially, there must be **no gap** between the change-tracking start point and the data read by backfill.

Examine carefully:

1. Over what scope are source offsets/sequences reliably ordered: globally or per partition/key?
2. Can events be delivered multiple times, arrive late, or arrive out of order?
3. Are deletes/tombstones and TTLs represented well enough so the target does not retain expired records?
4. If an event wrote to the target before its offset committed, is replay safe?
5. If a target row changes partitions due to a partition-key/day change, is the old partition row cleaned up properly?

**Offset commit order:** write and acknowledge target data first, then commit the offset per policy. Crashing between those two steps replays the event, requiring idempotency. Committing the offset before writing the target risks losing an event from the catch-up stream.

## 12. Validating Migrated Data: Multi-Layer Reconciliation

Validation must inspect **contents and business relationships**, not just total row counts. Because the target model uses a different partition key, the two tables often cannot be compared directly with a single CQL query. Usually an offline comparison job or reconciliation service reading by key within controlled scopes is needed.

### 12.1. Layer 1 — Schema and Key Checks

Verify:

- Target primary key is computed accurately: `(account_id, event_day, occurred_at, event_id)`.
- Every valid source record maps to a single unique target **business identifier**.
- Data types, timestamp precision, UTC time zone, decimals, null/empty values, and defaults preserve meaning.
- No required columns were dropped; intentionally omitted columns are documented in mapping rules.
- If TTLs, deletes, and retention apply, define "currently valid record" precisely at the reconciliation watermark.

A minor bug in timestamp rounding or time zones can place events into the wrong day bucket while leaving total row counts identical.

### 12.2. Layer 2 — Grouped Count Checks

Instead of comparing only whole-table totals, count rows by **account + day bucket** from mapped source reads and from the target table:

| Account | UTC Day | Expected Source Count | Observed Target Count | Result |
|---|---|---:|---:|---|
| A | 2026-11-23 | 120 | 120 | Counts match |
| A | 2026-11-24 | 85 | 83 | Missing 2, investigate |
| B | 2026-11-24 | 41 | 42 | Extra 1, possible duplicate or mapping bug |

These figures are illustrative. **Never run `SELECT COUNT(*)` across a large keyspace/table on every check**: Cassandra does not optimize full counts like relational databases; it triggers resource-heavy full scans. Use bounded per-shard/partition read jobs, pipeline statistics, and controlled checks at appropriate times.

Matching counts **do not prove matching content**: one missing record can be "offset" by one extra record.

### 12.3. Layer 3 — Per-Identifier and Value Reconciliation

Normalize each record into a defined logical representation, e.g.:

```text
logical_key = account_id + event_id
canonical_value = account_id | event_id | occurred_at_utc | normalized_payload
```

Then join by `logical_key`:

- **Missing:** source expects the key, target lacks it.
- **Extra:** target holds a key no longer valid per source/policy.
- **Mismatch:** same key, differing field values.
- **Duplicate logical key:** multiple target rows correspond to one logical event, typically from mutated day/timestamp/ID.

For efficiency on large datasets, compute stable hashes over `canonical_value` and aggregate by shard/bucket using a **deterministic sort order**. Aggregate hashes spot divergent regions quickly, but whenever a hash mismatches you must drill down to individual keys. Never rely exclusively on hashes where high assurance is required; though rare, collisions remain theoretically possible.

Example report output:

```text
run_id: migrate-events-v2
scope: account A, 2026-11-24
expected_rows: 85
target_rows: 83
missing_keys: 2
extra_keys: 0
value_mismatches: 1
ttl_policy_violations: 0
status: FAIL
```

### 12.4. Layer 4 — Business Query Output Comparison

Compare the actual API query "50 newest events on day X for account A" directly across both models:

- Identical ordered list of `event_id`s.
- Identical timestamps, payloads, and expired-event exclusion rules.
- Identical pagination and day-bucket transitions.
- No missing records once recent changes have caught up.
- Target query latency and resource footprint meet SLOs.

Query-level reconciliation is essential because the new table might hold complete data yet **fail to match API ordering or filters**.

### 12.5. Choosing Consistency and Verification Watermarks

When the source accepts concurrent writes, two queries run milliseconds apart can observe two different valid states. `LOCAL_QUORUM` or other consistency levels control replica visibility and availability, **not atomic multi-partition snapshots**.

To make reconciliation conclusive, establish one of:

- A **quiescence** window: pause relevant writes and drain in-flight operations.
- A version/sequence watermark capable of reconstructing source/target state at the exact same point.
- Post-catch-up comparison accounting for in-flight events, plus repeated verification runs until convergence meets agreed criteria.

Never declare data loss simply from comparing the source at time T1 with the target at T2 while both continue receiving writes.

## 13. Controlled Discrepancy Repair

When validation uncovers missing, extra, or mismatched records, repair them using **one unified rule** and audit the results:

```mermaid
flowchart TD
    A[Validation reports mismatch] --> B{Discrepancy type}
    B -->|Missing| C[Re-read source, verify version, upsert target]
    B -->|Value mismatch| D[Compare version/offset; apply valid newer state]
    B -->|Extra| E[Check retention, deletes, and in-flight catch-up]
    C --> F[Re-run reconciliation on narrow scope]
    D --> F
    E --> F
    F --> G{Invariants satisfied?}
    G -->|Yes| H[Close discrepancy and log audit]
    G -->|No| I[Keep blocker, investigate root cause]
```

Repair actions need a `discrepancy_id`/stable key so repairs do not repeat uncontrollably. Specifically, **never immediately delete every "extra" row** before verifying it is not a legitimate fresh write that the reconciliation source read had not yet observed.

For counters, TTLs, or cumulative list appends, repairs must respect their semantics; you cannot blindly re-run `UPDATE ... + 1`. If an entire mapper version was buggy, create a new `run_id`, fix the rule, and re-run affected scopes systematically rather than ad-hoc untracked row edits.

## 14. Cutover Criteria and Rollback Planning

Never cut over merely because a dashboard reads 100% backfill. Before cutover, establish measurable **acceptance criteria**:

| Criterion | How to Prove |
|---|---|
| All in-scope shards are `DONE` | Manifest and checkpoints aggregated; zero `PENDING/RUNNING/FAILED` shards outside approved exceptions. |
| Change backlog caught up to cutover mark | Offsets/lag and proof that all required events have been applied to target. |
| Validation passes for required scope | Missing/extra/mismatch report, value and TTL checks, resolved exception list. |
| Target API queries accurate and within SLO | Shadow reads/canary, result parity, P95/P99, timeout/error rates. |
| Reversible routing exists | Feature flag/config reverts to old read path while preserving data and writes during rollback window. |
| Named approval owner | Recorded schema version, mapper, run ID, cutover timestamp, reports, and incident response plan. |

### 14.1. Canary and Shadow Reads

First route a small slice of traffic or shadow reads to the new table and compare against the old table's response. **Shadow reads** must cause no unintended side effects; cap shadow volume so you do not double Cassandra load excessively.

Normalize sort order, formatting, timestamps, and retention before comparing. Do not classify every eventual-consistency delta as a permanent bug, yet do not ignore persistent recurring mismatches either.

### 14.2. Rollback Is Not Just Flipping a Feature Flag

If post-cutover traffic **writes only to the new table**, reverting reads to the old table will lose the newest events. For rollback to work, decide **for the rollback window** whether dual-write or catch-up into the old table continues, and how to prove the old table remains sufficiently fresh.

You can maintain suitable two-way or one-way synchronization during the rollback protection period while guarding against event loops and stale overwrites. Retire the old table only after dependencies vanish and the rollback window closes per retention policy.

## 15. Fault-Tolerance Test Scenarios

Migration tests must inject failures **right at write/checkpoint boundaries**, not only run against clean fixtures.

| ID | Scenario | Must Verify |
|---|---|---|
| M01 | Shard reads and writes cleanly | `DONE`, valid counts, accurate target keys/values. |
| M02 | Crash before writing first row | Shard remains runnable; not marked `DONE`. |
| M03 | Crash after 70% writes before checkpoint | Re-running shard introduces zero logical duplicates and finishes all rows. |
| M04 | Target write succeeds but response times out | Retry/reconciliation does not duplicate data or side effects. |
| M05 | Two workers contend for one shard | Only one attempt wins via LWT; old worker cannot mark `DONE` after losing lease. |
| M06 | Contiguous token ranges and ring wrap | Full partition coverage, zero boundary gaps; handles negative tokens and wrap-around. |
| M07 | Very large multi-page partition | No out-of-memory; mid-page restart skips zero rows. |
| M08 | Stable `event_id` and timestamp across retries | No extra rows from regenerated IDs or dates. |
| M09 | Concurrent update during backfill | Target state is not overwritten by stale source after newer event. |
| M10 | Deletes/TTL during migration | Target does not extend retention or resurrect deleted rows. |
| M11 | Bad payload/mapping error | Error recorded; shard is not falsely marked `DONE`. |
| M12 | Source and target differ by 1 value with equal total count | Validation catches `value_mismatch`. |
| M13 | Cutover followed by rollback | New writes during rollback window remain accessible. |
| M14 | Dynamic load throttling | Migration slows down when production P99/timeouts climb. |

With Cassandra, a single-node container suffices to test mappings, idempotent upserts, and basic checkpoints. Scenarios involving offline replicas, repairs, read/write consistency, and network splits require multi-node clusters with proper fault injection. Test with skewed partition distributions rather than uniformly small shards.

## 16. Common Mistakes

**"Starting over from scratch is safe because Cassandra never creates two rows with the same primary key."** True only when keys **and payloads/versions** stay deterministic, with no fresh TTLs, counters, list appends, or out-of-order concurrent writes.

**"Saving paging state is enough to resume across any deployment."** False. Paging state depends on the statement and execution context; durable checkpoints should track logical scopes that can be safely replayed or verified.

**"100% shards done means migration is finished."** False. Updates occurring during the scan must catch up; validation and cutover are separate phases.

**"Just run `COUNT(*)` on both tables to prove correctness."** False. Whole-table counts are expensive and equal counts can still hide key/value mismatches.

**"Dual-writing with two `save()` calls guarantees both tables always match."** False. Two writes do not form a cross-table transaction and can partially fail.

**"Increasing concurrency finishes faster."** Only up to real limits. Excessive requests trigger timeouts, compaction backlogs, and production API degradation.

**"Single-row errors can be skipped to reach 100%."** Only if business policy permits an approved exception. Never hide missing data under a `DONE` status.

**"Rolling back by switching the read path back to the old table is enough."** False if the old table stopped receiving new writes after cutover.

**"Strong consistency levels give a whole-table snapshot."** False. Consistency controls replica quorums per operation, not a multi-partition snapshot transaction at a single instant.

## 17. Phased Operational Checklist

### Before Backfill

- [ ] Declared `run_id`, schema/mapping versions, source/target datasets, and transformation rules.
- [ ] Defined historical scope, TTLs, deletes, nulls, timestamps/time zones, and expected logical keys.
- [ ] Built non-overlapping shard manifests or token ranges; handled token wrap-around and oversized partitions.
- [ ] Created checkpoints with claim/lease/attempt fencing, retry policies, and metrics.
- [ ] Chosen catch-up strategy for concurrent writes: write pause, dual-write, or CDC/event log.
- [ ] Defined migration halt thresholds when production load degrades.

### During Backfill / Catch-Up

- [ ] Monitored `DONE/RUNNING/FAILED`, per-shard progress, and actual throughput.
- [ ] Enforced marking `DONE` only after target writes are acknowledged.
- [ ] Kept keys/payloads/versions stable across retries.
- [ ] Bounded concurrency, retries, memory, and per-node load.
- [ ] Classified error records; zero silent skips.
- [ ] Tracked CDC/dual-write lag and risks of overwriting newer writes.

### Before and After Cutover

- [ ] Reconciled scoped counts, logical keys, values, TTLs, and business queries.
- [ ] Ran shadow reads/canary and verified P95/P99, timeouts, and consistency.
- [ ] Locked cutover timestamp, owners, runbooks, and rollback capability.
- [ ] Monitored post-cutover drift; maintained legacy sync while rollback remains enabled.
- [ ] Retired or dropped old schema only after protection window expires, retention is met, and approval is granted.

## 18. Practice Exercises

### Exercise A — Calculating Progress Accurately

A manifest has 100 shards; 90 shards are `DONE`, yet the remaining 10 shards hold 70% of the table's rows. Design a dashboard showing **percentage of ranges completed**, `rows_read`, `writes_acknowledged`, catch-up backlog, and ETA. Explain why "90% done" does not mean 10% of runtime remains.

### Exercise B — Crash Between Write and Checkpoint

A shard holds 10,000 events. A worker writes 9,000 events successfully and stops before updating the checkpoint. Another worker then claims the shard. Specify the conditions for replaying all 10,000 events without logical duplicates; design three tests covering keys, timestamps, and TTLs.

### Exercise C — Zero Count Difference

Source has event IDs `{A, B, C}` and target has `{A, B, D}`. Both tables total three rows. Design reconciliation to detect missing `C` and extra `D`, and explain how to handle `D` if it is a newly created event emitted mid-reconciliation.

### Exercise D — Cutover with Concurrent Writes

An application writes bookings to the old table while backfill copies to the new table over 4 hours. Propose how to catch up inserts, updates, and deletes, how to guard against out-of-order events, and the rollback procedure if a mapping bug surfaces 10 minutes after cutover.

### Exercise E — Token Ranges and Paging

Split the token ring into 16 shards with one very wide partition and a worker stopping mid-page. Describe how to prevent overlapping ranges, how to resume safely without relying on permanent paging states, and how to measure progress under skewed shard row counts.

## 19. Key Takeaways

- **Progress** must tie to durable work units and states. Distinguish backfill completion, catch-up, validation, and cutover.
- **Checkpoints** must be written after target writes succeed; crashing before checkpointing triggers replay, requiring idempotent writes or deduplication.
- **Token ranges, partitions/buckets, and paging** must be designed for complete scans, bounded memory, and safe restarts. Paging state is not a default long-term checkpoint.
- **Concurrent writes** are a real hazard: timestamps, versions, deletes, TTLs, and CDC ordering can make the target diverge from the source if you only run backfill.
- **Reconciliation** must verify keys and values, optionally paired with scoped counts/hashes and shadow reads; matching total row counts does not prove data correctness.
- **Cutover** requires acceptance criteria, SLO observability, and a rollback plan backed by up-to-date legacy data.

A Spring Data Cassandra migration is trustworthy only when operations can clearly answer: **which scope has migrated, how failures can be safely re-run, and what evidence proves the target data serves business queries accurately?**
