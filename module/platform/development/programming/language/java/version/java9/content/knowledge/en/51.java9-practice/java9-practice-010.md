# Building Backpressure-Controlled Data Streams with Asynchronous Completion (Java 9+)

## 1. Practical Problem and Objectives

A service receives a stream of records from an event source, sequential file reader, or API, and processes them asynchronously. If the producer emits faster than workers can process, queues can grow unboundedly and create memory pressure. Conversely, forcing the producer to block synchronously after every step wastes throughput and resources.

Starting in **Java 9**, the JDK provides the `java.util.concurrent.Flow` API, aligned with the Reactive Streams model, allowing consumers to signal **their capacity for more items (demand)**. `SubmissionPublisher` is a built-in buffered publisher backed by an executor; `CompletableFuture` represents the **final result or failure of the entire asynchronous pipeline**.

A sound design must satisfy all of these at once:

- Emit multiple items while preserving order per subscription.
- Prevent downstream from receiving more items when processing capacity is full.
- Execute item processing on a worker executor without blocking signal callbacks.
- Never signal overall completion to the caller while the final worker task is still running.
- Propagate failures and cancellation cleanly without hanging forever on an event that will never arrive.
- Shut down publishers, subscriptions, and executors cleanly according to application lifecycle.

Architecture diagram:

```text
                             request(1)
                                 ▲
                                 │
Data ────► SubmissionPublisher ──┼──► Flow.Subscriber
             submit()            │       │
             (buffered)          │       │ onNext(item)
                                 │       ▼
                                 └── CompletableFuture.runAsync(...)
                                           │
                                      Worker Executor
                                           │
                                    processing finishes
                                           │
                                     request next item
                                           │
Publisher.close() → Subscriber.onComplete() │
                        │                   │
                        └── await last task ┘
                                    ▼
                         CompletableFuture<List<T>>
                                    │
                            thenApply / handle
                                    ▼
                           Result or failure
```

**Core distinction:** `Flow` coordinates **multiple signals and backpressure**, whereas `CompletableFuture` represents **the single terminal result of a computation**. The two do not wire themselves together automatically: the subscriber itself must complete the future at the right moment.

## 2. The Four Types in Flow and the Callback Contract

Standard components of `java.util.concurrent.Flow`:

| Component | Responsibility |
|---|---|
| `Flow.Publisher<T>` | Accepts registrations via `subscribe(Subscriber)` and emits items and terminal signals |
| `Flow.Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, and `onComplete` |
| `Flow.Subscription` | Link between publisher and one subscriber; exposes `request(long n)` and `cancel()` |
| `Flow.Processor<T,R>` | Acts as both subscriber and publisher, useful for intermediate transformation stages |

Typical lifecycle on a single subscription:

```text
publisher.subscribe(subscriber)
             |
             v
subscriber.onSubscribe(subscription)
             |
       subscription.request(1)
             |
             v
         onNext(item1)
             |
       item1 processing finishes
             |
       subscription.request(1)
             |
             v
         onNext(item2)
             |
             ...
             |
       +-----+------+
       |            |
  onComplete()   onError(error)
    normal        failure
