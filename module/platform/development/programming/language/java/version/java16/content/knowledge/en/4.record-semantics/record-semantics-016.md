# Testing Equality, Hash Collections, and External Data Mutations

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, JUnit Jupiter 5, and modern Java.

Records auto-generate `equals(Object)` and `hashCode()` from their components. This gives value objects consistent behavior without having to write both methods manually, yet testing is still needed when records serve as `HashMap` keys, `HashSet` elements, or hold mutable data.

A useful test should verify four things:

1. Are two records with the same business value truly equal?
2. Do equal records have the same `hashCode`?
3. Can hash collections locate a key using a different yet equivalent instance?
4. Does mutating source data after creating the record alter the record's equality or hash?

This lesson uses JUnit Jupiter to test these conditions. Examples focus on Java's public behavior, not inspecting internal `HashMap` or `HashSet` structures.

## 1. Testing Default Record Equality

For a record holding only immutable components:

```java
record UserKey(String tenant, String username) {}

UserKey first = new UserKey("acme", "linh");
UserKey second = new UserKey("acme", "linh");
UserKey anotherUser = new UserKey("acme", "minh");

System.out.println(first == second);           // false
System.out.println(first.equals(second));      // true
System.out.println(first.equals(anotherUser)); // false
```

Two distinct instances with the same components must be equal under `equals`. When testing `equals`, verify the properties of the `Object.equals` contract:

- **Reflexive:** an object must equal itself.
- **Symmetric:** if `a.equals(b)` is true, then `b.equals(a)` must also be true.
- **Transitive:** if `a.equals(b)` and `b.equals(c)` are true, then `a.equals(c)` must also be true.
- **Consistent:** when data participating in equality does not change, comparison results must remain stable.
- **Non-null:** an object must not equal `null`.

A JUnit Jupiter test can verify the baseline conditions:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class RecordEqualityTest {
    record UserKey(String tenant, String username) {}

    @Test
    void generatedEqualityFollowsRecordComponents() {
        UserKey first = new UserKey("acme", "linh");
        UserKey second = new UserKey("acme", "linh");
        UserKey third = new UserKey("acme", "linh");
        UserKey different = new UserKey("acme", "minh");

        assertEquals(first, first);       // Reflexive
        assertEquals(first, second);
        assertEquals(second, first);      // Symmetric
        assertEquals(second, third);
        assertEquals(first, third);       // Transitive
        assertNotEquals(first, different);
        assertNotEquals(first, null);
        assertFalse(first.equals("acme/linh"));
    }
}
```

For default records, the compiler generates `equals` from the record class and components. The test remains valuable because it verifies the contract the application relies on, while catching regressions early if the record is later customized or its components change.

## 2. Testing `hashCode` Consistency with `equals`

The `Object.hashCode` contract requires two objects equal under `equals` to have the same hash code. The converse is not required: two unequal objects can still share the same hash due to collisions.

```java
@Test
void equalRecordsHaveEqualHashCodes() {
    UserKey first = new UserKey("acme", "linh");
    UserKey second = new UserKey("acme", "linh");

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());

    int initialHash = first.hashCode();
    assertEquals(initialHash, first.hashCode());
}
```

Do not write tests requiring two unequal records to always have different hashes. Hash collisions are valid; what must be guaranteed is that equality implies equal hashes.

If a record overrides `equals` or `hashCode`, these tests become even more important. Overriding only one method can leave two equal records with different hashes, breaking the lookup contract in hash collections.

## 3. Testing `HashSet` and `HashMap` Behavior

`HashSet` does not keep two elements equal under `equals`. `HashMap` treats two equal keys as the same mapping; a subsequent `put` updates that mapping's value.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

UserKey first = new UserKey("acme", "linh");
UserKey equivalent = new UserKey("acme", "linh");

Set<UserKey> users = new HashSet<>();
users.add(first);
users.add(equivalent);
System.out.println(users.size()); // 1

Map<UserKey, String> names = new HashMap<>();
names.put(first, "Linh");
names.put(equivalent, "Linh Nguyen");
System.out.println(names.size()); // 1
System.out.println(names.get(first)); // Linh Nguyen
```

Corresponding test:

```java
@Test
void hashCollectionsUseRecordValueEquality() {
    UserKey first = new UserKey("acme", "linh");
    UserKey equivalent = new UserKey("acme", "linh");

    Set<UserKey> users = new HashSet<>();
    assertTrue(users.add(first));
    assertFalse(users.add(equivalent));
    assertEquals(1, users.size());
    assertTrue(users.contains(equivalent));

    Map<UserKey, String> names = new HashMap<>();
    names.put(first, "Linh");
    names.put(equivalent, "Linh Nguyen");

    assertEquals(1, names.size());
    assertEquals("Linh Nguyen", names.get(first));
    assertEquals("Linh Nguyen", names.get(equivalent));
}
```

Using a newly constructed equivalent instance to call `contains` and `get` is an important check. Looking up only with the exact inserted instance can miss bugs in `equals` or `hashCode`.

## 4. Testing Snapshots Against External Collection Mutations

