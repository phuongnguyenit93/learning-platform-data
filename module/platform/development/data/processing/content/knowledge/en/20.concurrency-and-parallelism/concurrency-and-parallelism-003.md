# Keeping Dependent Steps Running in the Right Order

In a **DATA_PROCESSING** pipeline, multiple tasks can run **concurrently** to leverage CPU, I/O, and multiple workers. However, the fact that a task *is allowed to start* does not mean it *already has sufficient data and state* to produce the right result. For example, revenue calculation must wait for record validation and unit-price loading; report publication must wait until **all** required aggregations and sink commits succeed; a refund event may need to be applied in version order for the same payment.

This lesson in the **Concurrency and Parallelism** chapter shows how to model **data dependencies, control dependencies, and commit dependencies** as a work graph; how to preserve required ordering while letting independent steps run in parallel; and how to implement this using **Java 17, Collections, Stream API, CompletableFuture, and ExecutorService**. The principles also apply to batch, micro-batch, streaming, time windows, distributed state, backpressure, retries, and result verification.

**Core message:** enforce **the ordering of mandatory relationships**, rather than forcing **every** task to run sequentially. Too few constraints cause race conditions and wrong results; too many constraints create bottlenecks, deadlocks, or lose parallel gains.

## 1. Distinguish Business Order from Execution Order

Consider an order batch. The pipeline has these steps:

1. Read source data.
2. Normalize and validate.
3. Load reference price data.
4. Join orders with prices.
5. Aggregate revenue.
6. Write to sink, and only after safe write persistence save the checkpoint / mark the run completed.

You do not need to wait for **price loading to finish** before starting **order reading and validation**, because those two are independent. However, **join** must wait for **both** validated orders **and** the price table to be ready.

~~~mermaid
flowchart TD
    A[Read orders] --> B[Validate and normalize]
    R[Load price snapshot] --> J[Join and enrich]
    B --> J
    J --> G[Group and aggregate]
    G --> V[Verify results]
    V --> S[Write and commit sink]
    S --> C[Save checkpoint / publish COMPLETED]
~~~

This is a **DAG** (*directed acyclic graph*). Each arrow means **the target step requires results or satisfied state from the source step**; it does not mean you must spawn a separate thread or intermediate file for each step.

**Correct order** does not have to be `A,B,R,J,G,V,S,C`. `R,A,B,J,G,V,S,C` can also be right. Even running `R` and `A/B` concurrently is valid as long as `J` only starts when both branches meet their preconditions.

### Why not run everything sequentially?

If reading the source and loading prices each take about 2 seconds, running them one after another takes nearly 4 seconds before joining. If they are truly independent, running them concurrently brings wait time closer to the slower branch. This is illustrative only; real gains depend on connection limits, CPU, bandwidth, and resource contention.

### Why not run everything in parallel?

If aggregation starts before the join finishes producing data, it can receive only partial records and publish an understated total. If the checkpoint advances before the sink commits, a crash right afterward can permanently lose output. The fact that "all threads ran fast" does not prove results were **published in a valid order**.

## 2. Four Types of Dependencies to Identify

| Dependency type | Nature | Example | Common mechanism |
|---|---|---|---|
| **Data dependency** | Later step consumes earlier step's output | Join needs valid facts and reference data | `thenApply`, `thenCombine`, pipeline stage |
| **Control dependency** | Later step runs only after a condition holds | Publish only when validation PASSes | Conditional stage, barrier |
| **Ordering/state dependency** | Updates to the same state need order | `accountVersion 11` after 10 | Keyed queue, sequence, state owner |
| **Durability/commit dependency** | Progress must not overtake committed data | Checkpoint after sink commit | Transactions/idempotency and commit protocol |

There are also **resource dependencies** (waiting for slots, connections, memory) and **temporal dependencies** (waiting for late events, watermarks, or timeouts). A resource dependency is not a business order; a temporal dependency cannot be inferred from thread order alone.

### Direct and transitive dependencies

If `A -> B` and `B -> C`, then `C` depends **transitively** on `A`. You do not always need an extra edge `A -> C`, yet the execution runtime must ensure `B` is marked **complete** only when its postconditions are met—not merely when an async operation was **launched**.

A common bug:

~~~java
// WRONG illustration: beginWrite() only launches an async write.
void stageB() {
    beginWrite();
    return; // Write is not committed yet, but scheduler thinks B is done.
}
~~~

Step C, depending on "B complete," will start too early. If `beginWrite()` returns a `CompletionStage`/future, B must **return the future representing the entire write** or await its outcome per protocol.

## 3. Formalizing a Valid Work Graph

Model the pipeline as a graph `G=(V,E)`:

- `V`: set of concrete stages/tasks.
- `E`: edge `u -> v` means `u` must satisfy its completion condition before `v` can start or commit.
- `indegree(v)`: number of unsatisfied direct prerequisites of `v`.

A DAG scheduler can:

1. Launch every node with zero unsatisfied prerequisites.
2. When node `u` completes **successfully and produces valid output**, record its result.
3. For each node `v` depending on `u`, decrement the count of remaining prerequisites.
4. Launch `v` only when **all** prerequisites of `v` are satisfied.
5. If a node fails, apply retry/fail/compensate policies—never mark it successful automatically.
6. Verify there are no cycles before execution.

This is the idea behind **topological scheduling**; a topological order identifies valid precedence, **not** a mandate to run all nodes serially.

### Example of an unsatisfiable cycle

~~~text
A waits for B
B waits for C
C waits for A
~~~

If all three only complete after another completes, no node can make progress. A DAG scheduler must detect the **cycle** and reject the configuration rather than waiting forever and blaming "slow source processing."

### Constraints that usually should NOT become edges

If two steps only read an immutable snapshot, mutate no shared state, and do not consume each other's outputs, adding a spurious edge lengthens the critical path. For instance, quality-metric profiling and dimension loading can run independently; only the publish stage needs both if both are release gates.

## 4. Ordering at Event, Record, Chunk, and Stage Levels Are Different Scopes

| Scope | Example constraint | Must global system order be kept? |
|---|---|---|
| **Within one record** | Parse before numeric validation; validate before summing | Causal order for that record is required |
| **Within one entity key** | Apply `orderVersion 12` after 11 when events carry deltas | Per-key ordering rule is required |
| **Across different keys** | Order A and Order B share no state | Often can run in parallel |
| **Within one chunk** | Validate before finalizing chunk partial aggregate | Internal dependencies must hold |
| **Across chunks** | Global merge waits for partials of all snapshot chunks | Run/snapshot barrier is required |
| **Across stages** | Join after both inputs meet readiness conditions | DAG dependency is required |
| **With sink/checkpoint** | Never commit progress ahead of safe output | Durability protocol is required |

Forcing every event across all partitions into **a single queue** may be correct, yet destroys scalability. Conversely, letting multiple workers update a shared `HashMap` or mutable money total without a protocol causes race conditions even if each individual record is processed accurately.

**Ask the right question:** *which tasks share data or state where ordering affects the outcome?* Those tasks are the ones requiring an ordering relation or an operation proven safe under commutativity/associativity.

## 5. "Read -> Validate -> Transform -> Aggregate" Is Not Always a Linear Chain

A typical DATA_PROCESSING pipeline can look like:

