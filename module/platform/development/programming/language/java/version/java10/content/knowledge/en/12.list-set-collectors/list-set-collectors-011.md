# Limiting Implementation-Type Assumptions for List and Set Collector Results (Java 10+)

## 1. Core Focus: The Result Is `List`/`Set`, Not Necessarily `ArrayList`/`HashSet`

When processing Streams, Java offers several ways to accumulate elements into a *List* or *Set*. A common design mistake is seeing one run return an `ArrayList` or `HashSet` and treating that as an **API guarantee**:

```java
var items = stream.collect(java.util.stream.Collectors.toList());
var unique = stream.collect(java.util.stream.Collectors.toSet());
```

These two lines are illustrative code, with `stream` properly declared inside a method. Under the official contract of `Collectors.toList()` and `Collectors.toSet()`, **there are no guarantees on the concrete implementation class, mutability, serializability, or thread-safety of the returned collection**. Therefore, treat only what the API promises as program invariants.

For instance, with `toList()` you may use `List` interface operations permitted by the contract; you must not assert `items instanceof ArrayList` is always true. With `toSet()` you must not assert the resulting set is a `HashSet` or that iterating over it yields elements in the order observed on one run.

Since **Java 10**, `Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()` request an **unmodifiable result**. Since **Java 16**, `Stream.toList()` provides an **unmodifiable List** contract. None of these APIs grant code the right to depend on their concrete implementation class names.

This lesson focuses on limiting assumptions about **implementation types and result properties**, rather than merely learning collector syntax.

### After This Lesson, You Should Be Able To

1. Distinguish a collector's **declared return type**, **runtime implementation class**, and **behavioral contract**.
2. Avoid inferring mutability, iteration order, serialization, or thread-safety from an observed class name.
3. Accurately compare `Collectors.toList()`, `Collectors.toSet()`, `toUnmodifiableList()`, `toUnmodifiableSet()`, and `Stream.toList()`.
4. Use `Collectors.toCollection(Supplier)` when a project genuinely requires a concrete `ArrayList`, `LinkedHashSet`, or `TreeSet`.
5. Avoid fragile casts, conflating the collector's `toList` with the stream's `toList`, or depending on `Set` print order.
6. Design APIs favoring interfaces and stating precisely the guarantees that actually matter.

All rules in this lesson **still apply in modern Java**. Sections requiring versions newer than Java 10 are explicitly noted.

## 2. Three Concepts That Must Be Separated

Consider:

```java
java.util.List<String> names =
        java.util.stream.Stream.of("Ada", "Grace", "Linus")
                .collect(java.util.stream.Collectors.toList());
```

There are three layers:

- **Compile-time declared type:** `List<String>`. `Collectors.toList()` publishes its result via the `List<T>` interface.
- **Runtime object class:** some implementation of `List`. On a given JDK, you might observe a specific class name, yet **that observation does not become part of `Collectors.toList()`'s contract**.
- **Properties guaranteed by the API:** elements are placed into a `List` in the stream's encounter order, if such order exists; the collector documentation does not promise mutability or any specialized list capabilities.

Even if a current implementation uses `ArrayList` internally, a JDK vendor can change that implementation choice while still conforming to the specification. Therefore, never write logic depending on internal class names.

A collection **having static type `List`** does not imply every `List` mutator is supported either: Java Collections Framework interfaces define *optional operations*. A list documented as unmodifiable throws `UnsupportedOperationException` when mutated, even though `add`/`set` calls compile syntactically.

## 3. `Collectors.toList()`: Do Not Guess `ArrayList` or Mutable

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> result = Stream.of("c", "a", "b")
        .collect(Collectors.toList());

System.out.println(result); // [c, a, b]
```

This is **illustrative code inside a method body** with appropriate imports. For a stream with encounter order, the produced list holds elements in that order.

The official contract of `Collectors.toList()` **does not guarantee**:

- That the implementation class is `ArrayList`, `LinkedList`, or any other specific name.
- That `add`, `remove`, `set`, or `sort` are supported.
- That it can be serialized in a specific form or under specific conditions.
- That the resulting collection is thread-safe.

Typical mistake:

```java
var result = Stream.of("a", "b").collect(Collectors.toList());

