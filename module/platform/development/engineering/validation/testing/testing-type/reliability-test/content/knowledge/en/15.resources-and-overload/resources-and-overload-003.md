# Disk Full, Read-Only Filesystem, and I/O Errors

An application may still be running with normal CPU and memory, yet a full filesystem, a switch to read-only, or I/O errors can halt critical flows. A database cannot write its WAL, a broker cannot append segments, a service cannot save checkpoints, an application cannot store uploads, or logs can no longer be written. If errors are handled improperly, the system may retry indefinitely, lose acknowledged data, or corrupt state further during recovery.

Reliability testing must distinguish three primary failure modes: **disk full**, **read-only filesystem**, and **I/O errors**. They may appear together, yet their root causes and recovery steps differ. Tests must verify application, dependency, data, and telemetry behavior under continuous workload, then prove the system recovers properly.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLIs/SLOs, fault injection, resource errors, data consistency, and recovery per RTO/RPO. The objective is to build measurable, safe, evidence-backed scenarios for storage failures.

## 1. Distinguishing the Three Failure Modes

| Failure mode | Common symptoms | Direct impact |
|---|---|---|
| Disk full | No remaining blocks/data space or write quota; operations return `ENOSPC` | Creating, appending, extending files, or writing new data fails |
| Filesystem read-only | Mount switched to or configured as read-only; writes return `EROFS` | Reads may still succeed while all writes on the mount are rejected |
| I/O error | Device, filesystem, controller, network storage, or I/O path returns errors such as `EIO` | Reads/writes/flushes may fail, hang long, or return incomplete data |

You cannot conclude a filesystem is out of space solely from a "write failed" message. You must pinpoint whether the issue lies in block space, inodes, quota, mount state, device, or storage backend. A filesystem with free space remaining may still fail to create files if inodes or user/container quotas are exhausted.

### 1.1. Disk Full Is Not Just Running Out of Bytes

Common forms of exhaustion:

- **Block exhaustion:** no blocks remain to write additional data.
- **Inode exhaustion:** free bytes exist, yet no inodes remain to create new files/directories.
- **User/project quota:** the filesystem has space, yet user, group, or project quota has hit its limit.
- **Container ephemeral storage:** writable layer, logs, or `emptyDir` reaches quota or node eviction threshold.
- **Volume limit:** provisioned PVC or volume is full; expansion may require actions at both the storage provider and filesystem layers.
- **Reserved blocks:** capacity reserved for system privileges/processes; applications cannot necessarily use this space.
- **Temporary directory exhaustion:** `/tmp` or a dedicated temp directory fills up even while the main data volume has room.

Thus, a single `free_bytes` metric is insufficient. Track inodes, quotas, mounts, ephemeral storage, and capacity across each critical volume/path.

### 1.2. Read-Only Filesystem

A filesystem may be intentionally mounted read-only, such as an immutable image or a read-only volume. In a failure scenario, some filesystems remount read-only when detecting metadata or I/O errors to limit further damage. The application can then read existing data but cannot write WALs, checkpoints, caches, or temp files.

Not every read-only mount is an incident. Reports must distinguish intended configuration state from error-induced transitions. If a filesystem remounts read-only automatically, document the observed cause and related kernel/storage events.

### 1.3. I/O Error

I/O errors can originate from:

- Faulty block devices or controllers.
- Corrupted filesystem metadata or data.
- Disconnected or timing-out network filesystems.
- Storage backend errors, throttling, or unavailability.
- Driver, hypervisor, or node storage issues.
- Interrupted or incomplete reads/writes.

Unlike disk full, I/O errors can affect both reads and writes. A write buffered in memory may only report an error upon flush, `fsync`, close, or when the filesystem pushes data to the device. Therefore, checking only the user-space write call result does not prove data durability.

## 2. Common OS and Java-Layer Errors

On Unix-like operating systems, errors are commonly identified by errno values such as:

- `ENOSPC`: insufficient space to complete the operation.
- `EDQUOT`: quota exceeded.
- `EROFS`: read-only filesystem.
- `EIO`: generic I/O error.
- `ESTALE`: file handle no longer valid on certain distributed filesystems.
- `ETIMEDOUT` or connection errors: common with network storage or dependent access paths.

