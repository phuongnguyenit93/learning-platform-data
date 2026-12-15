# Testing Empty, Unmodifiable Collections, and Unsupported Operations

When testing collections in Java 21, separate three characteristics: whether the collection is empty, whether it allows structural or element modifications, and whether a specific operation is supported by the implementation. An empty collection can still be mutable; a non-empty collection can still be unmodifiable; a list may allow replacing elements while prohibiting growing or shrinking.

Tests should verify the public contracts of `List`, `Set`, `Map`, and their corresponding factories/wrappers. Avoid depending on concrete implementation class names, unguaranteed iteration orders, or exception message text. The test examples use JUnit Jupiter (JUnit 5), a standard choice for Java 21.

## 1. Distinguishing Empty, Mutable, Unmodifiable, and Fixed-Size

These concepts are not synonymous:

| Collection type | Can be empty? | Replace elements? | Resize? | Examples |
| --- | --- | --- | --- | --- |
| Empty mutable | Yes | Possibly, depending on operation | Yes | `new ArrayList<>()`, `new HashSet<>()`, `new HashMap<>()`. |
| Empty unmodifiable | Yes | No | No | `List.of()`, `Set.of()`, `Map.of()`, `Collections.emptyList()`. |
| Unmodifiable view | Yes or no | Not through view | Not through view | `Collections.unmodifiableList(backing)`. |
| Fixed-size list | Yes or no | Yes via `set()` | Does not support add/remove | `Arrays.asList(array)`. |
| Mutable collection | Yes or no | Yes | Yes, if supported by implementation | `ArrayList`, `LinkedHashSet`, `HashMap`. |

For example, the two lists below are both empty but have different contracts:

```java
List<String> mutableEmpty = new ArrayList<>();
List<String> unmodifiableEmpty = List.of();

mutableEmpty.add("Java"); // Succeeds
unmodifiableEmpty.add("Java"); // UnsupportedOperationException
```

A test checking only `isEmpty()` cannot determine whether a collection supports mutations. You must test the specific operations on which the application relies.

## 2. Testing the Read Contract of Empty Collections

