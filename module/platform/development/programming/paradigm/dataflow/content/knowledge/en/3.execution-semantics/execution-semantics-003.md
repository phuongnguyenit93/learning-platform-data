# A Single Firing and the Lifecycle of a Node

## 1. Why Must We Understand Firing Semantics?

In **Dataflow Programming**, a program is represented as **computation nodes** (node/actor/operator) and **data-carrying dependency edges**. The runtime does not necessarily execute nodes in the order they appear in source code: a node can perform work when its required data is ready, firing conditions are met, and execution resources allow. Therefore, to properly design pipelines, stream joins, scheduling, backpressure, or distributed processing, one must first understand how **a single firing** takes place.

The key distinction: a **node** is a component defined in the graph, whereas **a firing** is one instance of that component executing its computation on a specific set of inputs. A node can be long-lived and fire many times; conversely, an ordinary `CompletableFuture` represents only a single one-time completion result.

After this lesson, you will be able to:

1. Distinguish between a node, a token, *readiness*, a firing, and a task allocated by the scheduler.
2. Describe the lifecycle from waiting for inputs to emitting outputs or terminating via error/cancellation.
3. Determine when data is matched, consumed, transformed, and passed to the next node.
4. Explain firing counts in finite pipelines and continuous event streams.
5. Accurately test behavior when inputs arrive out of sync, fail, duplicate, or exceed processing capacity.

## 2. Distinguishing a Node from a Firing

Consider an order-processing pipeline:

```mermaid
flowchart LR
    O[Order request] --> A[Validate]
    A --> P[Load price]
    A --> S[Load stock]
    P --> C[Calculate quote]
    S --> C
    C --> R[Return quote]
```

`Calculate quote` is **one logical node**. When handling order `O-101`, the node may receive `price(O-101)` and `stock(O-101)` and produce a quote; that is **one firing**. When handling `O-102`, the same logical node performs another firing with a different dataset. If a run fails and is retried, that is **a new attempt** of the same logical work, and should not be implicitly assumed to have computed the result exactly once.

| Concept | Role | Example |
|---|---|---|
| Node (*node/actor/operator*) | Defines the computation and input/output ports | `Calculate quote` |
| Edge | Transfers values or expresses dependency | `Load stock → Calculate quote` |
| Token / data element | A unit of information traversing an edge in token-based models | `Stock(orderId=O-101, available=5)` |
| Readiness rule | Rule deciding whether a set of inputs is sufficient to run | Both `Price` and `Stock` for the same order are present |
| Firing | One application of a node onto a matching input set | Calculating quote for `O-101` |
| Attempt | An effort to execute a firing; may fail or be retried | Second calculation attempt after timeout |
| Instance / worker | Concrete object or process executing firings | Worker 3 running `Calculate quote` |

Do not equate a *token* with a thread, a message broker record, or an OS trigger event. A token is a data concept; it can be an in-memory value, a stream element, or a message. Nor can you assume every arriving token triggers a node immediately: a `join` operation may have to wait for multiple tokens sharing the same key.

### 2.1. Two Meanings of "Firing/Triggering" to Avoid Confusing

- **Data-ready:** required inputs and business conditions are satisfied. The node is eligible to execute per graph semantics.
- **Started at runtime:** the scheduler has assigned a worker/CPU or appropriate execution mechanism. A *ready* firing can still wait because the executor is busy or a concurrency limit has been reached.

In this document, **firing** refers to one logical processing turn; states like *ready*, *scheduled*, and *running* distinguish execution progress of that turn. There is no single mandatory state machine that every dataflow runtime implements identically.

## 3. Conditions for a Firing to Become Ready

Suppose node `C` has two inputs: price `p` and stock level `s`. For an order with key `k`, a typical *all-of* rule is:

\[
ready(C,k) = hasPrice(k) \land hasStock(k) \land guard(C,k)
\]

