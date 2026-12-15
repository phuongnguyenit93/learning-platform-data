# Optional in Return Types and Java API Design

`Optional<T>` is a value type available since Java 8 and continues to be supported in current Java releases. It represents **either a non-null result** or **no result**. According to the official API notes, `Optional` is **primarily intended for use as a method return type where there is a clear need to represent "no result"**, especially where returning `null` is likely to cause errors.

This lesson focuses on **the scope where Optional should be used in method signatures and API design**, not just the syntax of `Optional.of(...)`. When designed well, callers can tell from the signature alone that they need to handle absence; when designed poorly, you end up creating layers of nulls and Optionals more tangled than before.

## 1. When Should You Return Optional?

Consider a repository with a method that looks up a user by ID:

~~~java
Optional<User> findById(String id);
~~~

This is an **illustrative signature**, assuming a `User` class exists and `java.util.Optional` is imported. Meaning of the contract:

- **Result found:** returns `Optional.of(user)` with non-null `user`.
- **Not found:** returns `Optional.empty()`.
- **Never return null for the Optional variable itself:** `return null;` violates the API contract, causing callers to encounter `NullPointerException` when calling `map` or `isPresent`.
- **Invalid input or system errors:** handle per a separate error policy; do not default to masking all errors as `Optional.empty()`.

From the signature `Optional<User>`, callers know not every ID exists. However, **Optional does not describe the reason for absence**—it does not indicate whether data is missing due to access permissions, a network failure, a failed query, or a filtered-out record. If those states matter, a different contract must be designed.

### 1.1. Return-Type Decision Table

| API need | Typically appropriate return type | Explanation |
|---|---|---|
| Look up an object that may not exist | `Optional<User>` | Absence is a normal outcome |
| Find the minimum element from a potentially empty set | `Optional<T>` | There is no minimum when there are no elements |
| Compute statistics from an empty primitive stream | `OptionalInt`, `OptionalLong`, `OptionalDouble` | Avoids boxing when primitive APIs support it |
| List 0, 1, or more objects | `List<User>` | An empty list normally represents zero elements |
| Must have an object; missing is a business error | `User` or an intentional exception | Callers do not need to handle a valid absent branch |
| Save record failed due to infrastructure, validation, permissions | Error result type or appropriate exception | Errors must not be treated as "not found" |
| Action returning no data | `void` or a meaningful result type | Do not create `Optional<Void>` just to represent success |
| Two states "no list" and "empty list" genuinely differ | Explicit domain type, or `Optional<List<T>>` if needed | Use the outer Optional layer only when that distinction carries concrete meaning |

This table offers **design guidelines**, not an absolute rulebook. What matters most is that callers understand the contract and handle it properly. Do not use `Optional` for every variable merely to make code look "modern".

## 2. Distinguishing Not Found, Invalid Input, and Execution Errors

Designing a lookup API usually involves three paths:

1. **No valid result:** `findById("unknown")` returns `Optional.empty()`.
2. **Invalid input:** `findById(null)` can throw `NullPointerException` or `IllegalArgumentException` if the contract requires a non-null ID; **there is no need to turn a null ID into a valid unsuccessful lookup**.
3. **Unable to execute query:** database/network failures, missing permissions, or corrupt data must be reported via the error API. Returning empty for those errors easily leads callers to falsely conclude "the record does not exist".

Example of two methods with different policies:

~~~java
Optional<User> findById(String id); // Not found is a normal outcome.
User requireById(String id);        // Not found is an error condition.
~~~

These two lines are **illustrative signatures**, not a standalone program. `requireById` can be implemented by calling `findById` and then using `orElseThrow(...)` with a documented exception.

At the HTTP/REST layer, translating "not found" into `404`, input errors into `400`, and server failures into corresponding codes is the responsibility of the **transport layer**, not `Optional` itself. An `Optional.empty()` does not determine an HTTP status on its own; the API must define explicit mapping rules.

### 2.1. An Empty Optional Is Neither an Error Nor Null

~~~java
Optional<String> present = Optional.of("Lan");
Optional<String> absent = Optional.empty();
Optional<String> fromNullable = Optional.ofNullable(null);
~~~

These three declarations run inside a method with `import java.util.Optional;`. `present` has content; `absent` and `fromNullable` are both empty. Common wrong usages:

~~~java
Optional<String> invalid = null;   // Violates the Optional return contract.
Optional<String> broken = Optional.of(null); // Throws NullPointerException.
~~~

