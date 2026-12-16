# findFirst, findAny, match, and Early Termination

## 1. The Problem: Once You Have the Answer, Why Keep Scanning?

A program may receive hundreds of thousands of records yet only need to know **whether any record matches**, **whether all records are valid**, or **grab the first matching element**. If it always transforms the entire list before looking up the answer, substantial work becomes unnecessary.

Suppose we have a list of orders in arrival order:

```java
import java.util.List;

record Order(
    String id,
    boolean paid,
    boolean cancelled,
    long totalVnd
) {}

List<Order> orders = List.of(
    new Order("O-01", false, false, 100_000),
    new Order("O-02", true,  false, 240_000),
    new Order("O-03", true,  true,  150_000),
    new Order("O-04", true,  false, 300_000)
);
```

To get the first **paid and non-cancelled** order, we can write:

```java
import java.util.Optional;

Optional<Order> firstEligible = orders.stream()
    .filter(order -> order.paid() && !order.cancelled())
    .findFirst();

// Optional[Order[id=O-02, ...]]
```

Once the first matching element is found in this simple sequential pipeline, Stream **does not need to continue checking subsequent elements** to produce the result. That is the intuition behind **short-circuiting**, or **early termination**.

If you only need to ask whether any matching order exists:

```java
boolean exists = orders.stream()
    .anyMatch(order -> order.paid() && !order.cancelled());

// true
```

`anyMatch` can conclude as soon as it finds one element where the predicate returns `true`.

If you need to know whether every order has a valid ID:

```java
boolean allHaveIds = orders.stream()
    .allMatch(order -> order.id() != null && !order.id().isBlank());

// true
```

`allMatch` can conclude immediately upon encountering one **failing** element. These operations are the subject of this lesson in the **Stream API** chapter, part of the **FUNCTIONAL_PROGRAMMING** module: applying functional thinking, immutability, higher-order functions, composition, and understanding effect/ordering constraints when designing software.

**Core objective:** Distinguish *“the operation's result does not require scanning all data”* from *“the JVM is guaranteed to invoke the predicate the minimum possible number of times”*. The first is a property of short-circuiting; the second **is not an absolute guarantee**, especially under parallelism or combined with stateful stages.

### After This Lesson, You Can

1. Explain `findFirst`, `findAny`, and the three match operations `anyMatch`, `allMatch`, `noneMatch`.
2. Accurately predict outputs on ordered, unordered, and empty Streams.
3. Identify cases where a pipeline can **stop early** vs. cases where an operation like `sorted` forces inspecting most or all data.
4. Avoid confusing laziness, terminal operations, short-circuiting, and thread safety in parallel execution.
5. Use `Optional`/`OptionalInt` properly when no element is found.
6. Avoid side effects in predicates, especially with `parallelStream`.
7. Choose APIs expressing exact business intent and test behavior rather than relying on callback invocation counts.

## 2. Review: What Makes Up a Stream Pipeline?

Java's Stream API represents a **data processing pipeline**, not a collection holding precomputed results.

```text
Data source
    │
    ▼
stream()
    │
    ▼
filter / map / sorted / distinct / limit ...  [intermediate]
    │
    ▼
findFirst / findAny / anyMatch / allMatch ... [terminal]
    │
    ▼
Optional<T> or boolean
```

Two categories of operations to distinguish:

| Operation category | Examples | Result |
| --- | --- | --- |
| **Intermediate operation** | `filter`, `map`, `sorted`, `limit` | Returns a new Stream, building the pipeline |
| **Terminal operation** | `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` | Consumes the pipeline and returns a result |
| **Short-circuiting intermediate** | `limit`, `takeWhile` | Can bound how much of the source needs processing |
| **Short-circuiting terminal** | `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` | Can determine the result before inspecting all data |

Example:

```java
var pipeline = orders.stream()
    .filter(Order::paid)
    .filter(order -> !order.cancelled());

// No terminal operation yet: no result requested.
Optional<Order> selected = pipeline.findFirst();
```

Intermediate operations are typically **lazy**: calling `filter` or `map` only constructs a processing description; their callbacks are triggered while the terminal operation processes data. The JVM can fuse steps, skip unnecessary computations per contract, or reschedule execution, so you cannot deduce exact callback counts simply by reading the stages in a pipeline.

**A Stream is for single consumption only.** After `findFirst`, `anyMatch`, or any terminal operation, do not call another terminal operation on that same Stream.

## 3. Quick Reference: Five Terminal Operations to Remember

| Operation | Return type for `Stream<T>` | Question answered | Termination opportunity |
| --- | --- | --- | --- |
| `findFirst()` | `Optional<T>` | What is the first element in encounter order? | As soon as a matching element in the pipeline is found |
| `findAny()` | `Optional<T>` | Can an arbitrary element be picked? | As soon as any returnable element is available |
| `anyMatch(p)` | `boolean` | Does **at least one** element satisfy `p`? | Upon seeing an element where `p` is `true` |
| `allMatch(p)` | `boolean` | Do **all** elements satisfy `p`? | Upon seeing an element where `p` is `false` |
| `noneMatch(p)` | `boolean` | Do **no** elements satisfy `p`? | Upon seeing an element where `p` is `true` |

If the Stream is **empty**:

| Operation | Result |
| --- | --- |
| `findFirst()` | `Optional.empty()` |
| `findAny()` | `Optional.empty()` |
| `anyMatch(p)` | `false` |
| `allMatch(p)` | `true` |
| `noneMatch(p)` | `true` |

These are not arbitrary exceptions. The three match methods express logical quantifiers over the set of elements; Section 9 explains why `allMatch` and `noneMatch` evaluate to true on an empty set.

## 4. `findFirst`: Finding the First Element in Encounter Order

Signature:

```java
Optional<T> findFirst()
```

`findFirst` returns an `Optional` holding **the first element in encounter order**, if the Stream is ordered and non-empty. If the Stream has no encounter order, it may return **any element**.

```java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(7, 3, 9, 1);

Optional<Integer> first = numbers.stream().findFirst();

System.out.println(first.orElse(-1)); // 7
```

Standard `List`s have encounter order matching element positions. In a pipeline without order-changing stages, `findFirst` reflects that order.

### 4.1. `filter` Then `findFirst`

```java
Optional<Integer> firstGreaterThanFive =
    List.of(2, 4, 8, 10, 12).stream()
        .filter(n -> n > 5)
        .findFirst();

System.out.println(firstGreaterThanFive.orElse(-1));
// 8
```

When traversing an ordered sequential source, `2` and `4` are discarded, and `8` is the first element matching the predicate. Remaining elements do not need to be checked to know which comes “first”.

### 4.2. “First” Means First **After Prior Transformations**

```java
import java.util.Comparator;

Optional<Integer> smallest =
    List.of(7, 3, 9, 1).stream()
        .sorted()
        .findFirst();

System.out.println(smallest.orElse(-1)); // 1
```

Here the order established by `sorted()` is `[1,3,7,9]`, so “first” is `1`. However, `sorted` must examine enough of the finite source to determine ordering; `findFirst` stopping at the first element **does not mean** the whole pipeline reads only one source element.

### 4.3. No Matching Element

```java
Optional<Integer> missing =
    List.of(1, 3, 5).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();

System.out.println(missing.isEmpty()); // true
```

