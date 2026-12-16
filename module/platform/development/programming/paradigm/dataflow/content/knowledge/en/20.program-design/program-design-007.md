# Defining Policies for Errors, Ordering, Cancellation, and Completion

## Lesson Objectives

In **Dataflow Programming**, a graph describes how data flows through operators, but making a program run reliably also requires defining how the graph reacts to failures, concurrent record processing, branch cancellation, and source termination. These rules are part of program design because they govern which records are emitted, which effects have committed, and when the system is allowed to confirm completion.

A pipeline needs four interconnected policy groups:

- **Error policy:** are errors retried, isolated, routed to an error branch, or allowed to halt the graph?
- **Ordering policy:** what order must be preserved under parallel execution or when multiple inputs merge?
- **Cancellation policy:** which nodes receive cancellation, how are in-flight tasks stopped, and how are resources released?
- **Completion policy:** when is a record, a stage, or the entire graph considered complete?

After this lesson, learners will be able to:

- Distinguish errors, cancellation, and completion in the lifecycle of a record and a graph.
- Choose fail-fast, retry, isolate-and-continue, or dead-letter strategies per contract.
- Specify global, per-partition/key, event-time, or unordered semantics.
- Preserve output order under parallel execution using sequence numbers and bounded reorder buffers.
- Design cooperative cancellation, deadlines, and resource cleanup.
- Distinguish processing completion from commit and ACK completion.
- Design drain, flush, checkpoint, and graceful shutdown flows.
- Handle fan-out/fan-in, failing branches, and races between cancellation and commit.
- Implement control flows using Java 17 CompletableFuture.
- Test error, ordering, cancellation, and completion cases.

## 1. Record and Graph Lifecycles

A record typically passes through several states before producing a durable outcome:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Accepted
    Accepted --> Processing
    Processing --> Committed: output durable
    Processing --> Retrying: transient failure
    Retrying --> Processing: retry eligible
    Processing --> Rejected: permanent failure
    Processing --> Cancelled: cancellation accepted
    Rejected --> DeadLettered: DLQ durable
    Committed --> Acknowledged: source ACK
    DeadLettered --> Acknowledged: source ACK after DLQ
    Acknowledged --> [*]
    Cancelled --> [*]
~~~

This is a conceptual model. Specific runtimes may include additional states such as queued, timed-out, checkpointed, or waiting-for-dependency. What matters is defining state transitions clearly and specifying when ACKs are allowed.

### Four Concepts That Must Not Be Conflated

| Concept | Meaning | Example |
|---|---|---|
| Error | An operation fails to produce a valid result per contract | Parse failure, database timeout |
| Retry | Re-attempting an operation after classifying an error | Re-calling an API after backoff |
| Cancellation | Stopping work upon a cancel request | User stops job or deadline expires |
| Completion | Work has reached a terminal state per contract | Output committed and source ACKed |

Cancellation is not necessarily a data error and should not automatically route records to a DLQ. Completion also does not equate to a function returning; output may still not be durably persisted.

### Completion Scopes

- **Record completion:** a record has succeeded or been handed off to a durable error path.
- **Operator completion:** the operator has processed all assigned inputs and flushed required state/outputs.
- **Partition completion:** every record in the partition scope has reached a terminal outcome and checkpoints/offsets are committed per policy.
- **Graph completion:** sources have finished or stopped accepting inputs, in-flight tasks have drained or settled per shutdown policy, sinks have flushed/committed, and the final checkpoint is complete.

An unbounded streaming graph typically has no natural normal completion. It runs until shutdown, cancellation, or terminal failure.

## 2. Designing Error Policies

Do not let every exception automatically halt the whole graph, nor swallow every exception to keep the pipeline running. Error policies must reflect failure severity and business requirements.

### Error Classification

