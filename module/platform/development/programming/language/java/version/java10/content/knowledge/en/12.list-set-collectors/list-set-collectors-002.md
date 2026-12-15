# Encounter Order and Result List Ordering with Collectors in Java

*Topic: Java 10 — List and Set Collectors. The content uses Stream, Collector, List, and Set rules supported on Java 17+ and modern JDKs. Examples using `var` preserve Java's static type system.*

## 1. The Problem: What Does “Preserving Order” Actually Mean?

When collecting data from a `Stream` into a `List` or `Set`, there are two easily confused questions:

1. **Does the input Stream have an encounter order?**
2. **Does the collector produce a result in that order?**

For example, when the source is a list:

~~~java
var source = List.of("pear", "apple", "pear", "banana");
~~~

When traversing `source.stream()` in encounter order, the values are:

~~~text
pear -> apple -> pear -> banana
~~~

If you simply convert to uppercase and collect into a list using an order-preserving collector, the result must be:

~~~text
[PEAR, APPLE, PEAR, BANANA]
~~~

Here, the two original `"pear"` elements **still appear twice**, because `List` accepts duplicate elements. “Preserving order” is not synonymous with “removing duplicates”; those are two independent requirements.

Conversely, if the input variable is a `HashSet` or `Set.of(...)`, the API **does not guarantee a meaningful, stable encounter order** for display purposes. Collecting into a `List` does not recover an “original order” that does not exist in the source contract.

**Core principle:** A collector cannot preserve an encounter order that upstream does not guarantee; when upstream has an encounter order, **list collectors guaranteed to follow encounter order** maintain it, unless the pipeline has intentionally altered or dropped that constraint.

## 2. Encounter Order Is a Property of the Source and Pipeline

Encounter order is the logical order in which elements are fed through an **ordered** stream. It is not synonymous with the wall-clock timing at which tasks actually execute on threads.

Some common sources:

| Source | Reliable encounter order? | Meaning |
| --- | --- | --- |
| `List.of("A","B","C").stream()` | Yes | Positional order of the `List` |
| `ArrayList.stream()` | Yes | By list index |
| `Arrays.stream(array)` | Yes | By array index order |
| `Stream.of("A","B","C")` | Yes | By argument order |
| `LinkedHashSet.stream()` | Yes | By the iteration order guaranteed by this set, typically insertion order |
| `TreeSet.stream()` | Yes | By the sorted order of `TreeSet` |
| `HashSet.stream()` | Not guaranteed | Iteration order depends on implementation and state |
| `Set.of(...).stream()` | Not guaranteed | Do not rely on argument order when printing/iterating |
| `HashMap.keySet().stream()` | Not guaranteed | Key order is unspecified by the `HashMap` contract |
| `Stream.generate(supplier)` | Not guaranteed to be ordered | Created stream has no encounter order by contract |

A `Set` source is not always unordered: `LinkedHashSet` and `TreeSet` guarantee an iteration order, whereas `HashSet` does not. Therefore, seeing only the `Set` interface name is not enough to draw a conclusion. Check the **source structure's contract** and intermediate operations.

Example:

~~~java
var data = List.of("C", "A", "B");
var kept = data.stream().toList();       // [C, A, B]
var sorted = data.stream().sorted().toList(); // [A, B, C]
~~~

`sorted()` **established a new order** according to `String`'s natural ordering, rather than keeping the source order. Then `toList()` preserves the order determined by the pipeline after `sorted()`.

### A Note on `Set.of` and `HashSet`

Do not write the following test:

~~~java
var names = Set.of("An", "Binh", "Chi");
var list = names.stream().toList();
// Wrong if the test requires list.equals(List.of("An", "Binh", "Chi")).
~~~

The same machine might happen to print that exact order many times, but that is not an API guarantee. To get a predictable order, **sort** or start from an ordered source.

## 3. What Do Different Ways of Collecting into a `List` Guarantee?

### 3.1. `Collectors.toList()`

~~~java
var names = List.of("B", "A", "B", "C");
var result = names.stream().collect(Collectors.toList());
// result: [B, A, B, C]
~~~

For a stream **with encounter order**, the `toList()` collector gathers elements in that order without automatically filtering duplicates. If upstream contains repeated elements, the result still contains them.

