# Logging by Operation, Data Lock, and Storage Generation

A file store can fail even when every individual read or write call returns success: a writer waits too long for a lock, another process holds an old lock, a new generation is created but not published, a manifest points to a segment that no longer exists, or a garbage collector deletes data while a reader is still using it. When only generic logs like “write failed” or “lock acquired” are recorded, operators find it difficult to determine which operation was affected, which generation the data belongs to, and which process is holding resources.

Operational monitoring needs to connect three perspectives: **data operations**, **lock lifecycle**, and **generation lifecycle**. Each significant operation has an operation ID; logs record start status, outcome, duration, and related objects. Lock events record resource, mode, wait/hold duration, owner, and fencing epoch. Generation events record source/target, manifest, sequence, validation, publish, retire, and reclaim. By correlating these events, we can trace a commit or an incident from a request down to a specific file without logging sensitive payloads.

## Why log by operation?

A record update request can go through multiple steps:

1. Authenticate store access permissions.
2. Acquire a lock for the partition or file.
3. Read the current generation.
4. Append the record to a segment.
5. Force the data.
6. Update the index or checkpoint.
7. Publish the new manifest/generation.
8. Release the lock and return the result.

If only a single “update succeeded” log is recorded, when recovery detects a missing sequence, it will be impossible to know which step completed. If every individual syscall is logged separately, the log volume can become too large and cannot be understood in terms of business semantics.

Log at **meaningful operation boundaries**: starting an append batch, committing a transaction, opening a generation, acquiring/releasing a lock, publishing a manifest, or running recovery. Small reads/writes inside a buffer usually do not need separate logs; they are observed via metrics and traces when needed.

## Three observation layers

| Layer | Question to answer | Examples |
|---|---|---|
| Operation log | Which operation ran, on which store/generation, and what was the outcome? | record.append.completed, snapshot.restore.failed |
| Lock log | Who is waiting for or holding which lock, and for how long? | storage.lock.wait_started, storage.lock.acquired, storage.lock.timeout |
| Generation log | Which generation was created, verified, published, retired, or reclaimed? | generation.created, generation.published, generation.reclaimed |

The three layers must share common identifiers such as storeId, operationId, generationId, lockResourceId, and epoch to correlate events. Aggregated metrics show trends; logs explain individual cases; traces connect steps across multiple components.

## Designing a structured log schema

Prefer JSON logs or structured logging over free-form string concatenation. Each event should have stable fields:

| Field | Meaning |
|---|---|
| timestamp | Event timestamp in UTC |
| level | INFO, WARN, ERROR |
| event | Stable event name, usable as a filter |
| service | Service name |
| instanceId | Running instance/process ID |
| processId | PID if useful in the deployment environment |
| storeId | Data store identifier |
| operationId | ID for a logical operation |
| traceId / requestId | Links to external request or trace |
| operation | Operation type: read, append, commit, recover, backup |
| resourceId | Logical ID of file, partition, or lock; avoid raw paths |
| generationId | Generation being read or created |
| sourceGeneration / targetGeneration | Source and target of migration/snapshot |
| sequence / offset | Relevant logical position or byte offset |
| lockMode / lockOwner | Lock mode and holding entity |
| epoch / fencingToken | Token preventing an old owner from continuing to write |
| durationMs | Operation or wait duration |
| bytes / recordCount | Volume processed |
| outcome | SUCCESS, FAILED, TIMEOUT, UNKNOWN |
| errorCode / exceptionType | Stable error code and exception type |

Not every event needs every field. Use a consistent schema, omitting inapplicable fields rather than filling in dummy values. Timestamps are used to read the timeline; duration should be measured with a monotonic clock such as System.nanoTime() so it is unaffected by system clock adjustments.

Example of an operation log:

~~~json
{
  "timestamp": "2026-12-09T04:20:31.412Z",
  "level": "INFO",
  "event": "record.append.completed",
  "service": "file-persistence",
  "instanceId": "node-03",
  "storeId": "orders",
  "operationId": "op-7f82",
  "traceId": "tr-93ab",
  "generationId": "gen-018",
  "segmentId": "seg-0042",
  "firstSequence": 88210,
  "lastSequence": 88217,
  "recordCount": 8,
  "bytes": 6144,
  "force": true,
  "durationMs": 4.8,
  "outcome": "SUCCESS"
}
~~~

Event names should be stable so dashboards and alerts do not depend on prose sentences. Do not put operationId, recordId, or unique paths into metric labels because cardinality will grow unboundedly; these values belong in logs.

## Logging start, completion, and failure

For long-running or multi-step operations, log a start event and a completion event with the same operation ID:

~~~text
storage.operation.started operationId=op-7f82 operation=append storeId=orders
storage.operation.completed operationId=op-7f82 outcome=SUCCESS durationMs=4.8 bytes=6144
~~~

On error:

~~~text
storage.operation.failed operationId=op-7f82 outcome=FAILED errorCode=DISK_FULL exceptionType=IOException
~~~

The start event helps detect stalled operations if no completion event follows. The completion event records duration and outcome. For very short, high-frequency operations, you may log only errors or use controlled sampling; however, commits, recoveries, lock timeouts, and generation publishes should have a complete audit trail.

Do not log a completed event before the success condition is actually satisfied. For example, if an append has a durability contract requiring force, log commit success only after force and required checkpoints complete. If an atomic move occurred but directory sync or the response failed, log outcome=UNKNOWN or event publish.outcome_unknown, then reconcile manifest/CURRENT; do not guess success or failure.

## Java example: logging wrapper by operation ID

This example uses SLF4J. In production, configure the backend to emit key-value pairs as JSON. The wrapper measures duration with nanoTime and preserves exceptions so the caller can decide whether to retry or report an error.

The SLF4J examples below place key-value pairs inside the message for readability in documentation. The backend does not automatically turn every `key=value`-formatted string into JSON fields. With SLF4J 2.x, structured fields can be logged directly:

~~~java
log.atInfo()
    .addKeyValue("event", "storage.operation.started")
    .addKeyValue("operationId", operationId)
    .addKeyValue("storeId", storeId)
    .addKeyValue("generationId", generationId)
    .log("Storage operation started");
~~~

If using an older SLF4J version, configure an encoder capable of parsing the chosen format or use a facade that supports structured logging. Tests should parse the final JSON output to ensure `event` and keys are actually JSON fields, not merely embedded in the message text.

~~~java
import java.util.UUID;
import java.util.concurrent.Callable;
import org.slf4j.Logger;

record OperationContext(
    String storeId,
    String operationId,
    String traceId,
    String generationId
) {
    static OperationContext create(
            String storeId, String traceId, String generationId) {
        return new OperationContext(
            storeId, UUID.randomUUID().toString(),
            traceId, generationId);
    }
}

final class OperationLogger {
    private OperationLogger() {}

    static <T> T execute(
            Logger log,
            OperationContext context,
            String operation,
            Callable<T> action) throws Exception {

        long started = System.nanoTime();
        log.info(
            "storage.operation.started operationId={} storeId={} traceId={} operation={} generationId={}",
            context.operationId(), context.storeId(), context.traceId(),
            operation, context.generationId());

        try {
            T result = action.call();
            long durationMs =
                (System.nanoTime() - started) / 1_000_000;
            log.info(
                "storage.operation.completed operationId={} storeId={} traceId={} operation={} generationId={} durationMs={} outcome=SUCCESS",
                context.operationId(), context.storeId(),
                context.traceId(), operation, context.generationId(),
                durationMs);
            return result;
        } catch (Exception failure) {
            long durationMs =
                (System.nanoTime() - started) / 1_000_000;
            log.error(
                "storage.operation.failed operationId={} storeId={} traceId={} operation={} generationId={} durationMs={} outcome=FAILED exceptionType={}",
                context.operationId(), context.storeId(),
                context.traceId(), operation, context.generationId(),
                durationMs, failure.getClass().getName(), failure);
            throw failure;
        }
    }
}
~~~