Here `guard` is an optional condition, e.g., the request is authenticated. This rule describes **having enough data to compute**, not asserting an idle thread is available. The execution step can be written generally:

\[
f_C(price_k,stock_k) \longrightarrow quote_k
\]

Here `k` is the *correlation key*, preventing `Price(O-101)` from being mixed up with `Stock(O-102)`. In stream systems, keys may combine a version or time window. Matching elements must follow an explicit rule: by key, position, timestamp, or business condition; **never automatically pair any two tokens just because they arrive close together**.

### 3.1. Not Every Node Waits for All Inputs

| Node type | Common firing rule | What must be specified |
|---|---|---|
| Single-input map / transform | Each valid element can trigger a firing | Are any elements filtered or dropped? |
| Two-stream zip / join | Enough elements matched by rule | Match by position, key, or window? |
| Merge | Element arrives from any of multiple streams | Is source ordering or priority required? |
| Filter / conditional routing | Takes element, checks predicate, picks branch or emits nothing | Does one input yield 0, 1, or many outputs? |
| Reduce / aggregate | Updates state on element; may emit when condition holds | How does update triggering differ from emission triggering? |
| Timer / source | External source, schedule, or demand creates elements | What initiates the very first event? |

In traditional token-based dataflow models, a firing typically **consumes** input tokens per a defined rule and **produces** output tokens. However, not all systems use that consumption model: a `CompletableFuture` shares its completed result with multiple dependent stages without "taking away" the value from other stages; a stream can deliver data to multiple subscribers via fan-out. Read the contract of the model/runtime in use to know whether data is popped from a queue, retained, copied, or read by reference.

### 3.2. Repeated Arrivals and Missing Data

Example inputs to `Calculate quote`:

```text
T0   Price(order=O-101, value=150000)  -> waiting for Stock(O-101)
T1   Stock(order=O-102, available=2)   -> cannot pair with Price(O-101)
T2   Stock(order=O-101, available=4)   -> C(O-101) is now ready
T3   Price(order=O-102, value=99000)   -> C(O-102) is now ready
```

With different keys, there are **two independent firings**. If `Price(O-101)` arrives twice, the runtime needs an explicit policy: is it a newer version update, a duplicate message to deduplicate, or two valid elements meant to produce two combinations? If `Stock(O-103)` never arrives, the system must have a deadline, timeout, expiry/window, or state cleanup mechanism; waiting sets cannot be retained forever.

## 4. Detailed Lifecycle of a Single Firing

The lifecycle below is a useful **observable model** for design and testing, rather than a universal state standard across all frameworks.

