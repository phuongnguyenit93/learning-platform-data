# Using Optional to Represent Potentially Absent Results and Its Usage Limits

In a program, we cannot always find the value we need. An account may not have an email declared yet; searching for a user by ID may return no result; a list may not have a first element. If an API returns `null` to signal "not found", callers can easily forget to check and get a `NullPointerException` far from the root cause.

Since Java 8, `java.util.Optional<T>` provides an **explicit** way to represent a result that **either holds a value of type `T` or holds no value**. It is a **container of at most one value** (a zero-or-one container), equipped with transformations such as `map`, `flatMap`, `filter`, and mechanisms for supplying fallback values. `Optional` fits functional programming thinking because it lets us **handle absence through computation composition**, rather than repeatedly branching on `null`.

However, `Optional` is not a solution to every problem: it does not store an **error reason**, does not automatically make data deeply immutable, does not turn callbacks with I/O into pure functions, does not manage asynchronicity on its own, and does not mean every field, parameter, or collection should be wrapped in `Optional`.

This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand its data model, composability, and usage limits in Java, while connecting it to **pure functions, Functor/Monad, lazy evaluation, side effects, and business API design**.

**Version:** The core content uses **Java 8+**. APIs added later are noted with their specific version: `ifPresentOrElse`, `or`, `stream` from Java 9; zero-argument `orElseThrow()` from Java 10; `isEmpty()` from Java 11. The code snippets are standalone examples; when a snippet uses a type declared earlier or illustrates a concept, the lesson states so explicitly.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **valid absence**, `null`, **invalid input**, **technical failure**, and **business error**.
2. Create `Optional` instances using `empty`, `of`, `ofNullable`, and recognize cases that throw `NullPointerException`.
3. Read results safely using `orElse`, `orElseGet`, `orElseThrow`, and `ifPresent` without overusing `get`.
4. Understand accurately the **evaluation timing** of fallback values and their associated side effects.
5. Compose computations with `map`, `flatMap`, and `filter`, avoiding unnecessary `Optional<Optional<T>>`.
6. Integrate `Optional` with Java Stream, `OptionalInt`, and APIs returning search results.
7. Explain when `Optional` is useful as a return type and when `Result`/exceptions/empty collections/domain types are better choices.
8. State the limits of `Optional` regarding null, errors, serialization, identity, performance, mutable state, and I/O.
9. Test present branches, absent branches, uninvoked callbacks, and boundary data.

## 1. The Problem with `null`: Missing Value as Part of the Contract

Consider a function that looks up an email by user ID:

```java
String findEmail(String userId) {
    // Illustrative example: may return null when not found.
    return null;
}
```

The API consumer has to remember on their own that `null` means "not found":

```java
String email = findEmail("u-404");

// Wrong if email == null:
// System.out.println(email.toLowerCase());
```

A safe but repetitive approach:

```java
String email = findEmail("u-404");

if (email != null) {
    System.out.println(email.toLowerCase());
} else {
    System.out.println("No email");
}
```

The issue is not just verbose syntax. The signature `String findEmail(...)` **does not make clear** whether absence is a valid outcome or an implementation bug.

When using `Optional`:

```java
import java.util.Optional;

Optional<String> findEmail(String userId) {
    return Optional.empty();
}
```

The caller immediately sees the type contract:

```text
findEmail : UserId → Optional<Email>
```

This means the caller needs to **decide how to handle the case where there is no email**, instead of assuming a `String` always exists.

**This does not mean the compiler checks all business rules:** Java can still receive `null` at runtime, use raw types, or have a faulty implementation. `Optional` only helps **declare the possibility of absence in the return type**.

## 2. Data Model: Present or Absent, Not a "Nullable Object"

Think of `Optional<T>` as a type with two possibilities:

```text
Optional<T>
  ├─ Empty
  └─ Present(value: T)
```

At the pseudocode level of a sum type:

```text
Maybe<T> = None | Some(T)
```

Java does not define `Optional` with that exact union syntax, but the model is useful for reasoning: either there is a valid value, or there is none.

```mermaid
flowchart TD
    A["Optional<T>"] --> B{"Has value?"}
    B -->|Yes| C["Present: T"]
    B -->|No| D["Empty"]
    C --> E["map / flatMap / filter"]
    D --> F["Skip value transformations"]
    E --> G["Resulting Optional"]
    F --> G
```

Things **`Optional` does not express on its own**:

- Why a value is missing: not found, unauthorized, not entered yet, not loaded yet?
- Whether the value satisfies business rules.
- Multiple values at the same time.
- An asynchronous task that has not completed yet.
- "Loading" or "network error" states.
- The state of **having intentionally supplied a `null` value** as distinct from "not supplied".

The `Optional<T>` model is inherently **two-state at the result level**, so it is appropriate when absence **needs no additional information**.

## 3. Three Essential Factories: `empty`, `of`, `ofNullable`

These are the three standard ways to create an Optional since Java 8:

```java
import java.util.Optional;

class CreateOptional {
    static void demo() {
        Optional<String> absent = Optional.empty();
        Optional<String> present = Optional.of("Java");
        Optional<String> maybe = Optional.ofNullable(null);

        System.out.println(absent.isPresent());  // false
        System.out.println(present.isPresent()); // true
        System.out.println(maybe.isPresent());   // false
    }
}
```

| Creation method | Input | Result | When to use |
| --- | --- | --- | --- |
| `Optional.empty()` | None | Empty Optional | Explicitly indicate not found/absent |
| `Optional.of(value)` | `value != null` | Present Optional | Already certain it is non-null |
| `Optional.of(null)` | `null` | **Throws `NullPointerException`** | Do not use |
| `Optional.ofNullable(value)` | Non-null | Present Optional | Input data may be null |
| `Optional.ofNullable(null)` | `null` | Empty Optional | Convert nullable convention to Optional |

### `of` Asserts a Precondition

```java
String name = "An";
Optional<String> result = Optional.of(name);
```

`Optional.of(name)` states that **name must not be null**. If that assumption is false, the program detects it via an exception instead of treating it as a "normal absence".

If data from a legacy API may be null:

```java
String legacyValue = legacyLookup(); // Hypothetical method.
Optional<String> result =
    Optional.ofNullable(legacyValue);
```

`ofNullable` establishes a **conversion boundary** from a nullable API to an Optional API. However, if `null` from the legacy API actually means **corrupted data**, it should not automatically be turned into valid absence.

### Never Return `null` to Represent an Empty Optional

Wrong:

```java
Optional<String> lookup(String id) {
    return null;
}
```

Right for the not-found case:

```java
Optional<String> lookup(String id) {
    return Optional.empty();
}
```

A method returning `Optional<T>` **must honor the contract**: return a non-null Optional object so the caller does not have to check **two layers of missingness**.

## 4. Reading Status with `isPresent` and `isEmpty`

In Java 8:

```java
Optional<String> value = Optional.of("FP");

System.out.println(value.isPresent()); // true
```

`isPresent()` returns `true` when a value is held. If a situation forces branching:

```java
if (value.isPresent()) {
    System.out.println("Has data");
} else {
    System.out.println("Missing data");
}
```

