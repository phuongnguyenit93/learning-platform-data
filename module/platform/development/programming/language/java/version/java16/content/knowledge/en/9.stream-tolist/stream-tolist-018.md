# Testing Empty Lists, Nulls, Ordering, Generic Types, and Mutability

When using `Stream.toList()`, tests should verify the contract published by the Java API: the result is an unmodifiable `List<T>`, preserves encounter order if the stream is ordered, and contains the elements emitted by the pipeline. The test suite should also cover edge cases such as empty streams, `null` elements, duplicate elements, parallel streams, and generic types.

An important point is separating **compile-time checks** from **runtime checks**. Generic types like `List<Animal>` are checked by the compiler during compilation; mutability, contents, and ordering can be tested with JUnit. Do not use implementation class names or `getClass()` to infer generic types or result behavior.

## 1. Define the contract to test

`Stream.toList()` has been available since Java 16 and returns an unmodifiable `List<T>`. Before writing tests, identify the guarantees to uphold:

| Property | Contract to test |
| --- | --- |
| Result type | `List<T>` matching the stream's element type. |
| Empty stream | Returns an empty list, not `null`. |
| Null elements | Preserved if the stream emits `null`. |
| Encounter order | Preserved if the stream has an encounter order. |
| Duplicate elements | Preserved; `toList()` does not deduplicate automatically. |
| Structural mutability | Mutators throw `UnsupportedOperationException`. |
| Implementation type | Not guaranteed by the API; do not test by class name. |
| Generic type | Checked by the compiler; generic types undergo type erasure at runtime. |

Basic example:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();
```

The `names` variable has static type `List<String>`. Callers can read and iterate over the list, but cannot modify its structure.

## 2. Testing an empty stream

When no elements are emitted, `toList()` returns an empty list. The result is not `null` and remains unmodifiable:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class EmptyStreamTest {
    @Test
    void returnsAnEmptyList() {
        List<String> result = Stream.<String>empty().toList();

        assertNotNull(result);
        assertTrue(result.isEmpty());
        assertEquals(0, result.size());
        assertThrows(UnsupportedOperationException.class,
            () -> result.add("An"));
    }
}
```

This test only checks the empty contract. Do not assert that the actual class is `List.of()` or a concrete implementation, because the Java API does not commit to that class.

## 3. Testing null elements

A stream can emit `null`, and `Stream.toList()` retains that element. When writing the expected value, do not use `List.of(...)` because that factory rejects `null`; use `Arrays.asList(...)` or another suitable way to build the expected list:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class NullElementTest {
    @Test
    void keepsNullElements() {
        List<String> result = Stream.<String>of("An", null, "Bình").toList();

        assertEquals(Arrays.asList("An", null, "Bình"), result);
        assertNull(result.get(1));
    }
}
```

Clearly distinguish three cases:

- Stream with a `null` element: `toList()` retains that element.
- Empty stream: `toList()` returns an empty list.
- `null` stream reference: `.toList()` cannot be called; the program throws `NullPointerException` when dereferencing the reference.

Do not confuse `Stream.toList()` with `Collectors.toUnmodifiableList()` or `List.of()`: those unmodifiable APIs reject `null` elements. When refactoring from another collector, clearly establish the null policy of both the data and the target API.

## 4. Testing encounter order on sequential and parallel streams

For an ordered source like `List`, `toList()` preserves that order. This guarantee also applies when the pipeline runs in parallel, provided the pipeline does not remove encounter order:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class EncounterOrderTest {
    @Test
    void preservesOrderForSequentialAndParallelStreams() {
        List<Integer> source = IntStream.rangeClosed(1, 1_000)
            .boxed()
            .toList();

        List<Integer> expected = IntStream.rangeClosed(1, 1_000)
            .map(number -> number * 2)
            .boxed()
            .toList();

        List<Integer> sequential = source.stream()
            .map(number -> number * 2)
            .toList();

        List<Integer> parallel = source.parallelStream()
            .map(number -> number * 2)
            .toList();

        assertEquals(expected, sequential);
        assertEquals(expected, parallel);
    }
}
```

Do not use `Thread.sleep()` or simulated processing delays to force an order. Tests should verify the result guaranteed by the API, not which thread runs the mapper first. The mapper in the example is stateless and side-effect-free, so the result is predictable.

## 5. Testing duplicate elements

