# Handling Deletion Failures and Scheduling Controlled Retries

## Lesson Objectives

Deleting a file seems straightforward: call `Files.delete` or `Files.deleteIfExists` and move on. In a running storage system, that call can fail because the file is still open, a directory is non-empty, permissions changed, the filesystem is temporarily unavailable, a network share disconnected, or another process is creating/deleting data concurrently.

Retrying immediately does not always solve the problem. If the error is permission denied, tight retries only generate load and log noise. If another process holds the file open, retrying too fast will keep failing. Unbounded retries can trap thousands of tasks in infinite loops. If deletion is non-idempotent or paths are reused, a retry can mistakenly delete a brand-new file.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, cleanup typically involves temporary files, old segments, expired generations, backup staging, lock artifacts, truncated logs, and quarantine directories. This lesson builds a stateful deletion workflow featuring error classification, bounded retries, and crash-recoverable persistence across restarts.

This lesson covers:

- The lifecycle of an object before deletion.
- Classifying delete errors into success, retryable, and intervention-required.
- Idempotency and guarding against deleting newly recreated files.
- Exponential backoff, jitter, deadlines, and retry budgets.
- Scheduling retries without blocking worker threads.
- Durable retry queues and recovery after crashes.
- Rename-to-trash, recursive deletion, and symlink safety.
- Java NIO implementation, metrics, and fault-injection tests.

Java examples in this lesson target Java 11 and later.

## 1. Why Can Deletion Fail?

Common causes include:

- A process still holds an open handle to the file.
- Readers or backup jobs still use the generation.
- A directory still contains child files.
- Permissions or ACLs forbid deletion.
- Antivirus, indexers, or backup agents hold locks on the file.
- The filesystem or network share is temporarily unavailable.
- Disk/network I/O errors occur.
- Paths changed, parent directories disappeared, or symlinks appeared.
- Another process recreated a file with the same name during cleanup.
- The process crashed mid-way through deleting multiple files.

Not every `IOException` warrants the same response. One error may be retryable on one provider yet indicate a permanent configuration failure on another.

## 2. Never Delete Solely Because a File Is Old

File age does not prove a file is unused. An old segment may still be pinned by readers; a backup file may still be referenced by a catalog; a temporary file may belong to a valid job paused for a long time.

Before deleting, verify:

- The file is no longer `CURRENT` or referenced by manifests.
- No reader leases or migration/backup pins remain.
- No transactions/recovery still need the file.
- The retention policy has expired.
- The file belongs to the expected generation/object.
- The cleanup job owns the object.

Cleanup must rely on lifecycle state and references, not solely on names or last-modified timestamps.

## 3. Deletion Lifecycle State Machine

An object can pass through these states:

~~~text
ACTIVE
  |
  v
RETIRING
  |
  v
TOMBSTONED
  |
  v
WAIT_FOR_PINS
  |
  v
DELETE_PENDING
  |
  v
DELETING
  |
  v
DELETED
~~~

Meanings:

- `ACTIVE`: file is in normal active use.
- `RETIRING`: stopped accepting new writes or no longer selected for new data.
- `TOMBSTONED`: no longer visible as an active object.
- `WAIT_FOR_PINS`: waiting for readers, backups, or other jobs to drop references.
- `DELETE_PENDING`: eligible for deletion with a durable task recorded.
- `DELETING`: a worker is actively running cleanup.
- `DELETED`: path/generation verified absent.

State transitions must be persisted durably per protocol. Never mark `DELETED` before deletion succeeds or target absence is verified.

## 4. Tombstones Separate Logical Delete from Physical Delete

An application may need to drop a record from lookup results immediately while unable to delete files yet because old readers remain open.

Tombstones separate the two concerns:

1. Logical delete: mark the record/generation ineligible for new requests.
2. Physical cleanup: delete files once all readers/backups/references finish.

With immutable generations, new manifests drop references to old generations; old generations stay intact for pinned readers. Cleanup runs once leases expire or are released.

Never delete files still used by readers just to keep directories tidy.

## 5. Choosing Safe Cleanup Timing

A generation becomes eligible for deletion only when:

- No longer in `CURRENT`.
- Unreferenced by active manifests.
- No reader pins remain.
- No backup/restore jobs need it.
- No migration or rollback window references it.
- The retention period has elapsed.
- Compliant backups/replicas exist if required by policy.

