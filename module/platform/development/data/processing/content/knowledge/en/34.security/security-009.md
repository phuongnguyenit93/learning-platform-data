# Managing Retention of Intermediate Data and Results

## 1. Why Is Data Retention a Security Issue?

In **DATA_PROCESSING** systems, data rarely exists only at the source and final output. A pipeline that normalizes, filters, transforms, groups, joins, and aggregates can create temporary files, staging tables, caches, time-window states, checkpoints, error records, retry-pending messages, and multiple result versions.

If these copies outlive their processing purpose, sensitive data remains exposed to reading, leakage, or misuse. Conversely, deleting too early can destroy recovery capability, lineage verification, batch replays, or streaming window completion.

**Retention management** defines and enforces rules for which data is kept, where, for what purpose, from when until when, who may access it, how it is handled upon expiration, and what evidence proves completion.

Lesson objectives:

- Distinguish intermediate data, results, recovery data, and auxiliary copies in a pipeline.
- Define retention periods, expiration timestamps, purge grace windows, and deletion hold conditions.
- Connect retention to batch, streaming, state, watermarks, checkpoints, retries, and published outputs.
- Design controlled, idempotent, measurable deletion mechanisms that do not disrupt active processing.
- Implement and test expiration rules in Java 17 using `java.time` and a controllable clock.

### Retention Is Not Synonymous with TTL

**TTL (time to live)** typically denotes the duration before an object or record is considered expired. TTL is only **one part** of retention. Separate at least three milestones:

1. **Access expiration time:** the system stops allowing expired data to be processed or returned, absent an authorized exception.
2. **Deletion eligibility/request time:** the object enters the cleanup queue; purging across multiple locations may take time.
3. **Purge completion time:** data is gone from all locations within deletion scope, including versions, replicas, and backups per applicable policy.

A setting of `TTL = 24 hours` **does not by itself prove** every physical copy is deleted after exactly 24 hours. Cache expiration, database deletion, object-storage lifecycles, and broker message expiration each carry different semantics.

## 2. Inventorying Every Place Data Can Exist

Before setting TTLs, map the data lifecycle from source to output:

~~~mermaid
flowchart TD
    S["Source: file / API / DB / event"] --> P["Pipeline: normalize, filter, map,<br/>join, group, aggregate"]
    P --> I["Intermediate: spill, staging,<br/>shuffle, cache"]
    P --> ST["State: window, dedup,<br/>checkpoint"]
    P --> E["Errors: retry / DLQ / quarantine"]
    P --> O["Results: tables, files,<br/>topics, materialized views"]
    I --> X["Retention control and deletion"]
    ST --> X
    E --> X
    O --> X
    X --> A["Audit, metrics, and confirmation"]
~~~

| Data Type | Examples in DATA_PROCESSING | Risk if Retained Too Long | Notes for Setting Retention |
|---|---|---|---|
| Input copy / snapshot | Snapshots for batch reprocessing | Increases copies holding raw data | Align with replay needs, data contracts, and allowed scope |
| Temp / spill / shuffle files | Sort files, hash joins, partitioned temp data | Data lingers on worker disks after jobs end | Clean on job completion or failure; scan for orphan files |
| Staging | Staging tables prior to publish | Unvalidated or unpublished records accumulate | Tie to run ID, deadlines, and commit status |
| Cache | Normalized results, lookups, join caches | Source updates/deletes still appear in cache | Keep TTL, invalidation, and on-demand deletion consistent |
| State and checkpoints | Dedup sets, time windows, offsets, state snapshots | May hold sensitive keys or values | Align with watermarks, allowed lateness, and recovery time |
| Retry / dead-letter / quarantine | Failed payloads, invalid records | Often hold raw data and error context | Separate retention limit; restrict access and keep payloads out of logs |
| Published outputs | Customer aggregates, reports, target tables | Outputs may allow re-identification or out-of-purpose use | Base retention on usage purpose, versioning, and sharing policy |
| Auxiliary copies | Replicas, backups, snapshots, logs, traces | Expired in primary store while still present elsewhere | Define separate lifecycle schedules and exception handling |

