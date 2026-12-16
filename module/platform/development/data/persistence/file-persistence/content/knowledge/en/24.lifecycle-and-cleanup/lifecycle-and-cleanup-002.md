# Designing Retention Policies and Deletion Conditions

A durable data store needs to do more than write and read records. It must also know which data to keep, how long to keep it, when it becomes eligible for deletion, and how to prove deletion is complete. If deletion is driven solely by file age or disk usage, an application may accidentally remove data that is still referenced, violate a legal hold, break recovery capability, or allow deleted data to reappear after restoring a backup.

Retention and cleanup policies must be designed as part of the storage protocol. Policies must specify the time source, data scope, retention conditions, deletion conditions, waiting periods, tombstone recording, deletion order across copies, and error retry behavior. Deletion must be explainable, auditable, and safely repeatable.

This lesson builds an end-to-end workflow from data classification to physical purge for file-based stores in Java. Examples focus on application-managed files/records; the same principles apply to segments, snapshots, indexes, journals, and object stores.

## 1. Distinguishing Retention, Expiration, and Deletion

These three concepts are often conflated but have distinct meanings:

| Concept | Meaning |
|---|---|
| Retention | The duration or condition for which data must be kept |
| Expiration | The point at which data is no longer permitted for active use or expires per policy |
| Deletion | The process of removing data from the system, potentially including soft delete, purge, replicas, and backups |

A record may have expired yet not be purged because it is under a legal hold, referenced by a reader, or waiting out a grace period. Conversely, a record may be soft-deleted immediately upon user request, while its bytes are retained during a recovery window.

Do not treat hiding a record from an API as physical deletion. Nor should deleting the source file be treated as complete if indexes, snapshots, backups, or replicas still retain the content.

## 2. Identifying Retention Targets and Scope

Before setting deadlines, determine precisely which objects a policy governs:

- Business records.
- Payload files or blobs.
- Segments containing multiple records.
- Journals/WAL and checkpoints.
- Derived rebuildable indexes.
- Snapshots or generations.
- Temporary files and incomplete uploads.
- Backups, replicas, and exports.
- Operational logs and audit records.

A single segment file may contain records belonging to multiple tenants or having different retention periods. An entire segment cannot be deleted just because one record has expired. Compaction may be required to produce a new segment containing only still-valid records, followed by publishing the new generation and reclaiming the old segment according to leases.

Distinguish authoritative data from derived data. Indexes and caches can usually be rebuilt from authoritative sources; journals may need to be kept until a safe checkpoint; audit records may have longer retention than business records. Do not apply a single TTL across an entire directory.

## 3. Classifying Data Before Setting Deadlines

Create a data inventory with minimum attributes:

| Attribute | Question |
|---|---|
| Data class | Is this a record, blob, journal, index, backup, or log? |
| Owner | Which component or tenant is responsible? |
| Purpose | What business function uses this data? |
| Created time | Is the creation timestamp trustworthy? |
| Retention basis | Is duration measured from creation, transaction completion, or another event? |
| Retain until | What is the earliest time deletion may be considered? |
| Hold | Is there a legal hold, investigation hold, or operational pin? |
| References | Do any records, indexes, snapshots, or jobs still point to it? |
| Replicas | Where do copies or backups exist? |
| Deletion method | Soft delete, tombstone, compaction, or purge? |
| Audit | How long must deletion evidence be kept? |

Example categories:

| Data group | Usable retention basis | Cleanup |
|---|---|---|
| Incomplete temporary upload | Upload session creation time | Delete after timeout and lease check |
| Rebuildable cache | Creation time or last verification time | Evict by quota/TTL |
| Closed business record | Closure or relationship end time | Soft delete then purge per policy |
| Journal | Checkpoint/transaction already snapshotted | Truncate or archive when recovery no longer needs it |
| Derived index | Verified source generation | Rebuild then swap generation |
| Backup | Creation date and retention tier | Expire per backup policy and holds |
| Audit trail | Recorded event time | Separate append-only retention |

Actual durations must be determined by business, security, and operations owners based on applicable requirements. Storage engineers must implement the approved policy accurately and document the policy source; never infer legal retention durations from data class names.

## 4. Choosing the Baseline Timestamp

Not every timestamp is appropriate for calculating retention:

- Created time: suitable for data kept based on age since creation.
- Closed/completed time: suitable for records whose retention clock starts only after a transaction ends.
- Last activity time: suitable for sessions or data expiring on inactivity, provided what counts as activity is explicitly defined.
- Superseded time: suitable for generations or versions that have been replaced.
- Event time: when the business event occurred, which must be distinguished from when the system ingested the event.

Do not use file modification time as the sole source of truth. Copy, restore, antivirus, sync, or operational tools can alter mtime without changing business age. Use metadata stored with the record or controlled manifests.

Timestamps should be stored in UTC in an unambiguous format. If a policy specifies "90 days", define whether that means 90 × 24 hours or 3 calendar months. The two yield different results around short months, DST, and timezones. For calendar-based durations, use defined business dates and timezones; for fixed durations, use UTC instants.

## 5. Versioning Retention Policies

Policies need an ID/version, effective date, data class, and approving owner. Store the applied policy version alongside metadata or deletion requests so you can later explain why a record was considered expired.

When a policy changes, clearly define whether it applies only to new data or also to existing data. Do not automatically shorten retention of old records simply because current configuration changed; retroactive application requires approval, impact assessment, and an audit event. Increasing retention may require keeping data already queued for purge, so workers must read the latest policy version and holds before deleting.

## 6. Computing Deletion Eligibility Time

A simple model:

~~~text
retainUntil = retentionStart + retentionDuration
purgeEligibleAt = max(retainUntil, softDeletedAt) + gracePeriod
~~~

If a record is soft-deleted before retention ends, the payload must still be kept until retention ends; the grace period begins from the later of retainUntil and softDeletedAt. If a record is soft-deleted only after retention ends, the grace period begins from softDeletedAt.

Time, however, is only one condition. Deletion eligibility can be expressed as:

~~~text
purgeEligible(record, now) =
    record.state == PURGE_PENDING
    AND now >= record.purgeEligibleAt
    AND record.legalHold == false
    AND record.operationalPin == false
    AND record.activeReferences == 0
    AND record.activeLeases == 0
    AND record.transactionState is terminal
    AND record.recoveryDependency == false
~~~

In real systems, several conditions must be checked at claim time and re-checked right before purge. Do not rely on a stale eligibility result if a record could be pinned or re-referenced while cleanup is running.

A `Clock` can be used to evaluate eligibility reproducibly in tests:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class RetentionRules {
    record RetentionPolicy(
            String version,
            Duration retention,
            Duration gracePeriod) {
        RetentionPolicy {
            if (version == null || version.isBlank()) {
                throw new IllegalArgumentException("Policy version is required");
            }
            Objects.requireNonNull(retention);
            Objects.requireNonNull(gracePeriod);
            if (retention.isNegative() || gracePeriod.isNegative()) {
                throw new IllegalArgumentException("Durations must not be negative");
            }
        }
    }

    enum CleanupState {
        ACTIVE,
        DELETE_REQUESTED,
        SOFT_DELETED,
        PURGE_PENDING,
        PURGING,
        PURGE_RETRY,
        HELD,
        PURGED
    }

    record CleanupMetadata(
            CleanupState state,
            String policyVersion,
            Instant retentionStart,
            Instant softDeletedAt,
            boolean legalHold,
            boolean operationalPin,
            int activeReferences,
            int activeLeases,
            boolean transactionTerminal,
            boolean recoveryDependency) {}

    static boolean purgeEligible(
            CleanupMetadata metadata,
            RetentionPolicy policy,
            Clock clock) {
        Objects.requireNonNull(metadata);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(clock);
        if (metadata.state() != CleanupState.PURGE_PENDING
                || !policy.version().equals(metadata.policyVersion())
                || metadata.retentionStart() == null
                || metadata.softDeletedAt() == null) {
            return false;
        }
        if (metadata.activeReferences() < 0 || metadata.activeLeases() < 0) {
            throw new IllegalArgumentException("Reference counts must not be negative");
        }

        Instant retainUntil = metadata.retentionStart().plus(policy.retention());
        Instant graceStartsAt = retainUntil.isAfter(metadata.softDeletedAt())
            ? retainUntil : metadata.softDeletedAt();
        Instant purgeAt = graceStartsAt.plus(policy.gracePeriod());

        return !clock.instant().isBefore(purgeAt)
            && !metadata.legalHold()
            && !metadata.operationalPin()
            && metadata.activeReferences() == 0
            && metadata.activeLeases() == 0
            && metadata.transactionTerminal()
            && !metadata.recoveryDependency();
    }
}
~~~