~~~mermaid
flowchart LR
    R[Read fact] --> P[Parse]
    P --> V[Validate]
    V -->|Valid| D[Dedup]
    V -->|Invalid| Q[Quarantine]
    D --> J[Join]
    X[Reference snapshot] --> J
    J --> A[Aggregate]
    A --> W[Write sink]
    Q --> K[Write quarantine]
    W --> C[Commit run]
    K --> C
~~~

There are **two output branches** with commit requirements: the valid branch and the quarantine branch. If the system requires a durable trace of every failed record, the run cannot become `COMPLETED` before **both** the main sink and quarantine sink meet their commit requirements.

If parsing expands records via `flatMap`, post-stage cardinality can exceed input count; publication dependencies must rely on **completion and verification conditions**, not naive count equality without understanding semantics.

Several steps can be fused within a single Java Stream traversal. For example, `filter -> map -> reduce` need not become three physical jobs; dependencies are preserved via dataflow and the terminal operation within one pipeline, provided there are no uncontrolled side effects.

## 6. Java Memory Model: Correct Call Order Is Not Enough When Sharing Mutable State

Consider two threads:

~~~java
// Illustrates a state-sharing bug; not a complete program.
boolean ready = false;
Map<String, BigDecimal> prices = new HashMap<>();

// Thread A:
prices.put("P1", new BigDecimal("120"));
ready = true;

// Thread B:
if (ready) {
    BigDecimal value = prices.get("P1");
    // Cannot assume Thread B always sees complete state.
}
~~~

There are two bugs here:

1. Reading/writing `ready` across threads has no synchronization mechanism.
2. `HashMap` is not designed for unsynchronized concurrent reads/writes.

In the Java Memory Model, **happens-before** defines when earlier writes are guaranteed to be visible to another thread. Relying solely on wall-clock timing ("Thread A ran before Thread B") is insufficient.

Appropriate mechanisms for establishing ordering and visibility:

- Completing and observing a `Future` via `get()`; chaining `CompletableFuture` stages to describe async dependencies.
- Proper `synchronized`/monitors when the same lock guards the data.
- `volatile` for certain simple signals/fields—**does not** turn multiple Map operations into a transaction.
- `Lock` and concurrent collections where contracts match.
- **Immutable** data safely published and shared across multiple readers.

### Do not treat `volatile ready` as magic

If `ready` becomes `volatile`, writes before A sets `ready=true` can become visible to a reader properly checking `ready`. Yet if A keeps mutating `prices` concurrently with B, a standard `HashMap` remains unsafe. Moreover, `volatile` **does not** guarantee a consistent snapshot across multiple independently mutated fields.

When refreshing a reference cache, a clear pattern is **building a complete immutable Map and atomically swapping the reference via safe publication**; if a snapshot version accompanies the Map, place both inside one immutable object and publish the whole object.

~~~java
// Pattern example; place inside a class with appropriate imports.
record ReferenceSnapshot(long version, Map<String, BigDecimal> prices) {
    ReferenceSnapshot {
        prices = Map.copyOf(prices);
    }
}

private volatile ReferenceSnapshot activeSnapshot =
        new ReferenceSnapshot(0, Map.of());

// Refresh worker: build the new snapshot completely, then publish once.
// activeSnapshot = new ReferenceSnapshot(42, newlyLoadedPrices);

// Reader: grab ONE snapshot reference and look up only against that instance.
// ReferenceSnapshot chosen = activeSnapshot;
// chosen.prices().get("P1");
~~~

This snippet illustrates publishing a JVM-local snapshot; it establishes no transaction across DBs, brokers, or processes. If the source requires **no version downgrades**, enforce version/compare-and-set checks in the snapshot manager; `volatile` alone cannot stop an old refresh from overwriting a newer refresh.

## 7. CompletableFuture: Express Dependencies Instead of Guessing Delays with Sleep

In Java, `CompletableFuture` represents a result that may arrive later and allows chaining dependent stages:

| API | Meaning |
|---|---|
| `thenApply(fn)` | Transform the previous step's **result** on success; returns a value |
| `thenCompose(fn)` | Next step **returns a future**; chains/flattens async work |
| `thenCombine(other,fn)` | Runs only when **both futures** complete successfully |
| `allOf(f1,f2,...)` | Future representing when **all futures** have finished; if any fails, the combined future completes exceptionally |
| `thenRun(...)` / `thenAccept(...)` | Runs a dependent step only on success, returning no value |
| `exceptionally(...)` / `handle(...)` | Error handling; avoid turning business errors into "fake success" |
| `join()` / `get()` | Waits for result; can block caller and throw per API contract |

**Do not** do this:

~~~java
startLoadReference();
Thread.sleep(500); // Assumes reference is ready after 500ms.
startEnrichment();
~~~

A delay is not a dependency. The source can be slower due to network, GC, retries, or backpressure. Nor should you spin-loop checking non-volatile flags or busy-wait, which creates races and wastes CPU.

### How do `thenApply` and `thenCompose` differ?

If `lookupAsync` returns `CompletableFuture<Price>`:

~~~java
// thenApply here yields a nested future, usually not intended:
CompletableFuture<CompletableFuture<Price>> nested =
        orderFuture.thenApply(order -> lookupAsync(order.productId()));

// thenCompose chains the dependency and returns Future<Price>:
CompletableFuture<Price> composed =
        orderFuture.thenCompose(order -> lookupAsync(order.productId()));
~~~

The code is **illustrative**; `orderFuture` and `lookupAsync` must be provided by the program. Use `thenCompose` when the next step is itself asynchronous so **the outer future represents the entire nested operation**, rather than completing prematurely.

## 8. Java 17: DAG Pipeline with Two Independent Branches, Ordered Join, and Checkpoint

The following **standalone** Java 17 example requires no external frameworks. The pipeline has:

- Branch A: read and validate facts.
- Branch B: load immutable price table.
- Join **only when both branches succeed**.
- Aggregate after the join.
- Write a simulated sink, and only then write a simulated checkpoint.