Since **Java 11**, `isEmpty()` is available:

```java
if (value.isEmpty()) {
    System.out.println("No data");
}
```

`isEmpty()` is equivalent to negating `isPresent()`, though its name can make reading the missing-value branch easier.

### Why `isPresent` Is Not the Design Goal

A lot of code gets converted from:

```java
if (value != null) {
    use(value);
}
```

into:

```java
if (optional.isPresent()) {
    use(optional.get());
}
```

This pattern is not necessarily wrong if checked properly, but it **keeps the manual check-then-unwrap style**, which easily leads to calling `get()` somewhere without a check. Usually, `map`, `ifPresent`, `orElseGet`, or `orElseThrow` should be preferred to **bind the handling directly to the Optional's state**.

`Optional` is most useful when it lets the reader **see both the present and missing branches within a single typed expression**.

## 5. Why You Should Not Default to Calling `get()`

`get()` retrieves the inner value **when present**:

```java
Optional<String> present = Optional.of("hello");
String text = present.get(); // "hello"
```

However:

```java
Optional<String> absent = Optional.empty();

// Throws NoSuchElementException:
// String text = absent.get();
```

`get()` **is not a general-purpose safe retrieval operation**. It is only valid when the caller has proven the value definitely exists, and even then it easily makes code harder to maintain.

From a pure-function perspective, we usually want a method that handles **both cases**:

```java
String displayName = optionalName.orElse("Guest");
```

or explicitly turns absence into an exception at a boundary where data is required:

```java
String name = optionalName.orElseThrow(
    () -> new IllegalArgumentException("Name is required")
);
```

These approaches clearly state the **policy on absence**. `get()` pushes that decision outward and risks being forgotten.

**Note:** The API still has `get()`; not every use causes a bug. The issue is **using it habitually without proving the state**.

## 6. `orElse`: Returns a Fallback Value, but the Argument Is Evaluated Eagerly

`orElse(T other)` returns the inner value if present, or `other` if the Optional is empty.

```java
Optional<String> name = Optional.empty();

String display = name.orElse("Guest");
System.out.println(display); // Guest
```

However, there is an important Java rule: **method arguments are evaluated before the method is invoked**.

```java
import java.util.Optional;

class EagerFallback {
    static String expensiveFallback() {
        System.out.println("Computing fallback");
        return "Computed";
    }

    static void demo() {
        Optional<String> present = Optional.of("Available");

        String result = present.orElse(expensiveFallback());
        // Prints "Computing fallback" even though Optional already has a value.

        System.out.println(result); // Available
    }
}
```

That means:

```text
present.orElse(expensiveFallback())
```

**still calls `expensiveFallback()`** when evaluating the argument, even though the fallback function's return value is not chosen.

### When Is `orElse` Appropriate?

- The default value is a **constant**.
- A lightweight object already exists and needs no new allocation.
- There are no side effects or significant cost to produce the fallback.

Example:

```java
int pageSize = optionalSize.orElse(20);
String label = optionalLabel.orElse("N/A");
```

Here `optionalSize` and `optionalLabel` are the corresponding Optional variables already in scope.

**Do not** use `orElse` directly with expensive computations, file reads, business-meaningful logging, or API calls to construct a fallback if you only want those to happen when the Optional is empty.

## 7. `orElseGet`: Producing a Fallback Only When Actually Needed

`orElseGet(Supplier<? extends T> supplier)` uses a **zero-argument function** to produce a value when the Optional is empty.

```java
import java.util.Optional;

class LazyFallback {
    static String expensiveFallback() {
        System.out.println("Computing fallback");
        return "Fallback";
    }

    static void demo() {
        Optional<String> present = Optional.of("Available");
        Optional<String> absent = Optional.empty();

        String a = present.orElseGet(
            LazyFallback::expensiveFallback
        );
        // Does not print "Computing fallback".

        String b = absent.orElseGet(
            LazyFallback::expensiveFallback
        );
        // Prints "Computing fallback" right when needed.

        System.out.println(a); // Available
        System.out.println(b); // Fallback
    }
}
```

Comparison:

| Characteristic | `orElse(value)` | `orElseGet(supplier)` |
| --- | --- | --- |
| Input form | Value `T` | Function `() -> T` |
| When fallback is evaluated | Argument expression evaluated **before the call** | Supplier called **only when empty** |
| Suitable for | Constants, precomputed values | Expensive computation, object creation, calling a fallback source |
| Can cause side effects? | Yes, via the expression creating `value` | Yes, when the supplier executes |
| If Optional has a value | Uses inner value | Does **not** call supplier |

### `orElseGet` Does Not Make Side Effects Pure

```java
Optional<String> cached = Optional.empty();

String result = cached.orElseGet(() -> {
    System.out.println("Reading fallback source");
    return loadFromRemoteService(); // Hypothetical API with I/O.
});
```

This snippet has a side effect **when the Optional is empty**. `orElseGet` only changes **when it runs**; it does not turn `loadFromRemoteService()` into a pure function.

If the fallback source can fail, clearly define whether the exception propagates, is converted into an error type, or is retried at the orchestration layer. Do not turn every network error into a seemingly valid fallback string.

### Note on Null Returned from a Supplier

`Optional.orElseGet` does not wrap the supplier's return value in a new Optional. If the supplier returns `null`, the final result of `orElseGet` **can be `null`**. Therefore:

```java
Optional<String> absent = Optional.empty();

String text = absent.orElseGet(() -> null);
// text == null; Optional does not block a null fallback by itself.
```

Define a **non-null return contract** for the supplier if the caller requires a non-nullable result.

## 8. `orElseThrow`: Requiring a Value at the Appropriate Boundary

Sometimes missing a value is an **error for a specific use case**. For example, a command may require a user ID to exist before proceeding.

In Java 8:

```java
import java.util.Optional;

class RequiredValue {
    static String requireName(Optional<String> name) {
        return name.orElseThrow(
            () -> new IllegalArgumentException(
                "User name is required"
            )
        );
    }
}
```

Calling `orElseThrow(supplier)` requests creating the exception **only when the Optional is empty**. This differs from using `orElse` where an exception object would always be instantiated beforehand.

Since **Java 10**, a **zero-argument** `orElseThrow()` was added:

```java
String value = optional.orElseThrow();
// If empty: throws NoSuchElementException.
```

Do not use no-arg `orElseThrow()` in code that must remain Java 8 compatible.

### Exception or Error Value?

Distinguish between:

- **Expected absence**: return `Optional.empty()`.
- **Caller requires a value**: can use `orElseThrow` at the decision boundary.
- **Multiple business error types**: may need `Result<T,E>` or a sealed/union-style model.
- **Technical I/O errors**: need an exception, retry, timeout, or typed error strategy at the appropriate layer.

`orElseThrow` does not determine which error is business-appropriate; the caller must choose the message and exception type according to the contract.

## 9. `ifPresent`: Performing an Action When a Value Is Present

`ifPresent(Consumer<? super T> action)` takes a **`void`-returning callback**:

```java
import java.util.Optional;

class PrintIfPresent {
    static void demo() {
        Optional<String> email =
            Optional.of("an@example.test");

        email.ifPresent(System.out::println);
        // Prints an@example.test.
    }
}
```

When empty, the callback **does not run**.

```java
Optional<String> absent = Optional.empty();

absent.ifPresent(value -> {
    System.out.println("Will not run");
});
```

Key point: `ifPresent` **does not return an Optional for further composition**. It returns `void`. It is typically suited when the purpose is to **perform an action at a boundary**, such as logging or updating UI.

If you want to **transform data**, prefer `map`:

```java
Optional<Integer> length =
    email.map(String::length);
```

instead of trying to extract a result through a mutable variable outside the lambda:

```java
// Not recommended:
// AtomicReference<Integer> result = new AtomicReference<>();
// email.ifPresent(s -> result.set(s.length()));
```

The second approach introduces unnecessary shared mutable state, is harder to reason about, and offers no benefit over `map`.

## 10. `ifPresentOrElse`: Handling Both Branches (Java 9+)

Since **Java 9**, there is:

```java
optional.ifPresentOrElse(
    value -> use(value),
    () -> onMissing()
);
```

A standalone example:

```java
import java.util.Optional;

class BothBranches {
    static void demo() {
        Optional<String> email = Optional.empty();

        email.ifPresentOrElse(
            value -> System.out.println("Email: " + value),
            () -> System.out.println("No email yet")
        );
    }
}
```

The callbacks are **only invoked for their corresponding branch**, not both:

- Present: runs the `Consumer<T>` in the first parameter.
- Empty: runs the `Runnable` in the second parameter.

This is a good choice when **actions** are needed for both branches. If you want to **produce a value**, `map`/`orElseGet` is usually easier to reason about.

**Be careful:** expressions that **create** the two callbacks are still Java method arguments and are evaluated when calling `ifPresentOrElse`. Only the **execution of the callback body** depends on the branch. Likewise, do not confuse constructing a closure with executing it.

## 11. `map`: Transforming the Value If Present

`map` takes a conversion function `T -> U` and returns `Optional<U>`:

```java
import java.util.Optional;

class Mapping {
    static void demo() {
        Optional<String> name = Optional.of("Java");

        Optional<Integer> length = name.map(String::length);

        System.out.println(length.orElse(0)); // 4
    }
}
```

Meaning:

```text
Optional<T> + (T -> U)
        ↓
Optional<U>
```

If the Optional is empty, the mapper **does not run**:

```java
Optional<String> empty = Optional.empty();

Optional<Integer> length = empty.map(text -> {
    System.out.println("Will not run");
    return text.length();
});

System.out.println(length.isPresent()); // false
```

### `map` with a Mapper Returning Null

One detail to remember: `Optional.map` constructs its result as if calling `ofNullable` on the value returned by the mapper. If the mapper returns `null`, the result is an empty Optional:

```java
Optional<String> present = Optional.of("abc");

Optional<String> mapped = present.map(s -> null);

System.out.println(mapped.isPresent()); // false
```

This is **the specific semantics of Java Optional**, not a universal rule that every Functor structure treats `null` as "absent".

### Mappers Should Be Pure for FP Reasoning

```java
Optional<String> normalized = rawName
    .map(String::trim)
    .map(String::toLowerCase);
```

With `rawName` as `Optional<String>`, `trim` and `toLowerCase` return new values (under the immutable `String` model) without mutating external state.

With locale-dependent methods, lowercasing rules can vary by language; for machine data, an explicit normalization policy is needed, such as `Locale.ROOT` when appropriate:

```java
import java.util.Locale;

Optional<String> normalized = rawName
    .map(String::trim)
    .map(s -> s.toLowerCase(Locale.ROOT));
```

## 12. `map` vs `flatMap`: Avoiding `Optional<Optional<T>>`

Suppose a phone lookup function returns an Optional:

```java
import java.util.Optional;

static Optional<String> findPhone(String userId) {
    if ("u-1".equals(userId)) {
        return Optional.of("0900000000");
    }
    return Optional.empty();
}
```

If we use `map` with a function that already returns an Optional:

```java
Optional<String> userId = Optional.of("u-1");

Optional<Optional<String>> nested =
    userId.map(MyClass::findPhone);
```

Here `MyClass` is a hypothetical class containing the static method `findPhone`. The result has **two layers of Optional**.

Why?

```text
map:
  Optional<A> × (A -> B) -> Optional<B>

If B = Optional<C>:
  Optional<Optional<C>>
```

With `flatMap`, one layer is "flattened":

```java
Optional<String> phone =
    userId.flatMap(MyClass::findPhone);
```

Type:

```text
flatMap:
  Optional<A> × (A -> Optional<B>) -> Optional<B>
```

### Execution Flow of `flatMap`

```mermaid
flowchart TD
    A["Optional<UserId>"] --> B{"Has UserId?"}
    B -->|No| C["Optional.empty"]
    B -->|Yes| D["findPhone(id)"]
    D --> E["Optional<Phone>"]
    C --> F["Resulting Optional<Phone>"]
    E --> F
```

**Simple rule:**

- Use **`map`** when the mapper returns a **plain value `B`**.
- Use **`flatMap`** when the mapper returns **`Optional<B>`**.

### `flatMap` and Null

Unlike `map`, `flatMap` expects the mapper to return a **non-null Optional object**. If the mapper runs and returns `null`, `flatMap` throws `NullPointerException`; it does not convert a null Optional into `empty`.

```java
Optional<String> x = Optional.of("hello");

// Throws NullPointerException:
// x.flatMap(s -> null);
```

If a legacy API returns a nullable value, convert at the boundary:

```java
Optional<String> result = x.flatMap(
    s -> Optional.ofNullable(legacyLookup(s))
);
```

Here `legacyLookup(s)` is a hypothetical method returning `String` or `null`, where the convention `null` genuinely means "absent".

## 13. Composing Multiple Potentially Absent Steps

Suppose we need to extract the email domain from a user, where the user might not exist, the email might not be declared, and the email string might not meet a minimal format.

Let's define simple data types (Java 8):

```java
import java.util.Optional;

final class User {
    private final String id;
    private final String email; // Legacy data may be null.

    User(String id, String email) {
        this.id = id;
        this.email = email;
    }

    String id() {
        return id;
    }

    Optional<String> email() {
        return Optional.ofNullable(email);
    }
}
```

An illustrative repository:

```java
import java.util.Map;
import java.util.Optional;

final class UserRepository {
    private final Map<String, User> users;

    UserRepository(Map<String, User> users) {
        this.users = users;
    }

    Optional<User> findById(String id) {
        return Optional.ofNullable(users.get(id));
    }
}
```

A function converting an email to its domain, returning Optional because parsing may yield no result:

```java
import java.util.Optional;

static Optional<String> domainOf(String email) {
    int at = email.indexOf('@');

    if (at <= 0 || at == email.length() - 1) {
        return Optional.empty();
    }

    return Optional.of(email.substring(at + 1));
}
```

This is only a **minimal check for illustration**, not a full standard-compliant email address parser or validator.

The composition chain:

```java
Optional<String> domain = repository.findById("u-1")
    .flatMap(User::email)
    .flatMap(MyClass::domainOf)
    .map(s -> s.toLowerCase(java.util.Locale.ROOT));
```

`repository` is an initialized `UserRepository`; `MyClass` is a hypothetical class containing `domainOf`. If there is no user, no email, or `domainOf` returns empty, subsequent steps **do not run**.

Reading the flow:

```text
findById(id)              : Optional<User>
flatMap(User::email)      : Optional<String>
flatMap(domainOf)         : Optional<String>
map(normalize)            : Optional<String>
```

This is the practical value of **Monad/flatMap**: chaining data-dependent computations where any step can halt the computation flow due to a **missing value**.

**Limitation:** the final result type only tells whether a domain exists or not. It **does not distinguish** user not found, user missing email, or malformed email. If those reasons must be displayed or recorded separately, use a richer error model.

## 14. `filter`: Keeping or Discarding a Value by Condition

`Optional.filter(Predicate<? super T> predicate)` checks the value if present. If the predicate returns `true`, it keeps the Optional as-is; if `false`, it returns empty.

```java
import java.util.Optional;

class Filtering {
    static void demo() {
        Optional<Integer> quantity = Optional.of(5);

        Optional<Integer> valid =
            quantity.filter(n -> n >= 1 && n <= 10);

        System.out.println(valid.orElse(-1)); // 5

        Optional<Integer> invalid =
            quantity.filter(n -> n > 10);

        System.out.println(invalid.isPresent()); // false
    }
}
```

`filter` does not run the predicate if the Optional is already empty.

```java
Optional<String> empty = Optional.empty();

Optional<String> stillEmpty = empty.filter(s -> {
    System.out.println("Does not run");
    return s.length() >= 3;
});
```

### Ordering Conditions Safely

Because a present Optional **never holds null** internally, methods like `String::length` will not encounter a null supplied by the Optional itself. However, **the value can be empty**, invalid, or have null sub-fields.

```java
Optional<String> nonBlank = raw
    .map(String::trim)
    .filter(s -> !s.isEmpty());
```

Here `raw` is an existing String Optional. If the string contains only whitespace, the trimmed result becomes `""`, and `filter` discards it.

**Important:** `filter` turns "fails condition" into **no value**. If you need to return a message such as "quantity exceeds limit" or "malformed email", using `filter` alone will **lose the reason**. Consider `Result`, `Either`, or a domain error type.

## 15. `or`: Replacing with a Fallback Optional (Java 9+)

Since Java 9, `Optional.or(Supplier<? extends Optional<? extends T>>)` (in conceptual form) allows **keeping the result as an Optional**, while falling back to another source if empty.

```java
import java.util.Optional;

class OptionalAlternative {
    static Optional<String> fromPrimary() {
        return Optional.empty();
    }

    static Optional<String> fromBackup() {
        System.out.println("Reading fallback source");
        return Optional.of("backup");
    }

    static void demo() {
        Optional<String> value = fromPrimary()
            .or(OptionalAlternative::fromBackup);

        System.out.println(value.orElse("N/A")); // backup
    }
}
```

If `fromPrimary()` already has a value, the `fromBackup` supplier **is not called**.

Distinguishing the three methods:

| Method | Fallback input | Result type | When to use |
| --- | --- | --- | --- |
| `orElse(T)` | Already computed `T` | `T` | Simple fallback value |
| `orElseGet(Supplier<T>)` | Function producing `T` | `T` | Compute fallback only when needed |
| `or(Supplier<Optional<T>>)` Java 9+ | Function producing Optional | `Optional<T>` | Switch to a source that may still be absent |

Example where `or` expresses a **fallback chain** well when both primary and backup sources may be absent:

```java
Optional<String> selected = readCache()
    .or(() -> readLocalDatabase())
    .or(() -> readRemoteService());
```

In this snippet, `readCache`, `readLocalDatabase`, and `readRemoteService` are hypothetical functions returning `Optional<String>` under a non-null contract. If they perform I/O, this pipeline is **not pure**; `or` only coordinates **evaluating fallback sources on demand**.

If the supplier of `or` runs and returns `null` instead of an `Optional`, Java throws `NullPointerException`. Do not return `null` in place of `Optional.empty()`.

## 16. `Optional.stream()`: Bridging to Stream (Java 9+)

Since Java 9, `Optional<T>.stream()` creates a Stream with **0 or 1 element**:

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<String> a = Optional.of("Java");
Optional<String> b = Optional.empty();

System.out.println(a.stream().count()); // 1
System.out.println(b.stream().count()); // 0
```

Very useful when a source yields **multiple Optionals** and we only want the present values:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

class StreamOfOptionals {
    static void demo() {
        List<Optional<String>> values = Arrays.asList(
            Optional.of("A"),
            Optional.empty(),
            Optional.of("B")
        );

        List<String> present = values.stream()
            .flatMap(Optional::stream)
            .collect(Collectors.toList());

        System.out.println(present); // [A, B]
    }
}
```

Explanation:

```text
List<Optional<String>>
  -> stream of Optionals
  -> each Optional becomes Stream<String> of 0 or 1 element
  -> flatMap concatenates the small streams
  -> List<String>
```

In **Java 8**, `Optional.stream()` does not exist yet. An alternative:

```java
import java.util.Collections;
import java.util.stream.Collectors;

List<String> present = values.stream()
    .flatMap(opt -> opt
        .map(Collections::singletonList)
        .orElseGet(Collections::emptyList)
        .stream()
    )
    .collect(Collectors.toList());
```

This example uses an intermediate collection for illustration; depending on the problem, one might use:

```java
List<String> present = values.stream()
    .filter(Optional::isPresent)
    .map(Optional::get)
    .collect(Collectors.toList());
```

The second approach is safe **within that specific pipeline** because it filters for present Optionals before calling `get`, though it can easily be misused if refactored or reordered. With Java 9+, `flatMap(Optional::stream)` usually expresses intent more clearly.

**Difference to remember:** `Optional.stream()` does not create a `Stream<Optional<T>>`; it creates a `Stream<T>` with at most one element.

## 17. `OptionalInt`, `OptionalLong`, `OptionalDouble`

Standard Java generics use **reference types**, so `Optional<Integer>` can incur boxing/unboxing for `int` values.

The JDK provides three primitive specializations:

| Type | Contained value | Read method when present | Example |
| --- | --- | --- | --- |
| `OptionalInt` | `int` | `getAsInt()` | Result of `IntStream.max()` |
| `OptionalLong` | `long` | `getAsLong()` | Result of `LongStream.findFirst()` |
| `OptionalDouble` | `double` | `getAsDouble()` | Result of `DoubleStream.average()` |

```java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

class PrimitiveOptionals {
    static void demo() {
        OptionalInt age = OptionalInt.of(21);
        OptionalLong count = OptionalLong.empty();
        OptionalDouble score = OptionalDouble.of(9.5);

        System.out.println(age.getAsInt()); // 21
        System.out.println(count.orElse(0L)); // 0
        System.out.println(score.orElse(0.0)); // 9.5
    }
}
```

These types avoid using `Optional<Integer>` directly in some primitive-processing scenarios.

