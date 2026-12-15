# Role of the No-Argument `Optional.orElseThrow()` in Java 10+

*Parent topic: `Optional.orElseThrow`. This lesson focuses on the **no-argument** overload of `java.util.Optional`, the meaning of "retrieve a required value or fail", behavior when `Optional` is empty, how to choose among alternative methods, and usage in modern Java. All complete programs are compatible with JDK 17 and later.*

## 1. Learning Objectives

After this lesson, you can:

1. Explain accurately what `Optional<T>.orElseThrow()` returns when a value is present and what exception it throws when empty.
2. Distinguish between an **empty `Optional`**, a **`null` reference value**, and an **`Optional` reference variable that is itself `null`**.
3. Understand why the no-argument overload (added in Java 10) is a **mandatory conditional unwrap**; know when using it expresses a clear invariant or precondition.
4. Compare `orElseThrow()` with `orElseThrow(exceptionSupplier)`, `get()`, `orElse(...)`, `orElseGet(...)`, `ifPresent(...)`, and `Optional.stream()`.
5. Understand how `map`, `filter`, `flatMap`, and `findFirst` affect whether an `Optional` has a value or not before calling `orElseThrow()`.
6. Use `OptionalInt`, `OptionalLong`, and `OptionalDouble` properly when primitive data is needed.
7. Write runnable Java 17+ code, predict output, and test both the present branch and the absent branch.
8. Avoid using `orElseThrow()` as a "magic spell" to ignore errors, and choose a strategy for handling not-found cases according to the business contract.

**Core rule:**

```java
T value = optional.orElseThrow();
```

If `optional` **has a value**, the method returns that value with type `T`. If `optional` is **empty**, it throws **`java.util.NoSuchElementException`** (an unchecked exception). It does not return `null`, does not create a default value, and does not wait for the caller to check again.

## 2. What Does `Optional` Represent?

`Optional<T>` is a container that may hold **a non-`null` value** or hold no value at all. A value being present is called *present*; having no value is called *empty*.

```java
// Illustrative snippets inside a method:
var present = java.util.Optional.of("Java");       // Optional<String> with a value
var empty = java.util.Optional.<String>empty();    // Empty Optional<String>

var fromNullable = java.util.Optional.ofNullable(null);
// Empty Optional<Object> because there is no specific type context
```

When you need to specify the generic type explicitly for subsequent API usage, write:

```java
java.util.Optional<String> missingName =
        java.util.Optional.ofNullable(null);
// or
var missingName2 = java.util.Optional.<String>ofNullable(null);
```

Common points of confusion:

- `Optional.of(value)` requires `value` to be non-`null`; calling `Optional.of(null)` throws `NullPointerException` when creating the Optional.
- `Optional.ofNullable(value)` creates an empty Optional if `value == null`; otherwise, it creates an Optional containing the value.
- `Optional.empty()` is empty; there is no "element containing `null`".
- Although you can write `Optional<String> x = null;` like any normal reference type, you **should not** use `null` to represent an absent Optional. In that case, calling `x.orElseThrow()` causes a `NullPointerException` before the Optional API ever handles it.
- The type `Optional<String>` does not state that a value is always present. It states that **if a value is present**, that value will be a `String` under static type checking.

`Optional` is best suited to represent the result of a computation or method call that may return no data. It **does not force every caller to unwrap**; many problems are better solved by operating on the Optional directly or using an explicit fallback.

## 3. Signature and Both Execution Branches of the No-Argument Overload

Reading the signature:

```java
public T orElseThrow()
```

This is the method signature of `Optional<T>` in the API, not a standalone program. `T` is the generic type that the Optional represents.

| Optional State | `orElseThrow()` Result | Consequence |
| --- | --- | --- |
| Has a value `T` | Returns the value `T` itself | Program continues past the call |
| Empty | Throws `NoSuchElementException` | No value is returned |
| Optional reference variable is `null` | Throws `NullPointerException` when invoking the method | Not an "empty Optional" |

Example:

```java
var present = java.util.Optional.of("Lan");
String value = present.orElseThrow(); // "Lan"

var absent = java.util.Optional.<String>empty();
// String missing = absent.orElseThrow(); // Runtime: NoSuchElementException
```