These two lines are **anti-examples**, not usage instructions. `Optional.of(value)` requires a non-null value, `Optional.ofNullable(value)` accepts null and converts it to empty, and `Optional.empty()` expresses no result.

If a database adapter may return null when no row is found, wrap it at the **conversion boundary**:

~~~java
return Optional.ofNullable(rawRepository.findUser(id));
~~~

This is an **illustrative code snippet**: apply it only when `rawRepository` and `id` exist, and null from the adapter **genuinely means "not found"**. Do not wrap null to hide errors or invalid data.

## 3. Designing Consistent "find" and "require" APIs

Method names help callers guess the contract, while return types state for sure what they must handle.

~~~java
// Two different contracts, illustrative:
Optional<Product> findProduct(String sku);
Product requireProduct(String sku);
~~~

With `findProduct`, non-existence is normal and typically represented by empty. With `requireProduct`, non-existence is abnormal and can throw a meaningful exception such as `ProductNotFoundException` (if defined by the application). Do not create a method named `getProduct` that sometimes returns null, sometimes throws an exception, and sometimes returns Optional without documentation.

**Recommendations for public APIs:**

- Clearly state **whether keys or input parameters are allowed to be null**.
- Clearly state **which conditions yield `Optional.empty()`** and which throw exceptions.
- If a method is governed by access control, decide whether "not permitted to view" should be intentionally **hidden as non-existent** or yield a separate error; this is a security and business decision, not a default of Optional.
- If data also has states like "deleted", "expired", "unauthorized", or "unsynced", a domain type modeling those branches may be better than `Optional<T>`. Do not overload a single empty with too many meanings.

### 3.1. Do Not Use Optional to Turn Errors Into Fake Success

Poor example:

~~~java
Optional<User> findById(String id) {
    try {
        return Optional.ofNullable(database.load(id));
    } catch (RuntimeException ex) {
        return Optional.empty(); // Dangerous: hides all infrastructure errors.
    }
}
~~~

This is an **anti-example**, assuming `database` and `User` exist. When the connection drops, callers receive the exact same signal as "ID has never existed". Instead, convert only the actual "not found" case into empty; database errors must still propagate or be translated into an informative domain error.

Do not use `Optional` as an exception-handling system. It only represents **presence/absence of a value**, carrying no error information.

## 4. Why Collection-Returning APIs Usually Do Not Need Optional

Suppose a method returns all active users:

~~~java
List<User> findAllActiveUsers();
~~~

An empty `List<User>` usually suffices to represent "no one found"; `Optional<List<User>>` is unnecessary. A Stream-returning API can similarly return an empty `Stream<User>` if appropriate, though you must document its lifecycle, such as whether a database-backed Stream needs closing.

Compare:

~~~java
Optional<User> findOneActiveUser();
List<User> findAllActiveUsers();
~~~

These two signatures have **different meanings**:

- Finding **one** person: there is either an element or no element.
- Finding **many** people: there may be **0 elements**, and the collection itself expresses that case.

Valid exception: if the application needs to distinguish **"list not yet loaded"** from **"loaded, empty list"**, `Optional<List<User>>` *can* describe those two states. However, an explicit model such as `NotLoaded`/`Loaded(empty or nonempty)` or a dedicated state object often expresses business semantics better when additional states exist.

**Do not use `null` to represent an empty collection** once an API has chosen a contract that always returns a non-null collection. Callers should not have to check `result == null`, `result.isEmpty()`, and `Optional.isEmpty()` simultaneously just to answer "is there any data?".

## 5. Should Optional Be Used as a Field or Parameter?

Oracle's notes state that Optional is **primarily** designed as a method return type. This is an API guideline, **not a compiler prohibition** against fields or parameters.

### 5.1. `Optional<T>` Parameters

Often easier-to-call alternatives:

~~~java
void searchUsers(String keyword);       // Document whether keyword may/may not be null.
void searchUsers(SearchCriteria query); // Group multiple optional criteria.
~~~

Instead of forcing every caller to construct `Optional.of(...)` or `Optional.empty()` for a simple parameter, consider meaningful overloads, a configuration type like `SearchCriteria`, or a contracted nullable parameter validated at the boundary. **Do not arbitrarily allow null** if the system has a non-null input policy.

Using `Optional<T>` as a parameter still has valid cases, such as an internal API already passing Optionals as intermediate values and preserving presence/absence. However, do not use it merely to "replace one null with two layers of checks": callers could still accidentally pass a **null Optional** if unchecked.

