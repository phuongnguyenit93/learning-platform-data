# Duplicate Elements and Representative Selection in `Collectors.toUnmodifiableSet()` (Java 10+)

## 1. Goal and Key Conclusion

When collecting a `Stream<T>` into an unmodifiable `Set<T>`, Java provides `Collectors.toUnmodifiableSet()` starting in **Java 10**. This collector **removes duplicate elements according to `Set` equality**. If multiple objects are **equal yet distinct instances**, the API states clearly: **an arbitrary element of the duplicates is preserved**.

Therefore:

- **The element count** in the result reflects only distinct equivalence groups under `equals`, not the total number of elements in the stream.
- **You must not assume “first element wins” or “last element wins”** within a duplicate group, even if the input stream has an encounter order.
- **You must not assume any iteration order** for the resulting `Set`. `toUnmodifiableSet()` is an **unordered collector**.
- **`null` elements are not allowed**; the collector throws `NullPointerException` if it encounters null.
- **The result is unmodifiable**; adding or removing elements via the resulting `Set` is rejected with `UnsupportedOperationException`.

This is the contract specified in the current Java API, not an accidental quirk of a particular JDK release. This lesson focuses on **duplicates and the preserved representative**, and explains the consequences for data design and testing.

## 2. Syntax, Result Type, and Meaning of Set

The following snippet illustrates usage inside a method:

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> input = List.of("A", "B", "A");
Set<String> result = input.stream()
        .collect(Collectors.toUnmodifiableSet());

System.out.println(result.size());        // 2
System.out.println(result.contains("A")); // true
System.out.println(result.contains("B")); // true
~~~

`Collectors.toUnmodifiableSet()` has a generic signature of the form:

~~~java
static <T> Collector<T, ?, Set<T>> toUnmodifiableSet()
~~~

*The signature above illustrates the library API, not a method you declare yourself.*

`Stream.collect` uses this collector to gather elements and return an unmodifiable `Set<T>`. If you write `var result = input.stream().collect(Collectors.toUnmodifiableSet());`, the inferred static type of `result` is still `Set<String>` in the example.

**A Set is not a List.** A `List` can hold multiple equal elements at different positions, whereas a `Set` keeps only one representative element for each equivalence group. This difference explains why `result.size()` equals 2 even though `input.size()` equals 3.

Do not print `result` to infer `[A, B]` vs. `[B, A]` order: the iteration order of the returned set **is not guaranteed**.

## 3. What Counts as a “Duplicate”? The Role of `equals` and `hashCode`

Two elements are treated as duplicates in a `Set` based on **equality semantics**, normally via `equals(Object)`, not merely by object reference identity.

With `String`:

~~~java
var input = java.util.List.of(
        new String("Java"),
        new String("Java"),
        "Stream");

var values = input.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

System.out.println(values.size());         // 2
System.out.println(values.contains("Java")); // true
~~~

The two objects created via `new String("Java")` are separate instances, yet equal in content by `String.equals`. The result keeps only one `"Java"` representative.

For custom classes, maintain the `equals` and `hashCode` contract. If you override `equals` so two objects are considered equal, you must also override `hashCode` so that **equal objects have equal hash codes**. Otherwise, hash-based collections may behave unexpectedly.

**Distinguish duplicates from hash collisions:** two unequal objects having the same `hashCode()` **do not automatically become duplicates**. `hashCode` organizes lookup buckets, while equality still depends on the `equals` contract.

## 4. Key Example: Two Equal Objects with Different Auxiliary Data

To see why representative selection truly matters, let us create a `Tag` class with two fields:

- `code` is the **identifying key used in `equals` and `hashCode`**.
- `origin` only records where the entry came from and **does not participate in equality**.

~~~java
static final class Tag {
    final String code;
    final String origin;

    Tag(String code, String origin) {
        this.code = code;
        this.origin = origin;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Tag
                && code.equals(((Tag) other).code);
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }

    @Override
    public String toString() {
        return code + "-" + origin;
    }
}
~~~

This is an **illustrative static nested class** placed inside a Java class; it does not run standalone. `instanceof Tag` and the cast inside `equals` use syntax supported since Java 10.

Consider three elements:

~~~java
var input = java.util.List.of(
        new Tag("A", "first"),
        new Tag("A", "later"),
        new Tag("B", "only"));