Across multiple processes, reference tracking must be inter-process. An in-JVM counter is insufficient if readers run in other processes.

Leases can store owner ID, generation ID, expiry, and heartbeat. Cleanup must verify leases per policy before deleting. Never rely on mtime alone, as clock skew or process pauses can misrepresent lease state.

## 6. Why Unbounded Retries Are Dangerous

An unbounded retry loop can:

- Keep tasks stuck in the system forever.
- Flood logs with thousands of lines per second.
- Exhaust cleanup worker pools.
- Overload filesystem metadata operations.
- Mask permission or path bugs.
- Delete the wrong file if paths are reused.
- Prevent graceful shutdowns or deployments from completing.

Retries must bound attempt count, maximum elapsed time, global rate, and escalation policies to manual intervention.

## 7. Classifying Deletion Outcomes

Classify by operational meaning rather than exception class alone:

| Outcome | Interpretation | Action |
|---|---|---|
| Deleted | File deleted | Mark complete |
| Already absent | File no longer exists | Treat as idempotent success |
| Retryable transient | Recognized temporary error | Schedule retry |
| Directory not empty | Child entries remain or new writer active | Clean children, verify ownership |
| Permission/configuration | Wrong ACLs, read-only, or permissions | Stop automatic retries, alert operator |
| Path/identity mismatch | Target is no longer expected object | Stop, do not delete |
| Unknown I/O failure | Unknown if safely retryable | Limited retries or route to review |

Never classify every `IOException` as retryable. Confirm the operation is safely repeatable and the underlying failure can realistically self-resolve.

## 8. NoSuchFileException Can Be Success

If the goal is ensuring a specific path no longer exists, the file already being deleted by a prior run or another process can count as success.

`Files.deleteIfExists` normally returns `false` when the target is absent. Certain races or providers can throw `NoSuchFileException`, such as a path component disappearing between resolution and deletion.

Treat absence as success only when:

- The path sits inside an authorized root.
- The task identifies the exact object/generation.
- Path/parent absence means the object was already reclaimed.
- Nothing reuses the same path for other objects.

If a parent directory disappeared unexpectedly, it may indicate store corruption; record a finding rather than silently assuming all cleanup succeeded.

## 9. AccessDeniedException Is Not Automatically Transient

`AccessDeniedException` can stem from:

- Incorrect ACLs/permissions.
- Process lacking delete privileges.
- Windows sharing violations or open handles.
- Read-only file/directory attributes.
- System security policies.

On some platforms, open files cause delete failures; on others, unlink succeeds while storage stays allocated until handles close.

Never retry `AccessDeniedException` infinitely. If provider-specific error codes indicate a transient sharing violation, retry per policy. If unable to distinguish, escalate to operator review or allow only a very small, bounded number of attempts.

Never parse localized exception messages as a stable API. For deeper classification, use provider/OS-specific adapters tested on the target platform.

## 10. DirectoryNotEmptyException Is a Distinct Signal

When deleting directories, `DirectoryNotEmptyException` may indicate:

- Child files have not been deleted yet.
- A process just created new files inside.
- Temporary files or lock artifacts have not finished.
- The cleanup job does not own the directory.

Directly retrying directory deletion without handling children repeats the same error. Inspect the subtree, lock out writers if needed, and delete only once empty.

If the directory is in an active region, never run recursive delete just to "wipe it clean".

## 11. Idempotency of Deletion Operations

Deletion is idempotent when re-running causes no unintended effect. `Files.deleteIfExists` helps because a second call returns `false` if the file is gone.

However, `deleteIfExists(path)` is idempotent for the same object/path only if no new object was created at that path.

Dangerous example:

1. Task A is scheduled to delete `records/current.data`.
2. The first delete fails.
3. A writer creates a new file at the exact same path.
4. Task A's retry deletes the brand-new file.

Always use immutable generation/object-ID paths, never reuse names before old tasks finish, and verify file identity when required.

## 12. Using Generation-Specific Paths

Instead of:

~~~text
records/current.data
~~~

Use:

~~~text
records/
  object-42/
    generation-0007.data
    generation-0008.data
~~~

A task deleting `generation-0007` cannot collide with `generation-0008`. `CURRENT`/manifests point only to the active generation.

Immutable paths serve as a crucial safeguard when retries run late or queues replay after days.

