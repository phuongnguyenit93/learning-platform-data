# `Collectors.toUnmodifiableSet` and Unordered Behavior (Java 10+)

## 1. The Core Problem

When a data stream (*Stream*) contains elements, `Collectors.toUnmodifiableSet()` gathers them into an **unmodifiable `Set`**, removing duplicate elements under the `equals` relation. This collector was introduced in **Java 10** and remains a current API in modern Java.

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Binh", "An", "Chi");
Set<String> uniqueNames =
        names.stream().collect(Collectors.toUnmodifiableSet());

// uniqueNames.size() == 3
// uniqueNames contains An, Binh, Chi; iteration order is not promised.
```

These are illustrative statements that belong inside a suitable Java method. Remember these rules together:

1. **Unmodifiable result:** you cannot add, remove, or replace elements through the returned `Set`.
2. **No `null` elements:** the collector rejects `null` with `NullPointerException`.
3. **Automatic deduplication by `equals`:** each group of elements considered equal contributes at most one element.
4. **No ordering guarantee:** the collector is specified as **`UNORDERED`** and the result makes no promise on iteration or printing order.

**“Unordered” does not mean “randomized on every call”, nor does it mean data is lost.** It means the program **must not rely on any particular order** such as input order, insertion order, natural order, or an order observed on a specific JDK version.

## 2. Usage with Stream

Signature of the collector factory:

```java
public static <T> Collector<T, ?, Set<T>> toUnmodifiableSet()
```

This is a **signature in the `java.util.stream.Collectors` API**, not an application-written method. The `collect` method uses the collector to accumulate elements in the pipeline:

```java
var result = List.of(3, 1, 2, 3, 2)
        .stream()
        .collect(Collectors.toUnmodifiableSet());

// Static type of result: Set<Integer>
// Elements by value: 1, 2, 3
```

If you want to filter/transform before collecting:

```java
var tokens = List.of("  JAVA  ", "API", "java", "stream");

var normalized = tokens.stream()
        .map(String::trim)
        .map(String::toLowerCase)
        .collect(Collectors.toUnmodifiableSet());

// Values: "java", "api", "stream"
// Do not assume they will be iterated in appearance order.
```

In this pipeline, the `map` steps determine the output content; the collector handles deduplication and creates an unmodifiable result. Using `var` only infers the expression's `Set<String>` type and **does not alter** the collector's contract.

## 3. What Does `UNORDERED` Actually Mean?

The Javadoc states that `Collectors.toUnmodifiableSet()` is an **unordered collector**. You can inspect the collector's characteristics:

```java
import java.util.stream.Collector;
import java.util.stream.Collectors;

boolean unordered = Collectors.toUnmodifiableSet()
        .characteristics()
        .contains(Collector.Characteristics.UNORDERED);
// unordered == true
```

The lines above illustrate code inside a method.

Distinguish three concepts:

- **Source encounter order:** a `List` passed to `stream()` has an element order matching the list, whereas many other data sources do not guarantee encounter order.
- **Collector `UNORDERED` characteristic:** the collection result is not constrained to a fixed encounter order. The collector may process and combine elements without preserving input order.
- **Iteration order of the resulting Set:** the order exposed by `iterator()`, a `for` loop, or `toString()`. `toUnmodifiableSet` **does not guarantee** this order.

Therefore, even when the source is sorted:

```java
var set = List.of("c", "a", "b")
        .stream()
        .sorted()
        .collect(Collectors.toUnmodifiableSet());

// You must not assert that set prints as [a, b, c].
```

The `sorted()` step only passes stream elements in sorted order during that pipeline stage. The final step collects into a Set with no guaranteed order, so `sorted()` cannot establish a lasting iteration order on the result.

**Note:** `UNORDERED` **does not mean** `CONCURRENT`, is not a promise that the collector processes data in parallel, and is not a requirement to call `parallelStream()`. It is characteristic metadata describing the collector's ordering constraint on the result.

## 4. Why Should You Not Print a Set Directly to Compare Output?

Example:

```java
var set = List.of("b", "a", "c")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

System.out.println(set);
```

Even though the set contains the exact three values, **there is no guarantee the printed string** will be `[a, b, c]`, `[b, a, c]`, or another permutation. Java Core Libraries documentation also notes that iteration order may be *randomized* across JVM runs for sets created by unmodifiable factories.

If you need **deterministic sorted output for testing or reporting**, sort **at output time**:

```java
var result = List.of("b", "a", "c")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

