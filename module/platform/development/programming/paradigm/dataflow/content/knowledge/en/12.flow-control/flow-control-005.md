# Choosing Between Wait, Drop Record, Keep Latest, or Signal Error

In a dataflow pipeline, a producer can generate tokens faster than a consumer processes them. If the edge between two nodes uses a **bounded buffer**, the queue will gradually fill up. Once no room remains, the runtime must enforce an explicit policy: **wait until space opens**, **drop a record**, **replace pending data with the latest value**, or **signal a buffer-overflow error**.

This is not merely a technical queueing choice. Each policy determines which data is kept, which data may be lost, how the producer is throttled, and whether the consumer can observe overload. For example, dropping an old telemetry sample may be acceptable when only the latest state matters; dropping a money transfer command or an audit event can corrupt business correctness.

This lesson belongs to the **Flow Control** chapter of the `DATAFLOW_PROGRAMMING` module. We will analyze the four policies when a buffer is full, distinguish drop variants, calculate time to buffer full, select policies based on data semantics, handle deadlocks, and implement them in Java and Reactive Streams.

## Learning objectives

After this lesson, you will be able to:

1. Explain why a bounded buffer requires an overflow policy when arrival rate exceeds service rate.
2. Distinguish wait/backpressure, drop-newest, drop-oldest/keep-latest, and error.
3. Estimate time until a buffer fills from capacity, occupancy, and the producer-consumer rate difference.
4. Select a policy based on data-loss tolerance, latency, ordering, and recoverability requirements.
5. Recognize deadlocks, thread starvation, and upstream backpressure when choosing to wait.
6. Understand how demand in Reactive Streams differs from dropping data or signaling errors.
7. Implement policies using bounded queues and measure behavior under overload.

## 1. Why is a policy needed when a buffer is full?

A dataflow edge can typically be implemented with a queue where the producer writes tokens and the consumer reads them. For a bounded queue of capacity `K`, occupancy `q` stays within:

\[
0 \le q \le K
\]

When `q = K`, the producer cannot add a new token until an older token is consumed or evicted. Without defined behavior at this point, applications easily fall into one of these states: indefinite blocking, memory growth elsewhere, silent data loss, or errors surfacing too late.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer\ncapacity K"]
    Q --> C["Consumer"]
    Q --> F{"Buffer full?"}
    F -->|"No"| A["Enqueue token"]
    F -->|"Yes"| W["Wait / backpressure"]
    F -->|"Yes"| D["Drop record"]
    F -->|"Yes"| L["Keep latest"]
    F -->|"Yes"| E["Signal error"]
```

A full queue is a **signal that load exceeds current acceptance capacity**. It may stem from a short burst, a temporarily slow consumer, or a producer sustaining a higher rate than the consumer. The right policy depends on the cause and the meaning of the tokens.

### Concepts to distinguish

- **Capacity:** maximum number of tokens the queue can hold.
- **Occupancy:** number of tokens currently waiting for the consumer.
- **Backpressure:** mechanism that slows or limits the producer according to downstream acceptance capacity.
- **Overflow policy:** behavior chosen when the buffer has no remaining space.
- **Data loss:** tokens that were produced but will never reach the consumer.

Waiting and demand-based backpressure generally strive to keep every token. Drop and keep-latest accept losing some data according to rules. Error turns overload into an observable, handleable event.

## 2. The four primary policies

| Policy | Behavior when buffer is full | Data retained | Primary impact |
| --- | --- | --- | --- |
| **Wait / backpressure** | Producer waits until space opens or more demand arrives | Preserves accepted tokens; new token waits until room opens | Preserves data if upstream can pause, but increases latency and propagates pressure back. |
| **Drop record** | Rejects one token per drop rule | Depends on drop-newest vs. drop-oldest | Bounds memory and latency by accepting data loss. |
| **Keep latest** | Replaces pending old token with newest token | Keeps latest state not yet taken by consumer | Fits snapshot/state updates; discards intermediate states. |
| **Error** | Refuses enqueue and signals error | Preserves existing queue; new token not accepted | Surfaces overload explicitly for caller or stream handling. |

There is no single default policy suited to every edge. One pipeline may use wait for business events, keep-latest for UI state, and error for a queue where overflow indicates misconfiguration.

## 3. Wait: waiting until buffer space opens

Under the **wait** policy, the producer writes only once the consumer drains tokens and frees space. If the producer can pause, actual emission rate is paced by downstream acceptance rate.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Buffer (capacity 2)
    participant C as Consumer
    P->>Q: write(A)
    P->>Q: write(B)
    Note over Q: Queue full [A, B]
    P->>Q: write(C)
    Note over P,Q: Producer waits, C not accepted yet
    C->>Q: read() -> A
    Q-->>P: Space available
    P->>Q: write(C)
    Note over Q: Queue [B, C]
```

