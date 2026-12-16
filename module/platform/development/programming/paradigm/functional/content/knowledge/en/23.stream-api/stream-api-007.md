# `sorted`, `distinct`, and the Cost of Stateful Operations

A major strength of the **Java Stream API** is describing a data processing flow with small, composable transformations: `filter`, `map`, `distinct`, `sorted`, `limit`, and finally a terminal operation. However, **not every transformation can process each element independently**. To **sort all** elements, the program usually must see many elements before deciding which comes first. To **remove duplicates**, the program usually must remember values already encountered.

`sorted` and `distinct` are two classic **stateful intermediate operations**. They still participate in a **lazily started** Stream pipeline, yet during execution they may need to buffer elements, build lookup structures, alter observation order, and significantly impact time, memory, early-stopping capability, and parallel stream efficiency.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is reasoning about data transformations with a functional mindset: understanding **data dependencies**, keeping inputs immutable, the value of pure functions in `Comparator`/`equals`, the difference between **lazy evaluation** and **statelessness**, and trade-offs when expressing pipelines with higher-order functions.

**Versions:** Primary examples use **Java 8+**, including `java.util.stream.Stream`, `Collectors`, `Comparator`, and `IntStream`. Where newer APIs such as `Stream.toList()` (Java 16+) appear, they are explicitly distinguished. Standalone examples can be placed in a Java class containing `main` or a static method; snippets with their own types and imports are noted clearly.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **stateless intermediate operations** (`map`, `filter`) from **stateful intermediate operations** (`sorted`, `distinct`).
2. Correctly use `sorted()` and `sorted(Comparator)`, understanding **natural order**, **comparators**, **stability**, and **encounter order**.
3. Explain that `distinct()` checks equality via `Object.equals` with a compatible `hashCode` requirement, not via `sorted`'s comparator.
4. Predict how `sorted`, `distinct`, `limit`, `findFirst`, `findAny`, and terminal operations interact in output and data scanned.
5. Analyze time/space cost **under standard assumptions**: sorting typically around `O(n log n)`, hash-based deduplication expected around `O(n)`, both potentially needing `O(n)` extra memory.
6. Distinguish the output of `distinct().sorted(...)` vs. `sorted(...).distinct()` when **objects are equal per `equals` yet differ in sort key**.
7. Choose sequential or parallel pipelines based on ordering requirements, memory, cost, and side effects.
8. Design deduplication **by business key** rather than misusing stateful predicates.
9. Test properties such as order preservation, uniqueness, sorted results, and infinite data sources.

## 1. Reviewing the Stream Pipeline Model

A Stream typically consists of a **source**, a chain of **intermediate operations**, and one **terminal operation**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class BasicPipeline {
    static void demo() {
        List<Integer> input = Arrays.asList(5, 3, 5, 1, 2);

        List<Integer> result = input.stream()
            .filter(n -> n > 1)
            .distinct()
            .sorted()
            .collect(Collectors.toList());

        System.out.println(result); // [2, 3, 5]
    }
}
```

Meaning of each step:

```text
Source:       [5, 3, 5, 1, 2]
filter > 1:   [5, 3, 5, 2]
distinct:     [5, 3, 2]
sorted:       [2, 3, 5]
collect:      List<Integer>
```

Diagram:

```mermaid
flowchart LR
    A["Source List"] --> B["filter"]
    B --> C["distinct"]
    C --> D["sorted"]
    D --> E["collect"]
    E --> F["Result List"]
```

In the Java Stream API:

- The **Source** can be a collection, array, file, generator, or other element producer.
- **Intermediate operations** return a new Stream, letting you continue describing the pipeline.
- **Terminal operations** such as `collect`, `count`, `forEach`, `findFirst`, or `toArray` typically **trigger processing**.
- A standard Stream **should only be consumed once**. To reuse a collection source, create a fresh Stream.

Calling `.sorted()` or `.distinct()` **does not immediately build a result list at the call site**. Yet once a terminal operation runs, they may hold substantial state to finish their work.

**Important:** *Lazy* here refers to **when pipeline execution begins**, not a claim that every stage can emit its first output element immediately upon seeing the first input element.

## 2. Stateless vs. Stateful: State of the Operation Itself

A **stateless** operation can process one element without remembering previous elements, assuming the user callback also stores no external state.

```java
stream.map(n -> n * 2);
stream.filter(n -> n > 0);
```

With `map`, an element's output value depends solely on that element; with `filter`, the keep/drop decision can be made immediately from the element itself.

Conversely:

```java
stream.distinct();
stream.sorted();
```

- `distinct` must know whether a value **has appeared before**, per data equality.
- `sorted` must determine an element's **relative position** in the overall order, which generally cannot be decided globally from a single element alone.

| Operation | Typical category | State required | Impact |
| --- | --- | --- | --- |
| `map(f)` | Stateless | No element-history memory needed to decide | Can process incrementally |
| `filter(p)` | Stateless | No element-history memory needed to decide | Can discard elements immediately |
| `peek(action)` | Stateless per API | No history needed; callback may have effects | Never use as a guarantee for side effects |
| `distinct()` | **Stateful** | Seen keys/values or equivalent structure | Uses memory; preserves order if Stream has encounter order |
| `sorted()` | **Stateful** | Information to sort elements | Often must buffer all finite data |
| `limit(k)` | Stateful per Stream classification | Count of elements passed; can be bounded | Often can short-circuit when placed appropriately |
| `skip(k)` | Stateful per Stream classification | Count of skipped elements | Cost depends on ordering and source |

**Do not confuse this with lambdas referencing mutable variables.** A `map` whose callback increments an external counter has a **side effect**, yet `map` itself remains in the Stream API's **stateless** category. Conversely, `distinct` is stateful even when both data and callbacks are completely immutable.

## 3. `sorted()` with Natural Order

`Stream<T>.sorted()` takes no arguments; it sorts elements by **natural order**, defined via `Comparable`.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class NaturalSort {
    static void demo() {
        List<Integer> values = Arrays.asList(8, 2, 5, 1);

        List<Integer> ascending = values.stream()
            .sorted()
            .collect(Collectors.toList());

        System.out.println(ascending); // [1, 2, 5, 8]
    }
}
```

For `String`, natural order follows `String.compareTo`, **not locale-sensitive alphabetical collation by default**.

```java
List<String> words =
    Arrays.asList("zebra", "Apple", "banana");

System.out.println(
    words.stream()
        .sorted()
        .collect(Collectors.toList())
);
// [Apple, banana, zebra]
```

