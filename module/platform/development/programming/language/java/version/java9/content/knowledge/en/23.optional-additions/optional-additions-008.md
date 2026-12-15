# Testing Present and Empty Optional Cases in Java

## 1. Goal of Testing `Optional`

`Optional` represents a result that may or may not have a value. When testing a method that returns an `Optional`, both branches must be verified:

- **Present:** the `Optional` contains the exact object or value expected by the business logic.
- **Empty:** the `Optional` represents the absence of a result using `Optional.empty()`, rather than returning `null`.

A test that only calls `isPresent()` or `isEmpty()` is usually insufficient. For the present case, verify the inner content as well. For the empty case, verify that the absent-data handling branch behaves properly.

`Optional` is a value-based class. Do not compare two `Optional`s with the `==` operator and do not rely on whether `Optional.empty()` returns the same instance. Use `equals()`, `isPresent()`, or `isEmpty()` to check state.

## 2. Preparing Clear Test Data

Example of a service that looks up usernames by ID:

~~~java
import java.util.Map;
import java.util.Optional;

public class UserDirectory {
    private final Map<Integer, String> names = Map.of(
        1, "An",
        2, "Binh"
    );

    public Optional<String> findName(int id) {
        return Optional.ofNullable(names.get(id));
    }
}
~~~

The method returns:

- An `Optional` containing the name when the ID exists.
- `Optional.empty()` when the ID is not in the `Map`.

Test data should be fixed and easy to understand. Avoid depending on databases, wall-clock time, network, or external state when the goal is solely to test `Optional` handling. If the method requires a repository or other API, replace dependencies with mocks or fakes according to the project's test structure.

## 3. Testing the Present Case

For an existing ID, the test should verify that the `Optional` is non-null, holds a value, and has the exact expected value:

~~~java
@Test
void findNameReturnsValueWhenIdExists() {
    UserDirectory directory = new UserDirectory();

    Optional<String> actual = directory.findName(1);

    assertNotNull(actual);
    assertTrue(actual.isPresent());
    assertEquals("An", actual.orElseThrow());
}
~~~

You can write this concisely by comparing the entire `Optional`:

~~~java
assertEquals(Optional.of("An"), directory.findName(1));
~~~

This comparison checks both state and content at the same time. In longer tests, keeping both `assertTrue(isPresent())` and `assertEquals(value, orElseThrow())` can make failure messages easier to read, though there is no need to repeat assertions if they add no information.

Do not call `get()` unconditionally. If the result is unexpectedly empty, `get()` throws `NoSuchElementException`, which often makes the test failure reason harder to read. After confirming presence, `orElseThrow()` clearly expresses the intent to retrieve a required result.

## 4. Testing the Empty Case

For a non-existent ID, the method should return `Optional.empty()`:

~~~java
@Test
void findNameReturnsEmptyWhenIdDoesNotExist() {
    UserDirectory directory = new UserDirectory();

    Optional<String> actual = directory.findName(99);

    assertNotNull(actual);
    assertTrue(actual.isEmpty());
    assertEquals(Optional.empty(), actual);
}
~~~

`isEmpty()` was added in Java 11. If the project needs to run on Java 9 or Java 10, use `!isPresent()` to check the empty branch.

The `assertNotNull(actual)` assertion helps catch API contract bugs: a method returning `Optional` should not return `null` instead of `Optional.empty()`. If `actual` is `null`, calls to `isEmpty()` or `equals()` cannot verify the empty state properly.

Do not use `assertSame(Optional.empty(), actual)`. `Optional` is a value-based class; checking identity is not a contract to assert. Use `assertEquals(Optional.empty(), actual)` or `assertTrue(actual.isEmpty())`.

## 5. Testing `map` and `filter` in Both States

`map` transforms the value inside an `Optional` when present. If the `Optional` is empty, the mapper is not invoked and the result remains empty:

~~~java
@Test
void mapTransformsPresentValueAndPreservesEmpty() {
    UserDirectory directory = new UserDirectory();

    Optional<String> found = directory.findName(1)
        .map(String::toUpperCase);
    Optional<String> missing = directory.findName(99)
        .map(String::toUpperCase);

    assertEquals(Optional.of("AN"), found);
    assertEquals(Optional.empty(), missing);
}
~~~

`filter` keeps the value if the predicate is true. If the predicate is false or the initial `Optional` is empty, the result is `Optional.empty()`:

~~~java
@Test
void filterKeepsMatchingValueAndEmptiesNonMatchingValue() {
    Optional<String> name = Optional.of("An");

    assertEquals(Optional.of("An"), name.filter(value -> value.startsWith("A")));
    assertEquals(Optional.empty(), name.filter(value -> value.startsWith("B")));
    assertEquals(Optional.empty(), Optional.<String>empty()
        .filter(value -> value.startsWith("A")));
}
~~~

These two transformations are commonly used in `Optional` processing chains. When testing, include both the present and empty branches to ensure the transformation neither loses nor fabricates unintended data.

## 6. Testing Default Values and `Supplier`

`orElse` returns a default value when the `Optional` is empty. `orElseGet` accepts a `Supplier` and calls the `Supplier` only when the `Optional` is empty.

~~~java
@Test
void orElseReturnsFallbackOnlyForEmptyResult() {
    assertEquals("An", Optional.of("An").orElse("Guest"));
    assertEquals("Guest", Optional.<String>empty().orElse("Guest"));
}

@Test
void orElseGetCallsSupplierOnlyForEmptyResult() {
    AtomicInteger calls = new AtomicInteger();
    Supplier<String> fallback = () -> {
        calls.incrementAndGet();
        return "Guest";
    };

    assertEquals("An", Optional.of("An").orElseGet(fallback));
    assertEquals(0, calls.get());

    assertEquals("Guest", Optional.<String>empty().orElseGet(fallback));
    assertEquals(1, calls.get());
}
~~~

The key point to test is that the `Supplier` is not invoked when the `Optional` holds a value. This is an important distinction because an expression passed to `orElse` is evaluated before the method is called, whereas the `Supplier` of `orElseGet` runs only when a fallback is needed.

If the fallback creates expensive objects or has side effects, testing the `Supplier` invocation count helps detect redundant execution.

## 7. Testing `orElseThrow` and Factory Methods

The no-argument `orElseThrow()` returns the value when the `Optional` has data and throws `NoSuchElementException` when empty:

~~~java
@Test
void orElseThrowReturnsValueOrThrowsForEmpty() {
    assertEquals("An", Optional.of("An").orElseThrow());

    assertThrows(
        NoSuchElementException.class,
        () -> Optional.<String>empty().orElseThrow()
    );
}
~~~

You should also distinguish the two ways of creating an `Optional` from possibly null data:

- `Optional.of(value)` requires `value` to be non-null and throws `NullPointerException` if `null` is passed.
- `Optional.ofNullable(value)` accepts `null` and converts it into `Optional.empty()`.

~~~java
@Test
void factoriesHandleNullAsSpecified() {
    assertThrows(
        NullPointerException.class,
        () -> Optional.<String>of(null)
    );

    assertEquals(Optional.empty(), Optional.ofNullable(null));
    assertEquals(Optional.of("An"), Optional.ofNullable("An"));
}
~~~

If a method is declared to return `Optional`, it should always return a non-null `Optional` object. Do not use `Optional.ofNullable(result)` in tests to hide that the method returned `null`; use `assertNotNull(result)` to catch contract violations.

## 8. Complete JUnit Jupiter Test Suite

JUnit Jupiter provides `@Test` and assertions such as `assertEquals`, `assertTrue`, `assertNotNull`, and `assertThrows`. The following example places the class under test inside the test class so it can be read and run standalone in a project configured with JUnit Jupiter.

**File `UserDirectoryTest.java`:**

