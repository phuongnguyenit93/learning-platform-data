# Hands-on Project: Handling Required Results with `Optional.orElseThrow()` (Java 10+)

## 1. Problem to Solve

In a Java application, data-query methods do not always find an item: a user ID may not exist, a list may be empty, or a filter may leave no matching values. `java.util.Optional<T>` expresses two possibilities clearly: **a non-null value is present** or **no value is present**.

Yet there are two very different requirements:

- **Absence is normal:** for example, a search page finds no users, or a user has not set an avatar yet. The caller can keep `Optional.empty()` or pick a valid fallback.
- **A value is mandatory to proceed:** for example, an invoicing step requires a confirmed order ID. If the data is missing, the system must halt that step and report a clear error rather than fabricating a default value.

This is why **Java 10** added the zero-argument **`Optional.orElseThrow()`**: an extraction operation expressing that **a value is required at this point**.

~~~java
String name = findName("u1").orElseThrow();
~~~

If the lookup returns `Optional.of("Lan")`, `name` receives `"Lan"`. If it returns `Optional.empty()`, the program throws `NoSuchElementException`.

**Current relevance:** Oracle JDK 25/26 APIs still include `orElseThrow()` marked **Since: 10**. This is Java 10 knowledge **fully applicable in modern Java**. The main hands-on example compiles with Java 17+ and is also compatible with `javac --release 10` on compilers that still support that target.

After this lesson, you will understand the `orElseThrow()` contract, where to place it in pipelines, choosing between the default exception and a business exception, lazy suppliers, testing both present and empty branches properly, sourcing `Optional` from `Map` and `Stream`, and avoiding pitfalls around fallbacks, nulls, and concurrency.

## 2. Exact Contract of `orElseThrow()`

Signature:

~~~java
public T orElseThrow()
~~~

Behavior:

| State | Outcome |
| --- | --- |
| `Optional.of(value)` | Returns **value** of type `T` |
| `Optional.empty()` | Throws `java.util.NoSuchElementException` |
| The `Optional` variable itself is `null` | Calling the method causes `NullPointerException`, not empty handling |
| `Optional.of(null)` | Throws `NullPointerException` **at `Optional` creation** |
| `Optional.ofNullable(null)` | Creates empty; `orElseThrow()` then throws `NoSuchElementException` |

`NoSuchElementException` extends **`RuntimeException`**, making it an **unchecked exception**. A Java method calling the zero-argument overload does not have to declare `throws NoSuchElementException`, yet if unhandled, the exception will fail the request, job, or thread.

Behavior flow:

~~~text
Optional<T>
    |
    v
Value present?
    | Yes                    | No
    v                        v
Return T                 throw NoSuchElementException
    |                        |
    v                        v
Continue logic           Seek exception handler or terminate
~~~

No database query, network check, or new lock happens inside `orElseThrow()`: it decides solely based on the **existing `Optional`**.

### Minimal Example

~~~java
String present = Optional.of("ready").orElseThrow();
// present = "ready"

String missing = Optional.<String>empty().orElseThrow();
// throws NoSuchElementException; no return value
~~~

Both lines are **illustrations inside a method** importing `java.util.Optional`. The `missing` line must be caught if subsequent statements are to execute.

**Do not write tests asserting the default error message text**: the Oracle API guarantees the `NoSuchElementException` type; if you need an application-controlled message or error code, use the supplier overload.

## 3. Why Not Just Use `Optional.get()`?

`Optional.get()` has existed since Java 8:

~~~java
String value = optional.get();
~~~

It also returns `T` when present or throws `NoSuchElementException` when empty. However, the name `get()` **does not immediately convey the intent to fail if data is missing**.

~~~java
String value = optional.orElseThrow();
~~~

The second form states the intent clearly: extract the value, **or throw an exception if absent**. Current Oracle API docs note right under `get()` that `orElseThrow()` is the preferred alternative.

**Distinguishing recommendation from deprecation:** `Optional.get()` still exists and **is not marked deprecated** in Oracle JDK 25. Do not claim `get()` was removed or that old code no longer runs.

Key version milestones:

- `Optional<T>`, `get()`, `orElse(T)`, `orElseGet(Supplier)`, `orElseThrow(Supplier)`: since Java 8.
- `Optional.stream()`, `Optional.or(Supplier<Optional>)`, `ifPresentOrElse`: since Java 9.
- **Zero-argument `Optional.orElseThrow()`**: **Java 10**.
- `Optional.isEmpty()`: Java 11. Do not use it in source targeting Java 10.

### Is `orElseThrow()` Always Better Than `get()`?

Whenever you want to express **a required value**, `orElseThrow()` is clearer. Still, do not mechanically turn every `get()` into `orElseThrow()` without asking the business question: if absence is normal, **neither** may be the right choice.

