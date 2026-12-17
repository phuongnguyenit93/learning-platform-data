# Expired Tasks, Cancelled Tasks, and Reclaiming Held Data

Queues decouple work intake speed from processing speed, yet every waiting task still retains objects, payloads, contexts, buffers, and sometimes external resources. When a task loses value or a caller requests cancellation, the system must remove it from the backlog and reclaim the data it owns. Merely marking a `Future` as cancelled without handling queue removal and ownership can leave the task pinning heap/direct memory, file handles, or connection leases even though it will never execute.

Expiration and cancellation are distinct signals. A deadline states that a task ceases to be valid after a point in time; cancellation states that the owner wants to stop the task. Pending tasks can be discarded and cleaned up immediately once ownership is resolved. Running tasks can only be cleaned up after the operation truly stops using the resources. Designs require a state machine to handle races between a worker claiming a task, the task starting, caller cancellation, and deadline expiration.

## 1. Why do pending tasks hold resources?

A `Runnable` or `Callable` can retain many items via fields or closures:
- Large byte arrays, object graphs, or DTOs.
- `ByteBuf`/direct buffers and native memory.
- `InputStream`, `FileChannel`, or temporary files.
- Sockets, HTTP response bodies, or connection leases.
- Semaphore permits or quota reservations.
- Contexts, tracing spans, and security principals.
- Callbacks, `CompletableFuture`s, and back-referenced objects.
- Retry metadata and payload copies.

The queue holds only a reference to the task, yet that reference keeps the entire reachable object graph alive. A queue of 5,000 seemingly small tasks can retain gigabytes if each captures a large payload.

~~~text
Producer
   |
   v
Create task + capture payload/resource
   |
   v
Bounded pending queue
   |
   +---- worker available ----> RUNNING ----> terminal
   |
   +---- deadline expires ----> EXPIRED ----> cleanup
   |
   +---- caller cancels ------> CANCELLED --> cleanup
   |
   +---- queue shutdown ------> REJECTED ----> cleanup
~~~

A count-bounded queue can still retain too many bytes. Bound both task count and estimated memory footprint, especially when tasks retain large payloads or off-heap resources.

## 2. Distinguishing expiration, cancellation, timeout, and rejection

These concepts are related but not synonymous:

| Concept | Meaning | Typically occurs |
| --- | --- | --- |
| Expiration | Task passed its deadline/TTL and is no longer allowed to start or continue | Before starting or while running |
| Cancellation | Owner requests stopping the task | Before or during execution |
| Timeout | A wait or operation exceeds a time threshold | Acquire, I/O, execution, or whole task |
| Rejection | Executor/queue refuses a new task | Queue full, executor shut down, or rejection policy |
| Interruption | Thread receives an interrupt signal | One mechanism to ask a running task to stop |
| Completion | Task finishes successfully or fails | After operation finishes |
| Cleanup | Resources owned by the task are closed/returned/deleted | Once no consumer uses them anymore |

Expiration is a time-value policy. Cancellation is a lifecycle request. Timeout is a mechanism for detecting excessive waits. Rejection occurs before the executor takes ownership, or per submitter contract. Interruption is a thread signal; it does not automatically free payloads or guarantee code has stopped.

### 2.1. TTL vs. deadline

TTL usually expresses relative lifetime from creation or enqueue. A deadline is the latest point in time a task is permitted to start or complete.

Examples:
- 30-second TTL from enqueue.
- Absolute deadline: must finish before 10:15:00.
- 5-second execution timeout from when a worker starts.
- 2-second queue wait timeout from submission.

A task can still have TTL left while its business deadline has expired, or vice versa if TTL was anchored differently. Define start anchors and expiration conditions explicitly.

### 2.2. Expiration before start vs. during execution

Two common policies exist:
- Start deadline: the task must not start after the deadline; if already running, it may finish.
- Completion deadline: the task must finish before the deadline; if overdue while running, send a cancellation request.

Do not assume every expired task can stop instantly mid-flight. If a task is inside a transaction, writing a file, or sending a side-effecting request, stopping requires explicit semantics.

## 3. State machine for tasks

A task can transition through these states:

~~~text
             submit
                |
                v
             QUEUED
            /   |   \
 expire ----    |    ---- cancel
          v     |             v
       EXPIRED  |          CANCELLED
                |
             worker claims
                v
             RUNNING
             /  |  \
          done  |   cancel/expire
           v    |       v
       SUCCEEDED|   CANCELLING
                |       |
                |    worker stops
                |       v
                +--> CANCELLED
                        |
                        v
                     CLEANED
~~~

State names may vary in implementations. What matters is distinguishing:
- Task still sitting in the queue.
- Worker has claimed the task but not finished.
- Task currently executing.
- Cancellation has been requested.
- Operation has actually stopped.
- Resources have been cleaned up.

Never use a single `cancelled` boolean to represent all of these. A task can have received cancellation while still running and still owning resources.

### 3.1. Ownership rules by state

| State | Who is responsible for resources? | Can clean up immediately? |
| --- | --- | --- |
| `QUEUED` | Task/queue owner | Yes, if atomically preventing worker start |
| `RUNNING` | Executing worker | No; wait for worker to stop or finish |
| `CANCELLING` | Worker may still be using them | Not yet; worker cleans up in `finally` |
| `EXPIRED` before start | Task/queue owner | Yes, after preventing worker claim |
| `CANCELLED` before start | Task/queue owner | Yes, after preventing worker claim |
| `SUCCEEDED`/`FAILED` | Worker finished operation | Yes, per cleanup contract |
| `CLEANED` | No owner left using them | Already complete |

If a payload is shared with the caller or other tasks, the task does not own the whole resource. Release only its individual lease/reference rather than closing shared resources.

## 4. Deadlines must use a monotonic clock

Within a single process, use `System.nanoTime()` to measure elapsed time. `System.currentTimeMillis()` is a wall clock that NTP or operators can adjust, causing deadlines to jump forward or backward.

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(5);

boolean isExpired() {
    return System.nanoTime() - deadlineNanos >= 0;
}
~~~

Subtracting this way avoids comparison pitfalls from `nanoTime` wraparound over very long uptimes, provided durations stay within reasonable bounds.

When accepting a `Duration` from callers:
- Reject negative durations.
- Define explicitly whether duration 0 means immediate expiration or uses a default.
- Cap maximum duration.
- Guard against overflow when converting units or adding deadlines.
- Compute remaining budget before each step.

### 4.1. Deadlines across processes or message brokers

`System.nanoTime()` is meaningful only in the current process; never serialize it to another process. For persisted tasks or tasks traversing brokers:
- Store expiry timestamps in UTC wall-clock time.
- Account for clock skew between producers and consumers.
- When a consumer receives the task, convert remaining time into a local monotonic deadline.
- Include safety margins if node clocks are not tightly synchronized.
- Never let retries reset task age infinitely if the business deadline is fixed.

### 4.2. Queue wait and execution budgets

You can separate:
- Maximum queue residence time.
- Maximum execution duration.
- End-to-end deadline.

If the total deadline is 10 seconds and the task waited 8 seconds, the worker has only 2 seconds of budget left. Never grant a fresh 10 seconds upon execution start.

## 5. Checking expiration on enqueue and dequeue

Check deadlines in two places:
1. On submit: reject already-expired tasks before they occupy the queue.
2. When a worker pulls a task: re-check because the task may have expired while waiting.

Do not rely solely on a scheduled timer to evict tasks. Timers can fire late due to scheduler contention, GC pauses, or executor shutdown.

~~~java
void executeIfFresh(Task task) {
    if (task.deadlineExceeded()) {
        task.expireBeforeStart();
        return;
    }

    task.run();
}
~~~

This illustrates checking right when the worker starts. In real code, transitioning `QUEUED` to `RUNNING` must be atomic against cancel/expire so only one side wins ownership.

### 5.1. Expiration does not automatically remove tasks from queues

An expired task can sit in an `ArrayBlockingQueue` or `LinkedBlockingQueue` until a worker polls it. If the queue is full, expired tasks still occupy slots and can trigger rejections of fresh tasks.

Provide proactive removal or queues with delay/expiration semantics. Even with proactive removal, workers must still check deadlines because timers and dequeues can race.