Save in `DependencyDagDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class DependencyDagDemo {

    record RawOrder(
            String eventId, String sku, String region, int quantity) {}

    record ValidOrder(
            String eventId, String sku, String region, int quantity) {}

    record EnrichedOrder(String eventId, String region, BigDecimal total) {}

    static List<ValidOrder> readAndValidateFacts() {
        List<RawOrder> source = List.of(
                new RawOrder("E1", "PEN", "VN", 2),
                new RawOrder("E2", "NOTE", "SG", 3),
                new RawOrder("E3", "PEN", "VN", 1));

        return source.stream()
                .map(raw -> {
                    if (raw.eventId() == null || raw.eventId().isBlank()
                            || raw.sku() == null || raw.sku().isBlank()
                            || raw.region() == null || raw.region().isBlank()
                            || raw.quantity() <= 0) {
                        throw new IllegalArgumentException(
                                "Invalid order: " + raw.eventId());
                    }
                    return new ValidOrder(
                            raw.eventId(), raw.sku(),
                            raw.region(), raw.quantity());
                })
                .toList();
    }

    static Map<String, BigDecimal> loadReferenceSnapshot() {
        return Map.of(
                "PEN", new BigDecimal("20.00"),
                "NOTE", new BigDecimal("10.50"));
    }

    static List<EnrichedOrder> enrich(
            List<ValidOrder> orders,
            Map<String, BigDecimal> prices) {

        return orders.stream().map(order -> {
            BigDecimal unitPrice = prices.get(order.sku());
            if (unitPrice == null) {
                throw new IllegalStateException(
                        "Reference missing: " + order.sku());
            }
            BigDecimal amount = unitPrice.multiply(
                    BigDecimal.valueOf(order.quantity()));
            return new EnrichedOrder(
                    order.eventId(), order.region(), amount);
        }).toList();
    }

    static Map<String, BigDecimal> aggregate(
            List<EnrichedOrder> records) {
        Map<String, BigDecimal> sums = new TreeMap<>();
        for (EnrichedOrder row : records) {
            sums.merge(row.region(), row.total(), BigDecimal::add);
        }
        return Map.copyOf(sums);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        // HashMap simulates an in-process sink, not a database.
        Map<String, BigDecimal> inMemorySink = new HashMap<>();

        try {
            CompletableFuture<List<ValidOrder>> facts =
                    CompletableFuture.supplyAsync(
                            DependencyDagDemo::readAndValidateFacts,
                            executor);

            CompletableFuture<Map<String, BigDecimal>> reference =
                    CompletableFuture.supplyAsync(
                            DependencyDagDemo::loadReferenceSnapshot,
                            executor);

            // Runs after BOTH facts and reference succeed.
            CompletableFuture<List<EnrichedOrder>> joined =
                    facts.thenCombineAsync(
                            reference,
                            DependencyDagDemo::enrich,
                            executor);

            CompletableFuture<Map<String, BigDecimal>> totals =
                    joined.thenApplyAsync(
                            DependencyDagDemo::aggregate,
                            executor);

            // Starts only after aggregate finishes.
            CompletableFuture<Void> sinkCommit =
                    totals.thenAcceptAsync(result -> {
                        inMemorySink.clear();
                        inMemorySink.putAll(result);
                        System.out.println(
                                "SINK_COMMITTED=" + new TreeMap<>(result));
                    }, executor);

            // Depends on sinkCommit succeeding.
            CompletableFuture<Void> checkpoint =
                    sinkCommit.thenRunAsync(() ->
                            System.out.println("CHECKPOINT_COMMITTED"),
                            executor);

            // Wait for DAG completion; exception propagates if any stage fails.
            checkpoint.join();
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Logical output:

~~~text
SINK_COMMITTED={SG=31.50, VN=60.00}
CHECKPOINT_COMMITTED
~~~

The fact-loading and reference-loading branches **can complete in any order**, yet `thenCombineAsync` does not run enrichment until both succeed. `sinkCommit` starts only after totals are ready; `checkpoint` runs only after `sinkCommit`. This is **dependency-driven ordering**, not `Thread.sleep` guesswork.

### Very important limitations of the example

- `HashMap` and `println` are **not** a durable sink or real checkpoint. If the app crashes, Map data is lost; end-to-end exactly-once cannot be inferred.
- The example has no distributed transaction. With DBs/brokers, use commit protocols or idempotent result keys/versions for safe replay.
- Sample rows are valid; production needs quarantine branches, schema versions, dedup, and error-record metrics.
- If reference loading fails, `joined` and downstream stages fail to complete normally; `checkpoint.join()` throws `CompletionException`. Never catch and swallow the exception while marking the run successful.
- Using a bounded-worker `ExecutorService` avoids spawning unbounded threads. The executor shuts down after pipeline completion/failure, though external resource cleanup still needs dedicated handling.
- `Map.copyOf(sums)` produces an immutable Map; its iteration order is not guaranteed like `TreeMap`, so output logging wraps with `new TreeMap<>(result)` for stable printing.
- With many input partitions or batches, **one future for the whole batch** is not always the best coordination granularity; design chunked tasks with controlled barriers/merges.
- If a stage returns `CompletableFuture<Void>` representing an async DB write, chain it via `thenCompose` so **the stage's future completes when the write actually commits**, not merely when the command is dispatched.

## 9. When Branches Converge: `allOf`, `thenCombine`, and Branch Outcomes

Suppose 4 independent chunks perform validation concurrently:

~~~java
// Structural example; assumes futures are created and managed externally.
CompletableFuture<Void> barrier =
        CompletableFuture.allOf(chunk0, chunk1, chunk2, chunk3);

CompletableFuture<Void> publish =
        barrier.thenRun(() -> publishAfterAllChunks());
~~~

`allOf` only tracks **the futures passed to it**; it does not verify that all expected chunks in the manifest are included. If `chunk3` is forgotten, the barrier can finish "cleanly" for the futures it knows about while **wrong for the actual run**.

To publish a batch, verify:

- The manifest declares the exact **set of chunks** for the snapshot/run.
- Each chunk has a committed status and output version per policy.
- All required branches, including quarantine if mandatory, have completed.
- Aggregation/merge processed each chunk's partial **once logically**.
- No chunk is marked succeeded merely because an async write was dispatched.
- Results are reconciled and the sink publishes safely.

**Do not confuse "waited for all passed futures" with "waited for all required business data."** You need both the dependency graph **and** a complete manifest/contract.

### `allOf` does not resolve run-wide failures by itself

If one future fails, the combined future completes exceptionally per API. That **does not mean** remaining tasks are immediately canceled or side effects rolled back. Fail-fast, cancellation, retries, quarantine, or rollback require explicit policies and cooperative cancellation.

For instance, one chunk might finish writing staging objects while another fails; the run does not publish, yet staging files still exist. You must clean up or safely reuse them on retry, never assuming `allOf` undoes I/O.

## 10. Side-Effect Order: Pure Computation Parallelizes Better Than Writing Results

**Pure operations** that neither read nor mutate external changing state are usually easiest to parallelize:

~~~java
var normalized = records.parallelStream()
        .map(RecordTransformer::normalize)
        .filter(RecordValidator::isValid)
        .toList();
~~~

This is a conceptual example: `records` and the helper classes are assumed to exist. It is semantically safe when mappers/predicates are independent, thread-safe, and do not rely on side-effect encounter order; memory/cost and source characteristics still apply.

Conversely:

~~~java
// WRONG example if HashMap is updated by multiple threads.
Map<String, Long> totals = new HashMap<>();
records.parallelStream().forEach(record -> {
    totals.merge(record.region(), record.amount(), Long::sum);
});
~~~

The same unsynchronized mutable `HashMap` is written concurrently. Even if switched to `ConcurrentHashMap` to avoid structural races, also check:

- Can addition overflow?
- Are duplicate events counted accurately?
- Does operation order affect business logic?
- Must aggregations retract when events are UPSERT or DELETE?
- Is exactly-once sink writing after checkpointing required?

### Using collectors for partial/group aggregation

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

record AmountRow(String region, BigDecimal amount) {}

Map<String, BigDecimal> totals = rows.parallelStream()
        .collect(Collectors.groupingBy(
                AmountRow::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        AmountRow::amount,
                        BigDecimal::add)));
~~~

This snippet is **an example meant to sit inside a class with valid `rows`**. `groupingBy` and `reducing` let the framework manage partial accumulators, avoiding sharing a mutable `HashMap` across threads. Still, validate non-null `region`/`amount`, deduplicate properly, and use suitable arithmetic. With `double`, changing addition order can alter trailing digits due to floating-point error.

## 11. Stream API: Encounter Order, `forEach`, `forEachOrdered`, and State

**Encounter order** is the stream's logical sequence if defined by its source; for example, a `List` typically has an order, whereas a `HashSet` normally guarantees no stable order.

| API/situation | Ordering meaning |
|---|---|
| `list.stream()` | Has encounter order from the List |
| `list.parallelStream().map(...).toList()` | For ordered streams, resulting List preserves encounter order per `toList()` contract |
| `parallelStream().forEach(...)` | **No guarantee** of side-effect order |
| `parallelStream().forEachOrdered(...)` | Respects encounter order if present; may reduce parallel efficiency |
| `unordered()` | Permits dropping encounter-order constraints, only when business logic allows |
| `sorted(comparator)` | Establishes element order by comparator; incurs state/sort cost |
| `distinct()` | Removes duplicate elements by `equals`; not automatically equivalent to business event dedup |

Example:

~~~java
import java.util.List;

List<Integer> ids = List.of(1, 2, 3, 4);

// Output order is not guaranteed:
ids.parallelStream().forEach(System.out::println);

// If the source is ordered, action invocation order matches encounter order:
ids.parallelStream().forEachOrdered(System.out::println);
~~~

**However, `forEachOrdered` is not a commit protocol.** It does not ensure an asynchronous write inside the action has committed before the next action starts dispatching; it does not block external writers, write checkpoints, or handle retries.

For example, if the action calls `asyncWrite(event)` and returns immediately: `forEachOrdered` only controls **action invocation order**, without waiting for `asyncWrite` futures to complete. You must chain futures or use a truly ordered queue/transaction.

### `sorted()` is no substitute for per-entity event order

If a consumer receives events with timestamps from skewed source clocks, `sorted(comparing(Event::occurredAt))` does not guarantee **business version order**. When events are deltas requiring strict order, rely on a trustworthy `entitySequence/version`; timestamps are just attributes that can collide or arrive out of order.

## 12. Concurrency Does Not Mean Parallelism

- **Concurrency:** managing multiple tasks in the same timeframe, possibly interleaving progress.
- **Parallelism:** executing multiple tasks truly simultaneously across multiple cores/workers.

A program with many futures might not use multiple CPU cores simultaneously if its executor has only one thread. Conversely, a parallel computation can still need **barriers** when combining partial results.

| Requirement | Usually parallelizable? | Condition |
|---|---|---|
| Parse/validate 1,000 independent files | Yes | Independent snapshots/files, error branch, and reconciliation |
| Join facts with immutable reference snapshot | Yes | Reference ready, records/keys independent |
| Sum across multiple partitions | Yes | Valid partial combination, clear overflow/precision |
| Apply delta v11 before v10 for same entity | No, if deltas depend on each other | Must buffer/reorder/wait for missing version |
| Write output and save checkpoint | Prep can be parallel, but commit needs protocol | Never advance checkpoint past safe output |
| Events on same key with commutative operation | Conditionally yes | Must prove associativity/commutativity and commit state |

**Do not label every operation on the same key as "must be strictly ordered."** For instance, two safe non-overflowing integer additions with no order-observing side effects can be merged in parallel. By contrast, two commands "set status = ACTIVE" and "set status = CLOSED" clearly do not commute.

## 13. Preserve Order Per Key Instead of Locking the Whole Pipeline

Suppose a stream receives these events:

| Event | orderId | entityVersion | Operation |
|---|---|---:|---|
| E1 | O-10 | 1 | Create order |
| E2 | O-11 | 1 | Create order |
| E3 | O-10 | 2 | Pay |
| E4 | O-11 | 2 | Close order |
| E5 | O-10 | 3 | Refund |

If state application requires contiguous versions, E3 must apply after E1 for `O-10`. Yet E2 and E1 belong to **two different orders**, so they can run simultaneously.

~~~text
Per-key order:

O-10: E1(v1) --> E3(v2) --> E5(v3)
O-11: E2(v1) --> E4(v2)

The two key queues can run in parallel.
Within one queue, dependent operations follow the right order.
~~~

This is commonly called **serial execution per key** or **keyed state processing**.

### Implementation options

| Approach | Idea | Scope and risks |
|---|---|---|
| Per-key queue | Tasks with the same key run one after another | Large key counts, memory for queues/tails |
| Partition by entity key | Events with the same key go to one owner | Ordering holds only per partition and producer policy |
| Keyed actor/state owner | One logical owner updates key state | Ownership transfer/rebalance requires checkpointing |
| Per-key lock | Only one thread mutates the key's state | Deadlock risk if holding locks across I/O or multiple keys |
| Optimistic version check | CAS/version at state store or DB | Conflicts require retries; cannot substitute for ordered deltas |
| Commutative/CRDT or associative op | Relaxes ordering requirement for suitable operations | Must prove contract and merge semantics |

**Never use a single global lock** when only per-`orderId` serialization is required. A global lock lines up every order, whereas per-key ordering allows many independent tasks to run concurrently.

## 14. Java 17: Per-Key Sequencer for Asynchronous Tasks

The following standalone example illustrates a **keyed task sequencer** inside **one Java 17 process**. Tasks for the same key are chained with `CompletableFuture.thenRunAsync`; tasks on different keys can run on different executor threads.

Save in `PerKeySequencerDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class PerKeySequencerDemo {

    static final class KeySequencer {
        private final Executor executor;
        private final Map<String, CompletableFuture<Void>> tails =
                new HashMap<>();

        KeySequencer(Executor executor) {
            this.executor = Objects.requireNonNull(executor);
        }

        synchronized CompletableFuture<Void> submit(
                String key, Runnable operation) {

            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(operation, "operation");

            if (key.isBlank()) {
                throw new IllegalArgumentException("Missing key");
            }

            CompletableFuture<Void> previous =
                    tails.getOrDefault(
                            key, CompletableFuture.completedFuture(null));

            CompletableFuture<Void> current =
                    previous.thenRunAsync(operation, executor);

            tails.put(key, current);

            current.whenComplete((ignored, error) -> {
                // Clean up tail only on successful completion.
                // Failure leaves the key fail-stop until the coordinator
                // performs controlled recovery.
                if (error == null) {
                    synchronized (this) {
                        if (tails.get(key) == current) {
                            tails.remove(key);
                        }
                    }
                }
            });

            return current;
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            KeySequencer seq = new KeySequencer(pool);

            CompletableFuture<Void> a1 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=1"));

            CompletableFuture<Void> b1 = seq.submit(
                    "O-11",
                    () -> System.out.println("O-11 version=1"));

            CompletableFuture<Void> a2 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=2"));

            CompletableFuture<Void> a3 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=3"));

            CompletableFuture<Void> b2 = seq.submit(
                    "O-11",
                    () -> System.out.println("O-11 version=2"));

            CompletableFuture.allOf(a1, b1, a2, a3, b2).join();
            System.out.println("ALL_KEYS_FINISHED");
        } finally {
            pool.shutdown();
        }
    }
}
~~~

