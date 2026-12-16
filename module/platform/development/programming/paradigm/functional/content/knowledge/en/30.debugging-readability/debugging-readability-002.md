# Observing Intermediate Values Without Changing Pipeline Semantics

## 1. When a Pipeline Returns the Wrong Result, Where Should We Look?

In Java, a Functional Programming pipeline often expresses intent quite concisely:

```java
long total = orders.stream()
    .filter(Order::paid)
    .mapToLong(Order::amountVnd)
    .sum();
```

An incorrect output can stem from many places: source data, filter condition, mapping function, null-value policy, overflow, or an aggregation step. Adding a log statement mid-pipeline looks simple, yet sometimes **the way we observe alters what is being observed**.

Common failure examples:

- Inserting a `map` that mutates an object directly while thinking it is only “printing values”.
- Adding `peek` and concluding “no elements passed through” simply because no logs appeared.
- Calling `toList()` to inspect intermediate values and then reusing the already-consumed Stream.
- Replacing `findFirst` with `toList().get(0)` to see values, accidentally evaluating extra elements or changing when exceptions occur.
- Using a shared `ArrayList` to record traces in a parallel pipeline and creating a data race.
- Printing whole objects via `toString()`, triggering lazy loading, exposing sensitive data, or throwing exceptions.
- Logging from callbacks and treating the exact number of callback executions as a Stream contract.

This lesson belongs to the **Debugging and Readability** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's goal is to master the functional programming model: pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, Functor/Monad, and trade-offs when bringing functional style into software. Here, we connect those foundations to **observing intermediate values** while protecting critical business rules.

Examples use **Java 17**, `java.util.stream`, `Optional`, and JUnit 5. APIs like `Stream.peek` have existed since Java 8, `Optional.stream` since Java 9, and `Stream.toList` since Java 16.

### Learning Objectives

1. Accurately describe when a pipeline is evaluated and which stages may not execute.
2. Distinguish **data semantics**, **effect traces**, and **operational overhead**.
3. Use `peek`, boundary logging, mapper/predicate wrappers, and snapshots in the right contexts.
4. Preserve values, ordering, errors, and short-circuiting policies when debugging.
5. Avoid making program correctness depend on Stream observation callbacks.
6. Avoid re-consuming Streams, extending resource lifetimes, and altering evaluation order.
7. Observe safely alongside `Optional`, `Result`, `CompletableFuture`, or parallel Streams.
8. Write tests proving an instrumented pipeline preserves result contracts; understand the limits of that evidence.
9. Recognize when to use a debugger, profiler, structured logging, or decomposition into pure functions.
10. Write evidence-based debugging reports without exposing sensitive data.

## 2. “Without Changing Semantics” Must Be Defined First

A pipeline can exhibit several kinds of observable behavior:

| Kind of behavior | Example | Can extra observation affect it? |
| --- | --- | --- |
| **Return value** | List, sum, Optional | Yes, if a callback mutates data |
| **Errors** | Exception, Result.Err | Yes, if a logger throws or code catches errors differently |
| **Ordering** | First transaction, sorted list | Yes, if operators change or execution becomes parallel |
| **Side effects** | DB write, event emission, mutation | Yes, if re-run or extra steps are triggered |
| **Timing** | When source is read, when errors appear | Yes, if materialized or source opened earlier |
| **Resources** | File descriptors, memory, connections | Yes, if Stream/closures are retained longer |
| **Information** | Payloads, IDs, personal data in logs | Yes, if logging too much |

Inserting a log line **is itself a side effect**: at minimum it writes data and takes time. Therefore, if “equivalence” is defined across *every* external trace, a pipeline with logging is not strictly identical to one without logging.

In this lesson, when we say an observation point “does not change pipeline semantics”, we usually mean: **preserving result values, specified error branches, business ordering, input contents, and business effects**, assuming the observer is read-only, does not throw, and causes no hidden interactions. Log/timing costs are treated as overhead to manage separately. If a system has strict deadlines or timing-sensitive races, even “read-only” observation can shift execution timing and surface differences.

### 2.1. Boundary diagram

```text
Input ── filter ── map ── group/reduce ──> Result
           │        │           │
           ▼        ▼           ▼
       checkpoint checkpoint checkpoint
           │        │           │
           └────────┴───────────┘
                    │
             Diagnostic sink
             (outside core)
```

The **diagnostic sink** should never decide whether to accept an order, mutate objects, synthesize default data, or swallow errors. Those decisions belong to the algorithm and business contract.

## 3. Pipeline Seen Through Data Types: Observation Points Must Match Stages

Example:

```java
record Sale(String id, boolean paid, long amountVnd) {}

List<Sale> sales = List.of(
    new Sale("A", true, 100L),
    new Sale("B", false, 300L),
    new Sale("C", true, 25L)
);

long paidTotal = sales.stream()
    .filter(Sale::paid)
    .mapToLong(Sale::amountVnd)
    .sum();

// paidTotal == 125L
```

Element types evolve across stages:

```text
List<Sale>
   │ stream
   ▼
Stream<Sale>
   │ filter(Sale::paid)
   ▼
Stream<Sale>
   │ mapToLong(Sale::amountVnd)
   ▼
LongStream
   │ sum
   ▼
long
```

To observe **Sale before filter**, place the checkpoint before `filter`. To observe filtered Sales, place it after `filter`. To see **`long` values** after mapping, use `LongStream.peek(LongConsumer)`, not `Stream.peek(Consumer<Sale>)`.

**Name stages after their domain meaning**, such as `raw`, `eligible`, `amountVnd`, `grouped`. Type names clarify what a checkpoint observes far better than a long string of anonymous logs.

## 4. Streams Are Lazy: Declaring a Pipeline Does Not Mean Callbacks Have Run

```java
Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .filter(value -> value > 1)
    .map(value -> value * 10);

// No terminal operation above yet.
List<Integer> result = pipeline.toList();
// [20, 30]
```

With Streams, `filter` and `map` are **intermediate operations**. They are typically evaluated when a terminal operation consumes the pipeline. In Java, by contrast, `Optional.map` evaluates its callback **immediately** when called if the Optional is present; do not assume every API named `map` is lazy.

### 4.1. Key consideration when setting breakpoints

If you set a breakpoint inside `filter` and no terminal operation has run yet, not hitting the breakpoint **does not prove** the source has no data. The program may only have constructed the pipeline.

If the terminal operation can deduce the result without traversing elements, some callbacks may still not be invoked even after the terminal runs. Therefore, debugging must start from the **entire expression and its terminal**, not solely the lambda's location.

## 5. `peek`: Convenient Observation Tool, Not a Business Step

`Stream.peek` takes a `Consumer` and returns a Stream containing **the same element type** to continue the pipeline.

```java
long paidTotal = sales.stream()
    .peek(sale ->
        System.out.println("source id=" + sale.id())
    )
    .filter(Sale::paid)
    .peek(sale ->
        System.out.println("paid id=" + sale.id())
    )
    .mapToLong(Sale::amountVnd)
    .peek(amount ->
        System.out.println("amount=" + amount)
    )
    .sum();
```

Assuming no observer errors and a stable source, the business result remains `125L`. However, the printed lines are side effects and not a foundation for algorithm correctness.

### 5.1. `peek` has no “stop here and return a snapshot” mechanism