This is an eligibility checker; it does not replace atomic claiming and the final check immediately before purge. In production systems, reference counts must be verified against the authoritative catalog; a stale counter is not enough to authorize deletion.

## 7. Grace Periods and Soft Deletion

A grace period is the waiting window between marking a record for deletion and physically purging it. It is useful to:

- Allow users or operators to recover from accidental actions.
- Wait for in-flight readers, uploads, or transactions to finish.
- Propagate tombstones to indexes and replicas.
- Allow cleanup jobs to retry after failures.
- Decouple business operations from slow deletion I/O.

Soft delete typically records state and timestamp in metadata:

~~~text
ACTIVE
  -> DELETE_REQUESTED
  -> SOFT_DELETED
  -> PURGE_PENDING
  -> PURGING
  -> PURGED
~~~

Do not merely rename a file with a `.deleted` suffix and treat it as deleted. Soft-delete state must be stored durably in metadata or a tombstone so restarts do not revert the record to ACTIVE.

If a record is restored during the grace period, there must be an explicit restore operation checking holds and revisions before transitioning back to a valid state. Do not delete the old tombstone without recording a restore audit event.

## 8. Cleanup State Machine

A state machine helps handle retries and crashes:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETE_REQUESTED: policy or delete request
    DELETE_REQUESTED --> HELD: hold/reference/lease still exists
    HELD --> DELETE_REQUESTED: hold lifted; request re-evaluated
    HELD --> PURGE_PENDING: hold lifted; resume purge checkpoint
    DELETE_REQUESTED --> SOFT_DELETED: request accepted; retention/hold checked
    SOFT_DELETED --> RESTORED: restored within grace period
    RESTORED --> ACTIVE
    SOFT_DELETED --> PURGE_PENDING: purgeEligibleAt reached; dependencies checked
    PURGE_PENDING --> PURGING: worker claim
    PURGING --> PURGED: all purge steps verified
    PURGING --> PURGE_RETRY: retryable error
    PURGE_RETRY --> PURGING: retry after backoff
    PURGING --> HELD: new hold or new dependency
~~~

Because HELD can be entered from multiple states, metadata must store `resumeState` or an equivalent checkpoint. When a hold is lifted, return to DELETE_REQUESTED only if not yet soft-deleted; if already partially purged, resume from PURGE_PENDING/PURGE_RETRY per checkpoint.

States must have clear semantics:

- DELETE_REQUESTED: a request or policy requires deletion; eligibility is not yet confirmed.
- HELD: paused due to a hold or dependency; record reason and hold placer.
- SOFT_DELETED: no longer served on normal read paths.
- PURGE_PENDING: grace period has elapsed and ready to be claimed by a worker.
- PURGING: a worker is executing deletion steps under a lease.
- PURGE_RETRY: an error occurred; checkpoint preserved to resume.
- PURGED: primary content has been deleted per policy scope; this state does not by itself assert all backups have expired.

Do not delete metadata immediately when deleting payload. Keep tombstones or audit records long enough to prevent old data from being re-introduced via backups, replicas, or late retries.

If a hold is placed after some purge steps have already completed, the HELD state must retain the checkpoint and mark the partially deleted scope. Once the hold is lifted, the worker re-verifies dependencies and resumes from the checkpoint; do not transition the record back to ACTIVE or assume already deleted bytes can be restored.

## 9. Legal Hold and Operational Pin

A legal hold prevents deletion regardless of whether the retention timer has expired. Operational pins may be used when:

- Investigating an incident.
- A migration or export is using the data.
- Snapshots/recovery need to retain an old generation.
- A job is reading a long-lived blob.
- A transaction has not completed.

Holds must have an owner, reason, scope, creation timestamp, and release event. Do not rely on an unattributed boolean if the system requires auditing. Multiple holds may coexist; releasing one hold must not release remaining holds.

Eligibility must check holds at both claim time and purge time. If a hold is created after a worker claims the item but before payload deletion, the worker must stop before irreversible actions.

## 10. References and Dependencies

A file must not be deleted solely because its age exceeds retention if dependencies remain:

- Index entries pointing to segments/offsets.
- Manifests or CURRENT pointers pointing to a generation.
- Business records pointing to a blob.
- Backup catalogs needing the file as a restore source.
- Snapshots held by a reader lease.
- Unfinished transactions or compaction jobs.

Determine which relationships are authoritative. If reference counts can drift due to crashes or bugs, verify against the catalog/manifest or run a reconciliation job before purging.