```mermaid
stateDiagram-v2
    [*] --> WAITING: Create context/receive partial input
    WAITING --> READY: Enough data and guard true
    WAITING --> CANCELLED: Expired/cancelled while waiting
    WAITING --> FAILED: Required input failed
    READY --> SCHEDULED: Selected for execution queue
    READY --> CANCELLED: Cancelled before running
    SCHEDULED --> RUNNING: Worker starts processing
    SCHEDULED --> CANCELLED: Cancelled before running
    RUNNING --> EMITTING: Computation succeeded
    RUNNING --> FAILED: Threw error/recognized timeout
    RUNNING --> CANCELLED: Cancellation accepted by task
    EMITTING --> SUCCEEDED: Output handed off per contract
    EMITTING --> FAILED: Output emission failed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| Phase | What happens? | Invariant / key questions |
|---|---|---|
| `WAITING` | Accumulates inputs and firing metadata | Must not compute result while required inputs are missing |
| `READY` | Input set and guard satisfy rule | *Ready* does not mean CPU/thread has been granted |
| `SCHEDULED` | Accepted into queue or chosen to run | Needs queue bounds and capacity-exhaustion behavior |
| `RUNNING` | Reads/holds inputs per contract, executes computation | Needs concurrency, side-effect, and deadline management |
| `EMITTING` | Prepares/hands off 0..N outputs downstream | Has output been received, stored, or durably acknowledged? |
| `SUCCEEDED` | Completes per chosen guarantee boundary | Stage "success" does not necessarily mean the whole transaction succeeded |
| `FAILED` | Cannot complete normally | Is the error propagated downstream and clearly logged? |
| `CANCELLED` | Task was cancelled per runtime semantics | Does cancellation stop I/O or undo side effects? |

Some runtimes combine `READY` and `SCHEDULED`, or stream outputs concurrently while `RUNNING`; a stream can emit **multiple outputs within one processing turn**. There are also stateful nodes that ingest elements continuously without creating a separate firing object per element. Hence, we use these phases to analyze behavior rather than forcing real APIs to expose each state verbatim.

### 4.1. When Are Inputs "Consumed"?

Three boundaries usually need to be distinguished:

1. **Received:** input has arrived at a buffer/inbox or a `Future` completes.
2. **Selected for firing:** a set of inputs is matched and assigned to the corresponding computation turn. In token models, those tokens may be removed from buffers at firing start.
3. **Processed acknowledged:** if input comes from a broker, you might only ack/commit the offset after side effects and results are persisted per policy.

These three milestones are not equivalent. A message **removed from a local queue** may still not be durably acknowledged. Conversely, a completed `Future` can typically still be read by multiple dependent stages. In particular, input-consumption, output-publication, and external-transaction boundaries are **not automatically atomic** simply because the program is represented as a graph.

### 4.2. Example Timeline Trace of One Firing

Suppose stage `Calculate quote(O-101)` runs on an executor capped at two workers:

| Time | Event | Reasonable firing state |
|---|---|---|
| 10:00:00.000 | Receive `Price(O-101)` | `WAITING` |
| 10:00:00.012 | Receive `Stock(O-101)` | `READY` |
| 10:00:00.013 | Executor accepts task, but both workers are busy | `SCHEDULED` |
| 10:00:00.047 | Worker frees up, computation starts | `RUNNING` |
| 10:00:00.050 | Produce `Quote(O-101)` | `EMITTING` |
| 10:00:00.051 | Next stage receives result per contract | `SUCCEEDED` |

The duration from receiving the first input to having all inputs reflects **dependency wait time**; from ready to running reflects **queue delay**; from running to emitting reflects **processing time**. Measuring only total time makes it hard to tell whether slowness stems from dependencies, queues, or node code.

## 5. How Many Outputs Can One Firing Produce?

Never assume "one run always produces exactly one value." For a single firing, the computation can:

- Produce **one output**: `map(price) -> discountedPrice`.
- Produce **zero outputs**: `filter` rejects an invalid element.
- Produce **multiple outputs**: split a batch into smaller records.
- Only update **internal state**: a reducer counts elements; the aggregated result is emitted on a different firing.
- Terminate **with an error**: the computation yields no successful result unless a recovery rule is explicitly defined.

When a node fans out to multiple branches, producing a result once can make **multiple downstream nodes become ready**. However, this does not mean all branches start running simultaneously: the scheduler, resource limits, and backpressure govern actual execution.

```mermaid
flowchart LR
    I[Validated request] --> F[One firing: parse order]
    F --> A[Price branch]
    F --> B[Stock branch]
    A --> J[Join by orderId]
    B --> J
    J --> Q[One firing: calculate quote]