**Important:** `Collectors.toList()` **does not guarantee** the concrete implementation class, mutability, serializability, or thread-safety of the resulting `List`. On common JDKs you may observe a mutable list, but you should not write APIs or tests that depend on that.

To be certain you get a mutable `ArrayList`, use:

~~~java
var mutable = names.stream()
        .collect(Collectors.toCollection(ArrayList::new));
mutable.add("D"); // Valid: result is an ArrayList
~~~

If your goal is an unmodifiable list, see `Stream.toList()` and `Collectors.toUnmodifiableList()` below.

### 3.2. `Collectors.toUnmodifiableList()` — Since Java 10

~~~java
var result = names.stream()
        .collect(Collectors.toUnmodifiableList());
// Order preserved per encounter order: [B, A, B, C]
// result.add("D"); // UnsupportedOperationException
~~~

This collector produces an unmodifiable `List` whose elements follow encounter order when the source is ordered. It **rejects `null` elements**: if the stream emits a null value, collecting throws `NullPointerException`.

This is one of the modern collection APIs introduced in Java 10 and still used in current JDKs.

### 3.3. `Stream.toList()` — Since Java 16

~~~java
var result = names.stream().toList();
// Order preserved per encounter order: [B, A, B, C]
// result.add("D"); // UnsupportedOperationException
~~~

`Stream.toList()` returns an **unmodifiable** `List`. When the stream has an encounter order, the result contains elements in that order. There is no guarantee about the concrete implementation class of the list.

Practical difference:

~~~java
var containsNull = Stream.<String>of("A", null).toList();
// Valid; the result contains a null element.

// This line throws NullPointerException:
var noNulls = Stream.<String>of("A", null)
        .collect(Collectors.toUnmodifiableList());
~~~

Both can produce an unmodifiable list, but their **null policies differ**. This lesson focuses on ordering, yet when choosing an API you must also consider the null contract.

### 3.4. `Collectors.toCollection(ArrayList::new)`

~~~java
var collected = names.stream()
        .collect(Collectors.toCollection(ArrayList::new));
// Is an ArrayList with elements in encounter order.
collected.add("D");
~~~

This lets you specify the **supplier** that creates the collection, making it appropriate when you need a concrete type and mutability. With a source having encounter order and an `ArrayList` result structure, elements are added in that exact order.

Do not assume `Collectors.toList()` always creates an `ArrayList` as a substitute for writing this; state your intent explicitly with `toCollection(ArrayList::new)`.

### 3.5. `List.copyOf` After Collecting

~~~java
var mutable = names.stream()
        .collect(Collectors.toCollection(ArrayList::new));
var published = List.copyOf(mutable);
mutable.add("D");
// published still contains [B, A, B, C].
~~~

`List.copyOf` preserves the iteration order of the copied collection, creates an unmodifiable result, and does not reflect later structural changes or element replacements in the source. It **rejects null elements**. Do not rely on result identity: `copyOf` may reuse an eligible unmodifiable source.

## 4. Comparison Table of List and Set Collection Methods

| API | Result type | Preserves encounter order when upstream is ordered? | Modifiable? |
| --- | --- | --- | --- |
| `collect(Collectors.toList())` | `List<T>` | **Yes** | Not guaranteed by API |
| `collect(Collectors.toUnmodifiableList())` | `List<T>` | **Yes** | No |
| `stream.toList()` | `List<T>` | **Yes** | No |
| `collect(Collectors.toCollection(ArrayList::new))` | `ArrayList<T>` | **Yes** | Yes |
| `collect(Collectors.toSet())` | `Set<T>` | **Iteration order not guaranteed** | Not guaranteed by API |
| `collect(Collectors.toUnmodifiableSet())` | `Set<T>` | **Iteration order not guaranteed** | No |
| `collect(Collectors.toCollection(LinkedHashSet::new))` | `LinkedHashSet<T>` | **Yes**, in first-appearance order of distinct values | Yes |
| `Set.copyOf(collection)` | `Set<T>` | **Iteration order not guaranteed** | No |
| `Collections.unmodifiableSet(new LinkedHashSet<>(source))` | Read-only view of `LinkedHashSet` | **Yes**, if backing set is properly maintained | Not through wrapper |

