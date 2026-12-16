# Progress and Termination Detection in Distributed Graphs

## 1. Why Is Termination Hard to Determine in a Distributed Graph?

In a sequential program, we typically know work has finished when the final function returns. In distributed **Dataflow Programming**, nodes run across many workers, messages traverse the network, tasks can spawn additional tasks, and one branch may temporarily have no data while another branch remains active. No single place always sees the entire graph's state simultaneously.

An idle worker does not prove the graph has terminated. It may be waiting for messages on the network, awaiting asynchronous callbacks, waiting for input from a slow partition, or waiting for another task to emit data. An empty local queue is also insufficient: messages can still be in transit or a running task can generate more messages afterward.

Imagine an order-processing graph distributed across three workers. Worker A reads orders and sends risk-check tasks to B. B calls an external service and emits results to C. C updates order status and may spawn a notification task. Once A finishes reading its input, A may stop; yet B, C, and the network still hold work. If the system reports completion the moment A closes its source, final outputs may be lost.

This lesson belongs to the **Distributed Execution** chapter of the `DATAFLOW_PROGRAMMING` module. We will explore how to represent progress, termination conditions, in-flight messages, running tasks, termination detection algorithms, checkpoints, epochs, feedback cycles, and handling worker failures.

After this lesson, you can:

1. Distinguish worker idle, operator quiescent, source completed, and graph terminated.
2. Identify all categories of remaining work in a distributed graph.
3. Explain why empty queues or all workers being idle do not prove termination.
4. Design work counters, credit tracking, or acknowledgements to detect termination.
5. Understand the principles of Dijkstra–Scholten, token-based detection, and consistent snapshots.
6. Track progress frontiers/watermarks and distinguish progress from termination.
7. Handle graphs with feedback, async callbacks, retries, and worker failures.
8. Design termination by batch, epoch, partition, or window for unbounded streams.

## 2. States to Distinguish

A distributed system must distinguish individual component states from graph-wide state.

| State | Meaning | Can Work Still Exist? |
|---|---|---|
| Worker idle | Worker is not currently executing a task | Yes; messages may be in transit or tasks may arrive |
| Operator quiescent | Operator has no local running tasks and no input being processed | Yes; upstream or the network may still send data |
| Source completed | Finite source has signaled end-of-input per contract | Yes; downstream still needs to drain |
| Epoch complete | All work belonging to an epoch has finished per protocol | Yes; subsequent epochs may continue |
| Window final | A window's event-time range is eligible to finalize | Yes; the graph continues with other windows |
| Graph terminated | No source is allowed to create work and all spawned work has ended | No, within the termination contract scope |

### 2.1. Idle Is Not Termination

A worker can be idle because:
- It has not yet received messages from upstream.
- It is waiting on a network or database response.
- Its input partition temporarily has no data.
- The scheduler has not dispatched tasks yet.
- It finished its current work while another task can still spawn more work.

Thus, idle status is merely a local point-in-time observation. Termination is a global conclusion covering work sources, tasks, messages, and dependencies.

### 2.2. Quiescence and Termination

**Quiescence** usually describes a lack of ongoing activity within an observed scope. An operator can be quiescent while the graph remains active.

**Termination** requires that the system can no longer generate new work within the considered scope, and all already-spawned work has been processed or ended per policy.

Conceptually, this condition can be expressed as:

\[
Terminated =
SourcesClosed
\land ActiveTasks=0
\land InFlightMessages=0
\land PendingAsyncWork=0
\]

This is an intuitive model for finite graphs. Real runtimes must also account for timers, retries, feedback edges, uncommitted transactions, and dynamic task creation.

## 3. Tracking the Lifecycle of a Unit of Work

To detect termination, first define a unit of work and its lifecycle.

A task may pass through these states:

```mermaid
flowchart TD
    A[Created] --> B[Queued]
    B --> C[Dispatched]
    C --> D[Running]
    D --> E{Outcome}
    E -->|Success| F[Outputs created]
    E -->|Retry| G[Retry scheduled]
    E -->|Failure terminal| H[Failed / dead-letter]
    F --> I[Completed]
    G --> B
```

Key boundaries:

1. **Created:** task has been created by a source or parent task.
2. **Queued:** task has been placed into a durable queue or runtime queue.
3. **Dispatched:** a worker has accepted execution responsibility.
4. **Running:** task is executing, possibly waiting on I/O.
5. **Outputs created:** task has emitted additional messages or child tasks.
6. **Completed:** task has finished per contract; required outputs are registered.
7. **Failed terminal:** task will not retry further and failure is recorded per policy.

