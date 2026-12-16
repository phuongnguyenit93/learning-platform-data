# Writing Investigation and Verification Guidelines Before Re-enabling Writes

When a file store fails, re-enabling writes too early can turn a recoverable incident into irreversible data loss. A stale writer still running, an inconsistent manifest, a missing WAL segment, a read-only volume, or exhausted space can cause the very next write to corrupt state further. Therefore, the decision to permit writes again must rely on technical evidence and an accountable process—never solely on a process restarting or a green health check.

Investigation guidelines must answer: what happened, which writers still hold write access, which data committed, which recovery point is valid, how far integrity has been verified, which dependencies are missing, and what conditions must pass before opening the writer. Until sufficient evidence is gathered, keep the system in a read-only or fenced state, preserve relevant logs and files, execute non-destructive checks, and recover on staging/clones prior to cutover.

This lesson belongs to module **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based data persistence in Java via `Path`, `Files`, record formats, and directory organization. Operational investigation must connect atomic writes, `fsync`/`force`, inter-process locks, integrity controls, crash recovery, backups, and testing to prevent enabling writes while a store is unsafe.

After this lesson, learners will be able to:

- Establish an incident timeline and preserve evidence before altering data.
- Fence old writers and prevent split-brain before recovery.
- Classify filesystem, capacity, permission, lock, corruption, and format errors.
- Inspect a store in read-only mode without accidentally mutating data.
- Verify `CURRENT`, manifests, generations, checksums, checkpoints, and WALs.
- Distinguish committed data from temporary files or undetermined states.
- Recover on staging/clones and verify invariants before cutover.
- Enforce readiness gates, canaries, and rollback criteria before enabling writes.
- Maintain an audit trail for decisions to reopen writers.
- Use Java instrumentation and runbooks for repeatable investigations.

## 1. First principle: preserve current state and block writes

When a storage error is detected, the top priority is preventing operations that could modify or overwrite evidence:

- Switch the service into read-only/degraded mode if designed for it.
- Stop or fence writers per operational procedure.
- Block schedulers, compactors, cleanup jobs, and migration jobs that could modify files.
- Never delete `.tmp` files, WALs, snapshots, or manifests simply because they look old.
- Never run repair tools on original data before capturing a safe copy.
- Record timestamps, operators, commands, and results.

API-layer read-only flags are insufficient if another process can still open files for writing. Identify every writer: JVMs, background workers, cron/batch jobs, admin processes, promoted replicas, and external tools.

If you cannot prove all old writers have stopped or been fenced, you must not start a new writer.

## 2. Distinguishing containment, investigation, recovery, and reopen

An incident workflow has four stages:

| Stage | Goal | Key actions |
| --- | --- | --- |
| Containment | Halt ongoing damage | Fence writers, enforce read-only, block cleanup |
| Investigation | Collect evidence and determine state | Inspect logs, filesystem, manifests, WALs, checksums |
| Recovery | Produce a verifiable valid state | Restore/replay on staging, validate, prepare cutover |
| Reopen | Re-enable writes safely | New fencing token, canary, ramp traffic, monitor |

Never equate “process restarted” with “store recovered”. A process can start while data remains inconsistent or an old writer stays active.

## 3. Determining incident scope and severity

Gather initial facts:

- Store ID, volume/mount, and root directory.
- Host, container/pod, JVM, and application version.
- Time of first error, detection time, and containment time.
- Affected APIs or jobs.
- Whether errors occurred on read, write, force, close, rename, lock, or delete.
- Affected tenants, records, or generations if determinable.
- Any nearby power loss, restarts, deployments, ACL changes, volume resizes, or failovers.

Classify impact: write-only outage, unreadable data, confirmed corruption, missing recovery point, or suspected split-brain. Classifications may evolve as new evidence emerges; do not assert root causes prematurely.

## 4. Building an incident timeline

Record the timeline in UTC or a single unified time source:

| Milestone | Event to record |
| --- | --- |
| T0 | Last confirmed committed transaction/write |
| T1 | First I/O error or first anomalous metric |
| T2 | Alert detected |
| T3 | Writer transitioned to read-only/fenced |
| T4 | Snapshots/evidence preserved |
| T5 | Recovery point identified |
| T6 | Staging restore/replay completed |
| T7 | Integrity and business invariants verified |
| T8 | Canary and reopen decision |