The columns in the table represent **API guarantees**, not an accidental snapshot of a particular JDK version. For a stream **without encounter order**, even a list collector cannot promise to reconstruct a source sequence that was never defined.

If you need an ordered, unmodifiable result, `Stream.toList()` or `Collectors.toUnmodifiableList()` is usually clearer. When you need to deduplicate **and** preserve first-appearance order, see the `LinkedHashSet` section.

## 5. `List` Preserves Order and Allows Duplicates; `Set` Represents Uniqueness

Given data:

~~~java
var source = List.of("A", "B", "A", "C");
~~~

Result when collecting into a list:

~~~java
var list = source.stream().toList(); // [A, B, A, C]
~~~

Repeated values are kept. However:

~~~java
var set = source.stream().collect(Collectors.toSet());
System.out.println(set.size()); // 3
// Iteration/printing order is not guaranteed.
~~~

A `Set` holds only one representative element for each distinct value according to `equals`. `Collectors.toSet()` is specified as an **unordered collector**, so you must not rely on the result order, even when upstream comes from an ordered `List`.

**Common trap:** `Set.copyOf(source)` also produces an unmodifiable set, yet **does not guarantee order**. Do not use `Set.copyOf` to “freeze the order” of a list.

When you need a list of **unique values in first-appearance order**, there are two common approaches:

~~~java
var uniqueList = source.stream().distinct().toList();
// [A, B, C] for an ordered stream.

var uniqueSet = source.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
// LinkedHashSet iterates in order A, B, C.
~~~

Differences:

- `uniqueList` is an unmodifiable `List` on Java 16+ with encounter order after `distinct()`.
- `uniqueSet` is a **mutable** `LinkedHashSet` with deterministic iteration order matching insertion order.
- `distinct()` on a stream **with encounter order** guarantees preserving the first element in each equal group (*stable for ordered streams*).
- If the stream has no encounter order, choosing a representative or ordering among values does not need to reflect first occurrence in any particular source order.

## 6. `LinkedHashSet` — When You Need Both a Set and Order

`LinkedHashSet` maintains a predictable iteration order (normally insertion order); re-adding an element already present neither creates a second element nor changes its original insertion position during normal insertions.

~~~java
var names = List.of("pear", "apple", "pear", "banana");

var set = names.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(new ArrayList<>(set)); // [pear, apple, banana]
~~~

This is a clear approach when the goal is a **set of unique values** while users also expect the first-appearance order from the input list.

If you want to **prevent callers from modifying** that set, you can create a fresh private backing set and publish only the wrapper:

~~~java
var ordered = new LinkedHashSet<>(names);
Set<String> readOnlyOrdered = Collections.unmodifiableSet(ordered);
~~~

In the code above, `readOnlyOrdered` cannot be mutated through the wrapper API and iterates in the underlying `LinkedHashSet`'s order. Yet `ordered` is still a mutable variable: if someone holds a reference and mutates it, the wrapper **will reflect** those changes. For a stable read-only API, construct the backing set privately in a confined scope and do not leak any mutable reference.

A helper method encapsulating this pattern:

~~~java
static <T> Set<T> orderedReadOnlySet(Collection<? extends T> input) {
    return Collections.unmodifiableSet(new LinkedHashSet<>(input));
}
~~~

This is an illustrative method placed inside a class importing `Set`, `Collection`, `Collections`, `LinkedHashSet`. It creates a new backing set and returns only the wrapper, so callers have no direct mutable reference. Do not claim this is “deeply immutable”: elements themselves may be mutable, and the method needs a clear null contract. If the input contains null, `LinkedHashSet` can store null; unlike `Set.copyOf`, which rejects null.

**If the output is essentially a list for display,** there is no need to force it into a `Set`: `stream.distinct().toList()` is often simpler.

## 7. `sorted()` Changes Order According to a New Criterion

`sorted()` establishes an encounter order based on a comparator or natural ordering, even if upstream had no defined order:

~~~java
var names = List.of("pear", "apple", "pear", "banana");
var alphabetically = names.stream().sorted().toList();
// [apple, banana, pear, pear]
~~~