## 4. `Optional` Sources and Proper Construction

### `Optional.of(value)`

~~~java
Optional<String> value = Optional.of("Lan");
~~~

Use when the value **must not be null**. If the argument is `null`, `of` throws `NullPointerException` at creation time rather than returning `Optional.empty()`.

### `Optional.ofNullable(value)`

~~~java
String fromMap = users.get(id);
Optional<String> found = Optional.ofNullable(fromMap);
~~~

- `fromMap != null` → present `Optional`.
- `fromMap == null` → empty `Optional`.

This is the standard way to **wrap nullable results** from older libraries or APIs. However, if a `Map` permits `null` values, `Map.get` returning `null` could mean **absent key** or **key mapped to `null`**; `ofNullable` cannot tell them apart. When that distinction matters, handle it explicitly via the source contract or `containsKey`.

### `Optional.empty()`

~~~java
Optional<String> absent = Optional.empty();
~~~

Explicitly communicates the absence of data. **Never return `null` instead of an `Optional` instance**:

~~~java
// Avoid:
Optional<String> findSomething() {
    return null;
}
~~~

Oracle API guidelines state a variable of type `Optional` **should never itself be `null`**. A null `Optional` causes NPE on `map`, `orElseThrow`, and other calls.

### General Rule

Let **repositories/data sources** return `Optional<T>` when "not found" is a valid outcome. Let the business layer decide **at which step empty becomes an exception**.

## 5. When Is Missing Data an Error?

Before calling `orElseThrow()`, ask: **"Without a result, can this step still proceed validly?"**

| Need | Missing data | Approach |
| --- | --- | --- |
| Display search results | Normal | Keep `Optional`, empty list, or `ifPresent` |
| Get optional theme color | Valid fallback exists | `orElse(defaultColor)` |
| Initialize service needing required config | Configuration error | `orElseThrow(() -> new IllegalStateException(...))` |
| Start payment needing order ID | Violates continuation precondition | `orElseThrow(...)` |
| Compute `max()` over possibly empty set | Depends on contract | Keep `Optional` or report error |
| Fetch profile to render profile page | May map to 404 in REST endpoint | Choose exception and HTTP mapping at boundary |
| Filter valid shipping address | Missing address must stop | `filter` then `orElseThrow(...)` |

**There is no rule saying "every empty `Optional` must throw."** `Optional` makes absence explicit; whether absence is an error or takes a fallback depends on the **use case**.

Inappropriate when ID is mandatory:

~~~java
String id = findOrderId().orElse("UNKNOWN");
capturePayment(id);
~~~

If `"UNKNOWN"` is not a valid ID, picking a default merely **masks a data error**. When business rules truly require it:

~~~java
String id = findOrderId().orElseThrow(
        () -> new IllegalStateException("Missing order ID"));
capturePayment(id);
~~~

This is an **illustrative business-layer snippet**; `findOrderId` and `capturePayment` are application methods, not Java SDK APIs.

## 6. Standalone Java 17+ Program: Testing All Branches

The following program uses `Map.of`, `Optional.ofNullable`, `map`, `filter`, both `orElseThrow` overloads, `IOException`, a lazy supplier, and `Optional.stream()`. All required APIs exist in Java 10, so the source also compiles with **`--release 10`**.

Save as **`OptionalRequiredDemo.java`**:

~~~java
import java.io.IOException;
import java.util.Locale;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class OptionalRequiredDemo {
    private static final Map<String, String> USERS =
            Map.of("u1", "Lan", "u2", "  Minh  ", "u3", "   ");

    private OptionalRequiredDemo() {}

    public static Optional<String> findName(String id) {
        return Optional.ofNullable(USERS.get(id));
    }

    public static String requireName(String id) {
        return findName(id).orElseThrow();
    }

    public static String requireNormalizedName(String id) {
        return findName(id)
                .map(String::trim)
                .filter(name -> !name.isEmpty())
                .orElseThrow(
                        () -> new IllegalStateException(
                                "No usable name: " + id));
    }

    public static String requireNameWithContext(String id) {
        return findName(id).orElseThrow(
                () -> new IllegalArgumentException(
                        "Unknown user: " + id));
    }

    public static String requireWithCheckedException(boolean found)
            throws IOException {
        Optional<String> candidate =
                found ? Optional.of("OK") : Optional.empty();
        return candidate.orElseThrow(
                () -> new IOException("Required value missing"));
    }

    public static void main(String[] args) throws Exception {
        System.out.println("present=" + requireName("u1"));
        System.out.println("normalized=" + requireNormalizedName("u2"));

        try {
            requireName("missing");
        } catch (NoSuchElementException error) {
            System.out.println("missing="
                    + error.getClass().getSimpleName());
        }

        try {
            requireNormalizedName("u3");
        } catch (IllegalStateException error) {
            System.out.println("blank=" + error.getMessage());
        }

        try {
            requireNameWithContext("u9");
        } catch (IllegalArgumentException error) {
            System.out.println("custom=" + error.getMessage());
        }

        try {
            requireWithCheckedException(false);
        } catch (IOException error) {
            System.out.println("checked="
                    + error.getClass().getSimpleName());
        }

        AtomicInteger supplierCalls = new AtomicInteger();
        String existing = Optional.of("ready").orElseThrow(() -> {
            supplierCalls.incrementAndGet();
            return new IllegalStateException("not reached");
        });
        System.out.println("lazy="
                + existing + "/" + supplierCalls.get());

        long presentCount = Stream.of("u1", "missing", "u2")
                .map(OptionalRequiredDemo::findName)
                .flatMap(Optional::stream)
                .count();
        System.out.println("streamCount=" + presentCount);
    }
}
~~~