For each group, record **owner**, data category, sensitivity level, storage location, tenant/scope, purpose, creation time, expiration milestone, deletion mechanism, and proof traceability. A single-process Java Collections or Stream API pipeline can also generate temp files and logs needing retention management; not running a distributed engine does not remove this requirement.

## 3. Designing Retention Contracts for Each Data Type

### 3.1. What Should a Policy Record Include?

Express policies explicitly rather than scattering TTL constants across code:

| Field | Meaning | Illustrative Example |
|---|---|---|
| `dataClass` | Applicable data category | `INTERMEDIATE`, `CHECKPOINT`, `RESULT` |
| `purpose` | Authorized retention purpose | Job recovery, result analytics |
| `startAt` | Retention clock start milestone | Creation time of result version |
| `retentionUntil` | Time when usage permission expires | UTC `Instant` computed from policy |
| `purgeDeadline` | Internal commitment deadline to finish purging | Expiration + allowed cleanup window |
| `policyVersion` | Applied rule version | `retention-v3` |
| `owner / tenant / runId` | Owner and data scope | Used for permission checks and locating copies |
| `legalHold` | Authorized preservation hold | Blocks deletion while active; requires controls and auditing |
| `storageLocations` | Known storage and replica locations | Buckets, tables, topics, backup classes |
| `deleteMethod` | Action upon expiration | Delete rows, drop partitions, expire objects |

Durations in this document are **design examples**, not mandatory defaults or legal advice. Real durations must reflect processing purpose, contracts, legal requirements, organizational policies, and agreed recovery capabilities.

Never recalculate `retentionUntil` on every read when the goal is a fixed lifetime from creation. Doing so turns a fixed limit into a **sliding TTL**, letting frequent reads extend retention indefinitely. Extend deadlines only with explicit policy and approval.

### 3.2. Choosing the Right Start Time

Distinguish:

- **Event time:** when the business event actually occurred.
- **Ingestion time:** when the system received the event.
- **Processing time:** when workers processed or created the artifact.
- **Publication time:** when the output was committed/published.

For example, an event with last week's `eventTime` may be ingested today. If staging TTL were measured from event time, data could appear expired upon arrival. For reports, retention may start at publication time. For personal data bounded by business-event age, the valid anchor might be event time or another specified milestone. **Pick the anchor from the contract, never guess from timestamp names.**

Across multi-node pipelines, store timestamps as UTC `Instant` using a reliable clock. In streaming, watermarks track **event-time** progress and cannot directly substitute for physical retention clocks.

### 3.3. Key Data Protection Rules

- **Minimize stored data:** avoid copying unused fields; aggregate or strip identifiers early when purpose allows.
- **Classify and restrict permissions:** ensure processing workers, cleanup jobs, and log viewers have only least privilege.
- **Encryption and key management:** protect data at rest and in transit; encryption **does not replace** deletion upon expiration.
- **Lineage:** know which sources and steps produced an output to assess impact when sources change or deletion is requested.
- **Legal holds:** authorized exceptions with review dates, reasons, and audits; never leave unchecked flags active indefinitely.
- **Derived data:** aggregated outputs can remain sensitive if groups are tiny or re-identifiable; classify separately rather than assuming harmlessness.

## 4. Data Lifecycle: From Creation to Confirmed Deletion

A typical lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create and attach policy
    ACTIVE --> EXPIRED: Reach retentionUntil
    EXPIRED --> PURGE_PENDING: Enqueue for cleanup
    PURGE_PENDING --> DELETING: Worker claims task
    DELETING --> DELETED: Deletion confirmed
    DELETING --> PURGE_PENDING: Error, bounded retry
    ACTIVE --> HELD: Authorized hold
    EXPIRED --> HELD: Authorized hold
    PURGE_PENDING --> HELD: Hold before deletion
    HELD --> EXPIRED: Hold released and past expiry
    HELD --> ACTIVE: Hold released, not yet expired
    DELETED --> [*]
~~~

**Important distinction:** after `retentionUntil`, read access may need to be blocked immediately even while physical purging is still underway. If cleanup finishes after usage expiration, define an explicit **purge completion window** and monitor breaches.

