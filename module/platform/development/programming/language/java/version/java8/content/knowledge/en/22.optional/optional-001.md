# Optional in Java: Representing Potentially Absent Results

**Parent topic:** Optional (Java 8 and modern JDKs). This lesson explains how to return a **value that may or may not exist** using `java.util.Optional<T>`, distinguish absent data from valid values, and process results without passing `null` across multiple layers of a program.

**Version scope:** `Optional` has been available since Java 8 and remains widely adopted. APIs such as `ifPresentOrElse`, `or`, and `stream` were added in Java 9; zero-argument `orElseThrow()` in Java 10; `isEmpty()` in Java 11. The complete Java examples below use **Java 17+** and do not rely on deprecated mechanisms.

## 1. The Problem: A Lookup Does Not Always Produce a Result

Suppose we look up a user by ID. There are two valid outcomes:

1. A user is found.
2. No user is found.

If we only return `User` and use `null` for the not-found case, the method signature does not clearly show the missing-data convention to the reader:

```java
// Traditional API illustration snippet, not a standalone program:
User findUser(String id); // may return null, if the method contract says so
```

An unchecked call can cause a `NullPointerException`:

```java
// Error illustration snippet, do not copy to run:
String name = findUser("missing").name(); // NPE if the result is null
```

With `Optional`, the signature explicitly expresses the possibility of absence:

```java
// Illustrative method declaration:
Optional<User> findUser(String id);
```

The caller knows they must decide how to handle an empty `Optional`: provide a default, report an error, try a fallback data source, or continue propagating the not-found state.

**Optional is neither a default value nor an error-catching mechanism.** It is a container holding **0 or 1 non-null value**. When empty, the container still exists as an `Optional.empty()` object; never set the `Optional` variable itself to `null`.

## 2. Two States: present and empty

| State | Meaning | Example |
| --- | --- | --- |
| **Present** | Contains exactly one non-`null` value | `Optional.of("Lan")` |
| **Empty** | Contains no value | `Optional.empty()` |

Important cases:

- `Optional.of(0)` **has a value**: the number 0 is valid data, not "non-existent".
- `Optional.of(false)` **has a value**: boolean false is not empty.
- `Optional.of("")` **has a value**: an empty string does not automatically mean missing data. If business rules treat an empty or whitespace-only string as missing, an explicit rule must be applied via `filter(...)`.
- `Optional.ofNullable(null)` is **empty**: it does not represent a "contained null value".
- `Optional.empty()` is a **no-result state**, not necessarily an error. "Optional product not found" differs from "invalid input ID" or "database connection failed".

Therefore, do not encode "not found" with a sentinel value such as `0`, `-1`, `""`, or an empty `User` object when those values may carry business meaning. `Optional<T>` helps preserve the boundary between "the value actually equals X" and "there is no value".

### 2.1. Why Is Optional Called a Value-Based Class?

According to the Java documentation, `Optional` is a **value-based class**. Instances with equal values can be treated as interchangeable; do not rely on their **object identity**, do not compare with `==` to check for empty, and do not use `Optional` as a monitor for `synchronized`. Use `isPresent()`/`isEmpty()` when you need to check state, and `equals()` if you genuinely need to compare the contents of two Optionals.

Do not assume `Optional.empty()` must be a singleton in every implementation: `optional == Optional.empty()` is not a recommended state check.

## 3. Creating an Optional with `of`, `ofNullable`, and `empty`

Three basic factories:

```java
Optional<String> name = Optional.of("Lan");
Optional<String> missing = Optional.empty();
Optional<String> maybeEmail = Optional.ofNullable(emailFromLegacyApi);
```

These are **lines placed inside a method** with `import java.util.Optional;`; the variable `emailFromLegacyApi` is a potentially null `String` from a legacy API.

| Factory | Input | Result |
| --- | --- | --- |
| `Optional.of(value)` | `value != null` | Present |
| `Optional.of(null)` | `null` | Throws `NullPointerException` |
| `Optional.ofNullable(value)` | Non-`null` | Present |
| `Optional.ofNullable(null)` | `null` | Empty |
| `Optional.empty()` | No arguments | Empty |