### 5.2. Avoid one timer per task under high load

Creating a `ScheduledFuture` per task adds objects and delay-queue entries. With millions of tasks, per-task timers can cause memory pressure.

Options:
- Check deadlines on dequeue.
- Use a `DelayQueue` or priority queue ordered by deadline.
- Use a timing wheel for massive timer counts.
- Periodically scan and sweep expired batches.
- Use broker TTL/dead-lettering when tasks live in a message broker.

Choose based on deadline precision, task volume, and scheduler overhead.

## 6. Cancelling pending tasks

A task still in `QUEUED` can usually be cancelled safely if the system guarantees workers cannot start it once cancellation wins.

Typical sequence:
1. Atomic transition `QUEUED` -> `CANCELLED`.
2. Remove the `Runnable`/`Future` from the queue if possible.
3. Release payloads/resources owned by the task.
4. Return reserved quotas/permits.
5. Complete the `Future`/callback with cancellation status.
6. Record metrics and cancellation reason.

Crucially, the state transition must precede cleanup. If you call `queue.remove` first and then clean up, a worker may have dequeued and started the task between those steps.

### 6.1. Race between dequeue and cancel

Two threads can race:
- Worker pulls the task from the queue and CASes `QUEUED` -> `RUNNING`.
- Caller CASes `QUEUED` -> `CANCELLED`.

Only one CAS succeeds:
- If the worker wins, the caller only requests cancellation; the worker retains ownership until stopping.
- If the caller wins, the worker must not run the task and the caller can clean up the payload.

This is why atomic state transitions are required instead of checking a boolean and calling `remove`.

### 6.2. Queue removal is not cleanup

`ThreadPoolExecutor.remove(Runnable)` only attempts to unlink the matching object from the work queue. It does not call `close` on payloads, return semaphore permits, or release `ByteBuf`s.

Executors and applications need clear contracts defining who cleans up when a task is cancelled before starting.

## 7. Cancelling running tasks

Once a task is `RUNNING`, cancellation is normally cooperative:
- Set a cancellation token.
- Interrupt the thread if the API supports it.
- Cancel underlying I/O or statements via dedicated APIs.
- Poll cancellation at checkpoints.
- Clean up in `finally` after the operation stops.

Never close payloads from the caller immediately after calling `cancel(true)` if the worker may still be reading them.

### 7.1. Interrupts are signals, not forced thread termination

`Thread.interrupt()` sets the interrupt flag or causes certain blocking calls to throw `InterruptedException`. CPU-bound loops must check interrupt/cancellation tokens explicitly. Some native calls or drivers ignore interrupts.

Example:

~~~java
while (hasMoreWork()) {
    if (Thread.currentThread().isInterrupted()
            || cancellationToken.isCancelled()) {
        throw new CancellationException();
    }

    processNextChunk();
}
~~~

Never clear the interrupt flag and loop indefinitely. If catching `InterruptedException` without rethrowing, restore the flag:

~~~java
try {
    blockingOperation();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

### 7.2. Cancellation must reach the blocking resource

If the task is:
- Reading a socket: close the socket or use cancel/read timeouts.
- Calling JDBC: use `Statement.cancel()`, query timeouts, or driver-specific cancellation.
- Reading an HTTP body: cancel the exchange/subscription and close the body stream.
- Awaiting a `Future`: cancel child operations per contract.
- Awaiting a semaphore: use `tryAcquire` with timeouts or interruptible acquisition.
- Reading a file: close the channel safely once the worker stops using it.

Interrupting the thread alone is often insufficient. Propagate cancellation tokens down to inner layers rather than stopping at the outer `Runnable`.

### 7.3. Never release resources while the operation still uses them

If a task is reading a `ByteBuf` or direct buffer, releasing immediately on caller cancel causes use-after-release. The worker must stop using it first, then release in `finally`.

If a task holds a connection lease, do not return the connection to the pool while a driver call is still active. If a task is writing a file, do not delete the temp file while the channel remains open.

## 8. Future and CompletableFuture: state does not mean execution stopped

`Future.cancel(true)` requests cancellation and may interrupt the executing thread if the implementation supports it. However, the API does not guarantee tasks stop immediately. The executor may have already started the task, or underlying I/O may ignore interrupts.

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the future with `CancellationException`; per the `CompletableFuture` contract, `mayInterruptIfRunning` does not interrupt executing threads. Thus, cancelling a `CompletableFuture` does not prove background suppliers or I/O stopped.

### 8.1. orTimeout and completeOnTimeout

`CompletableFuture.orTimeout` completes the future exceptionally when time expires. `completeOnTimeout` completes it with a fallback value. Neither should be treated as a mechanism guaranteed to halt background computation.

If the supplier keeps running:
- The thread still pins payloads.
- Sockets/connections may stay open.
- Buffers still need valid references.
- Side effects can still occur.
- Permits must not be released early.

Keep a handle to the underlying operation and implement a dedicated cancellation protocol.

### 8.2. Cancelling parent and child tasks

One operation may spawn multiple child `Future`s. Cancelling the parent does not automatically cancel all children. Design a cancellation tree:
- Propagate parent tokens down to children.
- Parent deadline acts as the upper bound.
- Children may carry shorter deadlines.
- When parent cancels, all children receive the signal.
- Parent finishes shared cleanup only after children stop using shared resources.

If children hold private resources, each child is responsible for releasing its own.

## 9. Java Executors: cancelled tasks can remain in the queue

With `ThreadPoolExecutor`, submitted tasks are typically wrapped in a `FutureTask`. When a `FutureTask` is cancelled before running, it can stay in the work queue until a worker dequeues it or the queue is purged.

This means:
- `Future` is cancelled yet queue size stays high.
- Payloads captured by `FutureTask` remain reachable.
- Queue slots remain occupied.
- New tasks can be rejected even though many queued tasks are cancelled.

### 9.1. remove and purge

If you submit a specific `Runnable` and keep the exact enqueued wrapper, `ThreadPoolExecutor.remove(task)` attempts to remove it. `purge()` removes cancelled `Future`s from the queue, though it scans the queue at O(n) cost.

Avoid calling `purge` after every single cancellation under heavy load without measuring; batch or trigger it on thresholds.

### 9.2. ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` uses a delayed work queue. Cancelled scheduled tasks can linger in the queue until due or purged, depending on policy.

You can configure:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

This policy instructs the scheduler to remove cancelled tasks from the queue promptly. You still must handle running tasks and clean up task-owned resources.

### 9.3. submit wrappers and identity

`ThreadPoolExecutor.submit(task)` typically enqueues a `FutureTask` wrapper rather than the original `Runnable`. Calling `remove(originalRunnable)` may fail to remove the wrapper. When exact removal is needed:
- Construct `FutureTask` yourself and call `execute(futureTask)`.
- Retain a reference to the exact enqueued wrapper.
- Or use `purge` to clear cancelled `Future`s.
- Inspect framework executor implementations and wrappers.

Never assume the object returned from `submit` equals the object placed in the queue.

## 10. Expiration in queues and message brokers

With in-memory queues, the application must check deadlines and manage removal. With brokers, TTL/dead-lettering can expire messages before consumers receive them.

However, broker TTL does not automatically:
- Cancel work already delivered to a consumer.
- Free resources inside the consumer process.
- Roll back already-executed side effects.
- Evict expired messages instantaneously across every broker/queue mode.
- Guarantee millisecond-exact expiration timing.

Read your broker's exact semantics. Some queues only discard expired messages when they reach the head or during maintenance sweeps; expired messages further back can still occupy storage temporarily.

### 10.1. Messages expired before consumer processing

Consumers should check application deadlines/expirations inside payloads before executing side effects. If expired:
- Do not begin the business operation.
- Ack or dead-letter per policy.
- Free payloads/buffers.
- Record an expiration metric.
- Do not retry as a transient error.

### 10.2. Messages expired after the consumer already started

Broker TTL usually cannot halt code already running inside a consumer. Propagate deadlines into operations, support cancellation, and determine whether side effects can abort safely.

If an operation cannot abort mid-step, it may finish the current transaction while skipping subsequent steps once the deadline passes, depending on business rules.

## 11. Reclaiming payloads and resources held by tasks

Cleanup depends on data type and ownership:

| Resource held by task | Cleanup when unstarted | Cleanup when running |
| --- | --- | --- |
| `byte[]`/DTO | Drop references when removed and no other owner exists | Wait for worker to stop accessing, then drop references |
| Netty `ByteBuf` | Release task-owned reference | Worker releases in `finally` after stopping use |
| `InputStream` | Close if task owns it and no reader exists | Cancel/close per API; wait for reader to stop |
| `FileChannel` | Close and delete temp file if ownership allows | Close channel under coordination; delete after handle closes |
| Socket/HTTP body | Close/cancel if task owns it | Cancel operation, close body/socket per contract |
| Connection lease | Return lease if unused | Return only after operation using connection ends |
| Semaphore permit | Release unhanded reservation | Worker releases upon completion |
| Native context | Destroy if exclusively owned | Wait for native call to stop, then destroy |
| Shared resource | Release task's own lease/reference | Release lease when worker finishes |

Never call `close` on resources merely borrowed by the task when owned by someone else. On cancellation, release only the lease or reference owned by the task.

### 11.1. Heap data is reclaimed once unreachable

For `byte[]` or Java objects, cleanup normally means dropping unnecessary references. Do not call `System.gc()`. If cancelled tasks sit in the queue, remove queue references or let the executor dequeue them; otherwise payloads remain reachable.

### 11.2. ByteBuf and reference counting

If a task retains a `ByteBuf` before enqueue, it must release that reference across every path:
- Task expires before starting.
- Task is cancelled while waiting.
- Executor rejects.
- Worker succeeds.
- Worker throws an exception.
- Worker receives cancellation.
- Shutdown evicts the task from the queue.

If the task does not own its own reference, never release the buffer on behalf of another owner.

### 11.3. Temporary files and reservations

A task may hold a file path and a disk quota reservation. When cancelled before starting:
1. Verify task ownership of the file.
2. Close any open channels/streams.
3. Delete the temp file.
4. Release the disk reservation only after deletion succeeds or non-existence is confirmed.
5. If deletion fails, keep a cleanup record and retry.

Never release disk quota while the file still occupies disk.

## 12. Preventing duplicate cleanup in-process

Cancellation, timeout, rejection, and worker completion can trigger cleanup concurrently. Guard against double release.

A wrapper can guard cleanup with `AtomicBoolean`:

~~~java
final class OwnedPayload implements AutoCloseable {
    private final AutoCloseable resource;
    private final AtomicBoolean closed = new AtomicBoolean();

    OwnedPayload(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            resource.close();
        }
    }
}
~~~

