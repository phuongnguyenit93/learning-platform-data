# Migrating a Data Version and Verifying Recovery

## Practice Objectives

Renaming a field or changing units can cause an application to misread data even when every write succeeds. Risk climbs when old and new Java versions run concurrently, migration jobs crash mid-way, or backups have never actually been restore-tested.

This integrated lab migrates learning session data from schema v1 to v2. We use MongoDB to demonstrate Java converters and conditional updates, while comparing key differences for Redis, Cassandra, and Neo4j.

Completion requires two independent outcomes:

- Migrated data preserves business semantics and the application continues reading and writing safely.
- An isolated environment restores from backup and reconstructs data up to the published target watermark.

Possessing backup files or seeing a "migration completed" log proves neither outcome.

## 1. Scenario and Data Contract

The application stores learning sessions with start time and duration. The old schema uses offset timestamp strings and integer seconds; the new schema uses Unix epoch milliseconds and millisecond durations.

### 1.1. Schema v1

```json
{
  "_id": "session-1042",
  "tenantId": "tenant-a",
  "schemaVersion": 1,
  "revision": 7,
  "startedAt": "2026-11-29T10:10:00+07:00",
  "durationSeconds": 90
}
```

In MongoDB, the lab requires storing `revision` as a 64-bit integer; JSON syntax does not display full BSON types. `durationSeconds` can be Int32 or Int64, constrained to integers between 0 and 86,400.

`startedAt` strings must carry an explicit offset and sub-second precision no finer than milliseconds. Missing offsets or sub-millisecond fractions must never be silently guessed or rounded.

### 1.2. Schema v2 During Transition

```json
{
  "_id": "session-1042",
  "tenantId": "tenant-a",
  "schemaVersion": 2,
  "revision": 8,
  "startedAtEpochMs": 1795921800000,
  "durationMillis": 90000,
  "startedAt": "2026-11-29T10:10:00+07:00",
  "durationSeconds": 90
}
```

Old fields remain temporarily during the compatibility expansion phase. Both new fields use Int64. The epoch timestamp matches the exact instant of the offset string, not a local clock value mistakenly tagged as UTC.

Conversion rules:

```text
durationMillis = durationSeconds × 1000
startedAtEpochMs = Instant corresponding to startedAt, in Unix milliseconds
```

Normalization preserves the **actual instant in time**, not necessarily the original offset formatting. If the original offset carries independent business meaning, preserve it in a dedicated field instead of discarding it.

### 1.3. Two Version Fields with Distinct Roles

| Field | Role |
|---|---|
| `schemaVersion` | How structure and units of the data are interpreted |
| `revision` | State version used to detect concurrent modifications |

Two records on schema v1 can still hold different revisions. Migrations must never filter solely on `schemaVersion = 1` assuming no concurrent writer modified values after the read.

Identifiers and tenants must remain untouched. Schema upgrades are no reason to regenerate `_id` or merge data across tenants.

## 2. Define Success Criteria and Recovery Watermarks

Before writing converters, agree on criteria:

1. Every valid record in scope is readable by the v2 reader.
2. Pre- and post-migration business values match published equivalence rules.
3. Invalid records are classified explicitly; never inject defaults to mask corrupt data.
4. Active application writes are never overwritten.
5. Re-running the job never duplicates data or multiplies durations again.
6. Backups restore cleanly into an isolated target where the app can read them.
7. Know clearly whether post-backup writes can be recovered, up to which watermark, and within what lag.

### Illustrative Lab Targets

- Dataset of 10,000 learning sessions with stable IDs, including intentionally malformed entries.
- Migration covers valid records; invalid record counts must match explicit reason lists.
- The first backup rehearsal pauses writers to create a clean verifiable watermark `T0`.
- After `T0`, a set of business operations is recorded in an independent durable log for replay.
- Recovery target is watermark `T1` at the end of those operations, not merely state at `T0`.

This keeps the lab manageable. Online production backups require consistency mechanisms and matching log positions supported by your tooling, topology, and procedures. Wall-clock timestamps or ad-hoc copying of open data directories do not create consistent recovery points.

## 3. Map Compatibility Before Moving Data

A practical strategy is **expand, migrate, and contract**.

