# Testing Both Present and Empty Branches with `Optional.orElseThrow` (Java 10+)

## 1. Lesson Objectives

`Optional<T>` represents a result **that may or may not have a value**. When code calls `orElseThrow()`, Java takes one of two branches:

- **Present:** returns the contained value of type `T`.
- **Empty:** throws `NoSuchElementException`.

The **no-parameter** `Optional.orElseThrow()` method was added in **Java 10** and remains usable in Java today. Alongside it, the `orElseThrow(Supplier<? extends X>)` overload has existed since Java 8, allowing a custom exception when Optional is empty.

```java
Optional<String> present = Optional.of("An");
Optional<String> absent = Optional.empty();

String name = present.orElseThrow(); // "An"
// absent.orElseThrow();             // throws NoSuchElementException
```

The snippet above is illustrative code inside a method, requiring `import java.util.Optional;`.

**Thorough testing cannot just call it once with a present value.** Tests must prove both the successful return value and that the right exception is thrown when no value exists. When using the custom overload, add one more verification: **the exception-creating supplier is invoked only on the empty branch**.

## 2. Exact Contract of Both Overloads

| Call | Present Branch | Empty Branch | Since |
| --- | --- | --- | --- |
| `optional.orElseThrow()` | Returns value of type `T` | Throws `NoSuchElementException` | Java 10 |
| `optional.orElseThrow(exceptionSupplier)` | Returns value of type `T`, **does not call supplier** | Calls supplier to obtain and throw exception `X` | Java 8 |

Javadoc signatures:

```java
public T orElseThrow();

public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X;
```

These are **API signatures**, not methods you have to implement yourself.

For the first overload, the `NoSuchElementException` class is **part of the contract**. Do not depend on a specific message string for this exception in tests, because the API contract does not mandate fixed message text.

For the second overload, the exception object only needs to be created **if Optional is empty**. The supplier can be a constructor reference like `IllegalArgumentException::new` or a lambda carrying context:

```java
String name = optional.orElseThrow(
        () -> new IllegalArgumentException("Name not found"));
```

In this illustrative snippet, `optional` is assumed to have type `Optional<String>`.

**If the supplier is `null` or returns `null` when Optional is empty**, the second overload throws `NullPointerException`. On the present branch, the supplier is not called. Even so, passing a `null` supplier is not a design you should intentionally use.

## 3. Preparing Two Independent Test Inputs

To keep tests deterministic, do not depend on a database, network, or mutable external data. Create both Optionals directly in the test:

```java
Optional<String> present = Optional.of("ready");
Optional<String> empty = Optional.empty();
```

Ways states are constructed:

| Expression | State | Calling `orElseThrow()` |
| --- | --- | --- |
| `Optional.of("A")` | Has `"A"` | Returns `"A"` |
| `Optional.of("")` | Has **empty string** `""` | Returns `""`, **does not throw** |
| `Optional.empty()` | Has no value | Throws `NoSuchElementException` |
| `Optional.ofNullable(null)` | Has no value | Throws `NoSuchElementException` |
| `Optional.ofNullable("A")` | Has `"A"` | Returns `"A"` |
| `Optional.of(null)` | **Throws `NullPointerException` at creation time** | Never reaches `orElseThrow()` |

**Point of confusion:** `Optional.of("")` is **present**, not empty. An empty string, the number `0`, `false`, or an empty list can still be valid **values** held inside an Optional when the type permits them.

`Optional.empty()` represents absence. Do not check it with `== Optional.empty()` because the API does not promise a singleton instance by identity; when checking state, use `isPresent()`, `isEmpty()`, or test behavior directly.

## 4. Present Branch: Verify the Returned Value, Not Just "No Error"

A weak test might only call:

```java
Optional.of("ready").orElseThrow();
```

That proves the call did not throw during that run, yet **fails to confirm the returned value is right**. Good tests compare the result against expected data:

```java
var input = Optional.of("ready");
var actual = input.orElseThrow();

if (!"ready".equals(actual)) {
    throw new AssertionError("Wrong value on present branch");
}
```

If the Optional holds an object with business properties, verify the important properties:

```java
record User(long id, String name) {}

var user = Optional.of(new User(7, "An")).orElseThrow();
// Verify user.id() == 7 and user.name().equals("An").
```

This is an illustrative snippet; `record User` should be declared at class level or where appropriate in Java, while statements with `var` must sit inside a block/method.

**Recommendation:** on the success branch, test **the exact returned value or object state**. If you only use `assertDoesNotThrow(...)` without inspecting the result, an unintended change could go unnoticed.