Distinguish timestamps from application logs, OS logs, and storage; clocks across hosts can drift. Use sequences/LSNs/generations to establish data ordering, and timestamps to correlate events.

## 5. Preserving evidence before deep investigation

Evidence may include:

- Application logs and audit logs.
- OS/system event logs.
- Exception chains, stack traces, and operation IDs.
- File listings, sizes, timestamps, and file attributes.
- `CURRENT`, manifests, checkpoints, and WAL metadata.
- Backup catalogs and checksums.
- Lock/lease metadata and writer identities.
- Mount, quota, ACL, and volume configurations.

Store evidence copies independently from the failing volume. Record checksums for copies and enforce access controls. Do not edit original logs or rename files on the volume under investigation without understanding the impact of doing so.

If possible, take a snapshot/storage-level copy via a verified procedure. An inconsistent snapshot or copying while a writer remains active can capture a mixed state; document the capture method and evidence limitations clearly.

## 6. Fencing old writers and preventing split-brain

Before letting a new writer run, prove old writers can no longer commit:

- Stop old processes or revoke write permissions.
- Confirm background schedulers/workers have stopped.
- Inspect replica promotions and leader elections.
- Revoke leases or invalidate old epochs.
- Use monotonically increasing fencing tokens/epochs if supported by the store.
- Block admin tools or batch jobs with direct write access.

An old process paused by network/GC issues can wake up after an operator starts a new writer. Checking process lists on a single host does not exclude writers on other hosts.

Fencing tokens must be enforced at commit boundaries. Any writer carrying a stale epoch must be rejected when publishing records/manifests, even if it is still running and holds open file handles.

## 7. Never delete lock files to clear stuck locks

When encountering an old lock file, do not delete it immediately. Another process may still hold a handle to that exact file; deleting and recreating a file with the same name can let two processes lock two separate underlying objects.

Investigate:

- Which process/host holds the lock.
- Whether the lock is an OS-level `FileLock` or a metadata lease.
- Whether the lock tracks owner ID, heartbeat, and expiry.
- Whether the process is still alive or paused.
- Whether the filesystem supports the assumed lock semantics.
- Whether a stale lease resulted from a crash or network partition.

Revoke leases only through a fenced protocol backed by proof that the old owner can no longer commit. Never infer “the lock file exists, so the process is alive” or “the timestamp is old, so the lock is definitely stale”.

## 8. Inspecting filesystems and volumes non-destructively

Before reading deep data, verify the environment:

- Does the root path point to the expected volume/store?
- Is the volume mounted with the expected filesystem type?
- Was the mount switched to read-only?
- Are free bytes, usable space, inode/metadata capacity, and quotas sufficient?
- Did ACLs/ownership/mode change?
- Were there I/O errors, device resets, disconnects, or network timeouts?
- Do `FileStore`/provider and mount options differ from the prior deployment?

Favor read-only metadata APIs and approved monitoring tools. Never run filesystem repair commands, remount read-write, format, run `fsck` repair, or delete files to “see if it works now” on the original volume during investigation.

## 9. Classifying filesystem errors

| Category | Symptoms | Investigation path |
| --- | --- | --- |
| Missing path | `NoSuchFileException` | Check parents, mounts, renames, and cleanup |
| Permission | `AccessDeniedException` | Owner, ACLs, service account, mount policy |
| Capacity | `ENOSPC`/`EDQUOT` or equivalent `IOException` | Blocks, inodes, quotas, temp volume |
| I/O failure | `IOException`, device/network errors | OS logs, device, remote server |
| Lock conflict | `OverlappingFileLockException` or timeout | Owner, protocol, process/host |
| Atomic move unsupported | `AtomicMoveNotSupportedException` | Source/target `FileStore`, provider |
| Corruption | Checksum/framing mismatch | Preserve files, identify generation and backups |
| Format mismatch | Unsupported version/class/codec | Runtime/schema compatibility |

Do not classify solely by message strings. Record exception type, cause chain, operation, sanitized path, and environment.

## 10. Checking capacity and permissions before considering recovery

A store may still be readable yet unable to accept writes because the volume is full or mounted read-only. Do not enable writes only to discover afterward that:

- Temporary files cannot be created.
- WALs cannot be appended or forced.
- New manifests cannot be published.
- Directory metadata cannot be updated.
- The service account's quota is exhausted.

