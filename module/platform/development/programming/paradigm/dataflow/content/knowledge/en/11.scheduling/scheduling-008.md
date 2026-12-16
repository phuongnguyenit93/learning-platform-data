# Preserving Output Order When Tasks Complete Out of Order

In a dataflow pipeline, multiple independent tasks can run concurrently to boost throughput. However, an earlier submitted task does not necessarily finish first: a record requiring a network call may take seconds, while the next record needs only an in-memory calculation. Emitting results immediately as each task completes can make output order differ from input order.

This lesson belongs to the **Scheduling** chapter of the **DATAFLOW_PROGRAMMING** module. It covers decoupling **execution order**, **completion order**, and **emission order**; assigning sequence numbers; using a *resequencing buffer*; handling head-of-line blocking; bounding in-flight tasks; and preserving order across errors, timeouts, and retries. Examples use Java 17, `CompletableFuture`, `ExecutorCompletionService`, and Reactive Streams.

## 1. Why Can Results Arrive Out of Order?

Suppose a source emits four records in order 0, 1, 2, 3, each processed independently:

~~~mermaid
flowchart LR
    I["Input: 0, 1, 2, 3"] --> D{"Dispatch"}
    D --> A["Task 0: 600 ms"]
    D --> B["Task 1: 100 ms"]
    D --> C["Task 2: 200 ms"]
    D --> E["Task 3: 50 ms"]
    A --> O["Output"]
    B --> O
    C --> O
    E --> O
~~~

If the scheduler emits immediately on completion, the order may be 3, 1, 2, 0. Durations here are illustrative; in practice, latency depends on CPU, I/O, queues, retries, and system load.

| Input Sequence | Example Processing Time | Completion Rank |
| ---: | ---: | ---: |
| 0 | 600 ms | 4 |
| 1 | 100 ms | 2 |
| 2 | 200 ms | 3 |
| 3 | 50 ms | 1 |

**Parallelization changes completion order**, even without changing data relations or individual task results. This is normal behavior in concurrent systems.

### 1.1. Three Distinct Orders

- **Input order:** the order records are accepted by the source or assigned sequences.
- **Completion order:** the order tasks terminate successfully or with errors.
- **Emission/commit order:** the order results are emitted downstream or written to a sink.

A pipeline can execute in completion order while emitting in input order by buffering completed results until their turn arrives.

### 1.2. Is Preserving Order Always Necessary?

No. Apply ordered output only when required by the contract, for example:
- Generating files or reports whose lines must match source order.
- Updating state of the same entity in ascending version order.
- Replaying logs or events requiring deterministic ordering.
- Running a chain of transformations where a later step depends on an earlier result.
- Writing sequentially to a protocol or sink that forbids reordering.

When records are independent and downstream does not depend on order, emitting in completion order typically lowers latency and avoids unnecessary buffering.

## 2. Define Exactly Which Order Must Be Preserved

Before choosing an algorithm, answer: "Which order must the output follow?"

### 2.1. Ingestion Order

Sequences are assigned when events cross the input boundary. For instance, if the source receives A, B, C, it assigns 0, 1, 2. Even if task B finishes before A, the sink must still receive A then B.

### 2.2. Business or Event-Time Order

Some systems require ordering by when an event occurred rather than when it arrived. That requires timestamps, watermarks, or late-event policies. An ingress sequence alone does not guarantee event-time order.

Example:
- Event X occurred at 10:00:05 but arrived at 10:00:20.
- Event Y occurred at 10:00:10 but arrived at 10:00:12.

Ingestion order is Y then X; event-time order is X then Y. A clear contract must be chosen.

### 2.3. Global, Per-Partition, or Per-Key Order?

| Scope | Guarantee | Cost and Limitations |
| --- | --- | --- |
| Global | All results follow one single order | Can create bottlenecks and system-wide head-of-line blocking |
| Per-partition | Order preserved within each partition | Different partitions complete/emit independently |
| Per-entity key | Order preserved for the same `customerId` or `orderId` | Requires stable partitioning by key |
| Per-workflow | Order preserved within one request or DAG | Distinct workflows still run in parallel |

Many systems only need ordering **within a partition or key**. For example, transactions on account A must stay ordered, without forcing account B to wait for A.