The wrapper above is a minimal example. If an operation has multiple outcomes such as conflict, timeout, or unknown, use separate events and explicit outcome codes. For serious `Error`s, policy may require logging at the process handler level; do not catch every `Throwable` and continue operating.

Do not generate a new operation ID for each retry if you want to group retry attempts under the same request. You can keep `requestId` stable and generate a separate `attemptId` for each attempt. That allows dashboards to distinguish one request that failed after three retries from three independent requests.

## Tracking data lock lifecycle

A lock event must describe resource, mode, owner, and timing:

| Event | When logged | Key fields |
|---|---|---|
| storage.lock.wait_started | Started waiting for lock | lock ID, mode, operation ID |
| storage.lock.acquired | Lock acquired successfully | wait duration, owner, epoch |
| storage.lock.timeout | Deadline expired | wait duration, resource, mode |
| storage.lock.released | Lock released | hold duration, outcome |
| storage.lock.release_failed | Lock release failed | exception, owner, resource |
| storage.lock.owner_stale | Stale owner/lease detected | owner ID, last heartbeat, epoch |
| storage.lock.fencing_rejected | Stale token rejected | supplied/current epoch |

Measure separately:

- **Wait time:** from the start of the request until acquire succeeds or times out.
- **Hold time:** from successful acquire until release.
- **Contention:** number of failed `tryLock` attempts or number of waiters.
- **Timeout rate:** ratio of requests failing to acquire the lock within the deadline.

High wait time usually indicates contention or a stalled owner. High hold time may result from an overly broad critical section, slow I/O, force inside the lock, or code failing to release the lock on exception. Correlate lock events with operation ID to identify which operation held the lock for a long time.

Do not log every `tryLock` polling attempt. Log one `wait_started` event, one `acquired`/`timeout` event, and optionally a warning event when a threshold is exceeded. Detailed polling belongs in metrics or trace sampling.

## Owner and fencing token

A PID alone is not sufficient to identify an owner because PIDs can be reused. A lock owner should have:

- Unique `instanceId` or process boot ID.
- PID and hostname/container ID for diagnostics.
- `lockResourceId` and mode.
- `operationId` holding the lock.
- `acquiredAt`, `holdDurationMs`.
- Monotonically increasing epoch or fencing token if supported by the protocol.

An expired lease does not automatically prove the old process has stopped. A paused process can resume after its lease expires. A fencing token lets the storage layer reject operations from an owner carrying a token lower than the current token. Logs should record both the issued token and any rejected token.

Java `FileLock` is often advisory, and semantics depend on the provider/FileStore. All processes must follow the same protocol. Within the same JVM, overlapping locks can throw `OverlappingFileLockException`; do not interpret this exception as the lock having been acquired. The lock file must have a stable identity and must not be deleted/recreated while a process might still hold a handle.

## Java example: logging FileLock acquire and release

The following example uses a pre-provisioned lock file and does not recreate it if missing. It waits using `tryLock()`, logs an event on acquire/timeout, and measures hold duration on release.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;