// Contractually unsafe:
// java.util.ArrayList<String> concrete =
//         (java.util.ArrayList<String>) result;
//
// concrete.ensureCapacity(100);
```

The cast may succeed on one specific runtime if the object happens to be an `ArrayList`, yet throw `ClassCastException` when the implementation changes. `getClass()`, `instanceof ArrayList`, and class names shown in a debugger are **observational details**, not guarantees from the collector method.

### The Right Way When `ArrayList` Is Genuinely Needed

```java
java.util.ArrayList<String> editable =
        Stream.of("a", "b")
                .collect(Collectors.toCollection(
                        java.util.ArrayList::new));

editable.add("c");
editable.ensureCapacity(100); // Valid: both static type and object are ArrayList.
```

`toCollection(ArrayList::new)` instructs the collector to create the collection using the specified supplier. The method's generic signature lets you declare `ArrayList<String>` directly **without casting**; this is the contractually sound approach when class-specific methods are needed.

If no specific class is needed, **keep `List<T>` in signatures and use interface methods**. Reaching for `ArrayList` solely to get `add` may be unnecessary; if mutability is a constraint, you can explicitly copy via `new ArrayList<>(result)` where edits are needed.

## 4. `Collectors.toSet()`: Do Not Guess `HashSet` or Ordering

```java
var unique = java.util.stream.Stream.of("b", "a", "b", "c")
        .collect(java.util.stream.Collectors.toSet());

System.out.println(unique.size());       // 3
System.out.println(unique.contains("a")); // true
```

`Collectors.toSet()` puts elements into a `Set` and uses element equality so duplicates are not kept per the `Set` contract. Yet the specification does not promise:

- That the result is always a `HashSet`.
- That the result is mutable, serializable, or thread-safe.
- That iteration order matches the input stream order.
- That the result is naturally sorted or guarantees insertion order.

More importantly, `Collectors.toSet()` is an **unordered collector**. With stream `"b", "a", "b", "c"`, do not write tests directly depending on `unique.toString()` being `[a, b, c]` or `[b, a, c]`.

If you need to print results for testing and want a stable order for `String`s:

```java
var sortedForDisplay = new java.util.TreeSet<>(unique);
System.out.println(sortedForDisplay); // [a, b, c]
```

Constructing a `TreeSet` **is a separate conversion step**, not evidence that the default collector produced a `TreeSet`.

### When Insertion Order Must Be Preserved

```java
java.util.LinkedHashSet<String> ordered =
        java.util.stream.Stream.of("b", "a", "b", "c")
                .collect(java.util.stream.Collectors.toCollection(
                        java.util.LinkedHashSet::new));

System.out.println(ordered); // [b, a, c]
```

In this **sequential stream with encounter order** example, `LinkedHashSet` preserves insertion order, so the repeated `"b"` is not added a second time. If that is a product contract, specify `LinkedHashSet` explicitly instead of guessing `Collectors.toSet()`'s current behavior.

### When a `SortedSet` Is Needed

```java
java.util.TreeSet<String> alphabetically =
        java.util.stream.Stream.of("b", "a", "c")
                .collect(java.util.stream.Collectors.toCollection(
                        java.util.TreeSet::new));

System.out.println(alphabetically); // [a, b, c]
```

`TreeSet` applies natural ordering or a comparator. For custom element types, ensure they have suitable ordering; how `TreeSet`'s comparator determines equality can differ from how a hash-based set uses `equals()`. Do not replace `toSet()` with `TreeSet` just to know the class name if changing comparison semantics could drop data.

## 5. Java 10 Collectors: `toUnmodifiableList()` and `toUnmodifiableSet()`

These two collectors were introduced in **Java 10**, matching the module topic, and **remain current APIs**:

```java
var labels = java.util.stream.Stream.of("c", "a", "b")
        .collect(java.util.stream.Collectors.toUnmodifiableList());

var distinct = java.util.stream.Stream.of("b", "a", "b", "c")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

Guarantees:

- `labels` is an **unmodifiable `List`** preserving the stream's encounter order.
- `distinct` is an **unmodifiable `Set`**, dropping duplicates under `equals()`, **with no iteration order guarantee**.
- Structural mutation operations, such as `add`, `remove`, and `set`/`sort` on lists, are rejected.
- Both collectors **do not accept `null` elements**: receiving null throws `NullPointerException`.
- You should not infer a concrete class name for their results. Rely on the **unmodifiable contract**, not implementation details.

