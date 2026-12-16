# Alerting on Data Corruption, Recovery Failure, and Write Outcome Unknown

A file-based storage system must promptly detect three situations that heavily impact data correctness: committed data failing integrity verification, recovery failing to reconstruct a valid state, and the application being unable to determine whether a write operation committed. These three situations may all surface as `IOException`, timeouts, or failed health checks, yet their handling and urgency differ greatly.

If a committed record's checksum fails, the system must prevent corrupted data from being served. If recovery fails, the service has no basis to open readiness. If an error occurs after a candidate is published but before the acknowledgement is sent, the operation may have succeeded even though the caller received an error. Retrying with a new operation ID could apply duplicate changes.

This lesson explains how to design signals, metrics, logs, dashboards, and alerts for these three incident categories. It covers state definitions and severity, evidence identification, alert rule design, handling unknown write outcomes, response runbooks, a Java incident model, and fault-injection testing. The goal is to tell operators what is confirmed, what remains unknown, and what the safest next step is.

## 1. Three incidents requiring separate alerts

| Incident category | What is known | What cannot be inferred automatically |
|---|---|---|
| Data corruption | Bytes, records, manifests, or invariants failed verification | That physical hardware has definitely failed |
| Recovery failure | Recovery process failed to produce a serviceable state | That all backups are corrupted |
| Write outcome unknown | Caller received no final commit or abort proof | That the operation definitely failed or definitely succeeded |

Never lump all three into a single generic `storage error` alert. Alerts must specify failure class, phase, commit state, and blast radius so on-call responders pick the right runbook.

## 2. Defining states before creating alerts

The storage service should explicitly model operational states:

| State | Meaning | Serve requests? |
|---|---|---|
| HEALTHY | Reads/writes obey contract; integrity checks pass | Yes |
| DEGRADED | Subset of functionality restricted; safe subset remains available | Per policy |
| RECOVERING | Rebuilding state after restart or incident | No writes; reads only under explicit contract |
| NOT_READY | Serviceable state not yet verified | No |
| INCIDENT | Integrity/recovery issue under investigation | Block affected scope |
| STOPPING | Draining and closing resources | No new requests |

Liveness confirms only that the process is alive. Readiness must confirm that storage and required data passed verification. A process can be alive while strictly prohibited from serving data.

## 3. Observed failure and root cause are separate fields

Alerts should describe what the system directly observed:

- `CHECKSUM_MISMATCH`: actual digest differs from stored metadata digest.
- `RECORD_TRUNCATED`: parser needed more bytes and encountered EOF.
- `COMMITTED_SEQUENCE_GAP`: missing sequence inside the confirmed committed region.
- `RECOVERY_REPLAY_FAILED`: reducer/parser failed to replay the committed journal.
- `NO_VALID_CHECKPOINT`: no valid checkpoint/manifest found per policy.
- `WRITE_OUTCOME_UNKNOWN`: commit boundary unverified after an error.

Root causes are hypotheses requiring additional evidence:

- Media/device failure.
- Filesystem or network storage outage.
- Serializer/codec software bug.
- Corrupt manifest write or wrong generation swap.
- Wrong volume mounted.
- Permission or deployment configuration change.
- Process crash during a commit phase.

For example, a checksum mismatch is proof of corruption at the data layer; it does not prove physical disk failure. Keep observed failure and root-cause hypothesis separate across events, dashboards, and incident reports.

## 4. Severity matrix

Severity should reflect data scope, serviceability, and commit certainty:

| Level | Examples | Response |
|---|---|---|
| SEV-1 / Critical | Corruption in active committed data; no verified checkpoint/backup remaining; multiple unknown write outcomes on primary store | Block affected reads/writes, page incident commander and storage owner |
| SEV-2 / High | Recovery failed on one instance or shard; one volume cannot verify commits | Keep instance not-ready, fail over per rehearsed runbook |
| SEV-3 / Warning | Single backup verification failed while primary and replicas remain healthy; orphan temp growth | Investigate within SLA, verify alternate backups |
| SEV-4 / Info | Transient recovery retry succeeded; slow cleanup without commit impact | Monitor and log; no paging unless threshold breached |

This is a reference framework. Actual severity must weigh RPO/RTO, data criticality, replica topology, and shard isolation capability. A single corruption in committed financial data can be more severe than multiple transient I/O errors that leave data intact.

## 5. Alert design principles

A useful alert must answer:

1. What happened?
2. Which data or operations are affected?
3. Has commit state been confirmed?
4. Which parts of the service can still operate?
5. What should the responder do first?
6. What condition allows closing the alert?

