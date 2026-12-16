# Equating Temporary Lack of Data with End of Source

A dataflow source can temporarily have no new packets while remaining active. A poll timeout, an empty queue, a partition that has not emitted events yet, a silent socket, or a quiet interval with no data arriving only tell you **there is currently no data to read**. They do not by themselves prove that the source has ended.

When temporary emptiness is mistaken for end-of-source, the runtime may close the graph prematurely, drop late-arriving events, close windows wrongly, release consumers while producers stay active, or mark a pipeline complete while a branch still holds data. This bug is often hard to reproduce because tests on finite files pass, whereas streaming systems or sources with latency terminate randomly.

This lesson belongs to the **Common Pitfalls** chapter of the **DATAFLOW_PROGRAMMING** module. It distinguishes no-data, idle, timeout, EOF, and completion; explains semantics of polling and push sources; clarifies queue-empty, partition completion, watermarks, and graph draining; guides designing source APIs with explicit states; analyzes Reactive Streams, CompletableFuture, reconnects, and shutdown; and covers testing state transitions. The Java 17 examples use a dedicated poll result type to avoid overloading `null` or `Optional.empty()` with multiple meanings.

## 1. Distinguishing "No Data Yet" from "Source Ended"

A source must represent at least three distinct situations:

| State | Meaning | Typical action |
| --- | --- | --- |
| Data available | Read a packet or batch | Process and continue reading |
| Temporarily empty/idle | No packet right now; source may still emit later | Wait, poll again, or keep subscription open |
| End-of-source | Source confirms no more data will be emitted within the defined scope | Emit completion and start draining downstream |

Two more situations must be separated distinctly:
- **Failure:** source cannot continue due to an error; this is not normal completion.
- **Cancellation/stop request:** runtime or operator requested a stop; this is a lifecycle decision, not proof that the source naturally ran out of data.

An idle source may resume emitting after milliseconds, minutes, or longer. A finished source must emit a terminal signal per contract.

### 1.1. Easily confused example

Suppose a consumer calls poll every 500 ms:
- First poll returns 3 packets.
- Second poll returns zero packets.
- Third poll still returns zero packets.
- After 20 seconds, the source receives a new packet.

If the runtime concludes "two empty polls mean EOF", the packet arriving after 20 seconds is lost or the source must be reinitialized. Empty poll count is only current activity status, not a completion protocol.

### 1.2. Completion scope must be defined

"Source ended" can carry several scopes:
- One file finished reading.
- One batch or snapshot completed.
- One partition reached a defined end offset.
- One publisher sent a terminal signal.
- An entire finite source finished.
- A graph received completion from all upstreams and drained all data.

Do not share one boolean flag when these scopes differ. For example, one partition ending does not mean every partition in a topic has ended.

## 2. Why Is Timeout Not EOF?

A timeout caps how long an operation waits. When time expires with no data, the operation may return "no data" or throw a timeout exception. It does not prove the source will emit nothing in the future.

| Source | Temporary situation | True termination signal |
| --- | --- | --- |
| Message broker | Poll timed out, empty batch | Source contract confirms partition/snapshot finished |
| Socket | Read timeout, no bytes within wait window | Protocol EOF/close or peer closed stream |
| Finite file | Buffer not yet exhausted | Read returns EOF per API |
| HTTP streaming | No new chunk yet | Stream body closes per protocol |
| WebSocket | No new message | Close frame/close handshake per protocol |
| Database change stream | No changes during poll interval | Cursor/snapshot/stream closed per contract |
| Reactive Publisher | `onNext` not called yet | `onComplete` or `onError` terminal signal |

### 2.1. Socket read timeout and EOF

In Java, a socket read timeout usually throws `SocketTimeoutException`. This signals the read operation waited past its deadline. `InputStream.read()` returning `-1` is what signals EOF on that byte stream.

~~~java
try {
    int value = input.read();

    if (value == -1) {
        // EOF: the byte stream has ended.
        closeSource();
    } else {
        consume(value);
    }
} catch (SocketTimeoutException timeout) {
    // No bytes arrived within the wait deadline.
    // Keep the source open and decide the next poll/await action.
}
~~~

Do not catch every `IOException` and turn it into EOF. Connection resets, authentication failures, protocol violations, and timeouts have different semantics; classify errors and apply matching retry/recovery policies.