final class LoggedFileLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;
    private final Logger log;
    private final String lockResourceId;
    private final String operationId;
    private final String ownerId;
    private final long fencingEpoch;
    private final long acquiredNanos;

    private LoggedFileLock(
            FileChannel channel,
            FileLock lock,
            Logger log,
            String lockResourceId,
            String operationId,
            String ownerId,
            long fencingEpoch,
            long acquiredNanos) {
        this.channel = channel;
        this.lock = lock;
        this.log = log;
        this.lockResourceId = lockResourceId;
        this.operationId = operationId;
        this.ownerId = ownerId;
        this.fencingEpoch = fencingEpoch;
        this.acquiredNanos = acquiredNanos;
    }

    static LoggedFileLock acquire(
            Path precreatedLockFile,
            String lockResourceId,
            String operationId,
            String ownerId,
            long fencingEpoch,
            Duration timeout,
            Logger log) throws IOException, InterruptedException {

        if (timeout == null || timeout.isNegative()) {
            throw new IllegalArgumentException("Invalid timeout");
        }
        long started = System.nanoTime();
        long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException overflow) {
            timeoutNanos = Long.MAX_VALUE;
        }
        log.info(
            "storage.lock.wait_started lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE",
            lockResourceId, operationId, ownerId, fencingEpoch);

        FileChannel channel = FileChannel.open(
            precreatedLockFile,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        boolean transferred = false;
        try {
            while (true) {
                FileLock acquired = null;
                try {
                    acquired = channel.tryLock();
                } catch (OverlappingFileLockException busyInThisJvm) {
                    // Another thread/process in the same JVM holds an overlapping lock.
                }

                if (acquired != null) {
                    long now = System.nanoTime();
                    long waitMs = TimeUnit.NANOSECONDS.toMillis(now - started);
                    log.info(
                        "storage.lock.acquired lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE waitMs={}",
                        lockResourceId, operationId, ownerId, fencingEpoch, waitMs);
                    transferred = true;
                    return new LoggedFileLock(
                        channel, acquired, log, lockResourceId,
                        operationId, ownerId, fencingEpoch, now);
                }

                long elapsed = System.nanoTime() - started;
                if (elapsed >= timeoutNanos) {
                    long waitMs =
                        TimeUnit.NANOSECONDS.toMillis(elapsed);
                    log.warn(
                        "storage.lock.timeout lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE waitMs={}",
                        lockResourceId, operationId, ownerId, fencingEpoch, waitMs);
                    throw new IOException("Timed out acquiring file lock");
                }
                Thread.sleep(10);
            }
        } finally {
            if (!transferred) {
                channel.close();
            }
        }
    }

    @Override
    public void close() throws IOException {
        long holdMs =
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - acquiredNanos);
        try {
            lock.release();
            log.info(
                "storage.lock.released lockResourceId={} operationId={} ownerId={} fencingEpoch={} holdMs={} outcome=SUCCESS",
                lockResourceId, operationId, ownerId, fencingEpoch, holdMs);
        } catch (IOException failure) {
            log.error(
                "storage.lock.release_failed lockResourceId={} operationId={} ownerId={} fencingEpoch={} holdMs={}",
                lockResourceId, operationId, ownerId, fencingEpoch, holdMs, failure);
            throw failure;
        } finally {
            channel.close();
        }
    }
}
~~~

This example illustrates only an exclusive lock on a provider supporting `FileLock`. If the thread is interrupted while waiting, `finally` closes the channel and the lock is not considered acquired. The lock file must be created and access-protected during store initialization; if the file does not exist, open fails and the system should report a configuration error rather than silently creating a new lock file.

`fencingEpoch` in the example must be issued by a coordinator or durable metadata with a monotonically increasing counter. `FileLock` does not generate this token. Every write operation must check the current epoch at the storage boundary; if the epoch is only logged without being checked on write, the token will not stop an old owner from continuing to operate.

To allow multiple readers in the same JVM to use a shared lock, you can use an internal read/write lock and a single shared OS lock representing all readers in the process. Do not let each thread try to acquire overlapping shared `FileLock`s on the same file.

## Tracking generation lifecycle

Generation is a critical consistency boundary of a file store. Events should reflect state transitions, not just log “file created”:

| Event | Timing | Data to record |
|---|---|---|
| generation.create_started | Start creating generation | operation ID, source/target, reason |
| generation.created | Staging directory/manifest created | generation ID, parent, epoch |
| generation.validation_started | Start verification | manifest digest, file count |
| generation.validation_failed | Checksum/schema/invariant mismatch | error code, logical file/sequence |
| generation.validated | All checks passed | digest, bytes, record count |
| generation.publish_started | Preparing to switch CURRENT | old/new generation, transaction ID |
| generation.published | Pointer commit confirmed | current generation, epoch, duration |
| generation.publish_outcome_unknown | Durable outcome cannot be determined | transaction ID, reason |
| generation.retired | No longer active | retire epoch, retention deadline |
| generation.reclaimed | Safely deleted by GC | bytes/files, GC run ID |

