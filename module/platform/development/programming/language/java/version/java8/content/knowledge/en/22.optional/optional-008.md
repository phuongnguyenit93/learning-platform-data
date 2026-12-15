# Never Return a Null Optional or Call get Unconditionally in Java

`Optional<T>` represents **a result that may or may not have a value**. When a method is declared to return `Optional<User>`, the caller expects to **always receive a valid Optional object**, and then inspect or handle the empty case using the Optional API. There are two fundamental mistakes to avoid:

1. **`return null` from a method returning `Optional<T>`**: breaks the contract. Callers can hit `NullPointerException` immediately upon calling `map`, `orElse`, `isPresent`, etc.
2. **Calling `optional.get()` without proving a value exists**: `get()` throws `NoSuchElementException` if the Optional is empty. When data may be absent, this is not how to handle missing data.

The APIs discussed here remain applicable in modern Java. `Optional` was introduced in Java 8; convenience APIs such as `Optional.stream`, `ifPresentOrElse`, and `or` were added in Java 9; zero-argument `orElseThrow()` in Java 10; `isEmpty()` in Java 11. Complete programs in this lesson prefer **JDK 17+**, while also showing how to apply the logic on Java 8.

## 1. Understanding the Contract of `Optional<T>`

An Optional object in the **present** state holds a **non-null** value. An Optional in the **empty** state holds no value. However, **a reference variable of type `Optional<T>` can still be assigned `null` syntactically in Java**; the declared type alone does not prevent that. Therefore, an essential design rule is **never use `null` to represent an empty Optional**.

| Expression | Optional reference value | Meaning | Result when calling `orElse("default")` |
| --- | --- | --- | --- |
| `Optional.of("An")` | Non-null, **present** | Has value `"An"` | `"An"` |
| `Optional.empty()` | Non-null, **empty** | Has no value | `"default"` |
| `Optional.ofNullable(null)` | Non-null, **empty** | Converts nullable data into an empty Optional | `"default"` |
| `Optional.ofNullable("An")` | Non-null, **present** | Has value `"An"` | `"An"` |
| `Optional<String> x = null` | **null reference** | Violates Optional usage contract | **`NullPointerException`** |

Comparison:

```java
Optional<String> correctMissing = Optional.empty();
// correctMissing.orElse("default") == "default"

Optional<String> wrongMissing = null;
// wrongMissing.orElse("default"); // NullPointerException
```

These two lines are **illustrative code snippets**, assuming `import java.util.Optional;`. When an API returns Optional, **absence is `Optional.empty()`**, not `null`. If you need to represent **a query error**, **lack of access permission**, or **invalid input**, those are different states: use exceptions, specialized result types, or expressive domain models rather than silently turning every error into empty.

### Why Should You Not Write `Optional.of(null)`?

`Optional.of(value)` **requires a non-null argument**; calling it with `null` throws `NullPointerException` at the moment the Optional is created.

- Use `Optional.of(value)` when the contract guarantees `value != null` and contract violations should be caught.
- Use `Optional.ofNullable(value)` when the input value **is allowed to be null** and you want to convert null into absence.
- Use `Optional.empty()` when you know with certainty there is no result.
- Never write `return null` in any return branch of a method returning `Optional<T>`.

`Optional.empty()` is not just an arbitrary new object created by the application; do not compare Optionals by `==` identity to test for emptiness, because the contract does not guarantee any instance is always a singleton. Use Optional operations such as `isPresent`, `isEmpty`, or pipeline processing.

## 2. API Patterns Returning Optional: Right and Wrong

Suppose the application layer looks up a user by ID, and **not found** is a normal case.

**Wrong — returning `null` instead of an empty Optional:**

```java
// Anti-example: do not write this.
Optional<User> findById(String id) {
    User user = lookupNullable(id);
    if (user == null) {
        return null; // Violates the Optional<User> contract.
    }
    return Optional.of(user);
}
```

This example is **conceptually standalone rather than a complete program**, because `User` and `lookupNullable` are application-specific domain types. The main bug is the `return null` branch.

**Right — converting nullable data to Optional:**

```java
Optional<User> findById(String id) {
    User user = lookupNullable(id);
    return Optional.ofNullable(user);
}
```

If a repository already returns Optional, **return that Optional directly** and ensure the repository honors the contract; do not wrap it in `Optional.ofNullable` a second time, which produces an unintended `Optional<Optional<User>>`.

