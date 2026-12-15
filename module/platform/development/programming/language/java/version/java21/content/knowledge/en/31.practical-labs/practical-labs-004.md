# Verifying Reversed Views and Immutability Contracts

This lab helps you verify the contracts of Sequenced Collections in Java 21: `reversed()` returns a view with reversed encounter order; for mutable collections, operations through the view and changes on the original collection are reflected in both directions. The lab also distinguishes unmodifiable collections, unmodifiable views, fixed-size lists, and snapshots to avoid mistakenly concluding that every collection rejecting `add()` is completely immutable.

You will use JUnit Jupiter to test `List`, `LinkedHashSet`, and `LinkedHashMap`, then verify `List.of()`, `Collections.unmodifiableList()`, `Arrays.asList()`, and `List.copyOf()`. All examples use Java SE 21 APIs and require no preview features.

## 1. Objectives and Preparation

After this lab, you should be able to:

- Verify the ordering of `reversed()` without relying on implementation classes.
- Prove that a reversed view is backed by the original collection.
- Understand how `addFirst`, `addLast`, `putFirst`, and `putLast` affect the original collection's order when called through the reversed view.
- Verify that a reversed view still respects the mutation limits of the original collection.
- Distinguish a live unmodifiable view, a fixed-size list, and a snapshot from `copyOf()`.
- Write tests that do not depend on object identity or iteration orders not guaranteed by the API.

Environment requirements:

- JDK 21.
- JUnit Jupiter (JUnit 5) in the project's test scope.
- A Java project with source/test folders structured according to your build tool.

Minimal Maven dependency example for JUnit Jupiter if the project does not already include it:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
```

Keep your Surefire/JUnit Platform configuration compatible with your project's Maven and JDK versions. The lab does not require build configuration changes if JUnit Jupiter already runs.

## 2. Reviewing the Contracts to Verify

`SequencedCollection`, `SequencedSet`, and `SequencedMap` were added in Java 21 to represent collections/maps with a well-defined encounter order and double-ended operations. `reversed()` returns a view whose encounter order is the reverse of the original collection/map.

| Data Type | Reversed View | How to Verify Order |
| --- | --- | --- |
| `List<E>` | `List<E> reversed()` | Iterate the list or compare against an expected list. |
| `SequencedSet<E>` | `SequencedSet<E> reversed()` | Convert encounter order to a `List` to assert; `Set.equals()` does not check order. |
| `SequencedMap<K,V>` | `SequencedMap<K,V> reversed()` | Use `sequencedKeySet()` or `sequencedEntrySet()` to verify encounter order. |

A reversed view is not an independent copy. If the original collection supports mutation, changes through the view affect the original collection and direct changes on the original collection appear in the view. If the original collection does not support a given mutation, the reversed view cannot be used to bypass that restriction.

Contracts to distinguish:

| Kind | Characteristics | Examples |
| --- | --- | --- |
| Mutable | Allows adding, removing, or replacing elements depending on API. | `ArrayList`, `LinkedHashSet`, `LinkedHashMap`. |
| Unmodifiable collection | Disallows modification through that collection itself. | `List.of`, `Set.of`, `Map.of`, `List.copyOf`. |
| Unmodifiable view | Blocks mutation through the view while still reflecting changes from the backing collection. | `Collections.unmodifiableList(backing)`. |
| Fixed-size list | Cannot change size, but still allows replacing elements. | `Arrays.asList(array)`. |

## 3. Exercise 1 — Verifying `List.reversed()` Is a Backed View

Create an original list `[A, B, C]`, obtain `reversed()`, and check the order `[C, B, A]`. Then modify an element through the reversed view and perform a structural change on the original list to confirm both sides observe the same data.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReversedListLabTest {
    @Test
    void reversedListIsABackedView() {
        List<String> original = new ArrayList<>(List.of("A", "B", "C"));
        List<String> reversed = original.reversed();

        assertEquals(List.of("C", "B", "A"), reversed);

        // Index 0 of the view is the last element of the original list.
        reversed.set(0, "C*");
        assertEquals(List.of("A", "B", "C*"), original);

        // A direct change on the original list appears in the view.
        original.add("D");
        assertEquals(List.of("D", "C*", "B", "A"), reversed);
    }
}
```

**Expected result:** test passes. `reversed.get(0)` corresponds to the last element of the original list; `set(0, ...)` on the view updates the last element of the original list. When `D` is added to the end of the original list, `D` appears at the front of the reversed view.

