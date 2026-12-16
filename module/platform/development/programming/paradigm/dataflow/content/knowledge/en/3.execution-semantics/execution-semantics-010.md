# Distinguishing No Data Yet, End of Data, and Errors

In **dataflow** programming, a processing node may wait for inputs without having received any elements yet. Yet silence from a source does not reveal whether data **will arrive later**, the source has **completed normally**, or the source has **failed**. These three cases determine whether the node keeps waiting, emits final results, closes the pipeline, or reports an error.

This lesson belongs to the **Execution Semantics** chapter of the **DATAFLOW_PROGRAMMING** module. Accurately understanding input states is foundational to designing pipelines, stream joins, task scheduling, backpressure control, recovery in distributed systems, and implementations using **CompletableFuture** or **Reactive Streams**.

## 1. Three Cases That Look Similar Yet Mean Different Things

Suppose a service reads transactions from an event stream. Over the past 10 seconds, no new transactions arrived. There are at least three possibilities:

1. **No data yet (*not yet available / pending*):** the source is still active and may emit transactions in the future. The receiving node typically waits, continues handling other requests, or applies configured timeout/cancellation policies.
2. **End of data (*normal completion / end-of-stream*):** the source declares no further elements will arrive on this stream. The node can flush buffers, compute final results, and terminate normally.
3. **Error (*failure / error termination*):** the source cannot continue under its normal contract; a failure cause is signaled. The node applies its error policy: propagate, retry, fail over to a backup source, or cancel related work.

| Observable condition | No data yet | End of data | Error |
| --- | --- | --- | --- |
| Meaning | No new element **at the observation moment** | Source completed normally | Source failed |
| Can another element arrive on this subscription? | Yes, if source stays active and demand allows | No | No |
| Needs an explicit signal? | Absence of events is not a completion signal | Yes, e.g., `onComplete` | Yes, e.g., `onError(cause)` |
| Typical action | Wait, grant demand, or monitor timeout | Finalize aggregations, release resources | Record cause, run error handling |
| Can be treated as an empty list? | No | Only if the source **completed without emitting any element** | No |

**Core rule:** "Have not received an element yet" is an observation at the present moment; "completed" and "failed" are conclusions grounded in lifecycle signals or states. You cannot deduce the latter two solely from source silence.

## 2. Data Signals and Termination Signals

For streams capable of emitting multiple elements, picture three primary message types:

- **`DATA(x)`**: receive an element with value `x`.
- **`COMPLETE`**: source ended normally; no more elements will arrive.
- **`ERROR(e)`**: source ended abnormally with cause `e`.

While no further signal has arrived, the node is **waiting**. Waiting is not necessarily an explicit message sent by the source.

```text
Scenario A — Gap, followed by more data
time ───────────────────────────────────────────────>
      DATA(3)       [no signal yet]           DATA(8)   COMPLETE
                     ≠ COMPLETE, ≠ ERROR

Scenario B — Empty source completing normally
time ───────────────────────>
                             COMPLETE
      (zero DATA emitted)

Scenario C — Source fails
time ─────────────────────────>
      DATA(3)      ERROR("connection lost")
      (no further DATA/COMPLETE after ERROR on the same stream)
```

In Reactive Streams semantics, a source that sends a *terminal signal* may not send any further `onNext`, `onComplete`, or `onError` on the same subscription. A source terminates with **one of two** terminal signals: `onComplete` **or** `onError`.

### Simple State Machine

```mermaid
stateDiagram-v2
    [*] --> Active: start stream
    Active --> Active: onNext(value)
    Active --> Active: no new signal yet
    Active --> Completed: onComplete()
    Active --> Failed: onError(error)
    Completed --> [*]
    Failed --> [*]
```

`Active` means the stream **has not received a terminal signal**. It may be emitting elements, temporarily idle, or paused because downstream is not ready. `Completed` and `Failed` are **terminal** states.

Never use `null` in place of a termination signal in Reactive Streams: `onNext(null)` is illegal. In APIs supporting nullable values, a `null` value likewise does not automatically mean end of data; signal encoding must be explicitly defined by the API contract.