A run may print lines for O-10 and O-11 **interleaved**, yet must preserve:

~~~text
O-10 version=1
... (O-11 lines may interleave)
O-10 version=2
O-10 version=3

Within O-11 alone:
O-11 version=1 precedes O-11 version=2.

ALL_KEYS_FINISHED appears after all successful tasks.
~~~

### Why does chaining futures preserve order?

Each `submit(key,operation)` reads the **key's current tail future**, then creates `current` depending on that tail. If a new task arrives before the old tail finishes, it is not invoked until the old tail succeeds. `synchronized` guards reading/replacing the tail across concurrent submitters.

If an earlier task fails, the dependent `thenRunAsync` will not run subsequent actions. The example chooses a **fail-stop per key** policy to avoid silently skipping a mandatory state update. For recovery, a real system must **flag the failed key, replay event/state from checkpoint, or move it to quarantine** per contract; the demo does not implement recovery/reset.

### Important limitations of the sequencer

1. The preserved order is **the order in which `submit` acquires the lock**, which is not necessarily event time or `entityVersion`. If a producer sends v3 before v2, the sequencer preserves the **wrong business order** unless paired with version detection/reordering.
2. Each instance only knows keys within **one JVM**. Two processes running independent `KeySequencer` instances cannot jointly guard distributed state.
3. A task must not launch async I/O and **return before the I/O commits**: `Runnable` completion does not mean external side effects completed. For async tasks, chain tails using `thenCompose` over the future representing the full I/O.
4. When a task throws an exception, dependent futures for that key never run. Without monitoring/recovery, that key can stay stuck.
5. The code has no queue size limit; if producers submit faster than workers drain, queued futures grow and can exhaust memory.
6. The code saves no durable state/checkpoint, and supports neither rebalance, event dedup, nor transactional sinks. It is an **internal coordination pattern**, not a full broker consumer.
7. If multiple keys **share the same state** (such as the same account balance), `orderId` may be the wrong lock key. Choose **the key of the invariant being protected**.

