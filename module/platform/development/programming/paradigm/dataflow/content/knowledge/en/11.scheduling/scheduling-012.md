# Coordinating Cancellation and Termination of the Entire Graph

A dataflow graph typically consists of multiple sources, operators, queues, and sinks running concurrently. When work completes, when a user requests stopping, or when a branch hits an error, the scheduler must coordinate the entire graph to avoid spawning more work, dropping accepted data, holding resources indefinitely, or leaving processes blocked forever on queues.

**Normal completion, cancellation, and failure are three distinct states.** Normal completion indicates sources have stopped emitting and in-flight data has been finished per contract. Cancellation reflects a request to stop running or pending work. Failure indicates part of the work could not finish as expected. Each case requires its own signaling policy, handling of waiting data, resource cleanup, and result reporting.

This lesson belongs to the **Scheduling** chapter of the `DATAFLOW_PROGRAMMING` module, focusing on coordinating the lifecycle of an entire graph—from halting new input ingestion, propagating cancellation requests, draining buffers, and awaiting task termination to confirming terminal state.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish completion, cancellation, failure, timeout, and idle state in a dataflow graph.
2. Describe the lifecycle of graphs, nodes, tasks, and channels; determine conditions to declare the whole graph finished.
3. Design a graceful shutdown procedure to stop new inputs while finishing already accepted data.
4. Design cancellation propagation across fan-out, fan-in, and feedback loops.
5. Explain why cancelling a `CompletableFuture` does not automatically stop all upstream work or interrupt running tasks.
6. Use cancellation tokens, interruption, timeouts, and cleanup mechanisms to build cooperatively cancellable tasks.
7. Distinguish cancellation from backpressure, end-of-stream, and poison pills.
8. Test race conditions, running tasks, non-empty queues, side effects, and resource release.

## 2. Lifecycle of a Dataflow Graph

### 2.1. States to Distinguish

A scheduler should track states at both graph and node levels. A simple lifecycle can include:

| State | Meaning |
| --- | --- |
| `CREATED` | Graph is configured, has not yet accepted work |
| `RUNNING` | Sources are allowed to emit and nodes are processing |
| `DRAINING` | No new inputs accepted; already accepted data continues toward sinks |
| `CANCELLING` | Cancellation requested; nodes are stopping and releasing resources |
| `COMPLETED` | Sources finished, in-flight work processed, and sinks finished normally |
| `CANCELLED` | Graph stopped upon cancellation request |
| `FAILED` | Graph ended due to an unhandled error or fail-fast policy |

Not every runtime uses these exact names. What matters is distinguishing **stopping input acceptance**, **waiting to drain**, **cancelling**, and **completely stopped**.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: start
    RUNNING --> DRAINING: graceful stop
    RUNNING --> CANCELLING: cancel request
    RUNNING --> FAILED: unhandled error
    DRAINING --> COMPLETED: all accepted work drained
    DRAINING --> CANCELLING: deadline exceeded
    DRAINING --> FAILED: drain error
    CANCELLING --> CANCELLED: tasks stopped and cleanup done
    FAILED --> CANCELLING: cleanup
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

A node can finish before the graph; the graph is finished only when all relevant nodes, channels, and work satisfy the pipeline's overall termination conditions.

### 2.2. Completion Differs from Cancellation

**Normal completion** usually begins at the source: the source declares no more items will arrive. Operators receive all emitted data, process buffered items, pass completion signals downstream, and finally sinks finish.

**Cancellation** usually starts from a party that no longer wants data—such as a subscriber, API caller, or scheduler. The cancel request propagates upstream and to related tasks to stop generating more data. Depending on policy, pending data may be discarded, returned to durable queues, or drained.

A cancelled subscriber should not expect `onComplete` as if the stream ended normally. In Reactive Streams, cancellation is a separate control signal; it is not synonymous with terminal completion.

### 2.3. Failure Is Another Termination Path

A node may throw an exception, lose connectivity, or miss a deadline. The scheduler must decide:

- **Fail-fast:** mark the graph failed, stop sources, and cancel remaining branches.
- **Branch isolation:** mark only the failing branch as failed while independent branches continue.
- **Retry:** retry the node or record under bounded attempts and backoff.
- **Error-as-data:** turn errors into records for downstream classification, logging, or dead-letter routing.

This policy must be defined upfront. Otherwise, a minor error in an auxiliary branch might halt the whole pipeline, or conversely, the graph might report completion even though a mandatory branch failed.

## 3. Conditions to Consider the Entire Graph Completed

