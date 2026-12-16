# Semantics of Data, Errors, Cancellation, and Channel Closing

## 1. Four Event Types That Determine Whether a Pipeline Runs Correctly

In **Dataflow Programming**, tasks connected by dependency relationships are represented on a graph. An edge can carry a value, represent an asynchronous result, or transport multiple elements in a stream. When designing a pipeline, what matters is not only "which value goes to the next node," but also "what happens when no more values remain, when a step fails, or when the receiver no longer wants to continue processing."

We must distinguish four event groups:

| Event | Contract-level meaning | Example |
|---|---|---|
| **Data / value** | A valid element or result is available to process | `Price(orderId=O-12, amount=120000)` |
| **Error / failure** | Cannot complete normally under the current contract | Inventory service timeout; payload parse failure |
| **Cancellation** | One party requests stopping work or stopping intake of more data | User closes page; subscriber calls `cancel()` |
| **Completion / channel close** | Source declares no more new data will arrive on that channel | Finished reading file; publisher emits `onComplete()` |

These events **are not always the same object type in code**. In Reactive Streams, data normally arrives via `onNext`, while `onError` and `onComplete` are terminal signals of a subscription. Cancellation is an action sent up to `Subscription`, not a mandatory terminal signal sent down from the publisher. With `CompletableFuture`, a task can complete with a value, complete exceptionally, or be cancelled; there is no multi-element "channel" to close like a stream.

After completing this lesson, you should be able to describe behavior from when data enters the graph until every required branch finishes, including error, timeout, cancellation, and source-closing cases. This forms the foundation for joining streams, managing backpressure, and building resilient distributed tasks.

## 2. Placing a Contract on Every Edge of the Graph

Suppose a system processes quote requests:

```mermaid
flowchart LR
    I[Order request] --> V[Validate]
    V --> P[Fetch price]
    V --> S[Fetch stock]
    P --> J[Join by orderId]
    S --> J
    J --> C[Calculate quote]
    C --> O[Persist result]
```

For the graph to execute safely, each edge needs a minimal contract:

1. **Data type:** does the edge carry `Order`, `Price`, `Stock`, or `Quote`? Are missing values or `null` permitted?
2. **Correlation relationship:** by which `orderId`, version, or time window are `Price` and `Stock` matched?
3. **Cardinality and order:** is this a single result or multiple elements; is ordering guaranteed?
4. **Error rules:** does an error stop the whole pipeline, stop only one branch, or turn into a structured business result?
5. **Cancellation rules:** who can cancel, how far does cancellation propagate, and which resources must be released?
6. **Completion rules:** when does the channel close, must pending data drain, and is durable write confirmation needed?

For example, if `Fetch stock` fails, `Calculate quote` must not substitute `0` for stock and emit a quote as if data were valid. Meanwhile, when `Stock(O-12)` has not arrived yet, `Join` is still **waiting for data**; that is not necessarily an error. Every system must define when waiting turns into a timeout.

### 2.1. Data Plane and Control Plane in the Same Graph

A helpful way to read a pipeline is separating **payloads** from **lifecycle control signals**:

```text
Data:      onNext(Price) ---> transform ---> onNext(Quote)
Control:   request(n), cancel(), onError(error), onComplete()
```

This is a conceptual lens, not an assertion that every framework builds two separate networks. `onError` can be turned into data like `Result`, yet that is an **application decision**. Conversely, a data object with attribute `status="ERROR"` remains just a data item unless the protocol emits a failure termination signal.

## 3. Data Semantics: Value, Timing, Ordering, and Ownership

### 3.1. Arriving Data Does Not Mean the Node Has Executed

Consider a `Join` node needing both `Price(k)` and `Stock(k)`:

```text
T0: Price(O-12) arrives           -> store/wait for Stock(O-12)
T1: Stock(O-13) arrives           -> store/wait for Price(O-13)
T2: Stock(O-12) arrives           -> Join(O-12) ready
T3: Price(O-13) arrives           -> Join(O-13) ready
```