| Phase | Reader | Writer | Data |
|---|---|---|---|
| Initial | v1 only | v1 only | v1 |
| Bridge release | Reads v1 and v2 | Writes v2, keeps v1 fields synced during rollback window | Mixed v1/v2 |
| Migration running | Reads v1 and v2 | Same as bridge | v1 shrinks |
| Verify and monitor | Prefers v2, still supports v1 per policy | Writes compatible v2 | v2, legacy fields retained |
| Contract | Minimum supported reader handles v2 | Writes official v2 contract only | Legacy v1 fields removable |

Roll out all writers onto the bridge contract before migrating widely. A lingering old instance writing only v1 fields can leave legacy/new pairs out of sync or revert records to old formats.

### 3.1. Pick a Clear Source of Truth During Dual-Format Phase

When `schemaVersion = 1`, readers interpret v1 fields. When `schemaVersion = 2`, readers treat v2 fields as authoritative and may cross-check retained v1 fields for consistency.

Bridge writers update both representations inside **one atomic operation fitting the store**, while bumping `revision`. Never write new fields and old fields via two separate requests.

### 3.2. Rollback Limits

Because v2 uses milliseconds, future data may store `1501 ms`. V1 integer seconds cannot represent that exactly.

During the rollback window requiring v1 compatibility, this lab restricts `durationMillis` to multiples of 1,000. Once higher precision enters the system, downgrading stops being lossless. Never integer-divide away remainders and claim lossless recovery.

Rollback releases must be bridge binaries already verified to read v2. Never assume redeploying an ancient v1-only binary will work cleanly against post-migration data.

## 4. Inventory Data and Run a Dry-Run

Dry-runs read and compute expected conversions without writing changes. Every record classifies into one bucket:

| Category | Meaning |
|---|---|
| `V1_CONVERTIBLE` | All fields present, valid types, lossless conversion |
| `V1_INVALID` | Wrong types, missing offset, out-of-bounds, or precision loss risk |
| `V2_VALID` | Already on new schema and passes validation |
| `V2_INVALID` | Labeled v2 yet content violates contract |
| `UNSUPPORTED_SCHEMA` | Missing or unrecognized `schemaVersion` |

Never assume records missing `schemaVersion` are v1 unless historical contracts guarantee it. Guessing can turn unrelated or corrupt shapes into plausible-looking bad data.

Record counts by tenant, ID range, and failure reason. Reports should allow repairing or quarantining broken records without dumping sensitive payloads into logs.

If inventorying while data mutates, counts are not a fixed snapshot. In the lab, you can pause writers at verification points; in production, use snapshot/reconciliation mechanisms or treat counts as point-in-time observations.

### Edge Cases to Seed

- Durations of 0, exact upper bound, and out-of-bounds.
- Seconds stored as Int32, Int64, strings, or floating-point numbers.
- Timestamps with `Z`, positive/negative offsets, missing offsets, and sub-millisecond fractions.
- Already-v2 records, broken v2 records, and unsupported schema versions.
- Records modified by concurrent writers between migration read and write.

## 5. Pure, Validated Java Converter

Separating conversion logic from database writes simplifies testing and reasoning. The function below touches neither MongoDB, wall-clock time, nor ID generators.

```java
import org.bson.Document;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;

public final class SessionConverter {
    private static final Instant MIN_TIME = Instant.parse("1970-01-01T00:00:00Z");
    private static final Instant MAX_TIME = Instant.parse("2101-01-01T00:00:00Z");

    public record V2(long startedAtEpochMs, long durationMillis) {}

    public static V2 fromV1(Document source) {
        Object rawSeconds = source.get("durationSeconds");
        if (!(rawSeconds instanceof Integer || rawSeconds instanceof Long)) {
            throw new IllegalArgumentException("DURATION_NOT_INTEGER");
        }

        long seconds = ((Number) rawSeconds).longValue();
        if (seconds < 0 || seconds > 86_400) {
            throw new IllegalArgumentException("DURATION_OUT_OF_RANGE");
        }

        Object rawStartedAt = source.get("startedAt");
        if (!(rawStartedAt instanceof String text)) {
            throw new IllegalArgumentException("START_TIME_NOT_STRING");
        }

        Instant instant;
        try {
            instant = OffsetDateTime.parse(text).toInstant();
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("START_TIME_INVALID_OFFSET", ex);
        }

        if (instant.isBefore(MIN_TIME) || !instant.isBefore(MAX_TIME)) {
            throw new IllegalArgumentException("START_TIME_OUT_OF_RANGE");
        }
        if (!instant.equals(instant.truncatedTo(ChronoUnit.MILLIS))) {
            throw new IllegalArgumentException("START_TIME_PRECISION_LOSS");
        }

        return new V2(
            instant.toEpochMilli(),
            Math.multiplyExact(seconds, 1_000L)
        );
    }
}
```

