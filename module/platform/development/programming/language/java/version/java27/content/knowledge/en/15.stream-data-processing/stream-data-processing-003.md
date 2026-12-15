# `sorted`, `distinct`, `limit`, and Stateful Operations in Java 27

In the **Stream Data Processing** chapter, many pipelines look like a chain of independent transformations:

```java
var result = numbers.stream()
    .filter(n -> n > 0)
    .distinct()
    .sorted()
    .limit(5)
    .toList();
```

However, `distinct()` must recognize elements that have already appeared, `sorted()` must compare order among elements, and `limit()` must track how many elements have been selected. These are **stateful intermediate operations**. They differ in semantics, memory cost, and interaction with **encounter order**, especially on parallel streams.

This lesson uses APIs supported in **Java 27**: `sorted`, `distinct`, `limit`, `skip`, `takeWhile`, and `dropWhile`; analyzing operation ordering, handling infinite data, conditional optimizations, and avoiding mistakes when designing pipelines.

> Short code snippets in this lesson assume you place them inside a Java method or run them in JShell with the corresponding imports. The comprehensive example at the end is a complete program.

## 1. What Is a Stateful Operation?

A stream pipeline consists of a data source, intermediate operations, and a terminal operation:

```text
Source List<Product>
      |
      v
filter(...)        stateless
      |
      v
sorted(...)        stateful
      |
      v
map(...)           stateless
      |
      v
distinct()         stateful
      |
      v
limit(3)           stateful + short-circuiting
      |
      v
toList()           terminal
```

A **stateless intermediate operation** like `map` or `filter` can process each element without remembering results of other elements. A **stateful intermediate operation** may need to track the set of seen elements, current position, stopping condition, or ordering of the entire stream.

| Operation | Function | Category | Short-circuiting per spec? |
| --- | --- | --- | --- |
| `filter(predicate)` | Keeps elements matching the condition | Stateless | No |
| `map(function)` | Transforms each element | Stateless | No |
| `distinct()` | Removes duplicates via `equals` | Stateful | No |
| `sorted()` / `sorted(comparator)` | Sorts ascending or by comparator | Stateful | No |
| `limit(n)` | Keeps at most the first `n` elements in encounter order, if present | Stateful | **Yes** |
| `skip(n)` | Skips the first `n` elements in encounter order, if present | Stateful | No |
| `takeWhile(predicate)` | Takes the prefix satisfying predicate on an ordered stream | Stateful | **Yes** |
| `dropWhile(predicate)` | Drops the prefix satisfying predicate on an ordered stream | Stateful | No |

This is a classification of **operation semantics**; it does not mean programmers should use mutable variables inside lambdas. Behavioral functions passed to ordinary streams must be **non-interfering** and **stateless** (holding no mutable state across invocations).

### 1.1. Intermediate Operations Are Still Lazy

Calling `sorted()`, `distinct()`, or `limit()` does not immediately traverse the collection. The Stream only begins executing the pipeline when a terminal operation such as `toList()`, `collect()`, `count()`, `findFirst()`, or `forEach()` is invoked.

```java
import java.util.List;

List<Integer> input = List.of(5, 1, 3, 1, 2);

var pipeline = input.stream()
    .distinct()
    .sorted()
    .limit(3);       // Elements not yet computed

List<Integer> result = pipeline.toList();
System.out.println(result); // [1, 2, 3]
```

Because a pipeline is consumed only once, you cannot validly call `pipeline.toList()` a second time. When you need a new result, create a new stream from the source.

### 1.2. Short-Circuiting Does Not Always Mean Processing Few Elements

Short-circuiting operations can allow finite processing from an infinite source, but they **do not guarantee the pipeline always terminates**. Operation order matters greatly.

```java
import java.util.stream.Stream;

var firstFive = Stream.iterate(0, n -> n + 1)
    .limit(5)
    .sorted()
    .toList();

System.out.println(firstFive); // [0, 1, 2, 3, 4]
```

Here `limit(5)` bounds the infinite source before sorting. Conversely, `Stream.iterate(...).sorted().limit(5).toList()` has no way to collect the entire infinite source to perform sorting; the pipeline cannot complete normally this way.

## 2. Encounter Order: Traversal Order Defined by Source and Pipeline

**Encounter order** is the element ordering determined by the characteristics of the source and stream operations. Not every source has an encounter order.