Java typically wraps these into `IOException` or subclasses like `FileSystemException`. The `reason` field may carry the OS message, though exact mapping depends on the JVM, provider, and filesystem. Avoid writing logic that relies on a single fixed exception string across all platforms.

Examples of messages you might encounter:

| Message | Initial interpretation |
|---|---|
| `No space left on device` | Check blocks, inodes, quota, and volume |
| `Read-only file system` | Check mount state and reason for switching read-only |
| `Input/output error` | Check kernel/storage events, device, and backend |
| `Disk quota exceeded` | Check user/project/container quota |
| `Stale file handle` | Check network filesystem, mount, and server-side state |

Do not deduce root cause solely from an exception message. Correlate application logs with kernel events, volume metrics, storage provider events, and independent probe results.

## 3. Critical Write Paths to Map

A host or container may use multiple filesystems. When one volume fills up, only a subset of functions may be impacted; conversely, a shared mount can cause multiple components to fail together.

| Path / data type | Purpose | Risk when unwritable |
|---|---|---|
| Database data/WAL/redo log | Persist data and transaction logs | Writes rejected, crash recovery impacted, or database stops serving |
| Broker log/segments | Persist durable messages | Producers blocked/rejected, replication or consumers affected |
| Application logs | Record operational events | Loss of evidence, or log volume fills a shared volume |
| Temporary directories | Temp files, upload staging, spills | Requests fail, jobs fail to complete |
| Checkpoint/state stores | Save processing progress | Excessive replay, lost progress, or duplicate processing |
| Heap dumps/JFR/GC logs | Runtime diagnostics | Diagnostic writes fail; may fill volume if written excessively |
| Container writable layer | Runtime files, logs, and temp cache | Pod/container evicted or write operations fail |
| Backups/staging | Create copies and artifacts | Incomplete backups or consuming recovery headroom |

Map every write path to its volume, quota, owner, retention, and criticality. In particular, logs, dumps, and business data must not compete for the same space without proper quotas/reserves.

## 4. Impact on Applications and Dependencies

Disk full or I/O errors often produce a cascading chain beyond the initial file operation:

1. The application cannot write logs, temp files, or business data.
2. Requests hold workers/connections longer while waiting on I/O or retrying.
3. Queues and thread pools grow, leading to timeouts at other dependencies.
4. Databases/brokers cannot write durable logs and throttle or stop accepting writes.
5. Health checks may fail, triggering restart loops or failovers.
6. Standby nodes may absorb heavier load and quickly run out of space too.
7. Once storage is freed, backlogs, WAL replay, broker recovery, or cache rebuilds keep consuming I/O.

A local storage fault can become a wide outage if multiple services share a volume, node, or storage backend. Identify failure domains and the dependency graph before injecting faults.

## 5. Write Durability and Delayed Errors

A successful API-level write call does not necessarily mean data is durably stored on the device. Data may sit in page cache or runtime/OS buffers. Errors may surface during a subsequent flush or sync operation.

For files requiring durability, applications and storage protocols must follow appropriate semantics—for example, flushing/forcing data and metadata as required by the platform. For databases, rely on the engine's durability guarantees, transaction modes, WAL/redo logs, and sync settings; do not replace database protocols with ad-hoc file operations.

Checkpoints to verify:

- APIs acknowledge only after the contract's durability boundary is reached.
- Write/flush/fsync errors are propagated to callers or reflected in clear operation states.
- Partial writes or incomplete files are never treated as valid artifacts.
- Rename/replace and directory metadata operations match filesystem semantics.
- Restarts/recovery do not misread temp files or partial records.
- Acknowledged writes survive restarts/failovers per committed RPO.

If an operation returns a timeout or connection reset, the outcome may be unknown: data may have committed while the response was lost. Use operation IDs/idempotency keys and reconciliation before retrying to avoid duplicate side effects.

## 6. Protecting Capacity Before Incidents Occur

Prevention does not replace fault testing, yet it helps bound the blast radius:

- Separate volumes for durable data, logs, temp files, and diagnostic artifacts by criticality.
- Set separate quotas or budgets for logs, dumps, caches, and temp files.
- Use log rotation, retention policies, and artifact size caps.
- Monitor free bytes, inodes, quotas, and ephemeral storage alike.
- Maintain capacity reserves sufficient for WAL, metadata, recovery, and admin operations by design.
- Alert on consumption rate trends, not solely on free-percentage thresholds.
- Check data growth rates during soak tests and burst workloads.
- Maintain rehearsed procedures for expanding volumes/quotas.
- Clean up temp files by ownership/age policy; never delete data in an undetermined state.