For multi-record segments, expired records can be marked in the index and compacted into a new generation. Delete the old segment only after the new generation is published, validated, and free of reader leases. Do not delete bytes directly from the middle of a file if the format relies on offsets or indexes.

## 11. Tombstones Prevent Data Resurrection

Suppose record X was deleted at generation 19. A generation 18 backup still contains X. If that backup is restored without applying deletion tombstones newer than generation 18, record X can reappear.

A tombstone is durable evidence that a key or version was deleted:

~~~text
key = customer/42/document/7
deletedAt = 2026-12-09T04:00:00Z
deleteRevision = 19
reason = RETENTION_EXPIRED
~~~

When restoring or replaying backups, the system applies tombstones with revisions newer than the older data. Compact tombstones only when all backups, replicas, exports, and consumers capable of carrying older data have expired or are proven unable to re-introduce it.

Tombstones do not need to retain payload. They keep the key/version, revision, timestamp, and minimal deletion evidence per policy.

## 12. Deletion Order Across Data Layers

A purge procedure may consist of:

1. Mark the record no longer servable.
2. Write a durable tombstone.
3. Remove references from the catalog/index or publish a new index generation.
4. Wait for reader leases, transactions, and snapshots to have no remaining dependencies.
5. Delete payload/segments or mark for compaction.
6. Delete derived rebuildable copies.
7. Schedule replica and backup processing under their separate policies.
8. Record an audit event detailing results, errors, and incomplete scope.

Exact order depends on the storage protocol. Do not delete payload before persisting a durable tombstone if a restore could bring back old payload without knowing it was deleted.

## 13. Backups and Replicas Have Separate Retention

Deleting a record from the active store does not automatically mean it disappears from every backup. Backups typically retain by snapshot rather than per record. A deletion request may only take effect in backups when old snapshots expire or when backups are rewritten under a dedicated workflow.

Policies must state clearly:

- Which backups might contain deleted data?
- What is the maximum backup retention period?
- Are there immutable/WORM retentions or legal holds?
- During restore, where are tombstones replayed from?
- Is selective purge or crypto-erasure required?
- Who confirms deletion on replicas and exports?

Do not promise that purging an active file immediately erases all copies if backup retention does not support it. Report status per layer: active store, replicas, backups, caches, exports, and audit. For crypto-erasure, you must prove the key is scoped exclusively to that data and no decryptable key copies remain; deleting a shared key is not selective erasure.

## 14. Cleaning Up Journals and Checkpoints

Journals must not be deleted simply because files are old. A journal segment can only be archived or reclaimed when:

- All transactions in the segment have been processed per the recovery protocol.
- A new checkpoint has been forced and verified.
- No open transactions still reference log sequences in the segment.
- Required snapshots/backups have been confirmed.
- Recovery can start from the retained checkpoint.
- No readers or replication consumers still need to replay that segment.

Determine the safe truncation LSN via protocol, not mtime or filenames. With multiple replicas/consumers, the safe point usually depends on the slowest consumer required to be maintained.

## 15. Cleaning Up Indexes and Caches

Indexes and caches are typically derived data yet may still be in use by readers:

- Mark the old generation as retired.
- Publish the new index generation.
- Retain the old index for reader leases.
- Reclaim only after leases expire and rebuild from a verified source is possible.
- Record checksum/generation of the new index so recovery does not use the wrong one.

Caches can use TTL or quota eviction, but eviction must never delete the authoritative source. If a cache holds unflushed dirty writes, it is no longer a pure cache and must follow the durability protocol.

## 16. Temporary Files and Incomplete Uploads

Temporary files need their own namespace and explicit lifecycle:

~~~text
store/
  staging/
    upload-<id>.part
  active/
  quarantine/
  trash/
~~~

Do not delete staging files based solely on age while an upload session is active. Use upload state, leases, or heartbeats with timeouts. When a process dies, cleanup may claim the file only after the lease expires.

Before deleting:

- Verify no session owns the file.
- Verify the file has not been published into a manifest.
- Verify no transaction is currently committing.
- Use a grace period to accommodate client timeouts/retries.
- Record audit entries if the file has sensitive payloads or large size.

If an upload finished but DB/catalog publish status is unclear, re-read state by idempotency key before deleting. Do not delete an object merely because a client timed out.

## 17. Safe File Cleanup in Java

