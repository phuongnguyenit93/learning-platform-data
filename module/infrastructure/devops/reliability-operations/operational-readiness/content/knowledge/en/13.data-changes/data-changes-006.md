# Designing Rerun, Resume, and Reconciliation for Transformation Jobs

Data transformation jobs often span many batches, read from multiple sources, and write to a target system that may be actively serving production. A run can be interrupted by a process crash, lost connection, quota exhaustion, data errors, a new deployment, or a database incident. When restarting, operations teams need to know which portions finished, which were never written, which might have been written without receiving acknowledgment, and how to prove the target data matches the source.

Three distinct capabilities must be designed separately: **rerun**, **resume**, and **reconciliation**. Rerun re-executes a defined job scope; resume continues from saved progress state; reconciliation compares results across source, target, and business rules to uncover divergence. They complement rather than replace each other. A successful resume can still miss data; reconciliation detects drift without fixing its root cause; and rerun is unsafe if write operations are not idempotent.

Within DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, rerun, resume, and reconciliation are part of operational readiness for migrations, backfills, imports, reprocessing, and operational data jobs. Teams must define each step's semantics, reliable checkpoints, bad-record handling, load limits, completion criteria, and verification evidence. When an incident occurs, on-call staff must be able to stop, resume, or re-run without creating duplicate data, dropping records, or corrupting live systems.

## 1. Distinguishing Rerun, Resume, and Reconciliation

### 1.1. Rerun — Re-Executing a Defined Scope

Rerun repeats a job or a slice of a previously executed scope. The scope may be an entire migration, a partition, a key range, a batch, or a set of failed records.

Rerun is useful when:

- A step can be safely repeated after a transient failure.
- Quarantined records need reprocessing after fixing underlying data.
- Transformation logic is patched and must be reapplied to a defined scope.
- Derived data needs rebuilding from an authoritative source.

Rerun is safe only when you know whether writes are repeatable, what state the target currently holds, and which side effects might trigger again. If every run inserts a new row or emits a new event, reruns can create duplicates.

### 1.2. Resume — Continuing from a Checkpoint

Resume picks up a job from a saved checkpoint or progress marker. A checkpoint may be the last processed key, an offset, a watermark, a committed batch number, a partition state, or a coordination record.

Resume avoids redoing completed work, yet a checkpoint is trustworthy only if it accurately reflects committed changes at the target. If the checkpoint is saved before target commits, resuming may skip unwritten records. If the target commits before the checkpoint updates, resuming may reprocess records—requiring idempotency or deduplication for safety.

### 1.3. Reconciliation — Verifying Outcomes

Reconciliation verifies that target data or state aligns with the source and defined invariants. Reconciliation can compare:

- Record counts by scope, status, or partition.
- Identifiers and sets of missing or extra records.
- Monetary totals, quantities, min/max values, checksums, or group hashes.
- Post-transform values and business rules.
- Foreign key links, referential states, and integrity.
- Emitted events, consumed events, and downstream side effects.

Reconciliation catches divergence even when a job reports success. It also informs whether to rerun, resume, repair selectively, or roll back/compensate. Reconciliation records must capture scope, timestamp, method, tolerance thresholds, and validating owner.

### 1.4. Comparing the Three Mechanisms

| Mechanism | Core Question | Inputs | Expected Outcome |
|---|---|---|---|
| Rerun | Can this scope be executed again safely? | Scope, logic version, current state | Controlled re-execution of the job |
| Resume | Where can execution continue without gaps or invalid repeats? | Checkpoint, cursor, batch state | Progress resumes from a verified point |
| Reconciliation | Does the final state match the source and business rules? | Source, target, mapping, and invariants | Match/mismatch report and next actions |

Mature migration pipelines combine all three: resume to continue interrupted work, rerun to reprocess bounded scopes safely, and reconciliation to certify the final outcome.

## 2. Designing Job Semantics Before Execution

### 2.1. Identifying the Job Type

Before designing retries or checkpoints, classify the job as:

- **Copy:** copying data from source to target.
- **Transform:** altering schemas, types, or business rules.
- **Backfill:** populating historical data or new fields for existing records.
- **Import:** loading data from files or external systems.
- **Reprocess/replay:** re-handling existing events, messages, or records.
- **Cutover:** switching read/write authority or traffic to a new data source.
- **Cleanup:** deleting legacy data or transitional resources post-verification.

A pipeline can combine multiple job types. Each step must independently define repeatability, checkpoints, side effects, and completion criteria. Never treat an entire pipeline as a single command if steps carry different semantics.

### 2.2. Defining Source of Truth and Target

Explicitly state which system is authoritative in each phase, which is the target, and when read/write authority shifts. During migration, phases of dual-read, dual-write, or one-way sync may exist. Each phase needs conflict-resolution rules and a clear definition of which record is considered newest.

Never assume the source remains authoritative after cutover. Once the new system accepts valid writes, newer records at the target can become authoritative. Rerunning from an old snapshot past that point risks overwriting newer target data unless guarded by version or watermark rules.

### 2.3. Defining Stable Scopes

Job scopes should be expressed using stable keys or partitions, such as:

- Ascending key ranges `[start_id, end_id)`.
- Time intervals using an agreed timestamp field and timezone.
- Specific partitions or shards.
- A frozen set of IDs in a manifest.
- Offsets or sequence numbers in an event stream.

Avoid offset pagination on mutating datasets where inserts/deletes shift positions and cause skipped or duplicated rows. Keyset pagination over a unique key, well-defined watermarks, or consistent snapshots are far easier to control.

### 2.4. Identifying Each Run

Each execution should carry a `migration_id`, `run_id`, `operation_id`, or equivalent identifier. Record code version, mapping version, source snapshot or watermark, target, environment, initiator, and timestamp.

One logical migration may span multiple runs: initial run, resume after failure, batch rerun, or reconciliation fix. Linking them preserves full execution lineage rather than overwriting prior state.

## 3. Idempotency — The Foundation of Safe Reruns

### 3.1. What Is Idempotency?

An idempotent operation yields the same final state when executed multiple times with identical inputs and preconditions, rather than accumulating extra effects each run. Writing a target record keyed by a unique source identifier and setting computed values can be idempotent; inserting new rows without unique keys usually is not.

Idempotency does not mean every repetition is harmless. If a transformation depends on current wall-clock time, random values, current target state, or mutating source rows, repeating the same run can yield different outputs. Pin the input snapshot or logic version to keep behavior deterministic.

### 3.2. Using Stable Source Keys

The target should store source identifiers or migration keys so it can tell whether an entity was already loaded. Example:

```sql
CREATE TABLE migrated_customer (
    source_system   TEXT NOT NULL,
    source_customer_id TEXT NOT NULL,
    target_customer_id BIGINT NOT NULL,
    transform_version TEXT NOT NULL,
    migrated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, source_customer_id)
);
```

Unique keys prevent generating duplicate mappings for the same source record. On rerun, the job checks existing mappings and decides whether to skip, update, or route to a conflict queue per policy.

### 3.3. Upserts and Conditional Updates

Upserts support reruns if conflict keys are right and update rules are explicit. Avoid blind `ON CONFLICT DO UPDATE` that overwrites every field without checking versions, timestamps, or field ownership. Rerunning from a stale snapshot can overwrite newer updates at the target.

Guard updates with version or source timestamp predicates:

```sql
INSERT INTO customer_target (
    source_id, name, email, source_version, transform_version
)
VALUES (
    :source_id, :name, :email, :source_version, :transform_version
)
ON CONFLICT (source_id) DO UPDATE
SET name = EXCLUDED.name,
    email = EXCLUDED.email,
    source_version = EXCLUDED.source_version,
    transform_version = EXCLUDED.transform_version
WHERE customer_target.source_version < EXCLUDED.source_version;
```