The final future finishing does not automatically mean every resource in the graph has been released. The scheduler must define terminal conditions matching the pipeline topology.

For a typical finite DAG, common conditions are:

1. All sources have reported completion, or been stopped per policy.
2. No remaining tasks are permitted to spawn new work.
3. No messages remain in processing or in transit between nodes.
4. Buffers slated for draining have been exhausted or closed per selected policy.
5. All mandatory sinks have committed/flushed and reported terminal status.
6. Resources such as executors, subscriptions, sockets, files, timers, and connections have been closed or handed off.

~~~mermaid
flowchart TD
    S["Sources completed"] --> A{"No new work can be created?"}
    A -->|"No"| W["Wait for producers / in-flight work"]
    W --> A
    A -->|"Yes"| B{"Queues and in-flight tasks drained?"}
    B -->|"No"| D["Continue processing accepted data"]
    D --> B
    B -->|"Yes"| C["Flush / commit sinks"]
    C --> R["Close resources"]
    R --> F["Graph COMPLETED"]
~~~

Exact conditions depend on runtime semantics. For example, one sink might be allowed to drop non-critical records on stop; another sink must commit its entire accepted batch. The scheduler must know which work was accepted and which results must be guaranteed before reporting completion.

### 3.1. `allOf` Does Not Prove the Graph Has Cleaned Up

In Java, `CompletableFuture.allOf(...)` produces a future that completes once all passed futures complete. It is useful for waiting on a set of stages, yet:

- It does not track tasks or queues omitted from the passed array.
- It does not cancel remaining futures when one future fails.
- It does not shut down executors.
- It does not guarantee external effects are committed if a future only represents a pre-commit step.

Thus, the scheduler must track the graph's job list and resources alongside combining futures.

## 4. Graceful Shutdown: Stop Accepting New Work and Drain Accepted Data

Graceful shutdown fits when the pipeline must finish already accepted work before stopping—such as during a rolling deploy or at batch end.

A common procedure:

1. **Stop accepting new inputs:** sources stop polling, listeners stop accepting, or ingress ports reject new requests.
2. **Freeze the work boundary:** identify which records/batches were accepted and belong to the active session.
3. **Allow the pipeline to drain:** nodes finish processing accepted data; queues drain in order while backpressure stays active.
4. **Flush and commit sinks:** write remaining buffers and commit transactions or checkpoints as required.
5. **Close resources:** cancel timers and close clients, subscriptions, files, connections, and executors.
6. **Report completion:** only after all mandatory steps finish.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source
    participant P as Processing nodes
    participant K as Sink
    C->>S: Stop accepting new input
    S-->>C: Source completed
    S->>P: Deliver accepted records
    P->>K: Drain remaining records
    K-->>C: Flush / commit complete
    C->>P: Close node resources
    C->>S: Close source resources
    C-->>C: Mark graph COMPLETED
~~~

### 4.1. Drain Deadlines

Never wait forever if a node hangs or a sink stops responding. Set deadlines for the entire graph or individual phases:

- Before deadline: continue draining.
- Deadline exceeded: transition to cancellation or failure per policy.
- After requesting cancel: wait a brief grace period for tasks to stop and clean up.
- If tasks refuse to stop: report incomplete shutdown, log surviving tasks/resources, and escalate operationally.

A graph deadline differs from a single-request timeout. One request timing out need not cancel the whole graph if that branch can recover independently.

### 4.2. Draining Does Not Mean Accepting Data Forever

If the source is never told to stop emitting, queues can continuously receive fresh data and never empty. Graceful shutdown must **close the ingress gate first**, or define a finite boundary such as an offset, watermark, batch ID, or epoch. Without a boundary, the scheduler cannot tell when accepted work has finished draining.

## 5. Cancellation: Propagating Cancel Requests Across the Graph

### 5.1. Cancellation Is a Control Signal

Cancellation usually triggers when:

- A user closes a request or actively aborts a job.
- Downstream no longer needs data.
- A stage exceeds its deadline.
- A node fails and fail-fast policy requires halting the entire graph.
- The system must reclaim resources or swap the graph.

Cancellation handling should be **idempotent**: calling it multiple times still drives one valid stop sequence. Cleanup callbacks must also avoid closing the same resource in an error-inducing way.

### 5.2. Propagation Direction

In a linear pipeline, downstream cancellation typically tells upstream to stop emitting. In graphs with fan-out/fan-in, policies are more nuanced.