var result = input.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

The two objects `Tag("A", "first")` and `Tag("A", "later")` have **different references**, yet `equals` returns true because both have `code = "A"`; they belong to one duplicate group. `Tag("B", "only")` belongs to the other group.

The result must satisfy:

~~~java
System.out.println(result.size()); // 2

System.out.println(
        result.contains(new Tag("A", "other"))); // true
~~~

What **must not** be inferred?

~~~java
// NO guarantee:
// result must contain the exact object input.get(0) (first)
// result must contain the exact object input.get(1) (later)
~~~

If you need to check that group `"A"` has exactly one representative:

~~~java
long countA = result.stream()
        .filter(tag -> tag.code.equals("A"))
        .count();

System.out.println(countA); // 1
~~~

You may inspect the selected representative's `origin` while learning, yet **do not hardcode a specific value like "first" into expected test output**. One run may happen to pick a certain representative; that creates no API guarantee to rely on in production.

## 5. “An Arbitrary Element” Does Not Mean “Chosen Randomly”

The API documentation uses the word **arbitrary**, meaning **unspecified by the contract** which representative wins. It does **not** say the collector uses a random number generator, nor does it promise consecutive runs will pick different elements.

Therefore, both of the following interpretations are wrong:

- “I ran it 100 times and saw `first` kept, so Java always picks the first element.”
- “Because it is arbitrary, every run will pick a different random element.”

Observing the same selection in one JDK version, with a small set size and a specific stream setup, **is not evidence of contractually guaranteed stability**. Changing data, element count, runtime, or collection strategy can yield a different outcome.

**Proper usage:** design business logic not to depend on `origin` or identity of the representative element if those properties do not participate in equality. If `origin` information must be prioritized by rule (such as “take the first record” or “take the latest record”), apply that rule before building the resulting `Set`.

## 6. Why Does Encounter Order Not Guarantee “First Wins”?

A `List` has a well-defined iteration order:

~~~java
var tags = java.util.List.of(
        new Tag("A", "first"),
        new Tag("A", "later"));
~~~

`tags.stream()` is a stream with encounter order matching the list, yet `Collectors.toUnmodifiableSet()` is specified as an **unordered collector**. It is not a position-based representative selection collector.

~~~java
var result = tags.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

Even when using a **sequential** stream, observing “first” in one run is not sufficient to build a business rule upon. When using `parallelStream()` or `stream().parallel()`, elements may be accumulated into multiple intermediate containers and combined. Relying on a specific representative choice is even less warranted.

You can check the `UNORDERED` characteristic of the collector:

~~~java
var collector = java.util.stream.Collectors.<Tag>toUnmodifiableSet();

boolean unordered = collector.characteristics().contains(
        java.util.stream.Collector.Characteristics.UNORDERED);

System.out.println(unordered); // true
~~~

**Distinguish two concepts:**

1. **Input stream encounter order:** the `List` source has a clear order.
2. **Output collector contract:** `toUnmodifiableSet` does not promise to preserve order or select duplicate elements by input order.

To get “first wins” with business semantics, you must use a solution stating the merge policy explicitly; merely adding `sequential()` **does not replace a representative-selection contract**.

## 7. Complete Java Program: Testing Without Relying on a Specific Representative

