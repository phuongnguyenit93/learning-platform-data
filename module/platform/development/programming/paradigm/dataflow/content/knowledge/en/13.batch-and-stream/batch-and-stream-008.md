# End-of-Input, Idle Data, and Completion Signals

## 1. Why Distinguish Termination from Idle Data?

In **DATAFLOW_PROGRAMMING**, data can be processed in batches (*batch*) or arrive continuously (*stream*). A downstream node needs to know when more data may still arrive, when a source has truly ended, and when it simply has no new records temporarily. Confusing these states causes pipelines to emit results prematurely, hold resources forever, or drop late-arriving data.

For example, a job reading a CSV file determines completion upon reaching end-of-file. Conversely, a consumer receiving IoT device events might see no data for 30 seconds because the device is quiet, disconnected, or reports only on change. A period without records is not enough to conclude the stream has ended.

Three concepts must be kept distinct:

- **End-of-input / end-of-stream:** The source has declared that no more data belonging to this stream scope will be emitted.
- **Idle:** The source still exists but has emitted no data for a period of time.
- **Completion:** A task or pipeline has finished according to its contract, including data processing, error handling, commits, and required teardown steps.

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Idle: No data for a period of time
    Idle --> Active: New data arrives
    Active --> Completed: Valid end-of-input
    Idle --> Completed: Source emits end signal
    Active --> Failed: Unrecoverable error
    Idle --> Failed: Source error / policy timeout
    Active --> Cancelled: Cancel request
    Idle --> Cancelled: Cancel request
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

This lesson belongs to the **Batch and Stream** chapter in the **DATAFLOW_PROGRAMMING** module. It focuses on EOF, completion signals, idle intervals, timeouts, watermarks, and determining completion when a graph has multiple input sources.

After this lesson, you will be able to:

- Distinguish a batch source that has exhausted its data from a stream temporarily emitting no records.
- Select appropriate termination signals for files, queues, publishers, and asynchronous tasks.
- Distinguish completion, error, and cancellation.
- Determine completion criteria for pipelines with multiple inputs, joins, or time windows.
- Design handling for idle periods, heartbeats, timeouts, watermarks, and late events.
- Confirm job completion only after data and outputs have been processed per contract.

## 2. End-of-Input in Batch Processing

In bounded batching, the data scope is typically predetermined: a file, a set of partitions, a snapshot query, or a list of objects. Once the source finishes reading that scope, it emits an end-of-input signal.

Example with Java `InputStream`:

```java
int value;
while ((value = input.read()) != -1) {
    process(value);
}
// read() returned -1: reached EOF of this stream.
```

Here `-1` is the EOF sentinel of the `InputStream` API, not a data byte. With `Reader`, `read()` likewise uses `-1` to signal end-of-characters. An empty batch still completes normally: the first read returns EOF, and the job finishes with a record count of 0.

### 2.1. Batch Boundaries Are Not Necessarily File Boundaries

A batch may span multiple files or partitions. Reaching EOF on one file means only that individual file source ended; the overall job finishes only once all batch sources end and all downstream steps complete.

| Unit | End Signal | Higher-Level Completion Condition |
|---|---|---|
| Single file | EOF or verified manifest size read | All remaining files have also ended |
| Partition snapshot | Reached finalized offset/record boundary | All partitions in the snapshot completed |
| Bounded API pagination | API reports no next page or cursor ends | All pages processed and results persisted |
| Import batch | Input manifest completely read | Validation, transform, sink writes, and commits all succeeded |

When reading multiple files, do not let EOF of the first file terminate the whole pipeline. If a batch is defined by a manifest, ensure the manifest is complete and immutable before treating its file list as the entire input.

### 2.2. EOF Does Not Mean the Job Is Done

EOF confirms only that **the source has no more input bytes/tokens**. The pipeline may still have:

- records sitting in buffers;
- unfinished asynchronous tasks;
- batches waiting to fill or flush;
- results waiting to be written to databases or object storage;
- uncommitted transactions or checkpoints;
- resource cleanup and final job status updates.

Therefore, distinguish `sourceCompleted` from `pipelineCompleted`. Mark a job successful only after every required stage finishes and outputs are persisted according to the system's guarantees.

## 3. Idle: A Source Temporarily Has No Data

A stream can remain open for long durations without emitting tokens. This state is called **idle**. It commonly occurs in change-driven event sources, sensors, webhooks, message brokers, and network connections.

Example:

```text
10:00:00  Event A arrives
10:00:01  Event B arrives
10:00:02  No events
10:00:30  Still no events
10:00:31  Event C arrives
```

Between `10:00:02` and `10:00:30`, the source may simply be idle. When `Event C` arrives, the stream resumes. If the consumer wrongly concludes the stream ended after 10 seconds of silence, it misses `Event C`.

### 3.1. Idle Differs from EOF

| Observation | What Can Be Concluded? | What Cannot Be Concluded? |
|---|---|---|
| Queue is currently empty | No tokens are waiting right now | Producer has terminated |
| `poll()` returns `null` | No element available at poll instant | Stream has completed |
| Socket received no bytes for 30 seconds | Connection had no traffic during that window | Peer closed the connection |
| Heartbeats still arrive | Heartbeat sender is alive per protocol | Every partition/branch has advancing data |
| API returns EOF or completion per contract | Bounded source has ended | Downstream has committed results |

Some APIs use `null`, `0`, or an `empty` status to indicate no data is currently available. Interpret them strictly by the API contract. Never treat `null` as EOF unless the contract defines it that way.

### 3.2. Idle Can Be a Valid State

A temperature sensor might emit only when temperature changes. If temperature stays constant for 20 minutes, zero events is normal behavior. Another source might be expected to send a heartbeat every 5 seconds; 30 seconds of silence indicates a connection failure. Identical silence means different things depending on the source contract.

Consequently, specify:

- whether the stream may remain idle indefinitely;
- whether heartbeats are required and their expected cadence;
- maximum silence considered normal;
- when to alert, mark unhealthy, or reconnect;
- whether timeouts terminate the pipeline or trigger a recovery action.

## 4. Termination Signals and Terminal States

Pipelines typically use several distinct control signals that are not interchangeable.

| Signal | Meaning | Can Data Still Follow? |
|---|---|---|
| **Data / onNext** | A new token is emitted | Yes |
| **Idle / heartbeat** | Source is alive but temporarily lacks business data | Yes |
| **End-of-input / EOF** | Bounded source has exhausted its data | No new data from that source |
| **Complete / onComplete** | Publisher or task finished normally | No |
| **Error / onError** | Terminated due to error per contract | No on the same subscription |
| **Cancel** | Consumer requested to stop receiving or halt work | Should stop sending to cancelled consumer |
| **Watermark** | Event-time progress reached a threshold | Yes; events with newer timestamps can still follow |

Some systems combine EOF and completion into a single terminal signal at an API boundary. Architecturally, continue distinguishing **source ended** from **pipeline finished processing**, because downstream may still have pending work.

### 4.1. Normal Completion

Normal completion means no more data will be emitted within the subscription/task scope and all mandatory steps finished per contract. In Reactive Streams, a publisher sends `onComplete()` to signal normal completion after prior `onNext` signals.

### 4.2. Error Is a Different Terminal State

`onError(Throwable)` signals termination due to error, not successful completion. Consumers may log the failure, release resources, retry at another layer, or mark the job failed. No further `onNext` calls may follow `onError` on the same subscription.

### 4.3. Consumer-Initiated Cancellation

`Subscription.cancel()` is a subscriber request to stop receiving data. It neither proves the source naturally ran out of data nor means the job completed successfully. The system must release resources and decide whether received-but-unfinished work is cancelled, drained to completion, or saved to resume later.

## 5. Reactive Streams: `onComplete`, `onError`, and `cancel`

In Java `Flow` (since Java 9), a `Flow.Publisher<T>` delivers items to a `Flow.Subscriber<T>`. The protocol defines these callbacks:

- `onSubscribe(subscription)` to establish the subscription;
- `onNext(item)` for each element;
- `onError(throwable)` for error termination;
- `onComplete()` for normal termination.

Example subscriber consuming a bounded stream:

```java
import java.util.concurrent.Flow;

public class CompletionSubscriber implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        System.out.println("Received: " + item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed normally");
    }
}
```

The subscriber requests one item at a time, requesting the next only after processing finishes. Once a bounded publisher emits all elements, it invokes `onComplete()`. If the source emits zero elements and finishes normally, the subscriber still receives `onComplete()` with zero `onNext` calls.

### 5.1. Ordering of Terminal Signals

A terminal signal ends the subscription. Publishers must never emit `onNext` after `onComplete` or `onError`, nor emit both terminal signals on the same subscription. Real implementations must serialize terminal signals with data callbacks without dropping validly emitted preceding items.

### 5.2. Cancel Is Not Completion