The node is only permitted to emit `Quote(O-12)` after receiving **all elements sharing the key**. Becoming ready also differs from immediate execution by the scheduler: a task may sit in a queue due to worker limits or insufficient downstream capacity. If a channel closes while `Price(O-99)` still lacks `Stock(O-99)`, handling the incomplete record needs an explicit contract: fail, emit an "incomplete" result, expire, or discard with logging.

### 3.2. Never Implicitly Assume Once-Only Execution or Global Order

| Property | What can you rely on? | What should you not assume? |
|---|---|---|
| Element ordering | Channel/operator contract and key/partition scope | All independent sources share one global order |
| Duplicates | Design-level idempotency/deduplication | Every `onNext` corresponds to a unique transaction |
| Shared data | Immutable values or ownership/synchronization management | Multiple threads can mutate an object without races |
| Missing values | `Optional`, `Result`, distinct event types, or timeout rules | `null` always means "channel closed" |
| Acknowledgement | Specific channel or storage commit/ack | Callback running means data was durably persisted |

In an asynchronous pipeline, prefer passing **immutable values** to reduce bugs where concurrent firings touch mutating data. If shared state exists, clearly define who can update it, synchronization level, and ordering scope. Data from multiple partitions may execute concurrently, even if each partition keeps its own order.

### 3.3. A Node Can Emit 0, 1, or Many Elements

- `map(x)` usually produces one element per valid element.
- `filter(x)` may produce zero elements when the predicate is false.
- `flatMap(x)` may produce multiple elements; ordering across async branches depends on the operator.
- `aggregate(x)` may only update state until an emission condition is reached.
- An unsuccessful operation may emit an **error signal** instead of valid data.

Thus, **emitting no elements** does not equal **closing the channel**. `filter` skipping an item is not `onComplete`; a window lacking enough data keeps waiting; an unbounded source may never proactively terminate.

## 4. Error Semantics: Error Items and Error Signals Are Two Different Choices

Errors can occur at any node: parse failure, I/O failure, invalid data, timeout, overload, code bugs, or output emission failure. Two common modeling patterns exist:

**Errors terminate the computation or stream:** `CompletableFuture` completes exceptionally; a Reactive Streams subscription receives `onError`. The receiver stops processing subsequent elements on an errored subscription.

**Errors are lifted into the data domain:** each element takes the form `Success(value)` or `Failure(reason)`; the pipeline continues processing subsequent elements. This suits business errors or independent record processing when the application explicitly specifies tolerable errors.

```text
Terminal error model:
  record A -> transform -> onNext(A')
  record B -> transform -> onError(B failed) -> stream stops

Error-as-data model:
  record A -> Success(A')
  record B -> Failure(validation)
  record C -> Success(C')       -> stream continues
```

For example, a 10,000-line file may let a bad line become `ValidationFailure(lineNo, cause)` for a final error summary. Yet when the database connection drops and no further data can be fetched, emitting a terminal error describes the situation far more accurately than fabricating bogus records.

### 4.1. Classifying Errors to Choose Appropriate Policies

| Error type | Example | Often sensible response |
|---|---|---|
| Expected business failure | Order lacks sufficient inventory | Return structured business outcome; do not auto-retry |
| Single-record data error | JSON missing a field in a batch | Quarantine/dead-letter record, continue if policy allows |
| Transient dependency failure | HTTP 503, brief disconnect | Bounded retries, backoff, deadline, idempotency |
| Programming bug | `NullPointerException`, violated invariant | Fail and observe; never mask with default values |
| Overload | Full queue or concurrency limit hit | Throttle, reject with explicit signal, or controlled retry |
| Timeout | Upstream fails to reply on time | End request/branch at deadline; clean up resources |

A fallback value is valid only if business rules **accept** it: for example, the latest cached price may suit displaying an estimate, but must not be used for billing if policy requires current pricing. Record clearly that the result came from a fallback.

### 4.2. Error Propagation Across Fan-in and Fan-out

```mermaid
flowchart TD
    A[Validated order] --> P[Fetch price]
    A --> S[Fetch stock]
    P --> J[Join]
    S --> J
    J --> C[Calculate]
    S -. Failure .-> E[Failure policy]
    E -. Propagate .-> X[Request fails]
    E -. Optional policy .-> F[Explicit fallback]
```