### 2.2. Empty batches from a broker

Many broker APIs return an empty batch when no records arrive during the poll interval. That usually means the consumer currently has no records to process. For a continuous topic/partition with active producers, the consumer must keep polling.

To read a finite snapshot, you need a separate boundary such as captured end offsets, a completed manifest, or a coordination signal. "No records in this poll" cannot replace that boundary.

### 2.3. Do not use empty-poll counts as a completion protocol

Rules like:
- Three empty polls mean terminate.
- No packets for 30 seconds means close the source.
- Empty queue twice in a row means the graph is done.

can only serve as idle policies or operational heuristics. They are not proof of end-of-source unless the source protocol explicitly defines them that way.

An idle timeout can trigger alerts, scale-down, or checkpoints. If you intentionally terminate on idle, make it an explicitly configured business policy and accept that later events must be handled via restart/reopen/replay.

## 3. Source State Machine

A source should have an explicit state machine.

~~~mermaid
stateDiagram-v2
    [*] --> OPENING
    OPENING --> ACTIVE: connected / started
    OPENING --> FAILED: open error
    ACTIVE --> IDLE: no data / poll timeout
    IDLE --> ACTIVE: data arrives
    ACTIVE --> COMPLETED: explicit end signal
    IDLE --> COMPLETED: explicit end signal
    ACTIVE --> FAILED: unrecoverable error
    IDLE --> FAILED: unrecoverable error
    FAILED --> RECOVERING: retry allowed
    RECOVERING --> ACTIVE: reconnect succeeds
    RECOVERING --> FAILED: retry exhausted
    COMPLETED --> [*]
~~~

`IDLE` is not terminal. It can transition back to `ACTIVE`. `COMPLETED` is terminal for that source instance; to keep reading later, the runtime must create a new source instance/generation per its lifecycle contract.

### 3.1. States to separate

- `OPENING`: establishing the source.
- `ACTIVE`: source is active and can emit data.
- `IDLE`: no data currently available.
- `COMPLETED`: valid terminal signal received.
- `FAILED`: source encountered an error.
- `RECOVERING`: reconnecting or restoring read position.
- `CANCELLED`: runtime actively cancelled the source.

Not every framework must use these exact names. What matters is not collapsing `IDLE`, `FAILED`, `CANCELLED`, and `COMPLETED` into one "empty" state.

### 3.2. Transitions must be valid

- `ACTIVE → IDLE`: valid on poll timeout or no items.
- `IDLE → ACTIVE`: valid when new items arrive.
- `ACTIVE → COMPLETED`: only upon a terminal signal.
- `COMPLETED → ACTIVE`: invalid for the same source generation.
- `FAILED → RECOVERING`: only when the error is retryable and policy allows.
- `CANCELLED → ACTIVE`: invalid if the source is closed; requires a new generation.

Explicit state transitions prevent consumers from guessing lifecycle state just from receiving an empty collection.

## 4. Polling Sources: Use Explicit Status Results

An API like `Optional<Packet> poll()` is usually insufficient if `Optional.empty()` could mean either "no packet right now" or "end of source". Callers cannot tell the two apart unless the API exposes more information.

Use a result type with distinct states:
- `ITEM`: packet present.
- `NO_DATA`: current poll found no packet.
- `END_OF_INPUT`: source confirmed completion.

Failures should be expressed via typed exceptions or a separate error state, never turned into `END_OF_INPUT`.

### 4.1. Java 17: PollResult

~~~java
import java.time.Duration;
import java.util.Objects;

public record PollResult<T>(Kind kind, T value) {
    public enum Kind {
        ITEM,
        NO_DATA,
        END_OF_INPUT
    }

    public PollResult {
        Objects.requireNonNull(kind, "kind is required");

        if (kind == Kind.ITEM) {
            Objects.requireNonNull(value, "item value is required");
        } else if (value != null) {
            throw new IllegalArgumentException(
                "Only ITEM may contain a value"
            );
        }
    }

    public static <T> PollResult<T> item(T value) {
        return new PollResult<>(Kind.ITEM, value);
    }

    public static <T> PollResult<T> noData() {
        return new PollResult<>(Kind.NO_DATA, null);
    }