`findFirst` does not return `null` when absent; it returns `Optional.empty()`. Callers must handle absence explicitly through the `Optional` API.

## 5. What Is Encounter Order and Why Does It Matter?

**Encounter order** is the sequence in which a Stream defines elements will be visited if the source or pipeline establishes an ordering rule.

Common examples:

- `List.stream()`: preserves list order.
- `Arrays.stream(array)`: preserves array order.
- `IntStream.range(start,end)`: ascending numeric order.
- `HashSet.stream()`: does not promise a stable list-like iteration order.
- `HashMap` and unordered sources: do not rely on “first element” as a business rule.
- `Stream.unordered()`: drops encounter-order constraints, potentially enabling optimizations in some pipelines.

```java
import java.util.HashSet;
import java.util.Set;

Set<String> ids = new HashSet<>();
ids.add("A");
ids.add("B");
ids.add("C");

var chosen = ids.stream().findFirst();

// Cannot assert it always picks "A" or the first inserted item.
```

An output appearing consistent across a few runs **does not constitute an API guarantee**.

### 5.1. Business “First” Must Have an Explicit Rule

Suppose the requirement is “the earliest created order”. If data has no guaranteed ordering, `findFirst` cannot infer what “earliest” means on its own.

```java
record Event(String id, long createdAtEpochMillis) {}

List<Event> events = List.of(
    new Event("E-2", 200),
    new Event("E-1", 100)
);

var earliest = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    );
```

`min` compares by timestamp and breaks ties deterministically using `id`. This is **a different problem** from “take the first item in the list”. `min` normally inspects every element to guarantee the minimum, so it is not a short-circuiting terminal operation like `findFirst`.

If data is **already properly sorted** per contract, `findFirst` fits nicely. Otherwise, sort or use `min`/`max` with an explicit criterion.

## 6. `findAny`: Does Not Promise the First Element

Signature:

```java
Optional<T> findAny()
```

`findAny` returns **any** element of the Stream, if present. Its contract explicitly permits **nondeterministic** selection, especially to allow optimizations in parallel environments.

```java
List<String> names = List.of("An", "Binh", "Chi");

Optional<String> someName = names.stream()
    .findAny();

// Yields some name from the Stream; never rely on it always being "An".
```

On a simple sequential `List` Stream, implementations often return the same element as `findFirst`. Yet that **is not required** by `findAny`. Changing the pipeline, JDK implementation, or parallel execution can pick a different element.

### 6.1. Why Do Both `findFirst` and `findAny` Exist?

The two methods express **two distinct contracts**:

- `findFirst`: selection obeys encounter order when the Stream is ordered.
- `findAny`: any matching element is acceptable.

With `parallelStream`, preserving “first in encounter order” can require coordination across tasks processing different slices of the source. If order is unnecessary, `findAny` can avoid some of those constraints. However, **faster execution is not guaranteed in every case**: it still depends on source, size, pipeline, predicate cost, and runtime environment.

### 6.2. Appropriate Use Cases

Example picking any invalid product for manual inspection:

```java
record Product(String sku, boolean invalid) {}

List<Product> products = List.of(
    new Product("BOOK", false),
    new Product("PEN", true),
    new Product("BAG", true)
);

Optional<Product> sampleInvalid = products.parallelStream()
    .filter(Product::invalid)
    .findAny();
```

If you want **any sample error**, `findAny` fits well. If the requirement is “report the error at the earliest line number”, use an ordered source with `findFirst` or an explicit `min` criterion.

### 6.3. Do Not Use `findAny` for Reproducible Critical Decisions

Decisions like “which order gets processed first”, “which user gets priority”, or “which record gets deleted” normally require deterministic rules. Using `findAny` can cause outcomes to vary with thread scheduling or source structure.

**Selection nondeterminism does not mean cryptographically secure randomness.** `findAny` is not a random number generator, nor a fair random sampler.

## 7. Comparing `findFirst` and `findAny` in Parallel Streams

```java
import java.util.stream.IntStream;

var first = IntStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n > 900_000)
    .findFirst();

var any = IntStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n > 900_000)
    .findAny();

System.out.println(first.orElse(-1)); // 900001
System.out.println(any.isPresent()); // true
```

The `range` source is ordered. `findFirst` must return `900001`, the smallest number greater than `900000` in the ascending sequence. `findAny` may return **any number from 900001 to 999999**. Never infer that `findAny` also returns `900001` just because one test run produced it.

### 7.1. Both Short-Circuit, Yet Differ in Constraints

A short-circuiting operation may **avoid** processing the entire source to produce an answer. In parallel execution, multiple workers may already be inspecting different segments before a final answer is chosen. Hence:

- There is no guarantee only the minimum number of elements get inspected.
- There is no guarantee callbacks after the chosen element have not already run.
- There is no guarantee `findAny` and `findFirst` take the same time.
- Never place DB writes or email sending inside predicates expecting “only once”.

### 7.2. When to Use `unordered()`?

If ordering truly does not matter, consider:

```java
var selected = products.parallelStream()
    .unordered()
    .filter(Product::invalid)
    .findAny();
```

`unordered` **removes the pipeline's encounter-order constraint** if any exists. In certain scenarios, this allows less constrained parallel processing. It does not shuffle data, generate randomness, or guarantee speedup. Use it only when business contracts do not require ordering.

## 8. The Three Match Operations Are Logical Questions

Java provides:

```java
boolean anyMatch(java.util.function.Predicate<? super T> predicate);
boolean allMatch(java.util.function.Predicate<? super T> predicate);
boolean noneMatch(java.util.function.Predicate<? super T> predicate);
```

Mathematical meaning, with `p(x)` as the predicate:

```text
anyMatch(p)
    ∃ x in Stream : p(x)

allMatch(p)
    ∀ x in Stream : p(x)

noneMatch(p)
    ∀ x in Stream : ¬p(x)
    equivalent to ¬∃ x in Stream : p(x)
```

`∃` means “there exists at least one”; `∀` means “for all”.

### 8.1. `anyMatch` Searches for Proof of Existence

```java
boolean hasEven = List.of(3, 5, 8, 10).stream()
    .anyMatch(n -> n % 2 == 0);

// true because n = 8 or 10 exists.
```

Upon finding one element where the predicate returns true, enough evidence exists to conclude `anyMatch` is true, enabling early termination.

If every element returns false, the entire **finite** source must be inspected to return false, unless the pipeline has other bounds or knowledge.

### 8.2. `allMatch` Searches for a Counterexample

```java
boolean allPositive = List.of(1, 3, -2, 4).stream()
    .allMatch(n -> n > 0);

// false, because -2 is not positive.
```

Seeing just one failing element suffices to return false. If every element is true, the full finite source must be checked to return true under normal traversal.

### 8.3. `noneMatch` Searches for a Violation of “None”

```java
boolean noNegative = List.of(1, 3, -2, 4).stream()
    .noneMatch(n -> n < 0);

// false, because -2 is present.
```

`noneMatch` returns true when **no element** makes the predicate true. Upon seeing one element where the predicate is true, it can stop and return false.

## 9. Empty Sets: Why Are `allMatch` and `noneMatch` True?

Consider an empty Stream:

```java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0);

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0);

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0);

// any  = false
// all  = true
// none = true
```

All three results are logically sound:

- **`anyMatch`**: no element exists as proof of existence, so false.
- **`allMatch`**: no counterexample falsifies “every element satisfies the predicate”, so true.
- **`noneMatch`**: no element violates “no element satisfies the predicate”, so true.

The truth of `allMatch` on an empty set is known as **vacuous truth**.

### 9.1. Important Business Consequence

Suppose we want to check whether every member of a group has confirmed:

```java
List<String> confirmations = List.of();

boolean allConfirmed = confirmations.stream()
    .allMatch(value -> value.equals("confirmed"));

// true
```

If business logic requires **at least one member** and all confirmed, `allMatch` alone is insufficient:

```java
boolean validGroup =
    !confirmations.isEmpty()
    && confirmations.stream()
        .allMatch("confirmed"::equals);

// false
```

This is a classic case where an **operator is logically sound yet insufficient for the business contract**. Empty data may be valid mathematically, yet invalid for purchase orders, approval groups, or forms.

### 9.2. Match on an Empty Stream Does Not Invoke the Predicate

In the example above, there are zero elements, so `predicate.test` is never called for an element. When testing, verify **returned values** and business invariants; never turn callback invocation counts into an application design mechanism.

## 10. Stopping Conditions of Each Match Operation

Viewed as a state table:

| Operation | Sees predicate true | Sees predicate false | Reaches end without stopping |
| --- | --- | --- | --- |
| `anyMatch(p)` | Sufficient proof → returns true | Not enough → continues | Returns false |
| `allMatch(p)` | Not enough → continues | Counterexample found → returns false | Returns true |
| `noneMatch(p)` | Forbidden element found → returns false | Not enough → continues | Returns true |

Diagram:

```text
anyMatch(p):
  next element ── p(x) == true? ── Yes ──> true
                       │
                       No
                       ▼
                 more elements?
                  Yes → loop
                  No  → false

allMatch(p):
  next element ── p(x) == false? ─ Yes ─> false
                       │
                       No
                       ▼
                 more elements?
                  Yes → loop
                  No  → true

noneMatch(p):
  next element ── p(x) == true? ── Yes ──> false
                       │
                       No
                       ▼
                 more elements?
                  Yes → loop
                  No  → true
```

The diagram shows **result semantics and short-circuiting opportunities**. It is not a mandatory specification of scheduling or callback counts across all Stream types, especially parallel ones.

## 11. How Do `filter(...).findAny()` and `anyMatch(...)` Differ?

Both approaches below answer **whether any valid element exists**:

```java
boolean existsViaFind = orders.stream()
    .filter(Order::paid)
    .findAny()
    .isPresent();

boolean existsViaMatch = orders.stream()
    .anyMatch(Order::paid);
```

With pure data and predicates, both boolean results are equivalent: at least one paid order exists.

However, they differ in **output contract**:

- `findAny` returns `Optional<Order>`: you can inspect/use the chosen element itself.
- `anyMatch` returns `boolean`: only confirms existence without exposing an element.

If only a boolean is needed, `anyMatch` usually expresses intent more directly. If **a specific order** is needed for display or further processing, `findAny` fits better; if the first order by encounter order is required, use `findFirst`.

### 11.1. Do Not Mechanically Convert Every `findFirst` Into `anyMatch`

```java
Optional<Order> selected = orders.stream()
    .filter(Order::paid)
    .findFirst();
```

`selected` preserves **data** needed downstream. Changing it to `anyMatch(Order::paid)` discards the `Order`. Conversely, calling `findFirst()` only to immediately call `isPresent()` when the element itself is unneeded obscures the “existence check” intent.

## 12. Logical Equivalences Among `anyMatch`, `allMatch`, and `noneMatch`

For a **pure, terminating** predicate over the same finite source with stable semantics:

```text
noneMatch(p) = !anyMatch(p)

allMatch(p) = !anyMatch(x -> !p(x))

noneMatch(p) = allMatch(x -> !p(x))
```

Example:

```java
List<Integer> values = List.of(1, 2, 3);

boolean noEven =
    values.stream().noneMatch(n -> n % 2 == 0);

boolean notAnyEven =
    !values.stream().anyMatch(n -> n % 2 == 0);

// Both values are false.
```

Remember **a Stream is consumed once**; both operations above obtain separate `values.stream()` instances rather than calling two terminal operations on one Stream.

### 12.1. Do Not Apply Laws When Callbacks Hold External State

If `p` increments a counter, reads the system clock, or logs, replacing one match operation with a negated equivalent can change invocation counts, order, or observable behavior—especially in parallel streams.

Furthermore, if the predicate **throws an exception** before the operation concludes, the result is not a normal boolean. When applying laws to refactor, verify **domain assumptions and observability**.

## 13. Short-Circuiting Is Not a Command to “Visit Exactly N Elements”

In a simple sequential pipeline:

```java
List<Integer> values = List.of(2, 4, 7, 8, 10);

boolean found = values.stream()
    .anyMatch(n -> n % 2 != 0);

// true upon encountering 7 in this example.
```

We can picture the callback running on `2`, `4`, and then `7`. This is a helpful mental model for **sequential pipelines on ordered sources without blocking stages**.

Yet stronger claims like “`anyMatch` always invokes the predicate exactly three times” are not a general contract for all pipelines, because:

1. **Parallel execution:** other workers may already evaluate later elements before the result is published.
2. **Different source traits:** the pipeline may lack encounter order.
3. **Intermediate operations:** `sorted`, `distinct`, and similar stages affect upstream work.
4. **Stream optimizations:** implementations may optimize within contract limits without promising sequential loop-like callback execution for side effects.

If the application truly requires “act on the first three elements and no more”, use an **explicit loop with a stopping condition** or an orchestration mechanism with matching guarantees; never rely on incidental predicate call counts.

## 14. Why Should Predicates Be Pure Without Shared State?

A `Predicate<T>` maps data to a boolean:

```java
import java.util.function.Predicate;

Predicate<Order> isEligible =
    order -> order.paid() && !order.cancelled();
```

When a predicate depends solely on valid `Order` values, it can be re-evaluated or rescheduled without causing external effects.

Risky approach:

```java
import java.util.ArrayList;
import java.util.List;

List<String> touchedIds = new ArrayList<>();

boolean exists = orders.parallelStream()
    .anyMatch(order -> {
        touchedIds.add(order.id()); // Shared mutable state!
        return order.paid();
    });
```

Problems:

- `ArrayList` is unsafe under concurrent modifications across threads.
- Short-circuiting means `touchedIds` **does not necessarily** contain all IDs.
- Order and count of added IDs vary across runs.
- If the callback sends emails or writes to a DB, short-circuiting does not guarantee “sent only once”.

### 14.1. Rewriting as a Functional Core

```java
static boolean eligible(Order order) {
    return order.paid() && !order.cancelled();
}

boolean anyEligible =
    orders.parallelStream().anyMatch(
        StreamLesson::eligible // Assuming the method lives in StreamLesson.
    );
```

Or without a method reference:

```java
boolean anyEligible =
    orders.parallelStream()
        .anyMatch(o -> o.paid() && !o.cancelled());
```

The computation returns a boolean without mutating external state. To audit, explicitly define **auditing the decision outcome** (e.g., “at least one valid order exists”) or a dedicated full audit pass, rather than hiding audits inside a short-circuitable predicate.