Reserves must be calculated from write rate, detection time, response time, and recovery needs. No single free-space percentage fits every workload.

## 7. Expected Behavior When Writes Fail

Applications should respond boundedly and preserve consistent state:

- Return understandable errors or enter a designed degraded mode.
- Do not retry indefinitely when the cause is persistent `ENOSPC`/`EROFS`.
- Use bounded retries with backoff for potentially transient errors; distinguish persistent configuration/resource failures.
- Never acknowledge work before required data is durably persisted.
- Never mark checkpoints or offsets as processed if side effects have not committed.
- Use idempotency and operation state to handle unknown outcomes.
- Keep telemetry paths off the failing volume when possible, e.g., remote metrics/logging.
- Protect the critical path from non-essential logs/dumps exhausting capacity.
- Never let a logging failure mask the original business error.

Not every request must fail when a log volume fills up. If logging is best-effort, the application can shed logs or switch to a remote sink. However, if mandatory database WAL or checkpoints cannot be written, the service must reject writes or halt safely rather than reporting false success.

## 8. Backpressure, Queues, and Retries Under Storage Degradation

When I/O is slow or failing, producers may keep generating work faster than consumers can persist it. Growing queues raise memory usage, GC activity, and request latency.

Mechanisms to verify:

- Bounded queues and limits on pending I/O operations.
- Admission control to throttle incoming work when storage nears capacity.
- Timeouts for I/O and end-to-end deadlines.
- Bulkheads separating logs, background jobs, and critical transactions.
- Circuit breakers or health gating for storage dependencies when semantics fit.
- Retry budgets, backoff, and jitter; avoid synchronized retry storms as soon as the volume recovers.
- Load shedding for non-essential operations.
- Alerts and escalation when queue age or write errors rise continuously.

Retries cannot fix a full filesystem without newly available space. Aggressive retries can increase log volume, metadata churn, and contention. With `EIO`, blind retries can repeat operations against a failing device or leave business outcomes ambiguous.

## 9. Safe Fault Injection Design

Storage faults can destroy data if applied to the wrong volume. Run them only in isolated test environments, on dedicated volumes, with reproducible datasets and an approved recovery plan.

Before injecting:

1. Confirm exact host/container, mount, volume ID, and namespace.
2. Confirm no production data or out-of-scope tenants are present.
3. Capture snapshots/backups or use a reproducible dataset.
4. Lock in workload, duration, space limits, and stop conditions.
5. Verify the fault injector affects only the intended target.
6. Prepare fault removal and storage restoration steps.
7. Confirm collectors still write evidence to an independent location.

Never fill disks, remount read-only, detach volumes, or induce block device errors on shared machines. Never manually delete WALs, database files, or broker segments to free space.

## 10. Test Scenario Matrix

| Scenario | Fault condition | Behavior to verify |
|---|---|---|
| Block space exhaustion | Limit writable volume capacity in test environment | Writes fail explicitly, no false ACKs; queues and retries are bounded |
| Inode exhaustion | Limit number of creatable files | App detects file creation failure despite free bytes; temp cleanup follows policy |
| Quota exceeded | Apply user/project/container quota | Errors are classified and do not impact other volumes |
| Read-only filesystem | Test mount switches to read-only per fault plan | App stops writes safely; read path continues only if contract permits |
| I/O error | Storage test layer injects controlled read/write errors | Errors propagate properly; data is not falsely marked complete |
| High I/O latency | Raise latency or queue depth at storage test layer | Deadlines, backpressure, and worker pools are protected |
| Full temp directory | Isolate and cap temp volume | Uploads/jobs fail controlledly; main data volume is unaffected |
| Full log volume | Cap log path | Telemetry degradation does not corrupt transactions; independent alerting works |
| WAL/checkpoint write failure | Fault database/checkpoint volume in dedicated environment | Database/worker does not false-ACK; recovery and replay preserve invariants |
| Volume disconnect | Detach test volume per scenario | Service detects, transitions state, and recovers per runbook |