```

Callbacks for a single subscriber are invoked **sequentially in strict signal order**, though not necessarily always on the same thread. `onSubscribe` precedes all other signals; `onError` and `onComplete` are **mutually exclusive terminal signals**, never consecutive steps.

### Demand: what does request(n) actually mean?

`subscription.request(n)` adds permission to receive **up to `n` more `onNext` signals**—it does not command the publisher to produce `n` items immediately:

- `request(1)`: authorizes one more item.
- `request(5)`: authorizes up to five more items on that subscription.
- `request(Long.MAX_VALUE)`: effectively unbounded demand on most implementations; avoid by default when downstream capacity is finite.
- `request(0)` or negative values: **protocol violation**, causing the subscriber to receive `onError(IllegalArgumentException)`.

`cancel()` only requests stopping delivery to that subscription on a *best-effort* basis. Already-dispatched tasks may still be running, and a canceled subscription is **not guaranteed** to receive `onComplete` or `onError`. Therefore, if your application cancels explicitly, resolve the terminal future directly rather than waiting forever for `onComplete`.

**Backpressure does not automatically bound every queue.** It throttles how many items enter `onNext`, while the publisher may buffer items upstream and the application may enqueue worker tasks downstream. Calling `request(1)` immediately inside `onNext` right after scheduling `runAsync`—before the task finishes—can still build up an unbounded worker queue. Our design requests the next item **only after processing actually finishes**.

## 3. SubmissionPublisher: A Built-In Publisher with Executor and Buffer

`SubmissionPublisher<T>` is a `Flow.Publisher<T>` implementation introduced in Java 9, well suited for demonstrations and lightweight in-process pipelines.

Creating a publisher with an explicit executor:

```java
ExecutorService signals = Executors.newSingleThreadExecutor();
SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(signals, 2);
```

This is a **code snippet** requiring imports from `java.util.concurrent` and proper lifecycle cleanup for both publisher and executor. Argument `2` requests a per-subscription buffer capacity of 2; actual internal buffer capacity may be rounded up (e.g., to a power of two). Inspect `getMaxBufferCapacity()` to see the active capacity reported by the publisher.

### submit vs. offer

| Method | When Buffer Is Full | Return Value Meaning |
|---|---|---|
| `submit(item)` | May **block the caller** waiting for space (uninterruptibly per API spec) | Estimated maximum lag across subscribers, **not a processing ack** |
| `offer(item, onDrop)` | Does not block waiting for space; may invoke drop handler and retry once | Negative value indicates an unsuccessful delivery attempt to a subscriber |
| `offer(item, timeout, unit, onDrop)` | Waits up to the timeout before invoking drop handling on failure | Delivery status, **not business completion** |

Both `submit` and `offer` reject `null` items. Once `close()` is called, no further items may be submitted. When buffers fill up, **slow subscribers** exert backpressure on the publisher, slowing submission even though the producer thread doesn't execute downstream logic directly.

Example:

```java
int lagEstimate = publisher.submit(42);
```

This is a **snippet**. Never assert `lagEstimate == 0` or `== 1` to infer whether workers finished an item; the value depends on asynchronous scheduling and serves monitoring only. If no subscribers are registered at submission time, `SubmissionPublisher` drops the item instead of holding it for future subscribers.

With `offer`, if data is mandatory, **never silently ignore** drops. Returning `true` from `onDrop` triggers only one retry attempt without guaranteeing delivery. Reliable persistence/replay after crashes requires durable storage and retry mechanisms at the proper architectural layer.

### close and closeExceptionally

- `publisher.close()`: rejects new submissions and asynchronously schedules `onComplete` for current subscribers.
- `publisher.closeExceptionally(error)`: closes with failure and delivers `onError(error)`.
- **`close()` returning does not mean all `onComplete` callbacks have finished.** To await downstream completion, wait on a terminal future managed by the subscriber.

## 4. CompletableFuture: Bridging Many Items to One Final Result

`CompletableFuture<T>` extends `Future` and implements `CompletionStage`. It can be completed with a value or an exception **at most once**. In this practice, the subscriber exposes:

```java
CompletableFuture<List<Integer>> finished =
        new CompletableFuture<>();