## 15. Parallel Execution: Short-Circuiting Does Not Immediately Cancel All Work

`parallelStream` or `stream.parallel()` lets the runtime split the source into chunks and process concurrently when appropriate.

```java
boolean hasLarge =
    java.util.stream.IntStream.range(0, 1_000_000)
        .parallel()
        .anyMatch(n -> n > 900_000);
```

Once one worker finds a matching number, the system can decide `true` and signal other tasks to stop via the pipeline's internal cancellation mechanism. Yet several tasks may **already have run or be in progress**.

Therefore:

- There is no guarantee the predicate runs only once on matching elements.
- There is no guarantee which matching element is evaluated first in wall-clock time.
- Cancellation is not guaranteed to interrupt blocking I/O operations.
- Never use short-circuiting as a rollback or cancellation mechanism for business tasks.

**Short-circuiting is a result-determination rule, not a transaction manager.**

### 15.1. `findFirst` Must Still Preserve Order on Ordered Sources

If a `List` has encounter order and we call `parallelStream().findFirst()`, the result must be the pipeline's first element in encounter order, even if another worker found a later matching element sooner.

This can require more coordination than `findAny`. Do not assume parallel should be used for every query; small sources with cheap predicates often run more simply and efficiently sequentially.

### 15.2. Parallel Tests Should Not Assert Callback Counts

A test asserting “the predicate ran exactly 21 times” can fail even when the boolean result is right and the implementation obeys its contract. With parallel streams, test **results and meaningful invariants**, never tying tests to one thread schedule.

## 16. How `limit`, `takeWhile`, and `dropWhile` Affect Early Termination

A short-circuiting terminal can combine with **short-circuiting intermediate operations**.

### 16.1. `limit(n)`

`limit(n)` truncates the Stream to at most `n` elements in pipeline order, selecting the leading prefix on ordered sources:

```java
import java.util.List;

var firstTen = java.util.stream.IntStream.range(0, 1_000_000)
    .limit(10)
    .boxed()
    .toList();

// [0, 1, ..., 9]
```

`limit` does not consume the Stream on its own; terminal `toList()` triggers processing. It avoids traversing the entire source in many sequential pipelines.

### 16.2. `takeWhile` (Java 9+)

On an **ordered** Stream, `takeWhile(p)` takes the **longest prefix** of consecutive leading elements satisfying `p`:

```java
List<Integer> prefix = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .takeWhile(n -> n > 0)
    .toList();

// [1, 2, 3]
```

Unlike `filter(n -> n > 0)`, `takeWhile` stops upon seeing `0` and **skips** `4,5` even though they are also positive.

If the Stream is unordered, “leading prefix” loses that meaning; the API permits any matching subset, so do not use it to mean “first elements chronologically” without ordering.

### 16.3. `dropWhile` (Java 9+)

On an ordered Stream, `dropWhile(p)` **discards the leading prefix** of consecutive elements satisfying `p`, then forwards everything afterward:

```java
List<Integer> tail = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .dropWhile(n -> n > 0)
    .toList();

// [0, 4, 5]
```

`dropWhile` is not simply the per-element negation of `takeWhile`; it depends on the prefix breakpoint of an ordered stream.

### 16.4. `takeWhile` Differs from `findFirst`

`takeWhile` returns a substream requiring a terminal operation afterward. `findFirst` returns an `Optional` and terminates the pipeline. They serve different goals:

- Take the **leading segment** matching a condition: `takeWhile`.
- Take the **first element** after filtering/transforming: `findFirst`.
- Ask whether **at least one element** satisfies a condition: `anyMatch`.

## 17. `sorted` and `distinct`: Downstream Short-Circuiting May Not Reduce Upstream Work

A pipeline may contain **stateful intermediate operations** that must remember seen elements or the entire source.

### 17.1. `sorted().findFirst()`

```java
var smallest = List.of(9, 1, 5, 3).stream()
    .sorted()
    .findFirst();

// Optional[1]
```

To know the first element after sorting, `sorted` must determine the ordering of the entire finite source (in general). You cannot simply read `9` and conclude it is the smallest element.

**Early termination at the terminal operation does not cut through every intermediate operation for free.**

If genuinely seeking the minimum value, `min(Comparator.naturalOrder())` expresses the intent more directly:

```java
var smallest = List.of(9, 1, 5, 3).stream()
    .min(Integer::compareTo);
```

`min` is not a short-circuiting terminal operation; it examines enough elements to guarantee the smallest element. Yet it avoids building a fully sorted sequence just to pick one item.

### 17.2. `distinct()`

`distinct` eliminates duplicates per `equals`/`hashCode` and may need state to remember seen elements:

```java
List<Integer> unique = List.of(2, 2, 3, 2, 4)
    .stream()
    .distinct()
    .toList();

// [2, 3, 4]
```

With `findFirst` downstream, a simple sequential pipeline may not need to read the entire source, yet `distinct` remains stateful and incurs memory cost for tracking seen elements. With ordered parallel streams, preserving the first element in each duplicate group can make the pipeline costlier.

### 17.3. `sorted` on an Infinite Source May Never Terminate

```java
// DO NOT RUN as an example expecting termination:
// java.util.stream.IntStream.iterate(0, n -> n + 1)
//     .sorted()
//     .findFirst();
```

Even with `findFirst` downstream, sorting cannot complete on a general infinite sequence. This is the clearest illustration that **a short-circuiting terminal does not guarantee overall pipeline termination**.

## 18. Infinite Streams: How Far Can Short-Circuiting Help?

A Stream can be built from a continuously generating source:

```java
import java.util.stream.IntStream;

int firstOver100 = IntStream.iterate(0, n -> n + 1)
    .filter(n -> n > 100)
    .findFirst()
    .orElseThrow();

System.out.println(firstOver100); // 101
```

This terminates because a matching element exists at a finite position.

### 18.1. An `anyMatch` Can Terminate on an Infinite Stream

```java
boolean hasTen = IntStream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 10);

// true
```

### 18.2. Without Stopping Evidence, It May Never Terminate

```java
// Examples NOT TO RUN: results cannot be verified
// by exhausting an infinite source that always emits 1.
//
// IntStream.generate(() -> 1)
//     .noneMatch(n -> n == 2);
//
// IntStream.generate(() -> 1)
//     .allMatch(n -> n == 1);
//
// IntStream.generate(() -> 1)
//     .anyMatch(n -> n == 2);
```

With these sources, the predicate never triggers an early exit in the required direction, and the source never ends.

### 18.3. Bounding to Guarantee a Finite Number of Checked Elements

```java
boolean anyEven = IntStream.iterate(1, n -> n + 1)
    .limit(100)
    .anyMatch(n -> n % 2 == 0);

// true
```

`limit(100)` caps the output size of that Stream segment. However, if a `filter` precedes `limit`, finding 100 surviving elements may inspect far more than 100 source elements—or hang if fewer than 100 match. Stage placement in pipelines matters greatly.

## 19. What Does Ordering of `filter`, `map`, and Terminal Operations Mean?

Suppose a mapping operation is expensive:

```java
static String expensiveLabel(Order order) {
    // Assumes pure CPU computation that terminates.
    return order.id() + ":" + order.totalVnd();
}
```