Cleanup must be confined within the managed root. Never concatenate user-supplied filenames directly onto paths and invoke delete. Normalize paths, reject paths escaping the root, do not follow symlinks, and validate file types.

Example deleting a policy-selected candidate file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

final class ManagedFileDeletion {
    static boolean deleteManagedFile(Path configuredRoot, Path relativePath)
            throws IOException {
        Path root = configuredRoot.toRealPath();
        if (relativePath.isAbsolute() || relativePath.getRoot() != null) {
            throw new IOException("Relative path is required");
        }
        for (Path part : relativePath) {
            if (part.toString().equals("..")) {
                throw new IOException("Parent traversal is not allowed");
            }
        }
        Path candidate = root.resolve(relativePath).normalize();

        if (!candidate.startsWith(root) || candidate.equals(root)) {
            throw new IOException("Candidate is outside the managed root");
        }

        Path parent = candidate.getParent();
        if (parent == null) {
            throw new IOException("Candidate parent escapes the managed root");
        }

        Path current = root;
        for (Path part : root.relativize(parent)) {
            current = current.resolve(part);
            BasicFileAttributes parentAttrs;
            try {
                parentAttrs = Files.readAttributes(
                    current,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);
            } catch (NoSuchFileException missingParent) {
                return false;
            }
            if (!parentAttrs.isDirectory() || parentAttrs.isSymbolicLink()) {
                throw new IOException("Parent must be a managed directory without symlinks");
            }
        }
        if (!parent.toRealPath().startsWith(root)) {
            throw new IOException("Candidate parent escapes the managed root");
        }

        BasicFileAttributes attrs;
        try {
            attrs = Files.readAttributes(
                candidate,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
        } catch (NoSuchFileException alreadyAbsent) {
            return false;
        }
        if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
            throw new IOException("Only managed regular files may be deleted");
        }

        return Files.deleteIfExists(candidate);
    }
}
~~~

This is a basic check example, not an absolute barrier against all races. If an untrusted actor can swap directory entries between check and delete, TOCTOU remains. Restrict write permissions to the managed root, synchronize cleanup with locks/leases, and prefer relative operations via `SecureDirectoryStream` when supported by the provider. Do not follow symlinks during recursive walks; delete a symlink itself as an entry only if policy permits, never follow its target.

Do not accept arbitrary absolute paths from records and delete them. Store relative IDs or object keys conforming to a validated grammar, and resolve them inside a fixed root.

## 18. Deleting Directories and File Trees