```

This is a snippet; on success, the future completes with the **list of all processed results**. On unrecoverable failure, it completes exceptionally.

| API | Role |
|---|---|
| `complete(value)` | Completes normally; succeeds only if not yet completed |
| `completeExceptionally(error)` | Completes with an exception |
| `thenApply(fn)` | Transforms the value once the prior stage succeeds |
| `thenApplyAsync(fn, executor)` | Runs the dependent action on a specified executor |
| `thenCompose(fn)` | Chains another `CompletionStage` without nested futures |
| `whenComplete((value,error) -> ...)` | Observes value or error without converting failure into success |
| `handle((value,error) -> result)` | Maps either outcome (success or failure) to a new stage result |
| `exceptionally(error -> fallback)` | Recovers from a failure with a fallback value |
| `orTimeout(timeout, unit)` | Completes the future exceptionally with `TimeoutException` if still incomplete after deadline |
| `CompletableFuture.allOf(f1, f2, ...)` | Awaits multiple futures; any child failure propagates to the combined stage |
| `join()` and `get()` | Blocks caller until completion; differs in exception wrapping |

For stages **without an `Async` suffix**, dependent callbacks may run on whichever thread completed the prior stage or the thread registering the callback. Avoid placing blocking I/O inside non-async callbacks assuming they run off-thread. When execution thread matters, use `...Async(..., executor)`.

A future completes only when **application-defined completion rules** are met; it knows nothing about Flow lifecycles automatically. Failures from `onError` or worker tasks must explicitly invoke `completeExceptionally`. When a future times out, underlying workers and publishers **are not canceled automatically**.

## 5. Safe Composition Pattern: Requesting Again Only After the Async Task Finishes

Execution flow in our example:

1. `onSubscribe` stores the `Flow.Subscription` and calls `request(1)`.
2. `onNext(item)` schedules `CompletableFuture.runAsync(...)` on the worker executor to transform the item.
3. The task's `whenComplete` callback calls `request(1)` **only if processing succeeded**.
4. If the worker throws, `whenComplete` cancels the subscription and calls `finished.completeExceptionally(error)`.
5. On `onComplete`, the subscriber **awaits the last in-flight stage** (`inFlight`) before calling `finished.complete(result)`.
6. On `onError`, the subscriber calls `finished.completeExceptionally(error)`.

Step 5 is critical. `onNext` returns as soon as it **schedules the task**, before processing completes; the publisher can deliver `onComplete` as soon as the final item has passed through Flow. Completing `finished` immediately inside `onComplete` risks returning a truncated result list missing the last item.

```text
Signal Executor                     Worker Executor          Future
         |                                |                    |
         | onNext(5)                      |                    |
         |  -> runAsync(item=5) --------->| processing         |
         | return                         |                    |
         | onComplete()                   |                    |
         |  -> inFlight.whenComplete(...) |                    |
         |                                | finishes item=5    |
         |                                +---- callback ------> complete(list)
         |                                                    |
         |                                             thenApply(sum)
```

With **one item in flight at a time**, tracking a single `inFlight` stage suffices because the subscriber requests the next item only after the current task succeeds. If you raise demand to process **multiple items concurrently**, waiting only on the last stage is **not enough**: you must track all active stages or a synchronized pending counter, plus handle output ordering.

## 6. Complete Java 17+ Program: Backpressure with Asynchronous Completion

The program below:

- Emits integers `1, 2, 3, 4, 5` in order.
- Schedules doubling each item on a worker executor inside `onNext`.
- Requests `1` more item only after the current item completes.
- Once the publisher closes normally, waits for the final worker task before completing the summary future and computing the sum.
- Uses zero `Thread.sleep` calls; stdout is completely deterministic regardless of thread speed.

**File `ControlledFlowDemo.java`:**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ControlledFlowDemo {
    private static final class BatchSubscriber
            implements Flow.Subscriber<Integer> {
        private final Executor worker;
        private final List<Integer> values = new ArrayList<>();

        final CompletableFuture<List<Integer>> finished =
                new CompletableFuture<>();

        private Flow.Subscription subscription;
        private CompletableFuture<Void> inFlight =
                CompletableFuture.completedFuture(null);

        BatchSubscriber(Executor worker) {
            this.worker = worker;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            inFlight = CompletableFuture.runAsync(
                    () -> values.add(item * 2), worker
            ).whenComplete((ignored, error) -> {
                if (error != null) {
                    subscription.cancel();
                    finished.completeExceptionally(error);
                } else {
                    subscription.request(1);
                }
            });
        }

        @Override
        public void onError(Throwable error) {
            finished.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            inFlight.whenComplete((ignored, error) -> {
                if (error != null) {
                    finished.completeExceptionally(error);
                } else {
                    finished.complete(List.copyOf(values));
                }
            });
        }
    }

    public static void main(String[] args) {
        ExecutorService signals = Executors.newSingleThreadExecutor();
        ExecutorService worker = Executors.newSingleThreadExecutor();

        try {
            BatchSubscriber subscriber = new BatchSubscriber(worker);
            try (SubmissionPublisher<Integer> publisher =
                    new SubmissionPublisher<>(signals, 2)) {

                publisher.subscribe(subscriber);
                for (int i = 1; i <= 5; i++) {
                    publisher.submit(i);
                }
            }

            List<Integer> result =
                    subscriber.finished.orTimeout(5, TimeUnit.SECONDS).join();

            int sum = result.stream().mapToInt(Integer::intValue).sum();
            System.out.println("received=" + result);
            System.out.println("sum=" + sum);
        } finally {
            signals.shutdown();
            worker.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 ControlledFlowDemo.java
java ControlledFlowDemo
```