In distributed systems, this process is rarely a single atomic transaction:

1. Record retention metadata and artifact locations per policy.
2. A scanner selects expired artifacts, excluding authorized holds.
3. Re-check conditions right before deletion; acquire exclusive processing rights via lease or compare-and-set to avoid conflicting workers.
4. Delete data in actual storage using **idempotent** operations: re-running must not corrupt state.
5. Mark `DELETED` only after storage confirms success per contract; retry on transient errors.
6. Emit audits/metrics and apply separate lifecycle rules for replicas, versioned objects, snapshots, backups, or dependent systems.

If a job terminates between storage deletion and metadata update, subsequent runs must recover cleanly. Use durable job tables/outboxes or rerunnable state machines. Never assume object-store deletion and database updates form an atomic transaction.

### Handling Concurrency and Exceptions

A worker might append to an artifact just as cleanup marks it expired. Contracts must define whether published artifacts are mutable; for versioned results, creating a new version with its own retention is safer.

If `legalHold` changes while cleanup selects targets, synchronize state and verify authority. Checking holds once at the start of a batch does not rule out races. Even with a final check, design proper transactions/leases if holds must take effect immediately.

## 5. Retention in Batch, Streaming, and Distributed Processing

### 5.1. Batch: Staging and Published Outputs

Batch pipelines usually run periodically: read source → normalize → filter → join/group → write staging → quality check → publish.

- Tag every staging file/table with `runId` and creation timestamp, including failed runs.
- Upon successful publish, tag outputs with their own version and policy; clean staging after confirming publication and required rollback/recovery windows.
- If retries or resumes are supported, do not delete intermediate data before the job-resumption window closes.
- When dropping partitions, verify the partition contains no data belonging to another active run or tenant.
- Never mechanically set output retention equal to staging retention: published summaries often require a different lifecycle.

### 5.2. Streaming: State, Windows, and Watermarks

In streaming, state retains data across events and must survive long enough for late records. For instance, an event-time window `[10:00, 10:05)` with 2-minute allowed lateness may accept result adjustments until the watermark passes `10:07`, per framework and trigger semantics.

You cannot blindly apply a 5-minute TTL from state creation: data may arrive late, watermarks can stall, or jobs may need recovery. Specify clearly:

1. Window end boundary and framework conditions for releasing state.
2. `allowedLateness` and late-event handling (drop, update results, or side-output).
3. Age of checkpoints/savepoints needed for recovery and replay.
4. Dedup scope: event IDs must stay in state long enough to block replays per promised guarantees.
5. Cleanup of errors, retry queues, dead-letter queues, and output topics independent of state TTL.

If recovery requires state to outlive allowed raw-data retention, that is a **design conflict to resolve**—for example, by stripping sensitive fields from state, substituting appropriate tokens for keys, shortening replay horizons, or adjusting architecture. Never ignore retention simply because frameworks manage checkpoints automatically.

### 5.3. Distributed: Multiple Copies Across Nodes

A large join creates **shuffle files** across workers; brokers replicate across nodes; databases keep replicas; object stores keep versions and snapshots. Deleting on one node does not prove all related copies vanished.

Design must assign responsibility per layer: local temp cleanup at job exit, quotas and periodic orphan sweeps for crashed workers, state-backend TTLs, topic/bucket lifecycles, snapshot/backup policies, and dedicated retention terms for outputs distributed to consumers. For data shared downstream, establish deletion notification protocols or data-governance agreements with recipients.

## 6. Java 17 Example: Deciding Which Objects Are Due for Deletion

The code below **implements only the eligibility decision logic** for cleanup; it neither deletes files nor connects to storage. This keeps retention rules deterministically testable using `Clock.fixed`. Real deletion requires separate adapters with authorization, idempotency, retries, and auditing as discussed earlier.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

public class RetentionDecisionDemo {
    enum DataClass { INTERMEDIATE, RESULT }

    record RetentionPolicy(Duration intermediateTtl, Duration resultTtl) {
        RetentionPolicy {
            if (intermediateTtl.isZero() || intermediateTtl.isNegative()
                    || resultTtl.isZero() || resultTtl.isNegative()) {
                throw new IllegalArgumentException("TTL must be positive");
            }
        }

