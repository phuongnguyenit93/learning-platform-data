# Difference in Duplicate Handling Between `Set.copyOf` and `Set.of` in Java

> **Java 10 Focus:** `Set.copyOf(Collection)` was added in Java 10, while `Set.of(...)` has existed since Java 9. Both APIs remain in use on supported modern JDKs. The most important difference: **`Set.of` rejects duplicate elements with an exception; `Set.copyOf` accepts an input collection containing duplicates and retains only one representative of each group of equal elements.**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Predict accurately when `Set.of(...)` throws `IllegalArgumentException` and why `Set.copyOf(...)` does not do so merely because the input has duplicates.
2. Understand "duplicate" in a `Set` according to `equals`/`hashCode`, not simply having the same object reference or looking identical when printed.
3. Explain why `Set.copyOf` may keep **any** element from a group of elements considered equal, so its result must not be used to pick the "first" or "last" record.
4. Use the right method: `Set.of(element1, element2, ...)` to declare a fixed set of predetermined elements, `Set.copyOf(collection)` to convert an existing collection into an unmodifiable set.
5. Properly handle `null`, unguaranteed iteration order, source mutation after copying, and the distinction between "unmodifiable" and "deeply immutable".
6. Choose between a **fail-on-duplicates** strategy or a **deduplicate** strategy based on business contracts, verified with a complete Java example.

## 2. Core Rule in 30 Seconds

```java
// There are three elements in the List, but the value "A" appears twice.
var source = java.util.List.of("A", "B", "A");

// Java 10: allows a source with duplicates and keeps only distinct elements.
var copied = java.util.Set.copyOf(source);
System.out.println(copied.size());      // 2
System.out.println(copied.contains("A")); // true

// Java 9+: specifying duplicates directly in Set.of is a runtime error.
var direct = java.util.Set.of("A", "B", "A");
// If the last line executes: IllegalArgumentException.
```

The snippet above intentionally places the throwing `Set.of` line at the end for contrast; it is not a complete program that runs to completion without catching the exception. The lab program in section 7 handles the exceptions and produces deterministic output.

**Do not confuse:** both calls **compile cleanly**. The `IllegalArgumentException` from `Set.of("A", "B", "A")` happens **at runtime when creating the Set**, not as a syntax error or generic error during `javac` compilation.

### Comparison Table

| Criterion | `Set.of(e1, e2, ...)` | `Set.copyOf(collection)` |
| --- | --- | --- |
| Introduced | **Java 9** | **Java 10** |
| Input form | Individual elements (or an array via varargs) | A `Collection<? extends E>` |
| Two elements equal by `equals` | **Throws `IllegalArgumentException`** | **Does not throw for duplicates; deduplicates** |
| Group of equal elements differing in identity/state outside `equals` | No result created: rejected | Retains **an arbitrary element** from the group |
| `null` element | **Throws `NullPointerException`** | **Throws `NullPointerException`** |
| Passed-in collection/array is `null` | With a null varargs array, may throw `NullPointerException` | Throws `NullPointerException` when `collection == null` |
| Can `add`/`remove` on the result? | No: `UnsupportedOperationException` | No: `UnsupportedOperationException` |
| Iteration order | Not guaranteed | Not guaranteed |
| Mutable source changes after creation | Not applicable to standalone element list; element objects themselves can still be mutable | **Structural** changes to the source collection are not reflected in the resulting Set |
| When to use | Explicitly declared set of elements; duplicates mean misconfiguration or bad data | Converting a List/Collection into a set of unique values; duplicates are acceptable |

Note: `Set.copyOf` only guarantees a snapshot of the source's **membership**, not a deep copy of the member objects themselves.

## 3. Why Does `Set.of` Reject While `Set.copyOf` Deduplicates?

### 3.1. `Set.of` Is Meant for Creating a Set from an Explicitly Specified List of Elements

```java
var roles = java.util.Set.of("USER", "ADMIN", "EDITOR");
```

The contract of this call is "create an unmodifiable set containing exactly the specified elements." If a developer specifies the same element twice, it may be a configuration mistake, a wrong constant, or an accidental duplicate. `Set.of` chooses a **fail-fast** strategy: failing immediately with `IllegalArgumentException` rather than silently dropping items.