When `Fetch stock` fails, `Join` cannot compute with the required input set. Policy may fail the whole request, turn the error into a custom result, or run a pre-designed fallback. If the `Fetch price` branch is still running, decide whether to let it finish, request cancellation, or use its result elsewhere. **One failing branch does not automatically ensure all parallel branches halt immediately.**

In `CompletableFuture`, `thenCombine` invokes the combiner only when both results complete normally; if one branch fails, the dependent result completes exceptionally. Yet do not assume every fan-in variant is **fail-fast** at the exact instant of the first error. `allOf` reports after all constituent futures finish; implementing early cancellation requires explicit policy and management of still-running tasks.

If both branches fail, a framework might surface only one primary error or wrap multiple errors into a composite exception. Preserve correlation IDs and per-stage logs rather than relying on the "first observed error" as the sole root cause.

## 5. Cancellation Semantics: Requesting Work Stop, Not Rewinding Time

**Cancellation** usually starts from the party that no longer needs the result: an HTTP client disconnects, a user cancels a job, downstream closes, or the overall request expires. Cancellation is a **lifecycle control decision**; it does not inherently possess the ability to undo effects that already happened.

Consider possible cancellation points:

| Point in time | Feasible action | What to verify |
|---|---|---|
| Before inputs are complete | Clear pending state, free buffers | Were already-received items dropped unexpectedly? |
| Waiting in scheduler | Remove task from queue if runtime supports it | Did the task concurrently begin running? |
| CPU computing | Cooperatively check cancel flag or interrupt if API supports | Are there non-interruptible compute segments? |
| Executing I/O | Send cancel/close signal via I/O client | Does cancelling the future actually stop the socket/DB call? |
| Side effect already executed | Needs compensation or idempotency/transaction design | Money/records may be saved even though caller sees "cancelled" |
| Partial outputs emitted | Stop subsequent outputs once cancel takes effect | Were prior outputs already consumed/accepted? |

### 5.1. Cancellation and Timeout Are Not Equivalent

A timeout is a **deadline condition**: after an interval or at a deadline, the system decides the request is no longer valid. Cancellation is the **action** asking to stop processing. A timeout can trigger cancellation, yet if the I/O client lacks support or side effects already committed, underlying work may still continue.

With Java `CompletableFuture`:

- `cancel(boolean mayInterruptIfRunning)` completes the future with `CancellationException` if cancellation succeeds. In `CompletableFuture`'s implementation, the `mayInterruptIfRunning` argument **does not interrupt the thread running the task**.
- `orTimeout(duration, unit)` completes the future exceptionally with `TimeoutException` if unfinished by the deadline; it **does not automatically cancel already-started I/O**.
- Cancelling a downstream future does not guarantee cancelling upstream tasks, sibling branches, or HTTP/database calls. Design explicit propagation and resource ownership.

In `Flow`, a subscriber calls `Subscription.cancel()` to signal it wants no more data from that subscription. This is **not** a requirement for the publisher to emit `onComplete` or `onError`; some already-running callbacks might finish due to races. Treat cancellation as semantically idempotent and prepare for late cancel signals.

### 5.2. Cancelling One Fan-out Branch Does Not Cancel a Shared Source

```text
                    -> Fraud-check subscriber [cancel]
Order event source -+
                    -> Audit subscriber       [still active]
```

If a source is shared across multiple branches, one branch unsubscribing need not stop the source or disrupt remaining branches. Source termination rules must follow **ownership**: when zero subscribers remain, when the parent request cancels, when the source exhausts data, or on global failure? Mis-scoped cancellation can starve other consumers of data.

## 6. Channel Closing Semantics: EOF, Completion, and Error Termination

For **finite streams**, a source can signal that it has finished emitting. That is a control event separate from the final data element. In Reactive Streams, after a subscriber registers, a formally valid signal sequence is typically:

```text
onSubscribe(subscription)
onNext(item-1)
onNext(item-2)
...
onComplete()                 // normal completion
```

Or:

```text
onSubscribe(subscription)
onNext(item-1)
...
onError(cause)               // abnormal termination
```