        Duration ttlFor(DataClass dataClass) {
            return switch (dataClass) {
                case INTERMEDIATE -> intermediateTtl;
                case RESULT -> resultTtl;
            };
        }
    }

    record Artifact(
            String id,
            DataClass dataClass,
            Instant createdAt,
            Instant retentionUntil,
            boolean legalHold
    ) {}

    static Artifact register(String id, DataClass dataClass,
                             RetentionPolicy policy, Clock clock) {
        Instant createdAt = clock.instant();
        // Store fixed expiration milestone in metadata at artifact creation.
        Instant retentionUntil = createdAt.plus(policy.ttlFor(dataClass));
        return new Artifact(id, dataClass, createdAt, retentionUntil, false);
    }

    static boolean canPurge(Artifact artifact, Instant now) {
        // Exactly at retentionUntil is also considered expired.
        return !artifact.legalHold()
                && !now.isBefore(artifact.retentionUntil());
    }

    static List<String> expiredIds(List<Artifact> artifacts, Clock clock) {
        Instant now = clock.instant(); // Single consistent timestamp for the whole pass.
        return artifacts.stream()
                .filter(a -> canPurge(a, now))
                .map(Artifact::id)
                .sorted()
                .toList();
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Clock creationClock = Clock.fixed(start, ZoneOffset.UTC);
        RetentionPolicy policy = new RetentionPolicy(
                Duration.ofHours(6),
                Duration.ofDays(30));

        Artifact temp = register(
                "temp-job-1", DataClass.INTERMEDIATE, policy, creationClock);
        Artifact result = register(
                "result-v1", DataClass.RESULT, policy, creationClock);
        Artifact heldTemp = new Artifact(
                "temp-on-hold",
                DataClass.INTERMEDIATE,
                temp.createdAt(),
                temp.retentionUntil(),
                true);
        List<Artifact> artifacts = List.of(temp, result, heldTemp);

        Clock afterSevenHours = Clock.fixed(
                start.plus(Duration.ofHours(7)), ZoneOffset.UTC);
        List<String> due = expiredIds(artifacts, afterSevenHours);
        if (!due.equals(List.of("temp-job-1"))) {
            throw new AssertionError("Unexpected cleanup candidates: " + due);
        }

        System.out.println("Eligible for purge: " + due);
        // Output: [temp-job-1]. RESULT has not expired; heldTemp is on hold.
    }
}
~~~

Key takeaways from the example:

- `retentionUntil` is computed once at creation and stored with the artifact; new records never inherit old expiration timestamps automatically.
- Uses `Instant` instead of `LocalDateTime` to avoid worker time-zone dependencies during comparisons.
- At the exact expiration boundary, `!now.isBefore(retentionUntil)` returns `true`.
- `legalHold` blocks selection for cleanup, even past expiration.
- `Clock.fixed` keeps tests deterministic without relying on wall-clock time or `Thread.sleep`.
- `sorted()` orders candidates deterministically for logs/tests; this order does not dictate production deletion priority.

This is **decision logic**, not proof that data was deleted. Production adapters must verify tenant ownership, deletion permissions, policy version, and hold status **at execution time**, while restricting access to metadata that could leak data locations.

### JUnit 5 Boundary Test Suggestions

These cases can live in a test class for `RetentionDecisionDemo` or equivalent assertions:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class RetentionDecisionTest {
    @Test
    void expiryBoundaryAndHold() {
        Instant expiry = Instant.parse("2026-01-01T06:00:00Z");
        var eligible = new RetentionDecisionDemo.Artifact(
                "a", RetentionDecisionDemo.DataClass.INTERMEDIATE,
                Instant.parse("2026-01-01T00:00:00Z"),
                expiry, false);
        var held = new RetentionDecisionDemo.Artifact(
                "b", RetentionDecisionDemo.DataClass.INTERMEDIATE,
                eligible.createdAt(), expiry, true);

        assertFalse(RetentionDecisionDemo.canPurge(
                eligible, expiry.minusNanos(1)));
        assertTrue(RetentionDecisionDemo.canPurge(eligible, expiry));
        assertFalse(RetentionDecisionDemo.canPurge(held, expiry));
    }
}
~~~

