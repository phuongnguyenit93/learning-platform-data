# Java 10 — Comparing `Collectors.toUnmodifiableList`/`toUnmodifiableSet` with `Collectors.toList`/`toSet`

## 1. Learning Objectives

When collecting data from a Stream, choosing a collector directly affects **collection mutability**, **element ordering**, **duplicate elements**, and **null handling**. Java 10 added two collectors—`Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()`—to state clearly in the API that the result cannot be modified. Two similarly named collectors, `Collectors.toList()` and `Collectors.toSet()`, have existed since Java 8, yet **their contracts are not the same**.

After this lesson, you can:

1. Compare the four collectors based on **Javadoc guarantees** rather than the implementation of the current JDK runtime.
2. Know when to choose an ordered list that preserves duplicates versus a set of unique elements.
3. Distinguish “**no guarantee of mutability**” from “**guaranteed unmodifiable**”.
4. Properly handle `null`, ordered sources, unordered sources, and elements equal under `equals`.
5. Use `Collectors.toCollection(...)` when you genuinely need a mutable collection or a specific collection type.
6. Distinguish the two Java 10 collectors from `Stream.toList()` (Java 16) and from collection factories `List.of`/`Set.of` (Java 9).
7. Write tests that remain stable across different JDKs or implementation changes.

This lesson uses **only APIs and principles that remain valid in modern Java**. Standalone runnable code examples are designed for Java 17+; specific APIs introduced after Java 10 are noted with their version.

## 2. Version Map: Do Not Confuse Origins

| API | Version Introduced | Meaning |
|---|---|---|
| `Collectors.toList()` | **Java 8** | Collects into a `List`; no guarantee on concrete type, mutability, serializability, or thread-safety |
| `Collectors.toSet()` | **Java 8** | Collects into a `Set`; an unordered collector, no guarantee on concrete type or mutability |
| `Collectors.toCollection(Supplier)` | **Java 8** | Caller specifies the target collection factory |
| `List.of(...)` / `Set.of(...)` | **Java 9** | Creates unmodifiable collections directly from elements |
| `Collectors.toUnmodifiableList()` | **Java 10** | Collects into an unmodifiable `List`, in encounter order if present; rejects null |
| `Collectors.toUnmodifiableSet()` | **Java 10** | Collects into an unmodifiable `Set`, unordered, rejects null |
| `List.copyOf(...)` / `Set.copyOf(...)` | **Java 10** | Creates an unmodifiable collection from an existing collection |
| `Stream.toList()` | **Java 16** | Terminal operation creating an unmodifiable `List`, in encounter order if present |

**Java 10 milestone to remember:** the two collectors prefixed with `toUnmodifiable...` are not drop-in aliases for `toList`/`toSet`. They add an **unmodifiability guarantee** and a **null-rejection rule** to the collection contract.

## 3. Comparison Table of the Four Key Collectors

| Criterion | `toList()` | `toUnmodifiableList()` | `toSet()` | `toUnmodifiableSet()` |
|---|---|---|---|---|
| Result | `List<T>` | `List<T>` | `Set<T>` | `Set<T>` |
| Minimum Java | 8 | 10 | 8 | 10 |
| Result mutability | **Not guaranteed** | **Guaranteed unmodifiable** | **Not guaranteed** | **Guaranteed unmodifiable** |
| Ordering | Encounter order if stream is ordered | Encounter order if stream is ordered | **Unordered collector** | **Unordered collector** |
| Duplicate elements | Preserved | Preserved | Removed per `Set` contract | Removed per `Set` contract |
| `null` | Do not rely on a specific null-handling guarantee of the collector | **Rejects null with `NullPointerException`** | Do not rely on a specific null-handling guarantee of the collector | **Rejects null with `NullPointerException`** |
| Implementation type | Not guaranteed | Do not depend on implementation | Not guaranteed | Do not depend on implementation |
| When to use | Need a `List`, with no mutable/unmodifiable guarantee required | Need an unmodifiable `List` | Need a set of unique elements, with no mutable/unmodifiable guarantee required | Need an unmodifiable set of unique elements |

All four methods are **terminal collection strategies** used via `stream.collect(...)`, for example:

```java
var result = source.stream()
        .collect(Collectors.toUnmodifiableList());
```