### Advantages

- **Does not actively discard tokens** merely because the queue is full.
- Pressure propagates back to the producer if the producer honors waiting.
- Useful for commands, transactions, and events requiring complete processing.
- Makes it clear where the system begins slowing down instead of masking overload with drops.

### Risks

- **Increased latency:** producer must wait for downstream to free capacity.
- **Propagated pressure:** if upstream also has finite queues, upstream queues may fill next.
- **Deadlock:** two processes may both block writing to full queues before reading the other queue.
- **Thread starvation:** if a thread pool is small and all workers block on enqueue, no workers may remain for the consumer to drain the queue.
- **Blocked event loop:** blocking an event-loop thread can prevent the consumer itself from running to free the buffer.

Therefore, "wait" should use a mechanism appropriate for the runtime: a blocking queue on a dedicated blocking thread, asynchronous admission, or demand-based backpressure. Never call `put()` on an event loop or inside the sole worker responsible for downstream processing.

### Waiting does not mean the system has solved overload

Waiting only shifts pressure toward the producer. If an external source cannot pause, it may keep holding data in sockets, brokers, SDKs, or other queues. You must know where pressure stops: can the producer slow down, does upstream have a durable buffer, or will requests time out/reject at another boundary?

## 4. Drop: discarding tokens by an explicit rule

"Drop record" can mean two different things. When a buffer is full, the system must decide whether to **discard the newly arriving token** or **discard an old waiting token**. The two choices retain different subsets of data.

### Drop-newest: discard the newly arriving token

If the queue is full, reject the token just sent by the producer; tokens already in the queue stay intact.

```text
Capacity = 3
Queue before: [A, B, C]
Receive D:    DROP D
Queue after:  [A, B, C]
```

This policy preserves older backlog so the consumer processes it in order. It fits when queued tokens are more valuable than new ones, or when you want to avoid altering already-accepted data. However, if the producer keeps emitting, new tokens may be continually dropped and the data the consumer sees becomes increasingly stale.

### Drop-oldest: discard the oldest waiting token

If the queue is full, remove the head token and append the new token at the tail:

```text
Capacity = 3
Queue before: [A, B, C]
Receive D:    DROP A, enqueue D
Queue after:  [B, C, D]
```

The consumer still receives surviving tokens in FIFO order, though an older unprocessed item is discarded. This policy favors fresher data and is common in telemetry, progress updates, or near-real-time state where old data quickly loses value.

### Comparing the two drop variants

| Criterion | Drop-newest | Drop-oldest |
| --- | --- | --- |
| Token discarded | Newly arriving token | Oldest waiting token |
| Remaining queue | Unchanged | Shifts data window toward newer items |
| Data consumer receives | Older backlog | Newer data, possibly missing unprocessed history |
| Suitable when | Prioritizing processing what was already accepted | Prioritizing data freshness |

**Drop is not retry.** If dropped records must be preserved, use a dedicated storage or dead-letter channel. Unboundedly retrying dropped tokens can fill the queue further and create an overload loop.

## 5. Keep latest: replacing pending state with the newest version

**Keep latest** is typically implemented as a single slot or mailbox capable of overwriting a pending token with an arriving one. If the consumer has not yet taken the old value, the new value overwrites it. If the consumer already took the old value, the new update becomes the next pending value.

```text
Capacity = 1 (latest slot)
Publish A: [A]
Publish B: [B]   // A replaced before consumer reads
Publish C: [C]   // B replaced
Consumer read: C
```

Unlike drop-oldest on a multi-slot queue, **conflation / keep-latest** usually keeps only one pending value per key or entity. When the consumer is slow, it skips intermediate states and receives the most recent one.

### When is keep-latest appropriate?

- A UI only needs a device's current position, not every intermediate coordinate.
- A dashboard needs the latest gauge value such as CPU utilization or current temperature.
- A render task only needs the newest configuration; rendering old revisions is wasted work.
- State synchronization that can rebuild from the latest snapshot, provided snapshots are complete.