This illustrates databases supporting such syntax. In practice, define `source_version` semantics, handle equal versions with differing transform versions, and protect fields owned by the target.

### 3.4. Side Effects Need Dedicated Idempotency

Idempotent database writes do not make events, emails, payments, or external API calls idempotent. If every rerun emits a new event, consumers may execute duplicate side effects.

Common safeguards:

- Deterministic event IDs derived from entity and change type.
- Consumers tracking processed event IDs or idempotency keys.
- Transactional outbox coupling data commits with event publication intent.
- Unique constraints on business operations permitted only once.
- Provider reconciliation for side effects outside local transactions.

Establish idempotency boundaries at every system hop. Never rely on an "exactly-once delivery" assumption if brokers or clients can redeliver.

### 3.5. Deterministic Transformations

Transformations should produce deterministic results from identical inputs and logic versions. Avoid unpinned current timestamps, randomness, locales, or implicit default timezones. If new IDs must be generated, use persistent mappings or deterministic key derivation per approved rules.

Whenever transformation logic changes, bump `transform_version`. Deciding to rerun legacy data under a new version must be managed as a separate change, since target results may shift even if the source did not.

## 4. Reliable Checkpointing and Resumption

### 4.1. What Does a Checkpoint Represent?

Checkpoints record completed progress at a verifiable boundary. Examples:

- Batch ID and committed key range.
- Processed stream offset.
- Time watermark or source sequence.
- Partition state with success/failure counts.
- Transform version and source snapshot reference.

Checkpoints need precise definitions. "Read up to ID 5000" does not equal "successfully committed all records up to ID 5000." Read cursors and commit watermarks are distinct concepts.

### 4.2. Ordering Data Writes and Checkpoint Updates Safely

If target writes and checkpoints share the same database transaction, commit them atomically to keep data and progress consistent. If they reside in separate systems, design for at-least-once processing with idempotency, or use an orchestration/outbox pattern.

The safety rule is: mark a batch complete only after all batch changes commit and pass criteria. If checkpoints advance ahead of target commits, failures in between cause resume to skip uncommitted data. If target commits precede checkpoint updates, failures cause batch replay—which idempotency must handle safely.

### 4.3. Example Checkpoint Table

```sql
CREATE TABLE migration_checkpoint (
    migration_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    last_committed_key BIGINT,
    source_watermark TEXT,
    transform_version TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (migration_id, partition_id)
);
```

Adapt fields to the data source. If keys are non-integers, use suitable types or structured cursors. Do not use one global checkpoint when partitions progress independently.

### 4.4. Keyset and Watermark Resumption

For tables with ascending keys, jobs can fetch keys greater than `last_committed_key` in stable order with batch limits. However, if the source allows updates to older records after the cursor passes, pure keyset scans miss updates. Handle that with consistent snapshots, `updated_at` watermarks with overlap windows, CDC, or a post-copy reconciliation pass.

For streams, commit offsets or sequences per partition. Never let the highest topic offset stand in for all partitions. Consumer groups, rebalances, and retention affect resumability; persist and monitor per-partition state.

### 4.5. Leases and Preventing Concurrent Resumes

When multiple workers or operators exist, prevent two processes from modifying the same partition unsafely. Use time-bounded leases, locks, compare-and-swap, or scheduler coordination. Leases should carry fencing tokens or monotonically increasing versions so stale workers cannot keep writing after a lease transfers.

Never hold locks longer than needed or rely on in-memory locks inside a single process. If a process dies, leases must expire or release cleanly. Account for stale workers waking up after a network partition.

### 4.6. Recovering Corrupted or Missing Checkpoints

If a checkpoint is corrupt, do not blindly reset the cursor to the start or end. First reconcile the target, operation logs, batch manifests, and source watermarks to determine what already committed. Reconstruct a new checkpoint only via controlled reconciliation. Log the reason, approver, and evidence of progress reconstruction.

## 5. Batching, Ordering, and Relational Integrity

### 5.1. Choosing Batch Size