This is a **code fragment**; it requires `import java.util.stream.Collectors;` and a suitable `source` collection variable.

### 3.1. Not Guaranteeing Mutability DIFFERS from Guaranteeing Mutability

A common misconception is:

> “`Collectors.toList()` always returns a mutable `ArrayList`; `Collectors.toSet()` always returns a mutable `HashSet`.”

**Do not treat this as a Java contract.** The Javadoc of `Collectors.toList()` and `Collectors.toSet()` explicitly states there are no guarantees on implementation type, mutability, serializability, or thread safety. A given run may show the result permits `add`, yet code relying on that is not guaranteed across all valid implementations.

What is true:

- If code **only needs to read a List/Set result** without extra constraints, `toList`/`toSet` are valid choices.
- If code **must be able to modify the result**, use `Collectors.toCollection(ArrayList::new)` or `Collectors.toCollection(HashSet::new)` or the desired collection factory.
- If code **must forbid modifying the result**, use `toUnmodifiableList`/`toUnmodifiableSet`, or another API with an appropriate unmodifiable contract.

**The decision criterion is the contract you must guarantee**, not the current implementation.

### 3.2. Unmodifiable Does NOT Mean Deeply Immutable

`toUnmodifiableList` and `toUnmodifiableSet` block adding, removing, or replacing elements **through the resulting collection**. If elements are mutable objects, code can still mutate properties of those objects via other references (or via references retrieved from the result). These collectors do not deep-copy objects.

With `Set`, keep fields affecting `equals`/`hashCode` stable; changing them while an element sits in the set can cause membership operations to behave unexpectedly.

## 4. To Distinguish “List” and “Set” Properly, Check Order and Duplicates

### 4.1. The List Collectors

`Collectors.toList()` and `Collectors.toUnmodifiableList()` both collect elements in the **Stream's encounter order**, if the source has an encounter order. If the source is `List.of("c", "a", "b", "a")`, the resulting list has order `[c, a, b, a]` and **still retains both `"a"` elements**.

There is no automatic sorting or deduplication. To sort, add `sorted(...)` before collecting; to deduplicate, add `distinct()` if appropriate for business semantics.

### 4.2. The Set Collectors

`Collectors.toSet()` and `Collectors.toUnmodifiableSet()` are both **unordered collectors**. The result contains unique elements per the `Set` contract with no iteration order guarantee, even when the source stream is ordered.

For example, from source `["c", "a", "b", "a"]`, the resulting set contains exactly `"a"`, `"b"`, `"c"`. Yet you must not assert that `set.iterator().next()` is `"c"` or that `set.toString()` equals a fixed string.

With `toUnmodifiableSet`, if the stream contains **multiple objects equal by `equals` yet with different identities**, the collector is allowed to preserve **an arbitrary representative**. If which representative is kept matters to business logic, define an explicit merge rule before collecting into a Set rather than relying on arbitrary selection.

### 4.3. What Effect Does `parallelStream()` Have?

With a stream having an encounter order such as a `List`'s stream, both List collectors still target a result **in encounter order**, even when the pipeline executes in parallel. Set results remain unordered.

Do not infer from `parallelStream().collect(Collectors.toList())` working properly that the **returned List is thread-safe**. The Stream framework manages the reduction/collection process; **the resulting collection after return** is not guaranteed by the collector to be safe when multiple threads mutate it concurrently.

## 5. Runnable Java 17+ Example: Practical Comparison

