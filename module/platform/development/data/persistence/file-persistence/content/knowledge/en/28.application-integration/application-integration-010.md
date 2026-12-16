# Separating Maintenance Work from the Primary Request Path

## Lesson Objectives

A file-backed application must serve online requests while also running maintenance tasks such as compaction, backups, index rebuilds, checksum scans, and cleanup. These tasks can be long-running, I/O-intensive, and lock-holding. Running them on request threads increases latency, starves workers, and can stall normal traffic.

This lesson designs how to offload maintenance work to background workers with bounded queues, durable task intents, cross-process coordination, retries, checkpoints, shutdown, and recovery. Examples use Java 11 or later.

## 1. Distinguishing Request Work from Maintenance Work

Request work produces direct responses for callers: lookups, reads, writes, publishing a record, or reading a manifest. Maintenance work preserves store health: compaction, backups, index rebuilds, checksum scans, cleanup, WAL checkpointing, migrations, and restore preparation.

Requests have tight deadlines. Maintenance tasks typically run longer, split into chunks, and can be scheduled. Request handlers should only validate, authorize, and persist a task intent; background workers execute the heavy work.

## 2. Why Running Maintenance on Request Threads Causes Problems

Compaction can read multiple segments, write large outputs, allocate buffers, and hold metadata locks. If an endpoint executes it inline, HTTP workers stay occupied; clients timing out and retrying can trigger duplicate compactions. Once the pool saturates, even tiny lookups queue behind maintenance.

Separating threads allows distinct concurrency and priority limits, yet does not automatically isolate disk bandwidth, page cache, CPU, heap, or file handles. Resource budgets are still required.

## 3. Overall Architecture

~~~text
Request -> validate/authorize -> persist task intent -> accepted(taskId)
                                           |
                                           v
                                  durable task queue
                                           |
                                    scheduler/claim
                                           |
                                    bounded workers
                                           |
                                  storage coordinator
                                           |
                                       file store
~~~

The durable queue is the source of truth. The scheduler merely wakes workers; an in-memory executor must never be the sole holder of queued tasks.

## 4. Handoff and Response Contract

Use explicit task states:

| State | Meaning |
|---|---|
| `ACCEPTED` | Task intent persisted durably |
| `DUPLICATE` | Matching idempotency key; returns existing task ID |
| `REJECTED` | Queue/budget cannot accept the task |
| `RUNNING` | Claimed by a worker |
| `SUCCEEDED` | Work completed |
| `FAILED` | Terminal failure |
| `NEEDS_REVIEW` | Operator intervention required |

Never report a backup complete when merely enqueued. Return `ACCEPTED` only after the task intent has been persisted per the durability policy.

## 5. Bounded Queues and Admission Control

Bound queues by task count, in-flight bytes, disk reserve, worker concurrency, and oldest task age. When full, reject or defer tasks with an explicit status. Never silently drop an accepted task.

`CallerRunsPolicy` is inappropriate when submitting from request threads because it executes maintenance directly on the request thread. Use `AbortPolicy` or a rejection handler that never runs the task on the caller.

## 6. Java: Bounded Executor

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

static ThreadPoolExecutor newMaintenanceExecutor() {
    return new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy()
    );
}
~~~

Size the pool from workload measurements. Even a dedicated pool can saturate disk if worker counts or byte budgets are set too high.

## 7. Durable Task Intents and Outboxes

If a request updates lifecycle metadata and enqueues cleanup, the two updates need a consistency protocol. Succeeding on metadata while losing the task leaves orphans; persisting the task while metadata fails can let a worker delete an active object.

Use a journal/outbox or transaction protocol to persist the state transition and task intent in one logical commit. Persist before returning `accepted`. When dispatch is rejected, the task remains safely in the durable queue.

## 8. Idempotency Keys

Clients may retry requests after timeouts. Tie the key to the operation and input generation, such as `compact store-primary gen-42`. Duplicate requests receive the existing task ID.

Never deduplicate solely by task type: two backups targeting different snapshot points are distinct tasks. Workers also need commit markers to detect side effects completed prior to a crash.

## 9. Task State Machine

~~~text
PENDING -> CLAIMED -> RUNNING -> SUCCEEDED
                         |  \
                         |   -> FAILED / NEEDS_REVIEW
                         v
                     RETRY_WAIT -> PENDING
~~~

Persist state/version and attempt metadata. Recovery must reconcile `CLAIMED`/`RUNNING` tasks after restarts, because side effects may have completed before `SUCCEEDED` was written.

## 10. Leases and Fencing Tokens

Multiple processes may observe the same task. Claiming requires an atomic version update or lock protocol. Leases permit reclaiming tasks after worker crashes, yet an old worker can wake up after its lease expired.

Use monotonically increasing fencing tokens verified at publish/commit points. A stale worker must never update `CURRENT` or delete a generation merely because it previously held the task.

## 11. Chunking Long-Running Work

Large checksum scans or compactions should proceed in chunks by segment, file, byte range, or time slice. Each chunk writes a checkpoint/progress marker. At chunk boundaries:

1. Complete the current record/frame.
2. Force/checkpoint per policy.
3. Release locks that need not be held across chunks.
4. Check cancellation, deadline, and disk budget.
5. Schedule the next chunk.

Never yield in the middle of an uncommitted metadata transition.

## 12. Bounding I/O and Disk Usage

Thread limits alone do not control load. Set max bytes per chunk, max duration, max concurrent streams, max open channels, max temporary disk usage, and write-rate budgets where supported.

Compaction must reserve enough space for outputs while source files still exist. Backups must pin snapshots and track retained generation bytes. When free space drops low, pause non-urgent tasks before the volume fills.

## 13. Coordinating Compaction with Generations

Compaction reads a pinned source generation and writes a separate output generation. After verifying checksums/indexes and forcing artifacts, the worker acquires the metadata lock, verifies the expected `CURRENT`/fencing token, and only then publishes the pointer.

If requests published a newer generation while compaction ran, output built on the old base may be stale. The worker must rebase, abort, or merge per protocol. Never overwrite `CURRENT` blindly.

## 14. Backups and Cleanup with Lifecycle Gates

Backups pin the snapshot/checkpoint and all referenced artifacts, recording the high-water mark and WAL range. Cleanup deletes only generations no longer referenced by `CURRENT`, manifests, reader pins, backup/restore/migration pins, or rollback retention windows.

Tasks should carry immutable generation identities. Workers must revalidate before copying or deleting, even if the task sat in the queue for hours.

## 15. Priority and Fairness

Priorities can distinguish: critical recovery, disk-pressure cleanup, scheduled backups, compaction optimization, and full integrity scans. Weighted scheduling prevents low-priority tasks from starving.

Never let callers assign arbitrary high priorities. Authorization and policy govern priority. Coalesce duplicate triggers when they target the same snapshot/generation and semantics permit.

## 16. Retries and Deadlines

Background task retries require error classification, exponential backoff, jitter, max attempts, deadlines, and a retry budget. Persist `notBefore` and error codes. Never retry permission denied like a transient network glitch, and never hammer disk full with rapid retries.

Before each retry, re-verify that the target generation/source remains valid and check whether output already published. Exhausted tasks transition to `NEEDS_REVIEW` or dead-letter queues.

## 17. Scheduled Maintenance

Schedulers require explicit timezones, missed-run policies, overlap policies, and idempotency keys per scheduled window. If a prior backup is still running, policy may skip or coalesce new triggers rather than growing an unbounded backlog.

Jitter schedules across instances so multiple nodes do not trigger heavy backups or compactions simultaneously. Audit every schedule trigger, skip, start, and completion.

## 18. Cancellation

Cancellation takes effect only at safe checkpoints. Before starting, a task transitions to `CANCELLED`. Between chunks, the worker persists progress and halts. During an atomic publish, the worker must either finish or record an explicit recovery state.

Never treat `Thread.interrupt` as a rollback. Underlying I/O may not stop immediately; workers need explicit cancellation flags and checkpoints.

## 19. Shutdown and Startup Recovery

Shutdown: stop accepting new tasks, persist intents, stop dispatching, wait for the active chunk within a timeout, checkpoint, release locks/pins, and leave unfinished tasks in the durable queue.

Startup: replay the queue, validate checksums/schemas, reconcile `RUNNING`/`CLAIMED` tasks, check commit markers, restore leases/fencing, and dispatch within concurrency and rate limits. Never fire the entire backlog simultaneously.

## 20. Metrics Protecting the Request Path

Track both simultaneously:

| Request | Maintenance |
|---|---|
| p50/p95/p99 latency | Queue depth / oldest task age |
| Throughput / error rate | Active workers by type |
| Request worker saturation | Bytes read/written |
| Timeouts / rejected requests | Lock wait/hold duration |
| Cache hit/miss | Free disk / temp usage |
|  | Retries / dead-letter / pin age |

If request p99 climbs alongside maintenance I/O, lower worker concurrency or byte budgets. Alert on impact and SLOs, not just task counts.

## 21. Operator Controls

Provide pause/resume controls per task type or root, ensuring pauses are durable and never interrupt an active commit. Support cancel, retry, inspect, quarantine, and dead-letter review with an audit trail.

Alert when queue age exceeds deadlines, disk reserve drops low, backups miss windows, leases go stale, fencing conflicts occur, or retry budgets exhaust.

## 22. Java: Dispatcher Never Running Tasks on Caller

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

final class MaintenanceDispatcher {
    private final ThreadPoolExecutor executor;

    MaintenanceDispatcher(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    boolean submit(Runnable task) {
        try {
            executor.execute(task);
            return true;
        } catch (RejectedExecutionException full) {
            return false;
        }
    }
}
~~~

With durable tasks, the dispatcher receives a task ID. If the executor rejects submission, the task stays pending in the journal and the scheduler retries dispatching later. Catch only rejection per contract; other failures must be recorded.

## 23. Java: Worker Running a Single Chunk

~~~java
interface ChunkedTask {
    String taskId();
    boolean runNextChunk() throws Exception;
    void checkpoint() throws Exception;
    boolean isCancelled();
}

final class ChunkWorker implements Runnable {
    private final ChunkedTask task;
    private final Runnable reschedule;