It does not create a List, does not copy data, and does not make the pipeline eager. Its callback is only invoked for elements actually passed through that observation point during execution.

### 5.2. An engineering rule

```java
// Temporary debugging, read-only on data.
.peek(item -> logger.fine("item received"))
```

differs completely from:

```java
// Wrong when mutation is disguised as observation.
.peek(item -> item.setStatus("PROCESSED"))
```

In the second snippet, business values/side effects depend on whether the `peek` callback runs; under the Stream contract, that is unsuitable as a basis for mandatory logic.

**Never use `peek` to mutate objects, write to a DB, update business counters, or emit mandatory events.**

## 6. `peek` May Not Run at All: Terminal `count()` Is the Classic Counter-Example

Consider:

```java
long count = List.of("A", "B", "C").stream()
    .peek(value -> System.out.println(value))
    .count();
```

With a source of known size and intermediate operations that do not alter element count, the Stream implementation **can deduce `count = 3` directly without traversing elements**. Under the Java Stream contract, when the correct result can be computed without executing every stage, the implementation is permitted to skip invoking callbacks with side effects.

Thus, on a given JDK, you might see **zero printed lines** while `count` is still 3. Never write tests asserting it always prints three lines, and never diagnose “no input” solely from absent logs.

### 6.1. Even a `map` observing via logs can be skipped

```java
long count = List.of(1, 2, 3).stream()
    .map(value -> {
        System.out.println("mapping " + value);
        return value * 2;
    })
    .count();
```

If the result of `map` does not affect the element count and the optimizer knows the size, the mapper callback may not execute. **Never put mandatory side effects in a mapper and assume `count()` will trigger them.**

### 6.2. When you actually need to count for observation

If the goal is merely knowing how many elements exit the pipeline, use the **count value** directly. If the goal is knowing **specifically which elements participated in the calculation**, pick a terminal that actually needs those results, or run a diagnostic pass under its own contract. Never swap a production business terminal just to capture logs, because changing the terminal can change timing, work performed, and raised errors.

## 7. `peek` and Short-Circuiting: No Guarantee of “Visiting Everything”

Short-circuiting terminals include `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch`. Intermediate operations like `limit` and `takeWhile` can also narrow how much of the source is consumed.

```java
Optional<Integer> firstEven = List.of(
    1, 3, 4, 6, 8
).stream()
    .peek(value -> System.out.println("seen " + value))
    .filter(value -> value % 2 == 0)
    .findFirst();

// Optional[4]
```

In this ordered sequential pipeline, the search can stop upon seeing `4`. It does not need to process `6` and `8`.

### 7.1. Why inserting `toList()` can change execution semantics

```java
// Original: returns the first matching element.
Optional<Integer> original = source.stream()
    .filter(predicate)
    .findFirst();

// Diagnostic materialization:
List<Integer> debugList = source.stream()
    .filter(predicate)
    .toList();

Optional<Integer> after =
    debugList.stream().findFirst();
```

Both expressions may return **the same value** when the source is a finite, stable List and the predicate is pure and non-throwing. However, `toList()` consumes **all** matching elements rather than stopping early. If a later element throws an exception, performs expensive I/O, or has side effects, the replacement can alter behavior.

**Intermediate snapshots are only a relatively safe observation approach when inputs are finite, pure, and safe to evaluate completely.** Never treat it as an unconditional equivalence transformation.

## 8. A Stream Can Only Be Consumed Once

```java
Stream<String> values = List.of("A", "B").stream();

List<String> debugSnapshot = values.toList();

// Do not reuse values afterward:
// long count = values.count();
```

After a terminal operation, the Stream is consumed; reusing it can throw `IllegalStateException`. `peek` does not change this.

### 8.1. What if you want to inspect intermediates and continue?

Three choices depending on need:

- For data already in a List with pure transformations: create a **new** Stream from the source List for a diagnostic pass, explicitly aware it is **an extra evaluation pass**.
- If multiple consumers genuinely need to read **the same snapshot**: materialize once and reuse the computed result.
- If the pipeline is one-shot I/O, an event stream, or a side-effecting source: do not re-iterate it; add instrumentation at an appropriate boundary or use a data copy in an isolated environment.

Do not use “I can create a new Stream” as an excuse to re-execute actions such as charging payments, sending emails, or writing records.

## 9. Observing on Both Sides of a Transformation

An effective diagnostic tactic is placing logs **before and after** a suspected transformation:

```java
List<Integer> result = List.of(2, 4, 6).stream()
    .peek(value ->
        System.out.println("before=" + value)
    )
    .map(value -> value / 2)
    .peek(value ->
        System.out.println("after=" + value)
    )
    .toList();

// [1, 2, 3]
```

The stage before `map` has type `Integer` representing the input. The stage after `map` has the same type yet carries a **different meaning** (the divided value). For type-changing transformations, checkpoints are even easier to tell apart.

However, continuous logging in production can consume CPU/I/O, clutter output, and expose data. Enable it **conditionally**, filter by a correlation ID, or use sanitized sample data.

### 9.1. Record units and stages explicitly

```text
[trace-17] stage=raw, amountVnd=200
[trace-17] stage=discounted, amountVnd=180
[trace-17] stage=output, totalVnd=180
```

A log saying `value=180` without stage and unit is easily misread. For money, bytes, percentages, or durations, unit labels help humans debug accurately.

## 10. Wrapping a Mapper to Observe Exact Function Input/Output

Sometimes before/after `peek` calls repeat in many places. A general wrapper can bundle the transformation and observation point into one callback.

```java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

static <A, B> Function<A, B> tracedMap(
    Function<? super A, ? extends B> mapper,
    Consumer<? super B> observer
) {
    Objects.requireNonNull(mapper, "mapper");
    Objects.requireNonNull(observer, "observer");

    return input -> {
        B output = mapper.apply(input);
        observer.accept(output);
        return output;
    };
}
```

Usage:

```java
List<String> names = users.stream()
    .map(tracedMap(
        User::displayName,
        name -> logger.fine("name prepared")
    ))
    .toList();
```

This observes the mapper's **output** before passing it downstream. The wrapper's contract still has important limits:

- If the observer **mutates a mutable output**, downstream values are no longer the same.
- If the observer **throws an exception**, the pipeline fails at a new point.
- If the observer has side effects, invocation count depends on how the pipeline is consumed; the optimizer may skip callbacks when the terminal contract permits.
- Never treat this wrapper as a guaranteed mandatory audit mechanism.

### 10.1. Observing both input and output

```java
import java.util.function.BiConsumer;

static <A, B> Function<A, B> tracedMap(
    Function<? super A, ? extends B> mapper,
    BiConsumer<? super A, ? super B> observer
) {
    return input -> {
        B output = mapper.apply(input);
        observer.accept(input, output);
        return output;
    };
}
```

Type view:

```text
mapper:       A → B
observer:     (A, B) → Unit
tracedMap:    A → B + diagnostic side effect
```

In terms of **data values**, the wrapper returns the exact `B` produced by the mapper as long as the observer is read-only and completes normally. Because it performs a side effect, however, it is **no longer strictly a pure function**.

## 11. Wrapping a Predicate to See Why Elements Are Kept or Dropped

`filter` only keeps elements when the predicate is true. Logging after `filter` cannot explain why elements disappeared. You can place a checkpoint on the predicate itself:

```java
import java.util.function.BiConsumer;
import java.util.function.Predicate;

static <T> Predicate<T> tracedPredicate(
    Predicate<? super T> predicate,
    BiConsumer<? super T, Boolean> observer
) {
    return item -> {
        boolean accepted = predicate.test(item);
        observer.accept(item, accepted);
        return accepted;
    };
}
```

Usage:

```java
List<Sale> paid = sales.stream()
    .filter(tracedPredicate(
        Sale::paid,
        (sale, accepted) ->
            logger.fine(
                "paid decision=" + accepted
            )
    ))
    .toList();
```

**Never let the observer override the filter result.** It only reports the computed decision. If the callback mutates `sale` (when `Sale` is mutable), subsequent filters could behave differently.

### 11.1. Observing “why”, not just dumping whole objects

```text
stage=eligible, reason=STATUS_NOT_PAID, id=masked-17
```

A better model may be a pure function returning a **structured decision** like `EligibilityDecision(accepted, reason)`, with the orchestrator recording the reason at the appropriate boundary. When a reason is business data needed for display or auditing, it should not live solely in temporary logs.

## 12. Labeling Checkpoints: Avoiding 20 Unnamed `peek` Lines

For a long pipeline, naming stages and extracting domain functions helps readers see intent:

```java
static boolean isPaid(Sale sale) {
    return sale.paid();
}

static long amount(Sale sale) {
    return sale.amountVnd();
}

long result = sales.stream()
    .filter(Pricing::isPaid)
    .mapToLong(Pricing::amount)
    .sum();
```

`Pricing` is an illustrative class holding those helpers. Splitting into pure functions makes it easy to set breakpoints or write dedicated tests when needed, without permanently injecting logs into every transformation.

The best tools for readability are usually **clear names, clear types, small steps, and example-driven tests**, not ever-increasing amounts of logging.

## 13. Do Not Turn Checkpoints into Mutation Sites

A common anti-pattern:

```java
orders.stream()
    .peek(order -> order.setDiscount(10))
    .mapToLong(Order::total)
    .sum();
```

Suppose `Order` is a mutable entity. Now `peek` mutates the caller's state; changing the terminal, reusing the pipeline, short-circuiting, or optimization may cause only some orders to be mutated.

If the business truly requires updating state, express it as an **effect step at the boundary** or produce a **new value** in `map`:

```java
record PricedOrder(String id, long totalVnd) {}

List<PricedOrder> priced = orders.stream()
    .map(order ->
        new PricedOrder(
            order.id(),
            calculateTotal(order)
        )
    )
    .toList();
```

Here `calculateTotal` is a hypothetical domain function that only computes data without I/O or external mutation. Using a clearly named new value makes behavior easy to test. If a legacy OOP application has a contract requiring **in-place entity mutation**, keep that behavior in the corresponding adapter rather than secretly switching to immutability as an “innocent” refactor.

## 14. Breakpoints and “Evaluate Expression” Can Also Cause Effects

A debugger lets you inspect variables or evaluate expressions. Yet an expression like:

```java
order.getCustomer().getAddress().toString()
```

is not necessarily a pure field read. Getters on ORM proxies can trigger lazy loading, and `toString()` can perform expensive computations, invoke other methods, or throw exceptions.

Risks when using a debugger:

- **Evaluating methods** changes state or accesses a DB.
- **Pausing threads** alters timing for races, timeouts, and locks.
- **Inspecting large object graphs** increases debugging memory/CPU overhead.
- **Watch expressions** may be evaluated repeatedly depending on the debugger.
- **Printing objects** may invoke custom `toString` methods.

### 14.1. Less intrusive inspection techniques

Prefer inspecting existing fields/primitives, small record snapshots, and pure expressions. If you must step through a side-effecting getter, be aware of what it executes. Never conclude “the bug disappeared while debugging” proves the bug is fixed; a breakpoint can simply make a race condition less likely to trigger.

## 15. Evaluation Order and Exception Timing Are Part of Semantics

Consider:

```java
Optional<Integer> first = numbers.stream()
    .map(Parser::parse)
    .findFirst();
```

Here `Parser.parse` is an illustrative transformation returning `int` that can throw on malformed input. Because `findFirst` can short-circuit, elements after the first match **may not have been parsed**.

If we change it to:

```java
List<Integer> parsedAll = numbers.stream()
    .map(Parser::parse)
    .toList();

Optional<Integer> first =
    parsedAll.stream().findFirst();
```

a malformed element **later in the input** can cause the program to throw before returning a result, even though the original never needed to touch it. Thus, “inspecting all intermediate values” **does not preserve error semantics**.

If you only want to debug parsing steps, test on **small, finite, side-effect-free fixtures** in unit tests, or observe only the parses that actually execute via controlled instrumentation.

## 16. Errors from the Observer Itself Also Alter Results

An observer meant only to log:

```java
.peek(sale ->
    externalLoggingService.send(sale)
)
```

can fail the pipeline due to network timeouts, serialization errors, or rate limits. When `send` throws an exception, the terminal may throw that exception instead of returning the business result.

### 16.1. Should logging exceptions be caught and ignored?

That is an **operational policy**, not a universal rule. For best-effort diagnostic logs, an application may isolate logger failures so business outcomes are unaffected. For legally or business-mandated audits, silently discarding audit errors can be wrong.

Even when exceptions are caught, logging can still:

- Slow down execution.
- Create memory pressure.
- Trigger evaluation of impure String/DTO conversions.
- Alter observable thread ordering.
- Expose data if unfiltered.

Therefore, “the observer does not throw” is a **necessary precondition**, not a guarantee of completely non-intrusive observation.

## 17. Use Lazy Logging to Avoid Unnecessary Formatting

When a log level is disabled, eager message construction still incurs cost:

```java
logger.fine(
    "full value=" + expensiveDescribe(value)
);
```

String concatenation and `expensiveDescribe(value)` run **before calling `fine`**, even when `FINE` is disabled.

With `java.util.logging.Logger`:

```java
logger.fine(() ->
    "stage=normalized, size=" + value.size()
);
```

The `Supplier<String>` overload defers message construction until the log record actually needs to be formatted for an enabled level. Still, creating the lambda can capture `value`; with asynchronous loggers or long-lived queues, check object lifetimes and logger implementation details.

### 17.1. Log only necessary metadata

Instead of:

```java
logger.fine(() -> "record=" + rawEvent);
```

prefer:

```java
logger.fine(() ->
    "stage=validated, accepted=" + accepted
);
```

If the system needs a correlation ID, use an allowed, anonymized/minimized ID per policy. Never assume an entity's `toString()` automatically strips passwords, tokens, health data, or customer content.

## 18. Logging Can Retain References to Large Objects

A deferred logger or a `Supplier<String>` stored in a queue can keep a reference to a captured object alive, even if it ultimately prints only a few characters.

```java
Supplier<String> message =
    () -> "size=" + hugePayload.length();
```

If the supplier is held long-term, `hugePayload` remains reachable. When only a length snapshot is needed, compute the primitive first:

```java
int sizeSnapshot = hugePayload.length();

Supplier<String> message =
    () -> "size=" + sizeSnapshot;
```

Shifting the read from log emission time to snapshot creation time changes semantics if the data is mutable. Therefore, decide **which moment in time the log should reflect**.

