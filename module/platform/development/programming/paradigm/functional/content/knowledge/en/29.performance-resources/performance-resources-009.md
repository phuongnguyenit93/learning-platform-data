# Fusing Multiple Transformations to Reduce Intermediate Structures

A data processing program typically follows a sequence of steps: **filter → transform → normalize → aggregate**. Writing each step into a new list makes code easy to understand and verify, yet can also create many **intermediate collections** that exist solely to pass data to the next step. With large datasets, those lists increase memory allocations, garbage collection pressure, and the number of data passes.

In **Functional Programming**, **fusion** (sometimes called *deforestation* when eliminating intermediate structures) preserves **function composition** without forcing every temporary result to materialize into a collection. In Java, many `Stream` pipelines are already **lazy**: `map`, `filter`, and several intermediate operations chain together and execute when a **terminal operation** runs. However, "using Streams" **does not mean zero allocation**, and not every transformation can be fused arbitrarily.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will analyze when combining multiple transformations reduces intermediate structures while preserving **semantics, purity, ordering, error handling, and algebraic laws**; and recognize limits of `sorted`, `distinct`, `groupingBy`, short-circuiting, and parallel execution.

Examples mainly use **Java 8**. Features from newer Java versions are noted explicitly. The goal is reasoning about **design and real costs**, not claiming a specific syntax form is always faster.

## Learning Objectives

After this lesson, you can:

1. Distinguish **materialized collections** from **lazy intermediate transformations** in Java Streams.
2. Explain why a `map/filter/reduce` chain can operate element-by-element without creating a new list at every step.
3. Apply **map fusion**, **filter fusion**, and combining transformations with aggregation under semantics-preserving conditions.
4. Distinguish **eliminating intermediate collections** from **eliminating all allocations** — the latter is not promised by Java Streams.
5. Design a **single-pass aggregation** computing multiple metrics in one pass with a law-abiding accumulator.
6. Identify fusion barriers: `sorted`, `distinct`, `limit`, `groupingBy`, multiple accesses, and order-dependent computations.
7. Evaluate costs of **boxing**, `flatMap`, closures, data sources, I/O, and parallel streams.
8. Test equivalence before/after refactoring, then measure with benchmarks/profilers rather than optimizing by intuition.

## 1. Where Do Intermediate Structures Come From?

Suppose an application has a list of order line items. We need to:

1. Select active lines.
2. Compute each line's amount.
3. Sum total amounts of selected lines.

A straightforward way using loops and temporary lists:

```java
List<Line> selected = new ArrayList<>();
for (Line line : lines) {
    if (line.isActive()) {
        selected.add(line);
    }
}

List<Long> amounts = new ArrayList<>();
for (Line line : selected) {
    amounts.add(line.amountCents());
}

long total = 0L;
for (Long amount : amounts) {
    total = Math.addExact(total, amount);
}
```

This snippet uses illustrative `Line`/`lines`; complete definitions appear in Section 3.

**Result is correct, yet there are two intermediate structures:**

- `selected` holds references to chosen lines.
- `amounts` holds boxed `Long` objects.

With `n` lines and `m` valid lines, temporary list memory grows with `m`, while the original `lines` source remains. Only after summing finishes does the program stop needing the temporary lists.

### 1.1. "Intermediate" Differs from "Output That Must Be Stored"

Not every collection is wasteful:

- If an API must return **the list of filtered lines**, that is an intentional **result**.
- If another step needs to read `selected` multiple times with the same data, keeping that list can **avoid recomputation**.
- If only **a total sum** is needed, building `selected` and then `amounts` usually adds no business value.

**Key question:** is data stored intermediately because of **the result contract**, or merely because of **how we split the code**?

### 1.2. Two Processing Diagrams

```text
Step-by-step materialization:

List<Line>
    |
    v
filter --> temp List<Line>
               |
               v
        map --> temp List<Long>
                          |
                          v
                         sum --> long

Lazy pipeline:

List<Line> --> filter --> mapToLong --> reduce --> long
                  \         /
               per-element processing
               (no temp Lists in between)
```

The second diagram refers to **structures explicitly requested by the programmer**. The JVM may still allocate pipeline objects, lambdas, boxing in other steps, or buffers for certain operations.

## 2. What Do "Fusion" and "Deforestation" Mean?

**Fusion** combines multiple transformations or their execution to avoid building unnecessary intermediate values while preserving results per **the chosen contract**.

In functional programming literature, **deforestation** typically refers to program transformations removing intermediate data structures — especially chains of list-producing/list-consuming operations.

A conceptual expression:

\[
\operatorname{sum}(
    \operatorname{map}(f,\operatorname{filter}(p,xs))
)
\]

can execute element by element:

```text
for each x:
    if p(x):
        accumulate f(x)
```

instead of constructing full lists after `filter` and after `map`. Crucially, **we preserve all three logical responsibilities**: testing `p`, computing `f`, and aggregating; we only change **execution/memory layout**.

### 2.1. Two Meanings to Distinguish

1. **Expression-level fusion:** replacing `map(f).map(g)` with a single `map(g ∘ f)`, or combining predicates.
2. **Execution-level fusion:** a lazy pipeline applying multiple steps per element **without materializing lists between steps**, even when source code keeps separate `map` and `filter` calls.

Java Streams often achieve intermediate-collection elimination **without needing to hand-write one giant lambda**. Manually merging every transformation does not guarantee faster execution and can hurt readability.

### 2.2. Expected Benefits and Remaining Costs

| Factor | Materializing Multiple Lists | Stateless Pipeline + Terminal Reduction |
|---|---|---|
| Number of data passes | Possibly multiple passes | Potentially single-pass processing |
| Temp List memory | Grows with retained elements | No temp Lists needed for those steps |
| Pipeline allocation | No Stream required | May allocate pipeline/lambda objects |
| Boxing | Common with `List<Long>` | Can avoid via `LongStream` |
| Readability | Every step has explicit name/List | Concise composition, needs clear method names |
| Reusing mid-step results | Easy | Reusing requires materializing or rerunning |
| Ordering/side effects | Explicit in loops | Must obey Stream contract |

These are **trade-off directions**, not benchmark figures. Actual performance still depends on JDK, JIT, data, and terminal operations.

## 3. Complete Java 8 Example: Three Ways Computing the Same Result