    public static <T> PollResult<T> endOfInput() {
        return new PollResult<>(Kind.END_OF_INPUT, null);
    }
}

interface PollingSource<T> extends AutoCloseable {
    PollResult<T> poll(Duration timeout) throws Exception;

    @Override
    void close() throws Exception;
}
~~~

Contract of `poll(timeout)`:
- Returns `ITEM` when a packet is available.
- Returns `NO_DATA` when timeout expires with no packet.
- Returns `END_OF_INPUT` only when the source confirms completion.
- Throws an exception when an error requires handling by the failure policy.
- Returns within the specified timeout, aside from API-documented overhead.

### 4.2. Consumer loop does not close source on empty poll

~~~java
import java.time.Duration;

public final class SourceRunner<T> {
    private final PollingSource<T> source;
    private final PacketHandler<T> handler;

    public SourceRunner(
            PollingSource<T> source,
            PacketHandler<T> handler) {
        this.source = source;
        this.handler = handler;
    }

    public void run() throws Exception {
        boolean completed = false;

        try {
            while (!Thread.currentThread().isInterrupted() && !completed) {
                PollResult<T> result =
                    source.poll(Duration.ofMillis(250));

                switch (result.kind()) {
                    case ITEM -> handler.accept(result.value());
                    case NO_DATA -> recordIdlePoll();
                    case END_OF_INPUT -> completed = true;
                }
            }
        } finally {
            source.close();
        }

        if (completed) {
            handler.complete();
        }
    }

    private void recordIdlePoll() {
        // Increment an idle-poll metric or update last-data time.
        // Do not mark the source as completed here.
    }
}

interface PacketHandler<T> {
    void accept(T packet) throws Exception;

    void complete() throws Exception;
}
~~~

The example illustrates semantics; a production runner must clearly separate interruption/cancellation, exceptions, graceful close, and completion callbacks. When interrupted, never automatically invoke `complete()` because the source may still have remaining data. The runtime can drain or cancel downstream per its own shutdown policy.

### 4.3. If an existing API returns only Optional

If the API cannot be changed immediately:
- Track EOF status separately from the transport/client.
- Return an enum/status alongside `Optional`.
- Wrap the legacy API in an adapter returning an explicit result type.
- Never interpret `Optional.empty()` as completion unless the contract states so.

Never use `null` as a sentinel overloaded for "no data", "EOF", and "valid packet with null payload".

## 5. Push Sources: Completion Is a Terminal Signal

With a push source, the runtime does not poll for data. The source invokes callbacks when packets arrive and emits a terminal signal when finished.

Reactive Streams defines these signals:
- `onNext(item)`: emits one item.
- `onError(error)`: terminates with an error.
- `onComplete()`: terminates normally.

Not calling `onNext` for a period does not mean the publisher called `onComplete`. The subscriber must keep the subscription open until receiving a terminal signal or explicitly cancelling.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    P->>S: onNext(item-1)
    Note over P,S: Silent gap / no items
    P->>S: onNext(item-2)
    P->>S: onComplete()
    Note over P,S: Terminal signal
~~~

### 5.1. Reactive Streams

A subscriber must handle `onComplete` and `onError` separately:

~~~java
import java.util.concurrent.Flow;

public final class PacketSubscriber<T>
        implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
            subscription.request(1);
        } catch (RuntimeException error) {
            subscription.cancel();
            onProcessingFailure(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        onSourceFailure(error);
    }

    @Override
    public void onComplete() {
        drainDownstream();
    }

    private void process(T item) {
        // Transform or forward one item.
    }

    private void onProcessingFailure(Throwable error) {
        // Apply the processing failure policy.
    }

    private void onSourceFailure(Throwable error) {
        // Record and recover or fail the graph.
    }

    private void drainDownstream() {
        // Propagate completion after all previously accepted work is handled.
    }
}
~~~

This example simplifies backpressure by requesting one item after finishing the previous item. In production, callbacks may run on publisher threads; never perform blocking work inside callbacks if the publisher requires non-blocking behavior. If offloading to separate workers, track in-flight counts and emit downstream completion only after all accepted items finish or are safely handed off.

### 5.2. onComplete does not mean all side effects are durable