### When is it NOT appropriate?

- Transactions, commands, and audit events that must all be processed.
- Delta/incremental updates that must be applied sequentially; skipping one delta corrupts state.
- Events carrying historical meaning or used for exact totals.
- Tokens representing side effects that must execute once per emission.

For instance, if account state is sent as full snapshots (`balance=100`, then `balance=120`), keeping the latest snapshot can make sense. If the data consists of two commands `deposit(100)` and `withdraw(20)`, keeping only the final command loses history and yields the wrong result.

### Keep latest per key

In a stream carrying many devices, a single global slot would let one device's update overwrite another's. Instead, maintain **latest per key**, e.g., one slot per `sensorId` or `deviceId`. This grows slots with key count; you must bound active keys, define lifetimes, and evict state for inactive devices.

## 6. Error: signaling failure when unable to accept a token

Under the **error** policy, enqueue fails when the buffer is full and the system emits an explicit error signal. Two scopes must be distinguished:

1. **Rejecting a single write:** the caller receives a failure result and can decide to wait, retry with bounds, write to alternative storage, or fail the current request. The consumer and already-queued tokens continue running.
2. **Failing the stream/pipeline:** overflow is treated as a terminal error; the stream emits an error signal and stops according to framework semantics. Buffered tokens may be retained, drained, or cancelled depending on shutdown policy.

These two behaviors are not equivalent. A queue API returning `false` from `offer()` only indicates the token was not accepted; it does not emit `onError` or stop the consumer. Conversely, `onError` in Reactive Streams terminates the subscription rather than notifying of one failed item while keeping the stream alive.

### When should you choose error?

- Overflow indicates sizing or load limits were violated and intervention is needed.
- Data loss is disallowed, yet the producer cannot wait safely.
- You want early rejection so callers adjust load or receive an overload status.
- Data exceeding limits invalidates system assumptions, contracts, or configuration.

Error reports should use bounded reason codes like `BUFFER_FULL`, `OVERLOADED`, or `CAPACITY_EXCEEDED`, optionally including the queue/edge and timestamp. Avoid putting sensitive payloads or per-record IDs into metric labels.

## 7. Estimating when a buffer will fill

Let:

- `K`: buffer capacity (tokens).
- `q0`: current occupancy.
- `λ`: token arrival rate (tokens/second).
- `μ`: rate at which the consumer drains tokens (tokens/second).

If rates are steady and `λ > μ`, occupancy grows roughly as:

\[
q(t) = q_0 + (\lambda - \mu)t
\]

Estimated time until the buffer fills:

\[
t_{full} = \frac{K-q_0}{\lambda-\mu}
\]

Example: capacity `K=600`, current occupancy `q0=150`, producer emits `1200 token/s`, consumer processes `900 token/s`:

\[
t_{full}=\frac{600-150}{1200-900}=1.5\ \text{seconds}
\]

If load holds steady, the buffer will be full in about 1.5 seconds. At that point, the overflow policy decides whether the producer waits, tokens are dropped, old values are overwritten, or writes fail.

### Large buffers only absorb bursts; they cannot fix long-term mismatch

If `λ > μ` persists, raising capacity only delays when the buffer fills. It does not speed up the consumer or prevent backlog from growing. For long-term stability, apply one or more of:

- Slow the producer or limit admission.
- Increase consumer capacity or workers if work parallelizes safely.
- Reduce per-token cost, batch, or eliminate unnecessary computation.
- Choose drop/keep-latest if business rules permit data loss.
- Persist durably and process at a controlled rate if every event must be kept.

### Burst sizing

Suppose the producer can exceed the consumer by `300 token/s` during a `4 second` burst. Additional capacity needed to absorb the burst is roughly:

\[
K_{burst} \ge (\lambda_{peak}-\mu)\times T_{burst}
=300\times4=1200\ \text{tokens}
\]

This is capacity above baseline occupancy, excluding headroom, token sizes, processing-time variance, and back-to-back bursts. Choose capacity from actual load distributions and memory budgets, not just average rates.

### Little's Law and wait time

In a stable system, for traffic that is **accepted and steadily completed**, Little's Law relates average items in the system `L`, throughput `λ_eff`, and average residence time `W`:

\[
L=\lambda_{eff}W
\]

If accepted throughput is `900 token/s` and an average of `1800 tokens` sit in queue + processing, average residence time is roughly `2 seconds`. Do not substitute raw arrival rate `λ` for `λ_eff` when drops occur; dropped tokens do not traverse the system.

