# Verifying Encounter Order and Write-Through of Reversed Views

Java 21 introduces Sequenced Collections with the `reversed()` method to provide a view with a reversed encounter order. This view is backed by the original collection: supported mutations performed through the view are reflected in the original collection and vice versa.

When testing, you must verify two contracts separately: **encounter order** (iteration order) and **write-through** (bidirectional propagation of mutations between the view and the original collection). You cannot rely solely on `equals()` of `Set` or `Map` to check order, because equality for those two collection types does not depend on encounter order.

## 1. Properties to Test

A contract test suite for `reversed()` should cover:

1. The view iterates over elements in the reverse order of the original collection.
2. Mutations through the view are reflected in the original collection.
3. Mutations to the original collection are reflected in the view.
4. Calling `reversed()` on a reversed view returns the original collection per the API contract.
5. For unmodifiable collections, write operations through the view are still rejected.
6. Order assertions must be based on iteration or an ordered snapshot.

The examples use JUnit Jupiter and finalized Java 21 APIs. Tests can be placed in the project's test source set without enabling Preview features.

## 2. Verifying Encounter Order of a List

For `List`, equality already accounts for order, but using `assertIterableEquals` directly expresses that the test is verifying the view's encounter order.

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReversedListViewTest {
    @Test
    void reversedViewUsesReverseEncounterOrder() {
        List<String> original =
                new ArrayList<>(List.of("An", "Binh", "Chi"));

        List<String> reversed = original.reversed();

        assertIterableEquals(
                List.of("Chi", "Binh", "An"),
                reversed);

        // The original collection keeps its initial order.
        assertIterableEquals(
                List.of("An", "Binh", "Chi"),
                original);
    }
}
```

This test verifies both observation directions: the view has reversed order, while the original collection is not reversed in place simply by calling `reversed()`.

`reversed()` is not `Collections.reverse(list)`. It returns a view; the original collection retains its inherent encounter order.

## 3. Verifying Write-Through from the View to the Original Collection

With `ArrayList`, the reversed view supports updates. Index-based operations on the view map to the corresponding positions in the original list.

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReversedListWriteThroughTest {
    @Test
    void mutationsThroughViewUpdateOriginalList() {
        List<String> original =
                new ArrayList<>(List.of("A", "B", "C"));
        List<String> reversed = original.reversed();

        // Index 0 of the view is the last element of the original list.
        reversed.set(0, "C2");
        assertIterableEquals(List.of("A", "B", "C2"), original);

        // Adding at the front of the view corresponds to adding at the end of the original list.
        reversed.add(0, "D");
        assertIterableEquals(List.of("A", "B", "C2", "D"), original);

        // Removing index 1 of the view removes element C2 from the original list.
        reversed.remove(1);
        assertIterableEquals(List.of("A", "B", "D"), original);
    }
}
```

The test above confirms `set`, `add`, and `remove` through the view all affect the same underlying data. Choose expected positions carefully because indices in the view are counted in reverse.

## 4. Verifying Mutations on the Original Collection Are Reflected in the View

Write-through is a two-way relationship. After creating the view, if the original collection changes via a supported operation, subsequent iteration over the view must reflect the updated data.

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReversedListBackingTest {
    @Test
    void mutationsToOriginalAreVisibleThroughView() {
        List<String> original =
                new ArrayList<>(List.of("A", "B", "C"));
        List<String> reversed = original.reversed();

        original.add(0, "START");
        assertIterableEquals(
                List.of("C", "B", "A", "START"),
                reversed);

        original.set(1, "B2");
        assertIterableEquals(
                List.of("C", "B2", "A", "START"),
                reversed);
    }
}
```

Do not structurally modify the collection while iterating over the view, unless the iterator being used explicitly supports that operation. Modifying the collection through another reference during iteration can produce undefined iteration results or trigger the implementation's fail-fast mechanism.

## 5. Verifying Double Reversal

The `SequencedCollection.reversed()` contract specifies that calling `reversed()` on a reverse view returns the original collection. You can verify both object identity and encounter order:

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class DoubleReverseTest {
    @Test
    void reversingTheReverseViewReturnsOriginalCollection() {
        List<String> original =
                new ArrayList<>(List.of("A", "B", "C"));

        List<String> reversed = original.reversed();
        List<String> twice = reversed.reversed();

        assertSame(original, twice);
        assertIterableEquals(List.of("A", "B", "C"), twice);
    }
}
```