| Error Category | Examples | Typical Policy |
|---|---|---|
| Decode/schema error | Corrupted payload, wrong field type | Reject or DLQ |
| Business validation | Negative amount, unsupported currency | Reject, audit, or DLQ per contract |
| Transient dependency | Brief timeout, connection reset, HTTP 503 | Bounded retry with backoff |
| Throttling | HTTP 429, temporary quota | Honor `Retry-After` and slow down |
| Configuration/authentication | Wrong endpoint, permission denied | Stop/alert; retry only if remediable |
| Resource pressure | Full queue, exhausted connection pool | Backpressure, lower concurrency |
| Programming/invariant error | Unexpected null, negative state, broken invariant | Fail task/graph and investigate |
| Cancellation | Deadline or user stop request | Run cancellation protocol |

Classifiers should inspect root causes, error codes, dependencies, attempt counts, deadlines, and circuit breaker states. Do not classify solely by exception class name when one exception type can represent multiple causes.

### Four Error-Handling Strategies

**Fail-fast** immediately stops the processing scope on a terminal error. Suitable when partial invalid data makes the overall result unreliable, such as an atomic financial batch.

**Retry** re-attempts recoverable failures. Retries require max attempts, deadlines, backoff, jitter, and idempotency.

**Isolate-and-continue** isolates the failing record or partition, records the error outcome, and lets the rest continue. Suitable when records are independent and partial processing is acceptable.

**Dead-letter/quarantine** persists the record with error metadata for investigation and later redrive. Writing to the DLQ must be durable before the source is ACKed.

### Choosing Error Scope

| Scope | Example | Behavior |
|---|---|---|
| Record-level | One malformed JSON | Route that individual record |
| Key-level | One customer's state fails | Isolate key or partition if semantics allow |
| Partition-level | Broker partition unreadable | Pause/retry/restart partition |
| Operator-level | Shared dependency fails | Circuit breaker or restart operator |
| Graph-level | Global invariant violated | Fail graph and require intervention |

Do not escalate a single record failure into a graph failure if it can be isolated safely. Conversely, do not isolate an error that corrupts shared state and continue emitting wrong results.

### Error Channels and Typed Outcomes

For expected business errors, outcomes can be modeled as explicit branches:

~~~text
Result =
  Success(value)
  | Rejected(reason)
  | Retryable(error, retryAfter)
  | PermanentFailure(error)
  | Cancelled(reason)
~~~

This representation lets the graph route errors intentionally. Exceptions remain useful for unexpected or infrastructure failures, but should not be used as normal business data when outcomes are expected.

### Never Blindly Retry Side Effects

If a database commits but the response times out, a retry may write again. Side-effecting operations need idempotency keys, unique constraints, transactions, or outbox/inbox patterns. Choose retry scopes so already-succeeded steps are not repeated without duplicate protection.

## 3. Error Propagation Through the Graph

A graph can propagate errors along edges, convert errors into data, or isolate errors at nodes:

~~~mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V -->|"valid"| E["Enrich"]
    V -->|"invalid"| D["Validation DLQ"]
    E -->|"success"| P["Persist"]
    E -->|"transient"| R["Retry policy"]
    R --> E
    E -->|"permanent/exhausted"| Q["Enrichment DLQ"]
    P --> O["Output"]
~~~

### Fail-Fast Propagation

When an operator emits a terminal error, the runtime can:

1. Mark the operator as failed.
2. Stop accepting new inputs into the operator.
3. Propagate the error downstream or to the supervisor.
4. Cancel related work.
5. Restore from checkpoint or request a restart.

Appropriate for graphs with tightly coupled state, batch transactions, or global invariants.

### Error Side Outputs

An operator can emit successful outputs and error outputs separately. This keeps the main pipeline running when errors can be isolated per record.

Error side outputs need their own capacity and durability. If the DLQ slows down or fills up, the pipeline must apply backpressure or stop accepting inputs; errors must never be dropped silently.

### Retrying at the Right Boundary

Place retries around operations that experience transient errors and can be safely repeated. For example, retrying customer lookup independently is often better than retrying the entire `decode → validate → lookup → persist` chain.

Retrying the whole chain reruns earlier operators. While acceptable for pure functions, this is dangerous for audits, counters, or external side effects.

### Error Recovery Must Not Mask Invariant Violations

If an aggregate count goes negative or a checkpoint is incompatible, retrying the same operation will not fix the bug. Invariant violations must fail explicitly, save diagnostic context, and recover from a trusted state.

## 4. Defining Ordering Policies

