# `unordered()` and When Ordering Constraints Can Be Dropped in Parallel Streams (Java 8)

> **Topic:** Parallel Streams. This lesson explains **encounter order**, the meaning of `BaseStream.unordered()`, and how to determine when dropping ordering requirements is valid from a business perspective. All main APIs mentioned (`stream`, `parallelStream`, `unordered`, `distinct`, `limit`, `skip`, `findFirst`, `findAny`, `forEachOrdered`, `Collectors`) have existed since Java 8 and **remain supported in modern Java**. Example code uses Java 8 syntax and compiles on JDK 17+ with `--release 8`.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish between **source order**, **encounter order**, and **the order in which parallel tasks execute**.
2. Understand that `unordered()` **removes the ordering constraint**, rather than randomly shuffling elements or switching to parallel.
3. Decide when using `unordered()` is **result-safe**, especially before `distinct()`, `limit()`, and `skip()`.
4. Choose correctly between `findFirst` / `findAny`, `forEach` / `forEachOrdered`, and appropriate collectors.
5. Write tests that do not rely on non-deterministic order, keep input data free from interference, and evaluate performance via measurement rather than guesswork.

## 2. What is encounter order?

A stream can **have a defined encounter order** (ordered) or **have no constraint on that order** (unordered). This is a semantic property of the pipeline, **not** the name of a thread execution order.

- `List` and arrays usually provide streams **with an encounter order**, matching the element order in the list/array.
- `HashSet` does not guarantee an encounter order. Do not rely on its current iteration order, even if logs occasionally appear stable.
- `TreeSet` iterates according to its comparator/natural order, so streams from it can have an encounter order.
- Some sources create inherently unordered streams; for instance, `Stream.generate(...)` returns an infinite sequential stream that is **unordered** by contract.
- Intermediate operations can preserve, impose, or drop order. `map` and `filter` do not themselves require changing encounter order; `sorted` can impose order; `unordered` drops the requirement to maintain order.

Example:

```java
List<Integer> numbers = Arrays.asList(10, 20, 30, 40);

List<Integer> result = numbers.parallelStream()
        .map(n -> n / 10)
        .collect(Collectors.toList());
// result = [1, 2, 3, 4].
```

**Why does parallel still produce an ordered result?** The `List` source has an encounter order, the pipeline does not remove that constraint, and the collector receives results in encounter order. The moment each `map` step executes **is not necessarily** 10 then 20 then 30 then 40. Java can process elements on multiple workers and then assemble results in the semantically required order.

### Three kinds of "order" to keep separate

| Concept | What does it ask? | Example |
| --- | --- | --- |
| Order of source data | Does the source have an observable order? | `ArrayList` stores `[10,20,30]`; `HashSet` makes no guarantee |
| Stream encounter order | Is the pipeline required to respect logical order? | `list.stream()` yes; `list.stream().unordered()` no |
| Execution order | Which worker processes first, which lambda runs first? | Usually **not guaranteed** when running parallel |

A program can **process in parallel yet return an ordered result**, while a sequential stream can also carry the **unordered** property. Do not equate `parallel` with `unordered`.

## 3. What does `unordered()` actually do?

`BaseStream.unordered()` is an **intermediate operation** that returns a stream **that does not have to respect encounter order**. You can use it on `Stream<T>` and primitive streams (`IntStream`, `LongStream`, `DoubleStream`). It does not consume the stream and does not execute a terminal operation by itself.

```java
Stream<Integer> unordered = Arrays.asList(1, 2, 3, 4)
        .parallelStream()
        .unordered();
```

Things that are **true**:

- The source still consists of values `1,2,3,4`; `unordered()` **does not filter, add, or modify elements**.
- The pipeline is no longer required to select/return elements in the original order for operations where order can matter.
- The implementation **is permitted** to leverage the relaxation of order to reduce coordination and synchronization overhead in certain parallel operations.
- If the stream is already unordered, calling `unordered()` usually produces no observable semantic change.

Things that are **false**:

- "`unordered()` is `shuffle()`": **False.** It does not mean random shuffling and does not produce a new permutation by contract.
- "Calling `unordered()` switches to parallel execution": **False.** `parallel()`/`parallelStream()` selects parallel mode.
- "Dropping order is always faster": **False.** Some operations gain no significant benefit; parallel, source, and collector overheads still exist.
- "`unordered()` will give a different random order each time": **False.** The output may look identical to the source across many runs, but the program must not depend on that.