**When to use which?** If at the creation site you can **guarantee** the value is non-null by contract, use `of`. If you are crossing an API boundary that permits null (legacy code, external data, libraries with a contract that returns null), use `ofNullable`. If no result is found, return `Optional.empty()` directly.

Do not use `Optional.ofNullable(value)` to hide invariant violations: when the system **requires** a value to exist, validate and report an error clearly instead of silently turning invalid data into empty.

## 4. Complete Example: Repository Returning Optional Instead of Null

Create the file **`OptionalLookupDemo.java`**:

```java
import java.util.List;
import java.util.Optional;

public class OptionalLookupDemo {
    record User(String id, String name, String email) {}

    private static final List<User> USERS = List.of(
            new User("u1", "Lan", "lan@example.com"),
            new User("u2", "Minh", null)
    );

    static Optional<User> findUser(String id) {
        return USERS.stream()
                .filter(user -> user.id().equals(id))
                .findFirst();
    }

    static Optional<String> findEmail(String id) {
        return findUser(id)
                .map(User::email)
                .map(String::trim)
                .filter(email -> !email.isEmpty());
    }

    public static void main(String[] args) {
        String firstName = findUser("u1")
                .map(User::name)
                .orElse("Not found");

        String missingName = findUser("u404")
                .map(User::name)
                .orElse("Not found");

        String missingEmail = findEmail("u2")
                .orElse("No email");

        System.out.println("User u1: " + firstName);
        System.out.println("User u404: " + missingName);
        System.out.println("Email u2: " + missingEmail);
        System.out.println("Missing user: " + findUser("u404").isEmpty());
    }
}
```

Run with JDK 17+:

```bash
javac --release 17 OptionalLookupDemo.java
java OptionalLookupDemo
```

**Exact stdout:**

```text
User u1: Lan
User u404: Not found
Email u2: No email
Missing user: true
```

**Mechanism explanation:**

1. `findUser` calls `findFirst()` on the stream; this method already returns `Optional<User>` to represent found/not found, eliminating the need to write `return null`.
2. `findUser("u1")` is present; `map(User::name)` transforms the `User` value into the name, then `orElse(...)` retrieves the name.
3. `findUser("u404")` is empty; `map(...)` **does not invoke the mapper** when the Optional is empty, and `orElse(...)` returns the fallback string.
4. The example intentionally accepts `email == null` at the legacy data boundary to illustrate the mechanism: `Optional.map(User::email)` turns a null mapper result into an empty Optional; subsequent steps do not call `String::trim` on null.
5. `filter(email -> !email.isEmpty())` expresses a **business rule**: after trimming, an empty string is treated as an unusable email. Optional **does not automatically filter out empty strings**.
6. `Optional.isEmpty()` was added in Java 11; that is why the example requires Java 17+. Real-world code may prefer not to put nullable fields inside domain records; if data is always valid, enforce that at the ingestion layer to avoid propagating null deep into the program.

**Better contract:** "Looking up a non-existent ID" is usually an empty result, whereas "malformed input ID" may be a data validation error; "query failure" is another exception/error event. Optional only describes **whether a result exists or not**, not the cause of an error.

## 5. Handling the Result: Choosing One of Four Paths

### 5.1. Providing a Default Value: `orElse`

```java
String displayName = findUser("u404")
        .map(User::name)
        .orElse("Guest");
```

This snippet belongs **inside `OptionalLookupDemo.main`**, assuming `findUser` and `User` from Section 4 are available. If a name is found, use it; otherwise, use `"Guest"`. Ensure the default makes semantic sense: a display name can have a default, whereas a result like "identity verified" should not default to true.

### 5.2. Creating a Fallback on Demand: `orElseGet`

```java
String displayName = findUser("u404")
        .map(User::name)
        .orElseGet(() -> loadGuestName());
```