Do not combine multiple faults on the first pass when isolating root causes. Once each failure mode is understood, design dedicated compound scenarios, such as disk pressure combined with node failover.

## 11. Workload and Measurement Phases

A test should include these phases:

1. **Baseline:** run normal workload; measure I/O latency, free space, inodes, queues, and SLIs.
2. **Fault onset:** trigger disk full/read-only/I/O fault; record timestamp and verify target.
3. **Impact:** sustain planned workload to measure errors, latency, queue growth, and data behavior.
4. **Fault removal:** clear the fault condition or restore the device per runbook.
5. **Recovery:** continue workload while the service checks storage, replays logs, and drains queues.
6. **Post-recovery:** sustain workload longer to catch residual errors, file corruption, or repeated failures.
7. **Reconciliation:** cross-check operation ledger, database, broker, and checkpoints.

With open-loop load, record both offered rate and achieved throughput. If system slowdown causes the generator to throttle itself, results do not accurately reflect incoming request volume. If load must be reduced for safety, log the deviation and do not compare metrics as if workload were constant.

## 12. Metrics, Logs, and Evidence to Collect

### 12.1. Storage Metrics

- Free bytes and used bytes per mount/volume.
- Free inodes and inode utilization.
- User/project/container quotas and quota errors.
- Ephemeral storage usage and eviction events.
- Read/write IOPS, throughput, and p50/p95/p99 latency.
- Queue depth, await time, device errors, and timeouts.
- Filesystem mount state and remount events.
- Volume attach/detach, resize, and backend health.

### 12.2. Application/Dependency Metrics

- Counts of `ENOSPC`, `EDQUOT`, `EROFS`, `EIO`, or equivalent exceptions.
- Write/flush/fsync error rates and durations.
- Request success/error/timeout rates and p95/p99.
- Active workers, thread pools, connection pools, and queue depth.
- Database WAL/redo log growth, checkpoint lag, and recovery status.
- Broker append errors, producer errors, consumer lag, and redeliveries.
- Temp file counts/ages and cleanup failures.
- Restarts, crash loops, readiness, and failover events.

### 12.3. Logs and Artifacts

Correlate using `test_run_id`, `fault_id`, `operation_id`, `volume_id`, and `instance_id`. Store application exceptions, kernel/storage events, orchestrator events, fault injector logs, database/broker logs, timelines, and reconciliation reports. Record clock source/time zone and synchronize clocks to align events.

Do not store full sensitive payloads or unbounded dumps on the very volume under test. Collectors should ship artifacts to independent storage or maintain bounded buffers and explicitly report if evidence is lost.

## 13. SLIs/SLOs and Evaluation Criteria

SLIs must reflect user journeys and correctness, not merely disk state:

| Category | SLI | Example question |
|---|---|---|
| Availability | Ratio of requests completed properly | How many operations are still served when the write path fails? |
| Latency | p95/p99 and timeouts | How much does slow I/O lengthen user journeys? |
| Durability | Ratio of acknowledged writes preserved | Were any acknowledged writes lost after restart? |
| Correctness | Missing/duplicate/corrupt records | Does final data satisfy invariants? |
| Storage | Free bytes/inodes, quota, I/O latency | Which resource hit its limit first? |
| Recovery | Time to writable, time to SLO, backlog drain | When did the system truly recover? |

SLOs must be defined before testing: population, denominator, window, thresholds, and request types. Never set thresholds after viewing results. Under storage failures, controlled rejection of some writes may be acceptable; what is critical is never confirming success when data has not met the durability contract.

## 14. RTO and RPO for Storage Incidents

RTO requires clear start and end markers. For storage failures, the moment a filesystem becomes writable again is not necessarily when the service recovers. The service may still require database recovery, WAL replay, broker scans, checkpoint validation, and backlog draining.

Measure these milestones separately:

- `time_to_detect`: from fault onset until the system identifies the failure.
- `time_to_writable`: until storage is verified safe for writes.
- `time_to_service_ready`: until dependencies and request paths are ready.
- `time_to_sli_restore`: until the user journey meets SLO again.
- `time_to_reconcile`: until data and invariants are verified.