Parallel processing often makes completion order differ from arrival order. Before selecting concurrency, establish which ordering business rules require.

| Ordering Policy | Guarantee | Example |
|---|---|---|
| Global FIFO | All records emitted in global arrival order | A single sequential log |
| Per-partition FIFO | Order preserved within each partition | Message broker partitions |
| Per-key FIFO | Order preserved within the same customer/account | Balance updates |
| Event-time order | Processed by event timestamp within watermark/lateness bounds | Sensor analytics |
| Unordered | No ordering guarantee across records | Independent image thumbnails |

Ordering must be documented in source, edge, operator, and sink contracts. If only per-key ordering is needed, do not serialize the entire graph; partitioning by key and processing sequentially within each key allows keys to run concurrently.

### Arrival Order, Processing Order, and Completion Order

These three orders differ:

- Arrival order: order in which the source emits records.
- Processing order: order in which an operator begins processing.
- Completion order: order in which operations finish.

Example:

~~~text
Arrival:    E1, E2, E3
Start:      E1, E2, E3
Complete:   E2, E3, E1
~~~

If the sink emits immediately as each future finishes, output will be `E2, E3, E1`. Preserving `E1, E2, E3` requires per-key serialization or sequence numbers with a reorder buffer.

### Preserving Order with Sequence Numbers

Assign monotonically increasing sequence numbers within the ordering scope:

~~~text
Input:
  (seq=1, E1)
  (seq=2, E2)
  (seq=3, E3)

Completion:
  (seq=2, result2)
  (seq=3, result3)
  (seq=1, result1)

Ordered emit:
  result1, result2, result3
~~~

The reorder buffer holds completed results that cannot be emitted yet because earlier sequence numbers are still missing.

### Bounded Reorder Buffers

Reorder buffers must be bounded:

- Bound record count and total bytes.
- Pause or reduce concurrency when the buffer nears capacity.
- Set a timeout for missing sequence numbers.
- Define a gap policy: retry, fail partition, DLQ, or skip with audit.
- Release records only when sequences commit or are handled per gap policy.

If the first sequence hangs indefinitely, the buffer can hold back all subsequent results and cause head-of-line blocking. Never use an unbounded buffer to mask ordering bugs.

### Event-Time Order Is Not FIFO

Event-time windows commonly receive events out of order. Watermarks indicate event-time progress where the runtime estimates most earlier data has arrived; late events may still be accepted within allowed lateness. Never substitute worker wall-clock time for event time when business rules require source timestamps.

## 5. Ordering with Multiple Inputs and Fan-In

Fan-in combines multiple sources or branches. Relative ordering across inputs can be non-deterministic when they run concurrently.

### Merging Two Streams

If streams A and B are independent, merging can emit records in arrival order:

~~~text
A: A1, A2, A3
B: B1, B2, B3

Possible merged order:
  A1, B1, B2, A2, A3, B3
~~~

If global order is required, a shared sequence or timestamp with tie-breaking rules is necessary. Timestamps alone are insufficient if two events share the same timestamp or clocks are unsynchronized.

### Joining Two Streams

Keyed joins must define:

- Key equality and multiplicity.
- Time bounds or windows for unbounded streams.
- Event-time vs. processing-time semantics.
- Late events and corrections.
- Emission order of joined results.
- State retention and cleanup.

Join outputs may emit in the order matches are discovered rather than the order of either input alone. State this explicitly if downstream expects ordering.

### Fan-Out and Independent Branches

When a record is sent to multiple branches, each branch can finish at a different time. Three common models exist:

- **All-required:** a record is complete only once all mandatory branches have committed.
- **Independent branches:** each branch tracks its own progress/ACK; the overall graph monitors each branch.
- **Durable handoff:** write one durable event/outbox and let downstream branches consume independently.

Do not ACK the source just because a fast branch finishes if another branch is a required output and lacks a durable handoff.

## 6. Cancellation Policies

Cancellation is a request not to continue part or all of the work. It can originate from:

- A user stopping a job.
- A deadline or timeout expiring.
- Upstream being cancelled or running out of inputs.
- One fail-fast branch making sibling branches unnecessary.
- System shutdown or loss of partition ownership.
- A circuit breaker or resource policy halting further requests.