When multiple elements compare equal under the comparator, `sorted()` is guaranteed to be **stable** for an **ordered** stream: elements considered equal by the comparator retain their original relative order. For an unordered stream, relative stability among equal elements **is not guaranteed**.

Object list example:

~~~java
record Item(String code, int priority) { }

var source = List.of(
        new Item("B", 2),
        new Item("A", 1),
        new Item("C", 2));

var sorted = source.stream()
        .sorted(Comparator.comparingInt(Item::priority))
        .toList();

// Because the stream is ordered and sorted is stable:
// Items with priority=2 remain in order B then C.
~~~

This snippet belongs inside a class/method with `List` and `Comparator` imported; it is not a standalone Java file. In real applications, when you need a completely deterministic order even for elements tying on the primary key, add a tie-breaker:

~~~java
var sorted = source.stream()
        .sorted(Comparator.comparingInt(Item::priority)
                .thenComparing(Item::code))
        .toList();
~~~

Then the order does not rely on relative stability for a comparator examining only `priority`. `sorted()` carries sorting overhead; do not blindly insert it just to mask the issue of a source lacking encounter order.

## 8. `distinct()` and the Meaning of “First Occurrence”

With a stream from a `List`:

~~~java
var names = List.of("B", "A", "B", "C", "A");
var unique = names.stream().distinct().toList();
// [B, A, C]
~~~

`distinct()` relies on `Object.equals`. Since upstream is ordered, it keeps the **first** representative of each duplicate value. If changed to:

~~~java
var unique = names.parallelStream()
        .distinct()
        .toList();
~~~

then for a source with encounter order, the result must still preserve first-occurrence order. Parallel execution can be more complex or expensive when stability must be maintained.

Conversely:

~~~java
var unique = names.parallelStream()
        .unordered()
        .distinct()
        .toList();
~~~

`unordered()` **removes the encounter order constraint**. You must no longer expect the retained duplicate representative and result order to be “first in the list”. A specific run may happen to produce the same output; that is not a guarantee.

If business logic requires “taking the first record in input order” to decide precedence, do not use `unordered()` before `distinct()`.

## 9. Parallel Does Not Mean Result List Order Is Scrambled

A common misconception is that `parallelStream()` always returns results in a jumbled order. For an ordered stream, that is **false** for terminal operations guaranteed to preserve encounter order:

~~~java
var names = List.of("B", "A", "C");

var sequential = names.stream()
        .map(String::toLowerCase)
        .toList();

var parallel = names.parallelStream()
        .map(String::toLowerCase)
        .toList();

// Both are [b, a, c].
~~~

Although calls to `map` may execute on different threads and **out of chronological order**, `Stream.toList()` reconstructs the encounter order for an ordered stream's result.

The same applies to `collect(Collectors.toList())` and `collect(Collectors.toUnmodifiableList())` when upstream is ordered, provided the pipeline does not intentionally drop that constraint.

### 9.1. `forEach` Differs from `forEachOrdered`

~~~java
var names = List.of("A", "B", "C", "D");

// Do not rely on printing order when running in parallel:
names.parallelStream().forEach(System.out::println);

// Guaranteed to perform the action in encounter order:
names.parallelStream().forEachOrdered(System.out::println);
~~~

`forEachOrdered` ensures the action is executed in the stream's encounter order if one exists. It does not invent an order for an inherently unordered stream; and because it must preserve order, it can sacrifice some parallelism benefits. This is a **side-effecting terminal operation**, not a collector returning a `List`.

Do not use `peek` behavior or log line order from a parallel pipeline as evidence that the final list lost its order: those are two different observations.

### 9.2. When Is `unordered()` Useful?

If business logic **does not care about order**, allowing an unordered pipeline can sometimes enable optimizations, especially with certain stateful parallel operations. Only use it when business requirements genuinely do not require ordering.

For instance, if the goal is membership testing, a set of values may fit better than a display list. Conversely, for data requiring ranking order, action step order, or chronological order, **do not** drop encounter order just hoping for a speedup.

## 10. Complete Java 17+ Program with Deterministic Output