```java
java.util.Set.of("USER", "USER"); // Compiles; throws IllegalArgumentException at runtime.
```

This rule applies across the 0–10 parameter overloads and the varargs form for any number of elements, not just 2 or 3 arguments. For data supplied from an array, `Set.of(array)` also rejects duplicate elements within the array.

### 3.2. `Set.copyOf` Takes a Collection — A Source That May Validly Contain Duplicates

```java
var requests = java.util.List.of("READ", "WRITE", "READ");
var permissions = java.util.Set.copyOf(requests);
System.out.println(permissions.size()); // 2
```

A `List` permits duplicate elements. When converting it to a `Set`, the goal is usually to obtain the **distinct values**. Under the `Set.copyOf` contract, duplicate elements in the source are collapsed into a single representative without throwing an exception solely for duplicates.

This does not mean `Set.copyOf` is a **uniqueness validation tool**. If business logic forbids entering two identical permissions, using `Set.copyOf` alone will hide the error signal. You must check for duplicates and report an error **before** creating the snapshot, or use a Set creation path that intentionally rejects duplicates.

### 3.3. When the Source Is Already a Set

```java
var mutable = new java.util.HashSet<>(java.util.List.of("A", "B", "A"));
var result = java.util.Set.copyOf(mutable);
System.out.println(mutable.size()); // 2
System.out.println(result.size());  // 2
```

`HashSet` already deduplicated when constructed; `Set.copyOf` does not have extra duplicates to remove. Still, it remains useful for publishing an **unmodifiable** collection. Do not rely on `copyOf` always creating a new object: if the source is already a suitable unmodifiable Set, the JVM/JDK may reuse the instance. The contract to rely on is value equality, unmodifiability, and membership snapshot, **not `==` comparison**.

## 4. "Duplicate" Is Determined by `equals` and `hashCode`

### 4.1. Two Distinct Objects Can Still Be Duplicates

```java
var a = new String("Java");
var b = new String("Java");

System.out.println(a == b);      // false: two distinct objects
System.out.println(a.equals(b));  // true: equal String content
```

`Set.of(a, b)` throws `IllegalArgumentException` because the two strings are **equal according to `equals`**, even though `a != b`. `Set.copyOf(List.of(a, b))` returns a Set with `size() == 1`. This is a property of `Set`, not Java comparing references only.

A typical `Set` uses `equals` to detect duplicate elements; hash-based implementations require `hashCode` to obey its contract: **if two objects are equal by `equals`, their hash codes must be equal**.

### 4.2. Depending on the Domain Object, "Equal" Has Different Meanings

Suppose a `Ticket` class has two fields `id` and `label`, yet `equals`/`hashCode` inspect only `id`:

```java
var first = new Ticket("T1", "first");
var second = new Ticket("T1", "second");

System.out.println(first.equals(second)); // true
```

The two objects differ in `label`, yet the Set considers them duplicates because they share `id`. When running:

```java
var unique = java.util.Set.copyOf(java.util.List.of(first, second));
```

`unique` has **one** element; however, Javadoc allows it to retain **any** of the elements considered equal. Therefore, printing `unique.iterator().next().label` and asserting strictly `"first"` or `"second"` is a test **not guaranteed by the contract**.

In the lab program below, we only check `size` and `contains(new Ticket("T1", ...))` to keep output reliable across JDKs.

### 4.3. What If You Need to Explicitly Pick the "First" or "Last" Record?

If business logic requires choosing the first record by `id`, do not leave it to `Set.copyOf`:

```java
var firstById = new java.util.LinkedHashMap<String, Ticket>();
for (var ticket : ticketsInEncounterOrder) {
    firstById.putIfAbsent(ticket.id, ticket);
}
```

This is an **illustrative snippet inside a method**, assuming `ticketsInEncounterOrder` is a `List<Ticket>` and `Ticket` is defined as in the lab program. `putIfAbsent` preserves the value associated with the first encounter of each `id` provided values are non-`null`; the input list has a clear order.

If you want to prefer the last record, the rule can be `lastById.put(ticket.id, ticket)` while iterating in order, provided that matches the business policy. You can publish `Map.copyOf(firstById)` once data is settled (mutable element values still require consideration). **Do not use `Set.copyOf` to decide precedence.**