`onComplete` and `onError` are **mutually exclusive terminal signals for a subscription**. After a terminal signal, no further `onNext`, `onComplete`, or `onError` may be emitted to that subscriber. A subscriber can receive `onComplete` even without receiving any elements. In Reactive Streams, terminal signals do not require a fresh `request(n)` to be delivered.

```mermaid
stateDiagram-v2
    [*] --> OPEN: onSubscribe
    OPEN --> OPEN: onNext when demand exists
    OPEN --> COMPLETED: onComplete
    OPEN --> ERRORED: onError
    OPEN --> CANCELLED: subscriber cancel
    COMPLETED --> [*]
    ERRORED --> [*]
    CANCELLED --> [*]
```

This diagram views **a single subscription boundary**. It simplifies active callbacks and races between cancel and terminal signals. Specifically, `CANCELLED` is a receiver-requested state, **not a third terminal signal** in the `onNext`/`onError`/`onComplete` protocol.

### 6.1. "Closed to New Input" and "Finished Processing" Are Two Distinct Milestones

Many systems have at least three moments:

```text
Producer stops accepting new items
        |
        v
Queue/buffer drains (pending data processed according to policy)
        |
        v
Downstream observes normal completion
```

For **graceful shutdown**, stop accepting new inputs, process/confirm pending items within a deadline, and only then emit completion downstream. Yet not every `close()` API automatically runs a full drain plus durable commit. Only the specific API contract tells you for sure. An `onNext` callback executing **does not guarantee** data was committed to the database or acknowledged by a broker.

When a system terminates forcibly or via `closeExceptionally`, buffered data may not be delivered downstream. If the application requires zero data loss, use durable storage, checkpoints/acks, and recovery strategies rather than relying solely on in-memory object closure.

### 6.2. Channel Closing Differs from Cancellation and Sentinel Values

| Mechanism | Who usually initiates? | What downstream infers | Notes |
|---|---|---|---|
| `onComplete` | Publisher | No new elements remain; normal end | Subscription terminal |
| `onError` | Publisher/runtime | Abnormal end with cause | Subscription terminal |
| `Subscription.cancel()` | Subscriber | Requests stopping intake/releasing linked source | Need not generate terminal callbacks |
| Closing a specific file/stream/queue | Resource owner | Depends on API contract | May involve drain, EOF, or error |
| Sentinel, e.g., `END_MARKER` | Application-layer producer | A **value** meaning end by convention | Must avoid colliding with real data; not a protocol terminal |

In long-lived message broker protocols, never equate **finishing one data batch** with **closing the entire topic/queue**. A consumer can pause or stop pulling messages while broker data persists. If business logic needs "batch finished," send an explicitly typed and keyed control event or manage batch boundaries at the processing layer.

## 7. Signal Contract of Java Reactive Streams (`Flow`)

Java provides `java.util.concurrent.Flow.Publisher`, `Subscriber`, `Subscription`, and `Processor`. For each subscription, key rules are:

1. Subscriber receives `onSubscribe(subscription)` before element or terminal signals; the contract specifies `onSubscribe` once per subscription.
2. Subscriber requests demand via `request(n)` with `n > 0`. Publisher must not emit more `onNext` items than total unfulfilled demand; sending `request(0)` or negative values violates the protocol and must be errored per contract.
3. `onNext(item)` carries **data**. In Flow/Reactive Streams, `item` must never be `null`; to represent missing values, use explicit data types.
4. `onError(throwable)` and `onComplete()` are terminal signals. Within a single subscription, signal callbacks must be serialized: signals must never overlap concurrently on the same subscriber.
5. `cancel()` is a subscriber control action; never expect the publisher to emit `onComplete` solely because it was cancelled.
6. Publishers may hold buffers or use executors; demand caps delivery to the subscriber yet **cannot directly halt an external source** if that source lacks throttling support.

### 7.1. Runnable Java 17 Example: Complete, Error, and Cancel

