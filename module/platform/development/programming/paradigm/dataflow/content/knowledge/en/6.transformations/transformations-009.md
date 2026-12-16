# Emitting Intermediate Accumulated Results with `scan`

## 1. What Problem Does `scan` Solve?

In **Dataflow Programming**, processing nodes fire based on data availability and graph dependencies. Transformations like `map`, `filter`, or `flatMap` alter or select elements; when **the next output depends on previously processed elements**, a stateful transformation is needed. `scan` is one of the most fundamental transformations for that problem.

Imagine a stream of balance changes on an account. The opening balance is `0`, followed sequentially by changes:

```text
+100, -30, +50, -10
```

The results the user wants to see **after each transaction** are:

```text
100, 70, 120, 110
```

Computing only the final sum gives `110` while losing the milestones `100`, `70`, and `120`. `scan` solves this by updating accumulated state after each element and **emitting the intermediate result** downstream.

This lesson belongs to the **Transformations** chapter of the `DATAFLOW_PROGRAMMING` module. We will cover `scan` from its mathematical semantics, how data flows through pipelines, and differences across API variants, through implementations with Java, `CompletableFuture`, and Reactive Streams. Ordering, scheduling, backpressure, and distributed processing are crucial here because `scan` depends on order and state.

After this lesson, you should be able to:

1. Write an accumulator function and compute every intermediate state accurately.
2. Distinguish `scan` from `reduce`, `map`, windowed aggregate, and keyed running aggregation.
3. Understand the impact of seeds, input ordering, duplicates, errors, cancellation, and stream completion.
4. Implement a simple runnable `scan` in Java 17; understand the limitations of an illustrative `Flow.Subscriber` and the requirements for building a real `Processor`.
5. Design tests and observability for `scan` across multi-key streams, multiple workers, or replayable data sources.

## 2. Precise Definition Using State and an Accumulator Function

Given an input sequence `x₁, x₂, ..., xₙ`, an initial state `s₀`, and an accumulator function:

\[
f : S \times X \to S
\]

The state after the `i`-th element is defined as:

\[
s_i = f(s_{i-1}, x_i), \qquad i \geq 1
\]

Under the semantics where **scan emits state after processing each element**, the output stream is:

\[
\operatorname{scan}(s_0, [x_1, \ldots, x_n])
= [s_1, s_2, \ldots, s_n]
\]

In the balance example:

\[
f(s, x) = s + x,\qquad s_0=0
\]

| Turn | Input `xᵢ` | Prior State `sᵢ₋₁` | Next State `sᵢ` | Emitted Output |
|---|---:|---:|---:|---:|
| 1 | +100 | 0 | 100 | 100 |
| 2 | -30 | 100 | 70 | 70 |
| 3 | +50 | 70 | 120 | 120 |
| 4 | -10 | 120 | 110 | 110 |

Thus, `scan` forms a dependency chain:

```mermaid
flowchart LR
    Z["Seed s0 = 0"] --> A["f(s0, +100)"]
    A --> B["f(s1, -30)"]
    B --> C["f(s2, +50)"]
    C --> D["f(s3, -10)"]
    A -. "emit s1=100" .-> O1["100"]
    B -. "emit s2=70" .-> O2["70"]
    C -. "emit s3=120" .-> O3["120"]
    D -. "emit s4=110" .-> O4["110"]
```

Each new state depends directly on the prior state. In a sequential model, this forms a **data dependency chain**, even when other nodes in the pipeline can execute concurrently.

### 2.1. Seed and Initial State Do Not Always Match Data Elements

`s₀` is the initial value of the accumulator, such as an opening balance, a counter `0`, an empty map, or an initial state-machine state.

However, **APIs differ in how they emit the seed**:

- One `scan(seed, f)` variant may emit the **seed first**, followed by states after each input.
- Another seeded `scan` variant may emit only `s₁...sₙ`.
- An unseeded `scan(f)` variant may use the **first element as the initial state**, then apply `f` starting from the second element.
- On an empty source, a seeded scan may still emit the seed; an unseeded scan may emit nothing.

For example, with `[+100, -30]` and seed `0`:

| API Semantics | Output |
|---|---|
| Emit only after processing input | `[100, 70]` |
| Also emit initial seed | `[0, 100, 70]` |
| Unseeded scan using first input as state | `[100, 70]` |

There is no single convention across all libraries. For instance, seeded `scan` variants in several popular Reactive Streams libraries emit the seed as an output element; when designing a contract, **check the documentation of the exact operator in use**. Two pipelines with the same formula but different seed-emission rules will differ in output counts, UI charts, and event counting.

### 2.2. State Can Differ in Type from Input and Output

With addition, `S` and `X` can both be integers, though that is not required.

Example counting errors from a log stream:

```text
Input X: LogEvent(level, message, timestamp)
State S: ErrorStats(total, warningCount, errorCount)
Output: ErrorStats after each LogEvent
```

An accumulator can be:

```java
record ErrorStats(long total, long warnings, long errors) {}

static ErrorStats accumulate(ErrorStats previous, LogEvent event) {
    return new ErrorStats(
        Math.addExact(previous.total(), 1),
        Math.addExact(previous.warnings(),
            event.level() == Level.WARN ? 1 : 0),
        Math.addExact(previous.errors(),
            event.level() == Level.ERROR ? 1 : 0)
    );
}
```

The snippet above illustrates the signature and logic of the accumulator (assuming `LogEvent` and `Level` are already defined). It returns a **new state** instead of mutating a shared singleton, making updates easier to test and reducing mistakes as concurrency grows.

## 3. Distinguishing `scan`, `reduce`, `map`, and Stateful Operations

| Transformation | Relation to Previous Elements | Typical Output Count for N Inputs | Suitable Scenarios |
|---|---|---|---|
| `map(f)` | Independent of accumulated state | N | Reformatting each record |
| `filter(p)` | No accumulated state needed in simple cases | 0 to N | Keeping only qualifying events |
| `reduce(f)` | Has accumulator; typically emits when upstream completes | One final result (per API/empty source rules) | Batch totals, period-end stats |
| `scan(seed,f)` | Each result uses previous element's state | N or N+1 depending on seed/API | Balances, running totals, per-event progress |
| `window aggregate` | Accumulates within a defined window | Per trigger/window policy | Totals per minute, hour, or group |
| `keyed scan` | Separate accumulator per key | Per event count and emission rules | Per-account balances, per-device error counts |

### 3.1. `scan` and `reduce` Share Accumulation Logic Yet Have Different Result Contracts

Given `[3, 1, 4, 2]` with seed `0`:

```text
map(x -> x * 2)          = [6, 2, 8, 4]
reduce(sum)              = 10
scan(sum; emit after x)  = [3, 4, 8, 10]
```

`reduce` fits when only the final summary is needed. `scan` fits when every intermediate transition is useful for display, alerting, state transitions, or downstream nodes.

In terms of resources, `scan` does not necessarily keep a list of prior outputs: for a running sum, only **one accumulator** is needed. However, because it emits more values than `reduce`, it can place **greater load on downstream**, especially if each output is sent over the network or written to a database.

### 3.2. When Should You Use `scan` Instead of `map`?

If a record's result depends solely on that record itself, use `map`:

```text
price -> price * 0.9
```

If the result depends on accumulated history, use `scan`:

```text
(lastBalance, transaction) -> lastBalance + transaction.amount
```

Never place a global `balance` variable outside a `map` lambda to fake a scan in a multithreaded environment. That hides state and dependencies, easily creating race conditions when the runtime reorders, splits workers, or retries.

## 4. How Does a `scan` Activation Execute?

A `scan` operator can be modeled as a repeating state machine:

```mermaid
stateDiagram-v2
    [*] --> READY: seed initialized
    READY --> WAIT: demand / await next element
    WAIT --> CALCULATE: valid input and capacity available
    CALCULATE --> EMIT: new state = f(old state, input)
    EMIT --> WAIT: output handed over per contract
    WAIT --> COMPLETE: upstream completes and pending data handled
    CALCULATE --> ERROR: accumulator throws
    EMIT --> ERROR: downstream / emission fails
    WAIT --> CANCELLED: cancellation
    COMPLETE --> [*]
    ERROR --> [*]
    CANCELLED --> [*]
```

This is a **logical model**. Frameworks may not explicitly represent every state, and exact callback timing depends on the scheduler, queues, demand, and protocol.

Core invariants:

1. Given the same ordered input sequence and the same seed, a **deterministic** accumulator must yield the same state sequence, absent nondeterministic external dependencies.
2. The `i`-th result in the same state chain depends on having finished computing state `i−1`.
3. State for one key must never accidentally mix with another key.
4. Errors and cancellation can halt the chain before all outputs are emitted.
5. Computed state does not automatically mean the sink received or committed it; distinguish **compute**, **emit**, and **acknowledge**.

### 4.1. `scan` Does Not Automatically Sort Events

Suppose the **received** input stream is `[+100, -30, +50]`; scan runs in that order. If the source changes to `[+50, +100, -30]`, intermediate milestones become `[50, 150, 120]`.

The final sum is still `120` under exact addition, yet **the meaning of each milestone** has changed. For order-sensitive accumulators such as order state machines, spending-limit checks, or string concatenation, arrival order can change the final result as well.