### 5.2. `Optional<T>` Fields and DTO/Persistence

Design example requiring careful thought:

~~~java
class Profile {
    Optional<String> nickname; // Not automatically suitable for DTO/JPA/JSON.
}
~~~

This is an **illustrative snippet**. When putting Optional into an entity, DTO, or model field, check how your specific framework handles mapping, serialization, validation, reflection, and schema generation. Do not assume all versions of Jackson, ORMs, or API generators treat Optional identically.

A domain model can keep a `String nickname` field (nullable under clear constraints) while exposing `Optional<String> nickname()` on its public API:

~~~java
class Profile {
    private final String nickname;

    Profile(String nickname) {
        this.nickname = nickname;
    }

    Optional<String> nickname() {
        return Optional.ofNullable(nickname);
    }
}
~~~

This is a **standalone class once `Optional` is imported**, showing how to retain control over internal storage representation while using Optional at the return boundary. What matters is defining null rules and preventing callers from depending directly on internal fields.

### 5.3. Do Not Use Optional Values as Synchronization Locks

`Optional` is a **value-based class**: equal instances should be treated as interchangeable values. Do not use `==` to test whether two Optionals share "identity", do not `synchronized(optional)`, and do not assume `Optional.empty()` is always a singleton by API contract.

Meaningful comparison:

~~~java
boolean absent = result.isEmpty();      // Java 11+
boolean present = result.isPresent();   // Java 8+
~~~

This snippet assumes `result` is an `Optional<?>`. Optional's state-checking methods are safer than instance-identity comparisons.

## 6. How Should Callers Use Optional Properly?

An API is only good when callers handle its results intentionally. Key methods:

| Method | When to use | What to remember |
|---|---|---|
| `map(f)` | Have a result and want to transform its type | A null mapper return is converted to an empty Optional |
| `flatMap(f)` | Function f **already** returns Optional | Avoids `Optional<Optional<T>>`; mapper must not return a null Optional |
| `filter(p)` | Keep result only if condition holds | Failing condition becomes empty |
| `ifPresent(consumer)` | Need an action when result exists | Produces no return value |
| `ifPresentOrElse(a, b)` | Need actions for both branches | Java 9+ |
| `orElse(x)` | Fallback is already available or cheap | Expression x is evaluated before calling the method |
| `orElseGet(supplier)` | Fallback is created only when empty | Supplier is called lazily when needed |
| `orElseThrow(supplier)` | Missing result is an error in the caller's context | Choose exception fitting business logic |
| `or(supplier)` | Switch to **another Optional source** if empty | Java 9+; supplier must return a non-null Optional |
| `stream()` | Turn Optional into a 0- or 1-element Stream | Java 9+; supports `flatMap(Optional::stream)` |
| `isEmpty()` | Want to ask if empty | Java 11+; `!isPresent()` if targeting Java 8 |

This table describes current APIs. `Optional.get()` **still exists—it is neither removed nor deprecated**. However, calling `get()` when empty throws `NoSuchElementException`; the API docs prefer `orElseThrow()` when you intentionally require a value, or `orElseThrow(supplier)` when a custom error is needed.

### 6.1. `map` and `flatMap` Avoid Nested Optionals

Given a method:

~~~java
Optional<User> findById(String id);
~~~

When extracting a non-null user name:

~~~java
Optional<String> name = findById(id).map(User::name);
~~~

Both are **snippets assuming real types/methods**. If `User::name` returns `String`, `map` is right. If `User::displayName` **already** returns `Optional<String>`, use:

~~~java
Optional<String> name = findById(id)
        .flatMap(User::displayName);
~~~

Do not use `map(User::displayName)` if you actually want a single `Optional<String>`: it produces `Optional<Optional<String>>`. With `flatMap`, if the mapper returns null **instead of an Optional**, the API throws `NullPointerException`.

### 6.2. Eager or Lazy Fallback?

~~~java
String name = findById(id)
        .map(User::name)
        .orElse("guest");

String expensiveFallback = findById(id)
        .map(User::name)
        .orElseGet(() -> loadFallbackFromService());
~~~

These are **illustrative snippets**. `orElse("guest")` suits an already available value. With `orElse(loadFallbackFromService())`, Java evaluates `loadFallbackFromService()` **before calling** `orElse`, even when the Optional already has content. With `orElseGet(() -> loadFallbackFromService())`, the fallback method runs only if the Optional is empty.