~~~mermaid
flowchart LR
    S["Shared source"] --> R["Router"]
    R --> A["Branch A"]
    R --> B["Branch B"]
    A --> J["Join"]
    B --> J
    J --> K["Sink"]
    K -. "cancel" .-> J
    J -. "cancel" .-> A
    J -. "cancel" .-> B
    A -. "stop demand" .-> R
    B -. "stop demand" .-> R
    R -. "stop source" .-> S
~~~

Questions to answer:

- If the sink cancels, should all upstream stop?
- If only branch A stops needing data, does branch B continue?
- Should a shared source stop when one branch cancels, or only when zero branches need it?
- In fan-in, does one failing input cancel the other inputs?
- Are messages already sent to a branch but unprocessed discarded, drained, or re-queued?

A shared source may need **reference counting** or subscriber registration so it stops only when no active consumer remains. Cancelling one branch must not accidentally halt sibling branches if the graph is designed for error isolation.

### 5.3. Cancelling a Task Does Not Mean It Has Stopped

A cancel call might only flip a flag or post a signal. A running task must observe and exit:

- Check cancellation tokens at work boundaries.
- Respect thread interruption when the runtime uses interrupts.
- Enforce I/O timeouts.
- Invoke cancel APIs on external clients or subscriptions.
- Close underlying resources to unblock waiting operations if the API supports it.

Do not report the graph `CANCELLED` the instant a cancel command is issued. Wait until tasks stop, queues are handled per policy, and cleanup finishes.

## 6. Fan-Out, Fan-In, and Cancellation Policies

### 6.1. Fan-Out: One Source, Multiple Branches

When an event fans out to A, B, and C, one branch cancelling can follow several policies:

| Policy | Behavior |
| --- | --- |
| **Cancel-all** | One mandatory branch cancelling stops the entire graph |
| **Cancel-branch** | Stops only the requested branch; other branches continue |
| **Required/optional branches** | Required branches determine graph outcome; optional branches may be dropped |
| **Wait-all** | Wait for every branch to terminate before the sink aggregates |
| **Quorum** | Only a minimum count/subset of results is needed; remaining branches may be cancelled |

Choose based on business contracts. For instance, a report needing all three sources uses wait-all; an aggregation view may accept quorum; a mandatory audit must not be treated as optional if compliance requires recording it.

### 6.2. Fan-In: One Input Ends Early

For operators combining multiple upstreams, distinguish:

- One upstream completes normally: the operator may continue depending on semantics—e.g., `zip` typically emits no further tuples if a finished source has no matching item.
- One upstream cancels: downstream may cancel as well or switch to partial-result mode if supported.
- One upstream fails: fail-fast, fallback, or error-as-data per policy.

Never assume all fan-in operators treat one upstream finishing the same way. `zip`, `combineLatest`, `merge`, and `join` each have distinct termination rules.

## 7. Feedback Loops and Global Termination Detection

In a cyclic graph, observing empty queues at one instant **does not prove the graph has finished**. A message might be in flight, an actor might be mid-computation, or a source might still emit new data.

How termination is determined depends on the model:

- **End-of-stream/termination token:** finite sources emit a termination signal following pipeline protocol.
- **Iteration boundary:** each round has finite steps; a round ends when all workers report completion and no deltas remain.
- **Convergence:** stop when results reach a fixed point or error drops below a defined threshold.
- **Quiescence detection:** confirm zero running tasks, zero in-flight messages, and zero sources capable of generating new work.
- **External cancellation:** the coordinator requests a stop; this is a control decision, not proof of algorithmic convergence.

~~~mermaid
flowchart TD
    Q["Queues empty at an instant"] --> I{"Any task running?"}
    I -->|"Yes"| N["Not finished"]
    I -->|"No"| M{"Messages in flight or sources still emitting?"}
    M -->|"Yes"| N
    M -->|"No"| E{"Model termination condition met?"}
    E -->|"No"| N
    E -->|"Yes"| F["Can declare quiescent / complete"]
~~~

In KPN, an actor may be blocked waiting for valid tokens; in SDF, an actor may lack enough tokens to fire; in dynamic dataflow, sources or rules may spawn new branches. Use model-specific semantics to distinguish idle, deadlock, convergence, and completion.

### 7.1. End-of-Stream Tokens Are Not Cancellation

An end-of-stream (EOS) token travels on the data channel and informs consumers: no normal data follows on this stream. Cancellation is a control signal requesting a halt. These two signals should not be used interchangeably.