The following snippet verifies differences among lists, sets, a `LinkedHashSet` source, duplicate handling, `sorted()`, and an ordered parallel stream. Parts lacking an ordering guarantee such as `Collectors.toSet()` print only **size**, avoiding sample output based on accidental order.

~~~java
// File: EncounterOrderCollectorsDemo.java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collectors;

public class EncounterOrderCollectorsDemo {
    public static void main(String[] args) {
        var input = List.of("pear", "apple", "pear", "banana");

        var collected = input.stream()
                .map(String::toUpperCase)
                .collect(Collectors.toList());
        var unmodifiable = input.stream()
                .map(String::toUpperCase)
                .collect(Collectors.toUnmodifiableList());
        var streamList = input.stream()
                .map(String::toUpperCase)
                .toList();

        var distinct = input.stream().distinct().toList();
        var sorted = input.stream().sorted().toList();
        var parallel = input.parallelStream()
                .map(String::toUpperCase).toList();

        var linkedSet = input.stream()
                .collect(Collectors.toCollection(LinkedHashSet::new));
        var plainSet = input.stream().collect(Collectors.toSet());

        var linkedInput = new LinkedHashSet<>(input);
        var linkedList = linkedInput.stream().toList();

        var explicitlyMutable = input.stream()
                .collect(Collectors.toCollection(ArrayList::new));
        explicitlyMutable.add("kiwi");

        var orderedSideEffects = new StringJoiner(",");
        input.parallelStream().forEachOrdered(orderedSideEffects::add);

        System.out.println("input = " + input);
        System.out.println("Collectors.toList = " + collected);
        System.out.println("toUnmodifiableList = " + unmodifiable);
        System.out.println("Stream.toList = " + streamList);
        System.out.println("distinct = " + distinct);
        System.out.println("sorted = " + sorted);
        System.out.println("parallel toList = " + parallel);
        System.out.println("LinkedHashSet order = " + new ArrayList<>(linkedSet));
        System.out.println("toSet size = " + plainSet.size());
        System.out.println("LinkedHashSet source = " + linkedList);
        System.out.println("mutable last = "
                + explicitlyMutable.get(explicitlyMutable.size() - 1));
        System.out.println("forEachOrdered = " + orderedSideEffects);

        try {
            streamList.add("MELON");
            System.out.println("Stream.toList blocks add = false");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Stream.toList blocks add = true");
        }
    }
}
~~~

Save as `EncounterOrderCollectorsDemo.java`, compile and run with JDK 17+:

~~~bash
javac --release 17 EncounterOrderCollectorsDemo.java
java EncounterOrderCollectorsDemo
~~~

Verified stdout:

~~~text
input = [pear, apple, pear, banana]
Collectors.toList = [PEAR, APPLE, PEAR, BANANA]
toUnmodifiableList = [PEAR, APPLE, PEAR, BANANA]
Stream.toList = [PEAR, APPLE, PEAR, BANANA]
distinct = [pear, apple, banana]
sorted = [apple, banana, pear, pear]
parallel toList = [PEAR, APPLE, PEAR, BANANA]
LinkedHashSet order = [pear, apple, banana]
toSet size = 3
LinkedHashSet source = [pear, apple, banana]
mutable last = kiwi
forEachOrdered = pear,apple,pear,banana
Stream.toList blocks add = true
~~~

Explanation:

1. All three list collection methods — `Collectors.toList()`, `Collectors.toUnmodifiableList()`, and `Stream.toList()` — preserve the encounter order of the `List` source and the `map` step.
2. `distinct()` removes the repeated `pear` entry, keeping first-appearance order; `sorted()` sorts strings in natural order.
3. `parallelStream().map(...).toList()` still returns a list in encounter order, even though computation may run in parallel.
4. `toCollection(LinkedHashSet::new)` yields a set with first-appearance iteration order; the program converts the set to an `ArrayList` before printing for clarity.
5. `Collectors.toSet()` makes no order guarantee; therefore only the size 3 is printed, without relying on the set's `toString()`.
6. `LinkedHashSet` is an ordered source; `linkedInput.stream().toList()` preserves that deterministic iteration order.
7. `toCollection(ArrayList::new)` returns a mutable list, so adding `kiwi` succeeds.
8. `forEachOrdered` on the parallel stream preserves action order matching the source and builds `pear,apple,pear,banana`. The simple example uses `StringJoiner` for illustration; in real systems, prefer side-effect-free transformations when working in parallel.
9. `Stream.toList()` returns an unmodifiable list, so `add` is blocked.