## 8. Comparing data and operational impacts

| Criterion | Wait/backpressure | Drop-newest | Drop-oldest | Keep latest | Error |
| --- | --- | --- | --- | --- | --- |
| Preserves all tokens | Possible if upstream pauses/buffers data | No | No | No | Does not accept overflowing tokens |
| Favors fresh data | Not directly | Low | Higher | Very high for pending state | No priority ordering |
| Latency under overload | Increases | Old queue can still lag | Bounded by remaining backlog | Typically low for latest state | Caller gets fast error |
| Upstream backpressure | Yes | Not necessarily | Not necessarily | Not necessarily | Reject/error can prompt caller to shed load |
| Risk of data loss | Low with proper flow control | High | High | Intentional | Overflowing tokens rejected |
| Wait-related deadlock risk | Yes | Lower | Lower | Lower | None from blocking enqueue |
| Typical use case | Commands, transactions, complete events | Protecting already-accepted backlog | Freshness-sensitive streams | Snapshots, gauges, current state | Overload needing fail-fast |

### Decisions by data semantics

| Data type | Often-considered policy | Conditions |
| --- | --- | --- |
| Payment/transfer commands | Controlled wait, durable queue, or error/reject | No drops; requires idempotency and delivery confirmation. |
| Audit logs | Durable buffer or wait; error if cannot preserve | Do not use keep-latest because history is lost. |
| Snapshot telemetry | Keep latest or drop-oldest | Each token describes full state, not a delta. |
| Incremental counters (`increment`) | Wait/durable queue or exact batching | Dropping an increment corrupts totals. |
| UI preview/render | Keep latest | Old results are worthless once new input arrives. |
| Batch processing with strict SLA | Timed wait or error | Requires defined timeouts and retry rules. |

Do not choose a policy solely for throughput. Determine **whether losing a token changes business correctness** and **whether the consumer needs history or only current state**.

## 9. Deadlocks and risks when choosing wait

Waiting when a buffer is full can form a resource dependency cycle. Consider two processes `A` and `B` with two bounded queues:

```mermaid
flowchart LR
    A["Process A"] -->|"Queue A→B full"| Q1["Channel A→B"]
    Q1 --> B["Process B"]
    B -->|"Queue B→A full"| Q2["Channel B→A"]
    Q2 --> A
```

Suppose both processes call `write()` before `read()`. When both queues are full, `A` waits for space in `A→B`, while `B` waits for space in `B→A`. Because neither reaches its read operation to free space, neither can proceed. This is a deadlock caused by bounded buffers and operation ordering.

### Situations prone to deadlock or starvation

- **Blocking within the same thread pool:** all workers block on enqueue while the consumer needs a worker from that same pool.
- **Blocked event loop:** the producer blocks on the event loop, preventing consumer callbacks from running.
- **Bounded queue cycle:** each process holds a resource/queue while waiting for the next resource/queue.
- **Holding locks while waiting:** producer holds a mutex while waiting for capacity; consumer needs that mutex to take tokens.
- **Unbounded retries:** producer immediately retries in a loop, consuming workers and starving the consumer.

### Ways to reduce risk

1. Do not hold locks or long transactions while waiting on a queue.
2. Avoid blocking on event loops and on the sole worker responsible for draining the queue.
3. Analyze producer-consumer cycles, read/write order, and minimum capacities.
4. Use asynchronous backpressure or semaphores/admission control where appropriate.
5. Set explicit timeouts and overload policies; timeouts must lead to observable behavior, never silent drops.
6. When retrying, use bounded backoff and idempotency if side effects exist.

**Waiting is safe when the producer can yield and the consumer still has resources to make progress.** If you cannot prove that, naive waiting can turn overload into deadlock.

## 10. Implementing policies in Java

`BlockingQueue` is a useful abstraction for cross-thread producer-consumer setups. With `ArrayBlockingQueue`, capacity is explicitly bounded. Key operations:

| API | When queue is full |
| --- | --- |
| `put(item)` | Waits until space opens or thread is interrupted. |
| `offer(item)` | Returns `false` immediately without waiting. |
| `offer(item, timeout, unit)` | Waits up to timeout; returns `false` if still full. |
| `add(item)` | Throws `IllegalStateException` if unable to add. |