Observation can hurt performance not only by writing to disk, but also by **extending the lifetime of object graphs**.

## 19. Observing Parallel Streams: Log Order Is Not Business Order

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = values.parallelStream()
    .peek(value ->
        System.out.println(
            Thread.currentThread().getName()
                + ":" + value
        )
    )
    .map(value -> value * 2)
    .toList();
```

If the source has encounter order and `toList()` preserves result order, `doubled` still comes out `[2,4,6,8,10]`. Yet log lines from worker threads may appear **out of order**.

Do not treat log order as proof that the pipeline mis-ordered data. Check **the result and the pipeline's ordering guarantees**.

### 19.1. Do not record traces into a shared `ArrayList`

```java
List<Integer> seen = new ArrayList<>();

values.parallelStream()
    .peek(seen::add)
    .forEach(value -> {});
```

`ArrayList` is not safe for concurrent `add` calls. Results may miss elements, corrupt internal state, or behave nondeterministically. Switching to a thread-safe collection prevents the data race, but **still does not establish meaningful business ordering**.

### 19.2. Distinguish three kinds of ordering

1. **Encounter order** of the source/pipeline.
2. **Execution order** in which callbacks actually run.
3. **Emission/log order** of the logging system.

In a parallel Stream, these three orders need not match. When business logic requires ordered results, assert **the output data**. When debugging concurrency, log an ID, stage, thread, and appropriate timestamp, without inferring happens-before relationships between every event from linear log lines.

## 20. `forEachOrdered` Is Not a Free Way to “Fix Logs”

`forEachOrdered` preserves action execution in the encounter order of an ordered Stream under its defined conditions. However, replacing:

```java
values.parallelStream().forEach(action);
```

with:

```java
values.parallelStream().forEachOrdered(action);
```

can change throughput, action ordering, and synchronization behavior. If `action` writes to a DB or business log, that can be an **intentional behavioral change**, not just adding observation.

When debugging, **do not switch `unordered()` to ordered or vice versa** just to make logs look nicer without checking the contract.

## 21. `peek` Is Not an Accurate Audit or Metrics Tool

Suppose the system needs to count processed rows:

```java
AtomicInteger processed = new AtomicInteger();

long count = rows.stream()
    .peek(row -> processed.incrementAndGet())
    .count();
```

This is an unreliable measure of “rows that executed logic”: the Stream may optimize `count` without visiting each row. Likewise, short-circuiting or parallel terminals can change callback counts.

### 21.1. Count data per contract using the final result

If you only need the count of valid elements:

```java
long acceptedCount = rows.stream()
    .filter(this::isAccepted)
    .count();
```

The `acceptedCount` result is what you need; no side-effect counter in `peek` is required. If you need both the valid List and the count, you can materialize the result when workload permits:

```java
List<Row> accepted = rows.stream()
    .filter(this::isAccepted)
    .toList();

long acceptedCount = accepted.size();
```

However, materialization alters memory usage and laziness. If production metrics need **actual invocation counts of a dependency**, measure at that dependency boundary with dedicated instrumentation, rather than estimating from `peek`.

## 22. Pipelines with Stateless and Stateful Steps Need Different Observation Strategies

Operations like `map` and `filter` typically process elements individually. Operations like `sorted` and `distinct` may need state to order elements or track previously seen ones.

```java
List<Integer> values = List.of(3, 1, 3, 2);

List<Integer> uniqueSorted = values.stream()
    .distinct()
    .sorted()
    .toList();

// [1, 2, 3]
```

If you add checkpoints:

```java
values.stream()
    .peek(v -> trace("input", v))
    .distinct()
    .peek(v -> trace("distinct", v))
    .sorted()
    .peek(v -> trace("sorted", v))
    .toList();
```

callbacks may run at different times, and the point after `sorted` sees the sorted order. **Do not infer internals of the sort algorithm from log ordering across stages.**

### 22.1. `distinct` and equality

If objects have mutable or broken `equals`/`hashCode`, `distinct` results can look strange. Logging full `toString` output may not explain it; check **comparison keys**, equality rules, and data invariants before blaming Stream.

## 23. Splitting Stages with Named Variables: Clearer, Yet Not Always Equivalent

In a pure function over a finite List, you can write:

```java
List<Sale> paid = sales.stream()
    .filter(Sale::paid)
    .toList();

List<Long> amounts = paid.stream()
    .map(Sale::amountVnd)
    .toList();

long total = amounts.stream()
    .reduce(0L, Math::addExact);
```

Advantages: easy to inspect `paid` and `amounts`, easy to set breakpoints, easy to test each stage individually.

Disadvantages:

- Materializes two intermediate Lists, using extra memory.
- Splits computation into multiple passes instead of a single fused pass.
- Later steps run only after the preceding step completes entirely.
- Error timing and short-circuit points may differ from a single pipeline.
- `Stream.toList()` returns an unmodifiable List, which may differ from an old contract if returned to callers.
- Mutable data could change between passes if a snapshot is not guaranteed.

**Recommendation:** Split stages to debug **in tests or on pure data**; if you plan to ship the split version to production, evaluate it as a real refactor and run corresponding tests and benchmarks.

## 24. Choosing Checkpoints Outside the Pipeline: Least Intrusive When Possible

If the goal is observing **input and final output**, you often do not need observers inside the pipeline:

```java
logger.fine(() -> "sales count=" + sales.size());

long paidTotal = calculatePaidTotal(sales);

logger.fine(() -> "paid total=" + paidTotal);
```

This approach is simple and minimally affects internal lazy stages. It does not expose every intermediate value, yet is often **enough evidence** to tell whether the bug lies in source data or the calculation.

When you need to dig deeper, start with **one intentional checkpoint** rather than adding logs on every line.

### 24.1. Write down the “question” before adding a log

Examples of good questions:

- “How many records remain after filtering `paid`?”
- “Which code was rejected due to an invalid status?”
- “What were the values before and after normalization for **one specific request**?”
- “Did `total` overflow during multiplication or addition?”
- “Did some callbacks skip running when `findFirst` returned early?”

A log is useful when designed to answer **a verifiable question**, not merely because “I want to see more values”.

## 25. A Complete Java 17 Program: Observing Order Revenue

The following program is self-contained with no framework dependencies. It defines a simple model, calculation, and a version with read-only checkpoints.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

public final class PipelineObservationDemo {

    record Sale(
        String id,
        boolean paid,
        long amountVnd
    ) {}

    static long paidTotal(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");

        return sales.stream()
            .filter(Sale::paid)
            .mapToLong(PipelineObservationDemo::amount)
            .reduce(0L, Math::addExact);
    }

    private static long amount(Sale sale) {
        if (sale.amountVnd() < 0) {
            throw new IllegalArgumentException(
                "negative paid amount"
            );
        }

        return sale.amountVnd();
    }

    static long tracedPaidTotal(
        List<Sale> sales,
        Consumer<String> observer
    ) {
        Objects.requireNonNull(sales, "sales");
        Objects.requireNonNull(observer, "observer");

        return sales.stream()
            .peek(sale ->
                observer.accept("raw:" + sale.id())
            )
            .filter(Sale::paid)
            .peek(sale ->
                observer.accept("paid:" + sale.id())
            )
            .mapToLong(PipelineObservationDemo::amount)
            .peek(value ->
                observer.accept("amount:" + value)
            )
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("A", true, 100L),
            new Sale("B", false, 300L),
            new Sale("C", true, 25L)
        );

        long ordinary = paidTotal(sales);
        long observed = tracedPaidTotal(
            sales,
            System.out::println
        );

        System.out.println("ordinary=" + ordinary);
        System.out.println("observed=" + observed);
    }
}
```