The 1970–2100 window is a rule of this lab dataset, not a general Java or MongoDB limit. If real data spans wider ranges, update contracts and bounds before running.

`Math.multiplyExact` catches overflow rather than wrapping silently to negative values. Never call `Number.longValue()` blindly across arbitrary numeric types assuming fractional parts didn't truncate.

Converter output must be deterministic: identical valid inputs always yield identical outputs. Migration run timestamps or job IDs belong in separate operational metadata, never replacing business values.

## 6. Writing Conversions Guarded by Schema and Revision

Suppose migration reads a v1 document at revision 7. While Java converts values, a user edits the session to revision 8. Writing values derived from revision 7 without checking loses the user's update.

MongoDB writes must check both schema and revision:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class SessionMigrator {
    private final MongoCollection<Document> sessions;

    public SessionMigrator(MongoCollection<Document> sessions) {
        this.sessions = sessions;
    }

    public boolean convertOne(Document source) {
        if (!Integer.valueOf(1).equals(source.get("schemaVersion"))) {
            throw new IllegalArgumentException("Expected schema v1");
        }
        if (!(source.get("revision") instanceof Long revision)
                || revision < 0 || revision == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid revision");
        }
        if (!(source.get("_id") instanceof String id)
                || !(source.get("tenantId") instanceof String tenantId)) {
            throw new IllegalArgumentException("Invalid identity");
        }

        SessionConverter.V2 converted = SessionConverter.fromV1(source);

        UpdateResult result = sessions.updateOne(
            and(
                eq("_id", id),
                eq("tenantId", tenantId),
                eq("schemaVersion", 1),
                eq("revision", revision)
            ),
            combine(
                set("startedAtEpochMs", converted.startedAtEpochMs()),
                set("durationMillis", converted.durationMillis()),
                set("schemaVersion", 2),
                inc("revision", 1L)
            ),
            new UpdateOptions().upsert(false)
        );

        return result.getMatchedCount() == 1;
    }
}
```

Use an acknowledged write concern aligned with migration durability goals. Never fire unacknowledged writes treating dispatched requests as migrated records.

Returning `false` means the filter no longer matched; re-read to classify:

- If already v2, validate and classify as migrated.
- If still v1 with a newer revision, recompute from fresh data and retry within bounds.
- If deleted, handle per application deletion contract.
- If invalid, log failure reason instead of overwriting with stale values.

This example preserves legacy fields during expansion; never call `replaceOne` over the whole document where unrelated fields might accidentally get stripped.

### Idempotency of Re-Running Migration

The migrator converts only records currently at v1. On re-runs, v2 records pass through the v2 validator and are skipped rather than multiplying `durationMillis` by 1,000 again.

Do not merely check the schema label and skip blindly: a v2-labeled document can still carry wrong field types or out-of-range values. While dual representations exist, cross-check them to catch out-of-sync writers.

## 7. Batching, Checkpoints, and Throttling

Never load an entire collection into memory. When `_id` is uniformly typed and immutable, keyset-scan in order:

```text
lastId = run checkpoint or start sentinel

Loop:
    read up to 100 records with _id > lastId ordered by _id ascending
    for each record:
        classify schema and validate data
        if valid v1: attempt conversion guarded by schema + revision
        record applied / conflict / data error outcome
    await write acknowledgments for the batch
    persist checkpoint and batch stats
    throttle rate if latency or cluster load rises