### Wait, drop-newest, and error

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueOverflowPolicies {
    static void publishWait(BlockingQueue<String> queue, String item)
            throws InterruptedException {
        queue.put(item); // Wait until queue has space.
    }

    static boolean publishDropNewest(BlockingQueue<String> queue, String item) {
        return queue.offer(item); // false: discard newly arriving item.
    }

    static boolean publishWaitWithTimeout(BlockingQueue<String> queue,
                                          String item,
                                          long timeoutMillis)
            throws InterruptedException {
        return queue.offer(item, timeoutMillis, TimeUnit.MILLISECONDS);
    }

    static void publishOrFail(BlockingQueue<String> queue, String item) {
        if (!queue.offer(item)) {
            throw new IllegalStateException("BUFFER_FULL");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);
        queue.add("A");
        queue.add("B");

        System.out.println(publishDropNewest(queue, "C")); // false
        System.out.println(queue); // [A, B]

        System.out.println(queue.take()); // A, frees one slot
        System.out.println(publishDropNewest(queue, "C")); // true
        System.out.println(queue); // [B, C]
    }
}
```

`publishWait` requires an independently running consumer to drain the queue. `publishDropNewest` tells the caller whether the token was accepted; if the caller ignores `false`, data is still lost while the system becomes hard to observe. `publishOrFail` converts overflow into a write failure; the caller must catch and handle it per contract.

### Keep-latest with a single-slot mailbox

A latest-only mailbox holds at most one pending value. `publish()` replaces the old value if the consumer has not taken it yet; `take()` waits when no value is present. All state operations are synchronized:

```java
import java.util.Objects;

public final class LatestMailbox<T> {
    private T latest;
    private boolean available;

    public synchronized void publish(T value) {
        latest = Objects.requireNonNull(value);
        available = true;
        notifyAll();
    }

    public synchronized T take() throws InterruptedException {
        while (!available) {
            wait();
        }
        T result = latest;
        latest = null;
        available = false;
        return result;
    }
}
```

If the producer publishes `A`, then `B`, then `C` before the consumer calls `take()`, the consumer receives `C`. If the consumer takes `A` before `B` arrives, it receives `A`; `B` then becomes the pending value and can still be overwritten. These are **latest pending value** semantics, not a guarantee that the consumer only ever sees the final value of the entire system lifecycle.

### Drop-oldest on a multi-slot queue

To keep the `K` most recent items rather than just a single slot, perform "remove head, append tail" inside a synchronized block:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class RecentBuffer<T> {
    private final int capacity;
    private final Deque<T> queue = new ArrayDeque<>();

    public RecentBuffer(int capacity) {
        if (capacity <= 0) throw new IllegalArgumentException("capacity");
        this.capacity = capacity;
    }

    public synchronized boolean publish(T value) {
        if (value == null) throw new NullPointerException("value");
        if (queue.size() == capacity) {
            queue.removeFirst(); // Drop-oldest.
        }
        queue.addLast(value);
        return true;
    }

    public synchronized T poll() {
        return queue.pollFirst();
    }
}
```

Because checking capacity, removing the old token, and adding the new token all occur inside the same synchronized method, producers/consumers cannot interleave inside that update sequence. This code is a minimal example; production needs shutdown behavior, empty-value handling, interruption support, and metrics tracking dropped tokens.

## 11. Reactive Streams: demand instead of unbounded pushing

In Reactive Streams, the subscriber signals demand via `Subscription.request(n)`. The publisher honors unfulfilled demand and emits at most that many `onNext` signals. This is **cooperative flow control**: downstream states how many items it can accept rather than having the producer push into an infinite queue.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: request(2)
    P-->>S: onNext(A)
    P-->>S: onNext(B)
    Note over P,S: Current demand exhausted
    S->>P: request(1)
    P-->>S: onNext(C)
