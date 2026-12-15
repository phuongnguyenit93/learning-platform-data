# Collectors.toList(), Collectors.toSet(), and Result Contract Limits

> **Topic:** Java 8 – Basic Collectors. The rules for `Collectors.toList()`, `Collectors.toSet()`, and `Collectors.toCollection()` in this lesson remain valid in current Java versions. The main examples use Java 8 APIs and can run on modern JDKs.

## 1. What Is a Collector and What Problem Does It Solve?

When processing a `Stream<T>`, we often transform and filter elements and then want to **collect the results into a collection**. The terminal method `collect(Collector)` performs a *mutable reduction*: each element is fed into an accumulation structure; when the pipeline completes, the result is returned.

The two most common ways:

~~~java
List<String> names = stream.collect(Collectors.toList());
Set<String> uniqueNames = stream.collect(Collectors.toSet());
~~~

This is an **illustrative snippet**, assuming `stream` has type `Stream<String>`. Each stream can only be consumed once; a new stream must be created for the next `collect`.

- **`Collectors.toList()`:** gathers all elements into a `List<T>`, preserving duplicate elements and preserving **encounter order** if the stream source is ordered.
- **`Collectors.toSet()`:** gathers elements into a `Set<T>`, keeping only distinct elements according to `Set` semantics; this collector carries the **`UNORDERED`** characteristic, so you must not infer any iteration order from the result.
- Both are **collectors used in the terminal operation** `collect(...)`; when only building a pipeline with `map`/`filter`, the data has not been traversed yet.
- The generic element type is preserved: from `Stream<Customer>` you receive `List<Customer>` or `Set<Customer>`; the collector does not automatically convert objects into a different type.

**Very important:** "The result is a `List`/`Set`" is a promise about **the interface and collection behavior**, **not a promise** about the concrete implementation class, whether elements can be added/removed, whether it is serializable, or whether it is safe for concurrent modification by multiple threads.

## 2. Comparing the Contracts of toList and toSet

| Criterion | `Collectors.toList()` | `Collectors.toSet()` |
| --- | --- | --- |
| Return type | `List<T>` | `Set<T>` |
| Duplicate elements | **Preserves** all occurrences | **Deduplicates** according to set rules |
| Encounter order | Preserves order if the input stream has an encounter order | **No order guaranteed**; this is an `UNORDERED` collector |
| Concrete implementation type | **No guarantee** of `ArrayList`/`LinkedList`/... | **No guarantee** of `HashSet`/`LinkedHashSet`/... |
| Allows `add`/`remove`? | **No guarantee** of mutability | **No guarantee** of mutability |
| Serialization | **No guarantee** | **No guarantee** |
| Result thread safety | **No guarantee** | **No guarantee** |
| When you need control over collection type | `toCollection(ArrayList::new)`, `toCollection(LinkedList::new)` | `toCollection(LinkedHashSet::new)`, `toCollection(TreeSet::new)` |

These guarantees and limitations are documented directly in the **`Collectors` Javadoc**; they remain current terms even when a specific JDK build happens to return `ArrayList` or `HashSet`.

### 2.1. Preserving Order Is Different from Predictable Order

`List` is ordered by position (index). With an ordered source such as `List.stream()`, `Stream.of(...)`, or `Arrays.stream(...)`, the `toList()` collector preserves encounter order. If the source itself is unordered, such as certain `Set.stream()` instances, `toList()` does not invent a stable business order.

`Set` does not allow duplicate elements, but **the `Set` interface does not inherently mandate a print or iteration order**. `toSet()` is also marked `UNORDERED`; do not rely on `set.toString()`, `for-each` iteration order, or element position when returning data from an API.

> For example, the result of `Stream.of("b", "a", "b").collect(Collectors.toSet())` has two elements `"a"` and `"b"`, but there is no guarantee that printing it will output `[a, b]` or `[b, a]`.

### 2.2. What Does "Contract Limits" Mean?

An **API contract** consists of what callers are entitled to rely on across Java versions, JDK implementations, or sequential/parallel execution modes. A trait **observed on the current machine** is not necessarily part of the contract.

The following example is **not a safe assumption**:

~~~java
List<String> result = Stream.of("An", "Binh")
        .collect(Collectors.toList());

// Do not design a program based on this assumption:
ArrayList<String> arrayList = (ArrayList<String>) result;
// Also do not assume result.add("Chi") is always valid.
~~~