`onComplete` states that the publisher will emit no further items. The subscriber still needs to finish accepted work:
- Finish in-flight items.
- Flush batches.
- Commit transactions/offsets per semantics.
- Drain downstream queues.
- Complete checkpoints or sink flushes if required by contract.

Completion signals must be paired with drain rules so already-accepted data is not lost.

## 6. CompletableFuture: Completing One Task Does Not End the Source Stream

`CompletableFuture` represents the result of one asynchronous computation. When the future completes, that computation has produced a result, failed, or been cancelled per future semantics. It does not by itself define the lifecycle of a long-running stream.

Distinguish clearly:
- Future returns a packet: one packet-fetch task completed.
- Future returns null: computation completed with null if allowed by API; not automatically EOF.
- Future completes exceptionally: computation failed.
- Future is cancelled: caller requested cancelling that computation; not the source naturally running out of data.
- Cancelling a `CompletableFuture` does not guarantee underlying I/O stopped; the source adapter must handle cancellation and close resources.
- Future completes with an empty collection: the task returned an empty collection; it may be an empty batch, not necessarily stream completion.

### 6.1. Use explicit result types

If an async poll uses `CompletableFuture`, the future should return `PollResult<T>`:

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

interface AsyncPollingSource<T> {
    CompletableFuture<PollResult<T>> pollAsync(Duration timeout);
}

void pollOnce(AsyncPollingSource<Packet> source) {
    source.pollAsync(Duration.ofMillis(250))
        .whenComplete((result, error) -> {
            if (error != null) {
                handleSourceFailure(error);
                return;
            }
            if (result == null) {
                handleSourceFailure(
                    new IllegalStateException("poll result must not be null")
                );
                return;
            }

            switch (result.kind()) {
                case ITEM -> {
                    process(result.value());
                    scheduleNextPoll();
                }
                case NO_DATA -> scheduleNextPoll();
                case END_OF_INPUT -> completeSource();
            }
        });
}
~~~

The snippet illustrates the contract; handler methods and scheduler are supplied by the runtime. When the future completes normally with `NO_DATA`, the poll task finished while the source remains active. Future completion and source completion are two separate concepts. The exception branch must route to failure/recovery policy, never call `completeSource()`.

### 6.2. Do not use infinite future chains without lifecycle control

A self-chaining `thenCompose` loop can continue polling, provided it has:
- A cancellation flag.
- Concurrency limits to avoid overlapping polls.
- Exception handling.
- Reconnect backoff.
- An explicit terminal condition.
- Mechanisms to close the source and complete downstream.

Never spawn new futures endlessly after the source has completed or the runtime has cancelled.

## 7. An Empty Queue Does Not Mean the Graph Has Drained

An empty queue only shows that at the moment of inspection the queue holds no waiting packets. There may still be:
- An active producer about to send the next packet.
- A worker that dequeued a packet and is still processing it.
- Async callbacks waiting on databases/HTTP.
- Packets sitting in network/client buffers.
- Another unfinished branch.
- Retries or delayed tasks waiting to fire.
- Batches buffered in memory awaiting flush.

### 7.1. Distinguish queue empty, source complete, and graph drained

| Condition | Meaning |
| --- | --- |
| Queue empty | Zero waiting packets in the queue at snapshot time |
| Source idle | No new packets received for a period of time |
| Source complete | Source emitted a terminal signal per contract |
| In-flight = 0 | No packets currently processing within measured scope |
| Graph drained | All sources/branches in scope finished per policy and all accepted work is processed/committed |
| Graph terminated | Runtime closed resources and ended lifecycle |

A finite graph can generally be considered drained only when:
1. All sources in scope have completed or stopped per policy.
2. No packets remain waiting in connections/queues.
3. No in-flight work or pending callbacks remain.
4. All batches/transactions/checkpoints needing flush have completed.
5. Sinks confirmed results per the durability contract.

### 7.2. Fan-in needs a completion barrier

With two sources A and B feeding a merge:
- A completes while B stays active: merge must still accept B.
- B is idle yet not complete: merge must not complete yet.
- Both A and B complete: merge can emit completion after processing all received packets.

A merge may use a different policy such as "complete when any input completes" for specialized operators, yet those semantics must be defined explicitly. By default, never treat an idle upstream as a completed upstream.

### 7.3. In-flight counters