With the sample data, **both revenue results are 125**. Logs display the steps executed in a specific run, not a contract across all terminal operations or JDKs.

### 25.1. Notable points

- `Sale` is a record holding primitives, with no internal mutation.
- `amount` rejects negative amounts on **paid lines**, keeping the same policy in both pipelines.
- Both pipelines use `Math.addExact`; there is no change in overflow policy.
- The observer only receives diagnostic strings (not objects it could mutate).
- If the observer throws an exception, `tracedPaidTotal` can still fail differently from `paidTotal`.
- Maintaining two parallel functions risks **drift** when business logic is updated in one and forgotten in the other. In real products, separate pure calculation and organize instrumentation with a clear lifecycle, or keep diagnostics inside tests.

There is no need to make `tracedPaidTotal` a permanent public API just to view logs conveniently.

## 26. Behavior Testing: Compare Results Rather Than Every Log Line

With JUnit Jupiter 5, testing data:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class PipelineObservationDemoTest {

    @Test
    void observedAndOrdinaryAgreeForValidData() {
        List<PipelineObservationDemo.Sale> sales =
            List.of(
                new PipelineObservationDemo.Sale(
                    "A", true, 100L
                ),
                new PipelineObservationDemo.Sale(
                    "B", false, 300L
                ),
                new PipelineObservationDemo.Sale(
                    "C", true, 25L
                )
            );

        long expected =
            PipelineObservationDemo.paidTotal(sales);

        long actual =
            PipelineObservationDemo.tracedPaidTotal(
                sales,
                ignored -> {}
            );

        assertEquals(125L, expected);
        assertEquals(expected, actual);
    }

    @Test
    void emptyInputHasZeroRevenue() {
        assertEquals(
            0L,
            PipelineObservationDemo.tracedPaidTotal(
                List.of(),
                ignored -> {}
            )
        );
    }
}
```

In this test, the observer performs no side effects to **compare data outcomes**. Another test might inspect trace output for a **chosen sequential implementation** if that is the debugging target, but never tie business logic to how many times `peek` runs in general.

### 26.1. Negative test

```java
@Test
void negativePaidAmountIsRejected() {
    var invalid = List.of(
        new PipelineObservationDemo.Sale(
            "X", true, -1L
        )
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> PipelineObservationDemo.paidTotal(invalid)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> PipelineObservationDemo.tracedPaidTotal(
            invalid,
            ignored -> {}
        )
    );
}
```

We check the business exception type rather than requiring a specific log count before the exception. When you need to prove effect timing, write a dedicated test for that behavior.

## 27. Partitioning Cases Before Concluding “The Observer Changed Nothing”

A minimal case suite should include:

| Data | Contract | What to protect |
| --- | --- | --- |
| Empty list | Total = 0 | Do not assume at least one element |
| One paid | Exact total | Base case |
| One unpaid | Total = 0 | Filter |
| Multiple paid/unpaid | Sum only paid | Filtering and summation |
| Paid amount = 0 | Total unchanged | Zero boundary |
| Negative paid amount | Throws error | Do not swallow errors |
| Negative unpaid amount | Per policy: ignored so no error at `amount` | Keep filter ordered before amount |
| Sum overflows long | Throws `ArithmeticException` | Do not alter addition |
| Observer throws | Diagnostic may cause failure | Recognize instrumented pipeline limits |
| Mutable/concurrent data | Separate contract needed | Do not claim purity when snapshot is unstable |

### 27.1. A reordering change can introduce a bug

```java
// Original: only checks amount for paid lines.
sales.stream()
    .filter(Sale::paid)
    .mapToLong(PipelineObservationDemo::amount);
```

If changed to:

```java
// Different behavior for unpaid lines with negative amounts.
sales.stream()
    .mapToLong(PipelineObservationDemo::amount)
    .filter(amount -> amount > 0L);
```

`filter` on `LongStream` now filters **by amount**, not by `Sale::paid`; that is neither an equivalent refactor nor instrumentation.

Even reordering **validation** before/after `filter` can cause exceptions on lines that were previously skipped.

## 28. Observing Errors Without Hiding Errors

An anti-pattern:

```java
.map(value -> {
    try {
        return parse(value);
    } catch (Exception ex) {
        logger.warning("bad value");
        return 0;
    }
})
```

This snippet does not merely add logging; it also **replaces an exception with 0**. If 0 is valid data, users can no longer tell which records failed.

One option to preserve errors in a pipeline using exception semantics is to log and **rethrow the exact exception**:

```java
.map(value -> {
    try {
        return parse(value);
    } catch (IllegalArgumentException ex) {
        logger.fine(() -> "parse failed");
        throw ex;
    }
})
```

Here `parse` is an illustrative function that may throw `IllegalArgumentException`. This still carries risks of the logger throwing or altering timing, so avoid sprinkling it casually in production. When an application needs structured errors, it is better for the parser to return `Result<T,ParseError>` and handle logging at the boundary where exact error codes are known.

### 28.1. Do not write sensitive input into error messages

A parse error might involve account numbers, tokens, or user content. Logs should include only error codes, field kinds, indices, valid correlation IDs, and minimal details allowed by security policy.

## 29. Using a `Result` Type to Make Intermediate States Observable

For a pipeline that can fail with types:

```text
RawInput
   │ parse
   ▼
Result<Parsed, ParseError>
   │ validate
   ▼
Result<Validated, ValidationError>
   │ transform
   ▼
Result<Output, Error>
```

Instead of logging from every `flatMap`, a design can:

1. Define `ParseError`/`ValidationError` as data.
2. Record error kinds at a single result-handling boundary.
3. Let tests assert `Ok`/`Err` and error payloads.

Example of a simple type:

```java
sealed interface ParseResult<T>
    permits ParseResult.Ok, ParseResult.Err {

    record Ok<T>(T value) implements ParseResult<T> {}

    record Err<T>(String code)
        implements ParseResult<T> {}
}
```

If `parseValue` returns `ParseResult<Integer>`, orchestration code can inspect **whether each element is `Ok` or `Err`** without attaching side effects to the computation itself. In real Result/Validation libraries, `fold`, `match`, or `peekError` APIs may vary; do not assume they behave identically to Java Streams.

### 29.1. Is an error data or an effect?

`Err("INVALID_AMOUNT")` itself is a **value** that can be compared and tested purely. The act of logging `Err` is the **side effect**. Separating the two keeps the core easy to reason about and minimizes observer impact on results.

## 30. Optional: Conditional `map`, Not Whole-Pipeline Deferral

```java
Optional<String> maybeText = Optional.of("  A ");

Optional<String> normalized = maybeText
    .map(String::trim)
    .map(String::toLowerCase);
```

Both callbacks run when the expression is evaluated if the Optional holds a value. For `Optional.empty()`, they do not run.

If you only need to inspect the outcome:

```java
Optional<String> normalized = maybeText
    .map(String::trim)
    .map(String::toLowerCase);