## 5. Empty Branch: Verify the Exact Exception Type

With the no-parameter overload:

```java
Optional<String> empty = Optional.empty();

// The following call throws NoSuchElementException:
empty.orElseThrow();
```

When writing unit tests, do not call it directly and treat a crashed test as passing. Wrap it in an assertion **expecting the exact exception**. With JUnit Jupiter:

```java
assertThrows(NoSuchElementException.class,
        () -> Optional.<String>empty().orElseThrow());
```

This is an **illustrative JUnit snippet**, requiring JUnit Jupiter dependencies and test runner; it needs static import `assertThrows` and imports for `NoSuchElementException`, `Optional`.

Notes:

- `Optional.<String>empty()` provides an explicit type when needed; it does not alter the empty state.
- `assertThrows(NoSuchElementException.class, executable)` succeeds when the action throws that exact exception class or a compatible subclass.
- If no exception is thrown, the assertion **fails**.
- If an incompatible exception is thrown, the assertion also **fails**.
- Do not catch `NoSuchElementException` and **ignore** it in a test, because that lets the test pass even if the call threw nothing.

If checking the **exact exception class** is required, JUnit Jupiter also offers `assertThrowsExactly`. For the `orElseThrow()` contract, `assertThrows(NoSuchElementException.class, ...)` is usually sufficient and easy to read.

## 6. Testing the Custom Overload: Type, Message, and Lazy Exception Creation

Suppose the API must throw `IllegalArgumentException` when a user is not found:

```java
var missing = Optional.<String>empty();

String value = missing.orElseThrow(
        () -> new IllegalArgumentException("User 99 not found"));
```

This call throws `IllegalArgumentException` with an **application-designed message**. Tests should verify:

1. **Exact exception type** when empty.
2. **Exact message or business properties** if the message is part of the established contract.
3. **No exception created** if Optional has a value.

JUnit example:

```java
var error = assertThrows(IllegalArgumentException.class,
        () -> Optional.<String>empty().orElseThrow(
                () -> new IllegalArgumentException("User 99 not found")));

assertEquals("User 99 not found", error.getMessage());
```

Because the application itself set that message, asserting that string is reasonable when it matters. That differs from trying to assert an unguaranteed JDK message.

### Checking Whether the Supplier Is Truly Lazy

The custom overload's supplier **must not be called** on the present branch. You can verify this explicitly with a counter:

```java
var calls = new AtomicInteger();

var result = Optional.of("ready").orElseThrow(() -> {
    calls.incrementAndGet();
    return new IllegalStateException("unexpected");
});

// result.equals("ready") == true
// calls.get() == 0
```

This snippet requires `import java.util.concurrent.atomic.AtomicInteger;`.

Then invoke the empty branch with an equivalent supplier to verify the counter increments:

```java
// Wrap in assertThrows in a test:
Optional.<String>empty().orElseThrow(() -> {
    calls.incrementAndGet();
    return new IllegalStateException("missing");
});

// If the exception is properly caught, calls.get() increments from 0 to 1.
```

Do not place those statements consecutively outside a test with exception handling: the empty call will throw before reaching subsequent statements.

**Why test laziness?** A supplier call might build an exception with a costly message or unintended side effects. The contract of `orElseThrow(exceptionSupplier)` is **to request an exception only when no value truly exists**; tests guard against code being refactored into a path that invokes the supplier eagerly.

## 7. Minimum Test Matrix

| Case | Data | Expected Behavior | Core Assertion |
| --- | --- | --- | --- |
| No-parameter, present | `Optional.of("A")` | Returns `"A"` | Value comparison |
| No-parameter, empty | `Optional.empty()` | `NoSuchElementException` | `assertThrows` |
| Custom, present | `Optional.of("A")` | Returns `"A"`, supplier not called | Value + call count `0` |
| Custom, empty | `Optional.empty()` | Throws supplier-produced exception | Type, message, call count `1` |
| Value is empty string | `Optional.of("")` | Returns `""`, does not throw | Empty string comparison |
| Nullable input | `Optional.ofNullable(null)` | Creates empty, then throws `NoSuchElementException` on unwrap | Test the two steps separately |
| Error at Optional creation | `Optional.of(null)` | Throws `NullPointerException` **before** unwrap | Do not blame `orElseThrow` |

**Principle:** each test should have one clear purpose and deterministic inputs. You do not need to simulate many random states to verify the `Optional` contract.