RPO must be evaluated from acknowledged writes and the recoverable data point. Record commit sequences/transaction IDs before the fault, the recovery point after the fault, and any missing operations. Do not use free space or mount state as RPO evidence.

## 15. Recovery After Disk Full, Read-Only, and I/O Errors

Recovery must address the root cause and verify data before reopening write paths.

### 15.1. Out of Space or Quota Exceeded

1. Identify which mount/path, block, inode, or quota hit its limit.
2. Identify consumers: logs, temp, dumps, WAL, data, cache, or artifacts.
3. Stop or throttle non-essential writers per runbook.
4. Expand volume/quota or clean up data only after verifying retention and ownership.
5. Verify free bytes/inodes/quota and the ability to create, write, and flush a test file.
6. Verify database/broker/checkpoints have resolved failed or pending write states.
7. Reopen traffic in stages and monitor SLIs, queues, and I/O latency.

Never delete WALs, transaction logs, broker segments, database files, or checkpoints just because they occupy large space. Those files may be essential for durability and recovery.

### 15.2. Filesystem Switched to Read-Only

1. Determine whether the mount was configured read-only or transitioned due to an error.
2. Collect kernel/filesystem/storage events and determine root cause.
3. Halt write paths or switch to degraded mode per contract.
4. Check filesystem/volume integrity using tools and procedures appropriate for the filesystem/provider.
5. Remount read-write only after resolving the root cause and when permitted by the runbook.
6. Verify database recovery, journal/WAL, and data before enabling write traffic.

Never blindly remount read-write when a filesystem switches to read-only due to metadata or device errors. Ignoring the underlying cause can corrupt data further.

### 15.3. I/O Errors

1. Identify whether errors occur on read, write, flush, or sync, and which volume/backend is involved.
2. Inspect device, kernel, controller, network storage, and provider events.
3. Limit retries and avoid continuing to write to resources not confirmed safe.
4. Identify which data is committed, pending, or has unknown outcome.
5. Execute recovery per database/filesystem/storage runbook.
6. Run integrity checks and reconciliation before declaring recovery.

Where partial writes or corruption may have occurred, do not check only file existence. Verify format, checksums, transaction consistency, or application invariants.

## 16. Hands-On Example: Log Volume Fills Up While Service Processes Requests

A Java service writes application logs and temporary files to the same volume. As traffic rises, log volume grows rapidly; temp uploads also grow. The volume hits its limit while the service is receiving requests.

**Hypothesis:** when the log/temp volume is full, the service must not acknowledge uploads not yet saved successfully; non-essential request paths are throttled; remote telemetry still alerts; main data volume and database WAL remain unaffected; after cleanup, new uploads succeed and acknowledged data is preserved.

**Preparation:** use a dedicated test volume, reproducible dataset, operation ID per upload, and steady workload. Record baseline free bytes/inodes, write latency, request SLIs, and log rate.

**Fault:** cap test volume capacity per approved scenario. Verify `ENOSPC`/`EDQUOT` on the target path. Keep workload running; record succeeded, failed, and unknown requests.

**Observation:** check exceptions, temp file counts, queues, worker utilization, remote telemetry, and database/WAL. Verify the service does not return success for non-durable uploads and does not retry infinitely.

**Recovery:** stop non-essential writers, free or expand capacity per runbook, verify volume writability, handle incomplete temp files, and resume workload. Measure time to SLO and queue drain.

**Reconciliation:** compare acknowledged operation IDs against file/object metadata and checksums; no missing, duplicate, or partial file is marked complete. If an acknowledged upload lacks corresponding data, the test FAILS even if the service returned to healthy.

## 17. Storage Failure Test Plan Template

```yaml
storage_reliability_experiment:
  experiment_id: upload-volume-enospc-01
  scope:
    environment: isolated_test
    volume_id: approved_test_volume
    mount_path: approved_test_mount
    protected_journey: upload_and_readback
  contract:
    durability_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_data_loss_window
    invariants:
      - no_acknowledged_upload_loss
      - no_partial_file_marked_complete
      - no_duplicate_operation_side_effect
  workload:
    model: open_loop
    offered_rate: approved_rate
    payload_profile: approved_fixture
    continue_during_recovery: true
  fault:
    type: disk_full
    fault_id: upload-volume-enospc-01
    target: approved_test_volume
    limit: approved_capacity_threshold
    verification: filesystem_and_application_error_evidence
  measurements:
    - free_bytes_and_inodes
    - quota_and_ephemeral_storage
    - write_flush_sync_error_rate
    - storage_latency_and_queue_depth
    - request_success_error_and_p99
    - time_to_writable_and_sli_restore
    - backlog_drain_time
    - acknowledged_operation_reconciliation
  acceptance:
    no_false_success_ack: true
    no_acknowledged_data_loss: true
    recovery_within_rto: true
    final_invariants_pass: true
  stop_conditions:
    - wrong_volume_or_environment
    - out_of_scope_data_impact
    - integrity_violation
    - dependency_safety_threshold_exceeded
```