Check capacity across all `FileStore`s used by staging, active data, WAL, backups, and temp. `FileStore.getUsableSpace()` is a point-in-time observation, not a reservation.

If capacity errors remain unresolved, stay read-only. Never delete WALs or old snapshots to free space before verifying dependencies and retention.

## 11. Reading metadata in a safe order

For a manifest/generation-based file store, inspection order should be:

1. Verify store ID and format header.
2. Read `CURRENT`/pointer in read-only mode.
3. Verify the manifest referenced by `CURRENT`.
4. Verify generation and file paths stay inside the store root.
5. Check sizes, checksums, and format versions.
6. Identify the checkpoint/applied sequence.
7. Identify required WAL ranges and continuity.
8. Verify dependencies such as indexes, schemas, and encryption keys.

Never auto-create default `CURRENT` or manifests when missing. Missing metadata can be evidence of an interrupted publish; recovery protocols are required to determine the valid generation.

## 12. Distinguishing committed, prepared, and orphan files

A directory may contain:

- Generation files referenced by the active manifest.
- Staging files being prepared by a writer.
- Files forced but not yet published.
- Orphan files left after a crash.
- Retired files still pinned by readers or backup dependencies.
- Quarantined files awaiting cleanup.

Never delete a file solely because it is absent from `CURRENT`. Old manifests, backup catalogs, WALs, or reader leases may still depend on it.

Build an inventory listing file ID, generation, size, checksum, reference status, and metadata source. If status cannot be determined, mark it `UNKNOWN` and preserve the file.

## 13. Verifying manifests and CURRENT

Verify:

- `CURRENT` has valid format, sequence, and checksum.
- The manifest matches the store ID and expected version.
- All files referenced by the manifest exist.
- Sizes and checksums match metadata.
- No path traversal or out-of-policy symlinks exist.
- The generation was published according to the commit protocol.
- The manifest does not point to incomplete staging files.

If `CURRENT` is corrupted, never pick the manifest with the newest timestamp. Use journals/commit records and recovery rules to locate a valid commit point. Timestamps can lie due to clock skew or file copies.

## 14. Verifying WALs and recovery points

To determine a recovery point:

- Locate the latest valid checkpoint/snapshot.
- Verify the checkpoint's sequence/LSN.
- Verify the WAL starts at the exact next sequence.
- Verify segment IDs and contiguous ordering.
- Verify checksums per segment or block.
- Locate the last replayable commit record.
- Check archive/replication lag and gaps.

Existing WAL files do not guarantee all segments are valid. Truncated segments or checksum mismatches may force recovery back to an earlier checkpoint.

Record the chosen recovery point and estimated actual RPO. Never claim RPO was met without verifying continuity and replayability.

## 15. Checking checksums and framing

Checksums detect byte modifications, while framing defines record boundaries. During investigation:

- Verify headers/magic bytes and format versions.
- Verify lengths are non-negative and within bounds.
- Verify checksums per block/record/file.
- Detect records truncated mid-frame.
- Verify sequences advance per protocol.
- Distinguish corruption from unsupported schema versions.

Checksums do not prove file provenance if checksums stored beside the file can also be altered. For backups from external sources, verify manifests or signatures anchored to an independent trust root.

## 16. Verifying business-logic invariants

Files with valid checksums can still contain logically invalid data. Verify appropriate invariants:

- Unique record IDs within required scopes.
- Non-duplicate and contiguous sequence/transaction IDs.
- Valid referential integrity among records.
- Reconciled totals/counts match.
- Transaction states are not stuck in unexpected intermediate states.
- Indexes point to existing records.
- Checkpoints do not advance past verified logs.

Without defined invariants, you cannot conclude a store is safe for writes merely because a parser read through the files cleanly.

## 17. Do not modify original data during investigation

The following actions can destroy evidence:

- Deleting temporary files or WALs.
- Running compaction/merging.
- Rewriting manifests.
- Creating empty placeholder files for missing files.
- Running in-place migrations.
- Rebuilding indexes over old indexes.
- Running repair tools without a backup copy.

Record findings in an incident record or separate evidence store. If testing fixes, clone data to staging and log the exact tool, version, and parameters used.

## 18. Recovering on staging or clones

Safe recovery workflow:

1. Select backup/snapshot and WAL range based on evidence.
2. Provision an isolated staging volume.
3. Restore copies into staging.
4. Replay WALs in order per protocol.
5. Verify checksums, schemas, manifests, and invariants.
6. Run read smoke tests.
7. Execute controlled test transactions on staging.
8. Measure duration and record the actual recovery point.
9. Capture evidence of the results.

Never promote staging to active until a formal cutover decision is made. Retain originals per retention/incident policy for comparison or alternative recovery attempts.

## 19. Checking dependencies before cutover

A store may depend on:

- JDK/runtime and application versions.
- Schemas/codecs/serializers.
- Encryption keys and key-encryption keys.
- Backup catalogs and credentials.
- Indexes or dictionaries.
- WAL archives and checkpoint metadata.
- Filesystem mounts, quotas, and service account permissions.
- Network, DNS, or remote storage.

Without keys, encrypted backups cannot be decrypted. If a new runtime cannot read an old format, a byte-level restore is not enough to open the service. Dependencies must be verified in staging.

## 20. Distinguishing repair, restore, and forward recovery

| Option | When to use | Risks to evaluate |
| --- | --- | --- |
| In-place repair | Supported tool available and preserved copy exists | Can alter evidence or drop records |
| Backup restore | Source files lost/corrupted or untrustworthy | Data loss after recovery point |
| Restore + WAL replay | Need recovery newer than snapshot | Log gaps, ordering errors, non-idempotent replay |
| Rebuild derived index | Source records remain valid | Rebuilt index may miss invariants if source is incomplete |
| Forward recovery | Valid logs/replicas exist to advance state | Duplicate side effects if protocol is non-idempotent |

Choose based on evidence, RPO/RTO, and business impact. Never run multiple repair approaches on the same original copy, making it impossible to tell which result is authoritative.

## 21. Deciding recovery point and potential data loss

Explicitly document:

- Incident time.
- Latest verified recovery point.
- Checkpoint sequence.
- Replayed WAL/archive range.
- Missing or invalid segments.
- Last transaction confirmed committed.
- Transactions requiring business reconciliation or re-entry.
- Actual RPO and confidence level of the calculation.

If acknowledged transactions fall after the recovery point, invoke business reconciliation procedures. Never reconstruct transactions by guessing from application logs without idempotency keys and commit proof.

## 22. Checking the writer gate before opening

The writer gate should expose explicit states:

    CLOSED / FENCED
       |
       v
    INVESTIGATION
       |
       v
    RECOVERY_VALIDATED
       |
       v
    CANARY
       |
       v
    OPEN

Every state transition requires an actor, timestamp, incident ID, and evidence. `OPEN` must never be the default state upon process restart.

The gate must apply across every write path: APIs, background workers, schedulers, batch imports, admin tools, and external processes. A boolean flag inside one JVM does not prevent another process from writing directly to the same file store.

## 23. Fencing tokens and new epochs

After failover or recovery, issue a new epoch/fencing token strictly higher than previous tokens. Every commit must verify the token remains valid per store protocol.

This blocks old writers from publishing if they resume after a pause or disconnect. Without storage-layer token verification, orchestration-level fencing alone may fail to prevent stale processes from writing.

Never reuse old epochs after restarts. Persist tokens in durable metadata and enforce them at commit boundaries.

## 24. Readiness gate before permitting writes

At minimum verify:

- No stale writer can commit.
- Store ID and volume match the environment.
- `CURRENT`/manifests/generations are valid.
- Checksums and record framing pass required verification levels.
- WALs/checkpoints are continuous up to the approved recovery point.
- Business invariants and reconciliation pass.
- Capacity, inodes/quotas, and permissions suffice for workload.
- Lock protocol is operational.
- A fresh backup or rollback point is created/assured per policy.
- Alerts, dashboards, and on-call owners are ready.
- New fencing token is active.

If any mandatory condition fails or lacks evidence, keep the gate closed. Document who approved any exception if the business accepts a degraded mode.

## 25. Controlled canary writes

Once the readiness gate passes, avoid opening 100% write traffic immediately. Instead:

1. Open a single canary writer with bounded permissions and scope.
2. Use test records or transactions with controlled idempotency keys.
3. Verify write, force, read-back, and checksums.
4. Inspect WAL/manifest/sequences after commit.
5. Monitor latency, I/O errors, force failures, and lock wait.
6. Gradually ramp writer traffic if all metrics remain stable.

