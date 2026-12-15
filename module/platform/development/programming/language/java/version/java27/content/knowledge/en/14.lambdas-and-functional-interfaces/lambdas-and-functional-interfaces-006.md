# `Optional` in Designing Potentially Absent Results — Java 27

In many Java applications, a lookup method may either **find** or **fail to find** data. Examples include finding a customer by ID, looking up an optional setting, reading a user's secondary email, or finding the first element matching a condition. If `null` is returned to represent "no result", callers easily forget to check for it and encounter `NullPointerException`.

`java.util.Optional<T>` expresses potential absence directly in the **return type**:

```java
Optional<User> findUserById(String id);
```

Looking at the signature, callers immediately know they cannot assume a `User` is always present. They must explicitly decide how to handle both cases: present and absent.

This lesson belongs to the **Lambdas and Functional Interfaces** chapter, focusing on designing APIs with `Optional` and combining `Function`, `Predicate`, `Consumer`, `Supplier`, lambdas, method references, and Streams. All core APIs used here are standard features supported in **Java SE 27**; this lesson does not require enabling preview features.

## 1. The `Optional` model: holding one value or no value

`Optional<T>` is a *container* holding at most **one** value of reference type `T`, and a present value is **never `null`**.

```java
import java.util.Optional;

Optional<String> found = Optional.of("Java");
Optional<String> missing = Optional.empty();

System.out.println(found.isPresent());  // true
System.out.println(missing.isPresent()); // false
```

You can visualize it as:

```text
Optional<String>
├── Present: "Java"
└── Absent: contains no value
```

`Optional.empty()` is **not** an `Optional` "containing `null`". The two core states are containing a non-`null` value or being absent.

This is a **deliberate way to represent absence** in method return values, not a mechanism that prevents every `null` error in a program. A call returning `Optional` can still throw exceptions, and a reference variable typed `Optional<T>` can still legally be assigned `null` in the language if a developer violates the API convention.

### 1.1. Distinguishing "not found", "invalid", and "failed"

These situations do not necessarily share the same semantics:

| Situation | Typical representation | Example |
| --- | --- | --- |
| Having no result is **normal** | `Optional.empty()` | Looking up a nonexistent customer ID |
| Input violates a precondition | Reject via validation or an appropriate exception | Parameter `id` is `null` when prohibited by contract |
| Operation cannot complete due to failure | Exception or error-carrying result type | Database connection lost, query timed out |
| Valid result exists | `Optional.of(value)` | Customer found |

If the database fails, **do not silently swallow the error and return `Optional.empty()`**: doing so misleads the caller into thinking the lookup succeeded with no matching data.

Similarly, `Optional.empty()` carries no explanation of why the value is absent. If the domain must distinguish "does not exist", "unauthorized", "locked", and "deleted", an explicit result type (for example, a state model using `sealed interface` and `record`) or a purposeful exception may fit better.

### 1.2. Return an `Optional`, never return a `null` `Optional`

Right:

```java
static Optional<String> findNickname(boolean exists) {
    return exists ? Optional.of("Lan") : Optional.empty();
}
```

Contract design bug:

```java
// Avoid:
// static Optional<String> findNickname(boolean exists) {
//     return exists ? Optional.of("Lan") : null;
// }
```

If a method promises to return `Optional<T>`, it must always return **a non-`null` `Optional` instance**, even when no value is present. Returning `null` defeats the abstraction: callers would have to check both `optional == null` *and* `optional.isEmpty()`.

## 2. Three ways to create `Optional`: `of`, `ofNullable`, `empty`

| Factory method | Meaning | When input is `null` |
| --- | --- | --- |
| `Optional.of(value)` | Asserts a valid value is definitely present | Throws `NullPointerException` |
| `Optional.ofNullable(value)` | Converts a potentially `null` reference into `Optional` | Returns `Optional.empty()` |
| `Optional.empty()` | Explicitly represents absence | Takes no arguments |

```java
import java.util.Optional;

Optional<String> a = Optional.of("Java");
Optional<String> b = Optional.ofNullable("Java");
Optional<String> c = Optional.ofNullable(null);
Optional<String> d = Optional.empty();

System.out.println(a.isPresent()); // true
System.out.println(b.isPresent()); // true
System.out.println(c.isEmpty());   // true
System.out.println(d.isEmpty());   // true
```