This wrapper guarantees at-most-once invocation on that object instance: only one caller wins the right to call `resource.close()`. If `close` throws, the wrapper still marks the call as started and does not auto-retry. The owner must record the cleanup failure and delegate retries to a dedicated mechanism. Retry only if `close` is idempotent or resource state can be verified before retrying. `AtomicBoolean` does not guarantee exactly-once external side effects across process crashes or restart retries.

If cleanup must retry across crashes, design idempotent operations keyed by resource ID/generation and persist state durably.

For local resources needing immediate in-process retries, the retry owner must take explicit ownership of the resource or a reopenable handle. Never wrap the same resource in a second wrapper and let both old and new wrappers call `close`; that reopens a double-close race.

### 12.1. Do not blindly clean up in done()

`FutureTask.done()` runs when a future completes or is cancelled. If a task is running and `cancel(true)` occurs, the `Future` can transition to cancelled before running code actually stops.

Therefore, never assume `done()` is safe for closing payloads still used by the worker. Shared computation cleanup belongs in the worker's `finally` block after the operation stops; queued-before-start cleanup needs a separate branch with atomic ownership.

## 13. Ownership-safe task state-transition pattern

The following pattern illustrates the logic, not a complete executor implementation:

~~~java
boolean cancel(Task task) {
    if (task.compareAndSet(QUEUED, CANCELLED)) {
        executor.remove(task);
        task.releaseOwnedResources();
        return true;
    }

    if (task.compareAndSet(RUNNING, CANCELLING)) {
        task.signalCancellation();
        task.interruptRunnerIfSupported();
        return true;
    }

    return false;
}