### Requirements for Calling `sorted()` Validly

On standard object streams, elements must be **mutually comparable** under natural ordering. If elements do not support appropriate natural ordering, sorting can throw `ClassCastException` when the pipeline executes.

```java
import java.util.Arrays;

class NotComparable {
    static final class Item {
        final int id;

        Item(int id) {
            this.id = id;
        }
    }

    static void demo() {
        // Compiles, yet can throw ClassCastException at terminal:
        // Arrays.asList(new Item(2), new Item(1))
        //     .stream().sorted().count();
    }
}
```

The example intentionally avoids a specific terminal to trigger failure: **some terminal operations like `count()` can optimize away sorting** when the count can be computed without inspecting contents. To reliably observe comparison/sorting, use `collect` or `toArray`:

```java
// If uncommented, with two non-Comparable Items,
// sorting to build a List can throw ClassCastException:
// List<Item> items = Arrays.asList(new Item(2), new Item(1))
//     .stream().sorted().collect(Collectors.toList());
```

**Lesson:** `sorted()` does not fail merely upon being *declared* in a pipeline. Comparison errors surface when **the terminal operation requires evaluating the sort**.

### `null` and Natural Order

Natural ordering in `sorted()` **has no universal convention for comparing `null`**; mixing `null` with comparable values typically throws `NullPointerException`. Filter out `null` or supply a comparator with an explicit null policy.

## 4. `sorted(Comparator)`: Policy-Based Sorting

For business data, natural order is often insufficient. `sorted(Comparator<? super T>)` allows providing a **custom comparison function**.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

class CustomSort {
    static void demo() {
        List<String> names =
            Arrays.asList("Binh", "An", "Chi");

        List<String> byLength = names.stream()
            .sorted(Comparator.comparingInt(String::length))
            .collect(Collectors.toList());

        System.out.println(byLength);
        // [An, Chi, Binh]
    }
}
```

A `Comparator` takes two elements and returns a negative integer, zero, or positive integer indicating order:

```java
Comparator<String> byLength = (left, right) ->
    Integer.compare(left.length(), right.length());
```

Use `Integer.compare(a,b)` instead of `a - b` because `int` subtraction can **overflow** and yield wrong orderings.

### Choosing Primary and Secondary Keys

```java
Comparator<String> byLengthThenName =
    Comparator.comparingInt(String::length)
        .thenComparing(Comparator.naturalOrder());
```

A secondary key provides a **more deterministic** order when elements tie on the primary key.

```java
List<String> names =
    Arrays.asList("Mai", "An", "Binh", "Chi");

List<String> result = names.stream()
    .sorted(byLengthThenName)
    .collect(Collectors.toList());

// [An, Chi, Mai, Binh] when equal lengths compare by name.
```

With `Comparator.reversed()`, `Comparator.reverseOrder()`, and `Comparator.comparing`, we express sorting policies without mutating source objects.

**FP point:** comparators should preferably be **pure**, depending only on the two arguments and stable data. If a comparator reads current time, mutates a list, or depends on mutable variables, sorting algorithms can receive inconsistent comparison results.

## 5. `distinct()`: The Role of `equals` and `hashCode`

`Stream.distinct()` retains elements that are **unique according to `Object.equals`**. In standard implementations, deduplication uses a hash-based lookup structure; therefore, a **consistent `equals`/`hashCode` contract** is essential.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class DistinctNumbers {
    static void demo() {
        List<Integer> values =
            Arrays.asList(3, 2, 3, 1, 2, 4);

        List<Integer> unique = values.stream()
            .distinct()
            .collect(Collectors.toList());

        System.out.println(unique); // [3, 2, 1, 4]
    }
}
```

On sequential streams with **encounter order** like a `List` source, `distinct` is **stable**: among duplicates equal per `equals`, the **first** encountered element is kept.

### `equals` and `hashCode` on Custom Objects

```java
import java.util.Objects;

final class ProductKey {
    private final String sku;

    ProductKey(String sku) {
        this.sku = sku;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductKey)) return false;
        ProductKey that = (ProductKey) other;
        return Objects.equals(this.sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(sku);
    }

    @Override
    public String toString() {
        return sku;
    }
}
```

Example:

```java
import java.util.Arrays;
import java.util.stream.Collectors;

System.out.println(
    Arrays.asList(
        new ProductKey("P-01"),
        new ProductKey("P-02"),
        new ProductKey("P-01")
    ).stream().distinct().collect(Collectors.toList())
);
// [P-01, P-02]
```

Two objects with different **references** are still considered duplicates if `equals` returns `true` and `hashCode` obeys its contract.

### Three Rules to Keep Consistent

1. If `a.equals(b)` is true, `a.hashCode() == b.hashCode()` **must be true**.
2. Equal hash codes do **not** imply equal objects; hash structures still check `equals`.
3. Fields participating in `equals`/`hashCode` should **not be mutated** while an object serves as a set/lookup key. Mutation causes unpredictable behavior.

If a class does not override `equals`, `Object`'s default compares **object identity**. Two `new Product(...)` instances with identical data fields will not be deduplicated by `distinct()`.

## 6. `sorted` and `distinct` Use **Two Different Relations**

This is a very common design trap:

- `sorted(comparator)` orders elements using **`Comparator.compare(a,b)`**.
- `distinct()` detects duplicates using **`a.equals(b)`**.

Hence:

```java
List<String> values =
    Arrays.asList("Java", "java", "JAVA");

List<String> result = values.stream()
    .sorted(String.CASE_INSENSITIVE_ORDER)
    .distinct()
    .collect(Collectors.toList());
```

The output still contains **all three distinct strings** per `String.equals`:

```text
[Java, java, JAVA]
```

A case-insensitive comparator returns `0` comparing `"Java"` and `"java"`, yet `String.equals` still distinguishes them. Thus **sorting with a comparator does not switch `distinct` to that comparator's equivalence relation**.

Conversely, a `TreeSet` uses its comparator (`compare(a,b) == 0`) to define set membership for an ordered set structure, so it may **retain fewer elements**:

```java
import java.util.Arrays;
import java.util.TreeSet;

TreeSet<String> names =
    new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

names.addAll(Arrays.asList("Java", "java", "JAVA"));

// names holds only one element according to the comparator.
```

`TreeSet` is not a “semantics-preserving replacement” for `Stream.distinct()` when the comparator is inconsistent with `equals`.