### 2.1. Use `of` when `null` is a caller bug

```java
static Optional<String> wrapRequiredCode(String code) {
    return Optional.of(code);
}
```

If `code == null`, `Optional.of(code)` throws immediately. This is appropriate only when `null` is **disallowed** by the API contract.

### 2.2. Use `ofNullable` when adapting `null`-returning APIs

Suppose a repository or existing API returns a potentially `null` reference:

```java
static Optional<String> lookup(
        java.util.Map<String, String> source, String key) {

    return Optional.ofNullable(source.get(key));
}
```

This wraps absence at the **API boundary**. Note that with `Map.get`, a `null` return value can mean either **key not present** or **key mapped to `null`**. When the domain must tell those apart, use `containsKey` or design a clearer result type rather than collapsing both into `Optional.empty()`.

### 2.3. Do not compare identity against `Optional.empty()`

`Optional` is a *value-based class*. Do not write:

```java
// Wrong in principle:
// boolean missing = optional == Optional.empty();
```

The API **does not guarantee** that every call to `Optional.empty()` returns the same instance. Use:

```java
boolean missing = optional.isEmpty();
boolean found = optional.isPresent();
```

Two `Optional` objects containing equal values compare equal via `equals`; two empty Optionals also compare equal. Do not synchronize on an `Optional` with `synchronized(optional)` because value-based instances are not intended for identity-sensitive operations.

## 3. Methods returning `Optional`: designing clear contracts

Suppose you want to look up a user by ID:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record User(String id, String displayName) {}

final class UserDirectory {
    private final Map<String, User> users;

    UserDirectory(Map<String, User> users) {
        this.users = Map.copyOf(users);
    }

    Optional<User> findById(String id) {
        Objects.requireNonNull(id, "id");
        return Optional.ofNullable(users.get(id));
    }
}
```

Caller:

```java
UserDirectory directory = new UserDirectory(
        Map.of("u1", new User("u1", "Lan"))
);

Optional<User> found = directory.findById("u1");
Optional<User> missing = directory.findById("u2");

System.out.println(found.map(User::displayName).orElse("(none)"));
// Lan
System.out.println(missing.map(User::displayName).orElse("(none)"));
// (none)
```

This design separates two responsibilities:

- **Provider**: searches for the data; if no valid entry exists, returns `Optional.empty()`.
- **Consumer**: decides whether to use a default, look elsewhere, skip, log, or throw an exception if the domain requires it.

This is especially helpful in library APIs because different callers can handle "not found" differently.

### 3.1. Method names should indicate potential absence

Names like `findById`, `lookup`, or `findFirst` naturally hint that a result might be absent. However, **the return type is the compiler-checked contract**. Do not rely on naming alone.

Distinguishing two APIs that can coexist:

```java
Optional<User> findById(String id);

User requireById(String id); // Throws an exception when not found.
```

A `find...` API fits when absence is an expected possibility; a `require...` API fits when the caller asserts the data must exist. Exception behavior should be documented on the method.

## 4. Reading values: `orElse`, `orElseGet`, `orElseThrow`

`Optional` does not force callers into a single extraction style. Multiple methods serve distinct purposes.

| Method | When present | When empty | Best fit |
| --- | --- | --- | --- |
| `orElse(defaultValue)` | Returns present value | Returns default value | Default is already computed and cheap |
| `orElseGet(supplier)` | Returns present value | **Calls supplier** to produce default | Fallback is expensive or has side effects |
| `orElseThrow()` | Returns present value | Throws `NoSuchElementException` | Asserts presence is required, no custom message needed |
| `orElseThrow(exceptionSupplier)` | Returns present value | Creates and throws matching exception | Designing domain-specific errors |
| `get()` | Returns present value | Throws `NoSuchElementException` | Exists, though `orElseThrow()` is usually preferred |

Example:

```java
Optional<String> nickname = Optional.empty();