void run(Task task) {
    if (!task.compareAndSet(QUEUED, RUNNING)) {
        return; // cancel/expire won before worker claimed
    }

    TaskOutcome outcome = SUCCEEDED;
    try {
        if (task.deadlineExceeded()) {
            outcome = EXPIRED;
        } else {
            task.executeWithCancellationChecks();
        }
    } catch (CancellationException cancelled) {
        outcome = task.expirationWasRequested() ? EXPIRED : CANCELLED;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        outcome = task.expirationWasRequested() ? EXPIRED : CANCELLED;
    } catch (Exception failure) {
        outcome = FAILED;
        task.recordFailure(failure);
    } catch (Error fatal) {
        outcome = FAILED;
        task.recordFailure(fatal);
        throw fatal;
    } finally {
        Exception cleanupFailure = null;
        try {
            task.releaseOwnedResources();
        } catch (Exception cleanup) {
            cleanupFailure = cleanup;
        }
        task.finishAtomically(outcome, cleanupFailure);
    }
}
~~~

Invariants to preserve:
- Only one thread wins `QUEUED` -> `RUNNING` or `QUEUED` -> `CANCELLED`/`EXPIRED`.
- If cancel/expire wins before start, the worker must never touch the payload.
- If the worker wins, only the worker cleans up resources in active use.
- Cleanup must be idempotent or guarded by ownership tokens to prevent double release.
- If cancel transitions `RUNNING` -> `CANCELLING`, the worker still cleans up in `finally`.
- Terminal state is published only after cleanup; if cleanup throws, record the cleanup failure separately.
- Production code must handle races between `CANCELLING` and terminal states via complete atomic transitions.

### 13.1. Expiring before worker claim

Expiration uses the same mechanism as cancellation:
- CAS `QUEUED` -> `EXPIRED`.
- Remove the task from the queue.
- Release task-owned resources.
- Complete the `Future` with timeout/expired status.
- Prevent execution if a worker dequeued it before claiming.

If a task is already `RUNNING` when a completion deadline expires, use the exact same rule as running cancellation: atomically transition `RUNNING` -> `CANCELLING`, record expiration as the reason, emit tokens/interrupts as appropriate, and let the worker clean up in `finally`. Timer threads must never release payloads the worker might still use.

### 13.2. Task claimed right as deadline expires

The worker checks the deadline immediately after claiming and before any side effect. If expired:
- Mark `EXPIRED`.
- Skip starting the business operation.
- Clean up in `finally`.
- Return quotas/permits.
- Record queue residence time.

If the deadline expires right after the check and the operation starts, execution policy dictates whether to send cancellation or simply prevent subsequent steps.

## 14. Retries and expired tasks

Retries can push a task past its initial deadline if every attempt receives a fresh TTL. If the deadline represents an end-to-end SLA, carry the original deadline across all retries.

A retried task needs:
- Original task ID.
- Original deadline.
- Attempt count.
- Backoff/jitter.
- Maximum attempts.
- Idempotency key.
- Payload ownership.
- Terminal state and dead-letter reason.

Never retry an expired task merely because the exception looks transient. Once a task loses business value, retrying wastes CPU, queue slots, network, and memory.

### 14.1. Retry the same task or create a new task?

You may create a new attempt object, provided it keeps the same logical operation ID and deadline. Clean up the previous attempt's resources before the new attempt takes ownership, unless an explicit lease-sharing model is used.

Never allow two concurrent attempts to share mutable payloads or connections/sessions.

### 14.2. Dead-lettering vs. expiration

Expired tasks should normally be recorded separately from failed tasks:
- `EXPIRED`: failed to start before deadline.
- `CANCELLED`: owner actively stopped it.
- `FAILED`: operation executed and errored.
- `REJECTED`: system refused admission.
- `DEAD_LETTER`: exhausted retries or permanent error.

Clear categorization keeps dashboards and retry policies from mixing failed tasks with tasks no longer needed.

## 15. Shutdown and draining pending queues

When an executor or application shuts down:
- Stop admitting new tasks.
- Stop producers from creating tasks.
- Decide whether to drain or cancel pending tasks.
- Signal cancellation to running tasks if shutdown deadlines require it.
- Clean up tasks that never ran.
- Wait a bounded time for workers to finish.
- Persist tasks still needing retry or cleanup.
- Close schedulers/queues/executors by ownership.