Every event must include `storeId` and `generationId`. For publish, record `sourceGeneration`, `targetGeneration`, `oldEpoch`, `newEpoch`, `manifestDigest`, and `transactionId`. This allows startup reconciliation after a crash to locate the exact publish attempt.

Example timeline:

~~~text
generation.create_started operationId=op-91 targetGeneration=gen-019
generation.created operationId=op-91 targetGeneration=gen-019 parent=gen-018
generation.validation_started operationId=op-91 targetGeneration=gen-019
generation.validated operationId=op-91 targetGeneration=gen-019 records=240018
generation.publish_started operationId=op-91 source=gen-018 target=gen-019 epoch=43
generation.published operationId=op-91 current=gen-019 epoch=44
generation.retired operationId=op-91 generation=gen-018 epoch=44
~~~

If the process crashes after the atomic move but before the `generation.published` event, startup reads `CURRENT` and the manifest. If `CURRENT` already points to the target generation and the transaction ID matches, log a reconciliation event such as `generation.publish_reconciled`; do not run publish again as a new transaction.

## Distinguishing state transitions from progress logs

State transitions are infrequent milestones and must be preserved in full. Progress logs may appear many times during a long operation:

- bytes copied or records processed.
- segment count scanned.
- checkpoint sequence.
- compaction input/output bytes.
- backup file count.

Do not log every record or every byte. Log progress by batch, percentage, or sufficiently large time intervals. If an operation handles millions of records, one event per batch of 10,000 records may be enough to track; the actual number should be chosen based on throughput and logging cost.

Progress events must include `operationId`, `generationId`, and `lastCompletedSequence` or durable offset. Do not use an in-RAM counter as proof of commit. If the process restarts, progress can be reconstructed from the journal/checkpoint, and `observedProgress` must be distinguished from `durableCheckpoint`.

## Metrics that should accompany logs

Logs explain a single occurrence; metrics indicate whether an issue is widespread or an isolated case. Useful metrics:

| Metric | Type | Used to detect |
|---|---|---|
| storage_operation_duration_seconds | Histogram | p50/p95/p99 of read/append/commit/recovery |
| storage_operation_errors_total | Counter | Error rate by operation/error code |
| storage_bytes_read_total / storage_bytes_written_total | Counter | I/O volume |
| storage_force_duration_seconds | Histogram | Slow force/fsync |
| storage_lock_wait_seconds | Histogram | Lock contention |
| storage_lock_hold_seconds | Histogram | Prolonged critical sections |
| storage_lock_timeouts_total | Counter | Failures to acquire lock |
| storage_locks_held | Gauge | Number of locks currently held by type/resource class |
| storage_generation_active | Gauge | Currently active generation |
| storage_generation_retired | Gauge | Number of generations awaiting reclaim |
| storage_generation_publish_total | Counter | Publish successes/failures |
| storage_gc_backlog_bytes | Gauge | Space awaiting reclamation |
| storage_recovery_duration_seconds | Histogram | Recovery duration |

Metric labels should have low cardinality, such as `operation`, `outcome`, `lock_mode`, `error_code`, and `store_class`. Do not use operation ID, trace ID, raw filename, or generation ID as Prometheus labels; they create too many time series. Detailed IDs belong in logs.

## Symptom-based and threshold-based alerts

Example alerts to tune according to SLOs:

- p99 commit latency exceeds threshold across multiple consecutive windows.
- Lock wait p95 increases or lock timeouts occur continuously.
- A lock is held longer than the critical section limit.
- A generation remains in `PUBLISH_OUTCOME_UNKNOWN` state unreconciled.
- A staging generation persists for a long time with no progress.
- The number of retired generations or GC backlog bytes grows continuously.
- Recovery duration exceeds RTO.
- Force latency spikes or I/O errors appear.
- No successful backup/manifest verification within the policy window.

Alerts should contain the store ID or store group, event/error code, dashboard link, and sample operation ID if available. Avoid alerting on a single log line without a threshold or repeat condition, as it creates noise.