Save the file **`UnmodifiableSetDuplicatesDemo.java`**:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UnmodifiableSetDuplicatesDemo {

    static final class Tag {
        final String code;
        final String origin;

        Tag(String code, String origin) {
            this.code = code;
            this.origin = origin;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Tag
                    && code.equals(((Tag) other).code);
        }

        @Override
        public int hashCode() {
            return code.hashCode();
        }

        @Override
        public String toString() {
            return code + "-" + origin;
        }
    }

    public static void main(String[] args) {
        var input = List.of(
                new Tag("A", "first"),
                new Tag("A", "later"),
                new Tag("B", "only"));

        Set<Tag> result = input.stream()
                .collect(Collectors.toUnmodifiableSet());

        // Do not check order or "first/later" representative.
        System.out.println("size=" + result.size());
        System.out.println("Acount=" + result.stream()
                .filter(tag -> tag.code.equals("A")).count());

        System.out.println("containsA="
                + result.contains(new Tag("A", "other")));

        var representative = result.stream()
                .filter(tag -> tag.code.equals("A"))
                .findAny()
                .orElseThrow();

        System.out.println("candidateFromInput="
                + (representative == input.get(0)
                || representative == input.get(1)));

        var collector = Collectors.<Tag>toUnmodifiableSet();
        System.out.println("unordered=" + collector.characteristics()
                .contains(Collector.Characteristics.UNORDERED));

        try {
            result.add(new Tag("C", "new"));
        } catch (UnsupportedOperationException ex) {
            System.out.println("add=blocked");
        }

        try {
            Stream.of("A", null).collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException ex) {
            System.out.println("null=blocked");
        }

        // When policy requires "first wins", select before creating the Set.
        Map<String, Tag> firstByCode = new LinkedHashMap<>();
        for (var tag : input) {
            firstByCode.putIfAbsent(tag.code, tag);
        }

        Set<Tag> chosen = Set.copyOf(firstByCode.values());
        System.out.println("firstByCodeA=" + firstByCode.get("A").origin);
        System.out.println("chosenSize=" + chosen.size());
        System.out.println("chosenContainsFirstA="
                + chosen.contains(input.get(0)));
    }
}
~~~

The code uses APIs from Java 10 and earlier plus `var` syntax from Java 10; it can be compiled and run with **JDK 17+**:

~~~bash
javac UnmodifiableSetDuplicatesDemo.java
java UnmodifiableSetDuplicatesDemo
~~~

**`stdout` verified on JDK 24:**

~~~text
size=2
Acount=1
containsA=true
candidateFromInput=true
unordered=true
add=blocked
null=blocked
firstByCodeA=first
chosenSize=2
chosenContainsFirstA=true
~~~

Why is this output reliable?

- `size=2` and `Acount=1` verify the number of equal-element groups, **not which representative won**.
- `containsA=true` checks equality via `Tag.equals`; an object `Tag("A", "other")` still counts as present.
- `candidateFromInput=true` confirms group A's representative is one of the two original objects, without **asserting whether it is the first or second**.
- `unordered=true` confirms the collector's characteristic.
- `add=blocked` and `null=blocked` verify the other two collector rules.
- `firstByCodeA=first` comes from **explicit selection code via `putIfAbsent`**, not from any guarantee of `toUnmodifiableSet()`.

Note: `chosen.contains(input.get(0))` confirms an element with an **equal value** under `equals`; `contains` **does not** itself test reference identity `==`. Here `firstByCode` also lets us know exactly which object was intentionally kept.

## 8. When a Deterministic Representative Is Needed, Set an Explicit Merge Rule

Suppose a stream has multiple records sharing `code` with different `origin`s. If the business goal is “keep the first occurrence in input order” from a **sequentially traversed List**, write that rule explicitly:

~~~java
var input = java.util.List.of(
        new Tag("A", "first"),
        new Tag("A", "later"),
        new Tag("B", "only"));

var chosenByCode = new java.util.LinkedHashMap<String, Tag>();

for (var tag : input) {
    chosenByCode.putIfAbsent(tag.code, tag);
}

System.out.println(chosenByCode.get("A").origin); // first
~~~

With `putIfAbsent` on a mutable map and `input` traversed sequentially, the first record for each `code` already stored is kept, and later records with the same key do not overwrite it. This is an **application-defined policy**, independent of a collector dropping duplicates by arbitrary representative.

Once selected, you can publish as an unmodifiable set:

~~~java
var chosenSet = java.util.Set.copyOf(chosenByCode.values());
~~~

Because `Tag.equals` uses only `code`, `chosenByCode.values()` now contains only **one object per equivalence group**. `Set.copyOf` no longer has to resolve multiple duplicate candidates for the same code; the representatives were already selected by application code.

**Do not call `chosenSet.iterator().next()` to infer order**: `Set.copyOf` does not guarantee iteration order. If first-appearance order is still needed, store an **unmodifiable `List`**:

~~~java
var orderedChosen = java.util.List.copyOf(chosenByCode.values());
// List preserves iteration order of LinkedHashMap.values().
~~~

If you want a “last wins” rule:

~~~java
var lastByCode = new java.util.LinkedHashMap<String, Tag>();

for (var tag : input) {
    lastByCode.put(tag.code, tag);
}