A parent task must never be counted as completed before the child tasks it spawned are registered in the tracking mechanism. If a parent decrements the counter first and only then increments it for children, the system can briefly observe zero work and falsely conclude termination.

### 3.1. In-Flight Messages Are Also Work

In a distributed graph, a message may be:
- Sitting in a producer's outbound queue.
- Crossing the network.
- Stored at a broker awaiting consumer pickup.
- Sitting in a consumer's inbound queue.
- Under active processing that may produce new outputs.

An unprocessed message still represents future work. The termination detector must count it as outstanding even if no worker is running it yet.

### 3.2. Async Operations and Timers Must Also Be Counted

A task may invoke an async API and return its thread to the pool. If the task counter drops as soon as the method returns while a callback emits a message seconds later, the detector can signal termination prematurely.

Similarly, event-time timers, scheduled retries, delayed queues, and `Future` callbacks can spawn further work. They must retain a **lease/credit** or pending status until completed, cancelled, or expired per contract.

## 4. Termination Conditions for Finite Graphs

For a finite batch-processing graph, termination can be defined when all of the following hold:

- Every finite source has emitted an end-of-input signal.
- No tasks are running or awaiting dispatch.
- No messages remain in transit or in queues.
- No async operations/callbacks retain permission to emit outputs.
- No retries/timers remain within the target scope.
- All operators have flushed buffers and emitted final outputs.
- Sinks have committed final outputs per the durability contract.
- Terminal errors have been recorded and handled per policy.

### 4.1. Sources Close First, Graph Terminates Later

End-of-input only states that the source will emit no new input. Downstream nodes may still need to:
- Drain queues.
- Complete joins with already-received records.
- Flush batch buffers.
- Emit final window outputs.
- Commit transactions.
- Write final checkpoints.

Hence, source completion typically initiates the drain phase rather than ending the graph immediately.

### 4.2. Successful Termination vs. Termination with Errors

Termination only means no work remains in scope. It does not indicate whether the outcome succeeded.

A graph can terminate as:

- **SUCCEEDED:** all work completed per contract.
- **FAILED:** a task suffered a terminal failure or a sink commit failed.
- **PARTIAL:** some partitions/records succeeded while others were quarantined or rejected.
- **CANCELLED:** the graph was cancelled and work was halted/marked per policy.

Never turn failures into success merely because the outstanding count reached 0.

## 5. Why Local Task Counts Are Not Enough

Suppose all three workers report `activeTasks = 0`. There may still be:
- Messages in flight from A to B.
- Database requests awaiting responses.
- Retry timers scheduled to fire in 30 seconds.
- Broker messages delivered yet unpolled by consumers.
- Tasks running on a worker that has not sent its latest status heartbeat.
- Source discovery still allowed to register new partitions.

Local snapshots from individual workers do not necessarily represent the same instant in time. Worker A might report idle before a new message arrives; worker B might report idle after processing an older message. Combining two asynchronous reports can construct an "all idle" state that never actually existed at once.

### 5.1. Distributed Termination Is a Global Problem

A detector must answer two questions:

1. **Can new work still originate?** Have all sources/producers in scope closed or been fenced?
2. **Does any work remain in existence?** Have all tasks, messages, callbacks, timers, and outstanding dependencies ended?

Only when both hold true can a finite graph be confirmed terminated.

### 5.2. Cannot Infer Termination from Zero Throughput

Zero throughput for several seconds only shows no records were processed during the observation window. It does not prove sources are finished. A stream may pause briefly and resume; the network may partition; a worker may undergo a long pause.

Timeouts are useful operational signals to suspect a faulty worker, not mathematical proof that a worker is dead or no messages remain.

## 6. Outstanding Work Counters and Credit Tracking

A straightforward approach tracks unfinished work units. When a source creates a task, the counter increments. When a task completes after registering all child tasks, the counter decrements. The graph can terminate when all sources are closed and the outstanding count reaches 0.

\[
Outstanding_{next}
=
Outstanding_{current}
+
Created
-
Completed
\]

Simple termination condition:

\[
AllSourcesClosed \land Outstanding=0
\]

### 6.1. Updates Must Be Logically Atomic

For instance, a parent task is running and wants to spawn a child task:

1. Register the child task and increment outstanding.
2. Enqueue the child task.
3. Complete the parent task and decrement outstanding.

Never reverse the order:
1. Parent decrements outstanding to 0.
2. Detector concludes termination.
3. Parent tries to increment outstanding to spawn a child.

Registering before publishing or completing the parent is an invariant of the detector.

### 6.2. Credit Conservation

In a credit model, permission to create work is represented by credits. When a task sends a message to another worker, it transfers or splits credit with that message. Credit returns only when the corresponding work finishes.

Termination is confirmed when:
- All sources have stopped emitting new work.
- All credits have returned to the initiator/coordinator.
- No tasks or messages retain credits.

Credits represent work scattered across locations without needing to read all queue states simultaneously. Real implementations must accurately handle credit splitting/merging, duplicate acknowledgements, and worker recovery.

### 6.3. Central Counters Have Scaling Limits

A central atomic counter is simple to implement, yet can bottleneck at high throughput. Sending network increments/decrements on every message can overload the coordinator or create a single point of failure.

Costs can be reduced by:
- Per-worker/partition credits aggregated per epoch.
- Batching multiple counter updates.
- Hierarchical coordinators.
- Durable task ledgers or broker offsets.
- Distributed termination algorithms requiring no single global counter per event.

Performance optimizations must never violate the invariant that "every outstanding task is accounted for in the detector."

## 7. Dijkstra–Scholten: Detecting Termination in Diffusing Computations

**Dijkstra–Scholten** is a termination detection algorithm for a distributed computation started by an initiator and diffusing via messages. The core idea is building an implicit parent-child spanning tree between processes that send work and processes that receive work.

Conceptually:

1. The initiator starts the computation.
2. When a passive process receives its first message joining the computation, it records the sender as a dependency/parent.
3. A process can send messages creating further dependencies on other processes.
4. A process sends an acknowledgement back to its parent only when it is passive and all child dependencies have resolved.
5. The initiator concludes termination when it is passive itself and has no outstanding dependencies.

```mermaid
flowchart TD
    R[Initiator / root] -->|work| A[Process A]
    A -->|work| B[Process B]
    A -->|work| C[Process C]
    B -->|work| D[Process D]
    D -->|ack| B
    B -->|ack| A
    C -->|ack| A
    A -->|ack| R
    R --> T[Termination detected]
```

### 7.1. Why Cannot Acknowledgements Be Sent Too Early?

Process B might finish its direct work yet have sent a task to D. If B acks A immediately, A may assume branch B is finished while D is still running.

B must wait until:
- No local tasks are running.
- No child messages are outstanding.
- No async operations can still emit messages.
- All acknowledgements from child dependencies have arrived.

Only then may B return an acknowledgement to its parent.

### 7.2. When Is the Algorithm Suitable?

This algorithm fits diffusing computations with an initiator and clear message-created dependencies. It works well for finite task graphs or computation phases with well-defined starts.

On its own, it does not address:
- Unbounded sources that can always emit new messages.
- Worker crashes losing dependency state.
- Duplicate messages or duplicate acknowledgements if transport is uncontrolled.
- Timers/retries not registered as dependencies.
- Multiple initiators or dynamic graph topology changes unless the protocol extends accordingly.

Production implementations need sequences/identities for messages and acks, durable state or recovery protocols, timeouts/fencing, and duplicate handling rules.

## 8. Token-Based Termination Detection

Another class of algorithms circulates a token across processes/workers. A worker participating in the token ring passes the token along only when passive and after accounting for messages relevant to that round.

### 8.1. Token Ring Idea

In the ring model:
1. A token circulates across workers in order.
2. Each worker receiving the token inspects its active/passive state and sent/received message counts.
3. A worker may recolor the token or update counters to signal that computation remains active.
4. The initiator concludes termination only when the token returns satisfying color/counter conditions while the initiator remains passive.

**Safra's algorithm** is a well-known example using a token, colors, and counters in message-passing systems. Exact details depend on process numbering, ring direction, and message-balance definitions; do not implement from an abbreviated summary without reading the full protocol.

### 8.2. Tokens Are Not Heartbeats

A heartbeat indicates a worker is responsive or alive within a timeout. A token termination detector gathers computation state and message-balance information. A worker answering heartbeats may still hold active tasks; an unresponsive worker may merely be experiencing network delay.

Token algorithms must ensure messages sent before vs. after the token are distinguished cleanly by the protocol, typically via channel ordering or send/receive counters.