Examples:

- `List.stream()`, `Stream.of(...)`, `Arrays.stream(...)`, and `IntStream.range(...)` have a defined order.
- `HashSet.stream()` does not promise a meaningful encounter order; do not rely on printed order even if it appears consistent across a few runs.
- `sorted(comparator)` establishes a sort order according to the comparator.
- `unordered()` removes the pipeline's encounter-order constraint when logic does not require ordering.

```java
import java.util.List;

List<String> ids = List.of("B", "A", "B", "C");

System.out.println(ids.stream().distinct().toList());
// [B, A, C] — keeps first occurrence of duplicate elements
```

Distinguish **encounter order** from **parallel task completion order**. For example, `parallel().forEach(...)` can print elements in an order different from traversal order; `forEachOrdered` enforces preserving encounter order.

### 2.1. Having Order Does Not Mean Every Operation Preserves the Same Order

`sorted()` intentionally changes encounter order to sorted order. Operations like `filter` or `map` normally preserve encounter order when the stream is ordered; `distinct` on an ordered stream retains the **first** occurrence of each group of equal elements.

Do not confuse `unordered()` with **random shuffling**. It only drops the ordering commitment; it does not guarantee mixing data.

## 3. `sorted()`: Sorting by Natural Order

Without a comparator, `Stream<T>.sorted()` uses the elements' natural ordering. Elements must support `Comparable` and be mutually comparable.

```java
import java.util.List;

List<Integer> numbers = List.of(8, 2, 5, 1);
List<Integer> ascending = numbers.stream()
    .sorted()
    .toList();

System.out.println(ascending); // [1, 2, 5, 8]
```

For `String`, natural order is `String.compareTo` order, not automatically natural-language collation for a given locale.

```java
List<String> words = List.of("z", "A", "a");
System.out.println(words.stream().sorted().toList());
// [A, a, z]
```

If elements do not implement a suitable `Comparable`, the terminal operation can throw `ClassCastException`. If the comparator or natural comparison cannot handle `null` elements, sorting can throw `NullPointerException`. Define explicit rules for missing data rather than waiting for runtime pipeline errors.

### 3.1. `sorted(Comparator)`: Sorting Objects by Business Rules

```java
import java.util.Comparator;
import java.util.List;

record Product(String sku, String category, int price) { }

List<Product> products = List.of(
    new Product("P3", "Home", 200),
    new Product("P1", "Books", 500),
    new Product("P2", "Books", 500)
);

List<Product> ranking = products.stream()
    .sorted(
        Comparator.comparingInt(Product::price)
            .reversed()
            .thenComparing(Product::sku)
    )
    .toList();

System.out.println(ranking.stream().map(Product::sku).toList());
// [P1, P2, P3]
```

The code sorts by **descending price**, then by **ascending SKU** to break ties when two products have the same price. `Comparator.comparingInt`, `reversed()`, and `thenComparing` express the rules clearly and avoid unnecessary boxing when comparing integers.

Avoid writing:

```java
// Avoid subtraction to compare integers because it can overflow:
// (a, b) -> b.price() - a.price()

// Prefer:
Comparator<Product> byPriceDescending =
    Comparator.comparingInt(Product::price).reversed();
```

A comparator used in a stream must obey the comparison contract (antisymmetry, transitivity, consistency) and must not mutate during processing. A comparator depending on external mutable state can cause inconsistent results or errors.

### 3.2. Sorting by Multiple Keys and Nulls

```java
record Employee(String department, String name, int age) { }

Comparator<Employee> order = Comparator
    .comparing(Employee::department)
    .thenComparing(Employee::name)
    .thenComparingInt(Employee::age);
```

For nullable reference fields, specify null ordering explicitly:

```java
import java.util.Comparator;

Comparator<String> nullableNames =
    Comparator.nullsLast(Comparator.naturalOrder());
```

Thus `Stream.of("B", null, "A").sorted(nullableNames).toList()` yields `["A", "B", null]`. Some terminal operations disallow null results, whereas `Stream.toList()` can contain nulls; the illustration here uses `toList()`.

If the problem requires language- or locale-aware collation (for example Vietnamese), investigate `java.text.Collator`, configure the comparison strength, and test with real data. Do not treat `String.compareTo` as standard dictionary order for every language.