Alerts must not simply say “storage unhealthy”. Include category, phase, store/generation ID, redacted object/segment reference, timestamp, error class, retry count, and runbook link or name.

## 6. Alerting on data corruption

Data corruption is detected when bytes or structures fail format/integrity contracts. Signals include:

- CRC/SHA checksum mismatch.
- Invalid manifest digest.
- Invalid header magic or format version.
- Payload length out of bounds or truncated record.
- Sequence gap in committed region.
- Missing or invalid commit marker.
- Index pointing to a nonexistent offset/generation.
- Record decodes cleanly yet violates business invariants.
- Unverifiable signature/HMAC/authentication tag.

Every detection should specify scope: a record, a segment, a generation, or the entire store. If only a derived index is corrupted and can be rebuilt from verified source data, its impact differs from corruption inside a committed journal.

## 7. Do not alert corruption on every read error

Distinguish:

| Observation | Classification |
|---|---|
| Read returns full bytes, checksum fails | Integrity failure |
| Read throws `IOException` before enough bytes arrive | I/O failure; do not conclude corruption yet |
| Parser hits EOF inside mandatory payload | Truncation/data format failure |
| EOF at end of stream when parser finished | Normal termination |
| `AccessDeniedException` on open | Access failure |
| `FileNotFound` when mount is unready | Path/mount failure |

Never promote every `IOException` to `DATA_CORRUPTION`. If I/O fails midway, apply bounded retries or inspect the volume; conclude bad bytes only with verification evidence.

## 8. Corruption in committed data vs. uncommitted tail

An append-only journal may end with an incomplete record after a crash. Recovery may discard that tail only if the protocol proves the record never committed.

| Error location | Action |
|---|---|
| Uncommitted tail lacking commit marker | Discard tail per protocol and log recovery event |
| Committed record failing checksum | Halt replay; integrity incident |
| Sequence gap in committed region | Halt replay; never skip over gaps automatically |
| Derived index invalid while source valid | Rebuild index candidate |
| Inconsistent manifest/`CURRENT` pointer | Never pick file by timestamp; run recovery policy |

Never apply a “skip bad record and continue” rule to committed data. Doing so can produce a syntactically valid yet business-incorrect state.

## 9. Alerting on recovery failure

Recovery failure occurs when the system cannot bring the store to a verifiable state per protocol. Examples:

- Unreadable `CURRENT` or manifest.
- No valid checkpoint found.
- Snapshot checksum mismatch.
- Replaying committed journal hits corruption.
- Inconsistent sequence or transaction chain.
- Deduplication metadata watermark mismatches snapshot.
- Mandatory index cannot be rebuilt.
- Recovery candidate fails invariant validation.
- Insufficient capacity to publish required checkpoint.
- Lock/ownership cannot be confirmed, risking concurrent recovery.

Recovery failure must keep the service in `NOT_READY` or an explicitly contracted degraded state. Never initialize an empty store just to let the application start cleanly.

## 10. Distinguishing recovery retries from recovery success

Recovery can encounter transient faults:

- Volume temporarily unattached.
- Network filesystem timeout.
- Lock held by another process.
- Storage backend temporarily unavailable.

Bounded retries can be reasonable if the operation is idempotent and does not alter the commit point. However, a successful retry does not erase prior failure records: log `recovery_attempt` and `recovery_completed` events sharing the same `recoveryRunId`.

Never retry indefinitely when:

- Committed checksums consistently fail.
- Format version is unsupported.
- Sequence gaps reproduce deterministically.
- Manifest points to missing artifacts.
- Recovery candidate violates invariants.

These are typically deterministic faults requiring investigation or restoration from verified sources.

## 11. Recovery state machine

A recovery flow should have observable states:

~~~text
START
  |
  v
ACQUIRE OWNERSHIP
  |
  v
VERIFY CURRENT / MANIFEST
  |
  v
LOAD CHECKPOINT
  |
  v
REPLAY COMMITTED JOURNAL
  |
  v
VERIFY INVARIANTS
  |
  v
PUBLISH RECOVERED CHECKPOINT
  |
  v
READY
~~~

Each phase emits start/success/failure events. On failure, record phase and `recoveryRunId`. Unpublished candidate checkpoints must never be treated as current. Readiness opens only after all mandatory steps pass.

## 12. Alerting on write outcome unknown

This is the hardest case: the application cannot confirm whether a write operation committed.

Example:

~~~text
write temp
force temp
publish CURRENT
process/network timeout before response
~~~

The caller receives a timeout, yet `CURRENT` may already point to the new generation. If the caller retries with a new operation ID, the change could be applied twice.