`toList()` collects all elements emitted by the pipeline. It has no built-in deduplication:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class DuplicateElementTest {
    @Test
    void preservesDuplicatesAndTheirPositions() {
        List<String> result = Stream.of("A", "B", "A", "C", "B").toList();

        assertEquals(List.of("A", "B", "A", "C", "B"), result);
    }
}
```

If business logic requires deduplication, add `distinct()` to the pipeline and test that behavior separately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class DistinctElementTest {
    @Test
    void removesDuplicatesWhenDistinctIsRequested() {
        List<String> unique = Stream.of("A", "B", "A", "C", "B")
            .distinct()
            .toList();

        assertEquals(List.of("A", "B", "C"), unique);
    }
}
```

Do not convert expected or actual values to a `Set` in tests that need to verify occurrence counts, because `Set` discards duplicate information.

## 6. Do not assume order with unordered sources

`HashSet` does not promise encounter order. When streaming from such a source, do not test the result against a list with a fixed order. Check the set of values and element count instead:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class UnorderedSourceTest {
    @Test
    void checksElementsWithoutAssumingIterationOrder() {
        Set<String> source = new HashSet<>(List.of("An", "Bình", "Chi"));
        List<String> result = source.stream().toList();

        assertEquals(3, result.size());
        assertEquals(Set.of("An", "Bình", "Chi"), new HashSet<>(result));
    }
}
```

If order is a business requirement, create an explicit order using `sorted(comparator)` or use an ordered source. Do not let tests depend on the incidental order of `HashSet` on one machine or JDK version.

## 7. Testing mutability: mutators must throw an exception

`Stream.toList()` returns an unmodifiable list. Methods that modify structure or elements must throw `UnsupportedOperationException`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class UnmodifiableListTest {
    @Test
    void rejectsMutatingOperations() {
        List<String> result = List.of("An", "Bình", "Chi").stream().toList();

        assertThrows(UnsupportedOperationException.class,
            () -> result.add("Dung"));
        assertThrows(UnsupportedOperationException.class,
            () -> result.addAll(List.of("Dung")));
        assertThrows(UnsupportedOperationException.class,
            () -> result.set(0, "Anh"));
        assertThrows(UnsupportedOperationException.class,
            () -> result.remove("An"));
        assertThrows(UnsupportedOperationException.class,
            () -> result.remove(0));
        assertThrows(UnsupportedOperationException.class, result::clear);
        assertThrows(UnsupportedOperationException.class,
            () -> result.sort(String::compareTo));
        assertThrows(UnsupportedOperationException.class,
            () -> result.replaceAll(String::toUpperCase));
        assertThrows(UnsupportedOperationException.class,
            () -> result.removeIf(String::isBlank));
    }
}
```

Do not test only `add()`. Real code might mutate a list using `set()`, `sort()`, `replaceAll()`, `removeIf()`, an iterator, or views like `subList()`. Test the mutating operations that application consumers actually call.

Unmodifiable applies to the list structure; it does not mean element objects become immutable. For example, if elements are `StringBuilder`, callers can still mutate object state through `get()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class ElementMutabilityTest {
    @Test
    void listStructureIsUnmodifiableButElementCanStillBeMutable() {
        StringBuilder value = new StringBuilder("Java");
        List<StringBuilder> result = Stream.of(value).toList();

        result.get(0).append(" 16");

        assertEquals("Java 16", result.get(0).toString());
    }
}
```

This is the difference between an unmodifiable collection and deep immutability. If deeply immutable data is needed, use immutable elements or create independent snapshots for each element.

## 8. Checking generic types at compile time

`toList()` returns `List<T>` matching the stream's element type. The compiler checks generic assignments; a runtime assertion cannot fully prove the type parameter because Java performs type erasure.

Example widening from subtype to supertype using a type witness:

```java
import java.util.List;

class Animal {
    private final String name;

    Animal(String name) { this.name = name; }
    String name() { return name; }
}

class Dog extends Animal {
    Dog(String name) { super(name); }
}

class GenericTypeTest {
    static List<Animal> collectAnimals(List<Dog> dogs) {
        return dogs.stream()
            .<Animal>map(dog -> dog)
            .toList();
    }
}
```

The return type `List<Animal>` is verified by the compiler right inside the method. If you omit `.<Animal>map(...)` and write `return dogs.stream().toList();`, the expression has type `List<Dog>` and cannot be assigned to `List<Animal>` due to generic invariance.

The following snippet is an example that intentionally fails to compile:

```java
import java.util.List;

class Animal {}
class Dog extends Animal {}

class InvalidGenericAssignment {
    static List<Animal> collect(List<Dog> dogs) {
        return dogs.stream().toList();
        // Compile error: List<Dog> is not convertible to List<Animal>
    }
}
```