### 3.3. Sort Stability

For an **ordered stream**, `sorted()` and `sorted(comparator)` guarantee a **stable sort**: elements considered equal by the comparator retain their initial relative order.

```java
record Entry(String id, int score) { }

List<Entry> entries = List.of(
    new Entry("A", 10),
    new Entry("B", 5),
    new Entry("C", 10)
);

var ordered = entries.stream()
    .sorted(Comparator.comparingInt(Entry::score).reversed())
    .map(Entry::id)
    .toList();

System.out.println(ordered); // [A, C, B]
```

Within the `score == 10` group, A remains before C. For an **unordered stream**, the specification does not guarantee this stability. If you need **reproducible sorting independent of source order**, add a tie-breaker on a unique key, such as `thenComparing(Entry::id)`.

### 3.4. Processing Cost of `sorted`

Sorting generally must see all input elements to the sort step before determining the final output. For large sources, this acts as a **barrier** that can require significant storage and typically has `O(n log n)` complexity for comparison sorting. Specific implementation and optimization details are decided by the JDK.

This explains why `sorted().findFirst()` or `sorted().limit(3)` does not mean reading only the first three elements from the source. To optimize finding extrema, consider `min(comparator)` or `max(comparator)` instead of sorting everything.

## 4. `distinct()`: Deduplicating by `equals`, Not by Comparator

`Stream<T>.distinct()` keeps elements that are **unique according to `Object.equals(Object)`**. On a stream with encounter order, the first element of each equal group is retained.

```java
List<String> values = List.of("A", "B", "A", "C", "B");
System.out.println(values.stream().distinct().toList());
// [A, B, C]
```

If the element type lacks a value-based `equals` definition (for example, a mutable class inheriting only `Object.equals`), two objects with identical contents may still be treated as distinct. Records are often convenient for value data because the compiler generates `equals` and `hashCode` based on components.

### 4.1. `distinct()` on a Record vs. Distinct by a Single Field

```java
record Event(String eventId, String customerId) { }

List<Event> events = List.of(
    new Event("E1", "C10"),
    new Event("E2", "C10"),
    new Event("E1", "C10")
);

System.out.println(events.stream().distinct().toList());
// [Event[eventId=E1, customerId=C10], Event[eventId=E2, customerId=C10]]
```

The first two events share `customerId` but have **different `eventId`** values, so they are not duplicates under the record's `equals`. If business logic requires **one event per customer**, calling `distinct()` on `Stream<Event>` uses the wrong criterion.

When you only need the list of unique customer IDs, **map to the deduplication key first**:

```java
List<String> customers = events.stream()
    .map(Event::customerId)
    .distinct()
    .toList();

System.out.println(customers); // [C10]
```

When you need to **keep the full object** but retain only one object per key, see Section 9 on `Collectors.toMap` and representative selection rules.

### 4.2. `equals` and `hashCode` Must Be Stable

For ordinary objects, `distinct` relies on equality; if you customize `equals`, you must implement a consistent `hashCode`. Do not mutate fields participating in equality while the pipeline is processing elements.

Another surprise is `BigDecimal`: `compareTo` on two numeric values can return 0 while `equals` distinguishes scale.

```java
import java.math.BigDecimal;

var amounts = List.of(
    new BigDecimal("1.0"),
    new BigDecimal("1.00")
);

System.out.println(amounts.stream().distinct().count()); // 2
System.out.println(amounts.get(0).compareTo(amounts.get(1))); // 0
```

Therefore `sorted().distinct()` **does not** mean "remove elements that the comparator treats as equal." If you must deduplicate according to a business comparison, define a canonical key or proper grouping strategy.

### 4.3. Stability of `distinct`

With an ordered stream, the first duplicate wins:

```java
List<String> input = List.of("b", "a", "b", "c");
System.out.println(input.stream().distinct().toList()); // [b, a, c]
```

With an unordered stream, **there is no guarantee which occurrence is chosen**, including in parallel pipelines. If equal objects carry different auxiliary data, which object is kept can affect results. In that case, express selection rules in the collection logic rather than arbitrarily calling `unordered()`.

## 5. `limit(n)`: Taking at Most n Elements, with Short-Circuiting