**Note:** `unordered()` does not erase the order stored inside the `List` itself; it **changes the stream contract** for downstream operations. Likewise, switching back to `sequential()` **is not** a way to restore "get the first element of the List" semantics after explicitly dropping the ordering constraint.

## 4. The key question: when can order be dropped?

Ask yourself:

> "If the runtime picks or processes elements in a different order, **is the business answer still valid?**"

If **yes**, especially with large sources and certain stateful operations, `unordered()` may be worth trying. If **no**, keep encounter order.

### 4.1. Often safe to drop order

| Problem | Safe to drop? | Reason |
| --- | --- | --- |
| Count total records | Usually yes | `count()` depends on quantity, not position |
| Sum integers within non-overflowing range | Usually yes | Integer addition within range does not depend on order |
| Check if at least one element matches pure predicate | Yes | `anyMatch` checks existence |
| Check if all/no elements match | Yes | `allMatch` / `noneMatch` do not require order |
| Get set of distinct values, no first-representative needed | Yes | Can use `unordered().distinct()` |
| Pick **any N** valid elements | Yes, if truly any N | `unordered().limit(N)` is not "the first N elements" |
| Collection without needing iteration order | Possibly yes | `Collectors.toSet()` does not guarantee order |
| Find any element matching condition | Possibly yes | `findAny` fits better than `findFirst` |
| Count/group by key without needing element order per group | Possibly yes | `groupingByConcurrent` is an option to benchmark when business logic matches |

### 4.2. Should not drop order

- **Top-N by timestamp/priority/score:** "the first N elements" does not mean "any N".
- **Pagination:** `skip(offset).limit(size)` requires stable ordering; a specific sort must be applied first.
- **Audit logs, transaction logs, sequential events**, or report exports that must preserve sequence.
- **First occurrence / last occurrence**, such as finding the first error or prioritizing the earliest event.
- **Deduplicating while keeping the first appearing record**; `distinct` on an unordered stream does not guarantee this stability.
- **String concatenation, order encoding, non-commutative reductions** if the business result depends on order.
- **Test/serialization outputs** requiring repeatable and deterministic sequence.

Short rule: **Do not drop order just because `parallelStream()` looks slow.** First determine whether ordering is part of the problem's correctness requirements.

## 5. Impact on `distinct()`

`distinct()` removes duplicate elements per `Object.equals(...)` and is a **stateful intermediate operation**.

**With an ordered stream**, `distinct` must maintain **stable** selection: among duplicate elements, the first element appearing in encounter order is kept. The result remains in encounter order.

```java
List<String> words = Arrays.asList(
        "pear", "apple", "pear", "banana", "apple", "kiwi");

List<String> orderedUnique = words.parallelStream()
        .distinct()
        .collect(Collectors.toList());
// [pear, apple, banana, kiwi]
```

**With an unordered stream**, `distinct` does not guarantee keeping the first duplicate or maintaining display order:

```java
Set<String> values = words.parallelStream()
        .unordered()
        .distinct()
        .collect(Collectors.toSet());

// Mathematical set of values: {pear, apple, banana, kiwi}.
// DO NOT assert iterator/toString order of the Set.
```

If elements are equal under `equals` yet differ in secondary fields, choosing the representative record can affect business logic. For instance, two entities sharing an ID but having different update contents: unordered `distinct` is unsuitable if the requirement is **keeping the first or latest update**.

According to JavaDoc, `distinct` on an **ordered parallel stream** may need barriers and buffers to maintain stability; when preserving the first representative is unnecessary, `unordered()` *may* allow more efficient execution. **There is no fixed speedup** across all datasets or JVMs.

**Note:** `distinct` only compares via object `equals/hashCode`; it does not use `sorted`'s comparator to decide whether two elements are duplicates.

## 6. Impact on `limit(n)` and `skip(n)`

### 6.1. `limit(n)` on an ordered stream

```java
List<Integer> ids = Arrays.asList(10, 20, 30, 40, 50);

List<Integer> firstThree = ids.parallelStream()
        .limit(3)
        .collect(Collectors.toList());
// MUST be [10, 20, 30], because source is ordered.
```

