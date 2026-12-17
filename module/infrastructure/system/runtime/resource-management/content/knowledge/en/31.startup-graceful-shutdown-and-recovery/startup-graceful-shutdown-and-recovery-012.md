# Recovering Temporary Files, Incomplete State, and Resumable Work

## Objectives

A process can stop mid-way while writing files, updating job state, or calling dependencies. Upon restart, the service must distinguish committed data from partially written data, identify valid work eligible to resume, and clean up temporary artifacts without accidentally deleting data still in use by another worker.

Safe recovery requires coordinating three kinds of information:

- **Temporary artifacts**: files or objects under construction, not yet published as complete results.
- **Durable job state**: persistent state indicating which step a job reached, which inputs were processed, and the last committed checkpoint.
- **Ownership and idempotency**: mechanisms determining which worker is permitted to resume a job and how to handle step replay.

After this lesson, learners can:

- Distinguish temporary files, partial outputs, checkpoints, and committed artifacts.
- Design crash-safe write-publish protocols.
- Use manifests and checkpoints to resume work from committed points.
- Identify orphan temp files and clean them up conditionally.
- Design leases, fencing tokens, and ownership for job recovery.
- Make processing steps replay-safe using idempotency keys.
- Handle interrupted file appends, multi-file outputs, and storage lacking atomic renames.
- Coordinate graceful shutdown with checkpoints and startup recovery.
- Measure recovery backlogs, orphan bytes, checkpoint age, and retries.

Examples use Java NIO, filesystems, and hypothetical job stores. Actual atomicity and durability depend on the filesystem, mount, storage backend, operating system, and database; verify on your deployment environment.

## 1. Why Is a Recovery Protocol Needed?

Processes can stop due to:

- Container restarts or node loss.
- JVM crashes, OOM kills, or process termination.
- Deployments replacing Pods.
- Host power loss or transient storage unavailability.
- Workers losing leases or partitioning from the job store.
- Request timeouts while background work keeps running.

If a service keeps progress only in heap, that state vanishes when the process stops. If a service writes directly to the final file, crashing mid-write can leave incomplete output carrying the filename of a valid result.

A recovery protocol determines which data can be trusted, which steps should replay, and which resources may be reclaimed.

## 2. Distinguishing Temporary Files from Committed Artifacts

A temporary file under construction is not a result ready for consumers to read.

| Data type | Example name | Usable by consumers? |
| --- | --- | --- |
| Temporary | `report-42.part` | No |
| Staged/validated | `report-42.ready` | Only when permitted by protocol |
| Committed artifact | `report-42.bin` | Yes |
| Recovery metadata | `report-42.manifest` | Yes, to locate valid artifacts |
| Orphan temp | `job-42-try-3.tmp` | No; must verify before cleanup |

Never use the mere existence of a single file as proof the file is complete. Require a commit marker, manifest, or atomic publication step with explicit semantics.

## 3. Crash Points to Consider

Writing a file typically spans multiple steps:

1. Create temporary file.
2. Write payload.
3. Flush required data and metadata.
4. Verify checksum/format.
5. Publish file to official name.
6. Update manifest or job state.
7. Report outcome to caller.

A process can stop between any two steps. Designs must answer:

- What if the temp file exists with incomplete bytes?
- What if the file is published while the manifest is not yet updated?
- What if the manifest updated while the response was never sent?
- What if an old worker returns after its lease expired?
- What if cleanup runs concurrently with recovery?

## 4. Write-Then-Publish Pattern

A common pattern:

~~~text
Create unique temporary file
          |
          v
Write all content
          |
          v
Flush / force data
          |
          v
Validate size and checksum
          |
          v
Atomic rename to final name
          |
          v
Publish committed metadata
~~~

Consumers read final artifacts only after publication. Temporary files reside on the same filesystem as final paths when atomic rename is required.

If the process crashes before rename, the final path does not exist yet. If it crashes after rename yet before metadata updates, recovery must recognize the published artifact whose job state is not yet complete.

## 5. Creating Unique Temporary Filenames

Never reuse a fixed temp name across multiple jobs or attempts. Filenames should combine a validated job ID with a random/attempt suffix:

~~~java
Path temp = Files.createTempFile(
    stagingDirectory,
    "job-" + safeJobId + "-",
    ".part"
);
~~~

Never concatenate raw user input into paths. Validate job IDs or derive filenames from internal IDs. When multiple processes can write the same job, each attempt needs its own temp path.

Unique temp files prevent two workers from overwriting each other's data and let recovery identify owner/attempt.

## 6. Writing Complete `ByteBuffer`s and Forcing Data

`FileChannel.write` does not guarantee writing the entire buffer in one call. Loop until the buffer drains:

~~~java
try (FileChannel channel = FileChannel.open(
        temp,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
~~~

`force(true)` requests flushing file contents and necessary metadata per the Java provider's contract. It does not turn every filesystem/network mount into storage with absolute durability; real semantics depend on OS and hardware.

If write/force fails, do not publish the file. Keep or delete the temp file per recovery policy, but never set job state to `COMPLETED`.

## 7. Atomic Rename and Its Limits

Java NIO supports:

~~~java
Files.move(
    temp,
    target,
    StandardCopyOption.ATOMIC_MOVE
);
~~~

Atomic moves typically require source and target to live on the same filesystem. Providers can throw `AtomicMoveNotSupportedException` if unsupported.

Do not silently fall back to copy-then-delete while still claiming atomicity. Where atomic rename is unavailable, use immutable artifact names and a manifest/pointer updated via storage atomic or conditional writes.

When the target already exists, semantics combining `ATOMIC_MOVE` and `REPLACE_EXISTING` can be provider-dependent. For immutable outputs, prefer unique versioned names and reject overwrites.

## 8. Atomicity Differs from Durability

Atomic rename ensures consumers never observe intermediate states under filesystem semantics; it does not by itself guarantee data survives power loss.

Durability may require:

- Forcing file data prior to publication.
- Renaming on the same filesystem.
- Syncing the parent directory after creation/rename to persist directory entries on supporting filesystems.
- Saving manifests durably under the same protocol.

Java offers no portable API guaranteeing directory `fsync` across all OSes/providers. When power-loss durability is required, verify filesystem behavior and use supported native/platform-specific mechanisms.

## 9. Publishing a Manifest After the Artifact

Manifests describe committed artifacts:

~~~json
{
  "jobId": "job-42",
  "artifact": "job-42-v7.bin",
  "sizeBytes": 1048576,
  "sha256": "…",
  "generation": 7,
  "state": "COMMITTED"
}
~~~

Protocol:

1. Write artifact under an immutable name.
2. Force and validate the artifact.
3. Publish the artifact.
4. Write a temporary manifest.
5. Force the manifest.
6. Atomically replace the active manifest or update the pointer via compare-and-set.
7. Only then report the job committed.

Consumers read the manifest to locate valid artifacts. Never scan a directory and pick the newest file by timestamp as the source of truth.

## 10. Multiple Files Lack a Single Shared Atomic Transaction

Renaming individual files one by one does not turn a group of files into a transaction. If a job creates `data.bin`, `index.bin`, and `metadata.json`, a crash can occur after only one or two files are published.

A safe approach:

- Write all artifacts under a new generation/version.
- Validate every artifact.
- Write a generation manifest listing artifacts and checksums.
- Publish the manifest as the final commit point.

Consumers read only the generation pointed to by the current manifest. Older generations are retained until no readers reference them and a retention window passes.

## 11. Object Storage Lacks Filesystem Rename

Object storage typically lacks POSIX-equivalent atomic renames. A "rename" may actually be a copy object followed by delete old object.

Suitable pattern:

- Upload objects with immutable keys scoped by job/generation.
- Verify size/checksum or storage-provided checksums.
- Publish manifests/pointers using conditional writes, versioning, or metadata transactions.
- Consumers read only objects referenced by committed manifests.

Never rely on listing order or timestamps to pick the latest object. Check consistency models and conditional request semantics of your storage provider.

## 12. Job State Must Be Stored Durably

A minimal job record might contain:

| Field | Purpose |
| --- | --- |
| `job_id` | Stable identifier |
| `state` | Lifecycle state |
| `input_ref` | Input or source version |
| `input_checksum` | Verify input has not changed |
| `config_version` | Processing parameter version |
| `checkpoint_seq` | Monotonically increasing checkpoint sequence |
| `checkpoint_ref` | Committed data position |
| `output_generation` | Output generation |
| `lease_owner` | Current owning worker |
| `lease_until` | Lease expiration timestamp |
| `fencing_token` | Ownership generation |
| `attempt` | Execution attempt count |
| `updated_at` | Last update timestamp |

Never store all state solely in Java variables or local temp files if jobs must survive restarts or rescheduling onto another Pod.

## 13. State Machine for Resumable Jobs

A simple state machine:

~~~text
CREATED
   |
   v
RUNNING <------+
   |           |
   v           |
CHECKPOINTED --+
   |
   v
COMPLETED

RUNNING / CHECKPOINTED
   |
   +----> FAILED
   |
   +----> ABANDONED
~~~

Meaning:

- `CREATED`: job accepted but not started.
- `RUNNING`: worker actively processing under a lease.
- `CHECKPOINTED`: durable progress exists to resume from.
- `COMPLETED`: output and metadata fully committed.
- `FAILED`: terminal failure per policy.
- `ABANDONED`: job cancelled or expired per business rules.

State transitions must be conditional and versioned/generation-checked so stale workers cannot overwrite newer state.

## 14. What Does a Checkpoint Store?

Checkpoints must suffice to re-establish the next step:

- Input identity and version.
- Config/algorithm version.
- Processed sequence or offset.
- Committed output artifact/segment.
- Checksum or record count.
- State required by the next step.
- Fencing token/worker generation when ownership applies.

Never store just "70% processed" without knowing which bytes/records correspond to 70% and which outputs committed.

Checkpoints need schema versions so newer code knows how to read older checkpoints. When formats change, support migrations or fail resumption with clear explanations; never misinterpret old data.

## 15. Checkpoints Must Follow Durable Outputs

Safe order:

~~~text
Process chunk
     |
     v
Write chunk artifact
     |
     v
Force and validate chunk
     |
     v
Publish immutable chunk
     |
     v
Commit checkpoint referencing chunk
~~~

If a crash occurs after publishing the chunk yet before checkpointing, re-execution can detect the unreferenced chunk and either discard it or recognize and reuse it by checksum.

If the checkpoint commits before the chunk is durable, recovery could skip data that was never saved. Therefore, checkpoints must never precede the artifacts they confirm.

## 16. Checkpointing with Immutable Chunks

For large jobs, split outputs into immutable chunks:

~~~text
job-42/
  chunks/
    000001-<checksum>.bin
    000002-<checksum>.bin
    000003-<checksum>.bin
  manifest.json
~~~

The manifest lists committed chunks, the next sequence, and total checksum/record counts if needed. Workers publish the manifest only after corresponding chunks are complete.

Benefits:

- No need to rewrite all output on resume.
- Committed chunks can be verified and reused.
- Orphan chunks can be detected.
- Recovery can resume from the last sequence.

Chunk size trades off checkpoint overhead, retry cost, memory, and recovery duration.

## 17. Resuming from Input Offsets

For files or streams with stable offsets, checkpoints can save byte offsets or record offsets.

Store byte offsets only when:

- Source version remains unchanged.
- Encoding/record framing is deterministic.
- The offset points to a valid record boundary.
- All data prior to the offset was processed and its corresponding output committed.

With compressed streams, encrypted streams, or separately indexed formats, byte offsets alone may not suffice to resume. Store logical record IDs, partition/offsets, or decoder checkpoint state.

## 18. Append-Only Outputs and Torn Tails

When appending to a single file, a crash can leave the final record only partially written. Never treat EOF as proof the last record is complete.

A frame can include:

~~~text
magic | version | length | payload | checksum
~~~

Recovery scans from the beginning or last checkpoint:

1. Read header and validate magic/version.
2. Verify length lies within bounds.
3. Read full payload.
4. Validate checksum.
5. Accept valid frames only.
6. Stop at missing frames or checksum mismatches.
7. Truncate the invalid tail under exclusive ownership if supported by the format.

Never truncate a file while another worker is writing or readers rely on it.

## 19. Idempotency on Re-Execution

Recovery usually provides at-least-once execution: a step can replay if the process crashes after a side effect yet before writing the checkpoint.

To stay safe:

- Use deterministic idempotency keys per job and logical step.
- Write outputs under immutable keys or conditional upserts.
- Enforce unique constraints/deduplication at result stores.
- Persist side effects and checkpoints inside the same transaction if sharing a database.
- For external APIs, send idempotency keys where supported by the provider.

Never claim exactly-once merely because workers write checkpoints. Exactly-once effects require transactions or deduplication protocols spanning both side effects and progress.

## 20. Side Effects and Checkpoints in the Same Transaction

When outputs and checkpoints live in the same database, commit both in a single transaction:

~~~sql
BEGIN;

INSERT INTO processed_items(job_id, item_id, result)
VALUES (:job_id, :item_id, :result)
ON CONFLICT (job_id, item_id) DO NOTHING;

UPDATE jobs
SET checkpoint_seq = :next_seq,
    state = 'CHECKPOINTED',
    version = version + 1
WHERE job_id = :job_id
  AND version = :expected_version;

COMMIT;
~~~

Check the `UPDATE` affected row count. If optimistic versioning fails to match, roll back and re-read state; never proceed as though the checkpoint committed.

If outputs reside on the filesystem while checkpoints live in a database, no automatic shared transaction exists. Use immutable artifacts + manifests/pointers and recovery reconciliation.

## 21. Outbox/Inbox for External Side Effects

If a job sends messages or invokes external services, crashes can happen after the remote party executes the side effect yet before the job store records the checkpoint.

Patterns:

- Transactional outbox: record send intent inside the same transaction as state; publishers retry safely.
- Inbox/deduplication: consumers record processed idempotency keys.
- Provider idempotency keys: external services deduplicate by logical operation.
- Reconciliation: query external status before deciding to replay.

Exactly-once cannot be guaranteed across a network via retries or local checkpoints alone. Define explicit semantics when responses are lost after remote side effects succeed.

## 22. Leases for Single-Worker Job Ownership

A job store can grant leases with an owner and expiration:

~~~text
job_id = job-42
lease_owner = worker-a
lease_until = 2026-12-05T10:05:00Z
fencing_token = 17
~~~

Workers may process only while their lease remains valid. Once a lease expires, another worker can claim the job via transaction/compare-and-set.

Leases enable recovery when workers die, yet leases alone do not stop a stale worker from writing after losing ownership.

## 23. Fencing Tokens Prevent Stale Workers from Overwriting

Increment a fencing token on every job claim. Every commit must carry the current token:

~~~text
worker-a claims job -> token 17
worker-a pauses / network partition
lease expires
worker-b claims job -> token 18
worker-b commits with token 18
worker-a resumes and tries token 17 -> reject
~~~

Storage or the job store must check the token inside the commit operation itself. Checking tokens only in application code before writing still leaves stale workers racing between check and write.

Fencing tokens must increase monotonically and reside in storage with appropriate consistency guarantees.

## 24. Lease Durations and Clocks

Do not rely on individual worker clocks to arbitrate ownership when clocks can drift. Prefer timestamps from the job store/coordinator or protocols with explicit clock assumptions.

Renew leases ahead of expiration with appropriate margin. If renewal fails:

- Stop initiating new side effects.
- Do not commit checkpoints using old tokens.
- Cancel cancellable operations.
- Hold resources until operations actually stop.

Short leases speed up recovery yet raise false-expiry risk during GC pauses or network delays. Long leases reduce false expiry yet lengthen recovery latency.

## 25. Detecting Incomplete Jobs at Startup

Startup recovery must never execute a blanket "delete all `.tmp`". Instead:

1. Read the durable job store or manifests.
2. List jobs in `RUNNING`/`CHECKPOINTED` or with expired leases.
3. Claim jobs with fresh leases/fencing tokens.
4. Verify referenced checkpoints and artifacts.
5. Classify temp files by job, attempt, and generation.
6. Resume from valid checkpoints or transition jobs to `FAILED`/quarantine.
7. Publish results upon completion.

Recovery needs concurrency caps so startup does not trigger an I/O or downstream spike.

## 26. Recovery Scanners and Consistency

Scanners can run repeatedly without harm when operations are idempotent:

- Read current state.
- Check leases.
- Claim via compare-and-set.
- Validate manifests/checksums.
- Plan resumption.
- Record recovery attempt state.

Do not hold a single long global lock across the entire directory. Use partitions, per-job leases, or claim queues so multiple workers process concurrently without claiming the same job.

Scanners must tolerate transient divergence between job store and filesystem; never declare a job orphaned solely because one side could not be read temporarily.

## 27. Classifying Temporary Files

A temp file falls into one of these categories:

| Category | Indicator | Action |
| --- | --- | --- |
| Active | Valid lease, recent worker heartbeat | Leave untouched |
| Recoverable | Incomplete job, valid checkpoint | Resume/reuse per protocol |
| Orphan | No owning job/reference after reconciliation | Quarantine or delete per policy |
| Corrupt | Checksum/format invalid | Isolate, report error, or regenerate |
| Committed old generation | New manifest no longer references, zero active readers | Clean after retention window |
| Unknown | Owner unidentifiable | Do not delete immediately; quarantine/investigate |

File age is merely one signal. Never delete a file solely due to an old timestamp if its lease or job state remains valid.

## 28. Safe Cleanup

Cleanup should:

- Operate strictly under the configured staging root.
- Verify resolved paths remain underneath the root.
- Never follow symlinks escaping the staging root.
- Check job/lease/generation before deletion.
- Use grace periods exceeding processing times and heartbeat tolerances.
- Quarantine before deleting when risk exists.
- Emit metrics and audit events for deleted files.

Never construct paths from raw job IDs. Validate IDs and check for path traversal. If directories can be modified by other users, guard against symlink races using OS-appropriate APIs/permissions.

## 29. Quarantine Before Deletion

For files in an unclear state:

1. Move files into a quarantine namespace on the same filesystem if rename is safe.
2. Record metadata on source path, size, modified time, and reason.
3. Retain files for a retention window.
4. Re-check the job store and manifests one last time.
5. Delete once policy confirms zero remaining references.

Quarantine reduces accidental deletion risk yet consumes disk. Enforce quotas, retention, and alerts on quarantine bytes.

## 30. Disk Budgets and Temp File Exhaustion

Temporary files can fill disks even while heap and CPU look normal.

Monitor:

- Staging bytes.
- Temp file count.
- Orphan bytes.
- Quarantine bytes.
- Free bytes/inodes.
- Per-job maximum output.
- Concurrent writer count.
- Cleanup throughput and oldest orphan age.

Enforce a budget:

\[
B_{\text{staging}} \leq
B_{\text{filesystem available}} -
B_{\text{reserve}}
\]

Admission control must reject or defer new jobs when insufficient disk headroom exists to finish accepted jobs. Keep reserves for logs, metadata, recovery, and process shutdown.

## 31. Temp Directories and Filesystem Boundaries

Configure an explicit staging directory with minimal permissions on the same filesystem as final artifacts when atomic rename is needed.

Avoid:

- Sharing un-namespaced directories across multiple services.
- Using predictable temp filenames.
- Storing secrets or sensitive plaintext in temp without a policy.
- Letting temp files linger forever.
- Placing staging on ephemeral filesystems when jobs must survive rescheduling.

If containers use ephemeral storage, restarts can wipe temp files. Job state must expect temp artifacts to vanish and provide paths to regenerate from durable inputs/checkpoints.

## 32. Local Temp Files and Distributed Workers

Files on a Pod's local disk do not magically appear on another Pod. When jobs resume on different workers:

- Artifacts must reside on shared durable storage; or
- Committed chunks must upload to object storage; or
- Jobs must regenerate local temps from checkpoints and durable sources.

Never store Pod-local file paths inside checkpoints expecting another Pod to read them.

When using shared filesystems, verify locking, rename, cache coherence, and durability semantics. Network filesystems can differ from local POSIX filesystems.

## 33. Incomplete State After Graceful Shutdown

On receiving `SIGTERM`:

1. Stop accepting new jobs.
2. Stop claiming new jobs.
3. Let current operations finish within the grace period if possible.
4. Commit checkpoints after corresponding outputs are durable.
5. Release leases or let leases expire per protocol.
6. Flush/close files, channels, connections, and executors.
7. Leave unfinished jobs in `CHECKPOINTED`/`RETRYABLE`.
8. Exit before the termination deadline.

Never mark `COMPLETED` merely because the shutdown handler ran. Jobs complete only once outputs and state are fully committed.

## 34. Shutdown Deadlines and Checkpoint Cadence

Checkpointing too frequently increases I/O and metadata contention; checkpointing too rarely increases replay volume.

Choose checkpoint intervals based on:

- Processing time per chunk.
- Cost of writing/forcing/committing checkpoints.
- Graceful shutdown duration.
- Retry cost.
- Size of regenerable data.
- Side-effect idempotency.

On receiving a shutdown signal, workers can be asked to write an early checkpoint if time remains. If insufficient time remains, stop new work and let recovery replay from the prior checkpoint.

## 35. Recovery Should Not Block All Traffic Before Service Readiness

A startup facing thousands of incomplete jobs should not block all traffic solely to drain the entire recovery backlog.

Distinguish:

- **Process readiness**: the service can handle basic traffic classes.
- **Recovery readiness**: capability to process a specific job group.
- **Dependency readiness**: required dependencies are usable.

The service can serve new requests while recovery workers process backlogs within limits, provided capacity and consistency hold. For jobs needing exclusive state, lock only those specific jobs until recovery finishes claiming them.

## 36. Recovery Concurrency and Backpressure

Resuming too many jobs simultaneously can trigger:

- Disk read/write bursts.
- Object storage request bursts.
- Database connection pressure.
- CPU/GC pressure.
- Network egress spikes.

Set recovery worker caps, queue caps, and per-dependency concurrency caps. Prioritize jobs by deadline/business priority and age; never let the oldest job monopolize capacity if it targets a failing dependency.

Recovery is real workload and must stay inside the service's resource budget.

## 37. Checkpoint Versioning and Backward Compatibility

Checkpoints persist across deployments. New code may have to read checkpoints written by older code.

Store:

- `checkpoint_schema_version`.
- Application/algorithm version if it affects semantics.
- Input format/version.
- Output format/version.
- Config fingerprint.

When versions are incompatible:

- Use controlled migrations.
- Resume via compatibility handlers.
- Reprocess from durable inputs if cost permits.
- Move jobs to `FAILED`/`NEEDS_REVIEW` with clear reasons.

Never silently parse old checkpoints under new schemas.

## 38. Reconciliation Between Manifests and Job State

States can diverge after a crash:

| Job state | Artifact/manifest | Handling |
| --- | --- | --- |
| `RUNNING` | Temp files only | Claim lease and resume or discard old attempt |
| `CHECKPOINTED` | Chunks referenced by manifest | Resume from checkpoint |
| `RUNNING` | Immutable artifact published, manifest not yet pointing to it | Verify checksum then reuse or clean orphan |
| `COMPLETED` | Manifest missing or checksum invalid | Mark inconsistent, never serve as valid result |
| `CHECKPOINTED` | Referenced artifact missing | Rebuild chunk or fail cleanly |
| `COMPLETED` | Valid manifest | Retain result, clean unreferenced temp files |

Reconciliation must follow deterministic rules; never guess state repairs from timestamps.

## 39. Recovery with Append Logs or Journals

For event-heavy workloads, append-only journals aid recovery:

- Every record carries a monotonically increasing sequence.
- Records carry length and checksum.
- Commit markers or transaction boundaries are recorded explicitly.
- Recovery scans from the nearest checkpoint.
- Incomplete trailing records are ignored/truncated per policy.

Journals need rotation and retention. If individual records are large or full-file scanning takes too long, create periodic snapshots/checkpoints.

Never use ephemeral local journals as the sole source of truth if jobs must resume on another Pod.

## 40. Durable Queues and Resumable Work

When jobs arrive via queues:

- Ack messages after side effects and checkpoints commit per semantics.
- If crashing before ack, messages can redeliver.
- Consumers must be idempotent.
- Visibility timeouts/leases must exceed processing time or be renewed during execution.
- Poison messages need dead-letter policies and retry caps.

Never ack before durable state commits if message loss is unacceptable. Conversely, acking too late without idempotency creates duplicate side effects on redelivery.

## 41. Retry Policies for Recovery

Never retry immediately and indefinitely. Record:

- Attempt count.
- Last failure category.
- Last failure timestamp.
- Next eligible retry time.
- Retry budget.
- Permanent/transient classification.

Use exponential backoff and jitter for transient errors. Checksum errors, incompatible schemas, or missing inputs may need quarantine/manual intervention rather than endless retries.

## 42. Observability for Recovery

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `recovery_jobs_pending` | Jobs awaiting recovery |
| `recovery_jobs_active` | Jobs currently resuming |
| `recovery_jobs_completed_total` | Successful recovery jobs |
| `recovery_jobs_failed_total` | Failed recovery jobs |
| `recovery_attempts_total` | Total attempts |
| `recovery_duration_seconds` | Resumption duration |
| `checkpoint_age_seconds` | Age of last checkpoint |
| `checkpoint_lag_records` | Uncheckpointed records/chunks |
| `temp_files_count` | Temp file count |
| `temp_bytes` | Total temp bytes |
| `orphan_temp_bytes` | Unowned temp bytes |
| `quarantine_bytes` | Bytes in quarantine |
| `recovery_queue_age_seconds` | Age of jobs awaiting recovery |
| `lease_expirations_total` | Expired lease count |
| `stale_commit_rejections_total` | Commits rejected by fencing tokens |

Metric labels should use low-cardinality fields like `job_type`, `state`, and `failure_category`. Never use job IDs or raw file paths as unbounded labels.

## 43. Alerts and Recovery SLOs

Alert on:

- Continuously growing recovery backlogs.
- Oldest pending job exceeding recovery SLO.
- Orphan temp bytes rising or exceeding disk budget.
- Checkpoint age exceeding threshold.
- Abnormal increases in lease expirations.
- Spikes in rejected stale commits.
- Checksum failures or manifest inconsistencies.
- Low free disk/inodes.
- Recovery worker saturation or rising dependency errors.

Never alert merely on the presence of temp files. Temp files held by active jobs are normal; distinguish active, recoverable, orphan, and unknown.

## 44. Runbook When Restarting Services Have Many Temp Files

1. Identify the staging root and remaining filesystem bytes/inodes.
2. Count temp files/bytes by prefix and age.
3. Read the job store/manifests to identify owners and generations.
4. Check valid leases and worker heartbeats.
5. Classify active, recoverable, orphan, corrupt, and unknown.
6. Claim jobs with new leases/fencing tokens before resuming.
7. Verify checkpoints, artifact sizes, and checksums.
8. Resume from committed checkpoints.
9. Quarantine files whose owners cannot be determined.
10. Clean up orphans only after grace periods and reconciliation.
11. Monitor disk headroom, recovery duration, and error rates.

Never wildcard-delete `*.tmp` without knowing which jobs are active.

## 45. Runbook When Checkpoints and Outputs Diverge

1. Pause consumers for the inconsistent job.
2. Inspect job version, checkpoint sequence, and fencing token.
3. Verify manifests and artifact checksums.
4. Determine whether the artifact published before or after the checkpoint.
5. Inspect generation and worker attempt.
6. If the artifact is valid yet unreferenced, reuse per rules or quarantine.
7. If the checkpoint points to missing/corrupt artifacts, rebuild from earlier checkpoints or durable inputs.
8. Commit the new state using compare-and-set.
9. Write audit records and check whether side effects already occurred.

Never manually edit checkpoints to "skip past" data without confirming side effects and corresponding outputs.

## 46. Testing Crash Recovery

Inject faults at every point:

- After creating the temp file.
- Mid-way while writing payload.
- After write yet before force.
- After force yet before rename.
- After rename yet before manifest.
- After manifest yet before job state update.
- After side effects yet before checkpoint.
- After lease expiry while the old worker keeps running.
- While the cleanup scanner is scanning.
- During graceful shutdown draining.

At each point, verify:

- Consumers never read partial artifacts.
- Checkpoints never advance past committed outputs.
- Replays produce no duplicate side effects beyond defined semantics.
- Old workers cannot commit after a new fencing token.
- Cleanup never deletes active artifacts.
- Recovery eventually completes or reports an explicit terminal state.

## 47. Testing Durability and Filesystem Semantics

Test on the same filesystem/storage class used in production:

- Is atomic move supported?
- Does rename stay on the same filesystem?
- What are file force and directory sync semantics?
- Do container restarts preserve staging volumes?
- Does node loss wipe local disks?
- How do locks/renames behave on shared filesystems?
- How do object storage conditional writes/versioning behave?

Process kills do not fully simulate power loss or storage controller cache loss. For strict durability requirements, choose matching test/failure models and verify storage guarantees.

## 48. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing straight to final paths | Consumers read partial outputs | Temp + validate + publish |
| Checkpointing before outputs | Resume skips uncommitted data | Publish artifacts then checkpoint |
| Using timestamps to pick newest files | Picks wrong attempt or partial files | Explicit manifests/generations |
| Deleting all temp files at startup | Deletes files active workers use | Job state, leases, and grace periods |
| Leases without fencing tokens | Old workers overwrite new workers | Monotonic tokens checked at commit |
| Retrying non-idempotent side effects | Duplicate payments/messages/outputs | Idempotency keys, transactions, dedup |
| Assuming atomic rename everywhere | Partial publication | Verify provider, use manifests |
| Treating atomic as durable | Data loss after power outage | Force files and directories per platform |
| Saving Pod-local paths in checkpoints | Other workers cannot resume | Shared durable artifacts or rebuild |
| Resuming arbitrarily with new config/schema | Inconsistent results | Version checkpoints/inputs/configs |
| Cleaning up by age alone | Deletes long-running active jobs | Reconcile state and ownership |
| Unbounded recovery execution | Startup causes overload | Bounded recovery concurrency |

## 49. Temporary File and Incomplete Work Recovery Checklist

- [ ] Temporary artifacts are never treated as committed by consumers.
- [ ] Temp files have unique names under a safe staging root.
- [ ] Write loops handle partial writes.
- [ ] Data is forced/validated prior to publication.
- [ ] Atomic moves are used only when supported by the provider/filesystem.
- [ ] Manifests/pointers serve as explicit commit points.
- [ ] Multi-file outputs use generations/manifests.
- [ ] Checkpoints reference only committed outputs.
- [ ] Checkpoints carry schema/input/config versions and sequences.
- [ ] Resumption uses idempotency keys for replayable side effects.
- [ ] External side effects have outbox/inbox/provider dedup or reconciliation.
- [ ] Job ownership uses leases and fencing tokens.
- [ ] Stale workers cannot commit with old tokens.
- [ ] Recovery scanners claim jobs via compare-and-set.
- [ ] Cleanup distinguishes active/recoverable/orphan/corrupt/unknown.
- [ ] Temp files are never deleted solely by age or filename.
- [ ] Quarantine has quotas and retention.
- [ ] Disk/inode budgets include reserves.
- [ ] Local temp files are never mistaken for shared durable artifacts.
- [ ] Graceful shutdown stops admission, checkpoints, and releases ownership in order.
- [ ] Recovery concurrency has limits and backpressure.
- [ ] Metrics/alerts monitor backlogs, checkpoint age, orphan bytes, and leases.
- [ ] Crash tests cover every boundary across write, publish, checkpoint, and side effects.
- [ ] Filesystem/object storage guarantees are verified.

Recovering temporary files and incomplete work requires a verifiable commit protocol. Write artifacts under temporary or immutable generation names, finish and validate data, and only then publish manifests/checkpoints. When resuming, continue only from checkpoints referencing committed data; any replayable step must be idempotent or deduplicated for side effects. Leases establish current owners, fencing tokens block late writes from stale workers, and cleanup must reconcile job state and ownership rather than deleting files by age. Graceful shutdown creates checkpoints within the allotted window; startup recovery processes backlogs with bounded, observable concurrency.