Save the file **`CollectorComparisonDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public class CollectorComparisonDemo {

    static String mutate(Runnable operation) {
        try {
            operation.run();
            return "allowed";
        } catch (UnsupportedOperationException ex) {
            return "blocked";
        }
    }

    public static void main(String[] args) {
        var source = List.of("c", "a", "b", "a");

        var ordinaryList = source.stream()
                .collect(Collectors.toList());

        var frozenList = source.stream()
                .collect(Collectors.toUnmodifiableList());

        var ordinarySet = source.stream()
                .collect(Collectors.toSet());

        var frozenSet = source.stream()
                .collect(Collectors.toUnmodifiableSet());

        System.out.println("ordinaryList=" + ordinaryList);
        System.out.println("frozenList=" + frozenList);

        // Do not print Set directly because iteration order is not guaranteed.
        System.out.println("ordinarySetMembers="
                + ordinarySet.equals(Set.of("a", "b", "c")));
        System.out.println("frozenSetMembers="
                + frozenSet.equals(Set.of("a", "b", "c")));

        System.out.println("frozenListMutation="
                + mutate(() -> frozenList.add("z")));
        System.out.println("frozenSetMutation="
                + mutate(() -> frozenSet.remove("a")));

        // When a mutable List is genuinely needed, pick an explicit factory.
        var mutableList = source.stream()
                .collect(Collectors.toCollection(ArrayList::new));
        mutableList.add("z");

        // When needing a unique set with first-appearance iteration order.
        var insertionSet = source.stream()
                .collect(Collectors.toCollection(LinkedHashSet::new));

        System.out.println("mutableList=" + mutableList);
        System.out.println("insertionSetOrder="
                + new ArrayList<>(insertionSet));

        var parallelList = source.parallelStream()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("parallelKeepsOrder="
                + parallelList.equals(source));
    }
}
```

Run:

```bash
javac --release 17 CollectorComparisonDemo.java
java CollectorComparisonDemo
```

**Exact stdout** (independent of Set iteration order):

```text
ordinaryList=[c, a, b, a]
frozenList=[c, a, b, a]
ordinarySetMembers=true
frozenSetMembers=true
frozenListMutation=blocked
frozenSetMutation=blocked
mutableList=[c, a, b, a, z]
insertionSetOrder=[c, a, b]
parallelKeepsOrder=true
```

Analysis:

1. `ordinaryList` and `frozenList` both keep encounter order and duplicate elements from the List source.
2. `ordinarySet` and `frozenSet` contain unique elements, so the check uses `Set.equals` without assuming iteration order.
3. Both mutator attempts on **unmodifiable** collections are blocked with `UnsupportedOperationException`. The `mutate` helper only displays the outcome for learning purposes—**not** an error-handling pattern to silently ignore updates in business logic.
4. `mutableList` is created via `toCollection(ArrayList::new)`, so `add` works per the `ArrayList` contract.
5. `insertionSet` is a `LinkedHashSet`; it iterates in first-insertion order, so `new ArrayList<>(insertionSet)` deterministically yields `[c, a, b]`.
6. `parallelList` uses `toUnmodifiableList` on an ordered List source, so the order matches the source.

**Why not test `ordinaryList.add("z")` to conclude `toList` is mutable?** Because that would only test the behavior of one specific implementation on a single run. This lesson emphasizes **public contracts**; if mutability is needed, choose `toCollection(...)`.

## 6. Null: Differences That Can Break Running Pipelines

### 6.1. Both Java 10 Collectors Reject Null

`Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()` **do not accept null elements**, and throw `NullPointerException` if the collector receives a null element. Watch out for this when a stream comes from:

- A mapping function that can return `null`;
- Data read from a legacy API allowing `null`;
- A source `List` or collection containing `null` elements;
- Using `map` to turn an incomplete record into `null`.

Do not build null test data with `List.of("a", null)`: `List.of` itself rejects null **before the stream is created**. Use `Arrays.asList` to construct illustrative data containing null, or another source that allows it.

### 6.2. Example Checking Null and `Stream.toList()`

Save the file **`CollectorEdgeCasesDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class CollectorEdgeCasesDemo {

    static String nullStatus(Supplier<?> action) {
        try {
            action.get();
            return "accepted";
        } catch (NullPointerException ex) {
            return "rejected";
        }
    }

    static String mutate(Runnable action) {
        try {
            action.run();
            return "allowed";
        } catch (UnsupportedOperationException ex) {
            return "blocked";
        }
    }

    static class Item {
        String status;

        Item(String status) {
            this.status = status;
        }
    }

    public static void main(String[] args) {
        var nullable = Arrays.asList("x", null, "y");

        System.out.println("unmodifiableListNull="
                + nullStatus(() -> nullable.stream()
                        .collect(Collectors.toUnmodifiableList())));

        System.out.println("unmodifiableSetNull="
                + nullStatus(() -> nullable.stream()
                        .collect(Collectors.toUnmodifiableSet())));

        var source = List.of("x", "y", "x");

        // Stream.toList() was added in Java 16.
        var newList = source.stream().toList();
        System.out.println("streamToListKeepsDuplicates="
                + newList.equals(source));
        System.out.println("streamToListMutation="
                + mutate(() -> newList.add("z")));

        // Unmodifiable collections do NOT deep-copy element objects.
        var item = new Item("draft");
        var result = List.of(item).stream()
                .collect(Collectors.toUnmodifiableList());
        item.status = "approved";
        System.out.println("elementStatus=" + result.get(0).status);
    }
}
```