## 11. Real-World Scenarios and How to Choose

### 11.1. Product List in Search Ranking Order

If a search API returns a ranked `List<Product>`, transforming it for display usually must preserve order:

~~~java
// Illustrative code when Product has a title() method and items is already declared.
var titles = items.stream()
        .map(Product::title)
        .toList();
~~~

The result remains in `items` order if upstream has an encounter order. **Do not switch to `toSet()`**, because it loses order and can collapse identical titles; that would be a business-logic change.

### 11.2. Attendee List by First Appearance

~~~java
var attendees = List.of("An", "Bình", "An", "Chi");
var uniqueAttendees = attendees.stream()
        .distinct()
        .toList(); // [An, Bình, Chi]
~~~

If you need to display people in first-appearance order, `distinct().toList()` expresses intent very clearly. If you need a unique set that allows later additions/removals, `toCollection(LinkedHashSet::new)` may be suitable.

### 11.3. List from an Unordered Lookup Result

Suppose data comes from `HashMap.values()` or a `HashSet`. If you need deterministic output, sort it:

~~~java
var values = new HashSet<>(List.of("B", "A", "C"));
var display = values.stream()
        .sorted()
        .toList(); // [A, B, C]
~~~

Do not create `List.copyOf(values)` and assume the order is the order the user originally entered. Creating a list freezes the order of **one specific traversal**, but that order is not a business rule to rely upon.

### 11.4. A Mutable Result for Further Processing

~~~java
var mutable = input.stream()
        .filter(s -> !s.isBlank())
        .collect(Collectors.toCollection(ArrayList::new));

mutable.add("new");
~~~

Here choosing `ArrayList` and mutability is an **explicit** decision, rather than accidentally expecting `Collectors.toList()` to always return a mutable list.

### 11.5. An Unmodifiable Published List

~~~java
var published = input.stream()
        .map(String::strip)
        .collect(Collectors.toUnmodifiableList());
~~~

If input can contain null, `String::strip` cannot handle null and will throw an exception when the mapper runs. Define your null policy at the data boundary rather than relying solely on the collector. `Collectors.toUnmodifiableList` also rejects null itself if a null element reaches the collector.

### 11.6. A Set of Codes Without Ordering Requirements

~~~java
var allowedCodes = source.stream()
        .collect(Collectors.toUnmodifiableSet());
~~~

This makes sense when the goal is unique, unmodifiable codes **with no ordering requirement**. If another place uses the result to display in priority order, a separate sorting structure or criterion is needed.

## 12. Ordering Pitfalls in Long Pipelines

### 12.1. Encounter Order Is Not the Execution Order of Every Callback

~~~java
var result = items.parallelStream()
        .map(item -> transform(item))
        .toList();
~~~

With an ordered source, the final list still has encounter order. However, `transform` can execute on different threads and in a chronological order different from the list element order. Thus **avoid relying on side effects** inside `map` to write sequence numbers to a database, generate business sequence numbers, or update shared variables without synchronization.

If you need stable sequence numbers, use source indices or create index/value pairs in a way with explicit ordering constraints; do not use “when the callback ran”.

### 12.2. `limit` and `skip` on Unordered Streams

With an ordered stream:

~~~java
var names = List.of("A", "B", "C", "D");
var firstTwo = names.stream().limit(2).toList(); // [A, B]
var afterTwo = names.stream().skip(2).toList();  // [C, D]
~~~

With an unordered stream, “the first two elements” does not have the same fixed meaning: `limit(2)` is allowed to pick any two eligible elements per pipeline guarantees. Do not use `unordered()` if processing rules require “first by time/priority”.

### 12.3. `sorted()` Is Not a Cure-All

`sorted()` establishes a clear order via a comparator, but if you need an order **derived from business context** such as “which item was selected first”, alphabetical sorting will **change the meaning**. You must identify the real requirement: preserve source order, or establish a new order.