**Exact stdout:**

```text
received=[2, 4, 6, 8, 10]
sum=30
```

Compiled with `javac --release 17` on a modern JDK and run **four consecutive times**, producing identical two-line output every time. It relies solely on the JDK—no network, database, or external libraries.

### Key code details to note

**Separate executors:** `signals` delivers Flow callbacks, while `worker` executes transformations. Separating them keeps heavy work off the signal thread and avoids deadlocks where a callback waits on a task queued behind it on the same single-thread executor.

**Throttling at the right point:** `onNext` never calls `request(1)` immediately. Instead, `whenComplete` requests the next item once processing completes. With a single worker and one-at-a-time demand, item processing tasks never overlap.

**Error propagation:** When `runAsync` fails, `whenComplete` sees `error`, cancels the subscription, and completes `finished` exceptionally—regardless of whether more items remain in the publisher.

**Awaiting completion properly:** `publisher.close()` runs automatically via `try-with-resources`, yet does not wait for downstream processing. `finished.orTimeout(...).join()` on the main thread waits for the true end of processing, and `onComplete` never skips the final `inFlight` stage.

**Snapshot:** `List.copyOf(values)` publishes a structurally unmodifiable copy so callers cannot accidentally mutate the subscriber's internal buffer. Because only one worker thread modifies `values` sequentially and `finished` publishes the snapshot after the final stage, no extra list locking is needed here.

**Timeout budget:** 5 seconds merely prevents the demo from hanging indefinitely on error; it is **not a latency guarantee**. `orTimeout` transitions the future on expiration without closing the publisher or executors. Real applications needing hard cancellation must add explicit cancellation policies.

**Lifecycle:** `signals.shutdown()` and `worker.shutdown()` stop executors from accepting new tasks once submitted work finishes. Long-running services also need graceful shutdown, `awaitTermination`, and cleanup on failure or cancellation.

## 7. Analyzing Backpressure and Separating Demand, Buffer, and Lag

Imagine a publisher with a finite buffer and a worker taking noticeable time per item:

```text
Simulated step                     Expected state
--------------------------------------------------------------------
Subscriber calls request(1)        Permits at most 1 more onNext
Producer submits multiple items    Excess items queue in publisher buffer
Buffer reaches capacity            submit may block caller
Worker finishes current item       Callback issues request(1)
Publisher delivers next item       Buffer drains gradually
Publisher closes                   Schedules terminal onComplete
Subscriber future completes        Only after all required workers finish
```

This is a **behavioral trace**, not a strict millisecond timeline or exact buffer-slot guarantee. Thread scheduling, processing latency, and internal publisher mechanics govern exactly when `submit` blocks.

Three **distinct metrics**:

- **Demand:** number of additional `onNext` signals authorized by the subscriber.
- **Buffer:** items accepted by the publisher awaiting delivery to a subscriber.
- **Lag estimate:** approximate count returned by `submit` or publisher telemetry, **not processed-item count**.

Methods like `estimateMinimumDemand()` and `estimateMaximumLag()` exist for **monitoring**, not synchronization. Estimates may go stale immediately after reading. Real flow control rests on `Subscription.request(n)` and the publisher's emission policy.

### Why not always request(Long.MAX_VALUE)?

If a slow consumer requests near-infinite demand, the publisher floods `onNext` rapidly. When each callback pushes tasks onto an executor with an unbounded queue, pending tasks pile up at producer speed, nullifying end-to-end backpressure. Use unbounded demand only when upstream rates or memory are bounded elsewhere.