In a parallel pipeline, to get **the exact first three elements**, the runtime may need to coordinate multiple branches; with large sources, `limit` can be substantially costlier than without the ordering constraint.

### 6.2. `limit(n)` on an unordered stream

```java
List<Integer> anyThree = ids.parallelStream()
        .unordered()
        .limit(3)
        .collect(Collectors.toList());

// Guarantees 3 elements from source (for finite 5-element source).
// Does NOT guarantee they must be 10, 20, 30.
// Does NOT guarantee a specific order in the list.
```

If business logic only needs **any three records**, an arbitrary sample, or at most `n` elements for further processing, unordered `limit` can fit. If "the first three records", "the three latest orders", or "the three smallest values" are required, then **no**.

If exact criteria-based selection is needed, specify explicit criteria, such as `sorted(comparator).limit(3)` (and handle tie-breakers). Sorting can incur substantial cost; **do not** replace a ranking problem with `unordered().limit(3)`.

### 6.3. `skip(n)` on an unordered stream

```java
List<Integer> remaining = ids.parallelStream()
        .unordered()
        .skip(2)
        .collect(Collectors.toList());

// With 5-element source, 3 elements remain.
// But does NOT guarantee specifically 10 and 20 were skipped.
```

Skipping **any** two elements is valid behavior in an unordered stream. Thus `unordered().skip(offset).limit(pageSize)` **is not suitable for deterministic pagination**.

Like `limit`, `skip` may incur synchronization cost to respect encounter order on a parallel pipeline; official Java documentation notes that dropping order can help in suitable cases.

### 6.4. Infinite sources and short-circuiting

`limit` is a **short-circuiting stateful intermediate operation**: it can bound an infinite stream to a finite one, provided the pipeline/source allows execution to terminate. Calling `unordered()` does not guarantee every infinite pipeline will terminate; in particular, global operations like `sorted()` or certain `distinct()` operations on infinite sources may prevent the terminal operation from producing a result.

Modern Java adds `takeWhile`/`dropWhile` (since Java 9). With **unordered streams**, their behavior has special rules and may no longer match "prefix at the start of the list". Because this lesson targets Java 8 knowledge, those two APIs are not used in `--release 8` code; if working on newer JDKs, read the API contract before combining them.

## 7. `findFirst()` vs. `findAny()`

Both terminal operations return `Optional<T>`; both can short-circuit early.

```java
List<String> names = Arrays.asList("alpha", "beta", "gamma");

String first = names.parallelStream()
        .findFirst()
        .orElse("missing");
// first == "alpha".

String any = names.parallelStream()
        .findAny()
        .orElse("missing");
// any is one of "alpha", "beta", "gamma"; NO guarantee of "alpha".
```

- `findFirst` respects encounter order **if the stream is ordered**.
- `findAny` is allowed to pick any element **even when the source is ordered**, to support efficient parallel execution in certain contexts.
- If `unordered()` has been called, `findFirst` **no longer means the first element of the List**; any element may be returned. Do not write assertions checking that it always equals the first element.

```java
String selected = names.parallelStream()
        .unordered()
        .findFirst()
        .orElse("missing");

// Only check that selected belongs to source if source is non-empty.
boolean valid = names.contains(selected);
```

**When to choose which API?**

| Requirement | Choose |
| --- | --- |
| "Find the first record in traversal order" | `findFirst` on stream keeping ordered |
| "Find any valid record" | `findAny` (can drop order when safe) |
| "Find the earliest record by timestamp" | Define comparator/tie-breaker, use `min` or proper sort |
| "Find any element matching predicate" | `filter(...).findAny()` |

**Remember:** `findAny` is not a random number generator; it simply **makes no guarantee** about which value is chosen when multiple candidates exist. The observed value can remain identical across thousands of runs.

## 8. `forEach()`, `forEachOrdered()`, and side effects

`forEach(action)` on a parallel stream **does not guarantee** action order; actions can run on different threads.

```java
List<String> names = Arrays.asList("A", "B", "C");

// Illustration (NO fixed stdout):
names.parallelStream().forEach(System.out::println);
```