Do not inject dummy records into production business data unless isolated and safely removable/reconcilable. Canaries require cleanup plans and audit trails.

## 26. Canary stop and rollback criteria

Halt the canary and close the writer gate if:

- Any checksum or invariant failure occurs.
- A commit reports success yet read-back misses the record per contract.
- Any `force`/close/publish fails.
- Lock conflicts or stale writers appear.
- WAL gaps or sequence anomalies appear.
- Disk/quota nears unsafe thresholds.
- Error rates or latencies breach thresholds.
- Replica/backup lag exceeds budget.

Rollback does not simply mean reverting pointers to an old snapshot and discarding newer commits. Determine what the canary committed and whether forward recovery/reconciliation is needed. Never manually delete canary records or WAL entries to “roll back”.

## 27. Java: inspecting the store in read-only mode

Example diagnosing metadata without opening a write channel:

    static StoreInspection inspectReadOnly(Path root, Path manifest)
            throws IOException {

        Path normalizedRoot = root.toAbsolutePath().normalize();
        if (!Files.isDirectory(
                normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Store root is not a valid directory");
        }

        FileStore fileStore = Files.getFileStore(normalizedRoot);
        BasicFileAttributes attrs = Files.readAttributes(
            manifest,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );

        if (!attrs.isRegularFile()) {
            throw new IOException("Manifest is not a regular file");
        }

        long size = attrs.size();
        if (size <= 0 || size > MAX_MANIFEST_BYTES) {
            throw new IOException("Manifest size out of bounds");
        }

        byte[] bytes = Files.readAllBytes(manifest);
        return parseAndInspect(fileStore, bytes);
    }

This is a simplified example. Production code must verify `manifest` resides beneath `root` per anti-traversal/symlink policy, bound size before allocation, handle races between attribute reads and open, and avoid assuming `readAllBytes` fits large files. Prefer `FileChannel` in `READ` mode with a streaming parser.

## 28. Java: measuring and recording investigation steps

Measure duration with `System.nanoTime()`; use `Instant` for event timestamps:

    static <T> T inspectStage(
            String stage,
            Callable<T> action) throws Exception {

        Instant startedAt = Instant.now();
        long start = System.nanoTime();
        try {
            T result = action.call();
            metrics.recordStage(
                stage,
                Duration.ofNanos(System.nanoTime() - start),
                "SUCCESS"
            );
            audit.record(stage, startedAt, Instant.now(), "SUCCESS");
            return result;
        } catch (Exception e) {
            metrics.recordStage(
                stage,
                Duration.ofNanos(System.nanoTime() - start),
                "FAILED"
            );
            audit.record(stage, startedAt, Instant.now(), "FAILED");
            throw e;
        }
    }

Never record sensitive payloads in audits. Record operation ID, store/generation ID, outcome, and computed checksums. Metrics implementations must be thread-safe and must not slow down containment.

## 29. Commands and operations requiring separate approval

Actions that can mutate or destroy data must be controlled:

- Remounting volumes read-write.
- OS-level filesystem repair or journal replay.
- Deleting/renaming original files.
- Manually editing `CURRENT`/manifests.
- Truncating or skipping WAL segments.
- Running compaction/migrations.
- Changing ACLs/ownership on data trees.
- Promoting replicas or switching leaders.
- Opening the writer gate.

Runbooks must specify approvers, preconditions, backups/evidence required beforehand, exact commands, expected results, and rollback steps. Never execute repair commands solely because they appear in a generic guide; match the exact filesystem and failure mode.

## 30. Post-reopen monitoring

Closely monitor after reopening writes:

- Write success/errors and commit latency.
- Force/close latency and failures.
- Lock waits, lease renewals, and fencing rejections.
- WAL growth/archive lag.
- Manifest versions and generation publishes.
- Checksum/integrity alerts.
- Free space, inodes/quotas, and temp usage.
- Backup age and restore readiness.
- Replica lag and reader errors.
- Business reconciliation and duplicate transactions.

Enforce observation windows after the canary and after opening full traffic. Do not close an incident simply because the first few requests succeed; verify the system sustains production load and background jobs without recurrence.

## 31. Ordered investigation runbook

A practical sequence of operations:

1. Record incident ID, timestamp, and blast radius.
2. Close the writer gate and fence all old writers.
3. Pause cleanup, compaction, migrations, and schedulers.
4. Preserve application/OS/storage logs and metadata.
5. Verify host, mount, `FileStore`, permissions, quotas, and capacity.
6. Read `CURRENT`/manifests/checkpoints in read-only mode.
7. Verify file existence, sizes, checksums, formats, and dependencies.
8. Verify WAL continuity and recovery point.
9. Provision staging/clone and run restore/replay.
10. Verify business invariants, dependencies, and recovery targets.
11. Approve the readiness gate and issue a new fencing token.
12. Run canary, observe, and gradually reopen writers.
13. Monitor post-recovery and finalize the incident report.

If any step uncovers conflicting evidence, return to investigation; never skip steps to meet schedules.

## 32. Pre-reopen evidence matrix

| Item | Required evidence | Pass criteria |
| --- | --- | --- |
| Writer fencing | Process/lease/epoch inventory | No stale writer can commit |
| Filesystem | Mount/`FileStore`/permissions/capacity | Correct volume, sufficient permissions and resources |
| Manifest | `CURRENT`, manifest, generation IDs | Consistent commit metadata |
| Integrity | Checksums, framing, record counts | Passes verification policy |
| WAL | Checkpoint, sequences, segment chain | Contiguous replay to recovery point |
| Business state | Reconciliation/invariants | No unexplained discrepancies |
| Dependencies | Keys, schema, runtime, backup catalog | Ready to read/write and recover |
| Concurrency | Lock protocol, fencing token | New writer is protected |
| Operations | Alerts, owner, runbook, backup | Able to detect and handle recurrences |
| Canary | Write/read-back/force evidence | Durable commits per contract |

Each row needs an owner and links to evidence in the incident record. Writing “checked” is insufficient without recording results, scope, and timestamps.

## 33. Conditions forbidding reopening writes

Keep the writer gate closed if any of the following hold:

- Old writers are not fenced or split-brain is not ruled out.
- Authoritative store/volume is undetermined.
- `CURRENT`/manifest is inconsistent without a recovery decision.
- WAL has unexplained gaps or recovery point is unapproved.
- Checksums/invariants fail.
- Required encryption keys/schemas/runtime are unavailable.
- Volume remains read-only, full, throwing I/O errors, or quota-exhausted.
- Lock/fencing protocol is non-operational.
- Restore was tested only on originals or remains unverified.
- Canary failed or no accountable decision owner exists.

If the business requires reads, keep read-only/degraded service active per policy. Never permit writes merely to clear alerts or turn dashboards green.

## 34. Recording decisions and post-incident review

The incident record should contain:

- Timeline and scope.
- Verified root causes and unverified hypotheses.
- Writer/fencing inventory.
- Evidence and checksums.
- Recovery point, actual RPO, and actual RTO.
- Restore/replay commands and tool versions.
- Integrity/business validation outcomes.
- Canary operation ID and read-back results.
- Reopen approver and timestamp.
- Post-reopen monitoring summary.
- Follow-up actions to eliminate root causes.

Never store secrets, encryption keys, or full customer data in incident reports. Restrict read permissions on evidence per security policy.

## 35. Pre-reopen checklist

- [ ] Incident logged with clear timeline milestones.
- [ ] Writer gate closed throughout investigation.
- [ ] Old writers and background jobs fenced.
- [ ] Evidence/logs/metadata preserved.
- [ ] Volume, mount, `FileStore`, permissions, quotas, and capacity verified.
- [ ] `CURRENT`/manifests/generations verified.
- [ ] Checksums, framing, and format versions passed.
- [ ] Checkpoint/WAL chain and recovery point verified.
- [ ] Business invariants and reconciliation passed.
- [ ] Restore/replay tested on staging/clone.
- [ ] Encryption keys, runtime, schema, and backup dependencies ready.
- [ ] Lock protocol and new fencing token active.
- [ ] Readiness gate approved by owner.
- [ ] Canary write/read-back/force passed and audited.
- [ ] Rollback/stop criteria defined.
- [ ] Alerts, dashboards, and on-call owner ready.

Re-enable writes only with proof that old writers are fenced, recovery point and metadata are consistent, integrity and business invariants pass, dependencies and filesystems are ready, and a canary confirms commits obey the durability contract. If evidence is incomplete or conflicting, remain read-only and continue investigating on copies. Following this procedure prevents an apparently successful restart from overwriting evidence, duplicating transactions, or corrupting otherwise recoverable data.