Write outcome unknown does not mean write failed. It means the system lacks sufficient evidence to classify the operation as `COMMITTED` or `ABORTED`.

## 13. Phases that produce unclear outcomes

| Failure phase | What may have happened | Next step |
|---|---|---|
| Before temp creation | No candidate exists | Verify operation never started |
| During temp write | Temp may hold partial bytes | Do not publish; verify and clean up per ownership |
| `force` temp returns error | Bytes may be partially or fully written without confirmed durability | Do not publish candidate; retain old target and log failure phase |
| Atomic move throws error | Provider may have partially executed or failed after state changed depending on semantics | Re-read commit pointer/target and operation ID |
| Directory force fails after publish | New target may be visible; power-loss durability unconfirmed | Hold write gate, inspect commit metadata and backend |
| Commit succeeded but response lost | Data committed; caller unaware | Look up receipt by operation ID |

Never return a generic `FAILED` for every case. When commit state is undetermined, return or record `UNKNOWN` so callers and operators do not blindly issue a new transaction.

## 14. Commit protocols must carry operation identity

Every logical operation should carry a stable operation ID across retries:

~~~text
operationId
objectId
expectedVersion
payloadDigest
targetGeneration
commitState
~~~

The operation ID must be persisted in the record, journal, or manifest/receipt within the same commit boundary as the mutation. Payload digest detects reuse of the same operation ID with different contents.

When a caller retries:

- Same operation ID and same digest, already committed: return stored result.
- Same operation ID and same digest, uncommitted: continue or retry per protocol.
- Same operation ID but different digest: idempotency conflict.
- No receipt found and commit point unclear: run reconciliation; never generate a new operation ID.

Storing receipts separately from file state without transactional coupling can leave a receipt existing without the object committed, or vice versa. Use journals, manifest generations, or commit protocols protecting both together.

## 15. Distinguishing UNKNOWN, COMMITTED, and ABORTED

Define three outcomes:

| State | Condition |
|---|---|
| COMMITTED | Commit point is verified and contains the corresponding operation/generation |
| ABORTED | Proof exists that the operation did not publish and candidate is unreferenced |
| UNKNOWN | Cannot yet safely verify commit or abort |

`UNKNOWN` is a real operational state, not a logging bug. It requires dedicated metrics, alerts, and reconciliation procedures.

Never convert `UNKNOWN` to `ABORTED` merely because the caller timed out. Never convert `UNKNOWN` to `COMMITTED` merely because a temporary file exists or has a recent timestamp.

## 16. Reconciliation after write outcome unknown

A safe reconciliation workflow:

1. Block retries from generating a new operation ID for the same intent.
2. Acquire ownership lock or fencing token.
3. Read `CURRENT`/manifest per protocol.
4. Verify checksums and generation.
5. Search for the operation ID in committed journals/receipts.
6. Compare payload digest and expected version.
7. If committed, record `COMMITTED` and return the existing receipt.
8. If proof shows the candidate never published and is unreferenced, record `ABORTED`.
9. If unverifiable, keep `UNKNOWN` and escalate the incident.
10. Open the write gate only once store and operation states are resolved per policy.

Do not simply search for filenames containing the operation ID; commit status must come from the commit point trusted by readers.

## 17. Isolation scope on corruption or unknown outcomes

Not every incident requires halting the entire system. Isolation scope depends on layout and consistency boundaries:

| Scope | Example response |
|---|---|
| Single independent object | Block that object; others continue if isolation is proven |
| Single segment in a shard | Block shard or range depending on that segment |
| Single generation | Do not open that generation; use fallback generation only per policy |
| Whole store | Transition to `NOT_READY` and halt writes |
| Cleanup artifacts only | Keep service healthy if commit point is verified and capacity is safe |

Do not isolate too narrowly when objects share an index or transaction log. Understand consistency boundaries before continuing partial service.

## 18. Alert rule for data corruption

Example rule:

~~~yaml
groups:
  - name: file-storage-integrity
    rules:
      - alert: CommittedDataChecksumMismatch
        expr: increase(storage_integrity_failures_total{scope="committed"}[5m]) > 0
        for: 0m
        labels:
          severity: critical
          category: data-integrity
        annotations:
          summary: "Committed file data failed integrity verification"
          description: "A committed record or artifact failed its checksum."
~~~

This is a Prometheus-style example; metric names and labels must match actual instrumentation. For committed corruption, do not wait for repeated occurrences before paging, as even one occurrence can compromise correctness.

Alerts should include store ID, generation, redacted segment/record reference, offset, expected/actual digest reference, and phase. Never put payloads or secrets into alerts.