Examples of rejected operations:

```java
// labels.add("d");    // UnsupportedOperationException
// labels.set(0, "x"); // UnsupportedOperationException
// distinct.add("d");  // UnsupportedOperationException
```

The commented lines are **intentionally invalid at runtime**, not instructions for editing the collection. To build a new version:

```java
var editable = new java.util.ArrayList<>(labels);
editable.add("d");

var nextUnmodifiable = java.util.List.copyOf(editable);
```

`List.copyOf` has also existed since Java 10. It creates a new unmodifiable structural snapshot from the edited list; it does not make the original `labels` mutable.

### With `toUnmodifiableSet()`, Which Equal Duplicate Is Kept?

The `Collectors.toUnmodifiableSet()` documentation clearly states: if the input has elements equal under equality semantics, the collector may **arbitrarily preserve any element from the duplicate group**.

For objects whose `equals()/hashCode()` depend only on ID while display fields differ, do not rely on whether the **first** or **last** object is retained. If the product needs a specific merge rule (such as preferring the latest update), define that policy before creating the Set or use another structure allowing explicit merging.

Safe assertions should only verify that two objects with the same ID collapse to one element, without assuming which `label` field remains.

## 6. Easy to Confuse: `Stream.toList()` Is Not `Collectors.toList()`

Two syntaxes:

```java
var fromCollector = java.util.stream.Stream.of("a", "b")
        .collect(java.util.stream.Collectors.toList());

var fromStream = java.util.stream.Stream.of("a", "b")
        .toList();
```

They look similar with `toList` yet have **different contracts**:

| API | Since | Declared return interface | Mutability guaranteed? |
| --- | --- | --- | --- |
| `Collectors.toList()` | Java 8 | `List<T>` | **No guarantee of mutable or unmodifiable** |
| `Collectors.toSet()` | Java 8 | `Set<T>` | **No guarantee of mutable or unmodifiable** |
| `Collectors.toUnmodifiableList()` | Java 10 | `List<T>` | **Guaranteed unmodifiable** |
| `Collectors.toUnmodifiableSet()` | Java 10 | `Set<T>` | **Guaranteed unmodifiable** |
| `Stream.toList()` | Java 16 | `List<T>` | **Guaranteed unmodifiable** |
| `Collectors.toCollection(ArrayList::new)` | Java 8 | `ArrayList<T>` | Mutable per `ArrayList` contract |
| `Collectors.toCollection(LinkedHashSet::new)` | Java 8 | `LinkedHashSet<T>` | Mutable, iterates in insertion order |

For `Stream.toList()`, the Javadoc also states **no guarantee on implementation class or serializability**. The returned instance **may be value-based**; do not rely on `==`, identity hash code, or synchronization based on object identity.

**Do not infer that `Stream.toList()` returns a mutable `ArrayList`** from its name or a debugger example. If code needs `add` or `set`:

```java
var editable = new java.util.ArrayList<>(
        java.util.stream.Stream.of("a", "b").toList());

editable.add("c");
```

Since `Stream.toList()` was added in Java 16, this snippet targets Java 17+, whereas on Java 10 use `Collectors.toCollection(ArrayList::new)` or `Collectors.toUnmodifiableList()` as needed.

## 7. Ordering Limits: List Differs from Set

Ordering is part of **List**'s contract when a stream has encounter order; it is not a property you automatically inherit when switching to a **Set**.

```java
var list = java.util.stream.Stream.of("c", "a", "b")
        .collect(java.util.stream.Collectors.toList());

System.out.println(list); // [c, a, b]
```

A stream created from `List` or `Stream.of(...)` has an encounter order. `Collectors.toList` and `toUnmodifiableList` preserve element order accordingly. `Stream.toList()` also preserves encounter order if present.

With a set:

```java
var set = java.util.stream.Stream.of("c", "a", "b")
        .collect(java.util.stream.Collectors.toSet());
```

Do not rely on `set`'s iteration order. Even if one run happens to print `[a, b, c]`, that order is not a contract.

Choices when order matters:

- **Insertion order:** `toCollection(LinkedHashSet::new)` from a stream with encounter order.
- **Comparator-sorted order:** `toCollection(TreeSet::new)` or a `TreeSet` with a comparator passed to the supplier.
- **Keep both duplicates and order:** use `List`, not `Set`.
- **Deterministic presentation:** take a separate sorted copy for display, avoiding coupling UI logic to Set's unguaranteed implementation.