Track packets accepted but not yet finished:
- Increment when the runtime takes responsibility for processing a packet.
- Decrement when the packet finishes or is safely handed off per contract.
- Scope counters per stage/connection/graph.
- Never decrement merely because a queue dequeued the packet.

In-flight counters assist draining, yet require atomic updates and proper handling of retries/fan-out branches to avoid undercounting or double-decrementing.

## 8. Idle Partitions and Watermarks in Event-Time Processing

A source may span multiple partitions. One silent partition does not mean the entire source has ended.

### 8.1. Idle partitions

An idle partition may:
- Receive no records because producers haven't written to it.
- Lag behind other partitions.
- Temporarily lose connectivity.
- Receive bursty traffic.
- Resume emitting events after an idle gap.

The runtime can mark a partition idle to keep it from holding back the global watermark. When the partition resumes, you need policies for late events, watermark regression, and already-closed state/windows.

Idle detection manages event-time progress; it is not a completion signal.

### 8.2. Watermarks do not mean source complete

Watermarks indicate event-time progress per system guarantees. When a watermark passes window end plus allowed lateness, operators can emit window results per policy.

Yet a watermark does not imply the source has stopped emitting events altogether. An unbounded source can keep emitting events with timestamps beyond the watermark.

Some systems emit a final/max watermark when a finite source finishes to close remaining windows. That final watermark must come from a completion protocol or source contract, never inferred from an idle gap.

### 8.3. Snapshots and bounded sources

For finite snapshots, define explicit end boundaries:
- End offsets per partition.
- Snapshot ID/version.
- A manifest listing files and checksums.
- Expected record counts or completion markers.
- A coordinator confirming all partitions finished.

When one partition finishes reading up to its snapshot end offset, mark only that partition complete within that snapshot generation. Continuous sources can keep receiving new data outside the snapshot.

## 9. Reconnect and Recovery Without Turning Idle into EOF

When a source disconnects, classify the cause:
- Temporary timeout.
- Recoverable network interruption.
- Authentication/authorization failure.
- Protocol/schema error.
- Explicit remote close/EOF.
- Runtime cancellation.

Never convert every error into completion. For recoverable errors:
1. Mark the source `FAILED` or `RECOVERING`.
2. Preserve committed checkpoints/offsets.
3. Reconnect with exponential backoff and jitter.
4. Resume from a safe position.
5. Apply deduplication/idempotency if replays can occur.
6. Resume the graph only under a valid source generation.
7. Emit a terminal failure if the retry policy is exhausted.

### 9.1. Source generations

After reconnecting, use a generation/epoch ID to distinguish stale callbacks from current ones. A delayed `onComplete` callback from an old connection must not close a new source generation after the connection was replaced.

Similarly, completion of a partition in an old snapshot must never be misapplied to a new snapshot.

### 9.2. Exactly-once and replay

If a source reconnects from a committed offset:
- It may re-receive already-processed yet uncommitted packets.
- Sinks need idempotency or transaction/checkpoint coordination.
- Completion signals do not replace offset commits.
- Reconnects must not wipe state or treat accepted data as durable.

Define at-most-once, at-least-once, or exactly-once semantics explicitly at source and sink boundaries.

## 10. Shutdown: Stopping Sources and Draining the Graph in Order

Graceful shutdown typically follows these steps:
1. Stop admitting new work from sources per policy.
2. Emit completion/stop signals downstream once the source scope closes.
3. Let already-accepted packets finish running.
4. Drain connections and in-flight work.
5. Flush batches, checkpoints, and sinks.
6. Close connectors, executors, and resources.
7. Mark the graph terminated.

If the runtime closes queues as soon as a source poll returns empty, in-flight packets or events arriving after an idle gap can be lost.

### 10.1. Shutdown timeouts

Graceful shutdown needs a deadline. If draining exceeds the deadline:
- Record remaining pending packets.
- Save a checkpoint if possible.
- Cancel tasks per policy.
- Close remaining resources.
- Record an incomplete shutdown status.

Never report shutdown successful if accepted data has not been processed/committed when the contract requires durability.

### 10.2. Stop requests differ from natural EOF