Preserving global order is costlier and should be explicitly justified.

## 3. Assigning Sequence Numbers at the Input Boundary

The most common technique is assigning an ascending sequence number to each record before dispatch:

~~~text
source:
    seq = 0
    for each input:
        emit(Envelope(seq, input))
        seq = seq + 1
~~~

Each task carries its original record's sequence:

~~~mermaid
flowchart LR
    S["Source"] --> E["Envelope(seq, payload)"]
    E --> D["Scheduler"]
    D --> A["Task(seq=0)"]
    D --> B["Task(seq=1)"]
    D --> C["Task(seq=2)"]
    A --> R["Result(seq, value)"]
    B --> R
    C --> R
~~~

When a task completes, it returns both sequence and result. The resequencer uses the sequence to determine which result can be emitted next.

### 3.1. Where Should Sequences Be Assigned?

Assign sequences at the point where the system defines the order to preserve:
- Before distributing tasks to workers.
- After determining batch or partition ordering.
- Before asynchronous steps that can complete at different times.

Do not assign sequences when tasks complete, as order is already scrambled by then. Also avoid low-resolution timestamps as sequences where collisions or clock skew can occur.

### 3.2. Sequences in Distributed Systems

An in-RAM counter suffices only for a single producer within one lifetime. With multiple producers or restarts:
- Use broker-assigned offsets/positions.
- Use a `(partitionId, offset)` pair.
- Assign per-key sequences inside an atomic store.
- Persist the sequence alongside the event for retries/replays.

Do not create a global counter across workers without defining synchronization, uniqueness, and contention cost.

## 4. Resequencing Buffer: Holding Results Until Their Turn

A resequencer stores completed results that are not yet ready to emit. It maintains `nextExpected`, the smallest sequence not yet emitted.

Example:
- `nextExpected = 0`.
- Task 2 finishes first: store result 2, do not emit.
- Task 1 finishes: store result 1, do not emit.
- Task 0 finishes: emit 0, then 1 and 2 since they are ready.
- Task 3 finishes: emit 3.

~~~mermaid
flowchart TD
    A["Completion(seq=2)"] --> B["Pending map: {2}"]
    C["Completion(seq=1)"] --> D["Pending map: {1,2}"]
    E["Completion(seq=0)"] --> F["Emit 0"]
    F --> G["Emit 1"]
    G --> H["Emit 2"]
    H --> I["nextExpected = 3"]
~~~

### 4.1. Basic Algorithm

~~~text
nextExpected = 0
pending = map<sequence, result>

onComplete(sequence, result):
    if sequence < nextExpected:
        handle duplicate or late result per policy
        return

    if pending already contains sequence:
        handle duplicate per policy
        return

    pending[sequence] = result

    while pending contains nextExpected:
        emit(pending.remove(nextExpected))
        nextExpected = nextExpected + 1
~~~

The algorithm emits only a contiguous run starting from `nextExpected`. Results arriving early with larger sequences are held back.

### 4.2. Why Check for Duplicates and Stale Results?

In retrying or distributed systems, the same task may complete multiple times:
- An old worker sends a result after the task was retried.
- A broker redelivers an event.
- A callback is re-invoked due to an error at the ack boundary.
- An older attempt finishes after a newer attempt.

Without checking identity/attempt, the buffer could overwrite a valid result with a stale one. Attach `taskId`, `attemptId`, or `version`, and accept results only from the authorized attempt.

### 4.3. Complexity

Using a hash map:
- Lookups and insertions are O(1) on average.
- Each result is emitted once, so total emission traversal is O(N).
- Memory depends on how many finished results are waiting behind an earlier sequence.

With an ordered tree (`TreeMap`), accessing the smallest key is convenient, yet you must still check `nextExpected`; do not emit the smallest key currently present if it is still greater than the expected sequence.

## 5. Head-of-Line Blocking: The Cost of Preserving Order

Suppose task 0 is delayed by 5 seconds while tasks 1 through 100 finish in a few hundred milliseconds. The resequencer cannot emit 1..100 before 0 if the contract demands global order.

~~~mermaid
flowchart LR
    A["Task 0: slow"] --> P["Pending buffer: 1..100"]
    B["Task 1..100: done"] --> P
    P -->|"waiting for sequence 0"| O["Ordered output"]