## 3. Absence of Data Does Not Mean End of Data

In streaming pipelines, gaps between events can range from milliseconds to hours. For example, a door sensor only emits events when a door opens or closes. Zero events for an hour can be normal operating behavior.

```mermaid
flowchart LR
    A["Sensor source"] --> B["Filter door-open events"]
    B --> C["Log alert"]
```

If node B has not received an event yet, it has nothing to process. Yet it also has no basis to close the stream. In finite pipelines, "reached end of file" is a termination condition; in long-running event pipelines, a source can stay alive continuously with **no expected normal end time**.

Further distinctions:

- **Stream has emitted zero elements:** may still be waiting or may complete empty.
- **Stream emitted some elements then went quiet:** more elements may follow, or it may be experiencing backpressure.
- **Stream emitted `onComplete`:** finished, whether or not elements preceded it.
- **Stream emitted `onError`:** failed, even if valid elements arrived earlier.

### A Timeout Does Not Prove the Source Ended

Suppose downstream waits 30 seconds for a transaction without receiving one. The application may decide to time out. However, **a timeout is an observer-side policy**, not proof that upstream emitted `COMPLETE`. The source might send an item at second 31.

Depending on the API and configuration, a timeout can manifest as an error, a fallback value, subscription cancellation, or a custom result. Do not automatically turn it into an "end of data" signal unless the business contract permits.

## 4. "Empty Stream," "Null/Empty Value," and "Incomplete" Differ

This is a frequent bug source when crossing among list processing, async programming, and streaming.

| Case | Exact meaning |
| --- | --- |
| Returned list `[]` | Computation succeeded with a 0-element list |
| Stream emits `onComplete` without `onNext` | Stream ended normally with **zero elements** |
| Stream emits nothing and no `onComplete` yet | Unknown whether elements will arrive; **cannot conclude empty yet** |
| Future completes with `null` | Future completed normally; concrete result is `null` per API |
| Future not completed yet | No final result yet, even if it might later be `null` |
| Future completes exceptionally | A failed outcome, not an empty value |

For example, a lookup method returns `CompletableFuture<List<Order>>`. If the future completes with `List.of()`, we know the query finished and found no orders. If the future is still pending, we do not yet know what it will return. If the future fails with a connection error, we **must not** interpret that as "no orders exist."

For search operations, clearly separate **"not found"** as a valid business outcome from **"could not query data"** as an operational failure.

## 5. Consequences When Joining Multiple Streams

A stream-combining operator must know **why** an input stopped emitting; otherwise it may wait forever, finish early, or yield incomplete results.

### Positional Pairing with `zip`

Suppose stream A emits `A1, A2`, while stream B emits `B1`. A `zip` operator pairs elements at matching positions.

```text
A: A1 ── A2 ── COMPLETE
B: ── B1 ───── COMPLETE
       │
zip: (A1,B1) ── COMPLETE
```

A second pair cannot form because B has ended with no unpaired items left. If B simply **does not have `B2` yet**, `zip` may still have to wait; once B has **completed with empty buffer**, no further pairing is possible. Exact completion timing can depend on frameworks and buffers, yet semantically no extra pairs can form once a branch is exhausted.

If B emits `ERROR(e)`, pipelines normally signal an error rather than pretending B completed cleanly. Some frameworks allow delayed-error configuration or recovery; verify the operator contract.

### Stream Merging with `merge`

With `merge`, elements from **any branch** can pass through. If A completes normally while B stays active, the merged stream normally continues emitting B's items. It only completes normally when **all required sources finish** and buffered data drains.

```text
A: A1 ── COMPLETE
B: ── B1 ── B2 ── COMPLETE
merge: A1, B1, B2 ── COMPLETE
```

Exact ordering between items from both sources can vary with scheduling; never treat diagram order as a general guarantee. On errors, many `merge` operators use **fail-fast** by default, while delay-error variants defer error signals to process remaining allowed items.

### Other Operators