String label = nickname.orElse("(unnamed)");
String generated = nickname.orElseGet(() -> "Guest-" + 1001);

System.out.println(label);     // (unnamed)
System.out.println(generated); // Guest-1001
```

### 4.1. Key difference: `orElse` evaluates its argument eagerly

In Java, **method arguments are evaluated before the method itself is invoked**.

```java
static String loadFallback() {
    System.out.println("Loading fallback option");
    return "fallback";
}

static void example() {
    Optional<String> value = Optional.of("primary");

    String a = value.orElse(loadFallback());
    System.out.println(a);
}
```

Output:

```text
Loading fallback option
primary
```

Even though `Optional` already holds `"primary"`, `loadFallback()` **still executes** to compute the argument passed to `orElse`. Its return value is then discarded.

Replace with `orElseGet`:

```java
Optional<String> value = Optional.of("primary");

String b = value.orElseGet(() -> loadFallback());
System.out.println(b); // primary; loadFallback() does not run
```

With `orElseGet`, a `Supplier<T>` is passed in; Java executes the supplier to create the fallback only when the `Optional` is **empty**.

**Rule of thumb:** `orElse("none")` for constants or already-computed values; `orElseGet(this::lookupDefault)` for expensive fallback logic, queries, or side-effecting calls.

### 4.2. `orElseThrow` expresses a mandatory data requirement

```java
User user = directory.findById("u1")
        .orElseThrow(() ->
                new IllegalArgumentException("User not found: u1"));
```

The exception supplier runs only when the `Optional` is empty. The advantage of `orElseThrow(...)` over `get()` is that the code states explicitly **which exception** fits the domain.

`get()` has not been removed in Java 27, though Javadoc recommends `orElseThrow()` when you want to retrieve a value or throw `NoSuchElementException`. Both throw when empty; **never call either unconditionally** merely assuming "there is usually a value".

## 5. `map`: transforming a value if present

`map(Function<? super T, ? extends U>)` accepts a `Function`; when the `Optional` holds a value, it invokes the mapper and returns `Optional<U>`. When empty, the mapper **is not invoked**.

```java
Optional<String> name = Optional.of("Lan");

Optional<Integer> length = name.map(String::length);

System.out.println(length.orElse(0)); // 3
```

Example with method references:

```java
Optional<User> maybeUser = directory.findById("u1");

String label = maybeUser
        .map(User::displayName)
        .map(String::strip)
        .orElse("(unknown)");
```

If there is no `User`, both `map` steps are skipped and `label` receives the default value.

### 5.1. `map` turns a `null` mapper result into an empty `Optional`

A noteworthy Javadoc behavior:

```java
record Contact(String email) {}

Optional<Contact> contact =
        Optional.of(new Contact(null));

Optional<String> email = contact.map(Contact::email);

System.out.println(email.isEmpty()); // true
```

When the mapper returns `null`, `Optional.map` behaves like wrapping the result with `Optional.ofNullable`. This is convenient at boundaries with legacy data that have nullable fields, though it does not mean code should deliberately return `null`. If `null` signifies an **error**, check and report it explicitly rather than silently turning a failure into absence.

### 5.2. `map` differs from `Stream.map` in execution timing

`Optional.map` **invokes the mapper immediately** when called if the `Optional` has a value. It does not build a lazy pipeline waiting for a terminal operation like most Stream transformations.

```java
Optional<String> value = Optional.of("ok");

Optional<String> transformed = value.map(text -> {
    System.out.println("map running");
    return text.toUpperCase();
});
// "map running" has already been printed here.
```

Therefore, avoid putting mandatory side effects inside a `map`/`filter` chain: if the value is absent or filtered out, later steps do not run. When an independent business action is needed, write it as a separate statement.

## 6. `filter`: keeping the value when a predicate holds

`filter(Predicate<? super T>)` keeps the present value if the predicate returns `true`; otherwise it returns an empty `Optional`.

```java
Optional<String> raw = Optional.of("  java  ");

Optional<String> normalized = raw
        .map(String::strip)
        .filter(text -> !text.isBlank());