## 15. Call Order Is Not Business Version Order

Suppose records arrive in this order:

~~~text
order O-10:
   v10  -> received
   v12  -> received
   v11  -> received late
~~~

If `v12` and `v11` are **deltas depending on the prior version**, applying `v12` immediately and then `v11` is wrong—even if FIFO arrival order was preserved. You need a state machine based on **expected version**.

A possible policy:

~~~text
State currentVersion = 9
On receiving incomingVersion:

  incomingVersion <= currentVersion
      -> duplicate/stale; verify key and payload per policy

  incomingVersion == currentVersion + 1
      -> apply, increment currentVersion;
         check buffer and consecutively apply waiting versions

  incomingVersion > currentVersion + 1
      -> missing intermediate version;
         buffer / request replay / timeout per policy
~~~

If events are **full-state snapshots** and source versions are reliably ordered, you might retain only the highest-version snapshot without waiting for every intermediate version. If they are **deltas** ("subtract 100 VND," "add 1 item"), intermediate versions usually cannot be skipped.

### Duplicates and version conflicts

Two messages sharing the same `eventId` with different payloads may reflect a producer bug. Two messages sharing the same `entityVersion` with different contents may reflect a transaction conflict or namespace confusion. Never blindly pick "last arrival wins" without a source rule.

Deduplication by `eventId` is one responsibility; checking `entityVersion` order is a second responsibility; committing offsets is a third. All three mechanisms must work together, not replace one another.

### Event time can differ from business order

A device generates an event at 10:00, loses network connectivity, and sends it at 10:20; a 10:05 event may reach the consumer first. Sorting by `occurredAt` may be desired for time-series analytics, yet it does not guarantee transaction order when device clocks skew or multiple events share a timestamp.

When processing order-dependent state, prefer a **contracted sequence/revision**; when processing time windows, use event-time + watermarks/lateness; do not conflate the two goals.

## 16. Barriers in Batch: Every Required Chunk Must Finish Before Global Merge

A snapshot has 4 chunks and two stages:

~~~text
          VALIDATE                  AGGREGATE
Chunk 0:     V0 -----> local partial A0 --\
Chunk 1:     V1 -----> local partial A1 ---+
Chunk 2:     V2 -----> local partial A2 ---+--> global merge --> publish
Chunk 3:     V3 -----> local partial A3 --/
~~~

If one chunk is still RUNNING or FAILED, publishing a "full snapshot" total from the other three chunks is wrong—unless the contract explicitly publishes **PARTIAL** with labels and missing-data indicators.

### Invariants of a complete run

Let `ExpectedChunks` be the chunk set locked from the manifest:

~~~text
CommittedChunks == ExpectedChunks
NoChunkCommittedMoreThanOnceLogically
EveryCommittedChunkHasValidOutputAndSchema
AllRequiredSideOutputsCommitted
GlobalAggregate == Merge(CommittedPartialAggregates)
SinkPublished == true
OnlyThen: RunStatus = COMPLETED
~~~

Do not check `size(committed) == expectedCount` if the same chunk could write twice or the ID set could be wrong; compare the **set of identifiers** and each chunk's version.

### Global aggregation and associativity

`sum/count/min/max` can be computed locally and merged if arithmetic contracts allow. Average must merge **sum and count**, not average the averages. Exact distinct count is not the sum of per-chunk distinct counts, because the same key can appear in multiple chunks.

Operations such as global sort, sessionization, or keyed joins may require shuffling, merging, or exchanging state at chunk boundaries. Task **completion order** (V2 before V0) should not affect the result if operations are data-driven and use stable comparators.

### "Received enough files" differs from "verified source completeness"

A mutating object storage listing can omit newly arriving files; a temporary source stall can trick a job into thinking it hit EOF. A barrier only tracks chunks **it already knows about**. You need a snapshot/manifest, expected source version, counts/checksums, or a reliable source-completion marker.

## 17. Streaming: Cannot Wait for "Every Event in the Entire Source"

A continuous stream has no global end. Therefore, instead of a barrier that "processes all events," designs commonly use:

- **Per-key/partition barrier:** ensures entity-group state reaches a committed position.
- **Micro-batch/offset-range barrier:** a slice `[startOffset,endOffset)` is read, processed, and committed.
- **Window completion:** event-time windows emit per watermark/allowed lateness.
- **Reference readiness barrier:** enrich only after reference/bootstrap tables reach the required version.
- **Checkpoint barrier:** captures state at a coordinated point for consistent recovery.
- **External transaction barrier:** reports success only after the sink reaches its commit condition.

### Tumbling window example

~~~text
Window W1: [10:00, 10:05)
Window W2: [10:05, 10:10)

E1 event time 10:04:59  -> W1
E2 event time 10:05:00  -> W2 (right boundary is open)
E3 event time 10:04:58, arrives at consumer at 10:10 -> W1 if policy allows
~~~

Do not use `processingTime=10:10` to move E3 into W2. E3 may arrive after W1 has emitted a provisional result; the pipeline needs a **late update/retraction** policy, side output, or backfill.

**A watermark is not a source checkpoint.** It is a signal tracking event-time progress; it does not prove the sink committed all outputs or that a CDC reference record has been safely applied.

### Two joined streams progressing at different speeds

A temporal join between fact and reference streams may receive fact event times up to 10:10 while the reference stream has only applied prices effective up to 10:04. Joining eagerly against the latest available reference produces wrong results.

Require an explicit condition:

- Wait for reference snapshot READY or a matching log position.
- Maintain valid-time history and hold fact records in PENDING until enough information exists.
- Define corrections when reference updates arrive late.
- Never label output FINAL just because the fact branch finished emitting the window.