System.out.println(lastByCode.get("A").origin); // later
~~~

`put` overwrites the value for an existing key. The “last wins” policy here comes from the selection algorithm, not from `toUnmodifiableSet`.

### Using Another Collector When a Merge Policy Is Desired

You can use `Collectors.toMap(keyMapper, valueMapper, mergeFunction, mapSupplier)` to describe how duplicate keys are resolved. Illustrative example inside a method:

~~~java
var firstByCode = input.stream().collect(
        java.util.stream.Collectors.toMap(
                tag -> tag.code,
                java.util.function.Function.identity(),
                (first, later) -> first,
                java.util.LinkedHashMap::new));
~~~

This snippet uses a **sequential stream with encounter order from List**; the merge function explicitly prefers the already-accumulated value on key collision. For readability and to avoid assumptions if switched to parallel processing, a `for` loop + `putIfAbsent` is often clearest for a “first wins” policy.

**Distinguish** `toUnmodifiableMap`: the overload without a merge function rejects duplicate keys by throwing an exception; it is not meant to silently enforce a “first wins” policy. To merge duplicate keys, choose an overload with a merge function or another algorithm that states intent clearly.

## 9. Comparing `toUnmodifiableSet`, `toSet`, `Set.copyOf`, and `Set.of`

| API | Input | Duplicates | Modifiable result? | Notes |
| --- | --- | --- | --- | --- |
| `stream.collect(Collectors.toUnmodifiableSet())` | `Stream<T>` | Keeps **an arbitrary representative** of the equal group | No | Unordered collector; Java 10+; forbids null |
| `stream.collect(Collectors.toSet())` | `Stream<T>` | Set deduplicating by equality | **No guarantee** on mutability | Also an unordered collector; do not rely on currently returning HashSet |
| `Set.copyOf(collection)` | `Collection<? extends T>` | Keeps an arbitrary representative of the equal group | No | Java 10+; forbids null |
| `Set.of(a, b, ...)` | Direct elements | **Throws `IllegalArgumentException` on duplicates** | No | Java 9+; forbids null |

Two especially important points:

1. `Set.of(...)` **does not** deduplicate by picking a representative; it rejects the set creation call if arguments contain duplicates.
2. `Set.copyOf(...)` and `Collectors.toUnmodifiableSet()` **keep an unspecified representative element** per duplicate group by contract, rather than throwing a duplicate error.