System.out.println(normalized.orElse("(empty)")); // java
```

If the initial `Optional` is empty, the predicate does not run. If a value exists but the predicate returns `false`, the result is also empty.

**Design implication:** after calling `filter`, an empty `Optional` can mean either "there was no input value" **or** "the input value failed the condition". If the application must tell these two reasons apart, do not collapse them into the same `Optional.empty()`.

Example using `Predicate.not` in current Java:

```java
import java.util.function.Predicate;

Optional<String> nonBlank = raw
        .map(String::strip)
        .filter(Predicate.not(String::isBlank));
```

`Predicate.not` helps express negated conditions with method references, though explicit lambdas are completely valid too.

## 7. `flatMap`: when the transformation already returns `Optional`

Suppose a user has a group ID, and looking up the group might not find one. Both lookups have optional results:

```java
record User(String id, String groupId) {}
record Group(String id, String label) {}

Optional<User> findUser(String id) { /* ... */ }
Optional<Group> findGroup(String id) { /* ... */ }
```

If you use `map` with a function that already returns `Optional`, the result becomes nested:

```java
Optional<Optional<Group>> nested =
        findUser("u1").map(user -> findGroup(user.groupId()));
```

Normally you do not want a two-layer `Optional` like this. Replace with `flatMap`:

```java
Optional<Group> group =
        findUser("u1").flatMap(user -> findGroup(user.groupId()));
```

Rule of thumb:

- Use **`map`** when the function is `T -> U`.
- Use **`flatMap`** when the function is `T -> Optional<U>`.

If the input `Optional` is empty, the mapper does not run. If present, `flatMap` returns the `Optional` returned by the mapper directly, **without wrapping another layer**.

### 7.1. `map` and `flatMap` handle `null` differently

```java
Optional<String> text = Optional.of("abc");

Optional<String> a = text.map(s -> null); // Optional.empty()

// The next line throws NullPointerException if executed:
// Optional<String> b = text.flatMap(s -> null);
```

A `flatMap` mapper must return a **non-`null` `Optional`**; if a result is absent, return `Optional.empty()`.

This is a critical invariant when chaining multiple repositories or services. Every method declared to return `Optional<T>` must uphold that contract.

### 7.2. Nested conditional chains become clearer with `Optional`

```java
static Optional<String> normalizedEmail(Optional<User> user) {
    return user
            .map(User::email)
            .map(String::strip)
            .filter(email -> !email.isEmpty());
}
```

The snippet above assumes `User.email()` returns a potentially `null` `String`. If `email()` instead returns `Optional<String>`, change `map(User::email)` to `flatMap(User::email)` to avoid `Optional<Optional<String>>`.

Do not pile up layers of `Optional` just to avoid clear data modeling: if the domain has an "email not provided" state, consider representing that cleanly in your model before implementing.

## 8. `or`: fallback that still returns `Optional`

Sometimes the primary data source has no result and you want to try a fallback source **without immediately unwrapping `Optional` into a raw value**.

```java
Optional<String> fromCache = Optional.empty();

Optional<String> result = fromCache
        .or(() -> Optional.of("value from fallback config"));

System.out.println(result.orElse("not found"));
// value from fallback config
```

`or(Supplier<Optional<T>>)` executes the supplier only when the original `Optional` is empty. The supplier must return a non-`null` `Optional`.

Comparison:

| Method | Return type | Supplier return type |
| --- | --- | --- |
| `orElse(value)` | `T` | No supplier used |
| `orElseGet(() -> value)` | `T` | A value of type `T` |
| `or(() -> Optional.of(value))` | `Optional<T>` | An `Optional<T>` |

Chained sources example:

```java
Optional<String> title = findLocalTitle()
        .or(() -> findGlobalTitle())
        .or(() -> Optional.of("Default"));
```

All `find...` methods here are assumed to return `Optional`; only the fallback sources actually needed are invoked. This preserves the ability to **continue chaining transformations** because the result remains `Optional<String>`.

## 9. `ifPresent` and `ifPresentOrElse`: branching with `Consumer`/`Runnable`

When the goal is not to produce a return value, but to **perform an action**, `ifPresent` and `ifPresentOrElse` are often readable.

```java
Optional<String> email = Optional.of("lan@example.com");

