# SequencedSet and Combining Uniqueness with Encounter Order

In Java 21, `SequencedSet<E>` combines two properties: each element appears only once like any `Set`, while the encounter order is well-defined like a sequenced collection. As a result, applications can both guarantee uniqueness and directly operate on the first and last elements of the set.

`SequencedSet` was added in Java 21 via JEP 431 — Sequenced Collections. It is a finalized API that can be used normally without enabling Preview features.

## 1. Why Do We Need SequencedSet?

A `Set` ensures there are no two duplicate elements according to `equals()`, but the `Set` interface does not commit to a common encounter order across all implementations. For example, `HashSet` does not guarantee a stable iteration order matching insertion order.

`LinkedHashSet` maintains insertion order, but prior to Java 21, code often had to rely on concrete implementation types or manually convert the collection to another structure to operate on both ends. `SequencedSet` provides a unified contract for collections that are both unique and ordered.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

static SequencedSet<String> createTags() {
    SequencedSet<String> tags = new LinkedHashSet<>();
    tags.addLast("java");
    tags.addLast("backend");
    tags.addLast("cloud");
    return tags;
}
```

`LinkedHashSet` is a familiar implementation of `SequencedSet` that preserves encounter order by insertion order. Declaring variables with the `SequencedSet` interface helps calling code clearly express the need for ordering and two-ended operations.

## 2. Two Coexisting Properties: Uniqueness and Encounter Order

`SequencedSet` extends both `Set<E>` and `SequencedCollection<E>`. Therefore:

- **Uniqueness:** an element cannot appear multiple times in the set; duplicate detection follows the `Set` contract.
- **Encounter order:** when iterating over the set, elements appear in a well-defined order determined by the implementation.
- **Two-ended operations:** elements can be read, added, or removed at the front and back when the implementation supports the corresponding operation.
- **Reverse iteration:** a view representing the same set in the reversed encounter order can be obtained.

Encounter order does not mean every implementation uses insertion order. `LinkedHashSet` uses insertion order; a `SortedSet` such as `TreeSet` uses an order determined by a comparator or natural ordering.

## 3. Two-Ended Operations API

`SequencedSet` inherits methods from `SequencedCollection`. Commonly used methods:

| Method | Meaning |
|---|---|
| `addFirst(E e)` | Adds the element at the beginning of the encounter order |
| `addLast(E e)` | Adds the element at the end of the encounter order |
| `getFirst()` | Retrieves the first element without removing it |
| `getLast()` | Retrieves the last element without removing it |
| `removeFirst()` | Retrieves and removes the first element |
| `removeLast()` | Retrieves and removes the last element |
| `reversed()` | Returns a view with reversed encounter order |

Example with a list of priority tags:

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

static void manageTags() {
    SequencedSet<String> tags = new LinkedHashSet<>();
    tags.addLast("java");
    tags.addLast("backend");
    tags.addLast("cloud");

    tags.addFirst("urgent");
    tags.addLast("java");

    System.out.println(tags);
    // [urgent, backend, cloud, java]

    System.out.println(tags.getFirst()); // urgent
    System.out.println(tags.getLast());  // java

    tags.removeFirst();
    tags.removeLast();
    System.out.println(tags);
    // [backend, cloud]
}
```

Notably, `java` already exists in the set. Calling `addLast("java")` does not create a duplicate; with `LinkedHashSet`, the existing element is moved to the end of the encounter order. Similarly, `addFirst` can move an existing element to the front.

`getFirst()`, `getLast()`, `removeFirst()`, and `removeLast()` throw `NoSuchElementException` if the set is empty. Adding or removing at either end are optional operations; implementations that do not support modification may throw `UnsupportedOperationException`.

## 4. Distinguishing add, addFirst, and addLast

`Set.add(E)` follows the `Set` insertion contract: if the element is already present, the method returns `false` and does not add a duplicate. With `LinkedHashSet`, a regular `add` call for an existing element does not move that element in the encounter order.

`addFirst` and `addLast` have explicit positional semantics. With implementations that support repositioning such as `LinkedHashSet`, if the element already exists, the method moves it to the beginning or end instead of creating a duplicate element.

```java
static void compareInsertionOperations() {
    SequencedSet<String> names = new LinkedHashSet<>();
    names.addLast("An");
    names.addLast("Binh");
    names.addLast("Chi");

    names.add("An");
    System.out.println(names);
    // [An, Binh, Chi] — position unchanged

    names.addLast("An");
    System.out.println(names);
    // [Binh, Chi, An] — An is moved to the end
}
```

Therefore, choose `add` when you only need to ensure an element is present; use `addFirst` or `addLast` when first/last ordering is part of the business requirement.

## 5. reversed() Creates a Reverse-Ordered View

`reversed()` returns a `SequencedSet<E>` representing the same elements in reversed encounter order. This is a view backed by the original set, not an independent copy: allowed modifications made through the view are reflected in the original set and vice versa.