**Choose an explicit duplicate contract:** duplicate by **whole object**, **business ID**, **case-insensitive string**, or **a combination of fields**? `distinct()` solves this directly only when the element's `equals`/`hashCode` matches the intended duplicate relation.

## 7. Encounter Order: What Is Element Encounter Order?

**Encounter order** is the element order defined by a Stream source or intermediate operations, not memory layout or an arbitrary accidental order.

Examples:

- `ArrayList.stream()` normally has encounter order matching list element order.
- `HashSet.stream()` generally **has no guaranteed encounter order**.
- `LinkedHashSet.stream()` has encounter order matching the set's iteration order.
- `sorted(comparator)` establishes comparator-based order in output upon execution.
- `unordered()` removes the requirement to maintain encounter order, potentially unlocking optimizations.

With a Stream **having encounter order**:

```java
List<String> values =
    Arrays.asList("A", "B", "A", "C");

List<String> unique = values.stream()
    .distinct()
    .collect(Collectors.toList());

// [A, B, C]; the first occurrence of A is kept.
```

When a source **lacks encounter order**, `distinct()` guarantees only value-set uniqueness; **there is no guarantee of keeping the first-seen element**, since “first” is undefined.

If objects are equal by `equals` yet carry other fields excluded from `equals`, which specific instance is kept **can matter**. On ordered Streams, the first encountered record is retained. On unordered Streams or after calling `unordered()`, the chosen representative may be nondeterministic.

### Stable Sort

On Streams **with encounter order**, `sorted` is guaranteed **stable**: elements considered equal by the comparator (`compare(a,b) == 0`) keep their original relative order.

On Streams **without encounter order**, Java gives no equivalent stability guarantee; the relative order among comparator-tied elements may vary.

**Stable** here refers to **order within comparator-equal groups**, not implying `equals` holds among those elements.

## 8. Time and Space Cost of `sorted`

Suppose we have `n` finite elements to sort using a contract-compliant comparator, without an already-sorted characteristic.

For standard comparison-based sorting algorithms, cost is typically around:

\[
T_{\text{sorted}}(n)\approx O(n\log n)
\]

Intermediate buffering space can reach:

\[
S_{\text{sorted}}(n)=O(n)
\]

Explanation:

- To know the smallest element, you cannot look at the first few elements and declare the minimum while unread elements remain.
- Global sorting generally requires **seeing the entire finite source** and some form of **buffer** before emitting sorted output.
- On parallel Streams, there is additional overhead for splitting work, coordinating, merging/sorting partitions, and memory synchronization.

**This is a typical analysis, not a hard guarantee for every implementation.** Sources already bearing `SORTED`, terminal operations not needing order, or library optimizations can change actual work done. Never deduce cost from an API call without considering source traits, terminal operations, and JDK implementation.

| Data scale | Typical behavior with `sorted` | Implication |
| --- | --- | --- |
| Dozens of elements | Overhead usually negligible | Prioritize code clarity |
| Tens of thousands of elements | Sorting and allocations become noticeable | Filter appropriately beforehand; benchmark |
| Millions of elements | Large buffers, many comparator calls | Consider indexed queries, top-K, or batching |
| Unbounded stream | Global sort cannot finish before seeing all elements | Bound the source or change algorithms |

Never use `peek` or side effects to verify “each element is touched exactly once”: Streams can optimize pipelines under API rules. For real performance work, use proper benchmarks and representative datasets.

## 9. Time and Space Cost of `distinct`

To deduplicate, a common strategy records seen values in a hash set. With well-behaved `equals`/`hashCode`, hash distribution, and appropriate data size, **expected** time is typically near-linear:

\[
T_{\text{distinct}}(n)\approx O(n)
\]

Extra memory generally scales with the number of **unique** values `u`:

\[
S_{\text{distinct}}(u)=O(u),\quad u\le n
\]

This is not an absolute worst-case guarantee:

- Poor hash codes or expensive `equals` can increase runtime.
- If all `n` elements are unique, `u = n`, so memory approaches `O(n)`.
- On parallel ordered streams, preserving **first occurrences** and merging results can introduce expensive **barriers or buffering**.
- Large datasets, heavy objects, and long key chains increase GC pressure.

| Data characteristic | Impact on `distinct` |
| --- | --- |
| Many duplicates | Fewer distinct keys; smaller lookup set |
| Almost no duplicates | Must remember nearly all values |
| Expensive `hashCode` | Key hashing cost increases |
| Inconsistent `equals` | Deduplication results may miss intent |
| Mutable elements | Risk of breaking set invariants |
| Ordered parallel stream | Extra cost to preserve first representatives |

**Difference from `sorted`:** a sequential `distinct` pipeline can emit the first element as soon as it sees it and record it; it does not necessarily wait for the whole source. `sorted` generally cannot emit the global minimum before seeing the entire source. Still, both are classified as **stateful operations** because they depend on multiple elements.

## 10. Lazy Pipeline Yet Buffering Required: Observing Execution Timing

Building a pipeline does not run mappers or comparators yet:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

class Laziness {
    static void demo() {
        List<Integer> source = Arrays.asList(5, 1, 4, 2, 3);

        Stream<Integer> pipeline = source.stream()
            .peek(n -> System.out.println("Read " + n))
            .sorted(Comparator.naturalOrder());

        System.out.println("Pipeline built");
        // No "Read ..." lines printed yet.

        Integer first = pipeline.findFirst().orElse(null);
        // Must inspect the whole source to determine the smallest element.
        System.out.println(first); // 1
    }
}
```

Key sequence:

1. Calling `.sorted(...)` on the Stream **constructs a pipeline stage**.
2. Calling `findFirst` executes the pipeline.
3. To determine the first element in **sorted order**, the program generally must inspect the entire finite source.
4. `sorted` can consume significant memory even though the terminal asks for **only one result**.

The `peek` line is purely for illustrating observation in a suitable pipeline; **do not rely on `peek` for business side effects** or treat its call count as an invariant across Stream optimizations. Trust result semantics, not log counts.

### `distinct` Can Emit Results Incrementally

```java
List<Integer> source = Arrays.asList(5, 5, 2, 3);

Integer firstUnique = source.stream()
    .distinct()
    .findFirst()
    .orElse(null);