`limit(long maxSize)` yields a stream of at most `maxSize` elements from the start of encounter order if the source is ordered. `limit(0)` returns an empty stream; passing a negative number throws `IllegalArgumentException`.

```java
import java.util.stream.IntStream;

List<Integer> firstThree = IntStream.rangeClosed(1, 10)
    .boxed()
    .limit(3)
    .toList();

System.out.println(firstThree); // [1, 2, 3]
```

With an infinite source capable of generating elements sequentially, `limit` enables the terminal operation to finish:

```java
List<Integer> firstFive = Stream.iterate(1, n -> n + 1)
    .limit(5)
    .toList();
// [1, 2, 3, 4, 5]
```

However, having `limit` in a pipeline does not guarantee the whole pipeline is finite if preceded by an operation that cannot terminate or must examine all inputs, such as `sorted` on an infinite source.

### 5.1. `limit` and `filter` Do Not Commute

```java
List<Integer> numbers = List.of(9, 2, 7, 4, 6);

var a = numbers.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList();
// [2, 4] — first two even numbers

var b = numbers.stream()
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList();
// [2] — examines only the first two elements of the source
```

Placing `limit` early can reduce processed data but **changes business results**. Only move operations when you have proven the two expressions are equivalent under your requirements.

### 5.2. `limit` and `sorted`: Top-k vs. Sorting an Input Sample

```java
List<Integer> scores = List.of(30, 90, 70, 80, 60);

var topTwo = scores.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList();
// [90, 80]

var sortedFirstTwo = scores.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList();
// [90, 30]
```

To get the **top 2 of the entire list**, you must sort (or use a dedicated top-k algorithm) before taking two results. `limit(2).sorted()` only sorts **the first two elements of the source**, not the globally best two.

### 5.3. `limit` Does Not Promise Which Elements Are Chosen from an Unordered Stream

If a stream has no encounter order, `limit(3)` only needs to return **any three elements** satisfying the count, with no promise of which three. Especially with parallel streams, the sampled subset may vary across executions.

```java
var sample = IntStream.range(0, 1_000)
    .parallel()
    .unordered()
    .limit(3)
    .boxed()
    .toList();

// Do not rely on the result always being [0, 1, 2].
```

If you need **three elements with explicit priority**, use `sorted(comparator).limit(3)` or another approach with a specific selection contract.

## 6. `skip(n)`: Skipping Elements by Position

`skip(long n)` discards the first `n` elements and returns the remaining ones (for ordered streams). `skip(0)` skips nothing; `skip(n)` with `n < 0` throws `IllegalArgumentException`.

```java
var secondPage = IntStream.rangeClosed(1, 10)
    .skip(3)
    .limit(3)
    .boxed()
    .toList();

System.out.println(secondPage); // [4, 5, 6]
```

For stable pagination, a **deterministic ordering** is needed before skipping. If the source order is unreliable, the same `skip(3)` may drop different elements across runs.

### 6.1. Avoiding Overflow When Computing Offset

```java
static <T> List<T> page(
        List<T> source,
        Comparator<? super T> comparator,
        long pageIndex,
        int pageSize) {
    if (pageIndex < 0 || pageSize <= 0) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    long offset = Math.multiplyExact(pageIndex, (long) pageSize);

    return source.stream()
        .sorted(comparator)
        .skip(offset)
        .limit(pageSize)
        .toList();
}
```

`Math.multiplyExact` prevents silent overflow on very large page numbers. Pagination via `skip` on large datasets is often inefficient because preceding elements before the offset still have to be traversed; if data resides in a database, consider query-level pagination and keyset/cursor pagination using a stable ordering key.

## 7. `takeWhile` and `dropWhile`: Prefix Operations

These two operations have been supported since Java 9 and remain current APIs in Java 27. On an **ordered stream**, they operate on a **contiguous prefix**, not all elements matching the predicate anywhere in the stream.

```java
List<Integer> values = List.of(2, 4, 5, 6, 8);

System.out.println(
    values.stream().takeWhile(n -> n % 2 == 0).toList()
); // [2, 4]

System.out.println(
    values.stream().dropWhile(n -> n % 2 == 0).toList()
); // [5, 6, 8]

System.out.println(
    values.stream().filter(n -> n % 2 == 0).toList()
); // [2, 4, 6, 8]
```