Output may print in an order different from A, B, C. If log or action order is required, one option is `forEachOrdered(action)` on an **ordered stream**:

```java
names.parallelStream().forEachOrdered(System.out::println);
// Prints A then B then C in encounter order.
```

However, `forEachOrdered` can reduce useful parallelism if actions must be serialized. API documentation also only guarantees the order of **terminal actions**, not that all preceding `map/filter` steps run sequentially. With `forEachOrdered`, actions occur in encounter order with a happens-before relationship per contract; unnecessary side effects in intermediate steps should still be avoided.

**Be careful:** After `unordered()`, `forEachOrdered` cannot "restore the original order" that the stream gave up:

```java
names.parallelStream()
        .unordered()
        .forEachOrdered(System.out::println);

// Not guaranteed to print A, B, C.
```

If you want **an ordered string result**, it is usually easier to express with a collector when the source is ordered:

```java
String joined = names.parallelStream()
        .collect(Collectors.joining("|"));
// "A|B|C"
```

If only collecting records, do not write concurrently into a shared `ArrayList` or `StringBuilder` inside `forEach` without synchronization. Side effects and shared mutable data can cause data races, wrong results, and lower performance. With `collect`, use a contract-compliant collector.

## 9. Complete, compilable, and runnable example

The program directly demonstrates the differences between:

- `distinct()` preserving order on an ordered parallel stream;
- `unordered().distinct()` keeping only the value set, without order guarantee;
- order-independent character summation;
- `unordered().limit(3)` guaranteeing count without promising the first three elements;
- `findFirst()` on ordered and unordered streams;
- `forEachOrdered()` preserving logical order when source is ordered.

For **stable stdout**, the example converts the unordered set into a `TreeSet` **solely for display**, while checking only membership (not printing the actual value of `unordered().findFirst()`). Do not fabricate a deterministic order for operations that do not guarantee one.

Create file **`UnorderedStreamDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class UnorderedStreamDemo {
    public static void main(String[] args) {
        List<String> words = Arrays.asList(
                "pear", "apple", "pear", "banana", "apple", "kiwi");

        // Ordered List source: distinct keeps the first element.
        List<String> stableUnique = words.parallelStream()
                .distinct()
                .collect(Collectors.toList());

        // Drop ordering requirement; TreeSet is only for stable output printing.
        TreeSet<String> unorderedUniqueForDisplay = words.parallelStream()
                .unordered()
                .distinct()
                .collect(Collectors.toCollection(TreeSet::new));

        // Total length of words does not depend on order.
        int totalCharacters = words.parallelStream()
                .unordered()
                .mapToInt(String::length)
                .sum();

        // Assert only element count, not which words they are.
        long anyThreeCount = words.parallelStream()
                .unordered()
                .limit(3)
                .count();

        // Ordered source => findFirst gets "pear".
        String orderedFirst = words.parallelStream()
                .findFirst()
                .orElse("missing");

        // No specific value promised after dropping encounter order.
        String unorderedFirst = words.parallelStream()
                .unordered()
                .findFirst()
                .orElse("missing");

        // forEachOrdered keeps action order of the List source.
        StringBuilder trace = new StringBuilder();
        words.parallelStream().forEachOrdered(s -> {
            if (trace.length() > 0) {
                trace.append("|");
            }
            trace.append(s);
        });

        System.out.println("Ordered distinct: " + stableUnique);
        System.out.println("Unordered distinct values (sorted for display): "
                + unorderedUniqueForDisplay);
        System.out.println("Character sum: " + totalCharacters);
        System.out.println("Any-three count: " + anyThreeCount);
        System.out.println("Ordered first: " + orderedFirst);
        System.out.println("Unordered first belongs to source: "
                + words.contains(unorderedFirst));
        System.out.println("forEachOrdered: " + trace);

        if (!stableUnique.equals(Arrays.asList(
                    "pear", "apple", "banana", "kiwi"))
                || !unorderedUniqueForDisplay.equals(
                    new TreeSet<String>(Arrays.asList(
                            "pear", "apple", "banana", "kiwi")))
                || totalCharacters != 28
                || anyThreeCount != 3
                || !orderedFirst.equals("pear")
                || !words.contains(unorderedFirst)
                || !trace.toString().equals(
                    "pear|apple|pear|banana|apple|kiwi")) {
            throw new AssertionError("Wrong stream result");
        }
        System.out.println("Checks passed.");
    }
}
```