email.ifPresent(address ->
        System.out.println("Sending notification to " + address));
```

The parameter of `ifPresent` is `Consumer<T>`: it receives the value, executes an action, and returns `void`.

```java
Optional<String> name = Optional.empty();

name.ifPresentOrElse(
        value -> System.out.println("Name: " + value),
        () -> System.out.println("No name yet")
);
```

`ifPresentOrElse` accepts:

- `Consumer<T>` for the present case.
- `Runnable` for the empty case (takes no arguments, returns `void`).

Only one of the two actions executes.

**Side-effect note:** sending emails, updating state, or logging inside `ifPresent` runs only when a value is present. If an audit action **must always execute**, write it as an explicit statement outside the `Optional`-dependent branch.

### 9.1. Do not try to capture a return value from `ifPresent`

```java
// Does not compile: ifPresent returns void, not String.
// String result = email.ifPresent(e -> e.toUpperCase());
```

If you need a `String` value, use `map` and `orElse`/`orElseGet`. If both branches involve complex control flow, an ordinary `if/else` statement can also be easier to maintain.

## 10. Combining `Optional` with `Stream`

`Optional.stream()` returns a `Stream<T>`:

- Present: a sequential stream containing **one element**.
- Empty: a stream containing **zero elements**.

This is the modern way to discard missing lookup results without calling `get()`:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> names = List.of(
        Optional.of("Lan"),
        Optional.empty(),
        Optional.of("Minh")
);

List<String> presentNames = names.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(presentNames); // [Lan, Minh]
```

Method chain:

1. `names.stream()` creates a stream of three Optionals.
2. `Optional::stream` turns each Optional into a 0- or 1-element stream.
3. `flatMap` flattens the substreams into a single stream of present values.
4. `toList()` collects the values into a list.

### 10.1. Stream search operations commonly return `Optional`

```java
import java.util.List;
import java.util.Optional;

List<String> tags = List.of("java", "jdk", "optional");

Optional<String> firstLongTag = tags.stream()
        .filter(tag -> tag.length() > 5)
        .findFirst();

System.out.println(firstLongTag.orElse("none"));
// optional
```

`findFirst()` returns `Optional` because no matching element might exist. For streams that may execute in parallel, `findAny()` may return any matching element; do not assume it always returns the first one.

`Stream` and `Optional` serve different roles:

- `Stream<T>` represents a sequence of zero or more elements with aggregate operations that are generally lazy.
- `Optional<T>` represents presence or absence of **a single value**; `Optional`'s `map`/`flatMap` execute eagerly when called rather than deferring the whole pipeline until a terminal operation.

### 10.2. `Optional<List<T>>` vs. an empty `List<T>` are not the same

Clarify the domain meaning:

```java
List<String> tasks = List.of(); // A known list that currently happens to be empty.
```

For an API that "fetches all tasks" in normal operation, returning an empty list is usually clearer than returning `Optional.empty()`.

Occasionally, however, you need to distinguish:

- **No data available yet**: no snapshot exists to read.
- **Data available**: the snapshot currently contains 0, 1, or more records.

When both states differ in business meaning, `Optional<List<T>>` can make sense. Do not use it merely to feel "safer" when emptiness is already fully expressed by `List.of()`.

## 11. Primitive `Optional` types: `OptionalInt`, `OptionalLong`, `OptionalDouble`

Java provides specialized classes:

| Type | Present value | Required retrieval | Stream |
| --- | --- | --- | --- |
| `OptionalInt` | `OptionalInt.of(27)` | `getAsInt()` or `orElseThrow()` | `IntStream` |
| `OptionalLong` | `OptionalLong.of(100L)` | `getAsLong()` or `orElseThrow()` | `LongStream` |
| `OptionalDouble` | `OptionalDouble.of(3.14)` | `getAsDouble()` or `orElseThrow()` | `DoubleStream` |

These classes avoid boxing primitives into `Integer`, `Long`, or `Double` just to store them in an `Optional`.

```java
import java.util.OptionalInt;

static OptionalInt findAge(boolean known) {
    return known ? OptionalInt.of(27) : OptionalInt.empty();
}

System.out.println(findAge(true).orElse(-1));  // 27
System.out.println(findAge(false).orElse(-1)); // -1
```