Upon encountering `5`, which fails the condition, `takeWhile` **stops taking the prefix**; later elements `6` and `8` that satisfy the predicate are still excluded from the result. Conversely, `dropWhile` drops `2` and `4` and keeps all remaining elements, including `6` and `8`.

| Predicate | `takeWhile` on ordered stream | `dropWhile` on ordered stream |
| --- | --- | --- |
| All elements match | Keeps all | Drops all |
| No elements match | Returns empty | Keeps all |
| Prefix matches, rest does not | Takes prefix | Drops prefix |
| Matching elements appear after the first non-match | Does not take later matching elements | Still keeps later elements |

**`takeWhile` is a short-circuiting stateful intermediate operation**, whereas **`dropWhile` is stateful but not classified as short-circuiting**. This is an important distinction when evaluating processing cost and unbounded sources.

### 7.1. When Are They Better Than `filter`?

`takeWhile` and `dropWhile` fit when the input **already has a meaningful order**, such as events sorted chronologically where you need everything before a cutoff:

```java
import java.time.Instant;

record Event(Instant time, String action) { }

Instant cutoff = Instant.parse("2026-11-27T10:00:00Z");

List<Event> chronological = List.of(
    new Event(Instant.parse("2026-11-27T09:00:00Z"), "open"),
    new Event(Instant.parse("2026-11-27T09:30:00Z"), "edit"),
    new Event(Instant.parse("2026-11-27T10:30:00Z"), "close")
);

List<Event> beforeCutoff = chronological.stream()
    .takeWhile(e -> e.time().isBefore(cutoff))
    .toList();
// [open, edit]
```

Because `chronological` is known to increase in timestamp order, encountering an event after the cutoff means there is no need to check subsequent events for earlier timestamps. **If the input is not genuinely sorted**, use `filter` to get all events before the cutoff, or sort first if the logic requires a chronological prefix.

### 7.2. With Unordered Streams, Results Can Be Nondeterministic

When a stream is unordered and only some input elements match the predicate, `takeWhile` is permitted to take **any subset of matching elements** (including the empty set); `dropWhile` is permitted to drop any subset of matching elements.

Hence `unordered().takeWhile(...) != filter(...)` by contract. Do not use `takeWhile` as a drop-in replacement for `filter` when you want every element matching the predicate.

## 8. Operation Order Is Part of Business Logic

Chains with the same set of methods in different positions are usually **not equivalent**:

| Pipeline | Meaning |
| --- | --- |
| `filter(p).sorted(c).limit(k)` | Top k among elements matching p |
| `limit(k).filter(p).sorted(c)` | Filter and sort within the first k elements of the source |
| `map(key).distinct()` | Get distinct keys |
| `distinct().map(key)` | Deduplicate whole objects first; keys may still repeat |
| `sorted(c).limit(k)` | Global top k by c |
| `limit(k).sorted(c)` | Sort only the first k elements |
| `sorted(c).skip(a).limit(b)` | Pagination over a deterministic order |
| `takeWhile(p)` | Prefix matching p; stops taking matching elements after the prefix ends |
| `filter(p)` | All elements matching p, not restricted to a prefix |

### 8.1. Example: Finding the Three Categories with the Highest-Priced Products

Requirement: given a product list, rank categories by each category's **most expensive product**, and return the first three categories. The steps must be:

1. Sort products by descending price; include a clear tie-breaker.
2. Map each product to `category`.
3. Call `distinct()` on categories to keep the first occurrence—the category with the highest-priced product.
4. Call `limit(3)` to take three categories.

```java
List<String> bestCategories = products.stream()
    .sorted(Comparator.comparingInt(Product::price)
        .reversed()
        .thenComparing(Product::sku))
    .map(Product::category)
    .distinct()
    .limit(3)
    .toList();
```

Moving `distinct()` before `map(Product::category)` would deduplicate **Product** objects instead of **category** strings, yielding the wrong result.

### 8.2. Pushing `filter` Before Sort When Equivalent

For "top 10 products priced at least 100," filtering ineligible products before sorting typically produces the same result as sorting everything and then filtering (provided the comparator does not depend on mutated state) while giving the sort step fewer elements:

```java
var top = products.stream()
    .filter(p -> p.price() >= 100)
    .sorted(Comparator.comparingInt(Product::price).reversed())
    .limit(10)
    .toList();
```