Subscribers can invoke `subscription.cancel()` when no longer interested. Publishers should stop cancellable work and release resources. However, cancellation may occur while items remain in flight upstream or in workers; decide whether accepted tasks finish or abort. Never invoke business `onComplete` callbacks to pretend normal completion after a consumer actively cancels, unless a higher-level API explicitly defines that semantics.

## 6. `CompletableFuture`: Completing a Single Asynchronous Result

`CompletableFuture<T>` represents a single future result. It completes in one of these states:

- normally with a value `T`;
- normally with `null` if permitted by API;
- exceptionally with an exception;
- cancelled with cancellation status.

A future completes once, unlike multi-item streams. To represent "no result found" as a valid success, prefer `Optional<T>` or an explicit result type rather than ambiguous `null`.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

public class FutureCompletionDemo {
    static CompletableFuture<Optional<String>> findAsync(String id) {
        return CompletableFuture.supplyAsync(() -> {
            if ("known".equals(id)) {
                return Optional.of("record-1");
            }
            return Optional.empty();
        });
    }

    public static void main(String[] args) {
        findAsync("missing")
                .thenAccept(result -> {
                    if (result.isPresent()) {
                        System.out.println(result.get());
                    } else {
                        System.out.println("No matching record");
                    }
                })
                .join();
    }
}
```

Here, `Optional.empty()` is a valid business outcome; the future still completes normally. If lookup throws an exception, the future completes exceptionally. If the caller cancels the future, that is cancellation rather than "not found."

### 6.1. `allOf` and Multi-Branch Completion

When a request fans out into independent futures, `CompletableFuture.allOf(...)` waits for all to finish. `allOf` completes normally when every input future completes normally; if any future fails, the combined future fails. `allOf` does not collect return values itself; callers read each future after `allOf` finishes.

```java
CompletableFuture<ResultA> a = callA();
CompletableFuture<ResultB> b = callB();

CompletableFuture<Combined> combined = CompletableFuture
        .allOf(a, b)
        .thenApply(ignored -> new Combined(a.join(), b.join()));
```

This snippet assumes `callA()` and `callB()` return already-created futures. If one branch hangs forever, the combined future also waits forever; apply timeouts or cancellation policies at the orchestration layer if required.

## 7. Idle Timeouts and Processing Timeouts

A timeout is a time condition, not automatically an end-of-stream signal. Timeouts come in several forms:

| Timeout Type | Measured From | Meaning |
|---|---|---|
| **Idle timeout** | Last data or heartbeat received | Source silent for too long |
| **Read timeout** | Start of a read operation | Single read made no progress within budget |
| **Operation timeout** | Start of a task | Task did not finish by deadline |
| **Session timeout** | Last activity in a session | Session expired per business rules |
| **Graceful shutdown timeout** | Start of system shutdown | Drain grace period expired |

For example, a stream is expected to emit heartbeats every 5 seconds. Missing heartbeats for 20 seconds lets the consumer mark the source `SUSPECT` and initiate reconnection. It should not assume the batch ended unless the protocol defines 20 seconds of silence as an explicit close signal.

### 7.1. State Machine for Idle Handling

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Idle: Exceeds idle threshold
    Idle --> Active: Data / heartbeat arrives
    Idle --> Suspect: Exceeds warning threshold
    Suspect --> Active: Source recovers
    Suspect --> Reconnecting: Exceeds failure threshold
    Reconnecting --> Active: Reconnected successfully
    Reconnecting --> Failed: Exhausted retries/deadline
    Active --> Completed: Valid end signal
    Idle --> Completed: Valid end signal
```

Thresholds should include hysteresis or multiple tiers to avoid flapping between states when latency fluctuates around a boundary. On reconnect, determine offsets/sequence numbers to avoid dropping or duplicating data.

### 7.2. Choosing Idle Thresholds

Do not pick timeouts arbitrarily for convenience. Base them on:

- heartbeat interval and allowable jitter;
- network latency distribution;
- producer or scheduler pause durations;
- retry and reconnect budgets;
- incident detection SLAs;
- cost of false positives vs. false negatives.

Thresholds that are too short trigger false alerts and needless reconnects. Thresholds that are too long delay dead-source detection. If a source may validly sit idle forever, only heartbeats or control-plane health signals distinguish idle from disconnect.

## 8. Heartbeats, Watermarks, and Progress Signals

Heartbeats and watermarks can both occur without business records, yet they convey different meanings.