If using poison pills in a Java queue, ensure:
- The sentinel cannot be confused with valid data.
- Each consumer receives the right number of termination signals by design.
- Producers emit no further data after EOS.
- Producer failures still have a way to wake waiting consumers.
- Cancellation can wake blocked tasks without depending on free space in a full queue to enqueue a sentinel.

## 8. Backpressure, Queues, and Unprocessed Data

Cancellation and backpressure relate, yet serve different goals:

- **Backpressure** throttles input rate or admitted volume.
- **Cancellation** requests halting work or stopping input acceptance.
- **Graceful drain** finishes already accepted work before closing.
- **Drop/requeue** decides the fate of buffered data upon stopping.

When stopping a graph, the scheduler must choose how to handle queues:

| Policy | Meaning | Risks/Conditions |
| --- | --- | --- |
| Drain | Process all accepted elements | Can drag out if consumers are slow |
| Discard | Drop unprocessed elements | Suitable only when business permits |
| Requeue | Return items to source/durable queue | Needs offsets/acks and idempotency |
| Persist checkpoint | Save state and position to resume later | Requires consistent snapshots |
| Dead-letter | Route failed/unhandled items separately | Needs monitoring and replay procedures |

Do not call `clear()` on queues as a default shutdown step. That can silently drop data already acknowledged as accepted.

## 9. Java 17: Coordinating Cancellation of a CompletableFuture Graph

`CompletableFuture` is useful for expressing stage dependencies. However, **cancelling one future does not automatically cancel the whole graph**.

Important Java details:

- `CompletableFuture.cancel(boolean)` completes the future in a cancelled state.
- The `mayInterruptIfRunning` parameter **is not used to interrupt threads in `CompletableFuture`'s implementation**.
- Cancelling a dependent future does not automatically cancel upstream or sibling futures.
- `allOf` combines completion outcomes; it does not propagate cancellation or shut down executors.
- Running tasks must cooperate via cancellation tokens, interruption checks, or cancellable I/O APIs.

The following example illustrates a coordinator holding a stage list, a cancellation token, and an executor. On cancel, it flips the token, cancels registered futures, and asks the executor to stop. On normal termination, the executor shuts down and awaits task completion.

~~~java
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Function;
import java.util.function.Supplier;

public class GraphLifecycleDemo {
    static final class GraphRun {
        private final ExecutorService executor =
            Executors.newFixedThreadPool(3);
        private final AtomicBoolean cancelled = new AtomicBoolean(false);
        private final List<CompletableFuture<?>> stages =
            new CopyOnWriteArrayList<>();

        void checkActive() {
            if (cancelled.get() || Thread.currentThread().isInterrupted()) {
                throw new CancellationException("Graph is stopping");
            }
        }

        <T> CompletableFuture<T> submit(Supplier<T> work) {
            checkActive();
            CompletableFuture<T> future = CompletableFuture.supplyAsync(() -> {
                checkActive();
                T result = work.get();
                checkActive();
                return result;
            }, executor);
            stages.add(future);
            return future;
        }

        <T, R> CompletableFuture<R> map(
                CompletableFuture<T> upstream,
                Function<T, R> mapper) {
            checkActive();
            CompletableFuture<R> future = upstream.thenApplyAsync(value -> {
                checkActive();
                R result = mapper.apply(value);
                checkActive();
                return result;
            }, executor);
            stages.add(future);
            return future;
        }

        void cancel() {
            if (cancelled.compareAndSet(false, true)) {
                stages.forEach(stage -> stage.cancel(true));
                // shutdownNow attempts to interrupt running tasks.
                executor.shutdownNow();
            }
        }

        boolean isShutdown() {
            return executor.isShutdown();
        }

        void shutdownGracefully() throws InterruptedException {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                cancel();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Graph tasks did not stop before deadline"
                    );
                }
            }
        }

        void awaitAfterCancellation() throws InterruptedException {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Cancelled graph still has running tasks"
                );
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        GraphRun run = new GraphRun();

        try {
            CompletableFuture<Integer> source =
                run.submit(() -> 21);

            CompletableFuture<Integer> transformed =
                run.map(source, value -> value * 2);

            CompletableFuture<String> sink =
                run.map(transformed, value -> "result=" + value);

            System.out.println(sink.join()); // result=42
        } catch (CompletionException | CancellationException ex) {
            run.cancel();
            throw ex;
        } finally {
            if (run.isShutdown()) {
                run.awaitAfterCancellation();
            } else {
                run.shutdownGracefully();
            }
        }
    }
}
~~~