`assertSame` checks that the returned reference is the exact original collection according to the view contract. `assertIterableEquals` checks the encounter order observed by callers. These two assertions verify two different properties.

## 6. Testing SequencedSet Without Confusing It with Set.equals

`SequencedSet` preserves `Set` uniqueness and `SequencedCollection` encounter order. However, `Set.equals()` still compares only element membership, not order. Therefore, `assertEquals(setA, setB)` is not sufficient to prove a reverse view has the right order.

With `LinkedHashSet`, you can verify order by iterating over the view or converting it to a `List` snapshot:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;
import org.junit.jupiter.api.Test;

class ReversedSetViewTest {
    @Test
    void reversedSetHasReverseOrderAndWritesThrough() {
        SequencedSet<String> original = new LinkedHashSet<>();
        original.addLast("A");
        original.addLast("B");
        original.addLast("C");

        SequencedSet<String> reversed = original.reversed();

        assertIterableEquals(
                List.of("C", "B", "A"),
                new ArrayList<>(reversed));

        // addFirst on the view corresponds to addLast on the original set.
        reversed.addFirst("D");
        assertIterableEquals(
                List.of("A", "B", "C", "D"),
                new ArrayList<>(original));

        // Set equality ignores encounter order.
        assertEquals(original, reversed);
    }
}
```

The final assertion is intentional: the two sets are equal under the `Set` contract, even though their iteration orders are reversed. Assertions checking order must use `new ArrayList<>(...)` or an ordered iteration.

`addFirst` and `addLast` are optional operations. The example above relies on `LinkedHashSet`, an implementation that supports repositioning at both ends. Do not apply this expectation to every `SequencedSet`; for example, `TreeSet` order is determined by its comparator, and arbitrary insertions at the front/back are unsupported.

## 7. Testing SequencedMap by Entry Order

`SequencedMap.reversed()` returns a view with reversed entry order. `Map.equals()` ignores entry order, so you need to inspect `sequencedEntrySet()` in iteration order.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.SequencedMap;
import org.junit.jupiter.api.Test;

class ReversedMapViewTest {
    @Test
    void reversedMapViewPreservesWriteThroughAndEntryOrder() {
        SequencedMap<String, Integer> original = new LinkedHashMap<>();
        original.putLast("A", 1);
        original.putLast("B", 2);
        original.putLast("C", 3);

        SequencedMap<String, Integer> reversed = original.reversed();

        assertIterableEquals(
                List.of(
                        Map.entry("C", 3),
                        Map.entry("B", 2),
                        Map.entry("A", 1)),
                new ArrayList<>(reversed.sequencedEntrySet()));

        // putFirst on the view corresponds to putLast on the original map.
        reversed.putFirst("D", 4);
        assertIterableEquals(
                List.of(
                        Map.entry("A", 1),
                        Map.entry("B", 2),
                        Map.entry("C", 3),
                        Map.entry("D", 4)),
                new ArrayList<>(original.sequencedEntrySet()));

        // Updating a value through the view also updates the original map.
        reversed.put("B", 20);
        assertEquals(20, original.get("B"));

        // Map equality ignores entry order.
        assertEquals(original, reversed);
    }
}
```

In the map test, `new ArrayList<>(reversed.sequencedEntrySet())` creates a snapshot capturing the encounter order at the moment of assertion. `Map.entry(...)` suits example data without nulls; if a test allows null keys/values, use an appropriate entry implementation instead of `Map.entry`.

## 8. Testing Views of Unmodifiable Collections