```bash
javac --release 17 CollectorEdgeCasesDemo.java
java CollectorEdgeCasesDemo
```

```text
unmodifiableListNull=rejected
unmodifiableSetNull=rejected
streamToListKeepsDuplicates=true
streamToListMutation=blocked
elementStatus=approved
```

Explanation:

- Both `toUnmodifiable...` collectors throw `NullPointerException` when `null` is present.
- `Stream.toList()` is a **Java 16** terminal operation with an **unmodifiable** result list contract, keeping order and duplicates from the List source.
- `elementStatus=approved` proves the collector does not deep-copy the `Item` object. The List still has one element as before, yet the object's field can mutate.
- The example **does not** turn empirical observations of how `Collectors.toList/toSet` handle null into an API contract. If data can be null, establish an explicit handling rule before collecting.

### 6.3. Handling Null Correctly According to Business Rules

If the system wants to **drop** null elements and that is valid under business rules:

```java
var safe = nullable.stream()
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());
```

This is a code fragment inside a method, where `nullable` is a collection that may contain null and `Collectors` is imported.

However, if `null` indicates a data error that must be fixed, **do not silently filter**. Validate, report, or normalize at the data boundary per business rules. No “collector trick” replaces null-safe data design.

## 7. Difference Between `Collectors.toList()` and `Stream.toList()`

This is a major source of confusion in modern Java because **both contain `toList`**:

```java
var a = stream.collect(Collectors.toList()); // Collector: Java 8
var b = stream.toList();                      // Stream method: Java 16
```

These two lines are **illustrative snippets**, assuming `stream` is a suitable stream and each line uses a distinct stream; a single stream cannot execute a terminal operation twice. `Collectors` must be imported.

| Property | `stream.collect(Collectors.toList())` | `stream.toList()` |
|---|---|---|
| Introduced in | Java 8 | Java 16 |
| Guaranteed unmodifiable? | **Not guaranteed** | **Yes** |
| Result order | Encounter order if present | Encounter order if present |
| Preserves duplicates? | Yes | Yes |
| Can call `add` on the result? | **Should not rely on it** | **No**, throws `UnsupportedOperationException` |
| Requires `Collectors` import? | Yes | No |
| Implementation type | Not guaranteed | Not guaranteed |

If you want an unmodifiable result while using `collect` and targeting Java 10+, choose `Collectors.toUnmodifiableList()`. When targeting Java 16+, `stream.toList()` is often concise when you need an unmodifiable list and its contract fits.

**Do not assert they are identical regarding null and implementation.** `Collectors.toUnmodifiableList` has a **null-rejection** contract; `Stream.toList` has its own specification, and you should not project collector conditions onto the Stream method merely because both return unmodifiable lists. When handling null, verify requirements and check the actual API in use.

## 8. When You Genuinely Need a Mutable List or Mutable Set

### 8.1. Using `toCollection(ArrayList::new)`

```java
var editableNames = names.stream()
        .map(String::strip)
        .collect(Collectors.toCollection(ArrayList::new));

editableNames.add("New");
editableNames.remove("Old");
```

This is a code fragment requiring imports of `ArrayList` and `Collectors`, assuming `names` is a collection of strings. `toCollection(ArrayList::new)` explicitly states the **target type and mutability**, without betting on `Collectors.toList()`'s implementation.

### 8.2. Using `toCollection(HashSet::new)`

```java
var editableLabels = labels.stream()
        .collect(Collectors.toCollection(HashSet::new));

editableLabels.add("urgent");
```

This snippet requires `HashSet`/`Collectors` and a suitable `labels` variable. It intentionally creates a mutable `HashSet` to store unique elements; iteration order is not guaranteed.

### 8.3. Need Insertion Order in a Set: `LinkedHashSet`

```java
var insertionOrder = values.stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
```