### How to Compile and Run

On JDK 17+:

~~~bash
javac OptionalRequiredDemo.java
java OptionalRequiredDemo
~~~

Or to verify Java 10 source compatibility on a JDK still supporting that target:

~~~bash
javac --release 10 OptionalRequiredDemo.java
java OptionalRequiredDemo
~~~

**Exact output verified with OpenJDK 24.0.2 and `javac --release 10`:**

~~~text
present=Lan
normalized=Minh
missing=NoSuchElementException
blank=No usable name: u3
custom=Unknown user: u9
checked=IOException
lazy=ready/0
streamCount=2
~~~

**Actual verification:** compiler returned exit code 0, program exited with code 0. The example does not rely on network, filesystem, or randomness. Because exceptions are caught intentionally, the program prints all eight lines. This example exists to **illustrate differences among branches clearly**, not to recommend catching every exception and continuing business logic.

## 7. Analyzing Each Output Line

### 7.1. `present=Lan`

~~~java
findName("u1").orElseThrow()
~~~

In the map, `u1` maps to `"Lan"`. `ofNullable` produces a present `Optional` and `orElseThrow()` returns the `String` normally.

### 7.2. `normalized=Minh`

~~~java
findName("u2")
        .map(String::trim)
        .filter(name -> !name.isEmpty())
        .orElseThrow(...)
~~~

`"  Minh  "` is trimmed to `"Minh"`, passes the filter, and `orElseThrow(...)` returns it.

`String.trim()` is used so **the code runs under Java 10**. Java 11+ adds `String.strip()` and `String.isBlank()` with different Unicode whitespace semantics; choose according to your business contract.

### 7.3. `missing=NoSuchElementException`

~~~java
findName("missing").orElseThrow()
~~~

Key is absent, so `Map.get` returns `null`, `ofNullable` creates empty, and the zero-arg overload throws `NoSuchElementException`. The program prints the **class name**, avoiding dependence on `getMessage()` text.

### 7.4. `blank=No usable name: u3`

The map **contains** key `u3`, whose value is three spaces. The source `Optional` is **present**, yet after `trim()` and `filter(!isEmpty())` it becomes **empty**, throwing the `IllegalStateException` created by the supplier.

**Distinction:** "record not found" and "record found but failed validation" can both turn into empty if a pipeline uses `filter`. When business logic requires two distinct error codes, separate those steps or preserve context.

### 7.5. `custom=Unknown user: u9`

`orElseThrow(() -> new IllegalArgumentException(...))` creates an **exception carrying the ID in its message**. Your application selects the exception type; `Optional` never automatically turns empty into `IllegalArgumentException`.

### 7.6. `checked=IOException`

~~~java
return candidate.orElseThrow(
        () -> new IOException("Required value missing"));
~~~

The `Supplier` overload can throw a **checked exception**. `requireWithCheckedException` declares `throws IOException`, and the caller catches it. The Java 10 zero-arg overload has no such custom exception capability.

### 7.7. `lazy=ready/0`

`Optional.of("ready")` is present, so the exception supplier **is never invoked**. `supplierCalls` stays `0`. This demonstrates **lazy exception creation**, avoiding unnecessary exception construction on the success path.

### 7.8. `streamCount=2`

`"u1"` and `"u2"` have values; `"missing"` does not. `Optional.stream()` (Java 9+) turns present into a one-element stream and empty into an empty stream; `flatMap(Optional::stream)` filters out empty items before counting.

## 8. Comparing Both `orElseThrow` Overloads

~~~java
T orElseThrow()

<X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