`orElseGet` is not always faster: for simple constants, `orElse` is more readable. Decide based on cost and fallback side effects.

### 6.3. Handling Errors at the Right Layer

You can let the repository layer return `Optional<User>`, and have the business layer require the record by calling:

~~~java
User user = repository.findById(id)
        .orElseThrow(() -> new UserNotFoundException(id));
~~~

This is an **illustrative snippet** requiring `repository`, `User`, `UserNotFoundException`, and `id` to be defined. The idea is that the business layer turns an **allowed absence in the repository** into a **meaningful error for the use case**. There is no need to catch `NoSuchElementException` after `get()` just to attach a message.

When callers are allowed to continue without data, handle the empty branch with `ifPresent`, `orElse`, or the appropriate business flow. Do not throw an exception only to catch it in the same method when empty is normal.

## 7. Complete Java Example: Expressive Lookup API

Create the file `OptionalApiDesignDemo.java`. The example defines `Directory` with three contracts:

- `findById` returns `Optional<User>` when not found is normal.
- `requireById` returns `User` or throws an exception if not found.
- `findAllActive` returns `List<User>`, without needing `Optional<List<User>>`.

The example runs on **JDK 17+**. `Optional` has existed since Java 8; the code uses `Map.of`/`List.of` (Java 9+), `Optional.stream` (Java 9+), and `Optional.isEmpty` (Java 11+): all are currently supported APIs, not legacy.

~~~java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.*;

public class OptionalApiDesignDemo {
    static final class User {
        private final String id;
        private final String name;
        private final boolean active;

        User(String id, String name, boolean active) {
            this.id = id;
            this.name = name;
            this.active = active;
        }

        String name() { return name; }
        boolean active() { return active; }
    }

    static final class Directory {
        private final Map<String, User> users = Map.of(
                "u1", new User("u1", "Lan", true),
                "u2", new User("u2", "Minh", false));

        Optional<User> findById(String id) {
            Objects.requireNonNull(id, "id");
            return Optional.ofNullable(users.get(id));
        }

        Optional<String> findActiveName(String id) {
            return findById(id)
                    .filter(User::active)
                    .map(User::name);
        }

        User requireById(String id) {
            return findById(id).orElseThrow(
                    () -> new NoSuchElementException("No user: " + id));
        }

        List<User> findAllActive() {
            return users.values().stream()
                    .filter(User::active)
                    .collect(Collectors.toList());
        }
    }

    static String fallback(AtomicInteger count) {
        count.incrementAndGet();
        return "guest";
    }