`reversed()` does not make an immutable collection mutable. If the original collection does not support write operations, the reversed view does not support the corresponding write operations either.

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableReversedViewTest {
    @Test
    void reverseViewOfImmutableListRejectsMutation() {
        List<String> original = List.of("A", "B", "C");
        List<String> reversed = original.reversed();

        assertIterableEquals(List.of("C", "B", "A"), reversed);
        assertThrows(
                UnsupportedOperationException.class,
                () -> reversed.add("D"));
    }
}
```

This test separates two contracts: reading the view still works, while writing is rejected. Do not test only `add`; depending on the collection type, you can also check `set`, `remove`, `clear`, or front/back operations that the implementation documents as unsupported.

## 9. Avoiding equals to Check Order of Sets and Maps

The following comparisons do not verify encounter order:

```java
// Set.equals() ignores element order.
assertEquals(set, set.reversed());

// Map.equals() ignores entry order.
assertEquals(map, map.reversed());
```

To verify order, convert the view to a list or collect elements in iteration order:

```java
List<String> actualSetOrder = new ArrayList<>(sequencedSet.reversed());
List<Map.Entry<String, Integer>> actualMapOrder =
        new ArrayList<>(sequencedMap.reversed().sequencedEntrySet());
```

List equality considers both elements and positions, so you can use `assertEquals(expected, actual)` or `assertIterableEquals(expected, actual)`. If the collection permits `null`, prefer `new ArrayList<>(view)`; `List.copyOf(view)` rejects null elements.

## 10. A Small Helper for Reusing Assertions

When dealing with multiple sequenced collection types, you can write a helper accepting `Iterable` to verify encounter order:

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.List;

static <T> void assertEncounterOrder(
        List<T> expected, Iterable<T> actual) {
    assertIterableEquals(expected, actual);
}
```

For maps, pass `sequencedEntrySet()` to the helper to compare entry order. For sets or collections, pass the view directly. The helper does not need to know the concrete implementation; the test fixture is responsible for choosing an implementation with a guaranteed encounter order.

Do not write helpers based on a collection's `toString()`. String representation is not as reliable a testing contract as iterating over elements via the API.

## 11. Limitations When Testing Backed Views

- **The implementation must support the operation:** write-through applies only to operations permitted by the underlying collection. Immutable collections or unsupported operations may throw `UnsupportedOperationException`.
- **Verify a valid encounter order:** `HashSet` and collections without a guaranteed order are unsuitable for asserting a fixed sequence.
- **Avoid concurrent modification during iteration:** avoid mutating the collection through another reference while a view's iterator is active.
- **Do not confuse a view with a snapshot:** a view reflects changes; a snapshot like `new ArrayList<>(view)` captures order at creation time and does not track subsequent updates.
- **Set/Map equality is order-independent:** use list snapshots or iteration assertions to verify positions.
- **Test according to the API contract:** if repositioning at both ends is required, choose supporting implementations such as `LinkedHashSet` or `LinkedHashMap` and tie tests to those implementations.

## 12. Running Tests with Java 21

`SequencedCollection`, `SequencedSet`, `SequencedMap`, and `reversed()` methods are finalized APIs in Java 21. Tests can compile with release 21 without enabling Preview.

Example running JUnit Jupiter tests with Maven:

```bash
mvn -Dtest=ReversedListViewTest,ReversedListWriteThroughTest,ReversedSetViewTest,ReversedMapViewTest test
```

Ensure the project has JUnit Jupiter configured in test dependencies and Maven Surefire is compatible with JUnit 5. If using Gradle, configure `useJUnitPlatform()` for the test task. The commands above simply illustrate running tests in a suitably configured project.

## 13. Reviewer Checklist

- [ ] Tests confirm the view has the reverse encounter order of the original collection.
- [ ] Tests confirm mutations through the view are reflected in the original collection.
- [ ] Tests confirm mutations on the original collection are reflected in the view.
- [ ] Tests confirm `reversed().reversed()` returns the original collection.
- [ ] Tests do not rely on `Set.equals()` or `Map.equals()` to assert order.
- [ ] Immutable collection tests confirm write operations are rejected.
- [ ] Fixtures use implementations with a guaranteed encounter order.
- [ ] Collections are not modified through another reference while iterating over the view.

## 14. References

- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html)
- [Java SE 21 API — SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API — SequencedMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