Stream example:

```java
import java.util.Arrays;
import java.util.OptionalInt;

class MaxScore {
    static void demo() {
        OptionalInt max = Arrays.stream(new int[] {4, 7, 3})
            .max();

        System.out.println(max.orElse(-1)); // 7
    }
}
```

If the array is empty, `max()` returns `OptionalInt.empty()`. There is no need to pick a **sentinel value** like `-1` inside the maximum-finding algorithm itself; the caller decides the policy on absence.

### Limitations of Primitive Variants

`OptionalInt`, `OptionalLong`, and `OptionalDouble` **do not provide the full generic `map`/`flatMap` API like `Optional<T>`**. When complex transformations or results of another reference type are needed, you can:

- Use `IntStream`, `LongStream`, or `DoubleStream` as appropriate.
- Convert to a boxed Optional while being mindful of the cost.
- Write an explicit handling step.

Do not conclude that `OptionalInt` is **always faster** across all workloads; allocation, boxing, JIT, and escape analysis make actual performance context-dependent. Optimize only when a bottleneck is measured.

## 18. `Optional` vs `List`: Zero-or-One and Zero-to-Many Are Two Different Models

In terms of data cardinality, `Optional<T>` describes **0 or 1 value**, whereas `List<T>` describes **0, 1, or many values**, ordered and possibly duplicated.

```text
Optional<User> : find at most one User
List<User>     : find a list of Users
```

Example:

```java
Optional<User> findById(String id);
List<User> findAllByRole(String role);
```

These two signatures are API examples, not implementation code.

### Why `Optional<List<T>>` Often Needs Reconsideration

Suppose a function looks up a user's orders. If **having no orders** is a normal outcome, it can return:

```java
List<Order> orders = findOrdersByUser(userId);
```

and use `Collections.emptyList()` for an empty result.

Returning `Optional<List<Order>>` can create **two empty states**:

```text
Optional.empty()
Optional.of(emptyList())
```

Sometimes both states **have real meaning** — for instance, "query not performed" versus "queried and found no results". But if the domain makes no such distinction, the Optional wrapper makes the API harder to use.

**Selection rule:** use an **empty collection** for "valid query with 0 results", and wrap a collection in Optional only when "the absence of the collection itself" carries independent semantics that must be represented.

## 19. `Optional` vs `Result`: Missing Value Does Not Tell What Error Occurred

This is the most important limitation of `Optional`.

Suppose looking up an order by ID has these possibilities:

1. Order found.
2. Not found.
3. Access forbidden.
4. Storage service unavailable.
5. Malformed ID parameter.

`Optional<Order>` can only express **found / absent**, carrying no information about the remaining failure modes.

In type systems with sum types, this can be modeled as:

```text
Result<Order, LookupError>
  = Ok(Order)
  | Err(NotFound)
  | Err(Forbidden)
  | Err(DatabaseUnavailable)
  | Err(InvalidId)
```

In Java 8, this can be modeled with an interface and dedicated result classes:

```java
interface LookupResult<T> {}

final class Found<T> implements LookupResult<T> {
    final T value;

    Found(T value) {
        this.value = value;
    }
}

final class NotFound<T> implements LookupResult<T> {}

final class Forbidden<T> implements LookupResult<T> {}
```

This is only **part** of an error model, without full constructors, validation, or technical error types. It illustrates that `Optional` cannot distinguish `NotFound` from `Forbidden` on its own.

### Do Not Swallow Technical Errors into Empty

A dangerous anti-pattern:

```java
Optional<User> findUser(String id) {
    try {
        return Optional.ofNullable(database.find(id));
    } catch (Exception ex) {
        return Optional.empty(); // Hides all DB errors as "not found".
    }
}
```

In this illustrative snippet, `database` is a hypothetical dependency.

When the DB is down, the client thinks the user **does not exist**. This can cause wrong business decisions, such as recreating a duplicate user or denying legitimate access.

Better approach:

- Return `Optional.empty()` only when **truly not found according to the contract**.
- Let unexpected errors pass through controlled exception handling, or return a **tagged error type**.
- Convert an error to "absent" only when that is an **explicitly confirmed policy**, not as a shortcut to avoid error handling.

## 20. `Optional` Does Not Mean Valid Data

`Optional.of(value)` only says **value is non-null**; it does not check age, money, email format, or inventory.

```java
Optional<Integer> quantity = Optional.of(-7);
```

This is a **present** Optional, even though a negative quantity may violate business rules.

We can use:

```java
Optional<Integer> valid = quantity
    .filter(n -> n >= 1 && n <= 10);
```

But if the result is empty, we cannot tell whether `quantity` was originally absent or rejected by `filter`. For input data that needs accurate error reporting, use a **validation function returning structured errors**.

Example:

```java
enum QuantityError {
    MISSING,
    NOT_POSITIVE,
    EXCEEDS_LIMIT
}
```

You can combine `Optional` at the **boundary where potentially missing values are read** with another error type for the **rule-checking step**. This aligns with FP thinking: each abstraction carries **only the kind of information** it was designed to represent.

### `Optional.empty` Is Not Boolean `false`

With `Optional<Boolean>`:

```java
Optional<Boolean> granted = Optional.of(false);
Optional<Boolean> unknown = Optional.empty();
```

The three states `true`, `false`, and `empty` can differ. Do not assume `empty` always equals `false` if the authorization policy needs to distinguish **denied** from **unknown**.

If the "unknown" state carries significant business meaning, a dedicated type like `GRANTED`, `DENIED`, `UNKNOWN` may be clearer and prevent confusion with fallback handling.

## 21. Fields, Constructor Parameters, DTOs, and APIs: Should `Optional` Be Used Everywhere?

`Optional` was designed primarily for **return types** of methods where having no result is valid, not to **wrap everything that can be null**.

### Works Well at Return Boundaries

```java
interface UserDirectory {
    Optional<User> findById(String id);
}
```

Callers see the possibility of not finding a user right in the signature.

### Considerations When Used in Fields

```java
final class UserProfile {
    private final Optional<String> nickname;

    UserProfile(Optional<String> nickname) {
        this.nickname = nickname;
    }
}
```

This pattern **compiles and runs**, but raises questions:

- Does this field truly need to be `Optional`, or should it be modeled with a **domain type** having clear invariants?
- Both `nickname == null` and `Optional.empty()` can exist if the constructor does not guard its input.
- Do persistence/serialization frameworks understand `Optional`?
- Is compatibility with JavaBeans/JPA/JSON libraries and project conventions required?
- Does wrapping every field in Optional add boilerplate without adding meaning?

For instance, with JPA and JSON serialization, Optional support **depends on the framework, version, and conversion modules**; do not assume it will be persisted or serialized according to your desired contract.

### Optional Method Parameters Also Require Care

```java
void sendEmail(Optional<String> subject) { ... }
```

At the call site, callers have to write `Optional.of(...)` or `Optional.empty()`; meanwhile, the API must decide what happens if a caller passes a **null Optional reference**. Sometimes an overload, a typed request object, or two clearly named methods are easier to use.