Specialized classes **do not have the exact same set of methods** as `Optional<T>`; for example, `OptionalInt` does not provide general `map`/`flatMap` methods like `Optional<T>`. Check the exact API when transformations are needed.

With results from primitive streams:

```java
OptionalInt minimum = java.util.stream.IntStream
        .of(4, 8, 2)
        .min();

System.out.println(minimum.orElseThrow()); // 2
```

**Do not use sentinel values** like `-1` if `-1` could be a valid value and callers must distinguish absence. `OptionalInt.empty()` expresses no-result clearly.

## 12. API design: when should and shouldn't you use `Optional`?

The Java SE 27 Javadoc explicitly states that `Optional` is **primarily intended for use as a method return type** where there is a clear need to represent "no result" and using `null` is likely to cause errors. This is an important API guideline, not a rule that every nullable value must be wrapped.

### 12.1. Places where it usually fits well

- Methods like `findById`, `findFirstMatching`, `lookupConfig` where not finding a result is normal.
- **Computed properties from methods** that might be absent, such as `Optional<String> findPreferredEmail()`.
- Multi-step transformation chains that depend on the preceding step finding a value.
- Boundaries between APIs that may return `null` and newer code that prefers explicit absence representation.

### 12.2. Places where it should not be used by default

**Method parameters:** Instead of:

```java
// Often awkward to call and less clear:
// void sendNotice(String message, Optional<String> title);
```

Consider overloads, distinct requirement types, or a nullable parameter **with a clearly documented contract** at appropriate internal boundaries. For inputs with many optional fields, a validated request object or explicit state model is usually better than forcing every caller to write `Optional.of(...)`.

**Entity/DTO fields:** `Optional` is not a default tool for every field. Consider compatibility with serializers, persistence frameworks, and schemas. `java.util.Optional` does not implement `Serializable`. For JSON API DTOs or persistent entities, model nullability according to your framework and system contract rather than automatically declaring every field as `Optional<T>`.

**Collections:** If the result is "a list that might contain zero elements", returning an empty `List<T>` is usually better than `Optional<List<T>>`.

**Errors:** `Optional.empty()` holds no error details. Do not turn timeouts, connection errors, missing permissions, or malformed data into "no data" without an explicit design decision.

**Always-present values:** Do not wrap in `Optional` as decoration. If a method always returns a value and cannot be absent, return `T` and enforce invariants via validation.

### 12.3. A decision table

| Return requirement | Design to consider | Rationale |
| --- | --- | --- |
| Find one record, possibly not found | `Optional<Record>` | Absence is a valid outcome |
| Find all matching records | `List<Record>`, possibly empty | No separate missing-result state needed |
| Compute a value that always exists | `T` | No `Optional` wrapper needed |
| Compute min/max on a possibly empty numeric set | `OptionalInt`/`OptionalLong`/`OptionalDouble` or matching `Optional<T>` | Avoids ambiguous sentinel values |
| Return data or an error with a specific reason | Result type with explicit states, or exception | `Optional` has no error branch |
| Input with multiple independent options | Request object, overloads, or separate models | Avoids awkward `Optional<T>` parameter lists |
| Entity/DTO used for persistence/serialization | Model per schema and framework | `Optional` does not automatically solve mapping |
| Output is an optional string | `Optional<String>`, while deciding clearly whether `""` counts as absent | `""`, whitespace-only, and absent can be distinct states |

## 13. Complete program: looking up users and optional emails

The following example compiles with JDK 27 without preview features. It demonstrates:

- `Optional<User>` in a lookup API.
- A potentially `null` `email` attribute in the internal model; the lookup method converts it into `Optional<String>`.
- `map`, `filter`, `orElse`, `orElseGet`, `orElseThrow`, `ifPresentOrElse`.
- `Optional.stream()` in a pipeline.