logger.fine(() ->
    "normalized present=" + normalized.isPresent()
);
```

This is an observation outside the pipeline and does not cause `map` callbacks to run extra times.

### 30.1. `ifPresent` also executes side effects immediately

```java
normalized.ifPresent(value ->
    logger.fine("normalized ready")
);
```

`ifPresent` does not build a lazy step attached to a Stream. It runs the consumer immediately when the Optional holds a value. Therefore, its invocation count and timing differ from `Stream.peek`.

### 30.2. Preserve the distinction between Some and None

`Optional.empty()` differs from `Optional.of("")`. Logging only `orElse("")` makes both print identically and hides a bug. Observe **presence state** separately from log-safe content.

## 31. `orElse` and `orElseGet`: Adding Logs Easily Alters Laziness

```java
String chosen = primary.orElseGet(
    () -> loadFallback()
);
```

The fallback is only called when `primary` is empty. Switching to:

```java
String chosen = primary.orElse(
    loadFallback()
);
```

causes `loadFallback()` to be evaluated **before calling `orElse`**, even when `primary` already holds a value. If the fallback performs I/O or heavy CPU work, that is a significant behavioral and cost change.

To observe the fallback:

```java
String chosen = primary.orElseGet(() -> {
    logger.fine("fallback requested");

    return loadFallback();
});
```

The log location shows the fallback was genuinely requested during that call, though it does not prove it happens only once across all requests. `orElseGet` **does not memoize** results automatically.

## 32. Observing `flatMap` Must Not Expose Non-Existent Dependencies

Given a chain:

```java
Optional<Address> address =
    findCustomer(customerId)
        .flatMap(customer ->
            findAddress(customer)
        );
```

You cannot observe an `Address` if `findCustomer` returns empty; the downstream callback does not run. Adding a log assuming `Address` is always present can throw `NoSuchElementException` if calling `get()`.

Actual contract:

```text
None at Customer
    → skip findAddress
    → None at Address

Some(Customer)
    → call findAddress(Customer)
    → Some(Address) or None
```

If you need to know **whether Customer or Address was missing**, `Optional<Address>` does not retain the cause; use a `Result` with error codes when the business requires it. Do not try to patch around it with logs and force callers to reverse-engineer the cause from log files.

## 33. Resource-Backed Streams: Checkpoints Must Not Extend File Open Times

With `Files.lines(path)`, the Stream holds a file resource:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import java.util.stream.Stream;

static Optional<String> findLine(
    Path path,
    String prefix
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(line -> line.startsWith(prefix))
            .findFirst();
    }
}
```

If you add `peek`, it must sit **inside** the `try-with-resources` scope. `findFirst` can short-circuit, yet it does not replace closing the file via `close()`.

### 33.1. Trap of returning a Stream for a debugger to inspect later

```java
static Stream<String> badOpen(Path path)
    throws IOException {

    try (Stream<String> lines = Files.lines(path)) {
        return lines.peek(System.out::println);
    }
}
```

The Stream is returned after the `try` block exits and the resource has closed; the caller may fail upon consumption. If an API must return a resource-backed Stream, transfer **ownership and closing responsibility** clearly to the caller rather than closing before use.

### 33.2. Materialization has a cost

```java
List<String> allLines;

try (Stream<String> lines = Files.lines(path)) {
    allLines = lines.toList();
}
```

This produces a snapshot after the file closes, yet reads the entire file and holds every line in memory. Suitable for small files or repeated reuse; unsuitable by default for multi-GB files just to view the first three lines.

## 34. Asynchronous Pipelines: Observing a Future Can Also Create a New Stage

With `CompletableFuture`:

```java
CompletableFuture<Integer> future =
    loadAsync();

CompletableFuture<Integer> observed =
    future.whenComplete((value, error) -> {
        if (error != null) {
            logger.warning("load failed");
        } else {
            logger.fine("load finished");
        }
    });
```

`loadAsync` is an illustrative API returning `CompletableFuture<Integer>`. `whenComplete` observes the completion result and returns **a new `CompletableFuture`**. When the observer finishes normally, the new stage forwards the original result or error per contract. **If the observer throws an exception**, the new stage's exceptional state can differ from the source's success case; do not treat `whenComplete` as “completely transparent”.

### 34.1. `handle` and `thenApply` have different intents

- `thenApply` transforms a successful result.
- `handle` can recover or map an error into another value.
- `whenComplete` primarily observes completion, yet still adds a stage and can introduce errors.

If you only want tracing, do not replace `whenComplete` with a `handle` returning a default value, as that changes the error policy.

### 34.2. Timing differs

`CompletableFuture.supplyAsync` can schedule work immediately upon invocation; `join()` waits for or retrieves the result rather than always “starting a lazy computation”. `whenCompleteAsync` adds executor scheduling, which can affect threads and timing. Async tests should await completion via the future with timeouts rather than calling `Thread.sleep` and guessing work is done.

## 35. Request-Scoped Tracing: Correlate Properly Instead of Logging All Data

In a multi-request system, log lines from different pipelines can interleave. Logging:

```text
source
filtered
mapped
source
filtered
mapped
```

leaves us unable to tell which lines belong to the same request. Carry a **correlation ID** across orchestration boundaries and emit minimal events:

```text
trace=a71  stage=input     count=20
trace=a71  stage=eligible  count=12
trace=a71  stage=completed outcome=ok
trace=b82  stage=input     count=9
trace=b82  stage=completed outcome=invalid
```

When using parallel Streams or async execution, do not assume `ThreadLocal`-based context propagates automatically to every worker thread; use a suitable, safe context propagation mechanism. In learning examples, passing `traceId` explicitly to helpers is a simple way to understand the model.

### 35.1. Metadata is not automatically harmless

Customer IDs, IP addresses, emails, and file paths can be sensitive data. Before logging, verify necessity, minimize granularity, enforce access/retention controls, and obey system policies. Never log raw payment tokens, passwords, or secret payloads for routine debugging.

## 36. When to Use Structured Logging Instead of `System.out.println`?

`System.out.println` is handy for small examples, but has limitations:

- Hard to enable/disable by level per module.
- Lacks automatic correlation IDs.
- Easily interleaves across threads.
- Has uncontrolled application-level I/O overhead.
- Lacks data filtering/masking policies.
- Provides no clear log retention or access control.

In real applications, prefer a managed logging/telemetry framework with **levels**, **sampling**, **redaction**, and **context**. Even then, adding a framework does not automatically guarantee observers cause no side effects; configure and test appropriately.

## 37. Instrumentation Can Skew Performance Measurements

When measuring a pipeline, logging every element can make the pipeline **much slower** and alter allocations:

```java
List<String> output = input.stream()
    .peek(value -> logger.fine(
        "value=" + expensiveDescribe(value)
    ))
    .map(this::transform)
    .toList();
```

Even when the level is off, this builds the message argument to `logger.fine(String)` whenever the callback runs; `expensiveDescribe` runs too. A benchmark with such logging measures **pipeline + formatting + logging**, no longer the original pipeline.

### 37.1. Separating observation goals

| Goal | Preferred approach |
| --- | --- |
| See one exact wrong value | Breakpoint / small diagnostic fixture |
| Aggregate stats across requests | Boundary metrics, sampling |
| View error flow | Structured error/result + trace ID |
| Find CPU hotspots | CPU profiler / JFR, proper benchmarks |
| Find allocation/retention | Allocation profile / heap dump |
| Check for races | Concurrency tests + correlated traces |
| Verify business logic | Unit/property tests for pure functions |