This snippet requires `LinkedHashSet`, `Collectors`, and `values` from an ordered source. `LinkedHashSet` iterates in insertion order, preserving the first appearance of each element.

**Do not** use `Collectors.toSet()` or `toUnmodifiableSet()` expecting automatic insertion order. Both are unordered collectors.

If you want a **read-only set iterated in insertion order**, you can create a private `LinkedHashSet` and wrap it with `Collections.unmodifiableSet(...)`, provided that backing collection is never mutated or leaked elsewhere. This is an **unmodifiable view**, differing from `Set.copyOf`, which does not guarantee iteration order.

### 8.4. Need Sorted Order: Create a Source with a Comparator

```java
var sorted = values.stream()
        .collect(Collectors.toCollection(TreeSet::new));
```

This snippet requires `TreeSet` and `Collectors`, and requires elements to be mutually comparable in natural order. If a custom comparator is needed, pass `() -> new TreeSet<>(comparator)` with an already-declared `comparator`. Remember that `TreeSet` also determines element equivalence via the comparator, so it may deduplicate objects that the comparator treats as equal.

## 9. Setting the Right Contract When Exposing Data to Other Methods

Suppose a service returns `Set<String> permissions()`. If callers **must not modify the internal permissions list**, enforce the output contract using an unmodifiable set or an appropriately scoped immutable copy.

Example method fragment inside a class:

```java
static Set<String> effectivePermissions(List<String> rawPermissions) {
    return rawPermissions.stream()
            .map(String::strip)
            .filter(name -> !name.isEmpty())
            .collect(Collectors.toUnmodifiableSet());
}
```

This snippet requires importing `java.util.Set`, `java.util.List`, `Collectors`. `String.strip()` was added in Java 11; the method above targets **Java 17+**. If targeting Java 10, use string-processing APIs compatible with that target and desired semantics.

Advantages:
- Clearly signals recipients cannot arbitrarily call `add/remove`.
- Filtering and normalization rules are enforced right at the API boundary.
- The resulting set does not reflect structural changes to the source after collecting.
- Does not depend on a concrete implementation.

However, an unmodifiable set **is not** a security mechanism for authorization. Actual permission checks at enforcement points must still use trusted data and flows; the collector merely clarifies the **API data contract**.

For data where order matters (such as a list of workflow steps), return a `List` and choose `toUnmodifiableList` or `Stream.toList` appropriately, instead of using a `Set`.

## 10. Streams, Parallelism, Performance, and Thread Safety

### 10.1. Parallel Streams Do Not Make Sets Ordered

Both lines return an unmodifiable set of unique elements, yet **neither guarantees iteration order**:

```java
var first = names.stream()
        .collect(Collectors.toUnmodifiableSet());

var second = names.parallelStream()
        .collect(Collectors.toUnmodifiableSet());
```

This snippet requires `names` and `Collectors`. Do not compare `first.toString()` with `second.toString()` to conclude contents differ. Use `first.equals(second)` when comparing membership.

### 10.2. Collector Results Are Not Guaranteed Thread-Safe

The Javadoc of `Collectors.toList` and `toSet` does not promise thread safety of the returned collection. `toUnmodifiableList`/`toUnmodifiableSet` prevent mutators through the resulting collection, yet **do not** make mutable element objects safe for concurrent access.

The Stream framework can execute a parallel reduction without requiring you to add locks around standard collectors. That **is not** a promise that the resulting List/Set will subsequently be suitable for every concurrency scenario or nested object mutation.

### 10.3. Do Not Pick a Collector Based on Assumed Internal Optimizations

Do not apply a rule like “`toUnmodifiableList` is always faster than `toList`” or vice versa. Actual performance depends on data size, pipeline paths, implementation, and workload. When performance matters:
- Measure on the target JDK and realistic data;
- Treat mutable/unmodifiable needs as a **correctness contract first**;
- Avoid extra copies if the current API already returns suitable data;
- Never sacrifice ordering, null, or mutability semantics just to save a few characters.

## 11. Writing Stable Unit Tests

### 11.1. Testing List: Check Both Order and Duplicates

```java
var result = List.of("c", "a", "b", "a")
        .stream()
        .collect(Collectors.toUnmodifiableList());

if (!result.equals(List.of("c", "a", "b", "a"))) {
    throw new AssertionError("Wrong list order or duplicates");
}
```