The program below uses JDK's `SubmissionPublisher<Integer>`, illustrating three termination paths separately. `done` lets `main` wait to observe the corresponding signal; in the cancel branch, the subscriber counts down the latch itself because it **does not wait** for `onComplete`/`onError` after `cancel()`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowTerminationDemo {
    enum Mode { COMPLETE, ERROR, CANCEL }

    static void run(Mode mode) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher = new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;
                private int seen;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1); // Initially request only one item.
                }

                @Override
                public void onNext(Integer value) {
                    System.out.println(mode + " data: " + value);
                    seen++;

                    if (mode == Mode.CANCEL && seen == 2) {
                        subscription.cancel();
                        System.out.println(mode + " subscriber cancelled");
                        done.countDown(); // Cancel requires no terminal callback.
                    } else {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable failure) {
                    System.out.println(mode + " error: " + failure.getMessage());
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println(mode + " complete");
                    done.countDown();
                }
            });

            for (int i = 1; i <= 4; i++) {
                publisher.submit(i);
            }

            if (mode == Mode.ERROR) {
                publisher.closeExceptionally(
                    new IllegalStateException("Source unavailable"));
            } else {
                publisher.close(); // Signal normal completion to active subscribers.
            }

            if (!done.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out awaiting observation");
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        run(Mode.COMPLETE);
        run(Mode.ERROR);
        run(Mode.CANCEL);
    }
}
```

Save as `FlowTerminationDemo.java`, compile `javac FlowTerminationDemo.java`, and run `java FlowTerminationDemo`. With `COMPLETE`, expect emitted items followed by `complete`. With `ERROR`, we receive `error` and **do not receive** `complete`; `closeExceptionally` may prevent buffered items from being fully delivered. With `CANCEL`, after two elements, the subscriber cancels; there is no requirement forcing the publisher to invoke terminal callbacks on a cancelled subscriber. This demonstrates signal behavior, not proof that the system prevents data loss on abrupt termination.

Element order on a single subscription is protected by the publisher's emission and delivery contract, yet **callback timing** remains governed by executors and run schedules. A different publisher, multi-source combinator, or distributed system may apply different ordering and buffering policies.

## 8. The Same Concerns in `CompletableFuture`

`CompletableFuture<T>` has no multi-element stream. It has **one terminal outcome** falling into one of three categories: normal completion with `T`, exceptional completion, or cancellation. A future can have multiple dependent stages; they receive the upstream future's outcome per composition rules.

| Mechanism | Meaning | Easily misunderstood detail |
|---|---|---|
| `complete(value)` | Attempts to complete with a value | Does not alter an already-completed future |
| `completeExceptionally(error)` | Attempts to complete with an error | Error propagates through dependent stages unless recovered |
| `cancel(...)` | Attempts to cancel the future | Does not guarantee interrupting running work |
| `thenApply(fn)` | Transforms a normal result | Does not run `fn` if upstream failed |
| `thenCompose(fn)` | Chains a computation returning another stage | Expresses sequential async dependencies |
| `thenCombine(other, fn)` | Combines two normal results | Does not call `fn` if either fails to succeed |
| `whenComplete(fn)` | Observes result/error | Should not be used as an auto-recovery mechanism |
| `handle(fn)` | Produces a new result from value or error | Can turn an error into a normal value |
| `exceptionally(fn)` | Recovers on exceptional completion | Fall back only if business contract allows |
| `orTimeout(...)` | Sets a deadline on the future | Does not guarantee stopping source I/O |

The snippet below shows one success outcome and one failure outcome; lambdas execute upon future completion, with no stream-like `close()` concept:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public class FutureTerminationDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> price =
            CompletableFuture.completedFuture(120_000);
        CompletableFuture<Integer> quantity =
            CompletableFuture.completedFuture(2);

        CompletableFuture<Integer> total = price.thenCombine(
            quantity, Math::multiplyExact);

        total.whenComplete((value, error) -> {
            if (error == null) {
                System.out.println("Success: " + value);
            } else {
                System.out.println("Failure: " + error);
            }
        }).join();

        CompletableFuture<Integer> failed = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
            failed.thenApply(value -> value * 2);
        failed.completeExceptionally(new IllegalStateException("No price"));

        try {
            dependent.join();
        } catch (CompletionException e) {
            System.out.println("Dependent failed: " + e.getCause());
        }
    }
}
```