If wanting the label of the first paid order:

```java
Optional<String> label = orders.stream()
    .filter(Order::paid)
    .map(StreamLesson::expensiveLabel)
    .findFirst();
```

On a sequential `List` Stream, `map` only runs on elements passing `filter` until the first match is found. Putting `filter` before `map` avoids computing labels for invalid items.

Do not carelessly rewrite as:

```java
// Not type-equivalent if filter needs Order fields,
// yet an earlier map converted Order into String.
// orders.stream().map(...).filter(Order::paid);
```

If the filter is defined on the mapped output, swapping order creates **a different computation**. Functional composition demands type compatibility and semantic preservation, not blind reordering to “optimize”.

### 19.1. Short-Circuiting Can Make Intermediate List Creation Wasteful

Compare:

```java
Optional<Order> firstPaid = orders.stream()
    .filter(Order::paid)
    .findFirst();
```

against:

```java
List<Order> allPaid = orders.stream()
    .filter(Order::paid)
    .toList();

Optional<Order> fromList = allPaid.stream()
    .findFirst();
```

The second version **materializes the full filtered list first**, scanning the entire source and allocating a new collection. If only the first element is needed, the direct pipeline is usually preferable.

Conversely, if `allPaid` will be reused across several operations, materializing once can beat repeating the filter multiple times. Base the choice on **actual needs** and measurements.

## 20. `Optional`: Search Results May Be Absent

`findFirst` and `findAny` return `Optional<T>` because no element may match.

```java
Optional<Order> selected = orders.stream()
    .filter(order -> order.totalVnd() > 1_000_000)
    .findFirst();
```

Never call `selected.get()` without knowing a value is present, as an empty `Optional` throws `NoSuchElementException`.

### 20.1. Using `ifPresent` to Act on Results

```java
selected.ifPresent(order ->
    System.out.println("Selected: " + order.id())
);
```

`ifPresent` takes a `Consumer<T>`, typically used at side-effect boundaries. It returns no transformed value.

### 20.2. Using `map` to Transform the Value

```java
Optional<String> selectedId = selected.map(Order::id);
```

If `selected` is empty, `selectedId` is also empty; `Order::id` does not run.

### 20.3. Defaults and Error Reporting

```java
String idOrDefault = selected
    .map(Order::id)
    .orElse("NO_ORDER");

// If business logic requires finding one:
Order required = orders.stream()
    .filter(Order::paid)
    .findFirst()
    .orElseThrow(
        () -> new IllegalStateException("No paid order")
    );
```

Use `orElseThrow` when “absent” is a **violation of the caller's contract**. If “absent” is a normal state, keep `Optional` or return a typed `Result` error rather than throwing unnecessary exceptions.

### 20.4. `orElse` Takes an Eager Argument; `orElseGet` Takes a Lazy Supplier

```java
String fallback = "MISSING";

String chosen = selected.map(Order::id)
    .orElse(fallback);

// If creating the fallback is expensive:
String chosenLazily = selected.map(Order::id)
    .orElseGet(() -> expensiveDefaultId());
```

`orElse(fallback)` evaluates its argument before the method is called, whereas `orElseGet(supplier)` calls the supplier only when the Optional is empty. When no expensive fallback construction exists, `orElse` is shorter and clearer.

## 21. With Primitive Streams, Results Are `OptionalInt`, `OptionalLong`, or `OptionalDouble`

`IntStream`, `LongStream`, and `DoubleStream` have `findFirst`/`findAny` returning specialized Optionals.

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt firstOdd = IntStream.of(2, 4, 7, 9)
    .filter(n -> n % 2 != 0)
    .findFirst();

System.out.println(firstOdd.orElse(-1)); // 7
```

Not `Optional<Integer>`, because primitive streams avoid boxing in many scenarios. For primitive Optionals:

- `isPresent()` or `isEmpty()` checks state.
- `orElse(int)` returns a default.
- `orElseThrow()` throws if absent.
- `getAsInt()` should only be called when presence is guaranteed.

`IntStream.anyMatch`, `IntStream.allMatch`, and `IntStream.noneMatch` still return `boolean`, just like object Streams.

## 22. `null` Elements and Exceptions During Lookup

`Optional<T>` cannot hold `null`. Per the Stream API contract, `findFirst` or `findAny` **throws `NullPointerException` if the selected element is `null`**.

Example:

```java
import java.util.stream.Stream;

// Example intentionally illustrating failure:
// Stream.of((String) null).findFirst();
// Throws NullPointerException.
```

To handle sources that may contain null, filter first:

```java
import java.util.Arrays;
import java.util.Objects;

List<String> names = Arrays.asList(null, "An", "Binh");

Optional<String> firstNonNull = names.stream()
    .filter(Objects::nonNull)
    .findFirst();

// Optional["An"]
```

Yet “skipping null” is not always right for business logic. If null indicates a **data error**, validate and return a structured error rather than silently discarding it and picking another record.

### 22.1. Predicates Can Throw Exceptions

```java
// If an order is null, Order::paid throws NullPointerException:
boolean anyPaid = orders.stream().anyMatch(Order::paid);
```

With inputs that legitimately may contain nulls, enforce an explicit policy:

```java
boolean anyPaidNonNull = orders.stream()
    .filter(Objects::nonNull)
    .anyMatch(Order::paid);
```

If invalid input requires rejecting the entire batch, filtering out null is wrong; use separate validation returning a `Result`/error outcome.

### 22.2. Short-Circuiting Does Not Automatically Catch Exceptions

If the predicate in `allMatch` or `anyMatch` throws an exception before concluding, the terminal operation aborts abnormally. It does not convert exceptions into `false` or `Optional.empty()`.

Avoid using exceptions as a way to “stop searching” when explicit `match`/`find` operations exist. Exceptions are a **separate failure channel** needing their own handling contract.

## 23. Case Study: Checking an Order Batch Against Business Rules

Consider a batch of orders with differing questions:

1. Is there **at least one** order eligible for processing?
2. Do **all** orders in the batch have valid IDs and amounts?
3. Are there **any** cancelled orders in the batch?
4. Which eligible order is **first by priority order**?
5. If only needing one sample for debugging, grab any erroneous order?

### 23.1. Defining Pure Predicates

```java
static boolean eligible(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.totalVnd() >= 0;
}

static boolean valid(Order order) {
    return order.id() != null
        && !order.id().isBlank()
        && order.totalVnd() >= 0;
}
```

This example assumes `Order` is non-null; if external sources can deliver null elements, validate at the boundary before running these checks. These functions rely purely on `Order` record fields with primitive/`String` components and perform no I/O.

### 23.2. Expressing the Questions Directly

```java
boolean anyEligible = orders.stream()
    .anyMatch(o -> o.paid() && !o.cancelled()
        && o.totalVnd() >= 0);

boolean allValid = orders.stream()
    .allMatch(o -> o.id() != null
        && !o.id().isBlank() && o.totalVnd() >= 0);

boolean noCancelled = orders.stream()
    .noneMatch(Order::cancelled);

Optional<Order> firstEligible = orders.stream()
    .filter(o -> o.paid() && !o.cancelled()
        && o.totalVnd() >= 0)
    .findFirst();

Optional<Order> someCancelled = orders.stream()
    .filter(Order::cancelled)
    .findAny();