## Protecting sensitive data in logs

Operational logs should not become a second copy of business data:

- Do not log payloads, record bodies, secrets, tokens, passwords, or encryption keys.
- Do not log raw paths containing usernames, tenant names, or personal information unless necessary.
- Use internal IDs or keyed hashes/pseudonyms when objects must be correlated.
- Escape control characters to prevent log injection.
- Limit field lengths and exception message lengths.
- Restrict log read permissions, encrypt logs in transit/at rest, and set retention policies.
- Separate audit logs from diagnostic logs if legal or tamper-resistance requirements differ.

If audit-grade evidence is needed, store audit events in a location with separate write permissions, append-only/immutable storage, and integrity verification. Asynchronous logging frameworks can drop events on process crash; do not use them as a replacement for WAL, journal, or commit records. Data required for recovery must reside in the store's durable format, while operational logs support observation and investigation.

## Sampling, rotation, and log durability

Not every operation needs full logging at INFO:

- Commits, generation publishes, lock timeouts, recovery failures, and integrity errors: log in full.
- High-frequency successful reads: use metrics, trace sampling, or controlled DEBUG.
- Long-running progress: log by batch or interval.
- Repeated errors: rate-limit while still incrementing counters and keeping representative samples.

Log rotation must enforce size limits, file count limits, and retention. If logs serve as an audit trail, rotation must preserve ordering and not delete events before they are archived. When disk is nearly full, logs must not exhaust space reserved for data files, WAL, or manifests. You can use a separate partition/quota for logs and define a policy prioritizing error/audit events.

## Querying logs for diagnostics

### A slow operation

Filter by `operationId` or `traceId`, and stitch together:

1. `operation.started`.
2. `lock.wait_started`/`acquired`.
3. `append`/`read`/`force`/`checkpoint`.
4. `generation publish` if applicable.
5. `lock.released`.
6. `operation.completed`/`failed`.

If wait time is high while hold time is low, the issue is contention before the critical section. If wait is low while hold is high, inspect I/O, force, or code inside the lock.

### A lock held for a long time

Locate `lockResourceId`, `ownerId`, `operationId`, and `acquiredAt`. Cross-check with process heartbeats and operation logs. Do not delete the lock file solely because the owner no longer emits heartbeats; verify that the process has stopped or that the old fencing token is no longer accepted.

### Unknown generation publish outcome

Filter by `transactionId` and source/target generation. Read manifest/`CURRENT` to reconcile. If `CURRENT` already points to target and the manifest is valid, log `publish_reconciled`. If it still points to source, you may resume publish after verifying staging. If the pointer or manifest is inconsistent, switch to read-only/repair.

### Growing GC backlog

Cross-check `generation.retired`, reader leases, backup retention, migration pins, and lock wait. A candidate pinned for a long time may indicate a leaked reader, a stalled backup job, or an overly long grace period. Do not shorten the grace period just to make dashboards look better without proving old readers have finished.

## Example of generation logging

A generation build/validate/publish flow should share the same operation ID and transaction ID:

~~~java
import org.slf4j.Logger;

final class GenerationEvents {
    static void publishStarted(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String sourceGeneration,
            String targetGeneration,
            long oldEpoch) {
        log.info(
            "generation.publish_started operationId={} transactionId={} storeId={} sourceGeneration={} targetGeneration={} oldEpoch={}",
            operationId, transactionId, storeId,
            sourceGeneration, targetGeneration, oldEpoch);
    }

    static void publishCompleted(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String targetGeneration,
            long newEpoch,
            String manifestDigest,
            long durationMs) {
        log.info(
            "generation.published operationId={} transactionId={} storeId={} targetGeneration={} newEpoch={} manifestDigest={} durationMs={} outcome=SUCCESS",
            operationId, transactionId, storeId, targetGeneration,
            newEpoch, manifestDigest, durationMs);
    }