```

`request(n)` is not like a blocking `put()`: the subscriber emits a demand signal, and the publisher regulates delivery per the protocol. Nor does it guarantee that internal operators lack prefetch or buffers. A pipeline must still verify capacity, concurrency, and overflow policies at every stage.

### Buffer, drop, latest, and error in streams

Reactive Streams libraries may provide operators to buffer, drop, or keep only the latest value. API names and exact semantics vary by library; verify:

- Does it drop **newly arriving** items or evict the **oldest pending** item?
- Does keep-latest apply stream-wide or per key/inner stream?
- When the buffer is full, are metrics/hooks emitted to count dropped items?
- Does an overflow error terminate the subscription or reject only a single emission?
- How much prefetch and internal buffering does each operator maintain?
- Does cancellation release buffers and upstream tasks?

In standard Reactive Streams, `onError` and `onComplete` are terminal subscription signals. If an invalid record must be rejected while the stream continues, represent that failure as **a result value** such as `Accepted<T>`/`Rejected<T>` or use the library's per-element error handling. Do not emit `onError` for every dropped record if the intent is to keep streaming.

### Backpressure does not mean dropping

True backpressure tries to slow upstream or emit only per demand. Drop/keep-latest are **intentional data-loss policies** when keeping every token is impossible or undesirable. Error turns overload into an observable failure. All three options can coexist at different boundaries of one pipeline, provided semantics are documented for consumers.

## 12. Pipeline shutdown, EOS, and remaining buffered data

An overflow policy is not the only policy needed for a queue. When a pipeline stops normally, is cancelled, or fails, waiting tokens must be handled under explicit rules.

| Event | Question to answer |
| --- | --- |
| **Normal end-of-stream** | Should all accepted tokens be drained before signaling completion? |
| **Graceful shutdown** | After stopping new tokens, how long do we wait for consumers to drain the queue? |
| **Drain timeout** | If tokens remain after the deadline, do we durably store, log-and-drop, or error? |
| **Cancellation** | Do we discard pending tokens and propagate cancel upstream? |
| **Terminal error** | Are buffered tokens drained, retained for replay, or discarded per policy? |

For example, an order-processing system typically drains accepted commands before shutdown; a preview-rendering pipeline can discard stale requests once the user leaves the screen. Without clear rules, a queue may hold data with no active consumer reading it, or producers may wait forever because the consumer stopped.

### Do not infer EOS from an empty queue

An empty queue only means **no tokens are currently waiting**. The producer may emit new tokens later. EOS is a distinct signal indicating the source has ended per contract. If using `null` as a sentinel, ensure `null` is never valid data; many Java queues disallow `null` altogether.

## 13. Retries, durability, and data preservation

If a token is rejected because a buffer is full, retrying may be an option, though cause and storage must be clear:

- **Immediate unbounded retries** typically worsen overload as producers spin and burn CPU.
- **Bounded retries with backoff** can help when the consumer is only briefly slow; requires deadlines and a place to hold tokens while waiting.
- **Durable queues/brokers** can persist tokens to disk or external services to absorb longer mismatches, yet still need quotas, retention, disk-full handling, and consumer-lag management.
- **Idempotency/deduplication** is essential if a producer cannot tell whether a prior write succeeded and resends the same event.

A policy cannot be called "lossless" merely because it uses retries. You must know when a token is acknowledged, when the producer may discard its copy, and how crashes between queue write and acknowledgement are handled.

### Admission control

Another option is rejecting work right at the ingress boundary before it enters deep into the graph. For example, an API can return `429 Too Many Requests` or `503 Service Unavailable` per HTTP contracts when limits are reached. This is **admission rejection**, distinct from silently dropping a token already accepted into the pipeline.

Admission control can combine with `Retry-After`, per-tenant quotas, and in-flight request limits. When callers retry, use backoff and jitter so producers do not stampede simultaneously.

## 14. Observing and alerting on overflow

Every policy needs metrics showing whether the system is waiting, dropping data, or rejecting work. Useful metrics:

| Metric | Meaning |
| --- | --- |
| `buffer_occupancy{edge}` | Number of tokens waiting on the edge. |
| `buffer_capacity{edge}` | Configured capacity. |
| `buffer_utilization{edge}` | Occupancy/capacity ratio. |
| `buffer_wait_seconds{edge}` | Time producers wait for capacity. |
| `dropped_records_total{edge,policy}` | Tokens dropped under the policy. |
| `overwritten_records_total{edge}` | Old tokens overwritten by keep-latest. |
| `overflow_errors_total{edge}` | Writes rejected or streams failed due to overflow. |
| `consumer_lag_seconds{edge}` | Delay of waiting data, when suitable timestamps exist. |

Alert when occupancy stays near capacity, wait times climb, drops/errors spike, or consumer lag exceeds SLA. A brief full queue may simply be a burst; a persistently full queue usually indicates insufficient throughput or poor sizing.

Avoid using `eventId`, `userId`, `deviceId`, or token contents as metric labels because cardinality can explode unboundedly. Use bounded edge names, policy names, and standardized reason codes. Use access-controlled logs/traces with retention for investigating specific records.

## 15. Workflow for choosing an overflow policy

Before deciding, answer these questions:

1. **What does a token represent?** Command, historical event, delta, snapshot, or transient value?
2. **Is losing tokens permitted?** If not, rule out drop and keep-latest.
3. **Can the producer pause?** If yes, wait/demand is viable; if no, use durable buffering or admission rejection.
4. **How long can the consumer lag?** Size using burst profiles, queue capacity, and deadlines.
5. **Is waiting safe?** Check event loops, thread pools, locks, and queue cycles.
6. **Under overload, continue or fail-fast?** Define error scope: single write or entire stream.
7. **What ordering is required?** FIFO, latest per key, or out-of-order results allowed?
8. **How do we know the policy is firing?** Count waits/drops/overwrites/errors and track queue depth.

### Quick decision matrix

| Business condition | Starting choice |
| --- | --- |
| Every event must be processed and upstream can pause | Wait/backpressure, with timeouts and resource bounds. |
| Every event must be processed but upstream cannot pause | Durable queue or admission control; error when unable to preserve. |
| Keep already-accepted backlog; new tokens may be dropped | Drop-newest while recording drop counts. |
| Favor fresh data; unprocessed old tokens may be dropped | Drop-oldest. |
| Only need the latest state per entity | Keep-latest/conflation per key. |
| Overflow indicates misconfiguration or disallowed intake | Explicit error/reject. |

This is a starting point. Validate against real workloads, library semantics, and consumer contracts.

## 16. Self-check exercises

**Question 1.** A queue of capacity 3 holds `[A, B, C]`. Under drop-newest when `D` arrives, what remains in the queue?

**Answer:** `D` is rejected; the queue stays `[A, B, C]`.

**Question 2.** From the same state `[A, B, C]`, under drop-oldest when `D` arrives, what remains in the queue?

**Answer:** `A` is evicted and `D` is appended at the end; the queue becomes `[B, C, D]`.

**Question 3.** A UI only needs a device's latest location. Why can keep-latest be better than waiting?

**Answer:** Unrendered old positions quickly lose value; keeping the latest snapshot reduces latency and avoids backlog. This holds only if each token is a complete snapshot, not a sequential delta.

**Question 4.** Producer emits `1200 token/s`, consumer processes `900 token/s`, capacity is `600`, initial occupancy is `150`. How long until the buffer fills assuming steady rates?

**Answer:** `(600 - 150) / (1200 - 900) = 1.5 seconds`.

**Question 5.** Why should you avoid calling `BlockingQueue.put()` on an event-loop thread?

**Answer:** When the queue is full, the event loop blocks and may be unable to execute consumer callbacks required to drain the queue. This causes thread starvation or deadlock. Use async/demand mechanisms or dedicated blocking workers.

**Question 6.** A subscriber calls `request(2)`. Does that mean the publisher will drop every third item?

**Answer:** **No.** `request(2)` signals demand for at most two items under the protocol. The publisher must honor demand; dropping is a separate overflow policy, not the meaning of `request`.

**Question 7.** A payment command was dropped because a queue was full. Can it be retried by creating a new command with a new ID?

**Answer:** No. Keep the same operation identifier/idempotency key to prevent duplicate processing if the previous attempt was actually accepted but its response was lost. Verify delivery status and retry per contract.

## Key takeaways

- **Wait/backpressure** preserves tokens by throttling the producer; ensure the producer can wait safely and the consumer has resources to progress.
- **Drop-newest** discards newly arriving tokens; **drop-oldest** evicts the oldest waiting token to accept the new one.
- **Keep-latest** replaces old pending values with new snapshots; suitable only when the latest state supersedes intermediate states.
- **Error** must explicitly specify whether it rejects one write or terminates the stream; `onError` is terminal in Reactive Streams.
- **Large capacity only absorbs bursts.** If long-term arrival rate exceeds processing rate, backlog still grows.
- **Waiting can cause deadlock/starvation** if it blocks event loops, exhausts workers, or forms bounded-queue cycles.
- **Pipeline shutdown, retries, durable storage, and metrics** are part of the flow-control contract, not afterthoughts.

When a buffer fills, decide based on **which tokens must be preserved, which tokens may be lost, and who is responsible for shedding load**. Once those three facts are explicit on every dataflow edge, overflow becomes predictable, testable, and operable.