Put all code below into **`FusionDemo.java`**. The program uses monetary amounts in **integer cents** and checks overflow via `Math.multiplyExact`/`Math.addExact`, avoiding `double` for monetary totals. Inputs are non-negative; if products or sums exceed `long`, the program throws an exception instead of silently wrapping around.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class FusionDemo {
    private FusionDemo() {}

    static final class Line {
        private final boolean active;
        private final long quantity;
        private final long unitPriceCents;

        Line(boolean active, long quantity, long unitPriceCents) {
            if (quantity < 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            this.active = active;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        boolean isActive() {
            return active;
        }

        long amountCents() {
            return Math.multiplyExact(quantity, unitPriceCents);
        }
    }

    // Approach 1: two intermediate collections materialized.
    static long eager(List<Line> lines) {
        List<Line> selected = new ArrayList<>();
        for (Line line : lines) {
            if (line.isActive()) {
                selected.add(line);
            }
        }

        List<Long> amounts = new ArrayList<>();
        for (Line line : selected) {
            amounts.add(line.amountCents());
        }

        long sum = 0L;
        for (Long amount : amounts) {
            sum = Math.addExact(sum, amount);
        }
        return sum;
    }

    // Approach 2: lazy pipeline, no two temp Lists needed.
    static long fusedStream(List<Line> lines) {
        return lines.stream()
                .filter(Line::isActive)
                .mapToLong(Line::amountCents)
                .reduce(0L, Math::addExact);
    }

    // Approach 3: single-pass loop, no temp Lists.
    static long singleLoop(List<Line> lines) {
        long sum = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                sum = Math.addExact(sum, line.amountCents());
            }
        }
        return sum;
    }

    // A collector accumulating multiple metrics in a single pass.
    static final class Summary {
        private long totalCents;
        private long selectedCount;

        void accept(Line line) {
            if (line.isActive()) {
                totalCents = Math.addExact(
                        totalCents, line.amountCents()
                );
                selectedCount = Math.addExact(selectedCount, 1L);
            }
        }

        void combine(Summary other) {
            totalCents = Math.addExact(
                    totalCents, other.totalCents
            );
            selectedCount = Math.addExact(
                    selectedCount, other.selectedCount
            );
        }

        long totalCents() {
            return totalCents;
        }

        long selectedCount() {
            return selectedCount;
        }
    }

    static Summary summarize(List<Line> lines) {
        return lines.stream().collect(
                Summary::new,
                Summary::accept,
                Summary::combine
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Line> lines = Arrays.asList(
                new Line(true, 2L, 1_000L),
                new Line(false, 1L, 9_000L),
                new Line(true, 3L, 450L),
                new Line(true, 1L, 500L)
        );

        long a = eager(lines);
        long b = fusedStream(lines);
        long c = singleLoop(lines);

        require(a == 3_850L, "Expected total");
        require(a == b && b == c, "Methods differ");

        Summary summary = summarize(lines);
        require(summary.totalCents() == 3_850L, "Wrong sum");
        require(summary.selectedCount() == 3L, "Wrong count");

        require(
                fusedStream(java.util.Collections.<Line>emptyList())
                        == 0L,
                "Empty input should produce zero"
        );

        System.out.println("All methods agree: " + a);
    }
}
```

### 3.1. What Changed?

All three approaches have the same **business meaning**: summing amounts of active lines. `eager` builds two temporary lists; `fusedStream` and `singleLoop` do not.

In `fusedStream`:

- `filter` decides which lines proceed.
- `mapToLong` computes line amount only for remaining lines and produces a stream of primitive `long` values.
- `reduce` adds each value directly into the total.

`Summary` represents a different need: computing **both total amount and selected line count simultaneously**. It accumulates state **inside the collector**, without emitting each value into an intermediate list.

### 3.2. Numeric Domain Limits of the Example

Because quantities, unit prices, and amounts are **non-negative**, whenever the final sum fits in `long`, every partial sum also fits. If any product or sum exceeds `long`, `Math.*Exact` throws. This **detects inputs outside the contract domain**, rather than serving as arbitrary-precision monetary arithmetic.

If business rules require unbounded exact totals, consider `BigInteger` or an appropriate monetary model. When refactoring to `mapToLong(...).sum()`, note that `LongStream.sum()` **does not check overflow like `Math.addExact`**; the two are no longer equivalent on overflowing inputs.

### 3.3. A Single Pass Is Not Necessarily Fastest

`singleLoop` can be well optimized by the JIT thanks to simple structure. `fusedStream` expresses a declarative pipeline cleanly yet carries Stream creation/dispatch overhead. `eager` allocates extra lists, though keeping intermediate data sometimes helps if reused multiple times. **Measure on real data** before deciding which is faster.

## 4. Lazy `Stream`: When Do Steps Actually Run?

An intermediate transformation returns a **new `Stream` at the API level**, not a `List`:

```java
java.util.stream.Stream<String> pipeline =
        java.util.stream.Stream.of(" A ", "", " B ")
                .map(String::trim)
                .filter(s -> !s.isEmpty());

// Up to here, no terminal operation has consumed the source.
long count = pipeline.count();

System.out.println(count); // 2
```

Intermediate operations here are **lazy**: the pipeline describes processing, while the terminal operation `count` triggers consumption. Java may optimize execution per contract; do not rely on **callback counts or execution order** to perform business logic with side effects.

### 4.1. A Good Mental Model for Sequential Streams

With **stateless** `filter` and `map` operations, we can picture:

```text
Read element #1 -> filter -> map -> feed to reduce
Read element #2 -> filter (false) -> skipped
Read element #3 -> filter -> map -> feed to reduce
...
```

Instead of:

```text
filter whole source -> materialize List
map whole List      -> materialize List
reduce List         -> result
```

Lazy evaluation allows **per-element execution paths** in many pipelines, avoiding intermediate Lists. However, this is not a guarantee that every Java pipeline follows a rigid callback order; stateful operations, short-circuiting, and parallel streams complicate execution.

### 4.2. Terminal Operations Can Still Create Large Structures

```java
List<String> selected = java.util.stream.Stream
        .of(" A ", "", " B ")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(java.util.stream.Collectors.toList());
```

There is no temp List between `map` and `filter`, yet `collect(toList())` **intentionally builds the result list**. If the goal is returning a list, that memory is necessary. If the goal is only counting, `count()` avoids collecting every element.

### 4.3. A Stream Cannot Be Consumed Twice

```java
java.util.stream.Stream<String> names =
        java.util.stream.Stream.of("Lan", "An");

long count = names.count();

// ANTI-EXAMPLE:
// long secondCount = names.count();
// IllegalStateException: Stream has already been operated upon or closed.
```

If two aggregations are needed:

- **Create a fresh pipeline from a re-traversable source**; or
- **Collect both metrics in one pass**, if cost/invariants fit; or
- **Materialize data** when reuse across many passes is an intentional choice.

Never "cache a Stream" as an arbitrarily reusable result set.

## 5. Map Fusion: Composing Multiple Transformations

Suppose `f : A → B` and `g : B → C`. At the value level, two consecutive `map`s can compose:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

Java 8 example:

```java
import java.util.function.Function;
import java.util.stream.Stream;

Function<String, String> normalize = String::trim;
Function<String, Integer> length = String::length;

int separate = Stream.of("  Lan ")
        .map(normalize)
        .map(length)
        .findFirst()
        .get(); // 3

int composed = Stream.of("  Lan ")
        .map(normalize.andThen(length))
        .findFirst()
        .get(); // 3
```

Here two Stream sources are created **separately**, because each Stream can be consumed only once.

### 5.1. Why State Assumptions Explicitly?

Reasoning on **values** is simplest when:

- `f` and `g` are **pure**, modifying no external state.
- Functions are **total** over the domain under consideration and outputs satisfy null/type contracts.
- Callers care only about transformed results, not callback invocation timing.
- Observing side effects between the two steps is not part of the contract.

With `Stream.map`, a callback can return `null`, and a subsequent `map` can receive `null`. Unlike `Optional.map`, `Stream.map` **does not automatically turn null into empty**. When transferring rules across container types, examine **the actual semantics of that container**, rather than applying rules mechanically by method name.

### 5.2. Must We Always Merge into One `map`?

**No.** Java Streams already chain stateless operations without building Lists in between. Using `andThen` or a merged lambda may change callback overhead on a specific implementation/JIT, or make no measurable difference.

Two clearly named steps:

```java
stream.map(this::validateAndNormalize)
      .map(this::toDomainValue)
```

are sometimes easier to read and test step-by-step than one long lambda expression. **Data-structure fusion does not require merging every function in source code.**

## 6. Filter Fusion: Combining Predicates

For pure predicates `p` and `q`:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
=\operatorname{filter}(x\mapsto p(x)\land q(x),xs).
\]

In Java:

```java
java.util.List<String> input = java.util.Arrays.asList(
        "  alpha ", " ", "  beta ", "x"
);

long separate = input.stream()
        .filter(s -> !s.trim().isEmpty())
        .filter(s -> s.trim().length() >= 4)
        .count();

long combined = input.stream()
        .filter(s ->
                !s.trim().isEmpty()
                && s.trim().length() >= 4
        )
        .count();

System.out.println(separate == combined); // true
```

### 6.1. Preserve Predicate Ordering

In Java, `&&` **short-circuits**: if the left condition is false, the right condition is not evaluated. Chaining two `filter`s also skips the second filter callback if the element fails the first.

If one predicate is costly, placing the cheap predicate first can help, yet **do not swap them arbitrarily** if they are order-dependent, can throw errors, or have observable side effects:

```java
// Safe if checking integers and inputs may include null:
.filter(n -> n != null)
.filter(n -> n > 0)

// NOT equivalent to:
.filter(n -> n > 0) // NPE if n == null.
.filter(n -> n != null)
```

Optimization goals never justify changing null handling, exceptions, or preconditions.

### 6.2. Does Merging Predicates Always Reduce Work?

Not necessarily. In the `input` example, `trim()` runs **twice** for non-empty strings. If normalization is expensive, fuse in order:

```java
long count = input.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .filter(s -> s.length() >= 4)
        .count();
```

Here **`trim` runs once per element** and subsequent steps use the transformed result. Since we replaced predicates over raw strings with predicates over trimmed strings, verify the new outcome still matches intent.

## 7. Not Every Reordering of `map` and `filter` Is Valid

Consider two pipelines:

```java
// A: filter on raw values, then transform.
stream.filter(p).map(f)

// B: transform, then filter on new values.
stream.map(f).filter(q)
```

The two pipelines are **equivalent only** if for every `x` in the domain, `p(x)` matches `q(f(x))` identically, and evaluation/exceptions/side effects obey the same preserved contract.

### 7.1. An Obvious Counterexample

```java
java.util.List<Integer> numbers =
        java.util.Arrays.asList(-2, 1, 3);

java.util.List<Integer> first = numbers.stream()
        .filter(x -> x > 0)
        .map(Math::abs)
        .collect(java.util.stream.Collectors.toList());
// [1, 3]

java.util.List<Integer> second = numbers.stream()
        .map(Math::abs)
        .filter(x -> x > 0)
        .collect(java.util.stream.Collectors.toList());
// [2, 1, 3]
```

Moving `map(Math::abs)` earlier turns negative values positive before testing, **changing which elements are kept**.

### 7.2. Never Compute `f(x)` Twice Just to Push Filter Earlier

A careless transformation:

```java
// Do not blindly replace map(f).filter(q) with:
stream.filter(x -> q.test(f.apply(x))).map(f);
```

For passing elements, `f` runs **twice**. If `f` is expensive, the new code is slower; if `f` has I/O, randomness, or mutable state, behavior can also change. The proper approach is usually **mapping once then filtering the result**:

```java
stream.map(f).filter(q)
```

This is already a pipeline **needing no intermediate list** during stateless execution.

## 8. `flatMap`: Flattening Nested Sources Without Creating a Flat List

Suppose we have a list of number batches:

```java
java.util.List<java.util.List<Integer>> batches =
        java.util.Arrays.asList(
                java.util.Arrays.asList(1, 2),
                java.util.Arrays.asList(3),
                java.util.Arrays.asList(4, 5)
        );
```

If the goal is **the sum of all even numbers**, there is no need to build a flat `List<Integer>`:

```java
int totalEven = batches.stream()
        .flatMap(java.util.List::stream)
        .filter(x -> x % 2 == 0)
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(totalEven); // 2 + 4 = 6
```

`flatMap` turns each sublist into a Stream and logically concatenates elements; terminal `sum` consumes them. There is no `collect(toList())` between flattening and summing.

### 8.1. Allocations Can Still Happen

`flatMap(List::stream)` can allocate sub-Stream objects and related execution structures; it **does not guarantee zero allocation**. The main benefit here is **avoiding allocating one flat list containing all elements** just to sum them.

If each input produces only **one** output, `map` usually expresses the intent better than `flatMap(x -> Stream.of(f(x)))`, since the latter adds an unneeded Stream layer.

### 8.2. When All Flattened Elements Must Be Retained

```java
java.util.List<Integer> all = batches.stream()
        .flatMap(java.util.List::stream)
        .collect(java.util.stream.Collectors.toList());
```

Here `all` is an **intentional output**, not a temporary structure that can be deleted without changing the contract.

### 8.3. Empty and Null Sources

`flatMap` handles empty sub-Streams without emitting elements. However, if a sublist is `null` and the mapper calls `List::stream`, it can throw `NullPointerException`; lazy Streams **do not turn corrupt data into valid data**.

Normalize or fail at boundaries:

```java
// Filter null only if contract permits skipping null batches.
long total = batches.stream()
        .filter(java.util.Objects::nonNull)
        .flatMap(java.util.List::stream)
        .count();
```

If null indicates **invalid data**, fail loudly rather than silently dropping it.

## 9. Fusing Transformations with `reduce` or Specialized Aggregations

When the final result is a number, string, set, or summary, a terminal operation can **consume values as soon as they are produced**, avoiding storing all temporary values.

```java
// Single pass over qualifying elements.
long total = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

This is **map/filter fusion with reduction** at execution time. The code still clearly preserves the business steps.

### 9.1. Pick `sum`, `count`, `max` When Appropriate

```java
long count = lines.stream()
        .filter(Line::isActive)
        .count();

java.util.OptionalLong maximum = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .max();
```

`max` returns `OptionalLong` because there might be no active lines; defaulting to `0` is not always right in other data domains.

`LongStream.sum()` is convenient yet follows standard `long` addition semantics, **checking no overflow**. If exact sums or overflow detection are required, pick `reduce(0L,Math::addExact)` in an appropriate domain or a numeric type meeting requirements.

### 9.2. `mapToInt`/`mapToLong` Reduce Unnecessary Boxing

```java
// Stream<Integer> -> boxing for numeric values.
long boxedSum = values.stream()
        .map(x -> x * 2)
        .mapToLong(Integer::longValue)
        .sum();

// IntStream: primitive processing.
long primitiveSum = values.stream()
        .mapToInt(Integer::intValue)
        .map(x -> x * 2)
        .asLongStream()
        .sum();
```

`values` here is `List<Integer>` from an example source. Both read `Integer` objects already in the source; the second pipeline **avoids creating new `Integer`s for mapped results**. If `x * 2` overflows `int`, both can still yield mathematically wrong results; to multiply accurately and widen upfront, use `mapToLong(x -> 2L * x)`.

**Do not switch to primitive streams automatically if callers need `null`, an arbitrary numeric type, or result objects with different semantics.**

## 10. Single Pass for Multiple Metrics: `collect` and Custom Accumulators

To compute **count, total, min, max** from one source, a naive approach is:

```java
long count = lines.stream().filter(Line::isActive).count();
long sum = lines.stream().filter(Line::isActive)
        .mapToLong(Line::amountCents).sum();
long max = lines.stream().filter(Line::isActive)
        .mapToLong(Line::amountCents).max().orElse(0L);
```

That makes **three passes over the source**, even without building temporary lists. When the source is large, per-line math is costly, or the source cannot be re-traversed, we can choose a **multi-field summary**.

### 10.1. Using `LongSummaryStatistics` (Java 8)

```java
java.util.LongSummaryStatistics stats = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .summaryStatistics();

System.out.println(stats.getCount());
System.out.println(stats.getSum());
System.out.println(stats.getMin());
System.out.println(stats.getMax());
System.out.println(stats.getAverage());
```

`summaryStatistics()` computes multiple metrics in a single terminal operation. On empty data, check `getCount() == 0` before interpreting min/max as business values; API default min/max values do not imply real elements existed.

**Arithmetic note:** `LongSummaryStatistics` accumulates using `long`, so verify overflow requirements. `getAverage()` returns `double`, which may be unsuitable for monetary calculations needing special precision/rounding.

### 10.2. Custom Collector When Metrics Carry Business Rules

In `FusionDemo`, `Summary` accumulates:

```java
static Summary summarize(List<Line> lines) {
    return lines.stream().collect(
            Summary::new,
            Summary::accept,
            Summary::combine
    );
}
```

`Summary::accept` computes and adds **only for active lines**. This is a single traversal, needing no three separate Streams and retaining no temporary amounts.

Collectors are permitted to use **internal mutable containers**, provided the supplier supplies a fresh container each time, the combiner merges properly, and the accumulator does not interfere with the source. Do not force `reduce` with a **shared mutable `ArrayList`** as its identity.

### 10.3. "Single Pass" Must Still Have a Consistent Contract

If an **average** is needed, store `(sum,count)` and divide **after aggregating**; never average two averages from differently sized groups.

For money, a summary holding `long sum` and `long count` can work if value ranges are controlled; for huge values, use `BigInteger` or an appropriate monetary type. Switching from multiple passes to one pass **must not alter rounding rules, missing-data handling, or default values**.

## 11. Single Pass Must Obey Laws Under Parallel Execution

A multi-metric collector can be used in parallel processing **if** supplier, accumulator, and combiner obey the contract. For `Summary` in the complete example:

```java
Summary result = lines.parallelStream().collect(
        Summary::new,
        Summary::accept,
        Summary::combine
);
```

Points to verify:

1. `Summary::new` creates a **new object each time requested**, never returning a shared `static` instance.
2. `accept` mutates only the container managed by that collection task, never mutating `Line` or the source list.
3. `combine` takes two summaries and merges both **`totalCents`** and **`selectedCount`**.
4. Component-wise addition is **associative** within the non-overflowing success domain.
5. If merging must preserve order, encounter order and Collector characteristics must be checked separately.

### 11.1. Anti-Example: A Shared Accumulator

```java
Summary shared = new Summary();

// ANTI-EXAMPLE: do not write a supplier like this.
// lines.parallelStream().collect(
//         () -> shared,
//         Summary::accept,
//         Summary::combine
// );
```

The supplier may be called multiple times; returning the same `shared` causes multiple tasks to mutate one container, risking races or **merging into itself**. Even if individual updates are locked, the program must still prove **identity, ownership, and merging** are valid.

### 11.2. Why Not Use `reduce` with a Mutable `ArrayList`?

`reduce(identity, accumulator, combiner)` models **values** and assumes `identity` is a neutral value. If the accumulator mutates the identity list itself, partitions can share references; algebraic assumptions break.

`collect` differs by having a **supplier** creating accumulation containers, making it appropriate when the result needs a mutable builder. After collecting, if the API needs an immutable snapshot, create a **defensive copy** at the appropriate boundary.

### 11.3. Do Not Trade Correctness to Save One Pass

Example merge:

```java
(a, b) -> (a + b) / 2
```

is not a valid way to merge averages for groups of different sizes, because it is **not associative**. To compute average in one pass, retain `sum` and `count` and divide **once at the end**.

Similarly, Java `double` addition has grouping-dependent rounding errors. Using a parallel collector can change low-order digits compared to sequential execution. Depending on requirements, pick algorithms/numeric types with appropriate guarantees or a clear error-tolerance policy.

## 12. Barriers: `sorted`, `distinct`, and Stateful Operations

Not every intermediate operation can process completely element-by-element **without retaining state**.

| Operation | Primary Nature | Resource Implication |
|---|---|---|
| `map` | Usually stateless | Does not automatically create result List |
| `filter` | Usually stateless | Does not automatically create result List |
| `mapToLong` | Stateless, primitive type | Can avoid boxing transformed values |
| `flatMap` | Flattens multiple sub-sources | May create sub-Streams; avoids building flat List |
| `sorted` | **Stateful**, needs global order | Typically must retain many elements to sort |
| `distinct` | **Stateful**, tracks seen elements | Typically needs lookup structure for distinct values |
| `limit`/`skip` | Position/order-dependent when source ordered | Can add coordination cost in parallel |
| `collect(toList())` | Terminal materialization | Intentionally builds result list |

Columns describe **inherent operation semantics**, not a concrete allocation guarantee across every JDK.

### 12.1. `sorted` Cannot Usually "Stream" the First Result Immediately

```java
int minimum = java.util.stream.IntStream
        .of(7, 1, 9, 2)
        .sorted()
        .findFirst()
        .getAsInt();

System.out.println(minimum); // 1
```

To know the **smallest element after sorting**, a general implementation must inspect enough input data; `sorted` is stateful and may require buffering. When only the **minimum value** is needed, the direct method is usually clearer and cheaper:

```java
int minimum = java.util.stream.IntStream
        .of(7, 1, 9, 2)
        .min()
        .getAsInt();
```

On empty sources, `min()` returns `OptionalInt.empty()`; `getAsInt()` in the example is valid only because the source is known non-empty.

### 12.2. `distinct` Must Remember What It Has Seen

```java
long uniqueCount = java.util.stream.Stream
        .of("A", "B", "A", "C")
        .distinct()
        .count();

System.out.println(uniqueCount); // 3
```

To deduplicate general data, seen values must be recognized; this usually requires state proportional to distinct values. Lazy `Stream` does not mean every algorithm uses **O(1)** extra memory.

### 12.3. Reordering `sorted`, `distinct`, `map` Can Be Wrong

```java
java.util.List<String> inputs =
        java.util.Arrays.asList("A", "a", "B");

long caseSensitive = inputs.stream()
        .distinct()
        .map(String::toLowerCase)
        .count(); // 3 logical elements after distinct.

long normalizedDistinct = inputs.stream()
        .map(String::toLowerCase)
        .distinct()
        .count(); // 2: "a", "b".
```

The two pipelines are not equivalent because duplicate identity is determined **before** or **after normalization**. If there is a domain rule normalizing keys, this ordering is part of **semantics**, not a performance detail.

### 12.4. Things to Check When Optimizing `sorted`

- `sorted()` can be replaced by `min`/`max` when only extremes are needed.
- If **top-k** is needed, an algorithm keeping k candidates can save work over full sorting, yet must handle **tie-breaks**, ordering, and empty sources.
- If **all results in order** are needed, global sorting has a cost that fusing `map` cannot erase.
- If the source is already guaranteed sorted appropriately, that property can be leveraged instead of re-sorting; you must prove source and comparator match the contract.

## 13. `limit`, `findFirst`, and Short-Circuiting: Reducing Work, Not Only Memory

A pipeline can **stop early**, reducing how many elements must be processed:

```java
java.util.Optional<String> first = java.util.stream.Stream
        .of("  ", "  Lan ", " An ")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .findFirst();

System.out.println(first); // Optional[Lan]
```

In a sequential Stream, `findFirst` can stop after encountering the first matching element. If you had previously materialized **the entire list** after `map` and `filter`, processing the entire source would have been wasted work.

### 13.1. Early-Stopping Terminal Operations

| API | What It Seeks | Meaning for Large Sources |
|---|---|---|
| `findFirst` | First element in encounter order (if any) | Does not necessarily compute everything |
| `findAny` | Any matching element | Can be more flexible in parallel |
| `anyMatch` | Does any element match predicate? | Can stop upon seeing `true` |
| `allMatch` | Do all elements match predicate? | Can stop upon seeing `false` |
| `noneMatch` | Does no element match? | Can stop upon seeing one matching element |
| `limit(n)` | Take at most n elements | Can reduce downstream work |

**Note:** in a parallel stream, some later elements may already have been processed before task cancellation finishes. Never rely on **exact n mapper calls** for business features or side effects.

### 13.2. Swapping `limit` and `filter` Changes Results

```java
java.util.List<Integer> values =
        java.util.Arrays.asList(1, 2, 3, 4);

java.util.List<Integer> a = values.stream()
        .filter(x -> x % 2 == 0)
        .limit(1)
        .collect(java.util.stream.Collectors.toList());
// [2]

java.util.List<Integer> b = values.stream()
        .limit(1)
        .filter(x -> x % 2 == 0)
        .collect(java.util.stream.Collectors.toList());
// []
```

Case A finds the first even element; case B inspects only the first element and checks if it is even. This is a **business difference**, not an "optimization" to reorder at will.

### 13.3. Do Not Use `peek` as a Mandatory Step

```java
// ANTI-EXAMPLE: relying on peek for side effects.
long count = values.stream()
        .peek(x -> auditLog(x))
        .count();
```

`auditLog` is an illustrative log method. Do not assume `peek` runs once per element: Java may optimize the pipeline per contract, and some pipelines compute `count` from source size without evaluating intermediate callbacks.

If writing audit logs is a **business obligation**, place it at an I/O boundary with an explicit contract instead of turning a diagnostic hook into primary logic.

## 14. Semantics-Preserving Conditions When Refactoring for Fusion

A "fewer lists" refactor is valid only if **outputs and observable behaviors** remain equivalent. Check:

- **Element set:** no dropping, adding, or duplicating elements.
- **Ordering:** if result is a list or string, preserve encounter order per contract.
- **Evaluation count:** pure functions can be fused; side effects must not depend on unguaranteed call counts.
- **Missing data:** are `null`, `Optional.empty()`, and error elements handled identically?
- **Arithmetic:** do overflow, rounding, `NaN`, or numeric types change?
- **Exceptions:** do the same error cases fail at the contracted time/type?
- **Resources:** are I/O and stream closing handled properly?

### 14.1. Pure Functions Make Fusion Easier

Suppose:

```java
static long amountCents(Line line) {
    return line.amountCents();
}
```

With immutable `Line` in the example, this computation depends on line values and reads no environment. Repeated calls on identical inputs yield identical outputs and mutate no external state. We can explore different pipeline organizations to optimize and **prove output equivalence** more easily.

Conversely:

```java
static long expensiveAndStateful(Line line) {
    remoteService.recordVisit(line); // Assumed I/O.
    return line.amountCents();
}
```

You cannot freely duplicate/skip/reorder calls while claiming equivalence. `remoteService` is an assumed external dependency. If recording visits matters, **separate I/O** from computation and design it at the boundary with clear error/idempotency policies.

### 14.2. Exception Ordering Can Differ Too

If `map(f)` can throw and a later filter would drop the result, moving the filter before `map` is valid only if the filter condition can be tested **without calling or duplicating f**. A program might succeed before refactoring yet throw an exception afterward if it evaluates a value that would otherwise have been discarded.

In an API promising only "valid result or error", certain changes in evaluation order may be acceptable **when explicitly defined**; never assume all exceptions are interchangeable.

### 14.3. Floating-Point Numbers Are Not Exactly Associative

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c); // 0.0
```

When fusion or parallelization changes `double` addition grouping, results can change at the bit level. If the problem compares approximate values, state an **error tolerance**; if exact monetary sums are needed, pick appropriate numeric types and rounding rules.

## 15. Fusing with I/O: Avoiding Loading Entire Files into Memory

Not only in-memory Lists, **I/O sources** can also be processed in a streaming fashion. Java 8 has `Files.lines` returning a Stream of text lines, enabling lazy transformations followed by aggregation.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonblankLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(
            path, StandardCharsets.UTF_8)) {
        return lines
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .count();
    }
}
```