```

**One upstream firing** can wake up two branches, yet **one firing at the join node** requires all correlated inputs. The firing count of a node cannot be inferred directly from total token counts across the entire graph.

## 6. Multiple Concurrent Firings and Node State

A pure map node can process multiple orders in parallel. If the function is `quote = f(price, stock)` with immutable inputs and no shared state, firings for `O-101` and `O-102` are relatively easy to isolate. However, a node storing total revenue or units sold has **shared state**; concurrent firings can cause race conditions.

| Node design | Risk | Control mechanism |
|---|---|---|
| Stateless/pure | Mainly resource limits, downstream synchronization | Appropriate executor/pool, in-flight limits |
| Stateful, updating a single shared variable | Lost updates, nondeterministic update order | Synchronization, sequential actor, atomic operations |
| Stateful per `orderId` | Two events with the same key update out of order | Partition by key or serialize per key |
| External side effects | Retries/duplicates may write multiple times | Idempotency keys, appropriate transactions/outbox |

There is no guarantee that two firings of the same node **automatically run sequentially**; that must be a property of the runtime or design. Likewise, "one node in the graph" does not equate to "one dedicated thread for that node."

### 6.1. Distinguishing Concurrency from Firing Count

Suppose 1,000 orders need to run `Calculate quote`, each taking 30 ms of CPU. Logically there may be 1,000 firings, yet the executor runs only some number of firings **concurrently**. The number of ready firings does not determine throughput; CPU limits, queues, service call costs, and work distribution determine actual capacity.

In systems with continuous input sources, if average arrival rate `\lambda` exceeds sustainable completion rate `\mu`, backlog tends to grow unless load is shed or throttled. Hence, you must bound pending/running firings and define how to reject, defer, or propagate backpressure upstream.

## 7. Implementing with Java `CompletableFuture`

The following Java 17 example illustrates **one firing for one order**, with two independent inputs (`Price`, `Stock`), a branch join point, phase tracing, and termination with success or failure. It uses the standard JDK with no external libraries.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NodeFiringDemo {
    record Order(String id, String sku, int quantity) {}
    record Inputs(Order order, long unitPrice, int available) {}
    record Quote(String orderId, long total) {}

    static void trace(String id, String state) {
        System.out.printf("[%s] %s on %s%n",
                id, state, Thread.currentThread().getName());
    }

    static long fetchPrice(String sku) {
        return 125_000L; // Demo: simulated result from pricing service.
    }

    static int fetchStock(String sku) {
        return 5; // Demo: simulated result from inventory service.
    }

    static Quote calculate(Inputs inputs) {
        if (inputs.order().quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (inputs.available() < inputs.order().quantity()) {
            throw new IllegalStateException("Insufficient stock");
        }
        long total = Math.multiplyExact(
                inputs.unitPrice(), inputs.order().quantity());
        return new Quote(inputs.order().id(), total);
    }

    static CompletableFuture<Quote> fire(Order order, ExecutorService pool) {
        trace(order.id(), "WAITING: price + stock");

        CompletableFuture<Long> price = CompletableFuture.supplyAsync(() -> {
            long value = fetchPrice(order.sku());
            trace(order.id(), "INPUT: price received");
            return value;
        }, pool);

        CompletableFuture<Integer> stock = CompletableFuture.supplyAsync(() -> {
            int value = fetchStock(order.sku());
            trace(order.id(), "INPUT: stock received");
            return value;
        }, pool);

        // thenCombine runs only when both Futures complete successfully.
        CompletableFuture<Inputs> ready = price.thenCombine(stock, (p, s) -> {
            trace(order.id(), "READY: matching inputs available");
            return new Inputs(order, p, s);
        });

        // thenApplyAsync dispatches the ready computation onto the executor.
        return ready.thenApplyAsync(inputs -> {
            trace(order.id(), "RUNNING: calculate quote");
            Quote quote = calculate(inputs);
            trace(order.id(), "EMITTING: output computed");
            return quote;
        }, pool).whenComplete((quote, failure) -> {
            if (failure == null) {
                trace(order.id(), "SUCCEEDED: stage completed");
            } else {
                trace(order.id(), "FAILED: " + failure.getClass().getSimpleName());
            }
        });
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<Quote> result =
                    fire(new Order("O-101", "SKU-7", 2), pool);
            System.out.println("Result: " + result.join());
            // Result: Quote[orderId=O-101, total=250000]
        } catch (CompletionException e) {
            System.err.println("Pipeline failed: " + e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
```