| Signal | Question Answered | What It Does Not Mean |
|---|---|---|
| **Heartbeat** | Is the source/connection alive per protocol? | Data is exhausted |
| **Watermark** | How far does the system estimate event time has progressed? | Absolutely no older-timestamp events remain |
| **End-of-input** | Has the bounded source emitted all data? | All downstream results are committed |
| **Checkpoint** | Have state and progress been persisted at a point? | The job has terminated |

### 8.1. Watermarks Are Not EOF

In event-time processing, a watermark `W` typically indicates the system believes events with timestamps at or below a threshold have mostly been observed under assumed lateness bounds. Events arriving after the watermark can still appear and follow late-event policies.

Watermarks enable closing windows and emitting provisional/final results per contract. However, the stream can keep emitting events with future timestamps. Thus, watermarks do not terminate subscriptions.

### 8.2. Idle Partitions and Global Watermarks

In multi-partition sources, an idle partition can stall the combined watermark even while other partitions advance. Engines can mark partitions idle to temporarily exclude them from watermark calculation. When that partition resumes with older events, those events may be treated as late.

Marking a partition idle is an **event-time progress** decision, not partition deletion or completion. Define how watermarks recover once the partition resumes and how late events are handled.

## 9. Completion of Multi-Input Operators

An operator may consume multiple inputs. One input completing does not necessarily complete the operator or pipeline.

| Operator | When One Input Completes | When Can the Operator Complete? |
|---|---|---|
| **Union/merge** | That input emits no more; other inputs continue | When all inputs complete and buffers drain |
| **Zip** | No more items to pair from that side; excess on other side may remain unpaired | When no more pairs can form per zip semantics and remainders are handled per contract |
| **Bounded inner join** | No new pairs can arrive from the ended side | When both sides complete and all possible pairs are emitted |
| **Bounded left outer join** | Pending left records can finalize if right side ended | When both sides finish and unmatched left records are emitted |
| **Windowed stream join** | Specific keys/windows have no remaining partner possibilities from that side | When watermarks/allowed lateness or end signals allow state finalization |
| **All-input barrier** | One input reached the barrier | When all required inputs reach the same barrier/epoch |

For example, `Union(A,B)` must not call `onComplete` downstream when A finishes while B remains active. With `Zip(A,B)`, if A finishes and leaves no A items to pair, zip normally produces no more pairs; it may complete and cancel B depending on implementation semantics. With joins, determine whether buffered data can still match or should emit as unmatched.

### 9.1. Joins Must Not Assume Unmatched Just Because a Partner Hasn't Arrived Yet

With two unbounded streams, an order lacking a payment right now might receive its payment moments later. Only a sufficiently strong signal—end-of-input on the payment side, watermark passing the window, a defined business timeout, or lateness expiration—allows finalizing unmatched records per contract.

If one input terminates, unmatched items on the other side can be emitted as soon as no partner can arrive from the ended input, depending on join type. Waiting for the other input to end is unnecessary if key and semantics allow independent finalization.

## 10. Drain, Flush, and Commit Before Signaling Completion

When a source signals end-of-input, downstream may still hold pending data. A graceful completion sequence typically includes:

1. Stop accepting new data from the finished source.
2. Wait for or drain already-accepted tokens in queues and buffers.
3. Finish the final batch, including partial trailing batches if the contract requires flushing remainders.
4. Wait for in-flight async tasks to finish or cancel per deadline.
5. Write outputs and flush sink buffers.
6. Commit transactions, offsets, or checkpoints per system mechanism.
7. Close resources and emit successful completion.

```mermaid
flowchart TD
    E["End-of-input"] --> S["Stop source intake"]
    S --> D["Drain queues / in-flight tasks"]
    D --> B["Flush final batch / windows"]
    B --> W["Write and flush sink"]
    W --> C["Commit offset / transaction"]
    C --> R["Close resources"]
    R --> OK["Pipeline completed"]
    D -->|"Error"| F["Failed / recovery policy"]
    W -->|"Error"| F
    C -->|"Error"| F
```

If the sink writes data successfully but offset commit fails, a rerun may replay data. If offsets commit before the sink is durable, data can be lost. Ordering and atomicity depend on the specific transaction/checkpoint mechanism; `onComplete` alone never establishes exactly-once.

### 10.1. Partial Final Batches

Suppose an operator groups 100 records per batch, yet the source ends with 37 records remaining. The contract must choose one option:

- flush the final batch of 37 records;
- discard the remainder if incomplete batches are invalid by business rules;
- persist the remainder to carry into a subsequent batch if the job supports continuation;
- raise an error if batches strictly require 100 records.