This matters when using `merge`, asynchronous `flatMap`, multiple partitions, or parallel executors: a stream resulting from merging multiple sources does not inherently preserve business event order. The contract must state which order is scanned.

### 4.2. Emission Conditions Under Backpressure

A Reactive Streams-compliant `scan` must not push unbounded `onNext` calls to a subscriber without demand. For stateful operators, the runtime must coordinate:

```text
upstream input
      ↓
scan(state, input) ──> produced prefix result
      ↓
downstream request(n) / available capacity
      ↓
onNext(prefix result)
```

If downstream is slow, `scan` and upstream nodes may be throttled or bounded by a finite buffering policy. Some APIs accept input and update state before output is consumed; that boundary depends on the runtime. **Do not assume that because state updated, the result has been durably written by the sink.**

## 5. Practical Example: Transaction Balances and Per-Key State

A bank or digital wallet needs to update account status after every movement:

```text
Account A: +100, -30, +50
Account B: +20,  -5
```

Mixing both accounts into one accumulator yields a meaningless balance. Hence we need **per-key scan**:

| Observed Order | Account Key | Change | State A | State B | Output |
|---|---|---:|---:|---:|---|
| 1 | A | +100 | 100 | 0 | A = 100 |
| 2 | B | +20 | 100 | 20 | B = 20 |
| 3 | A | -30 | 70 | 20 | A = 70 |
| 4 | B | -5 | 70 | 15 | B = 15 |
| 5 | A | +50 | 120 | 15 | A = 120 |

The global state is now a mapping:

\[
State = \{A \mapsto 120,\ B \mapsto 15\}
\]

Conceptual implementation flow:

```text
event stream
    -> validate + deduplicate (if required)
    -> keyBy(accountId)
    -> scan per accountId
    -> emit BalanceUpdated(accountId, balance, eventId)
    -> downstream sink
```

### 5.1. Notes on Ordering and Duplicate Records

Suppose the same transaction `tx-9 (-30)` is delivered twice because the consumer crashed before acking. A pure `scan` will subtract `30` twice, because to it **those are two input elements**.

To prevent that, check `eventId` or an idempotency key per policy, persisting state and processing progress durably if required. In-RAM deduplication alone is insufficient across worker restarts. Never deduplicate by `accountId` either, as many valid transactions share the same account ID.

Similarly, out-of-order events must be resolved **before or within** the scan using a business-meaningful strategy, such as per-account monotonic sequence numbers, a reordering buffer, or a compensating correction flow for already-published states. Timestamps alone are not always enough to establish a unique order.

### 5.2. Do Not Confuse a Running Balance Calculation with a Production Ledger

The balance example above explains the `scan` operator. Real accounting and payment systems also require monetary representation rules (minor units/decimal), atomic transactions, limits, authorization, double-entry ledgers, and reconciliation. **Scan output is merely a value computed from the input stream**; it does not on its own guarantee an authoritative financial balance.

## 6. Java 17 Example: `scan` Using a Pure Loop

Before moving to reactive frameworks, `scan` semantics can be implemented as a pure function that is easy to test and explicit about when outputs are emitted.

```java
import java.util.ArrayList;
import java.util.List;

public class RunningBalanceScan {
    record Change(String eventId, long amount) {}

    // Emits one intermediate balance AFTER each input change.
    static List<Long> scan(long openingBalance, List<Change> changes) {
        long balance = openingBalance;
        List<Long> output = new ArrayList<>(changes.size());

        for (Change change : changes) {
            balance = Math.addExact(balance, change.amount());
            output.add(balance);
        }
        return List.copyOf(output);
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
            new Change("tx-1", +100),
            new Change("tx-2", -30),
            new Change("tx-3", +50),
            new Change("tx-4", -10)
        );

        System.out.println(scan(0, changes));
        // [100, 70, 120, 110]
        System.out.println(scan(500, changes));
        // [600, 570, 620, 610]
        System.out.println(scan(0, List.of()));
        // []
    }
}
```

Save as `RunningBalanceScan.java`, compile with `javac RunningBalanceScan.java`, and run `java RunningBalanceScan`. The example uses Java 17 (`record` support) and the standard JDK library.

Points to note:

- The result contains **one state per input element**, **not** emitting the initial seed. That is the contract of the `scan` function we wrote, not representative of every API named `scan`.
- `Math.addExact` throws on `long` overflow; switching to `+` in Java could silently overflow and yield wrong results.
- `List.copyOf` prevents external addition/removal of elements; when state is a mutable object, stricter copying/immutability rules are needed.
- This is a **batch scan**: it returns the full list once done, consuming `O(N)` memory for results. A **streaming scan** can retain only `O(1)` state for addition and emit results one by one without keeping all history in RAM.

### 6.1. The Accumulator Function Matters More Than API Syntax

For addition, the accumulator is:

```java
long next = Math.addExact(previous, change.amount());
```

For an order state machine:

```text
state = CREATED
on PAYMENT_CONFIRMED -> PAID
on SHIPPED           -> SHIPPED
on CANCELLED         -> CANCELLED (only if transition is valid)
```

A state-machine `scan` must **reject invalid transitions**, rather than blindly storing the latest status and ignoring history and business invariants. Developers can feed events into a `transition(state, event)` function and emit `state` after each valid event.

## 7. Java 17 Example with `Flow`: Computing and Observing `scan` per Element

The Reactive Streams protocol describes transferring multiple elements across `Publisher` and `Subscriber` with demand control. Java includes corresponding interfaces in `java.util.concurrent.Flow`.

The following example uses `SubmissionPublisher<Change>` to produce an event stream and a `Subscriber<Change>` holding the accumulator, printing state after each `onNext`. The subscriber requests one element at a time via `request(1)` to illustrate **demand**, while catching arithmetic errors and cancelling the subscription.

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class FlowRunningScanDemo {
    record Change(String eventId, long amount) {}

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try (SubmissionPublisher<Change> publisher =
                 new SubmissionPublisher<>()) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;
                private long balance = 0;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    this.subscription = s;
                    s.request(1);
                }

                @Override
                public void onNext(Change change) {
                    try {
                        balance = Math.addExact(balance, change.amount());
                        // Intermediate result computed for this input.
                        System.out.printf(
                            "%s -> %d%n", change.eventId(), balance);
                        subscription.request(1);
                    } catch (ArithmeticException error) {
                        // Local failure. Stop receiving future elements.
                        failure.set(error);
                        subscription.cancel();
                        finished.countDown();
                    }
                }

                @Override
                public void onError(Throwable error) {
                    failure.set(error);
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Source completed");
                    finished.countDown();
                }
            });

            List<Change> changes = List.of(
                new Change("tx-1", +100),
                new Change("tx-2", -30),
                new Change("tx-3", +50),
                new Change("tx-4", -10)
            );

            for (Change change : changes) {
                publisher.submit(change);
            }
            publisher.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
            }
        }

        if (failure.get() != null) {
            throw new IllegalStateException("Scan failed", failure.get());
        }
    }
}
```

Save `FlowRunningScanDemo.java`, run `javac FlowRunningScanDemo.java`, and then `java FlowRunningScanDemo`. With the given inputs, intermediate result lines print in order:

```text
tx-1 -> 100
tx-2 -> 70
tx-3 -> 120
tx-4 -> 110
Source completed
```

**Crucial limitations of this example:**

1. This is a **terminal subscriber** performing scan logic and printing output. It is **not yet** a `Flow.Processor` forwarding intermediate states to downstream subscribers. Building a composable processor requires implementing both `Publisher` *and* `Subscriber` contracts, managing demand/buffers/cancellation/terminal signals on both sides.
2. `request(1)` caps how many `onNext` signals upstream may emit without demand; `SubmissionPublisher` can still hold `submit`ted elements in its buffer. `submit` may block when the buffer fills; do not treat this example as a system with full memory/durability guarantees.
3. The `balance` accumulator belongs to **one subscription**. Signals to the same subscriber under `Flow` are serialized, so this simple update needs no separate lock. Never turn `balance` into a `static` field shared across multiple subscribers.
4. When `Math.addExact` fails, the subscriber records the error locally, calls `cancel()`, and counts down the latch; that does **not** mean the publisher emitted `onError`. Cancellation does not force the publisher to send a terminal callback.
5. `onComplete` reports normal source completion for the subscription. It does not prove each log line or downstream result was durably persisted.

### 7.1. What If Scan Results Must Be Emitted Downstream?

In a reactive library with a dedicated `scan` operator, it can be described conceptually as:

```text
Publisher<Change>
    .scan(openingBalance, (balance, change) -> balance + change.amount)
    -> Publisher<BalanceUpdated>
```

This is **pseudocode**: `scan` and type names depend on the library. `java.util.concurrent.Flow` defines only interfaces; **the JDK does not provide a `scan` operator directly on `Flow.Publisher`**. Some libraries have seed-emitting variants while others do not; read the specific contract and test element counts.

There are two ways to implement this in production applications: use a backpressure-aware operator from a reactive library, or write a `Flow.Processor` managing internal demand, terminal states, buffers, and cancellation. Writing a protocol-compliant processor yourself is far more complex than a few lines updating a variable, because a subscriber may request data slower than upstream produces it; there may be multiple subscribers depending on design; and you must define when the accumulator executes relative to when outputs are published.

## 8. `scan` with `CompletableFuture`: Sequential Dependency Chain

`CompletableFuture<T>` represents **one completed result**, not a multi-element stream. Still, futures can be chained to express the sequential dependency chain of a finite `scan`.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class FutureScanDemo {
    public static void main(String[] args) {
        List<Long> changes = List.of(100L, -30L, 50L, -10L);

        CompletableFuture<Long> stage =
            CompletableFuture.completedFuture(0L);

        for (long delta : changes) {
            stage = stage.thenApply(previous -> {
                long next = Math.addExact(previous, delta);
                System.out.println(next);
                return next;
            });
        }

        long finalBalance = stage.join();
        System.out.println("Final=" + finalBalance);
    }
}
```