```

For `orders` from the opening section:

| Question | Result |
| --- | --- |
| Is any order eligible? | `true` |
| Do all have valid IDs and amounts? | `true` |
| Are there no cancelled orders? | `false` |
| First eligible order? | `O-02` |
| An arbitrary cancelled order? | `O-03` in sample data |

In real problems, distinguish “valid for reporting” from “authorized for payment”. One `anyMatch` returning true **does not mean all orders in the batch are valid**.

### 23.3. Defining Priority Ordering Clearly

If prioritizing the order with the highest total amount, specify the order explicitly:

```java
import java.util.Comparator;

Comparator<Order> priority =
    Comparator.comparingLong(Order::totalVnd)
        .reversed()
        .thenComparing(Order::id);

Optional<Order> highestPriority = orders.stream()
    .filter(o -> o.paid() && !o.cancelled())
    .sorted(priority)
    .findFirst();

// O-04 in the sample data.
```

`thenComparing(Order::id)` breaks ties deterministically on equal totals. However, `sorted` performs extra work compared to an already-ordered source; when picking only an extremum, `min(priority)` can be used with the matching comparator.

### 23.4. Why Short-Circuiting Does Not Replace Full Validation?

```java
boolean hasValid = orders.stream()
    .anyMatch(StreamLesson::valid);
```

`hasValid == true` proves only that **at least one** order is valid. It does not prove the whole batch is valid, does not list errors, and does not enforce cross-order constraints.

If the requirement is “all orders valid and batch non-empty”, write:

```java
boolean acceptableBatch =
    !orders.isEmpty()
    && orders.stream().allMatch(StreamLesson::valid);
```

If **all error causes** are needed, `match` operations do not fit because they return a boolean and may stop early. Build a validation step returning structured per-element errors using `map`/`collect`, `Result`, or an error-accumulating `Validation` model.

## 24. When Is `anyMatch` Insufficient for Authorization Logic?

An easy mistake:

```java
boolean someoneIsAuthorized = users.stream()
    .anyMatch(user -> user.canAccess(resource));
```

This is right if the policy is **only that some authorized user exists**. Yet if the requirement is “the current user has permission”, the fact that someone in the list has permission **says nothing** about the user making the request.

Similarly, `allMatch` does not automatically enforce batch-level invariants:

- Does each transaction have a valid amount?
- Does the sum of transactions exceed an aggregate limit?
- Do transactions have duplicate IDs or ordering dependencies?

`allMatch` only tests a predicate on **individual elements**. Constraints like **sums**, **uniqueness**, and **inter-element relationships** require aggregations or other state models.

**Design rule:** Choose a match operation based on the true logical question, never just because it is concise or can short-circuit.

## 25. `findFirst` on Sorted Data vs. `min`/`max`

Consider selecting the record with the earliest timestamp.

Approach A: sort everything and take the head:

```java
Optional<Event> earliestBySort = events.stream()
    .sorted(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    )
    .findFirst();
```

Approach B: find the extremum:

```java
Optional<Event> earliestByMin = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    );
```

When the comparator defines a total order on the sample data, both pick the same value. Yet:

- `sorted` must order all elements before taking the head.
- `min` only tracks the current extremum during traversal, usually allocating less.
- `min` still must check the entire finite source to guarantee the minimum—it cannot stop early just because it saw a “fairly small” value.
- If the comparator ties on multiple elements, **tie-breaking** determines which record is chosen. Never assume `min` and `sorted().findFirst()` always pick the identical instance on comparator ties.

### 25.1. When the Source Is Already Sorted by Contract

If a repository or API guarantees ascending chronological order, `findFirst` is accurate and can be very efficient:

```java
Optional<Event> earliest =
    eventsAlreadySortedByTime.stream().findFirst();
```

Still, a variable named `eventsAlreadySortedByTime` does not prove the source is actually sorted; the guarantee must come from a **data contract** and be verified at boundaries.

## 26. Performance: Can Be Faster, Yet Never Guess

A computation's speed depends on:

- Position of the first matching element.
- Selectivity of the predicate.
- Cost of `filter`/`map` before the terminal operation.
- Whether the source has encounter order.
- Presence of `sorted`, `distinct`, `skip`, or stateful stages.
- Sequential vs. parallel execution, splitting and synchronization overhead.
- JVM/JIT optimizations and source structure.

Intuition example:

```text
Source of 1,000,000 elements

anyMatch(p):
  p is true right at element 2
  → opportunity to stop very early.

allMatch(p):
  p is true on every element
  → normally must inspect the entire finite source.

sorted().findFirst():
  → must determine the first element after sorting,
    cannot just grab the first source element.
```

These observations do not constitute fixed runtime guarantees.

### 26.1. Algorithmic Complexity Intuition

For a sequential pipeline on a finite source of `n` elements with average `O(1)` predicate cost:

- `findFirst` when an early element matches: typically `O(1)` work to obtain the first match.
- `anyMatch`, `allMatch`, `noneMatch`: worst case `O(n)`, can stop earlier.
- `filter(p).findFirst()`: worst case `O(n)` when no element matches.
- `sorted().findFirst()`: general sorting typically `O(n log n)` time and corresponding auxiliary memory, not `O(1)`.
- `min(comparator)`: typically `O(n)` time, maintaining the best candidate instead of sorting everything.

These are **algorithmic model** estimates, not guarantees for every Stream implementation. Real benchmarks should consider dataset size, JIT warm-up, selectivity, parallel overhead, and memory allocations.

### 26.2. Do Not Assume Parallel Is Always Faster

With a few dozen elements and a trivial predicate like `n > 0`, task-splitting overhead can exceed saved work. With CPU-heavy predicates and an efficiently splittable source, parallelism can help.

If the source comes from a database/network, the best optimization is usually **pushing search conditions down to the source** (e.g., indexed queries with limits), rather than loading everything into memory and changing `stream()` to `parallelStream()`.

## 27. Do Not Control Effects with `peek` or Predicate Side Effects

A common design mistake:

```java
boolean found = orders.stream()
    .peek(order -> audit(order.id()))
    .anyMatch(Order::paid);
```

When `anyMatch` stops early, many elements never reach `peek`. In other pipelines, Stream optimizations can skip intermediate callbacks altogether. Therefore, **never use `peek` to guarantee auditing all elements**, nor as a mandatory I/O boundary.

Better options by requirement:

- To audit **the final decision**: compute the result purely, then log an event describing the decision.
- To audit **every source record**: separate a full processing phase with clear effect and error contracts.
- To audit **the selected record**: after `findFirst`, use `Optional.ifPresent` to execute an action on the chosen value; success/failure handling for that action still needs explicit design.

```java
Optional<Order> chosen = orders.stream()
    .filter(Order::paid)
    .findFirst();

chosen.ifPresent(order ->
    System.out.println("Selected: " + order.id())
);
```

`Optional.ifPresent` does not turn printing into a pure function, yet it **cleanly separates data selection from action**.

## 28. Streams from Files or Repositories: Manage Resources Carefully

A Stream source is not always an in-memory `List`. Streams like `Files.lines(path)` hold I/O resources that must be closed.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static boolean fileContainsKeyword(
    Path path,
    String keyword
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.anyMatch(line -> line.contains(keyword));
    }
}
```