## 8. Complete Java 17+ Program: Running Tests Without External Libraries

Create the file `OptionalBranchesDemo.java`:

```java
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalBranchesDemo {

    record User(long id, String name) { }

    static Optional<User> findUser(long id) {
        return id == 7
                ? Optional.of(new User(7, "An"))
                : Optional.empty();
    }

    static void require(boolean passed, String description) {
        if (!passed) {
            throw new AssertionError(description);
        }
    }

    static <E extends Throwable> E expectException(
            Class<E> type, Runnable action) {
        try {
            action.run();
        } catch (Throwable thrown) {
            if (!type.isInstance(thrown)) {
                throw new AssertionError(
                        "Wrong exception: " + thrown, thrown);
            }
            return type.cast(thrown);
        }
        throw new AssertionError(
                "Expected " + type.getSimpleName());
    }

    public static void main(String[] args) {
        // Branch 1: data present => returns exact object/value
        var user = findUser(7).orElseThrow();
        require("An".equals(user.name()), "present branch");
        System.out.println("present=" + user.name());

        // Branch 2: no data => NoSuchElementException
        var missing = expectException(NoSuchElementException.class,
                () -> findUser(99).orElseThrow());
        System.out.println(
                "empty=" + missing.getClass().getSimpleName());

        // Empty branch with supplied domain exception
        var customized = expectException(
                IllegalArgumentException.class,
                () -> findUser(99).orElseThrow(
                        () -> new IllegalArgumentException(
                                "User 99 not found")));
        require("User 99 not found".equals(
                customized.getMessage()), "custom message");
        System.out.println("custom=" + customized.getMessage());

        // Supplier must not be called on the present branch
        var callCount = new AtomicInteger();
        var alreadyThere = findUser(7).orElseThrow(() -> {
            callCount.incrementAndGet();
            return new IllegalStateException("must not run");
        });
        require(alreadyThere.id() == 7 && callCount.get() == 0,
                "supplier evaluated for present value");
        System.out.println(
                "supplier.presentCalls=" + callCount.get());

        // Supplier is called only when empty
        expectException(IllegalStateException.class,
                () -> findUser(99).orElseThrow(() -> {
                    callCount.incrementAndGet();
                    return new IllegalStateException("missing");
                }));
        require(callCount.get() == 1,
                "supplier not invoked exactly once");
        System.out.println(
                "supplier.emptyCalls=" + callCount.get());

        // ofNullable(null) creates empty, not present-null
        expectException(NoSuchElementException.class,
                () -> Optional.<String>ofNullable(null)
                        .orElseThrow());
        System.out.println("nullInput=NoSuchElementException");

        // "" is still a present value
        var emptyString = Optional.of("").orElseThrow();
        require(emptyString.isEmpty(),
                "empty string is a present value");
        System.out.println("emptyStringPresent="
                + Optional.of(emptyString).isPresent());

        System.out.println("tests=PASS");
    }
}
```

Run:

```bash
javac OptionalBranchesDemo.java
java OptionalBranchesDemo
```

Standard output:

```text
present=An
empty=NoSuchElementException
custom=User 99 not found
supplier.presentCalls=0
supplier.emptyCalls=1
nullInput=NoSuchElementException
emptyStringPresent=true
tests=PASS
```

**How to read the output and the role of each assertion:**

- `present=An` appears only after checking the returned object's name.
- `empty=NoSuchElementException` indicates the test caught the exact exception class on the absent branch.
- `custom=User 99 not found` confirms both the custom exception and the application-set message.
- `supplier.presentCalls=0` proves the supplier was not invoked when the Optional contained a value.
- `supplier.emptyCalls=1` proves the supplier was invoked once to build the exception when Optional was empty.
- `nullInput=NoSuchElementException` proves `ofNullable(null)` creates empty before `orElseThrow` is called.
- `emptyStringPresent=true` serves as a reminder that an empty string is a **value**, not an empty Optional.
- `tests=PASS` prints only when none of the checks above threw `AssertionError`.

In this program, the `expectException` helper **catches the expected exception**, while **throwing AssertionError** if another type occurs or no exception is thrown. This is an important contrast to an empty `try/catch` that can silently let a test pass erroneously.

## 9. Writing Unit Tests with JUnit Jupiter