This is a **method inside a Java class**; it does not have to live inside `FusionDemo`. For a large file, the pipeline counts non-blank lines without building a `List<String>` holding every line.

### 15.1. Why Is `try-with-resources` Needed?

A Stream from `Files.lines` is backed by an **I/O resource**. Terminal operations do not promise to close all external resources; use `try-with-resources` to close the Stream whether reading/aggregating finishes normally or throws.

Notes:

- Opening `Files.lines` can throw `IOException`.
- Read errors occurring **during consumption** may surface as `UncheckedIOException` per API contract.
- Lazy processing does not make I/O hardware faster, does not control retry/cancellation, and does not replace resource management.
- Internal library buffers still consume memory; "no full-file List" differs from "zero memory".

### 15.2. Need to Read the Same File Twice?

To count lines and simultaneously sum total characters, build a **single-pass summary** instead of opening the file twice, especially when the source is a network stream or non-replayable input.

```java
final class TextStats {
    long nonblankLines;
    long characters;

    void accept(String line) {
        String trimmed = line.trim();
        if (!trimmed.isEmpty()) {
            nonblankLines = Math.addExact(nonblankLines, 1L);
            characters = Math.addExact(
                    characters, trimmed.length()
            );
        }
    }

    void merge(TextStats other) {
        nonblankLines = Math.addExact(
                nonblankLines, other.nonblankLines
        );
        characters = Math.addExact(
                characters, other.characters
        );
    }
}

// Inside try-with-resources:
// TextStats stats = lines.collect(
//         TextStats::new, TextStats::accept, TextStats::merge);
```