System.out.println(new java.util.TreeSet<>(result));
// [a, b, c] for String in natural order
```

Here `TreeSet` is used solely for **ordered display**; it does not make the original collector ordered. For element types without natural ordering, supply an appropriate `Comparator` or sort a separate `List` when displaying.

In unit tests:

- **Do:** `assertEquals(Set.of("a", "b"), result)`, because `Set.equals` compares **membership**.
- **Do not:** `assertEquals("[a, b]", result.toString())`, because `toString()` depends on an unguaranteed iteration order.

## 5. Deduplication: Keeping an Arbitrary Element in Equal Groups

A `Set` does not contain two elements considered duplicates under `equals`. The `Collectors.toUnmodifiableSet` Javadoc explicitly states: if the input has duplicate elements, the collector is free to preserve **an arbitrary element** from the duplicate group.

With common immutable values:

```java
var result = List.of("A", "B", "A", "C")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

// result.size() == 3
// result.contains("A"), "B", "C" are all true
```

For `String`, keeping either of two `"A"` values does not change content under `equals`. However, if business objects have:

- `equals` and `hashCode` based on `id`;
- while another attribute such as `displayName` differs between two instances sharing the same `id`,

then **you must not rely on the collector to pick the first, last, or newest record**. The result may keep an arbitrary representative of the equivalence group. If business logic must prefer the latest or first record, design an explicit selection/merge step—such as grouping by key with an intentional merger—before building the result set.

**Important:** do not equate `toUnmodifiableSet` with `Set.of(...)` regarding duplicate handling:

```java
var collected = List.of("A", "A")
        .stream()
        .collect(Collectors.toUnmodifiableSet()); // valid, 1 element

var copied = Set.copyOf(List.of("A", "A")); // valid, 1 element

// var direct = Set.of("A", "A"); // IllegalArgumentException at runtime
```

Passing duplicate arguments to `Set.of` throws `IllegalArgumentException`. By contrast, `toUnmodifiableSet` and `Set.copyOf` handle duplicates under their own contracts by keeping one representative element.

## 6. The `null` Rule: No Automatic Filtering

The `toUnmodifiableSet` factory **does not allow `null` elements**. It throws `NullPointerException` if the stream feeds `null` into the collector:

```java
var values = java.util.Arrays.asList("A", null, "B");

// The following throws NullPointerException when collecting:
// var result = values.stream().collect(Collectors.toUnmodifiableSet());
```

One approach when business rules permit **dropping null values**:

```java
var safe = java.util.Arrays.asList("A", null, "B")
        .stream()
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.toUnmodifiableSet());

// safe contains "A" and "B", no null
```

However, dropping `null` must be a **business decision**, not something done merely to dodge an exception if `null` carries meaning. If `null` must be stored, choose a different structure and contract (and evaluate why `null` is a valid element).

`Collectors.toSet()` is not an equivalent substitute guaranteeing `null` acceptance. The `toSet` Javadoc guarantees neither implementation, mutability, nor related properties. If an application needs a concrete `Set` with a specific `null` contract, specify the appropriate implementation explicitly.

## 7. Comparing Collectors and Other Set Creation Methods

| Approach | Primary Result | Iteration order guaranteed? | Unmodifiability guaranteed? |
| --- | --- | --- | --- |
| `stream.collect(Collectors.toUnmodifiableSet())` | Deduplicated Set, forbids `null` | **No; UNORDERED** | **Yes** |
| `stream.collect(Collectors.toSet())` | Deduplicated Set, concrete type not guaranteed | **No; UNORDERED** | **No guarantee** |
| `stream.collect(Collectors.toCollection(LinkedHashSet::new))` | Deduplicated `LinkedHashSet` | **Preserves insertion order**; for sequential ordered sources, reflects encounter order | **No**, result is modifiable |
| `stream.collect(Collectors.toUnmodifiableList())` | List keeping duplicate elements | **Yes**, following source encounter order if present | **Yes** |
| `Set.copyOf(collection)` | Unmodifiable Set, deduplicated, forbids `null` | **No** | **Yes** |
| `Set.of("A", "B")` | Unmodifiable Set, forbids `null`, **rejects duplicate arguments** | **No** | **Yes** |

**Specifically on `toSet()`:** even though a particular JDK often returns a mutable Set type, correct programs must not rely on it because the API documentation does not promise a concrete type or mutability. Use `toUnmodifiableSet()` when the goal is an **unmodifiable Set**, rather than relying on `toSet()`'s current behavior.

## 8. If Order Is Needed, Choose a Different Contract

### 8.1. Need Uniqueness While Preserving Encounter Order

If you want to remove duplicates **yet keep first-appearance order**, from a sequential ordered stream you can collect into a `LinkedHashSet`:

```java
var words = List.of("kiwi", "pear", "kiwi", "apple");

