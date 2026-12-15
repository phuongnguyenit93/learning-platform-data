# Reversing Twice and Verifying Ordering According to Contract

In Java 21, collections with an encounter order provide the `reversed()` method to view the same data in reverse order. The result is a view linked to the original collection. Under the Sequenced Collections API contract, calling `reversed()` on that view returns the original collection itself.

When testing, three things must be distinguished: the order promised by the implementation, the reversed view, and the snapshot used for comparison. In particular, `Set.equals()` and `Map.equals()` do not compare encounter order, so they cannot be used directly to prove that a sequenced set or sequenced map has the expected order.

## 1. `reversed()` Reverses the Existing Encounter Order

`reversed()` does not sort elements by value. It reverses the encounter order that the collection currently provides. For example, if a list has order `An`, `Binh`, `Chi`, the reversed view traverses `Chi`, `Binh`, `An`.

```java
import java.util.ArrayList;
import java.util.List;

static void showReverse() {
    List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
    List<String> reverse = names.reversed();

    System.out.println(names);   // [An, Binh, Chi]
    System.out.println(reverse); // [Chi, Binh, An]
}
```

The view retains the same elements. No full element copy occurs merely from calling `reversed()`; the collection is observed in the opposite encounter order direction.

## 2. `reversed().reversed()` Returns the Original Collection

The `SequencedCollection.reversed()` contract specifies that the returned view has a `reversed()` method returning the original collection. Thus, reversing twice restores the exact original collection rather than creating a second copy.

```java
import java.util.ArrayList;
import java.util.List;

static void reverseTwice() {
    List<String> original = new ArrayList<>(List.of("A", "B", "C"));

    List<String> once = original.reversed();
    List<String> twice = once.reversed();

    System.out.println(once);   // [C, B, A]
    System.out.println(twice);  // [A, B, C]
    System.out.println(twice == original); // true
}
```

The `==` comparison in the example verifies object identity: the doubly reversed view returns the exact reference of the original collection per the API contract. This is the appropriate check for this specific guarantee; it differs from checking whether two collections have the same elements using `equals()`.

## 3. The Reverse View Is Linked to the Original Collection

The view returned by `reversed()` is backed by the original collection. Changes through one side are reflected when observing the other side, provided the implementation supports the corresponding modification operation.

```java
import java.util.ArrayList;
import java.util.List;

static void modifyThroughReverseView() {
    List<String> original = new ArrayList<>(List.of("first", "middle", "last"));
    List<String> reverse = original.reversed();

    reverse.set(0, "new-last");
    System.out.println(original);
    // [first, middle, new-last]

    original.add("newest");
    System.out.println(reverse);
    // [newest, new-last, middle, first]
}
```

`set(0, ...)` on the reversed view changes the last element of the original list. When an element is added to the end of the original list, that element appears at the front of the reversed view.

Do not treat a reverse view as an immutable snapshot. If an independent capture of the encounter order at a point in time is needed, create a separate snapshot.

## 4. Creating a Snapshot to Verify Ordering

With `List`, `List.copyOf()` creates an unmodifiable list containing elements in the encounter order at snapshot creation time. A snapshot can be used to compare against an expected order:

```java
import java.util.ArrayList;
import java.util.List;

static void verifyListOrder() {
    List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

    List<String> expected = List.of("Chi", "Binh", "An");
    List<String> actual = List.copyOf(names.reversed());

    if (!expected.equals(actual)) {
        throw new AssertionError("Unexpected encounter order: " + actual);
    }
}
```

The snapshot is a shallow copy and does not change when the original collection is updated afterward. If the elements inside are mutable objects, the snapshot still holds the same references to those objects; it only fixes the structure and order of the snapshot list.

`List.copyOf()` does not accept `null` elements. If the source collection allows `null` and the data might contain that value, use a suitable copy such as `new ArrayList<>(source.reversed())` instead of `List.copyOf()`.

## 5. Why Does `Set.equals()` Not Check Ordering?

`SequencedSet` is both a `Set` and a `SequencedCollection`. Although it has an encounter order, it still preserves the equality contract of `Set`: two sets are equal if they contain the same elements, regardless of order. Therefore, a set and its reversed view are normally equal according to `equals()`.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