Small batches reduce transaction duration and blast radius, at the cost of higher overhead and checkpoint volume. Large batches boost throughput but hold locks longer, bloat WALs, elevate replication lag, or trigger timeouts. Tune sizes on representative data and infrastructure.

Monitor after each batch:

- Read, transform, and write durations.
- Counts of records read, written, skipped, errored, and quarantined.
- CPU, memory, I/O, connection pools, and lock waits.
- Replication lag, queue lag, and production service latency.
- Transaction/log size and commit time.

Auto-throttle or pause when thresholds breach rather than waiting for downstream overload.

### 5.2. Parent-Child Ordering and Constraints

For relational data, typically load parents before children or use controlled deferred constraints. For instance, customers must exist before orders referencing them. When processing in parallel, maintain stable source-to-target ID mappings and handle missing parent references.

Never disable production constraints purely to accelerate a migration without assessing orphan risk. If constraints are deferred or disabled within a migration window, explicitly re-enable and validate them before completion.

### 5.3. Partitioning and Parallelism

Partition jobs by tenant, shard, partition, or key range. Keep partition checkpoints independent with an aggregated view of overall progress. Choose partition keys carefully to avoid skew; if one giant tenant holds most data, equal partition counts do not yield balanced load.

Bound concurrency by source, target, and downstream capacity. Adding workers can worsen contention, deadlocks, or rate limits. Test both aggregate load and hot partitions.

### 5.4. Handling Bad Records

Do not let a single bad record halt the entire job when it can be isolated safely. Route bad records to a quarantine/dead-letter store with source key, error category, transform version, and evidence reference. Protect sensitive fields and avoid logging full payloads.

Distinguish transient failures like timeouts from deterministic data errors like invalid values. Transient errors can retry within limits; data errors require fixing mappings or source data, then rerunning the exact slice. Never infinitely retry poison records that block partitions or waste load.

## 6. Retries and Mid-Run Error Handling

### 6.1. Classifying Errors Before Retrying

| Error Category | Examples | Appropriate Action |
|---|---|---|
| Transient | Timeouts, connection resets, temporary throttling | Retry with exponential backoff, jitter, and retry cap |
| Capacity | Quota, connection pool, or disk near limits | Throttle/pause, scale carefully, or wait for capacity |
| Data validation | Missing required fields, out-of-domain values | Quarantine, fix source/mapping, and rerun specific scope |
| Conflict | Target modified concurrently or version mismatch | Re-read state, apply conflict policy, or escalate to owner |
| Permission | Expired credentials or missing privileges | Stop, verify identity and permissions; never retry blindly |
| Logic/bug | Broken transform, incompatible schema | Halt buggy version, patch code, bump transform version, assess rerun |
| Unknown | Commit outcome unclear after disconnect | Query target/operation log before re-running |

### 6.2. Backoff and Retry Budgets

Retries should enforce max attempts, max elapsed time, and exponential backoff with jitter. Retry budgets prevent failing tasks from consuming all available resources. Honor `Retry-After` headers or equivalents when calling rate-limited dependencies.

Do not retry all error codes alike. Authentication, schema, or constraint violations rarely resolve via immediate retries. Excessive retries amplify incidents and starve production transactions.

### 6.3. Unknown Outcomes After Timeouts

A subtle edge case occurs when a client sends a write, the target commits, and the response is lost. The client observes only a timeout and cannot tell whether the commit happened. Never assume failure solely from a missing response.

Before retrying, query operation IDs, source keys, or target records to check state. Where outcome cannot be queried, design idempotency keys or unique constraints so retries do not duplicate side effects.

### 6.4. Poison Records and Quarantine

Quarantine stores must hold enough metadata for remediation without turning into an unprotected sensitive data dump. Store reason, error code, source identifier, timestamp, run ID, transform version, and status. Store full payloads only if necessary, encrypted and retention-bounded.

When fixing errors, never erase failure history. Create a new attempt linked to the prior record so lineage proves how the record was remediated and reprocessed.