## 13. Verifying File Identity Before Deleting

To protect against path replacement, tasks can capture file keys or generation tokens at object creation. Before deleting, read attributes with `NOFOLLOW_LINKS` and compare identities.

`BasicFileAttributes.fileKey()` can be `null` or unstable across providers/restarts. Treat file keys as supplemental signals, not sole portable identifiers.

Stronger protection combines non-reused filenames/generations, manifest ownership, and directory permissions restricted to the service account. Never delete if identity mismatches the task.

## 14. Retrying Is Safe Only When Operations Are Repeatable

Before retrying, verify:

- Could the previous attempt have succeeded without the caller recording it?
- Could re-running delete a newer object?
- Does the operation have side effects outside the filesystem?
- Is task state persisted durably?
- Are other writers or readers contending?

If deletion succeeds and crashes before marking the task `DONE`, a retry observing the file absent can mark completion. That is a clean idempotent pattern.

If tasks emit notifications or update external catalogs, those side effects need separate operation IDs/deduplication.

## 15. Exponential Backoff

Rather than retrying every 10 ms, increase delays exponentially:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^{n-1})
\]

For example, with 250 ms base delay and 30 s max delay:

| Retry attempt | Delay before jitter |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1,000 ms |
| 4 | 2,000 ms |
| 5 | 4,000 ms |
| 6 | 8,000 ms |
| 7 | 16,000 ms |
| 8+ | 30,000 ms |

Backoff relieves pressure on the filesystem during prolonged errors. Tune values to SLAs, failure types, and typical system recovery times.

## 16. Jitter Prevents Synchronized Retries

If thousands of tasks fail at 12:00:00 and all retry in exactly 30 seconds, they slam the filesystem simultaneously at 12:00:30. This is retry synchronization or a thundering herd.

Full jitter picks a random delay within:

\[
retryDelay \sim Uniform(0,\ cappedBackoff)
\]

For example, with an 8-second cap, each task waits between 0 and 8 seconds. Equal jitter or decorrelated jitter can also be used, provided the policy is explicit and capped.

Jitter does not replace rate limits. At high task volumes, still cap total attempts per second.

## 17. Bounding Attempts and Elapsed Time

A retry policy needs at least:

- `maxAttempts`.
- `maxElapsedTime` or absolute deadline.
- `baseDelay`.
- `maxDelay`.
- Jitter mode.
- Retryable error classifier.
- System-wide retry budget.
- Dead-letter/manual-review policy.

Illustrative configuration:

~~~text
maxAttempts=8
baseDelay=250ms
maxDelay=30s
maxElapsed=10m
jitter=FULL
maxConcurrentDeletes=8
maxScheduledRetriesPerSecond=50
~~~

Do not treat these numbers as universal defaults. Background cleanup tolerates longer delays than online requests; temporary file deletion may have tighter deadlines than large backup reclamation.

## 18. Retry Budgets and Backpressure

Per-task caps alone are insufficient if millions of tasks retry simultaneously. Enforce system-wide bounds:

- Concurrent deletion workers.
- Retries dispatched per second.
- Total pending tasks.
- Bytes awaiting cleanup.
- Tasks per tenant/generation.
- Windowed retry budget.
- Max queue age.

When retry budgets deplete, defer or transition tasks to throttled states. Never let cleanup starve foreground reads/writes for I/O.

Backpressure keeps primary workloads responsive while cleanup advances in a controlled manner.

## 19. Do Not Sleep on Worker Threads

Simple yet inefficient:

~~~java
while (retry) {
    try {
        delete();
        break;
    } catch (IOException e) {
        Thread.sleep(1000);
    }
}
~~~

Threads remain occupied while waiting. With many tasks, the pool runs out of threads and stalls other work.

Use a `ScheduledExecutorService` or durable scheduler for subsequent attempts. Workers perform one attempt, save results, and release the thread.

On shutdown, pending tasks must be durably persisted or drained per policy.

## 20. Java: Computing Bounded Backoff with Full Jitter

~~~java
import java.util.concurrent.ThreadLocalRandom;