`accept` normalizes each line **once**, without creating a list of trimmed strings. `merge` combines summaries legally within non-overflowing domains.

### 15.3. When Is Streaming Insufficient?

If an algorithm needs **random access to all lines**, **full content sorting**, or multi-window processing with complex boundaries, buffering, external memory, temp files, or multiple phases may be needed. Never claim "using Streams" means constant memory.

## 16. Intentional Materialization: Caching, Reuse, and Snapshots

Eliminating every intermediate structure **is not always optimal**. Suppose the same normalized list feeds three reports:

```java
java.util.List<String> normalized = rawNames.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(java.util.stream.Collectors.toList());

long count = normalized.size();
long length = normalized.stream()
        .mapToLong(String::length)
        .sum();
boolean hasAdmin = normalized.stream()
        .anyMatch(s -> s.equalsIgnoreCase("admin"));
```

`rawNames` is the `List<String>` source in the example. Here `normalized` can help because:

- `trim` runs **only once per source element**.
- All three aggregations share **a snapshot of the normalized list**.
- The result can be passed onward to APIs needing a `List`.

### 16.1. Trade-Off Between Storing and Recomputing

Without materializing:

```text
Benefit: less temporary memory.
Trade-off: may have to re-read source/recompute functions.
```

With materializing:

```text
Benefit: reuse intermediate results multiple times.
Trade-off: retains data in memory, allocates, and risks staleness.
```