| Criterion | Zero-arg, since Java 10 | Overload with `Supplier` |
| --- | --- | --- |
| Present value | Returns `T` | Returns `T` |
| Empty | Throws `NoSuchElementException` | Throws exception from supplier |
| Custom message? | No parameter for a message | Can supply message, cause, and error type |
| Checked exception? | No | Possible, per `X` |
| Exception allocation cost | Only when thrown | Supplier invoked only when empty |
| Purpose | Value required; default error suffices | Domain/API boundary needing contextual error |

Example when a missing record needs a business error code:

~~~java
User user = userRepository.findById(id)
        .orElseThrow(() -> new UserNotFoundException(id));
~~~

**This is a design snippet**; `User`, `userRepository`, `UserNotFoundException`, and `id` are defined by your system. It is not a standalone program that can run without declaring those types.

If a uniform error suffices for an internal invariant failure:

~~~java
String required = result.orElseThrow();
~~~

You can use the zero-arg overload for brevity. Yet if logs need to know **which ID** was missing, `orElseThrow(Supplier)` usually aids diagnostics better.

### Beware of a `null` Supplier

~~~java
Optional.<String>empty().orElseThrow(null);
~~~

When `Optional` is empty and the supplier is `null` (or returns `null`), the API can throw **`NullPointerException`** instead of a domain exception. Never pass `null` to request default behavior: use zero-arg **`orElseThrow()`**.

## 9. Lazy Supplier: Why Does It Matter?

A `Supplier` argument is a lambda or method reference invoked **only when an exception is needed**:

~~~java
String value = Optional.of("OK").orElseThrow(
        () -> new IllegalStateException("not reached"));
~~~

Above, `"OK"` is returned and the lambda never runs. Benefits:

- Avoids constructing exceptions and capturing stack traces on the success path.
- Avoids formatting long messages when there is no error.
- Allows attaching ID/context only when an error actually occurs.
- Easy to test laziness with a counter as shown in Section 6.

Still, the supplier should **only construct the exception**. Avoid making network calls, updating databases, or mutating unrelated state inside an exception supplier, since side effects occurring only on empty paths make failure flows hard to reason about.

**Information security:** exception messages should not include passwords, access tokens, or sensitive payloads simply because a lambda can capture the request. At API boundaries, use client-safe error codes and controlled internal logging.

## 10. `orElseThrow` Is Not Equivalent to Fallback Methods

| Method | When present | When empty | Result type |
| --- | --- | --- | --- |
| `get()` | Returns `T` | `NoSuchElementException` | `T` |
| `orElseThrow()` | Returns `T` | `NoSuchElementException` | `T` |
| `orElseThrow(supplier)` | Returns `T` | Custom exception | `T` or throws |
| `orElse(other)` | Returns `T` | Returns `other` | `T` |
| `orElseGet(supplier)` | Returns `T` | Produces `T` from supplier | `T` |
| `or(supplier)` | Returns present `Optional` | Fetches fallback `Optional` | `Optional<T>` |
| `ifPresent(action)` | Executes action | Does nothing | `void` |
| `ifPresentOrElse(a,b)` | Executes `a` | Executes `b` | `void` |
| `stream()` | 1-element stream | Empty stream | `Stream<T>` |

### `orElse` Is Eager, `orElseGet` Is Lazy

~~~java
String result = Optional.of("real")
        .orElse(expensiveFallback());
~~~

**`expensiveFallback()` is called even when `Optional` is present**, because Java evaluates method arguments before calling `orElse`.

~~~java
String result = Optional.of("real")
        .orElseGet(() -> expensiveFallback());
~~~

Here the supplier runs only when empty. Yet **both** supply a default value rather than stating that **missing data is an error**.

### `or` Chooses an Alternate `Optional` Source

~~~java
String name = lookupPrimary(id)
        .or(() -> lookupSecondary(id))
        .orElseThrow();
~~~

**This illustrative snippet** requires two lookup methods returning `Optional`. It expresses: **try primary → try secondary → only then require a value**. Calling `orElseThrow` immediately after the primary lookup would bypass a valid fallback.

### `ifPresent` for Optional Actions

~~~java
optional.ifPresent(System.out::println);
~~~

When no value is needed to continue and you only want a side effect if present, `ifPresent` is cleaner than forcing an unwrap and catching an exception.

## 11. `map`, `filter`, `flatMap`: Choosing the Mandatory Checkpoint

A flow might look like:

~~~text
Optional<User> from repository
        |
        v
map / filter / flatMap
        |
        v
Optional<ValidResult>
        |
        v
orElseThrow(...)
        |
        v
ValidResult or exception
~~~

**`map`** transforms a present value. If the source is empty, the mapper does not run. If the mapper returns `null`, `Optional.map` yields empty like `ofNullable`.

~~~java
Optional<String> upper = Optional.of("Lan")
        .map(String::toUpperCase);
~~~

**`filter`** keeps the value when the predicate holds; otherwise returns empty.