**Multi-source barriers must bind to real business preconditions**, not merely "two futures resolved" with incomplete data or uncommitted state.

## 18. Distributed: Partition Order, Rebalance, and Checkpoint Frontier

A multi-partition broker can provide ordering **within each partition**. You cannot compare `P0/offset=100` with `P1/offset=200` to deduce which event happened first globally.

~~~text
Partition P0:  (100,E1) -> (101,E2) -> (102,E3)
Partition P1:  (200,F1) -> (201,F2)

Worker A handles P0
Worker B handles P1
~~~

If per-`orderId` state is needed, producers and consumers must choose compatible partition keys/owners, plus version rules if multiple producers can emit out of business order. If partition counts or partitioners change, the same key can route to a different owner and state must be transferred/restored.

### Contiguous committed frontier

Suppose within P0, offsets are:

~~~text
offset 10: finished and safely written to sink
offset 11: still processing
offset 12: finished before offset 11
~~~

If a checkpoint stores **nextOffset=13** while offset 11 is not yet safe, a restart can skip offset 11. Under sequential log semantics and next-offset checkpointing, the maximum safe marker right now is **11**. Only after 11 finishes can the frontier advance past 12 and commit **13**.

You need one of:

- Sequential processing within each partition;
- Async execution that tracks pending offsets and advances a **gap-free frontier**;
- Or a transaction/checkpoint framework providing equivalent guarantees.

**Reading up to offset 13** does not mean **safely processed up to 13**. Distinguish fetched, processed, sink committed, and checkpointed.

### Rebalance and zombie workers

When P0 moves from worker A to B:

1. B must know the **committed** checkpoint position, not A's local fetch position.
2. B must restore keyed state, dedup/window state, and appropriate timers.
3. A must not keep committing state/output after losing ownership.
4. Retries or replays must be safe with an idempotent sink.
5. If state combines multiple reference/fact sources, restore from a consistent point.

**Fencing** via generation/epoch/lease or conditional writes stops old ("zombie") workers from writing after partition ownership shifts. A mutex inside one Java JVM cannot protect two processes on separate machines.

## 19. Checkpoints and Sinks: Execution Order Does Not Replace Transactions

A pipeline can apply processing in the right order and still lose or duplicate data if progress persistence is unsafe.

### Crash after sink commit, before checkpoint

~~~text
Read E100
  -> aggregate
  -> sink commit succeeds
  -> CRASH before checkpoint

Restart from old checkpoint
  -> re-read E100
~~~

If the sink runs `total = total + amount` without event-level idempotency, E100 can be added **twice**.

### Crash after checkpoint, before sink commit

~~~text
Read E100
  -> checkpoint advances past E100
  -> CRASH before sink commit

Restart skips E100
  -> output is missing
~~~

A production solution must **coordinate durable checkpoints and sinks** under a protocol:

| Approach | Purpose | Limitation |
|---|---|---|
| Shared transaction | Commit output and progress together | Only usable if systems support a common transaction scope |
| Sink upsert by event/result ID + revision | Replaying the same event creates no new output | Aggregate updates must have compatible semantics |
| Staging + atomic publish | Expose output only after everything is prepared/verified | Requires manifests, ownership, and cleanup |
| Outbox / change log | Ensure business change and event originate in the same source transaction | Relay/consumer can still replay; needs idempotency |
| Consistent state + position checkpoint | Recover DAG processing at a point | External sinks still need a commit protocol |

**Happens-before in the JVM only governs memory order and visibility within Java's memory model; it does not turn two writes to two external systems into an atomic transaction.**

### Checkpoint after error branch

If the quarantine branch must be durable, an invalid record is only considered processed once the error has been safely written to the side output per policy. Never skip an invalid record and commit the offset without preserving the reason when the contract requires auditing.

## 20. Error Recovery in a DAG: Retry, Fail-Fast, Cancel, and Partial Results

A stage failure does not necessarily affect just one thread. It can render every downstream step depending on that result **invalid**.

| Failure | Risk | Handling direction |
|---|---|---|
| Parse fails on an invalid record | Downstream silently misses records | Quarantine and reconcile, or fail run |
| Reference load times out | Join lacks trustworthy data | Retry/backoff or fail/PENDING |
| One aggregate chunk fails | Global merge misses a partial | Never publish FULL; retry chunk |
| Sink timeout, commit status unknown | Retry might double-write | Idempotency key and commit check |
| Checkpoint store unavailable | No safe recovery boundary | Do not report COMPLETED; keep output staged |
| Worker dies during async lookup | In-flight future lost | Replay from durable checkpoint |
| Event version missing | Discontinuous delta stream | Buffer/replay/timeout; never skip ahead |
| Cancel task mid-write | External side effect may remain | Cancellation does not roll back; reconcile |

### Errors must not be swallowed with default values

~~~java
// RISKY: turns price-read failure into "price 0" and lets downstream succeed.
CompletableFuture<BigDecimal> price = loadPriceAsync()
        .exceptionally(error -> BigDecimal.ZERO);
~~~

This snippet is API-illustrative only. Unless price 0 is an explicitly contracted fallback, it corrupts metrics while the system reports success. Distinguish **source-unavailable failures** from **actual zero prices**, and route errors per policy.

### Cancellation does not automatically clean up side effects

Calling `future.cancel(true)` or a timeout handler does not mean an in-flight database write rolled back. The task might ignore interruption or the external request might still complete. You need idempotency, attempt IDs, leases/fencing, or transactions to distinguish valid outputs after retries.

### `allOf` does not provide rollback

If three of four chunks wrote staging outputs and the last failed, `allOf` can fail yet the written staging files remain. Cleanup, reuse, or commit on the next run must be driven by manifests/attempts, not by hoping an exception makes everything vanish.

## 21. Deadlocks, Thread Starvation, and Thread Pools

Using futures does not automatically prevent deadlocks. A classic design flaw is **blocking on a child task inside the same saturated executor**:

~~~java
// Dangerous idea: executor has only 1 thread.
ExecutorService oneThread = Executors.newFixedThreadPool(1);

// Task A holds the slot and waits for task B.
Future<?> a = oneThread.submit(() -> {
    Future<?> b = oneThread.submit(() -> {
        // Actual work of B.
    });
    b.get(); // B cannot run because A holds the only slot.
});
~~~

This is a conceptual snippet; complete code must handle checked exceptions and executor shutdown. The hazard is **thread starvation deadlock**: the running task holds the lone thread while the task it awaits has no thread on which to run.

Mitigations:

- Express dependencies **asynchronously via `thenCompose`/`thenCombine`** rather than blocking inside a small pool.
- Never call `join()` inside tasks on the same pool if awaited tasks might still lack slots.
- Separate pools/limits for blocking I/O and CPU when architecture requires.
- Use timeouts/metrics to detect stalled progress, noting timeouts only report failure—they do not complete the work.
- Ensure the graph is acyclic and lock ordering is fixed.

### Lock inversion

If task A acquires account X's lock and waits for lock Y, while B acquires Y and waits for X, the two tasks can deadlock. When multi-key transactions are needed, enforce a **canonical lock order** or use a suitable transaction/actor mechanism; never acquire locks in arbitrary input order.

### Never hold locks across external I/O

A per-key lock protecting in-memory state updates can be useful, yet holding it across an unbounded network call can stall a hot key and pile up backlog. Separate data prep, I/O, and commit into a state machine; hold locks only while protecting the invariant.