**Right — querying with Stream and returning the terminal operation's result:**

```java
Optional<User> findById(String id) {
    return users.stream()
            .filter(u -> u.id().equals(id))
            .findFirst();
}
```

`findFirst()` returns `Optional.empty()` if the Stream has no matching element; there is no need to write `if (...) return null` manually. For ordered Streams, `findFirst` takes the first element in encounter order. This illustrative snippet assumes `users` is a collection containing valid `User` elements, and the code resides in a class with access to it.

### Responsibility Boundaries

A method declared to return `Optional<T>` makes a **contract with callers**: either present or empty; **there is no third state of a null Optional reference**. This matters greatly when an API is invoked across multiple layers:

```text
Repository.findById(id) -> Optional<User>
        ↓
Service handles present/empty
        ↓
Controller returns data/404 or appropriate status
```

A single `return null` branch in the repository can cause every caller relying on this API to hit `NullPointerException`, regardless of how properly they wrote `orElse` or `map`.

## 3. Why Is Unconditional `get()` Dangerous?

`Optional.get()` returns the value if present; if empty, it throws `NoSuchElementException`.

```java
Optional<String> result = Optional.empty();
// String value = result.get(); // Throws NoSuchElementException.
```

This happens especially easily when retrieving results from `findFirst`, `min`, `max`, database lookups, optional configuration reads, or conversions that may fail.

**`get()` still exists in the Java API**—it has not been "removed". The problem is **calling it unconditionally** when it might be empty. If you checked `isPresent()` immediately in the same control flow, `get()` is safe, though it is often **more verbose and less expressive** than `map`, `ifPresent`, `orElseThrow`, or `orElseGet`.

Example:

```java
// Checked, so it does not throw due to empty Optional,
// yet usually less concise in expressing intent than the form below.
if (result.isPresent()) {
    System.out.println(result.get());
}

// Clearer if you only want to run an action when a value exists:
result.ifPresent(System.out::println);
```

The snippet above assumes `result` is a **non-null** Optional inside a valid method. On Java 11+, when conditional absence checking is needed, `result.isEmpty()` is available; on Java 8 use `!result.isPresent()`.

### Choosing How to Retrieve Values by Semantics

| Intent | API | When empty |
| --- | --- | --- |
| If present, perform an action | `ifPresent(Consumer)` | Does nothing |
| If present do A, if absent do B (Java 9+) | `ifPresentOrElse(Consumer, Runnable)` | Runs B |
| If present transform, if absent stay empty | `map(Function)` | Returns empty Optional |
| Cheap fallback already available | `orElse(fallback)` | Returns fallback |
| Expensive fallback or one with side effects | `orElseGet(Supplier)` | Invokes supplier when needed |
| Missing value is a business error | `orElseThrow(() -> new DomainException(...))` | Throws chosen exception |
| Missing value is an error, no custom message needed (Java 10+) | `orElseThrow()` | Throws `NoSuchElementException` |
| Chain another Optional operation | `flatMap(Function<T,Optional<U>>)` | Remains empty if source is empty |

The crux is not "always pick one method", but **deciding the semantics of the empty case before calling**.

## 4. Complete Example: Repository That Never Returns a Null Optional

Create the file `OptionalContractDemo.java`:

```java
import java.util.List;
import java.util.Optional;

public class OptionalContractDemo {
    record User(String id, String name) {}

    static final List<User> DB = List.of(
            new User("u1", "An"),
            new User("u2", "Binh"));

    static Optional<User> findUser(String id) {
        return DB.stream()
                .filter(u -> u.id().equals(id))
                .findFirst();
    }

    static Optional<String> nickname(String raw) {
        return Optional.ofNullable(raw)
                .map(String::trim)
                .filter(s -> !s.isEmpty());
    }

    public static void main(String[] args) {
        System.out.println("found = "
                + findUser("u1").map(User::name).orElse("(none)"));
        System.out.println("missing present = "
                + findUser("u9").isPresent());

        System.out.println("null input = " + nickname(null));
        System.out.println("blank input = " + nickname("  "));
        System.out.println("trimmed input = " + nickname("  Chi  "));

        try {
            findUser("u9").orElseThrow(
                    () -> new IllegalArgumentException("User not found"));
        } catch (IllegalArgumentException ex) {
            System.out.println("missing error = " + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 OptionalContractDemo.java
java OptionalContractDemo
```

Exact output:

```text
found = An
missing present = false
null input = Optional.empty
blank input = Optional.empty
trimmed input = Optional[Chi]
missing error = User not found
```

Explanation:
- `findUser("u1")` is present, so `map(User::name)` yields `"An"`.
- `findUser("u9")` has no match; `findFirst()` returns `Optional.empty()`, not `null`.
- `nickname(null)` uses `ofNullable`, so it still returns a valid, empty Optional object.
- `nickname("  ")` becomes an empty string after `trim` and is filtered out by `filter`, also yielding an empty Optional.
- `nickname("  Chi  ")` trims to `"Chi"` and stays present.
- `orElseThrow` with a supplier throws the business exception when a required user is not found.

The example uses `record` and `List.of`, so it requires JDK 17+; the Optional API design still works on Java 8 using a regular `User` class and `Arrays.asList`.

## 5. `orElse` and `orElseGet`: Eager/Lazy Evaluation Trap

These two methods **differ** even when the Optional already holds a value:

```java
String a = optional.orElse(createFallback());
String b = optional.orElseGet(() -> createFallback());
```

`orElse`'s argument is a normal Java expression. Java evaluates `createFallback()` **before calling `orElse`**, regardless of whether Optional is present or not. `orElseGet` accepts a `Supplier` and **invokes the supplier only if Optional is empty**.

If the fallback is a constant `"unknown"`, `orElse("unknown")` is very clear. If the fallback must query a database, allocate a new code, or have side effects, use `orElseGet` to avoid unnecessary execution.

Create the file `OptionalChoiceDemo.java`:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalChoiceDemo {
    static String fallback(AtomicInteger hits) {
        hits.incrementAndGet();
        return "generated";
    }

    public static void main(String[] args) {
        AtomicInteger hits = new AtomicInteger();
        Optional<String> present = Optional.of("real");

        System.out.println("orElse = "
                + present.orElse(fallback(hits)));
        System.out.println("hits after orElse = " + hits.get());

        System.out.println("orElseGet = "
                + present.orElseGet(() -> fallback(hits)));
        System.out.println("hits after orElseGet = " + hits.get());

        System.out.println("empty default = "
                + Optional.<String>empty()
                        .orElseGet(() -> fallback(hits)));
        System.out.println("hits final = " + hits.get());
    }
}
```

```bash
javac -encoding UTF-8 OptionalChoiceDemo.java
java OptionalChoiceDemo
```

```text
orElse = real
hits after orElse = 1
orElseGet = real
hits after orElseGet = 1
empty default = generated
hits final = 2
```

`orElse` constructed the fallback once **even though it returned `"real"`**; `orElseGet` did not call the fallback when present, and called it when empty. This is an execution difference, not merely a naming style.

`orElseThrow(() -> new IllegalStateException("missing"))` also uses a supplier: the exception is constructed and thrown only when the Optional is empty. By contrast, zero-argument `orElseThrow()` (Java 10+) throws `NoSuchElementException` when empty; it does not describe a specific domain error.

## 6. Transforming Optional Instead of Unwrapping and Manually Checking Null

Optional is designed for chained processing: `map`, `filter`, `flatMap`, followed by a boundary operation to obtain the outcome.

### `map` and `filter`

```java
String displayName = Optional.ofNullable(input)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .map(String::toUpperCase)
        .orElse("NO_NAME");
```

This illustrative snippet is placed in a method where `input` is declared. If `input == null` or becomes empty after `trim`, the result is `"NO_NAME"`; if a valid name exists, an uppercase string is produced.

- `map` transforms a **present value**; if the source is empty, the function is not called.
- `filter` keeps present when the predicate is true and returns empty when false.
- `flatMap` is used when the mapper **already returns an Optional**; it prevents nested Optionals.

### `map` Differs From `flatMap` in Handling Null

Per the Java Optional contract:

```java
Optional<String> x = Optional.of("a")
        .map(s -> (String) null);
// x is Optional.empty()