### Trying Double-Ended Operations

Extend the test to check how `addFirst()` and `addLast()` map:

```java
@Test
void firstAndLastOperationsOnViewMapToOppositeEnds() {
    List<String> original = new ArrayList<>(List.of("A", "B", "C"));
    List<String> reversed = original.reversed();

    reversed.addFirst("X");
    assertEquals(List.of("A", "B", "C", "X"), original);

    reversed.addLast("Y");
    assertEquals(List.of("Y", "A", "B", "C", "X"), original);

    assertEquals(List.of("X", "C", "B", "A", "Y"), reversed);
}
```

`addFirst()` on the reversed view appends to the end of the original list; `addLast()` on the reversed view prepends to the start of the original list. This is a consequence of reversed encounter order, not a manually synchronized copy.

You can also test reversing twice:

```java
List<String> twiceReversed = original.reversed().reversed();
assertEquals(original, twiceReversed);
```

Assert only order and content. Do not assert `twiceReversed == original`; the API does not require the two expressions to return the same object identity.

## 4. Exercise 2 — Verifying `SequencedSet.reversed()`

`LinkedHashSet` preserves encounter order and implements `SequencedSet` in Java 21. Because `Set.equals()` compares membership rather than order, convert the view to a `List` when asserting order.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;
import org.junit.jupiter.api.Test;

class ReversedSetLabTest {
    @Test
    void reversedLinkedHashSetIsBackedAndKeepsReverseEncounterOrder() {
        LinkedHashSet<String> original = new LinkedHashSet<>(List.of("A", "B", "C"));
        SequencedSet<String> reversed = original.reversed();

        assertEquals(List.of("C", "B", "A"), new ArrayList<>(reversed));

        reversed.addFirst("X");
        assertEquals(List.of("A", "B", "C", "X"), new ArrayList<>(original));

        reversed.addLast("Y");
        assertEquals(List.of("Y", "A", "B", "C", "X"), new ArrayList<>(original));
        assertEquals(List.of("X", "C", "B", "A", "Y"), new ArrayList<>(reversed));
    }
}
```

**Expected result:** test passes and encounter order changes accurately on both sides. Do not use `assertEquals(Set.of(...), original)` to verify order because Set equality carries no ordering semantics.

## 5. Exercise 3 — Verifying `SequencedMap.reversed()`

`LinkedHashMap` implements `SequencedMap` and preserves the encounter order of mappings. Use `sequencedKeySet()` to assert key order instead of assuming `Map.equals()` compares order.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.SequencedMap;
import org.junit.jupiter.api.Test;

class ReversedMapLabTest {
    @Test
    void reversedLinkedHashMapIsBackedAndReversesKeyOrder() {
        LinkedHashMap<String, Integer> original = new LinkedHashMap<>();
        original.put("A", 1);
        original.put("B", 2);
        original.put("C", 3);

        SequencedMap<String, Integer> reversed = original.reversed();
        assertEquals(List.of("C", "B", "A"),
                new ArrayList<>(reversed.sequencedKeySet()));

        reversed.putFirst("X", 24);
        assertEquals(List.of("A", "B", "C", "X"),
                new ArrayList<>(original.sequencedKeySet()));

        reversed.putLast("Y", 25);
        assertEquals(List.of("Y", "A", "B", "C", "X"),
                new ArrayList<>(original.sequencedKeySet()));
        assertEquals(24, original.get("X"));
        assertEquals(25, original.get("Y"));
    }
}
```

**Expected result:** test passes. `putFirst()` on the reversed map places the mapping at the end of the original map; `putLast()` on the reversed map places the mapping at the start of the original map. The key/value data still belongs to the same backed map.

## 6. Exercise 4 — Reversed Views Do Not Bypass Unmodifiable Limits