Conditional optimization rule: push unnecessary data filtering earlier **only when it preserves selection and result ordering**. For example, `takeWhile` differs from `filter` and cannot be moved arbitrarily.

## 9. Deduplicating by Key: `distinct()` Is Not Enough

If you need to keep **the first object per key**, `distinct()` has no overload taking a key extractor. A transparent solution is `Collectors.toMap` with a merge function, combined with `LinkedHashMap` to preserve key insertion order in a sequential pipeline:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

record Ticket(String id, String group, int priority) { }

List<Ticket> tickets = List.of(
    new Ticket("A", "billing", 2),
    new Ticket("B", "technical", 3),
    new Ticket("C", "billing", 5),
    new Ticket("D", "technical", 1)
);

var firstByGroup = tickets.stream()
    .sorted(Comparator.comparingInt(Ticket::priority).reversed()
        .thenComparing(Ticket::id))
    .collect(Collectors.toMap(
        Ticket::group,
        Function.identity(),
        (first, ignored) -> first,
        LinkedHashMap::new
    ));

List<Ticket> winners = new ArrayList<>(firstByGroup.values());
System.out.println(winners.stream().map(Ticket::id).toList());
// [C, B] — highest priority per group, in sorted order
```

Notes:

- The pipeline above is **sequential**, relying on the encounter order of the `sorted` stream to pick the representative object. For parallel execution, check and explicitly verify collector/ordering guarantees rather than assuming every split-and-merge preserves your intent.
- `LinkedHashMap` preserves key insertion order (in default iteration order); `HashMap` makes no such guarantee.
- `Collectors.toMap` does not allow building results with arbitrary null values; validate keys/values beforehand.
- If you only need a **set of keys** rather than the full objects, `map(key).distinct()` is simpler and usually more readable.

**Do not use the following to simulate distinct-by-key in a parallel stream:**

```java
// DO NOT USE:
// Set<String> seen = new HashSet<>();
// stream.filter(item -> seen.add(item.group())).toList();
```

The lambda above relies on external state, interferes with a shared collection, and risks race conditions when parallel. Even with a concurrent collection, what counts as "the first occurrence" can become ambiguous due to execution order. Use a collector or an algorithm that defines data order upfront.

## 10. Parallel Streams: Ordering Constraints Increase Cost

`parallel()` does not automatically make a pipeline faster. Stateful operations may have to coordinate across parallel branches, synchronize, merge results, or buffer intermediate data. Per the Java 27 Stream API documentation:

- `distinct()` on an **ordered parallel stream** is often expensive because it must retain the first occurrence in encounter order; it can require a full barrier and heavy buffering.
- `limit()`/`skip()` on an **ordered parallel stream** is harder because it must take/skip exact leading elements in encounter order.
- `takeWhile()`/`dropWhile()` on an **ordered parallel stream** can be costly because the longest exact prefix must be determined.
- `sorted()` inherently coordinates across multiple elements and can introduce an execution barrier; parallel sorting does not eliminate data organization overhead.

### 10.1. When Can `unordered()` Help?

If the requirement is merely to **take any number of elements**, **remove duplicate values without caring which representative is kept**, or **compute order-independent results**, you can allow an unordered pipeline to relax constraints:

```java
var any100Unique = data.parallelStream()
    .unordered()
    .distinct()
    .limit(100)
    .toList();
```

The result has at most 100 unique values under `equals`, with no promise of **which exact values** are chosen if more than 100 unique values exist. Only use this when that contract is genuinely acceptable to the application.

If `data` has fewer than 100 unique values, the result may contain all unique values even though order is unguaranteed. Do not treat `unordered()` as a safe optimization for "first page," "latest transaction," or "first occurrence" features.

### 10.2. `sequential()` Can Be Better Than `parallel()`

When stable encounter order is required, for example:

```java
var first100 = data.stream()
    .distinct()
    .limit(100)
    .toList();
```

Sequential execution can outperform a parallel pipeline that must constantly synchronize to preserve order. Actual efficiency depends on element count, per-element processing cost, source type, core count, machine load, and split efficiency. Measure with warmed-up benchmarks on real data instead of claiming parallel is always faster.

### 10.3. Do Not Use Side Effects in Lambdas to Prove Execution Order

```java
var result = values.stream()
    .peek(System.out::println)
    .distinct()
    .limit(3)
    .toList();