## 9. Consistent Snapshots and Termination Detection

A **consistent snapshot** records process and channel states corresponding to a consistent cut of the distributed system.

A snapshot may include:
- State of each worker/operator.
- Messages residing in channels/queues.
- Source offsets and partition assignments.
- Running tasks or pending states.
- Operator state, timers, and dependency metadata.

```mermaid
flowchart LR
    W1[Worker 1 state] --> S[Consistent snapshot]
    W2[Worker 2 state] --> S
    C1[Channel 1 messages] --> S
    C2[Channel 2 messages] --> S
    S --> V[Evaluate global condition]
```

### 9.1. A Snapshot Does Not Automatically Mean Termination

A snapshot may reveal every worker passive and all channels empty at a consistent cut. If every source is closed and no timers/async work can create messages, that can prove termination within the protocol's scope.

However, a snapshot taken while streams remain open is merely a progress capture. Right after the snapshot, sources can emit new events. Snapshots serve checkpoint/recovery; termination additionally requires closed sources or bounded epochs.

### 9.2. Chandy–Lamport and Channel State

The Chandy–Lamport algorithm constructs a consistent global snapshot using markers along FIFO channels under appropriate model assumptions. It captures in-flight messages without halting the whole system.

Distinguish:
- **Checkpoint:** persisting consistent state for recovery.
- **Snapshot:** a consistent capture of state/channels.
- **Termination detection:** determining no computation remains in scope.
- **Final output commit:** confirming results are durably stored by sinks.

A system can checkpoint successfully many times while the graph keeps running indefinitely.

## 10. Progress Frontiers, Watermarks, and Epochs

In dataflow, progress can be represented via watermarks or frontiers. It answers the question: for which timestamps/logical times can the system still produce data?

Along a single time axis, the output watermark is typically the minimum across active inputs:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

In distributed graphs with multi-dimensional logical times, a frontier can be a minimal set of timestamps (an antichain). When the frontier advances past a timestamp, the system can conclude no more valid outputs will appear for that timestamp under the progress contract.

### 10.1. Progress Is Not the Same as Termination

A frontier can advance steadily while the graph stays running. It allows finalizing a window or an epoch without terminating the graph.

For example:
- Window 10:00–10:05 is final.
- Window 10:05–10:10 remains provisional.
- The stream continues receiving events for subsequent windows.

Thus, finality of one interval is not termination of the graph.

### 10.2. Epoch-Based Completion

A graph can partition work into epochs or batch IDs. Each epoch has:
- A defined input range/offset.
- A permitted set of created tasks.
- A barrier or marker closing epoch inputs.
- A list of outstanding tasks/messages.
- An output commit marker.

An epoch completes only once epoch inputs close, epoch tasks/messages drain, and output commits finish. The next epoch can begin immediately afterward.

### 10.3. Feedback Cycles Complicate Progress

In graphs with cycles, a task can emit messages back to an earlier node. Without stopping conditions or epoch boundaries, the graph can keep generating work forever.

For example, an iterative algorithm:
- Each iteration updates state.
- If error exceeds epsilon, emit messages for the next iteration.
- If error is small enough, emit a convergence marker.

Loop termination needs explicit convergence criteria, iteration limits, or cancellation policies. Temporarily empty queues between two iterations do not prove the algorithm converged.

## 11. Open Sources, Closed Sources, and Unbounded Streams

A termination detector can only close a finite graph if it knows no source is still allowed to produce inputs within that scope.

| Source Type | Completion Condition |
|---|---|
| File/batch | Read entire manifest/range and confirm EOF |
| Database snapshot | Read entire fixed snapshot/partitions |
| Bounded event log range | Reach defined end offset |
| Live stream | No natural termination without an explicit control signal |
| WebSocket/socket | Closing a connection does not necessarily mean data has drained |
| Dynamic partition discovery | Must close discovery or freeze the partition list |
| Feedback producer | Needs convergence/stop condition or iteration cap |

### 11.1. Unbounded Streams Have No Global Termination

A continuous stream has no global end-of-input. Instead, the system can determine when:
- A window is final.
- A partition/range is finished.
- An epoch has drained.
- A bounded query has completed.
- A session was closed by the control plane.

This is **scoped termination**: completion within a defined boundary while the overall graph keeps running.

### 11.2. Closing Sources Requires Fencing

If a source can reconnect or another coordinator can take over, close signals must carry a generation/epoch. Otherwise, a stale source instance could keep emitting messages after the graph treated input as closed.