## 22. Backpressure: Correct Ordering Must Come with Resource Bounds

A pipeline can obey every ordering rule yet fail operationally if the source emits 50,000 events/sec while the downstream stage handles 10,000 events/sec:

~~~text
Source (50k/s)
       |
       v
Unbounded queue (+40k/s) -> RAM grows without bound
       |
       v
Sink (10k/s)
~~~

Unbounded queues never self-balance a pipeline. To preserve correctness and stability:

1. Bound **queued items** and **active tasks**.
2. Signal upstream when downstream runs out of capacity so it slows down or pauses reading.
3. Partition load by key/partition; monitor hot keys and active key counts.
4. Limit DB/API lookup concurrency and connection counts.
5. Set timeouts, retries with backoff, and a retry budget.
6. When buffering events waiting for versions/references, persist to a durable state store or spill per contract.
7. Size against broker retention so consumers catch up before logs expire.

### Bounded queues in Java

A fixed-capacity `ArrayBlockingQueue` can block the producer when full:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// put(...) can block if the queue is full.
// take() can block if the queue is empty.
// Production needs timeouts, shutdown, and interrupt policies.
~~~

This is a building-block pattern, not a full pipeline. A **FIFO queue** only preserves **enqueue order** per queue rules; multiple consumers processing concurrently can still finish/commit out of order. If state requires per-key order, you still need a keyed sequencer or suitable owner/partitioning mechanism.

### Optimizing throughput without breaking dependencies

- **Pure** and independent stages can run in parallel.
- Dependent stages wait only for their **direct** inputs, not the whole system.
- Optimize hot keys specifically instead of increasing global thread count indefinitely.
- Consider local pre-aggregation before shuffling when operations are associative.
- Separate CPU, I/O, and sink limits; measure the true bottleneck.
- Never shrink TTLs/windows or skip checkpoints just to avoid backpressure if doing so breaks semantics.

## 23. Verifying Ordering with Invariants Instead of Trusting Logs

Essential invariants:

### Stage dependencies

~~~text
For each publishedResult:
    validatedInputExists == true
    referenceVersionIsReady == true
    aggregateStageSucceeded == true
    requiredSideOutputsCommitted == true
    sinkCommitSucceeded == true
    checkpointNotAheadOfSafeOutput == true
~~~

### Per-key versioned state

For sources with contiguous versions where deltas require every event:

~~~text
appliedVersions(key) = v_start, v_start+1, ..., v_current
NoMissingRequiredVersion(key)
NoDuplicateLogicalEventApplied(key)
~~~

If the source permits full-state replacement, the invariant may differ: `currentVersion` is non-decreasing and the latest version's payload is valid, without claiming full intermediate history reconstruction.

### Batch barrier

~~~text
CommittedChunkIds = ExpectedChunkIds
AggregateFinal = merge(exactly_one_committed_partial_per_chunk)
RunStatus=COMPLETED only after sink and required metadata commit
~~~

### Per-partition checkpoint

If offsets 10 and 12 are safely processed while 11 is not yet safe, do not commit next offset 13 if restoring from 13 would lose offset 11. Advance a **gap-free frontier** matching the source protocol.

### Correctness vs. determinism

A commutative operation can yield the same result even when task order varies. Yet a `double sum` can drift in the last few digits under different addition orders; define tolerance rules or exact arithmetic if business requires. An algorithm can be semantically correct even if task logs interleave differently.

Conversely, a pipeline whose output **looks stable** in small tests can still harbor a race condition that tests haven't triggered yet.

## 24. Testing Matrix for Concurrency, Dependencies, and Recovery

| Test case | Scenario | Expectation |
|---|---|---|
| Two independent branches | Reference loads slowly, facts validate fast | Join runs only when **both** are ready |
| Inverted completion order | Reference finishes before facts | Identical result to facts finishing first |
| Reference branch failure | Future throws exception | No fake join/publish; checkpoint does not succeed |
| Fact branch failure | Fatal validation error | No aggregation as complete data |
| Uncommitted async write | Function returns right after sending request | Downstream does not treat sink as committed |
| Slow quarantine branch | Main sink finishes, side output uncommitted | Run not marked complete if quarantine is required |
| Missing chunk | Manifest expects 4, only 3 futures created | Barrier must not treat run as complete |
| Duplicate attempt | Chunk 2 retried, two staging outputs exist | Only one authoritative attempt committed |
| `allOf` one branch fails | Other branches had side effects | Run fails/partials per policy; staging handled safely |
| 3 updates on same key | v1,v2,v3 submitted in order | Per-key actions run v1→v2→v3 |
| Two keys | O-10 and O-11 | Can interleave/run in parallel; each key keeps order |
| Out-of-order versions | v1,v3,v2 | Buffer/replay or full-state policy; never apply delta out of order |
| Duplicate event ID | Same event at two offsets | Logically applied once |
| Same version different payload | Conflicting v3 | Quarantine/fail; never "last arrival wins" |
| Parallel `forEach` | List 1,2,3,4 | Do not rely on print order |
| `forEachOrdered` + async write | I/O called in order but commits out of order | Do not mistake for guaranteed sink order |
| Shared mutable `HashMap` | Multiple workers writing concurrently | Test exposes failure; switch to collector/state owner |
| Cache refresh during reads | Reference v1→v2 | Readers use snapshot per policy; no mixed fields/versions |
| Single-thread future deadlock | Task A waits on B in same pool | Non-blocking design, plus diagnostics |
| Unbounded queue growth | Source faster than sink | Backpressure and RAM bounds hold |
| Hot key | One key dominates events | Preserves order; backlog measured and bounded |
| Out-of-order offsets | P0: 10 done, 11 pending, 12 done | Checkpoint does not pass offset 11 |
| Two partitions | P0/P1 have separate offsets | Checkpoint per partition |
| Sink commits, checkpoint crashes | Replays old position | Sink does not double-apply via idempotency |
| Checkpoint before sink | Crash right before write | No lost event/partial |
| Rebalance | Partition switches worker | Restores state/frontier accurately |
| Zombie worker | Old owner keeps writing | Fencing/conditional write blocks stale write |
| Tumbling window boundary | Event right at 10:05 | Assigned to `[10:05,10:10)`, not prior window |
| Late event | 10:04 event arrives at 10:10 | Lateness/retraction per policy |
| Early fact, slow reference | 10:08 order, new price hasn't arrived | Wait/provisional/correction; no wrong final |
| Permanent retry failure | Downstream depends on failed task | Never mark completed with default fallback |
| Verified empty input | Zero records, snapshot finalized | Run can complete empty per policy |
| Temporarily idle source | No new records yet, source not finalized | Never treat idle as EOF/full completion |
| Nondeterministic scheduling | Repeat test across many interleavings | Identical business result despite varying log order |

### Deliberately provoking races

Design test harnesses with:

- `CountDownLatch` or test barriers forcing tasks to complete in two opposite orders;
- A fake reference store capable of delaying responses;
- A fake sink with modes for "committed but ACK lost" and "checkpointed then process crashed";
- Fixed snapshots, explicit event IDs, and expected versions;
- Accounting for all missing/duplicate/conflict cases, reconciling output against a single-thread reference implementation;
- Stress tests with many keys, one hot key, near-full queues, and tiny executors.