~~~java
String value = Optional.of("  Lan  ")
        .map(String::trim)
        .filter(name -> !name.isEmpty())
        .orElseThrow();
~~~

The snippet returns `"Lan"`; if the string contained only spaces, `filter` would discard it.

**`flatMap`** is used when the mapper itself returns an `Optional`, avoiding `Optional<Optional<T>>`.

~~~java
Address address = findUser(userId)
        .flatMap(User::findAddress)
        .orElseThrow(
                () -> new IllegalStateException(
                        "Missing shipping address"));
~~~

Here `findUser` and `User.findAddress` are assumed application contracts; the example shows **composition**, not a standalone Java file.

**Important:** `flatMap` requires the mapper to return a **non-null `Optional`**; a null mapper result is not treated as empty and throws **`NullPointerException`**.

### Avoid Losing Error Distinctions Unintentionally

If you want to distinguish "user does not exist" from "user exists but lacks an address," write:

~~~java
User user = findUser(userId)
        .orElseThrow(() -> new UserNotFoundException(userId));

Address address = user.findAddress()
        .orElseThrow(() -> new AddressMissingException(userId));
~~~

Here the exception types are application-defined. This is slightly longer than chained `flatMap`, yet preserves **two distinct causes** for error handling and metrics.

## 12. Using with `Stream.findFirst()`, `max()`, and Empty Results

Many Stream terminal operations return `Optional`:

~~~java
String first = java.util.List.of("Lan", "Minh")
        .stream()
        .filter(s -> s.startsWith("L"))
        .findFirst()
        .orElseThrow();
~~~

The value is `"Lan"`. When the filter matches nothing, `findFirst()` returns empty and `orElseThrow()` throws `NoSuchElementException`.

~~~java
int max = java.util.List.of(2, 5, 3)
        .stream()
        .max(Integer::compare)
        .orElseThrow(); // 5
~~~

If input is empty, `max()` returns empty. Whether to throw or keep `Optional` depends on the problem's contract; an aggregation over an empty set that is valid does not necessarily warrant an exception.

### When You Want to Skip Empty `Optional`s

~~~java
long count = Stream.of("u1", "missing", "u2")
        .map(OptionalRequiredDemo::findName)
        .flatMap(Optional::stream)
        .count();
~~~

The sample program outputs **2**. If the requirement is "keep only values that exist," `Optional.stream()` fits better than calling `orElseThrow()` per element.

If the requirement is "all IDs must exist," you can use `map(id -> requireName(id))` and handle the exception appropriately. **Note:** Stream pipelines are lazy—the exception fires only when a terminal operation consumes elements.

## 13. `OptionalInt`, `OptionalLong`, `OptionalDouble`

The primitive `Optional` types also provide zero-argument `orElseThrow()` since Java 10.

~~~java
int count = java.util.OptionalInt.of(42).orElseThrow();
long bytes = java.util.OptionalLong.of(100L).orElseThrow();
double ratio = java.util.OptionalDouble.of(1.5).orElseThrow();
~~~

| Container | `orElseThrow()` returns | Existing `get` method |
| --- | --- | --- |
| `Optional<T>` | `T` | `get()` |
| `OptionalInt` | `int` | `getAsInt()` |
| `OptionalLong` | `long` | `getAsLong()` |
| `OptionalDouble` | `double` | `getAsDouble()` |

When empty, all three primitive forms **throw `NoSuchElementException`** rather than returning `0`, `0L`, or `0.0`.

Example:

~~~java
java.util.OptionalInt.empty().orElseThrow();
~~~

This throws an exception. **Empty does not mean present `0`**; a valid measurement of zero differs from failing to obtain a measurement.

## 14. Checked Exceptions: One Advantage of the `Supplier` Overload

Method:

~~~java
static String requiredFileValue(
        Optional<String> candidate) throws java.io.IOException {
    return candidate.orElseThrow(
            () -> new java.io.IOException("Required file value missing"));
}
~~~

can be used inside a Java class importing `java.util.Optional`. Because the supplier yields a checked `IOException`, callers must catch or declare `throws`.

The zero-argument overload:

~~~java
static String required(Optional<String> candidate) {
    return candidate.orElseThrow();
}
~~~

requires no checked-exception handling and has no place to pass a custom message.

**Use checked exceptions only when appropriate to the contract**: do not turn every missing record into `IOException` merely to get a different exception. I/O errors have distinct semantics, whereas "not found" in a repository may belong to a different business exception.

## 15. From Repository to Service to API

A common separation of responsibilities:

~~~text
Repository:
    Optional<Order> findById(id)
            |
            v
Service:
    Order order = ...orElseThrow(customException)
            |
            v
Controller / boundary:
    Exception -> status/body/log per API contract