**There is no absolute rule "banning all Optional fields/parameters."** What matters is using it when it **increases state clarity**, without pushing pointless wrap/unwrap steps across multiple layers.

## 22. Identity and Equality: `Optional` Is a Value-Based Class

`Optional` is a **value-based class** according to the JDK documentation. We should treat it by **value** rather than **reference identity**.

Avoid:

```java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();

// Do not rely on:
// a == b
```

Two empty Optionals are considered equivalent by value, but you should not assume Java guarantees returning the **exact same singleton object** in all situations.

Use `equals` when comparing contents:

```java
Optional<String> a = Optional.of("FP");
Optional<String> b = Optional.of("FP");

System.out.println(a.equals(b)); // true

Optional<String> x = Optional.empty();
Optional<String> y = Optional.empty();

System.out.println(x.equals(y)); // true
```

### Avoid Synchronizing on Optional

Identity-sensitive operations such as `==`, `System.identityHashCode`, or using an Optional object as a **monitor for `synchronized`** are incompatible with the value-based design. The JDK documentation warns that identity-sensitive operations on value-based classes can produce unpredictable behavior; some forms may trigger compiler warnings.

```java
// Do not use Optional as a synchronization lock:
// synchronized (optional) { ... }
```

If a lock is needed, use an **explicitly managed lock object**, not a value object representing presence/absence.

### `Optional` Is Not a Default Serializable Type

`java.util.Optional` **does not implement `Serializable`** as a general contract applications should rely on by default. An object containing an Optional field should not be assumed serializable via Java serialization or JSON just because its other fields are. Choose an appropriate DTO model and conversion mechanism.

## 23. Optional and Mutable State: The Wrapper Does Not Freeze the Object

`Optional` does not mutate source data itself, but **the inner value may be mutable**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

class MutableContents {
    static void demo() {
        List<String> names = new ArrayList<>();
        names.add("A");

        Optional<List<String>> optional =
            Optional.of(names);

        names.add("B");

        System.out.println(optional.get()); // [A, B]
    }
}
```

`Optional` holds a **reference to the same List**, not a copy.

That affects pure-function reasoning: if the caller invokes `optional.map(List::size)` at two different times while the list has been mutated, the results can differ even though the Optional reference is the same value.

### When a Snapshot Is Needed

You can explicitly take a copy of the data structure before wrapping:

```java
List<String> snapshot =
    java.util.Collections.unmodifiableList(
        new ArrayList<>(names)
    );

Optional<List<String>> stable =
    Optional.of(snapshot);
```

Yet even an unmodifiable list can hold **mutable** element objects. For deep immutability, model or copy the relevant elements appropriately.

**Optional is a type for expressing absence, not a guarantee of deep immutability or thread safety.**

## 24. `Optional` and Functional Operations: Relation to Functor and Monad

In FP, a **Functor** supports mapping a function `A -> B` over a value in a context `F<A>` to obtain `F<B>`. For Optional:

```text
map : Optional<A> × (A -> B) -> Optional<B>
```

Example:

```java
Optional<Integer> value = Optional.of(5);

Optional<Integer> squared =
    value.map(n -> n * n);
```

For functions of type `A -> Optional<B>`, `flatMap` lets us chain value-dependent steps:

```text
flatMap :
    Optional<A> × (A -> Optional<B>)
    -> Optional<B>
```

This form closely corresponds to Monad's **bind** operation. It avoids `Optional<Optional<B>>`, and an `empty` at any step **propagates** to the final result without repeated `if` branches.

### Conceptual Laws

For pure functions with valid outputs that do not violate Optional's null constraints, we expect properties such as:

**Identity for map:**

\[
map(id, optional) \simeq optional
\]

**Left identity for flatMap:**

\[
flatMap(Optional.of(a), f)\simeq f(a)
\]

**Right identity:**

\[
flatMap(optional, Optional::of)\simeq optional
\]

given **non-null present inputs** and appropriate contract conditions.

Here `≃` denotes **appropriate value/observational equivalence**, not requiring the same object under `==`.

### Practical Limit of `map` When a Callback Returns `null`

Java's Optional has the rule that **`map` converts a null result into empty**. That can cause certain traditional Functor law rewrites to be **non-equivalent** if functions in the composition are allowed to return or accept null arbitrarily.

Example:

```java
import java.util.Optional;
import java.util.function.Function;

class NullAndComposition {
    static void demo() {
        Function<String, String> f = s -> null;
        Function<String, String> g =
            s -> s == null ? "fallback" : s;

        Optional<String> left = Optional.of("A")
            .map(f)
            .map(g);

        Optional<String> right = Optional.of("A")
            .map(f.andThen(g));

        System.out.println(left);  // Optional.empty
        System.out.println(right); // Optional[fallback]
    }
}
```

Why?

- `map(f)` sees `null` and **converts it to empty**, so `g` does not run.
- `f.andThen(g)` is a **standard Java function**: `g` still receives `null` from `f` and returns `"fallback"`, and only then does Optional wrap the result.

Therefore, when applying abstract functional laws to Java Optional, you must **state the domain and assumptions about callbacks**: favor pure functions that never return null and do not expect null inputs. You cannot look only at the generic signature and conclude every law holds across all Java callbacks.

### Type Classes/HKTs Are Not Required to Use Optional

Java lacks native higher-kinded types to write a generic `Monad<F>` over `F<A>` as in Haskell. However, `Optional` already has **concrete `map`/`flatMap`**, which suffices for most problems dealing with potentially absent values. There is no need to build a `Kind<F,A>` layer just to chain a simple `Optional.map()`.

## 25. Optional and Asynchronicity: Do Not Confuse "Absent" with "Not Done Yet"

`Optional<T>` indicates **a result that may be absent at the time we already hold the Optional**. It does **not** represent an in-flight task or a callback waiting for completion.

In Java, it can be combined with `CompletableFuture`:

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> future =
    CompletableFuture.completedFuture(Optional.empty());
```

Reading the type:

```text
CompletableFuture<Optional<T>>
    = an asynchronous task that will complete
      with a result that may or may not have T.
```

Unlike:

```java
Optional<CompletableFuture<String>> maybeFuture =
    Optional.empty();
```

Reading the type:

```text
Optional<CompletableFuture<T>>
    = there may or may not be an asynchronous
      task object to wait on.
```

The two types describe **two different kinds of absence at two different layers**. You cannot swap the wrapper order arbitrarily and preserve meaning.

### Future Exceptions Do Not Become Optional.empty

If a `CompletableFuture` completes exceptionally, the inner `Optional` is **not produced as a successful outcome**. Failures must be handled at the future layer with a dedicated exception/result strategy.

**Relation to side effects:** `Optional.map` runs synchronously when invoked on a present Optional. It does not provide retry, concurrency, timeout, transaction, or task scheduling.

## 26. `Optional` with `Map.get`: Missing Key and Null Value Can Collapse Together

A subtle case:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