On the JVM, Java Flight Recorder and profilers can observe CPU and allocations without injecting `peek` throughout pipelines. Still, every measurement tool has overhead; choose according to scale and measurement goal.

## 38. Testing “Observational Equivalence” Needs Both Results and Limits

Two pipelines can be considered equivalent **with respect to data** when they have:

- The same return values.
- The same contract-defined error outcomes.
- The same element order if required by contract.
- No input mutation.
- No new business side effects.

Never claim full equivalence just because one happy-path test passes.

### 38.1. Cases to compare

```text
Empty input          → proper empty/zero result
All filtered out     → preserve empty policy
One element          → proper transformation
Multiple elements    → proper order/total
Invalid element      → proper error, not masked
Bad later element when findFirst can stop
                     → not evaluated unnecessarily
Overflow             → same policy
Parallel             → check result, do not freeze log order
Observer throws      → identify instrumentation limits clearly
```

If the project intends **observers never to affect business outcomes**, the design must isolate observers and test slow/failing logger scenarios explicitly rather than assuming loggers never fail.

### 38.2. Differential testing is not the only oracle

If the original pipeline is also wrong, a logged pipeline matching its output is still wrong. You need independent business tests with hand-computed/specified expected values, not just comparisons between logged and unlogged versions.

## 39. Anti-Patterns Worth Recognizing

### 39.1. “Logging every element = every element was definitely processed”

False under short-circuiting or optimizers skipping intermediate steps. Rely on results and proper metrics instead.

### 39.2. “Using `peek` to mutate entities because it looks clean”

Adding mutation in a debug stage gives the pipeline uncontrolled side effects. Business mutations must be expressed at proper boundaries.

### 39.3. “Swapping terminals to debug without retesting”

`findFirst` and `toList` differ in work done, exceptions, and resources. Treat any such change pushed to production as requiring an equivalence proof.

### 39.4. “Creating two identical Streams only computes once”

Two Streams from the same source can re-run mappers and validators; for I/O sources, it may re-read the resource. There is no automatic memoization.

### 39.5. “`toList()` only lets you peek at values”

It materializes, can consume large heap, evaluates extra elements, and creates an unmodifiable List. Restrict its use to bounded debug environments.

### 39.6. “Logging an exception and returning a default is just observation”

That introduces a new error-recovery policy. If unspecified, it loses errors and can corrupt data.

### 39.7. “Parallel log order equals data order”

No guarantee exists. Verify encounter order and output data per contract.

### 39.8. “Printing `toString()` is always read-only”

Getters and `toString` can trigger lazy loading, I/O, side effects, or data leaks. Identify safe reads.

### 39.9. “Removing logs puts everything back to normal”

Adding logs can mask races or shift timing; removing logs can make bugs reappear. Investigate real state and synchronization rather than relying on log timing as a fix.

### 39.10. “`Optional.map` is always lazy like `Stream.map`”

False. `Optional.map` runs its callback eagerly on Some; `Stream.map` builds an intermediate pipeline stage.

### 39.11. “Recording metrics in `peek` is accurate”

Not guaranteed under terminal optimizations or short-circuiting. Measure at actual event boundaries or use computed results.

### 39.12. “One test checking the exact log count is enough”

That can depend on environment, JDK, or parallelism. Business behavior tests must rely on contracts; detailed log tests belong only to an instrumentation component with its own contract.

## 40. Checklist Before Observing a Pipeline

| Question | Action |
| --- | --- |
| When does the pipeline run? | Locate terminal operation or stage completion |
| Is the source reusable? | Distinguish List, I/O, and one-shot Streams |
| Is the observation point the right type? | Place checkpoint before/after the desired stage |
| Are `findFirst`/`limit`/`anyMatch` used? | Do not expect every element to be visited |
| Can the terminal optimize away callbacks? | Do not use `peek` for mandatory audits/metrics |
| Does the observer mutate data? | Enforce read-only when debugging |
| Can the observer throw or block? | Isolate according to logging policy |
| Is it parallel or async? | Do not infer order from logs |
| Are files/connections involved? | Define closing scope |
| Is personal data involved? | Redact/minimize per policy |
| Does snapshotting raise memory use? | Use small fixtures/sampling |
| Does it shift error timing? | Compare behavior before and after |
| Can it be tested with pure data? | Prefer unit/property tests |
| Can instrumentation be removed afterward? | Keep the functional core clean |

This checklist does not ask you to sprinkle traces everywhere. Each observation point should serve a **clear debugging question** with a plan to remove or lower log levels once the root cause is found.

## 41. Evidence-Based Step-by-Step Debugging Process

A practical workflow:

1. **Reproduce** with a concrete input or anonymized fixture.
2. **Write down the contract**: what is the right value, which errors are allowed, what effects exist?
3. **Narrow the scope**: source, filter, map, reduce, short-circuit, or I/O boundary?
4. **Confirm evaluation timing**: does the pipeline have a terminal, parallelism, or optimizations?
5. **Pick one suitable observation**: breakpoint, stage log, wrapper, snapshot data, or core test.
6. **Verify data types**: single record, sum, Optional, Result, or external resource?
7. **Check the observer**: read-only, non-failing, and not extending lifetimes beyond the goal.
8. **Compare output/error/effects** before and after using proper tests.
9. **Find the root cause**: bad data, wrong policy, mutable state, race, overflow, or laziness?
10. **Remove or dial back instrumentation** and add a regression test from the confirmed behavior.

```text
Symptom
   │
   ▼
Reproducible input
   │
   ▼
Contract + expected
   │
   ▼
Locate stage & evaluation time
   │
   ▼
Minimal observation
   │
   ▼
Independent verification
   │
   ▼
Fix root cause
   │
   ▼
Regression test
```

### 41.1. Do not turn a debug session into a major refactor

While hunting a bug, do not simultaneously switch a loop to a parallel Stream, add caching, replace exceptions with Optional, and change sort order. Separating **diagnostic changes** from **algorithmic changes** leads to more accurate root-cause detection.

## 42. Practice Exercises

### Exercise 1 — Identify stages and types

For the pipeline `Stream<Order> → filter → mapToLong → sum`, sketch the element type at each stage. Indicate where to place `peek` to observe rejected `Order`s, retained `Order`s, and `long` values.

### Exercise 2 — `peek` with `count()`

Write a Stream from `List.of("A","B","C")`, add `peek`, and call `count()`. Explain why you cannot assert the callback ran three times under the Stream contract, even if the current JVM prints three lines.

### Exercise 3 — Short-circuiting

Use `List.of(1,3,4,6,8)` and `findFirst` to locate an even number. Add checkpoints. Predict the guaranteed **result** and distinguish it from callbacks with no execution guarantee across contexts.

### Exercise 4 — Swapping terminals alters errors

Design `parse` to throw on `"bad"` appearing after a valid string. Compare `findFirst` after `map` with `toList().stream().findFirst()`. Show which case throws earlier.

### Exercise 5 — Single-use Streams

Create a Stream and call `toList()` then `count()` on the same instance. Explain the failure; fix it using both a snapshot approach and creating a new Stream from a stable List.

### Exercise 6 — Observers must not mutate data