```

`peek` is primarily for observation/debugging. The JVM may optimize away stages or behavioral calls if they do not affect the result. With short-circuiting, not every source element needs to pass through `peek`. In parallel execution, print order also depends on scheduling. Therefore **do not rely on `peek` or side-effect logs to confirm a pipeline processed each element exactly once**.

## 11. Pitfalls with Large Data, Infinite Sources, and Resources

### 11.1. Sorting Before Taking Few Elements

`sorted().limit(10)` is still **global top 10**. If the source contains millions of elements, sorting can consume significant memory and CPU. Alternatives when appropriate:

- `max(comparator)` or `min(comparator)` if only one extremum is needed.
- A bounded priority queue of size k when top-k is needed with memory bounded by k.
- Relying on the database engine for `ORDER BY ... LIMIT ...` if data already resides in a database with proper indexes.
- A domain-specific algorithm instead of forcing everything through a single stream.

Note: a `priority queue` or database brings its own trade-offs and contracts; neither is guaranteed to be faster under every load.

### 11.2. `distinct()` on Unbounded Sources

`distinct()` may need to store many seen values; on an infinite stream with infinitely many distinct values, memory for remembered elements can grow without bound. `Stream.iterate(0, n -> n+1).distinct().limit(10)` can terminate thanks to `limit(10)` and does not necessarily store infinite data; however, `distinct().count()` on an infinite source cannot complete.

For long-running event streams, consider **time windows**, key-set size limits, expiration policies, or batch processing with suitable tools—the Stream API does not provide built-in windowed deduplication for infinite sources.

### 11.3. Do Not Modify the Source During Traversal

```java
// DO NOT:
// List<Integer> items = new ArrayList<>(List.of(1, 2, 3));
// items.stream().filter(n -> {
//     items.add(99); // Interferes with the source being traversed
//     return true;
// }).toList();
```

Such behavior can lead to `ConcurrentModificationException`, wrong results, or unpredictable behavior depending on the source. If transformation is needed, build a new result from the stream and update the source structure only after the terminal operation finishes.

### 11.4. Single-Use Streams and Resource Closing

Once consumed, a Stream cannot be reused. With `Collection.stream()`, `close` is usually unnecessary; with system-resource sources like `Files.lines(path)`, you must use **try-with-resources** to close the stream.

```java
import java.nio.file.Files;
import java.nio.file.Path;

try (var lines = Files.lines(Path.of("events.log"))) {
    List<String> first10 = lines
        .filter(line -> !line.isBlank())
        .limit(10)
        .toList();

    System.out.println(first10);
}
```

This snippet illustrates only the resource-management pattern; in production, handle `IOException` according to application context.

## 12. Comprehensive Runnable Example in Modern Java

Problem: obtain the **three highest-value product categories**, ranking each category by its most expensive product; accept only valid prices and produce deterministic ordering.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class StatefulStreamExample {
    record Product(String sku, String category, int price) {
        Product {
            sku = Objects.requireNonNull(sku, "sku").strip();
            category = Objects.requireNonNull(category, "category").strip();
            if (sku.isEmpty() || category.isEmpty()) {
                throw new IllegalArgumentException("SKU/category must not be blank");
            }
            if (price < 0) {
                throw new IllegalArgumentException("Price must not be negative");
            }
        }
    }

    static List<String> topCategories(List<Product> products, int count) {
        Objects.requireNonNull(products, "products");
        if (count < 0) {
            throw new IllegalArgumentException("count must not be negative");
        }

        return products.stream()
            .sorted(
                Comparator.comparingInt(Product::price)
                    .reversed()
                    .thenComparing(Product::sku)
            )
            .map(Product::category)
            .distinct()
            .limit(count)
            .toList();
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
            new Product("P1", "Electronics", 1_000),
            new Product("P2", "Stationery", 400),
            new Product("P3", "Home", 300),
            new Product("P4", "Electronics", 900),
            new Product("P5", "Books", 200),
            new Product("P6", "Stationery", 1_200)
        );

        List<String> result = topCategories(products, 3);
        System.out.println(result);
        // [Stationery, Electronics, Home]
    }
}
```

Step-by-step explanation:

1. `Product` validates input data once upon construction; prices are non-negative and keys are non-blank.
2. `sorted` orders by descending price and ascending SKU to break ties deterministically.
3. `map(Product::category)` converts to the exact key needing deduplication.
4. `distinct()` retains the first occurrence of each category, corresponding to that category's highest-ranked product.
5. `limit(count)` keeps at most three categories in the newly established order.
6. `toList()` returns an unmodifiable result, suitable for APIs returning read-only lists.

Do not swap `distinct` and `map` in this problem. Nor should you move `limit` before `sorted`, as that would change the requirement from "global top categories" to "top categories from an arbitrary prefix."

## 13. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Solution |
| --- | --- | --- |
| Calling `distinct()` on objects when wanting uniqueness by ID | `distinct` uses `equals` of the whole object | `map(ID).distinct()` or a collector selecting by key |
| Thinking `sorted().distinct()` removes elements where comparator returns 0 | `distinct` does not use the comparator | Define proper equality/keys |
| Writing `limit(n).sorted()` to get top-n | Only sorts the first n elements of the source | `sorted().limit(n)` or a top-k algorithm |
| Using `takeWhile` like `filter` | It processes a prefix, stopping at the first mismatch in an ordered stream | Use `filter` to get all matching elements |
| Using `skip(n)` on an unordered source for pagination | No stable order to determine skipped elements | Define a sort key and ordering before paginating |
| Assuming `parallel()` is always fast | Stateful operations can introduce barriers and buffering | Benchmark, consider `sequential()` or source optimization |
| Calling `unordered()` with "first", "top", "latest" logic | Drops encounter-order constraints | Keep ordered stream or sort by explicit criteria |
| Using `filter(x -> seen.add(key(x)))` with a shared set | Lambda holds external state, races when parallel | Use a collector or algorithm with a clear contract |
| Mutating fields participating in `equals` during `distinct` | Unstable equality | Use immutable value objects |
| Using `peek` to execute critical business logic | Side effects may not run for all elements | Use an intentional terminal operation/collection step |
| `sorted` on an infinite source before `limit` | Sort requires full input | Place a valid bound before sorting if business logic permits |
| Subtracting two numbers in a comparator | Can overflow and produce wrong ordering | Use `Comparator.comparingInt`, `Integer.compare` |
| Reusing a stream after a terminal operation | A stream can only be traversed once | Obtain a new stream from the source |

## 14. Checklist for Designing Stateful Pipelines

Before implementing or optimizing, confirm:

1. **Does the source have encounter order?** Does the result require a deterministic order?
2. **What is the deduplication criterion?** `equals` on the whole object, or a business key?
3. **Does the comparator have a clear order and suitable tie-breaker?** Are nulls, locales, and integer overflow handled properly?
4. **Is `limit` placed before or after sort/filter correctly for business logic?**
5. **Do `takeWhile`/`dropWhile` truly require a prefix?** Is the data already sorted by the right criterion?
6. **Can the source be infinite?** Which stage guarantees finite output?
7. **Which stage might retain many elements?** Is there a risk of excessive memory usage?
8. **Is parallelism strictly needed?** If so, have benchmarks proven a benefit?
9. **Are there side effects or shared state inside lambdas?** Can they be replaced by pure collectors or clear sequential processing?
10. **Does the returned result have a sound contract?** Single-pass traversal, resource management, and ordering documented?

**Remember:** `sorted`, `distinct`, and `limit` are all stateful intermediate operations, yet **their positions cannot be swapped arbitrarily**. Encounter order, equality semantics, and element-selection rules determine whether a pipeline is right or wrong. Performance optimization is only safe after fixing those semantic contracts.

## Official References

- [Java SE 27 API — Stream<T>](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): definitions of `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, `dropWhile`, and notes on ordering/parallelism.
- [Java SE 27 API — java.util.stream package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html): stream pipelines, stateless/stateful, laziness, short-circuiting, and side effects.
- [Java SE 27 API — BaseStream<T,S>](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/BaseStream.html): `sequential`, `parallel`, `unordered`, and stream management.
- [Java SE 27 API — IntStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html): `range`, `boxed`, and stateful operations on primitive streams.
- [Java SE 27 API — Comparator<T>](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): `comparingInt`, `thenComparing`, `reversed`, `nullsFirst`/`nullsLast`.
- [Java SE 27 API — Collectors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): `toMap` with merge function and map supplier.