### 9.1. Coordinating Cancellation from Outside

In real applications, a user stop request, timeout, or mandatory branch failure can call `run.cancel()`. The coordinator performs these steps:

1. Set the cancellation token so unstarted or running stages recognize the stop request.
2. Cancel registered futures so results are no longer awaited.
3. Call `shutdownNow()` to ask the executor to interrupt running workers.
4. Await executor termination within a grace period.
5. Report an operational error if tasks fail to stop on time.

**Important limitation of the example:** `CompletableFuture.cancel(true)` does not interrupt an actively running computation. `shutdownNow()` only sends interrupts to worker threads; tasks must honor interrupts or check tokens. In long compute loops, invoke `checkActive()` periodically. For HTTP/database calls, configure timeouts and invoke client cancel/close APIs; setting a flag alone is not enough.

Also, the example uses `shutdownNow()` for immediate cancellation. For a graceful stop, stop accepting new work first, let accepted stages finish, then call `shutdown()` and wait for executor termination.

### 9.2. Do Not Confuse Graph Futures with Graph Resource Lifecycle

A `CompletableFuture` can report cancellation while background work is still running. Therefore, terminal futures and executor termination are two distinct conditions. The scheduler should wait for both **stage outcomes** and **worker/resource lifecycle** before declaring the graph fully stopped.

## 10. Reactive Streams and Cancellation

In Reactive Streams, a subscriber receives a `Subscription` and calls `request(n)` to demand data. When it no longer needs data, it calls `cancel()`.

~~~java
subscription.cancel();
~~~

Cancellation tells the publisher to stop emitting to that subscriber. The subscriber should not wait for an `onComplete()` as in normal termination. Publishers and operators must release resources, stop spawning work, and honor cancellation per contract.

In Java SE `Flow`, the corresponding interfaces reside in `java.util.concurrent.Flow`. In Reactor, `Disposable.dispose()` cancels a subscription/disposable:

~~~java
Disposable disposable = flux.subscribe(this::handle);
disposable.dispose();
~~~

Key points to remember:

- `request(0)` or negative requests are not cancellation; the protocol requires positive demand.
- `cancel()` does not automatically undo already-executed side effects.
- External I/O already dispatched may be unrecallable.
- Operators may hold buffers/prefetch items; cancellation must clear or release retained data per library policy.
- If a graph has multiple subscribers sharing a source, cancelling one subscription does not automatically stop the shared source for other subscribers.

### 10.1. Graceful Completion in Reactive Streams

When a source emits `onComplete()`, operators can finish processing already-received data before forwarding the terminal signal downstream. This is the normal termination path.

When a subscriber calls `cancel()`, the publisher is instructed to stop emitting to that subscriber. This is the cancellation path. If the application must drain certain records before cancelling, design data boundaries and shutdown sequences before invoking cancel.

## 11. Retries, Side Effects, and Transaction Boundaries

Cancellation can happen at any instant, including after a side effect succeeded yet before the application recorded/acked the outcome.

Example:

1. Consumer receives event `PAY-42`.
2. Handler calls payment API and the external system records the transaction.
3. Worker is cancelled before writing a checkpoint or acking the message.
4. Event is redelivered when the graph restarts.
5. Handler might call the payment API a second time.

Therefore, **cancelling does not mean the effect never happened**. For critical side effects, use:

- Stable idempotency keys per event/operation.
- Appropriate transactions or outbox/inbox patterns.
- Consistent checkpoints and offsets.
- Bounded retries, backoff, and error classification.
- Persisted processing state distinguishing committed from uncommitted work.

For sinks, define precisely when an item counts as "processed": after entering a buffer, after database commit, after broker ack, or after external API confirmation. Those milestones are not equivalent.

## 12. Testing, Observability, and Troubleshooting

### 12.1. Lifecycle Test Matrix

| Scenario | Outcome to Verify |
| --- | --- |
| Source completes normally | Accepted data drains to sink, graph `COMPLETED` |
| Cancelled before tasks run | No more work accepted; graph reaches `CANCELLED` |
| Cancelled during CPU compute | Token/interruption observed, task exits within deadline |
| Cancelled while blocked on queue | Task woken up or timed out; executor does not hang |
| Cancelled during active I/O | Client timeouts/cancels/closes per API capability |
| One fan-out branch cancels | Remaining branches obey required/optional policy |
| Mandatory branch fails | Graph fails fast or transitions per policy |
| Drain exceeds deadline | Transitions to cancellation/failure and reports unfinished work |
| Repeated cancellations | Cleanup does not error; state never reverts to RUNNING |
| Cancelled after side effect, before ack | Replay produces no duplicate business effect |
| Cycle has no remaining data | Distinguishes idle, deadlock, convergence, and completion |