```

Never compare cursors as strings if `_id` mixes BSON types whose sort orders diverge. For `ObjectId`, compare `ObjectId` values directly rather than stringified hex.

### 7.1. Checkpoints Do Not Replace Reconciliation

If the job crashes after writing and before saving the checkpoint, the batch replays. Schema guards and validators make replays safe.

If one record hits a conflict and the checkpoint moves past its `_id`, keep a retry list or run a final sweep for remaining v1 records. Never declare migration complete solely because the cursor reached the collection end.

Once all writers stop producing v1, the v1 set shrinks toward zero. Final reconciliation must distinguish:

- Unmigrated valid v1 records.
- Invalid v1 records with documented disposition.
- Valid v2 records.
- Invalid v2 or out-of-scope schemas.

A checkpoint saying "read up to here" never proves "every prior record succeeded".

### 7.2. Operational Limits

Start with small batches and low concurrency, scaling up from metrics. Track API latency, environment replication lag, write errors, conversion rate, and conflict rates.

Set explicit pause triggers for the lab—for example, when invalid record rates exceed expectations or app latency breaches budget continuously. Thresholds come from system requirements; no single number fits all clusters.

Pausing migration need not halt the bridge application. v1/v2 compatibility keeps the app running while operators investigate.

## 8. Proving Post-Migration Semantic Equivalence

### 8.1. Row Counts Are Only the First Layer

Equal counts before and after can still hide bugs:

- Multiplying by 1,000 twice.
- Shifting timestamps by seven hours due to timezone mishandling.
- Moving records to the wrong tenant.
- Dropping one record while duplicating another.
- Bumping `schemaVersion` to 2 while leaving new fields null or mistyped.

Reconcile by record ID and normalized values.

### 8.2. Semantic Fingerprints

A canonical representation for each session can be:

```text
(tenantId, sessionId, startedAtEpochMs, durationMillis)
```

From v1, the converter derives this tuple. From v2, the validator reads the same tuple. Both must match for records with no intervening business edits.

When hashing:

1. Fix field order, numeric types, character encoding, and unambiguous delimiters.
2. Hash the canonical representation with a suitable digest.
3. Compare per ID or traceable key ranges.
4. On mismatches, inspect actual values to diagnose root causes.

Never hash raw JSON expecting equality when field names, orders, and units intentionally changed. Never rely solely on additive checksums across rows as proof against swapped or duplicate records.

Because `revision` changes during migration, exclude it from semantic equivalence checks verifying preserved time and duration. Verify `revision` increments separately per contract.

### 8.3. Reconciling Under Concurrent Writers

If a record legitimately mutates between baseline and check, newer values differ without a migration bug. Reconcile at a shared watermark, or pair baselines with revisions and audit logs.

In the lab, pausing writers at verification yields clean expected sets. In production, use consistent snapshots/logs or change-aware reconciliation rather than blaming every delta on the converter.

### 8.4. Testing Through Real Application APIs

Beyond raw field checks, exercise application readers:

- Fetch by ID in both v1 and v2 states.
- Sum total durations using identical rounding/unit rules.
- Render timestamps in user timezones without mis-shifting `Instant`s.
- Edit a record mid-migration and verify zero lost updates.

Schema-fallback reading works cleanly for single-ID lookups. Time-range queries are trickier: filtering solely on `startedAtEpochMs` skips remaining v1 rows. Build transitional dual-queries or enable new range endpoints only after backfill finishes.

If new queries require indexes like `(tenantId, startedAtEpochMs, _id)`, plan index builds, benchmark load, and inspect query plans. Correct schema migration alone does not guarantee query latency meets budgets.

## 9. Preparing Recoverable Backups

Backups require recovery metadata, not just filenames:

| Item | Purpose |
|---|---|
| Backup ID and consistency watermark | Pinpoints exact protected state |
| Namespace/tenant scope | Clarifies what data is included or excluded |
| Tool, server, and format versions | Confirms restore compatibility on target |
| Schemas, indexes, constraints, required configs | Restores queryability and uniqueness |
| Artifact checksum and size | Detects truncated or corrupted files |
| Decryption keys and access permissions | Ensures copies remain readable during incidents |
| Matching log/replay position | Reconstructs post-backup changes without gaps |
| Tested procedure and restore duration | Evaluates RTO feasibility |

Matching checksums only prove file bytes match recorded digests. They do not prove internal semantic integrity or restorability on target tools.

For MongoDB, use physical or logical backup methods suited to topology and consistency requirements. When using dump/restore tools, check how consistent watermarks are captured under live writes, metadata coverage, and replay compatibility. A dump taken under concurrent writes does not automatically snapshot across all collections simply because the command exited cleanly.

Never copy open database files ad-hoc to replace supported backup procedures. Never test restores and migrations against production data just to save an environment.

## 10. Recovery Rehearsal from T0 to T1

### 10.1. Distinguish Three Actions

| Action | Meaning | What it does not solve automatically |
|---|---|---|
| Application rollback | Redeploy a compatible older app build | Does not repair corrupted/badly written data |
| Data downgrade | Convert v2 back to v1 while still lossless | Does not recover dropped precision or post-backup writes |
| Restore and replay | Restore backup then apply changes to target watermark | Requires intact backup and complete, ordered/idempotent logs |

Converting `seconds -> millis` is cleanly reversible for records migrated from v1. Once v2 accepts `1501 ms`, reverting to integer seconds loses data. Never rely on simple inverse division to prove full recovery capability.

### 10.2. Pick a Trustworthy Replay Source

This lab uses a durable event/operation log with stable IDs and clear commit/ack semantics—not HTTP access logs merely noting "request received".

The replay source must indicate which operations committed, carry enough detail to reconstruct state, and maintain required per-entity ordering. If an event log is authoritative while MongoDB/Cassandra are projections, state that explicitly. If secondary to a primary DB, ensure no commit-vs-log crash gap exists.

Production options include CDC logs or outboxes, keeping track of resume positions, log retention, and exact payloads. Note that reading a full document at a later time does not reconstruct intermediate historical transitions.

### 10.3. Rehearsal Steps

1. **Create watermark T0.** In the lab, pause writes for a documented window, drain in-flight writes, record baseline and log watermark, and take a consistent backup. Confirm log coverage starts right after this watermark.
2. **Run migration.** Start the bridge app; migrate valid records guarded by schema/revision. Log converted counts and invalid records.
3. **Generate post-T0 writes.** Run identified creates, updates, and deletes (if supported). Replay log captures committed operations up to watermark `T1`.
4. **Lock T1 expectations.** Record expected IDs, semantic fingerprints, and API responses at the target point. Pause lab writers briefly if needed for a clean verification set.
5. **Restore into an isolated target.** Restore `T0` backup into a dedicated test namespace/cluster. Block external side effects and point configs strictly to the isolated target.
6. **Verify T0 state.** Check baseline counts, schemas, indexes/constraints, and readability via compatible app code.
7. **Migrate restored data to v2.** Run the verified converter over restored records with identical error and compatibility rules.
8. **Replay up to T1.** Apply post-`T0` changes via compatible logic, preserving operation/event IDs and deduplication. Never re-send emails or charge payments during data reconstruction.
9. **Reconcile final state.** Compare semantics, IDs, deleted items, and API outputs against `T1` expectations. Explain any discrepancy with evidence.
10. **Record timings and limits.** Sum environment provisioning, restore, conversion, replay, and verification times. That total represents real recovery duration for the tested procedure.

```mermaid
flowchart LR
    A[Consistent Backup T0] --> B[Restore in Isolated Target]
    B --> C[Verify T0 Baseline]
    C --> D[Migrate Schema via Converter]
    D --> E[Replay Post-T0 Changes]
    E --> F[Reconcile Semantics at T1]
    G[Durable Log & Replay Watermark] --> E