Create `OptionalDesignDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class OptionalDesignDemo {

    record User(String id, String displayName, String email) {
        User {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(displayName, "displayName");
            // email is intentionally allowed to be null in the internal model.
        }
    }

    static final class UserRepository {
        private final Map<String, User> users = Map.of(
                "u1", new User("u1", "Lan", "lan@example.com"),
                "u2", new User("u2", "Minh", null)
        );

        Optional<User> findById(String id) {
            Objects.requireNonNull(id, "id");
            return Optional.ofNullable(users.get(id));
        }

        Optional<String> findEmail(String id) {
            return findById(id)
                    .map(User::email)
                    .map(String::strip)
                    .filter(email -> !email.isBlank());
        }

        String displayNameOrDefault(String id) {
            return findById(id)
                    .map(User::displayName)
                    .orElse("(not found)");
        }

        String contactOrFallback(String id) {
            return findEmail(id).orElseGet(() -> "Contact support");
        }

        User requireUser(String id) {
            return findById(id).orElseThrow(
                    () -> new IllegalArgumentException("Missing user: " + id)
            );
        }
    }

    public static void main(String[] args) {
        var repository = new UserRepository();

        System.out.println(repository.displayNameOrDefault("u1"));
        System.out.println(repository.displayNameOrDefault("u3"));

        System.out.println(repository.contactOrFallback("u1"));
        System.out.println(repository.contactOrFallback("u2"));

        repository.findEmail("u1").ifPresentOrElse(
                email -> System.out.println("Has email: " + email),
                () -> System.out.println("No email")
        );

        List<String> emails = List.of("u1", "u2", "u3")
                .stream()
                .map(repository::findEmail)
                .flatMap(Optional::stream)
                .toList();

        System.out.println(emails);
        System.out.println(repository.requireUser("u1").id());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 OptionalDesignDemo.java
java OptionalDesignDemo
```

Output:

```text
Lan
(not found)
lan@example.com
Contact support
Has email: lan@example.com
[lan@example.com]
u1
```

Analysis:

1. ID `u1` exists: `findById("u1")` returns a populated `Optional<User>`.
2. ID `u3` does not exist: returns `Optional.empty()`, then `orElse` selects the default label.
3. `u1`'s email has a value; the `map`/`filter` chain keeps it.
4. `u2` exists but `email == null`: `map(User::email)` returns an empty `Optional`; the fallback is computed only when needed.
5. `ifPresentOrElse` chooses the corresponding action rather than producing a `String` expression.
6. The stream retains only present emails; it keeps neither empty Optionals nor `null` strings.
7. `requireUser` turns the business requirement "user must exist" into a descriptive exception if lookup fails.

**Intentional limitation:** `findEmail("u2")` and `findEmail("u3")` both return an empty `Optional`, even though the causes differ ("user exists without email" vs. "user does not exist"). In a real system, if callers **need to distinguish** those two states, design a dedicated result type or let callers perform the two-step lookup explicitly. Never guess the cause from `Optional.empty()`.

## 14. Testing `Optional` contracts

For a method returning `Optional<T>`, cases to consider include:

1. **Data present:** contains the exact expected value.
2. **Data absent:** returns an empty `Optional`, never `null`.
3. **Invalid input:** performs validation or fails according to contract.
4. **Infrastructure failure:** is not accidentally hidden as an empty result.
5. **Transformation chains:** do `map`, `filter`, and `flatMap` behave properly when empty and when present?
6. **Fallbacks:** verify expensive suppliers execute only when a value is actually absent.
7. **Business state alignment:** if multiple reasons cause an empty result, is merging them truly acceptable?

Simple inline check example in Java:

```java
Optional<String> found = Optional.of("Java");
Optional<String> missing = Optional.empty();

assert found.map(String::length).orElse(-1) == 4;
assert missing.map(String::length).isEmpty();
assert missing.orElseGet(() -> "backup").equals("backup");
```

**Note:** Java `assert` statements execute only when assertions are enabled (for example, running `java -ea ...`), so the lines above are brief illustrations. In formal tests, use your project's test framework or checks that execute regardless of `-ea`.

## 15. Common mistakes to avoid