If you want deterministic output regardless of a `HashSet` source, sort by a deterministic key. When multiple elements have equal sort keys, add an appropriate tie-breaker so observed output never depends on an unguaranteed input order.

### 12.4. Do Not Confuse Map Order with List Order

`Collectors.groupingBy(...)` typically returns a `Map`, and the API should not be assumed to guarantee key iteration order unless a map supplier is specified. `groupingByConcurrent` also has different execution characteristics. Do not treat `Map` print order as evidence of the order of value `List`s. If the problem involves ordered result lists, trace from the **stream source to the list collector** at each level.

## 13. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| “`Collectors.toList()` always returns an `ArrayList`.” | There is no guarantee regarding implementation or mutability. |
| “A `List` collected from a stream always has the same order as the input list.” | Only when upstream has an encounter order and the pipeline/collector preserves it. |
| “`Collectors.toSet()` preserves a List source's order.” | No guarantee; this collector is unordered. |
| “`Set.copyOf(list)` freezes insertion order.” | No; it creates an unmodifiable set with no iteration order guarantee. |
| “`LinkedHashSet` discards all order information.” | No; it has a deterministic iteration order, typically insertion order. |
| “`parallelStream()` definitely scrambles `toList()` results.” | Not if upstream has an encounter order and an order-preserving terminal operation is used. |
| “When the final list is in order, the `map` callback also ran sequentially in order.” | No; computation order and result order are two separate things. |
| “`forEach` and `forEachOrdered` behave the same on a parallel stream.” | `forEachOrdered` maintains encounter order for the action when the stream is ordered. |
| “`unordered()` is a random shuffle function.” | No; it only drops the ordering constraint and does not promise a different order. |
| “`sorted()` always preserves source order.” | No; it establishes order by comparator/natural ordering. |
| “`distinct()` always keeps the first-occurring object regardless of upstream.” | Stability is guaranteed only for ordered streams. |
| “`Stream.toList()` and `Collectors.toUnmodifiableList()` handle null identically.” | No; `toUnmodifiableList` rejects null, whereas `Stream.toList` does not prohibit null. |
| “An unmodifiable collection makes all elements inside immutable.” | No; element mutability is a separate concern. |

## 14. Exercises with Answers

### Exercise 1 — Preserving Order and Duplicates

~~~java
var input = List.of("C", "A", "C", "B");
var result = input.stream()
        .collect(Collectors.toUnmodifiableList());
~~~

**Question:** What is `result`?

**Answer:** `[C, A, C, B]`. The ordered stream preserves order; the list collector does not deduplicate; the result is unmodifiable.

### Exercise 2 — Source Without Order Guarantee

~~~java
var input = new HashSet<>(List.of("C", "A", "B"));
var result = input.stream().toList();
~~~

**Question:** Can you assert `result.equals(List.of("C","A","B"))`?

**Answer:** No. `HashSet` does not guarantee an encounter order; you must use `sorted()` or an ordered source if a specific order rule is needed.

### Exercise 3 — Keeping First-Appearance Order While Deduplicating

~~~java
var input = List.of("B", "A", "B", "C", "A");
~~~

**Task:** Create an unmodifiable list in order `[B, A, C]`.

**Answer:**

~~~java
var result = input.stream().distinct().toList();
~~~

The source is an ordered `List`, so `distinct` is stable by first encounter.

### Exercise 4 — Why You Cannot Rely on `toSet()` for Display

~~~java
var result = List.of("B", "A", "C").stream()
        .collect(Collectors.toSet());
~~~

**Answer:** `Collectors.toSet()` guarantees neither a concrete type nor an iteration order. Sets are suited for uniqueness/membership, not display list ordering.

### Exercise 5 — Needing a Set with First-Appearance Order

**Answer:**

~~~java
var orderedSet = input.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
~~~

It is a mutable `LinkedHashSet`. If you only need a list for UI display, consider `input.stream().distinct().toList()` instead of a set.

### Exercise 6 — Parallel Execution

~~~java
var data = List.of(3, 1, 2);
var result = data.parallelStream().map(n -> n * 2).toList();
~~~

**Answer:** `[6, 2, 4]`. Despite parallel execution, the source has an encounter order and `toList()` preserves it. Do not infer that the multiplications executed chronologically in 3, 1, 2 order.