static long fullJitterDelayMillis(
        int retryNumber,
        long baseDelayMillis,
        long maxDelayMillis) {

    if (retryNumber < 1 || baseDelayMillis < 1
            || maxDelayMillis < baseDelayMillis
            || maxDelayMillis == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid retry policy");
    }

    long cap = baseDelayMillis;
    for (int i = 1; i < retryNumber && cap < maxDelayMillis; i++) {
        if (cap > maxDelayMillis / 2) {
            cap = maxDelayMillis;
        } else {
            cap *= 2;
        }
    }

    cap = Math.min(cap, maxDelayMillis);
    return ThreadLocalRandom.current().nextLong(cap + 1);
}
~~~

This guards multiplication against overflow and returns a delay in `0..cap`. `retryNumber` starts at 1 for the first retry. Production policies must validate `maxAttempts` and deadlines at the call site.

## 21. Classifying Exceptions with Explicit Policy

A simple classifier:

~~~java
import java.nio.file.AccessDeniedException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.NoSuchFileException;

enum DeleteFailureKind {
    ALREADY_ABSENT,
    CHILDREN_REMAIN,
    ACCESS_REQUIRES_REVIEW,
    TRANSIENT_RETRYABLE,
    UNKNOWN_IO
}

static DeleteFailureKind classifyDeleteFailure(Exception error) {
    if (error instanceof NoSuchFileException) {
        return DeleteFailureKind.ALREADY_ABSENT;
    }
    if (error instanceof DirectoryNotEmptyException) {
        return DeleteFailureKind.CHILDREN_REMAIN;
    }
    if (error instanceof AccessDeniedException) {
        return DeleteFailureKind.ACCESS_REQUIRES_REVIEW;
    }
    return DeleteFailureKind.UNKNOWN_IO;
}
~~~

This classifier intentionally avoids labeling every `UNKNOWN_IO` as retryable. OS/provider adapters can identify specific known transient errors, such as sharing violations or network unavailable. Only verified error codes trigger automatic retries.

`NoSuchFileException` counts as completion only after the task verifies the right target/generation and absence is the desired outcome.

## 22. Java: Single Idempotent Delete

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

enum DeleteResult {
    DELETED,
    ALREADY_ABSENT
}

static DeleteResult deleteOnce(Path target) throws IOException {
    boolean deleted = Files.deleteIfExists(target);
    return deleted ? DeleteResult.DELETED : DeleteResult.ALREADY_ABSENT;
}
~~~

This function executes a single attempt. Callers must verify the target belongs to an authorized root/generation and handle retry scheduling. Never pass arbitrary paths from requests or unvalidated task files.

If deletion fails, let the exception propagate so the classifier selects the next step. Never swallow `IOException` and return fake success.

## 23. Java: Scheduling the Next Attempt

Illustrative in-memory scheduler:

~~~java
import java.nio.file.Path;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

final class DeleteScheduler {
    private final ScheduledExecutorService scheduler;
    private final DeleteWorker worker;

    DeleteScheduler(
            ScheduledExecutorService scheduler,
            DeleteWorker worker) {
        this.scheduler = scheduler;
        this.worker = worker;
    }

    void schedule(DeleteTask task, long delayMillis) {
        scheduler.schedule(
            () -> worker.submitOneAttempt(task),
            delayMillis,
            TimeUnit.MILLISECONDS
        );
    }
}
~~~

`DeleteWorker` should use a bounded executor. The scheduler only dispatches; never run long recursive deletes on scheduler threads. This scheduler lives in memory and loses tasks on restart without a durable queue.

Do not create one `ScheduledExecutorService` per task. Share a bounded scheduler with explicit lifecycle management.

## 24. Durable Retry Queue

If cleanup must survive restarts, tasks must be persisted durably.

A task record may contain:

~~~text
taskId=delete-000042
operationId=cleanup-gen-0007
objectId=generation-0007
rootId=primary-store
relativePath=generations/gen-0007
generation=7
state=PENDING
attempts=3
notBeforeEpochMillis=...
deadlineEpochMillis=...
lastErrorCode=SHARING_VIOLATION
policyVersion=2
checksum=...
~~~

Do not persist arbitrary absolute paths and open them blindly. Store a `rootId` and a relative path validated under the configured root. Tasks need schema versions, checksums, and length/count limits.

If task metadata is corrupt, route to quarantine/manual review; never guess paths and proceed with deletion.

## 25. Ordering Task Writes and File Deletion

Durable queues must handle crashes at every point.

A safe sequence:

1. Write task `DELETE_PENDING` and force.
2. Worker writes `ATTEMPTING`/attempt number and forces if required by policy.
3. Execute delete.
4. If successful or target already absent, atomically write `DONE` and force.
5. If retryable, persist incremented attempts, error code, and new `notBefore`, then force.
6. If budget exhausted, write `NEEDS_REVIEW`/`DEAD_LETTER`.

If a crash occurs after step 3 before step 4, the task stays `ATTEMPTING`. On restart, retry checks the target: if absent, mark `DONE`. If present with matching identity, resume per policy.

Never mark `DONE` before deleting; crashing after `DONE` before delete leaves orphaned files behind.

## 26. Recovering ATTEMPTING Tasks

At startup, the queue scanner may encounter `ATTEMPTING` tasks left by crashed processes.

Procedure:

- Verify task checksum and schema.
- Verify `rootId` and relative path.
- Check generation/object identity.
- If target is absent, transition to `DONE`.
- If target remains with matching identity, transition to `PENDING` with a safe delay.
- If identity differs, transition to `NEEDS_REVIEW`.
- If root/filesystem is unreadable, keep the task and retry scanning per policy.

Never assume a process crash means the delete didn't execute. Deletion may have succeeded right before the crash.

## 27. Persisting Retry Schedules Durably

On retryable failures, persist `notBefore` and `attempts` before the worker returns. Use atomic replacement or a framed, checksummed append-only journal.

With individual task files:

1. Write updated task to a temp file in the same directory.
2. Force temp.
3. Atomically replace the task file.
4. Verify state.
5. Only then treat the retry schedule as saved.

With an append-only queue log, every task update needs a sequence/version so recovery selects the latest state. Queue compaction requires its own protocol.

`notBefore` uses wall clock because it must span restarts; in-process deadlines should use monotonic clocks. If the system clock jumps, schedulers must clamp delays and check deadlines per policy.

## 28. Queue Scanning and Dispatch

Never load millions of tasks and schedule them all into memory. Instead:

- Maintain an index ordered by `notBefore`.
- Read in pages/batches.
- Dispatch only due tasks.
- Cap in-flight tasks.
- Cap tasks per root/tenant.
- Gate deletion workers with a semaphore.
- Use bounded queues.
- When queues saturate, pause new cleanup ingestion or throttle producers.

If multiple processes drain the queue, claim/lease tasks atomically. Two workers must not execute the same task concurrently unless guarded by ownership/idempotency.

## 29. Task Claims and Leases

Tasks can carry:

~~~text
state=IN_PROGRESS
ownerId=cleanup-worker-3
leaseUntil=...
attemptId=...
version=12
~~~

Claiming must use compare-and-set or operate under a durable lock. Workers may update a task only while its version/owner matches.

If a worker crashes, lease expiration allows another worker to take over. Before retrying, the new worker must still check target identity and absence. Leases do not make deletion exactly-once; they bound contention.

## 30. Retrying Recursive Directory Deletion

Recursive deletion can delete part of a tree before hitting an error. Retries must tolerate partially deleted trees.