~~~

This is **head-of-line blocking (HOL)**: a slow head item forces subsequent items to wait even though they are ready.

Consequences:
- Higher output latency.
- Larger buffer occupancy.
- Lower effective throughput when buffers or in-flight windows fill up.
- One failed or lost task can stall the entire tail behind it.
- One slow partition can affect all events under global ordering.

Preserving order is a semantic guarantee; no resequencing algorithm can simultaneously guarantee strict ordering and skip waiting indefinitely for a missing sequence.

## 6. Bounding Buffers with a Sliding Window

If one million tasks are dispatched at once, task 0 may lag while hundreds of thousands of subsequent results sit in memory. Limit the gap between submitted sequences and the next sequence to emit.

Let:
- `nextToEmit`: smallest unemitted sequence.
- `nextToSubmit`: next undispatched sequence.
- `W`: maximum window size.

Dispatch only when:

\[
nextToSubmit < nextToEmit + W
\]

As `nextToEmit` advances, the scheduler opens new slots for later tasks.

~~~mermaid
flowchart TD
    A["Window W = 4"] --> B["Dispatch 0,1,2,3"]
    B --> C{"Which results completed?"}
    C -->|"1,2,3 done; 0 still slow"| D["Hold 1,2,3 in buffer"]
    D --> E["Do not dispatch 4 because window has not slid"]
    C -->|"0 done"| F["Emit 0,1,2,3"]
    F --> G["Window slides: dispatch 4,5,6,7"]
~~~

This bounds total running tasks and pending results by the window. With window W, dispatched-but-unemitted sequences will not exceed W if each sequence represents one task without uncontracted fan-out producing extra results.

### 6.1. How Large Should the Window Be?

A large window:
- Improves odds of keeping workers busy when task latencies vary.
- Can increase throughput.
- Uses more memory and lets more results queue behind a slow task.

A small window:
- Bounds memory and pending work.
- Simplifies backpressure control.
- Can reduce throughput when the head task slows down and idle workers cannot receive tasks beyond the window.

Base the choice on payload size, p95/p99 latency, worker count, source rate, and memory budget. There is no single window size for every pipeline.

### 6.2. Per-Partition Windows

With P independent partitions, each partition gets its own `nextExpected` and window. This prevents a slow sequence in partition A from blocking partition B's results. In trade, the sink receives per-partition order rather than a single global order.

## 7. Java 17 Example: Preserving Order with CompletableFuture in a Batch

When the full input list is already available, a simple pattern keeps futures in input order, waits for all to finish, and reads results in list order.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class OrderedFutureBatch {
    static String transform(String value) {
        try {
            long delay = switch (value) {
                case "A" -> 600;
                case "B" -> 100;
                case "C" -> 200;
                default -> 50;
            };
            Thread.sleep(delay);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", e);
        }
        return value.toLowerCase();
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<String> input = List.of("A", "B", "C", "D");

            List<CompletableFuture<String>> futures = input.stream()
                .map(value -> CompletableFuture.supplyAsync(
                    () -> transform(value), pool
                ))
                .toList();

            CompletableFuture<Void> all = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture<?>[0])
            );

            List<String> orderedOutput = all
                .orTimeout(5, TimeUnit.SECONDS)
                .thenApply(ignored -> futures.stream()
                    .map(CompletableFuture::join)
                    .toList())
                .join();

            System.out.println(orderedOutput);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Output:

~~~text
[a, b, c, d]
~~~

The tasks may complete in order D, B, C, A, yet the `futures` list preserves original positions. `allOf` waits for all futures to finish; then calling `join` along the list produces A, B, C, D.

**Advantages:** concise, easy to understand, and suitable for finite batches.

**Limitations:** all futures are created upfront, results emit only after every task completes, and a single future error fails the aggregate. For large or unbounded streams, avoid holding all futures/results in memory; use a sliding window and resequencer.

## 8. Java 17 Example: CompletionService and Resequencing Window

`ExecutorCompletionService` returns results in completion order. We can exploit that to collect fast tasks into a `TreeMap`, while emitting only when the next expected sequence is ready.