    public static void main(String[] args) {
        Directory directory = new Directory();

        System.out.println("Found: "
                + directory.findById("u1")
                        .map(User::name).orElse("not found"));

        System.out.println("Missing: "
                + directory.findById("u9").isEmpty());

        System.out.println("Inactive name: "
                + directory.findActiveName("u2"));

        System.out.println("Active users: "
                + directory.findAllActive().size());

        System.out.println("Fallback: "
                + directory.findActiveName("u2")
                        .orElseGet(() -> "guest"));

        List<String> activeNames = Stream.of("u1", "u9", "u2")
                .map(directory::findActiveName)
                .flatMap(Optional::stream)
                .collect(Collectors.toList());
        System.out.println("Active names: " + activeNames);

        AtomicInteger fallbackCalls = new AtomicInteger();
        directory.findActiveName("u1")
                .orElse(fallback(fallbackCalls));
        directory.findActiveName("u1")
                .orElseGet(() -> fallback(fallbackCalls));
        System.out.println("Fallback evaluations: "
                + fallbackCalls.get());

        try {
            directory.requireById("u9");
        } catch (NoSuchElementException ex) {
            System.out.println("Required: " + ex.getMessage());
        }

        try {
            directory.findById(null);
        } catch (NullPointerException ex) {
            System.out.println("Null id rejected: " + ex.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OptionalApiDesignDemo.java
java OptionalApiDesignDemo
~~~

Stdout:

~~~text
Found: Lan
Missing: true
Inactive name: Optional.empty
Active users: 1
Fallback: guest
Active names: [Lan]
Fallback evaluations: 1
Required: No user: u9
Null id rejected: id
~~~

**Exact explanation of the results:**

1. `findById("u1")` finds user `Lan`; `map(User::name)` extracts the name and `orElse` provides a fallback if missing.
2. `findById("u9")` returns `Optional.empty`; `isEmpty()` is true.
3. `findActiveName("u2")` is empty because the account exists yet is removed by `filter(User::active)`. In this API, "no active name" can mean either missing user **or** inactive user; if callers must distinguish the two cases, the method needs a richer multi-state contract.
4. `findAllActive()` returns the list of active users; in the sample data there is only one, so size is 1.
5. `flatMap(Optional::stream)` turns three optional lookup results into a Stream containing only genuinely present names, without producing null elements.
6. `Fallback evaluations: 1` shows that `orElse(fallback(...))` called fallback even when data was present, while `orElseGet(() -> fallback(...))` did not invoke the supplier when the Optional already held data.
7. `requireById("u9")` throws `NoSuchElementException` with an explicit message, which the demo catches to display.
8. `findById(null)` is rejected at `Objects.requireNonNull`; this is invalid input, **distinct** from a valid ID that happens to have no match.

In real systems, exceptions should belong to the business domain and be translated into proper errors by the transport layer. The demo uses JDK `NoSuchElementException` to stay self-contained without external libraries.

## 8. Optional in Other Return Types

### 8.1. Primitives: OptionalInt, OptionalLong, OptionalDouble

When primitive APIs provide specialized Optionals, use them to avoid unnecessary boxing:

~~~java
java.util.OptionalInt min =
        java.util.stream.IntStream.of(3, 8, 2).min();

java.util.OptionalDouble average =
        java.util.stream.DoubleStream.of(2.0, 4.0).average();
~~~

This runs inside a method. `min` holds 2 and `average` holds 3.0; on empty Streams, the results are `OptionalInt.empty()` and `OptionalDouble.empty()` respectively. Do not try `Optional<int>`: generic parameter `T` accepts reference types only, not primitives.

Some APIs return `Optional<Integer>` if the domain model uses objects, though there is no need to convert an entire primitive pipeline into a boxed stream solely to use Optional.

### 8.2. Asynchronous Operations

In asynchronous APIs, result absence and asynchronous execution are two separate dimensions:

~~~java
java.util.concurrent.CompletionStage<Optional<User>>
        findByIdAsync(String id);
~~~

This is an **illustrative signature**, requiring `User` and proper imports. It means: *once the asynchronous task completes normally*, there may or may not be a user. Asynchronous failures should follow `CompletionStage`'s failure reporting mechanism rather than turning everything into empty.

`Optional<CompletionStage<User>>` describes a different situation: right at call time, you already know whether an asynchronous task exists or not. Therefore, do not treat the two types as equivalent.

### 8.3. Public APIs, Binary Compatibility, and Clients

If an API originally returned `User` or `null`, changing the return type directly to `Optional<User>` forces existing callers to update their code and can break binary compatibility. **Java methods cannot be overloaded by return type alone.**

You can migrate gradually, e.g., adding a new method name `findOptionalById(...)` and keeping the old method during a planned migration period; or make the breaking change in a major API version with clear release notes. Choose consistent public naming and document the not-found branch.

For public JSON schemas, RPCs, or database APIs, Java's `Optional<T>` **does not automatically define** how "missing", `null`, or a present value is encoded on the wire. Design the transport contract separately and verify serializers/frameworks; avoid accidentally exposing Optional's internal wrapper structure in public JSON.

## 9. Testing Return Contracts

A solid test suite for `Optional<User> findById(String id)` should cover:

| Case | Expectation | Why |
|---|---|---|
| Valid ID that exists | `Optional` holds the right object | Verifies the success branch |
| Valid ID that is absent | `Optional.empty()` | Matches "not found" semantics |
| Null ID | Input error per contract | Does not confuse invalid input with "no user" |
| Database/network error | Specific error, not swallowed into empty | Does not hide system errors |
| Returned value | **Never a `null Optional`** | Callers can safely use Optional APIs |
| Mapper returns null | `map(...)` yields empty | Verifies transformation semantics |
| Function already returns Optional | `flatMap(...)` does not nest Optionals | Keeps signature clean |
| Stream containing multiple Optionals | `flatMap(Optional::stream)` drops empty results | Produces no nulls in stream |

In JUnit or equivalent test frameworks, compare using `assertEquals(Optional.empty(), actual)` or check `actual.isEmpty()`, **never `actual == Optional.empty()`**. To check a value, you can use `assertEquals(expected, actual.orElseThrow())` when the test guarantees a result must exist.

For contracts affected by business rules, add tests for access permissions, locked records, soft-deleted records, and timeout errors. Those behaviors do not automatically "come with Optional"; they must be defined by the API designer.

## 10. Common Design Mistakes

**Mistake 1 — Returning `null` instead of `Optional.empty()`.** The Optional signature loses its purpose and callers still get NPEs. Return a non-null Optional instance on every normal execution path.

**Mistake 2 — Using `Optional` for every method.** Empty `List<T>`, `void`, `boolean`, or dedicated result types often express intent better depending on the goal. Optional only states presence/absence of a single value; it does not replace all return types.

**Mistake 3 — Turning database errors into empty.** Callers mistakenly think "not found". System errors must be separated from non-existent results.

**Mistake 4 — Forcing callers to deal with `Optional<Optional<T>>`.** When a mapper already returns Optional, use `flatMap`, not `map`, to avoid unnecessary nested wrappers.

**Mistake 5 — Calling `get()` right after `findById` without checking.** If the ID is absent, the code throws an unintended `NoSuchElementException`. Use `orElseThrow` with a message/domain error when absence is an error, or handle the empty branch normally.

**Mistake 6 — Using `orElse(expensive())` assuming it is lazy.** Java evaluates method arguments before calling `orElse`. Use `orElseGet(() -> expensive())` when the fallback should run only when empty.

**Mistake 7 — Using Optional mechanically as fields or parameters.** Mapping, JSON, overloading, and call-site ergonomics issues can arise. Prefer return types; exceptions to this rule require rationale, invariants, and tests.

**Mistake 8 — Comparing Optionals with `==` or locking on Optional.** Optional is value-based; do not rely on identity or use it as a synchronization monitor.

**Mistake 9 — Assuming `Optional.empty()` always has the same meaning.** With `findActiveName`, empty could come from non-existence or inactivity. If callers must distinguish them, build a return type expressing multiple states.

**Mistake 10 — Changing `T` to `Optional<T>` without checking API compatibility.** This is a public signature change that breaks existing source callers and may break binary compatibility; plan an explicit API evolution strategy.

## 11. Practice Questions

1. An endpoint may or may not find an invoice. Should the repository layer return a nullable `Invoice` or `Optional<Invoice>`? When is returning empty valid?
2. Should a method listing all invoices for a customer normally return `Optional<List<Invoice>>` or `List<Invoice>`? Why?
3. When a database query times out, should you catch all exceptions and return `Optional.empty()`?
4. If `User.displayName()` returns `Optional<String>`, why should you use `flatMap(User::displayName)`?
5. Why does `findUser(null)` not necessarily have to return empty, even though `findUser("unknown")` returns empty?
6. If callers must distinguish "no user", "unauthorized", and "user found", does a single `Optional<User>` carry enough information?
7. An existing API returns `User`/null. Changing it to `Optional<User>` breaks which callers, and what is a sensible migration strategy?

**Suggested answers:**

1. `Optional<Invoice>` makes sense when not found is normal; infrastructure or permission errors must have separate policies.
2. `List<Invoice>`, because an empty list already represents zero items; use an outer Optional only when "no list" and "empty list" truly differ.
3. No. A timeout is a query failure, not equivalent to an absent result.
4. Because the mapper already returns Optional; `flatMap` maintains a single Optional layer.
5. A null ID is invalid input per contract; an unknown ID may be valid input that simply does not exist.
6. No. Use a multi-state result type or appropriate exceptions to preserve semantics.
7. Source callers must change how they handle the return value and binary callers may break compatibility; you can add a new API method, deprecate the old one on a schedule, and update tests.

## Summary

**Prefer `Optional<T>` as a return type when the absence of a single result is valid, yet `null` is error-prone.** Return `Optional.empty()` instead of a null Optional; distinguish "not found" from errors; usually return empty collections for multi-element queries; avoid using Optional as fields/parameters without good reason. Callers should leverage `map`, `flatMap`, `orElseGet`, `orElseThrow`, and `stream` rather than unconditional `get()`. API signatures, contract docs, error policies, and tests must remain consistent.

### Official Documentation Still Applicable

- [Oracle Java SE 26 — Optional: API Note, return type purpose, and methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 26 — OptionalInt](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html)
- [Oracle Java SE 26 — OptionalLong](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalLong.html)
- [Oracle Java SE 26 — OptionalDouble](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalDouble.html)
- [Oracle Java SE 26 — Stream.findFirst/findAny and Stream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — CompletionStage](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