// Anti-example: a mapper for flatMap must not return null.
// Optional.of("a").flatMap(s -> (Optional<String>) null);
// NullPointerException
```

`map` converts a null mapper result into an empty Optional, though you **should not abuse this** to hide bugs from a mapper accidentally returning null: determine whether null truly means "no value". `flatMap` requires the mapper to return a **non-null Optional**; if the mapper returns `null`, `NullPointerException` is thrown. The "never return a null Optional" contract applies to both `flatMap`'s mapper and `Optional.or`'s supplier.

### `map` Does Not Swallow Exceptions

If a callback throws `NumberFormatException`, `NullPointerException`, or another exception, Optional **does not automatically catch it and convert everything into empty**. If invalid data should be treated as absence, translate it under an explicit policy; if it is an unexpected failure, let the exception be handled where responsible.

## 7. Complete Example: `map`, `flatMap`, Empty Optional, and Exceptions

Create the file `OptionalFlowDemo.java`:

```java
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.stream.Stream;

public class OptionalFlowDemo {
    static Optional<String> normalize(String text) {
        return Optional.ofNullable(text)
                .map(String::trim)
                .filter(s -> !s.isEmpty());
    }

    static Optional<Integer> parsePositiveInt(String s) {
        try {
            int value = Integer.parseInt(s);
            return value > 0 ? Optional.of(value) : Optional.empty();
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        System.out.println("map/filter = "
                + normalize("  An ").map(String::toUpperCase)
                        .orElse("NO_NAME"));

        System.out.println("flatMap = "
                + normalize(" 25 ")
                        .flatMap(OptionalFlowDemo::parsePositiveInt));
        System.out.println("invalid parse = "
                + normalize("abc")
                        .flatMap(OptionalFlowDemo::parsePositiveInt));

        System.out.println("map null = "
                + Optional.of("x").map(s -> (String) null));

        System.out.println("stream values = "
                + Stream.of(
                                Optional.of("A"),
                                Optional.<String>empty(),
                                Optional.of("B"))
                        .flatMap(Optional::stream)
                        .toList());

        System.out.println("empty stream = "
                + Stream.<String>empty().findFirst());

        try {
            Optional.<String>empty().get();
        } catch (NoSuchElementException ex) {
            System.out.println("unsafe get = NoSuchElementException");
        }

        try {
            Optional.of(null);
        } catch (NullPointerException ex) {
            System.out.println("of null = NullPointerException");
        }

        try {
            Optional.of("ok")
                    .flatMap(s -> (Optional<String>) null);
        } catch (NullPointerException ex) {
            System.out.println("flatMap null = NullPointerException");
        }
    }
}
```

```bash
javac -encoding UTF-8 OptionalFlowDemo.java
java OptionalFlowDemo
```

```text
map/filter = AN
flatMap = Optional[25]
invalid parse = Optional.empty
map null = Optional.empty
stream values = [A, B]
empty stream = Optional.empty
unsafe get = NoSuchElementException
of null = NullPointerException
flatMap null = NullPointerException
```

Key points:
- `normalize(" 25 ")` returns a present Optional after `trim`; `flatMap(parsePositiveInt)` produces `Optional[25]`, not `Optional[Optional[25]]`.
- `parsePositiveInt` treats malformed strings or non-positive numbers as "no valid number". That is an **example business decision**; in another application, malformed input might need a validation error instead of empty.
- `Optional.stream()` (Java 9+) turns present into a one-element Stream and empty into an empty Stream. `flatMap(Optional::stream)` flattens a stream of Optionals. `Stream.toList()` is a Java 16+ API.
- `Optional.get()` on empty causes `NoSuchElementException`, while `Optional.of(null)` or a `flatMap` mapper returning null causes `NullPointerException`. The two error types reflect different contracts.
- `map(s -> null)` returning empty should not be used to conceal null bugs in business logic.

## 8. Handling Present and Empty Without Calling `get`

If you only want to perform an action when a value exists, use `ifPresent`:

```java
Optional.of("An").ifPresent(System.out::println); // prints An
Optional.<String>empty().ifPresent(System.out::println); // prints nothing
```

If both branches are needed (Java 9+):

```java
Optional.of("An").ifPresentOrElse(
        name -> System.out.println("Hello " + name),
        () -> System.out.println("No name"));

Optional.<String>empty().ifPresentOrElse(
        name -> System.out.println("Hello " + name),
        () -> System.out.println("No name"));
```

These illustrative snippets assume `Optional` is imported. `ifPresent`/`ifPresentOrElse` suit actions (logging, UI display, event emission, etc.) that need explicit handling; do not infer that side effects inside Optional are always better than returning a value from `map`.

### Complete Example: Modern Java Additional APIs

Create the file `OptionalCurrentApiDemo.java`:

```java
import java.util.NoSuchElementException;
import java.util.Optional;

public class OptionalCurrentApiDemo {
    public static void main(String[] args) {
        System.out.println("isEmpty = "
                + Optional.<String>empty().isEmpty());

        System.out.println("or = "
                + Optional.<String>empty()
                        .or(() -> Optional.of("fallback")));

        Optional.of("An").ifPresentOrElse(
                s -> System.out.println("present action = " + s),
                () -> System.out.println("empty action"));

        Optional.<String>empty().ifPresentOrElse(
                s -> System.out.println("present action = " + s),
                () -> System.out.println("empty action"));

        try {
            Optional.<String>empty().orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println(
                    "orElseThrow empty = NoSuchElementException");
        }

        Optional.of("present").ifPresent(
                x -> System.out.println("ifPresent = " + x));
    }
}
```

```bash
javac -encoding UTF-8 OptionalCurrentApiDemo.java
java OptionalCurrentApiDemo
```

```text
isEmpty = true
or = Optional[fallback]
present action = An
empty action
orElseThrow empty = NoSuchElementException
ifPresent = present
```

Distinctions:
- `isEmpty()` (Java 11+) asks whether a value is absent.
- `or(() -> Optional.of("fallback"))` (Java 9+) returns an **alternative Optional** when empty, unlike `orElse` which returns `T`. The supplier of `or` must return a valid, non-null Optional.
- `ifPresentOrElse` (Java 9+) runs exactly one branch.
- Zero-argument `orElseThrow()` (Java 10+) explicitly states that a value is mandatory, throwing `NoSuchElementException` otherwise. If you want a business-meaningful exception, pass a supplier (available since Java 8).
- Do not mechanically replace `Optional.get()` with `orElseThrow()` while ignoring whether empty should actually be an error.

## 9. Empty Optional Differs From an Empty Structured Value

Another easily confused situation is `Optional<List<T>>`:
- `Optional.empty()`: **no List object** was returned.
- `Optional.of(List.of())`: **there is a List**, but the List has zero elements.
- `Optional.ofNullable(nullableList)`: may contain a List (even an empty List), or have no List if the source is null.

Do not assume these two states are identical. In an API, "no query result exists" and "query succeeded with an empty result set" can carry different meanings. If a method simply returns **a list of matching items**, returning `List.of()` directly is often clearer than `Optional<List<T>>`; if the absence of the list itself has distinct business meaning, Optional may fit.

Create the file `OptionalSemanticsDemo.java`:

```java
import java.util.List;
import java.util.Optional;

public class OptionalSemanticsDemo {
    // Intentional anti-example to demonstrate consequences.
    static Optional<String> broken() {
        return null;
    }