Do not confuse “an ordered stream” with “every collector must preserve order”; `toSet()` and `toUnmodifiableSet()` are specified as **unordered collectors**.

## 8. Null Limits: Do Not Equate Different APIs

`Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()` **reject `null` elements** per specification:

```java
// Both calls throw NullPointerException at runtime:
//
// Stream.of("A", (String) null)
//       .collect(Collectors.toUnmodifiableList());
//
// Stream.of("A", (String) null)
//       .collect(Collectors.toUnmodifiableSet());
```

This does not mean all ways of creating `List`/`Set` share the same null policy. If data can be absent, choose an explicit policy: validate, filter intentionally, map to an appropriate value type, or pick a collection compatible with that requirement.

Do not mass-replace `Collectors.toList()` with `toUnmodifiableList()` without checking nullable inputs: besides mutator restrictions, the **null contract** can also change.

An intentional filter:

```java
var safeNames = java.util.stream.Stream.of(
        "A", null, "B")
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

Dropping `null` is only right if business rules allow it; if `null` represents a meaningful state, handle it differently. Especially with mutable objects, an unmodifiable collection does not automatically create **deep immutability** for element objects.

## 9. Do Not Infer Serialization and Thread Safety from the Debugger

Once the Javadoc states **no guarantee of serializability/thread safety**, a passing test on one JDK version does not turn those properties into guarantees. Even if on one run an object:

- returns `true` for `instanceof java.io.Serializable`; or
- has a class name looking like `ArrayList`/`HashSet`; or
- passes a small multithreaded test,

the conclusion “every result from this collector is serializable/thread-safe” remains **invalid**.

If stable serialization across system boundaries is needed, use DTOs/formats with clear contracts and pick a controlled data structure. If concurrent access is needed, design concurrency via ownership, synchronization, immutable elements, or appropriate concurrent collections; do not guess from a stream using `parallel()` or a collector working in a parallel pipeline.

`Collectors.toCollection(ArrayList::new)` also **does not make `ArrayList` thread-safe**. The supplier controls the **collection class**, not a concurrency contract.

## 10. Why Doesn't `var` Fix Wrong Assumptions?

Since this is a Java 10 module, many declarations use `var`. Yet `var` infers solely from the **static type of the initializer expression**:

```java
var unknownImplementation = java.util.stream.Stream.of("a", "b")
        .collect(java.util.stream.Collectors.toList());