## 19. Alert rule for recovery failure

Example:

~~~yaml
groups:
  - name: file-storage-recovery
    rules:
      - alert: StorageRecoveryFailed
        expr: increase(storage_recovery_failures_total[10m]) > 0
        for: 1m
        labels:
          severity: high
          category: recovery
        annotations:
          summary: "Storage recovery did not complete"
          description: "The instance remains not-ready; inspect recovery phase and runbook."
~~~

If recovery fails due to a deterministic integrity error, the alert may require immediate critical severity. If caused solely by an unattached volume while the orchestrator retries, use a separate alert for mount unavailability with thresholds tied to RTO.

## 20. Alert rule for write outcome unknown

Example:

~~~yaml
groups:
  - name: file-storage-write-outcome
    rules:
      - alert: StorageWriteOutcomeUnknown
        expr: storage_write_outcome_unknown > 0
        for: 0m
        labels:
          severity: high
          category: commit-uncertain
        annotations:
          summary: "A storage write has an unconfirmed commit outcome"
          description: "Do not retry with a new operation ID; reconcile the original operation."
~~~

The metric can be a gauge of operations currently in `UNKNOWN`. Once reconciliation resolves `COMMITTED` or `ABORTED`, decrement the gauge and increment an outcome counter. If unknown operations exceed age or count thresholds, escalate severity and block further writes per policy.

## 21. Alert rules should avoid false positives

Avoid:

- Alerting corruption on every `IOException`.
- Alerting recovery failure on every transient retry that succeeds.
- Alerting write unknown on normal `expectedVersion` conflicts.
- Alerting critical on temp cleanup failures after a verified commit.
- Alerting capacity based solely on usable bytes while ignoring quotas/inodes.
- Re-alerting on every scrape for the same unresolved incident.

Use failure categories, commit phases, and result states. Alerts should reflect unresolved incidents, not every valid request rejection.

## 22. Foundational metrics

A baseline metric set:

| Metric | Suggested type | Meaning |
|---|---|---|
| storage_integrity_failures_total | Counter | Checksum/format/invariant errors |
| storage_committed_corruption_total | Counter | Corruption in committed regions |
| storage_recovery_attempts_total | Counter | Recovery starts |
| storage_recovery_failures_total | Counter | Unsuccessful recoveries |
| storage_recovery_duration_seconds | Histogram | Recovery duration |
| storage_recovery_phase | Gauge/info | Current phase |
| storage_write_outcome_unknown | Gauge | Operations currently in `UNKNOWN` |
| storage_write_unknown_age_seconds | Histogram/gauge | Age of `UNKNOWN` operations |
| storage_write_reconciliation_total | Counter | Reconciliation outcomes |
| storage_write_force_failures_total | Counter | Force failures |
| storage_publish_failures_total | Counter | Publish failures |
| storage_readiness | Gauge | 1 if `READY`, 0 otherwise |
| storage_verified_generation | Gauge/info | Latest verified generation |
| storage_recovery_watermark | Gauge | Latest replayed sequence |

Never use object IDs, operation IDs, or full paths as unbounded-cardinality metric labels. Place those values in structured logs or incident records.

## 23. Dashboards for on-call responders

Dashboards should include panels for:

1. Readiness by instance, shard, and store.
2. Integrity failures by category and scope.
3. Recovery attempts, success/failure, and duration.
4. Current recovery phase and watermark.
5. Count and max age of `UNKNOWN` operations.
6. Commit/publish/force failures by phase.
7. Volume capacity, inodes/quotas, and I/O latency.
8. Backup verification age and restore-test status.
9. Count of quarantined objects/segments.
10. Replica lag or generation divergence if replication is used.

All panels should filter by environment and store identity. Dashboards must clarify whether an error affects one object, one shard, or the whole store.

## 24. Structured logs for integrity incidents

Example event:

~~~json
{
  "event": "storage_integrity_failure",
  "failureKind": "CHECKSUM_MISMATCH",
  "scope": "COMMITTED_RECORD",
  "storeId": "store-prod-03",
  "generation": "gen-208",
  "segmentId": "segment-17",
  "recordOffset": 8192,
  "expectedDigest": "sha256:...",
  "actualDigest": "sha256:...",
  "operationPhase": "VERIFY",
  "readiness": "NOT_READY"
}
~~~

Digests may be logged in full if policy permits; never log payloads or keys. Record references must be sufficient for responders to locate artifacts in copies/backups.

## 25. Structured logs for recovery failures

