# Designing a Regression Test Suite for Equality, Null Handling, and Unmodifiable Collections

A good regression test suite must verify the observable contracts of an application: two value objects with equivalent data must compare equal, `null` values must be handled according to the chosen policy, and unmodifiable collections must reject mutation operations. In modern Java, records automatically generate `equals()`/`hashCode()`, pattern matching for `instanceof` enables null-safe type checks, and APIs such as `List.of()`, `List.copyOf()`, and `Stream.toList()` have distinct immutability contracts.

You should not lump all these collections under a single "immutable" concept and write one generic assertion. `List.copyOf()` creates an unmodifiable snapshot; `Collections.unmodifiableList()` is an unmodifiable view of another list; `Stream.toList()` returns an unmodifiable list that permits `null` elements; whereas `Collectors.toUnmodifiableList()` rejects `null` elements. The test suite must explicitly capture these differences to detect regressions without depending on internal implementation classes.

This lesson belongs to the **Integrated Practice** chapter of the **JAVA_VERSION_JAVA16** module. It combines records, pattern matching for `instanceof`, and the Stream API standardized in Java 16 with collection factory/copy APIs still used in modern JDKs. Test examples use JUnit Jupiter 5; assertions rely on public API contracts rather than internal implementation details.

## 1. Identifying the Contracts to Protect

Before writing tests, explicitly document the behaviors the application guarantees:

| Area | Contract to Test | Regressions Caught |
| --- | --- | --- |
| Equality | Reflexive, symmetric, transitive, consistent; `null` is not equal to any object | Record/class component changes or broken `equals()` implementation |
| Hash code | Two equal objects must have the same `hashCode()` | Keys lost in `HashMap`/`HashSet` after modifying value semantics |
| Null | Constructors/APIs reject or accept `null` as designed | `NullPointerException` occurring at the wrong boundary or nulls leaking into domain |
| Pattern matching | `instanceof` with `null` evaluates to `false`; pattern variable only used on match | Null-handling or unexpected-type branches altered |
| Unmodifiable collection | Mutators throw `UnsupportedOperationException` | API accidentally returns a mutable collection |
| Snapshot/view | Source changes do or do not affect the result per chosen API | Mistakenly using a wrapper view instead of a snapshot or vice versa |
| Nulls in collections | Factories/collectors have distinct null policies | API switch silently changes null-element acceptance |

Split tests into focused contracts. When a test fails, its name should pinpoint the violated behavior rather than merely stating "collection test failed."

## 2. Testing the equals() and hashCode() Contract

According to the `Object.equals()` contract:

- **Reflexive:** `x.equals(x)` is always `true`.
- **Symmetric:** if `x.equals(y)` is `true`, then `y.equals(x)` must also be `true`.
- **Transitive:** if `x.equals(y)` and `y.equals(z)` are `true`, then `x.equals(z)` must be `true`.
- **Consistent:** results do not change across repeated calls if the compared data does not change.
- For any non-null object, `x.equals(null)` must be `false`.

The accompanying `hashCode()` rule: if two objects are equal according to `equals()`, they must produce the same hash code. Unequal objects are still allowed to collide on hash code; therefore, do not write tests requiring hash codes to always be distinct.

### Records and Component-Based Equality

Records automatically generate `equals()` and `hashCode()` from their record components. Example:

~~~java
record Customer(String id, String name) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
    }
}
~~~

Two independent `Customer` instances with the same `id` and `name` are equal. Tests should verify both direct equality and behavior when the record is used as a key in collections:

~~~java
@Test
void recordEqualityAndHashCodeFollowComponents() {
    Customer first = new Customer("C-01", "An");
    Customer sameValue = new Customer("C-01", "An");
    Customer different = new Customer("C-02", "An");

    assertNotSame(first, sameValue);
    assertEquals(first, sameValue);
    assertEquals(first.hashCode(), sameValue.hashCode());
    assertNotEquals(first, different);

    Set<Customer> customers = new HashSet<>();
    customers.add(first);
    customers.add(sameValue);
    assertEquals(1, customers.size());

    Map<Customer, String> lookup = new HashMap<>();
    lookup.put(first, "active");
    assertEquals("active", lookup.get(sameValue));
}
~~~

### Verifying Equality Properties

For a record with generated `equals()`, a sample test:

~~~java
@Test
void recordEqualityContractIsReflexiveSymmetricAndTransitive() {
    Customer a = new Customer("C-01", "An");
    Customer b = new Customer("C-01", "An");
    Customer c = new Customer("C-01", "An");

    assertTrue(a.equals(a));                         // Reflexive
    assertTrue(a.equals(b));
    assertTrue(b.equals(a));                         // Symmetric
    assertTrue(b.equals(c));
    assertTrue(a.equals(c));                         // Transitive
    boolean firstComparison = a.equals(b);
    for (int i = 0; i < 5; i++) {
        assertEquals(firstComparison, a.equals(b));  // Consistent
    }
    assertFalse(a.equals(null));
    assertFalse(a.equals("C-01"));
    assertEquals(a.hashCode(), b.hashCode());
}
~~~

The consistency assertion in the example simply demonstrates repeated calls on an unchanging object. For classes with mutable state, separately check whether state used in equality can be mutated after the object is used as a key. Ideally, keys in `HashMap`/`HashSet` should have immutable equality state.

## 3. Commonly Missed Equality Cases

### Different Types or Different Record Types

With default generated `equals()`, a record only equals an instance of the exact same record type with matching components. Two different record types do not become equal merely because they share component names and values:

~~~java
record UserCode(String value) {}
record OrderCode(String value) {}

@Test
void differentRecordTypesAreNotEqual() {
    assertNotEquals(new UserCode("A-1"), new OrderCode("A-1"));
}
~~~

### Array Components

Do not assume records compare array contents with deep equality. Arrays use identity equality, so two separate arrays containing the same bytes are still unequal when stored as a record component:

~~~java
record Payload(byte[] bytes) {}

@Test
void recordArrayComponentUsesArrayEqualitySemantics() {
    Payload first = new Payload(new byte[] {1, 2});
    Payload second = new Payload(new byte[] {1, 2});

    assertNotEquals(first, second);
}
~~~

If the domain requires content comparison, wrap the array in a value type with appropriate `equals()`/`hashCode()` or implement custom semantics intentionally. Also consider defensive copies in constructors and accessors so the array cannot be mutated after the object is used as a key.

### Mutable Components

Records do not automatically make component objects immutable. For example, `record Tags(List<String> values)` can still hold a mutable list if passed directly. When a component participates in equality/hash code, mutating the list after inserting the record into a `HashSet` can break lookup behavior.

If the domain requires an unmodifiable snapshot, copy it in the compact constructor:

~~~java
record Tags(List<String> values) {
    Tags {
        values = List.copyOf(values);
    }
}
~~~

This snippet also rejects a null list or null elements, matching the contract of `List.copyOf()`. If the domain must allow nulls, choose an appropriate representation and copy strategy rather than applying `List.copyOf()` mechanically.

## 4. Testing Nulls and Pattern Matching for instanceof

Pattern matching for `instanceof` in Java 16 allows declaring a pattern variable directly at the type test:

~~~java
static boolean isNonBlankText(Object value) {
    return value instanceof String text && !text.isBlank();
}
~~~

If `value` is `null`, `instanceof` returns `false`; the right-hand side of `&&` is not evaluated and `text` is not accessed. This behavior is helpful for avoiding manual casts and null errors during type checks.

Test:

~~~java
@Test
void instanceofPatternHandlesNullAndUnexpectedTypes() {
    assertFalse(isNonBlankText(null));
    assertFalse(isNonBlankText(42));
    assertFalse(isNonBlankText("   "));
    assertTrue(isNonBlankText("Java"));
}
~~~

Do not confuse `instanceof` behavior with domain null policies. Just because `instanceof` is null-safe does not mean constructors or business APIs should accept null.

### Objects.equals() and requireNonNull()

`Objects.equals(a, b)` handles two null values safely:

~~~java
@Test
void objectsEqualsHandlesNullSymmetrically() {
    assertTrue(Objects.equals(null, null));
    assertFalse(Objects.equals(null, "Java"));
    assertFalse(Objects.equals("Java", null));
    assertTrue(Objects.equals("Java", "Java"));
}
~~~

When null is invalid in the domain, fail fast in the constructor or API boundary:

~~~java
@Test
void customerRejectsNullRequiredComponents() {
    assertThrows(NullPointerException.class,
            () -> new Customer(null, "An"));
    assertThrows(NullPointerException.class,
            () -> new Customer("C-01", null));
}
~~~

Test the specific exception type and throw site according to the chosen contract. Do not catch all exceptions and ignore them, as that can mask another regression.

## 5. Distinguishing Types of Unmodifiable Collections

Different APIs may all reject mutators while differing in data source, snapshot behavior, and null handling:

| API | Modifiable via returned reference? | Reflects changes from source? | Null elements |
| --- | --- | --- | --- |
| `List.of(...)` | No | No external source | Rejected |
| `List.copyOf(source)` | No | Does not reflect subsequent changes to mutable source | Rejected |
| `Stream.toList()` | No | Materialized stream result | Allowed |
| `Collectors.toUnmodifiableList()` | No | Collector result | Rejected |
| `Collections.unmodifiableList(source)` | Not via wrapper | Yes, wrapper is a view of source | Depends on source |

"Unmodifiable" means the collection cannot be mutated through that reference. It does not guarantee the inner objects are immutable, nor does it guarantee every collection shares the same null or snapshot policy.

## 6. Testing List.of() and List.copyOf()

`List.of()` creates an unmodifiable list and rejects null elements:

~~~java
@Test
void listOfRejectsMutationAndNull() {
    List<String> values = List.of("a", "b");

    assertEquals(List.of("a", "b"), values);
    assertThrows(UnsupportedOperationException.class,
            () -> values.add("c"));
    assertThrows(NullPointerException.class,
            () -> List.of("a", (String) null));
}
~~~

`List.copyOf()` creates an unmodifiable collection from a source. When the original source is mutable, modifying the source after copying does not change the snapshot:

~~~java
@Test
void listCopyOfIsAnUnmodifiableSnapshot() {
    List<String> source = new ArrayList<>(List.of("a"));
    List<String> snapshot = List.copyOf(source);

    source.add("b");

    assertEquals(List.of("a"), snapshot);
    assertEquals(List.of("a", "b"), source);
    assertThrows(UnsupportedOperationException.class,
            () -> snapshot.add("c"));
}
~~~

Do not assert that `List.copyOf(source)` must return a different object reference from source in every case. The API may reuse an already unmodifiable collection; reference identity of the result is not a contract to depend on.

## 7. Testing Stream.toList() and Collectors.toUnmodifiableList()

`Stream.toList()` was added in Java 16. The result is an unmodifiable list; null elements in the stream can still appear in the result:

~~~java
@Test
void streamToListIsUnmodifiableAndCanContainNull() {
    List<String> values = Stream.<String>of("a", null).toList();

    assertEquals(2, values.size());
    assertEquals("a", values.get(0));
    assertNull(values.get(1));
    assertThrows(UnsupportedOperationException.class,
            () -> values.add("b"));
}
~~~

Meanwhile, `Collectors.toUnmodifiableList()` rejects nulls:

~~~java
@Test
void toUnmodifiableListRejectsNullElement() {
    assertThrows(NullPointerException.class,
            () -> Stream.<String>of("a", null)
                    .collect(Collectors.toUnmodifiableList()));
}
~~~

This is an important distinction when refactoring from a collector to `Stream.toList()`. If the business contract disallows nulls, validate or filter nulls explicitly before collecting rather than accidentally relying on one API's exception.

Do not assume `Collectors.toList()` always returns a mutable list or a specific implementation class; that collector's contract makes no such guarantees. When an unmodifiable result is required, use an API with an explicit unmodifiable contract.

## 8. Testing Collections.unmodifiableList() as a View

`Collections.unmodifiableList(source)` creates a wrapper that disallows modifying the collection through the wrapper. It does not create an independent snapshot: direct mutations on `source` remain visible through the wrapper.

~~~java
@Test
void unmodifiableListIsAViewOfItsBackingList() {
    List<String> backing = new ArrayList<>(List.of("a"));
    List<String> view = Collections.unmodifiableList(backing);

    backing.add("b");

    assertEquals(List.of("a", "b"), view);
    assertThrows(UnsupportedOperationException.class,
            () -> view.add("c"));
}
~~~

If a snapshot is needed, consider `List.copyOf()`. If a view reflecting source changes is needed, an unmodifiable wrapper may fit. Choose according to the published API semantics.

## 9. Testing Set.of() and Map.of()

Collection factories on `Set` and `Map` impose additional constraints on duplicate elements and keys:

~~~java
@Test
void setAndMapFactoriesRejectDuplicatesAndNulls() {
    assertThrows(IllegalArgumentException.class,
            () -> Set.of("a", "a"));
    assertThrows(NullPointerException.class,
            () -> Set.of("a", (String) null));
    assertThrows(IllegalArgumentException.class,
            () -> Map.of("a", 1, "a", 2));
    assertThrows(NullPointerException.class,
            () -> Map.of("a", (String) null));
}
~~~

Do not rely on the iteration order of `Set.of()` or `Map.of()`. If ordering is part of business requirements, pick a collection type with an appropriate ordering contract and test that order explicitly.

## 10. Integrated Regression Test Suite with JUnit Jupiter 5