```java
static void useReverseView() {
    SequencedSet<String> original = new LinkedHashSet<>();
    original.addLast("first");
    original.addLast("middle");
    original.addLast("last");

    SequencedSet<String> reverse = original.reversed();
    System.out.println(reverse);
    // [last, middle, first]

    reverse.addFirst("newest");
    System.out.println(original);
    // [first, middle, last, newest]
}
```

In the reversed view, `addFirst` corresponds to adding at the end of the original set; `addLast` corresponds to adding at the beginning of the original set. Likewise, `getFirst`, `getLast`, `removeFirst`, and `removeLast` are interpreted according to the view's encounter order.

When you only need to iterate in reverse, you can use it directly:

```java
for (String name : original.reversed()) {
    System.out.println(name);
}
```

The view shares the same mutability characteristics as the backing implementation. If the original set does not allow modification, you should not assume the reversed view is modifiable.

## 6. Set Equality Does Not Compare Encounter Order

Although `SequencedSet` has a defined iteration order, it preserves the equality contract of `Set`: two sets are equal if they contain the same elements, regardless of encounter order. `hashCode()` also does not make ordering part of the set's identity.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

static void compareSets() {
    SequencedSet<String> first =
            new LinkedHashSet<>(List.of("An", "Binh"));
    SequencedSet<String> second =
            new LinkedHashSet<>(List.of("Binh", "An"));

    System.out.println(first.equals(second)); // true
    System.out.println(List.copyOf(first).equals(List.copyOf(second)));
    // false: List equality takes order into account
}
```

This is an important distinction in business design. If order is only used for display or iteration, set equality may be appropriate. If order is part of the data that needs to be compared, convert the encounter order into an order-sensitive equality type such as `List`, or define a corresponding comparison yourself.

## 7. Implementations and Limitations to Know

| Type or Implementation | Encounter Order | Notes |
|---|---|---|
| `LinkedHashSet` | Insertion order, adjustable at both ends | Supports `addFirst` and `addLast`; an existing element is moved to the requested position |
| `TreeSet` / `SortedSet` | Order by comparator or natural ordering | Order is determined by sorting rules; does not support forcing an element to the front/end with `addFirst` or `addLast` |
| `HashSet` | No guaranteed encounter order | Not an implementation to rely on for the `SequencedSet` contract |
| Unmodifiable sequenced set | Encounter order provided by the implementation | Mutating operations may throw `UnsupportedOperationException` |

`SortedSet` extends `SequencedSet` in Java 21. This allows using the common API to read the first/last elements and iterate in reverse, while the order remains determined by the comparator. Adding at either end does not fit a structure that must maintain sorted order, so those methods may be unsupported.

Not every `Set` is a `SequencedSet`. If an API only declares a return type of `Set<E>`, callers cannot assume `getFirst()`, `addFirst()`, or `reversed()` exist. Use an implementation with a defined encounter order and declare the `SequencedSet` contract when that capability is part of the API requirement.

## 8. Practical Example: Prioritized Recipient Set

A notification queue may need to deduplicate recipients while still preserving processing order. `SequencedSet` fits when each recipient should appear only once and the application can move high-priority recipients to the front.

```java
import java.util.LinkedHashSet;
import java.util.SequencedSet;

static void prioritizeRecipients() {
    SequencedSet<String> recipients = new LinkedHashSet<>();
    recipients.addLast("team-a@example.test");
    recipients.addLast("team-b@example.test");
    recipients.addLast("team-c@example.test");

    // team-c is already present, but needs to be processed first.
    recipients.addFirst("team-c@example.test");

    for (String recipient : recipients) {
        System.out.println(recipient);
    }
    // team-c, team-a, team-b
}
```

In a real application, elements can be recipient IDs or value objects instead of string email addresses. Make sure the element type's `equals()` and `hashCode()` accurately reflect the business concept of duplication; if two objects share the same ID but `equals()` does not recognize them as equal, the set can still contain both.

## 9. When Should You Use SequencedSet?

Use `SequencedSet` when you simultaneously need to:

- Remove duplicate elements according to set equality.
- Maintain a defined encounter order for iteration, display, or processing.
- Read, add, or remove elements at both ends or iterate in reverse through the same API.
- Communicate a clear contract to callers that iteration order is meaningful.

Do not choose `SequencedSet` just because you need any `Set`. If order is meaningless, `Set` may suffice. If duplicate elements are needed or equality must depend on order, choose another more suitable data structure.

## 10. Using with Java 21

`SequencedSet` belongs to `java.util` and has been available since Java 21. Examples can be compiled with release 21:

```bash
javac --release 21 -d out src/SequencedSetDemo.java
java -cp out SequencedSetDemo
```

`--enable-preview` is not required. If the project uses Maven or Gradle, set the compiler release/toolchain to 21 to use the proper API and verify source code against Java 21.

## 11. References

- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html)
- [Java SE 21 API — SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html)
- [Java SE 21 API — Set](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html)