`anyMatch` can stop early upon finding a matching line, yet **the stream must still be closed** to return resources to the OS. `try-with-resources` handles this even on early termination or exceptions.

### 28.1. I/O Boundaries and Exceptions

`Files.lines` can throw `IOException` upon opening; read failures during lazy consumption can be wrapped in `UncheckedIOException`. `anyMatch` does not catch or turn those errors into `false`.

Hence, `fileContainsKeyword` is an **I/O function**, not a pure function from `Path` and `String` to boolean. If the system needs typed errors, place an adapter converting exceptions to `Result<Boolean, FileError>` at an appropriate boundary.

### 28.2. Never Open a Stream and Forget to Close It

For streams holding files, sockets, or database cursors, short-circuiting does not replace resource closing. When a source has a special lifecycle, follow the API contract of the stream provider.

## 29. When Multiple Elements or All Errors Are Needed, Pick Another Tool

Not every question should be forced into `findFirst` or `match`.

| Goal | Typically suitable tool |
| --- | --- |
| Get **the first** matching element in order | `filter(...).findFirst()` |
| Get **any** matching element | `filter(...).findAny()` |
| Check whether a match exists | `anyMatch(p)` |
| Check whether every element matches | `allMatch(p)` |
| Check whether no forbidden element exists | `noneMatch(p)` |
| Get **the first N elements** from a pipeline | `limit(n).toList()` |
| Find the minimum/maximum element | `min` / `max` |
| Collect **all elements** matching a condition | `filter(...).toList()` |
| Collect **all validation errors** | `map`/`collect` or error-accumulating `Validation`/`Result` |
| Group or aggregate | `collect`, `groupingBy`, `reduce` |
| Perform an action on each element | `forEach` at an effect boundary with clear ordering/concurrency contracts |

Although `allMatch` can detect “whether errors exist”, it returns only a boolean. If the UI needs to show **five distinct error rows**, a validation pass collecting all errors fits better, even though it must inspect more elements.

## 30. Testing the Right Properties, Not Implementation Details

### 30.1. Testing the Result of `findFirst`

```java
import java.util.List;
import java.util.Optional;

List<Integer> xs = List.of(4, 7, 8, 9);

boolean testFirst = xs.stream()
    .filter(n -> n > 6)
    .findFirst()
    .equals(Optional.of(7));

// true
```

### 30.2. Testing `findAny` via Membership Properties

```java
List<Integer> xs = List.of(4, 7, 8, 9);

Optional<Integer> result = xs.parallelStream()
    .filter(n -> n > 6)
    .findAny();

boolean isValid =
    result.isPresent()
    && xs.contains(result.orElseThrow())
    && result.orElseThrow() > 6;

// true
```

Do not assert the result is always `7`. A test tied to one fixed element violates `findAny`'s contract.

### 30.3. Testing All Three Match Ops on Empty and Non-Empty Inputs

```java
List<Integer> empty = List.of();

boolean a = empty.stream().anyMatch(n -> n > 0);  // false
boolean b = empty.stream().allMatch(n -> n > 0);  // true
boolean c = empty.stream().noneMatch(n -> n > 0); // true

List<Integer> values = List.of(2, 4, 7);

boolean d = values.stream().anyMatch(n -> n % 2 != 0);  // true
boolean e = values.stream().allMatch(n -> n > 0);      // true
boolean f = values.stream().noneMatch(n -> n < 0);     // true
```

### 30.4. Testing Source Non-Mutation

```java
List<Integer> input = new java.util.ArrayList<>(
    List.of(1, 2, 3)
);

List<Integer> before = List.copyOf(input);

boolean found = input.stream().anyMatch(n -> n == 2);

// Verify input.equals(before) == true.
// Never assume find* or match may mutate input.
```

### 30.5. How Should Early Termination Be Tested Sensibly?

You can observe with a counter **in a simple sequential test** to learn the mechanics, without making predicate call counts a contract for all pipelines.

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

boolean result = List.of(1, 3, 5, 8, 10)
    .stream()
    .anyMatch(n -> {
        calls.incrementAndGet();
        return n % 2 == 0;
    });

// In a simple sequential pipeline, calls == 4 is typically observed.
// Do not use this test to assert the same count in parallel.
```

Because the test callback has a side effect, it is **strictly an observation tool**, not a pattern for a functional core. Software design tests should focus on **returned boolean/Optional values, API-committed ordering, and input immutability**.

## 31. Common Misconceptions to Avoid

### Mistake 1 — `findAny` always returns the first element in a sequential Stream

Some runs may match `findFirst`, yet the API makes no guarantee of choosing the first element. Do not turn “how the current JDK happens to run” into a business rule.

### Mistake 2 — `parallel().findFirst()` can return whichever element a worker finds first

On a Stream with encounter order, `findFirst` must return the first element in order, even when executed in parallel.

### Mistake 3 — `allMatch` on an empty Stream is false

Incorrect. Both `allMatch` and `noneMatch` return true on an empty Stream; `anyMatch` returns false.

### Mistake 4 — Short-circuiting means invoking the predicate the minimum possible times

No general guarantee exists, especially with parallel streams. Keep predicates effect-free so you never depend on evaluation schedules.

### Mistake 5 — `sorted().findFirst()` always saves reading data

`sorted` must determine the order of the entire finite source, potentially eliminating upstream early-stopping opportunities.

### Mistake 6 — `findFirst` always means “earliest in time”

“First” means **encounter order**, not chronological time. Earliest by timestamp requires a sort contract or `min` with an explicit comparator.

### Mistake 7 — `Optional.empty` is equivalent to a network error

`Optional.empty` means only **no element present** in the pipeline. It does not describe a failed source read or an exception in a predicate. Never collapse error states into absence if business logic needs failure causes.

### Mistake 8 — `anyMatch` suffices to prove an entire batch is valid

`anyMatch` only checks existence; to require all elements match, use `allMatch` and handle empty lists. To collect all errors, use another algorithm.

### Mistake 9 — `peek` logs every element before `findFirst` finishes

No. Short-circuiting means many elements may never reach `peek`.

### Mistake 10 — Infinite Streams are always safe with `findFirst`/`anyMatch`

If no element matches or a stage like `sorted` sits upstream on an infinite source, the pipeline can still fail to terminate.

### Mistake 11 — `findAny` performs fair random sampling

No. It picks an arbitrary element per execution schedule, not a uniform random sampling algorithm.

### Mistake 12 — `Optional` can hold a `null` element

`findFirst`/`findAny` can throw `NullPointerException` if the selected element is null. Normalize data or maintain an explicit null policy.

## 32. Guided Practice Exercises

### Exercise 1 — Predicting `findFirst` and `findAny`

Given:

```java
List<String> xs = List.of("A", "B", "C");