## 7. Source-to-Target Reconciliation

### 7.1. Count Reconciliation

Compare counts over identical scopes and matching snapshots/watermarks. Separate:

- Total eligible source records.
- Records read.
- Records transformed successfully.
- Records inserted or updated at target.
- Records skipped by rule.
- Records errored or quarantined.
- Target records outside migration scope.

Do not force source counts to equal target counts when filters, valid exclusions, merges, or splits apply. Maintain mapping rules that explain every difference.

### 7.2. Key-Level Reconciliation

Use stable keys to detect missing, extra, or duplicate records. Build source ID manifests per partition and compare against target mappings. For large datasets, reconcile by partition, hash bucket, or incrementally to avoid heavy production queries.

Global count comparisons miss offsetting errors: one missing record and one extra record still give matching totals. Always pair counts with key-level reconciliation or bucketed checksums.

### 7.3. Checksums and Aggregates

Checksums or hashes compare content without dumping full payloads into reports. Canonicalize serialization, field order, nulls, encoding, timezones, and numeric formatting before hashing. If data transforms between source and target, byte-for-byte hashing fails; hash canonicalized post-transform representations or compare transformed fields directly.

Aggregates such as monetary sums, counts per status, min/max timestamps, or item totals catch macro drift. Yet aggregates do not prove every row is right. Combine multiple independent checks with targeted sampling.

### 7.4. Business Invariant Reconciliation

Validate domain invariants, such as:

- Sum of line items equals header total under rounding rules.
- Every order references a valid customer.
- No two transactions share a business key within a uniqueness scope.
- Payment and order statuses agree with the state machine.
- Opening balance plus activity equals closing balance.
- Every required event has reconciled publish/consume status.

Invariants must be signed off by data or business owners. Technical checks can match while violating business rules.

### 7.5. Incremental Reconciliation While Source Mutates

If the source receives writes during migration, a start-time snapshot count will not match end-time target counts. Define snapshot, watermark, or CDC boundaries. Perform an initial copy to a watermark, apply subsequent changes, and reconcile deltas prior to cutover.

When using `updated_at` watermarks, handle identical timestamps and late-arriving updates. An overlap window re-reads a trailing interval to catch stragglers, relying on target idempotency. Never trust clocks across unsynchronized systems or timestamps that do not reflect commit order.

## 8. Cutover and Consistency Management

### 8.1. Migration Phases

A migration can be structured into:

1. **Prepare:** create target schemas, mappings, permissions, and monitoring.
2. **Initial load:** copy baseline data via snapshot or watermark.
3. **Catch-up:** apply changes occurring after initial load.
4. **Reconciliation:** verify data and invariants.
5. **Cutover:** shift read/write flows per plan.
6. **Stabilization:** monitor errors, latency, drift, and rollback readiness.
7. **Decommission:** retire the old source after retention and approval.

Each phase requires entry and exit criteria. Never cut over merely because initial load finished if deltas remain unapplied or reconciliation has not passed.

### 8.2. Dual-Write and Dual-Read

Dual-write writes to both source and target during transition, risking partial success where one side fails. Without distributed transactions, use outbox, retries, idempotency, and reconciliation to detect drift.

Dual-read compares source and target responses in shadow mode before serving target results to users. Bound added load and avoid leaking sensitive data into comparison logs. When results differ, establish which side is authoritative and categorize mismatches.

### 8.3. Cutover with a Write Freeze Window

A simpler approach pauses or restricts writes briefly, syncs the final delta, reconciles, and flips traffic. This gives a clean consistency boundary at the cost of downtime or read-only mode, requiring business approval and communication.

### 8.4. Post-Cutover Rollback

Rolling back after the target receives new writes is harder than rolling back pre-cutover. Newly written data may not exist in the legacy source. Switching traffic back without reverse synchronization loses or splits data.

Before cutover, establish rollback triggers, allowed window, reverse-sync path, authoritative source per phase, and decision owner. If safe reverse sync is infeasible, forward-fixing on the target may be necessary instead of reverting to the source.