// 5
```

On an ordered sequential Stream, `distinct` can emit the first element immediately; it does not need to check whether later elements duplicate it to know **the first unique element**.

**Do not assume `distinct` always waits for all data**, nor assume it uses negligible memory when many distinct elements are requested.

## 11. `limit` Before or After `sorted`?

Given the same data:

```java
List<Integer> values = Arrays.asList(9, 1, 7, 2, 8);
```

Sort **everything**, then take the two smallest numbers:

```java
List<Integer> smallestTwo = values.stream()
    .sorted()
    .limit(2)
    .collect(Collectors.toList());

// [1, 2]
```

Take **the first two encountered elements**, then sort only those:

```java
List<Integer> sortedFirstTwo = values.stream()
    .limit(2)
    .sorted()
    .collect(Collectors.toList());

// [1, 9]
```

These two pipelines have **different business meanings**:

```text
sorted().limit(2) : get the 2 smallest values across the entire source

limit(2).sorted() : get the first 2 elements of the source and sort them
```

Diagram:

```mermaid
flowchart TD
    S["Source [9,1,7,2,8]"] --> A["sorted all"]
    A --> AL["limit 2"]
    AL --> AR["[1,2]"]
    S --> B["limit 2"]
    B --> BS["sorted 2 elements"]
    BS --> BR["[1,9]"]
```

**Never move `limit` merely for optimization if business logic requires a global top-K.** On huge datasets, if only the K smallest elements are needed, a **bounded priority heap of size K** or an `ORDER BY ... LIMIT K` query at the data source may outperform a global sort, depending on source and infrastructure.

However, merely putting `.limit(k)` after `.sorted()` **does not guarantee** the Stream API uses an optimized top-K algorithm; measure or pick a fitting abstraction.

## 12. `limit` Before or After `distinct`?

Another example:

```java
List<Integer> values = Arrays.asList(1, 1, 2, 3, 3);
```

Get **the first two distinct values**:

```java
List<Integer> firstTwoUnique = values.stream()
    .distinct()
    .limit(2)
    .collect(Collectors.toList());

// [1, 2]
```

Take **the first two positions**, then deduplicate:

```java
List<Integer> uniqueAmongFirstTwo = values.stream()
    .limit(2)
    .distinct()
    .collect(Collectors.toList());

// [1]
```

Explanation:

```text
distinct → limit: needs to find 2 distinct values
limit → distinct: inspects only the first 2 elements, so may leave 1 value
```

With `distinct().findFirst()` on an ordered source, the result normally matches `findFirst()` because the first element cannot have appeared earlier. Do not turn that observation into a blanket rule for other terminals or unordered sources.

### When Can `distinct().limit(k)` Run Long?

If the source has many duplicates, many elements must be read before finding `k` distinct values. In the extreme case of an infinite source generating only one value, a pipeline asking for **two** distinct values will never finish.

```java
import java.util.stream.Stream;

// DO NOT RUN: there is no second distinct value.
// Stream.generate(() -> 1)
//     .distinct()
//     .limit(2)
//     .collect(Collectors.toList());
```

**`limit` is not a guaranteed shield for every infinite source** when placed **after** a stateful stage waiting on an unreachable condition.

## 13. Infinite Sources: `sorted` Is a Dangerous Boundary

An infinitely generated Stream can work with stateless operations plus early termination:

```java
import java.util.stream.Stream;
import java.util.stream.Collectors;

List<Integer> firstFive = Stream.iterate(1, n -> n + 1)
    .limit(5)
    .collect(Collectors.toList());

// [1, 2, 3, 4, 5]
```

Yet sorting **an entire infinite set** to emit the first result is generally impossible:

```java
// DO NOT RUN: sorted must inspect the entire unbounded source.
// Stream.iterate(1, n -> n + 1)
//     .sorted()
//     .findFirst();
```

Even though the sequence is mathematically ascending, a general pipeline must not assume `sorted()` can infer sortedness from an arbitrary `Stream.iterate` lambda.

The right approach when needing “take five values and sort them”:

```java
List<Integer> sortedFive = Stream.iterate(5, n -> n - 1)
    .limit(5)
    .sorted()
    .collect(Collectors.toList());

// [1, 2, 3, 4, 5]
```

With infinite sources where **top-K** over the stream is desired, you must define a **finite window**, time boundary, or provable data assumption; no finite global sort exists for an arbitrary infinite source.

## 14. `distinct().sorted()` and `sorted().distinct()` Are Not Always Equivalent

If inputs are integers with standard equality and ordering, both produce **the same sorted value set**:

```java
List<Integer> input = Arrays.asList(3, 1, 3, 2);

List<Integer> a = input.stream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());

List<Integer> b = input.stream()
    .sorted()
    .distinct()
    .collect(Collectors.toList());

// Both a and b are [1, 2, 3].
```

In this case, **deduplicating first** can reduce elements needing to be sorted, helping when duplicates are frequent.

Yet that **is not a universal rule**. Suppose `equals` checks only **ID**, while the comparator sorts by **priority**. Two records sharing an ID can still differ in priority:

```java
import java.util.Objects;

final class Entry {
    final int id;
    final int priority;

    Entry(int id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Entry)) return false;
        return this.id == ((Entry) obj).id;
    }

    @Override
    public int hashCode() {
        return Objects.hash(id);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }
}
```

Ordered source:

```java
List<Entry> input = Arrays.asList(
    new Entry(1, 9),
    new Entry(2, 2),
    new Entry(1, 1)
);

Comparator<Entry> byPriority =
    Comparator.comparingInt(e -> e.priority);
```

**Deduplicate first:**

```java
List<Entry> a = input.stream()
    .distinct()
    .sorted(byPriority)
    .collect(Collectors.toList());

// distinct keeps id=1 with priority=9 (encountered first).
// After sorted: [2:2, 1:9]
```

**Sort first, then deduplicate:**

```java
List<Entry> b = input.stream()
    .sorted(byPriority)
    .distinct()
    .collect(Collectors.toList());

// sorted: [1:1, 2:2, 1:9]
// distinct keeps id=1 with priority=1 (encountered first after sort).
// Result: [1:1, 2:2]
```

These are **two different business decisions**:

- `distinct().sorted(...)`: keeps **the first record in the original encounter order**, then sorts those representatives.
- `sorted(...).distinct()`: selects **the highest-priority record within each `equals` equivalence group** (when comparator and source order are well-defined), discarding the rest.

Here, the comparator is inconsistent with `equals` (two objects share `id` yet compare non-zero), so operation order **changes which objects survive**, not merely performance.

**Never recommend swapping `sorted` and `distinct` unconditionally.** Optimize only after verifying equality, representative selection criteria, and ordering requirements.

## 15. Performing `distinct` by a Business Key

A common requirement is “keep one product per `sku`” or “keep one event per `userId`”. Yet `distinct()` **does not accept a key extractor** like `Comparator.comparing(...)`.

```java
// DOES NOT EXIST in the standard Java 8 Stream API:
// stream.distinct(Product::sku)
```

If only **the set of keys** is needed, map first:

```java
List<String> uniqueSkus = products.stream()
    .map(Product::sku)
    .distinct()
    .collect(Collectors.toList());