Operator stop requests can ask for:
- Stop immediately: cancel and drop unfinished work per policy.
- Graceful stop: stop admitting new work, drain accepted work.
- Stop after checkpoint: checkpoint and then stop.
- Stop after bounded snapshot: finish reading the defined snapshot.

Do not record these as natural source EOF if their operational semantics differ.

## 11. Java 17: Simulating an Idle Source That Resumes Emitting Data

The example below builds a polling source with the sequence:
1. Emit the first packet.
2. Return `NO_DATA` for several polls.
3. Emit the next packet.
4. Only afterward return `END_OF_INPUT`.

The runner continues polling on `NO_DATA`; it invokes completion only upon `END_OF_INPUT`.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

final class DemoPollingSource implements PollingSource<String> {
    private final AtomicInteger pollCount = new AtomicInteger();

    @Override
    public PollResult<String> poll(Duration timeout) {
        int call = pollCount.incrementAndGet();

        return switch (call) {
            case 1 -> PollResult.item("event-1");
            case 2, 3, 4 -> PollResult.noData();
            case 5 -> PollResult.item("event-2");
            default -> PollResult.endOfInput();
        };
    }

    @Override
    public void close() {
        // Release source resources.
    }
}

final class Demo {
    public static void main(String[] args) throws Exception {
        PollingSource<String> source = new DemoPollingSource();

        PacketHandler<String> handler = new PacketHandler<>() {
            @Override
            public void accept(String packet) {
                System.out.println("DATA: " + packet);
            }

            @Override
            public void complete() {
                System.out.println("SOURCE COMPLETED");
            }
        };

        new SourceRunner<>(source, handler).run();
    }
}
~~~

Logical output:
- `event-1` is processed.
- Three `NO_DATA` polls only update idle metrics.
- `event-2` is still received and processed.
- `SOURCE COMPLETED` appears only after `END_OF_INPUT`.

This example focuses on semantics; production code needs cancellation, exception policies, retries, and drain coordination as covered earlier.

## 12. Testing to Prevent Premature Source Termination Bugs

Unit tests should simulate state sequences, not just single polls.

| Scenario | Expected outcome |
| --- | --- |
| Item → NO_DATA → Item | Both items processed; source stays open across idle gap |
| Repeated NO_DATA | Source remains active/idle; no completion emitted |
| Item → END_OF_INPUT | Item processed then completed |
| Timeout exception → reconnect → Item | Recovery resumes from safe position |
| True EOF | Completes exactly once |
| Source error | Enters failure policy; not faked as EOF |
| Cancel while idle | Stops per cancellation policy; no natural EOF recorded |
| One partition complete, another idle | Whole source not complete while active partitions remain |
| Queue empty yet in-flight > 0 | Graph not yet drained |
| All sources complete, queue empty, in-flight = 0 | Safe to drain and complete sink per contract |

### 12.1. Test transitions, not just outputs

Verify:
- Source state after `NO_DATA`.
- Number of `close()` invocations.
- Completion callback invoked only once.
- No packets accepted after a terminal signal in the same generation.
- Reconnect does not let stale callbacks complete a new generation.
- Queues and in-flight counters reach 0 after draining.
- Failures are not converted into successes.

### 12.2. Fake clocks and deterministic sources

If idle timeout is a policy, inject a `Clock` or time abstraction so tests do not actually wait. Use deterministic fake source sequences to generate:
- Items.
- No-data.
- Timeouts.
- Failures.
- EOF.
- Reconnects.

Never use long `Thread.sleep()` calls in unit tests to wait for idle. Tests should control time and events deterministically.

### 12.3. Integration tests with real transports