## 9. Operating Long-Running Jobs and Observability

### 9.1. Job State Machine

Use an explicit state machine, e.g.:

```text
PENDING -> RUNNING -> PAUSED -> RUNNING -> VERIFYING -> COMPLETED
                 \-> FAILED -> RETRYABLE / QUARANTINED
                 \-> CANCELLED
```

Define who or what triggers each transition, valid preconditions, and follow-up actions. Set `COMPLETED` only after reconciliation passes—never merely because workers reached the end of input.

### 9.2. Metrics and Dashboards

Monitor:

- Records discovered, read, transformed, inserted, updated, skipped, and failed.
- Batch duration, throughput, and checkpoint age.
- Retry counts, retry delays, quarantine counts, and errors by category.
- Source lag, target write latency, replication lag, and queue backlog.
- Estimated time remaining at current rate relative to business deadlines.
- Reconciliation mismatches by partition, entity, and invariant type.
- Job resource consumption and impact on production workloads.

Dashboards must communicate both progress and progress reliability. A 99% progress bar misleads if the final 1% is the largest partition or holds most failing records.

### 9.3. Logging and Audit

Logs should capture migration ID, run ID, batch ID, partition, protected source key/ID, transform version, and error category. Avoid logging full sensitive payloads. Audit trails must log who started, paused, resumed, reran, changed parameters, or approved cutover.

### 9.4. Pause, Cancel, and Resume

Pause should stop dispatching new batches while letting active batches finish or stop cleanly at safe boundaries. Cancel must clarify whether cleanup runs or execution simply halts. Resume must verify code version, config, checkpoints, permissions, and target state before proceeding.

If transform versions change between runs, never auto-resume old checkpoints with new logic. Determine whether they are compatible, start a fresh migration run, or rerun previously processed scopes under an approved plan.

## 10. Example: Migrating Customer Data to a New Platform

Suppose an organization migrates 5 million customer profiles from a legacy system to a new Customer Platform. Each profile normalizes email, maps region codes, and assigns a `target_customer_id`. The source keeps receiving updates during initial load.

### 10.1. Scope and Mapping Design

The team assigns a fixed `migration_id`, transform version, and initial snapshot/watermark. Data partitions by `source_customer_id` ranges. A mapping table stores source system, source ID, target ID, and transform version with a unique key so reruns never create duplicate mappings.

### 10.2. Initial Load and Checkpoints

Workers read via keyset pagination, process 5,000-record batches, and commit target writes alongside checkpoints inside the same transaction when colocated. Where target and checkpoints live separately, they use at-least-once delivery with idempotent upserts and an operation log. Each partition maintains its own checkpoint.

### 10.3. Mid-Batch Error Handling

A batch times out after sending a write. Uncertain whether the target committed, the worker queries the operation ID and mapping by source key. If the record already exists at matching source and transform versions, it marks it done; otherwise it upserts. Records with invalid emails go to quarantine instead of looping on retries.

### 10.4. Resume After Worker Crash

A replacement worker acquires the partition lease, reads the last committed checkpoint, and checks transform version. It resumes from the next key. If the final batch committed just before checkpoint persistence, the upsert and unique key ensure reprocessing creates no duplicates.

### 10.5. Catch-Up and Reconciliation

After initial load, CDC applies updates newer than the watermark. The team reconciles counts per partition, missing/extra IDs, canonicalized checksums, and status distributions. A few mismatches from late source updates are resolved in delta catch-up.

### 10.6. Cutover

Once delta lag nears zero and invariants pass, the team opens a brief write-restriction window, applies the final delta, runs final reconciliation, and flips read/write traffic to the target. The source stays preserved for an approved retention window. If the target fails after accepting new writes, rollback accounts for new records rather than blindly flipping back to source.

This example illustrates that checkpoints track progress, idempotency enables safe reruns, and reconciliation validates final state. None of the three replaces the others.