```

Never omit deletes during replay. A replay pipeline applying only inserts and updates resurrects deleted records after restore.

### 10.4. When Post-Backup Logs Are Unavailable

With only backup `T0`, recovery reaches `T0` per that backup's scope. Valid writes after `T0` do not magically reappear. Never label a clean restore as "zero data loss" when post-backup writes vanished.

In real incidents, teams may choose forward-fix repairs instead of full restores, or restore into a side target to extract specific records. Choice depends on fault nature, backup/log coverage, and reconciliation capability; never overwrite live data with an old backup before analyzing valid writes that would be lost.

## 11. Comparing Redis, Cassandra, and Neo4j

Business converters can be reused, yet read/write and recovery mechanics differ.

| Store | Safe data migration | What must be verified on recovery |
|---|---|---|
| MongoDB | Update documents guarded by schema and revision; transactions for multi-doc boundaries | Backup consistency, BSON types, indexes/validators, and replay watermarks |
| Redis | Scan in batches safely, conditional replace via Lua or `WATCH`; preserve TTL policies | RDB/AOF, absolute/relative expirations, already-expired keys, replication limits |
| Cassandra | New query-aligned table or compatible columns; coordinate writers and partitioned backfills | Schemas, node snapshots/ranges, timestamp/TTL metadata, logs, replica completeness |
| Neo4j | Migrate properties/relationships in transactional batches with IDs and writer guards | Supported backup/restore tools for version/edition/topology, constraints/indexes, relationship integrity |

### 11.1. Redis: Watch Out for TTLs and Repeated Scans

Scanning namespaces while writers mutate keys is not an atomic snapshot. Procedures must tolerate keys appearing twice or mutating mid-scan; revision/token conditions and final sweeps remain essential.

When updating via `SET`, preserve TTLs per policy rather than turning expiring keys permanent. Post-restore, keys whose absolute deadlines passed may disappear as dead data. Count comparisons must account for keys legitimately expired by verification time.

If Redis serves purely as a rebuildable cache, prioritize rebuilding from the authoritative source instead of treating cache snapshots as primary business recovery.

### 11.2. Cassandra: Changing Access Patterns Usually Means New Tables

Changing column types or partition keys is more than renaming JSON fields. If v2 alters read patterns and partitioning, you may need a new table, bounded backfills, dual-writes, or event streams to fill concurrent changes.

Node snapshots and replay logs must form a coordinated recovery workflow with valid consistency scope. Never assume one node's snapshot backs up the entire application dataset.

When exporting/importing, verify how write timestamps and TTLs are preserved. Importers re-writing rows as fresh mutations can reset expiration clocks or alter last-write-wins precedence. Evaluate rows already past TTL during restore against retention contracts, not raw row counts.

### 11.3. Neo4j: Verify Graph Structure Too

Renaming a node property is straightforward. Refactoring a property into nodes and relationships requires checking counts, IDs, edge directions, and missing/duplicate edges. Matching node counts alone is insufficient.

Use backup/restore tools supported for your exact edition and topology. Business exports often omit schema constraints or operational metadata required to substitute for system backups.

## 12. Criteria to Contract and Close the Rollback Window

Drop legacy v1 fields only with solid evidence:

- All supported readers and writers understand v2.
- Zero legacy writers remain; invalid rows have documented dispositions.
- Re-running migration triggers zero unexpected business changes.
- v2 queries have matching indexes/access patterns meeting latency budgets.
- Restore/replay drills hit target watermarks, or gaps are explicitly accepted.
- The legacy compatibility window has officially closed.

Before dropping legacy fields, verify active writers no longer populate them. Cleanup writes must also guard against concurrent updates and track progress.

If official v2 already treats v1 fields as optional legacy extras, dropping them may keep `schemaVersion = 2`. If the change breaks older supported v2 readers, assign an appropriate new schema/contract version. Never pick version numbers based merely on gut feelings about change size.

## 13. Mandatory Verification Cases

| Scenario | Expected outcome |
|---|---|
| Convert a valid v1 record | Preserves ID/tenant, identical `Instant`, duration scaled accurately |
| Run converter repeatedly | Identical outputs for identical inputs |
| Run migration twice | Second run neither rescales units nor bumps revisions of valid v2 rows |
| Timestamp missing offset | Classified as invalid, never auto-attaches host timezone |
| Sub-millisecond precision | Rejected or handled per declared policy, never silently truncated |
| Writer edits between read and write | CAS avoids overwriting newer state; re-read and re-classify |
| Crash mid-batch | Resume/checkpoint and final sweep miss zero records |
| v2 label with invalid field types | Caught by validator, never skipped |
| Restore missing/corrupted backup | Never reported as successful recovery |
| Replay duplicate event | Zero duplicate business effects |
| Replay includes deletes | Deleted records stay deleted in final state |
| Logs insufficient to reach T1 | Report exact achieved watermark and missing gap |
| v2 produces 1501 ms | Never silently downgrade to integer seconds claiming lossless state |

Reports should separate three columns: expected values, measured values, and evidence. Never mark "PASS" on an unexecuted step simply because the design looks sound.

## 14. Deliverables

A complete submission includes:

1. v1/v2 data contracts and reader/writer compatibility map.
2. Deterministic converter, edge-case dataset, and dry-run report.
3. Concurrency-safe write condition, acknowledgment settings, and checkpoint/reconciliation design.
4. Conversion counts by status, error list with reasons, and semantic comparison outputs.
5. Backup IDs, scope, checksums, tool versions, and matching log watermarks.
6. Isolated restore drill report, replay results to target watermark, and per-step timings.
7. Decision on closing the rollback window, cleanup criteria, and response plan for late-discovered bugs.

A migration is operationally ready when converted data preserves meaning, active writers are never overwritten, and recovery drills demonstrably reconstruct verifiable state. That is how NoSQL models evolve safely in Java applications while knowing exact recovery bounds under failure.