Use generation IDs, leases, or fencing tokens to reject old producers. When transferring partition ownership, ensure old workers can no longer commit outputs.

## 12. Failure Detection Is Not Termination Detection

In distributed systems, a timeout does not prove a worker died. It only shows the worker has not responded within the observed interval. Network partitions, GC pauses, overload, or scheduler stalls can produce the exact same symptom.

### 12.1. Failure Detectors and False Suspicions

| Observation | Possible Causes |
|---|---|
| Delayed heartbeat | Dead worker, slow network, or process pause |
| Queue not shrinking | Failing worker, long tasks, or slow dependency |
| No output | Empty input, blocked task, or failure |
| Coordinator disconnected | Dead coordinator or network partition |
| Lease expired | Old worker may still be running without ownership |

A failure detector may mark a worker suspected/failed to trigger recovery. The termination detector must handle that state per policy: recover tasks, replay messages, fence the old worker, or fail the graph cleanly.

### 12.2. Fencing Tokens Stop Old Workers from Writing Further

When a partition is reassigned to a new worker, the coordinator issues an incremented epoch/generation. Sinks or state stores accept commits only from the active generation. Even if an old worker wakes up after a network partition, it cannot overwrite newer state.

Fencing protects write authority; it does not recover lost tasks by itself. Durable checkpoints/queues and idempotency are required so the new worker resumes safely.

### 12.3. Worker Failure While Work Is Outstanding

Track whether a task was:
- Not yet dispatched.
- Dispatched yet not started.
- Running.
- Output written yet not acked.
- Acked yet checkpoint uncommitted.

Each case recovers differently. If tasks can rerun, use task IDs/idempotency keys and transactional/upsert sinks to prevent duplicates. Only clear outstanding credits after tasks finish or are confirmed handed off.

## 13. Retries, Duplicates, and Acknowledgements

A termination detector relying on message/task accounting must tolerate retries and duplicates.

### 13.1. What Does an Ack Mean?

An acknowledgement might mean:
- The broker received the message.
- The consumer received the message.
- The task finished processing.
- Output committed durably.
- A checkpoint was written.

These milestones are not equivalent. The detector must rely on the acknowledgement that matches its completion contract.

### 13.2. Do Not Decrement Outstanding Merely on Message Receipt

If a consumer acks a message upon receipt and crashes before processing, the broker may never redeliver. If the detector also treats receipt-acks as completion, the graph could report termination even though outputs were lost.

A task should be considered complete per contract only after required outputs/state commit or work transfers to another recoverable durable state.

### 13.3. Duplicate Acknowledgements

If messages or acks can arrive multiple times, uniquely identify:
- Task ID.
- Message ID.
- Attempt ID.
- Parent/child dependency ID.
- Epoch/generation.

Completion must be applied at most once per logical task or recognized attempt. Use unique constraints, durable task ledgers, or versioned state transitions to avoid decrementing counters twice.

## 14. Java 17: Outstanding Work Tracker for Finite Graphs

The example below models a finite source and tasks that can spawn child tasks. The tracker maintains open source counts and outstanding task counts. Child tasks are registered before the parent completes, so the counter never dips temporarily to 0 mid-expansion.