A good strategy considers:

\[
\text{Total cost}
\approx
\text{recomputation cost}
+\text{retention cost}
+\text{allocation/GC cost}.
\]

This is a qualitative model, not an exact benchmark formula. If the source is a **non-replayable** network stream, materializing may be required to support multiple passes, while requiring **size bounds and memory safety**.

### 16.2. Structural Snapshots Do Not Automatically Guarantee Deep Immutability

A new `List<MutableEntity>` can still hold references to mutable objects. If another callback mutates an entity, subsequent reads see different values. When reproducible testing/computation is needed, inputs should have **clear ownership and immutability contracts**.

## 17. Composing Pipelines Without Duplicating Logic

A risk when optimizing is cramming all conditions into one big `for` block, losing readability and reuse of small functions. You can keep transformations **named** while still avoiding temporary collections.

```java
import java.util.function.Predicate;
import java.util.function.ToLongFunction;
import java.util.stream.Stream;

static Stream<Line> activeLines(Stream<Line> source) {
    return source.filter(Line::isActive);
}

static long totalCents(Stream<Line> source) {
    return activeLines(source)
            .mapToLong(Line::amountCents)
            .reduce(0L, Math::addExact);
}
```

These are **illustrative** methods in the same scope as `Line`. They **take/return a one-shot Stream**, never storing a consumed Stream to reuse later.

### 17.1. Name Functions, Not Intermediate Lists

Replace:

```java
List<Line> active = filterActive(lines);
List<Long> amounts = amountsOf(active);
long total = sum(amounts);
```

with:

```java
long total = lines.stream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

Or extract predicates/mappers as **named method references**. This preserves **higher-order function design and composition benefits** without forcing every step to build a collection.

### 17.2. Transducers as an Idea, Not a Standard Java API

In many FP ecosystems, a **transducer** represents a data transformation independent of input collections and final accumulation mechanisms. It lets you **compose transformers first and apply them in a single reduction pass**.

Java Streams offer `map/filter/flatMap` with a similar goal of reducing materialization, yet there is **no standard `Transducer` in Java SE**. Do not assume every library called a transducer shares identical contracts for ordering, lazy evaluation, or resource management.

### 17.3. Readability Is Also a Resource

A 100-line lambda may save a few temporary objects, yet make business bugs hard to spot and test. Clearly named steps are generally better than "cramming everything into one expression" unless profiling proves performance is a real bottleneck.

## 18. Complexity: Do Not Confuse O(n) with Actual Cost

Suppose the source has `n` elements, `m` survive filtering (`0 ≤ m ≤ n`), and mapper/predicate functions have constant cost in a simple model.

### 18.1. Multi-Pass Traversal Can Still Be O(n)

Materialized pipeline:

```text
filter n elements -> O(n)
map m elements    -> O(m)
sum m elements    -> O(m)
Total             -> O(n + m) = O(n)
```

Fused pipeline:

```text
one pass over source, applying filter/map/reduce
Total -> O(n) if each step is O(1)
```

Both are **O(n)** in Big-O, yet can differ in **constant time factors**, memory touches, allocations, and GC costs. Saying "fusion lowers complexity from O(n) to O(n)" misses the point: the primary win is **reducing temporary structures and pass counts**.

### 18.2. Auxiliary Memory by Purpose

| Design | Typical Auxiliary Memory | Notes |
|---|---|---|
| `filter → List → map → List → sum` | O(m) for temp Lists, plus boxing | Excludes initial source |
| Sequential stateless `stream.filter.mapToLong.reduce` | O(1) for accumulator in model; fixed overhead | Does not guarantee zero allocations |
| `collect(toList())` | O(m) for **output List** | Intentional when caller needs List |
| `sorted` | Typically O(n) for data/buffer to sort | Not a constant-memory streaming pipeline |
| `distinct` | Typically O(u) for u distinct values | Depends on structure/source |
| `groupingBy(key, toList())` | O(n) element references plus Map/groups | Stores every element per group |
| `groupingBy(key, counting())` | O(k) for k groups/counters | Keeps no per-group element Lists |
| Parallel aggregation | Containers/buffers per partition | Depends on splitting and implementation |

**Do not conclude** total application memory is O(1) when the source `List` itself has O(n) elements, or when elements hold large object graphs kept alive by callbacks.

### 18.3. Do Not Treat Every Object as Equal Cost

A boxed `Long`, a Stream wrapper, a reference array, a domain object, and a sort buffer differ vastly in size and lifetime. The JVM can eliminate some allocations via JIT/escape analysis when conditions allow, yet not all allocations disappear.

When facing real memory issues, measure:

- **Allocation rate** (bytes/operation or bytes/second).
- **Heap retained size** and object liveness.
- **GC pauses/throughput**.
- **Peak memory** on large datasets.
- **Pass-count cost and cache locality**.

Merely spotting a `Stream` in code is insufficient to identify where resources are actually spent.

## 19. When Parallelism Complicates Fusion

A Stream can be both lazy and parallel:

```java
long total = lines.parallelStream()
        .filter(Line::isActive)
        .mapToLong(Line::amountCents)
        .reduce(0L, Math::addExact);
```

On the **non-negative** domain in this example, if all values/sums stay within `long`, addition and identity `0` satisfy the conditions to combine partial sums. However:

- **Collector supplier/combiner** must merge properly.
- Callbacks must be **stateless and non-interfering**.
- The source must not be concurrently mutated against contract.
- Ordering must be checked if merging is **non-commutative**.
- Parallel tasks incur split/merge overhead, scheduling, cache traffic, and contention.

### 19.1. Do Not Assume Parallel Reduces Memory

A parallel algorithm can allocate **more intermediate accumulators**, buffers, or coordination structures than a sequential one. `sorted` or `distinct` in parallel pipelines can incur substantial cost coordinating partitions. Thus the goal of **reducing intermediate structures** does not mean turning on `parallel()` everywhere.

### 19.2. Callbacks with I/O Change the Problem

```java
// ANTI-EXAMPLE: never turn payments into a map step just for laziness.
// orders.parallelStream()
//       .map(order -> gateway.charge(order))
//       .collect(toList());
```

`gateway.charge` has side effects. If one task fails, other tasks may already have executed charges; Java Streams provide no global rollback or exactly-once guarantee. "Fusing" I/O calls cannot be treated as a pure optimization: analyze **protocols, idempotency, timeouts, retries, and cancellation**.

### 19.3. When Should You Avoid Parallel?

Examples:

- Small datasets, very light per-element work.
- Sources hard to split evenly.
- Expensive combiners or summary construction.
- Strict ordering combined with stateful operations.
- Other work competing for CPU, or blocking I/O in the pipeline.
- Memory for partition intermediates exceeding budget.

Benchmark only after proving/verifying reduction correctness.

## 20. Grouping: Avoid Per-Group Lists When Only Aggregates Are Needed

A very common case is grouping and taking each group's **count**. A direct approach materializes many lists:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<String> words = java.util.Arrays.asList(
        "An", "Lan", "Binh", "Mai", "Li"
);

Map<Integer, List<String>> groups = words.stream()
        .collect(Collectors.groupingBy(String::length));

Map<Integer, Long> eagerCounts = new java.util.HashMap<>();
groups.forEach((length, elements) ->
        eagerCounts.put(length, (long) elements.size())
);
```

If ultimately only `length → count` is needed, the `List<String>` values inside `groups` are unneeded intermediate structures.

### 20.1. Downstream Collectors Aggregate Directly During Grouping

```java
Map<Integer, Long> fusedCounts = words.stream()
        .collect(Collectors.groupingBy(
                String::length,
                Collectors.counting()
        ));

System.out.println(fusedCounts); // Example: {2=2, 3=2, 4=1}
System.out.println(fusedCounts.equals(eagerCounts)); // true
```

`groupingBy(...,counting())` still creates **the result Map and per-group accumulators**, yet avoids creating **Lists holding every element of every group**. This fuses **grouping** with **aggregation**, fitting callers needing only counts.

### 20.2. Other Downstream Collectors

In Java 8:

- `Collectors.counting()`: counts per group.
- `Collectors.summingLong(mapper)`: sums values per group.
- `Collectors.summarizingLong(mapper)`: statistics count/sum/min/max/average.
- `Collectors.mapping(mapper, downstream)`: transforms elements inside each group's collector.
- `Collectors.reducing(...)`: applies reduction per group.

Since **Java 9**, `Collectors.filtering` and `Collectors.flatMapping` add conditional/flattening handling **inside downstream collectors**.

### 20.3. Outer `filter` and Downstream `filtering` Are Not Always Equivalent

Suppose you want to display **all groups** present in the source, even groups where **no element matches the condition**:

- `stream.filter(p).collect(groupingBy(key))` drops groups with no elements passing `p`.
- `stream.collect(groupingBy(key, filtering(p, toList())))` (Java 9+) can retain the group key mapped to an **empty list**.

Moving the filter changes **group presence semantics**, not just performance. Fusion correctness always comes before resources.

## 21. Short Proof: Single-Pass Pipeline Equals Multiple Temporary Lists

Assume:

- `D` is a finite sequence with defined encounter order.
- `p : T → boolean` is a **pure, total** predicate on the data domain.
- `f : T → U` is a **pure, total** transformation.
- `e` is the initial value of combine operator `⊕` on `U`.
- We use **the same left-to-right order** to fold in both programs.

Compare:

\[
E(D)=
\operatorname{foldLeft}_{\oplus,e}
\bigl(\operatorname{map}(f,\operatorname{filter}(p,D))\bigr)
\]

with a single-pass execution:

```text
acc = e
for x in D, in exact order:
    if p(x):
        acc = acc ⊕ f(x)
return acc
```

Call the single-pass algorithm's result `F(D)`. We prove:

\[
\forall D:\quad E(D)=F(D)
\]

**by induction on the number of elements in `D`**.

### 21.1. Empty Sequence

When `D=[]`:

\[
\operatorname{filter}(p,[])=[]
\]

and:

\[
E([])=e=F([]).
\]

Neither has any elements to process.

### 21.2. Appending One Element at the End

Assume `E(D)=F(D)`. For `D++[x]`, there are two cases:

**Case `p(x)=false`:** both the eager pipeline and single-pass algorithm **skip `x`**, so:

\[
E(D++[x])=E(D)=F(D)=F(D++[x]).
\]

**Case `p(x)=true`:** both append `f(x)` **at the end of the result sequence** and accumulate left-to-right:

\[
\begin{aligned}
E(D++[x])&=E(D)\oplus f(x),\\
F(D++[x])&=F(D)\oplus f(x).
\end{aligned}
\]

By the inductive hypothesis, both results are equal. Thus the statement holds for all finite sequences.

### 21.3. Very Important Note: Sequential Fusion Does Not Require Associativity Yet

The proof above preserves **the exact order and accumulator update rule**. Hence it **does not require** `⊕` to be associative to prove that **eliminating temp Lists in a sequential fold** is valid.

However, to **split data and merge partial results along arbitrary merge trees** in a parallel reduction, we also need **associativity**, a proper identity element, and accumulator/combiner compatibility laws.

These are two different problems:

| Transformation | Core Requirements |
|---|---|
| Eager lists → sequential single pass, keeping calculation order | Same data, pure callbacks, same update operation and order |
| Sequential single pass → parallel reduction | Additional associativity law, identity, valid split/merge, avoiding shared mutation |

Do not use "sequential fusion is valid" to infer "parallel is always valid".

### 21.4. The Proof Does Not Guarantee Identical Costs

Two algorithms can be equal in value while:

- One creates many `ArrayList`s, the other does not.
- One uses primitive `long`, the other boxes into `Long`.
- One creates Stream wrappers without Lists.
- One is better optimized by the JIT under specific runtime conditions.

**Semantic correctness** is the prerequisite duty; **speed/memory** is the subsequent empirical question.

## 22. Measure Performance Rather Than Guessing

A refactor aimed at reducing intermediates should be evaluated with **data**. Running once and subtracting `System.nanoTime()` values is usually insufficient because of JVM JIT, warm-up, allocations, GC, system load, and noise.

### 22.1. Benchmark the Alternatives Properly

For `FusionDemo`, we can measure:

1. `eager(lines)`: creates two temp Lists.
2. `fusedStream(lines)`: sequential stateless Stream then reduce.
3. `singleLoop(lines)`: single-pass loop.
4. `summarize(lines)`: single pass computing **two metrics**.
5. Parallel version if the problem is large enough and merging laws hold.

Compare only variants performing **the same task**. Since `summarize` returns both count and total, doing more work than `fusedStream` prevents treating it as a simple equivalent benchmark.

### 22.2. Methodology with JMH

**JMH (Java Microbenchmark Harness)** is a dedicated tool for JVM microbenchmarks. A reliable experiment should include:

- **Warm-up** giving the JIT opportunities to optimize code.
- Multiple **measurement iterations** and possibly multiple JVM forks.
- **Small, medium, and large** data sizes.
- Varied data distributions, e.g. 0%, 50%, 100% active lines.
- Shared data setup, avoiding accidentally benchmarking input creation.
- Proper **result consumption** to avoid dead-code elimination.
- Measuring both **throughput/latency** and **allocation** when intermediate structures are the question.

Using JMH requires adding compatible project dependencies/configuration; this is a **recommended measurement procedure**, not benchmark results executed in this lesson.

### 22.3. Questions to Answer from Data

| Metric | Question |
|---|---|
| ns/op or ops/s | Does it save significant CPU? |
| B/op | Does it reduce temporary allocations? |
| GC count/time | Does garbage collection pressure drop? |
| Peak heap | Does large data hit memory limits? |
| p95/p99 latency | Does latency improve under real load? |
| CPU utilization | Is there parallel scheduling overhead or contention? |
| Correctness checks | Does optimization preserve outputs and errors per contract? |

Never conclude "Streams are slow" or "Streams are fast" from a single dataset; and do not rewrite the whole codebase into manual loops if gains are negligible relative to maintenance cost.

## 23. Safe Refactoring Process to Reduce Intermediate Structures

A practical workflow for code reviews:

1. **Find temporary collections.** Spot `List`/`Map`s used only by the immediate next step and discarded.
2. **Document output contract.** Is final output a sum, count, group, list, or encounter order?
3. **Document side-effect obligations.** Do mappers/predicates read clocks, randoms, write databases, or mutate objects?
4. **Bound data types and errors.** Nulls, overflow, NaN, exceptions, rounding boundaries, empty data.
5. **Extract transformations into named functions.** Preserve readability/testability; don't cram everything into one lambda.
6. **Try a stateless lazy pipeline.** `filter → map/mapToLong → terminal` without intermediate `collect(toList())`.
7. **If multiple aggregates are needed**, consider `summaryStatistics` or a multi-field collector.
8. **If grouping is needed**, use appropriate downstream collectors rather than defaulting to group Lists.
9. **Check stateful barriers.** `sorted`, `distinct`, `limit`, windows, or order-dependent sources.
10. **Manage I/O.** With `Files.lines` or closeable sources, use `try-with-resources` and handle errors.
11. **Write equivalence tests.** Outputs, ordering, edge cases, and error contracts must match.
12. **Measure performance/memory.** Based on real data sizes, measuring allocation/GC.
13. **Enable parallelism only after proving laws.** Verify combiners, identity, source snapshots, and side effects.
14. **Evaluate readability.** If fusion blurs key conceptual boundaries or causes repeated recomputation, consider intentional materialization.

### 23.1. Quick Decision Table

| Need | Typically Suitable Direction | Notes |
|---|---|---|
| Only sum/count needed | `filter/mapToLong/reduce` or specialized terminal | Build no temp Lists |
| Multiple metrics simultaneously | `summaryStatistics` or summary collector | Watch overflow and associativity |
| Keep all filtered elements | `collect(toList())` | List is **output**, not waste |
| Reuse same result across reports | Intentional snapshot materialization | Trades memory against recomputation |
| Per-group counts/sums | `groupingBy(key, downstream)` | Avoid unnecessary per-group Lists |
| Top-k needed | Appropriate top-k selection algorithm | Do not sort everything by default |
| Sort all elements | `sorted`/sort with clear contract | Real memory and CPU costs |
| Source is a large file | Streaming I/O with `try-with-resources` | Errors and resource closing still matter |
| Optimize with parallel | Verify algebra + benchmark | Never use shared mutable accumulators |

## 24. Testing Equivalence Before/After Fusion

First check that **both program organizations satisfy the exact same contract** across the entire supported domain.

### 24.1. Empty Sequences, Single Elements, and Filter Branches

Using `FusionDemo` defined above:

```java
List<Line> empty = java.util.Collections.emptyList();

List<Line> oneActive = java.util.Arrays.asList(
        new Line(true, 1L, 750L)
);

List<Line> allInactive = java.util.Arrays.asList(
        new Line(false, 2L, 999L),
        new Line(false, 3L, 888L)
);

List<List<Line>> cases = java.util.Arrays.asList(
        empty, oneActive, allInactive
);

for (List<Line> input : cases) {
    long eagerResult = eager(input);
    long fusedResult = fusedStream(input);
    long loopResult = singleLoop(input);

    if (eagerResult != fusedResult
            || fusedResult != loopResult) {
        throw new AssertionError("Refactor changed result");
    }
}
```

This test stays within `FusionDemo`'s methods. It checks empty sources, single elements, and completely filtered-out inputs.

### 24.2. Boundary Values and Overflow

A line with a large unit price or quantity can overflow `amountCents()`:

```java
Line overflow = new Line(true, 2L, Long.MAX_VALUE);

// Both eager(...) and fusedStream(...) must obey
// overflow reporting policy via Math.multiplyExact.
```

In the example, `active` is checked **before** computing line amount. If an **inactive** line has values whose product would overflow, both correct pipelines must **skip that line** rather than computing amounts first and filtering later:

```java
List<Line> ignored = java.util.Arrays.asList(
        new Line(false, 2L, Long.MAX_VALUE)
);

if (fusedStream(ignored) != 0L) {
    throw new AssertionError("Inactive line was counted");
}
```