~~~

The repository can return `Optional.empty()` without **treating it as a query failure**. The service decides whether the use case may proceed without an `Order`. The controller/framework maps exceptions into responses.

Do not assume Java automatically turns `NoSuchElementException` into **HTTP 404**. That mapping comes from framework configuration and endpoint contracts. An empty search page may return 200 with an empty list; a lookup for a nonexistent resource ID may return 404; missing mandatory data mid-transaction may require another error.

### Avoid Sensitive Messages

With an exception supplier:

~~~java
.orElseThrow(() -> new IllegalArgumentException(
        "Unknown user: " + id))
~~~

this suits a demo ID. In real applications, logs and public API error messages must not inadvertently include **access tokens, passwords, personal payloads, or secrets**.

## 16. `NoSuchElementException` Is Not a Transaction or Concurrency Guard

Consider:

~~~text
T1: repository.findById(id) -> Optional.of(order)
T2: another process deletes or updates order
T1: optional.orElseThrow() -> returns previously loaded order object
T1: updates status -> data may already be stale
~~~

`orElseThrow()` **does not** start a transaction, lock a record, refresh an object from the database, or ensure data still exists at update time. This is the **time-of-check to time-of-use (TOCTOU)** problem.

When invariants must hold across multiple steps, use transaction boundaries, optimistic locking/version checks, or proper concurrency control. Never treat `orElseThrow` as an atomicity guarantee for a workflow.

## 17. `null` Input Differs from Empty `Optional`

In the sample program, `findName("missing")` produces `Optional.empty()`. However, `findName(null)` can throw `NullPointerException` inside `Map.of(...).get(null)` because such immutable maps reject null keys per contract.

If an API wants to distinguish invalid input from missing data:

~~~java
static Optional<String> findName(String id) {
    java.util.Objects.requireNonNull(id, "id");
    return Optional.ofNullable(USERS.get(id));
}
~~~

This is an illustrative variant inside a class with the `USERS` map, not replacing the program in Section 6. Meaning:

- `id == null`: invalid argument.
- Valid `id` not found: empty `Optional`.
- `id` has a record: present `Optional`.

**Never catch all NPEs and turn them into `NoSuchElementException`.** An NPE may indicate another coding bug rather than a missing record.

## 18. How to Test Properly

A good test covers both the success branch and the failure branch, rather than testing only with present records.

### Minimum Test Cases

| Case | Expectation |
| --- | --- |
| `Optional.of("Lan").orElseThrow()` | `"Lan"` |
| `Optional.empty().orElseThrow()` | `NoSuchElementException` |
| `ofNullable(null).orElseThrow()` | `NoSuchElementException` |
| `Optional.of(null)` | `NullPointerException` at `of` |
| `orElseThrow(customSupplier)` present | Supplier not called |
| `orElseThrow(customSupplier)` empty | Expected exception type/message |
| `map`/`filter` turning result empty | Throws at final step |
| Supplier returning checked exception | Compiler requires catch/`throws` |
| `OptionalInt.empty().orElseThrow()` | `NoSuchElementException` |

### Do Not Use the Default Message as a Contract

A message-independent check:

~~~java
static void verifyMissing() {
    try {
        Optional.<String>empty().orElseThrow();
        throw new AssertionError("Expected NoSuchElementException");
    } catch (NoSuchElementException expected) {
        // Expected exception type.
    }
}
~~~

This snippet sits inside a class importing `Optional` and `NoSuchElementException`. `throw new AssertionError` runs even when the JVM does not enable `-ea`, unlike Java `assert`, which is disabled by default.

### With JUnit 5

If the project has JUnit 5 dependencies and a test runner:

~~~java
assertEquals("Lan", OptionalRequiredDemo.requireName("u1"));
assertThrows(NoSuchElementException.class,
        () -> OptionalRequiredDemo.requireName("missing"));
~~~

This is an **illustrative snippet**, not part of the standalone Java program in Section 6. Do not run it without the corresponding dependency and static imports.

## 19. `Optional` Is a Value-Based Class

Oracle documents `Optional` as **value-based** and advises against relying on its identity.

~~~java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();
~~~

Do not use `a == b` to determine empty/present. There is no contract forcing `Optional.empty()` to be a single singleton. Use `isPresent()` (or `isEmpty()` on Java 11+) when you genuinely need to query state.

Also **do not synchronize on an `Optional` instance**:

~~~java
// Avoid synchronized(optional) { ... }
~~~

`Optional` is primarily intended for **method return types** to represent absence, not as a mandatory wrapper for every field, parameter, or data model. In ORMs, serialization, and frameworks with specific conventions, `Optional` fields can integrate poorly. `Optional` **does not support Java Object Serialization** merely by being a generic container.