The following example combines the key contracts into a single test class. In a real project, place production records in main sources and test those types directly; nesting records inside the test class here simply keeps the example self-contained.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class ValueAndCollectionRegressionTest {
    record Customer(String id, String name) {
        Customer {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(name, "name");
        }
    }

    record Tags(List<String> values) {
        Tags {
            values = List.copyOf(values);
        }
    }

    record Payload(byte[] bytes) {}

    static boolean isNonBlankText(Object value) {
        return value instanceof String text && !text.isBlank();
    }

    @Test
    void recordEqualityAndHashCode() {
        Customer a = new Customer("C-01", "An");
        Customer b = new Customer("C-01", "An");
        Customer c = new Customer("C-01", "An");
        Customer different = new Customer("C-02", "An");

        assertNotSame(a, b);
        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
        assertNotEquals(a, different);
        assertTrue(a.equals(a));
        assertTrue(a.equals(b));
        assertTrue(b.equals(a));
        assertTrue(b.equals(c));
        assertTrue(a.equals(c));
        assertFalse(a.equals(null));

        Set<Customer> set = new HashSet<>(List.of(a, b));
        assertEquals(1, set.size());
    }

    @Test
    void recordDefensivelyCopiesMutableCollectionComponent() {
        List<String> source = new ArrayList<>(List.of("java"));
        Tags tags = new Tags(source);

        source.add("streams");

        assertEquals(List.of("java"), tags.values());
        assertThrows(UnsupportedOperationException.class,
                () -> tags.values().add("records"));
    }

    @Test
    void recordArrayComponentUsesArrayIdentity() {
        Payload a = new Payload(new byte[] {1, 2});
        Payload b = new Payload(new byte[] {1, 2});

        assertNotEquals(a, b);
    }

    @Test
    void requiredComponentsRejectNull() {
        assertThrows(NullPointerException.class,
                () -> new Customer(null, "An"));
        assertThrows(NullPointerException.class,
                () -> new Customer("C-01", null));
    }

    @Test
    void nullAndPatternMatchingBehavior() {
        assertTrue(Objects.equals(null, null));
        assertFalse(Objects.equals(null, "Java"));
        assertFalse(isNonBlankText(null));
        assertFalse(isNonBlankText(10));
        assertFalse(isNonBlankText("  "));
        assertTrue(isNonBlankText("Java"));
    }

    @Test
    void listFactoriesAndCopiesAreUnmodifiable() {
        List<String> fixed = List.of("a", "b");
        assertThrows(UnsupportedOperationException.class,
                () -> fixed.add("c"));
        assertThrows(NullPointerException.class,
                () -> List.of("a", (String) null));

        List<String> source = new ArrayList<>(List.of("a"));
        List<String> copy = List.copyOf(source);
        source.add("b");
        assertEquals(List.of("a"), copy);
        assertThrows(UnsupportedOperationException.class,
                () -> copy.add("c"));
    }

    @Test
    void streamCollectionFactoriesHaveDifferentNullContracts() {
        List<String> streamList = Stream.<String>of("a", null).toList();
        assertNull(streamList.get(1));
        assertThrows(UnsupportedOperationException.class,
                () -> streamList.add("b"));

        assertThrows(NullPointerException.class,
                () -> Stream.<String>of("a", null)
                        .collect(Collectors.toUnmodifiableList()));
    }

    @Test
    void unmodifiableWrapperReflectsBackingChanges() {
        List<String> backing = new ArrayList<>(List.of("a"));
        List<String> view = Collections.unmodifiableList(backing);

        backing.add("b");
        assertEquals(List.of("a", "b"), view);
        assertThrows(UnsupportedOperationException.class,
                () -> view.add("c"));
    }

    @Test
    void setAndMapFactoriesRejectInvalidEntries() {
        assertThrows(IllegalArgumentException.class,
                () -> Set.of("a", "a"));
        assertThrows(NullPointerException.class,
                () -> Set.of("a", (String) null));
        assertThrows(IllegalArgumentException.class,
                () -> Map.of("a", 1, "a", 2));
        assertThrows(NullPointerException.class,
                () -> Map.of("a", (String) null));
    }
}
~~~

The test class uses `Stream.toList()` and therefore must be compiled with JDK 16 or later. JUnit Jupiter 5 is the testing framework; use the JUnit version supported by the project and configure the test runner accordingly.

## 11. Pre-Merge Regression Matrix