In the present branch, `orElseThrow()` does not make a copy of the `T` object. If `T` is mutable, the returned reference still points to the object held by the Optional. In the empty branch, failing is **intentional behavior defined by the API**, distinct from a compile-time error.

`NoSuchElementException` is an unchecked exception extending `RuntimeException`, so calling code does not need to declare `throws` or be forced to `catch` it just to compile. However, an unhandled exception unwinds control flow up to the caller and can terminate the current processing flow.

### 3.1. Why Is It Called "Retrieving a Required Value"?

The name `orElseThrow` expresses a simple contract: "either return the present element, or throw an exception." The no-argument overload uses the standard `NoSuchElementException` without requiring you to pass an exception-creating supplier.

It is appropriate when **an empty Optional genuinely violates a precondition or invariant at the call site**. For example:

- Data has already been validated in an earlier step and the code has a clear reason to guarantee presence.
- An intermediate result in an algorithm must have at least one element to satisfy a rule.
- A test needs to require a result instead of silently using a dummy value.
- An internal processing step where the empty case is a logic error worth failing fast on.

You should not use `orElseThrow()` by default for every ordinary lookup result. For looking up a user by ID, "not found" may be a valid domain outcome; at an API boundary you may need to pass the Optional along, return an HTTP 404 status, use a default value, or throw a specific domain exception depending on the design.

## 4. Complete Program: Present and Empty

Create the file **`NoArgOrElseThrowDemo.java`**:

```java
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;

public class NoArgOrElseThrowDemo {
    static Optional<String> findDisplayName(
            Map<String, String> names, String id) {
        return Optional.ofNullable(names.get(id));
    }

    public static void main(String[] args) {
        var namesById = Map.of("u1", "Lan");

        var found = findDisplayName(namesById, "u1");
        System.out.println("found=" + found.orElseThrow());

        var missing = findDisplayName(namesById, "u9");

        try {
            missing.orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("missing-exception="
                    + ex.getClass().getSimpleName());
        }

        System.out.println("missing-still-empty=" + missing.isEmpty());

        var first = OptionalInt.of(7).orElseThrow();
        var second = OptionalLong.of(12L).orElseThrow();
        var third = OptionalDouble.of(2.5).orElseThrow();

        System.out.println("primitives="
                + first + "," + second + "," + third);
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 NoArgOrElseThrowDemo.java
java NoArgOrElseThrowDemo
```

Exact stdout:

```text
found=Lan
missing-exception=NoSuchElementException
missing-still-empty=true
primitives=7,12,2.5
```

Analysis:

1. `findDisplayName` is declared to return `Optional<String>`. When the Map contains `"u1"`, the resulting Optional holds `"Lan"`.
2. `found.orElseThrow()` returns `"Lan"`; the program prints `found=Lan`.
3. For `"u9"`, `Map.get` finds no mapping, so `Optional.ofNullable` creates an empty Optional.
4. `missing.orElseThrow()` throws `NoSuchElementException`. The example catches the exact exception type and prints the **class name**, without relying on any specific JDK's default message.
5. After catching the exception, `missing.isEmpty()` is still `true`. `orElseThrow` does not "consume" or mutate the Optional.
6. The primitive Optional types also have the no-argument overload and return `int`, `long`, and `double` respectively when a value is present.

Do not catch `NoSuchElementException` around an entire program just to hide errors. The example catches the exception intentionally to demonstrate both branches of the API.

## 5. Differences Between `orElseThrow()` and `get()`

`Optional.get()` **still exists** in modern Java; it must not be called a removed or deprecated API without concrete evidence. In terms of core behavior:

| Method | Optional Has a Value | Optional Is Empty |
| --- | --- | --- |
| `get()` | Returns `T` | Throws `NoSuchElementException` |
| `orElseThrow()` | Returns `T` | Throws `NoSuchElementException` |

So why was `orElseThrow()` added in Java 10 and why is it usually easier to read than `get()`?

- The name `get` is simple, yet **does not make the failure branch explicit**.
- The name `orElseThrow` makes the choice "no fallback; empty means an exception" visible right at the call site.
- It aligns conceptually with the overload accepting `exceptionSupplier`, while reducing the need to explain "what does `get` throw if empty?".