Java's `Files.walkFileTree` does not follow symbolic links by default. A visitor can delete files first and directories afterward:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTree(Path root) throws IOException {
    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory,
                IOException error) throws IOException {
            if (error != null) {
                throw error;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

If an entry fails, the exception stops traversal. Retries walk the tree again and safely skip missing files. Still, the root must be a retired area with no active writers; otherwise new files can appear between scan and delete.

## 31. Handling Symbolic Links During Tree Deletion

Never enable `FOLLOW_LINKS` when cleaning untrusted trees. Under default `walkFileTree`, symbolic links appear as entries so `visitFile` deletes the link itself instead of entering its target.

Before deleting `root`:

- Canonicalize `root` and confirm it sits inside the data root.
- Reject `root` being the filesystem root or an overly broad parent directory.
- Verify generation/object ID.
- Never follow symbolic links.
- Keep parent directories under strict access control.
- Never pass user-supplied paths directly.

Deleting a symlink does not delete the target it points to. That is intentional to prevent out-of-root data loss.

## 32. Directories Recreated During Recursive Deletion

If another process still writes into a directory, cleanup can delete newly created files or repeatedly fail with `DirectoryNotEmptyException`.

Solution:

1. Move directory state to `RETIRING`/`TOMBSTONED`.
2. Block new writers from receiving that path.
3. Wait for writer leases and reader pins per policy.
4. Rename into a trash zone if appropriate.
5. Delete the tree inside the writer-free zone.
6. Retain retry tasks for leftovers.

A retired directory must have a single cleanup owner. Never permit path reuse while old tasks remain pending.

## 33. Rename-to-Trash to Separate Logical Cleanup

A generation can be moved to trash using an atomic move on the same filesystem:

~~~text
generations/gen-000007
        |
        | atomic move
        v
trash/delete-000042
~~~

Once the rename succeeds, new readers can no longer discover the generation via active manifests. Workers can delete trash asynchronously.

Advantages:

- Fast logical removal.
- Avoids deleting whole trees inside critical sections.
- Retries cleanup on isolated trash paths.
- Separates active paths from paths undergoing deletion.

Conditions:

- Source and trash must reside on the same filesystem for atomic moves.
- No reader/backup references remain per policy.
- Trash names are unique and never reused.
- Metadata pointers update per transaction protocol.
- Rename durability must be tested on the deployment platform.

Renaming alone does not guarantee directory entries are durable across power loss on all providers.

## 34. Java: Renaming a Generation to Trash

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static Path moveToTrash(Path source, Path trashTarget)
        throws IOException {

    if (Files.exists(trashTarget)) {
        throw new IOException("Trash target already exists");
    }

    try {
        return Files.move(
            source,
            trashTarget,
            StandardCopyOption.ATOMIC_MOVE
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Atomic move to trash is not supported",
            e
        );
    }
}
~~~

Callers must hold the metadata lock, verify the source generation, and ensure `trashTarget` derives from a unique task ID. If a crash happens after moving but before updating the task, recovery inspects source/trash: missing source and matching-identity trash indicate the move completed.

Never fall back automatically to a non-atomic move if the protocol requires an atomic cutover.

## 35. Handling Errors Inside Recursive Visitors

`visitFileFailed` can be overridden to record per-entry errors, but mandatory errors must never be swallowed to report fake success.

Policy options:

- Retryable: save relative path, identity, and error to retry the entry.
- Permanent: move task to `NEEDS_REVIEW`.
- `DirectoryNotEmpty`: inspect child entries and writer ownership.
- Root identity mismatch: halt the entire job.
- Permission denied: halt subtree and alert operators.

If scanning continues past an error, the report must explicitly state the tree was not completely deleted. A partial result must never be marked `DELETED`.

## 36. Java: Bounded Retry Decisions

A worker can combine the classifier and policy:

~~~java
enum RetryAction {
    COMPLETE,
    RETRY,
    NEEDS_REVIEW
}

static RetryAction decide(
        DeleteFailureKind kind,
        int attempts,
        int maxAttempts,
        boolean deadlineExpired) {

    if (kind == DeleteFailureKind.ALREADY_ABSENT) {
        return RetryAction.COMPLETE;
    }

    if (deadlineExpired || attempts >= maxAttempts) {
        return RetryAction.NEEDS_REVIEW;
    }

    if (kind == DeleteFailureKind.TRANSIENT_RETRYABLE) {
        return RetryAction.RETRY;
    }

    return RetryAction.NEEDS_REVIEW;
}
~~~

In production systems, provider-specific adapters must return `TRANSIENT_RETRYABLE` only for verified transient error codes. Never classify all `UNKNOWN_IO` as retryable. `CHILDREN_REMAIN` requires child cleanup rather than re-scheduling the exact same directory delete.

## 37. Retry Deadlines and Clocks

Two types of time exist:

- Persistent schedule time: `notBefore`/deadline persisted to disk, usually epoch millis.
- In-process elapsed time: measured via `System.nanoTime` to resist clock adjustments.

Across restarts, old `nanoTime` values are meaningless. Read wall-clock `notBefore`, compute remaining delay, clamp to reasonable bounds, and schedule. If the clock jumps backward or forward abruptly, emit a clock-skew metric and apply operational policy.

Never let a task with a far-future `notBefore` tie up workers or occupy in-memory timers indefinitely.

## 38. Circuit Breakers for Filesystem Failures

If many deletions against the same root repeatedly fail because the filesystem is unavailable, continuing to dispatch worsens load.

A circuit breaker can:

- Open when transient error rates exceed threshold.
- Pause cleanup dispatching for that root.
- Wait out a cooldown.
- Permit a few probes to check filesystem recovery.
- Close the breaker when probes succeed.
- Escalate to operator alerts if errors persist.

Circuit breakers should be scoped per root/filesystem or backend rather than lumping everything into one global breaker. Permission denied is likely a configuration error needing immediate alerting, not a transient outage.

## 39. Retry Metrics and Logging

Track:

- Delete attempts.
- Delete successes.
- Already absent.
- Retries scheduled.
- Retries exhausted.
- Permanent failures.
- Tasks in queue.
- Oldest task age.
- Attempts per task.
- Bytes/files pending cleanup.
- Delay distribution.
- Worker concurrency.
- Circuit breaker state.
- `NEEDS_REVIEW`/dead-letter count.

Logs use task ID, object/generation ID, error code, attempt number, and delay. Avoid logging full absolute paths or sensitive data. Do not log full stack traces on every retry for identical recurring errors; log full details once and aggregate periodically.

## 40. Dead-Letter and Operator Review

When attempts/deadlines exhaust or errors are unrecoverable, move tasks to `NEEDS_REVIEW`/`DEAD_LETTER`.

Records should contain:

- Task ID and operation ID.
- Object/generation ID.
- Root ID and validated relative path.
- Attempt count.
- Last error code.
- Last failure timestamp.
- Policy version.
- Identity evidence.
- Actionable remediation guidance.

Operators can inspect permissions, open handles, reader leases, or filesystem health and then manually retry. Never delete dead-letter tasks just to empty the queue; preserve the audit trail and unresolved status.

## 41. Shutdown and Restart

On application shutdown:

- Stop accepting new cleanup tasks if needed.
- Schedule no new attempts after executor shutdown begins.
- Wait for in-flight attempts within a bounded shutdown timeout.
- Persist task state before returning worker threads.
- Leave unprocessed tasks in the durable queue.
- Close channels and locks in proper order.

On startup:

- Scan the durable queue in batches.
- Validate checksums/schemas/paths.
- Reconcile `ATTEMPTING` tasks.
- Detect already-absent targets.
- Restore `notBefore`/deadlines.
- Dispatch within concurrency/rate limits.
- Never fire the entire backlog simultaneously.

## 42. Lock Ordering and Preventing Deadlocks

Cleanup may need metadata locks, generation locks, and OS `FileLock`s. Establish a single consistent order, such as:

1. JVM coordinator lock.
2. Store metadata lock.
3. Generation ownership/lease.
4. OS `FileLock` if required by protocol.
5. Perform rename or delete.
6. Persist task result.
7. Release locks in reverse order.

Never hold store-wide locks while waiting out backoff delays. Hold locks only for a single attempt as needed; between retries, release locks so writers, readers, and other cleanup tasks can proceed.

If `deleteTree` is slow, claim the generation via durable state first and execute inside an exclusive trash area rather than holding global locks across traversal.

## 43. Distinguishing Delete Failures from Durability Failures

`Files.deleteIfExists` succeeding means the provider performed the operation under its semantics. It does not prove directory metadata is durable across power loss on all filesystems.

If crash durability is required:

- Write the intent/task before acting.
- Perform the delete/rename.
- Sync directory metadata if supported by the platform/provider and required by protocol.
- Write the completion marker in the defined order.
- Test power-loss/process-crash scenarios on the target filesystem.

Java NIO does not offer a uniform portable API to force directory entries across all providers. Never claim stronger durability than tested.

## 44. Testing Retries with Fault Injection

Do not test only happy-path deletes. Simulate errors and crashes:

| Scenario | Expected result |
|---|---|
| Target already absent | Idempotent `COMPLETE` |
| Delete succeeds, crash before `DONE` | Retry observes absent and marks `COMPLETE` |
| Initial transient error | Scheduled with backoff + jitter |
| Permanent error | `NEEDS_REVIEW`, no infinite retries |
| `maxAttempts` exhausted | `DEAD_LETTER` |
| Deadline expired | `NEEDS_REVIEW` |
| Directory retains children | Clean children or report partial |
| Writer creates new file | `RETIRING`/locks prevent race |
| Path switched generation | Identity mismatch, not deleted |
| Symlink points outside root | Delete link only or reject per policy |
| Two workers claim same task | Single valid owner |
| Restart while `ATTEMPTING` | Reconciled before retry |
| Corrupt queue metadata | Quarantined, never guesses paths |
| Filesystem unavailable | Circuit breaker / backpressure |
| Shutdown during delay | Task preserved in durable queue |
| Rename to trash then crash | Recovery detects source/trash state |

Test Windows sharing violations, POSIX open/unlink semantics, and network filesystems separately if supported.

## 45. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying every `IOException` | Infinite loops, masks config bugs | Explicit classification and bounded retries |
| Retrying immediately | Thundering herd and metadata load | Exponential backoff + jitter |
| Sleeping in worker threads | Thread pool exhaustion | Schedulers and bounded executors |
| In-memory retries only | Tasks lost on restart | Durable queues |
| Marking `DONE` before delete | Orphaned files left behind | Intent first, completion after |
| Deleting reusable paths | Mistakenly deletes new objects | Generation-specific paths |
| Relying on mtime alone | Deletes referenced files | Lease/reference lifecycles |
| Recursive delete on active dirs | Deletes live data or races | Tombstones, writer stop, trash |
| Following symbolic links | Out-of-root deletion | No `FOLLOW_LINKS` and root confinement |
| Holding global locks during backoff | Stalls entire store | Release locks between attempts |
| Always retrying `AccessDenied` | Ignores permission bugs | Operator review / provider adapters |
| Ignoring partial failures | Falsely reports `DELETED` | Report partial and keep task |
| Deleting dead-letters | Loses audit and unresolved items | Preserve review states |
| Calling delete secure erase | False physical-data guarantees | State explicit semantics and retention |

## 46. Implementation Procedure

When building retry-capable cleanup:

1. Define lifecycle states and deletion eligibility rules.
2. Tombstone/retire objects to block new writers.
3. Wait for reader, backup, migration, and rollback references to end.
4. Create durable `DELETE_PENDING` tasks carrying object/generation identity.
5. Validate root-relative paths and symlink policies.
6. Perform one idempotent delete attempt.
7. Classify failures via exception/provider adapters.
8. For recognized transient errors, compute exponential backoff + jitter.
9. Check `maxAttempts`, deadlines, and retry budgets.
10. Persist `notBefore`/attempt state before releasing the worker.
11. Dispatch via scheduler and bounded worker pools.
12. Reconcile `ATTEMPTING` tasks on restart.
13. Move exhausted tasks to `NEEDS_REVIEW`/`DEAD_LETTER`.
14. Monitor queue age, error rates, retries, and circuit breakers.
15. Mark `DELETED` only after target absence and identity are verified.

## Design Checklist

Before enabling automated cleanup, confirm:

- Have all manifests/references/reader leases cleared the file?
- Does a tombstone or retirement state block new writes?
- Do paths carry immutable generation/object IDs?
- Do tasks hold validated `rootId`s and relative paths?
- Are symlinks and TOCTOU handled?
- Is the delete operation idempotent?
- Is `NoSuchFile` distinguished from path/identity mismatches?
- Do `AccessDenied` and `DirectoryNotEmpty` have explicit policies?
- Are only recognized transient errors retried?
- Does backoff include an exponential cap and jitter?
- Are `maxAttempts`, deadlines, and retry budgets enforced?
- Do schedulers and workers have bounded concurrency?
- Are retry tasks durably persisted?
- Can crashes after delete before `DONE` reconcile?
- Can multiple processes claim/lease tasks safely?
- Do dead-lettering and operator review exist?
- Does cleanup release locks during backoff?
- Are metrics and alerts configured for queue age/error rates?
- Have OS/production filesystem and fault-injection tests run?

## Conclusion

Reliable delete-error handling starts with a clean lifecycle: objects must be retired, tombstoned, and cleared of all references before physical deletion. Retries are safe only when operations are idempotent, paths are tied to generation/object identity, and paths cannot be reused for new data.

Classify errors before retrying. Use exponential backoff with jitter, max attempts, deadlines, retry budgets, and bounded concurrency so cleanup does not cause cascading load. For work that must survive restarts, persist tasks durably and reconcile `ATTEMPTING` states because deletion may have succeeded right before a crash.

A well-engineered system can explain which files were deleted, which were already absent, which tasks are pending, and which need operator intervention and why. When cleanup combines state machines, durable queues, identity guards, and fault-injection tests, it becomes an observable and recoverable part of the storage lifecycle.