Add tests for invalid policies, clock skew forward/backward, two concurrent cleanup workers, delete failures followed by retries, keeping/deleting versioned copies, and legal hold changes mid-sweep. The latter scenarios require integration tests against real storage in isolated environments.

## 7. Implementing Safe, Recoverable Deletion

### 7.1. Separating Policy Engine, Scheduler, and Storage Adapters

An extensible architecture:

~~~text
Policy registry / metadata
          |
          v
Expiry selector (clock, policy, legal hold)
          |
          v
Durable cleanup queue / lease / CAS
          |
          v
Storage adapter (file, DB, object store, broker, state store)
          |
          v
Verification + audit + metrics
~~~

Schedulers typically run periodically, selecting **bounded batches** processed by throttled workers. For large tables, use time-based partitions/ranges and proper indexes to avoid full scans on every pass. Isolate tenants or data classes so a massive cleanup sweep does not saturate I/O for the main pipeline.

**Requirements for deletion workers:**

1. Accept only system-managed artifacts within permitted namespaces/tenants; never construct absolute paths or bucket names from untrusted data.
2. Use leases/compare-and-set so one worker handles each task at a time; support takeover when leases expire.
3. Re-verify expiration, policy version, publish status, and hold state within appropriate synchronization before deleting.
4. Invoke storage adapters with idempotent semantics; log error codes and retry with bounded backoff and rate limits.
5. Mark complete only after meeting the adapter's confirmation contract; distinguish logical deletion, access expiration, and physical purge.
6. Log minimal audit records: non-sensitive ID, policy version, timestamp, storage target, outcome, and request ID; **never log payloads**.
7. Alert on overdue backlogs, repeated deletion failures, or risk of missing purge deadlines.

For file paths, guard against path traversal, symlinks, and races between path checks and deletion. For versioned object storage, a delete marker may **leave prior versions intact**; use APIs/lifecycles that purge versions per policy. For database soft deletes, rows stay on storage; implement physical purging and review replicas/backups.

### 7.2. Retention in Backups, Logs, and Encryption Keys

Backups exist for recovery and rarely support instant per-record deletion like primary tables. Policies must specify snapshot lifetimes, version expiration, and safeguards against restoring expired data back into active environments. When restoring from old backups, jobs must re-apply current policies and intervening deletion requests.

Logs, traces, and metrics can also contain customer keys, source data, queries, exceptions, or error payloads. Set dedicated retention and **minimize sensitive data at write time** rather than relying solely on cleanup.

**Crypto-erasure** can help delete encrypted data by destroying the corresponding isolated key, provided all copies genuinely depend on that key and no alternate decryption path remains. Rotating a shared key or deleting one key reference is not proof of complete data deletion.

### 7.3. Supporting On-Demand Deletion

Beyond scheduled TTLs, systems may need deletion upon business or data-protection requests. When so:

- Verify identity/tenant and affected data scope; enforce access controls before accepting requests.
- Trace lineage to find related copies, derived outputs, caches, checkpoints, and auxiliary stores.
- Distinguish directly deletable records from aggregated outputs governed by separate policies.
- Honor valid exceptions such as holds or mandatory retention obligations; prevent arbitrary actors from toggling holds.
- Track progress, deadlines, errors, and confirmation evidence; notify downstream systems per contract.

## 8. Measuring and Alerting on Retention Effectiveness

Configuring TTL alone is insufficient. Verify that real data is actually processed on schedule.

| Metric / Evidence | Operational Meaning | Example Action |
|---|---|---|
| `expired_objects_pending` | Expired artifacts not yet purged | Detect backlogs and throttle-up cleanup safely |
| `oldest_pending_age_seconds` | Maximum lag in cleanup queue | Alert on risk of breaching purge deadlines |
| `purge_success_total` / `purge_failure_total` | Successful vs. failed deletions | Diagnose permission, connectivity, lock, or rate-limit errors |
| `purge_duration_seconds` | Deletion latency per storage type | Tune batch size/concurrency without overloading systems |
| `held_objects_total` | Artifacts currently on hold | Verify holds are authorized and periodically reviewed |
| `expired_bytes_remaining` | Remaining overdue storage volume | Assess file, table, and object cleanup efficiency |
| `orphan_temp_files_total` | Files/records with no owning job | Catch missed cleanups after crashes |
| Status audits / confirmations | Proof of policy execution | Reconcile metadata against what actually remains in storage |