`Collectors.toSet()` may return a mutable `HashSet` in a current implementation, yet documentation guarantees neither the concrete type nor mutability of the result. If the application needs a mutable set under its own control, use `Collectors.toCollection(HashSet::new)` (and accept `HashSet`'s element merging behavior), or construct a `HashSet` explicitly.

For data **without duplicates** where only an unmodifiable set is needed, `toUnmodifiableSet()` is a great fit: concise and expressive of intent.

## 10. Unsafe Assumptions in Tests

### Wrong: Checking the First Iterator Element

~~~java
var result = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

// Do not write:
// assert result.iterator().next().equals("A");
~~~

Iteration order of the resulting `Set` is not guaranteed. Such a test might “pass by accident” on the current JDK yet fail in another environment.

### Wrong: Checking That Representative Has `origin = "first"`

~~~java
var result = input.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

// Do not require:
// assert result.stream().filter(t -> t.code.equals("A"))
//        .findAny().orElseThrow().origin.equals("first");
~~~

`origin` is not used to determine duplicates, so the API has no reason to favor any particular `origin` value.

### Right: Checking Contract Properties

~~~java
// Suppose result holds Tags with codes A, A, B.
assert result.size() == 2;
assert result.contains(new Tag("A", "anything"));
assert result.contains(new Tag("B", "anything"));
~~~

Tests can additionally verify `UnsupportedOperationException` on attempted insertion and `NullPointerException` when the stream contains `null`.

If business rules require “first wins”, **test the representative-selection algorithm you wrote yourself**, rather than expecting `toUnmodifiableSet` to fulfill a contract it never promised.

## 11. Common Mistakes

### Mistake 1: Confusing `==` with `equals`

~~~java
var a = new String("A");
var b = new String("A");

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
~~~

`Set` treats them as the same value under `equals`, so it retains only one representative. If you genuinely need to distinguish instances despite equal content, an `equals`-based `Set` is not the right data model; use a multi-item structure like `List` or design a key with explicit identity.

### Mistake 2: Overriding `equals` Without Overriding `hashCode`

A custom class must maintain the contract: **two objects equal by `equals` must have the same `hashCode`**. If you break the contract, do not expect the collector to deduplicate accurately. In the `Tag` model shown, both use `code`, so they are consistent.

### Mistake 3: Mutating Key Fields Used in `equals`/`hashCode` After Collecting

If an element in a `Set` is a mutable object and a field affecting `equals` or `hashCode` is modified, set behavior can become undefined or lookups can fail. Unmodifiability of the `Set` only prevents altering **set structure**, not locking the state of objects held inside.

Prefer immutable fields for identifying attributes. In the `Tag` example, `code` is a `final String`, preventing improper modification through normal paths.

### Mistake 4: Assuming `null` Is Skipped

~~~java
// This call throws NullPointerException:
java.util.stream.Stream.of("A", null)
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

`toUnmodifiableSet` rejects null rather than filtering it automatically. If application specs allow dropping null elements, filter **before collecting**:

~~~java
var result = java.util.stream.Stream.of("A", null, "B")
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
~~~

If `null` signals bad data, it is better to report an error explicitly rather than silently filtering.

### Mistake 5: Confusing Unmodifiable with Deeply Immutable

After collecting, `set.add(x)` is rejected. Yet an object inside the set can still have its `origin` or other fields changed if the class design allows it. `toUnmodifiableSet` **does not deep-copy** input objects. Control element immutability when a genuinely stable data snapshot is needed.

## 12. Self-Check Questions

**Question 1.** With `Stream.of("A","B","A").collect(Collectors.toUnmodifiableSet())`, what is the result size? Is iteration guaranteed to yield `A` before `B`?

**Answer:** Size is **2**. **There is no** iteration order guarantee.

**Question 2:** What happens to two `Tag` objects with the same `code` but different `origin`s?

**Answer:** Only one element represents that `code`. The representative can be any one of the duplicate objects, **not guaranteed to be `first` or `later`**.

**Question 3.** Why can you not write a “first wins” business rule even if running a sequential stream repeatedly shows `first` as the representative?

**Answer:** `toUnmodifiableSet` is an unordered collector and the documentation guarantees only **an arbitrary representative**. Behavior observed on one JDK is an implementation detail, not a contract.

**Question 4.** If you want to keep the first record for each `code` from an ordered `List`, what should you do?

**Answer:** Traverse the list sequentially and use `LinkedHashMap.putIfAbsent(code, tag)`, then publish the chosen elements as an unmodifiable collection. The policy is defined at the merge step, without relying on `toUnmodifiableSet`.

**Question 5.** Distinguish `Set.of("A","A")` from `Stream.of("A","A").collect(Collectors.toUnmodifiableSet())`.

**Answer:** `Set.of` throws `IllegalArgumentException` due to duplicates; the collector succeeds and produces a set with **1** element.

**Question 6.** Can you call `result.add(new Tag("C","new"))` on the collector result?

**Answer:** No. The returned `Set` is unmodifiable; the operation is rejected with `UnsupportedOperationException`.

## 13. Summary

- `Collectors.toUnmodifiableSet()` was added in **Java 10** and remains applicable today.
- **Duplicates under `equals`** retain only **an arbitrary representative**; equal instances with different auxiliary fields have no “first” or “last” precedence policy.
- **Do not rely on encounter order** to guess the representative or iteration order, because it is an **unordered collector**.
- **Always keep `equals/hashCode` consistent**, and avoid mutating fields participating in those two methods once an object is in the set.
- **The result is unmodifiable** and **does not accept `null`**, yet **does not automatically make mutable elements deeply immutable**.
- If a **deterministic representative** is required, use an explicit merge policy (`putIfAbsent`, `put`, or a collector with a merge function) before publishing the result collection.

### Official Documentation

- [Java SE 26 — `Collectors.toUnmodifiableSet()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()): duplicate rules, arbitrary representative, null, and `UNORDERED`; `Since: 10`.
- [Java SE 26 — `Set`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html): duplicate element semantics and mutable element warnings.
- [Oracle Java — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html): comparison of unmodifiable collections.