### Cancellation Needs a Scope

| Scope | Behavior |
|---|---|
| Task-level | Cancel a single operation or record |
| Branch-level | Cancel one fan-out branch |
| Partition-level | Stop processing one partition/key group |
| Graph-level | Stop the entire graph |
| Deadline cancellation | Cancel work that cannot finish within the time limit |

Cancellation requests must specify scope so unrelated work is not stopped unintentionally.

### Cancellation Propagation

~~~mermaid
flowchart TD
    C["Cancellation request"] --> S["Stop accepting new input"]
    S --> P["Propagate to child tasks"]
    P --> I["Signal in-flight operations"]
    I --> R["Release resources / settle state"]
    R --> F["Report cancelled or drained"]
~~~

Typically, cancellation flows downward from the coordinating scope to child tasks. When an operator no longer has consumers, the runtime may propagate cancellation upstream to stop generating unneeded data. Exact propagation direction depends on graph structure and ownership.

### Cooperative Cancellation

Many operations cannot be halted safely at an arbitrary instruction. The common approach is cooperative cancellation:

1. Set a cancellation token/flag.
2. Operators check the token at safe points.
3. Do not start new side effects after seeing the signal.
4. Cancel in-flight I/O requests if the client supports it.
5. Perform cleanup and return a terminal outcome.

If an operation ignores the token and does not support cancellation, it may continue running after the caller requested cancellation.

### Cancellation Does Not Undo Committed Side Effects

If a database has already committed an order, cancelling a future afterward does not delete that order. Undoing effects requires transaction rollback before commit or a compensating action under a saga model.

Therefore, cancellation policies must identify the commit point:

- Before commit: can cancel and omit output.
- After commit but before ACK: the record may be redelivered by the source; the sink needs idempotency.
- After ACK: the record is complete per source contract; cancellation must not erase the result.

### CompletableFuture Cancellation

`CompletableFuture.cancel(true)` completes the future in a cancelled/exceptional state. The `mayInterruptIfRunning` parameter is not a reliable mechanism for stopping an active computation; `CompletableFuture` does not own or fully control the task producing it. I/O clients and tasks need dedicated cancellation mechanisms.

Timeout methods like `orTimeout` complete the future exceptionally when time expires, but do not guarantee the underlying request was cancelled. Pass deadlines/tokens to clients or APIs that support real timeouts.

## 7. Cancellation in Fan-Out/Fan-In

When a graph has multiple branches, define how failures or cancellations in one branch behave:

| Policy | When One Branch Fails | When Appropriate |
|---|---|---|
| Cancel siblings | Cancel remaining branches | Result is valid only if all succeed |
| Wait all | Wait for all branches to finish, then aggregate errors | Need complete results and cleanup |
| Isolate branch | Route only that branch's error | Independent branches that can proceed |
| Best effort | Tolerate failures in secondary branches per contract | Auxiliary notifications or telemetry |
| Durable handoff | Write to outbox, then deliver each branch independently | Multiple sinks needing independent progress and retries |

### Never Blindly Cancel Already-Committed Branches

If branch A committed while branch B failed, cancelling A does not undo its commit. When the whole graph retries, A may run again. Idempotency or transactions/outboxes are required for final consistency.

### Resource Cleanup

Upon cancellation, close or return:

- HTTP request/response bodies.
- Database connections/transactions.
- Files/channels/sockets.
- Timers and scheduled retries.
- Buffers and temporary files.
- Subscriptions and executor tasks.

Cleanup should be idempotent and execute across success, error, and cancellation paths. Avoid holding locks while waiting for I/O or running unbounded cleanup without timeouts.

## 8. Completion Policies: When Is Work Truly Done?

Completion needs a clear definition at every boundary.

### Record Completion

A record can be considered complete when:

- Primary outputs have durably committed; or
- The record was rejected per policy and the rejection was persisted; or
- The record was written to a durable DLQ after exhausting retries.

An operator returning an in-memory object is not enough to confirm durable completion.

### Stage Completion

A bounded stage completes when:

1. No new inputs are accepted.
2. In-flight records succeed or reach terminal outcomes.
3. State/window/batch buffers are flushed per contract.
4. Stage outputs are committed or durably handed off downstream.

### Graph Completion

A bounded graph can complete when:

- All sources emit completion or stop accepting inputs.
- All edges have drained per policy.
- All in-flight tasks have finished or been cancelled under control.
- Stateful operators have flushed required windows/aggregates.
- Sinks have flushed and committed.
- The final checkpoint/source position is persisted consistently.

An unbounded streaming graph does not emit normal completion merely because no records arrive temporarily. Idle is not the same as completed.

### Completion Signals and Sink Commits

In Reactive Streams, a Publisher emits `onComplete` when no elements remain and it finishes normally; `onError` is a terminal failure. These two terminal signals never both occur on the same subscription. Cancellation from a Subscriber is a request to stop, not an `onComplete` signal.

An upstream completion signal only means upstream stopped emitting data. Downstream may still need to drain buffers, flush batches, commit transactions, or checkpoint before the graph is reported as completed.

## 9. Drain, Flush, Checkpoint, and ACK

A graceful completion sequence typically follows this order:

~~~mermaid
flowchart TD
    A["Stop accepting new input"] --> B["Drain in-flight records"]
    B --> C["Flush operator state and windows"]
    C --> D["Flush and commit sinks"]
    D --> E["Commit checkpoint / source position"]
    E --> F["Report graph completed"]
~~~

The exact order depends on the transaction model. If source offsets and sink outputs can commit in the same transaction, the runtime can use a single commit protocol. Otherwise, idempotency, outboxes, or recovery logs are needed to handle crashes between the two steps.

### Drain

Draining stops accepting new work while allowing already-accepted work to run to a terminal outcome. Draining needs a deadline; if exceeded, the system transitions to forced cancellation or saves checkpoints to resume later.

### Flush

Flushing pushes remaining buffered, batched, or windowed data out to sinks. For windowed aggregates, define partial/final outputs and how late events are handled.

### Checkpoint

Checkpoints must align consistently across:

- Read source offsets or sequences.
- Operator state.
- In-flight records or barriers.
- Sink transaction/commit references.

Checkpointing before sink commits can cause sources to replay already-written records; checkpointing after ACK but before state commits can lose updates. Commit protocols must eliminate this gap.

### ACK

ACK the source after durable output or durable handoff per contract. If the DLQ is a terminal outcome, ACK only after the DLQ envelope has been durably persisted.

If output writes succeed but the ACK fails, the source may redeliver. Sinks must be idempotent by event ID or version so retries do not create duplicate side effects.

## 10. Graceful Shutdown and Forced Shutdown

### Graceful Shutdown

1. Stop accepting new records.
2. Pause sources or stop polling.
3. Drain in-flight tasks within the allotted time.
4. Flush operator state and sink buffers.
5. Commit checkpoints/offsets.
6. Close subscriptions, clients, connection pools, and executors.
7. Report completion.

Graceful shutdown minimizes data loss but takes time and may not finish if a dependency hangs.

### Forced Shutdown

When the shutdown deadline expires:

- Trigger cancellation tokens.
- Cancel requests that support cancellation.
- Stop starting new tasks.
- Save checkpoints or recovery state if possible.
- Never ACK records without a durable outcome.
- Close remaining resources within timeouts.
- Report interrupted/failed status rather than a false completion.

Forced shutdown can cause sources to redeliver records. Idempotency and checkpoint recovery handle those redeliveries.

### Shutdown Timeouts

The shutdown timeout should exceed expected drain/flush times while staying within orchestrator limits and SLAs. Do not let shutdown wait forever; nor set it so short that every deployment kills tasks mid-commit.

## 11. Coordinating Error, Ordering, Cancellation, and Completion Policies

These four policies are not independent. A choice in one dimension affects the others:

| Situation | Error Policy | Ordering | Cancellation | Completion |
|---|---|---|---|---|
| One record has invalid schema | DLQ record | Preserve order or gap policy | Do not cancel graph | Complete after durable DLQ |
| Dependency timeout | Bounded retry | May block key if FIFO | Deadline may cancel attempt | Incomplete while retries remain |
| One sink branch fails | Retry/isolate/fail graph | Sibling branch may have committed | Cancel siblings per policy | Done only when all required outputs settle |
| User stops job | Not a poison record | Stop accepting input at boundary | Propagate cancellation | Drain/flush or report cancelled |
| Source completes | Not an error | Finish received records | Do not cancel in-flight by default | Drain then flush/commit |
| Graph-wide deadline expires | Timeout outcome | May discard reorder gaps per policy | Cancel remaining work | Do not report success if uncommitted |

### Example: Error on First Record in a FIFO Partition

If record sequence 10 retries for 30 seconds, record 11 may have to wait to maintain FIFO. If the contract permits skipping failed records after writing to a DLQ, the partition can advance to 11. If the contract forbids gaps, pause the partition or keep retrying within defined limits.

Never silently drop record 10 and emit 11 if downstream expects a contiguous sequence.

### Example: Cancellation During Sink Commit

If cancellation arrives while a sink write request is in-flight, the system may not know whether the commit succeeded. When the outcome is unknown:

- Do not assume cancellation means rollback.
- Leave the source record un-ACKed until a durable outcome is known.
- Look up the commit using the idempotency key or retry an upsert.
- ACK only after confirming the output committed or reached a terminal durable handoff.

## 12. Java 17: Error, Cancellation, and ACK Boundaries

The following example validates a record, performs asynchronous enrichment, writes to a sink, and ACKs only after the output commits. Terminal failures are classified, durably written to a DLQ, and only then ACKed. Cancellation is neither treated as a poison record nor ACKed.

~~~java
import java.util.Optional;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicBoolean;

record OrderEvent(
    long sequence,
    String eventId,
    String customerId,
    long amountCents
) {}

record Customer(String id, String tier) {}

record EnrichedOrder(
    long sequence,
    String eventId,
    String customerId,
    String tier,
    long amountCents
) {}

interface CancellationToken {
    boolean isCancelled();

    default void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Processing was cancelled");
        }
    }
}

final class CancellationSource implements CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    @Override
    public boolean isCancelled() {
        return cancelled.get();
    }

    public void cancel() {
        cancelled.set(true);
    }
}

interface CustomerClient {
    CompletionStage<Optional<Customer>> lookup(
        String customerId,
        CancellationToken cancellation
    );
}

interface OrderSink {
    CompletionStage<Void> upsert(EnrichedOrder order);
}

interface TerminalFailureSink {
    // Accepts only permanent failures or errors that exhausted retry budgets.
    CompletionStage<Void> persist(OrderEvent event, Throwable cause);
}

interface RetryingOrderProcessor {
    // Calls processOnce and retries transient failures per policy.
    CompletionStage<EnrichedOrder> processWithRetry(
        OrderEvent event,
        CancellationToken cancellation
    );
}

interface SourceAcknowledger {
    CompletionStage<Void> ack(long sequence);
}

