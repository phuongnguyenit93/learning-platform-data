# Relationship Between Stream, Gatherer, ScopedValue, and Concurrent Tasks

## 1. Four Concepts, Four Roles in Modern Java Applications

A Java service typically receives a request, attaches **request/tenant/trace** metadata, queries multiple data sources, and then normalizes and aggregates the results. These steps may look like a single "pipeline", yet they represent **two independent problems**:

- **Which transformations does the data pass through?** `Stream` and `Gatherer` describe a *flow of elements* and its transformations (filtering, mapping, windowing, running totals, concurrent mapping).
- **Which thread executes the work, whose context applies, and when does it finish?** `ScopedValue` carries **read-only context** across an execution scope; **virtual threads** provide lightweight threads for I/O-waiting tasks; and **structured concurrency** groups **child tasks with related lifecycles** into a scope managing results, errors, and cancellation.

No single mechanism automatically replaces the others. `Stream` **is not a thread pool**; `Gatherer` **is not a general-purpose scheduler**; `ScopedValue` **does not parallelize tasks**; and spawning multiple virtual threads **does not automatically establish parent–child structure, propagate context, or enforce proper cancellation policies**.

The lesson **"Relationship Between Stream, Gatherer, ScopedValue, and Concurrent Tasks"** belongs to the **Java 23 Orientation** chapter of module **JAVA_VERSION_JAVA23**. Per the module scope, we examine enhancement directions introduced around **Java 23** while **using only approaches still applicable in modern Java**, distinguishing stabilized features from previews that continue evolving. Copying raw Java 23 preview APIs into JDK 27 applications is not recommended.

> **Verification status as of November 29, 2026:** In **JDK 23**, `Stream Gatherers` was **2nd preview — JEP 473**, `Scoped Values` was **3rd preview — JEP 481**, and `Structured Concurrency` was **3rd preview — JEP 480**. Today, **Stream Gatherers is final since JDK 24 — JEP 485**, and **Scoped Values is final since JDK 25 — JEP 506**. **Structured Concurrency remains in its 7th preview in JDK 27 — JEP 533**, requiring `--enable-preview` for code that uses it. **Virtual threads have been final since JDK 21 — JEP 444**. These milestones govern API selection, flags, and example versions.

**After this lesson, you will be able to:**

1. Accurately explain the difference between **data** (`Stream/Gatherer`) and **context/execution lifecycle** (`ScopedValue`, structured tasks).
2. Know when to choose `map/filter/collect`, built-in `Gatherers`, `mapConcurrent`, or `StructuredTaskScope`.
3. Propagate **one-way, time-bounded** request context without misusing `ThreadLocal` or mutable globals.
4. Understand precisely the **`ScopedValue` inheritance mechanism** in structured child tasks, and why it **must not be assumed** to work on arbitrary executors or `mapConcurrent` workers.
5. Build pipelines that **run on JDK 25+ without preview**, alongside a separate demo of **JDK 27 preview `StructuredTaskScope`**.
6. Design tests covering ordering, exceptions, cancellation, throughput, concurrency limits, and tail latency.