Save as `NodeFiringDemo.java`, compile with `javac NodeFiringDemo.java`, and run with `java NodeFiringDemo`. The `INPUT` lines may appear in different orders because the two calls are independent. `READY` can only be logged after both branches succeed; `RUNNING` can only appear after `READY`. Between `READY` and `RUNNING`, there may be wait time in the executor.

Key takeaways from the example:

1. `fire(...)` builds **one graph per order**; each call creates fresh `Future` instances. `price` and `stock` cannot be mismatched with another order because they live within the same `order` context.
2. `thenCombine` is a branch join node (*all-of*) and does not run if either input completes with an error. The error can propagate to dependent futures without running `calculate`.
3. `thenApplyAsync(..., pool)` creates a processing step after the join point; submitting the task to the pool only **registers execution**, not proving it has started running immediately.
4. `whenComplete` observes success/failure; it does not turn an error into a valid value. If the handler inside `whenComplete` throws, it can also affect the returned result, so logging/metrics should avoid throwing errors.
5. `join()` sits at the `main` boundary; blocking immediately after starting `price` before starting `stock` would accidentally serialize independent branches.

**Simulation limits:** `trace("READY")` happens inside the join callback, not as a separate event emitted by a scheduler. `trace("EMITTING")` indicates computation produced a value; it **does not confirm** an external database or broker saved/received the result. This is a finite graph; for long-running streams, you need keyed matching rules, buffer policies, and demand.

### 7.1. Changing Failures to Observe the Lifecycle Yourself

Change `fetchStock` to return `1` to force `calculate` to throw `IllegalStateException`. Then you should see `READY` and `RUNNING`, but no successful `EMITTING`; the terminal stage goes to `FAILED`. If you replace `fetchPrice` with a function that throws immediately, `thenCombine` does not call `calculate` and there is no `READY` from the join callback. Depending on how dependent stages complete, observing the error may wait for the other branch to finish; do not assume every fan-in is fail-fast.

Do not assume `CompletableFuture` guarantees cancelling source tasks: cancelling a future or timing out in the graph does not necessarily stop an ongoing thread-blocking I/O call. In real systems, you need timeouts at the I/O client, deadlines across stages, and proper resource closing/release.

## 8. How Is a Firing in Reactive Streams Different?

With `CompletableFuture`, a stage usually completes **once**. With **Reactive Streams**, the same operator can process thousands or an infinite stream of elements. Processing each element can be viewed as a logical firing of a map operator, though scheduling, buffering, and callback timing details depend on the library.

```text
Publisher
   -- onNext(item-1) --> Map operator  [firing #1] --> downstream
   -- onNext(item-2) --> Map operator  [firing #2] --> downstream
   -- onNext(item-3) --> Filter        [firing #3, may emit no output]
   -- onComplete ----> terminal signal, not an ordinary data token
```

In the `java.util.concurrent.Flow` model, a subscriber uses `Subscription.request(n)` to ask for the allowed number of elements to emit next. An element arriving in `onNext` **does not mean every downstream node fires immediately**: a join/window operator may need to hold the element awaiting related data, or downstream may lack demand yet.

| Aspect | Finite Dataflow via Future | Stream with Demand/Backpressure |
|---|---|---|
| Multiple inputs | Joins two or more one-shot results | Joins by key/time dimension, potentially many times |
| Firing | When dependent `Future` instances complete | When elements and operator rules match, subject to demand |
| Buffering | Usually finite results/tasks within the graph | Can accumulate unboundedly without explicit policy |
| Termination | Completes once with a value or error | Sequence of `onNext`, ending with `onComplete` or `onError` if finite |
| Cancellation | Cancels/cuts task chain as runtime supports | Subscription has `cancel`, requiring upstream cleanup coordination |

Backpressure regulates **how much output can be pushed downstream**, but does not by itself solve input matching, timeouts for missing token pairs, or side-effect integrity. With a *hot source* or broker, external sources may keep producing data even when subscribers haven't asked for more; bounded buffers, pause mechanisms, or explicit overload policies are required.