This is an **illustrative snippet**, where `loadGuestName()` is an application-provided method. `orElseGet(Supplier<T>)` invokes the supplier **only when the Optional is empty**, making it suitable if producing the fallback value is expensive or has side effects.

Important: `orElse(loadGuestName())` calls `loadGuestName()` **immediately when the argument expression is evaluated**, even when the Optional already holds a value. This is the **eager** (`orElse`) vs. **lazy** (`orElseGet`) distinction that is very easy to overlook.

### 5.3. Requiring a Value: `orElseThrow`

```java
User existing = findUser("u1")
        .orElseThrow(() ->
                new IllegalArgumentException("User does not exist"));
```

This is a snippet inside a method. If the user does not exist, the exception is created and thrown. `orElseThrow(Supplier<? extends Throwable>)` clearly expresses the situation "having no result is unacceptable at this step". If no supplier is provided, `orElseThrow()` (Java 10+) throws `NoSuchElementException` for an empty Optional. Consider an error type appropriate for the domain/API; for instance, at the HTTP layer a not-found error can be mapped to an appropriate status code.

### 5.4. Preserving the Empty State and Propagating It

Not every layer needs to unwrap. An intermediate method can keep `Optional<T>` intact or transform it using `map/flatMap/filter` and pass it up to the layer that decides the final fallback. This avoids losing the "not found" meaning prematurely.

Example:

```java
Optional<String> maybeName = findUser("u1").map(User::name);
```

The code above **does not yet need to decide** what to do when no name is present; the caller can make that choice downstream.

## 6. `orElse` and `orElseGet`: Example Verifying Eager/Lazy Behavior

Create the file **`OptionalFallbackDemo.java`**:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalFallbackDemo {
    private static String fallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "backup";
    }

    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();
        Optional<String> present = Optional.of("cached");

        String eager = present.orElse(fallback(calls));
        String lazy = present.orElseGet(() -> fallback(calls));
        String absent = Optional.<String>empty()
                .orElseGet(() -> fallback(calls));

        System.out.println("Eager: " + eager);
        System.out.println("Lazy: " + lazy);
        System.out.println("Absent: " + absent);
        System.out.println("Fallback calls: " + calls.get());
    }
}
```

Compile and run:

```bash
javac --release 17 OptionalFallbackDemo.java
java OptionalFallbackDemo
```

Output:

```text
Eager: cached
Lazy: cached
Absent: backup
Fallback calls: 2
```

In `present.orElse(fallback(calls))`, `present` already has a value, yet Java **still evaluates the argument** `fallback(calls)`, incrementing the counter by 1. `present.orElseGet(...)` skips the supplier because the Optional is non-empty. The call on the empty Optional executes the supplier, making the total fallback call count 2.

**Choose rightly:** `orElse("constant")` is simple and appropriate when the default is already at hand. `orElseGet(this::lookupFallback)` is appropriate when the fallback requires an expensive query, computation, or allocation.

`orElseGet` does not make the computation asynchronous; the supplier still runs synchronously on the current thread. "Lazy" here only means **invoked only when needed**.

## 7. Transforming Without `if (isPresent())`: `map`, `filter`, `flatMap`

### 7.1. `map`: Transform When a Value Is Present

`Optional<T>.map(Function<T,U>)` returns `Optional<U>`. If the input is empty, the mapper does not run. If the mapper returns `null`, the result of `map` is empty (semantically like `ofNullable`).

```java
Optional<String> trimmed = Optional.of(" Lan ")
        .map(String::trim); // Contains "Lan"
Optional<Integer> size = trimmed.map(String::length); // Contains 3
```

The lines above are an **in-method code snippet** with `import java.util.Optional;`. `map` does not return a bare `String` or `int`; it preserves the present/absent semantics.

### 7.2. `filter`: Empty When the Condition Fails

```java
Optional<String> useful = Optional.of("  ")
        .map(String::trim)
        .filter(s -> !s.isEmpty()); // Optional.empty()