```

This assumes a `Product` class and `sku` method; the element type **has changed to `String`**, no longer `Product`.

If you need to **keep `Product` instances** per key, you must decide:

- Keep the **first record**?
- Keep the **latest record**?
- Keep the **lowest/highest priced record**?
- On ties in priority, which one wins?

`distinct()` solves this directly only when **`Product`'s own `equals`** expresses the desired duplicate relation and keeping the first representative fits.

### A Clear Alternative: `Collectors.toMap` with a Merge Function

Example keeping the `Product` record with the **highest version** per SKU:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Product> latestBySku = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Function.identity(),
        (left, right) ->
            left.version() >= right.version() ? left : right
    ));
```

This assumes `Product` is a domain type with `sku()` and `version()`. This fits far better than `distinct` when **uniqueness is solely by SKU** and a rule is needed to choose the **latest version**.

**Note on determinism:** when `left.version() == right.version()`, the merge above picks `left`. If strict determinism is needed under parallelism or unordered sources, define an immutable **secondary tie-breaker** such as `updatedAt`, `sequence`, or ID for consistent selection, rather than relying on which record “arrived first”.

**Important note on `null`:** `Collectors.toMap` has key/value constraints and must especially not be used with **`null` mapped values** without checks; the example assumes valid entries. DB/API inputs should be validated beforehand.

## 16. Why Stateful Predicates for “distinct by key” Are Dangerous

Online you may encounter this trick:

```java
import java.util.Set;
import java.util.HashSet;
import java.util.function.Predicate;
import java.util.function.Function;

static <T> Predicate<T> distinctByKey(Function<T, ?> key) {
    Set<Object> seen = new HashSet<>();
    return item -> seen.add(key.apply(item));
}
```

Used as:

```java
stream.filter(distinctByKey(Product::sku));
```

This may produce expected output in **a single sequential run** with stable data and keys, yet has severe limitations:

1. The predicate holds **mutable state** outside the current element; it is **impure** and stateful.
2. `HashSet` is unsafe for concurrent unsynchronized sharing across threads, so it is **unfit for arbitrary use with parallel streams**.
3. If the same predicate instance is reused across pipelines, keys from the previous run remain retained.
4. If the pipeline stops early or throws an exception, `seen` holds partial state.
5. Effects on `seen` depend on evaluation order; Stream optimizations can invalidate the assumption that “each element is checked once in order”.

Replacing `HashSet` with `ConcurrentHashMap.newKeySet()` improves concurrent safety for the set memory, yet **neither restores encounter order nor guarantees keeping the first occurrence** in parallel streams. Using a concurrent collection does not turn a predicate into a pure function.

When key-based deduplication is needed, prefer **collectors or dedicated structures with explicit merge policies**. When the exact first occurrence by order is required, design and test the ordering rule explicitly.

## 17. `Collectors.toSet`, `LinkedHashSet`, and `TreeSet` Are Not Equivalent to `distinct`

Several calls share a similar goal yet do not yield **the same result type or ordering**.

```java
List<String> words =
    Arrays.asList("b", "a", "b", "c");
```

**`distinct()` then collect to a list:**

```java
List<String> uniqueList = words.stream()
    .distinct()
    .collect(Collectors.toList());

// [b, a, c] with an ordered List source.
```

**Collect directly into the collector's default set:**

```java
Set<String> uniqueSet = words.stream()
    .collect(Collectors.toSet());

// Set containing {a, b, c}; iteration order is not guaranteed.
```

**Collect into `LinkedHashSet` when insertion order is desired:**

```java
Set<String> orderedSet = words.stream()
    .collect(Collectors.toCollection(
        java.util.LinkedHashSet::new
    ));

// Iteration order is typically b, a, c with an ordered source.
```

**Collect into `TreeSet` when sorted order and comparator uniqueness are desired:**

```java
Set<String> sortedSet = words.stream()
    .collect(Collectors.toCollection(
        java.util.TreeSet::new
    ));

// Iteration order follows natural order: a, b, c.
```

If using `TreeSet` with a custom comparator, set uniqueness uses `compare == 0`, which can **differ from `equals`** as seen in Section 6.

| Approach | Output type | Duplicate rule | Ordering |
| --- | --- | --- | --- |
| `.distinct().collect(toList())` | `List<T>` | `equals` | Preserves encounter order on ordered streams |
| `.collect(toSet())` | `Set<T>` | `equals`/`hashCode` of standard set | No guaranteed iteration order |
| `.collect(toCollection(LinkedHashSet::new))` | `LinkedHashSet<T>` | `equals`/`hashCode` | Insertion order |
| `.collect(toCollection(TreeSet::new))` | `TreeSet<T>` | Natural order / comparator | Comparator order |

**API difference:** `Stream.toList()` exists only from **Java 16**, and its returned list is **unmodifiable**. `Collectors.toList()` exists since Java 8, yet **does not guarantee the concrete list type or mutability** of the result. Do not mix up the two APIs when JDK compatibility or immutability matters.

## 18. `IntStream.sorted()` and `IntStream.distinct()`

When data is primitive `int`, `IntStream` can be used:

```java
import java.util.Arrays;

class PrimitiveStreams {
    static void demo() {
        int[] input = {4, 2, 4, 1, 3, 2};

        int[] output = Arrays.stream(input)
            .distinct()
            .sorted()
            .toArray();

        System.out.println(Arrays.toString(output));
        // [1, 2, 3, 4]
    }
}
```

`IntStream.sorted()` sorts in **natural ascending `int` order**; it has no overload accepting an arbitrary comparator like `Stream<T>.sorted(Comparator)`.

If custom criteria are needed, convert to an object stream:

```java
import java.util.Comparator;

List<Integer> descending = Arrays.stream(input)
    .boxed()
    .sorted(Comparator.reverseOrder())
    .collect(Collectors.toList());

// [4, 4, 3, 2, 2, 1]
```

Switching to `.boxed()` can introduce **boxing** and memory overhead depending on runtime optimizations. Moreover, some implementations of `IntStream.distinct` may internally use strategies involving boxing; **do not claim primitive streams never incur boxing cost in every operation**.