var ordered = words.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(ordered); // [kiwi, pear, apple]
```

This snippet requires importing `java.util.LinkedHashSet` and `java.util.stream.Collectors`. `LinkedHashSet` has insertion-order iteration; re-adding an existing `"kiwi"` does not move it to the end. Unlike `toUnmodifiableSet`, this result **is modifiable**.

If you need an **unmodifiable snapshot** that still keeps `LinkedHashSet` iteration order, copy into a private backing set and wrap it:

```java
var orderedSnapshot = Collections.unmodifiableSet(
        new LinkedHashSet<>(ordered));
```

With `ordered` as a `LinkedHashSet` and the backing copy unexposed, the result is an unmodifiable view over the fresh copy, keeping the backing `LinkedHashSet`'s iteration order. **Do not replace it with `Set.copyOf(ordered)` expecting order to remain**, because `Set.copyOf` does not guarantee iteration order.

### 8.2. Need Order and Still Keep Duplicates

When the goal is displaying all records in exact encounter order, use a `List`:

```java
var orderedList = words.stream()
        .collect(Collectors.toUnmodifiableList());

// [kiwi, pear, kiwi, apple]
```

`toUnmodifiableList` is the current collector since Java 10: the result is unmodifiable, preserves duplicates, and keeps encounter order if the source has one. Do not use a `Set` if the problem genuinely requires preserving each occurrence of a value.

### 8.3. Need a Sorted Order

If you want output in natural or comparator order, you can do:

```java
var set = words.stream().collect(Collectors.toUnmodifiableSet());
var sortedForDisplay = new java.util.TreeSet<>(set);
System.out.println(sortedForDisplay); // [apple, kiwi, pear]
```

`TreeSet` is modifiable by default and uses natural ordering or a comparator. If you need a read-only view, wrap the result separately:

```java
var orderedReadOnly = Collections.unmodifiableSortedSet(
        new java.util.TreeSet<>(set));
```

This is a design choice adding a sorting step and storing in an appropriate structure, not a built-in property of `Collectors.toUnmodifiableSet()`.

## 9. Semantics in Parallel Stream Processing

`toUnmodifiableSet` works with both sequential and parallel streams, yet remains an **unordered collector**. Do not treat parallel collection as a way to preserve insertion order:

```java
var unique = List.of("A", "B", "A", "C")
        .parallelStream()
        .collect(Collectors.toUnmodifiableSet());

// Set contains A, B, C; no guarantee on iteration order
```

An `UNORDERED` collector does not allow the programmer to assert which specific duplicate element is preserved. When objects are equal by `equals` yet differ in other fields, representative choice must not rely on stream order or thread partitioning.

A collector without the `CONCURRENT` characteristic can still be used in a parallel pipeline with appropriate accumulation/combining managed by the stream framework. **Do not infer that `UNORDERED` means multiple threads concurrently write into a single shared mutable Set.**

If business decisions depend on a specific order or specific representative, implement explicit selection/merge logic with clear constraints rather than relying on result iteration order.

## 10. Unmodifiable Set Does Not Mean Deeply Immutable

`toUnmodifiableSet` blocks operations that mutate the structure of the resulting set, yet **does not automatically deep-copy element objects**:

```java
var note = new StringBuilder("draft");
var set = java.util.stream.Stream.of(note)
        .collect(Collectors.toUnmodifiableSet());