The `Optional` Javadoc directs readers to `orElseThrow()` as the clearer choice when wanting to retrieve a value without a fallback. However, this is a **recommendation about expressiveness**, not proof that `get()` has stopped working. When maintaining older code that uses `get()`, examine the empty-handling contract before changing it; do not replace it mechanically just to silence warnings.

Example:

```java
var maybeResult = java.util.Optional.of("ready");
var value = maybeResult.orElseThrow(); // String "ready"
```

Readers understand that the code is demanding a required result. If absence is completely normal, a more appropriate method will communicate intent better and avoid unnecessary exceptions.

## 6. Comparing Ways to Handle `Optional`

| API | When Present | When Empty | Appropriate Use Case |
| --- | --- | --- | --- |
| `orElseThrow()` | Returns `T` | Throws `NoSuchElementException` | Empty violates a precondition |
| `orElseThrow(() -> new X(...))` | Returns `T` | Throws exception `X` created by supplier | Need to describe a specific domain error |
| `orElse(fallback)` | Returns `T` | Returns `fallback` | Have a simple default value |
| `orElseGet(() -> fallback())` | Returns `T` | Calls supplier and returns result | Fallback is expensive to compute or needs to be lazy |
| `ifPresent(action)` | Executes action | Does nothing | Only want a side effect when a value is present |
| `ifPresentOrElse(action, emptyAction)` | Executes action | Executes emptyAction | Have two clear action branches |
| `map(function)` | Transforms into resulting Optional | Stays empty | Want to continue computing without unwrapping yet |
| `filter(predicate)` | Keeps or turns into empty | Stays empty | Apply a condition before processing |
| `stream()` | Stream containing one element | Empty stream | Combine multiple Optionals with a Stream pipeline |

### 6.1. How `orElseThrow()` Differs from the Supplier Overload

These two calls:

```java
var value1 = optional.orElseThrow();

var value2 = optional.orElseThrow(
        () -> new IllegalArgumentException("invalid id"));
```

both return the value when present. When empty, however:

- No-argument: standard **`NoSuchElementException`**.
- With supplier: uses the exception created by the supplier (e.g., `IllegalArgumentException`); the supplier is **only invoked when empty**.

Signature of the supplier overload:

```java
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
```

This overload existed before Java 10; this lesson focuses on the **no-argument** overload added in Java 10. A checked exception type may require a `throws` declaration or handling at the caller, depending on type `X`; for example, `IllegalArgumentException` and `NoSuchElementException` are both unchecked.

If the domain error matters, choose the supplier overload to describe the exact failure condition (non-existent ID, missing configuration key, result violating an invariant) instead of forcing callers to guess the meaning from the default `NoSuchElementException`.

### 6.2. `orElse` Is Not Lazy in Its Argument

Consider:

```java
var name = optional.orElse(createFallback());
```

Java evaluates **method arguments** before calling `orElse`. Therefore `createFallback()` still runs even when `optional` already has a value, even though the fallback value is not chosen.

By contrast:

```java
var name = optional.orElseGet(() -> createFallback());
```

runs the supplier only when `optional` is empty. For a cheap constant with no side effects, `orElse("Guest")` is usually straightforward. For time-consuming operations, resource queries, or data generation, `orElseGet` avoids wasted work.

`orElseThrow()` does not produce a fallback, so it has no eager/lazy distinction of that kind; it simply returns the present value or throws.

## 7. Complete Program Comparing Fallbacks and Exceptions