Run with JDK 17+; `--release 8` enforces syntax/API compatibility with Java 8:

```bash
javac --release 8 UnorderedStreamDemo.java
java UnorderedStreamDemo
```

**Fixed stdout under lesson conditions (run and verified on OpenJDK 24):**

```text
Ordered distinct: [pear, apple, banana, kiwi]
Unordered distinct values (sorted for display): [apple, banana, kiwi, pear]
Character sum: 28
Any-three count: 3
Ordered first: pear
Unordered first belongs to source: true
forEachOrdered: pear|apple|pear|banana|apple|kiwi
Checks passed.
```

**Why can the output be written deterministically like this?** Ordered `distinct` on `List` keeps first-occurrence order. `TreeSet` imposes lexicographical order **after** `unordered().distinct()`; that is **not** an order created by `unordered` itself. `sum` adds small integer lengths within a non-overflowing range. `limit(3).count()` checks only size. `words.contains(unorderedFirst)` verifies a valid element instead of guessing which element will be picked. Finally, `forEachOrdered` is used only on the still-ordered stream.

**What not to do:** Write `System.out.println("Unordered first: " + unorderedFirst)` and then state a single specific stdout as a mandatory result; Java has no such contract.

## 10. `unordered()` and `Collectors` in parallel processing

### 10.1. Collecting into lists/sets

```java
List<Integer> ids = Arrays.asList(3, 1, 2, 1);

List<Integer> ordered = ids.parallelStream()
        .distinct()
        .collect(Collectors.toList());
// [3, 1, 2]

Set<Integer> asSet = ids.parallelStream()
        .unordered()
        .collect(Collectors.toSet());
// Value set {1,2,3}; no guarantee on Set iteration order.
```

If result equality by **value set** is needed, check with `Set.equals(...)` or compare after explicitly sorting, rather than checking the `toString()` string of a `HashSet`.

### 10.2. `groupingBy` vs. `groupingByConcurrent`

`Collectors.groupingBy(classifier)` normally returns a `Map<K,List<T>>`, though Map key iteration order is not guaranteed by default. On an ordered stream, element order within each resulting List can be meaningful.

`Collectors.groupingByConcurrent(classifier)` is a **concurrent and unordered collector**. It can fit if element order within each group does not need to be preserved and you want to try concurrent reduction on a parallel stream:

```java
List<String> names = Arrays.asList("a", "bb", "c", "ddd");

Map<Integer, List<String>> grouped = names.parallelStream()
        .unordered()
        .collect(Collectors.groupingByConcurrent(String::length));

// Length-1 group contains {"a", "c"} as a set/multiset.
// Do not rely on order "a" then "c" in the group's List.
```

**Important:** `groupingByConcurrent` does not mean it is faster than `groupingBy` in every scenario. Key contention cost, data distribution, result Map, and downstream collector affect performance significantly. If a group must preserve timestamp order, you cannot drop ordering and assume the group's List still maintains encounter order.

### 10.3. Reduction must match both order and operation

Parallel `reduce` requires a combining operation with a valid identity and associativity. If **the result must be completely order-independent** after `unordered()`, also verify **commutativity** of the combining operation or properties ensuring output invariance under any valid permutation.

- Adding integers within a non-overflowing range: associative and commutative in sum value, suitable for dropping order.
- Taking max/min with a consistent comparator: can fit, though a tie-breaking rule is needed when elements score equally.
- Concatenating strings with `String::concat`: associative by grouping, but **not commutative**; `"ab"` differs from `"ba"`. If string concatenation must preserve order, keep ordered.
- Adding `double`: due to floating-point error, addition order can affect the final result; do not assume bitwise identical results when changing calculation/grouping. For exact financial requirements, use a more suitable numeric model.
- Subtraction or division does not satisfy ordinary associativity; do not use freely as a parallel reduction when consistent results are desired.

Do not equate "Map display order is not needed" with "encounter order can be dropped throughout the whole algorithm". Inspect each pipeline step, especially element selection and combining operations.

## 11. `unordered()` is not a default speedup tool

### 11.1. Why *might* it help?