Basic read behaviors of empty collections can typically be tested reliably through their interfaces:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class EmptyCollectionTest {
    @Test
    void emptyListHasNoElements() {
        List<String> values = List.of();

        assertTrue(values.isEmpty());
        assertEquals(0, values.size());
        assertFalse(values.contains("Java"));
        assertEquals(0, values.stream().count());
        assertEquals(0, values.toArray().length);
    }

    @Test
    void emptyIteratorHasNoNextElement() {
        Iterator<String> iterator = List.<String>of().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void emptyListIndexAndSequencedAccessHaveDifferentExceptions() {
        List<String> values = List.of();

        assertThrows(IndexOutOfBoundsException.class, () -> values.get(0));
        assertThrows(NoSuchElementException.class, values::getFirst);
        assertThrows(NoSuchElementException.class, values::getLast);
    }

    @Test
    void emptySetAndMapHaveNoEntries() {
        var set = java.util.Set.<String>of();
        var map = java.util.Map.<String, Integer>of();

        assertTrue(set.isEmpty());
        assertFalse(set.contains("Java"));
        assertTrue(map.isEmpty());
        assertFalse(map.containsKey("Java"));
        assertTrue(map.entrySet().isEmpty());
        assertThrows(UnsupportedOperationException.class,
                () -> set.add("Java"));
        assertThrows(UnsupportedOperationException.class,
                () -> map.put("Java", 21));
    }
}
```

`List.get(0)` validates an index and therefore throws `IndexOutOfBoundsException`. `getFirst()` and `getLast()` are sequenced collection methods present in Java 21; on an empty list, they throw `NoSuchElementException`. These are distinct contracts, so tests should assert the proper exception type for each API.

For an empty map, you can verify `isEmpty()`, `size()`, `containsKey()`, and `entrySet().isEmpty()`. `Map.get(key)` returns `null` if no mapping exists; if a map permits null values, `get()` alone cannot distinguish an absent key from a key mapped to null. The `Map.of()` factories disallow null keys and values, providing a clearer contract in that case.

## 3. Distinguishing Mutable and Unmodifiable Empty Collections

Tests should verify that a mutable empty collection accepts elements, whereas an unmodifiable empty collection from a factory rejects mutations:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class EmptyMutabilityTest {
    @Test
    void emptyArrayListCanAcceptAnElement() {
        List<String> values = new ArrayList<>();

        assertTrue(values.isEmpty());
        values.add("Java 21");

        assertEquals(List.of("Java 21"), values);
    }

    @Test
    void emptyFactoryListDoesNotSupportMutation() {
        List<String> values = List.of();

        assertTrue(values.isEmpty());
        assertThrows(UnsupportedOperationException.class,
                () -> values.add("Java 21"));
        assertTrue(values.isEmpty());
    }
}
```

After an operation throws an exception, re-checking state helps confirm the collection was not unexpectedly partially modified. Do not assert exception message text, as messages are not a portable contract.

## 4. Testing `List.of`, `Set.of`, and `Map.of`

The `of()` factories create unmodifiable collections. They do not accept null elements; `Set.of()` rejects duplicate elements; `Map.of()` rejects duplicate keys as well as null keys or values.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CollectionFactoryTest {
    @Test
    void listOfPreservesOrderAndRejectsMutation() {
        List<String> values = List.of("A", "B");

        assertEquals(List.of("A", "B"), values);
        assertThrows(UnsupportedOperationException.class,
                () -> values.set(0, "X"));
        assertThrows(UnsupportedOperationException.class,
                () -> values.add("C"));
        assertThrows(NullPointerException.class,
                () -> List.of("A", (String) null));
    }

    @Test
    void setOfRejectsDuplicatesAndNull() {
        Set<String> values = Set.of("A", "B");
        assertEquals(2, values.size());
        assertTrue(values.containsAll(Set.of("A", "B")));
        assertThrows(IllegalArgumentException.class,
                () -> Set.of("A", "A"));
        assertThrows(NullPointerException.class,
                () -> Set.of("A", (String) null));
    }

    @Test
    void mapOfRejectsDuplicateKeysAndNulls() {
        Map<String, Integer> values = Map.of("A", 1);
        assertEquals(1, values.get("A"));
        assertThrows(UnsupportedOperationException.class,
                () -> values.put("B", 2));
        assertThrows(IllegalArgumentException.class,
                () -> Map.of("A", 1, "A", 2));
        assertThrows(NullPointerException.class,
                () -> Map.<String, Integer>of("A", null));
        assertThrows(NullPointerException.class,
                () -> Map.<String, Integer>of(null, 1));
    }

    @Test
    void setOfDoesNotSupportAddingElements() {
        Set<String> values = Set.of("A");

        assertThrows(UnsupportedOperationException.class,
                () -> values.add("B"));
        assertEquals(Set.of("A"), values);
    }
}
```

Calls such as `Map.<String, Integer>of("A", null)` and `Map.<String, Integer>of(null, 1)` are syntactically valid; the factory throws `NullPointerException` at runtime because the key or value is null.

Do not test the iteration order of `Set.of()` or `Map.of()`: the API makes no iteration order guarantee. Use `assertEquals()` against an expected Set/Map or check membership/mappings instead of comparing `toString()` output or lists built from an iterator.

## 5. Testing `copyOf()` and Distinguishing Copies from Views

`List.copyOf()`, `Set.copyOf()`, and `Map.copyOf()` create unmodifiable collections from source data. `List.copyOf()` preserves the element order of the source list. `Set.copyOf()` and `Map.copyOf()` do not guarantee iteration order. These methods do not perform deep copies of the objects inside.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CopyOfTest {
    @Test
    void listCopyOfIsAnUnmodifiableSnapshotOfStructure() {
        List<String> source = new ArrayList<>(List.of("A", "B"));
        List<String> copy = List.copyOf(source);

        source.add("C");

        assertEquals(List.of("A", "B"), copy);
        assertEquals(List.of("A", "B", "C"), source);
        assertThrows(UnsupportedOperationException.class,
                () -> copy.add("D"));
    }

    @Test
    void copyOfRejectsNullElements() {
        List<String> source = new ArrayList<>();
        source.add(null);

        assertThrows(NullPointerException.class, () -> List.copyOf(source));
    }
}
```

Do not assert `copy == source` or `copy != source`. Implementations are permitted to reuse an already suitable unmodifiable collection; object identity is not a contract applications should rely on. With a mutable source like `ArrayList` in the test, verify that mutating the source after the call does not alter the result. If the input is an unmodifiable view backed by another mutable collection, do not assume `copyOf()` always detaches the view from its backing collection; when a guaranteed independent snapshot is needed, copy the view into a new mutable collection first and then create an unmodifiable copy from it.

```java
List<String> backing = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(backing);
List<String> detached = List.copyOf(new ArrayList<>(view));

backing.add("C");
assertEquals(List.of("A", "B"), detached);
```

Another difference: `Set.copyOf(collection)` handles duplicate elements in the source by keeping one representative element; `Set.of(...)` takes elements directly and throws `IllegalArgumentException` if duplicates are present. Do not write tests requiring `Set.copyOf()` to throw an exception simply because the source contains duplicates.

## 6. Testing Unmodifiable Wrappers as Live Views

`Collections.unmodifiableList(backing)` and `Collections.unmodifiableMap(backing)` create wrappers that block mutation operations through the wrapper. They still reflect changes made directly to the backing collection or map:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class UnmodifiableViewTest {
    @Test
    void wrapperReflectsChangesMadeThroughBackingCollection() {
        List<String> backing = new ArrayList<>(List.of("A"));
        List<String> view = Collections.unmodifiableList(backing);

        backing.add("B");

        assertEquals(List.of("A", "B"), view);
        assertThrows(UnsupportedOperationException.class,
                () -> view.add("C"));
    }
}
```

This test distinguishes a wrapper from an unmodifiable copy created by `List.copyOf()` from a mutable source. A wrapper protects the access path given to the caller; it does not make the backing collection immutable if another reference to the mutable collection still exists.

If the goal is to prevent callers from changing data through any reference, avoid exposing the backing reference or create an appropriate snapshot. Returning an unmodifiable wrapper alone is insufficient if another part of the program continues mutating the backing collection.

## 7. Distinguishing `Arrays.asList()` from Unmodifiable Lists

`Arrays.asList(array)` returns a fixed-size list backed by the array. `set()` is supported and updates both the list and the array; `add()` and `remove()` are unsupported because the array size cannot change.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class ArraysAsListTest {
    @Test
    void arraysAsListAllowsReplacementButNotResize() {
        String[] source = {"A", "B"};
        List<String> values = Arrays.asList(source);

        values.set(0, "X");

        assertEquals("X", source[0]);
        assertThrows(UnsupportedOperationException.class,
                () -> values.add("C"));
        assertThrows(UnsupportedOperationException.class,
                () -> values.remove(0));
    }
}
```

This is an important case when testing unsupported operations: do not label every list that rejects `add()` as immutable. `Arrays.asList()` still allows replacing elements at valid indices.

## 8. Properly Testing `UnsupportedOperationException`

When an API does not support mutation, the typical exception type is `UnsupportedOperationException` (UOE). Tests should trigger an operation that actually requires modifying state and verify state afterward:

```java
List<String> values = List.of("A", "B");

assertThrows(UnsupportedOperationException.class,
        () -> values.add("C"));
assertThrows(UnsupportedOperationException.class,
        () -> values.set(0, "X"));
assertThrows(UnsupportedOperationException.class,
        () -> values.remove(0));
assertEquals(List.of("A", "B"), values);
```

Some operations such as `removeIf(predicate)` may not need to modify the collection if the predicate matches no elements. For implementations using default traversal, the iterator is only asked to remove an element when the predicate returns `true`; if no element matches, the operation can return `false` without invoking a forbidden mutation. Under the general contract, you should not write portable tests requiring every implementation to throw UOE when an operation makes no changes. To test an unsupported mutation, choose an input guaranteed to trigger a change, such as a predicate matching an existing element.

Example with a fixed-size list: a non-matching predicate invokes no removal; a predicate matching an element attempts an unsupported removal:

```java
import java.util.Arrays;

List<String> values = Arrays.asList("A", "B");

assertFalse(values.removeIf(value -> false));
assertThrows(UnsupportedOperationException.class,
        () -> values.removeIf("A"::equals));
```

Because the predicate always returns `false`, no elements need to be removed. `Arrays.asList()` is a fixed-size list; with the default implementation of `removeIf`, no call to `Iterator.remove()` occurs, so the result is `false`. Do not generalize this result to every unmodifiable implementation.

## 9. Distinguishing Exceptions by Cause

Not every failure when operating on an empty or unmodifiable collection is a UOE:

| Situation | Expected exception | Meaning |
| --- | --- | --- |
| Adding/removing/replacing elements on an unmodifiable collection | `UnsupportedOperationException` | The collection does not support that mutation. |
| Calling `List.get(0)` when the list is empty | `IndexOutOfBoundsException` | Invalid index. |
| Calling `List.getFirst()` or `getLast()` when the list is empty | `NoSuchElementException` | No element at the start/end. |
| Calling `Iterator.next()` when the iterator is exhausted | `NoSuchElementException` | No remaining elements to return. |
| Passing null to `List.of`, `Set.of`, `Map.of` | `NullPointerException` | The factory disallows null. |
| Duplicate elements in `Set.of` or duplicate keys in `Map.of` | `IllegalArgumentException` | Input violates uniqueness. |
| Passing null to `List.copyOf`, `Set.copyOf`, `Map.copyOf` | `NullPointerException` | The copy factory rejects null. |

Testing the exact exception documents the contract and clarifies the cause of failure. Avoid catching generic `RuntimeException` because it can mask an unexpected error.

## 10. Using Parameterized Tests to Verify Multiple Implementations

If multiple list types must obey the same unmodifiable contract, use JUnit Jupiter `@ParameterizedTest` to avoid code duplication:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class UnmodifiableListContractTest {
    static Stream<Arguments> unmodifiableLists() {
        return Stream.of(
                Arguments.of("List.of", List.of("A", "B")),
                Arguments.of(
                        "unmodifiable wrapper",
                        Collections.unmodifiableList(new ArrayList<>(List.of("A", "B")))
                ),
                Arguments.of("emptyList", Collections.<String>emptyList())
        );
    }

    @ParameterizedTest(name = "{0} rejects mutation")
    @MethodSource("unmodifiableLists")
    void rejectsMutation(String description, List<String> values) {
        if (values.isEmpty()) {
            assertThrows(UnsupportedOperationException.class,
                    () -> values.add("C"));
        } else {
            assertThrows(UnsupportedOperationException.class,
                    () -> values.add("C"));
            assertThrows(UnsupportedOperationException.class,
                    () -> values.set(0, "X"));
            assertThrows(UnsupportedOperationException.class,
                    () -> values.remove(0));
        }
    }
}
```

In real projects, you can separate tests for empty lists and non-empty lists so every assertion shares the same precondition. Parameterized tests are useful when the same contract must be verified across multiple factories or wrappers.

Do not include `Arrays.asList()` in the unmodifiable test set above if the contract checks that `set()` is rejected, because a fixed-size list still allows replacing elements. Keep a separate test for fixed-size behavior.

## 11. Testing Maps and Sets Without Depending on Iteration Order

`Set.of()` and `Map.of()` do not guarantee iteration order. Tests should assert content according to Set/Map semantics:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SetMapContractTest {
    @Test
    void setChecksMembershipAndUniqueness() {
        Set<String> values = Set.of("A", "B");

        assertEquals(2, values.size());
        assertTrue(values.contains("A"));
        assertFalse(values.contains("C"));
    }

    @Test
    void mapChecksMappingsByKey() {
        Map<String, Integer> values = Map.of("A", 1, "B", 2);

        assertEquals(2, values.size());
        assertEquals(1, values.get("A"));
        assertTrue(values.containsKey("B"));
        assertFalse(values.containsKey("C"));
    }
}
```

Do not convert a set/map to a list and compare in a specific order unless you are testing an implementation with an ordering contract such as `LinkedHashSet`, `LinkedHashMap`, or a specific `SequencedSet`/`SequencedMap`.

## 12. Testing Immutability Only at the Collection Structure Level

An unmodifiable collection protects its structure and update operations performed through the collection; it does not automatically make element objects immutable. For example, an unmodifiable list can hold a mutable `StringBuilder`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class ShallowUnmodifiableTest {
    @Test
    void elementsCanRemainMutable() {
        StringBuilder element = new StringBuilder("A");
        List<StringBuilder> values = List.of(element);

        values.get(0).append("B");

        assertEquals("AB", values.get(0).toString());
        assertThrows(UnsupportedOperationException.class,
                () -> values.set(0, new StringBuilder("X")));
    }
}
```

This test distinguishes an unmodifiable structure from deep immutability. If the application requires deeply immutable data, use immutable elements or create appropriate defensive copies; `List.copyOf()` only copies the structure and element references.

## 13. Things You Should Not Assert

- Do not assert the concrete class name of `List.of()`, `Set.of()`, `Map.of()`, or wrappers. Implementation classes are internal details.
- Do not assert object identity of `copyOf()` results.
- Do not assert the iteration order of `Set.of()` or `Map.of()`.
- Do not assert the message text of `UnsupportedOperationException`, `NullPointerException`, or `IllegalArgumentException`.
- Do not assume every mutation method throws UOE when the operation changes no data.
- Do not treat `Arrays.asList()` as unmodifiable; it is a fixed-size list that still allows `set()`.
- Do not treat an unmodifiable wrapper as a snapshot or deeply immutable.
- Do not lump all exceptions together as `RuntimeException` in assertions.

## 14. Test Design Checklist

1. Identify whether the test checks emptiness, mutability, unmodifiable behavior, or fixed-size behavior.
2. Select a collection matching the contract: `ArrayList`, `List.of`, `Collections.unmodifiableList`, `Arrays.asList`, or `copyOf`.
3. Test read operations on empty collections and verify the exact exceptions for index/iterator/first/last access.
4. For mutations, use data guaranteed to modify state; check both the exception and the post-operation state.
5. Test null and duplicate rules of factory methods separately.
6. Distinguish a live unmodifiable view from an independent copy created from a mutable source via `copyOf()`; do not assume `copyOf()` always detaches an unmodifiable view from its backing collection.
7. For Sets/Maps without an encounter-order contract, assert only membership and mappings.
8. Test mutable elements separately if business rules require deep immutability.
9. Use JUnit Jupiter parameterized tests when multiple implementations must satisfy the same contract.
10. Avoid relying on implementation classes, exception messages, or behaviors not guaranteed by the API.

## 15. Official References

- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): list factories, `copyOf`, index access, and sequenced operations.
- [Java SE 21 API — `Set`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html): uniqueness, `of`, `copyOf`, and iteration-order contract.
- [Java SE 21 API — `Map`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): `of`, `copyOf`, null/duplicate rules, and map views.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): empty collections and unmodifiable wrappers.
- [Java SE 21 API — `Arrays.asList`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html#asList(T...)): fixed-size list backed by an array.
- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): `getFirst`, `getLast`, and operations at both ends.
- [JUnit 5 User Guide — Jupiter](https://junit.org/junit5/docs/current/user-guide/): `@Test`, assertions, and parameterized tests.