Background sources: [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html), [JEP 473](https://openjdk.org/jeps/473), [JEP 481](https://openjdk.org/jeps/481), [JEP 480](https://openjdk.org/jeps/480).

## 2. A Diagram to Keep Data Layers Separate from Task Layers

```mermaid
flowchart TB
    A[HTTP / message / batch request] --> B[Bind RequestContext using ScopedValue]
    B --> C{Multiple independent I/O calls?}
    C -->|Yes: parent-child relationship| D[StructuredTaskScope: fork -> join -> close]
    C -->|No| E[Run sequentially or as a single task]
    D --> F[Collect completed results]
    E --> F
    F --> G[Stream: filter / map / sort]
    G --> H[Gatherer: window / scan / fold]
    H --> I[Output or aggregate]
    G --> J[mapConcurrent: transform elements using virtual threads]
    J --> H
    B -. ScopedValue inherited by subtasks created by StructuredTaskScope .-> D
```

**Layering by question:**

| Question | Tool to consider | What that tool **does not solve on its own** |
| --- | --- | --- |
| Need to filter, transform, collect, or compute over elements? | `Stream` | Does not manage the lifecycle of a group of I/O tasks |
| Need windows, running totals, or stateful intermediate ops? | `Stream.gather(Gatherers...)` | Does not authenticate users or set request-wide deadlines |
| Need to run an **independent function per element** on at most N virtual threads? | `Gatherers.mapConcurrent(N, mapper)` | Does not provide a task tree, task-group policies, or guaranteed automatic context propagation |
| Need request context valid only within a dynamic scope? | `ScopedValue` | Does not spawn threads or block attackers from accessing data |
| Need to fork two service calls and cancel the other if one fails? | `StructuredTaskScope` with appropriate policy | Still **preview** on JDK 27; requires matching-release code |
| Need to launch an independent blocking I/O task on a lightweight thread? | Virtual thread / executor | Does not automatically inherit caller `ScopedValue`s or enforce structured lifecycles |

A valid pipeline may need **no** `StructuredTaskScope` if it processes only in-memory lists, and **no** `Gatherers.mapConcurrent` if it performs fast sequential work. Introduce extra mechanisms only when a concrete need demands them.

## 3. API Lifecycle Table: Java 23 vs. Modern JDKs

| Component | **Java 23** status | Finalization / subsequent change | **JDK 27** status | Current adoption guidance |
| --- | --- | --- | --- | --- |
| `java.util.stream.Stream`, `map/filter/collect` | **Stable** since Java 8 | Continues evolving | **Stable** | Default choice for suitable data transformations |
| `Stream.gather`, `Gatherer`, `Gatherers` | **2nd Preview**, JEP 473 | **Final in JDK 24**, JEP 485 | **Stable**, no preview | Use from JDK 24+ |
| `ScopedValue` | **3rd Preview**, JEP 481 | **Final in JDK 25**, JEP 506 | **Stable**, `where(...).run/call` API | Use from JDK 25+ for read-only context propagation |
| `StructuredTaskScope` | **3rd Preview**, JEP 480 | Substantial API changes across previews | **7th Preview**, JEP 533 | Use only when accepting **target-release** preview dependency |
| Virtual threads, `Thread.ofVirtual()` | **Stable** since JDK 21 | JDK 24 improved `synchronized` handling per JEP 491 | **Stable** | Suited for blocking I/O; does not speed up CPU-bound work by itself |
| `Executors.newVirtualThreadPerTaskExecutor()` | **Stable** | Lacks structured concurrency semantics | **Stable** | Use when executor model fits; manage context and lifecycle explicitly |

**Critical source-compatibility note:** Code calling `ScopedValue.runWhere` from JDK 23 or `new StructuredTaskScope.ShutdownOnFailure()` from older previews is **not** current syntax for JDK 27. `ScopedValue` now uses `ScopedValue.where(KEY, value).run/call`, while **JDK 27's `StructuredTaskScope`** is an **interface** created via `StructuredTaskScope.open(...)`. Never put changed preview names into new production code.

**Rules for `--enable-preview`:**

- For **JDK 23 previews**, related code requires `javac --enable-preview --release 23 ...` and `java --enable-preview ...` on **JDK 23**. Use only to reproduce history; **avoid creating new dependencies on old previews**.
- **Gatherers** on JDK 24+ and **ScopedValue** on JDK 25+ are **final** APIs requiring no preview flags.
- For **JDK 27 Structured Concurrency**, compile **using JDK 27** with `javac --enable-preview --release 27 ...` and run with `java --enable-preview ...`. Preview code may need edits when moving releases.

## 4. `Stream`: Describing Data, **Not Automatically Running Concurrently**

`Stream<T>` is a **pipeline** made of a source, intermediate operations, and a terminal operation:

```java
import java.util.List;

List<Integer> ids = List.of(7, 2, 8, 5, 4);
List<Integer> selected = ids.stream()
        .filter(id -> id % 2 == 0)
        .map(id -> id * 10)
        .toList();
// selected = [20, 80, 40]
```

**Important distinctions:**

1. `filter`/`map` are **intermediate** and typically **lazy**: without a terminal operation such as `toList`, `count`, `forEach`, or `reduce`, the pipeline does not execute as expected.
2. `stream()` defaults to **sequential**; having many elements does not mean they run across multiple threads.
3. `parallelStream()` or `stream().parallel()` can split work, yet obeys **partitioning/reduction rules** and is rarely efficient for many blocking I/O calls.
4. A `Stream` is **single-use**: after a terminal operation, create a fresh stream if further runs are needed.
5. For standard transformations, lambdas should be **stateless and non-interfering**, avoiding mutating the source or sharing unsynchronized mutable state.
6. A `Stream` may hold closeable resources such as `Files.lines(path)`; use `try-with-resources` when the source requires it. `Stream.toList` does not automatically close underlying files or connections.

**Antipattern to avoid:**

```java
// Do not use in real code: shared mutable state across elements
// can break if the pipeline switches to parallel.
java.util.ArrayList<Integer> sink = new java.util.ArrayList<>();
List.of(1, 2, 3).parallelStream().forEach(sink::add);
```

A better approach is letting a terminal collector build the target structure, e.g., `stream().map(...).toList()` or `collect(Collectors.toList())`. Lists returned by `Stream.toList()` are **unmodifiable** per current Java contracts.

## 5. `Gatherer`: Extending Intermediate Operations with Stateful Logic

For many transformations, `map`, `filter`, `flatMap`, `distinct`, and `reduce` suffice. However, certain problems **are hard to express as independent per-element transforms**:

- Grouping adjacent elements into **fixed or sliding windows**.
- Emitting **running totals** after each element (prefix scan).
- Collapsing all inputs into **one final result** as an intermediate operation.
- Letting one pipeline step process elements concurrently with a **cap on active tasks**.
- Writing a **custom intermediate operation** holding state per pipeline evaluation.

`Stream.gather(gatherer)` handles these cases. The `Gatherer<T,A,R>` contract lets a stage accept elements of type `T`, maintain state of type `A` if needed, and push elements of type `R`. Multiple gatherers compose via `andThen` or chained `gather` calls.

### 5.1. Built-in Gatherers Still Applicable in JDK 27

| Gatherer | Role | Example and notes |
| --- | --- | --- |
| `Gatherers.windowFixed(n)` | Groups encounter-order elements into batches of up to `n` | `[1,2,3,4,5]` with `n=2` → `[[1,2],[3,4],[5]]` |
| `Gatherers.windowSliding(n)` | Sliding windows in encounter order | `[1,2,3,4]` with `n=2` → `[[1,2],[2,3],[3,4]]` |
| `Gatherers.scan(initial, f)` | Emits **accumulated results after each element** | `[1,2,3]` → `[1,3,6]` with addition |
| `Gatherers.fold(initial, f)` | Reduces sequentially to **one final value** | Prefer `reduce` when standard reduction already fits cleanly |
| `Gatherers.mapConcurrent(n, mapper)` | Calls mapper concurrently using **virtual threads** up to the concurrency limit | Preserves **result encounter order**, though internal completion order may vary |

`windowFixed/windowSliding` emit **unmodifiable** `List`s per API contract. Very large window sizes can allocate substantial memory; bound `n` and input sizes, especially for user-supplied data.

### 5.2. Short Example, Running on **JDK 24+** Without Preview

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherersBasics24 {
    public static void main(String[] args) {
        var fixed = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        var sliding = Stream.of(1, 2, 3, 4)
                .gather(Gatherers.windowSliding(2))
                .toList();

        var running = Stream.of(1, 2, 3)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println("fixed=" + fixed);
        System.out.println("sliding=" + sliding);
        System.out.println("running=" + running);
    }
}
```

```bash
javac --release 24 GatherersBasics24.java
java GatherersBasics24
```

Expected output:

```text
fixed=[[1, 2], [3, 4], [5]]
sliding=[[1, 2], [2, 3], [3, 4]]
running=[1, 3, 6]
```

**Do not pass `--enable-preview`** for `Stream.gather` on JDK 24+. This example **requires neither** `ScopedValue` nor threads, keeping **data transformation** clearly separate from **context propagation / task spawning**.

### 5.3. Custom `Gatherer`: Only When Built-in APIs Fall Short

For a custom gatherer, the processing lifecycle consists of:

| Hook | Role |
| --- | --- |
| `initializer` | Creates state for an evaluation/partition |
| `integrator` | Consumes an element, updates state, and optionally calls `push` downstream |
| `combiner` | Merges partition states when the gatherer supports parallel execution |
| `finisher` | Emits final results or cleans up state |

Example **sequential** gatherer accumulating numbers into growing string snapshots (architecture demo; use `scan` in production):

```java
import java.util.ArrayList;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

var gatherer = Gatherer.<Integer, ArrayList<Integer>, String>ofSequential(
        ArrayList::new,
        (acc, value, downstream) -> {
            acc.add(value);
            return downstream.push(acc.toString());
        });

System.out.println(Stream.of(2, 4, 6).gather(gatherer).toList());
// [[2], [2, 4], [2, 4, 6]]
```

This snippet belongs inside a method with imports, not as a standalone `.java` file. **Crucial point:** `ofSequential` declares a **sequential stateful integrator**; never tack on `parallelStream` assuming the `ArrayList` state is thread-safe. A custom gatherer supplying a `combiner` must satisfy state-merging invariants, ordering, and cancellation semantics to behave safely in parallel.

For standard running accumulation, **prefer `Gatherers.scan`** over managing an `ArrayList` yourself. Write custom gatherers only when built-ins cannot cleanly express the logic or special downstream/short-circuit control is required.

## 6. `mapConcurrent`: The Boundary Between Data Pipelines and I/O Tasks

`Gatherers.mapConcurrent(maxConcurrency, mapper)` uses **virtual threads** to run `mapper` concurrently across elements while **preserving encounter order** for downstream outputs. It sits at the boundary between `Stream` and concurrency.

Example:

```java
var responses = requests.stream()
        .gather(Gatherers.mapConcurrent(8, request -> fetch(request)))
        .toList();
```

**Read the contract carefully:**

- `8` is the **desired concurrency cap** for this single gatherer, **not** a JVM-wide cap on concurrent threads or requests.
- `mapper` runs on **virtual threads**; internal completion speeds may vary, yet **output elements preserve encounter order**.
- `mapConcurrent` suits **blocking I/O** (with bounded downstream load) far better than tiny CPU-bound operations.
- When downstream short-circuits or a mapper fails, in-flight tasks undergo **best-effort cancellation**, with no guarantee every remote I/O call aborts immediately.
- When a mapper throws an exception, the API propagates it as a `RuntimeException` per contract and attempts to cancel remaining tasks. **Never** swallow errors or return partial results without a policy.
- Never pass `maxConcurrency <= 0`; the API throws `IllegalArgumentException`.
- Concurrency **does not** automatically provide authentication/authorization, transaction boundaries, group deadlines, or correlation IDs.

**Understanding backpressure accurately:** active mappers can be capped by `maxConcurrency`, yet **a stream pipeline is not a message broker with unbounded buffering, built-in retries, or rate limiting**. Other incoming requests in the service also spawn tasks. Multi-request systems need a **global concurrency budget**, timeouts, circuit breakers, and explicit downstream rate limits.

### 6.1. `parallelStream` Does Not Equal `mapConcurrent`

| Property | `stream().parallel()` | `gather(Gatherers.mapConcurrent(n, f))` |
| --- | --- | --- |
| Scheduling mechanism | Parallel stream execution, typically via ForkJoin | Virtual threads up to `maxConcurrency` |
| Typical use case | Partitionable CPU-bound work, associative operations | Many independent calls, usually blocking I/O |
| Bounding layer | Stream/runtime parallelism pool | The `n` cap for this specific gatherer |
| Encounter order | Depends on operations/terminals and ordered constraints | Preserves result order for ordered streams |
| Task-group error/cancel/deadline policy | Not a task-scope API | Also **not** a general `StructuredTaskScope` |

**Avoid combining `parallel()` with `mapConcurrent` just to be "twice as parallel"**. Doing so adds scheduling overhead, spikes downstream load, and muddies ordering and thread safety with zero proven benefit.

## 7. `ScopedValue`: Scoped Read-Only Context, **Not a Queue**

`ScopedValue<T>` passes data **from a caller down to methods invoked within the same dynamic scope** without threading that parameter through every API signature. It fits:

- Trace/request IDs and correlation metadata.
- Tenant ID, locale, or **already-authenticated** request details.
- Read-only transaction context or configuration within one execution.

At runtime:

```java
private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

ScopedValue.where(TRACE_ID, "trace-42").run(() -> {
    System.out.println(TRACE_ID.get()); // trace-42
});
// Outside the dynamic scope, TRACE_ID no longer holds that binding.
```

This is a **final API on JDK 25+**. A `ScopedValue` is created with `newInstance()`, temporarily bound via `ScopedValue.where(key, value).run(...)` or `.call(...)`; `get()` returns the value bound on the **current thread**, `isBound()` checks whether a binding exists, and `orElse()` supplies a fallback.

### 7.1. "Immutable Binding" Does Not Mean "Immutable Object"

A `ScopedValue` binding to an object cannot be reassigned via `set()` within that scope. **However, the bound object itself can still be mutable if you intentionally pass one**, breaking thread safety when shared. Therefore:

```java
// Good: RequestContext is a record holding immutable data.
record RequestContext(String requestId, String tenantId) { }
static final ScopedValue<RequestContext> CTX = ScopedValue.newInstance();
```

Never bind a mutable `HashMap` shared across requests assuming `ScopedValue`'s lack of a setter makes everything thread-safe. If context references mutable structures, enforce proper synchronization/ownership or switch to immutable snapshots.

### 7.2. Scoped Bindings Are Context, **Not Proof of Authorization**

A `tenantId` or `principal` inside a `ScopedValue` is just **data** the application chose to bind. It **does not** verify JWTs, grant file access, or automatically prevent cross-tenant reads. Authentication and authorization must happen at a **trusted boundary**, after which trusted data passes inward to inner methods.

When storing tokens/credentials in a `ScopedValue`, still enforce privacy policies, restrict visibility of the `ScopedValue` key, and never log secrets. Naming a variable `REQUEST_CONTEXT` does not turn client-supplied input into an authenticated identity.

## 8. Most Important Section: **Does Context Automatically Flow to New Threads?**

**Never assume "ScopedValue is a global variable so every thread can read it"**. Bindings are **per-thread**, and inheritance is explicitly defined only within **structured concurrency**.

### 8.1. `StructuredTaskScope`: Structured Inheritance

When a caller binds a `ScopedValue` and then opens a `StructuredTaskScope`, the scope **captures active bindings**. Subtasks created with `scope.fork(...)` **inherit those bindings**; when the scope closes, the parent proceeds only after all subtasks finish. This ensures context does not disappear while children still read it.

**Do not** open a scope under one binding and then `fork` inside a different binding: the API checks that **bindings match between fork time and scope-open time**. Violating structure triggers JDK errors to prevent inconsistent lifetimes/context.

### 8.2. Arbitrary Executors / Virtual Threads: **No Automatic Inheritance Guarantee**

`Executors.newVirtualThreadPerTaskExecutor()` is a **stable** API, yet tasks submitted to an executor do not share `StructuredTaskScope.fork`'s `ScopedValue` inheritance contract. Do not rely on "the caller had a binding" to assume `CTX.get()` works inside arbitrary executor workers.

To ensure context is present on unstructured workers, **capture the immutable context first**, then **explicitly rebind it inside the task**:

```java
RequestContext snapshot = CTX.get(); // Capture on caller holding the binding.

try (var executor = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() ->
            ScopedValue.where(CTX, snapshot).call(() -> {
                // Code on the worker thread runs inside the fresh binding.
                return CTX.get().requestId();
            }));
    System.out.println(future.get());
}
```

This snippet assumes a method declaring `throws Exception` or handling `ExecutionException/InterruptedException`. When using an executor, the application owns **deadlines, cancellation, and cleanup**, and must ensure tasks do not outlive the request merely because they captured context.

### 8.3. `Gatherers.mapConcurrent`: **Pass Arguments Explicitly**

`mapConcurrent` uses virtual threads, yet its Javadoc **does not promise** propagating caller scoped bindings like `StructuredTaskScope`. Therefore, do **not** write:

```java
// DO NOT RELY ON THIS PATTERN FOR CONTEXT PROPAGATION:
// list.stream().gather(Gatherers.mapConcurrent(8, x -> CTX.get().tenantId()))
// Workers may NOT have the CTX binding per API contract.
```

More reliable pattern:

```java
RequestContext captured = CTX.get();
var results = list.stream()
        .gather(Gatherers.mapConcurrent(8, x -> transform(x, captured)))
        .toList();