In a project with **JUnit Jupiter** dependencies and test runner, use dedicated assertions instead of writing custom helpers. Example file `OptionalBranchesTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class OptionalBranchesTest {

    private static Optional<String> lookup(int id) {
        return id == 7
                ? Optional.of("An")
                : Optional.empty();
    }

    @Test
    void returnsValueWhenPresent() {
        String value = assertDoesNotThrow(
                () -> lookup(7).orElseThrow());
        assertEquals("An", value);
    }

    @Test
    void throwsNoSuchElementWhenEmpty() {
        assertThrows(NoSuchElementException.class,
                () -> lookup(99).orElseThrow());
    }

    @Test
    void throwsCustomExceptionWhenEmpty() {
        var ex = assertThrows(IllegalArgumentException.class,
                () -> lookup(99).orElseThrow(
                        () -> new IllegalArgumentException("User 99 missing")));
        assertEquals("User 99 missing", ex.getMessage());
    }

    @Test
    void doesNotCallSupplierWhenPresent() {
        var calls = new AtomicInteger();
        String name = lookup(7).orElseThrow(() -> {
            calls.incrementAndGet();
            return new IllegalStateException("should not run");
        });
        assertEquals("An", name);
        assertEquals(0, calls.get());
    }

    @Test
    void callsSupplierOnceWhenEmpty() {
        var calls = new AtomicInteger();
        assertThrows(IllegalStateException.class,
                () -> lookup(99).orElseThrow(() -> {
                    calls.incrementAndGet();
                    return new IllegalStateException("missing");
                }));
        assertEquals(1, calls.get());
    }

    @Test
    void emptyStringIsStillPresent() {
        assertEquals("", Optional.of("").orElseThrow());
    }
}
```

**Execution scope:** this JUnit file requires `org.junit.jupiter` libraries and a test engine/runner configured via Maven, Gradle, or an IDE. It is not a standalone program run with `java OptionalBranchesTest` like the section 8 example; no `main` is needed because JUnit discovers `@Test` methods.

- `assertDoesNotThrow` makes the success branch explicit; `assertEquals` verifies the value.
- `assertThrows` verifies the failure branch; capture the returned exception to inspect application-controlled messages.
- Each test creates isolated state, independent of execution order or other test outcomes.
- Laziness tests check present and empty separately instead of mixing them into one hard-to-read test.

**Version note:** `@Test`, `assertEquals`, `assertThrows`, and `assertDoesNotThrow` annotations and assertions belong to the current JUnit Jupiter model. Consult the JUnit documentation for your project's dependency; do not use plain `javac` commands for JUnit without configuring the classpath.

## 10. Testing at the API Layer: Which Source Actually Produces the `Optional`?

Many bugs surface only when the method returning `Optional` is implemented incorrectly. Suppose a repository has:

```java
static Optional<String> findLabel(long id) {
    if (id == 7) {
        return Optional.of("An");
    }
    return Optional.empty();
}
```

This illustrative snippet is placed inside a class and requires `import java.util.Optional;`.

Separate **two contracts**:

1. **Repository contract:** for an existing ID, return `Optional.of(label)`; for a non-existent ID, return `Optional.empty()`, **never returning `null` instead of Optional**.
2. **Caller contract:** calling `findLabel(id).orElseThrow()` returns the label if present and throws `NoSuchElementException` if empty.

Testing `Optional.of("An").orElseThrow()` directly is a **unit test of the Optional API**. When testing a real service, test both how the service/repository produces the Optional and how it handles absent values, using a fake repository or stub to deterministically control both branches. Do not assume that because the JDK's `Optional` works, your service uses it correctly.

Examples of boundaries commonly needing both branches: finding a user by ID, finding a required config key, looking up a Map key, or finding the first element matching a condition.

## 11. Four Boundary Conditions to Distinguish

### 11.1. `Optional.ofNullable(null)` Differs from `Optional.of(null)`

```java
Optional<String> a = Optional.ofNullable(null);
// a.isEmpty() == true
// a.orElseThrow() throws NoSuchElementException

// Optional.of(null); // Throws NullPointerException IMMEDIATELY when calling of(...)
```

State clearly **at which step the error occurs**. Do not attribute `Optional.of(null)`'s `NullPointerException` to `orElseThrow()`.

### 11.2. Present Value That Is Business-"Empty"

```java
var a = Optional.of("");
var b = Optional.of(0);
var c = Optional.of(false);
var d = Optional.of(List.of());

// All of these are present. orElseThrow() does not throw.
```

`Optional` models only **the presence or absence of a non-null value object**; it does not automatically check "does the string have characters?", "is the number positive?", or "does the list have elements?". To turn a "blank string" into an empty state, express that in the pipeline:

```java
Optional<String> clean = Optional.of("   ")
        .map(String::trim)
        .filter(s -> !s.isEmpty());

// clean.isEmpty() == true
// clean.orElseThrow() throws NoSuchElementException
```

That is the result of **application-supplied filter rules**, not an automatic feature of `orElseThrow`.

### 11.3. Invalid Supplier

```java
var missing = Optional.<String>empty();

// missing.orElseThrow((java.util.function.Supplier<RuntimeException>) null);
// Throws NullPointerException because supplier is null when Optional is empty.

// missing.orElseThrow(() -> null);
// Throws NullPointerException because supplier returns null.
```

With a **present** Optional, the supplier does not need to be invoked. Still, clean code should pass a valid supplier from the start. Tests should not use a null supplier as a "trick" to verify laziness when a counter or test double makes the intent clearer.

### 11.4. Custom Exceptions Can Be Checked Exceptions

The `orElseThrow(Supplier<? extends X>)` overload permits `X extends Throwable`, not only runtime exceptions. Example:

```java
static String requireData(Optional<String> input)
        throws java.io.IOException {
    return input.orElseThrow(
            () -> new java.io.IOException("missing input"));
}
```

This is an illustrative method inside a class requiring `java.util.Optional`. Since `IOException` is a checked exception, the enclosing method must **declare or handle** it under Java rules. The present branch still returns the String without creating an exception.

## 12. When to Use `orElseThrow` Instead of Other Handlers

| Business Intent | Usually Appropriate API | Empty Branch |
| --- | --- | --- |
| Missing value is an error; `NoSuchElementException` is acceptable | `orElseThrow()` | Throws `NoSuchElementException` |
| Missing value is a contextual error | `orElseThrow(() -> new DomainException(...))` | Throws exception from supplier |
| Missing value has a fixed fallback | `orElse(defaultValue)` | Returns fallback |
| Missing value needs on-demand fallback calculation | `orElseGet(() -> computeDefault())` | Calls supplier only when empty |
| Missing value needs soft handling | `ifPresentOrElse(...)`, `map`/`flatMap`, or keep Optional | Does not necessarily throw |

For example, in an API where configuration is **mandatory**:

```java
var config = findRequiredConfig(key)
        .orElseThrow(() -> new IllegalStateException(
                "Required config is absent"));
```

If not finding the value is normal, throwing exceptions complicates calling code and introduces unnecessary exception-driven control flow. Returning `Optional` or using a fallback is better then.

**Do not confuse `orElse` with `orElseGet`:** the argument to `orElse(fallbackExpression)` is evaluated at call time under Java expression rules, even when Optional has a value; `orElseGet(supplier)` calls the supplier only when empty. That mirrors the laziness of `exceptionSupplier` in `orElseThrow(exceptionSupplier)`, though the **action** differs: one returns a fallback, the other throws an exception.

## 13. Unit Test Mistakes and How to Fix Them

| Wrong Test Practice or Assumption | Consequence | Correct Approach |
| --- | --- | --- |
| Testing only `Optional.of(value).orElseThrow()` | Misses the empty branch | Add a dedicated `Optional.empty()` test |
| Checking only "does not throw" without asserting the value | Could miss a wrong return value | `assertEquals(expected, actual)` |
| Calling `Optional.empty().orElseThrow()` in a test without `assertThrows` | Test fails due to the exception even though that is expected | Use `assertThrows(NoSuchElementException.class, ...)` |
| `try { call(); } catch (NoSuchElementException ignored) {}` | Test still passes if `call()` throws nothing | Use `assertThrows` or a helper that fails when nothing is thrown |
| Asserting a fixed message on no-arg `NoSuchElementException` | Depends on an unstable non-contract detail | Assert the exception class |
| Expecting `Optional.of("")` to be empty | Confuses an empty value with absence | Test empty string and `Optional.empty()` separately |
| Using `Optional.of(null)` to create empty | Throws `NullPointerException` before unwrap | Use `Optional.empty()` or `ofNullable(null)` |
| Supplier has side effects but present branch isn't tested | Might miss eager supplier invocation | Count invocations; present must be `0` |
| Checking `Optional.empty() == otherEmpty` to verify state | Identity is not part of Optional's contract | Use `isEmpty()` or test behavior |
| A method returning `Optional<T>` actually returns `null` | NPE when invoking method on null reference, not empty's `NoSuchElementException` | Fix method contract: return `Optional.empty()` |
| Depending on DB/network/timing just to test Optional | Non-deterministic, hard to reproduce | Use direct inputs or fake repositories |
| Treating `get()` as recommended when value is sure to exist | Javadoc prefers `orElseThrow()` to state intent | Use `orElseThrow()` when missing value is an error |