Create the file **`OptionalAlternativesDemo.java`**:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalAlternativesDemo {
    static String fallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "generated";
    }

    public static void main(String[] args) {
        var calls = new AtomicInteger();
        var present = Optional.of("ready");

        var eager = present.orElse(fallback(calls));
        System.out.println("eager=" + eager + ",calls=" + calls.get());

        var lazy = present.orElseGet(() -> fallback(calls));
        System.out.println("lazy=" + lazy + ",calls=" + calls.get());

        var absent = Optional.<String>empty();
        var generated = absent.orElseGet(() -> fallback(calls));
        System.out.println("missing-fallback="
                + generated + ",calls=" + calls.get());

        var required = absent.orElse("Guest");
        System.out.println("constant-fallback=" + required);

        try {
            absent.orElseThrow(
                    () -> new IllegalArgumentException("user not found"));
        } catch (IllegalArgumentException ex) {
            System.out.println("custom-exception="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 OptionalAlternativesDemo.java
java OptionalAlternativesDemo
```

Stdout:

```text
eager=ready,calls=1
lazy=ready,calls=1
missing-fallback=generated,calls=2
constant-fallback=Guest
custom-exception=IllegalArgumentException
```

Explanation: even though `present` already contains `"ready"`, `fallback(calls)` inside `orElse(...)` still executes, so `calls` increments to 1. `orElseGet(...)` on a present Optional does not call the supplier, so the count remains 1. Only when `absent` is empty does the supplier run once more and `calls` becomes 2.

This is a short example to **demonstrate when fallbacks are evaluated**, not a recommendation to use side effects in every function. Business code should avoid unintended data generation when only a fallback value is needed.

## 8. Combining `map`, `filter`, and `orElseThrow()`

### 8.1. `map` Can Turn an Optional into Empty

`Optional.map(mapper)` returns an Optional describing the transformed result; if the mapper returns `null`, the resulting Optional is **empty** (following `ofNullable` semantics), not an Optional containing null.

```java
// Illustrative snippet in a class with record Profile:
record Profile(String name, String nickname) {}

var profile = java.util.Optional.of(new Profile("Lan", null));
var maybeNickname = profile.map(Profile::nickname);
// maybeNickname: empty Optional<String>

// var nickname = maybeNickname.orElseThrow();
// Runtime: NoSuchElementException
```

The initial `profile` is **present**, but the `map` result is **empty** because the property returns null. Thus calling `orElseThrow()` at the end of a pipeline requires the **final result** to have a value, not just the original Optional.

### 8.2. `filter` Can Eliminate a Value

```java
var maybeToken = java.util.Optional.of("   ");
var nonBlank = maybeToken.filter(s -> !s.isBlank());
// nonBlank is an empty Optional<String>
```

When `filter` fails the predicate, it produces an empty result. `nonBlank.orElseThrow()` will throw `NoSuchElementException`. This may be intentional when a blank string is a disallowed state; however, if an empty token represents invalid user input, an exception with a specific message may be more helpful.

### 8.3. `flatMap` Differs from `map` in Result Type

If a method already returns `Optional<U>`, use `flatMap` to avoid nested Optionals:

```java
// Illustrative snippet inside a method:
var input = java.util.Optional.of("U1");

var userId = input
        .flatMap(id -> lookupActiveUserId(id))
        .orElseThrow();
```

`lookupActiveUserId` here is an **illustrative API** with signature `Optional<String> lookupActiveUserId(String id)`, not a built-in Java function; it must be defined in a real program. `flatMap` returns a flattened Optional. If the mapper of `flatMap` returns a **null Optional reference**, `flatMap` throws `NullPointerException`; it does not treat that as `Optional.empty`. Do not confuse that error type with `NoSuchElementException` from `orElseThrow()`.

## 9. Complete Program on `Optional` Pipelines

Create **`OptionalPipelineDemo.java`**:

```java
import java.util.NoSuchElementException;
import java.util.Optional;

public class OptionalPipelineDemo {
    record Profile(String name, String nickname) {}

    public static void main(String[] args) {
        var profile = Optional.of(new Profile("Lan", null));

        var nickname = profile.map(Profile::nickname);
        System.out.println("nickname-empty=" + nickname.isEmpty());

        try {
            nickname.orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("nickname-missing="
                    + ex.getClass().getSimpleName());
        }

        var filtered = Optional.of("  ")
                .filter(s -> !s.isBlank());
        System.out.println("filtered-empty=" + filtered.isEmpty());

        System.out.println("empty-stream-count="
                + Optional.<String>empty().stream().count());

        try {
            Optional.of(null);
        } catch (NullPointerException ex) {
            System.out.println("of-null="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 OptionalPipelineDemo.java
java OptionalPipelineDemo
```

Stdout:

```text
nickname-empty=true
nickname-missing=NoSuchElementException
filtered-empty=true
empty-stream-count=0
of-null=NullPointerException
```

Notes:

- `Optional.of(new Profile(...))` holds a `Profile` value, but `map(Profile::nickname)` becomes empty because `nickname` is null.
- `orElseThrow()` throws `NoSuchElementException` only when the Optional after `map` is empty.
- `filter` with a blank string produces empty; the same behavior occurs whenever the predicate returns false.
- `Optional.empty().stream()` produces a Stream with zero elements; `count()` returns 0. Converting to a Stream to process a dataset differs from requiring a single value to be unwrapped.
- `Optional.of(null)` throws `NullPointerException` **immediately upon creating the Optional**; that is not an exception caused by `orElseThrow()`.

## 10. `Stream.findFirst()` and `orElseThrow()`

A familiar scenario:

```java
var first = names.stream()
        .filter(name -> name.startsWith("A"))
        .findFirst()
        .orElseThrow();
```

`findFirst()` is a terminal operation returning `Optional<String>`: containing the first element matching the condition, or empty if none matches. `orElseThrow()` turns the optional result into a **mandatory requirement that an element exists**.

Create the file **`FirstMatchDemo.java`**:

```java
import java.util.List;
import java.util.NoSuchElementException;

public class FirstMatchDemo {
    public static void main(String[] args) {
        var values = List.of("zero", "one", "two");

        var first = values.stream()
                .filter(v -> v.startsWith("o"))
                .findFirst()
                .orElseThrow();
        System.out.println("first=" + first);

        try {
            values.stream()
                    .filter(v -> v.startsWith("X"))
                    .findFirst()
                    .orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("no-match="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 FirstMatchDemo.java
java FirstMatchDemo
```

Stdout:

```text
first=one
no-match=NoSuchElementException
```

Two design points:

1. With `List.of("zero","one","two")`, encounter order is deterministic and `findFirst()` finds `"one"`. If the source Stream has no encounter order, the "first element" does not necessarily reflect business ordering.
2. If no element satisfies the condition, `findFirst()` returns empty; **the exception comes from `orElseThrow()` when reading the empty result**. If not finding a match is normal, you can return the Optional or use a fallback instead of throwing an exception.

Additionally, `findFirst()` is not guaranteed to accept a **null element**; if the selected element is `null`, `findFirst()` itself can throw `NullPointerException`. Do not lump every NPE occurring in a Stream into an `orElseThrow` failure.

## 11. Primitive Types: `OptionalInt`, `OptionalLong`, `OptionalDouble`

Besides `Optional<T>` for objects, Java has specialized types:

| Type | Creating Present | No-Arg Required Retrieval | Return Type |
| --- | --- | --- | --- |
| `OptionalInt` | `OptionalInt.of(7)` | `orElseThrow()` | `int` |
| `OptionalLong` | `OptionalLong.of(12L)` | `orElseThrow()` | `long` |
| `OptionalDouble` | `OptionalDouble.of(2.5)` | `orElseThrow()` | `double` |

Example:

```java
var maybeCount = java.util.OptionalInt.of(7);
int count = maybeCount.orElseThrow();

var noAverage = java.util.OptionalDouble.empty();
// double average = noAverage.orElseThrow();
// Runtime: NoSuchElementException
```

Primitive Optional types are useful with APIs like `IntStream.min()`, `max()`, `average()`, and aggregations that may lack a result. `IntStream.average()`, for instance, returns `OptionalDouble` because an empty Stream has no average value.

Do not wrap into `Optional<Integer>` just to use `orElseThrow()`; the matching primitive type usually avoids unnecessary boxing. When reporting or handling empty results, consider whether having no numbers is an error or should be displayed as "no data yet" according to the domain.

## 12. Where Do Exceptions Come From?

Looking at the following table helps debug accurately:

| Code Snippet | Scenario | Exception / Behavior |
| --- | --- | --- |
| `Optional.<String>empty().orElseThrow()` | Empty Optional | `NoSuchElementException` |
| `Optional.of("ok").orElseThrow()` | Has value | Returns `"ok"` |
| `Optional.of(null)` | Passing null during creation | `NullPointerException` |
| `Optional.ofNullable(null).orElseThrow()` | Creates empty, then unwraps | `NoSuchElementException` |
| `Optional<String> x = null; x.orElseThrow();` | The Optional variable itself is null | `NullPointerException` |
| `Optional.of("x").map(s -> (String) null).orElseThrow()` | Mapper returns null turning Optional empty | `NoSuchElementException` |
| `Optional.empty().orElse("default")` | Has fallback | Returns `"default"` |
| `Optional.empty().orElseGet(() -> "lazy")` | Has lazy fallback | Returns `"lazy"` |
| `Optional.empty().orElseThrow(() -> new IllegalStateException())` | Supplier creates a different exception | `IllegalStateException` |

**Do not try to check via `getClass()` on a null reference**. To find the source of an error, inspect the stack trace and line of code: `Optional.of(null)`, `findFirst` on a null element, a throwing lambda, or `orElseThrow` on an empty Optional are distinct points.

### 12.1. Exception Messages

The JDK may generate a default message for `NoSuchElementException` when an Optional is empty, but **do not write business logic or tests that depend on a specific message string** if the API does not treat that message as a stable contract. This lesson checks the *exception type*, and recommends using the supplier overload when a specific message or domain exception is needed.

### 12.2. Exceptions Do Not Replace Validation

`orElseThrow()` only knows whether the Optional is present or empty. It does **not** know whether a String is blank, whether an order is valid, or whether access permissions are sufficient.

```java
var value = java.util.Optional.of("   ");
var result = value.orElseThrow(); // Returns whitespace-only string
```

If data must be non-blank, validate using `filter`, a direct check, or a result type with a specific error. Do not expect `orElseThrow` to perform business validation on its own.

## 13. When Should You Use the No-Argument Overload?

### 13.1. Use When Presence Is a Reliable Invariant

For example, an algorithm needing the first or best element of a set guaranteed non-empty by a precondition:

```java
// Illustrative snippet inside a method:
if (candidates.isEmpty()) {
    throw new IllegalArgumentException("candidates must not be empty");
}
var best = candidates.stream()
        .max(comparator)
        .orElseThrow();
```

`candidates` and `comparator` here are variables already defined in context. Validating beforehand establishes the precondition; the trailing `orElseThrow()` emphasizes that the maximum result must exist. However, avoid repeating unnecessary validation in short code if the API already has a clearer way to handle it.

### 13.2. Do Not Use by Default When "Not Found" Is Normal

Example:

```java
static java.util.Optional<String> findName(
        java.util.Map<String, String> namesById, String id) {
    return java.util.Optional.ofNullable(namesById.get(id));
}
```

If the lookup allows no result, let the caller decide:

```java
var maybeName = findName(namesById, userId);

var displayName = maybeName.orElse("Guest");
// Or respond to the missing case in a structured way.
```

The variables `namesById` and `userId` in this snippet are examples inside a method with existing context. Choosing the fallback `"Guest"` only fits display purposes; for authentication or mandatory data, substituting a dummy value can break business rules.

### 13.3. Use an Exception Supplier When the Caller Needs Error Semantics

```java
var user = findUser(userId)
        .orElseThrow(() -> new IllegalArgumentException(
                "Unknown user id: " + userId));
```

`findUser` and `userId` are illustrative API/variables, not a standalone program. Use an exception with a domain message if the calling layer needs to distinguish a non-existent identifier error from a logic error where a result "should have existed."

Do not expose sensitive information (private IDs, secret tokens, access credentials) in exception messages or logs solely for easier debugging; depending on the domain, use safe error codes instead of printing raw input data.

## 14. Does `orElseThrow` "Consume" the `Optional`?

No. `Optional` is a value container; calling `orElseThrow()` when present does not remove the element, and calling it when empty does not turn the Optional into present.

```java
var value = java.util.Optional.of("ready");

System.out.println(value.orElseThrow()); // ready
System.out.println(value.orElseThrow()); // ready
System.out.println(value.isPresent());   // true
```

This **differs from Stream**. A Stream can generally only be used for a single pipeline and cannot be reused after a terminal operation; `Optional` is not a Stream and has no "single-unwrap" restriction.

`Optional` also does not mean that an external lookup call is re-executed every time `orElseThrow()` is called. If the `Optional` was created from an earlier method call, it represents the result at the time of creation; it does not reload data on unwrap.

This is helpful in code reviews: if two calls to `orElseThrow()` return different observable state, the cause lies in the **contained mutable object** and how code observes it, not in the Optional changing its reference inside the container.

## 15. Test Both Branches Properly — Do Not Test Only the Happy Path

For `orElseThrow()`, tests should cover:

1. **Present:** result returns the exact expected value.
2. **Empty:** throws the exact `NoSuchElementException`.
3. **Transformation chains:** `map` or `filter` can turn a present Optional into empty; verify the consequence.
4. **Custom exceptions:** if using the supplier overload, test the business-appropriate exception type/message rather than expecting the default type.
5. **Fallback:** if using `orElseGet`, confirm the supplier does not run when present and does run when empty if that affects behavior or performance.
6. **Primitive Optional:** verify the correct primitive type and empty path.
7. **Null at the wrong layer:** distinguish `Optional.of(null)` and a null Optional reference from an empty Optional.

You can write tests using JUnit in a project; the example below **illustrates JUnit 5 syntax** and requires the appropriate dependency, not a self-running Java SE program:

```java
import static org.junit.jupiter.api.Assertions.*;

assertEquals("A", java.util.Optional.of("A").orElseThrow());
assertThrows(
        java.util.NoSuchElementException.class,
        () -> java.util.Optional.<String>empty().orElseThrow());
```

If you prefer no framework dependencies, you can use the `main` programs shown above: catch the exact exception type and print deterministic output.

Do not write tests expecting `orElseThrow()` to return `null` for an empty Optional. That is explicitly what the API is designed not to do.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`orElseThrow()` returns `null` if Optional is empty." | False: it throws `NoSuchElementException` |
| "`orElseThrow()` always throws an exception." | False: when present, it returns the value `T` |
| "It retrieves data no differently than `orElse(null)`." | False: one throws, the other returns a null fallback |
| "`orElseThrow()` generates a business message on its own." | No; use the supplier overload if a specific exception/message is needed |
| "`get()` was removed from Java 17." | False: `get()` still exists, though `orElseThrow()` has a name that expresses the failure branch more clearly |
| "`Optional.of(null).orElseThrow()` throws `NoSuchElementException`." | False: `Optional.of(null)` throws `NullPointerException` first |
| "If `map` returns null, the Optional holds null." | False: `Optional.map` produces empty when the mapper returns null |
| "`filter` always preserves the present state." | False: a false predicate turns it into empty |
| "`orElseGet` always calls the supplier." | False: it only calls it when Optional is empty |
| "`orElse(expensive())` only runs `expensive` when empty." | False: Java evaluates arguments before calling `orElse` |
| "Once `orElseThrow()` is called, the Optional is consumed." | False: Optional does not have single-use consumption semantics like Stream |
| "When a user is not found, you should always throw `NoSuchElementException`." | Depends on the contract; absence can be normal |
| "`Optional<String>` can never be empty." | The generic type specifies the value type when present, not a guarantee of presence |
| "`orElseThrow()` validates business correctness of data." | It only checks present/empty |
| "All `NullPointerException`s around Optional come from `orElseThrow`." | Check `Optional.of`, null references, mappers, and earlier APIs |
| "`orElseThrow()` is a Java 10-only feature no longer used today." | It is a modern API still fully supported from Java 10 onward |

## 17. Practice Exercises with Answers

### Exercise 1 — Present Value

```java
var optional = java.util.Optional.of("Java");
var value = optional.orElseThrow();
System.out.println(value);
```

**Answer:** prints `Java`. `value` is `String`. No exception because the Optional contains a value.

### Exercise 2 — Empty

```java
var optional = java.util.Optional.<Integer>empty();
var value = optional.orElseThrow();
```

**Answer:** throws `NoSuchElementException` when executing the last line. No `Integer` or `0` value is created automatically.

### Exercise 3 — `ofNullable` and null

```java
var optional = java.util.Optional.ofNullable(null);
optional.orElseThrow();
```

**Answer:** `ofNullable(null)` creates an empty Optional; `orElseThrow()` throws `NoSuchElementException`. Do not confuse this with `Optional.of(null)`, which throws `NullPointerException` at creation time.

### Exercise 4 — Choosing a Fallback

You need a display name `"Guest"` when no name is available, and this is a valid case. Should you use `orElseThrow()`?

**Answer:** usually no. `maybeName.orElse("Guest")` expresses intent more clearly. If the fallback is an expensive computation, consider `orElseGet(supplier)`.

### Exercise 5 — `map` Drops the Value

```java
var text = java.util.Optional.of("A");
var transformed = text.map(s -> (String) null);
transformed.orElseThrow();
```

**Answer:** `transformed` is empty because the mapper returns `null`; `orElseThrow()` throws `NoSuchElementException` even though `text` was initially present.

### Exercise 6 — `filter`

```java
var result = java.util.Optional.of(5)
        .filter(n -> n > 10)
        .orElseThrow();
```

**Answer:** the predicate is false, so the Optional after `filter` is empty; the final line throws `NoSuchElementException`.

### Exercise 7 — `findFirst` With No Matching Element

```java
var first = java.util.List.of("A", "B")
        .stream()
        .filter(s -> s.equals("C"))
        .findFirst()
        .orElseThrow();
```

**Answer:** there is no match, so `findFirst()` is empty; `orElseThrow()` throws `NoSuchElementException`. If not finding an element is normal, do not perform a mandatory unwrap.

### Exercise 8 — Does the Supplier Run When Present?

```java
var optional = java.util.Optional.of("real");
var value = optional.orElseGet(() -> "fallback");
```

**Answer:** `value` equals `"real"`; the supplier is not called because the Optional is already present. With `orElse("fallback")` the result is also `"real"`, but the argument expression is evaluated according to Java method invocation syntax.

### Exercise 9 — Custom Exception

```java
var absent = java.util.Optional.<String>empty();
var name = absent.orElseThrow(
        () -> new IllegalArgumentException("name is required"));
```

**Answer:** throws `IllegalArgumentException` with the specified message, not `NoSuchElementException`. This is the overload taking a supplier, distinct from the no-argument overload.

### Exercise 10 — Primitive Optional

```java
var maybeMaximum = java.util.OptionalInt.of(42);
var maximum = maybeMaximum.orElseThrow();
```

**Answer:** `maximum` has type `int` and value `42`. With `OptionalInt.empty()`, the no-argument overload throws `NoSuchElementException`.

## 18. Project Adoption Checklist

Before writing the no-argument `orElseThrow()`, determine:

1. **Can the Optional legitimately be empty?** If so, does throwing an exception match the functional contract?
2. **What guarantees presence?** Is there validation, an invariant, or a precondition ensuring it?
3. **When empty, does the caller need a specific domain error?** If so, use the supplier overload with an appropriately informative exception.
4. **Is there a valid fallback?** Consider `orElse` or `orElseGet` instead of throwing.
5. **Do you need further processing on the value inside the Optional?** `map`, `flatMap`, and `filter` can be cleaner than unwrapping and null-checking.
6. **Was the Optional created from `ofNullable` or a `findFirst` operation?** Trace the origin of the empty state.
7. **Can any mapper/predicate turn the Optional into empty?** Inspect the end of the pipeline, not just the initial Optional.
8. **Could NPE be confused with `NoSuchElementException`?** Remember that `Optional.of(null)` and a null Optional variable fail differently.
9. **Are you using primitive Optional types?** `OptionalInt`/`OptionalLong`/`OptionalDouble` all have corresponding methods.
10. **Is the empty branch tested?** Test both present and empty, not just the happy path.
11. **Are you catching and ignoring the exception?** Do not swallow errors to mask violated preconditions.
12. **Do code and messages leak sensitive data?** Avoid putting secret tokens/IDs into exceptions or logs.
13. **What is the project's Java language level?** The no-argument overload of `Optional` exists since Java 10; the examples compile with JDK 17+.

**Summary:** The no-argument `Optional.orElseThrow()` was added in Java 10 and remains the standard API in modern Java. It **returns the value `T` when present and throws `NoSuchElementException` when empty**. Compared to `get()`, its name explicitly communicates the failure branch; compared to `orElse(...)`/`orElseGet(...)`, it uses no fallback; compared to the exception-supplier overload, it always chooses the default exception type. Use it when a missing value is genuinely an error requiring fail-fast behavior, and keep the Optional or choose another handling strategy when "no result" is a normal business state.