| Usage | Why it is problematic | Better alternative |
| --- | --- | --- |
| Method returning `Optional<T>` occasionally does `return null` | Breaks the absence contract | Return `Optional.empty()` |
| `Optional.of(nullableValue)` when unsure if non-null | May throw `NullPointerException` | Use `ofNullable` if `null` truly means absent |
| Calling `optional.get()` without ensuring presence | Throws `NoSuchElementException` | Use `orElse`, `orElseGet`, or `orElseThrow` clearly |
| `orElse(expensiveFallback())` | Fallback runs even when a value is present | Use `orElseGet(() -> expensiveFallback())` |
| `map(x -> optionalReturningMethod(x))` | Produces `Optional<Optional<U>>` | Use `flatMap` |
| `flatMap(x -> null)` | Mapper violates contract, causing `NullPointerException` | Return a non-`null` `Optional` |
| `optional == Optional.empty()` | Relies on unguaranteed object identity | Use `optional.isEmpty()` |
| `synchronized(optional)` | Value-based class is not meant for identity locking | Use an appropriate dedicated lock object |
| Using `Optional` to mask all exceptions | Loses error information and misleads callers | Distinguish absence from failure |
| `Optional<List<T>>` for every possibly empty list | Adds an unnecessary state | Return `List.of()` when emptiness suffices |
| Using `Optional` as fields/parameters everywhere | Increases complexity; may clash with frameworks | Prefer return types; evaluate specific APIs |
| Assuming `ifPresent` can return a value | `ifPresent` returns `void` | Use `map`, `orElse`, or `if/else` |
| Placing mandatory actions inside `map`/`ifPresent` | May be skipped when `Optional` is empty | Separate mandatory side effects from optional branches |
| Turning failed `filter` into `Optional.empty()` and treating it as "nonexistent" | Conflates two business states | Use a richer result type if needed |

## 16. Checklist for choosing `Optional` in Java 27

When designing a method that might not return a result:

1. **Is absence a normal outcome?** If so, `Optional<T>` is a strong candidate.
2. **Do callers need to know why it is absent?** If multiple error/missing states exist, design another result type.
3. **Are you returning a multi-element collection?** Check whether an empty collection already expresses it completely.
4. **Is the return value guaranteed never to be `null`?** Every return path must uphold this contract.
5. **Can input data be `null`?** Use `ofNullable` at appropriate boundaries and validate malformed inputs.
6. **Does the transformation return `U` or `Optional<U>`?** Pick `map` or `flatMap` accordingly.
7. **Could the fallback be expensive or have side effects?** If so, use `orElseGet` or `or` to compute only when needed.
8. **Is an empty result a caller error?** Use `orElseThrow` if data is truly mandatory at that step.
9. **Do you only want to perform an action?** Use `ifPresent`/`ifPresentOrElse` and keep mandatory side effects outside skipped branches.
10. **Are you processing a stream of Optionals?** `flatMap(Optional::stream)` cleanly retains only present values.
11. **Do you need primitive optimization?** Consider `OptionalInt`/`OptionalLong`/`OptionalDouble` for numeric results.
12. **Are serialization, ORM, or JSON contracts involved?** Check platform requirements before placing `Optional` in fields or DTOs.

**Remember:** `Optional<T>` lets **API providers explicitly declare that a result may be absent** and **callers explicitly decide how to handle absence**. It does not replace validation, domain error modeling, data modeling, or synchronization mechanisms.

## 17. Official Java SE 27 Documentation

- [`java.util.Optional<T>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html): intended usage, value-based class, `of`/`ofNullable`/`empty`, `map`, `flatMap`, `filter`, `or`, `orElse`, `orElseGet`, `orElseThrow`, `stream`.
- [`java.util.OptionalInt` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalInt.html): potentially absent integer result.
- [`java.util.OptionalLong` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalLong.html): potentially absent `long` result.
- [`java.util.OptionalDouble` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalDouble.html): potentially absent `double` result.
- [`java.util.function` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/package-summary.html): functional interfaces `Function`, `Predicate`, `Consumer`, `Supplier` used with `Optional`.
- [`java.util.stream.Stream` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `findFirst`/`findAny`, stream pipelines, and transformations.
- [`java.util.Map` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): semantics of `get` and `containsKey` when distinguishing missing keys from `null` values.