Certain stateful operations have heavy coordination requirements when preserving order:

| Operation | With encounter order | When order is dropped |
| --- | --- | --- |
| `distinct` | Must keep first occurrence on duplicates, may need barrier/buffering | No stability needed for first representative; may avoid part of the cost |
| `limit(n)` | Must pick the first `n` elements | May pick any `n` elements, potentially reducing coordination |
| `skip(n)` | Must skip exactly the first `n` elements | May skip any `n` elements, potentially reducing coordination |
| `findFirst` | Must find the first element in order | On an unordered stream, may pick any element |
| `groupingByConcurrent` | Unsuitable if element order per group must be kept | Can use concurrent reduction when order is not needed |

These are **optimization possibilities described by API documentation**, not guarantees of runtime or memory.

### 11.2. Cases showing no clear benefit

```java
long sum = LongStream.rangeClosed(1, 1_000_000)
        .parallel()
        .unordered()
        .sum();
```

Primitive summation already has suitable combining properties; dropping order does not necessarily produce a noticeable change. A simple `map/filter` pipeline can parallelize effectively even when ordered. On small datasets, task-splitting, worker-management, and Map/collection-creation overhead can dominate processing time.

**Source and orderedness:** If a source is already unordered, adding `unordered()` will likely change nothing useful. Conversely, if a source is ordered and downstream needs stable `limit` or `distinct`, dropping order may be faster yet **semantically wrong**.

### 11.3. Choosing how to benchmark

To know whether `unordered()` should be used in a real environment:

1. **Define correctness criteria first:** e.g., for unique sets compare as Sets; for arbitrary `limit(N)` check that N valid elements are returned rather than checking the first three.
2. **Compare two business-equivalent pipelines:** with and without `unordered()`; same dataset, JDK, parallelism level, and source size.
3. **Test both sequential and parallel** when needed, since using parallel does not guarantee a gain.
4. **Use JMH** for microbenchmarks with warmup, multiple forks, and dead-code elimination prevention; avoid concluding from a single `System.nanoTime()`.
5. **Measure end-to-end, allocation, and GC**, not just nanoseconds/op; when sources are small or I/O-bound, benefits from dropping order can be negligible.
6. **Never apply if it changes semantics:** wrong business results cannot be compensated by speed.

## 12. Common mistakes and fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking `unordered()` shuffles data | The API only drops order constraint, does not shuffle | Use an explicitly seeded shuffle if randomness is truly needed |
| Thinking `parallelStream()` means unordered | Parallel is execution mode; encounter order is result contract | Check the source and pipeline steps |
| Using `unordered().limit(10)` for the 10 latest records | Can pick any 10 elements | Sort by timestamp and tie-breaker, then take 10 |
| Using `unordered().skip(offset)` for pagination | Unspecified which elements are skipped | Keep stable order before `skip/limit` |
| Using unordered `distinct` when needing the first record | Does not guarantee choosing first representative | Keep ordered or define representative criteria |
| Calling `findFirst` after `unordered` and assuming List's first | Stream no longer has enforced encounter order | Keep ordered or use `findAny` if any is valid |
| Calling `forEachOrdered` after `unordered` expecting old order back | No encounter order to enforce | Do not drop order in the first place |
| Writing directly to shared `ArrayList` in `parallel().forEach` | Data race, lost/corrupt elements | Use `collect` or an appropriate business concurrent structure |
| Checking unordered output via `toString()` | Map/Set do not promise iteration order | Compare membership/Set or sort for display |
| Believing unordered is always faster | Improvement depends on operation/source/JVM | Benchmark with JMH and real workload |
| Using `findAny` then asserting the first value | `findAny` is intentionally nondeterministic | Assert value belongs to candidate set |
| Joining strings from an unordered stream expecting ordered string | Concatenation depends on permutation | Maintain ordered or sort intentionally |

## 13. Testing properly with unordered programs

When code contains `parallelStream().unordered()`, unit tests should distinguish:

- **Guaranteed invariants:** size, count, element set, predicate holding for each element, valid arithmetic sums.
- **Permitted variations:** List element order, element chosen by `findAny` or `findFirst` after unordered, retained representative when objects are equal by `equals`.
- **Order asserted only when guaranteed:** `List.stream()` keeps encounter order; `forEachOrdered` on an ordered pipeline respects it; `sorted()` with comparator defines value order (if comparator ties, a tie-breaker is needed for total order).