| Area | Minimum Tests | Expected Outcome |
| --- | --- | --- |
| Record equality | Two instances with identical components | `equals()` is true and hash codes match |
| Equality contract | Reflexive, symmetric, transitive, null | Properties always hold |
| Hash collections | Equivalent key/value objects | `HashSet` deduplicates; `HashMap` lookup by equivalent key succeeds |
| Record arrays | Two arrays with different identity but same contents | Not deep-equal by default |
| Null constructor | Required component is null | Throws `NullPointerException` at defined boundary |
| Pattern matching | null, wrong type, blank string, and valid string | Correct branch runs without NPE |
| `List.of()` | Mutator and null element | `UnsupportedOperationException` and `NullPointerException` |
| `List.copyOf()` | Mutate source after copying | Snapshot unchanged; mutator on copy rejected |
| `Stream.toList()` | Mutator and null element | Unmodifiable list; null element retained |
| `toUnmodifiableList()` | Stream containing null | Throws `NullPointerException` |
| Unmodifiable view | Mutate backing list and mutate via view | View reflects backing changes; mutator via view rejected |
| Set/Map factories | Duplicates and nulls | Duplicates rejected; nulls rejected |

## 12. Assertions to Avoid Writing

- Do not assert implementation class names like `ImmutableCollections$ListN`; that is an internal detail.
- Do not assert that two calls to `List.copyOf()` must return the same or different references.
- Do not assume `Collectors.toList()` is always mutable.
- Do not assume `Set.of()` or `Map.of()` have a fixed iteration order.
- Do not assume all unmodifiable collections reject null in the same way.
- Do not assume records automatically deep-compare arrays or make mutable components immutable.
- Do not assert that hash codes of unequal objects must differ; hash collisions are valid.
- Do not test only for a generic exception; verify the exact exception type specified by the API contract.

## 13. Workflow for Adding Regression Tests When Fixing Code

1. Write a test reproducing the buggy behavior before fixing the implementation.
2. Lock down the contract: which components determine equality, where nulls are rejected, and whether collections are snapshots or views.
3. Add positive and negative tests: valid data, nulls, unexpected types, mutators, and duplicates.
4. Run the relevant test class and the full test suite appropriate for the change.
5. If replacing a collection API, inspect all callers to see whether they depend on mutability, nulls, or ordering.
6. Keep assertions tied to the API contract; remove assertions coupled to implementation details.
7. Once the regression test passes, keep it in the suite to guard future changes.

## 14. Self-Check Exercise

An API currently returns `Collections.unmodifiableList(backing)`. The development team changes it to `List.copyOf(backing)` to "optimize the collection." A caller previously relied on the view reflecting the latest updates to `backing`. At the same time, a pipeline switches from `Collectors.toUnmodifiableList()` to `Stream.toList()`.

Answer the following:

1. Why might the caller observe different behavior after switching to `List.copyOf()`?
2. Which assertion proves that the old view reflects changes to the backing list?
3. How do `Stream.toList()` and `Collectors.toUnmodifiableList()` differ regarding null elements?
4. Which test protects equality/hashCode for a record used as a key in a `HashMap`?
5. Why should you avoid asserting the returned list's implementation class?

**Answers:**

1. `Collections.unmodifiableList()` is a view; `List.copyOf()` creates a snapshot that does not reflect subsequent changes to the mutable source.
2. Add an element to the backing list and assert that the element appears in the view; simultaneously verify that mutators via the view throw `UnsupportedOperationException`.
3. `Stream.toList()` can retain null elements; `Collectors.toUnmodifiableList()` rejects nulls with `NullPointerException`.
4. Construct two record instances with distinct identities but equal components, put one as a key and get using the other, and assert that their hash codes match.
5. The implementation class is an internal detail that may change; the contract to test is the mutability, equality, null handling, and ordering guaranteed by the API.

## Key Takeaways

**A regression test suite must protect equality, null handling, and collection contracts according to exact API semantics.** Records automatically generate component-based equality but do not deep-compare arrays; mutable component objects can still alter hash codes. Pattern matching `instanceof` is null-safe, whereas constructors and APIs still need explicit null policies. `List.of()`, `List.copyOf()`, `Stream.toList()`, `Collectors.toUnmodifiableList()`, and `Collections.unmodifiableList()` are all unmodifiable through the returned reference but differ in null handling, snapshot behavior, and backing views. Test against contracts, not implementation classes.

## References

- [Oracle Java SE 26 — Object.equals and hashCode](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html)
- [Oracle Java SE 26 — Record Classes](https://docs.oracle.com/en/java/javase/26/language/records.html)
- [Oracle Java SE 26 — List](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Oracle Java SE 26 — Stream.toList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Oracle Java SE 26 — Collectors.toUnmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList())
- [Oracle Java SE 26 — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List))
- [JEP 395 — Records](https://openjdk.org/jeps/395)
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394)