To delete a file tree, walk from leaves up to parents without following symbolic links:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class ManagedTreeDeletion {
    static void deleteTreeWithoutFollowingLinks(Path tree) throws IOException {
        Files.walkFileTree(tree, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
~~~

The function above only illustrates a visitor that does not follow links by default. Before calling it, the caller must verify the tree sits under the managed root, is exclusively claimed, and contains no active files. In production, handle entry limits, partial errors, auditing, and retries. Do not invoke this function with paths taken directly from user input.

If cleanup runs on a directory with other active writers, files may be recreated during the walk. Use a quarantine directory separated from the active namespace or lock/lease protection over the entire tree before purging.

## 19. Quarantining Before Purge

For file stores, candidates can be moved to quarantine before deletion:

1. Claim the candidate using a lock/lease.
2. Re-check eligibility and references.
3. Persist a durable tombstone or `DELETE_PENDING` state.
4. Atomically move the file to a quarantine directory on the same filesystem.
5. Force the file/directory per the durability contract.
6. Retain for a brief grace period for rollback or inspection.
7. Purge the file in quarantine.
8. Record the `PURGED` state.

Atomic moves are not guaranteed cross-filesystem. If source and quarantine are on different filesystems, the move may fail or copy/delete; do not assume that is atomic. When preserving atomicity/durability, use the same filesystem and test `ATOMIC_MOVE` on the real provider.

Quarantine does not replace tombstones. After a restore, old files may be brought back from backups; tombstones are still required to prevent accidental resurrection.

## 20. Repeatable Cleanup Workers

Workers should process in small batches:

~~~text
for each candidate:
    claim candidate with lease
    re-read current metadata
    if hold/reference/lease exists:
        release claim and record HELD
        continue
    persist DELETE_PENDING or tombstone
    perform one idempotent purge step
    persist checkpoint
    retry transient failures with backoff
    release claim
~~~

Every step must be crash-resilient:

- Crash before tombstone: record stays active; job can re-evaluate.
- Crash after tombstone before payload delete: retry continues deletion.
- Crash after payload delete before status update: `deleteIfExists` or HEAD/checksum confirms payload absence, then proceeds.
- Crash after index delete before segment delete: reconciliation finishes the rest.

Do not hold a giant transaction/lock across millions of files. Claim per record, segment, or partition, set lease timeouts, bound batch sizes, and checkpoint after each durable unit.

## 21. Idempotency and Retries

Cleanup must be idempotent: running twice must not corrupt state or delete newer data. To achieve this:

- Every deletion request has a unique ID.
- Bind deletion requests to a specific record revision or generation.
- Never reuse keys for new objects.
- Verify revision before purge.
- Checkpoint per artifact.
- Classify transient vs. permanent errors.
- Use exponential backoff with jitter and retry limits.
- Keep permanent failures in quarantine/dead-letter for operator intervention.

If filenames are reused, an old cleanup job can mistakenly delete a newly created file at the same pathname. Use generations/UUIDs or content-addressed names, and check file identity/revision before deleting.

## 22. Coordinating Multiple Cleanup Workers

Multiple workers may observe the same candidate. Use atomic claiming:

- Database: update state via compare-and-set on revision.
- File store: stable lock files or atomic claim marker creation via `CREATE_NEW`.
- Object store: conditional writes via ETag/version if supported by the provider.

Claims need an owner ID, lease expiry, and a monotonically increasing fencing token/revision. An old worker whose lease has expired must not continue deleting after a new worker takes the claim. Before every destructive operation, verify the current fencing token.

File locks are typically advisory and filesystem-dependent. If multiple hosts run cleanup over NFS/SMB, test lock/lease semantics; if safety cannot be proven, run a single cleanup coordinator or use a database for claiming.

## 23. Quota Management and Space-Pressure Cleanup

Retention is a policy about which data must be kept; quota eviction is a policy for handling resource exhaustion. Never delete legally or contractually required data merely because a volume is nearly full.

When storage crosses thresholds:

1. Alert early based on free bytes, inodes, and growth rate.
2. Pause or throttle workloads generating unnecessary temporary data.
3. Evict caches/rebuildable data per policy.
4. Archive or compact eligible data.
5. Expand volumes or tier storage if needed.
6. Purge business data only when retention eligibility is satisfied.

Separate warning thresholds, throttling thresholds, and emergency thresholds. If cleanup starts only once a volume is already full, cleanup itself may lack enough free space to create temp files, manifests, or compaction outputs.

## 24. Deletion Audit Trail

A deletion event should record:

- Deletion request ID.
- Data class and appropriately masked record/object ID.
- Applied policy/version.
- Retention basis and retain-until.
- Requesting user or service.
- Hold/reference check results.
- Soft-delete, quarantine, and purge timestamps.
- Processed artifact/replica/backup scope.
- Outcome, errors, and retry count.
- Worker ID and correlation ID.

Audit logs should be append-only or protected against modification/deletion by the cleanup worker itself. Do not log sensitive payloads merely to prove they were deleted.

## 25. Metrics and Alerts

Track:

| Metric | Purpose |
|---|---|
| eligible_candidates | Count of eligible candidates |
| held_candidates | Count of candidates held by holds/references/leases |
| delete_queue_age | Age of the oldest pending request |
| purge_success_total | Count of successfully purged artifacts |
| purge_failure_total | Count of purge failures by type |
| purge_retry_total | Retry count |
| bytes_reclaimed | Bytes reclaimed |
| quarantine_bytes | Bytes awaiting purge |
| tombstone_lag | Lag synchronizing tombstones to consumers |
| backup_expiry_lag | Lag until old backups expire |

Do not measure deleted file counts alone. A job might report success yet fail to free physical space because files are still held by snapshots, hard links, replicas, or open handles. Measure logical bytes, physical bytes, and backlogs.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting by mtime | Mistakenly deletes restored/copied files or retains for wrong duration | Use sourced retention metadata |
| Checking file age only | Ignores legal holds and references | Evaluate the full eligibility predicate |
| Deleting payload before tombstone | Restores can resurrect deleted data | Persist tombstone before purge |
| Deleting record metadata immediately | Loses evidence and breaks retries | Retain tombstones/audit |
| Deleting a segment with live records | Loses more records than intended | Compaction and generation publishing |
| Recursive delete on user path | Path traversal or symlink escape | Root containment, no-follow, and restricted permissions |
| No lease/claim | Two workers delete same artifact or race with readers | Atomic claiming and fencing |
| One-shot cleanup | Mid-run crashes leave unclear state | Idempotent state machine and retries |
| Assuming backups deleted with active store | Fails retention/erasure requirements | Separate backup policies and restore tombstones |
| Cleaning up only when disk is full | No headroom left for compaction | Early alerts and proactive quota cleanup |

## 27. Testing Retention and Deletion

Tests should cover:

| Scenario | Expected result |
|---|---|
| Record before retainUntil | Not eligible for deletion |
| Expired record under legal hold | Transitions to HELD, not purged |
| Expired record with remaining references | Not purged |
| Active reader lease | Cleanup waits or retries |
| Hold placed after worker claim | Worker stops before purge |
| Crash after tombstone | Retry deletes payload, does not revert to ACTIVE |
| Crash after payload delete before status update | Retry confirms payload absence and completes |
| Restore old backup | Tombstones prevent deleted records from resurrecting |
| Symlink pointing outside root | Cleanup does not follow target |
| Relative path containing .. | Rejected |
| File swapped between check and delete | Locks/permissions/SecureDirectoryStream block races per threat model |
| Two workers claim same candidate | Only one holds a valid fencing token |
| Object store timeout after delete | Retry checks version/state before concluding |
| Backup still within retention | Reports active purge complete while backup scope remains pending |
| Volume nearly full | Cleanup prioritizes eligible caches/temps and preserves headroom |

Test time progression with a controllable clock instead of long sleeps. Test timezones, DST, short months, and missing/null timestamps. Integration tests must run against real filesystem and object store adapters to verify locking, renaming, deletion, and consistency.

## 28. Checklist Before Enabling Production Cleanup

- Does each data class have an owner, purpose, and retention basis?
- Are timestamp sources trustworthy with explicit timezones?
- Does the policy distinguish retention, expiration, soft delete, and purge?
- Do legal holds and operational pins have owners and audits?
- Does eligibility check references, leases, transactions, and recovery dependencies?
- Is the grace period aligned with restore needs?
- Are tombstones persisted durably before purge?
- Do backups, replicas, exports, and audits have separate policies?
- Are journals reclaimed only after safe checkpoints/LSNs?
- Are cleanup paths confined within the managed root without following symlinks?
- Do claims/leases/fencing prevent stale or duplicate workers?
- Are retries idempotent with dead-letter handling for permanent errors?
- Are dry-run, rate limits, batch sizes, and an emergency stop available?
- Do audits and metrics distinguish the active store from backups/replicas?
- Have crashes at every step and old backup restores been tested?

## 29. Dry-Run and Policy Rollout

Do not enable full purge immediately after writing a policy. Roll out in stages:

1. **Inventory-only:** list candidates and reasons only; modify no metadata or files.
2. **Dry-run:** evaluate eligibility, projected reclaimed space, holds/references, and exceptions.
3. **Review:** owners verify data classes, retention bases, grace periods, and unusual candidate counts.
4. **Canary:** run on a single tenant/partition or controlled file subset.
5. **Soft-delete:** enable state transitions without purging payloads.
6. **Limited purge:** enable purge with small batches, rate limits, and emergency stop.
7. **Expand:** gradually widen scope after metrics, audits, and restore tests pass.

Dry-run must use the same predicate as production cleanup without acquiring long-lived claims, renaming, writing tombstones, or deleting. Reports should record policy version, evaluation time, candidate counts by state, projected bytes, held counts, and ineligibility reasons.

If candidate counts spike unexpectedly, timestamps are missing, reference counts go negative, or purge error rates exceed thresholds, automatically halt the job and require operator review. Never automatically relax retention just to free disk space.

## Conclusion

Retention policies must start from data classes, owners, purposes, and trustworthy timestamps. A record becomes eligible for deletion only when retention and grace periods have elapsed and no legal holds, references, leases, transactions, or recovery dependencies remain. Persist tombstones durably before purging so data cannot resurrect after restores; manage backups and replicas under independent policies; use state machines, claiming/fencing, and idempotent retries so cleanup survives crashes. On filesystems, confine all operations to the managed root, never follow symlinks, and guard against races between checks and deletions. Monitor backlogs, reclaimed bytes, and unexpired backup scope. Proper deletion is an ordered, evidence-backed workflow—not a delete command driven by file age.