## 9. When a Firing Fails, Times Out, Is Cancelled, or Retries

A good testing approach inspects every exit path out of `WAITING`, `RUNNING`, and `EMITTING`:

| Issue | Expected behavior | Common mistake |
|---|---|---|
| Missing input forever | Deadline/expiry transitions to termination or supervised fallback | Holding pending state indefinitely |
| Upstream input fails | Do not run computation lacking data; propagate/transform error per contract | Turning a price-lookup error into price `0` without policy |
| Error during computation | Firing ends in failure; downstream receives no success result | Catching errors and silently writing wrong output |
| Timeout | Mark failed/cancelled per rules and attempt to free work | Assuming a timeout stopped an in-flight HTTP request |
| Retry | Create a new attempt, apply backoff/limits and idempotency | Treating retry as a fresh firing permitted to repeat side effects |
| Failure while emitting output | Retry/reconcile per commit boundary | Assuming computing a value means downstream definitely received it |
| Duplicate event | Deduplicate or handle safely by key and version | Two duplicate events create two billing writes |

### 9.1. Logical Firing vs. Execution Attempt

Suppose `Quote(O-101)` is required once from a business standpoint, yet the worker crashes right after saving the result and before acknowledging the message. The broker may redeliver the message; computation may run a second time. From the runtime's view, there were **two attempts**, even though business logic still expects **a single quote**.

```text
Request O-101
   ├─ Attempt 1: compute -> persist [OK] -> worker crashes before ack
   └─ Attempt 2: compute -> persist [idempotent no-op] -> ack
```

To achieve correct behavior, the persistence step uses `orderId` or an appropriate idempotency key, checks whether the result already exists, and ensures updates are consistent via storage transaction mechanisms. `CompletableFuture` or `Flow` **does not automatically guarantee exactly-once side effects** on databases, email, or payment systems. The guarantee scope depends on the storage system and commit/ack protocol.

### 9.2. Where Should Firings with Side Effects Live?

Two node kinds should be separated:

- **Pure calculation:** e.g., `calculate(price, stock) -> quote`. Testable via input/output, easy to retry, and easy to parallelize.
- **Side-effect stage:** e.g., `persistQuote(quote)`, `publishEvent(event)`. Needs idempotency keys, transaction boundaries, and recovery when execution happened but the acknowledgement signal was lost.

A computation firing succeeding **does not equal** the entire business workflow being committed. To confirm durability, define the success milestone at the storage node or transactional outbox, not merely when returning an object.

## 10. Observing and Testing the Lifecycle

A graph may return right results on simple cases yet fail when data arrives out of sync or concurrency climbs. Collect at least:

- **Readiness wait:** from receiving the first input to having the complete dataset for a firing.
- **Schedule queue wait:** from ready/enqueued until execution starts.
- **Execution latency:** runtime of the node's code.
- **Emission/commit latency:** from finishing computation to downstream/sink recording per contract.
- **In-flight, pending, queued:** counts of running firings, input-waiting firings, and resource-waiting firings.
- **Terminal outcomes:** counts of succeeded, failed, cancelled, timed-out; attempt/retry and duplicate counts.

For distributed tracing, attach `traceId`, `orderId`, and `attemptId` to the context; in logs, avoid exposing sensitive payload data. `orderId` correlates business events, while `attemptId` distinguishes retry attempts of the same logical firing.

### 10.1. Minimum Test Suite for a Join Node

| Test | Input arrangement | What must be proven |
|---|---|---|
| `waits_for_all` | Price arrives first; Stock arrives late | Does not compute quote before receiving Stock |
| `accepts_reverse_order` | Stock arrives first; Price arrives later | Output does not depend on arrival order |
| `matches_keys` | Price(O-101), Stock(O-102), Stock(O-101) | Joins only matching keys; never produces cross-order quote |
| `propagates_input_failure` | Price fails; Stock succeeds | Does not run `calculate`; downstream receives failure |
| `fails_on_invalid_stock` | Both inputs present, insufficient stock | Does not emit success output; failure is recorded |
| `limits_in_flight` | Thousands of concurrent requests arrive | Does not exceed configured concurrency/buffer limits |
| `expires_incomplete_join` | Price arrives, Stock never arrives | Does not hold pending state forever |
| `handles_retry_without_duplicate_commit` | Persist finishes, worker crashes before ack | Can retry without storing duplicate quotes |