Unit tests cannot prove broker/socket/client semantics. Integration tests must verify:
- Does an empty poll actually mean no-data per the client API?
- How is EOF/close emitted?
- How are timeout exceptions classified?
- Do reconnects preserve offsets/checkpoints?
- Do terminal callbacks arrive after all accepted items?
- Does shutdown drain properly?

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating Optional.empty() as EOF | Stops when source is merely temporarily empty | Use a result type distinguishing NO_DATA and END_OF_INPUT |
| Closing source after N empty polls | Misses late-arriving events | Complete only on terminal signals or bounded-source contracts |
| Treating poll timeout as EOF | Stream closes during quiet intervals | Classify timeouts as no-data/idle |
| Treating socket timeout like read() == -1 | Drops still-viable connections | Distinguish timeouts from EOF |
| Closing graph when queue is empty | Loses in-flight or upcoming packets | Check source completion, queues, and in-flight work |
| Treating an idle partition as complete | Wrong watermarks/windows or lost data | Keep partition idle separate from partition completion |
| Completing merge when one upstream completes | Drops remaining branch | Use completion barriers per operator semantics |
| Treating CompletableFuture completion as stream complete | Ends after one poll | Future completion only finishes one operation |
| Recording cancel as natural EOF | Wrong audit and recovery semantics | Record cancellation separately |
| Turning every exception into complete | Swallows errors and loses data | Classify failures/retries/terminal signals |
| Reconnect accepting stale callbacks | Wrongly closes new source generation | Use generation/epoch IDs |
| Closing sink before drain during shutdown | Accepted packets remain uncommitted | Stop source, drain, flush, then close sink |

## 14. Source and Graph Lifecycle Design Checklist

**Source contract**
1. Does the API distinguish item, no-data, and end-of-input?
2. Do timeouts have separate semantics?
3. Are failure and cancellation separated from completion?
4. Is completion scope file, batch, partition, snapshot, or whole source?
5. Are source generations/epochs identified?

**Graph execution**
6. Is queue-empty distinguished from graph-drained?
7. Are in-flight work and async callbacks tracked?
8. Do fan-ins have semantically correct completion barriers?
9. Are idle partitions separated from completed partitions?
10. Are watermarks distinguished from source completion?
11. Do sink flushes/commits finish before terminated?

**Recovery and testing**
12. Do reconnects resume safely from checkpoints/offsets?
13. Can stale callbacks accidentally complete a new generation?
14. Are completion callbacks idempotent and invoked once?
15. Are there tests for item → idle → item?
16. Are timeout, EOF, failure, cancel, and reconnect tested separately?
17. Are there integration tests for real transport semantics?

## 15. Self-Practice Exercises

**Exercise 1 — Empty poll.**

A broker poll returns an empty batch after 500 ms. What should the consumer do?

*Hint:* Treat it as no-data/idle, update metrics, and keep polling per policy.

**Exercise 2 — Socket EOF.**

`read()` throws `SocketTimeoutException`. Can you close the source as finished reading?

*Hint:* No. Timeout only means no bytes arrived within the wait deadline; EOF is signaled separately by `read() == -1` per the stream contract.

**Exercise 3 — Optional.**

An API returns `Optional.empty()` when no packet is available in a poll. Why is this insufficient to express end-of-source?

*Hint:* `Optional` only represents presence/absence of a value; a separate terminal state is needed.

**Exercise 4 — Reactive Streams.**

A Publisher stays silent for 60 seconds without calling `onComplete`. What should the Subscriber do?

*Hint:* Keep the subscription open unless a separate idle policy applies; do not infer completion from silence.

**Exercise 5 — CompletableFuture.**

A poll future completes with `NO_DATA`. What actually completed?

*Hint:* That single poll operation completed; the source stream can still emit data later.

**Exercise 6 — Fan-in.**

Source A completes while source B is idle. May the merge complete?

*Hint:* Not under all-inputs-complete semantics; B has not emitted a terminal signal yet.

**Exercise 7 — Queue drain.**

Queue size is 0, yet a worker is processing a packet and waiting on HTTP. Is the graph drained?

*Hint:* No. In-flight work still exists and must finish or cancel per policy.

**Exercise 8 — Watermarks.**

A partition is marked idle so the watermark advances. Does that mean the partition has ended?

*Hint:* No. The partition may resume; idle detection and completion are distinct states.

## Conclusion

Zero packets in a poll, a timeout interval, or an empty queue only indicate no data is waiting right now. End-of-source must come from a terminal signal or finite boundary defined in the contract. Represent `NO_DATA`, `END_OF_INPUT`, `FAILURE`, and `CANCELLED` separately; with push sources, only `onComplete` signals normal publisher completion.

A graph can be considered drained only when all upstreams in scope have finished and all accepted work, in-flight callbacks, batches, checkpoints, and sink commits are handled per contract. Separate idle partitions from completion, use generations across reconnects, and test item → idle → item sequences to avoid closing sources prematurely and losing late data.