var a = xs.stream().findFirst();
var b = xs.parallelStream().findFirst();
var c = xs.parallelStream().findAny();
```

Which results must be `"A"` and which are unguaranteed? Why?

**Guidance:** `a` and `b` must select `"A"` due to encounter order; `c` may select any element.

### Exercise 2 — `anyMatch`, `allMatch`, `noneMatch`

Given:

```java
List<Integer> values = List.of(2, 4, 6, 9);
```

Predict:

```java
values.stream().anyMatch(n -> n % 2 != 0);
values.stream().allMatch(n -> n > 0);
values.stream().noneMatch(n -> n < 0);
```

**Answer:** `true`, `true`, `true`.

### Exercise 3 — Three Match Ops on an Empty List

Given `List<Integer> empty = List.of()`, predict all three match ops with predicate `n -> n > 0`. Then add the requirement “list must have at least one element” to the all-match check.

### Exercise 4 — Why Can `filter(...).findAny().isPresent()` Be Replaced by `anyMatch`?

Rewrite checking for any paid order using `anyMatch`. State a situation where `findAny` or `findFirst` is still needed instead of a boolean.

### Exercise 5 — `sorted` Changes the Meaning of “First”

With `List.of(8, 3, 10, 2)`:

1. What does `stream().findFirst()` return?
2. What does `stream().sorted().findFirst()` return?
3. What does `stream().min(Integer::compareTo)` return?
4. Why must the last two still examine the source to find the extremum?

### Exercise 6 — Infinite Sources

Use `IntStream.iterate(0,n -> n+1)`. Write an `anyMatch` searching for `10` and explain why it terminates. Then examine `IntStream.generate(() -> 1).noneMatch(n -> n == 2)`: the infinite source emits only `1`, so neither counterexample evidence for `false` nor source exhaustion for `true` ever occurs. Do not run the second example in a real program.

### Exercise 7 — `takeWhile` and `filter`

Given `List.of(1,2,0,3,4)`. Compare:

```java
xs.stream().takeWhile(n -> n > 0).toList();
xs.stream().filter(n -> n > 0).toList();
```

**Guidance:** `takeWhile` returns `[1,2]`; `filter` returns `[1,2,3,4]`.

### Exercise 8 — Handling null Per Contract

Create a list containing `null`. State when `findFirst` can throw an exception. Design two distinct policies: skip null to find the first value, or reject the whole batch when null appears. Never mix the two policies.

### Exercise 9 — Nondeterministic `findAny` Output

Write a test for `parallelStream().filter(p).findAny()` verifying:

- A result exists when a matching element exists.
- The result belongs to the source.
- The result satisfies the predicate.

Do not assert the exact chosen element.

### Exercise 10 — Using `Optional` Properly

From `orders.stream().filter(...).findFirst()`:

1. Extract the ID as `Optional<String>`.
2. Use `orElse("NO_ORDER")` to supply a default.
3. Use `ifPresent` to print the ID when found.
4. Explain when `orElseThrow` is appropriate.

### Exercise 11 — Do Not Write Audits Inside Predicates

A snippet uses `anyMatch` with a predicate that both evaluates a condition and sends an audit event. Refactor so the decision is computed purely, and the audit event is sent after the terminal operation under an explicit error and timing contract.

### Exercise 12 — Getting the Highest-Priority Order

Each `Order` has `totalVnd` and `id`. Design a comparator ordering total amount descending, ID ascending. Compare `sorted(comparator).findFirst()` against `min(comparator)` in meaning and cost.

### Exercise 13 — `allMatch` Cannot Check Batch-Wide Constraints

A batch has three transactions with positive amounts, yet **their sum** exceeds the limit. Why doesn't `allMatch(tx -> tx.amount() > 0)` catch this? Write a separate aggregation step checking overflow and the batch limit.

### Exercise 14 — Resource Handling

Write `fileContainsKeyword(Path,String)` using `Files.lines`, `anyMatch`, and `try-with-resources`. Explain why the Stream must still be closed even when stopping early; distinguish a `false` result from a file-read error.

### Exercise 15 — Evaluating Cost

A list has 10 million elements, only 1% matching a very expensive predicate. Compare sequential/parallel, `findFirst`/`findAny`, and source-order impact. Without guessing benchmark numbers, list **the metrics to measure** and conditions that could change the choice.

### Exercise 16 — Choosing the Right API for the Question

For each requirement, pick one of `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `min`, or another collection operation:

- Is any user locked?
- Are all CSV rows valid?
- Grab any invalid row as an illustration.
- Grab the earliest error by line number.
- Is any forbidden status present?
- Grab the record with the smallest creation timestamp.
- Collect **all** errors to display together.

## 33. Self-Assessment Questions

1. What type does `findFirst` return and why Optional?
2. Does `findAny` guarantee returning the first element on a sequential Stream?
3. Is encounter order determined by the source or by the name `findFirst`?
4. For an ordered `List`, what must `parallelStream().findFirst()` preserve?
5. Why can `findAny` be preferable when order is unnecessary in parallel?
6. Under what logical condition does `anyMatch` return true?
7. Upon seeing what case does `allMatch` immediately return false?
8. Upon seeing what case does `noneMatch` immediately return false?
9. What are the results of the three match operations on an empty Stream?
10. Why can `allMatch` on an empty list violate a “must have members” business policy?
11. How does `filter(...).findAny().isPresent()` differ from `anyMatch(...)` in return shape?
12. Does short-circuiting guarantee the exact minimum number of predicate calls?
13. Why do side-effecting predicates make parallelization and refactoring risky?
14. How do `limit`, `takeWhile`, and `findFirst` differ in operation category?
15. Does `takeWhile` always produce the same result as `filter`?
16. Why doesn't `sorted().findFirst()` guarantee upstream early termination?
17. In what case can an infinite Stream terminate via `anyMatch`?
18. When might an infinite Stream with `allMatch` fail to terminate?
19. Is `min` a short-circuiting terminal operation?
20. Why does picking “earliest by timestamp” need a comparator or ordering contract?
21. When does `OptionalInt` differ from `Optional<Integer>`?
22. What can `findFirst` do if the chosen element is `null`?
23. How do `orElse` and `orElseGet` differ in when the default value is evaluated?
24. Why must `Files.lines` still be closed even if `anyMatch` short-circuits?
25. Why does `anyMatch` not replace a validation system reporting all element errors?
26. Is `findAny` a fair random sampling operation?
27. Why shouldn't tests assert a specific element returned by `findAny`?
28. When should `forEach` be used instead of match operations?
29. What assumptions on the predicate are needed for `noneMatch(p) = !anyMatch(p)`?
30. Under what conditions does parallel Stream overhead outweigh short-circuiting benefits?

## 34. Conclusion: Short-Circuiting Matches the Question, Not Side Effects

Summary of the five operations:

```text
findFirst()   → Optional<T> : picks the first element in encounter order
findAny()     → Optional<T> : picks an arbitrary element
anyMatch(p)   → boolean     : some element satisfies p
allMatch(p)   → boolean     : every element satisfies p
noneMatch(p)  → boolean     : no element satisfies p
```

They are **short-circuiting terminal operations**: in suitable cases, the answer can be determined before evaluating every element. Yet early termination **does not guarantee** minimal work in parallel Streams, does not cancel already-initiated side effects, and cannot rescue pipelines with operations like `sorted` over infinite sources.

When applying Functional Programming to Java Streams, **ask the exact logical question**, respect encounter order, keep predicates pure, and express absence explicitly via `Optional`. If whole-batch checks or all errors are needed, use a full-traversal mechanism with the corresponding contract. If business “earliest/smallest” is needed, supply a comparator or guaranteed source order rather than relying on an unstable “first” element.

**The most important skill:** knowing when computation can stop while still yielding the right answer—and knowing what **must not** be inferred from a pipeline's ability to short-circuit.