This is a code fragment inside a method, requiring `List` and `Collectors`. `List.equals` compares order and corresponding elements, fitting a List from an ordered source.

### 11.2. Testing Set: Do Not Rely on Order

```java
var result = List.of("c", "a", "b", "a")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

if (!result.equals(Set.of("a", "b", "c"))) {
    throw new AssertionError("Wrong set members");
}
```

This snippet requires `List`, `Set`, `Collectors`. **Do not** check the first element via `iterator.next()` or expect a fixed-order `toString()` string.

### 11.3. Testing Unmodifiability: Mutation Must Be Blocked

```java
var result = List.of("a", "b")
        .stream()
        .collect(Collectors.toUnmodifiableList());

boolean blocked = false;
try {
    result.add("c");
} catch (UnsupportedOperationException expected) {
    blocked = true;
}

if (!blocked) {
    throw new AssertionError("Unmodifiable list allowed mutation");
}
```

This is a code fragment inside a method. With JUnit, you can replace it with `assertThrows(...)` if the project has the dependency.

**Do not write a test requiring `Collectors.toList()` to permit `add`**: mutability is not guaranteed. If code genuinely requires mutability, switch to `toCollection(ArrayList::new)` and test that behavior.

### 11.4. Testing Null: State the Contract Clearly

```java
var source = java.util.Arrays.asList("a", null, "b");

boolean rejected = false;
try {
    source.stream().collect(Collectors.toUnmodifiableSet());
} catch (NullPointerException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("Null should be rejected");
}
```

This snippet is valid inside a method with `Collectors` imported. Do not use `List.of("a", null, "b")` as the source because the `List.of` factory throws before the collector runs.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “`Collectors.toList` always returns a mutable `ArrayList`.” | Javadoc guarantees neither implementation type nor mutability. |
| “`Collectors.toSet` always returns a mutable `HashSet`.” | Implementation/mutability not guaranteed; this is an unordered collector. |
| “`toUnmodifiableList` is just another name for `toList`.” | No: it has an unmodifiable contract and rejects `null`. |
| “`toUnmodifiableSet` preserves input order.” | No: it is an unordered collector. |
| “The Set collector keeps duplicate elements too.” | No: the `Set` result contains one equivalent element per `equals`. |
| “`toUnmodifiableSet` keeps the first-appearing duplicate object.” | There is no guarantee which representative is kept when two objects are equal by `equals`. |
| “An unmodifiable Set makes all objects inside immutable.” | No: mutable objects can still change state. |
| “`Stream.toList()` has existed since Java 10.” | Wrong: `Stream.toList()` was added in Java 16. |
| “`Stream.toList()` and `Collectors.toList()` both guarantee mutability.” | Wrong: `Stream.toList()` guarantees **unmodifiable**; `Collectors.toList()` makes no guarantee. |
| “`toCollection(ArrayList::new)` is redundant because `toList` is always mutable.” | When a mutable `ArrayList` must be guaranteed, `toCollection(ArrayList::new)` makes that contract explicit. |
| “With a parallel stream, the list result is guaranteed thread-safe.” | Thread safety of the resulting collection is not guaranteed by standard collectors. |
| “You can use `Set.copyOf` to get a stable insertion order.” | Sets created by `copyOf` do not guarantee iteration order; use a structure or output step with an ordering contract. |

## 13. Selection Rules for Code Review

Ask questions in order:

1. **Need to preserve duplicates and order?** Use a List; if only membership and uniqueness are needed, consider a Set.
2. **Need an unmodifiable result?** If yes, choose `toUnmodifiableList`/`toUnmodifiableSet` or an equivalent API with a clear guarantee.
3. **Need to continue calling add/remove on the result?** If yes, choose `toCollection` with a mutable factory.
4. **Can data contain null?** Normalize/validate per business rules. Both `toUnmodifiable...` collectors reject null.
5. **Does the Set need insertion or sorted order?** Choose `LinkedHashSet`, `TreeSet`, or a sorted list—**do not** rely on `toSet`/`toUnmodifiableSet`.
6. **Are there mutable objects?** Evaluate data immutability and fields participating in `equals/hashCode`.
7. **What is the target Java level?** Java 10 supports `Collectors.toUnmodifiable...`; `Stream.toList` requires Java 16+; `String.strip` requires Java 11+.