If a record holds a mutable collection directly, callers can still mutate the component through the source reference. For a list holding `String`, create a snapshot in the compact constructor:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record SearchKey(List<String> filters) {
    SearchKey {
        filters = List.copyOf(
            new ArrayList<>(
                Objects.requireNonNull(filters, "filters")
            )
        );
    }
}
```

The constructor creates an independent structural copy and stores an unmodifiable list. `String` elements are immutable, so no element state can be modified externally.

The test should check readable data, hash code, and usability as a collection key:

```java
@Test
void externalListMutationDoesNotChangeRecordKey() {
    List<String> source = new ArrayList<>(List.of("java"));
    SearchKey key = new SearchKey(source);

    int originalHash = key.hashCode();
    Set<SearchKey> keys = new HashSet<>();
    keys.add(key);

    Map<SearchKey, String> cache = new HashMap<>();
    cache.put(key, "cached result");

    source.add("records");

    assertEquals(List.of("java"), key.filters());
    assertEquals(originalHash, key.hashCode());
    assertTrue(keys.contains(new SearchKey(List.of("java"))));
    assertEquals(
        "cached result",
        cache.get(new SearchKey(List.of("java")))
    );
    assertThrows(
        UnsupportedOperationException.class,
        () -> key.filters().add("streams")
    );
}
```

This test proves that:

- Mutating the source collection does not mutate the record's snapshot.
- The key's hash remains unchanged after external operations.
- A new record with the same value still finds the element in `HashSet` and the mapping in `HashMap`.
- The accessor disallows modifying the stored list structure.

Do not check only that the accessor returns an unmodifiable list. An unmodifiable wrapper can still reflect mutations from the source collection; thus the test must mutate the source itself after creating the record.

## 5. Distinguishing Collection Snapshots from Shallow Element Copies

`List.copyOf` protects list structure, yet does not deep-copy individual elements. If elements are mutable objects whose `equals`/`hashCode` depend on mutable state, the record can still change equality and hash after the external object is mutated.

Example:

```java
import java.util.List;
import java.util.Objects;

final class MutableTag {
    private String name;

    MutableTag(String name) {
        this.name = Objects.requireNonNull(name);
    }

    void rename(String newName) {
        name = Objects.requireNonNull(newName);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableTag that
            && name.equals(that.name);
    }

    @Override
    public int hashCode() {
        return name.hashCode();
    }
}

record UnsafeTags(List<MutableTag> tags) {
    UnsafeTags {
        tags = List.copyOf(tags);
    }
}
```

Test demonstrating mutation piercing a shallow snapshot:

```java
@Test
void mutableElementCanStillChangeRecordEqualityAndHash() {
    MutableTag tag = new MutableTag("java");
    UnsafeTags key = new UnsafeTags(List.of(tag));
    UnsafeTags expected = new UnsafeTags(
        List.of(new MutableTag("java"))
    );

    assertEquals(key, expected);

    tag.rename("records");

    assertNotEquals(key, expected);
}
```

This test shows that the list was snapshotted while element objects remained shared. If the record is used as a key or `Set` element, state participating in equality/hash is no longer stable. The test only asserts that equality changed; it does not require the new hash to differ from the old hash because two distinct values can still collide.

Do not write tests asserting `HashSet.contains(key)` always returns `false` after mutation. The `Set` contract specifies undefined behavior if an element is mutated in a way that affects equality while inside the set. The exact outcome also depends on the new hash and internal structure; what matters is verifying that the design allowed key state to mutate, and fixing it with immutable elements or a deep snapshot.

## 6. Testing Array Components with Defensive Copying

Java arrays compare by identity when using default `equals`/`hashCode`. If an array represents a content-based value, the record needs to:

- Clone the input array in the constructor.
- Clone the array when returned from the accessor.
- Use `Arrays.equals` and `Arrays.hashCode` for content-based equality/hash.

Example:

```java
import java.util.Arrays;
import java.util.Objects;