~~~json
{
  "event": "storage_recovery_failed",
  "recoveryRunId": "recovery-2026-12-09-001",
  "storeId": "store-prod-03",
  "phase": "REPLAY_COMMITTED_JOURNAL",
  "checkpointGeneration": "gen-208",
  "lastVerifiedSequence": 99120,
  "failedSequence": 99121,
  "failureKind": "COMMITTED_SEQUENCE_GAP",
  "readiness": "NOT_READY",
  "retryable": false
}
~~~

Keep `recoveryRunId` across retries to distinguish multiple attempts of the same recovery incident from independent incidents.

## 26. Structured logs for write outcome unknown

~~~json
{
  "event": "storage_write_outcome_unknown",
  "operationId": "op-7a91",
  "storeId": "store-prod-03",
  "objectRef": "customer-hash:...",
  "expectedVersion": 7,
  "candidateVersion": 8,
  "phase": "AFTER_PUBLISH_BEFORE_ACK",
  "commitState": "UNKNOWN",
  "payloadDigest": "sha256:...",
  "reconciliationRequired": true
}
~~~

Write this log via an independent observability channel whenever possible. If logs live on the failing volume itself, logs can be lost too; forward critical events to a telemetry collector or durable incident journal.

## 27. Java: model for storage incidents

Use explicit categories and phases rather than inferring from messages:

~~~java
enum StorageFailureKind {
    DATA_CORRUPTION,
    RECOVERY_FAILED,
    WRITE_OUTCOME_UNKNOWN,
    ACCESS_FAILURE,
    CAPACITY_FAILURE,
    STORAGE_UNAVAILABLE,
    TRANSIENT_IO,
    UNKNOWN
}

enum StoragePhase {
    OPEN,
    READ,
    PARSE,
    VERIFY,
    REPLAY,
    WRITE_TEMP,
    FORCE_TEMP,
    PUBLISH,
    FORCE_DIRECTORY,
    ACKNOWLEDGE,
    CLEANUP
}

enum CommitState {
    NOT_STARTED,
    NOT_PUBLISHED,
    COMMITTED,
    ABORTED,
    UNKNOWN
}

enum Severity {
    INFO,
    WARNING,
    HIGH,
    CRITICAL
}

record StorageIncident(
        String incidentId,
        String storeId,
        String operationId,
        StorageFailureKind failureKind,
        StoragePhase phase,
        CommitState commitState,
        Severity severity,
        String artifactRef,
        String errorClass,
        boolean retryable) {
}
~~~

The incident model contains no payloads. `artifactRef` is a controlled identifier such as generation/segment/offset, not necessarily an absolute path.

## 28. Java: do not classify generic IOException as corruption

Minimal classifier example:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.NoSuchFileException;

final class StorageFailureClassifier {

    static StorageFailureKind classify(
            Throwable failure,
            boolean checksumMismatch,
            boolean recoveryPhase,
            boolean commitOutcomeUnclear,
            boolean capacityFailure,
            boolean storageUnavailable,
            boolean transientIoConfirmed) {

        if (checksumMismatch) {
            return StorageFailureKind.DATA_CORRUPTION;
        }
        if (commitOutcomeUnclear) {
            return StorageFailureKind.WRITE_OUTCOME_UNKNOWN;
        }
        if (capacityFailure) {
            return StorageFailureKind.CAPACITY_FAILURE;
        }
        if (hasCause(failure, AccessDeniedException.class)
                || hasCause(failure, SecurityException.class)) {
            return StorageFailureKind.ACCESS_FAILURE;
        }
        if (storageUnavailable) {
            return StorageFailureKind.STORAGE_UNAVAILABLE;
        }
        if (hasCause(failure, NoSuchFileException.class)) {
            return StorageFailureKind.UNKNOWN;
        }
        if (transientIoConfirmed) {
            return StorageFailureKind.TRANSIENT_IO;
        }
        if (recoveryPhase) {
            return StorageFailureKind.RECOVERY_FAILED;
        }
        return StorageFailureKind.UNKNOWN;
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> type) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
            if (current.getCause() == current) {
                break;
            }
        }
        return false;
    }
}
~~~

This classifier assigns `TRANSIENT_IO` only when the adapter/provider has confirmed the error is retryable; generic `IOException` or `FileSystemException` remains `UNKNOWN`. `NoSuchFileException` is also `UNKNOWN` because it could stem from a wrong path, missing mount, cleanup race, or lost artifact. Capacity, storage unavailable, and access failure flags are passed from contextual diagnostics rather than guessed via substring matching on exception messages. If `recoveryPhase` is true while the specific cause remains unclassified, the result is `RECOVERY_FAILED`; recovery events should still record cause class and phase separately. In production, per-OS/filesystem adapters must map structured error codes to these evidence booleans.