## 20. Performance: Do Not Optimize by Hiding Errors

Creating exceptions and capturing stack traces has a cost. Yet replacing `orElseThrow()` with `orElse(null)` just to "avoid exceptions" can break invariants and cause failures farther from the root cause.

- When **empty is frequent and valid**, model that branch as a normal outcome instead of repeatedly throwing and catching.
- When **empty is abnormal and must halt**, throwing is the right contract.
- A supplier ensures **no exception is created when present**.
- `Optional.orElseThrow()` is not guaranteed faster than `get()` or an `if` branch; compiler/JIT optimizations depend on workload. Benchmark realistically before concluding.

Do not use `Optional` simply as a box converted back and forth with `null` inside hot loops when there is no need to model absence; prioritize readability and API contracts first, then profile if a real bottleneck appears.

## 21. Common Reasoning Errors

| Mistake | Explanation | Correct practice |
| --- | --- | --- |
| "Zero-arg `orElseThrow` was only added in JDK 25." | Exists since **Java 10** | Use on Java 10+ |
| "`get()` is deprecated." | Still present; docs recommend `orElseThrow` | Do not confuse recommendation with deprecation |
| "Zero-arg allows a custom message." | Takes no supplier | Use `orElseThrow(Supplier)` overload |
| "Both overloads throw checked exceptions." | Zero-arg throws unchecked `NoSuchElementException` | Distinguish the two overloads |
| "`Optional.of(null)` creates empty." | It throws NPE | Use `ofNullable(null)` |
| "Whenever a default exists, use `orElse`." | A default may mask missing required data | Choose per business contract |
| "`orElse(expensive())` is lazy." | Argument is evaluated before the call | Use `orElseGet` |
| "The exception supplier always runs." | Runs only when empty | Test lazy execution |
| "`filter` always keeps present." | False predicate yields empty | Define validation accurately |
| "`flatMap` returning `null` becomes empty." | Mapper returning `null` causes NPE | Return a valid `Optional` |
| "`map` returning `null` puts `null` inside `Optional`." | `map` behaves like `ofNullable` | Understand the API contract |
| "`NoSuchElementException` automatically yields HTTP 404." | HTTP mapping belongs to framework/app | Design exception handlers |
| "After throwing, payment still continues." | Exception interrupts normal flow | Define transactions and rollback |
| "`OptionalInt.empty()` equals `0`." | Empty differs from present zero | Use primitive `Optional` properly |
| "`orElseThrow` locks source data." | Only unwraps value from `Optional` | Use separate transaction/locking |
| "Zero-arg message text is an invariant contract." | API guarantees type, not fixed message | Assert exception type |
| "`Optional` can serve as a monitor lock." | `Optional` is value-based | Use a dedicated lock |
| "All missing values are bugs." | Many use cases allow absence | Decide at boundaries |

## 22. Exercise: Applying in an Order-Fulfillment Flow

A shipment-creation use case needs to:

1. Find the customer by ID.
2. Find the customer's shipping address.
3. Create the shipment only if **both customer and address** exist.

Two design approaches:

**Approach A — preserve two distinct failure causes:**

~~~java
User user = repository.findById(userId)
        .orElseThrow(() -> new UserNotFoundException(userId));

Address address = user.findAddress()
        .orElseThrow(() -> new AddressMissingException(userId));

shippingService.createShipment(user, address);
~~~

**Approach B — combine when the use case only cares that one of them is missing:**

~~~java
Address address = repository.findById(userId)
        .flatMap(User::findAddress)
        .orElseThrow(() -> new IllegalStateException(
                "Cannot resolve shipping address"));
shippingService.createShipment(address);
~~~

Both examples are **architectural illustrations**, requiring types, repository, and service defined in your project. Approach A reports precise causes more easily; Approach B is shorter yet loses whether the user was not found or the address was missing.

**Neither is universally superior.** Decide based on business contract, API errors, and observability.

## 23. Self-Check Questions

### Question 1
**Question:** Which Java version introduced zero-argument `Optional.orElseThrow()`?

**Answer:** **Java 10**.

### Question 2
**Question:** What does `Optional.of("x").orElseThrow()` return?

**Answer:** `"x"`, without throwing.

### Question 3
**Question:** What exception does `Optional.<String>empty().orElseThrow()` throw?

**Answer:** **`NoSuchElementException`** (unchecked).

### Question 4
**Question:** Does `Optional.of(null).orElseThrow()` throw `NoSuchElementException`?

**Answer:** No. `Optional.of(null)` throws **`NullPointerException` first**.

### Question 5
**Question:** How do you produce the message `Unknown user: u9`?

**Answer:** `orElseThrow(() -> new IllegalArgumentException("Unknown user: u9"))`, or a domain-specific exception.