### 15.1. ExecutorService.shutdown()

`shutdown()` stops admitting new tasks while letting already-submitted tasks continue executing. The queue can drain to completion. If tasks expire while draining, workers must still check deadlines and clean up.

### 15.2. shutdownNow()

`shutdownNow()` attempts to stop running tasks via interrupts and returns the list of unstarted tasks. It does not guarantee running tasks have stopped.

The application must iterate over the returned unstarted tasks and clean up payloads/resources they own. Never call `shutdownNow()` and ignore the returned list.

~~~java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    cleanupRejectedOrNeverStartedTask(task);
}
~~~

If the executor wraps tasks in `FutureTask` or framework wrappers, cleanup hooks must unwrap them safely to obtain ownership handles. Never cast blindly.

### 15.3. Scheduled executors and delayed tasks

Tasks with long delays can hold payloads for the entire wait. On shutdown, `continueExistingPeriodicTasksAfterShutdownPolicy` and `executeExistingDelayedTasksAfterShutdownPolicy` control which tasks continue. Choose policies matching application semantics rather than relying on unintended defaults.

## 16. Backpressure and bounding pending data

To keep queues from becoming unbounded memory sinks, cap:
- Pending task count.
- Total pending payload bytes.
- Resource leases held by tasks.
- Tasks per tenant/priority.
- Queue residence time.
- Pending retries.
- Running tasks.
- Expired tasks awaiting cleanup.

Even a 100-task queue can hold 10 GiB if each task retains 100 MiB. Reserve byte budgets before enqueuing and release upon task cleanup completion.

### 16.1. Reject early when capacity is exhausted

When queue count or byte budget is full:
- Reject new tasks.
- Return a clear overload error.
- Avoid capturing large payloads before admission succeeds whenever possible.
- Release any resources reserved before ownership transfer.
- Suggest caller retry with backoff if semantics permit.

Never use unbounded queues to avoid rejections. Unbounded queues merely defer overload into later memory exhaustion.

### 16.2. Prioritizing tasks near deadlines

When tasks carry varying deadlines, FIFO can trap near-expired tasks behind long-deadline tasks. Deadline-ordered priority queues reduce wasted work, but require fairness so low-priority tasks do not starve.

When using deadline priority queues, enforce bounded capacity, cancellation removal, and stable tie-breakers.

### 16.3. High-water and low-water marks

Use high-water marks to throttle admission or pause producers when pending bytes or task counts rise; use low-water marks to resume once backlogs drain. Hysteresis avoids rapid oscillation around one point.

## 17. Metrics and alerting

| Metric | Meaning | Alert when |
| --- | --- | --- |
| `task_queued` | Waiting task count | Approaching capacity |
| `task_queue_bytes` | Total pending payload/resource footprint | Approaching byte budget |
| `task_queue_age` | Age of oldest task | Exceeds queue SLA |
| `task_expired_before_start_total` | Expired while pending | Spikes sharply |
| `task_cancelled_before_start_total` | Cancelled before running | Rises abnormally |
| `task_cancel_requested_running_total` | Cancelled while running | Possible slow downstream |
| `task_cancel_completion_duration` | Time from cancel request to worker stop | p95/p99 climbing |
| `task_rejected_total` | Executor/queue rejections | Sustained increase |
| `task_queue_removal_failure` | Failed to remove task from queue | Stale tasks pinning capacity |
| `task_cleanup_pending` | Cleanups not yet completed | Sustained growth |
| `task_cleanup_failure_total` | Cleanup errors | Any permanent failures |
| `task_cleanup_duration` | Time spent reclaiming resources | Workers blocked |
| `task_resource_bytes_held` | Bytes still retained by tasks | Exceeds budget |
| `task_in_flight` | Running tasks | Hitting concurrency cap |
| `task_deadline_remaining` | Budget left at start | Abnormally low |
| `task_shutdown_drain_duration` | Drain time during shutdown | Exceeds shutdown budget |