This is a single-process educational example using `synchronized` to clarify bookkeeping atomicity. Real distributed systems need durable state persistence, message identities, worker recovery, and network coordination protocols.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public class DistributedTerminationDemo {
    static final class WorkTracker {
        private int openSources;
        private long outstandingTasks;
        private long failedTasks;
        private boolean terminated;

        synchronized void registerSource() {
            if (terminated) {
                throw new IllegalStateException("graph already terminated");
            }
            openSources++;
        }

        synchronized void closeSource() {
            if (openSources <= 0) {
                throw new IllegalStateException("no open source to close");
            }
            openSources--;
            notifyAll();
        }

        void submitTask(ExecutorService executor, Runnable action) {
            synchronized (this) {
                if (terminated || (openSources == 0 && outstandingTasks == 0)) {
                    throw new IllegalStateException(
                        "no active source or task may create new work");
                }
                outstandingTasks++;
            }

            try {
                executor.execute(() -> {
                    try {
                        action.run();
                    } catch (RuntimeException error) {
                        synchronized (WorkTracker.this) {
                            failedTasks++;
                        }
                        System.err.println("Task failed: " + error.getMessage());
                    } finally {
                        completeTask();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                completeTask();
                throw rejected;
            }
        }

        private synchronized void completeTask() {
            if (outstandingTasks <= 0) {
                throw new IllegalStateException("outstanding count underflow");
            }
            outstandingTasks--;
            notifyAll();
        }

        synchronized boolean isTerminated() {
            if (!terminated && openSources == 0 && outstandingTasks == 0) {
                terminated = true;
                notifyAll();
            }
            return terminated;
        }

        synchronized void awaitTermination() throws InterruptedException {
            while (!isTerminated()) {
                wait();
            }
        }

        synchronized long failedTasks() {
            return failedTasks;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService workers = Executors.newFixedThreadPool(3);
        WorkTracker tracker = new WorkTracker();

        tracker.registerSource();

        // The finite source discovers two initial records and submits work.
        tracker.submitTask(workers, () -> {
            System.out.println("Process order-1");

            // Child work is registered before this parent task completes.
            tracker.submitTask(workers,
                () -> System.out.println("Send notification for order-1"));
        });

        tracker.submitTask(workers,
            () -> System.out.println("Process order-2"));

        // No more source records will be created.
        tracker.closeSource();

        // Wait until source closure and all parent/child tasks are complete.
        tracker.awaitTermination();

        workers.shutdown();
        workers.awaitTermination(10, TimeUnit.SECONDS);

        System.out.println("Graph terminated. Failed tasks="
            + tracker.failedTasks());
    }
}
```

Save as **DistributedTerminationDemo.java**, compile with **javac DistributedTerminationDemo.java**, and run **java DistributedTerminationDemo** on JDK 17 or higher.

### 14.1. Why Does the Example Not Report Termination Prematurely?

- The source is registered before submitting tasks.
- `submitTask` increments the outstanding count inside a `synchronized` block before handing the task to the executor.
- Parent tasks register child tasks before the method returns.
- `finally` decrements the count only after the task body finishes.
- The source closes only after submitting all root tasks.
- `awaitTermination` exits only once sources are closed and the outstanding count equals 0.
- If the executor rejects a task, the count is rolled back so no phantom outstanding work remains.

### 14.2. Limitations of the Example

- Counters live inside one JVM; a process crash wipes bookkeeping.
- The example assumes every child task is submitted synchronously before the parent returns.
- Async callbacks triggered after a task returns must hold a separate lease/credit; otherwise, the detector can signal termination early.
- Does not model messages on the network, broker queues, retry timers, or partition discovery.
- Lacks a durable task ledger, fencing tokens, or recovery after worker failures.
- `failedTasks` is recorded, yet the example does not automatically resolve the graph result to `FAILED`; production systems need an explicit failure policy.

## 15. Termination in Graphs with Feedback and Async Work

Graphs with feedback edges can keep spawning tasks after all queues momentarily empty. For example, iterative dataflows send outputs back to upstream nodes for the next iteration.

### 15.1. Stopping Conditions for Feedback

A loop needs one of these conditions:
- A convergence condition checked after every iteration.
- An iteration cap.
- A deadline/cancellation.
- Closed input epoch with zero remaining feedback tokens.
- An operator stop signal carrying an explicit generation.

If conditions are never met, the graph has not terminated. The runtime must enforce iteration limits or report non-convergence rather than assuming termination during brief worker idleness.

### 15.2. Async Callbacks Must Retain Work-Creation Authority

Suppose a task calls `CompletableFuture.supplyAsync` and returns. If the tracker decrements outstanding immediately while the future's callback later submits another task, the termination detector misses that work.

Two options:
- Keep the parent task outstanding until the future finishes.
- Transfer credit/lease to the async operation and release it only once the callback finishes or is cancelled.

On cancellation, verify whether the callback is genuinely prevented from executing or only the caller stopped waiting. Cancelling a `Future` does not always halt underlying I/O or already-dispatched callbacks.

### 15.3. Timers and Retries

Retries scheduled in the future remain pending work. If timers are not registered with the detector, the graph can report termination before retries fire.

When cancelling timers, release credits only once the runtime confirms the callback can no longer run. With durable delayed messages, brokers/queues must preserve pending status until processed or cancelled per contract.

## 16. Observability: Seeing Graph-Wide Progress

A termination detector needs metrics and traces per category of work. Never rely on a single **active_workers** metric.

| Metric | Meaning | Signs to Investigate |
|---|---|---|
| **sources_open** | Sources still allowed to emit input | Source unclosed or discovery still active |
| **tasks_outstanding** | Tasks created yet unfinished | Stuck tasks or accounting bugs |
| **messages_in_flight** | Messages sent yet unconfirmed complete | Network/broker/consumer lag |
| **async_operations_pending** | Pending requests/callbacks | Slow dependencies or lost callbacks |
| **retry_timers_pending** | Scheduled retries/delayed tasks | Graph cannot finalize yet |
| **workers_active** | Workers executing tasks | Active compute in progress |
| **workers_idle** | Workers not currently executing tasks | Only a local status |
| **operator_queue_depth** | Queued messages at an operator | Growing backlog |
| **checkpoint_epoch** | Latest checkpoint epoch | Recovery progress |
| **epoch_outstanding** | Unfinished work within an epoch | Epoch still draining |
| **termination_wait_seconds** | Time spent waiting on termination | Unfinished dependencies |
| **task_failures_total** | Failed tasks | May require retries or terminal failure |
| **duplicate_acks_total** | Duplicate acks | Retries or protocol bugs |
| **fenced_commits_total** | Commits rejected from old generations | Stale workers still alive or failovers |
| **sink_commit_pending** | Outputs awaiting durable commit | Cannot report success yet |

### 16.1. Tracing by Task Lineage

Each task/message should carry:
- Graph/run ID.
- Epoch/batch ID.
- Task ID and parent task ID.
- Message ID.
- Source/partition/offset.
- Attempt/generation.
- Timestamps for created, queued, started, and completed.
- Output/commit ID.

Lineage reveals which parent spawned which message, which worker holds a dependency, and which acknowledgement is missing.

### 16.2. Distinguishing Stalled from Slow

A long-running task is not necessarily stuck. Compare:
- Task age.
- Last progress timestamp.
- Heartbeat.
- CPU/I/O wait.
- Dependency call latency.
- Queue age.
- Retry count.

A worker with healthy heartbeats yet zero task progress may be blocked. A worker missing heartbeats may be dead or simply network-partitioned. Combine metrics, timeouts, and recovery protocols.

## 17. Common Design Mistakes

**Concluding termination when all workers are idle.** Messages may be in transit or async operations pending.

**Concluding termination from empty queues.** Running tasks may still emit new outputs afterward.

**Closing sources post-submit without tracking children.** Parent tasks can spawn additional work after source closure.

**Decrementing counters before registering children.** Detectors can observe a transient 0 outstanding count.

**Acking merely upon message receipt.** Consumer crashes before processing can drop outputs while the detector assumes completion.

**Ignoring retry timers.** Graphs can report terminated before scheduled retries execute.

**Treating timeouts as proof of worker death.** Network partitions and pauses cause false suspicions.

**Snapshots omitting channel state.** In-flight messages are excluded from the consistent cut.

**Confusing checkpoints with termination.** Checkpoints can succeed repeatedly while streams continue.

**No termination conditions for feedback loops.** Graphs can generate infinite loops of work.

**Not fencing stale workers.** Partitioned workers can overwrite new workers' state.

**Lumping FAILED into SUCCEEDED.** Zero outstanding work only means no work remains; inspect failure ledgers and sink commits.

**Waiting for unbounded streams to terminate.** Unbounded streams require scoped termination by window, epoch, or partition.

## 18. Testing Progress and Termination Detection

| Scenario | Setup | What to Prove |
|---|---|---|
| Source closed, no tasks | Close source immediately | Graph terminates properly |
| Source creates tasks | Submit tasks then close source | Waits for tasks to finish |
| Task creates child | Parent submits child then returns | Never terminates between parent and child |
| In-flight message | Delay delivery between two workers | Message stays counted as outstanding |
| Async callback | Parent returns while callback stays pending | Lease keeps graph from terminating |
| Retry timer | Schedule retry while workers idle | Pending retry blocks termination |
| Duplicate ack | Send ack with same ID repeatedly | Counter never decrements twice |
| Worker crash | Crash mid-task | Clear recovery or `FAILED` outcome |
| Network partition | Worker disconnected yet alive | Never mistake timeout for termination |
| Fencing | Old worker commits post-failover | Stale commit rejected |
| Feedback loop | Task schedules next iteration | Stops only on convergence/limit |
| All workers idle | No local tasks while message in transit | Does not signal global termination |
| Checkpoint complete | Checkpoint succeeds, source still open | Graph stays `RUNNING` |
| End-of-input | All finite sources close | Begins downstream drain |
| Sink commit pending | Tasks finish computing yet sink uncommitted | Does not signal `SUCCEEDED` |
| Epoch completion | Close single input range | Epoch finishes; graph can continue |

### 18.1. Invariants to Verify

- Every task is registered before it can execute.
- Each logical task completes at most once in accounting.
- Parent tasks never release credit before children are registered.
- In-flight messages and async operations count as outstanding.
- Source discovery closes before confirming all sources are closed.
- Old worker generations cannot commit after being fenced.
- Retries and timers are registered and cancelled properly.
- Termination is never inferred from timeouts or isolated idle states.
- Graphs signal `SUCCEEDED` only after all mandatory outputs durably commit.
- For unbounded streams, completion always binds to a defined window/epoch/partition scope.

## 19. Practice Exercise: Building a Termination Detector for an Order Graph

### Context

An order import batch has three distributed stages:
- Worker A reads a manifest file and spawns tasks per order.
- Worker B checks inventory and can schedule retry tasks on transient warehouse service errors.
- Worker C writes results and emits notifications after committing.

An inventory-check task can spawn multiple child tasks. Notifications are dispatched asynchronously.

### Requirements

Design a termination detector so the batch reports success only when:
- The entire manifest has been read.
- All order tasks and child tasks have finished.
- No retry timers remain pending.
- Notification callbacks have finished or been recorded in a durable outbox.
- The sink has committed results.
- No in-flight messages remain.

### Implementation Steps

1. Register the source/manifest before reading starts.
2. Assign run ID, epoch, task ID, and parent task ID.
3. Increment outstanding before publishing tasks/messages.
4. When a task spawns children, register children before parent completion.
5. Track async requests with leases/credits.
6. Record retry timers in a pending-work ledger.
7. Mark the source complete once the manifest finishes and no root-task creation authority remains.
8. Drain queues, child tasks, and async operations.
9. Commit outputs/outboxes before releasing completion credits.
10. Signal `SUCCEEDED` only when sources are closed, outstanding is 0, and sink commits succeed.
11. Test crashes/retries/duplicate acks and worker failovers.
12. Persist a final manifest containing task counts, source ranges, commit IDs, and failure summaries.

### Acceptance Criteria

- Idle workers never cause premature batch termination.
- Parent tasks spawning children never create a zero-outstanding window.
- Async notifications stay accounted for until finished or durably handed to an outbox.
- Retry timers are tracked and safely cancellable.
- Duplicate acknowledgements never corrupt counters.
- Stale workers cannot commit after failover.
- Failed batches report `FAILED`/`PARTIAL` per policy, never `SUCCEEDED` just because work drained.
- Final manifests support auditing and recovery.

## 20. Pre-Deployment Termination Detection Checklist

1. **Scope:** finalizing an entire graph, batch, epoch, partition, key, or window?
2. **Sources:** are all sources and dynamic discovery closed?
3. **Tasks:** how are queued, dispatched, and running tasks tracked?
4. **Messages:** are in-flight messages and broker backlogs counted?
5. **Async:** do futures, callbacks, network calls, and timers hold leases/credits?
6. **Child work:** do parent tasks register children before completing?
7. **Accounting:** how are duplicate acks, retries, and task attempts identified?
8. **Algorithm:** using counters, credits, Dijkstra–Scholten, tokens, or snapshots?
9. **Failures:** how are worker deaths, network partitions, and coordinator failovers handled?
10. **Fencing:** can old workers commit after ownership moves?
11. **Feedback:** are convergence criteria, iteration limits, or cancellation enforced?
12. **Progress:** are watermarks/frontiers and epoch completions tracked separately?
13. **Durability:** have outputs committed before signaling `SUCCEEDED`?
14. **Observability:** are outstanding tasks, in-flight messages, pending async work, and termination waits exposed?
15. **Recovery:** can the detector restore bookkeeping after a coordinator/process crash?

Termination detection in distributed graphs is the problem of proving simultaneously that no sources are permitted to generate work and no tasks, messages, callbacks, or timers remain outstanding within the considered scope. Idle states, empty queues, successful checkpoints, or zero throughput are merely local signals. Counters/credits, lineage acknowledgements, tokens, or consistent snapshots provide the coordination mechanisms to draw global conclusions. For unbounded streams, define completion by window, epoch, or partition; for finite graphs, report success only after all work has drained and outputs are durably committed.