## 14. Rules for Writing Stable, Maintainable Tests

1. **Arrange / Act / Assert:** build the `Optional` clearly, make one exact call, then verify the value or exception.
2. **At least one test per branch:** present, empty; add a supplier-laziness check when using the overload.
3. **Do not assert unpromised JDK details:** e.g., exact message text of the default exception or object identity of `Optional.empty()`.
4. **For application-defined messages:** asserting the message is appropriate when it is a contract to preserve.
5. **Verify side-effect invariants:** custom suppliers must execute only when empty.
6. **Use deterministic data:** `Optional.of(...)` and `Optional.empty()`, or fake repositories without I/O dependencies.
7. **Name tests after behavior:** `returnsValueWhenPresent`, `throwsWhenEmpty`, `doesNotCallSupplierWhenPresent`.
8. **Watch out for "present yet business-empty" cases:** empty strings, empty lists, `0`, etc., must be distinguished from an Optional holding no value.
9. **Do not turn every empty into an exception:** let the business contract decide whether missing data is an error or permitted state.
10. **If using checked exceptions:** verify proper `throws` signatures/handling in both production code and tests.

## 15. Self-Check Exercises

### Question 1: Two Basic Branches

```java
Optional<Integer> a = Optional.of(42);
Optional<Integer> b = Optional.empty();
```

What happens with `a.orElseThrow()` and `b.orElseThrow()`?

**Answer:** `a.orElseThrow()` returns `42`; `b.orElseThrow()` throws `NoSuchElementException`. Tests should check `a`'s value and `b`'s exception type.

### Question 2: Is the Supplier Called?

```java
var calls = new AtomicInteger();
var a = Optional.of("ok").orElseThrow(() -> {
    calls.incrementAndGet();
    return new IllegalArgumentException("missing");
});
```

After the call, what is `calls.get()`?

**Answer:** `0`, because Optional has `"ok"`; no exception needs to be created. `a` holds `"ok"`.

### Question 3: Why Is an Exception-Asserting Check Necessary?

Someone writes a test:

```java
try {
    Optional.of("A").orElseThrow();
} catch (NoSuchElementException ignored) {
}
```

Does this test verify the empty branch?

**Answer:** No. No exception is thrown, yet the test finishes without failing. It needs `assertThrows` or a helper that fails if no exception is thrown, and must be called with `Optional.empty()`.

### Question 4: Is Present Always Business-Valid Data?

```java
String text = Optional.of("").orElseThrow();
```

Is there an error?

**Answer:** No. `Optional` contains the empty string `""`, so `orElseThrow()` returns that string. If the application forbids empty strings, apply `filter` or a dedicated validator before unwrapping.

### Question 5: Empty with a Custom Message

How do you throw `IllegalArgumentException("user 9 missing")` when a user is missing?

**Answer:**

```java
var user = lookup(9).orElseThrow(
        () -> new IllegalArgumentException("user 9 missing"));
```

This is an illustrative snippet assuming `lookup` returns an appropriate `Optional<User>`. Tests should check the exact `IllegalArgumentException` type and application-supplied message, along with a present-branch test proving the supplier is not called.

## Conclusion

For Java 10+'s `Optional.orElseThrow()`, test **both branches thoroughly**:

- **Present:** returns the exact value; throws no exception.
- **Empty:** throws the exact `NoSuchElementException`.

With `orElseThrow(exceptionSupplier)`, also ensure **the supplier runs only on the empty branch**, creating the exact custom exception and message when required by the contract. `Optional.ofNullable(null)` yields empty, while `Optional.of("")` still holds a value; distinguishing these cases keeps tests from missing edge cases.

All example code can be verified purely with Java 17+ and no external libraries; in projects using JUnit Jupiter, `assertEquals`, `assertThrows`, and `assertDoesNotThrow` turn these requirements into clear, maintainable assertions.

## Official References

- [Java SE 26 — `Optional.orElseThrow()` and the `Supplier` overload](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html#orElseThrow()): current, no-parameter since Java 10; present/empty behavior and exception customization.
- [Java SE 26 — `Optional.of`, `ofNullable`, `empty`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html): creating present/empty states and identity notes.
- [JUnit — Current JUnit Jupiter documentation](https://docs.junit.org/current/user-guide/): how to write tests with `@Test`, `assertEquals`, `assertThrows`, and `assertDoesNotThrow`.