Track cancellation requests separately from cancellation completions. If requests spike while tasks keep running long, underlying operations are ignoring signals or workers are not polling tokens.

## 18. Runbook for backlogs of expired tasks

1. Check queue depth and pending bytes.
2. Measure oldest queue age and remaining deadlines.
3. Count expired tasks still sitting in the queue.
4. Check executor remove/purge policies.
5. Check worker throughput and task execution durations.
6. Identify what payloads/resources tasks are retaining.
7. Verify cancellation propagates into I/O/native calls.
8. Verify rejected/cancelled tasks clean up their resources.
9. Check whether cleanup queues themselves have backlogs.
10. Apply admission/backpressure.
11. Scale workers only if CPU, downstream, and resource capacity allow.
12. Post-incident, reconcile terminal tasks against surviving resource leases/payloads.

Never remove tasks from a queue while skipping cleanup hooks if those tasks already assumed ownership of files, buffers, or reservations.

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only cancelling `Future` | Payloads remain pinned in queue | Remove/purge and clean up ownership |
| Assuming interrupt stops all tasks | I/O/native calls keep running | Cancellation tokens and dedicated cancel APIs |
| Cleaning up immediately when cancelling a running task | Worker hits use-after-close | Worker cleans up after stopping |
| Using wall clock for in-process deadlines | Clock adjustments corrupt deadlines | `System.nanoTime()` |
| Granting a fresh full timeout on retry | Total operation blows SLA | Keep original deadline |
| Checking expiry only at enqueue | Tasks expiring in queue still run | Re-check when worker claims |
| Unlimited per-task scheduled timers | Timer queue retains excess memory | Dequeue checks, timing wheels, or bounded schedulers |
| Not removing cancelled `FutureTask`s | Queue slots and payloads stay pinned | Remove exact wrapper or purge |
| Calling `purge` on every cancel | O(n) scans and contention | Batch or threshold |
| Releasing `ByteBuf` in caller cancel while worker runs | Use-after-release | Worker releases in `finally` |
| Using `CompletableFuture.orTimeout` as cancellation | Background work keeps running | Cancel underlying operation |
| Ignoring tasks returned by `shutdownNow` | Unstarted task resources leak | Clean up every never-started task |
| Bounding queue only by task count | Payload bytes still blow up | Byte budgets and resource caps |
| Retrying expired tasks | Wastes resources on dead work | Treat expiration as terminal state |
| Conflating expired/cancelled/failed | Misleading metrics and wrong retries | Separate terminal reasons |

## 20. Implementation checklist

- [ ] Tasks carry IDs, deadlines, and explicit lifecycle states.
- [ ] Queue TTL, execution timeout, and end-to-end deadline are distinct.
- [ ] Monotonic clock is used in-process.
- [ ] Deadlines are checked on submit and before starting.
- [ ] Atomic transitions resolve dequeue/cancel/expire races.
- [ ] Cancelling queued tasks performs remove/purge and cleanup.
- [ ] Cancelling running tasks propagates tokens/interrupts/cancellations to underlying operations.
- [ ] Workers clean up resources in `finally` after stopping use.
- [ ] `Future.cancel` and `CompletableFuture` timeouts are not assumed to halt I/O reliably.
- [ ] Executor rejections clean up reserved payloads.
- [ ] `shutdownNow` processes all unstarted tasks.
- [ ] `ByteBuf`s, streams, files, sockets, and connection leases have explicit owners.
- [ ] Cleanup is idempotent and never double-releases.
- [ ] Queues bound task count, bytes, waiters, and retry backlogs.
- [ ] Expiration does not trigger automatic retries.
- [ ] Metrics separate cancel requests from cancel completions.
- [ ] Tests cover worker claim/cancel races, expiry, rejection, cancellation, and shutdown.

Expired or cancelled tasks must leave the backlog and release retained data strictly by ownership. For pending tasks, atomic transitions prevent workers from starting them and permit immediate cleanup; for running tasks, cancellation is only a stop request and workers must clean up once operations truly end. Propagating deadlines across retries, removing exact `Future` wrappers from queues, budgeting payload bytes, and cleaning up unstarted tasks during shutdown prevent retaining heap/off-heap memory, files, sockets, and connection leases for work that has lost value.