Never leave the final batch stranded forever simply because the operator emits only at 100 records with no completion handler.

## 11. Java: Distinguishing EOF, Idle, and Stream End

This example illustrates three distinct API situations:

```java
import java.io.BufferedReader;
import java.io.StringReader;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class EndAndIdleDemo {
    private static final String END = "__END__";

    static void readFiniteBatch() throws Exception {
        try (BufferedReader reader = new BufferedReader(
                new StringReader("alpha\nbeta\n"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println("Batch data: " + line);
            }
            System.out.println("Batch input reached EOF");
        }
    }

    static void pollPossiblyIdleQueue(BlockingQueue<String> queue)
            throws InterruptedException {
        String item = queue.poll(2, TimeUnit.SECONDS);
        if (item == null) {
            System.out.println("No item during this interval: still possibly idle");
        } else if (END.equals(item)) {
            System.out.println("Explicit end marker received");
        } else {
            System.out.println("Stream data: " + item);
        }
    }

    public static void main(String[] args) throws Exception {
        readFiniteBatch();

        BlockingQueue<String> queue = new ArrayBlockingQueue<>(8);
        pollPossiblyIdleQueue(queue); // null timeout is not EOF.

        queue.put("event-1");
        pollPossiblyIdleQueue(queue);

        queue.put(END); // Demo protocol: explicit terminal marker.
        pollPossiblyIdleQueue(queue);
    }
}
```

Save as `EndAndIdleDemo.java`, compile, and run with JDK 17 or newer:

```bash
javac EndAndIdleDemo.java
java EndAndIdleDemo
```

In the example:

- `BufferedReader.readLine()` returns `null` when the file/string reader hits EOF.
- `BlockingQueue.poll(timeout)` returns `null` when the timeout expires without an element; that proves only that the queue had no items during the poll window.
- `END` is an application-defined termination sentinel; it is not a universal `BlockingQueue` rule.

In real applications, sentinels must be impossible to confuse with valid data, or use a message type with `Data` and `End` variants. With multiple producers, determine who is allowed to emit the end marker and how to confirm all producers have finished before sending it.

## 12. Designing Completion Signals for Multiple Producers

Suppose three workers read three partitions and feed one downstream queue. If one worker emits `END` upon finishing, the consumer must not stop immediately because two other workers may still emit data.

A common approach is **counting active producers**:

```text
remainingProducers = 3

onProducerCompleted():
    remaining = decrement(remainingProducers)
    if remaining == 0:
        enqueue(EndOfAllInputs)
```

Updates to the counter must be thread-safe when multiple producers finish concurrently. If a producer fails, policy may mark the whole job failed, continue with remaining partitions, or emit an end signal accompanied by errors. Never count a failed producer as a successful completion.

If producers can be spawned dynamically, a fixed counter is insufficient. The runtime must track registered producers, completed producers, and when no further producers can be spawned. Only once **spawning new branches is closed** and all registered branches have finished can `EndOfAllInputs` be emitted.

## 13. Common Mistakes and Prevention

| Design Mistake | Consequence | Prevention |
|---|---|---|
| Treating an empty queue as EOF | Premature termination, losing later data | Use explicit terminal signals or end offsets |
| Treating idle timeout as completion | Cuts off valid sparse streams | Separate idle detection from end-of-input |
| Sending `onComplete` before draining buffers | Loses already-received items | Drain queues and in-flight work before terminal signals |
| One input completing stops all inputs | Drops data from remaining branches | Define completion per operator semantics |
| Partial final batch left un-flushed | Job hangs or loses trailing data | Flush or handle remainders on end signal |
| Confusing error with completion | Failed job reported as successful | Maintain distinct terminal states and propagate errors |
| Treating cancel as natural source end | Misreports status and risks wrong commits | Track cancellation separately and handle leftover work |
| Treating watermarks as EOF | Drops future or late events | Distinguish event-time progress from source end |
| First producer emitting final sentinel | Consumer halts while other producers run | Emit end-of-all-inputs only after all producers finish |
| Committing before sink durability | Data loss on restart | Design transactions/checkpoints matching guarantees |

## 14. Testing Completion and Idle Behavior

A test suite should cover:

1. **Empty batch:** Source hits EOF immediately yet job completes normally.
2. **Non-empty batch:** Every record prior to EOF is processed once per contract.
3. **Stream idle then active:** Silence emits no completion; post-idle events are still received.
4. **Lost heartbeats:** Source transitions to `SUSPECT`/reconnect on timeout without faking EOF.
5. **End marker:** Consumer completes only after receiving valid markers and draining prior data.
6. **One of multiple inputs completes:** Operator keeps processing remaining inputs per semantics.
7. **All inputs complete:** Buffers drain, final batches flush, and completion emits.
8. **Input error:** Downstream receives error or job fails, never a fake successful completion.
9. **Cancellation:** Resources and in-flight tasks follow policy; status is not misreported as natural completion.
10. **Late events after watermark:** Behavior matches allowed lateness and side-output rules.
11. **Sink/commit failure:** Job never reports success before results are durably saved.
12. **Concurrent producer completion:** Only one end-of-all-inputs signal emits after the last producer finishes.

Useful metrics:

| Metric | Meaning |
|---|---|
| `last_event_age` | Time since last business record |
| `last_heartbeat_age` | Time since last heartbeat |
| `source_state` | Active, idle, suspect, completed, failed, or cancelled |
| `input_completed_count` | Completed inputs in multi-source operators |
| `inflight_task_count` | Tasks still running after end-of-input |
| `buffer_depth_at_completion` | Remaining data when drain/shutdown begins |
| `late_event_count` | Events arriving past watermark/window boundary |
| `sink_flush_duration` | Time spent flushing outputs |
| `commit_status` | Commit/checkpoint/offset status |

## 15. Practice Exercises

**Exercise 1 — EOF or Idle?** A consumer calls `queue.poll(5, SECONDS)` and gets `null`. Can it conclude the stream ended? Propose an end-of-input protocol.

**Exercise 2 — Multi-File Batch.** A job reads 4 files. The first file hits EOF while the other three are still being read. When is the job out of input? When is the job complete?

**Exercise 3 — Multiple Inputs.** `Union(A,B)` receives `onComplete` from A while B continues emitting data. Should the operator emit `onComplete` downstream immediately? Explain.

**Exercise 4 — Join.** An `orders` stream emits `OrderCreated(O-1)` while the `payments` stream has not emitted a payment. Why can't we emit unmatched immediately when the payment queue is empty? Name two signals that help finalize the result.

**Exercise 5 — Watermark.** Current watermark is 10:30. A new event with event time 10:20 arrives at 10:40. Has the stream ended? How is the event handled?

**Exercise 6 — Drain and Commit.** The source hit EOF, yet 12 async tasks remain running and the sink has not flushed. Can the system report job completed? List the required steps in order.

**Exercise 7 — Multiple Producers.** Three producers feed one queue. Why must the first producer to finish not emit the final sentinel to the consumer? Propose a counting mechanism.

### Suggested Answers

- **Exercise 1:** No. `null` only means no items appeared during 5 seconds. Use a typed terminal marker or publisher API emitting `onComplete` when the source truly ends.
- **Exercise 2:** Input ends only when all four batch files/partitions reach their end boundaries. The job completes only after downstream finishes all data, flushes the sink, and commits successfully.
- **Exercise 3:** No. Union must keep receiving and forwarding B's data; it completes only once both A and B complete and buffered items drain.
- **Exercise 4:** An empty queue only reflects no payment at that instant. Finalize unmatched when the payment input ends or when a business window watermark/timeout expires per contract.
- **Exercise 5:** No. Watermarks track event-time progress, not EOF. The 10:20 event is late; handle it via allowed lateness, result update/retraction, or side output/drop per policy.
- **Exercise 6:** Not yet. Wait for the 12 tasks to finish or cancel by deadline, flush final batches, write/flush the sink, commit transactions/offsets/checkpoints, and only then report completed.
- **Exercise 7:** The remaining two producers can still emit data after the sentinel, halting the consumer prematurely. Use an atomic `remainingProducers` counter; only the final producer emits end-of-all-inputs, while handling producer errors separately.

## 16. Summary

**End-of-input** confirms a bounded source has emitted all data; **idle** indicates a temporary absence of data; **completion** confirms a task or pipeline finished according to contract. `onComplete`, `onError`, and `cancel` are distinct terminal states. Heartbeats assess source liveness, watermarks describe event-time progress, and EOF marks input data boundaries.

In **DATAFLOW_PROGRAMMING**, define completion for the exact scope: a file, partition, input, or entire graph. For multi-input operators, one ending source does not automatically end the operator. After end-of-input, the pipeline must still drain queues, flush final batches, await in-flight tasks, write sinks, and commit progress before reporting success. Keeping these signals distinct prevents batch remainder loss and stops streams from prematurely closing during quiet periods.