The following example retains at most `WINDOW` dispatched-but-unemitted sequences. When an early sequence is slow, later results remain buffered and the scheduler does not expand the window unboundedly.

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class OrderedCompletionWindow {
    record Outcome(long sequence, String value, String error) {}

    static Outcome process(long sequence, String input) {
        try {
            long delay = switch ((int) (sequence % 4)) {
                case 0 -> 600;
                case 1 -> 100;
                case 2 -> 200;
                default -> 50;
            };
            Thread.sleep(delay);
            return new Outcome(sequence, input.toLowerCase(), null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Outcome(sequence, null, "interrupted");
        } catch (RuntimeException e) {
            return new Outcome(sequence, null, e.getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> input = List.of("A", "B", "C", "D", "E", "F", "G");
        final int WINDOW = 4;

        ExecutorService pool = Executors.newFixedThreadPool(WINDOW);
        ExecutorCompletionService<Outcome> completed =
            new ExecutorCompletionService<>(pool);

        Map<Long, Outcome> pending = new TreeMap<>();
        long nextToSubmit = 0;
        long nextToEmit = 0;

        try {
            while (nextToEmit < input.size()) {
                // Only dispatch within the window starting at nextToEmit.
                while (nextToSubmit < input.size()
                        && nextToSubmit < nextToEmit + WINDOW) {
                    final long sequence = nextToSubmit;
                    final String value = input.get((int) sequence);

                    Callable<Outcome> task =
                        () -> process(sequence, value);

                    completed.submit(task);
                    nextToSubmit++;
                }

                // Take the next completed task without assuming order.
                Future<Outcome> future = completed.take();
                Outcome outcome = future.get();
                pending.put(outcome.sequence(), outcome);

                // Emit only a contiguous run starting from nextToEmit.
                while (pending.containsKey(nextToEmit)) {
                    Outcome ready = pending.remove(nextToEmit);

                    if (ready.error() != null) {
                        // Failure marker occupies this sequence slot.
                        System.out.println(
                            "FAILED seq=" + ready.sequence()
                                + " reason=" + ready.error()
                        );
                    } else {
                        System.out.println(
                            "OUTPUT seq=" + ready.sequence()
                                + " value=" + ready.value()
                        );
                    }
                    nextToEmit++;
                }
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Output in sequence order:

~~~text
OUTPUT seq=0 value=a
OUTPUT seq=1 value=b
OUTPUT seq=2 value=c
OUTPUT seq=3 value=d
OUTPUT seq=4 value=e
OUTPUT seq=5 value=f
OUTPUT seq=6 value=g
~~~

Tasks are retrieved from `CompletionService` in completion order, but the resequencer emits results strictly contiguously from `nextToEmit`. When sequence 0 is slow, results 1, 2, 3 may already be done and sit in `pending`; the window does not slide until 0 is emitted.

### 8.1. Why Does the Code Use a Failure Marker?

If task sequence 2 fails without producing an outcome, `nextToEmit` would stall at 2; all later results 3, 4, 5 would wait forever. The example turns an error into an `Outcome` carrying that sequence to signify **that position has been resolved**.

This is only one policy. Real systems may:
- Retry sequence 2 until it succeeds or exhausts attempts.
- Emit a structured error/tombstone record with a clear schema.
- Cancel the workflow and omit later results.
- Skip sequence 2 per business policy while recording the sequence gap.

Never silently skip a failed sequence and increment `nextToEmit` if downstream requires complete data.

### 8.2. Limitations of the Example

- This is a finite batch running inside a single JVM.
- `WINDOW` bounds submitted-but-unemitted sequences; the `pending` buffer is thereby bounded by the window.
- The code calls `shutdownNow()` in `finally`; real applications should define graceful shutdown, timeouts, and cancellation appropriately.
- If a task throws outside `process` causing `Future.get()` to throw `ExecutionException`, the error must be converted into a failure marker or fail the workflow. In production, wrap every task in an `Outcome` barrier so exceptions do not escape raw.
- The sink is invoked sequentially inside the emit loop; if the sink is slow, the resequencer itself slows down. A separate sink writer stage can be split out while preserving ordering rules at the commit boundary.
- If one task produces multiple outputs, use a composite sequence like `(inputSequence, outputIndex)` or another contract to order sub-elements properly.

## 9. Preserving Order in Streams with Reactive Streams

Reactive Streams guarantee that signals on a single subscription are serialized per protocol rules. However, that **does not automatically preserve result order** when each `onNext` spawns an independent asynchronous task.

Example:
1. Subscriber receives A and spawns future A.
2. Subscriber receives B and spawns future B.
3. Future B finishes before A.
4. If B's callback emits directly to the sink, output becomes B then A.

A resequencing operator is needed after the async step:

~~~mermaid
flowchart LR
    P["Publisher: A, B, C"] --> S["Assign sequence"]
    S --> M["Async map / task pool"]
    M --> R["Resequencer"]
    R --> O["Ordered downstream"]
~~~

### 9.1. Pseudocode for a Stream Resequencer

~~~text
onNext(input):
    seq = assignSequence(input)
    submit async task(seq, input)

onTaskComplete(seq, result):
    enqueue Completion(seq, result) to serialized coordinator

coordinator:
    pending[seq] = result

    while pending contains nextExpected:
        if downstreamDemand > 0:
            emit pending.remove(nextExpected)
            nextExpected += 1
        else:
            wait for downstream demand

    request more upstream only when:
        inFlight + pending < configuredWindow
~~~

The coordinator must serialize updates to `pending` and `nextExpected`; if multiple callbacks mutate the map and emit output concurrently, the resequencer itself introduces race conditions.

### 9.2. Demand Must Be Combined with Ordering

If downstream has zero demand, the resequencer cannot emit even when tasks are done. When buffers fill up, upstream must pause or the system must spill results to durable storage.

A simple bound:

\[
inFlight + buffered \leq W
\]

Where W is the budget of unemitted sequences. As `nextExpected` advances, new slots open for upstream.

Java `Flow` provides `request(n)` for downstream to signal item demand; however, the application must wire demand to active async tasks and buffered results itself. `Flow` does not supply an ordered async map or resequencer out of the box.

### 9.3. Stream Cancellation and Errors

If downstream calls `cancel()`:
- Stop accepting new inputs.
- Do not dispatch additional tasks.
- Cancel running tasks where possible.
- Clear buffers and release slots.
- Do not emit late callbacks after subscription cancellation.

When a task fails, distinguish a single-record error from a terminal stream error. A `Result<T>` carrying success/failure per sequence can be emitted to keep the stream alive; `onError` normally terminates the subscription and should not be used for individual business errors if the contract requires continuation.

## 10. Retries and Timeouts: What If a Sequence Is Missing?

A resequencer can be blocked by a sequence that never finishes. This must be explicitly defined in the contract.

Suppose:
- Sequence 10 is calling an external API and times out.
- Sequences 11, 12, 13 have already completed.
- `nextExpected = 10`.

Even though 11–13 are ready, they must still wait for 10 if strict ordering is required.

Common policies:

| Policy | How the Failed Sequence Is Handled | Impact |
| --- | --- | --- |
| Retry | Hold slot and retry | Can prolong HOL, without creating gaps |
| Failure marker | Emit error outcome in exact position | Preserves order and makes error explicit |
| Recorded skip | Mark sequence as skipped | Lets pipeline advance, though output has a gap |
| Fail-fast | Halt workflow/partition | Ensures no results emit after an incomplete prefix |
| Timeout + dead-letter | Quarantine record and emit status per contract | Requires reconciliation or replay mechanism |

**A timeout alone does not resolve ordering.** It merely signals that the wait deadline elapsed; the system still has to choose retry, marker, skip, or fail.

### 10.1. Retries Must Not Change Sequence Numbers

If sequence 10 retries three times, all three attempts belong to the same logical position 10. Do not issue a new sequence per attempt if the goal is reconstructing input order. Use:
- `sequence = 10`
- `taskId = input-10`
- `attemptId = input-10/attempt-3`

Only one attempt is accepted to complete position 10. Late results from an older attempt must be discarded or gated by version/lease.

### 10.2. Arriving Late After Emission Moved Past

If sequence 10 was skipped and `nextExpected` reached 14, an old retry result for 10 may arrive afterward. It cannot be inserted into already-emitted output without a correction mechanism.

Options:
- Discard the stale result and log the stale attempt.
- Emit a separate correction event referencing sequence 10.
- Use a sink supporting upserts/retractions rather than append-only writes.
- Do not skip if output completeness is strictly required.

## 11. Ordering with Fan-Out and Fan-In

One input can spawn multiple child tasks. Determine at which level ordering is required:

- Preserve order across **parent inputs**.
- Preserve order of **child outputs within the same parent**.
- Preserve order across all outputs after flattening children.
- Only group children by key, with no ordering needed.

For example, input 0 produces children 0a, 0b; input 1 produces children 1a, 1b. If output order is parent order followed by child order:

\[
0a,\;0b,\;1a,\;1b
\]

A composite sequence like `(parentSequence, childIndex)` is needed. Sorting only by `parentSequence` is insufficient if two children of the same parent finish out of order.

If children are discovered dynamically over time, the resequencer must know **whether parent expansion is closed**. It cannot conclude parent 0 is done while child 0c might still be created.

### 11.1. Common Strategies

| Strategy | When Appropriate |
| --- | --- |
| Flat ascending sequence | Each input yields exactly one output |
| `(parentSeq, childSeq)` | One input yields multiple outputs needing internal order |
| Buffer per parent then emit group | Downstream requires a parent's outputs contiguously |
| Per-key order only | Independent entities can proceed in parallel |
| Merge by event time + watermark | Order is based on event occurrence time |

Do not apply a single global counter when only per-key ordering is needed; that introduces unnecessary contention and HOL blocking.

## 12. Output Ordering in Distributed Environments

When tasks run across multiple workers, completion times fluctuate with network, load, retries, and data placement. The resequencer may reside at:
- A central coordinator.
- A partition owner.
- A sink capable of storing pending items by sequence.
- A stream processor maintaining keyed state.

### 12.1. Partitions and Offsets

With a partitioned broker, each partition typically maintains its own order. A record can be identified by:

~~~text
(topic, partition, offset)
~~~

Output preserves per-partition order by committing offsets only in proper sequence. Two partitions can process in parallel without needing a global order between them.

### 12.2. Commit Order Differs from Completion Order

A worker finishing a task does not mean the result is committed to the sink. A system can:
1. Receive tasks by sequence.
2. Process in parallel.
3. Feed results into a resequencer.
4. Commit results in order.
5. Acknowledge input offsets/acks only at guaranteed commit boundaries.

Acking input as soon as a task finishes—before results are durably committed in order—risks losing or duplicating results on crash.

### 12.3. Crash Recovery

To recover a resequencer:
- Persist `nextExpected`.
- Persist pending results or ensure they can be reconstructed from a log.
- Track dispatched and committed sequences/offsets.
- Attach attempt/version IDs to reject stale results.
- Align state updates and sink commits on consistent boundaries.

If only `nextExpected` is saved without pending results, completed-but-unemitted results are lost upon worker crash. That is acceptable only if tasks can be safely replayed; otherwise, pending state must be persisted.

## 13. Measuring and Testing Ordering

### 13.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| `tasks_in_flight` | Tasks dispatched but not yet completed |
| `resequencer_buffer_size` | Completed results waiting for earlier sequences |
| `next_expected_lag` | Gap between dispatched sequence and next sequence to emit |
| `oldest_gap_age` | Age of the missing next expected sequence |
| `completion_to_emission_latency` | Time from task completion to emission |
| `head_of_line_wait_seconds` | Time results wait due to an earlier sequence |
| `ordered_output_rate` | Rate of ordered result emission |
| `retry_total` | Number of retry attempts |
| `stale_completion_total` | Discarded results from old/late attempts |

Avoid using sequence numbers or task IDs as high-cardinality metric labels; put those in logs or traces.

### 13.2. Required Test Cases

- Tasks completing strictly in order.
- Tasks completing in completely reversed order.
- Head task much slower than many subsequent tasks.
- Two tasks finishing at the same time.
- Task failing then succeeding on retry.
- Task timing out and replaced by a failure marker.
- Duplicate result from the same attempt.
- Stale result arriving late from an older attempt.
- Downstream demand dropping to 0 while buffer is full.
- Workflow cancelled while tasks are still running.
- Worker crashing while pending buffer holds data.
- Two partitions with separate orders completing interleaved.

Fundamental invariant:

\[
seq(output_i) < seq(output_{i+1})
\]

For each partition or key, validate separately within the promised ordering scope. If skipping is enabled, verify the sequence may have gaps without ever reversing order.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Emitting inside completion callback | Output order scrambles | Use a sequence-based resequencer |
| Assigning sequence at task finish | Sequence reflects completion order | Assign at ingress before dispatch |
| Emitting smallest key currently in map | Skips missing sequences | Emit strictly at `nextExpected` |
| Dispatching all tasks at once | Buffers and queues can bloat | Sliding window and bounded queues |
| Waiting for all batch tasks before emitting | Raises latency and memory for large streams | Windowed resequencing |
| Leaving task failure undefined | One missing sequence stalls all later results | Retry, failure marker, skip, or fail-fast |
| Unchecked timestamps as sequences | Duplicate timestamps or clock skew | Stable sequences/offsets |
| Enforcing global order when per-key suffices | Unnecessary HOL and contention | Partitioned/keyed ordering |
| Acking before ordered commit | Data loss or duplication after crash | Ack at commit boundaries |
| Not rejecting stale attempts | Old results overwrite newer retries | Task/attempt IDs and versions |
| Forgetting child order in fan-out | Results within one parent scramble | Child indices or parent buffers |
| Assuming Flow guarantees async ordering | Task callbacks still finish out of order | Add coordinator/resequencer |

## 15. Self-Practice Exercises

**Exercise 1 — Completion vs. Output Order.**

Four tasks have durations 500 ms, 100 ms, 300 ms, and 50 ms, dispatched simultaneously with sequences 0–3. If emitted in completion order, what can the order be? With a resequencer, what is the output?

*Hint:* Completion order: 3, 1, 2, 0. Ordered output: 0, 1, 2, 3.

**Exercise 2 — Buffered Count.**

Sequence 0 is unfinished; sequences 1 through 5 have completed. How many results must the resequencer hold before emitting?

*Hint:* Hold 5 results (1–5); emit none if strict order is required and 0 has no outcome yet.

**Exercise 3 — Sliding Window.**

`nextToEmit=10`, `WINDOW=4`. Which sequences may be dispatched if not yet sent?

*Hint:* 10, 11, 12, 13. Sequence 14 can be dispatched only after the window slides, i.e., `nextToEmit` rises to at least 11.

**Exercise 4 — Error Handling.**

Sequence 20 fails permanently; 21 and 22 have finished. Name three ways the system can make progress without silently violating the contract.

*Hint:* Bounded retry followed by a failure marker; fail-fast workflow termination; or recorded skip emitting a gap indicator per policy.

**Exercise 5 — Per-Key Order.**

Two accounts A and B have events A1, B1, A2, B2. Business rules only require events of the same account to stay ordered. Is a global resequencer needed?

*Hint:* No. Use separate sequences per key/partition so A and B progress independently.

**Exercise 6 — CompletableFuture.**

A list of futures is created in input order. After `CompletableFuture.allOf(...)`, why does calling `join()` along the list preserve input order?

*Hint:* The list retains creation positions; `allOf` merely waits for completion without reordering the list by completion order.

**Exercise 7 — Flow and Demand.**

Downstream has not requested more elements, yet async tasks have completed. What should the resequencer do?

*Hint:* Hold results in a bounded buffer, do not emit past demand, pause upstream when limits are reached, and resume when downstream requests more.

## Conclusion

To **preserve output order when tasks complete out of order**, assign sequences at the input boundary, allow tasks to run concurrently, and use a resequencer that emits only when the next expected sequence is ready. Define the ordering scope upfront: global, per-partition, per-key, or per-workflow.

Resequencing introduces head-of-line blocking and buffering needs. Therefore, pair it with sliding windows, bounded buffers, backpressure, and explicit policies for retries, timeouts, errors, duplicates, and cancellation. `CompletableFuture` can hold future positions to combine batches in input order; `ExecutorCompletionService` or Reactive Streams can process async completions and feed them through a resequencer. In distributed environments, persist sequences, attempts, and commit states consistently to recover without reordering, losing, or duplicating data.