Establish SLOs or operational targets—for example, *"95% of eligible artifacts purged within the published window, and 100% of non-held artifacts never exceed the policy deadline"*—**only when the real system has the capability and mandate to meet them**. These percentages are illustrative, not universal standards. Do not count only "delete requests sent"; measure confirmed outcomes and overdue retries.

In multi-tenant systems, scope metrics and logs appropriately; detailed IDs or small counts can sometimes leak information.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assigning one TTL to staging, checkpoints, and outputs | Prematurely loses recovery or retains results too long | Separate policies by purpose and data class |
| Assuming cache TTL means data is deleted | Copies remain in memory, replicas, logs, or backups | Inventory all storage layers and verify |
| Recomputing `retentionUntil` on every read | Extends retention unexpectedly | Store immutable absolute milestones or explicitly document sliding TTL |
| Using event time as physical deadline unchecked | Late data expires immediately or state drops prematurely | Choose anchor per contract; use watermarks per streaming semantics |
| Cleaning only on job success | Crashed jobs leave temp and staging files behind | Run independent scheduler cleanup and orphan sweeps |
| Deleting all expired records ignoring holds | Violates mandatory preservation exceptions | Check holds, permissions, and concurrency races |
| Treating soft delete as physical deletion | Payloads persist long-term | Implement physical purge plus backup/version policies |
| Unthrottled cleanup jobs | Cleanup saturates pipeline CPU, disk, and network | Bounded batches, throttling, deadline-based priority |
| Logging full payloads to verify deletion | Creates yet another copy of sensitive data | Log minimal metadata and apply log retention policies |

## 10. Applied Exercise

A DATA_PROCESSING system runs nightly batches, a streaming flow updating windowed revenue totals, and an API serving results. Batch jobs create staging files; streaming maintains dedup state, checkpoints, and a DLQ; outputs are versioned in object storage.

1. List all artifact types and storage locations, including logs, replicas, and backups. For each, state owner, purpose, sensitive data, and deletion conditions.
2. Propose retention policies for staging, checkpoints, dedup state, DLQ, and versioned outputs. Explain the **business rationale** and relationship to retries, allowed lateness, and replays.
3. Draw the state machine from `ACTIVE` to `DELETED`, adding paths for deletion failures and legal holds.
4. Using `Clock.fixed`, write tests just before, at, and after `retentionUntil`. Verify held artifacts are excluded.
5. Simulate two cleanup workers claiming the same task. Design leases/CAS and retries so status is never mis-marked.
6. Propose how to verify a versioned output and its backups followed policy while keeping audits free of payloads.

## 11. Pre-Operations Checklist

- [ ] Inventoried intermediate data, state, checkpoints, retries, DLQs, outputs, logs, backups, and replicas.
- [ ] Every group has an owner, purpose, security classification, policy version, start milestone, and purge deadline.
- [ ] Access expiration is distinguished from complete deletion, with status tracking and verification evidence.
- [ ] Window, dedup, and checkpoint TTLs align with allowed lateness, replays, and recovery needs.
- [ ] Deletion rules check legal holds, tenants, and permissions, handling races and retries.
- [ ] Cleanup runs independently, idempotently, throttled, and detects orphan artifacts.
- [ ] Lifecycles address versioning, replicas, backups, restores, and downstream data per contract.
- [ ] Audits/logs omit sensitive payloads; backlogs and deadlines are monitored.
- [ ] Tests cover time boundaries, failures, restarts, holds, and deletion confirmation.

Managing retention for intermediate data and outputs is part of **secure pipeline design**, not just disk housekeeping. When retention aligns with purpose, processing state, business time, and recovery requirements, systems curb lingering copies while preserving the correctness of normalization, filtering, joining, aggregation, and data publication.