var controlledImplementation = java.util.stream.Stream.of("a", "b")
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
```

- `unknownImplementation` has static type `List<String>`. `var` does not inspect the runtime object to change the type to `ArrayList<String>`.
- `controlledImplementation` is inferred to have static type `ArrayList<String>` thanks to the generic signature and `toCollection`'s supplier.
- When a collector's type is an interface, avoid casting down to an implementation just to call specialized methods. When a concrete implementation is truly required by an algorithm, **state it directly in the collector**.

The following **does not compile** if uncommented:

```java
// unknownImplementation.ensureCapacity(100);
// Because static type List has no ensureCapacity().
```

Whereas:

```java
controlledImplementation.ensureCapacity(100); // Valid.
```

Do not infer types from what the IDE displays as the runtime class while debugging. The distinction between **static type** and **runtime implementation** remains just as meaningful as with explicit Java type declarations.

## 11. Complete Java 17+ Example: Testing Contracts Instead of Class Names

Create the file **`CollectorImplementationContractDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class CollectorImplementationContractDemo {
    static final class Token {
        final String id;
        final String label;

        Token(String id, String label) {
            this.id = id;
            this.label = label;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Token token && id.equals(token.id);
        }

        @Override
        public int hashCode() {
            return Objects.hash(id);
        }
    }

    private static void tryEdit(String name, Runnable change) {
        try {
            change.run();
            System.out.println(name + "=success");
        } catch (UnsupportedOperationException ex) {
            System.out.println(name + "=UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        List<String> defaultList = Stream.of("c", "a", "b")
                .collect(Collectors.toList());
        Set<String> defaultSet = Stream.of("b", "a", "b", "c")
                .collect(Collectors.toSet());

        System.out.println("toList=" + defaultList);
        System.out.println("toSet sorted view=" + new TreeSet<>(defaultSet));

        ArrayList<String> editableList = Stream.of("c", "a", "b")
                .collect(Collectors.toCollection(ArrayList::new));
        editableList.add("d");
        editableList.sort(Comparator.naturalOrder());
        System.out.println("ArrayList controlled=" + editableList);

        LinkedHashSet<String> insertionOrder = Stream.of("b", "a", "b", "c")
                .collect(Collectors.toCollection(LinkedHashSet::new));
        insertionOrder.add("d");
        System.out.println("LinkedHashSet controlled=" + insertionOrder);

        List<String> noEditList = Stream.of("c", "a", "b")
                .collect(Collectors.toUnmodifiableList());
        Set<String> noEditSet = Stream.of("b", "a", "b", "c")
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("unmodifiableList=" + noEditList);
        System.out.println("unmodifiableSet size=" + noEditSet.size());
        tryEdit("unmodifiableList.add", () -> noEditList.add("d"));
        tryEdit("unmodifiableSet.add", () -> noEditSet.add("d"));

        List<String> streamResult = Stream.of("c", "a", "b").toList();
        System.out.println("Stream.toList=" + streamResult);
        tryEdit("Stream.toList.set", () -> streamResult.set(0, "x"));

        ArrayList<String> fromUnmodifiable = new ArrayList<>(streamResult);
        fromUnmodifiable.set(0, "x");
        System.out.println("mutable copy=" + fromUnmodifiable);

        var first = new Token("ID-1", "first");
        var second = new Token("ID-1", "second");
        var duplicates = Stream.of(first, second)
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("equal tokens retained=" + duplicates.size());

        try {
            Stream.of("a", (String) null)
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println("unmodifiableList null=NullPointerException");
        }

        try {
            Stream.of("a", (String) null)
                    .collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException ex) {
            System.out.println("unmodifiableSet null=NullPointerException");
        }
    }
}
```

Compile for Java 17 (uses `Stream.toList()` and pattern matching for `instanceof`):

```bash
javac --release 17 CollectorImplementationContractDemo.java
java CollectorImplementationContractDemo
```

Exact verified output:

```text
toList=[c, a, b]
toSet sorted view=[a, b, c]
ArrayList controlled=[a, b, c, d]
LinkedHashSet controlled=[b, a, c, d]
unmodifiableList=[c, a, b]
unmodifiableSet size=3
unmodifiableList.add=UnsupportedOperationException
unmodifiableSet.add=UnsupportedOperationException
Stream.toList=[c, a, b]
Stream.toList.set=UnsupportedOperationException
mutable copy=[x, a, b]
equal tokens retained=1
unmodifiableList null=NullPointerException
unmodifiableSet null=NullPointerException
```

Exact explanation:

1. `toList=[c, a, b]` shows data from a stream with encounter order is stored in order. **Do not** rely on this to determine the implementation class name.
2. `toSet sorted view=[a, b, c]` is the result of **explicitly creating a `TreeSet` from the default set solely for display**; it does not prove `Collectors.toSet()` returned a `TreeSet`.
3. `ArrayList controlled` illustrates supplier `ArrayList::new`: `add` and `sort` work per `ArrayList`'s contract.
4. `LinkedHashSet controlled` preserves insertion order in the sequential pipeline and keeps only one `"b"` element.
5. `toUnmodifiableList` and `toUnmodifiableSet` have guaranteed unmodifiable behavior; `add` attempts intentionally trigger errors.
6. `Stream.toList()` from Java 16 also disallows `set`; to modify, construct a new `ArrayList`.
7. Two `Token` objects sharing `id` with different `label`s are considered equal; `toUnmodifiableSet` keeps one object. The program **does not print which label was kept** because the spec does not promise first or last.
8. Both unmodifiable collectors reject `null` elements.

The run command uses Java 17, yet the collectors introduced in Java 10 remain valid knowledge on newer JDKs. For projects capped at Java 10, omit the `Stream.toList()` call and replace `instanceof Token token` with classic check-and-cast syntax; the principles for `Collectors.toList/toSet/toCollection/toUnmodifiable*` do not change.

## 12. Choosing the API Matching the Contract You Actually Need

| Need | Suitable API | Reason |
| --- | --- | --- |
| Accumulate into a list without depending on implementation | `collect(Collectors.toList())` | `List` interface, element order follows encounter order |
| Accumulate into a set without depending on implementation/order | `collect(Collectors.toSet())` | `Set` interface, removes duplicates per contract |
| Want an **unmodifiable** list since Java 10 | `collect(Collectors.toUnmodifiableList())` | Clear unmodifiable contract, rejects `null` |
| Want an **unmodifiable** set since Java 10 | `collect(Collectors.toUnmodifiableSet())` | Unmodifiable, rejects `null` |
| Want an unmodifiable list on Java 16+ | `stream.toList()` | Direct syntax, blocks mutators |
| Need an explicitly editable `ArrayList` | `collect(Collectors.toCollection(ArrayList::new))` | Deterministic supplier and return type |
| Need a `LinkedHashSet` in insertion order | `collect(Collectors.toCollection(LinkedHashSet::new))` | Explicit implementation, preserves insertion order |
| Need a sorted `TreeSet` | `collect(Collectors.toCollection(TreeSet::new))` | Sorted set and clear comparison rules |
| Received an unmodifiable result yet need a private editable copy | `new ArrayList<>(result)` or `new LinkedHashSet<>(result)` | Copies into a separate mutable object |

If the system does not need class-specific traits, **do not depend on a concrete class**. When a class is a genuine requirement of an algorithm, express that requirement in code in the manner published by the Javadoc, rather than relying on casts or runtime observations.

## 13. Common Code-Review Mistakes

### 13.1. Casting `toList()` Results to `ArrayList`

```java
var list = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toList());

// ClassCastException risk due to no concrete type guarantee:
// java.util.ArrayList<String> assumed =
//         (java.util.ArrayList<String>) list;
```

Replace with `toCollection(ArrayList::new)` or use constructor `new ArrayList<>(list)`. No cast is needed when a supplier is used.

### 13.2. Thinking `toSet()` Always Returns `HashSet`

Wrong. That is merely an observable implementation, not an API contract. The collector method is also documented as **unordered**. Use `toCollection(HashSet::new)` when `HashSet` specifically is needed, `LinkedHashSet::new` when insertion order is needed, or `TreeSet::new` when sorting is needed.

### 13.3. Thinking `Collectors.toList()` Is Guaranteed Mutable

Wrong. The Javadoc states **mutability is not guaranteed**. If modification is required, create a mutable collection via an explicit supplier or constructor.

### 13.4. Thinking Both `toList` Names Share the Same Contract

Wrong. Java 16's `Stream.toList()` **guarantees unmodifiable**, whereas `Collectors.toList()` guarantees neither mutable nor unmodifiable. Swapping one for the other can cause an `add` call that previously worked on one runtime to fail with `UnsupportedOperationException`.

### 13.5. Using a `Set` Result to Assert Display Order

Wrong. `toSet()` and `toUnmodifiableSet()` are unordered collectors. If order is a product requirement, choose a suitable collection upfront or sort an independent display copy.

### 13.6. Assuming `toUnmodifiableSet()` Always Picks the First Duplicate

Wrong. When two objects are `equals()` yet differ in display fields, the collector may retain an **arbitrary** copy. An explicit merge policy before collecting is needed if which copy remains matters.

### 13.7. Seeing an Implementation Is `Serializable` and Assuming Data Is Always Serializable

Wrong. Collectors that do not promise serialization are not an abstraction for a stable storage format; when serialization is needed, check the contract of each type and all elements.

### 13.8. Thinking an Unmodifiable Collection Makes Elements Immutable

Wrong. A list or set may disallow edits through its interface while element objects remain mutable. If a Set element's `equals()/hashCode()` depends on mutable fields, mutations can break set consistency. Choose immutable elements when a truly stable dataset is required.

### 13.9. Assuming `parallelStream()` Makes the Resulting Collection Thread-Safe

Wrong. Parallel accumulation mechanisms and thread-safety of the **final collection** are two distinct matters. If sharing a mutable collection across multiple threads, design synchronization/ownership explicitly.

## 14. Checklist When Writing and Reviewing Collectors

- [ ] Code relies only on `List`/`Set` APIs if the collector does not guarantee a concrete implementation.
- [ ] Does not cast `Collectors.toList()` output to `ArrayList` or `toSet()` output to `HashSet` based on a debugging observation.
- [ ] When a concrete class is needed, uses `toCollection(Supplier)` with the target class.
- [ ] When mutability is needed, chooses a mutable collection type or explicitly creates a mutable copy.
- [ ] When unmodifiability is needed, chooses `toUnmodifiableList/Set` (Java 10+) or `Stream.toList()` (Java 16+) appropriately.
- [ ] Accurately identifies the `null` policy of each API; does not swap collectors blindly on nullable data.
- [ ] Does not rely on iteration order of a Set built by an unordered collector.
- [ ] If Set elements can duplicate under `equals()`, pre-collection handling/merging is defined if which copy remains matters.
- [ ] Does not use `getClass()`, `==`, or serialization to assume guarantees omitted from Javadoc.
- [ ] Does not treat a mutable result collection as automatically thread-safe.
- [ ] Element object immutability has been evaluated separately, not conflated with unmodifiable collections.
- [ ] Tests verify **required behavior** rather than an incidental implementation name on one JDK.

## 15. Self-Check Questions

**Question 1.** Does `Collectors.toList()` guarantee returning an `ArrayList`?

**Answer:** No. It returns a `List` and guarantees no concrete implementation class, mutability, serializability, or thread-safety.

**Question 2.** If you need to call `ensureCapacity()` on the result, what should you write?

**Answer:** Use `collect(Collectors.toCollection(ArrayList::new))` to obtain an actual `ArrayList`, or explicitly construct `new ArrayList<>(result)`. Do not cast the default result based on assumptions.

**Question 3.** With stream `"b", "a", "b"`, can you guarantee `Collectors.toSet()` iterates in `"b", "a"` order?

**Answer:** No. `toSet()` is an unordered collector. For insertion order, use `toCollection(LinkedHashSet::new)` from a stream with encounter order.

**Question 4.** Were `Collectors.toUnmodifiableList()` and `Stream.toList()` introduced in the same Java version?

**Answer:** No. The unmodifiable list collector arrived in Java 10; the direct `Stream.toList()` method arrived in Java 16. Both return unmodifiable lists, yet you should not assume they share the same implementation class.

**Question 5.** Calling `add` on `Collectors.toList()` currently succeeds. Can production code rely on that behavior?

**Answer:** No. The collector specification does not guarantee mutability; if a mutable list is wanted, request it explicitly via `toCollection(ArrayList::new)`.

**Question 6.** Two objects share the same ID under `equals()` yet have different labels and are passed into `toUnmodifiableSet()`. Is there a guarantee which label is kept?

**Answer:** No. The collector picks an arbitrary duplicate element. If which copy remains matters, resolve it beforehand using explicit business rules.

**Question 7.** Does `toUnmodifiableList()` silently drop `null` elements or allow keeping them?

**Answer:** Neither. This collector rejects `null` with `NullPointerException`. Handle null per business rules before collecting.

**Question 8.** Why does printing `new TreeSet<>(resultSet)` not prove `Collectors.toSet()` is a sorted collector?

**Answer:** The order comes from constructing **a new `TreeSet`**, not from the Set produced by the default collector.

**Question 9.** Does `var result = stream.collect(Collectors.toList());` infer static type `ArrayList` if the runtime happens to use `ArrayList`?

**Answer:** No. `var` uses the expression's declared type, i.e., `List<T>`. Only with `toCollection(ArrayList::new)` can the inferred return type be `ArrayList<T>`.

**Question 10.** Can the result of `toCollection(ArrayList::new)` be shared across multiple threads without synchronization because the collector supports parallel streams?

**Answer:** No. `ArrayList` is not inherently thread-safe; how data is collected and how the result is accessed afterward are two separate concerns.

## Official Documentation Still Applicable

- [Java SE — `Collectors.toList`, `toSet`, `toCollection`, `toUnmodifiableList`, `toUnmodifiableSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): result type contracts, stability, mutability, and unordered collectors.
- [Java SE — `Stream.toList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable list since Java 16, no guarantee on implementation type or serializability.
- [Java SE — `Collection`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): optional mutators, unmodifiable collections, and differences from deep immutability.
- [Java SE — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): creating an unmodifiable snapshot from a collection.
- [Java SE — `LinkedHashSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashSet.html): guarantees insertion-order iteration.
- [Java SE — `TreeSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): sorted set using natural ordering or a comparator.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): characteristics of `toUnmodifiable*`, iteration order, and arbitrary selection of duplicates.