    static void publishUnknown(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String sourceGeneration,
            String targetGeneration,
            String reason) {
        log.error(
            "generation.publish_outcome_unknown operationId={} transactionId={} storeId={} sourceGeneration={} targetGeneration={} reason={}",
            operationId, transactionId, storeId,
            sourceGeneration, targetGeneration, reason);
    }

    private GenerationEvents() {}
}
~~~

`publishCompleted` must only be called after the pointer/manifest commit is confirmed per the durability contract. If an atomic move occurred but directory sync or the I/O outcome is unknown, call `publishUnknown`, preserve the transaction ID, and reconcile on restart. Do not log the manifest digest if the digest could leak data; normally metadata digests are non-sensitive, but an explicit policy is still required.

## Testing observability

Logs also need to be tested as part of the operational contract:

1. Every successful operation has started/completed events with the same operation ID.
2. Failed operations have a failed event and a stable error code.
3. Lock wait produces acquired or timeout; no acquired event appears before the lock is obtained.
4. Lock release logs hold duration and outcome.
5. Generation publish logs source, target, transaction ID, and epoch.
6. Unknown publish outcomes are reconciled after restart.
7. GC/retire events include generation ID and GC run ID.
8. Retries have distinct attempt IDs while preserving the original request/correlation ID.
9. Logs do not contain forbidden payloads, secrets, or raw paths.
10. Sampling does not drop integrity errors, lock timeouts, or publish failures.
11. Rotation does not delete unarchived audit events.
12. When the log sink is unavailable, fallback behavior is defined and does not break the commit protocol.

You can use a test appender to verify event names and key fields. With a JSON encoder, parse the JSON in tests instead of doing verbatim string comparisons where field order may vary. Verify that logging failures do not turn a successful commit into a false rollback; logging is for observation, while the commit protocol determines data state.

## Incident operational procedure

1. **Identify store and timeframe:** retrieve store ID, instance ID, trace/operation ID.
2. **Trace the operation:** correlate started, lock, I/O, force, generation, and outcome.
3. **Inspect locks:** owner, mode, wait/hold duration, and fencing epoch.
4. **Inspect generations:** `CURRENT`, manifest digest, source/target, and publish outcome.
5. **Cross-check durable state:** journal, checkpoint, and file metadata; do not rely solely on logs.
6. **Choose action:** idempotent retry, reconcile, recovery, or read-only/repair.
7. **Record outcome:** error code, recovery time, and verified root cause.
8. **Monitor post-fix:** verify p99, lock contention, generation backlog, and integrity metrics return to normal.

## Implementation checklist

- [ ] Every major operation has an operation ID and stable event names.
- [ ] Started/completed/failed events can be correlated by operation ID.
- [ ] Logs record store, generation, sequence/offset, and transaction where applicable.
- [ ] Lock wait, acquire, timeout, and release record durations.
- [ ] Owners include instance ID and fencing epoch when supported by the protocol.
- [ ] Generation create, validate, publish, retire, and reclaim emit events.
- [ ] Unknown publish outcomes have a reconciliation procedure.
- [ ] Metrics include histograms for latency and lock wait/hold.
- [ ] Metric labels have low cardinality.
- [ ] Payloads, secrets, keys, and sensitive raw paths do not appear in logs.
- [ ] Log rotation does not exhaust data store capacity.
- [ ] Audit logs are protected separately if tamper-evident evidence is needed.
- [ ] Tests verify events and correlation across success, failure, timeout, and crash.

## Conclusion

Effective operational monitoring of a file store requires linking operation logs, lock lifecycles, and generation lifecycles with stable IDs. Log events at meaningful boundaries, measure lock wait/hold and operation durations separately, and record source/target generations alongside transaction/epoch values during publish. Use metrics to detect trends, logs to investigate individual operations, and traces to connect requests across steps. Do not log payloads or secrets, do not treat a logging framework as a WAL, and do not conclude commit success from a single event. When a publish outcome is unknown, cross-check `CURRENT`, manifests, and journals before retrying; when locks or generations are in an inconsistent state, prioritize preserving data and move to reconciliation/repair.