```

Here `transform` is designed to **receive context explicitly**. The code does not implicitly depend on how `Gatherers.mapConcurrent` schedules threads, and workers only read an immutable record. If `transform` *must* invoke legacy methods that internally call `CTX.get()`, rebind **inside the mapper itself**:

```java
var results = list.stream()
        .gather(Gatherers.mapConcurrent(8, x ->
                ScopedValue.where(CTX, captured)
                           .call(() -> transformFromScopedContext(x))))
        .toList();
```

**Do not** bind outside the pipeline assuming `mapConcurrent` carries bindings to every worker. Both safe patterns require `captured` to originate from a trusted caller scope with immutable or synchronized data.

## 9. **Stable JDK 25+** Example: Combining Stream, Gatherer, and ScopedValue

This is a **self-contained** program needing no preview flags and making no network calls. It simulates processing a list of items for a single request:

1. Bind a `RequestContext` to the **request scope** using `ScopedValue`.
2. Capture the context and run `mapConcurrent(3, ...)`; each item runs on a virtual thread yet receives context **explicitly**.
3. `windowFixed(2)` splits results into ordered batches.
4. `scan` computes running totals.
5. Verify **ordering, tenant/trace IDs, totals, and window counts**.

Create file **`GatherContext25.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class GatherContext25 {

    record RequestContext(String requestId, String tenantId) { }
    record Item(int id, int cents) { }
    record Enriched(int id, int cents, String tenantId, String requestId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static Enriched enrich(Item item, RequestContext captured) {
        // Tiny CPU work: semantics demo, NOT a benchmark.
        return new Enriched(item.id(), item.cents(),
                captured.tenantId(), captured.requestId());
    }

    private static void runRequest() {
        RequestContext captured = CONTEXT.get(); // caller holds binding.
        List<Item> items = List.of(
                new Item(1, 100),
                new Item(2, 200),
                new Item(3, 300),
                new Item(4, 400),
                new Item(5, 500));

        // mapConcurrent runs in virtual threads, preserving encounter order.
        // Context passed EXPLICITLY; does not rely on implicit inheritance.
        List<Enriched> enriched = items.stream()
                .gather(Gatherers.mapConcurrent(
                        3, item -> enrich(item, captured)))
                .toList();

        List<List<Enriched>> windows = enriched.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        List<Integer> runningTotals = enriched.stream()
                .map(Enriched::cents)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        if (!enriched.stream().map(Enriched::id).toList()
                    .equals(List.of(1, 2, 3, 4, 5))
                || !runningTotals.equals(List.of(100, 300, 600, 1000, 1500))
                || windows.size() != 3
                || enriched.stream().anyMatch(e ->
                        !e.tenantId().equals(captured.tenantId())
                        || !e.requestId().equals(captured.requestId()))) {
            throw new AssertionError("Pipeline result invalid");
        }

        System.out.println("ids=" +
                enriched.stream().map(Enriched::id).toList());
        System.out.println("windows=" +
                windows.stream().map(List::size).toList());
        System.out.println("totals=" + runningTotals);
        System.out.println("request=" + captured.requestId()
                + ", tenant=" + captured.tenantId());
    }

    public static void main(String[] args) {
        if (CONTEXT.isBound()) {
            throw new AssertionError("Unexpected outer binding");
        }

        ScopedValue.where(CONTEXT,
                new RequestContext("req-42", "tenant-a"))
                .run(GatherContext25::runRequest);

        System.out.println("afterScopeBound=" + CONTEXT.isBound());
    }
}
```

On **JDK 25** or newer JDKs with final APIs:

```bash
# Use JDK 25 or higher; if running on JDK 27, --release 25 remains valid.
java --version
javac --release 25 GatherContext25.java
java GatherContext25
```

Logical output:

```text
ids=[1, 2, 3, 4, 5]
windows=[2, 2, 1]
totals=[100, 300, 600, 1000, 1500]
request=req-42, tenant=tenant-a
afterScopeBound=false
```

**Demo limitation:** `enrich` performs tiny CPU-only work, so **you must not infer that `mapConcurrent` beats `map`**. In this exercise, it illustrates **bounded virtual-thread execution + encounter order + explicit context capture**, not throughput gains. To evaluate performance, substitute a **latency-controlled I/O mock** or staging environment and measure real metrics.

**Why split into two pipelines?** `enriched` was materialized into a `List`, after which new streams were created for `windowFixed` and `scan`. Once a `Stream` completes a terminal `toList`, it cannot be reused; the code respects that single-use rule.

## 10. **JDK 27 Preview** Example: Propagating `ScopedValue` Across `StructuredTaskScope`

A group of **request-scoped** child tasks differs from calling an independent mapper per element: for example, **fetching a catalog and price list from two services** and returning a response only if both succeed. Here `StructuredTaskScope` fits well because it captures **parent–child lifetime, joining, cancellation, and error handling**.

In **JDK 27**, `StructuredTaskScope` is in its **7th preview (JEP 533)**, refactored into an **interface** with an `open()` factory. The example below **will not run on JDK 23/24/25** merely by changing `--release`.

Create file **`StructuredContext27.java`**:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class StructuredContext27 {
    record RequestContext(String traceId, String tenantId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String fetchFakeService(String service) {
        // Runs inside scope.fork() -> inherits ScopedValue binding.
        RequestContext ctx = CONTEXT.get();
        return service + ":" + ctx.traceId() + ":" + ctx.tenantId();
    }

    public static void main(String[] args) throws Exception {
        String output = ScopedValue.where(
                CONTEXT, new RequestContext("trace-007", "tenant-a"))
                .call(() -> {
                    // PREVIEW API in JDK 27: must enable --enable-preview.
                    try (var scope = StructuredTaskScope.<String>open()) {
                        var catalog = scope.fork(
                                () -> fetchFakeService("catalog"));
                        var prices = scope.fork(
                                () -> fetchFakeService("prices"));

                        // Same group: wait for both; throws if one fails.
                        scope.join();

                        // Results processed via Stream/Gatherer after tasks finish.
                        List<List<String>> groups =
                                Stream.of(catalog.get(), prices.get())
                                        .gather(Gatherers.windowFixed(2))
                                        .toList();
                        return groups.getFirst().toString();
                    }
                });

        System.out.println(output);
        System.out.println("outsideBound=" + CONTEXT.isBound());
    }
}
```

**On JDK 27 only:**

```bash
java --version
javac --enable-preview --release 27 StructuredContext27.java
java --enable-preview StructuredContext27
```

Logical output:

```text
[catalog:trace-007:tenant-a, prices:trace-007:tenant-a]
outsideBound=false
```

**What this example demonstrates:**

- `ScopedValue.where(...).call` binds context **for the request scope**.
- `StructuredTaskScope.open()` captures bindings; the two `fork`ed tasks **inherit the binding** without passing `RequestContext` into `fetchFakeService`.
- `join` waits per default policy; if a task fails, `join` throws `ExecutionException` and the scope cancels siblings per policy. Tasks are requested to cancel via interruption, though native/network calls ignoring interrupts are not guaranteed to stop immediately.
- `close` inside `try-with-resources` prevents leaving the managed scope while subtasks still run; thus the parent cannot drop the binding while children still use it.
- `Stream`/`Gatherer` processes **completed results**, rather than replacing `fork`/`join`.

**Never ship this in a cross-version stable library** while it remains preview. When upgrading JDK 27 to a later release, check the target's JEP/Javadoc, update the code, and recompile with `--enable-preview --release <target>` if still preview.

## 11. From JDK 23 to JDK 27: API Changes to Know

Java 23 is an important **orientation** milestone because Stream Gatherers, Scoped Values, and Structured Concurrency were all evolving in preview together, yet that is **no reason to keep using old preview syntax**.

| Purpose | **JDK 23 preview** syntax/type (for recognition) | Current approach |
| --- | --- | --- |
| Group/window with Gatherers | `Stream.gather(Gatherers.windowFixed(2))` with `--enable-preview` | **Same concept/calls** on JDK 24+, **no preview** |
| Bind ScopedValue to a scope | `ScopedValue.runWhere(KEY, value, action)` | **JDK 25+**: `ScopedValue.where(KEY, value).run(action)` |
| Bind and return a result | `ScopedValue.callWhere(KEY, value, operation)` | **JDK 25+**: `ScopedValue.where(KEY, value).call(operation)` |
| Create a structured task group | `new StructuredTaskScope<...>()` or `ShutdownOnFailure/ShutdownOnSuccess` subclasses | **JDK 27 preview**: `StructuredTaskScope.open(...)`, configuring `Joiner` if needed |
| Manage task lifecycle | `fork`, `join`, `close` in older preview forms | Core concept remains, yet **API types/error policies changed** |
| Use virtual threads | `Thread.ofVirtual`, `newVirtualThreadPerTaskExecutor` | Stable since JDK 21, still applies |

Older syntaxes in the table exist solely for **reading legacy code**. **Never compile modern Java 25/27 programs with `javac --enable-preview --release 23`** expecting API versions to map automatically: previews carry zero cross-release source/binary compatibility guarantees.

### 11.1. "Final Feature" Status Is **Per API**

Do not say "Project Loom is completely final" because virtual threads, `ScopedValue`, and Structured Concurrency **do not share the same status**:

- **Virtual threads** have been final since JDK 21.
- **ScopedValue** has been final since JDK 25.
- **StructuredTaskScope** remains preview as of **JDK 27**.

Because they complement one another **does not** turn the entire ecosystem into one preview bundle. You can use **virtual threads + stable `ScopedValue` + stable `Stream/Gatherer`** in production **without touching preview `StructuredTaskScope`**. You can also adopt `StructuredTaskScope` with preview flags when your organization accepts API-churn risks for structured task management.

## 12. Design Choices for **Three Scenarios**

### 12.1. Processing an In-Memory List

**Example:** filtering active products, grouping into batches, and computing windowed sums.

Start with:

```java
var windows = products.stream()
        .filter(Product::isActive)
        .map(Product::price)
        .gather(Gatherers.windowFixed(100))
        .toList();
```

`Product` is a hypothetical application type; this snippet is not a standalone file. There is no need for `ScopedValue`, virtual threads, or `StructuredTaskScope` when all inputs are passed explicitly and no significant I/O occurs.

### 12.2. Independent I/O Enrichment for Multiple Elements

**Example:** calling an API to fetch metadata for 50 items while preserving result order. Consider:

```java
RequestContext ctx = CONTEXT.get();
var enriched = items.stream()
        .gather(Gatherers.mapConcurrent(10, item -> enrich(item, ctx)))
        .toList();
```

Use this only when `enrich` is a suitable I/O function that is **bounded** and honors timeouts/cancellation. If downstream allows only 5 requests/s, picking `maxConcurrency` 10 does not satisfy that rate limit. Enforce rate limiting, backoff retries, and circuit breakers at the proper layer.

### 12.3. A Business Operation Calling **Two or More Dependent Services**

**Example:** building an order response needs both pricing and inventory; if either fails, the other's result cannot be used.

Here, when **JDK 27 preview** is acceptable, `StructuredTaskScope` models parent–child relationships and failure/timeout policies cleanly. `ScopedValue` passes trace/tenant context to subtasks; after `join`, `Stream/Gatherer` transforms the results.

If the project **forbids previews**, use a stable structure built on `ExecutorService`/`CompletableFuture` (managing cancellation, timeouts, and join/close manually) and pass context **explicitly**. A slightly less concise solution that is **lifecycle-sound and supported** beats a preview dependency with no upgrade plan.

## 13. Cancellation, Errors, and Correctness

### 13.1. When Downstream Stops Early

In a stream:

```java
var first = items.stream()
        .gather(Gatherers.mapConcurrent(8, item -> callRemote(item)))
        .findFirst();
```

Because `findFirst` can short-circuit, `mapConcurrent` **attempts** to cancel unneeded tasks. Still, **cancellation is best effort**; network SDKs or native calls ignoring interruption can keep running. Never treat this as a guarantee that **"once a response returns, all background I/O stops instantly"**.

### 13.2. When a Subtask Fails

In JDK 27's `StructuredTaskScope.open()` (default policy), `join()` throws if a subtask fails, and the scope attempts to cancel siblings. Key rules:

- **Handle errors before publishing business outputs**; never grab one succeeded result and silently ignore a sibling failure.
- **Write I/O tasks that honor interruption and timeouts**; test the real SDK rather than assuming an interrupt cancels a remote transaction.
- **Read `Subtask.get()` only when it succeeded**, per the scope/join contract.
- **Set an overall deadline** for the business operation when needed; no request should hang indefinitely because a remote call lacked a timeout.

### 13.3. Result Order Differs from Execution Order

`Gatherers.mapConcurrent` preserves encounter order, yet **mappers can finish out of order**. Never infer the returned `List`'s order from log timestamps or when remote side effects occurred. Conversely, if a mapper performs side effects (DB writes, message publishing), `toList` preserving order **does not** turn those side effects into an ordered transaction.

### 13.4. Idempotency and Duplicate Failures

With retries, timeouts, or cancellation after a remote server received a request, a task may execute **twice**. For writes, enforce **idempotency keys, transactions, outboxes, or compensation** at the service architecture level; `Stream` and `StructuredTaskScope` alone **never guarantee exactly-once delivery**.

## 14. Performance: When Concurrency Helps and When It Hurts

### 14.1. Separating I/O-Bound from CPU-Bound

| Workload | Expectation | What to measure |
| --- | --- | --- |
| Independent blocking I/O with high per-call latency | `mapConcurrent(n,...)` / virtual threads can cut wall-clock time | Successful throughput, p95/p99, downstream saturation, errors |
| CPU-bound over arrays/lists with tiny mappers | Adding virtual threads can be **slower** due to overhead | CPU utilization, allocations, throughput; test `map` and `parallelStream` |
| Stateful window/scan on an ordered stream | `Gatherer` expresses transforms concisely | Output correctness, window memory sizes, latency, and GC |
| Multiple tasks per request needing fail-fast | Structured task groups aid reliability/observability | Errors/timeouts, request lifecycle, cancellation lag, p99 |
| Many context variables on virtual threads | `ScopedValue` can lower overhead vs. `ThreadLocal` in some setups | NMT/heap, thread counts, CPU, latency; never assume solely from API |

**Virtual threads do not make CPUs faster**. They help blocking I/O code **scale more concurrent tasks** smoothly when backends and the OS permit it. Setting concurrency to 1000 against a service allowing only 20 connections can **worsen tail latency**.

### 14.2. Memory Cost of Windows and Context

- `windowFixed(10000)` can allocate huge buffers even for short streams; never accept arbitrary window sizes from untrusted input.
- `windowSliding(n)` creates overlapping windows; object counts and retained references can grow.
- `mapConcurrent(n)` buffers early-completed results while **waiting on earlier elements** in encounter order; tune `n` and watch memory/latency under head-of-line blocking.
- `ScopedValue` retains references to large objects for the whole dynamic scope; avoid binding full request bodies or log buffers when a short ID suffices.
- `StructuredTaskScope` incurs subtask creation overhead; do not fork a task to add two numbers in nanoseconds.

### 14.3. Benchmarks Must Measure Enough Signals

When comparing sequential vs. concurrent implementations, keep **workload, environment, data source, and timeout policies identical**:

1. Request/operation success rate and business correctness.
2. End-to-end p50/p95/p99, not just mapper duration.
3. Throughput at a **fixed arrival rate** or explicitly recorded concurrency.
4. Virtual thread counts, pending tasks, downstream connections, retry counts.
5. CPU/GC/RSS and peak memory, plus alloc/op where measurable.
6. Cancellation delay and errors generated when one task fails.

Never conclude an API is always faster from a brief laptop run. Use JFR/JMH where suitable, avoid coordinated omission when targeting tail SLOs, and keep instrumentation levels identical across A/B runs.

## 15. Tests Needed Before Production Rollout

| Test | Scenario | Pass criteria |
| --- | --- | --- |
| **Ordered results** | Mappers complete in reverse order | `mapConcurrent` still returns results in encounter order |
| **Context isolation** | Two requests with different tenants/traces run concurrently | Each request observes only its own context; zero leakage |
| **Scope exit** | Exiting `ScopedValue.where(...).run` | Binding is no longer active outside the scope |
| **Scoped inheritance** | `StructuredTaskScope.fork` inside a binding | Child reads parent context; tested on matching preview JDK only |
| **Executor behavior** | Submit task to a standard executor | Do not assume automatic inheritance; explicit rebind test passes |
| **Mapper exception** | One item throws inside `mapConcurrent` | Pipeline fails cleanly; best-effort cancel; no false success |
| **Subtask exception** | One remote task fails in scope | `join` propagates failure; siblings receive cancellation per policy |
| **Timeout** | One remote call hangs or ignores interrupts | System enforces deadlines, timeouts, and clean teardown |
| **Window boundaries** | 0/1/(n−1)/n/(n+1) items | `windowFixed`/`windowSliding` handle all boundaries with no lost/duplicate items |
| **Input validation** | `maxConcurrency=0`, `windowSize=0`, null mapper | API or validation rejects clearly |
| **Load saturation** | 10× concurrent requests in staging | Stays within global concurrency, DB pool/HTTP limits; p99/errors within thresholds |
| **Sensitive data** | Logs/JFR/traces | No credentials or cross-tenant data leaked in logs |

**Never validate scoped binding inheritance by calling `Thread.ofVirtual().start(...)` once and seeing it happen to work.** Rely solely on **Javadoc-guaranteed contracts** or explicit parameter passing / rebinding.

## 16. Debugging and Observability for Concurrent Tasks

In applications using virtual threads and structured concurrency, capture application-level **trace IDs, task scopes, outcomes, deadlines, and canceled subtasks**, then correlate with runtime telemetry:

```bash
# PID is the actual process ID, not a literal string.
jcmd PID Thread.dump_to_file -format=json /path/to/threads.json

# Start JFR if the JVM permits attachment with proper privileges.
jcmd PID JFR.start name=concurrency_diagnostics settings=profile
jcmd PID JFR.dump name=concurrency_diagnostics filename=/path/to/diagnostics.jfr
jcmd PID JFR.stop name=concurrency_diagnostics

# Inspect the recording via the matching JDK's JFR tool.
jfr summary /path/to/diagnostics.jfr
```

These commands are **templates for environments you control**—replace PID and paths, and never write dumps containing sensitive data to public directories. Whether named scopes appear in thread dumps depends on **release and scope configuration**. On JDK 27 preview, you can set `withName`/`withThreadFactory` on `StructuredTaskScope.Configuration` to improve observability.

**JFR does not measure business SLAs by itself**. It illuminates virtual thread scheduling, blocking, allocations, GC, or scope hierarchies per configured events. Combine it with load-generator metrics and service tracing; never conclude "zero blocking" simply because one thread-dump snapshot caught no waiting threads.

Sources: [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), [Oracle JDK 27 `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html).

## 17. Common Errors and Misconceptions Table

| Symptom | Cause | Modern resolution |
| --- | --- | --- |
| `Stream.gather` fails to compile on JDK 23 | Calling preview without `--enable-preview` | For history study use exact JDK 23/flags; for new code use stable JDK 24+ |
| `ScopedValue.runWhere` missing on JDK 27 | Old preview API changed | Use final `ScopedValue.where(...).run/call` |
| `new StructuredTaskScope.ShutdownOnFailure()` fails on JDK 27 | Preview API redesigned around `open` and `Joiner` | Follow JDK 27 Javadoc/JEP 533 and `--enable-preview` |
| `StructuredTaskScope` requires preview on JDK 27 | **Expected**, still 7th preview | Compile/run with `--enable-preview` on the same release |
| `ScopedValue.get()` fails inside an executor worker | Bindings are per-thread and not auto-propagated | Capture immutable context and rebind inside the task |
| `mapConcurrent` mapper sees unbound context | Mistakenly assuming `StructuredTaskScope.fork` behavior | Pass context as an argument or rebind inside the mapper |
| Results arrive in order, yet logs appear out of order | Mappers run concurrently; completion order differs from encounter order | Never infer output order from log order |
| Combining `parallelStream` and `mapConcurrent` runs slower | Scheduling overhead, nested parallelism, saturation | Benchmark separately and choose one model |
| Tiny CPU-bound tasks run slower on virtual threads | Context-switching/scheduling/allocation overhead | Use sequential `map` or an appropriate parallel strategy |
| `ScopedValue` holding a `HashMap` suffers race conditions | Binding is fixed, yet the inner object is mutable | Use records/immutable snapshots or synchronization |
| Last `windowFixed` batch is shorter | Matches gatherer contract | Test boundaries; never assume every batch has size `n` |
| `findFirst` leaves remote side effects running | `mapConcurrent` cancellation is best effort | Design timeouts, idempotency, and compensation |
| Scope closes slowly | Task ignores interrupts or blocks in native/remote SDK | Enforce I/O-layer deadlines and fix interruptibility |
| One tenant's `requestId` leaks to another tenant | Context kept in mutable static/singleton or misbound | Per-request scopes, explicit propagation, and negative tests |
| JDK 25 stable demo fails under `--release 23` | `ScopedValue` finalization and new syntax require JDK 25 | Pick toolchain/target matching the API; never "backport preview code" with flags |

## 18. Applied Exercises and Reasoning Questions

### Exercise A — Data and Gatherers

Given `[3, 6, 9, 12, 15]`, use `Stream.gather` to compute:

1. `windowFixed(2)` → `[[3,6],[9,12],[15]]`.
2. `windowSliding(3)` → `[[3,6,9],[6,9,12],[9,12,15]]`.
3. `scan(() -> 0, Integer::sum)` → `[3,9,18,30,45]`.
4. Compare `fold` and `reduce`; explain when reduction must preserve encounter order.

**Requirement:** run on JDK 24+ without preview, using test assertions rather than just reading console output.

### Exercise B — Scoped Context

On JDK 25+:

1. Bind `RequestContext("req-A", "tenant-A")` and run a pipeline.
2. Bind `RequestContext("req-B", "tenant-B")` in a separate invocation, running both concurrently.
3. Assert no result contains the other request's `tenantId`.
4. Verify `CTX.isBound() == false` after leaving each dynamic scope.
5. Re-run with `Gatherers.mapConcurrent` and **explicit context capture**.

**Requirement:** keep context immutable, never bind a shared mutable map, and never trust unauthenticated client-supplied tenant IDs.

### Exercise C — Preview `StructuredTaskScope`

Only where JDK 27 preview is permitted:

1. Open a `StructuredTaskScope` inside `ScopedValue.where(...).call`.
2. Fork two tasks with differing latencies that both read the same context.
3. Verify `join` and combine outputs with a `Stream/Gatherer`.
4. Make one task throw an exception: observe cancellation policy and exception propagation without false success.
5. Enforce a scope deadline and I/O timeouts; verify zero orphan tasks remain after close.

**Do not** bring JDK 23's `new StructuredTaskScope.ShutdownOnFailure` syntax into this exercise.

### Exercise D — Architectural Choice

Given an API performing:

```text
request -> auth/trace -> fetch inventory + fetch price
        -> enrich 100 items -> window(10) -> response
```

Propose:

- Which tasks belong in a **structured task group**, and why?
- Which context should travel via **`ScopedValue`**, and which as explicit parameters?
- Should `Gatherers.mapConcurrent` handle the 100 items? How should `maxConcurrency` reflect **DB/API quotas** and connection pools?
- If pricing fails, how do you cancel inventory and avoid returning half-baked data?
- Which release milestone lets you drop `--enable-preview`, and what still needs preview on JDK 27?
- Which metrics are required before approving rollout (p99, throughput, timeouts, errors, pending tasks, memory)?

## 19. Current Adoption Checklist

1. **Match the release:** Java 23 had Gatherers/`ScopedValue`/Structured Concurrency in preview; JDK 27 has Gatherers/`ScopedValue` final while Structured Concurrency remains preview.
2. **Stream for data:** stream operations are lazy, single-use, and not concurrent by default.
3. **Gatherer for intermediate transforms:** prefer `windowFixed/windowSliding/scan/fold` before writing a custom stateful gatherer.
4. **Control window size:** avoid huge allocations and remember output lists are unmodifiable.
5. **`mapConcurrent` for independent mapper calls:** pick `maxConcurrency` from downstream budgets, never treating it as a global rate limiter.
6. **Separate parallel streams from virtual-thread mappers:** benchmark against actual CPU vs. I/O profiles.
7. **Keep `ScopedValue` scoped:** use `where(...).run/call` from JDK 25+, keep keys private, and bind immutable context.
8. **Never assume context inheritance blindly:** executors and `mapConcurrent` need explicit capture/rebinding where contracts do not guarantee propagation.
9. **`StructuredTaskScope` for true parent–child work:** fork/join/close, failure/cancel policies, deadlines; requires preview on JDK 27.
10. **Use current syntax:** never copy old preview `runWhere/callWhere/ShutdownOnFailure` into JDK 27.
11. **Model errors realistically:** cancellation is best effort for non-interruptible I/O; enforce timeouts and idempotency.
12. **Keep order expectations accurate:** `mapConcurrent` preserves encounter order, yet side effects carry no transactional ordering guarantee.
13. **Monitor thoroughly:** traces, p95/p99, errors, in-flight tasks, CPU, GC/RSS, and downstream saturation.
14. **Avoid accidental previews:** if previews are forbidden, combine stable Gatherers + `ScopedValue` + virtual thread executors cleanly.
15. **Test security and data isolation:** no tenant/trace leakage across requests, and no credentials outliving requests.
16. **Pick a maintained JDK:** learn from Java 23 while building new systems on finalized APIs of current releases.

## 20. Official Documentation and Versioned Sources

1. [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): milestones for **JEP 473 (Gatherers 2nd Preview), JEP 480 (Structured Concurrency 3rd Preview), JEP 481 (Scoped Values 3rd Preview)**.
2. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473), [Oracle JDK 23 — Gatherers API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html): 2024 background on stream evolution.
3. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485), [Oracle JDK 24 — Gatherers API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html), [Oracle JDK 27 — Gatherers API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): **final API** and `window/scan/fold/mapConcurrent` behavior.
4. [Oracle JDK 27 — Gatherer API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): `initializer/integrator/combiner/finisher`, `ofSequential`, and downstream short-circuiting.
5. [OpenJDK — JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481), [Oracle JDK 23 — ScopedValue API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/ScopedValue.html): historical preview syntax and structured inheritance.
6. [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506), [Oracle JDK 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), [Oracle JDK 27 — ScopedValue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): **final API** `where/run/call`, lexical binding, lifetime, thread safety.
7. [OpenJDK — JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480), [Oracle JDK 23 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): recognizing Java 23 preview designs; do not reuse verbatim on modern JDKs.
8. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533), [Oracle JDK 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): **JDK 27** preview status, `open/fork/join/close`, `Joiner`, and `ScopedValue` inheritance.
9. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads final since JDK 21.
10. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): JDK 24 runtime enhancement illustrating why concurrency performance also depends on JVM release and locking patterns.
11. [Oracle JDK 27 — Stream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): lazy evaluation, single-use, encounter order, terminal operations.
12. [Oracle JDK 27 — Executors API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html), [Oracle JDK 27 `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): executors/virtual threads and runtime task observability.

**Conclusion:** `Stream/Gatherer` describes **how data is transformed**; `ScopedValue` describes **which read-only context applies within a scope**; virtual threads and structured concurrency describe **how tasks execute and terminate relative to one another**. In modern Java, **Stream Gatherers and Scoped Values are final**, while **Structured Concurrency in JDK 27 remains preview**. Use the right layer for each job, and **explicitly pass or rebind context across thread boundaries lacking specification guarantees**, rather than combining all four APIs under the assumption everything propagates automatically.