Output looks like:

```text
100
70
120
110
Final=110
```

This is a **chain of future stages** depending on the previous result. It uses `System.out.println` to observe intermediate values; it **does not become a backpressure-enabled publisher**. In particular, because the initial future is already completed, `thenApply` callbacks may run immediately on the registering thread; never use this example to conclude each stage runs on a separate thread or improves throughput via parallelism.

If each step requires asynchronous I/O, `thenCompose` expresses a next step returning a future; however, the state dependency on the previous step still restricts parallelism within the same key's chain.

## 9. Inclusive, Exclusive, and Unseeded `scan`

In some problems, you must decide whether output corresponds to state **before** or **after** processing an element.

With seed `s₀=0` and input `[2, 3, 4]`:

- **Inclusive scan:** state after each input, `[2, 5, 9]`.
- **Exclusive scan:** state before each input, `[0, 2, 5]`.
- **Seed-emitting inclusive scan:** `[0, 2, 5, 9]` (N+1 outputs).
- **Unseeded:** can use the first input as the accumulator, `[2, 5, 9]` for addition; when state type `S` differs from input type `X`, an unseeded variant may not be suitable.

The terms **inclusive/exclusive scan** are common in prefix-sum algorithms; stream library API names do not always map one-to-one. When passing data across nodes, make explicit which meaning a value carries. For example, a credit-limit check **before applying a transaction** might use exclusive state; a statement showing balance **after each transaction** uses inclusive state.

### 9.1. Seeded `scan` on an Empty Source

For an empty source `[]`:

```text
inclusive emit-after-input: []
emit-seed-then-update : [seed]
reduce-with-identity : seed (one final result on complete)
```

This impacts downstream logic. If a batch has zero transactions, receiving one seed output may be right for showing an opening balance, whereas if downstream interprets every output as a processed transaction it will **overcount**.

### 9.2. Should Unchanged State Be Emitted?

Consider an event that does not affect the accumulator, such as a transaction rejected as invalid. Two policies exist:

1. **Filter before scan:** do not pass the event to the accumulator, so no corresponding prefix output is emitted.
2. **Scan still receives the event:** accumulator returns the old state, potentially emitting **the same value twice**.

Using `distinctUntilChanged` after `scan` removes repeated balance outputs, yet can also remove the "event processed" signal. Filtering duplicate outputs must therefore follow the business contract, not merely whether two consecutive states are equal.

## 10. Associativity, Parallel Prefix, and Limits of Parallelism

For addition, we have:

\[
(a+b)+c=a+(b+c)
\]

This is **associativity**. If an operator is associative and has an identity element `e` such that `f(e,x)=f(x,e)=x`, it forms a **monoid**, enabling parallel prefix scan algorithms to compute results in phases over independent segments.

For instance, input `[1,2,3,4,5,6]` can be split into segments, summed locally, and then segment totals from preceding segments adjust prefixes of later segments. Even so, **an arbitrary stateful scan cannot be automatically parallelized**:

- If `f` depends on prior state non-associatively or has side effects, segments cannot be reordered or split arbitrarily.
- For floating-point numbers, addition is **not strictly associative under IEEE 754**, so changing evaluation order can alter output bits; error tolerances and reproducibility policies must be specified.
- Associativity does not imply **commutativity**. For example, string concatenation is associative yet reordering elements changes the output.
- In long-lived streams, `scan` must still preserve meaningful ordering within **each state chain**, even if the runtime processes distinct keys in parallel.

Do not turn on `parallelStream()` or insert an executor inside a mutable scan chain assuming order will remain intact. Prove associativity, identity, segmentation rules, and prefix merging before using parallel scan algorithms.

## 11. Windowed `scan` and State Reset Points

A continuous scan accumulates from the initial seed until completion or reset. For unbounded streams, that can be valid (e.g., session-to-date total), yet many business cases require **per-session or windowed state**.

Example counting requests per minute:

```text
minute 10:00 -> counts 1, 2, 3, 4
minute 10:01 -> counts 1, 2, ...
```

Each window then has its own seed and lifecycle. Define:

- Window by **event time** or **processing time**?
- Which account/group is the key isolating state?
- When does a window open, close, and emit final output?
- When a **late event** arrives for a closed window, does the system drop it, update the result, or emit a correction?
- If intermediate outputs are requested, what version identifies updates within the same window?

### 11.1. Do Not Equate Windowed `scan` with an All-Time Running Total

With the same inputs, different reset rules yield different results. Without recording the session/window, a `0` at the start of a new window could be mistaken for an abnormal account reset.

An output contract might look like:

```text
BalanceSnapshot(
    accountId,
    windowStart,
    windowEnd,
    revision,
    eventId,
    balance
)
```

Window and revision fields let downstream distinguish updates to the same window from outputs of a new window. When using watermarks in event-time processing, set explicit policies for late events; `scan` does not solve that automatically.

## 12. `scan` in Distributed Systems: Partitioning, State, and Recovery

In a multi-key stream, each key can be routed to a partition or worker group holding separate state:

```mermaid
flowchart LR
    E[Transaction events] --> K[Key by accountId]
    K --> A[Partition 0 scan]
    K --> B[Partition 1 scan]
    K --> C[Partition 2 scan]
    A --> S[State / checkpoint]
    B --> S
    C --> S
    A --> O[Balance updates]
    B --> O
    C --> O
```

This topology requires contracts for:

| Issue | Risk | Mitigation |
|---|---|---|
| Per-key ordering | Transactions for the same account applied out of order | Partitioning rules + per-key sequence/version |
| Worker restart | Loss of in-RAM accumulator state | Recoverable checkpoint/state store and input replay |
| Redelivered message | One delta added twice | Idempotency/dedup + consistent commit/checkpoint |
| Rebalance | Key moves to another worker while events are in-flight | State handoff, fencing old worker, proper offset handling |
| Per-key bottleneck | One hot account congests its partition | Monitor hot keys; optimize while preserving business order |
| Too many keys | State map grows unboundedly | TTL/eviction only if semantics permit; durable state store |
| Slow sink | Prefix outputs queue up | Backpressure, bounded queues, capacity, bounded retries |

### 12.1. State Checkpoints and Offsets Must Align

Suppose a worker processes `tx-10`, updates state from `100` to `130`, and crashes before committing the offset. On restart, the broker may redeliver `tx-10`. If restored state is already `130` yet the worker adds `30` again, we get an erroneous `160`.

Design approaches include:

- Snapshot state and offset at the same consistent point.
- Store applied event IDs or committed sequence numbers in the same transaction as state.
- Use a framework/state backend with exact guarantees within its stated scope.
- Design an idempotent sink for `BalanceUpdated` outputs.

**Attaching `eventId` to a record does not create exactly-once automatically.** Coordinate read boundaries, state application, emission, and ack/commit. Side effects outside the checkpoint mechanism must also be governed by their own contracts.

### 12.2. Replay Can Re-Emit Intermediate Milestones

Re-reading the same source from the start with the same seed and order reconstructs scan results. However, replay can **re-emit every intermediate output**. If downstream performs side effects (writing history, sending notifications, charging fees), tag replay mode or use stable event IDs/versions with idempotent sinks to prevent repeated effects.

To compare results across runs, fix the accumulator version, seed, input range, ordering, and snapshot. If business rules change, the same input can yield new prefixes; do not silently overwrite historical records.

## 13. Errors, Timeouts, Cancellation, and Completion

Because `scan` carries state across multiple elements, a mid-stream failure raises the question: **what was processed before the error and can anything still be emitted?**

| Scenario | Behavior That Must Be Designed Explicitly | Example |
|---|---|---|
| Accumulator throws | Halt stream or turn error into data per policy | `long` overflow during addition |
| Business-invalid input | Drop, quarantine, or convert to `Failure` | Transaction missing `accountId` |
| Upstream timeout | Terminal error, retry, or pause per contract | Source stops emitting for too long |
| Subscriber cancels | Stop emitting for that subscription; clean up state/resources | User closes dashboard |
| Source completes | Emit terminal completion after pending elements per contract | End of CSV file reached |
| Slow downstream | Wait for demand, bound buffers, or reject | DB sink accepts only 100 events/s |
| Worker restart | Restore state and unacked data | May need to replay some elements |

### 13.1. Failure Mid-Accumulation

Given `[+100, -30, invalid, +50]`:

- If `invalid` triggers a **terminal error**, outputs `[100, 70]` emitted earlier may already have been consumed downstream; `+50` will produce no output on that subscription.
- If policy permits **error-as-data** and filters the invalid event out of accumulation, the prefix after `+50` can be `120`, while a business-error stream records the `invalid` event.
- If retrying the failing element, ensure previously succeeded elements **are not accidentally re-applied** to state.

Both policies must be stated in the contract; never blindly `catch` and return old state for every exception, as that can mask critical bugs.