class MapLookup {
    static void demo() {
        Map<String, String> map = new HashMap<>();
        map.put("present-null", null);

        Optional<String> a =
            Optional.ofNullable(map.get("missing"));

        Optional<String> b =
            Optional.ofNullable(map.get("present-null"));

        System.out.println(a.isPresent()); // false
        System.out.println(b.isPresent()); // false
    }
}
```

`Map.get(key)` returns `null` when:

- There is no mapping for the key.
- There is a mapping, but the stored value is `null` (for maps that permit null values).

`Optional.ofNullable` **does not distinguish those two cases**. If the business logic needs to distinguish them:

```java
boolean keyExists = map.containsKey("present-null");
String value = map.get("present-null");
```

In that case, build an **appropriate result type** representing `KeyMissing` and `KeyPresent(null)` if both states are truly needed.

**Do not use Optional as a box that "contains `null`".** By standard contract, a present Optional means it holds a **non-null** reference inside.

## 27. Runtime and Cost: `Optional` Does Not Guarantee Speed

An `Optional<T>` can be allocated as a wrapper object at runtime, though the JIT compiler can eliminate allocations in many cases. For high-value computations, API clarity is often worth more than a short manual `null` check.

However:

- Creating millions of Optionals in a hot loop can add overhead if runtime optimizations cannot eliminate it.
- `Optional<Integer>` can introduce boxing when working with `int`.
- Deep chains of `map` and `flatMap` with many lambdas can make debugging harder if overly nested.
- `OptionalInt`/`OptionalLong`/`OptionalDouble` are options to consider for primitives.
- `orElse(expensive())` can waste resources because the **fallback is evaluated eagerly**.
- `Optional` is not a cache/memoization mechanism; it does not store I/O results across calls.

Neither "Optional is always slow" nor "Optional is faster than null" holds universally for every program. If performance is a constraint, **measure the actual workload** with an appropriate benchmark tool and inspect allocations/profiling rather than guessing from wrapper counts.

### Do Not Use Optional to Hide a Large Dataset

An `Optional<List<T>>` can hold a large list, but Optional itself does not make that data lazy or reduce memory usage. The semantics of "no list" should also be questioned as discussed earlier.

## 28. End-to-End Example: Looking Up a User and Building a Display Name

Let's build a self-contained Java 8 example: look up a user from an in-memory store. If found, use their normalized display name; if the name is missing or contains only whitespace, use a fallback **only when needed**.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class Account {
    private final String id;
    private final String displayName;

    Account(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    String id() {
        return id;
    }

    Optional<String> displayName() {
        return Optional.ofNullable(displayName);
    }
}

final class AccountDirectory {
    private final Map<String, Account> accounts;

    AccountDirectory(Map<String, Account> accounts) {
        this.accounts = new HashMap<>(accounts);
    }

    Optional<Account> findById(String id) {
        return Optional.ofNullable(accounts.get(id));
    }
}

public final class OptionalDemo {
    static String fallbackName(String id) {
        return "Guest-" + id;
    }

    static String display(
        AccountDirectory directory,
        String id
    ) {
        return directory.findById(id)
            .flatMap(Account::displayName)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .orElseGet(() -> fallbackName(id));
    }

    public static void main(String[] args) {
        Map<String, Account> data = new HashMap<>();
        data.put("u1", new Account("u1", "  An  "));
        data.put("u2", new Account("u2", "  "));

        AccountDirectory directory =
            new AccountDirectory(data);

        System.out.println(display(directory, "u1"));
        // An

        System.out.println(display(directory, "u2"));
        // Guest-u2

        System.out.println(display(directory, "u3"));
        // Guest-u3
    }
}
```

Analysis:

1. `findById` returns `Optional<Account>` because not every ID has an account.
2. `flatMap(Account::displayName)` extracts `Optional<String>` **without creating nested Optionals**.
3. `map(String::trim)` normalizes the name **if a name exists**.
4. `filter(s -> !s.isEmpty())` treats names that are blank after trimming as unusable.
5. `orElseGet` generates the fallback name only when the account is missing or the name is invalid under the example's rules.

Diagram:

```mermaid
flowchart TD
    A["findById(id)"] --> B{"Has Account?"}
    B -->|No| F["fallbackName(id)"]
    B -->|Yes| C["Account.displayName()"]
    C --> D{"Has String?"}
    D -->|No| F
    D -->|Yes| E["trim and check non-empty"]
    E -->|Empty| F
    E -->|Valid| G["Use normalized name"]
    F --> H["Display name"]
    G --> H
```

**Limitations of this sample model:**

- `AccountDirectory` makes a structural copy of the `Map` upon construction, but the `Account` instances inside are references; the example uses an immutable class to reduce risk.
- This is purely an **in-memory lookup**, with no network/DB errors, access permissions, or data synchronization.
- A real system must validate the `id` input according to its contract, handle DB state, profile view permissions, logging, and technical errors at appropriate boundaries.
- `fallbackName` in this example is pure because it depends only on `id`; if it made an HTTP call to fetch a fallback name, executing it would have side effects.

## 29. Common Design Mistakes

| Misconception or pattern | Problem | How to handle |
| --- | --- | --- |
| `optional.of(nullableValue)` | Throws `NullPointerException` if null | Use `ofNullable` **if null means absence** |
| `return null` from an Optional-returning method | Violates the two-state contract | Return `Optional.empty()` |
| Unchecked `optional.get()` | May throw `NoSuchElementException` | `orElse`, `orElseGet`, `orElseThrow`, `map` |
| `isPresent()` then `get()` everywhere | Reverts to null-check style | Prefer combinators when clearer |
| `orElse(expensive())` | Computes fallback even when unused | `orElseGet(() -> expensive())` |
| `map(x -> findOptional(x))` | Creates `Optional<Optional<T>>` | Use `flatMap` |
| `flatMap(x -> null)` | Throws `NullPointerException` | Mapper must return a non-null Optional |
| Using `filter` to represent all errors | Loses the rejection reason | `Result`/error type |
| Catching every exception into `empty` | Hides DB/I/O or programming bugs | Distinguish not-found from errors |
| `Optional<List<T>>` when empty list suffices | Two ways to represent no data | Return an empty list if appropriate |
| Using Optional in every DTO/field | Can complicate serialization/persistence | Check API/framework contracts |
| Comparing `Optional` with `==` | Relies on unguaranteed identity | Compare with `equals` |
| Treating Optional as deeply immutable | Inner value may be mutable | Immutability/defensive copy |
| Treating Optional as an async result | Has no progress/completion state | Use `CompletableFuture`, `Task`, or matching abstraction |
| Treating `Optional.empty` as `false` | Loses distinction between missing and denied | Use a domain type when needed |
| Treating `Optional.ofNullable` as validation | Does not validate business data | Separate validation |

### An Anti-Pattern in Permission Checking Code

```java
Optional<Boolean> allowed = checkPermission(user);

boolean granted = allowed.orElse(false);
```

This can be an appropriate **fail-closed** policy in some cases; however, it also **merges "could not verify permission" with "verified and denied"**. If you need to write an audit log or report infrastructure failures clearly, distinguish the cases before deciding the response.

There is no one-size-fits-all answer; what matters is that **the policy is stated explicitly**, not accidentally emerging from a default.

## 30. Exercises and Sample Solutions

### Exercise 1. Creating Optional Properly

Given:

```java
String raw = null;
```

Create an Optional without throwing an exception, then determine `isPresent()`.

**Solution:**

```java
Optional<String> value = Optional.ofNullable(raw);
System.out.println(value.isPresent()); // false
```

`Optional.of(raw)` will throw `NullPointerException`.

### Exercise 2. Why Is `get()` Unsafe?

```java
Optional<Integer> value = Optional.empty();
int n = value.get();
```

**Solution:** The `get()` line throws `NoSuchElementException`. You must choose a policy, such as `orElse(0)` if `0` is a valid default, or `orElseThrow` if absence is an error.

### Exercise 3. Does `orElse` Call the Fallback?

```java
Optional<String> value = Optional.of("ready");
String text = value.orElse(expensive());
```

Suppose `expensive()` writes a log. Is a log written?

**Solution:** **Yes**, because Java evaluates the expression `expensive()` before calling `orElse`, even though the Optional already holds `"ready"`.

### Exercise 4. Rewrite to Avoid Eager Fallback

Fix Exercise 3 so `expensive()` is only called when the Optional is empty.

**Solution:**

```java
String text = value.orElseGet(() -> expensive());
```

Or `value.orElseGet(MyClass::expensive)` if a matching method reference applies.

### Exercise 5. What Type Does `map` Return?

```java
Optional<String> word = Optional.of("lambda");
Optional<Integer> size = word.map(String::length);
```

**Solution:** `Optional<Integer>` with value `6`. If `word` is empty, the result is also empty and `String::length` is not called.

### Exercise 6. `map` or `flatMap`?

```java
Optional<String> id = Optional.of("u-1");

Optional<Optional<User>> nested =
    id.map(directory::findById);
```

Given `directory.findById(String)` returns `Optional<User>`. Produce `Optional<User>` directly.

**Solution:**

```java
Optional<User> user =
    id.flatMap(directory::findById);
```

### Exercise 7. Does `filter` Explain the Reason?

```java
Optional<Integer> quantity =
    Optional.of(15).filter(n -> n <= 10);
```

**Solution:** Returns an empty Optional, without retaining the specific information "exceeds limit of 10". If the application needs detailed business errors, use an error type such as `Result<Integer, QuantityError>`.

### Exercise 8. What Happens When `flatMap` Returns Null?

```java
Optional<String> x = Optional.of("abc");
Optional<Integer> y = x.flatMap(s -> null);
```

**Solution:** Throws `NullPointerException` because the `flatMap` mapper must return a **valid Optional**, never `null`.

### Exercise 9. How Many Elements Does `Optional.stream()` Emit?

```java
Optional.of(5).stream().count();
Optional.<Integer>empty().stream().count();
```

**Solution:** `1` and `0`. This API is available from Java 9.

### Exercise 10. Replacing `Optional<List<T>>`

An API looking up a user's order list is always called validly, though sometimes there are no orders. Is `Optional<List<Order>>` needed?

**Solution:** Usually **not needed** if "no orders" simply means an empty list result. Returning an empty `List<Order>` is clearer. Only add Optional when "having no list" is an independent business state.

### Exercise 11. Not Found vs DB Error

A repository returns `Optional.empty()` both when an ID does not exist and when the DB connection fails. Is this a good design?

**Solution:** No, if callers need to distinguish the two situations. DB errors should not be disguised as "not found". Use exceptions or structured error types at the infrastructure boundary; Optional only expresses expected absence.

### Exercise 12. Comparing Optional Values

```java
Optional<String> a = Optional.of("A");
Optional<String> b = Optional.of("A");
```

Should you use `a == b` or `a.equals(b)`?

**Solution:** Use `a.equals(b)` to compare **values**. Optional is value-based; do not rely on reference identity.

### Exercise 13. When Optional Cannot Solve Three States

A profile-edit form can: **omit the nickname field**, **send a request to clear the nickname**, or **send a new nickname**. Should only `Optional<String>` be used?

**Solution:** Insufficient if the three intents must be distinguished. `Optional.empty()` only says "no value", without separating "keep unchanged" from "clear". There should be an explicit operation type, such as `Unchanged`, `Clear`, `SetName(value)`, or a DTO carrying separate presence information.

### Exercise 14. Distinguishing the Two Nestings of Optional and Future

```java
CompletableFuture<Optional<User>> a;
Optional<CompletableFuture<User>> b;
```

**Solution:** `a` represents an asynchronous task that will yield a result where the user may be absent; `b` states right now whether an asynchronous task object exists or not. The two types are not interchangeable.

## 31. Checklist for Using Optional in Java Design

1. **Is absence a valid outcome?** If not, should an error be reported instead of `Optional.empty()`?
2. **Is the Optional return value always non-null?** If code can return null, the contract is broken.
3. **Creating from a nullable API?** `ofNullable` is only appropriate if null genuinely means "absent".
4. **Overusing `get()`?** Choose an extraction mechanism that clarifies the absence policy.
5. **Is the fallback expensive or side-effecting?** Use `orElseGet` or `or` to evaluate only when needed.
6. **Does the mapper return a plain value or an Optional?** Plain value uses `map`; Optional uses `flatMap`.
7. **Can the mapper return null?** `map` converts it to empty; `flatMap` requires a non-null Optional.
8. **Does `filter` hide business errors?** If rejection reasons are needed, use `Result`/an error type.
9. **Using the right Java version?** `or`/`stream` Java 9, no-arg `orElseThrow` Java 10, `isEmpty` Java 11.
10. **Wrapping a collection unnecessarily?** Return an empty collection when absence adds no extra meaning.
11. **More than two states needed?** Use a domain type instead of overloading `empty`.
12. **Do fields/DTOs/frameworks support Optional?** Check persistence/serialization instead of assuming.
13. **Relying on Optional identity?** Avoid `==` and synchronization; compare via `equals`.
14. **Is the inner object immutable?** Optional does not freeze objects automatically.
15. **Are callbacks pure?** `map`/`flatMap` do not prevent I/O, mutation, or exceptions.
16. **Handling async work?** Optional does not replace `CompletableFuture` or task abstractions.
17. **Distinguishing DB/API errors from not found?** Do not mask broken infrastructure with `empty`.
18. **All branches tested?** Present, empty, boundary null, failing mapper, uninvoked supplier, and valid fallback.
19. **Is the composition chain readable?** If `flatMap` gets too long or involves multiple error types, extract clearly named functions.
20. **Need performance measurements?** Do not optimize by guesswork; evaluate primitive Optionals and allocation costs on hot paths.

**Conclusion:** `Optional<T>` is a clear way to declare that a computation or lookup **may not produce a value**. The three factories `empty`, `of`, and `ofNullable` model the starting point; `map`, `flatMap`, and `filter` enable composing data processing; `orElse`, `orElseGet`, `orElseThrow`, and branching APIs let callers decide the policy on absence. However, `Optional` does not record **failure reasons**, does not validate business rules, does not make data deeply immutable, and does not solve I/O or asynchronicity on its own. When kept within those boundaries, it is a pragmatic tool for bringing the mindset of **"absence as a type-level possibility"** into Java without needing a complex FP framework.