note.append("-done");
System.out.println(set.iterator().next()); // draft-done
```

In this example there is only one element, so calling `iterator().next()` does not depend on iteration order across multiple values. The `StringBuilder` inside remains mutable.

More seriously, if an element's `equals` or `hashCode` depends on mutable fields and those fields change while the element sits inside a hash-based Set, `contains` lookups or uniqueness logic can behave inconsistently with the Set contract. **Do not mutate properties affecting `equals`/`hashCode` while an object is an element of a Set.**

Unmodifiable Sets from this factory family carry **value-based** semantics; do not use the Set instance's identity for multithreaded coordination via `synchronized`, nor rely on `==` to infer whether two Sets have the same values. Use `equals` to compare set elements and use a dedicated lock object when synchronization is needed.

## 11. Complete Java 17+ Example with Deterministic Output

Create the file `UnmodifiableSetOrderDemo.java`:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.TreeSet;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UnmodifiableSetOrderDemo {
    static void checkFailure(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=none");
        } catch (UnsupportedOperationException | NullPointerException ex) {
            System.out.println(name + "=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        var input = List.of("kiwi", "pear", "kiwi", "apple");
        var snapshot = input.stream()
                .collect(Collectors.toUnmodifiableSet());

        System.out.println("size=" + snapshot.size());
        System.out.println("sorted=" + new TreeSet<>(snapshot));
        System.out.println("hasKiwi=" + snapshot.contains("kiwi"));
        System.out.println("unorderedCollector="
                + Collectors.toUnmodifiableSet().characteristics()
                        .contains(Collector.Characteristics.UNORDERED));

        checkFailure("add", () -> snapshot.add("plum"));
        checkFailure("nullInput", () -> Stream.of("a", (String) null)
                .collect(Collectors.toUnmodifiableSet()));

        var ordered = input.stream()
                .collect(Collectors.toCollection(LinkedHashSet::new));
        System.out.println("ordered=" + ordered);

        var orderedSnapshot = Collections.unmodifiableSet(
                new LinkedHashSet<>(ordered));
        ordered.add("plum");
        System.out.println("orderedAfter=" + ordered);
        System.out.println("orderedSnapshot=" + orderedSnapshot);

        var list = input.stream()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("list=" + list);
    }
}
```

Run with Java 17 or later:

```bash
javac UnmodifiableSetOrderDemo.java
java UnmodifiableSetOrderDemo
```

Output:

```text
size=3
sorted=[apple, kiwi, pear]
hasKiwi=true
unorderedCollector=true
add=UnsupportedOperationException
nullInput=NullPointerException
ordered=[kiwi, pear, apple]
orderedAfter=[kiwi, pear, apple, plum]
orderedSnapshot=[kiwi, pear, apple]
list=[kiwi, pear, kiwi, apple]
```

**Why is the output deterministic?**

- `snapshot.size()` depends only on the number of distinct values, not iteration order.
- `new TreeSet<>(snapshot)` sorts the `String` elements before printing, avoiding any reliance on random/unguaranteed set ordering.
- `snapshot.contains("kiwi")` checks membership by value.
- The `UNORDERED` characteristic returns `true` per the collector contract.
- `snapshot.add(...)` and passing `null` to the collector produce `UnsupportedOperationException` and `NullPointerException`, respectively.
- `LinkedHashSet` in a sequential pipeline preserves input insertion order, while `orderedSnapshot` is a wrapper over a separate copy and thus does not change when `ordered.add("plum")` executes.
- `toUnmodifiableList` retains both repeated `"kiwi"` occurrences and encounter order, serving as the right alternative when order and occurrence counts both matter.

The program intentionally **does not print `snapshot` directly** so it does not imply a “canonical output” depending on an order not guaranteed by the Javadoc.

## 12. Common Mistakes

| Misconception | Why Is It Wrong? | How to Handle |
| --- | --- | --- |
| “The input Stream is ordered, so the Set is also ordered.” | The collector is `UNORDERED`; it promises no iteration order. | Use `LinkedHashSet` or List according to requirements. |
| “Calling `sorted()` before `toUnmodifiableSet()` gives a sorted Set.” | The resulting Set still does not guarantee iteration order. | Sort at output time or use an ordered collection. |
| “`toUnmodifiableSet()` keeps the first duplicate element.” | The collector only promises to keep **an arbitrary representative**. | If the representative matters, implement an explicit selection rule. |
| “`toUnmodifiableSet()` accepts `null` like some HashSets.” | The specification rejects `null`, throwing `NullPointerException`. | Validate/normalize data or change the contract. |
| “`toSet()` definitely returns a mutable `HashSet`.” | Javadoc guarantees neither implementation nor mutability. | Use `toCollection(HashSet::new)` or a specific factory when needed. |
| “`Set.copyOf(ordered)` preserves `LinkedHashSet`'s order.” | `Set.copyOf` does not guarantee iteration order. | Wrap a `LinkedHashSet` copy when both order and unmodifiability are needed. |
| “`Set.of("A", "A")` handles duplicates like the collector.” | `Set.of` rejects duplicate elements upon creation. | Use `toUnmodifiableSet` / `Set.copyOf` when deduplication is desired. |
| “Since the result is unmodifiable, elements inside are immutable.” | The factory only protects set structure, not deep copy. | Use immutable value objects. |
| “Output printed in order on my machine, so I can assert that string.” | One JDK's behavior does not create an API guarantee. | Compare sets with `Set.equals` or sort before printing. |