The program prints `240000` and the dependent stage's error message. When `failed` completes exceptionally, `thenApply` **does not run the multiplication**. To turn errors into business values, explicitly choose `handle` or `exceptionally`; never blindly turn every error into `0` because `0` may be valid data causing wrong conclusions.

`CompletableFuture` has no concept of "closing a channel after the last element" because it does not represent a stream of elements. Future completion marks the end of **one computation**. If you need continuous streams and per-element demand-based backpressure, use a streaming API with a demand contract like `Flow` or a compatible Reactive Streams library.

## 9. Connecting, Splitting, and Joining Streams: How Do Errors and Closures Propagate?

Composition operator semantics must be defined explicitly. Several common policies illustrated below **are not universal guarantees across all libraries**:

| Operator / pattern | Data | When one source errors | When one source completes |
|---|---|---|---|
| Single-source `map` | Transforms each element | Usually propagates terminal error downstream | Usually emits complete after prior items process |
| `filter` | May drop elements | Usually propagates terminal error | Completion does not depend on whether any items passed |
| `merge(A,B)` | Emits items from multiple sources per merge policy | May fail fast or delay errors per config | Usually completes when all required sources finish |
| `zip(A,B)` | Pairs elements per rule | Usually terminal error without recovery policy | May complete once no further pairs can form even if other source remains |
| `combineLatest` | Combines latest values after initial values arrive | Depends on error policy and library | If a source closes before its first value, may yield zero output; completion varies by library |
| `fan-out` | One source distributes to multiple branches | Whether one failing branch stops source depends on ownership | Source complete does not mean branch side effects committed |

For instance, when `zip`ping two finite streams `A=[A1,A2,A3]`, `B=[B1,B2]` positionally, only two pairs `(A1,B1)` and `(A2,B2)` exist. Once `B` ends, `A3` can never form a complete pair; the operator may complete and cancel the rest of `A`. With `merge`, all items from both sources usually still emit before completion if no error occurs and downstream keeps taking items.

This is why **closing one upstream does not immediately close the entire graph**. With multiple inputs, operators must determine whether valid outputs can still form from remaining buffers or active sources.

### 9.1. Data, Errors, Cancellation, and Completion Must Be Scoped

Scopes for a **request**, **node**, **subscription**, **branch**, **batch**, **partition**, and **whole system** can differ:

- A validation-error record need not halt the whole ingestion stream if contract permits error-as-data.
- One cancelled subscription does not force a shared publisher to close for other subscribers.
- One failing worker partition need not halt all remaining partitions.
- Reading one batch to completion does not mean a Kafka topic ended forever.
- One completed `Future` does not confirm the business transaction committed if side-effect persistence has not succeeded yet.

State the *scope* explicitly in contracts. Saying "completed" without specifying **what** completed causes subtle bugs as programs scale into distributed graphs.

## 10. Backpressure and Closing Channels While Data Waits

If a producer emits at rate `λ` items/second and a consumer sustains `μ` items/second, when `λ > μ`, backlogs grow without throttling. Suppose a producer sends 1,000 records/second while the consumer handles 200 records/second; after one minute at steady rates with no drops, waiting items grow by roughly `(1000 - 200) × 60 = 48,000`.

Even if the producer closes after one minute, the consumer **has not finished processing** the 48,000 pending items. Therefore, producer completion, buffer drain, and downstream commit are three separate milestones to track.

### 10.1. A Controlled Shutdown Flow

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    participant DB as Storage
    P->>Q: send(item-1..N)
    P->>Q: signal no more input
    loop drain permitted items
        Q->>C: next item
        C->>DB: persist result
        DB-->>C: commit acknowledged
    end
    Q-->>C: completion after drain