static void verifySetOrder() {
    SequencedSet<String> names =
            new LinkedHashSet<>(List.of("An", "Binh", "Chi"));
    SequencedSet<String> reverse = names.reversed();

    System.out.println(names.equals(reverse)); // true

    List<String> expected = List.of("Chi", "Binh", "An");
    List<String> actual = List.copyOf(reverse);
    System.out.println(expected.equals(actual)); // true
}
```

`names.equals(reverse)` only confirms that both sets have the same elements. `List.copyOf(reverse)` converts the encounter order into a list; list equality considers positions, so that comparison properly verifies the order that needs to be confirmed.

`Set.hashCode()` is also defined independently of encounter order. Do not use hash codes to check which direction a sequenced set is iterating.

## 6. Verifying Ordering According to Implementation Contract

Not every collection promises the same kind of ordering. Before writing assertions, determine the contract of the implementation in use:

| Collection | Encounter order contract | What can be verified |
|---|---|---|
| `ArrayList` | Element order in the list | Compare directly with an expected list or snapshot list |
| `LinkedHashSet` | Linked order maintained per set policy | Convert to `List` to verify iteration order; test front/back repositioning operations separately |
| `TreeSet` | Order by comparator or natural ordering | Verify order according to comparator; reverse view follows reversed encounter order |
| `HashSet` | No specific encounter order guaranteed | Only verify set membership/equality; do not assert iteration order |

`reversed()` only reverses the order that the collection provides. If the original collection does not guarantee a specific encounter order, the application cannot rely on a specific result sequence after reversing.

For example, you should not write tests requiring `HashSet` to always return `[A, B, C]` or its reverse to always be `[C, B, A]`. Those expectations are not part of the `HashSet` contract.

## 7. Verifying `SequencedMap` by Entry Order

`SequencedMap` also provides `reversed()` and views of entries in encounter order. However, `Map.equals()` compares key-value mappings without considering entry order. When order needs to be checked, obtain the sequenced entry set and create a list snapshot.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.SequencedMap;

static void verifyMapOrder() {
    SequencedMap<String, Integer> scores = new LinkedHashMap<>();
    scores.putLast("An", 10);
    scores.putLast("Binh", 9);
    scores.putLast("Chi", 8);

    var reverseEntries = scores.reversed().sequencedEntrySet();
    var actual = List.copyOf(reverseEntries);
    var expected = List.of(
            Map.entry("Chi", 8),
            Map.entry("Binh", 9),
            Map.entry("An", 10));

    if (!expected.equals(actual)) {
        throw new AssertionError(actual);
    }
}
```

The example above needs an additional import for `java.util.Map`. `sequencedEntrySet()` provides an entry set with encounter order; `List.copyOf()` fixes the order at snapshot creation time. Do not use `scores.equals(scores.reversed())` to verify ordering because map equality ignores ordering.

## 8. Reversed Views and Immutability

`reversed()` does not automatically turn a collection into an immutable one. A view's mutability follows the underlying contract and implementation:

- If the original collection supports updates, the reverse view supports the corresponding update operations allowed by that collection.
- If the original collection is unmodifiable, modification operations through the reverse view are also unsupported and may throw `UnsupportedOperationException`.
- If a read-only view is needed, use an appropriate unmodifiable wrapper or an immutable collection; if an isolated snapshot is needed, create a separate copy.

Java 21 provides unmodifiable sequenced wrappers in `Collections`, such as `unmodifiableSequencedCollection`, `unmodifiableSequencedSet`, and `unmodifiableSequencedMap`. A wrapper prevents modification through itself, yet if the underlying backing collection is still modified through another reference, the wrapper reflects that new data. It is a read-only view, not an independent snapshot.

Example creating an immutable snapshot preserving encounter order:

```java
import java.util.List;

static List<String> immutableSnapshot(List<String> source) {
    return List.copyOf(source.reversed());
}
```

The result is an unmodifiable snapshot list whose order is reversed relative to `source` at the time of the call. Subsequent changes to `source` do not alter the structure of the snapshot list.

## 9. Practical Test Suite for Reverse Views

When testing a collection view, verify independent properties rather than relying solely on `toString()`:

1. **View order:** create a list snapshot and compare against the expected list.
2. **Double reverse:** verify `original.reversed().reversed() == original` per the API contract.
3. **Data linkage:** for mutable collections, modify through the view and confirm the original data reflects those changes.
4. **Equality:** do not use `Set.equals()` or `Map.equals()` to verify ordering.
5. **Implementation:** only assert a specific order when the implementation promises that encounter order.
6. **Immutability:** verify that update operations on a wrapper or immutable collection are unsupported when that is the contract being protected.

Short assertion example for a list:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static void assertReverseContract(List<String> original) {
    List<String> reverse = original.reversed();
    List<String> expected = new ArrayList<>(original);

    Collections.reverse(expected);
    List<String> actual = new ArrayList<>(reverse);
    if (!expected.equals(actual)) {
        throw new AssertionError("Unexpected reverse order: " + actual);
    }
    if (reverse.reversed() != original) {
        throw new AssertionError("Double reverse must return original");
    }
}
```

In real tests, build the expected reversed list directly from the fixture so assertions remain easy to read. If using an in-place reverse operation to construct expected values, reverse a mutable copy; do not mutate the fixture under test.

## 10. Compiling with Java 21

`SequencedCollection`, `SequencedSet`, `SequencedMap`, and the `reversed()` methods were introduced in Java 21 via JEP 431. These are final APIs and do not require enabling Preview features.

```bash
javac --release 21 -d out src/ReversedViewDemo.java
java -cp out ReversedViewDemo
```

Set the compiler release or toolchain to Java 21 so the compiler verifies that the APIs used exist in the target version. Do not add `--enable-preview` for the examples in this lesson.

## 11. References

- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [Java SE 21 API — SequencedCollection.reversed()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html#reversed())
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [Java SE 21 API — List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html)
- [Java SE 21 API — Set](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html)
- [Java SE 21 API — Collections](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html)