    public static void main(String[] args) {
        Optional<List<String>> absent = Optional.empty();
        Optional<List<String>> presentEmpty = Optional.of(List.of());

        System.out.println("absent list present = "
                + absent.isPresent());
        System.out.println("present empty list present = "
                + presentEmpty.isPresent());
        System.out.println("present empty list size = "
                + presentEmpty.orElseThrow().size());
        System.out.println("absent list fallback = "
                + absent.orElseGet(List::of).size());

        try {
            broken().orElse("default");
        } catch (NullPointerException ex) {
            System.out.println(
                    "null Optional = NullPointerException");
        }
    }
}
```

```bash
javac -encoding UTF-8 OptionalSemanticsDemo.java
java OptionalSemanticsDemo
```

```text
absent list present = false
present empty list present = true
present empty list size = 0
absent list fallback = 0
null Optional = NullPointerException
```

In this example `broken()` **deliberately violates the contract**, while the exception is caught so the program completes. Both lists end up with size `0` when unwrapped, yet their presence states differ. The result of `broken().orElse("default")` proves `orElse` **cannot rescue** a method returning a `null` Optional reference.

## 10. Integrating With Legacy APIs Returning Nullable Values: Convert at the Boundary

Not every library returns Optional. An API might return `User` or `null` when not found; when building a new adapter layer returning Optional, convert the **nullable value** once:

```java
// Placed in a class having legacyLookup(id) returning User or null.
Optional<User> findFromLegacy(String id) {
    User user = legacyLookup(id);
    return Optional.ofNullable(user);
}
```

**Do not write:**

```java
// If modernFind(id) already has type Optional<User>,
// the code below produces Optional<Optional<User>>.
Optional<Optional<User>> nested = Optional.ofNullable(modernFind(id));
```

The snippet above illustrates poor design, not a standalone program. `ofNullable` only converts a **nullable input reference** into Optional; it does not "fix" an Optional that already has its own contract.

If a dependency **promises to return Optional yet actually returns null**, that is a **contract bug**. You can detect it early with:

```java
Optional<User> result = Objects.requireNonNull(
        service.findById(id), "findById returned null Optional");
```

This snippet assumes `import java.util.Objects;` and existing `service`, `id`, `User`. `requireNonNull` does not cure the bug, but provides a clearer failure point. **Do not automatically turn a null Optional from a promised-Optional API into Optional.empty()** if doing so hides a bug or misleads callers into thinking "not found".

When normalizing data from legacy systems, distinguish clearly:
- A `T == null` value under the old contract meaning **not found** ⇒ `Optional.ofNullable(value)`.
- Network/DB/permission errors ⇒ follow application error conventions, **do not default to `Optional.empty()`**.
- A method declared `Optional<T>` returning `null` ⇒ **contract violation**; fix at the source and add tests.

## 11. Do Not Use Optional as an Error-Reporting Mechanism

`Optional.empty()` says "there is no value", but **does not explain why**. It fits lookups with no result, optional parameters, and options that may be blank. It does not fit when callers must distinguish multiple causes.

For example, a positive-integer parser might choose this policy:
- Non-numeric string or non-positive number ⇒ empty because there is no **valid positive integer**.
- A serious error unrelated to input (misconfiguration, corrupt database, security check failure) ⇒ handle/propagate an exception or a result type clearly describing the error.

Never write a catch-all `catch (Exception e) { return Optional.empty(); }` solely to avoid error handling. That hides operational issues and turns "system failed" into "not found".

A safe pattern in applications is naming methods to reflect absence semantics, e.g. `findUser` returning Optional, while `requireUser` returns `User` and throws a specific exception when missing:

```java
// Illustrative snippet in a class with method findUser(id).
User requireUser(String id) {
    return findUser(id).orElseThrow(
            () -> new IllegalArgumentException(
                    "User does not exist: " + id));
}
```

Here **a missing User is treated as an error** in `requireUser`, so the exception is explicit. Meanwhile `findUser` is still free to return empty normally. Both are right depending on the **business contract**, not because a single API exists.

## 12. Optional and Streams: Avoid `get()` When Filtering Data

Stream terminal operations such as `findFirst`, `findAny`, `min`, and `max` may return Optional because the input may be empty. Avoid patterns like:

```java
String first = names.stream()
        .filter(s -> s.startsWith("A"))
        .findFirst()
        .get(); // May throw NoSuchElementException.
```

This illustrative snippet assumes `names` exists. The right replacement depends on requirements:

```java
String display = names.stream()
        .filter(s -> s.startsWith("A"))
        .findFirst()
        .orElse("No matching name");

String required = names.stream()
        .filter(s -> s.startsWith("A"))
        .findFirst()
        .orElseThrow(() ->
                new IllegalStateException("No name beginning with A"));
```

When you want to keep the potentially missing result for a later layer to decide, **do not force value extraction immediately**:

```java
Optional<String> match = names.stream()
        .filter(s -> s.startsWith("A"))
        .findFirst();
```

`Optional.stream()` (Java 9+) also helps turn multiple Optionals into a Stream of present values:

```java
List<String> presentNames = Stream.of(
                Optional.of("An"),
                Optional.<String>empty(),
                Optional.of("Binh"))
        .flatMap(Optional::stream)
        .toList(); // [An, Binh] — Java 16+ toList().
```

The example above is an **in-method code snippet** after importing `List`, `Optional`, `Stream`. On Java 8, replace `Optional::stream` with `filter(Optional::isPresent).map(Optional::get)` if combining multiple Optionals is truly necessary (here `get` is safe thanks to the prior check, though the filter step must be preserved). When using Java 9+ APIs, `flatMap(Optional::stream)` is clearer and avoids calling `get` manually.

Primitive Optionals such as `OptionalInt`, `OptionalLong`, and `OptionalDouble` also share present/empty semantics. `getAsInt()`/`getAsLong()`/`getAsDouble()` **should not be called unconditionally** when the result may be empty; use `orElse`, `ifPresent`, `orElseThrow`, or presence checks per the target Java version's API.

## 13. Where Should Optional Be Used Sensibly?

According to the API documentation, `Optional` is **primarily designed as a method return type**, where there is a clear need to represent "no result". This is a design recommendation, not a syntactic rule banning use elsewhere.

Think carefully before placing Optional in every field or parameter:

- **Return type:** `Optional<User> findById(...)` forces callers to make a decision about not found.
- **Parameters:** overloads or well-documented nullable parameters are often easier to call, depending on the API. `Optional<T>` as a parameter does not prevent callers from passing `null` as the Optional itself, so conventions are still needed.
- **Fields/DTOs/JPA entities:** evaluate framework mapping/serialization support and the semantics of "unset" vs "set to null". Do not assume all libraries serialize Optional identically; use structures supported by the framework and consistent with the API contract.
- **Collections:** an empty collection usually suffices to express "no elements", avoiding `Optional<List<T>>` unless there is an extra business distinction.
- **Side effects:** `Optional` is not a tool that automatically ensures thread-safety; lambdas still obey standard state and exception rules.

`Optional` is a **value-based** class. Avoid identity checks `==`, identity hash codes, or `synchronized(optional)` locks, because object identity semantics should not be attached to its instances. Comparing Optional values can use `equals`, or handle present/empty via the API; **never compare identity** to check for an empty Optional.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | Better approach |
| --- | --- | --- |
| `Optional<T> find() { return null; }` | Caller receives null reference and hits `NullPointerException` | `return Optional.empty();` or `ofNullable(value)` |
| `Optional.of(nullableValue)` when nullable | Throws `NullPointerException` upon creation | `Optional.ofNullable(nullableValue)` if null means absence |
| Unchecked `optional.get()` | `NoSuchElementException` when empty | `orElse`, `orElseGet`, `orElseThrow`, `ifPresent`, `map` |
| `optional.orElse(expensiveCall())` | Evaluates fallback even when present | `orElseGet(() -> expensiveCall())` |
| `optional.map(x -> otherOptional(x))` when mapper returns Optional | Produces `Optional<Optional<T>>` | `flatMap(x -> otherOptional(x))` |
| `flatMap(x -> null)` | Mapper violates contract; NPE | Return `Optional.empty()` if meaning absence |
| `catch (Exception) { return Optional.empty(); }` | Masks real errors as "not found" | Separate absence from failure |
| Unclear `Optional<List<T>>` | Hard to distinguish absent from empty collection | Clarify state, or return empty collection directly |
| `optional.get()` right after `findFirst()` | Input/predicate may yield an empty Stream | Use `orElseThrow` with a message or keep Optional |
| `optional == Optional.empty()` | Relies on unpromised identity | `isEmpty()` (Java 11+) or `!isPresent()` |
| `Optional.or(() -> null)` | Supplier must return a valid Optional | `or(() -> Optional.empty())` or fallback Optional |
| Uncontrolled `optional.orElse(null)` | Reintroduces nullable values into API, risking future NPEs | Keep Optional or define clear boundary conventions |

**Note:** `orElse(null)` is syntactically valid and sometimes used when an API strictly requires a nullable value, yet by doing so you **have exited the Optional contract**. Do not treat it as the default way to handle absence.

## 15. Quick Decision Flow

1. **Can the method genuinely have no result?** If yes, `Optional<T>` usually fits the return type; never return `null`.
2. **From what source is the Optional created?** Guaranteed non-null value ⇒ `of`; nullable by contract ⇒ `ofNullable`; no result ⇒ `empty`.
3. **At the call site, what does empty mean?**
   - Normal occurrence ⇒ `ifPresent`, `map`, `orElse`, `orElseGet`, or keep Optional.
   - Error requiring description ⇒ `orElseThrow(() -> new DomainException(...))`.
   - Multiple distinct states ⇒ appropriate domain/result type or exception, do not collapse everything into empty.
4. **Are you calling `get`?** Without a presence check or proof of presence, replace it with an operation expressing the empty intent.
5. **Does the fallback have cost or side effects?** Use `orElseGet` instead of eagerly computing the fallback in `orElse`.
6. **Can the mapper return null?** `map` produces empty; `flatMap` requires a non-null Optional. Determine whether null is valid absence or a bug.
7. **Are you using APIs added after Java 8?** `or`/`stream`/`ifPresentOrElse` Java 9; zero-arg `orElseThrow()` Java 10; `isEmpty` Java 11; `Stream.toList` Java 16. Choose according to the project's minimum JDK version.
8. **Are both present and empty tested?** Also test null inputs from sources, blank strings, data errors, and meaningful exception branches.

### Minimum Tests for Methods Returning Optional

A good test suite should verify:
- Value found ⇒ Optional is non-null and present, data is accurate.
- Value not found ⇒ Optional is non-null and empty.
- Nullable/blank data branches ⇒ never returns a null Optional.
- Caller with fallback ⇒ receives proper fallback when empty.
- Caller requiring result ⇒ receives proper exception type and message when empty.
- Expensive fallback ⇒ not called when Optional is present if using `orElseGet`.
- `flatMap` mappers ⇒ always return a valid Optional.

These are **testing criteria**, not tied to any specific JUnit version. They apply to whatever test framework the project uses.

## 16. Self-Check Exercises

**Question 1.** A method declared `Optional<String> readConfig()` cannot find the config. What should it return?  
**Answer:** `Optional.empty()`, not `null`. If the config is required, an exception can be thrown at the calling layer requiring the config, per contract.

**Question 2.** What happens with `Optional.<String>empty().get()`?  
**Answer:** Throws `NoSuchElementException` because the Optional is empty.

**Question 3.** Can `Optional.of(null)` be used to represent no value?  
**Answer:** No; it throws `NullPointerException`. Use `Optional.empty()` or `ofNullable(null)`.

**Question 4.** An Optional already contains `"A"`. Does `optional.orElse(createFallback())` call `createFallback()`?  
**Answer:** Yes, because Java evaluates arguments before calling the method. Only `orElseGet(() -> createFallback())` defers the supplier.

**Question 5.** How do `Optional.of("x").map(x -> null)` and `flatMap(x -> null)` differ?  
**Answer:** `map` returns an empty Optional; `flatMap` throws `NullPointerException` because the mapper failed to return a valid Optional.

**Question 6.** A method declared to return `Optional<User>` returns `null` instead. Does calling `orElse(...)` turn it into the default value?  
**Answer:** No. The null reference makes calling `orElse` throw `NullPointerException` before the empty rule can apply.

**Question 7.** If an API returns `Optional.of(List.of())`, is that the same as `Optional.empty()`?  
**Answer:** No. The first is present with an empty list; the second has no List.

**Question 8.** Can zero-argument `orElseThrow()` be used on Java 8?  
**Answer:** No. The zero-argument overload was added in Java 10; on Java 8 use `orElseThrow(() -> new NoSuchElementException(...))` or an appropriate business exception type.

**Question 9.** How should `Stream.of(Optional.of("A"), Optional.empty())` extract present values on Java 9+?  
**Answer:** `flatMap(Optional::stream)`, followed by the desired terminal operation.

**Question 10.** When is "returning empty" a bad decision?  
**Answer:** When it masks a serious operational or data error that callers need to detect or distinguish, such as DB failures, permission errors, or timeouts.

## 17. Key Takeaways

- **Never `return null` from a method promising to return `Optional<T>`.** No data ⇒ `Optional.empty()`; nullable source ⇒ `Optional.ofNullable(value)`.
- **Never call `get()` unconditionally** when the Optional may be empty. `get` is not a removed API, but calling it on empty throws `NoSuchElementException`.
- Use `map`/`filter`/`flatMap` to express value flows; `ifPresent` for actions; `orElse`/`orElseGet` for fallbacks; `orElseThrow` when a missing value is an error.
- **`orElse` is eager, `orElseGet` is lazy** when creating fallback values.
- `Optional.map` can turn a null-returning mapper into empty; `Optional.flatMap` does not accept a mapper returning a null Optional.
- **An empty Optional differs from a null Optional**, and differs from **a present Optional holding an empty collection**.
- Optional describes the **absence of a value**, not an all-purpose error-handling framework, and does not automatically fix nulls in dependencies that violate their contracts.
- Verify the minimum Java version before using Optional APIs introduced after Java 8.

### Official Java API Documentation (Still Applicable)

- [`java.util.Optional`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): return-type contract, `empty`, `of`, `ofNullable`, `get`, `map`, `flatMap`, `orElse`, `orElseGet`, `orElseThrow`, `or`, `stream`, `ifPresentOrElse`, `isEmpty`.
- [`java.util.stream.Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `findFirst`, `findAny`, and terminal operations returning Optional.
- [`OptionalInt`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html), [`OptionalLong`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html), [`OptionalDouble`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html): primitive Optionals, presence, and default values.