Unmodifiable collections disallow modification through their reversed views. Test both element replacement and structural modification operations:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class UnmodifiableReversedListLabTest {
    @Test
    void reversedViewOfListOfRemainsUnmodifiable() {
        List<String> original = List.of("A", "B", "C");
        List<String> reversed = original.reversed();

        assertEquals(List.of("C", "B", "A"), reversed);
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.set(0, "X"));
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.addFirst("X"));
        assertThrows(UnsupportedOperationException.class,
                reversed::removeLast);
        assertEquals(List.of("A", "B", "C"), original);
    }
}
```

For `SequencedSet` and `SequencedMap`, Java 21 provides corresponding wrappers:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedMap;
import java.util.SequencedSet;
import org.junit.jupiter.api.Test;

class UnmodifiableSequencedViewLabTest {
    @Test
    void reversedUnmodifiableSetRejectsMutation() {
        SequencedSet<String> backing = new LinkedHashSet<>(List.of("A", "B"));
        SequencedSet<String> readOnly = Collections.unmodifiableSequencedSet(backing);
        SequencedSet<String> reversed = readOnly.reversed();

        assertEquals(List.of("B", "A"), List.copyOf(reversed));
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.addFirst("X"));
    }

    @Test
    void reversedUnmodifiableMapRejectsMutation() {
        LinkedHashMap<String, Integer> backing = new LinkedHashMap<>();
        backing.put("A", 1);
        backing.put("B", 2);

        SequencedMap<String, Integer> readOnly =
                Collections.unmodifiableSequencedMap(backing);
        SequencedMap<String, Integer> reversed = readOnly.reversed();

        assertEquals(List.of("B", "A"), List.copyOf(reversed.sequencedKeySet()));
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.putFirst("X", 3));
        assertThrows(UnsupportedOperationException.class,
                reversed::pollFirstEntry);
    }
}
```

These wrappers block mutation through the reversed view. If the backing collection is still retained elsewhere, direct changes via the backing collection can still appear in the read-only view; this is the contract of a view, not a deep immutable snapshot.

## 7. Exercise 5 — Distinguishing Live Unmodifiable Views from Snapshots

`Collections.unmodifiableList(backing)` is a live view: it reflects changes from the backing list while preventing callers from mutating through the wrapper. By contrast, `List.copyOf(mutableSource)` creates an unmodifiable collection that is structurally independent of the mutable source at the time of the call.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class ViewAndSnapshotLabTest {
    @Test
    void reversedUnmodifiableWrapperStillReflectsBackingChanges() {
        List<String> backing = new ArrayList<>(List.of("A", "B", "C"));
        List<String> readOnly = Collections.unmodifiableList(backing);
        List<String> reversed = readOnly.reversed();

        backing.add("D");

        assertEquals(List.of("D", "C", "B", "A"), reversed);
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.addFirst("X"));
    }

    @Test
    void reversedCopyOfDoesNotFollowLaterStructuralChangesToMutableSource() {
        List<String> source = new ArrayList<>(List.of("A", "B", "C"));
        List<String> snapshot = List.copyOf(source);
        List<String> reversed = snapshot.reversed();

        source.set(0, "X");
        source.add("D");

        assertEquals(List.of("C", "B", "A"), reversed);
        assertThrows(UnsupportedOperationException.class,
                () -> reversed.set(0, "Y"));
    }
}
```

Do not check `snapshot == source` or `snapshot != source`; identity is not part of the contract. The example uses a mutable `ArrayList` as the source to verify that the snapshot is structurally independent. Do not generalize that `copyOf()` always creates a new object when the source is already unmodifiable.

`copyOf()` is a shallow copy: if elements are mutable objects, the internal state of those elements can still change:

```java
StringBuilder element = new StringBuilder("A");
List<StringBuilder> snapshot = List.copyOf(List.of(element));

element.append("B");
assertEquals("AB", snapshot.getFirst().toString());
```

The collection prevents structural modification through its API, but does not automatically make its element objects immutable.

## 8. Exercise 6 — Testing Fixed-Size Lists from `Arrays.asList()`

`Arrays.asList(array)` allows replacing elements via `set()`, but does not support growing or shrinking in size. Its reversed view must preserve this exact contract:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class FixedSizeReversedListLabTest {
    @Test
    void reversedArraysAsListAllowsSetButRejectsResize() {
        String[] backing = {"A", "B", "C"};
        List<String> fixedSize = Arrays.asList(backing);
        List<String> reversed = fixedSize.reversed();

        assertEquals(List.of("C", "B", "A"), reversed);

        reversed.set(0, "C*");
        assertEquals("C*", backing[2]);

        assertThrows(UnsupportedOperationException.class,
                () -> reversed.addFirst("X"));
        assertThrows(UnsupportedOperationException.class,
                reversed::removeLast);
    }
}
```

This test proves that "not supporting `add/remove`" does not mean "not supporting any mutation." `set()` remains valid and updates the backing array as well.

## 9. Exercise 7 — Testing Null, Duplicates, and Unspecified Ordering