```

This is an in-method snippet. `filter` is not a mechanism to catch exceptions thrown by the predicate; if the predicate throws an exception, that exception propagates out. Use `filter` for explicit validity criteria rather than accidentally swallowing errors.

### 7.3. `flatMap`: When the Mapper **Already Returns Optional**

Suppose a method `normalize(String)` returns `Optional<String>`, because the string might consist entirely of whitespace and yield no result. Calling `map(OptionalFlowDemo::normalize)` produces the type `Optional<Optional<String>>` — two nested layers. `flatMap(...)` keeps a single `Optional<String>`.

Create the file **`OptionalFlowDemo.java`**:

```java
import java.util.List;
import java.util.Optional;

public class OptionalFlowDemo {
    static Optional<String> normalize(String text) {
        return Optional.ofNullable(text)
                .map(String::trim)
                .filter(s -> !s.isEmpty());
    }

    public static void main(String[] args) {
        Optional<Optional<String>> nested = Optional.of(" Lan ")
                .map(OptionalFlowDemo::normalize);

        Optional<String> flat = Optional.of(" Lan ")
                .flatMap(OptionalFlowDemo::normalize);

        List<Optional<String>> labels = List.of(
                Optional.of("A"),
                Optional.empty(),
                Optional.of("B")
        );

        List<String> presentLabels = labels.stream()
                .flatMap(Optional::stream)
                .toList();

        System.out.println("Nested outer present: " + nested.isPresent());
        System.out.println("Flat value: " + flat.orElse("none"));
        System.out.println("Blank is absent: " + normalize(" ").isEmpty());
        System.out.println("Present labels: " + presentLabels);
    }
}
```

Run:

```bash
javac --release 17 OptionalFlowDemo.java
java OptionalFlowDemo
```

**Stdout:**

```text
Nested outer present: true
Flat value: Lan
Blank is absent: true
Present labels: [A, B]
```

**Important notes:**

- `flatMap` expects the mapper to return a **non-null** `Optional` object. If the mapper returns `null` instead of `Optional.empty()`, it throws `NullPointerException`.
- `Optional.stream()` has been available since **Java 9**: it returns a 1-element stream if present, or an empty stream if empty. Because of that, `flatMap(Optional::stream)` extracts present values from a `Stream<Optional<T>>`.
- `Stream.toList()` has been available since **Java 16** and returns an unmodifiable list. If the project targets an earlier version, choose a compatible collector; the examples use Java 17+.
- If you want to discard empty Optionals while keeping values such as 0, false, or empty string, `Optional::stream` still retains those values if they are present.

## 8. When There Are Multiple Lookup Sources: `or` and Fallback Order

`Optional.or(Supplier<Optional<T>>)` (since **Java 9**) lets you try a second source when the first **has no result**, while still returning an `Optional<T>`:

```java
Optional<String> selected = findLocal("key")
        .or(() -> findRemote("key"));
```

This is an **illustrative snippet**: `findLocal` and `findRemote` are two hypothetical methods that both return `Optional<String>`. The supplier is invoked only when the first source is empty; if remote is also empty, the result remains empty.

Key differences:

| Method | When present | When empty | Result type |
| --- | --- | --- | --- |
| `orElse(value)` | Keeps existing value; argument expression already evaluated | Takes value | `T` |
| `orElseGet(supplier)` | Does not call supplier | Calls supplier returning `T` | `T` |
| `or(supplier)` | Does not call supplier | Calls supplier returning `Optional<T>` | `Optional<T>` |
| `orElseThrow(supplier)` | Returns `T` | Throws exception created by supplier | `T` or exception |

`or(...)` is not a "boolean OR" operator. It represents a fallback search route that **may still fail to find anything**. The fallback supplier **must not return a null Optional**; if there is no data, return `Optional.empty()`.

## 9. Optional in Java Streams and Query Operations

Terminal operations often return Optional because there may be no matching element:

- `Stream<T>.findFirst()` returns `Optional<T>`: empty if the stream is empty.
- `Stream<T>.findAny()` returns `Optional<T>`: can also be empty; with parallel streams, it is not guaranteed to be the "first element".
- `Stream<T>.min(...)`, `max(...)`, and `reduce(BinaryOperator<T>)` return `Optional<T>` when the source may be empty.
- `IntStream.findFirst()` returns `OptionalInt`; `LongStream.findFirst()` returns `OptionalLong`; `DoubleStream.average()` returns `OptionalDouble`.

Example **in-method code snippet**, with `import java.util.stream.IntStream;`:

```java
int firstEven = IntStream.of(1, 3, 4, 6)
        .filter(n -> n % 2 == 0)
        .findFirst()
        .orElse(-1); // 4