### Exercise 7 — `unordered()`

~~~java
var result = List.of("B", "A", "B")
        .parallelStream()
        .unordered()
        .distinct()
        .toList();
~~~

**Question:** Can you require the result to always be `[B, A]`?

**Answer:** No. `unordered()` removes the encounter order constraint; the result does not have to follow first-appearance order. One run yielding `[B, A]` is not a contract.

### Exercise 8 — Changing Sorting Policy

~~~java
var source = List.of("pear", "apple", "banana");
var output = source.stream().sorted().toList();
~~~

**Answer:** `[apple, banana, pear]`. `sorted()` intentionally replaces the source order; if input order must be kept, do not use `sorted()`.

### Exercise 9 — Needing to Modify the Result List

**Question:** Should you choose `Collectors.toList()` or something else if the caller definitely needs `add`?

**Answer:**

~~~java
var result = source.stream()
        .collect(Collectors.toCollection(ArrayList::new));
result.add("new");
~~~

`toCollection(ArrayList::new)` explicitly creates a mutable `ArrayList`. Do not rely on the unguaranteed mutability of `Collectors.toList()`.

### Exercise 10 — How Two Unmodifiable Collection Approaches Differ on Null

~~~java
var x = Stream.<String>of("A", null).toList();
var y = Stream.<String>of("A", null)
        .collect(Collectors.toUnmodifiableList());
~~~

**Answer:** `x` holds two elements in an unmodifiable list, including one `null`; creating `y` throws `NullPointerException`. This difference is independent of encounter order preservation.

## 15. Checklist When Designing Collection-Gathering Code

- **Is the source ordered?** Identify whether it is a `List`, array, `LinkedHashSet`, `TreeSet`, or `HashSet/Set.of`.
- **What order should the output preserve?** Source order, key-sorted order, or no order needed?
- **Should duplicates be kept?** `List` keeps duplicates; `Set` merges duplicates; `distinct()` preserves first occurrence in an ordered stream.
- **Which collector fits?** `toList()`, `toUnmodifiableList()`, `toCollection(ArrayList::new)`, `toSet()`, `toCollection(LinkedHashSet::new)`.
- **Does the result need to be mutable?** State the requirement explicitly instead of guessing `Collectors.toList()`'s implementation.
- **Is parallel used?** Separate **result** ordering guarantees from **callback execution** order.
- **Is `unordered()` used?** If so, recheck any “first”, `distinct`, `limit`, and display-order logic.
- **Is null handled?** `Stream.toList()` and `Collectors.toUnmodifiableList()` differ on null.
- **Is order stable across runs?** If the source is unordered and deterministic output is needed, sort by a comparator with a tie-breaker.
- **Are tests checking the right contract?** Assert list order from ordered sources; do not test iteration order of a `HashSet` or unguaranteed `toSet()`.

## 16. Official Documentation Still Applicable

- [Java SE API — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): stream encounter order, `sorted`, `distinct`, `unordered`, `parallel`, `forEachOrdered`, and `toList`.
- [Java SE API — `Collectors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `toList`, `toUnmodifiableList`, `toCollection`, `toSet`, and `toUnmodifiableSet`.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): list ordering, duplicate elements, and `copyOf`.
- [Java SE API — `Set`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): uniqueness and order indeterminacy of certain set factories.
- [Java SE API — `LinkedHashSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashSet.html): iteration order, insertion, and uniqueness.
- [Java SE API — `HashSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashSet.html): no iteration order guarantee.
- [Java SE API — `Spliterator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html): the `ORDERED` characteristic of traversal sources.
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of `var` since Java 10; does not alter stream ordering or collector policies.

**Final takeaway:** For an **ordered stream**, collecting into a list with `Collectors.toList()`, `Collectors.toUnmodifiableList()`, or `Stream.toList()` maintains **encounter order**, including in parallel pipelines when the ordering constraint remains intact. `Set` and `Collectors.toSet()` have no display-order guarantee; if you need a duplicate-free set that remembers first appearance, choose `LinkedHashSet`, or if you need a unique list in first-encounter order, consider `distinct().toList()`.