Note that `matches_keys` requires an actual join function keyed by `orderId`; the `CompletableFuture` example above builds a separate graph per request and thus already isolates inputs by request, rather than simulating a stream mixing multiple keys. These are two distinct problems and should be tested separately.

## 11. Practice Exercises with Guided Answers

### Exercise 1 — Count Firings, Don't Mechanically Count Tokens

A `Join(P, S)` node receives in order `P(A)`, `S(B)`, `P(B)`, `S(A)` and joins by key, each key taking one record per port. When can it run, and how many total firings occur?

**Guidance:** after `P(A)` and `S(B)`, neither key has complete inputs. When `P(B)` arrives, the firing for `B` becomes ready; when `S(A)` arrives, the firing for `A` becomes ready. Total **two firings**, not four. The actual run order of the two firings depends on the scheduler.

### Exercise 2 — Identify Bottleneck by Phase

One firing spends 80 ms waiting for Stock, 200 ms waiting for the executor, and 3 ms computing. Will optimizing computation from 3 ms to 1 ms significantly improve latency?

**Guidance:** total time in the simple model drops from roughly 283 ms to 281 ms, while queue wait dominates. Investigate queue causes: insufficient workers, concurrency limits, overloaded dependencies, or backlog buildup. Do not increase workers blindly if upstream or downstream is already saturated.

### Exercise 3 — Adding Retry to Persistence

Order `A` is written successfully, then the connection drops before the client gets the response; the task is retried. How do you avoid duplicate writes?

**Guidance:** attach an idempotency key to the save operation, perform consistent check/write inside storage, and return the existing result on the same key. Log `attemptId` to know how many retries happened. You cannot rely solely on a `Future`'s completion state to know for sure whether a prior write succeeded.

### Exercise 4 — From One Firing to Stream Processing

Upgrade the Java example into a processor receiving multiple `Price(orderId, ...)` and `Stock(orderId, ...)` events arriving in any order. Design a pending table by `orderId`, a timeout to clean missing inputs, and a cap on pending keys. Then measure peak pending count when the source runs three times faster than processing speed.

**Guidance:** clearly separate input matching, firing logic, task enqueuing, state cleanup timeouts, and backpressure limits. A plain `ConcurrentHashMap` is insufficient if multiple threads concurrently check/remove the same key: you must handle the "both inputs present -> create exactly one logical firing" rule atomically and define a duplicate policy.

## 12. Checklist for Designing a Dataflow Node

Before putting a node into a production pipeline, answer these questions:

1. **Input contract:** what data does the node need, is each port required, and which key/version/window is used to match?
2. **Readiness:** when does a firing become ready; are there guards or extra blocking conditions?
3. **Consumption:** when are inputs read, held, or removed from buffers; what happens on failure?
4. **Execution:** how does the scheduler grant resources; what caps concurrency and queues?
5. **Output:** does each firing emit 0, 1, or many outputs; when does downstream actually receive or confirm output?
6. **State:** do firings share state; what ordering or per-key synchronization is required?
7. **Failure:** to what scope are timeout, cancellation, error propagation, retry, and idempotency guaranteed?
8. **Observability:** can you measure input wait, scheduler wait, execution time, and final outcome for every firing?

A dataflow node is fully specified when its **firing, data, lifecycle, and failure contracts** are explicit. Mastering these boundaries helps translate the same design to `CompletableFuture`, Reactive Streams, backpressured pipelines, or distributed processing while preserving dependency correctness.