For heavy workloads, compare specialized options (`IntStream`, primitive arrays, in-place algorithms when allowed) against object Streams using real benchmarks.

## 19. A Good Comparator Must Be Consistent and Semantically Stable

A comparator passed to `sorted` must obey the **total-order contract**:

- The sign of `compare(a,b)` must be antisymmetric with `compare(b,a)`.
- Ordering must be **transitive**.
- If `compare(a,b) == 0`, comparisons involving any third element must remain consistent under the comparator contract.
- Results must be **stable** over the duration of the sort if data does not change.

### Counterexample: Comparator Using Changing State

```java
import java.util.Random;
import java.util.Comparator;

Random random = new Random();

Comparator<Integer> broken = (a, b) ->
    random.nextBoolean() ? -1 : 1;
```

This comparator defines no consistent ordering. Sorting algorithms can yield unpredictable results or throw `IllegalArgumentException` when detecting contract violations in certain cases. **Never assume it is right just because “it finished on the first try”.**

### Counterexample: Subtraction as a Comparator

```java
Comparator<Integer> risky = (a, b) -> a - b;
```

If `a` and `b` differ by more than `int` range, subtraction overflows. Prefer:

```java
Comparator<Integer> safe = Integer::compare;
```

### `null` and Explicit Comparators

```java
import java.util.Comparator;

Comparator<String> nullsLast =
    Comparator.nullsLast(Comparator.naturalOrder());

List<String> result = Arrays.asList("B", null, "A")
    .stream()
    .sorted(nullsLast)
    .collect(Collectors.toList());

// [A, B, null]
```

Placing `null` last is a **chosen policy**, not the only semantics. Another application may use `filter(Objects::nonNull)` to drop `null`s entirely, or reject the input.

**FP lesson:** build comparators from **immutable values and a testable ordering relation**, never from system clocks or mutable variables.

## 20. Practical Pipeline: Select Latest Record Then Rank

Suppose an application receives multiple snapshots for the same SKU. Requirements:

1. **Keep only the latest version** of each SKU.
2. Sort ascending by price.
3. Break price ties by SKU for deterministic output.
4. Take at most the first three products.

This is **not** a case to call `distinct()` to “find the latest”. We need an **explicit representative-selection rule**.

Java 8 data definition:

```java
final class Product {
    private final String sku;
    private final long version;
    private final long priceCents;

    Product(String sku, long version, long priceCents) {
        this.sku = sku;
        this.version = version;
        this.priceCents = priceCents;
    }

    String sku() { return sku; }
    long version() { return version; }
    long priceCents() { return priceCents; }

    @Override
    public String toString() {
        return sku + ":" + version + ":" + priceCents;
    }
}
```

Sample data:

```java
List<Product> products = Arrays.asList(
    new Product("P-01", 1, 1500),
    new Product("P-02", 2, 900),
    new Product("P-01", 3, 1200),
    new Product("P-03", 1, 1200),
    new Product("P-04", 1, 2000)
);
```

Select the latest record using a collector:

```java
Map<String, Product> latest = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Function.identity(),
        (a, b) -> a.version() >= b.version() ? a : b
    ));
```

Now `latest.values()` holds four SKUs, with `P-01` at version 3.

Sort and take three:

```java
List<Product> cheapestThree = latest.values().stream()
    .sorted(
        Comparator.comparingLong(Product::priceCents)
            .thenComparing(Product::sku)
    )
    .limit(3)
    .collect(Collectors.toList());

System.out.println(cheapestThree);
// [P-02:2:900, P-01:3:1200, P-03:1:1200]
```

**Why separate into two stages?**

- “Keep the latest version” is a **business rule for choosing a SKU's representative**.
- “Sort by price” is a **ranking rule for output**.
- “Take three” is a **result-size cap**.

They cannot be arbitrarily swapped. For instance, calling `sorted(price).distinct()` on a `Product` whose `equals` only checks SKU might keep **a cheaper older version** rather than **the latest version**.

**Critical assumption:** data is valid, `sku` is non-null, and `version` is well-ordered. If multiple records share the same `version` with different prices, add a tie-breaker policy such as timestamp, event ID, or sequence, avoiding dependence on accidental merge order in parallel streams.

## 21. Parallel Streams: State, Ordering, and Coordination Barriers

With a parallel stream:

```java
List<Integer> result = values.parallelStream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());
```

Stateful operations can force the runtime to **coordinate across multiple threads**, gather data, wait for a phase to complete before advancing, or allocate extra buffers. Overhead **does not vanish** just because multiple CPU cores exist.

### `distinct` with Encounter Order in Parallel Streams

On ordered sources, `distinct` must preserve the **first element** in each `equals` group. In parallel execution, determining “first” can be expensive and introduce buffering or barriers.

`unordered()` can lift the encounter-order requirement:

```java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .collect(Collectors.toList());
```

If business logic only needs a **set of unique values** without caring about first representatives or result order, that option may run more efficiently. Still, faster execution is not guaranteed across all datasets or JDKs.

**Do not add `.unordered()`** when needing:

- Output preserving input order.
- The first representative among `equals`-equivalent objects.
- Position-dependent `findFirst()` or `limit(k)` logic.
- Stable output for display or reconciliation.

### `sorted` and Stability

`sorted` on an **ordered** stream must preserve stability for comparator-equal elements. On unordered sources, stability **is not guaranteed**.

Thus `parallelStream().unordered().sorted(comparator)` produces correct order **by comparator key**, while relative order among equal-key items should not be treated as deterministic unless the comparator includes a tie-breaker.

### Do Not Use Side Effects to Infer Ordering

In parallel streams, `peek`, `map`, or `filter` callbacks writing into a shared `ArrayList` cause race conditions. Even with thread-safe structures, **specific log order or call counts** should never be relied upon as a contract in an optimizable pipeline.

**Recommendation:** get it right sequentially first with pure functions and immutable data, then evaluate parallel execution once you have benchmarks, understand encounter order, and verify computation independence.

## 22. Optimizing Pipelines Without Changing Semantics

Several practical guidelines help when working with `sorted` and `distinct`:

**Reduce data before global operations when business-valid.**

```java
List<Integer> result = values.stream()
    .filter(n -> n > 0)
    .distinct()
    .sorted()
    .collect(Collectors.toList());
```

With pure per-element filtering, putting `filter` earlier reduces elements reaching `distinct` and `sorted`.