    ChunkWorker(ChunkedTask task, Runnable reschedule) {
        this.task = task;
        this.reschedule = reschedule;
    }

    @Override
    public void run() {
        try {
            if (task.isCancelled()) {
                task.checkpoint();
                return;
            }

            boolean complete = task.runNextChunk();
            task.checkpoint();

            if (!complete && !task.isCancelled()) {
                reschedule.run();
            }
        } catch (Exception failure) {
            throw new RuntimeException(
                "Maintenance failed: " + task.taskId(),
                failure
            );
        }
    }
}
~~~

This is a skeleton. The coordinator must persist claims, progress, and retry state. Construct a fresh invocation per dispatch from the task ID; never submit the same mutable `Runnable` concurrently.

## 24. Testing Isolation and Saturation

Tests must verify:

- Full queues never cause request threads to execute maintenance.
- Rejected dispatches never lose already accepted tasks.
- Worker concurrency stays within bounds.
- Request p95/p99 latency remains measured while maintenance runs.
- Pausing between chunks never corrupts state.
- Restarts recover pending/running tasks.
- Stale workers cannot publish.
- Backups pin generations.
- Cleanup never deletes generations holding active reader pins.

Use latches and barriers to control interleaving; avoid fixed sleeps.

## 25. Fault Injection

Inject crashes or errors at:

- After persisting the task, before responding.
- After claiming, before `RUNNING`.
- Mid-chunk, before checkpointing.
- After writing output, before forcing.
- After forcing, before publishing.
- After publishing, before `SUCCEEDED`.
- Lease expiration while an old worker is still running.
- Shutdown while a worker is committing.
- Disk full, permission denied, filesystem unavailable.
- Truncated/corrupted durable queue records.

After restart, verify accepted tasks are not lost, side effects do not duplicate, and state reconciles cleanly.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running compaction in requests | Latency spikes | Durable handoff |
| Unbounded queues | Heap/backlog explosion | Bounded queues |
| `CallerRunsPolicy` | Request threads run maintenance | Abort/reject |
| Memory-only queues | Tasks lost on restart | Durable journal |
| ACKing before persisting | Tasks vanish | Persist intent before ACK |
| Leases without fencing | Stale worker publishes | Fence at commit |
| Bounding threads only | I/O still saturates | Byte/time/disk budgets |
| Holding locks across long tasks | Requests block | Chunk and release |
| Backups without snapshot pins | Inconsistent backups | Pin generation/checkpoint |
| Cleanup without revalidation | Active data deleted | Lifecycle gates |
| No checkpoints | Restarts repeat too much work | Durable progress |
| Discarding queue on shutdown | Accepted work lost | Persist and reconcile |

## 27. Implementation Workflow

1. Classify tasks and resource profiles.
2. Define `accepted`/`rejected`/`completed` outcomes.
3. Generate task IDs, idempotency keys, and immutable input references.
4. Persist intents prior to responding.
5. Use bounded queues/executors with appropriate rejection policies.
6. Set concurrency, byte, time, and disk budgets.
7. Claim via leases/versions and enforce fencing at commit.
8. Split long tasks into checkpointed chunks.
9. Pin snapshots/generations and revalidate before publishing or deleting.
10. Retry with error classifiers, backoff, deadlines, and budgets.
11. Expose progress, metrics, and operator controls.
12. Shut down cleanly and recover the queue at startup.
13. Test saturation, concurrency, crashes, and filesystem failures.
14. Measure request SLOs while maintenance runs.

## Design Checklist

- Do requests only hand off work and return explicit accepted states?
- Are task intents durable prior to ACK?
- Are queues bounded by task count and byte backlog?
- Does rejection avoid running maintenance on request threads?
- Are idempotency keys enforced?
- Do task inputs reference immutable generations/snapshots?
- Do claims use leases/versions and fencing?
- Are long tasks chunked and checkpointed?
- Are byte, time, and disk budgets enforced?
- Do backups pin snapshots and does cleanup revalidate?
- Are locks released safely between chunks?
- Do retries have classification, jitter, deadlines, and budgets?
- Is the durable queue the source of truth?
- Do shutdown and restart reconcile tasks?
- Do metrics track both request SLOs and maintenance backlogs?
- Are pause/resume, dead-lettering, and operator reviews available?
- Does fault injection cover write/force/publish/ACK points?

## Conclusion

Separating maintenance from the request path keeps request latency predictable and lets background work run within its own resource budget. A separate executor with an unbounded queue or unthrottled I/O still saturates disks, heap, and file descriptors.

For tasks that must survive restarts, persist intents before returning accepted, use idempotency keys, leases, and fencing tokens, split work into checkpointed chunks, and reconcile after crashes. Backups must pin snapshots; compaction must publish against expected base generations; cleanup must verify lifecycle gates before deleting.

Monitor request latency alongside maintenance backlogs and I/O utilization to tune budgets. With clear handoff, task state, coordination, shutdown, and recovery designs, the application can maintain its store continuously without turning the request path into a waiting room for long-running work.