Immutable collection factories have their own input contracts:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ImmutableFactoryContractLabTest {
    @Test
    void listFactoryRejectsNull() {
        assertThrows(NullPointerException.class,
                () -> List.of("A", (String) null));
        assertThrows(NullPointerException.class,
                () -> List.copyOf(java.util.Arrays.asList("A", null)));
    }

    @Test
    void setFactoryRejectsDuplicatesAndNull() {
        assertThrows(IllegalArgumentException.class,
                () -> Set.of("A", "A"));
        assertThrows(NullPointerException.class,
                () -> Set.of("A", (String) null));
    }

    @Test
    void mapFactoryRejectsDuplicateKeysAndNulls() {
        assertThrows(IllegalArgumentException.class,
                () -> Map.of("A", 1, "A", 2));
        assertThrows(NullPointerException.class,
                () -> Map.<String, Integer>of("A", null));
        assertThrows(NullPointerException.class,
                () -> Map.<String, Integer>of(null, 1));
    }
}
```

Do not use `Set.of()` or `Map.of()` to test reversed order because the types returned by these factories do not provide an encounter order contract like `SequencedSet`/`SequencedMap`. Use `LinkedHashSet` and `LinkedHashMap` when a test requires predictable ordering.

## 10. Summary of Assertions to Use and Avoid

| Goal | Appropriate Assertion | Avoid |
| --- | --- | --- |
| Verify reversed list order | `assertEquals(expectedList, reversed)` | Comparing implementation classes. |
| Verify reversed set order | `assertEquals(expectedList, new ArrayList<>(reversed))` | Using `Set.equals()` to check order. |
| Verify reversed map order | Assert `sequencedKeySet()` or `sequencedEntrySet()` by encounter order. | Using `Map.equals()` to check order. |
| Verify view is backed | Modify through view then read original; modify original then read view. | Checking only `==` or `equals()` once. |
| Verify unmodifiable | Attempt a mutation that would actually change data and assert UOE. | Asserting exception messages or assuming every method throws UOE in every case. |
| Verify snapshot | Mutate mutable source after `copyOf()` and check resulting structure. | Asserting object identity. |
| Verify fixed-size | Assert `set()` succeeds and `add/remove` throw UOE. | Calling a fixed-size list completely immutable. |
| Verify factory inputs | Assert NPE/IAE per null and duplicate contracts. | Depending on exception message text. |

## 11. Extension Exercises

1. Write tests for `removeFirst()` and `removeLast()` through a reversed list, verifying the correct end is removed in the original list.
2. Write tests for `LinkedHashSet.reversed()` when removing front/back elements through the view and verify the original set's encounter order.
3. Write tests for `SequencedMap.pollFirstEntry()` on a mutable reversed map and verify the mapping is removed from the end of the original map.
4. Wrap a `LinkedHashMap` with `Collections.unmodifiableSequencedMap()`, then verify that `putFirst`, `putLast`, `pollFirstEntry`, and `pollLastEntry` all disallow mutation.
5. Create an API returning a reversed view of an internal collection; evaluate whether callers can observe changes from other code and choose the appropriate view or snapshot.
6. Add a test with a mutable element to demonstrate that an unmodifiable collection does not imply deep immutability.

## 12. Lab Completion Criteria

- [ ] Tests verify `List.reversed()` reverses encounter order.
- [ ] Changes through the reversed list are reflected on the original list.
- [ ] Changes on the original list are reflected in the reversed view.
- [ ] `addFirst`/`addLast` through the reversed view affect the opposite ends of the original list.
- [ ] `LinkedHashSet` and `LinkedHashMap` have reversed order tests using sequenced views.
- [ ] Reversed views of unmodifiable collections reject mutations.
- [ ] Unmodifiable wrappers are distinguished from snapshots of mutable sources.
- [ ] `Arrays.asList()` is tested as a fixed-size list.
- [ ] Null and duplicate factory contracts are tested.
- [ ] No assertions rely on implementation classes, object identity, or unguaranteed iteration orders.

## 13. Official References

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): `reversed`, first/last operations, and reverse-ordered views.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): sequenced sets and reversed views.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): `reversed`, sequenced key/value/entry views, and double-ended operations.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): `reversed`, `of`, and `copyOf`.
- [Java SE 21 API — `LinkedHashSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html): encounter order and sequenced operations.
- [Java SE 21 API — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html): encounter order and sequenced map operations.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): unmodifiable sequenced wrappers.
- [Java SE 21 API — `Arrays.asList`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html#asList(T...)): fixed-size list backed by an array.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter tests and assertions.