## 29. Java: dedicated exception for undetermined outcomes

When an error occurs around a commit boundary, never throw a generic `IOException` that tricks the caller into retrying as if nothing was written. Use a dedicated exception/result:

~~~java
import java.io.IOException;

final class WriteOutcomeUnknownException extends IOException {
    private final String operationId;
    private final String targetGeneration;

    WriteOutcomeUnknownException(
            String operationId,
            String targetGeneration,
            Throwable cause) {
        super("Write outcome is unknown for operation " + operationId, cause);
        this.operationId = operationId;
        this.targetGeneration = targetGeneration;
    }

    String operationId() {
        return operationId;
    }

    String targetGeneration() {
        return targetGeneration;
    }
}
~~~

Callers must preserve `operationId` and call the status/reconciliation API. Never generate a new operation ID when retrying the same intent.

## 30. Retry rules by failure class

| Failure | Automatic retry? | Condition |
|---|---|---|
| Transient read I/O | Bounded | No integrity mismatch; volume identity intact |
| Access denied | Generally no | Requires fixing service identity/ACL/policy |
| Capacity exhausted | Do not loop indefinitely | Requires freeing/provisioning capacity per runbook |
| Committed checksum mismatch | No | Isolate and investigate independent sources |
| Deterministic recovery failure | No | Restore/rebuild per policy |
| Recovery lock busy | Bounded | Wait for current owner or verify stale owner |
| Write outcome unknown | Only after reconciliation | Use the same operation ID |
| Expected version conflict | Do not retry stale payload | `GET`, merge, and submit new `expectedVersion` |

Retry policies need exponential backoff, jitter, deadlines, and retry budgets. However, backoff never turns an integrity error into a transient error.

## 31. Runbook: when data corruption is detected

1. Identify store, generation, segment, record, and offset.
2. Verify whether the failure is a checksum/format/invariant mismatch or an I/O read failure.
3. Block serving the corrupted artifact; widen blocking scope if dependent data shares the segment/index.
4. Preserve related files, manifests, journals, and logs intact.
5. Record expected/actual digests and detection time.
6. Read independent replicas or backups in read-only mode.
7. Verify checksums of the copy before use.
8. Correlate OS, filesystem, volume, and deployment events.
9. Choose restore/rebuild per runbook; never modify checksums to match existing bytes.
10. Run integrity scans and smoke tests before opening readiness.

Never run repair tools or rewrite original artifacts before preserving evidence and determining scope.

## 32. Runbook: when recovery fails

1. Keep the instance `NOT_READY`; accept no writes.
2. Record `recoveryRunId`, phase, checkpoint generation, and last verified watermark.
3. Determine whether the error is transient or deterministic.
4. Check ownership locks to ensure no other recovery/writer is active.
5. Check volume identity, mount state, permissions, and capacity.
6. If committed data is corrupted, halt automatic retries.
7. Locate a verified checkpoint/backup per catalog and retention policy.
8. Restore into an isolated volume or namespace.
9. Run recovery and integrity verification on the restored copy.
10. Route traffic only after state, generation, and readiness are verified.

Never attach an unverified backup to a production writer. Preserve the failing source for investigation.

## 33. Runbook: when write outcome is unknown

1. Preserve operation ID, object ID, payload digest, and expected version.
2. Do not retry with a new operation ID.
3. Identify the last completed phase: write, force, publish, directory force, or acknowledgement.
4. Block subsequent updates to the same object/store if they could conflict with the undetermined operation.
5. Acquire ownership lock/fencing token.
6. Read the active commit pointer, manifest, journal, or record.
7. Verify generation, checksum, and operation receipt.
8. Classify as `COMMITTED`, `ABORTED`, or keep `UNKNOWN`.
9. If `COMMITTED`, return the existing receipt/result to the caller.
10. If `ABORTED` with proof, permit retry with the same operation ID per protocol.
11. If still `UNKNOWN`, keep the write gate closed and escalate.

Never infer `ABORTED` merely because no temporary file was found; the temp file may have been moved or cleaned up.

## 34. Alert deduplication and grouping

A single corruption can be discovered by multiple readers. If each reader fires an independent alert, systems page repeatedly and obscure one single incident.

Grouping keys may include:

- `environmentId`.
- `storeId`.
- `generation`.
- `failureKind`.
- `artifactRef` or `shard`.

Do not group every incident across the entire system into one alert. Nor should you use raw object IDs as group keys if that generates excessive alerts. Use normalized artifact references.

An incident should follow a lifecycle:

~~~text
OPEN -> ACKNOWLEDGED -> INVESTIGATING -> MITIGATED -> RESOLVED
~~~

Resolve only when recovery conditions are verified, not merely because a metric briefly drops to 0.

## 35. Suppression and maintenance windows

Suppression can be useful when:

- An active recovery job runs inside a maintenance window.
- A child alert is already covered by a broader volume-outage incident.
- A backup verification drill is running under controlled conditions.

Never suppress committed corruption or unknown write outcomes merely because maintenance is active. If maintenance is expected to trigger alerts, tag the change ID and owner; retain events in logs for audit.

## 36. Alert clear conditions

Define clear conditions before enabling alerts:

| Alert | Clear condition |
|---|---|
| CommittedDataChecksumMismatch | Artifact restored/rebuilt and verified; affected scope confirmed |
| StorageRecoveryFailed | Recovery complete, invariants passed, readiness opened per policy |
| StorageWriteOutcomeUnknown | Operation reconciled to `COMMITTED` or `ABORTED` |
| VolumeUnavailable | Volume identity correct, mount usable, and runbook probe passes |
| BackupVerificationFailed | Fresh backup or existing copy independently verified |

Never auto-clear a corruption alert solely because the process restarted cleanly. The process might have skipped the artifact or loaded another generation.

## 37. SLOs and error budgets

Availability measurements must align with contracts:

- Read availability: fraction of valid read requests served from verified generations.
- Write availability: fraction of writes committed and acknowledged within deadline.
- Recovery time: time from detecting an unavailable instance/store until state is verified and readiness opens.
- Integrity coverage: fraction of bytes/records or artifacts checked on schedule.
- Backup recoverability: fraction of backups successfully restore-tested within the policy window.

Do not use total 2xx requests as the sole SLO. A service returning 200 from stale or unverified state is still broken even when availability appears high.

Example:

| SLI | Illustrative formula |
|---|---|
| Verified read success | Successful reads from verified generation / eligible read requests |
| Confirmed write success | Writes with confirmed commit / eligible write requests |
| Recovery success | Successful verified recoveries / recovery attempts |
| Unknown write age | p95/max age of operations still `UNKNOWN` |
| Integrity scan coverage | Verified bytes / bytes scheduled for verification |

SLOs do not replace paging for committed corruption; a single severe fault can demand immediate action.

## 38. Monitoring backup and restore readiness

A backup that succeeds at copying does not prove restorability. Track:

- Timestamp of latest verified backup.
- Source generation and watermark.
- Checksum of every artifact.
- Backup manifest `COMPLETE` status.
- Key/credential recovery availability.
- Timestamp of most recent restore test.
- Actual measured RPO/RTO.
- Recovery result after restore.

Alert when backup verification is overdue per policy or a restore drill fails. Never delete old backups simply because a new backup was created; enforce retention requirements and delete only with proof that remaining backups satisfy RPO.

## 39. Capacity and permissions can cause recovery failures

Recovery failure is not always corruption:

| Symptom | Possibility | Check |
|---|---|---|
| `ENOSPC` writing checkpoint | Volume full | Usable bytes, quotas, inodes |
| `AccessDeniedException` | ACL/UID/GID/mount policy | Service identity and parent permissions |
| `NoSuchFileException` | Wrong mount/path or missing artifact | Volume identity, `CURRENT`, and manifest |
| Read-only filesystem | Filesystem switched read-only | Mount state and OS logs |
| Lock busy | Another process owns store | Process/lease/lock lifecycle |

Recovery failure alerts should carry the underlying `failureKind` so responders do not mistake capacity/access errors for data corruption.

## 40. Protecting telemetry from the storage failure itself

If incident logs are written solely to the failing volume, critical information can vanish along with the data. Therefore:

- Send logs/metrics to a collector outside the storage volume.
- Retain a small bounded in-memory buffer of incident events when the collector is temporarily unavailable.
- Never let logging blocks hang the critical write path.
- Maintain an internal counter of dropped events.
- Never log payloads or secrets in the name of “preserving evidence”.

For critical incidents, use an independent durable control-plane/monitoring backend. Never treat the failing file store itself as the single source of evidence.

## 41. Testing alert rules

Test alerts with synthetic data or test volumes:

- Corrupt a committed record and confirm critical alert firing.
- Corrupt an uncommitted tail and confirm recovery handles it per protocol without firing a false committed-corruption alert.
- Remove a manifest and confirm recovery failure.
- Make a test volume read-only or exhaust quota in a test environment.
- Inject a `force` failure before publish.
- Inject a failure after publish but before acknowledgement.
- Confirm `write outcome unknown` increments and reconciliation clears it properly.
- Emit the same integrity event from multiple readers and confirm alert grouping.
- Confirm alerts do not clear before the artifact is verified.
- Confirm normal `expectedVersion` conflicts do not trigger storage incidents.