The following examples are **illustrative snippets inside a test method**, not a standalone Java file:

```java
List<Integer> ids = Arrays.asList(10, 20, 30, 40, 50);

List<Integer> anyThree = ids.parallelStream()
        .unordered()
        .limit(3)
        .collect(Collectors.toList());

// Good: checks the contract, does not guess 3 specific elements.
assert anyThree.size() == 3;
assert ids.containsAll(anyThree);

List<Integer> firstThree = ids.parallelStream()
        .limit(3)
        .collect(Collectors.toList());

// Good: ordered source + ordered limit must take the first 3.
assert firstThree.equals(Arrays.asList(10, 20, 30));
```

Note that Java `assert` can be disabled at runtime unless `-ea` is enabled. In real projects, use JUnit Jupiter (JUnit 5) `assertEquals`/`assertTrue` or an appropriate assertion framework; the snippet above only illustrates the conditions to verify. Do not add a loop running thousands of times and conclude "if order didn't change, it must be ordered".

### When a deterministic result is needed after an unordered step

If a pipeline has an early step that does not need order, yet the final result must be sorted by a real criterion, `sorted(comparator)` can be used afterward:

```java
List<Integer> sortedValues = ids.parallelStream()
        .unordered()
        .sorted()
        .collect(Collectors.toList());
// [10, 20, 30, 40, 50]
```

This creates **sorted value order**, **not** restoring the source's "original order" when original order differs from value order. `sorted` is also a stateful operation that can consume memory and time; it is not a "free" way to both drop order and stay ordered.

## 14. Practice exercises

1. Given `List<Integer> ids = Arrays.asList(9, 3, 9, 1, 5)`. Write a pipeline keeping **the first occurrence** of each value when deduplicating. Answer: `ids.parallelStream().distinct().collect(Collectors.toList())` returns `[9, 3, 1, 5]`.
2. With the list above, if only the set of unique values is needed, can `unordered().distinct()` be used? Yes, if ordering/first representative is not required and elements are compared by value equality.
3. Does `ids.parallelStream().unordered().limit(2)` promise returning `[9,3]`? No. When the source has enough elements, two valid values are selected, not necessarily the first two.
4. Why is `findAny` better suited than `findFirst` for "find any valid record"? Because it does not force the runtime to locate the first candidate in encounter order.
5. Must `ids.parallelStream().unordered().forEachOrdered(System.out::println)` print `9,3,9,1,5`? No, because `unordered` removed the encounter order constraint.
6. A report requests "the first 10 orders by creation time". Should `unordered()` be placed before `limit(10)` to run fast? No; an ordering and an appropriate tie-breaker must be used.
7. Is `IntStream.range(0,1_000_000).parallel().unordered().sum()` guaranteed to be faster than the same calculation without `unordered()`? No. Measure on real data and JDK.
8. Why isn't `sorted()` after `unordered()` simply "restoring the original order"? Because it establishes an order based on a comparator rather than the initial encounter order.

## 15. Official reference documentation (still-applicable APIs)

- [Oracle Java SE 25 — `java.util.stream`, Ordering section](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): ordered/unordered sources, parallel stream efficiency, non-interference rules, and collector concurrency.
- [Oracle Java SE 25 — `BaseStream.unordered()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html): contract returning a stream without encounter order.
- [Oracle Java SE 25 — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `distinct`, `limit`, `skip`, `findFirst`, `findAny`, `forEach`, `forEachOrdered`, and performance notes.
- [Oracle Java SE 25 — `Collectors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `groupingBy`, `groupingByConcurrent`, `toList`, `toSet`, and collector characteristics.
- [OpenJDK — JMH](https://github.com/openjdk/jmh): Java Microbenchmark Harness for controlled performance comparisons.

**Core takeaway:** `unordered()` **permits the program not to preserve encounter order**, not "randomize data" or "always run faster". Use it only when **any result selected/traversed in a different order still satisfies the problem**, especially before order-preserving costly operations like parallel `distinct`, `limit`, and `skip`. When "first", "order", "latest", "sorted", or "pagination" is part of the requirement, never drop that constraint.