### Question 6
**Question:** Does the exception supplier execute if `Optional` is present?

**Answer:** No. The supplier is invoked only when empty.

### Question 7
**Question:** What is needed to throw `IOException`?

**Answer:** Use the **`Supplier` overload**, and the caller must declare `throws IOException` or catch it.

### Question 8
**Question:** After `Optional.of("   ").map(String::trim).filter(s -> !s.isEmpty())`, is the `Optional` present or empty?

**Answer:** **Empty**, because the trimmed empty string is rejected by `filter`.

### Question 9
**Question:** Does `OptionalInt.empty().orElseThrow()` return `0` or throw?

**Answer:** **`NoSuchElementException`**.

### Question 10
**Question:** Why can `optional.orElse(expensive())` still evaluate `expensive()` when present?

**Answer:** Java evaluates method arguments before calling `orElse`; use `orElseGet(() -> expensive())` for a lazy default.

### Question 11
**Question:** Why does the sample program print `streamCount=2`?

**Answer:** Two IDs yield present `Optional`s; `flatMap(Optional::stream)` drops the empty one.

### Question 12
**Question:** Does a successful `orElseThrow()` guarantee an order cannot change before database update?

**Answer:** No. Separate transaction/concurrency control is required.

### Question 13
**Question:** Should a search API with no matches always throw an exception?

**Answer:** No. When "no results" is valid, keep empty or use a well-designed fallback.

### Question 14
**Question:** Does the Oracle API mark `Optional.get()` deprecated?

**Answer:** No; however, the API docs note **`orElseThrow()` is preferred**.

## 24. Implementation Checklist

- [ ] Data sources return `Optional<T>` clearly, **never returning a null `Optional`**.
- [ ] Use `ofNullable` properly when wrapping potentially null values.
- [ ] Distinguish **valid absence** from **required-value violation** before throwing.
- [ ] Place `orElseThrow()` at the **exact point where the value becomes mandatory**.
- [ ] When an error code or message is needed, use **`orElseThrow(Supplier)`** and an appropriate business exception.
- [ ] Checked exceptions are declared or caught as required by the compiler.
- [ ] Exception suppliers produce no unnecessary side effects.
- [ ] Never log or embed secrets or sensitive data in messages.
- [ ] Never use meaningless defaults to hide missing required data.
- [ ] `map`, `filter`, and `flatMap` do not erase context needed for error handling.
- [ ] Thoroughly test present, empty, filtered-empty, custom exception, and lazy supplier branches.
- [ ] Never test `NoSuchElementException`'s default message as an invariant constant.
- [ ] Check target JDK: zero-arg is Java 10+; `isEmpty()` is Java 11+.
- [ ] Do not confuse `OptionalInt.empty()` with a valid `0`.
- [ ] With Streams, decide explicitly between "skip missing" and "all elements required."
- [ ] Controllers/frameworks map exceptions per API contract.
- [ ] When source data can change, use transactions, locking, or versioning rather than relying on `orElseThrow`.
- [ ] Do not rely on `Optional` object identity or use `Optional` as a synchronization monitor.

## 25. Summary and Current Official Sources

**Core behavior:** `Optional.orElseThrow()` **returns `T` if present**, and if **empty**, **throws `NoSuchElementException`**. The zero-argument overload was added in **Java 10** and remains supported in current JDKs.

Quick comparison:

- `get()`: identical behavior, less expressive name; **not deprecated**.
- `orElseThrow(Supplier)`: returns `T` or throws a chosen error, including checked exceptions.
- `orElse(T)`: returns a default; does not express an invariant violation.
- `orElseGet(Supplier)`: computes a default lazily when empty.
- `map`/`filter`/`flatMap`: process presence/absence cleanly before extracting.
- `OptionalInt`/`Long`/`Double`: support zero-arg `orElseThrow()` since Java 10.

Current official documentation:

1. [Oracle JDK 25 — Optional](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): `Since: 10` for zero-arg, exceptions, and `get()` note.
2. [Oracle JDK 26 — Optional](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html): continued API support.
3. [Oracle JDK 17 — Optional](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html): LTS JDK API reference.
4. [Oracle JDK 25 — OptionalInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html).
5. [Oracle JDK 25 — OptionalLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html).
6. [Oracle JDK 25 — OptionalDouble](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html).
7. [Oracle JDK 25 — NoSuchElementException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html).
8. [Oracle JDK 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
9. [Oracle JDK 25 — Supplier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Supplier.html).

**Conclusion:** The real strength of `orElseThrow()` is not merely being shorter than `get()`; it marks the **boundary where data is mandatory**. Keep `Optional` where absence is valid, extract only when business logic requires it, supply custom exceptions when context matters, and test both present and absent paths explicitly.