boolean averagePresent = IntStream.empty()
        .average()
        .isPresent(); // false
```

`findFirst` does not need a "dummy value" to represent not found; the decision to use `-1` happens only **at the caller boundary**. If `-1` could also be a valid result, you should continue keeping `OptionalInt` rather than unwrapping with that value.

If a pipeline has `Optional<T>` nested inside a stream, use `flatMap(Optional::stream)` as in Section 7 to collect present data. Do not assume `Optional.stream()` existed in Java 8; it was introduced in Java 9.

## 10. `OptionalInt`, `OptionalLong`, and `OptionalDouble`

Specialized versions avoid boxing for primitive numeric values:

| Type | Present value | Empty case | Value retrieval method |
| --- | --- | --- | --- |
| `Optional<T>` | Non-null `T` object | `Optional.empty()` | `orElse`, `orElseThrow`, `get()` |
| `OptionalInt` | `int` | `OptionalInt.empty()` | `orElse`, `orElseThrow`, `getAsInt()` |
| `OptionalLong` | `long` | `OptionalLong.empty()` | `orElse`, `orElseThrow`, `getAsLong()` |
| `OptionalDouble` | `double` | `OptionalDouble.empty()` | `orElse`, `orElseThrow`, `getAsDouble()` |

`OptionalInt.of(0)` is **present**, not empty; similarly `OptionalDouble.of(0.0)`. Primitive Optional types have a smaller API than `Optional<T>`: they do not have the same set of `map`/`flatMap` methods as `Optional<T>`, so do not try to write `OptionalInt.map(...)` where that method does not exist. If you need to transform a primitive, consider using `OptionalInt.stream()` (Java 9+) or appropriate type conversion/custom logic.

Do not replace `OptionalInt` with `Optional<Integer>` just to bypass type limitations without considering boxing. When an API requires a generic object `Optional<T>`, converting at the appropriate boundary may be necessary.

## 11. `ifPresent` and `ifPresentOrElse`: Handling Intentional Side Effects

`ifPresent(Consumer<T>)` executes an action only when a value is present; `ifPresentOrElse(Consumer<T>, Runnable)` (Java 9+) defines both branches:

```java
Optional.of("Lan")
        .ifPresent(name -> System.out.println("Hello " + name));

Optional.<String>empty()
        .ifPresentOrElse(
                name -> System.out.println("Hello " + name),
                () -> System.out.println("No user")
        );