**Never** treat `Thread.sleep` in production as synchronization; in tests delays can help expose races, though latches/barriers provide far better controllability and reproducibility.

## 25. Observing Progress and Alerting on Bottlenecks

| Metric | Purpose |
|---|---|
| `pipeline_stage_started_total{stage}` | How many times a stage was scheduled |
| `pipeline_stage_succeeded_total{stage}` | Stages genuinely completed successfully |
| `pipeline_stage_failed_total{stage,reason}` | Which boundary failed |
| `pipeline_dependency_wait_seconds{stage}` | Time spent waiting on prerequisites |
| `pipeline_running_tasks` | Currently running tasks |
| `pipeline_queued_tasks` | Currently queued tasks |
| `pipeline_executor_active_threads` | Executor saturation |
| `pipeline_backpressure_seconds_total` | Duration upstream was throttled |
| `pipeline_key_queue_depth` | Backlog by key/hot-key distribution, avoiding high-cardinality labels |
| `pipeline_ordering_gaps_total` | Missing or out-of-order versions/offsets |
| `pipeline_duplicate_events_total` | Replayed events handled as no-ops |
| `pipeline_stale_version_rejected_total` | Stale versions blocked |
| `pipeline_dependency_cycles_total` | Cyclic DAG configurations |
| `pipeline_barrier_wait_seconds` | Delay waiting on missing chunks/branches |
| `pipeline_checkpoint_lag_records` | Fetch progress ahead of safe commit progress |
| `pipeline_checkpoint_failures_total` | Checkpoint failures |
| `pipeline_sink_commit_failures_total` | Output commit failures |
| `pipeline_rebalances_total` | Partition ownership transfers |
| `pipeline_late_events_total` | Late-arriving event-time events |
| `pipeline_result_reconciliation_failures_total` | Results diverging from reference invariants |

Do not put specific `eventId`, `orderId`, or customer IDs into metric labels because of high cardinality. Record them in access-controlled logs/traces/audits to trace task, attempt, key, version, partition, offset, and dependency stage.

### High-priority alerts

- Stage is RUNNING with **zero progress** and a saturated executor.
- Queued tasks grow continuously; dependency wait times breach SLA.
- Checkpoints stall while fetched offsets keep advancing.
- A key queue for an entity enters fail-stop or has a prolonged version gap.
- `reference READY=false` while enrichment writes FINAL outputs.
- A run is missing chunks yet output is tagged COMPLETED.
- Sink commit fails after the coordinator already marked the stage succeeded.

Metrics should answer: **are we blocked on business preconditions, blocked on resources, or waiting on error recovery?** Never try to fix all three simply by adding threads.

## 26. Common Mistakes

1. **Running all stages in parallel and using sleep to wait.** Sleep does not prove dependencies are met.
2. **Forcing all stages to run sequentially even when independent.** Lengthens the critical path and hurts throughput.
3. **Treating a "created" future as ready data.** You must await successful completion of the future.
4. **Using `thenApply` on a future-returning task without flattening.** The outer future can finish early.
5. **Treating `allOf` as complete input without a manifest.** Missing a chunk can still "wait for all known futures."
6. **Swallowing exceptions with uncontracted default values.** Join fails silently while checkpoint reports success.
7. **Using a shared mutable `HashMap` in `parallelStream().forEach`.** Races and non-thread-safe data structure.
8. **Assuming `volatile` turns multiple operations into a transaction.** It only provides specific visibility rules.
9. **Assuming `forEachOrdered` synchronizes async I/O commits.** It only constrains action invocation to encounter order.
10. **Treating broker arrival order as business version order.** Events can be delayed or cross partitions.
11. **Using a global lock instead of per-key sequencing.** Creates unnecessary contention.
12. **Using an in-JVM per-key sequencer to infer multi-worker global order.** Lacks owner/partition coordination.
13. **Ignoring version gaps for delta updates.** Corrupts state despite FIFO processing.
14. **Blocking inside a task waiting on a child task in a thread-starved executor.** Thread starvation deadlock.
15. **Leaving queues/pending futures unbounded.** Memory grows with backlog.
16. **Counting chunk attempts as completed chunks.** Retries can multiply results.
17. **Marking a stage succeeded as soon as an async write starts.** Downstream runs prematurely.
18. **Checkpointing fetched position instead of committed frontier.** Can skip incomplete records.
19. **Using watermarks as source or sink checkpoints.** Two different concepts.
20. **Assuming Java happens-before means atomic distributed commit.** Does not protect two independent storage systems.
21. **Canceling a future and assuming all side effects rolled back.** External I/O may already be persisted.
22. **Failing to fence workers after rebalance.** Old and new owners commit concurrently.
23. **Retrying data-error records infinitely.** Blocks the entire partition/key.
24. **Reading logs chronologically to verify order.** Concurrent thread logs interleave even when business invariants hold, or vice versa.
25. **Checking only final totals while ignoring missing/duplicate records.** Arithmetic errors can offset and hide each other.

## 27. Checklist for Designing Dependent Steps

- [ ] Listed stages/tasks and drawn an **acyclic DAG**.
- [ ] Every edge has clear meaning: output needed, condition, state order, reference readiness, or sink commit.
- [ ] **Independent** steps are not forced to wait unnecessarily on each other.
- [ ] Dependent steps await the **future representing actual work completion**, not just I/O dispatch.
- [ ] Distinguished **per-record, per-key, per-partition, per-chunk, per-stage, and per-run ordering**.
- [ ] For versioned keyed state, defined handling for duplicates, stale events, gaps, replays, and conflicts.
- [ ] Used immutable data, safe collectors, or synchronization whenever mutable state is shared across threads.
- [ ] With Java Stream API, identified encounter order and avoided unsafe side effects in `parallelStream`.
- [ ] With `CompletableFuture`, used `thenCompose`/`thenCombine`/`allOf` appropriately and handled exceptions.
- [ ] No blocking wait on child tasks inside an executor prone to starvation; timeouts and deadlock diagnostics in place.
- [ ] Bounded queues, task/in-flight limits, and backpressure configured.
- [ ] Batch runs have a manifest verifying all chunks and required branches before merge/publish.
- [ ] Streaming jobs have event-time/window policies, watermarks, late-data rules, and reference readiness.
- [ ] Partitioned logs checkpoint **per partition**, never advancing past safely processed offsets.
- [ ] Designed state restore, rebalance, fencing, and stable key distribution.
- [ ] Outputs, mandatory quarantine, and checkpoints coordinate commits; retries are idempotent.
- [ ] Tests deliberately invert completion order, inject missing versions, crash/retry, hot keys, and idle sources.
- [ ] Data reconciliation and metrics track dependency waits, queues, checkpoints, lag, failures/retries, and sink commits.
- [ ] Never tag COMPLETED/FINAL when a mandatory dependency is missing or uncommitted.

**Takeaway:** **Keeping dependent steps running in the right order** does not mean turning a pipeline into one giant sequential loop. Let independent work run concurrently, while connecting steps that share data/state or require commits via **DAGs, futures, keyed sequencing, barriers, and matching checkpoint/sink protocols**. In **DATA_PROCESSING**, correctness must be proven from data contracts, version ordering, committed state, and reconciliation invariants—not from `Thread.sleep`, log timestamps, or active thread counts.