| Operator | When input temporarily has no data | When input completes normally | When input signals error |
| --- | --- | --- | --- |
| `map` / `filter` | No new items to transform | Propagates completion after remaining items | Typically propagates error |
| `zip(A,B)` | Waits for enough items to pair | Cannot pair more once one source runs out | Typically terminates with error |
| `merge(A,B)` | Can keep taking from remaining sources | Completes only when all sources finish | Per fail-fast/delay-error policy |
| `reduce` on finite stream | Keeps accumulating state | Emits final result per operator contract | Cannot treat partial sum as success by default |
| Keyed `join` | Holds state waiting for match per policy | May release state or close exhausted branch | Triggers error handling and cleanup |
| Time window | Waits for events or trigger | May flush remaining windows per contract | May cancel or run recovery rules |

**Note:** For *event-time* windows, watermarks or triggers can make a window emit results **before the entire source completes**. Watermarks indicate estimated event-time progress, **not `onComplete` of the stream**.

## 6. Reactive Streams Signals: `onNext`, `onComplete`, `onError`

In Reactive Streams, streams are managed through a Publisher–Subscriber interface. Java provides corresponding interfaces in `java.util.concurrent.Flow`.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    Note over P,S: No item yet: stream is still active
    P->>S: onNext(10)
    P->>S: onNext(20)
    alt Normal completion
        P->>S: onComplete()
    else Error termination
        P->>S: onError(cause)
    end
    Note over P,S: No onNext after any terminal signal
```

Distinguish the signal groups:

- **`onSubscribe(subscription)`**: provides subscription control; downstream calls `request(n)` to grant demand or `cancel()` to cancel.
- **`onNext(value)`**: one element emitted; can occur many times, never exceeding granted demand.
- **`onComplete()`**: normal completion, carrying no value.
- **`onError(error)`**: error termination, carrying a cause.

When a subscriber has not called `request(n)` or exhausted demand, **absence of `onNext`** does not prove upstream lacks data. Upstream may have elements ready yet lack permission to push. Terminal signals are not data items and do not require additional subscriber demand to be delivered.

### Java 17 Example: One Completing Stream and One Failing Stream

This example uses `SubmissionPublisher`, a built-in JDK `Flow.Publisher`. `onNext` runs asynchronously; `CountDownLatch` only lets the demo wait for terminal signals to print completely.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamEndVsError {
    static class Printer implements Flow.Subscriber<Integer> {
        private final CountDownLatch terminal = new CountDownLatch(1);

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE); // Demo: unbounded demand.
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("DATA: " + item);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("ERROR: " + error.getMessage());
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("COMPLETE");
            terminal.countDown();
        }

        void awaitTerminal() throws InterruptedException {
            if (!terminal.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Terminal signal not observed");
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        SubmissionPublisher<Integer> normal = new SubmissionPublisher<>();
        Printer normalSubscriber = new Printer();
        normal.subscribe(normalSubscriber);

        // Right after subscribe, neither DATA nor COMPLETE/ERROR has arrived.
        System.out.println("No data yet: stream is still active");
        normal.submit(42);
        normal.close(); // Sends onComplete after submitted items finish.
        normalSubscriber.awaitTerminal();

        SubmissionPublisher<Integer> failed = new SubmissionPublisher<>();
        Printer errorSubscriber = new Printer();
        failed.subscribe(errorSubscriber);
        failed.closeExceptionally(
            new IllegalStateException("Unable to read data source")
        );
        errorSubscriber.awaitTerminal(); // Receives onError instead of onComplete.
    }
}
```

One valid output:

```text
No data yet: stream is still active
DATA: 42
COMPLETE
ERROR: Unable to read data source
```

Calling `close()` ends the source normally; `closeExceptionally(cause)` makes the source fail. To simulate an **empty yet normally completing** stream, create a new publisher, subscribe, and call `close()` without `submit(...)`: the subscriber still receives `onComplete` despite never receiving `onNext`.

In real applications, `request(Long.MAX_VALUE)` suits only small examples or subscribers designed for unbounded intake. For systems at risk of overload, request demand in batches and manage buffer capacity.