### 4.4. Distinguishing `equals` from Sort Ordering

For example, `new BigDecimal("1.0")` and `new BigDecimal("1.00")` compare numerically equal via `compareTo`, yet are **not equal by `equals`** because their scales differ. A `Set.of` call can hold both under `BigDecimal`'s equality contract.

This matters when deduplicating financial data: you must clearly define "duplicate" as the same domain object, same code, or same normalized value. If comparisons must follow a domain rule different from `equals`, normalize the data or use an appropriate key/structure **before** building the Set.

## 5. Do Not Use `Set.of(collection)` to Convert a Collection to a Set

Very common mistake:

```java
var list = java.util.List.of("A", "B", "A");
var wrong = java.util.Set.of(list);      // Set<List<String>> with ONE element, which is list.
var right = java.util.Set.copyOf(list);  // Set<String> with TWO elements A, B.

System.out.println(wrong.size()); // 1
System.out.println(right.size()); // 2
```

`Set.of` accepts **elements**; it has no overload taking a `Collection` and unpacking its elements. When passing a `List` as a **single argument**, the element of the Set is the **List** itself. `Set.copyOf(list)` is the right way to convert elements of a List into an unmodifiable Set.

If you have an **array** of elements, `Set.of(array)` uses the varargs overload (the array represents the elements to add) and **still rejects duplicates**:

```java
String[] array = {"A", "B", "A"};
java.util.Set.of(array); // Throws IllegalArgumentException.
```

This is a memorable difference between `Set.of(aCollection)` and `Set.of(anArray)`. With primitive arrays, note that generics/varargs will not auto-box each element the way a `String[]` works; use a suitable reference element type or perform an explicit conversion.

## 6. Common Rules That Still Must Be Followed

### 6.1. `null` Is Rejected by Both APIs

```java
var nullable = new java.util.ArrayList<String>();
nullable.add(null);

java.util.Set.copyOf(nullable);      // NullPointerException.
java.util.Set.of("A", (String) null); // NullPointerException.
```

`Set.copyOf` does not turn `null` into "a valid distinct element"; it rejects it. `Set.of` does the same. When a source may have missing data, decide on a policy: reject the input, drop `null` elements when allowed, or use a domain type representing "absent value". Do not hide errors by silently dropping `null` if business rules require reporting an error.

Also distinguish `Set.copyOf(null)` (the source collection itself is `null`) from `Set.copyOf(collectionContainingNull)` (contains a `null` element); both violate the contract and throw `NullPointerException`.

### 6.2. The Result of Both Is Unmodifiable

```java
var copied = java.util.Set.copyOf(java.util.List.of("A", "B"));
copied.add("C");   // Throws UnsupportedOperationException at runtime.
copied.remove("A"); // Also disallowed.
```

Do not confuse "unmodifiable" with a `final Set<String>` reference: `final` only prevents reassigning the reference; it does not determine whether the collection supports `add`/`remove`.

If a mutable Set is needed, use `new HashSet<>(source)`, or `new LinkedHashSet<>(source)` when the contract requires insertion order. They deduplicate according to Set rules while **allowing additions and removals**.

### 6.3. Iteration Order Is Not Guaranteed

```java
var letters = java.util.Set.copyOf(java.util.List.of("B", "A", "B"));
System.out.println(letters.size());        // 2
System.out.println(letters.contains("A")); // true
```

Do not assert that `letters.iterator()` always returns `"B"` before `"A"`. `Set.of` and `Set.copyOf` do not promise an iteration order; `Set.toString()` output depends on iteration order and is therefore unsuitable for order-based snapshot tests.

When testing:

- Use `size()`, `contains(...)`, or `set.equals(expectedSet)`.
- Do not pin expectations to `Set.toString()` or element position.
- If display order is a requirement, use a `List` or a structure with a clear ordering contract, and convert to a Set only when the business semantics is strictly uniqueness.

### 6.4. `Set.copyOf` Is a Structural Snapshot, Not a Deep Copy

```java
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var snapshot = java.util.Set.copyOf(source);
source.add("C");

System.out.println(snapshot.contains("C")); // false
```