```

These are snippets that can be placed inside a method. Stdout is:

```text
Hello Lan
No user
```

`ifPresent` and `ifPresentOrElse` return `void`, making them suitable for UI updates, sending notifications, or intentional logging; when you need to **produce a return value**, `map`/`flatMap`/`orElse` are usually clearer. Do not use `ifPresent` solely to write into an outer mutable variable and return the result at the end, unless there is a specific design reason.

## 12. Optional Does Not Replace Error Classification

The **empty** state says "there is no value"; it does not answer "why is there none". When designing an API, distinguish:

| Situation | Design approach |
| --- | --- |
| Looking up an item by key and not finding it | `Optional<Entity>` |
| Finding the maximum in a potentially empty set | `OptionalInt` / `Optional<T>` |
| Search list returns no results | Empty collection rather than `Optional<List<T>>` in most cases |
| Invalid input parameter | Validate and report error clearly, e.g., `IllegalArgumentException` |
| Unable to connect to database | Exception or result model distinguishing error and success |
| Need to know *not found*, *unauthorized*, *locked* | A multi-state domain result type instead of just Optional |
| A value required to be present by invariant | Check/`requireNonNull`/throw, do not automatically turn into empty |

**Do not turn errors into "no result" by catching every exception and calling `return Optional.empty()`.** Doing so can hide data corruption, network errors, or programming bugs; callers cannot distinguish "not found" from "query failed".

The empty state makes sense when a lookup finds no object and that is a normal outcome. If "no result" is an error at a higher API layer, the calling layer can use `orElseThrow` to convert it into an exception with clear semantics.

## 13. Where Should Optional Be Placed in an API?

The official documentation emphasizes that `Optional<T>` is **primarily intended for use as a method return type** when there is a need to represent the absence of a result and `null` is error-prone.

### Recommended

```java
Optional<User> findById(String id);
OptionalInt indexOf(String keyword);
```

These two signatures are **API design illustrations**, with `User` as an application domain type. Callers immediately see the possibility of no result and actively choose how to handle it.

### Consider Carefully, Do Not Overuse

- **Fields in entities/DTOs:** `Optional` was not primarily designed to be a field; `Optional` itself does not implement `Serializable`. ORM frameworks, serializers, or mapping tools may require special configuration. For optional fields, follow your framework/domain data conventions and specify nullability clearly.
- **Method parameters:** `Optional<T>` as a parameter often makes APIs harder to call; overloads, nullable parameters with a clear contract, dedicated request structures, or domain types may fit better. This is a design guideline, not an absolute prohibition.
- **Collections containing multiple results:** use an empty `List<T>` or `Set<T>` when there are 0 elements, instead of `Optional<List<T>>`, unless there is a business distinction between "query did not run" and "query returned 0 records".
- **Simple getters:** do not create `Optional` for every required property already protected by object invariants.
- **JSON/HTTP conversion:** public APIs must represent missing data according to the protocol contract; `Optional` is a Java detail and does not by itself guarantee serializers understand that intent.

**Basic rule:** Optional makes an *already possible* absent state explicit in the method signature; it does not mean every API needs Optional.

## 14. Common Mistakes When Using Optional

1. **Returning `null` instead of `Optional.empty()`:** callers lose safety and may hit NPE immediately when calling `map`/`orElse`.
2. **Calling `Optional.of(nullable)`:** if the input is null, throws `NullPointerException`; at nullable data boundaries, use `ofNullable`.
3. **Calling `get()` or `getAsInt()` without a guarantee:** an empty Optional throws `NoSuchElementException`. Prefer `orElse`, `orElseGet`, or `orElseThrow` with a clear contract.
4. **Overusing `if (optional.isPresent()) { optional.get() }`:** not strictly wrong, but often forfeits the benefits of `map`/`flatMap`/`filter`. Only use conditional branches when genuinely clearer.
5. **Thinking `Optional.of(0)` is empty:** wrong; 0, false, and empty strings are still present values.
6. **Confusing `map` with `flatMap`:** if the mapper already returns Optional, use `flatMap` to avoid `Optional<Optional<T>>`.
7. **Returning null from a `flatMap` or `or` mapper:** these methods require returning a valid Optional; null can cause NPE.
8. **Writing `orElse(expensiveCall())` assuming it runs only when empty:** the argument is evaluated eagerly; use `orElseGet(() -> expensiveCall())` for lazy evaluation.
9. **Swallowing all errors with `Optional.empty()`:** loses business/infrastructure error information, making proper recovery impossible at the calling layer.
10. **Returning `Optional<List<T>>` for every multi-result query:** an empty list usually expresses 0 records more clearly, unless there is a distinct business state.
11. **Comparing Optionals with `==` or using them as locks:** Optional is a value-based class with no identity/singleton guarantee.
12. **Assuming Optional automatically rejects blank strings or invalid objects:** Optional only knows presence/absence of a **non-null** value; validation rules must be written explicitly.
13. **Creating `Optional<T>` and then returning `optional.orElse(null)` across layers:** inadvertently reintroduces null into the design; unwrap to null only when an API requires it and the contract permits it.
14. **Thinking Optional replaces exceptions or a multi-state Result model:** Optional only encodes 0/1 value and carries no error details.
15. **Calling `Stream.toList()` in code targeting Java 8:** this method was added in Java 16; if the project must run on older versions, choose a compatible collector. Do not confuse "Optional appeared in Java 8" with "every method in the examples existed in Java 8".

## 15. Checklist for Designing Methods That May Return No Result

Before choosing `Optional`, ask:

1. **Is absence a normal outcome?** If yes, `Optional<T>` is usually suitable for a single optional result; if it is an error, put the error in the contract.
2. **Is the return data 0–1 or 0–n elements?** 0–1 → Optional; 0–n → empty collection.
3. **Are all valid values non-`null`?** `Optional<T>` cannot hold null; input data cleaning may be needed.
4. **Which layer should decide the fallback?** Do not replace every empty with a dummy value inside the repository, preventing the business layer from knowing the result was actually absent.
5. **Does the fallback have a cost?** Use `orElseGet`/`or` when you want to access the fallback source only if needed.
6. **Is there a chain of optional lookup steps?** Use `map`, `flatMap`, `filter`, and `or` to propagate the empty state cleanly.
7. **Is there a requirement to distinguish multiple failure causes?** When so, use a status-carrying result type or appropriate exception rather than collapsing everything into empty.
8. **Which Java version is being targeted?** Use `ifPresentOrElse`/`or`/`stream` from Java 9, zero-arg `orElseThrow()` from Java 10, `isEmpty` from Java 11, and `Stream.toList` from Java 16 when the project allows.

## 16. Self-Check Exercises

1. What does `Optional.of(0).isPresent()` return? What does `Optional.of("").isEmpty()` return?
2. Why does `Optional.of(null)` differ from `Optional.ofNullable(null)`?
3. Why might `Optional.of("cached").orElse(fetch())` call `fetch()` even though the cache has data? How should it be fixed if `fetch()` is expensive?
4. A method `findManager(User)` already returns `Optional<User>`. If you use `map(this::findManager)` on `Optional<User>`, what is the result type? What should replace `map`?
5. Why is `List<Order> findOrders(...)` usually better than `Optional<List<Order>>` when there are no orders?
6. Should a non-existent record and a lost DB connection both return `Optional.empty()`?
7. In Java 9+, what should be used on `Stream<Optional<String>>` to discard empty Optionals while keeping all present strings (including `""`)?
8. If an Optional is empty and `get()` is called, what exception does Java throw?

**Suggested answers:** (1) true and false; (2) `of` does not accept null, `ofNullable` returns empty; (3) the `orElse` argument is eager, use `orElseGet(() -> fetch())`; (4) `Optional<Optional<User>>`, use `flatMap`; (5) an empty collection represents 0 elements; (6) no, outcome and error must be distinguished; (7) `flatMap(Optional::stream)`; (8) `NoSuchElementException`.

**Key takeaway:** `Optional<T>` is a **type-level way to represent** that a computation may not produce a value. It reduces `null` ambiguity, preserves valid values like 0/false/empty string, and forces the calling layer to intentionally decide on a fallback, error, or propagation. Use Optional at the right boundaries, do not overuse it for fields or multi-element collections, and do not arbitrarily turn exceptions into empty.

## Official Java Documentation — APIs Still Applicable

- `java.util.Optional<T>` — description, `of`, `ofNullable`, `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `or`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html
- `OptionalInt`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html
- `OptionalLong`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html
- `OptionalDouble`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html
- `Stream<T>` — `findFirst`, `findAny`, `min`, `max`, `toList`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