## 11. Failure Handling Procedure

### Step 1: Pause or Throttle the Job

If errors threaten data or production, pause at a safe batch boundary. Do not crank up concurrency or restart everything before confirming commit state.

### Step 2: Inspect Run and Checkpoints

Gather migration ID, run ID, transform version, partition, last batch, checkpoint, operation logs, and recent errors. Verify which worker holds the lease and ensure no other run writes the same scope.

### Step 3: Verify Target State

Look up source keys or operation IDs in the target. Determine which batches committed, which remain unwritten, which have unknown outcomes, and which side effects fired. Never infer commit state from client logs alone.

### Step 4: Classify the Failure

Distinguish transient, capacity, data validation, conflict, permission, logic bugs, and unknown commit outcomes. Choose retries, quarantine, code fixes, quota tuning, or deep investigation accordingly.

### Step 5: Choose Resume or Rerun

Resume if checkpoints are trustworthy and current logic is compatible. Rerun a scope if operations are idempotent or duplicates are controlled. If state is uncertain, reconcile first to reconstruct committed boundaries.

### Step 6: Reconcile After Remediation

Verify counts, key sets, aggregates, checksums, and invariants. Confirm downstream events/side effects are settled or have compensation plans.

### Step 7: Update Status and Report

Document root cause, scope, affected record counts, actions, results, decisions, and owner. If unresolved mismatches remain, keep status incomplete and escalate per runbook.

## 12. Evidence for Operational Readiness Review

| Item | Required Evidence | How to Verify |
|---|---|---|
| Task semantics | Definitions of rerun, resume, cancel, pause, and completion | Inspect state machine and operational procedures |
| Idempotency | Source keys, unique constraints, operation IDs, consumer dedup | Re-run a test batch and confirm zero duplicates |
| Checkpoints | Schema, commit order, partition cursors, and leases | Kill workers at varied failure points and resume |
| Transformations | Versions, mappings, deterministic rules, schema compatibility | Run identical inputs multiple times and compare outputs |
| Retries | Error classification, backoff, retry budget, and quarantine | Simulate timeouts, throttling, and poison records |
| Reconciliation | Counts, key-level, aggregates, checksums, and invariants | Compare source/target at identical snapshot/watermark |
| Side effects | Outbox, event IDs, consumer idempotency, downstream state | Controlled replay confirming no duplicate effects |
| Cutover | Watermarks, delta lag, freeze window, rollback decisions | Rehearse cutover/catch-up and verify reversal conditions |
| Observability | Progress, checkpoint age, mismatches, alerts, runbooks | Confirm on-call receives alerts and knows responses |
| Audit | Run history, approvals, actors, script versions, evidence | Reconstruct a complete run end to end |

### 12.1. Completion Criteria

Never mark a migration complete just because workers finished reading the source. Require at minimum:

- All in-scope partitions finished or hold approved exceptions.
- No unauthorized runs/workers writing the same scope.
- Checkpoints and operation logs match committed data.
- Failed records resolved or quarantined with clear owners and decisions.
- Reconciliation meets thresholds and business invariants pass.
- Delta/CDC lag meets cutover conditions where sources mutate.
- Side effects and downstream systems reconciled.
- Evidence, runbooks, owners, and cutover decisions archived.

If any criterion is unmet, status should remain `VERIFYING`, `PARTIAL`, or `BLOCKED` per the state model rather than `COMPLETED`.

## 13. Design and Operations Checklist

### Before Execution

- [ ] Define source of truth, target, and read/write transition phases.
- [ ] Assign migration ID, run ID, transform version, and stable scope.
- [ ] Define semantics for rerun, resume, pause, cancel, and completion.
- [ ] Ensure transformations are deterministic or explicitly versioned.
- [ ] Configure target unique keys/idempotency for data and required side effects.
- [ ] Tie checkpoints to committed batches; track per-partition state.
- [ ] Enforce leases/fencing when multiple workers can run concurrently.
- [ ] Benchmark batch size, concurrency, and rate limits.
- [ ] Implement quarantine, error classification, and retry budgets.
- [ ] Document reconciliation, cutover, and rollback/forward-fix plans.