public class OrderFlowControl {
    static OrderEvent validate(OrderEvent event) {
        if (event == null
                || event.eventId() == null
                || event.customerId() == null) {
            throw new IllegalArgumentException("Missing event/customer ID");
        }
        if (event.amountCents() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        return event;
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static CompletionStage<EnrichedOrder> processOnce(
            OrderEvent event,
            CancellationToken cancellation,
            CustomerClient customers,
            OrderSink sink,
            Executor cpuExecutor,
            Executor ioExecutor) {

        return CompletableFuture.completedFuture(event)
            .thenApplyAsync(value -> {
                cancellation.throwIfCancelled();
                return validate(value);
            }, cpuExecutor)
            .thenComposeAsync(validated -> {
                cancellation.throwIfCancelled();
                return customers.lookup(
                    validated.customerId(), cancellation
                ).thenApply(found -> {
                    cancellation.throwIfCancelled();
                    Customer customer = found.orElseThrow(
                        () -> new IllegalArgumentException(
                            "Customer not found: " + validated.customerId()
                        )
                    );
                    return new EnrichedOrder(
                        validated.sequence(),
                        validated.eventId(),
                        validated.customerId(),
                        customer.tier(),
                        validated.amountCents()
                    );
                });
            }, ioExecutor)
            .thenComposeAsync(enriched -> {
                cancellation.throwIfCancelled();
                // Sink requires idempotency by eventId because commit can
                // succeed even if client loses response or source redelivers.
                return sink.upsert(enriched).thenApply(ignored -> enriched);
            }, ioExecutor);
    }

    // RetryingOrderProcessor already retried transient failures and only returns terminal errors.
    static CompletionStage<Void> processAndSettle(
            OrderEvent event,
            CancellationToken cancellation,
            RetryingOrderProcessor processor,
            TerminalFailureSink failures,
            SourceAcknowledger acknowledger) {

        return processor.processWithRetry(event, cancellation).handle((saved, error) -> {
            if (error == null) {
                return acknowledger.ack(saved.sequence());
            }

            Throwable cause = unwrap(error);
            if (cause instanceof CancellationException) {
                // Keep source record un-ACKed so recovery continues per policy.
                return CompletableFuture.<Void>failedFuture(cause);
            }

            // Assumes classifier/retry layer determined this is a terminal failure.
            return failures.persist(event, cause)
                .thenCompose(ignored -> acknowledger.ack(event.sequence()));
        }).thenCompose(stage -> stage);
    }
}
~~~

### Reading the Processing Flow

1. Validation runs before enrichment; validation errors fail the stage.
2. Customer lookup receives the cancellation token so the client can cancel the request if supported.
3. Before the sink, the operator checks cancellation again.
4. Sink upsert must be idempotent by event ID.
5. Once the sink completes, the source is ACKed.
6. Terminal errors are durably persisted to the DLQ before ACKing.
7. Cancellation is neither routed to the DLQ nor ACKed.

This example focuses on single-record control flow. Transient retries belong in the retry layer before the terminal failure sink. Production systems also need deadlines, per-dependency timeouts, retry budgets, executor lifecycle management, and sequence/key ordering policies.

### Cancellation Limitations

Cancellation tokens only work if operators and clients check or subscribe to them. If an I/O request does not support cancellation, the operation may continue running until timeout. If a sink committed before cancellation was observed, redelivery remains safe thanks to idempotency.

## 13. Java 17: Drain and Completion Barriers

When a bounded source or partition stops accepting input, the graph must wait for in-flight tasks to finish, then flush sinks and commit checkpoints. Conceptual example:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

interface FlushableSink {
    CompletionStage<Void> flush();
}

interface CheckpointCommitter {
    CompletionStage<Void> commitFinalCheckpoint();
}

public class GraphCompletion {
    static CompletionStage<Void> completeAfterDrain(
            List<CompletableFuture<Void>> settledRecords,
            FlushableSink sink,
            CheckpointCommitter checkpoint) {

        CompletableFuture<Void> allSettled = CompletableFuture.allOf(
            settledRecords.toArray(CompletableFuture[]::new)
        );

        return allSettled
            .thenCompose(ignored -> sink.flush())
            .thenCompose(ignored -> checkpoint.commitFinalCheckpoint());
    }
}
~~~

Each future in `settledRecords` must represent a record that reached a terminal durable outcome per policy: output commit or DLQ handoff. If a record was cancelled without settling, the barrier must fail or leave the partition marked incomplete.

`allOf` waits for all futures to finish; if any future fails, the subsequent flush/checkpoint chain does not run. The orchestrator must collect failures, apply fail/retry/recovery policies, and invoke the completion barrier only once the record set is settled per contract.

In graphs with multiple required sinks, flush/commit must cover all sinks or a shared transactional outbox. Checkpoints must not advance past records whose outputs are not yet durable.

## 14. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Swallowing all exceptions | Failed records disappear from observability | Error classification and error channels |
| Failing the whole graph for one invalid record | Lost throughput and poor isolation | Record-level rejection/DLQ when safe |
| Infinite retries | Queues and workers remain blocked forever | Max attempts, deadlines, and retry budgets |
| Retrying non-idempotent side effects | Duplicate writes or calculations | Idempotency keys, transactions, or outboxes |
| Not defining ordering | Output order changes under higher concurrency | Choose global/per-key/unordered contracts |
| Unbounded reorder buffers | Memory grows when sequences go missing | Bounded buffers and gap policies |
| Treating event time as arrival order | Windows/joins have wrong semantics | Timestamp contracts and watermarks |
| Cancelling futures without stopping I/O | Requests keep running and may commit | Cooperative tokens and client cancellation |
| Treating cancellation as rollback | Committed side effects still exist | Idempotency or compensating actions |
| ACKing on in-memory completion | Crash loses outputs | ACK after durable commit/handoff |
| Ignoring sink flush on `onComplete` | Graph reports done while data remains buffered | Completion barriers |
| Shutting down without a deadline | Process hangs while draining | Graceful timeouts and forced shutdown policies |
| Cancelling all siblings on a secondary failure | Independent branch outputs are lost | Choose branch policies per contract |
| Checkpoints out of sync with sinks | Replay causes duplicates or data loss | Transactional commits or outbox/recovery logs |

## 15. Practice Exercises

### Exercise 1 — Choosing Error Policies

A graph processes telemetry from 10,000 devices. Some records have invalid schemas, while the database occasionally times out. Choose separate policies for the two errors and specify when the entire partition must stop.

### Exercise 2 — Ordering by Key

Balance-update events for multiple accounts arrive in order E1, E2, E3, E4. E1 and E3 belong to account A; E2 and E4 belong to account B. Design partitioning/concurrency to preserve ordering within each account while processing A and B concurrently.

### Exercise 3 — Reorder Buffer

Tasks receive sequences 1..5 and complete in order 2, 4, 1, 5, 3. Describe the buffer state after each completion. If sequence 1 never completes, what bounds and gap policies should the system apply?

### Exercise 4 — Fan-Out Failure

An order is written to a database and sent to analytics. The database commits successfully, but analytics times out. Choose between all-required, independent branches, or durable handoff. Explain how to avoid duplicating the order or double-counting revenue on retry.

### Exercise 5 — Cancellation Race

A user cancels right while the sink is writing. The response times out, so it is unknown whether the commit happened. Describe how to use event IDs, idempotent upserts, and source ACKs to recover safely.

### Exercise 6 — Completion Barrier

The source emits completion while 500 records are still in-flight, a window has not flushed, and the sink has buffered batches. Describe the order of drain, flush, commit, and checkpoint before reporting the graph completed.

### Exercise 7 — Graceful Shutdown

A worker has a 30-second shutdown deadline, while a dependency has a 60-second timeout. Determine when to stop accepting inputs, signal cancellation, handle un-ACKed records, and report shutdown status.

### Exercise 8 — Policy Testing

Design tests for fail-fast, isolate-and-continue, retry exhausted, per-key ordering, branch cancellation, cancellation after sink commit, and DLQ write failure. State the invariants to verify.

### Pre-Implementation Control Policy Checklist

- Are errors classified at record, key, partition, operator, or graph scope?
- Do permanent failures, transient failures, and invariant violations have distinct policies?
- Do retries have max attempts, deadlines, budgets, backoff, and idempotency?
- Is ordering global, per-partition, per-key, event-time, or unordered?
- Does parallel completion need sequence numbers/reorder buffers?
- Do reorder buffers have count/byte limits and gap policies?
- Does cancellation have clear scopes, tokens, deadlines, and cleanup?
- Do I/O clients support real cancellation rather than only future timeouts?
- Does fan-out specify cancel siblings, wait all, or independent branches?
- Does completion wait for in-flight tasks, state flushes, and sink commits?
- Do source ACKs occur only after durable output or DLQ handoff?
- Are checkpoints and source positions consistent with sink commits?
- Does graceful shutdown have a drain deadline and forced shutdown policy?
- Do metrics track error classes, retries, reorder gaps, cancellations, and completion latency?

Error, ordering, cancellation, and completion policies define how a dataflow graph behaves across its entire execution lifecycle. Error policies decide which records or scopes are retried, isolated, or allowed to halt the graph; ordering policies specify which order is preserved under concurrent execution; cancellation governs how work is halted and resources freed; completion is recognized only once outputs and state reach durable boundaries. When these four policies are designed together, pipelines handle failures and shutdowns safely while preserving data, ordering, and downstream commitments.