### 13.2. Cancellation Does Not Automatically Roll Back State or Side Effects

In Reactive Streams, `Subscription.cancel()` asks upstream to stop sending more elements, but it does not guarantee in-flight callbacks or I/O calls are rolled back. If prefix outputs were already written to a DB, cancelling the stream afterward does not delete those records.

With `CompletableFuture`, exceptional completion via `orTimeout` or `cancel` also does not automatically interrupt underlying work. When `scan` involves I/O or persistence, configure client timeouts, cooperative cancellation, and sink idempotency/transactions.

### 13.3. When Does `scan` Complete?

A streaming `scan` **does not complete merely because it emitted one prefix**. For finite sources, once upstream sends `onComplete` and the operator fulfills its policy for pending data, downstream receives completion. For unbounded streams, the operator may run indefinitely absent errors or cancellation.

In particular, a seed **emitted before data arrives** does not mean the source has completed; downstream must distinguish the seed as an initial snapshot from a real update.

## 14. Performance, Memory, and Backpressure of `scan`

A single-key additive scan can update state in `O(1)` per element and hold `O(1)` memory for the accumulator. Yet the full pipeline can cost much more:

- Intermediate outputs emit after **every** element, creating downstream traffic equal to the input count (or N+1 with seed).
- A keyed scan can retain `O(K)` state for `K` active keys, plus stream-merging state and buffers.
- An accumulator storing a list of all prior elements grows to `O(N)` state with heavy repeated copying costs.
- A slow consumer/sink forces upstream throttling, bounded buffers, or business-approved drop/rejection policies.
- Spreading keys across multiple workers raises total throughput, yet cannot remove the sequential dependency chain for **a single key**.

### 14.1. Emit Every Update or Reduce Frequency?

Not every application needs to display every prefix to users. Post-scan operations like `sample`, `throttle`, or windowed snapshots (depending on library) can cap UI update rates. However:

**Sampling outputs does not mean you can drop inputs to the accumulator.** Dropping a transaction before `scan` makes the final balance wrong. If `scan` processes every input while only certain snapshots are displayed, state accuracy can still hold—provided no downstream requiring every transition is unlawfully starved of updates.

A live progress UI may only need the latest update every 250 ms, whereas a backend ledger must process every transaction. Place sampling on the appropriate **display branch**.

### 14.2. Metrics to Spot `scan` Bottlenecks

| Suggested Metric | Meaning | Notes |
|---|---|---|
| `scan_inputs_total{stage}` | Inputs received | Avoid high-cardinality `accountId` labels |
| `scan_outputs_total{stage}` | Prefix outputs emitted | May differ from inputs due to filters/seeds |
| `scan_update_seconds{stage}` | Accumulator computation time | Compare against total latency to locate bottlenecks |
| `scan_pending_records{stage}` | Input/output backlog | Monitor queue bounds |
| `scan_active_keys{stage}` | Keys currently holding state | Forecast memory usage |
| `scan_replay_events_total{stage}` | Replayed/retried event count | Distinguish from fresh events |
| `scan_errors_total{reason}` | Accumulator, duplicate, overflow errors | Keep `reason` a controlled label set |

Metric names are design suggestions; JDK APIs do not emit them automatically. In observability and tracing, controlled logging can include `eventId`/`accountId`, while avoiding creating a separate time series per identifier.

## 15. Testing `scan` for Values, Ordering, and Lifecycle

| Scenario | Input / Situation | Expected Result or Invariant |
|---|---|---|
| Simple sum | Seed 0; `[100,-30,50,-10]` | `[100,70,120,110]` |
| Non-zero seed | Seed 500; same input | `[600,570,620,610]` |
| Empty source | Seed 0; `[]` | Output follows chosen API's seed rule |
| Single input | Seed 5; `[2]` | Inclusive output `[7]` |
| Negative delta | Seed 10; `[-20]` | `[-10]` if allowed by business rules |
| Zero delta | Seed 10; `[0]` | May emit `10`; filter/suppress decided by contract |
| Overflow | Seed `Long.MAX_VALUE`; `[1]` | Controlled failure, no silent wrap-around |
| Two interleaved keys | A:+10, B:+5, A:-3 | A: 10 then 7; B: 5 |
| Reordered input | `[+100,-30,+50]` vs. `[+50,+100,-30]` | Different prefixes, even when final sum matches |
| Duplicate | Same `eventId` twice | Handled per dedup policy; no doubled side effects |
| Upstream error | Error after second element | No further valid outputs after terminal error |
| Cancellation | Subscriber cancels at second element | Safe cleanup; does not hang waiting for mandatory `onComplete` |
| Slow downstream | Demand increments by 1 | Never emits beyond contracted demand |
| Restart | Checkpoint state + replay | Restored prefix and state do not double-count |
| Window reset | Transition to new window | Fresh seed/state per contract |
| Late event | Event for closed window | Apply published drop/revise/reopen policy |