```

This diagram illustrates **the goal of an application-designed safe drain protocol**; specific queue or publisher APIs may offer different guarantees. If closing occurs concurrently with sending items, define precisely which items were accepted. If a shutdown deadline expires before draining finishes, have a strategy to persist/backfill/replay or report unprocessed items rather than falsely claiming full completion.

### 10.2. Policies When Shutdown Hits Limits

| Policy | Behavior | Best suited for |
|---|---|---|
| Drain until queue empty | Wait to process all accepted items | Critical data with sufficient time/resources |
| Drain with deadline then checkpoint | Reprocess remaining items after restart | Consumers with durable state persistence |
| Drop when permitted | Discard unprocessed items per policy with metrics | Sampleable telemetry, not financial transactions |
| Fail/error signal | Report inability to complete for downstream handling | Pipelines needing to distinguish clean shutdown from failure |
| Cancel immediately | Stop work and free resources | No-longer-needed requests with no mandatory commits |

Backpressure does not guarantee zero data loss. It regulates **emission rate to the subscriber**; whether the source can stop, whether queues are durable, and whether outputs commit are separate contracts.

## 11. Error and Completion Semantics in Distributed Systems

When a dataflow edge crosses a network connection or message broker, distinguish three further concepts:

1. **Sent:** producer handed data to a client/buffer/socket. Does not guarantee broker or consumer confirmation.
2. **Received:** consumer fetched the message or `onNext` ran. Does not guarantee business processing succeeded.
3. **Committed/acknowledged:** result was durably written or offset confirmed via a concrete mechanism. Order between side effects and acks must be specified.

Suppose a worker reads `OrderCreated(O-12)`, saves a quote, and crashes before acking the message. The broker may redeliver the message; reprocessing without an idempotency key risks duplicate writes. **Cancellation**, **timeouts**, and **dropped connections** do not undo already-committed results. Sound policies consider transactions/outbox, deduplication, and recoverable checkpoints.

A pipeline can guarantee exact completion within **the scope of state and outputs managed under the same transaction**, yet do not construe that as an exactly-once guarantee across every external API. If the system invokes standalone email or payment APIs, duplicate side effects still require dedicated safeguards.

### 11.1. Watch Out for Races Among Errors, Cancellation, and Completion

Events can arrive nearly simultaneously:

```text
T0: Worker finishes computing and prepares to emit Quote
T1: Client requests cancel
T2: DB receives write started at T0
T3: Connection to client closes
T4: DB commit succeeds
```

From the client's viewpoint, the request was "cancelled"; from the DB's viewpoint, the result may already be saved. **Business state cannot be decided solely from connection status.** You need an authoritative confirmation point (e.g., order status in the DB) and explicit rules on when a cancel command is still accepted.

In concurrent code, races among `onComplete`, `onError`, and `cancel` also require coordinated state transitions: each subscription publishes at most one terminal signal, resources free cleanly, and post-cancel callbacks follow the contract. A local state machine can help, provided it aligns with the library's actual guarantees.

## 12. Testing Proper Semantics: Minimum Scenario Matrix

| Scenario | Trigger event | What must be proven |
|---|---|---|
| Normal data flow | N items + completion | Processes all N items within contract, then normal terminal |
| Empty stream | Zero `onNext`, completion only | Downstream completes cleanly without waiting forever for a first item |
| Single invalid element | `ValidationFailure` as data | Policy lets subsequent items proceed without mistaking it for `onError` |
| Terminal error | Emit `onError` | Downstream observes error; receives no `onComplete` afterward |
| Cancel before data | Subscriber calls `cancel()` | No subscription/resource leaks; does not wait for mandatory terminal callback |
| Cancel during `onNext` | Concurrent cancel and data emission | No crash; safe cleanup; in-flight callbacks handled cleanly |
| Upstream ends with unmatched join | One source closes with buffered items | Operator applies join/timeout policy without holding pending state forever |
| Producer faster than consumer | Sustained high ingress load | Demand, buffers, and memory bounds remain controlled |
| Future timeout | `orTimeout` before I/O finishes | Result reports timeout; source I/O cleaned up separately |
| Write succeeds then ack lost | Worker restarts/retries | No duplicate side effect committed thanks to idempotency |
| Shutdown with backlog | Stop new intake while queue non-empty | Drains or checkpoints per policy; never falsely reports completion |
| Multiple subscribers | One cancels, one remains active | Active branch is not halted unintentionally |

Beyond value assertions, track counts of `accepted`, `emitted`, `processed`, `committed`, `dropped`, `retried`, and `pending` items within the **same scope**. These counters can differ temporarily in an async pipeline. When shutting down under a "no loss of accepted data" target, use reconciliation aligned with acks/transactions rather than merely checking that an in-memory queue is empty.

## 13. Practice Analyzing a Complete Pipeline

A reporting service reads 500,000 records from a file, cleans them, calls an enrichment API, and writes to a database. Define a design featuring:

- A data item carrying `recordId`, `payload`, and `sourceOffset`.
- A `ValidationFailure` type passed as data so one bad line does not kill the entire file.
- Bounded timeout/retry for the enrichment API with concurrency control.
- A stop path when the user clicks Cancel, determining which writes may have committed.
- End-of-file stream closing, queue draining, and then reporting completion.
- A reconciliation metric to detect missing, errored, or reprocessed records.

**A reference design:**

```mermaid
flowchart TD
    F[File source] --> V[Validate]
    V -->|Valid record| E[Enrich with timeout + bounded concurrency]
    V -->|ValidationFailure as data| D[Collect rejected records]
    E -->|Enriched record| W[Idempotent DB writer]
    E -->|Final failure as data| D
    W --> K[Committed-record count]
    D --> R[Rejected-record count]
    K --> J[Completion coordinator]
    R --> J
    F -. EOF .-> J
    J --> O[Final report after drain / reconciliation]