To run up to `k` tasks concurrently, track a pending counter, request `k` items initially, issue `request(1)` **each time a task finishes**, and wait for all pending tasks before completing the terminal future. Parallel execution also demands thread-safe state and explicit output-ordering logic—never blindly change `request(1)` to `request(k)` in Section 6's subscriber without redesigning concurrency safety.

## 8. Normal Completion, Errors, and Cancellation

| Situation | Flow Signal | Required CompletableFuture Action |
|---|---|---|
| Producer finishes and all workers complete | `onComplete` | `finished.complete(result)` after awaiting last task |
| Publisher fails | `onError(error)` | `finished.completeExceptionally(error)` |
| Worker fails on an item | Subscriber may `cancel()` | `finished.completeExceptionally(error)` |
| Caller cancels explicitly | `cancel()`, terminal callback not guaranteed | Application cancels or completes future exceptionally itself |
| Future times out | No automatic Flow terminal callback | Future completes with `TimeoutException`; underlying resources must be cleaned up separately |

### Producer signals an error

The producer may call:

```java
publisher.closeExceptionally(
        new IllegalStateException("Data source failed"));
```

This is a **snippet** assuming an active `publisher`. The subscriber receives `onError(error)` and forwards it via `finished.completeExceptionally(error)`. Never assume buffered items will necessarily finish processing before the error is delivered.

### Worker signals an error

In Section 6, a failing `runAsync` task fails its stage. `whenComplete` detects `error`, calls `cancel()`, and fails `finished` instead of requesting another item.

Never rely on throwing an exception out of `onNext` as your error-handling strategy: the Flow subscriber contract does not guarantee throwing from callbacks produces the application failure semantics you expect. Always route async worker errors to the terminal future and handle cancellation explicitly.

### Only the first completion takes effect

`CompletableFuture.complete(...)` and `completeExceptionally(...)` return a `boolean` telling whether that call transitioned the future. If timeout, cancellation, and worker error race closely, **whichever completes first wins**; later calls cannot overwrite the terminal state. Never retain a published result list and continue mutating it afterward.

### Cancellation does not guarantee onComplete

After `subscription.cancel()`, Flow allows stopping without sending `onComplete` or `onError`. When application code cancels, call `finished.cancel(false)` or `finished.completeExceptionally(new CancellationException(...))` per your contract. Calling `subscription.cancel()` alone and then blocking on `finished.join()` risks hanging forever.

## 9. Chaining Downstream Work with CompletionStage

Once you have a terminal future, chain downstream transformations via stages instead of spawning threads just to block on `join()`:

Summing after all items are collected:

```java
// SNIPPET: subscriber from Section 6's program.
CompletableFuture<Integer> total = subscriber.finished
        .thenApply(items -> items.stream()
                .mapToInt(Integer::intValue)
                .sum());
```

This snippet assumes `subscriber` exists. If `finished` completed exceptionally, `thenApply` skips the transformation function and `total` inherits the exception.

Distinguish three key completion methods:

```java
// SNIPPET: total is a CompletableFuture<Integer>.
// Observe only; does not convert failure into a normal result.
CompletableFuture<Integer> observed = total.whenComplete(
        (value, error) -> {
            if (error != null) {
                System.err.println("Sum calculation failed");
            }
        });

// Supply a fallback value when upstream failed.
CompletableFuture<Integer> recovered =
        total.exceptionally(error -> 0);

// Map both outcomes into a formatted report string.
CompletableFuture<String> summary = total.handle(
        (value, error) -> error == null
                ? "Sum = " + value
                : "Unable to compute sum");
```

**Never swallow errors accidentally:** `exceptionally` and `handle` can turn a failed stage into a **normally completed** stage. For business logic requiring strict correctness, confirm whether a fallback is valid. `whenComplete` fits logging and observation, though avoid throwing inside it since doing so can replace or alter the propagated exception on dependent stages.