**Critical test:** verify **all prefixes**, not only the final sum. Two pipelines can produce the same final total yet emit prefixes out of order, skip a prefix, emit an extra seed, or double-apply values on retry.

A helpful reference check is building a pure sequential `scan` (like the Java version in section 6) and comparing outputs and metadata from the Reactive version against this oracle for finite test inputs. Clearly scope the equivalence: it holds only under **the same seed, same order, same emission rules, and same error policy**.

## 16. Hands-On Exercises

### Exercise 1 — Compute Prefixes Manually to Understand Seeds

Given input `[4, -1, 3, -2]` and seed `10`, write every state; then construct three output variants: inclusive, exclusive, and seed-first.

**Reference answer:**

```text
inclusive             = [14, 13, 16, 14]
exclusive             = [10, 14, 13, 16]
seed + inclusive      = [10, 14, 13, 16, 14]
```

### Exercise 2 — Count Errors Using a Record Accumulator

Design `ErrorStats(total, warnings, errors)`. Input is the stream `INFO, WARN, ERROR, WARN`. Write the scan result after each element and show the accumulator does not rely on a shared `static` counter.

**Reference answer:**

```text
INFO  -> (1,0,0)
WARN  -> (2,1,0)
ERROR -> (3,1,1)
WARN  -> (4,2,1)
```

### Exercise 3 — Combining Keyed Scan with Deduplication

Given events in order:

```text
(A, tx-1, +100)
(B, tx-2, +40)
(A, tx-3, -30)
(A, tx-3, -30)   <- duplicate delivery
(B, tx-4, -10)
```

Design per-account state and deduplication, then predict every output if the policy **ignores already-committed `eventId`s**.

**Reference answer:** A outputs `100, 70`; B outputs `40, 30`. The second `tx-3` must not alter state; depending on the contract, it emits nothing or emits a `DUPLICATE_IGNORED` event to a separate audit stream. In distributed systems, applied-ID tables and state must be recovered consistently, not stored solely in RAM.

### Exercise 4 — Moving to `Flow` Without Breaking Contracts

Take `FlowRunningScanDemo` and design a true `Publisher<BalanceUpdated>`. Specify how to handle:

1. Downstream demand and how demand propagates upstream.
2. When the accumulator updates vs. when outputs are buffered.
3. Behavior when the buffer runs out of space.
4. Propagating `onError`, `onComplete`, and `cancel()`.
5. State scope when there are multiple subscribers or multiple keys.

**Acceptance criteria:** publisher never emits beyond demand, never drops accepted inputs against policy, never emits after terminal signals, and leaks no state when a subscriber cancels.

### Exercise 5 — Designing Safe Restarts

A scan keyed by `accountId` processed `tx-1` and `tx-2`, checkpointed at offset 10. The worker receives `tx-3`, updates state, and crashes before committing offset 11. Identify recovery scenarios that lead to right or wrong outcomes, and design a solution guaranteeing `tx-3` is not added twice.

**Hint:** distinguish durable state from RAM-only state, committed offset from uncommitted offset, and published output from pending output. Exact conclusions require defining the **transaction/checkpoint boundary** of both the framework and the sink.

## 17. Checklist Before Putting `scan` into Production Pipelines

Before finalizing a `scan` stage, answer these questions:

1. **Seed:** what is the initial state, and is the seed emitted as an output element?
2. **Input/output contract:** does the accumulator take the same type as state; is output emitted before or after updates?
3. **Ordering:** in what order do events arrive, must per-key order be preserved, and is reordering needed?
4. **State scope:** whole-stream, per-key, per-window, or per-session? When does it reset/expire?
5. **Concurrency:** who owns the state, how many firings can update the same key's state, and are races possible?
6. **Backpressure:** who controls demand and buffers; how do scan and upstream react when downstream slows?
7. **Failure:** are overflow, invalid data, upstream failures, and retries handled as data or terminal errors?
8. **Cancellation/completion:** does cancellation clean up properly, and does completion flush/finish after the final input?
9. **Replay:** how are state and offsets checkpointed in sync, and are outputs written idempotently?
10. **Observability:** can inputs, outputs, backlog, state size, latency, errors, and duplicates be measured?

In dataflow, `scan` turns **each state update** into a new data item for downstream nodes to act on. The key lies in precisely defining the seed, ordering, state scope, and emission contract. Once those are clear, the exact same principle scales from a simple Java loop and `CompletableFuture` chain to backpressure-aware Reactive Streams and distributed multi-worker stateful recovery.