A pipeline uses `peek(item -> item.setPrice(0))`. Rewrite it using a mapping that constructs a new value record **if changing prices is a real requirement**, or remove the mutation **if debugging only**.

### Exercise 7 — Mapper wrapper

Write `tracedMap` taking `Function<A,B>` and `Consumer<B>`. Test that it matches the original mapper when the observer neither mutates nor throws; add a test where the observer throws to demonstrate the limitation.

### Exercise 8 — Predicate wrapper

Write `tracedPredicate` returning the exact boolean computed by the predicate. Use a dataset with both matching and non-matching items. Ensure the callback cannot alter the filter decision.

### Exercise 9 — Optional is not Stream

Use `Optional.of(" A ")` and `Optional.empty()` with `map(String::trim)`. Compare execution timing against `Stream.map` and explain when callbacks do not run.

### Exercise 10 — Lazy fallback

Compare `orElse(loadFallback())` and `orElseGet(() -> loadFallback())` on a present Optional. Use a fake counting fallback invocations to prove contract behavior.

### Exercise 11 — Logger can mask business errors

Create an observer throwing `IllegalStateException` and see how it impacts the terminal. Propose a best-effort logger policy and contrast it with mandatory auditing.

### Exercise 12 — Logs must not contain secrets

A `Sale` holds an ID, payment token, and private notes. Design a log containing only stage info and a valid trace ID. Explain why `sale.toString()` is unsafe.

### Exercise 13 — Parallel trace

Run a parallel pipeline on a List with `peek` printing thread names. Explain why logs are out of List order while `toList` on an ordered Stream still preserves encounter order.

### Exercise 14 — Data race in observer

Add `seen.add(value)` inside `peek` on a parallel Stream with a shared `ArrayList`. Analyze the data race and design a measurement/trace approach without mutating shared state.

### Exercise 15 — File stream

Use `Files.lines`, `filter`, and `findFirst` inside `try-with-resources`. Explain why you cannot rely solely on `findFirst` to close the file.

### Exercise 16 — Typed error `Result`

Design `ParseResult.Ok` and `ParseResult.Err`. Compare logging errors from a `fold` at the boundary versus catching exceptions and returning `0` inside `map`. Which preserves errors better?

### Exercise 17 — Behavior test with tracing

Take `PipelineObservationDemo` and write tests for empty, paid, unpaid, negative paid amount, and overflow. Compare outputs/errors without asserting exact log lines as a universal contract.

### Exercise 18 — Metric diagnosis

A `peek(counter++).count()` pipeline produces an unexpected count on a JDK. Explain possible causes and replace it with proper value counting instead of a side-effect callback.

### Exercise 19 — Debugger triggering lazy loading

A JPA entity has getters that can query the DB. Explain why Evaluate Expression in a debugger can shift I/O timing. Propose a safe small snapshot for diagnosis.

### Exercise 20 — Investigation summary

Write a debugging report for an incorrect revenue total: reproducible input, hand-calculated expected value, suspected stage, checkpoints used, impact containment, observed findings, root cause, and regression test. Do not include sensitive data.

## 43. Self-Assessment Questions

1. Why is adding logging not strictly a pure transformation?
2. When saying “preserve pipeline semantics”, which contracts must be considered?
3. What callback type does `peek` accept, and does it replace elements flowing downstream?
4. Why may `Stream.map` not have run yet after constructing a pipeline?
5. Does `Optional.map` share the same laziness as `Stream.map`?
6. Why might `peek` print nothing when the terminal is `count()`?
7. Should `peek` be used to write mandatory audit records?
8. Can source element count be inferred reliably from `peek` log line counts?
9. Which elements can `findFirst` skip?
10. Why can replacing `findFirst` with `toList().get(0)` alter error semantics?
11. Can a Stream be consumed twice?
12. When is an intermediate List snapshot a reasonable debugging option?
13. What does `Stream.toList()` change regarding memory and mutability?
14. How can an observer throwing an exception affect pipeline outcomes?
15. Why should `peek` not be used to mutate entities?
16. How can callback evaluation timing affect exceptions?
17. What value does the `tracedMap` wrapper return?
18. What constraint must `tracedPredicate` uphold?
19. Why do logs before `filter` and after `filter` mean different things?
20. What units should be distinguished when logging money, bytes, or durations?
21. Why are getters and `toString` not necessarily pure?
22. Can a breakpoint temporarily make a race condition disappear?
23. Does `logger.fine("x=" + expensive())` incur cost when the level is off?
24. What does `Logger.fine(Supplier<String>)` defer?
25. How can a log Supplier retain references to large data?
26. Should entire payloads be logged by default for debugging?
27. How do encounter order, callback execution order, and log order differ?
28. Can `forEachOrdered` change performance/behavior compared to `forEach`?
29. Why is a shared `ArrayList` dangerous in parallel callbacks?
30. Does a thread-safe collection automatically guarantee encounter-ordered logs?
31. Why can `distinct` or `sorted` affect callback timing?
32. How does `Result`'s `Err` differ from the side effect of logging an error?
33. How does `Optional.empty()` differ from `Optional.of("")` when observing state?
34. Do `orElse` and `orElseGet` share the same lazy behavior?
35. By what mechanism must `Files.lines` be released?
36. Is `CompletableFuture.whenComplete` always transparent if the observer throws?
37. How do `thenApply` and `handle` differ in intent from `whenComplete`?
38. Why is `Thread.sleep` a poor tool for async tests?
39. What questions do JFR/profilers answer differently from `peek`?
40. What makes a checkpoint a **trustworthy** debugging tool?

## 44. Conclusion: Seeing Clearly Without Breaking What Is Being Observed

Observing intermediate data is a practical need when writing Functional Programming pipelines. Yet any observation point must be understood within each API's **evaluation model**: Streams have lazy intermediate operations and terminals that may optimize or stop early; Optional typically executes callbacks eagerly; Result keeps errors as data; CompletableFuture can execute asynchronously and attaching callbacks adds stages.

Keep this guidance table in mind:

| What do you want to know? | Preferred first step |
| --- | --- |
| Is the final result right? | Unit test with an independent expected value |
| Which stage drops data? | Stage checkpoint on a small fixture |
| Why did `filter` reject a row? | Reason-bearing predicate or diagnostic wrapper |
| Why did `peek` not appear? | Check terminal, short-circuiting, and optimizations |
| Why do exceptions differ while debugging? | Check how much data was evaluated and observer errors |
| Why are parallel logs out of order? | Distinguish encounter / execution / log order |
| Why did memory grow while logging? | Check capture/retention and materialization |
| Why did the I/O source fail after debugging? | Check ownership and `close` |
| Need production latency/CPU data? | Profiling/metrics at boundaries |
| Need structured errors? | Result/Validation models, observed at boundaries |

```text
Pure transformations
       │
       ├──── Value tests
       │
       └──── Minimal diagnostic observation
                     │
                     ▼
              Non-authoritative trace
                     │
                     ▼
               Root-cause fix
                     │
                     ▼
                Regression test
```

**Final principle:** A good checkpoint answers a specific debugging question, does not mutate data, never becomes a prerequisite for business correctness, leaks no sensitive data, and preserves contract testability. Whenever reliable long-term results matter, turn **business rules into data and tests**, while keeping logs and traces as observation aids—not the pipeline's sole source of truth.