When elements are added to or removed from the source collection after creation, the resulting set does not reflect those changes. However, if an element has mutable state, the same object is still held by the snapshot; mutating element properties can be observed and can even cause inconsistent behavior if `equals`/`hashCode` depend on the mutated property.

Recommendation: for elements used as Set keys/identifiers, prefer **objects immutable in the fields participating in `equals`/`hashCode`**. When a deeply immutable snapshot is needed, perform defensive copying or map to immutable value objects before calling `Set.copyOf`.

### 6.5. A Call May Return the Same Instance

If the source is already an unmodifiable Set, `Set.copyOf` may reuse the instance instead of copying. Do not test `copy == source` as a business requirement; instances from `Set.of`/`copyOf` have value-based semantics and their identity should not be used as synchronization locks.

## 7. Runnable Java Lab: Full Comparison of Both Creation Methods

### 7.1. Setup

Use a modern JDK distribution **currently supported with security updates** (such as JDK 21 or 25 LTS from an appropriate vendor). `Set.copyOf` has been available since Java 10 and still applies today; `Set.of` has been available since Java 9. Installing an old Java 10 runtime is not required.

```bash
java -version
javac -version
```

Save the entire program below as **`DuplicateSetLab.java`**. The filename matches the `public class` name.

### 7.2. Complete Source Code

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public class DuplicateSetLab {
    static final class Ticket {
        final String id;
        final String label;

        Ticket(String id, String label) {
            this.id = id;
            this.label = label;
        }

        // Per domain contract, Tickets are duplicates when they have the same id.
        @Override
        public boolean equals(Object obj) {
            return obj instanceof Ticket && id.equals(((Ticket) obj).id);
        }

        @Override
        public int hashCode() {
            return id.hashCode();
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B", "A"));
        var copied = Set.copyOf(source);

        System.out.println("source size: " + source.size());
        System.out.println("copy size: " + copied.size());
        System.out.println("copy contains A: " + copied.contains("A"));

        try {
            Set.of("A", "B", "A");
        } catch (IllegalArgumentException ex) {
            System.out.println("Set.of duplicate: IllegalArgumentException");
        }

        var literal = Set.of("A", "B");
        System.out.println("same members: " + copied.equals(literal));

        source.add("C");
        System.out.println("snapshot contains C: " + copied.contains("C"));

        try {
            copied.add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("copy add: UnsupportedOperationException");
        }

        // Two distinct Ticket instances that equals/hashCode treat as duplicates.
        var candidates = List.of(
                new Ticket("T1", "first"),
                new Ticket("T1", "second"));
        var selected = Set.copyOf(candidates);

        System.out.println("equal objects size: " + selected.size());
        System.out.println("equal objects lookup: "
                + selected.contains(new Ticket("T1", "lookup")));

        // If picking the first element is required, design that rule explicitly.
        var firstById = new LinkedHashMap<String, Ticket>();
        for (var candidate : candidates) {
            firstById.putIfAbsent(candidate.id, candidate);
        }
        System.out.println("explicit first label: "
                + firstById.get("T1").label);

        var nullable = new ArrayList<String>();
        nullable.add(null);
        try {
            Set.copyOf(nullable);
        } catch (NullPointerException ex) {
            System.out.println("Set.copyOf null: NullPointerException");
        }

        try {
            Set.of("A", (String) null);
        } catch (NullPointerException ex) {
            System.out.println("Set.of null: NullPointerException");
        }

        var collected = List.of("A", "A", "B").stream()
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("collector size: " + collected.size());
    }
}
```

Compile and run in the directory containing the file:

```bash
javac DuplicateSetLab.java
java DuplicateSetLab
```

### 7.3. Exact Stdout

```text
source size: 3
copy size: 2
copy contains A: true
Set.of duplicate: IllegalArgumentException
same members: true
snapshot contains C: false
copy add: UnsupportedOperationException
equal objects size: 1
equal objects lookup: true
explicit first label: first
Set.copyOf null: NullPointerException
Set.of null: NullPointerException
collector size: 2
```

These are **13 verifiable output lines** independent of Set iteration order or which representative object the JDK picks in an equal-element group. The lab catches the expected exceptions with `try`/`catch` so the program runs to completion.

### 7.4. Explanation of Each Output Group

1. **Three inputs → two values:** `source` contains `"A","B","A"`, so `size()==3`. `Set.copyOf(source)` deduplicates by `equals` and has `size()==2`; `contains("A")` is `true`.
2. **`Set.of` fails fast:** passing the same three values directly to `Set.of` causes `IllegalArgumentException`. This is a **runtime** error, not a compiler error.
3. **Equal set contents:** `copied.equals(Set.of("A","B"))` is `true` regardless of how the Set is implemented or iterated.
4. **Snapshot of source:** after `source.add("C")`, `copied.contains("C")` remains `false` because the copied Set is not a live view of the source list.
5. **Unmodifiable:** `copied.add("D")` throws `UnsupportedOperationException`. Having a mutable `ArrayList` as input does not make the copied result mutable.
6. **Domain-object duplicates:** two `Ticket` instances with the same `id` and different `label` have `equals==true`, so only one remains in the result; `contains(new Ticket("T1", "lookup"))` returns `true` due to the same `id`. Do not guess whether the representative keeps `"first"` or `"second"`.
7. **Record selection order must be explicit:** looping with `LinkedHashMap.putIfAbsent` over the ordered `List` ensures `firstById.get("T1").label` is always `"first"` in this scenario. It is **not** read from the representative chosen by `Set.copyOf`.
8. **`null`:** both separate calls throw `NullPointerException`. Catching by the expected exception type verifies the contract without relying on exception message text, which can vary across JDKs.
9. **Java 10 collector:** `Collectors.toUnmodifiableSet` also accepts duplicate elements in a Stream and keeps distinct elements, yielding `size()==2`. This collector was added in Java 10; unlike `toUnmodifiableMap`, which has its own duplicate **key** rules.

## 8. Choosing the Right API for the Business Contract

### Case A — Set of Constants / Configured Permissions Must Not Duplicate

```java
static final Set<String> SUPPORTED_STATES =
        Set.of("NEW", "READY", "DONE");
```

This snippet is a **field declaration inside a class**, not a full program. When a duplicate element is accidentally typed into the literal, `Set.of` fails immediately when the expression is evaluated. This fits when **duplicates must be treated as a bug**.

Caution: if a field is initialized during class loading and the error is unhandled, class initialization can fail; that is still a helpful outcome for catching bad configuration, though it should be tested.

### Case B — Input List Has Duplicates, Business Wants Unique Permissions

```java
// Inside a method, requests is a validated Collection<String>.
Set<String> unique = Set.copyOf(requests);
```

Use `Set.copyOf` if collapsing equal values is **desired** (such as permission sets, feature flags, category tags). Consider `null` handling and ensure proper normalization before collapsing if domain rules care about case or whitespace.

### Case C — Input List Has Duplicates, and Duplicates Must Error

If receiving a `List<String> requests` whose contract requires every value to be distinct, validate **before** converting to a set:

```java
// Illustrative snippet inside a method; requests has type List<String>.
var seen = new java.util.HashSet<String>();
for (var value : requests) {
    java.util.Objects.requireNonNull(value, "permission must not be null");
    if (!seen.add(value)) {
        throw new IllegalArgumentException("Duplicate permission: " + value);
    }
}
var unique = Set.copyOf(seen);
```

This explicitly states which duplicate was rejected, and can include line/item details if the application needs them. If the input is a string array or a null-checked list, a shortcut is `Set.of(requests.toArray(new String[0]))` to apply `Set.of`'s fail-fast policy; unlike `Set.of(requests)`, which creates a Set containing **a single List**.

### Case D — Wanting to Modify the Set After Creation

```java
var mutable = new java.util.HashSet<>(
        java.util.List.of("A", "B", "A")); // HashSet<String>, size == 2.
mutable.add("C");                         // Valid.
```

`Set.copyOf` and `Set.of` are not designed for adding/removing elements after creation. If an unmodifiable snapshot is needed **after** construction, use `Set.copyOf(mutable)` at publication time. Avoid calling `copyOf` after every single `add` unless there is an explicit versioning requirement.

### Case E — Need to Keep Duplicates and Order

When "every occurrence" has meaning (such as order line items or event logs), **do not use a Set**. Keep a `List`:

```java
var events = java.util.List.of("LOGIN", "LOGIN", "LOGOUT");
System.out.println(events.size()); // 3
```

If an unmodifiable snapshot of a source List is needed, choose `List.copyOf(source)`: it keeps occurrences and does not deduplicate. Converting a List to a Set discards information that cannot be recovered from the Set.

## 9. Relationship with `Collectors.toUnmodifiableSet()`

In addition to `Set.copyOf`, Java 10 introduced a collector producing an unmodifiable set:

```java
var distinct = java.util.List.of("A", "A", "B").stream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
System.out.println(distinct.size()); // 2
```

Like `Set.copyOf`, this collector **does not throw an error merely for duplicate elements**. If elements differ in identity yet are equal by `equals`, which representative is retained is **also not guaranteed**. It fits when the result needs **uniqueness** without needing to audit where duplicates came from.

By contrast, `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` throws `IllegalStateException` on duplicate keys when no merge function is provided. Do not generalize Map's duplicate-key rules to `Set.copyOf` or `toUnmodifiableSet`.

If you need a deterministic precedence policy for deduplication on a Stream, look into `distinct()` on an **ordered stream**, or group by key with an explicit merge rule. Do not call `Set.copyOf` and try to deduce which original element was selected.

## 10. Common Mistakes

| Claim / Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `Set.of("A","A")` deduplicates automatically | Throws `IllegalArgumentException` at runtime | Use `Set.copyOf(List.of("A","A"))` when merging duplicates is allowed. |
| Thinking `Set.copyOf(list)` validates that data is unique | Duplicate data is collapsed, hiding error signals | Check for duplicates and throw before `copyOf` if business rules forbid them. |
| Thinking `Set.of(list)` converts a List into a Set of values | Creates a Set containing **one List object** | Use `Set.copyOf(list)`, or convert to an array if `Set.of` semantics is desired. |
| Thinking two objects with different references cannot be duplicates | `equals` may return `true` | Understand and inspect `equals`/`hashCode` of the element type. |
| Relying on `copyOf` to keep the first element | Representative selection varies by implementation | Choose first/last with your own rule before publishing the result. |
| Relying on `Set.toString()` to preserve input order | Iteration order of `Set.of`/`copyOf` is unspecified | Test using `contains`/`size`/`equals`. |
| `null` present in input | `NullPointerException` in both APIs | Validate or normalize `null` according to contract. |
| Calling `add`/`remove` on the result | `UnsupportedOperationException` | Use `HashSet` or `LinkedHashSet` when mutability is needed. |
| Assuming `Set.copyOf` deep-copies elements | Mutable elements remain shared | Use immutable value objects or defensive copying. |
| Using `HashSet` to decide which element "wins" on duplicates | Selection behavior is not a business contract | Iterate the source List and select explicitly via Map/merge. |
| Calling `Set.copyOf` on a source with inconsistent `equals`/`hashCode` | Set can behave unpredictably | Fix the equality contract and prefer immutable keys/values. |

## 11. Practice Exercises (with Answers)

### Exercise 1 — Predict Results and Exceptions

```java
var list = java.util.List.of("red", "blue", "red");
var a = java.util.Set.copyOf(list);
var b = java.util.Set.of("red", "blue", "red");
```

**Answer:** `a.size()==2`. The line creating `b` throws `IllegalArgumentException` at runtime. Both lines are syntactically valid at compile time. Do not predict the order of `a`.

### Exercise 2 — `Set.of(list)` vs `Set.copyOf(list)`

```java
var list = java.util.List.of("A", "B", "A");
var a = java.util.Set.of(list);
var b = java.util.Set.copyOf(list);
```

**Answer:** `a` is a `Set<List<String>>` with one element `list`. `b` is a `Set<String>` containing two distinct values `A` and `B`. No exception is thrown by `Set.of(list)` because it only receives **one element**, even though the List inside contains duplicates.

### Exercise 3 — Distinguishing Equality and Identity

Given `a = new String("X")`, `b = new String("X")`. `a == b` is `false` while `a.equals(b)` is `true`. What happens with `Set.of(a,b)`? What happens with `Set.copyOf(List.of(a,b))`?

**Answer:** `Set.of(a,b)` throws `IllegalArgumentException`. `Set.copyOf(...)` has `size()==1`. You do not need to care whether the retained representative has identity `a` or `b`.

### Exercise 4 — When Duplicates Are Forbidden by Business Rules

Input is `List.of("ADMIN","USER","ADMIN")` and the contract requires **no duplicates**. Is using `Set.copyOf` right or wrong?

**Answer:** Insufficient, because `Set.copyOf` will silently collapse duplicates. Use a `HashSet.add` loop checking the return value (`false` on duplicate), throw an error reporting the issue, and only then publish a snapshot.

### Exercise 5 — Null Error

```java
var list = new java.util.ArrayList<String>();
list.add("A");
list.add(null);
java.util.Set.copyOf(list);
```

**Answer:** `NullPointerException`. `Set.of("A", (String)null)` also throws `NullPointerException`. There is no "keep one null" behavior as some mutable Set implementations might permit.

### Exercise 6 — Does the Result Preserve Order?

`Set.copyOf(List.of("C","B","A","C"))` can be tested with `size()==3`, `contains("A")`, `contains("B")`, and `contains("C")`. Should you assert `toString()` equals `[C, B, A]`?

**Answer:** No. `Set.copyOf` does not guarantee iteration order. If ordering matters, also maintain an ordered List model or use a structure with an explicit ordering contract.

### Exercise 7 — Which Element Is Selected?

Two `Ticket` instances share the same `id` yet have different `label` values. Can `Set.copyOf(List.of(first, second))` be used to retrieve the record with label `first`?

**Answer:** Not guaranteed. Javadoc states an arbitrary representative is kept. If "first wins" is required, iterate the List in order + `LinkedHashMap.putIfAbsent` as shown in the lab.

### Exercise 8 — Choosing a Collector or Copy

Data comes from a `Stream<String>` and an unmodifiable set is needed. `Collectors.toUnmodifiableSet()` can be used; it removes duplicates. If the result is already a List/Collection and an unmodifiable Set is needed, `Set.copyOf(collection)` expresses the intent more directly. Neither is appropriate when duplicates must trigger an error without an explicit validation step.

### Checklist

- [ ] State the difference between **`Set.of`: fails on duplicates** and **`Set.copyOf`: accepts and deduplicates**.
- [ ] Distinguish Java 9 (`Set.of`) and Java 10 (`Set.copyOf`) without relying on legacy knowledge.
- [ ] Distinguish a Set of **one List** from a Set of **the elements inside the List**.
- [ ] Understand the role of `equals`/`hashCode`; do not use `==` to define duplicates in a Set.
- [ ] Do not depend on which duplicate representative is kept or on the iteration order of the resulting Set.
- [ ] Know both APIs reject `null` and produce an unmodifiable set.
- [ ] Understand that a membership snapshot is not a deep copy of elements.
- [ ] Choose `Set.copyOf` when duplicates are valid; validate separately or use `Set.of` when duplicates are errors.
- [ ] Run `DuplicateSetLab.java` and verify the exact **13 lines of stdout**.
- [ ] Write test assertions based on `size`/`contains`/`equals` rather than display order.

## 12. Practical Summary

Choose `Set.of(...)` when you want to immediately build a small set from **predetermined** elements, and when specifying duplicates is an error you want to catch early. Choose `Set.copyOf(collection)` when you have a source collection that may contain duplicates and **the business meaning is to keep distinct elements** in an unmodifiable form. If duplicates indicate a problem (repeated input, misconfigured permissions, duplicate codes), do not let `copyOf` hide them; check and fail before merging.

Keep three additional points straight: `null` is still forbidden, `equals` defines what counts as a duplicate, and `Set.copyOf` must not be used as a "first wins" selector. These contracts remain fully intact on modern JDKs.

## Official Documentation

- [Oracle Java 25 API — Set, `of` and `copyOf` sections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): describes exceptions on duplicates, `null`, arbitrary representative, and unmodifiability.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): explains the behavior when converting a `List` with duplicates via `Set.copyOf` and how to publish unmodifiable collections.
- [Oracle Java 25 API — Collectors.toUnmodifiableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()): collector producing an unmodifiable Set from a Stream; duplicate element handling.
- [Oracle Java 25 API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List` permits duplicate elements, suited when every occurrence carries meaning.
- [Oracle Java 25 API — HashSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashSet.html): mutable structure enforcing Set uniqueness rules.