Yet never assume arbitrary operations commute. If `equals` ignores a field that `filter` inspects, placing `filter` before vs. after `distinct` can decide **which representative survives**. Likewise, `limit`, `skip`, and order-sensitive operations can dramatically alter outcomes if swapped.

### Reference Table

| Pipeline | Meaning | Risk when reordering |
| --- | --- | --- |
| `filter(p).sorted(c)` | Sort only filtered elements | `sorted(c).filter(p)` may sort more items; differs further with side effects |
| `distinct().sorted(c)` | Pick representative by encounter order, then sort | `sorted(c).distinct()` can pick a different representative |
| `sorted(c).limit(k)` | Global top-K by comparator | `limit(k).sorted(c)` sorts only the first k elements |
| `distinct().limit(k)` | First k distinct values | `limit(k).distinct()` can return fewer than k results |
| `map(f).distinct()` | Deduplicate on **mapped values** | `distinct().map(f)` deduplicates inputs, potentially leaving duplicate outputs |
| `unordered().distinct()` | Drop first-representative guarantee where order isn't required | Can lose critical determinism |

**An example with `map` and `distinct`:**

```java
List<String> codes =
    Arrays.asList("A", "a", "B");

List<String> afterMap = codes.stream()
    .map(String::toLowerCase)
    .distinct()
    .collect(Collectors.toList());
// [a, b]

List<String> beforeMap = codes.stream()
    .distinct()
    .map(String::toLowerCase)
    .collect(Collectors.toList());
// [a, a, b]
```

The difference is **at which step objects are compared by `equals`**, not a minor implementation optimization.

## 23. Testing Properties and Edge Cases

With pure functions and immutable data, pipelines can be verified with clear examples:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamAssertions {
    static void demo() {
        List<Integer> input =
            Arrays.asList(3, 1, 3, 2, 1);

        List<Integer> unique = input.stream()
            .distinct()
            .collect(Collectors.toList());

        if (!unique.equals(Arrays.asList(3, 1, 2))) {
            throw new AssertionError("Distinct and encounter order");
        }

        List<Integer> sorted = input.stream()
            .sorted()
            .collect(Collectors.toList());

        if (!sorted.equals(Arrays.asList(1, 1, 2, 3, 3))) {
            throw new AssertionError("Sorting");
        }

        List<Integer> firstTwoUnique = input.stream()
            .distinct()
            .limit(2)
            .collect(Collectors.toList());

        if (!firstTwoUnique.equals(Arrays.asList(3, 1))) {
            throw new AssertionError("Distinct then limit");
        }
    }
}
```

### Properties Worth Checking

1. **`distinct` invents no values**: every output element represents a value present in the source.
2. **No two output elements are `equals`**, for valid data.
3. **Correct first encounter** when ordered and the first element of each duplicate group must survive.
4. **`sorted` yields non-decreasing order** per comparator: `compare(result[i], result[i+1]) <= 0`.
5. **`sorted` drops no elements**: output multiset equals input multiset when no filtering/deduplication occurs.
6. **Stable sort** among `compare == 0` elements when the source has encounter order.
7. **Reordered pipelines** tested on cases where duplicate equality and sort keys disagree.
8. **Infinite sources** bounded before any global sort is required.
9. **Parallel** runs make no assertions on unguaranteed ordering.
10. **Null inputs, `equals`/`hashCode`, comparators, and key extractors** have clear contracts.

These are **test patterns**, not automated proofs covering every case. With property-based testing, you can generate diverse lists and elements, provided comparators are valid and objects obey `equals`/`hashCode` contracts.

## 24. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Every intermediate operation is stateless.” | No. `sorted`, `distinct`, `limit`, and `skip` are stateful at the operation level. |
| “Lazy means zero memory overhead.” | No. `sorted` can buffer all data when the terminal runs. |
| “`sorted()` executes right when called.” | No. Intermediate Stream operations generally start lazily. |
| “`distinct` uses the comparator passed to `sorted`.” | No. `distinct` uses `Object.equals`, not that comparator. |
| “Two objects with identical fields are always deduplicated by distinct.” | Only if `equals` actually treats them as equal. |
| “Equal hash codes mean equal objects.” | False. `equals` must still be checked. |
| “`sorted` is stable even on unordered sources.” | Stability is not guaranteed for unordered sources. |
| “`distinct` always keeps the first-seen element.” | Guaranteed only on streams with encounter order. |
| “`distinct().sorted()` always matches `sorted().distinct()`.” | Representatives can differ when `equals` disagrees with the comparator. |
| “`sorted().limit(3)` only needs to sort the first three elements.” | Semantically false; must find the three smallest values across the entire source. |
| “`limit(3).distinct()` always returns three elements.” | Not if the first three elements contain duplicates. |
| “Infinite sources can still be globally sorted because Streams are lazy.” | False. Global sort cannot complete on arbitrary infinite sources. |
| “Adding parallel always speeds up distinct/sorted.” | No; it can add buffering and coordination overhead. |
| “`unordered()` never changes anything users care about.” | Can lose first-encounter semantics and cause nondeterminism. |
| “`Collectors.toSet()` preserves input order.” | No. Use an ordered collection if needed. |
| “A `filter` predicate holding a `HashSet` is a universally safe distinct-by-key.” | No; mutable state, parallelism, and reuse cause bugs. |
| “`Stream.toList()` and `Collectors.toList()` are identical.” | Differ in Java version and list mutability guarantees. |
| “Stream callbacks are guaranteed to run once and in order.” | Never rely on side effects; Streams optimize and parallelize. |
| “Immutability doesn't matter when using distinct.” | If fields used in `equals`/`hashCode` mutate, set behavior becomes unpredictable. |

## 25. Exercises and Sample Solutions

### Exercise 1. Classify Stateful vs. Stateless

Classify `map`, `filter`, `sorted`, and `distinct` based on whether the operation **needs to remember history or buffer data**.

**Answer:** `map` and `filter` are stateless intermediate operations per the API; `sorted` and `distinct` are stateful. Callbacks inside `map`/`filter` can still produce side effects, which is a separate concern.

### Exercise 2. Predict the Result

```java
List<Integer> source = Arrays.asList(4, 2, 4, 1, 3);

List<Integer> a = source.stream()
    .distinct().sorted()
    .collect(Collectors.toList());