~~~java
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class UserDirectoryTest {
    private final UserDirectory directory = new UserDirectory();

    @Test
    void findNameReturnsValueWhenIdExists() {
        Optional<String> actual = directory.findName(1);

        assertNotNull(actual);
        assertTrue(actual.isPresent());
        assertEquals("An", actual.orElseThrow());
    }

    @Test
    void findNameReturnsEmptyWhenIdDoesNotExist() {
        Optional<String> actual = directory.findName(99);

        assertNotNull(actual);
        assertTrue(actual.isEmpty());
        assertEquals(Optional.empty(), actual);
    }

    @Test
    void mapTransformsPresentValueAndPreservesEmpty() {
        assertEquals(
            Optional.of("AN"),
            directory.findName(1).map(String::toUpperCase)
        );
        assertEquals(
            Optional.empty(),
            directory.findName(99).map(String::toUpperCase)
        );
    }

    @Test
    void filterKeepsMatchingValueAndEmptiesNonMatchingValue() {
        Optional<String> name = directory.findName(1);

        assertEquals(Optional.of("An"), name.filter(value -> value.startsWith("A")));
        assertEquals(Optional.empty(), name.filter(value -> value.startsWith("B")));
        assertEquals(Optional.empty(), directory.findName(99)
            .filter(value -> value.startsWith("A")));
    }

    @Test
    void orElseGetCallsSupplierOnlyForEmptyResult() {
        AtomicInteger calls = new AtomicInteger();
        Supplier<String> fallback = () -> {
            calls.incrementAndGet();
            return "Guest";
        };

        assertEquals("An", directory.findName(1).orElseGet(fallback));
        assertEquals(0, calls.get());

        assertEquals("Guest", directory.findName(99).orElseGet(fallback));
        assertEquals(1, calls.get());
    }

    @Test
    void orElseThrowFailsForEmptyResult() {
        assertEquals("An", directory.findName(1).orElseThrow());
        assertThrows(
            NoSuchElementException.class,
            () -> directory.findName(99).orElseThrow()
        );
    }

    @Test
    void factoriesHandleNullAsSpecified() {
        assertThrows(
            NullPointerException.class,
            () -> Optional.<String>of(null)
        );
        assertEquals(Optional.empty(), Optional.ofNullable(null));
    }

    private static final class UserDirectory {
        private final Map<Integer, String> names = Map.of(
            1, "An",
            2, "Binh"
        );

        Optional<String> findName(int id) {
            return Optional.ofNullable(names.get(id));
        }
    }
}
~~~

Run with Maven in a project that declares JUnit Jupiter in test scope:

~~~bash
mvn test
~~~

Or run the Gradle `test` task if the project uses Gradle and has configured JUnit Platform:

~~~bash
./gradlew test
~~~

JUnit Jupiter must be present in test dependencies and the test engine must be enabled according to the project's build configuration. There is no need to add dependencies to the production application just to use assertions in tests.

## 9. Framework-Free Smoke Test

When you want to quickly verify `Optional` behavior using only the JDK, you can write a standalone Java program with simple assertions:

**File `OptionalCasesDemo.java`:**

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class OptionalCasesDemo {
    private static final Map<Integer, String> USERS = Map.of(
        1, "An",
        2, "Binh"
    );

    private static Optional<String> findName(int id) {
        return Optional.ofNullable(USERS.get(id));
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Optional<String> found = findName(1);
        check(found.isPresent(), "expected a value");
        check(found.equals(Optional.of("An")), "unexpected value");
        System.out.println("found present: " + found.isPresent());
        System.out.println("found value: " + found.orElseThrow());

        Optional<String> missing = findName(99);
        check(missing.isEmpty(), "expected empty");
        check(missing.equals(Optional.empty()), "unexpected empty result");
        System.out.println("missing empty: " + missing.isEmpty());

        check(found.map(String::toUpperCase).equals(Optional.of("AN")),
                "map value failed");
        check(missing.map(String::toUpperCase).isEmpty(),
                "map empty failed");
        System.out.println("map value: " + found.map(String::toUpperCase).orElseThrow());
        System.out.println("map empty: " + missing.map(String::toUpperCase).isEmpty());

        check(found.filter(name -> name.startsWith("A")).isPresent(),
                "filter match failed");
        check(found.filter(name -> name.startsWith("B")).isEmpty(),
                "filter mismatch failed");
        System.out.println("filter accepted: "
                + found.filter(name -> name.startsWith("A")).isPresent());
        System.out.println("filter rejected: "
                + found.filter(name -> name.startsWith("B")).isEmpty());

        AtomicInteger calls = new AtomicInteger();
        Supplier<String> fallback = () -> {
            calls.incrementAndGet();
            return "Guest";
        };

        check(found.orElseGet(fallback).equals("An"), "present fallback failed");
        check(calls.get() == 0, "fallback should not run for present value");
        System.out.println("orElseGet calls for present: " + calls.get());

        check(missing.orElseGet(fallback).equals("Guest"), "empty fallback failed");
        check(calls.get() == 1, "fallback should run once for empty value");
        System.out.println("orElseGet calls for empty: " + calls.get());

        check(Optional.ofNullable(null).isEmpty(), "ofNullable(null) should be empty");
        try {
            Optional.of(null);
            throw new AssertionError("Optional.of(null) should fail");
        } catch (NullPointerException expected) {
            System.out.println("Optional.of(null): rejected");
        }
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all OptionalCasesDemo.java
java OptionalCasesDemo
~~~

Standard output:

~~~text
found present: true
found value: An
missing empty: true
map value: AN
map empty: true
filter accepted: true
filter rejected: true
orElseGet calls for present: 0
orElseGet calls for empty: 1
Optional.of(null): rejected
~~~

The program uses `check()` to stop immediately when a result is wrong. Therefore, the output above is printed in full only if all test conditions pass.

## 10. Common Mistakes When Writing Tests

- **Checking only `isPresent()`:** the present case could still return the wrong content. Verify the expected value as well.
- **Using `get()` without checking:** if the `Optional` is empty, `get()` throws `NoSuchElementException`. Use `orElseThrow()` after verifying the state.
- **Comparing with `==`:** `Optional` is a value-based class. Use `equals()`, `isPresent()`, or `isEmpty()`.
- **Accepting a method that returns `null`:** an API returning `Optional` must return `Optional.empty()` when there is no result. Use `assertNotNull` to verify the contract.
- **Wrapping the result with `ofNullable` in tests:** doing so can turn a `null`-return bug into `Optional.empty()` and mask the method's bug.
- **Testing only the present branch:** always include test cases for missing IDs, absent data, or non-matching predicates.
- **Not verifying the `Supplier`:** if the fallback has side effects or high cost, verify that `orElseGet` runs only when the `Optional` is empty.
- **Confusing `of` and `ofNullable`:** `of(null)` throws `NullPointerException`; `ofNullable(null)` creates `Optional.empty()`.
- **Tests depending on external data:** use fixed data or fake dependencies so results are stable and reproducible.

## 11. Checklist for an `Optional` Test Suite

| Case | What to verify |
|---|---|
| Data present | `Optional` is non-null, present, and contains the exact value |
| Data absent | `Optional` is non-null and empty |
| `map` on present | Value is transformed properly |
| `map` on empty | Result remains empty |
| `filter` matches | Value is retained |
| `filter` does not match | Result is empty |
| `orElse`/`orElseGet` | Fallback matches each state |
| `orElseThrow` | Value is returned or the right exception is thrown |
| `of`/`ofNullable` | `null` is handled per contract |
| `Supplier` | Invoked only when fallback is needed |

Not every method needs all of the cases above. Choose tests according to the actual behavior of the method under test. For a simple lookup method, the two cases (present and empty) form the foundation; add transformation or fallback cases when the method uses those operations.

## 12. Key Takeaways

Testing `Optional` must verify both state and data. When a result is present, verify the exact value; when there is no result, verify `Optional.empty()`, not `null`. Use JUnit Jupiter to write clear tests, use `orElseThrow()` when retrieving a required value, and test the `Supplier` if the fallback has side effects. Always include both present and empty branches to ensure the method's contract holds.