Never induce corruption or fill production volumes for testing.

## 42. Testing write outcome unknown

Inject faults at boundaries:

~~~text
before temp write
after partial temp write
after temp force
before publish
after publish
after directory force
before response acknowledgement
~~~

After each fault:

1. Restart the process.
2. Run reconciliation with the same operation ID.
3. Verify the operation is classified as `COMMITTED` or `ABORTED` when evidence exists.
4. Verify `UNKNOWN` is retained if evidence is insufficient.
5. Retry with the same operation ID.
6. Confirm the payload is not applied twice.
7. Confirm the receipt returns the same result if the operation committed.

Killing the process tests only process-crash recovery; power-loss durability requires filesystem/device-layer test environments.

## 43. Testing recovery failures

Tests:

- No valid `CURRENT`.
- Manifest checksum mismatch.
- Missing snapshot.
- Sequence gap in committed journal.
- Deduplication metadata watermark mismatch.
- Mandatory index cannot be rebuilt.
- Insufficient space for checkpoint.
- Lock cannot be acquired.
- Backup candidate fails checksum.

Assertions:

- Readiness stays closed.
- Unverified candidates are never published.
- No empty store is created.
- Source evidence is preserved.
- Recovery failure events carry phase and run ID.
- Retries run only for permitted failure classes.

## 44. Testing data corruption

Tests:

- Flip a byte in payload.
- Modify header length.
- Modify generation ID.
- Modify checksum field.
- Truncate a committed record.
- Corrupt index while keeping valid source snapshot.
- Corrupt manifest or `CURRENT`.

Verify the system distinguishes source artifact corruption from rebuildable indexes. Prevent parsers from allocating memory from unbounded lengths. Prevent recovery from skipping committed corruption.

## 45. Common mistakes

- **Lumping all failures into `storage error`:** responders do not know which runbook applies. Classify by failure kind and phase.
- **Calling checksum mismatch a disk failure:** checksum proves only that bytes fail to match the digest. Investigate root cause separately.
- **Retrying corruption:** deterministic faults do not self-heal. Isolate and verify copies.
- **Opening readiness after a recovery attempt:** open only after recovery succeeds and invariants pass.
- **Creating an empty store on recovery failure:** can mask data loss. Stay `NOT_READY`.
- **Treating timeout as write abort:** publish may have happened. Reconcile operation ID.
- **Retrying writes with a new ID:** can duplicate mutations. Keep operation ID stable.
- **Treating temp files as commit proof:** only commit pointers/receipts confirm commits.
- **Clearing alerts when process looks healthy:** process may be reading another generation or skipping corrupted artifacts. Verify data first.
- **Storing incident logs solely on the failing volume:** telemetry can vanish alongside storage. Ship to an independent backend.
- **Alerting per individual reader:** causes paging storms. Group by store/generation/artifact.
- **Using 2xx as the sole SLO:** a successful response does not prove data committed and verified.

## 46. Recommended operational workflow

During a storage incident:

1. Identify category: `DATA_CORRUPTION`, `RECOVERY_FAILED`, or `WRITE_OUTCOME_UNKNOWN`.
2. Identify store, generation, object/segment, and operation phase.
3. Inspect commit state and affected data scope.
4. Transition readiness/write gates per safe policy.
5. Preserve source artifacts, journals, and metadata intact.
6. Inspect volume, capacity, permissions, and OS/provider telemetry.
7. For corruption, verify independent replicas/backups.
8. For recovery failures, record phase and latest verified watermark.
9. For unknown writes, reconcile using operation ID and commit point.
10. Retry only when failure class and commit state permit.
11. Run integrity checks, restore/recovery tests, and smoke tests.
12. Open readiness only after evidence confirms valid state.
13. Close alerts per clear conditions; record incident timeline and verified root cause.

## Conclusion

Storage alerting must separate corrupted committed data, incomplete recovery, and undetermined write outcomes. Corruption requires preserving evidence and isolating untrusted data; recovery failure must hold the service not-ready until state is recovered and verified; unknown write outcomes must be reconciled via operation IDs and commit points before retrying. Metrics, logs, and alerts must state failure kind, phase, scope, generation, and commit state while shipping telemetry off any potentially failing volume. Close incidents only once data and operations are verified—never solely because a process restarted or a metric briefly returned to normal.