```

**Answer:** `[1, 2, 3, 4]`.

### Exercise 3. `sorted().limit` or `limit().sorted`?

Given `[9,1,7,2]`, what do these two pipelines return?

```java
source.stream().sorted().limit(2);
source.stream().limit(2).sorted();
```

**Answer:** The first yields `[1,2]`, the second yields `[1,9]` when collected into a list.

### Exercise 4. Deduplicate Before or After `limit`?

Given `[1,1,2,3]`, predict:

```java
source.stream().distinct().limit(2);
source.stream().limit(2).distinct();
```

**Answer:** `[1,2]` and `[1]` respectively.

### Exercise 5. Case-Insensitive Comparator

```java
List<String> names =
    Arrays.asList("Java", "java", "JAVA");

names.stream()
    .sorted(String.CASE_INSENSITIVE_ORDER)
    .distinct();
```

**Question:** How many strings remain after terminal `collect`?

**Answer:** Still **three**, because `String.equals` is case-sensitive. `sorted` does not alter `distinct`'s equality relation.

### Exercise 6. Why Can the Retained Record Change?

An `Entry` defines `equals` by `id` and comparator by `priority`. Why can `distinct().sorted(...)` differ from `sorted(...).distinct()`?

**Answer:** The first pipeline keeps the representative **encountered first in the source** for each ID, then sorts. The second sorts by `priority` first, so the surviving record per ID can be a different representative. This changes output data, not just speed.

### Exercise 7. Infinite Sources

What happens if you run:

```java
Stream.generate(() -> 1)
    .distinct()
    .limit(2)
    .collect(Collectors.toList());
```

**Answer:** The source produces only `1`, so there will never be **two distinct values**. The pipeline cannot finish normally by finding two distinct values; do not run this in practice.

### Exercise 8. Sorting an Infinite Source

Should you call:

```java
Stream.iterate(0, n -> n + 1)
    .sorted()
    .findFirst();
```

**Answer:** No. Sorting an entire infinite source cannot complete under general global-sort semantics. To inspect only a few initial elements, put `limit(k)` **before** sorting, recognizing that sorts a **finite sample**, not global top-K.

### Exercise 9. `HashSet` vs. `LinkedHashSet`

When needing unique values **in order of appearance** from a `List`, should you use `Collectors.toSet()` or `Collectors.toCollection(LinkedHashSet::new)`?

**Answer:** Use `LinkedHashSet` if a set collection **preserving insertion order** is required. `Collectors.toSet()` gives no iteration-order guarantee. If a `List` result is wanted, `stream.distinct().collect(Collectors.toList())` is clear.

### Exercise 10. `IntStream` and Descending Comparator

Does `Arrays.stream(int[])` directly support `.sorted(Comparator.reverseOrder())`?

**Answer:** No; `IntStream.sorted()` only provides natural ascending order. You can use `.boxed().sorted(Comparator.reverseOrder())` if an object comparator is needed, trading off boxing.

### Exercise 11. Selecting the Latest Version per SKU

A source has three products sharing a SKU with versions `1,3,2`. Will `distinct()` automatically choose version `3`?

**Answer:** No. `distinct` has no “highest version” policy; it relies on `equals` and first encounter when ordered. Select by key with a merge rule, e.g. `Collectors.toMap(Product::sku, identity(), BinaryOperator.maxBy(comparingLong(Product::version)))`, then sort/limit per goal.

### Exercise 12. Does Parallel Stream Preserve First Encounter?

When calling `orderedList.parallelStream().distinct()`, must Java preserve the first-encountered representative in encounter order?

**Answer:** **Yes**, when a stream has encounter order, `distinct` is stable by contract, even though maintaining stability in parallel may add cost. Adding `.unordered()` drops the first-representative constraint.

### Exercise 13. Which Order Should Come First?

To filter products **in stock**, select the latest version per SKU, sort ascending by price, and take 10 products, propose a sensible processing order.

**Suggested answer:** First validate data and define “in stock” per snapshot/business conditions. However, if a SKU has **multiple versions with different stock levels**, filtering out-of-stock items **before** picking the latest version might keep an older in-stock version even though the latest version is out of stock. When business logic requires the status of **the latest version**, **pick the latest version per SKU first**, then filter `available > 0`, sort by price, and finally `limit(10)`. Avoid reordering based on performance guesses.

## 26. Pipeline Design Checklist with `sorted` and `distinct`

1. **Does the source have encounter order?** `List`, `HashSet`, `LinkedHashSet`, `unordered()`, or already `sorted()`?
2. **How is “duplicate” defined?** By object `equals`, business ID, or comparator?
3. **Is `equals`/`hashCode` valid?** Can participating fields mutate while the stream runs?
4. **What defines order?** Natural ordering, comparator, secondary keys, and `null` policy?
5. **Which representative is kept?** First encounter, latest version, lowest price, or another criterion?
6. **Are there global stateful stages?** `sorted`, `distinct`, `limit`, `skip`; do they need buffers/barriers?
7. **Is the source finite?** If not, is there a `limit`, window, or suitable alternative algorithm?
8. **Where is `limit` placed?** Is it turning global top-K into prefix top-K?
9. **Are operations being reordered?** Do `map`, `filter`, `sorted`, and `distinct` preserve semantics afterward?
10. **How large is the data?** Are `O(n log n)` sort and `O(n)` memory acceptable for a single pass?
11. **Can work be pushed down to the data source?** Are indexes, `ORDER BY`, `DISTINCT`, K limits, or grouped queries appropriate? Consider SQL vs. Stream semantic differences.
12. **Is `parallel()` needed?** Test only after benchmarking and understanding order/barrier costs.
13. **Are there side effects in mappers, comparators, or predicates?** Separate them from pure decisions and avoid relying on call counts.
14. **Which collection type is needed?** Ordered `List`, `LinkedHashSet`, `TreeSet`, keyed `Map`, or collector with merge rule?
15. **Have relation edge cases been tested?** Empty input, all duplicates, all unique, comparator ties, nulls, unordered sources.
16. **Which Java version?** Use `Collectors.toList()` on Java 8, and understand differences when moving to Java 16+ `Stream.toList()`.

**Conclusion:** `sorted` and `distinct` allow writing concise Stream pipelines, yet they **are not element-independent transformations**. `sorted` typically needs the entire finite input to determine order, while `distinct` must remember seen values per `equals`/`hashCode`. They can introduce time, memory, and parallel synchronization costs, as well as subtle interactions with `limit`, `findFirst`, and encounter order. By preserving **the business semantics of representative selection, ordering, and data bounds**, we can apply the Stream API in a clear functional style without trading correctness for brevity.