### 12.2. Operational Metrics

Monitor:

- Graph counts by state: `RUNNING`, `DRAINING`, `CANCELLING`, `COMPLETED`, `CANCELLED`, `FAILED`.
- Elapsed time from stop request to actual graph termination.
- Tasks still running after cancellation and tasks exceeding grace period.
- Queue depth, in-flight messages, and messages drained/discarded/requeued.
- Cleanup errors, timeouts, and unhandled interruptions.
- Events retried after cancellation and deduplicated duplicates.
- Sink flush/commit duration.

Logs/traces should include `graphId`, `nodeId`, `taskId`, `cancelReason`, and `deadline` for investigation. In metrics, avoid unique IDs as high-cardinality labels; use finite labels such as node type, terminal status, and cancel reason.

### 12.3. When a Graph Fails to Stop

If a graph received cancellation yet fails to reach a terminal state:

1. Identify surviving nodes/tasks and inspect their thread states.
2. Check whether tasks ignore tokens/interruptions or wait on I/O without timeouts.
3. Check whether queue consumers are blocked without receiving wake-up signals.
4. Check whether cleanup callbacks are hanging or deadlocked.
5. Identify open side effects/transactions and how to safely rollback or commit.
6. Report incomplete shutdown status; do not report `CANCELLED` solely because a cancel command was sent.

## 13. Practice Exercise

An order processing pipeline has the graph:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> R["Route"]
    R --> P["Payment branch"]
    R --> A["Audit branch"]
    P --> J["Join result"]
    A --> J
    J --> K["Order sink"]
~~~

Tasks:

1. Describe conditions to mark the graph `COMPLETED` after the source emits 100 orders.
2. If the Payment operator fails on order 40, describe two distinct policies: graph-wide fail-fast and branch isolation.
3. If the user requests cancellation while processing order 60, outline steps to stop accepting input, propagate cancellation, handle queues, and clean up.
4. If Audit is a mandatory branch, may the graph report completion when Payment succeeds but Audit has not committed?
5. If the payment API succeeded yet cancellation occurred before ack, what design prevents double charging on replay?
6. Explain why `CompletableFuture.cancel(true)` is insufficient to stop all stages and why `allOf` does not cancel siblings.
7. For a feedback loop without EOS, propose convergence or quiescence conditions to determine normal termination.

### Reference Hints

- The graph is `COMPLETED` only when the source stops emitting, all orders are processed per contract, both mandatory Payment and Audit commit, zero tasks/messages remain in flight, and resources are closed.
- Fail-fast halts the whole graph and handles unfinished work via retry/requeue; branch isolation can keep Audit or independent branches running per policy.
- Cancellation requires closing ingress, propagating cancellation, waking blocked tasks, selecting drain/discard/requeue for queues, waiting for tasks, and closing resources.
- If Audit is mandatory, do not report completion before Audit commits.
- Use idempotency keys per payment/event ID along with appropriate transactions/checkpoints.
- `CompletableFuture.cancel(true)` does not interrupt running computations; dependent futures do not cancel upstream. `allOf` only awaits passed futures.
- For loops, use convergence/fixed-point conditions or protocols detecting zero running tasks and zero in-flight messages; empty queues at one instant are insufficient.

## 14. Takeaways

- **Completion** is normal termination after accepted data is processed per contract.
- **Cancellation** is a stop request; signals must propagate, tasks must exit, and cleanup must run.
- **Failure** is error termination; fail-fast, branch isolation, retry, and error-as-data are distinct policies.
- **Graceful shutdown** stops new intake, drains accepted data, flushes/commits sinks, and then closes resources.
- **Cancellation** must account for fan-out, fan-in, shared sources, queues, running tasks, and external I/O.
- `CompletableFuture.cancel(true)` does not interrupt computations automatically; use cancellation tokens, interruption, and appropriate cancellation APIs.
- Backpressure throttles load; EOS signals end of data; cancellation requests stopping. None of these three mechanisms replaces the others.
- Report the graph terminal only after termination conditions, tasks, and resources are verified closed.

When building a scheduler, clearly define **who may request stopping, which nodes signals traverse, how waiting data is handled, and what conditions prove the entire graph has truly terminated**. This is essential for pipelines to stop safely during deployments, failures, or cancellation requests.