The `approved_*` values must be replaced with actual limits and contracts. This template is not a configuration for filling production volumes.

## 18. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- The fault is injected on the right volume/path and independently verified.
- The application distinguishes space, read-only, and I/O errors through observed behavior.
- No false ACK is returned for data that has not reached the durability boundary.
- Retries, queues, and workers are bounded; errors do not cascade out of scope.
- Critical telemetry remains observable or any gaps are explicitly recorded.
- Storage and service recover within defined targets.
- RTO/RPO and final invariants pass; no acknowledged data loss or partial data is treated as complete.
- Artifacts suffice to trace fault, impact, recovery, and reconciliation.

**FAIL** when:

- Acknowledged writes are lost or data is corrupted beyond contract.
- The application reports success despite mandatory write/flush failures.
- Retry storms, unbounded queues, or restart loops broaden the incident.
- A filesystem is remounted read-write before its root cause is resolved.
- Recovery exceeds RTO or data loss exceeds RPO.
- Data invariants fail after reconciliation.

**INCONCLUSIVE** when the fault injector fails to produce the right error, the target cannot be verified, workload falls short, critical telemetry is lost, or no source of truth exists for reconciliation; with no other mandatory violation verified.

Do not conclude PASS just because the mount is writable again or free space increased. Verify that the service, dependencies, data, and user journeys have all recovered.

## 19. Stop Conditions and Safety Limits

Stop conditions must be defined prior to execution:

- Fault impacts the wrong volume, host, namespace, or tenant.
- Signs of corruption or data loss appear outside the test dataset.
- Shared database/broker volumes are affected.
- Error rate, queue age, or I/O latency exceeds stop thresholds.
- Node evictions or restart loops spread out of scope.
- Fault cannot be retracted or volume cannot be restored per runbook.
- Collectors can no longer store evidence and no independent channel exists.

Upon stopping, halt workload/fault per runbook, preserve necessary logs and metadata, protect remaining data, and recover following the storage/database owner's procedure. Never run ad-hoc filesystem repairs or delete files arbitrarily just to turn a test green.

## 20. Common Mistakes

- **Measuring only free bytes.** Misses inodes, quotas, ephemeral storage, and reserved capacity.
- **Lumping ENOSPC, EROFS, and EIO into one generic error.** Misses distinct recovery paths.
- **Checking only the write call.** Errors can occur at flush, sync, or close.
- **Retrying indefinitely on disk full.** Increases load and prolongs outages.
- **Sharing a volume between logs and critical data.** Logs can consume space needed for WAL/checkpoints.
- **Manually deleting WAL or segments.** Can destroy durability and recovery.
- **Remounting read-write immediately upon seeing EROFS.** Can overlook unresolved filesystem/storage errors.
- **Not checking inodes/quotas.** A volume with free bytes can still fail file creation.
- **Looking only at health checks.** The process may appear healthy while write paths and data remain unrecovered.
- **Stopping workload before recovery completes.** Fails to test whether backlog drain keeps up with new traffic.
- **Not reconciling acknowledged operations.** Misses lost or partial data.
- **Collecting artifacts on the failing volume itself.** Loses evidence right when investigation needs it.

Disk full, read-only filesystems, and I/O errors are three storage failure modes that can halt writes or cause faulty recovery. Reliability testing must isolate causes across blocks, inodes, quotas, mounts, and devices; sustain controlled workloads; observe write/flush, queue, and dependency behavior; then recover per runbook and reconcile acknowledged operations. Only when the service restores SLIs/SLOs, RTO/RPO, and verified data invariants does the team have evidence that storage failures are handled safely.