### During Execution

- [ ] Monitor read/write/skip/fail counts, throughput, and checkpoint age.
- [ ] Monitor resource usage, target latency, replication lag, and downstream backlog.
- [ ] Prevent concurrent workers on the same partition outside controlled coordination.
- [ ] Log run history, batch IDs, operation IDs, and transform versions.
- [ ] Pause when thresholds breach or anomalies arise.
- [ ] Verify commit state before retrying after timeouts.

### On Resume or Rerun

- [ ] Verify checkpoint and target state.
- [ ] Check transform version and schema compatibility.
- [ ] Pinpoint exact partitions/batches/scopes to reprocess.
- [ ] Verify idempotency and downstream side effects.
- [ ] Do not bypass unresolved quarantined items or conflicts.
- [ ] Link new runs to prior runs.

### Before Completion/Cutover

- [ ] Reconcile counts, key sets, aggregates/checksums, and invariants.
- [ ] Resolve missing, extra, duplicate, and quarantined records.
- [ ] Confirm delta/CDC lag meets defined thresholds.
- [ ] Confirm side effects and dependent systems are synchronized.
- [ ] Obtain approved cutover and rollback decisions.
- [ ] Archive evidence and data-owner sign-off.

## 14. Common Pitfalls

**Treating timeouts as failed writes.** The target may have committed while the response dropped. Check operation IDs or target state before retrying.

**Updating checkpoints before writing data.** Failures between steps cause resume to skip records. Commit checkpoints atomically with data when possible; otherwise use at-least-once with idempotency.

**Using offset pagination on mutating data.** Inserts/deletes shift offsets. Use snapshots, keysets, watermarks, or CDC as appropriate.

**Rerunning with a new transform version without assessment.** Outputs can diverge and overwrite target records. Version transforms and explicitly scope reprocessing.

**Relying on aggregate counts alone.** Missing and extra records can cancel out. Combine key-level, aggregate, checksum, and invariant checks.

**Assuming exactly-once across all layers.** Brokers, databases, and external APIs have distinct semantics. Enforce idempotency at every boundary and reconcile side effects.

**Retrying poison records infinitely.** One malformed record can stall a partition and waste load. Quarantine deterministic errors and cap retries on transient errors.

**Allowing multiple workers to write one partition.** Causes races and corrupted checkpoints. Use verifiable leases, fencing, or coordination.

**Cutting over as soon as initial load ends.** Post-snapshot deltas may still be unapplied. Catch up and reconcile before cutover.

**Rolling back to source after target takes new writes.** Newer data can be lost. Identify authoritative sources, reverse-sync, or forward-fix before deciding.

**Logging full payloads for debugging.** Can leak sensitive data. Log IDs, error categories, checksums, and protected evidence.

## 15. Sustaining Data Transformation Capability

Designing rerun, resume, and reconciliation belongs in service operations, not merely inside one-off migration scripts. Critical jobs need owners, runbooks, explicit states, versioned logic, load limits, and traceable execution histories.

After every migration or backfill, review actual duration, error rates, checkpoint recoveries, mismatches, reruns, and production impact. Refine batch sizes, retry policies, alerts, and exception handling from evidence. Whenever schemas, sources, or transform logic change, re-evaluate checkpoint compatibility and rerunnability.

Service owners must certify authoritative sources and cutover readiness; data owners certify mappings and invariants; engineering owns idempotency, checkpoints, and limits; operations needs runbooks for pause/resume, investigation, and escalation. ORR evidence must demonstrate that a job can fail mid-flight, resume or rerun under control, and reconcile before declaring completion.

When rerun, resume, and reconciliation are designed together, transformation jobs recover from failures without sacrificing data integrity. Operations teams know precisely what committed, what needs reprocessing, which discrepancies remain, and who holds authority for the next step.