Do not put a non-compiling line into a running JUnit test. Test it with a separate compile-fail fixture if the project has compiler-testing infrastructure; for ordinary application tests, a method returning `List<Animal>` like the earlier example already verifies the valid assignment path.

If the API only needs to read subtypes, a wildcard can be used:

```java
import java.util.List;

class Animal {}
class Dog extends Animal {}

class WildcardGenericAssignment {
    static List<? extends Animal> collect(List<Dog> dogs) {
        return dogs.stream().toList();
    }
}
```

Do not use `getClass()` or the runtime class name to check generic parameters. The runtime class cannot distinguish `List<Dog>` from `List<Animal>` after type erasure.

## 9. Testing with a consolidated JUnit suite

In projects already using JUnit 5, you can group the core cases into one test class. The example below focuses on the API contract; the specialized tests in earlier sections help isolate causes when failures occur:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class StreamToListContractTest {
    @Test
    void emptyStreamProducesEmptyList() {
        List<String> result = Stream.<String>empty().toList();

        assertTrue(result.isEmpty());
        assertEquals(0, result.size());
    }

    @Test
    void nullElementIsPreserved() {
        List<String> result = Stream.<String>of("A", null, "B").toList();

        assertEquals(Arrays.asList("A", null, "B"), result);
    }

    @Test
    void duplicatesAndEncounterOrderArePreserved() {
        List<String> result = Stream.of("A", "B", "A").toList();

        assertEquals(List.of("A", "B", "A"), result);
    }

    @Test
    void listCannotBeModified() {
        List<String> result = Stream.of("A", "B").toList();

        assertThrows(UnsupportedOperationException.class,
            () -> result.add("C"));
        assertThrows(UnsupportedOperationException.class,
            () -> result.set(0, "X"));
    }
}
```

This consolidated test does not replace tests for parallel order, unordered sources, compile-time generics, or specific consumers. It provides a quick check for the core properties of `Stream.toList()`.

## 10. Common testing mistakes

| Incorrect testing practice | Why it is wrong | How to fix |
| --- | --- | --- |
| Asserting the result is always `ArrayList` | The API does not promise an implementation class. | Assert the interface type and guaranteed behaviors. |
| Using `List.of("A", null)` as expected | `List.of()` rejects null. | Use `Arrays.asList()` or an expected collection allowing null. |
| Asserting `HashSet` order | The source has no encounter order. | Compare value sets and counts, or sort explicitly. |
| Testing only `add()` | Consumers may call other mutators. | Test actual mutating operations like `set`, `sort`, `removeIf`. |
| Using `==` to compare contents | `==` compares reference identity. | Use `equals()` or content assertions. |
| Using reflection to check `List<Dog>` | Generic types are erased. | Verify assignment/return types at compile time. |
| Testing only compilation without running mutability tests | UOE errors occur at runtime. | Test both compile-time types and mutator behavior. |
| Assuming unmodifiable means elements are immutable | The list only locks structure, not internal object state. | Test or design deep snapshots when needed. |

## 11. Checking Java version and test scope

`Stream.toList()` has been available since Java 16. If the project supports Java 16 or later, compile tests with the exact toolchain or `--release` the project declares. If the baseline is lower than Java 16, tests using this API will not compile.

When reviewing the test suite, clearly separate:

- **Compile-time:** return types, generic assignments, type witnesses, and Java baseline.
- **Runtime:** contents, emptiness, nulls, duplicates, encounter order, and mutability.
- **Contract integration:** whether helpers or external APIs mutate the list.
- **Concurrency:** test parallel streams only when business logic uses parallel; do not assert mapper execution order.

You do not need to test every `List` method in every test. Thoroughly test the behaviors the application relies on, while keeping representative contract tests for the core guarantees of `toList()`.

## 12. Key takeaways

- An empty stream produces an empty list, not `null`.
- `Stream.toList()` retains `null` elements and duplicates emitted by the pipeline.
- Encounter order is preserved for ordered streams, even when the pipeline runs in parallel.
- Unordered sources like `HashSet` do not allow testing a fixed order.
- Mutators on the resulting list throw `UnsupportedOperationException`.
- An unmodifiable list does not make element objects immutable.
- Generic types must be checked at compile time; do not use reflection or class names to infer type parameters.
- Test against the API contract and the Java baseline the project actually supports.

A good test suite verifies both the output data and how callers are allowed to use the result. When testing `Stream.toList()`, verify edge cases, guaranteed ordering, compile-time generic types, and runtime mutability. That way, refactoring or upgrading the JDK carries little risk of breaking contracts the application depends on.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [List – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Java Language Specification, §4.6 – Type Erasure](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.6)