When the next step returns another `CompletionStage<U>`, use `thenCompose(...)` to flatten stages instead of `thenApply(...)` creating nested futures. For multiple independent tasks, `CompletableFuture.allOf(a, b, c)` waits for all of them, yet **returns `CompletableFuture<Void>`**—read each task's result afterward. If any component future fails, the combined future completes exceptionally.

## 10. Avoiding Deadlocks, Overload, and Race Conditions

### Never block a callback on the executor needed to complete the work

Broken pattern:

```java
// ANTI-EXAMPLE; do not copy into applications.
void onNext(Integer item) {
    aFutureThatNeedsThisExecutor.join();
}
```

This is **Java pseudocode**. If a single-threaded executor is executing `onNext` while `aFutureThatNeedsThisExecutor` depends on another task queued on **that exact executor**, `join()` deadlocks immediately.

Section 6 never blocks inside `onNext`. The `main` thread waits on the terminal future while two separate executors deliver signals and run tasks.

### Thread.sleep is not a completion signal

Using `Thread.sleep(1000)` to "assume the subscriber is done" produces flaky tests: fast machines happen to pass while loaded machines fail. Always synchronize on the terminal future or explicit test latches/barriers. Intentional delays in slow-subscriber simulations may demonstrate buffering, yet **must never decide test pass/fail outcomes**.

### Memory safety and ordering under parallel workers

In our demo, one worker updates `values` sequentially and one task runs at a time; `onComplete` waits for `inFlight` before taking `List.copyOf(values)`. Switching to multiple concurrent workers introduces four hazards:

1. Tasks may finish **out of arrival order**.
2. A shared `ArrayList` is not thread-safe for concurrent writes.
3. `onComplete` can arrive while multiple async tasks are still running.
4. A single task failure requires deciding whether to cancel remaining tasks or aggregate errors.

Pick one model explicitly: concurrent execution preserving input order (store by item index and merge afterward) or order-independent aggregation. Use thread-safe collections/queues and await **all** in-flight tasks, not just the latest one.

### Executor and resource management

- Keep callback executors responsive and free of blocking work depending on themselves.
- Size worker executors thoughtfully for CPU vs. I/O workloads; avoid dumping heavy blocking tasks onto an unmonitored common pool.
- Close publishers, stop upstream sources, and cancel subscriptions once data is no longer needed.
- On timeout or cancellation, clean up connections, buffers, and running tasks explicitly; `CompletableFuture.cancel(...)` does not interrupt tasks running inside an executor by itself.
- In long-lived servers, implement graceful shutdown and monitor active threads rather than relying on demo process termination.

## 11. When Does This Architecture Fit?

**Great fit** when you have multi-item streams, need consumer-paced throttling, and want one aggregate completion signal: log/record ingestion, lightweight ETL, in-process event pipelines, batch imports, or bridging legacy APIs into a Flow publisher.

**Does not replace** distributed messaging guarantees: `SubmissionPublisher` is not a durable broker, provides no crash-recovery replay, offers no exactly-once delivery, persists no offsets, and loses buffered items if the process exits.

**Consider simpler tools** for single-shot tasks: `CompletableFuture.supplyAsync(...)` suffices without wrapping everything in `Flow.Publisher`. For complex Reactive Streams topologies (merging, windowing, retries, multi-speed subscribers), a dedicated reactive library offers richer operators—provided you understand its demand and error policies.

Currency note: `Flow` and `SubmissionPublisher` entered the standard library in Java 9 and remain present in current Java SE; `CompletableFuture` continues to evolve. `orTimeout` and `completeOnTimeout` arrived in Java 9, working cleanly on Java 17+. This lesson relies strictly on standard, actively supported JDK APIs.

## 12. Common Errors and Fixes