## 13. Self-Check

Given the following code snippet:

```java
var words = List.of("b", "a", "b", "c");
var set = words.stream().collect(Collectors.toUnmodifiableSet());
var list = words.stream().collect(Collectors.toUnmodifiableList());
var ordered = words.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
```

**Question 1:** What are `set.size()` and `list.size()`?

**Answer:** `set.size() == 3` because the duplicate `"b"` is removed. `list.size() == 4` because List preserves all occurrences.

**Question 2:** Is `set` guaranteed to iterate in the order `b, a, c`?

**Answer:** No. `toUnmodifiableSet` is an `UNORDERED` collector and the resulting Set promises no iteration order. Only `ordered` has insertion order `b, a, c` from the sequential List stream.

**Question 3:** What happens with `set.add("d")` and `ordered.add("d")`?

**Answer:** The first statement throws `UnsupportedOperationException` at runtime. The second succeeds because the result of `toCollection(LinkedHashSet::new)` is a mutable `LinkedHashSet`.

**Question 4:** If the input contains a `null`, how does `toUnmodifiableSet` handle it?

**Answer:** `NullPointerException`. Decide the null policy before collecting; do not expect the collector to silently skip `null`.

**Question 5:** If two objects are distinct instances yet equal by `equals`, which object does the collector keep?

**Answer:** It may keep any arbitrary object in the equal group; there is no guarantee to keep the first one. If the project requires a deterministic representative selection rule, express it with explicit logic.

## 14. Practical Application Checklist

Before using `Collectors.toUnmodifiableSet()`, confirm:

1. **Does business logic need a set of unique values without ordering?** If yes, this collector fits.
2. **Must the result be unmodifiable?** If yes, this provides the explicit guarantee that `Collectors.toSet()` does not promise.
3. **Can the source contain `null`?** If yes, check or handle according to business rules before collecting.
4. **Can there be objects that are `equals` yet differ in auxiliary fields?** If yes, decide whether an arbitrary representative is acceptable or a merge rule is required.
5. **Are stable outputs/tests required?** Do not assert `toString()`; compare Sets by value or sort separately.
6. **Is appearance order part of the API contract?** If yes, choose `LinkedHashSet` with an ordered source or use a List.
7. **Are elements mutable?** Consider mutations affecting `equals`/`hashCode` and the need for a deeply immutable snapshot.
8. **Is there a parallel pipeline?** Do not depend on encounter position or representative choice order during collection.
9. **Is the result used as an identity-based key?** If so, separate keys from value-based collections.

## Conclusion

`Collectors.toUnmodifiableSet()` is the Java 10+ collector for turning a stream into an **unmodifiable, `null`-free, deduplicated Set with no guaranteed order**. The **`UNORDERED`** characteristic states that input ordering is not part of the collection contract.

When you need **appearance order**, use a collector for `LinkedHashSet`; when you need to **keep duplicates**, use `toUnmodifiableList`; when you only need **unique values and an unmodifiable result**, `toUnmodifiableSet` is the direct choice.

## Official Documentation and Further Reading

- [Java SE 26 — `Collectors.toUnmodifiableSet()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()): `UNORDERED` collector, rejects null, retains an arbitrary element among equal elements, available since Java 10.
- [Java SE 26 — `Collector.Characteristics`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html): meanings of `UNORDERED`, `CONCURRENT`, and `IDENTITY_FINISH`.
- [Java SE 26 — `Set`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html): deduplication contract, `equals`, iterators, and unmodifiable sets.
- [Java SE 26 — `Collectors.toCollection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toCollection(java.util.function.Supplier)): choosing a specific implementation such as `LinkedHashSet`.
- [Oracle Java SE 26 Core Libraries — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html): comparing collectors and noting unguaranteed iteration order.