This clearly shows how **reordering transformations can change exception behavior**.

### 24.3. Property-Based Checks

For lines with well-defined `amountCents()` and sums within `long`:

- `eager(input) == fusedStream(input) == singleLoop(input)`.
- Adding an inactive line **does not change the sum**.
- Concatenating two non-negative valid-sum inputs yields a sum equal to the sum of the two parts.
- Summary `selectedCount` equals the number of active lines.
- When all lines are inactive, both sum and count are 0.
- No operation mutates `Line`s or the source `List` if immutability is contracted.

**Property-based testing** can generate many short lists, vary inactive element positions, and verify these properties. Avoid letting **the same bug exist in both compared implementations**: combine differential tests with independent invariants.

### 24.4. Do Not Turn Benchmarks into Correctness Tests

If an algorithm changes without semantic tests, a faster benchmark might simply be **dropping data**. Ensure error cases, missing data, and ordering are verified before reading performance charts.

### 24.5. Verifying Memory Impact in Practice

Reducing intermediate Lists in code is an **informed performance hypothesis**. Tests/profilers can show:

- Fewer `ArrayList` allocations.
- Fewer boxed `Long` objects.
- Improved allocation rate/GC time.
- Lower peak heap on large datasets.

Yet outcomes depend on implementation, escape analysis, and problem size; do not write unit tests asserting an **exact absolute byte allocation** unpromised by the API.

## 25. Self-Check Questions

**Question 1.** What are the "intermediate structures" in `filter → List → map → List → sum`? When is the filtered list a **necessary** result that should not be eliminated?

**Question 2.** Distinguish **expression-level fusion** from **execution-level fusion** in Java Streams.

**Question 3.** Why does `stream.filter(p).map(f).reduce(...)` normally need no `List` between `filter` and `map`?

**Question 4.** Given `List<Integer>`, write a Java 8 pipeline filtering positive numbers, doubling them using `long` arithmetic, and summing without boxing each step's result.

**Question 5.** State the `map fusion` law. List at least two assumptions making it safe to apply when refactoring.

**Question 6.** When can `filter(p).filter(q)` be written as a single `filter(x -> p(x) && q(x))`? Why should the order of the two predicates not be swapped arbitrarily?

**Question 7.** Are `filter(x>0).map(abs)` and `map(abs).filter(x>0)` equivalent on `[-2,1,3]`? Compute both results.

**Question 8.** Why can `filter(x -> q(f(x))).map(f)` be slower than `map(f).filter(q)`?

**Question 9.** To sum even numbers in `List<List<Integer>>`, use `flatMap` and a primitive stream without creating a flat List.

**Question 10.** Does `flatMap` guarantee zero object allocations? State the main benefit it usually delivers.

**Question 11.** If only the minimum value is needed, why can `sorted().findFirst()` be costlier than `min()`?

**Question 12.** Is `distinct().map(String::toLowerCase)` always equivalent to `map(String::toLowerCase).distinct()`? Give a counterexample.

**Question 13.** Why does `filter(isEven).limit(1)` differ from `limit(1).filter(isEven)`?

**Question 14.** Explain why a Stream can be consumed only once. If three reports are needed from the same normalized data, give two strategies and their trade-offs.

**Question 15.** Design a single-pass summary computing **count and total** of active lines. What conditions must the combiner satisfy for parallel execution to be valid?

**Question 16.** What can replace `Collectors.groupingBy(key, toList())` if the goal is solely counting elements per group? Which structures does that avoid?

**Question 17.** Why should `Files.lines(path)` be used with `try-with-resources`? What is the memory benefit of streaming?

**Question 18.** Does changing `reduce(0L,Math::addExact)` to `sum()` always preserve the overflow contract? Why?

**Question 19.** Why does eliminating intermediate Lists in a **sequential** fold not automatically prove `parallel()` is also valid?

**Question 20.** List five metrics or conditions to inspect when benchmarking `eager`, `fusedStream`, and `singleLoop`. Why not run once and draw conclusions?

<details>
<summary>Suggested Answers</summary>

1. The Lists holding filtered elements and transformed values before summing. If the API must return filtered elements or reuse them multiple times, the list can be an intentional output/cache.
2. Expression level composes functions, e.g., `map(f).map(g)` into `map(g∘f)`; execution level processes element-by-element in a lazy pipeline without creating Lists between steps.
3. `map` and `filter` are lazy intermediate operations; terminal `reduce` can consume pipeline results directly.
4. E.g. `values.stream().filter(x -> x > 0).mapToLong(x -> 2L * x).sum()`, keeping `long` overflow/domain under control.
5. `map(g,map(f,xs)) = map(g∘f,xs)` by value. Safely applied when functions are pure, input domains fit, and contracted side effects/exceptions do not alter.
6. When keeping elements matching both p and q under matching predicates; `&&` short-circuits. Swapping order can alter errors (nulls), costs, or side effects.
7. No. The first returns `[1,3]`; the second returns `[2,1,3]` because negatives become positive before filtering.
8. `f` may be called **twice** for retained elements, raising CPU or changing side effects. Keep `map(f).filter(q)` to evaluate `f` once.
9. `batches.stream().flatMap(List::stream).filter(x -> x % 2 == 0).mapToInt(Integer::intValue).sum()`.
10. No. It can allocate sub-Streams or pipeline objects. The benefit is avoiding materializing a **flat list holding all elements** just to consume onward.
11. `sorted` is stateful and may buffer/sort everything; `min` only compares to keep the extreme element.
12. No. For `["A","a","B"]`, `distinct` first keeps three elements then normalizes to `["a","a","b"]`; normalizing first then `distinct` yields two elements.
13. The first finds the first even element; the second inspects only the first element and filters it. For `[1,2,3,4]`, results are `[2]` and `[]` respectively.
14. Terminal operations consume the Stream; the same instance cannot be reused. Either rerun the pipeline from a repeatable source or materialize a normalized snapshot and reuse it, trading CPU/I/O against memory.
15. Use `Summary(total,count)`; supplier creates new containers, accumulator adds right data, combiner merges **both fields**, is associative with valid identity, and avoids shared mutable accumulators.
16. `groupingBy(key, counting())`; avoids Lists holding all elements of every group when only counts are needed.
17. Because the Stream holds file resources needing closing. It processes sequentially line-by-line to aggregate without loading the whole file into a List; still uses I/O buffers.
18. No. `LongStream.sum()` uses standard `long` addition which can overflow silently; `Math.addExact` reports overflow via exception.
19. Sequential folding keeps ordering/grouping so it needs no parallel laws; parallel reduces parts via different groupings, needing associativity, identity, combiner compatibility, and stable sources.
20. E.g. time/op, throughput, bytes/op, GC, peak heap, source size, active ratio, and warm-up. A single run suffers JIT/GC/system-load noise and does not represent real conditions.

</details>

## Takeaways

- **Fusion/deforestation** removes **unnecessary intermediate structures** between transformations; it does not mean zero allocations or guaranteed speedups.
- **`map`, `filter`, and many Stream transformations are lazy.** A terminal reduction can process element-by-element without building a List after every step.
- **Map/filter fusion must preserve semantics**: element sets, ordering, nulls, errors, arithmetic, and side effects; do not swap `map` with `filter` or `limit` arbitrarily.
- **Primitive streams** avoid boxing numeric results; **single-pass collectors** can compute multiple metrics without scanning the source repeatedly.
- **`sorted`, `distinct`, grouping, and parallel execution carry real state/buffer costs**; lazy does not mean O(1) memory for every algorithm.
- **Intentional materialization is sensible** when callers need a list, snapshot, or multiple reuses; never sacrifice readable code structure blindly for performance.
- **Sequential correctness differs from parallel correctness**: parallel reductions require associativity, valid identity/combiners, and no contract-breaking shared mutable state.
- **Test equivalence first, benchmark afterward** using representative data, allocation/GC/latency metrics, and reliable harnesses; do not judge from syntax brevity.