```

The key point to prove is that **file EOF only signals no more new inputs**. `Final report` is emitted only after required branches finish pending data and committed/rejected counts reconcile. If the user cancels earlier, the system must return `CANCELLED` and publish committed progress per contract—never labeling it `COMPLETED` merely because the file reader closed.

### Self-Check Questions

1. Does an item dropped by `filter` cause the publisher to emit `onComplete`? Why?
2. Is `request(0)` from a subscriber a valid form of cancellation? According to the `Flow` contract, how must it be handled?
3. When `CompletableFuture.orTimeout()` fires, has an HTTP call running on another thread definitely stopped?
4. Why does `Subscription.cancel()` not imply a requirement to receive `onComplete`?
5. If a producer closes while 10,000 items remain in the queue, can downstream be considered business-complete?
6. Should a `ValidationFailure` error be treated as data or a terminal error? What decides this?
7. In `zip(A, B)`, if A ends first while B still has many items, when can no further pairs be formed?
8. Why can the same request be cancelled by the client while the DB write still succeeds?

**Guided answers:** (1) No, filtering an item is data behavior; (2) `request` with zero or negative values violates the protocol and must result in an error per Reactive Streams/Flow contract, not be used instead of `cancel()`; (3) No, timing out a future does not stop I/O by default; (4) Cancel is a receiver-side control signal and not a terminal callback; (5) Not yet—draining or checkpoint/reconciliation is needed; (6) Business policy and ability to continue processing; (7) When the completed source has no remaining items left to pair; (8) Because closing a connection does not automatically roll back side effects already started or committed.

## 14. Dataflow Contract Design Checklist

Before putting a pipeline into production, answer completely:

1. **Data:** what are each item's type and meaning, correlation keys, ordering, and missing/duplicate rules?
2. **Errors:** which errors are business data, which terminate a stage/stream, and where are failure details routed?
3. **Cancellation:** who can cancel, what is the cancellation scope, and which resources or side effects persist afterward?
4. **Channel closing:** when does the producer stop creating items, when do buffers drain, and when is downstream deemed complete?
5. **Load pressure:** how do demand, queue bounds, retries, and timeouts prevent unbounded work accumulation?
6. **Durability:** how are received, processed, and committed values distinguished; can failure recovery introduce duplicates?
7. **Observability:** do metrics/logs/traces distinguish `data`, `error`, `cancel`, `complete`, `dropped`, and `committed` at the proper scope?

Execution semantics specify **which part of the graph's state each signal changes**. Understanding data, errors, cancellation, and channel closing properly helps build `CompletableFuture` or Reactive Streams pipelines with predictable behavior, clear load bounds, and resilience in distributed processing.