This snippet illustrates a **contract mistake**: the cast may throw `ClassCastException` if the implementation changes; `add` may throw `UnsupportedOperationException` if the collection is unmodifiable. That is not the behavior of every JDK, rather something the contract **does not guarantee to exclude**.

If your logic needs a genuinely mutable `ArrayList`, **request that when collecting** via `toCollection(ArrayList::new)`.

## 3. Complete Example with Verifiable Output

Save as **`CollectorContractsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class CollectorContractsDemo {
    public static void main(String[] args) {
        List<String> source =
                Arrays.asList(" Lan ", "Minh", "Lan", "An", "Minh");

        List<String> list = source.stream()
                .map(String::trim)
                .collect(Collectors.toList());
        System.out.println("list = " + list);

        Set<String> set = list.stream()
                .collect(Collectors.toSet());
        // Only print guaranteed properties, do not print the set's order.
        System.out.println("set size = " + set.size());
        System.out.println("set contains Lan = " + set.contains("Lan"));

        List<String> uniqueInOrder = list.stream()
                .distinct()
                .collect(Collectors.toList());
        System.out.println("uniqueInOrder = " + uniqueInOrder);

        LinkedHashSet<String> insertionOrder = list.stream()
                .collect(Collectors.toCollection(LinkedHashSet::new));
        System.out.println("insertionOrder = " + insertionOrder);

        TreeSet<String> alphabetical = list.stream()
                .collect(Collectors.toCollection(TreeSet::new));
        System.out.println("alphabetical = " + alphabetical);

        ArrayList<String> editable = list.stream()
                .collect(Collectors.toCollection(ArrayList::new));
        editable.add("Binh");
        System.out.println("editable = " + editable);

        List<String> readOnly =
                Collections.unmodifiableList(new ArrayList<>(list));
        try {
            readOnly.add("Binh");
        } catch (UnsupportedOperationException expected) {
            System.out.println("readOnly rejects add");
        }
    }
}
~~~

Compile with JDK 17+ targeting Java 8 language/API compatibility:

~~~bash
javac --release 8 CollectorContractsDemo.java
java CollectorContractsDemo
~~~

**Exact stdout:**

~~~text
list = [Lan, Minh, Lan, An, Minh]
set size = 3
set contains Lan = true
uniqueInOrder = [Lan, Minh, An]
insertionOrder = [Lan, Minh, An]
alphabetical = [An, Lan, Minh]
editable = [Lan, Minh, Lan, An, Minh, Binh]
readOnly rejects add
~~~

Explanation of each branch:

1. `toList` keeps all **five occurrences** after `trim`, including repeated `Lan` and `Minh`.
2. `toSet` has **three distinct values**. The program does not print the entire `set` because the contract does not guarantee iteration order.
3. `distinct().collect(toList())` produces a deduplicated `List` and, because the source is ordered, keeps the **first occurrence** in original order.
4. `toCollection(LinkedHashSet::new)` gives a `LinkedHashSet` with deterministic **first-insertion** order: `Lan` → `Minh` → `An`.
5. `toCollection(TreeSet::new)` yields the **natural ordering** of `String`: `An`, `Lan`, `Minh`.
6. `toCollection(ArrayList::new)` returns an actual `ArrayList`, so `editable.add(...)` works according to the `ArrayList` contract.
7. `Collections.unmodifiableList(...)` is a Java 8–compatible way to block structural modifications through the returned list; it **does not make mutable element objects immutable**.

## 4. Choosing a Collection with toCollection(Supplier)

The `Collectors.toCollection(Supplier<C>)` method has existed since Java 8, accepting a factory to create a **new, empty** collection and gathering elements into it in the stream's encounter order if present. This is the right approach when the caller needs specific properties that `toList`/`toSet` do not promise.

| Business Requirement | Collect Approach | What the Choice Guarantees |
| --- | --- | --- |
| Need a list editable via `add`/`remove` | `collect(toCollection(ArrayList::new))` | Result is an `ArrayList`; standard modification operations are supported |
| Need a `LinkedList` structure | `collect(toCollection(LinkedList::new))` | Result is a `LinkedList` |
| Need a unique set preserving first-seen order | `collect(toCollection(LinkedHashSet::new))` | Result is a `LinkedHashSet`, iterating in insertion order |
| Need a unique set in sorted order | `collect(toCollection(TreeSet::new))` | Result is a `TreeSet`, sorted by natural ordering or provided comparator |
| Only need a positional list, no class/mutability constraints | `collect(toList())` | Concise contract, avoids imposing an implementation |
| Only need a set of distinct elements, order irrelevant | `collect(toSet())` | Concise contract, avoids imposing an implementation |

The shorthand expressions in the table assume `import static java.util.stream.Collectors.*;` or writing the full `Collectors.` prefix.

### 4.1. Example When Encounter Order Must Be Preserved

Given input `["Mai", "An", "Mai", "Binh"]`:

- `collect(toSet())`: set of values `Mai`, `An`, `Binh`; **do not infer order**.
- `distinct().collect(toList())`: `[Mai, An, Binh]` for an ordered stream; remains a list with indices.
- `collect(toCollection(LinkedHashSet::new))`: unique set iterating in order `[Mai, An, Binh]`; is a `Set`, without indices.
- `collect(toCollection(TreeSet::new))`: sorted set `[An, Binh, Mai]`; order comes from comparator/natural order, **not encounter order**.

The two "unique and order-preserving" choices serve different purposes: **List** allows positional operations; **LinkedHashSet** emphasizes uniqueness on addition and lookup.

### 4.2. Note on TreeSet and Comparison Consistency

`TreeSet` considers two elements equivalent when the comparator returns `0` (or `compareTo` returns `0`). If this comparator is inconsistent with `equals`, the definition of "duplicate" can differ from `HashSet`/`LinkedHashSet`. Therefore, choose `TreeSet` only when sorting requirements and comparison rules are clearly designed.

## 5. Deduplication: equals(), hashCode(), and Mutable Elements

### 5.1. A Set Does Not Implicitly Know a "Business Key"

For `String`, two strings with identical content are considered equal via `String.equals`. For custom classes, if equality rules are not defined, multiple distinct object instances may share the same product code yet **not be deduplicated by a Set**.

The snippet below **illustrates application code that already defines an `Order` class with a `getOrderId()` method**, not a standalone program:

~~~java
// If the goal is to get unique order IDs:
Set<String> uniqueIds = orders.stream()
        .map(Order::getOrderId)
        .collect(Collectors.toSet());
~~~

This approach deduplicates **by the order ID string** instead of depending on whether the `Order` class overrides `equals`/`hashCode`. If you still want a set of `Order` objects unique by ID, you need to properly define the equality and hash code contract on the domain model, or choose a key-based reduction with an explicit rule for duplicate records.

For hash-based Sets such as `HashSet` and `LinkedHashSet`, a mandatory rule applies: **objects equal according to `equals` must have equal `hashCode` values**. Avoid mutating fields used in `equals`/`hashCode` while an object is inside a hash-based Set, as lookup/removal may behave erroneously.

### 5.2. Do Not Assume Which "Duplicate" Element Is Kept

Two different objects can be equal under `equals` while carrying other differing fields (for example, same ID, different description). `Collectors.toSet()` does not promise to keep the first or last object encountered; it is an `UNORDERED` collector. If you must "keep the first record", you must ensure an **ordered source** and a selection operation providing appropriate guarantees. On an ordered stream, `distinct()` keeps the first occurrence; `LinkedHashSet` keeps the first inserted element.

Additionally, `toSet()` does not mean `sorted()`: if sorted order is required, explicitly specify `sorted()`/`TreeSet` as needed rather than inferring it from element uniqueness.

## 6. Mutability, Unmodifiability, and Sharing Results

### 6.1. Why Should You Not Call add() on toList() Results as a Certainty?

The Javadoc of `Collectors.toList()`/`toSet()` **does not promise** mutability. On a given JDK, the observed result might be `ArrayList` or `HashSet`, but calling `add` or casting based on that detail couples your code to an implementation detail.

Instead of:

~~~java
List<String> names = input.stream().collect(Collectors.toList());
names.add("Moi"); // Not guaranteed by Collectors.toList().
~~~

Explicitly state the requirement:

~~~java
List<String> names = input.stream()
        .collect(Collectors.toCollection(ArrayList::new));
names.add("Moi"); // The ArrayList contract guarantees this operation.
~~~

The two snippets above are **abbreviated examples**, assuming `input` is a `Collection<String>` with all imports present. Potential errors in the first snippet stem from **relying on something outside the contract**, not necessarily that it always fails on every JDK.

### 6.2. If an Unmodifiable Result Is Needed

In Java 8, you can make a copy of the **collection structure** and wrap it:

~~~java
List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(input.stream()
                .collect(Collectors.toList())));
~~~

This is an **illustrative snippet** with `input` of type `Collection<String>`. The wrapper forbids `add`/`remove`/`set` through `snapshot`. Because a new `ArrayList` was created, subsequent additions/removals in the source collection will not alter this list. However, elements are copied **by reference**: if elements are mutable objects, their internal state can still change.

For a Set, the Java 8 equivalent is building a `LinkedHashSet` or `HashSet` as needed and wrapping it with `Collections.unmodifiableSet(...)`. Do not confuse an **unmodifiable collection** with a **deeply immutable object graph**.

### 6.3. Distinguishing Current APIs in Newer Java Versions

The following APIs are useful in modern codebases, though they **do not belong to Java 8**:

| API | Since | Key Difference to Remember |
| --- | --- | --- |
| `Collectors.toList()` | Java 8 | No guarantee on mutability or concrete class |
| `Collectors.toSet()` | Java 8 | No guarantee on mutability/class/order; `UNORDERED` collector |
| `Collectors.toUnmodifiableList()` | Java 10 | Guarantees an unmodifiable List, preserves encounter order; **rejects `null` elements** |
| `Collectors.toUnmodifiableSet()` | Java 10 | Guarantees an unmodifiable Set; **rejects `null`**; makes no guarantee on which duplicate is kept |
| `Stream.toList()` | Java 16 | A **different terminal method** from `collect(Collectors.toList())`; returned List is **unmodifiable**, still preserves encounter order if present |

Example of **differences in modern APIs** (runs only on **Java 16+**):

~~~java
List<String> result = Stream.of("An", "Binh").toList();
result.add("Chi"); // Throws UnsupportedOperationException.
~~~

The contract lesson remains the same: **returning `List<T>` does not mean having the same mutability guarantees**. Choose APIs by contract rather than guessing from the name `toList`.

### 6.4. Serializability and Thread Safety

`Collectors.toList()`/`toSet()` do not guarantee that results support serialization or safe concurrent modification. Even if a common implementation supports `Serializable`, that does not turn it into a collector guarantee; the elements themselves must also satisfy serialization requirements.

**`parallelStream().collect(Collectors.toList())` is still a valid way to collect.** The framework can use separate intermediate accumulators and combine them; that does not mean the **returned** list is safe for multiple threads calling `add`/`remove` concurrently. If the program needs to share the result across threads, design appropriate immutability boundaries, synchronization, or concurrent structures for the use case.

## 7. Common Pitfalls

### Pitfall 1: Converting a Set to a List and Expecting Original Order

~~~java
// Wrong when logic requires stable original order:
List<String> result = new ArrayList<>(
        input.stream().collect(Collectors.toSet()));
~~~

The snippet above builds a `List`, but its order depends on iterating over a `Set` with no ordering guarantee. If you need a unique list in the encounter order of an ordered source:

~~~java
List<String> result = input.stream()
        .distinct()
        .collect(Collectors.toList());
~~~

### Pitfall 2: Assuming toSet() Automatically Sorts Alphabetically

`toSet` guarantees uniqueness, **not sorting**. If a sorted Set is needed, use `toCollection(TreeSet::new)`. If a sorted List is needed, use `sorted().collect(toList())` (for elements with a suitable comparison order).

### Pitfall 3: Using toSet() to Deduplicate Objects by a Field Not Defined in Equality

A Set does not implicitly know about an object's `userId`, `email`, or `orderId` field. You must explicitly identify the key, normalize data (e.g., trim/case) if business rules require it, and either map to the key or define equality properly.

### Pitfall 4: Assuming the Default Result Is ArrayList/HashSet

Do not cast or inspect `getClass().getSimpleName()` to branch business logic. Use `toCollection` when a specific class is needed.

### Pitfall 5: Assuming Unmodifiable Means Completely Thread-Safe

A structurally unmodifiable collection can still hold mutable objects. Sharing mutable objects across threads requires appropriate synchronization/ownership rules; a wrapper does not provide deep immutability.

### Pitfall 6: Collecting Infinite or Massive Streams Without Considering Memory

`toList()` and `toSet()` gather output elements into memory. An un-limited infinite stream will never complete a full collect; a very large finite stream can still exhaust resources. Limit data according to business needs, design pagination, or process incrementally when required; do not treat collect as streaming to disk or auto-bounding RAM.

### Pitfall 7: Trusting That a Set Result Keeps the "First Record" When Objects Are Equal

`toSet` has the unordered characteristic. If business rules require keeping the first-seen record, use an ordered source and a stable processing rule (such as `distinct` for a list, or `LinkedHashSet` appropriately), rather than inferring from a single run's incidental output.

### Pitfall 8: Sharing an External Mutable Variable with forEach()/peek() to Accumulate Manually

Use:

~~~java
List<String> result = input.parallelStream()
        .map(String::trim)
        .collect(Collectors.toList());
~~~

instead of multiple threads mutating an external `ArrayList` via `forEach`. `collect` properly expresses the reduction and lets the Stream framework manage accumulation/combining. The example is illustrative only, assuming `input` is a string collection without nulls.

## 8. Quick Selection Guide by Requirement

1. **Want to keep all elements and the order of an ordered source?** Use `Collectors.toList()`; do not depend on concrete class or mutability.
2. **Want distinct values without caring about order?** Use `Collectors.toSet()`.
3. **Want to deduplicate while keeping original order in a List?** Use `distinct().collect(Collectors.toList())` on an ordered stream.
4. **Want a unique Set iterating in insertion order?** Use `Collectors.toCollection(LinkedHashSet::new)`.
5. **Want a Set in sorted order?** Use `Collectors.toCollection(TreeSet::new)` and ensure an appropriate comparator.
6. **Want a result guaranteed to be mutable?** Use `Collectors.toCollection(ArrayList::new)` or a suitable concrete collection.
7. **Want a result guaranteed to be unmodifiable?** On Java 8, copy and wrap with `Collections.unmodifiableList/Set`; on Java 10+ there are `toUnmodifiable...` collectors with their own `null` rules.
8. **Want parallel processing?** `collect` works with parallel streams, though thread safety of the returned collection still needs separate consideration.

Before choosing, also ask: is the source ordered, what defines a "duplicate", can the result contain `null`, will callers mutate or share the result, and is stable output order needed for display/serialization?

## 9. Self-Check

**Question 1.** For `Stream.of("A", "B", "A")`, how many elements does `toList()` return and how many does `toSet()` return?

**Answer:** `toList` has 3 elements in order `[A, B, A]`; `toSet` has 2 distinct elements. Do not infer the display order of `toSet`.

**Question 2.** Why should you not write `(ArrayList<String>) stream.collect(Collectors.toList())`?

**Answer:** The collector promises `List<String>`, not `ArrayList<String>`. If you need an `ArrayList`, use `collect(Collectors.toCollection(ArrayList::new))`.

**Question 3.** Given ordered input `["x", "y", "x", "z"]`, how do you collect a deduplicated List in order `[x, y, z]`?

**Answer:** `stream.distinct().collect(Collectors.toList())`. `distinct` is stable for ordered streams, and `toList` preserves encounter order.

**Question 4.** Can you call `parallelStream().collect(Collectors.toSet())`? Afterward, can multiple threads safely mutate the resulting Set without synchronization?

**Answer:** You can collect in parallel. However, the collector **does not guarantee the returned Set is thread-safe**; concurrent modification must be designed separately.

**Question 5.** Do `Stream.toList()` and `collect(Collectors.toList())` share the same mutability contract?

**Answer:** No. `Stream.toList()` has existed since Java 16 and returns an unmodifiable List; `Collectors.toList()` has existed since Java 8 and does not guarantee mutability.

## 10. Things to Remember

- `toList`: **List preserving duplicates and encounter order if the source is ordered**, but makes no promises about implementation class/mutability/serialization/thread safety.
- `toSet`: **Deduplicating Set, UNORDERED collector**, also makes no promises about implementation class/mutability/serialization/thread safety.
- `toCollection(supplier)`: request a specific collection type when stronger contracts on mutability, iteration, or sorting are needed.
- **Preserving order, deduplication, sorting, unmodifiability, and thread safety are distinct requirements**; no single default collector guarantees all of them automatically.
- When working with modern JDKs, clearly distinguish **`Collectors.toList()`** from **`Stream.toList()`**.

### Official Documentation (Verifying Current Contracts)

- [Oracle Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 26 — Stream, including Stream.toList and distinct](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 8 — LinkedHashSet](https://docs.oracle.com/javase/8/docs/api/java/util/LinkedHashSet.html)