record ByteKey(byte[] bytes) {
    ByteKey {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof ByteKey that
                && Arrays.equals(bytes, that.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

Test both input aliases and output aliases:

```java
@Test
void arrayInputAndAccessorCannotMutateRecordValue() {
    byte[] source = {1, 2, 3};
    ByteKey key = new ByteKey(source);

    int originalHash = key.hashCode();
    source[0] = 99;

    byte[] exposed = key.bytes();
    exposed[1] = 88;

    assertArrayEquals(new byte[] {1, 2, 3}, key.bytes());
    assertEquals(originalHash, key.hashCode());

    ByteKey equivalent = new ByteKey(new byte[] {1, 2, 3});
    assertEquals(key, equivalent);
    assertEquals(key.hashCode(), equivalent.hashCode());
}
```

If you only clone in the accessor, the test mutating `source` fails. If you only clone in the constructor, the test mutating `exposed` fails. Both alias paths must be tested separately.

For nested arrays, `clone()` only shallow-copies the outer array. Also mutate sub-arrays in tests if the record claims to protect the entire structure.

## 7. Organizing a JUnit Test Suite

The tests above can be placed in a single test class. A clean structure:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.*;
import org.junit.jupiter.api.Test;

class RecordEqualityTest {
    record UserKey(String tenant, String username) {}

    record SearchKey(List<String> filters) {
        SearchKey {
            filters = List.copyOf(
                new ArrayList<>(
                    Objects.requireNonNull(filters, "filters")
                )
            );
        }
    }

    record ByteKey(byte[] bytes) {
        ByteKey {
            bytes = Objects.requireNonNull(bytes, "bytes").clone();
        }

        @Override
        public byte[] bytes() {
            return bytes.clone();
        }

        @Override
        public boolean equals(Object other) {
            return this == other
                || (other instanceof ByteKey that
                    && Arrays.equals(bytes, that.bytes));
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(bytes);
        }
    }

    @Test
    void equalRecordsWorkAsHashKeys() {
        UserKey first = new UserKey("acme", "linh");
        UserKey second = new UserKey("acme", "linh");

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());

        Set<UserKey> set = new HashSet<>(List.of(first));
        Map<UserKey, String> map = new HashMap<>();
        map.put(first, "Linh");

        assertTrue(set.contains(second));
        assertEquals("Linh", map.get(second));
    }

    @Test
    void sourceMutationDoesNotChangeSnapshotKey() {
        List<String> source = new ArrayList<>(List.of("java"));
        SearchKey key = new SearchKey(source);
        int originalHash = key.hashCode();

        source.add("records");

        assertEquals(List.of("java"), key.filters());
        assertEquals(originalHash, key.hashCode());
    }

    @Test
    void arrayIsCopiedAtInputAndOutputBoundaries() {
        byte[] source = {1, 2, 3};
        ByteKey key = new ByteKey(source);
        source[0] = 99;

        byte[] exposed = key.bytes();
        exposed[1] = 88;

        assertArrayEquals(new byte[] {1, 2, 3}, key.bytes());
        assertEquals(key, new ByteKey(new byte[] {1, 2, 3}));
    }
}
```

This is a compact skeleton illustrating how to organize tests per contract. In real projects, keep separate tests for mutable nested elements and edge cases so failures are easy to pinpoint. Avoid cramming every assertion into a single long test.

## 8. Things You Should Not Assert in Tests

| Should not assert | Why | Proper assertion |
| --- | --- | --- |
| Two unequal objects must have different hashes | Hash collisions are valid | Only require equal objects to have equal hashes |
| `HashSet.contains` is always false after mutating an inserted element | Behavior when an element mutates affecting equality is undefined under the Set contract | Verify component mutation alters equality/hash and eliminate that design |
| `List.copyOf` makes mutable elements immutable | It is a shallow snapshot | Mutate an external element object and confirm the test detects the mutation |
| Lookup with the exact same instance proves equality works | Might only exercise identity/fast path | Look up using a newly constructed equal instance |
| Identical `toString()` proves two records are equal | `toString` is a display representation, not an equality contract | Use `equals` and `hashCode` |
| One passing test proves all thread interleavings are safe | A single test does not prove memory-model/thread safety | Design proper synchronization and use specialized concurrency testing tools when needed |

## 9. Running Tests in a Project

The examples use JUnit Jupiter 5. In a project already configured with JUnit 5, place tests in the test source set following the existing build convention and run the corresponding test task. With Maven Surefire or Gradle JUnit Platform, ensure the Jupiter test engine is configured.

There is no need to add a property-based testing framework just to verify a few small records. When custom equality is complex or involves many component types, property-based testing can supplement using a project-approved library; still keep readable business-example tests.

When a test fails, identify the root cause by layer:

1. Component equality disagrees with business logic.
2. `equals` and `hashCode` do not follow the same rule.
3. Source collection or mutable elements remain shared.
4. An accessor exposes a mutable reference.
5. The record is used as a hash key while state participating in equality mutates.

## 10. Record Testing Checklist

1. Are there equality tests for two distinct instances with identical components?
2. Are reflexivity, symmetry, transitivity, consistency, and comparison with `null` tested?
3. Do tests verify that equal records share the same `hashCode`?
4. Are `HashMap` and `HashSet` tested with newly constructed equivalent instances?
5. Is the input collection mutated after record creation to verify the snapshot?
6. Is the accessor verified not to allow modifying the snapshotted collection?
7. If a collection holds mutable objects, is mutation of an element itself tested?
8. If there is an array component, are input and output aliases tested separately?
9. Do tests avoid asserting unequal hashes for unequal objects?
10. Do tests avoid asserting a specific `contains` outcome after a mutation violating the Set contract?
11. Do tests verify public behavior rather than internal details of hash collections?
12. Are tests split by contract for easy diagnostics?

**Key Takeaway:** Record tests should confirm business equality, consistent hashing, lookup via equivalent instances, and resistance to external alias mutations. For collections, test both mutating the source list and mutating mutable elements; for arrays, test both input and output boundaries. Do not rely on hash collision outcomes or unspecified behavior after mutating a key stored in a hash collection.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, record equality and copy invariant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.lang.Object`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html).
- [Java SE 26 API — `java.util.Set`, element contract and behavior when elements mutate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html).
- [JUnit 5 User Guide — Jupiter assertions and tests](https://junit.org/junit5/docs/current/user-guide/).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