| Error | Consequence | Fix |
|---|---|---|
| Failing to call `request(n)` | Subscriber receives no `onNext` signals (zero demand) | Request an initial batch inside `onSubscribe` |
| Calling `request(0)` to "pause" | Protocol violation causing `onError(IllegalArgumentException)` | Simply refrain from requesting more; call `cancel()` if done |
| Calling `request(1)` right after `runAsync` | Unbounded worker task backlog | Request the next item inside task completion callback |
| Completing terminal future inside `onComplete` | Last worker task may still be running | Wait for `inFlight` or all active stages |
| Treating `publisher.close()` as downstream finished | `close()` only schedules signals asynchronously | Await the subscriber's terminal future separately |
| Treating `submit`'s return value as processed count | Estimated lag is not a business ack | Track processed results explicitly |
| Ignoring drops from `offer` | Silent data loss when buffers fill | Implement drop/retry policy or durable persistence |
| Blocking `join()` on a single-thread callback executor | Deadlock risk | Use async stages; block only on an independent caller thread |
| Ignoring `onError` | Terminal future may hang forever | Forward error via `completeExceptionally` |
| Calling `cancel()` and waiting on `onComplete` | Cancellation does not guarantee terminal signals | Complete or cancel the terminal future explicitly |
| Timing out the future without stopping tasks | Resource leaks and wasted work | Wire explicit cancellation and lifecycle teardown |
| Raising demand for concurrency without synchronization | Races, corrupted state, scrambled order | Track all in-flight tasks, synchronize storage, await all tasks |
| Passing `request(Long.MAX_VALUE)` everywhere | Defeats backpressure for bounded consumers | Request finite demand matched to capacity |
| Forgetting to close publisher and executors | Non-daemon threads keep JVM alive; resources leak | Close publishers and shut down executors cleanly |

## 13. Extension Exercises and Self-Check Questions

### Hands-on exercises

1. Change `item * 2` to `item * item`, calculate the expected stdout, and re-run. Keep the rule of requesting the next item only after worker completion.
2. Throw `IllegalArgumentException` inside the worker when an item is negative; verify the terminal future fails exceptionally without publishing a partial success list.
3. Vary buffer capacity and add an intentional worker delay to observe `submit` blocking under backpressure; **never** replace future completion checks with arbitrary sleep durations.
4. Attach a second subscriber with lower demand. Investigate how a single slow subscriber can stall a publisher even though each subscription manages its own demand.
5. Design a variant processing up to 4 items concurrently. Track a collection of in-flight futures, issue `request(1)` as each finishes, and complete the terminal future only once every task has completed.

### Questions

1. **How does `Flow` differ from `CompletableFuture`?** `Flow` coordinates **streams of items and demand**; `CompletableFuture` carries **a single result or failure**.
2. **Does `request(1)` automatically restrict execution to one worker task at a time?** Not automatically; you must defer the subsequent `request(1)` until the current task finishes.
3. **What number does `submit` return?** An estimate of subscriber lag, not a count of processed items.
4. **Does `close()` returning guarantee `onComplete` has finished?** No.
5. **Why must `onComplete` wait for `inFlight`?** Because `onNext` may return as soon as the final async task is scheduled, before it finishes.
6. **What should happen to the terminal future when `onError` fires?** Call `completeExceptionally(error)` rather than fabricating a partial success result.
7. **Is `onComplete` guaranteed after `cancel()`?** No.
8. **Does `orTimeout` automatically stop the publisher or workers?** Not automatically.
9. **Why does calling `join()` inside a result-producing executor risk deadlock?** It can block the very thread needed to run the task that completes that future.
10. **If running 4 concurrent workers, can you keep waiting on a single `inFlight` field?** No; you must await all active tasks and synchronize shared mutable state.
11. **In `thenApply`, what happens if the prior stage failed?** The mapping lambda is skipped and the dependent stage carries the failure.
12. **Why not replace `SubmissionPublisher` with `CompletableFuture.supplyAsync` everywhere?** A future models one final value, not multi-item delivery with backpressure demand and terminal signals.

## Applicable APIs and Standards Documentation

- [`Flow` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.html)
- [`Flow.Publisher` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.Publisher.html)
- [`Flow.Subscriber` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html)
- [`Flow.Subscription` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.Subscription.html)
- [`SubmissionPublisher` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html)
- [`CompletableFuture` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [`CompletionStage` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [JEP 266 — More Concurrency Updates (Java 9)](https://openjdk.org/jeps/266)
- [Reactive Streams specification](https://www.reactive-streams.org/)