Reasonable review comment:

> “This method returns a collection to the caller and requires the result not to be modified. `Collectors.toList()` does not guarantee unmodifiability; please use `Collectors.toUnmodifiableList()` (Java 10+) or `Stream.toList()` (Java 16+) depending on data null requirements.”

An insufficiently grounded comment:

> “Using `Collectors.toList()` is wrong and all occurrences must be replaced with `toUnmodifiableList()`.”

`toList` remains a standard, valid API when you do not require a specific mutability contract. Decisions should rest on code requirements, not mere style preference.

## 14. Self-Check Exercises

**Question 1.** Does `Collectors.toList()` guarantee returning a modifiable `ArrayList`?

**Answer:** No. Neither implementation type nor mutability is guaranteed.

**Question 2.** Which Java version introduced `Collectors.toUnmodifiableList()`, and how does it differ from `toList()`?

**Answer:** Java 10. It guarantees unmodifiability and rejects null; it preserves the stream's encounter order if present.

**Question 3.** How many elements does `List.of("c","a","c").stream().collect(Collectors.toUnmodifiableSet())` have?

**Answer:** Two elements, `"a"` and `"c"`. Iteration order is not guaranteed.

**Question 4.** Can you use `toSet()` if you need to guarantee preserving insertion order?

**Answer:** No. `toSet` is an unordered collector. You can use `toCollection(LinkedHashSet::new)` with an ordered stream.

**Question 5.** How does `Stream.toList()` differ from `Collectors.toList()` regarding mutability?

**Answer:** `Stream.toList()` (Java 16) always returns an unmodifiable list; `Collectors.toList()` (Java 8) makes no mutability guarantee.

**Question 6.** Two objects are equal by `equals` yet have different auxiliary fields. Does `toUnmodifiableSet` guarantee keeping the first object?

**Answer:** No. It may keep an arbitrary representative from the equal-element group.

**Question 7.** If you want an `ArrayList` so you can call `add` after collecting, what should you use?

**Answer:** `Collectors.toCollection(ArrayList::new)`, without relying on `Collectors.toList()`'s current implementation.

**Question 8.** Why does `Arrays.asList("a", null).stream().collect(Collectors.toUnmodifiableList())` throw `NullPointerException`?

**Answer:** This Java 10 collector does not accept null values. `Arrays.asList` allows null, so null reaches the collector.

**Question 9.** A `toUnmodifiableList` result holds a mutable object, and that object changes an attribute. Did the collector allow an illegal mutation?

**Answer:** No. The contract forbids mutating the **collection**, not deep-copying or freezing element objects.

**Question 10.** Is the result from `parallelStream().collect(Collectors.toList())` guaranteed to be thread-safe?

**Answer:** No. Parallel collection mechanics and thread safety of the resulting collection are two separate issues.

## 15. Official Sources

- [Oracle JDK 10 — `Collectors` API](https://docs.oracle.com/javase/10/docs/api/java/util/stream/Collectors.html): see `toList`, `toSet`, `toUnmodifiableList`, `toUnmodifiableSet`, and `Since: 10` entries.
- [Oracle Java SE 21 — `Collectors` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html): collector contracts still applicable in modern Java.
- [Oracle Java SE 21 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html#toList()): Java 16 terminal operation, unmodifiable list, and encounter order.
- [Oracle Java SE 21 — `Collectors.toCollection(Supplier)`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html#toCollection(java.util.function.Supplier)): creates a collection via the specified factory.
- [Oracle Java SE 21 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html): guidance on using unmodifiable collections in modern applications.
- [Oracle Java SE 21 — `Collection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collection.html): differences among unmodifiable collections, mutable collections, and views.

**Remember:** `Collectors.toList()` and `toSet()` **do not guarantee whether the result is mutable or unmodifiable**; `toUnmodifiableList()` and `toUnmodifiableSet()` (Java 10) **guarantee unmodifiability and reject null**. Both List collectors preserve encounter order if present, whereas both Set collectors are unordered and deduplicate. When a specific mutable collection is needed, use `toCollection(...)`; do not confuse `Collectors.toList()` with Java 16's `Stream.toList()`.