## 7. Analogous Semantics in `CompletableFuture`

`CompletableFuture<T>` describes **one final result**, not a multi-element stream. Though different from streaming, it likewise distinguishes:

1. **Incomplete:** no final result yet, `isDone() == false`.
2. **Completed normally:** has a value (including `null` if the API allows).
3. **Completed exceptionally:** has an error cause; `join()` or `get()` throws an exception.
4. **Cancelled:** a distinct lifecycle termination state, generally treated as exceptional completion in the API.

```java
import java.util.concurrent.CompletableFuture;

public class FutureStates {
    static void show(String name, CompletableFuture<?> future) {
        String state;
        if (!future.isDone()) {
            state = "PENDING";
        } else if (future.isCancelled()) {
            state = "CANCELLED";
        } else if (future.isCompletedExceptionally()) {
            state = "FAILED";
        } else {
            state = "COMPLETED";
        }
        System.out.println(name + ": " + state);
    }

    public static void main(String[] args) {
        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletableFuture<String> emptyValue =
            CompletableFuture.completedFuture(null);
        CompletableFuture<String> failed = new CompletableFuture<>();
        failed.completeExceptionally(
            new IllegalStateException("Service unresponsive")
        );

        show("pending", pending);       // PENDING
        show("emptyValue", emptyValue); // COMPLETED
        show("failed", failed);         // FAILED
    }
}
```

Easy-to-miss point: `CompletableFuture.completedFuture(null)` **already has a final result**, whereas `new CompletableFuture<>()` is still incomplete. Do not call `getNow(null)` and conclude the future is unfinished if it returns `null`, since `getNow` returns `null` both when incomplete and when completed normally with `null`. Check state explicitly.

Similarly, `isDone()` returns `true` for success, failure, and cancellation alike. To distinguish **success from error**, also check `isCompletedExceptionally()` and `isCancelled()`, or handle outcomes via `handle`, `whenComplete`, or `exceptionally`.

**Limit of the analogy:** `CompletableFuture` has no multi-event stream `onComplete`. Completing normally with `null` is not an "empty stream" signal unless the application assigns that meaning. Empty streams are modeled more cleanly by a stream **emitting zero items** followed by a completion signal.

### Timeouts and Cancellation Are Not EOF

- `orTimeout(...)` can complete the future exceptionally upon expiration.
- `completeOnTimeout(defaultValue, ...)` can complete normally with a fallback value.
- `cancel(...)` changes lifecycle state to cancelled, not success with an empty list.

These mechanisms define how **the caller stops waiting or gets a replacement result**. They do not prove the external data source has run out of elements; background work may continue without an explicit cancellation mechanism.

## 8. Proper Node Reactions in a Dataflow Graph

Suppose a graph has two independent branches A and B feeding an aggregator node C:

```mermaid
flowchart LR
    A["Read order A"] --> C["Join and compute C"]
    B["Read payment B"] --> C
    C --> D["Save result D"]
```

C needs successful results from **both A and B for the same order key**. When observing branch B:

| Status of B | Sound decision for C |
| --- | --- |
| No payment for waiting key yet, B still open | Wait per timeout/TTL policy; do not assume failure yet |
| B signals completion, no matching payment | Handle missing data per contract: skip, emit partial result, or raise business error |
| B signals connection error | Apply error policy, e.g., retry or fail |
| B has matching payment and other conditions hold | C becomes eligible to compute |

In a **finite task DAG**, a predecessor completing normally and returning an empty list still counts as **completed**; the next node must handle empty values per business logic. In an **infinite stream**, not yet receiving an item from branch B is not a signal that B has completed.

### Zero Results After `filter` Says Nothing About the Source

If a source emits three elements and `filter` drops all three, downstream observes zero `onNext` signals. Yet the source may still be active. Only upon receiving a terminal signal does downstream know whether the stream completed or failed. Avoid inferring upstream status from **how many elements downstream observed**.

## 9. Error Recovery, Terminal Propagation, and Resource Cleanup

To design clean error paths, separate **technical failures** from **business states**:

- **Order not found:** if the query completed validly, represent it as `Optional.empty()`, an empty list, or a business status code.
- **Cannot query due to connection loss:** represent as an error or a result carrying a cause field; never silently convert it to "not found."
- **Finished reading dataset:** emit normal completion per stream contract.
- **No data within threshold:** apply an explicit timeout; decide between error, fallback value, or continued waiting.

Once a stream signals `onError`, that subscription is over. Recovery operators like *switch to fallback source* create or switch to a new source to emit new data; they **do not resurrect the subscription that emitted `onError`**.

In distributed systems, a retry can create duplicate outcomes if a prior attempt executed side effects whose success acknowledgement was lost. When designing recovery, account for request IDs, idempotency, checkpoints, ack policies, and resuming partial data. Never use infinite retries to mask authentication errors or unrecoverable business errors.

Upon receiving a terminal signal, stateful nodes must clean up appropriately: close connections and open resources, free buffers, stop unneeded tasks, and record results/errors for monitoring. Separate **closing resources** from **emitting `onComplete`**: cleanup must also happen on error and cancellation paths.

## 10. Misconceptions That Easily Cause Bugs

| Misconception | Possible system bug | How to avoid |
| --- | --- | --- |
| Silence means EOF | Terminates pipeline before late items arrive | Terminate only on explicit terminal signals/contracts |
| Timeout means empty data | Reports zero transactions when source is merely slow | Separate timeouts from valid empty results |
| No items after `filter` means source finished | Closes early or misses upstream errors | Track `onComplete` and `onError` separately |
| `null` means future has no result yet | Misinterprets a completed future | Inspect `isDone` and completion state |
| `isDone()` means success | Ignores errors or cancellation | Check exceptional state and handle failures |
| All upstreams went quiet so `merge` can finish | Drops late-arriving items | Wait for terminal signals per operator rules |
| Using `onNext(null)` to signal EOF | Violates Reactive Streams contract | Use `onComplete()` |
| Failing to distinguish error and completion in monitoring | Masks outages, undermines data reliability | Count completions, errors, timeouts, and cancellations separately |

## 11. Self-Check

**Question 1.** A source has emitted no elements for 5 minutes, with no `onComplete` or `onError`. May we conclude the stream is empty and finished?

*Answer:* No. The source may still be active, waiting for events, throttled by demand, or temporarily idle. Conclude only based on signals/contracts and configured timeout policies.

**Question 2.** A stream emits `onComplete()` immediately after subscription with zero `onNext` calls. Is this an error or a waiting source?

*Answer:* It is a **normally completing empty stream**. Not an error, and no further data will arrive on that subscription.

**Question 3.** A future has `isDone() == true`, yet `join()` throws `CompletionException`. Is it pending, succeeded, or failed?

*Answer:* The future completed **exceptionally**. `isDone()` only confirms waiting has ended, not success.

**Question 4.** In `zip(A, B)`, A has produced three elements while B has produced two and has not finished yet. When can the third pair appear? What if B completes normally after two elements?

*Answer:* Once B produces its third element, the new pair can form. If B completes with no unpaired items left, the third pair can never appear; `zip` completes per operator contract.

**Question 5.** Downstream runs out of demand and receives no `onNext`. What does this tell us about upstream?

*Answer:* From receiving no elements alone, we do not know whether upstream has data ready. Inspect backpressure and terminal signals; do not assume upstream ran out of data.

## Key Takeaways

**No data yet** is a waiting state or an observation that no new item has appeared yet. **End of data** is normal source completion, and **error** is abnormal source termination with a cause. All three must be represented, propagated, and handled distinctly. In Reactive Streams, `onNext` carries data while `onComplete`/`onError` convey the two termination paths; in `CompletableFuture`, distinguish pending, normally completed, exceptionally completed, and cancelled futures.

When building dataflow pipelines, always define which signal proves **completion**, which cases are merely **temporarily no data**, and which policy handles **errors, timeouts, and cancellation**. Distinguishing these semantics enables join nodes, schedulers, and backpressure to coordinate accurately, preventing data loss and system hangs.
