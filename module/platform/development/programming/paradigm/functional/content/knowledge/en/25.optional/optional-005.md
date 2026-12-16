# or, orElseThrow, and Designing Fallback or Failure Branches

A lookup operation in Java does not always find a value: a user may not have set a display language, a repository may have no custom configuration, or a discount code may not exist. `Optional<T>` allows representing **present** or **absent** directly in the signature instead of forcing every call site to guess the meaning of `null`. When a value is absent, the next step must be designed intentionally: **try another source**, **use a default**, **propagate the missing state**, or **fail with an explicit error**.

In Java, `Optional.or(...)` and `Optional.orElseThrow(...)` serve **two distinct decisions**:

- `or`: if the current Optional is empty, **try a fallback branch that also returns Optional**. The final result still has type `Optional<T>`; if every branch finds nothing, the outcome can still be `Optional.empty()`.
- `orElseThrow`: if the Optional is empty, **terminate the branch with an exception**. If present, it returns `T`; if absent, there is no normal return value.

This distinction matters more than memorizing method names. A value that is **allowed to be missing** should not be turned into an error arbitrarily; conversely, a **required** value should not be replaced by fake data just to keep code moving. This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting branch selection with higher-order functions, laziness of `Supplier` callbacks, composition, side effects, and boundary error design.

The examples use **Java 17** and the standard `java.util.Optional` API. `Optional.or` was added in Java 9; zero-argument `Optional.orElseThrow()` in Java 10, while the overload taking an exception supplier has existed since Java 8. Snippets marked as illustrative may need to be placed in a matching method/class context to compile; complete class examples with a `main` method can be run standalone.

## Learning Objectives

After this lesson, you will be able to:

1. Explain `Optional<T>` as a model of **presence/absence** of a value, not a catch-all wrapper for every system error.
2. Read accurately the signature and semantics of `or(Supplier<? extends Optional<? extends T>>)`.
3. Distinguish `or`, `orElse`, `orElseGet`, and both forms of `orElseThrow` by **result type**, evaluation timing, and failure contract.
4. Design prioritized fallback source chains without running backup tasks when a value already exists.
5. Choose the right boundary to convert not-found status into an exception or a typed error.
6. Avoid turning connection errors, authorization errors, malformed data, or timeouts into `Optional.empty()` without justification.
7. Combine `map`, `flatMap`, `filter`, and `or` without introducing unnecessary `Optional<Optional<T>>`.
8. Test primary branches, fallback branches, failures, laziness, and exceptions raised by callbacks.
9. Evaluate concurrency, performance, and clarity issues, and avoid hidden side effects when applying fallback branches.

## 1. First: "Not Found" Differs from "Could Not Execute"

Suppose we look up a user's UI language:

```java
import java.util.Optional;

Optional<String> preferredLanguage = Optional.empty();
```

`Optional.empty()` can be a **valid outcome**: the user has not saved a preference, and the UI is permitted to select a default language. Yet there are very different scenarios:

- The database query succeeded and confirmed **there is no custom setting**.
- The database server **lost connection**, so we do not know whether a custom setting exists.
- The returned data contains a **malformed language code**, requiring an error or re-check.
- The user **lacks permission** to view the target's configuration.

Only the first scenario naturally corresponds to the **absent value** state. The others are access errors, data errors, or contract violations.

Minimal model:

```text
Read data from source
        |
        +-- Succeeded, value present --------> Optional.of(value)
        |
        +-- Succeeded, no value found -------> Optional.empty()
        |
        +-- Failed to read / invalid data ---> Separate error channel
```

That separate error channel can be a categorized exception or a type like `Result<Error, Optional<Value>>` if the system treats errors as data. `Optional` only models **one dimension of absence**; it does not record **why** an operation failed.

This is the premise behind every decision to use `or` and `orElseThrow`: apply them only after defining **what "empty" means** in the domain.

## 2. Reviewing the `Optional<T>` Contract

Java's `Optional<T>` is a container holding **0 or 1 non-`null` value**. `Optional.of(null)` cannot be created; it throws `NullPointerException`. `Optional.ofNullable(x)` yields `empty` when `x == null`.

```java
import java.util.Optional;

class OptionalBasics {
    public static void main(String[] args) {
        Optional<String> found = Optional.of("vi");
        Optional<String> missing = Optional.empty();
        Optional<String> fromNullable = Optional.ofNullable(null);

        System.out.println(found.isPresent());       // true
        System.out.println(missing.isPresent());     // false
        System.out.println(fromNullable.isPresent()); // false
    }
}
```

Do not confuse `Optional<String>` with `String`:

| Type | Characteristics | Design meaning |
| --- | --- | --- |
| `String` | May be a `null` reference if uncontrolled | Recipient must rely on contract/validation |
| `Optional<String>` | Present or absent `String` state explicitly modeled | Appropriate for queries allowed to return "not found" |
| `Result<Error,String>` or exception | Expresses success/failure with reason | Appropriate when errors must be distinguished |
| `Result<Error,Optional<String>>` | Distinguishes read error, not found, value present | Appropriate when all three outcomes matter |

Not every field in a program should use `Optional`. In many Java APIs, `Optional` is mainly useful as a **return type**. For data fields, parameters, and objects using ORM/serialization, weigh library contracts, performance, and appropriate domain representation.

### 2.1. Methods Returning `Optional` Are More Transparent Than Returning `null`

```java
import java.util.Map;
import java.util.Optional;

class LanguageRepository {
    private final Map<String, String> languages = Map.of(
        "u-1", "vi",
        "u-2", "en"
    );

    Optional<String> findLanguage(String userId) {
        return Optional.ofNullable(languages.get(userId));
    }
}
```

This is an **in-memory** repository: `Map.get` returns `null` when there is no mapping, and the example consistently converts `null` to `Optional.empty()`. With a real database, **query failures must not automatically turn into empty**; keep a separate error channel.

## 3. Comparing Common Branch-Selection Methods

Look at the **result type** before choosing a method:

| Method | When present | When empty | Result type |
| --- | --- | --- | --- |
| `or(supplierOfOptional)` | Keeps current Optional | Invokes supplier for another Optional | `Optional<T>` |
| `orElse(value)` | Returns current value | Returns `value` argument | `T` |
| `orElseGet(supplier)` | Returns current value | Invokes supplier to get `T` | `T` |
| `orElseThrow()` | Returns current value | Throws `NoSuchElementException` | `T` on success |
| `orElseThrow(exceptionSupplier)` | Returns current value | Invokes supplier then throws exception | `T` on success |

Result selection diagram:

```text
             Optional<T> current
                     |
               Value present?
                /         \
              Yes          No
              |             |
          Use value    Choose policy:
                        or          -> another Optional<T>
                        orElse      -> default T
                        orElseGet   -> T from Supplier<T>
                        orElseThrow -> exception
```

**Core idea of this lesson:** `or` means **try an alternative branch while still allowing absence**; `orElseThrow` means **a result is mandatory at this boundary**, and absence triggers failure. Both can appear deliberately in the same pipeline.

## 4. `or`: Fallback Branch Also Returns `Optional`

Condensed signature from the Java API:

```java
// Instance method on Optional<T>:
Optional<T> or(
    Supplier<? extends Optional<? extends T>> supplier
)
```

`Supplier` is a functional interface with a parameterless `get()` method. Here the supplier **must return a non-null Optional**; if the fallback branch also has no data, it can return `Optional.empty()`.

### 4.1. When the Primary Optional Has Data

```java
import java.util.Optional;

class OrWhenPresent {
    public static void main(String[] args) {
        Optional<String> primary = Optional.of("vi");

        Optional<String> resolved = primary.or(() -> {
            System.out.println("Reading fallback...");
            return Optional.of("en");
        });

        System.out.println(resolved.orElseThrow()); // vi
        // Does not print "Reading fallback..."
    }
}
```

Because `primary` already holds a value, **the supplier is not called**. If the supplier builds a database query, skipping it saves I/O, though remember that a database query itself does not become a pure function merely by sitting inside a lambda.

### 4.2. When the Primary Optional Is Empty

```java
import java.util.Optional;

class OrWhenEmpty {
    public static void main(String[] args) {
        Optional<String> primary = Optional.empty();

        Optional<String> resolved = primary.or(
            () -> Optional.of("en")
        );

        System.out.println(resolved); // Optional[en]
    }
}
```

The result of `or` is still **`Optional<String>`**, not `String`. If the fallback branch also has no data:

```java
Optional<String> resolved = Optional.<String>empty()
    .or(Optional::empty);

System.out.println(resolved); // Optional.empty
```

This is the key difference from `orElse`: `or` **does not require producing a `T`**. It lets us describe alternative sources without fabricating dummy defaults.

### 4.3. The Supplier Must Return a **Non-Null** Optional

```java
import java.util.Optional;

class BadOrSupplier {
    public static void main(String[] args) {
        Optional<String> none = Optional.empty();

        // Do not do this:
        // none.or(() -> null); // NullPointerException.

        Optional<String> legitimateAbsence = none.or(
            Optional::empty
        );
        System.out.println(legitimateAbsence); // Optional.empty
    }
}
```

If the supplier returns `null`, `Optional.or` throws `NullPointerException` **when the supplier has to run**, rather than turning `null` into `Optional.empty()`. If the `Supplier` object itself is `null`, `or` also violates its contract and can throw `NullPointerException` immediately upon invocation. Avoid abusing `null` as a third signal in an Optional API.

## 5. Chaining `or`: Trying Multiple Prioritized Sources

Suppose an application resolves UI language according to these rules:

1. Prefer the user's own chosen language.
2. If not set, use the organization's configured language.
3. If still not set, use the application default language.

The sources can be represented by functions returning Optional:

```java
import java.util.Map;
import java.util.Optional;

class LanguageSettings {
    private static final Map<String, String> USER =
        Map.of("u-1", "vi");
    private static final Map<String, String> ORGANIZATION =
        Map.of("org-1", "en");

    static Optional<String> fromUser(String userId) {
        return Optional.ofNullable(USER.get(userId));
    }

    static Optional<String> fromOrganization(String organizationId) {
        return Optional.ofNullable(ORGANIZATION.get(organizationId));
    }

    static Optional<String> fromApplication() {
        return Optional.of("en-US");
    }

    static Optional<String> chooseLanguage(
        String userId,
        String organizationId
    ) {
        return fromUser(userId)
            .or(() -> fromOrganization(organizationId))
            .or(LanguageSettings::fromApplication);
    }

    public static void main(String[] args) {
        System.out.println(chooseLanguage("u-1", "org-1"));
        // Optional[vi]

        System.out.println(chooseLanguage("u-unknown", "org-1"));
        // Optional[en]

        System.out.println(chooseLanguage("u-unknown", "org-unknown"));
        // Optional[en-US]
    }
}
```

This is a **prioritized fallback chain**:

```text
fromUser(id)
    |
    +-- present --> use that value; skip remaining sources
    |
    +-- empty --> fromOrganization(orgId)
                         |
                         +-- present --> use organization value
                         |
                         +-- empty --> fromApplication()
                                            |
                                            +-- present --> use default
                                            |
                                            +-- empty --> can still be absent
```

Adding another branch is very clear:

```java
return fromUser(userId)
    .or(() -> fromOrganization(organizationId))
    .or(LanguageSettings::fromApplication);
```

All branches may **yield no value** if the application allows it. Only the caller then decides whether remaining absence should become an error.

### 5.1. Does `or` Query All Three Sources Concurrently?

**No.** Suppliers are queried sequentially and only run when the preceding result is empty. This is **selection based on absence**, not a parallel execution mechanism.

If multiple network services must be queried concurrently to reduce latency, another async model is needed, such as `CompletableFuture` with explicit priority, timeout, and error-handling contracts. `Optional.or` is a synchronous Java operation; it spawns no threads and manages no scheduling.

### 5.2. Priority Order Is a Business Decision

Swapping `fromUser` and `fromOrganization` changes which language gets picked. If policy prioritizes personal choice, a "cosmetic refactor" that reorders branches breaks business behavior even though the code compiles.

When testing, verify **which sources are allowed to be called** when an earlier source already has a result, not just the final string.

## 6. `orElse`: Fallback Value Is **Computed Before the Call**

Consider:

```java
import java.util.Optional;

class OrElseEager {
    static String expensiveDefault() {
        System.out.println("Computing default");
        return "en";
    }

    public static void main(String[] args) {
        Optional<String> preferred = Optional.of("vi");

        String language = preferred.orElse(expensiveDefault());
        System.out.println(language); // vi

        // Still prints "Computing default".
    }
}
```

Why? Java evaluates **arguments passed to a method** before executing the method body. The expression `expensiveDefault()` runs **even when Optional already holds a value**, because `orElse` accepts **a `T` value**, not a callback to run when absent.

This is not a "bug" in `orElse`. If the fallback value is already at hand and cheap to compute:

```java
String language = preferred.orElse("en");
```

then `orElse` is completely clear and appropriate. Issues arise only when the fallback expression **is expensive, has side effects, or must not run unless needed**.

### 6.1. Anti-Pattern: Writing Fallback Data Inside `orElse`

```java
Optional<String> cached = Optional.of("vi");

// Wrong intent if createAndSaveDefault() writes to the database:
// String lang = cached.orElse(createAndSaveDefault());
```

The persistence function runs **before** `orElse` checks whether the default value is needed. This can create unnecessary records, duplicate operations, or unwanted side effects.

If creating the value should happen only when missing, use `orElseGet` or `or` depending on the **result type and business policy**.

## 7. `orElseGet`: Lazily Producing a **`T` Value**, Not an Optional

`orElseGet(Supplier<? extends T>)` takes a callback to create a **`T` value** when the Optional is empty:

```java
import java.util.Optional;

class OrElseGetLazy {
    static String expensiveDefault() {
        System.out.println("Computing default");
        return "en";
    }

    public static void main(String[] args) {
        Optional<String> preferred = Optional.of("vi");

        String first = preferred.orElseGet(
            OrElseGetLazy::expensiveDefault
        );
        System.out.println(first); // vi
        // Does not print "Computing default".

        String second = Optional.<String>empty()
            .orElseGet(OrElseGetLazy::expensiveDefault);
        System.out.println(second); // en
        // This time prints "Computing default".
    }
}
```

Direct comparison:

| Form | Fallback supplier/value returns | Returns to caller |
| --- | --- | --- |
| `opt.or(() -> Optional.of("en"))` | `Optional<String>` | `Optional<String>` |
| `opt.orElse("en")` | Existing `String` | `String` |
| `opt.orElseGet(() -> "en")` | `String` created when missing | `String` |

`orElseGet` also does not **enforce** at the API level that the supplier returns non-null: if it returns `null`, the result can be `null`, though that usually causes trouble when the application contract expects a valid `T`. By contrast, `or` requires the supplier to return a **non-null Optional object**.

**Selection rules:**

- Want to **try another source that might still lack data** → `or`.
- Want to **create a single default value when missing** → `orElseGet`.
- Already have a cheap, clear default value → `orElse`.

## 8. `orElseThrow()`: Failing by Default When Absent

If a step **cannot continue** when the value is empty, zero-argument `orElseThrow()` expresses that decision:

```java
import java.util.Optional;

class RequiredValue {
    public static void main(String[] args) {
        String available = Optional.of("vi").orElseThrow();
        System.out.println(available); // vi

        // Optional.<String>empty().orElseThrow();
        // Throws NoSuchElementException.
    }
}
```

With `Optional.empty()`, the no-arg overload throws `NoSuchElementException`. This is an unchecked exception, often appropriate for code with asserted **preconditions** or a missing case where the caller does not need a custom domain error type.

In real domains, however, **user not found** and **missing required system configuration** may need different handling paths. A generic `NoSuchElementException` may lack enough context if used indiscriminately.

### 8.1. Do Not Use `get()` Instead of an Explicit Contract

```java
Optional<String> lang = Optional.of("vi");

String a = lang.get();
String b = lang.orElseThrow();
```

Both return the value when present and throw `NoSuchElementException` when empty. Yet `orElseThrow()` communicates the **intent "fail if empty"** much better than `get()`. "Unwrapping at all costs" is a contextual decision and should not become a habit for every Optional.

### 8.2. An Error Is Not a Fallback Value

`orElseThrow` does **not** return `Optional.empty()`, `null`, or a default value. It aborts normal return flow with an exception when absent. If the domain allows "not found" as a normal outcome, **keep the Optional** or choose an appropriate fallback policy.

## 9. `orElseThrow(exceptionSupplier)`: Creating a Domain Error Only When Needed

Overload taking a supplier:

```java
// Conceptual signature on Optional<T>:
<X extends Throwable> T orElseThrow(
    Supplier<? extends X> exceptionSupplier
) throws X;
```

When Optional has a value, the supplier **does not run**. When empty, the supplier is invoked to construct the exception and the exception is thrown.

Example picking a business exception:

```java
import java.util.Map;
import java.util.Optional;

class UserNotFoundException extends RuntimeException {
    UserNotFoundException(String userId) {
        super("User not found: " + userId);
    }
}

class UserDirectory {
    private static final Map<String, String> USERS =
        Map.of("u-1", "An", "u-2", "Bình");

    static Optional<String> findName(String userId) {
        return Optional.ofNullable(USERS.get(userId));
    }

    static String requireName(String userId) {
        return findName(userId).orElseThrow(
            () -> new UserNotFoundException(userId)
        );
    }

    public static void main(String[] args) {
        System.out.println(requireName("u-1")); // An

        // requireName("u-missing");
        // Throws UserNotFoundException("User not found: u-missing").
    }
}
```

Here the lookup returns Optional because **a query may find nothing**. `requireName` defines a **strict contract**: the caller demands an existing name, which cannot be missing. Exception creation sits at **the boundary converting optional data into a required value**.

### 9.1. Contextual Exceptions Rather Than One Type for Every Error

`NoSuchElementException` can suffice for a simple internal calculation; larger systems often need domain-specific error codes/exceptions such as:

```java
final class MissingConfigurationException extends RuntimeException {
    MissingConfigurationException(String key) {
        super("Missing required configuration: " + key);
    }
}
```

Proper error types tell external adapters whether to return HTTP 404, flag misconfiguration, ask the user to re-enter input, or log a system incident. **Never map every `orElseThrow` to HTTP 500 by default** or every exception to HTTP 404; protocol mapping must follow application policy.

### 9.2. The Supplier Must Not Return Null

```java
import java.util.Optional;

Optional<String> empty = Optional.empty();

// Anti-pattern: supplier is called but fails to create a real exception.
// empty.orElseThrow(() -> null); // NullPointerException.
```

If the supplier returns `null` when the failure branch is hit, Java has no domain exception to throw and raises `NullPointerException`. Do not use `null` as a "no-error" exception.

### 9.3. The Supplier Is **Lazy**, Unlike Constructing an Exception as an Argument

```java
import java.util.Optional;

class LazyError {
    static IllegalStateException createException() {
        System.out.println("Creating error");
        return new IllegalStateException("Required value missing");
    }

    public static void main(String[] args) {
        Optional<String> available = Optional.of("ok");

        String result = available.orElseThrow(
            LazyError::createException
        );
        System.out.println(result); // ok
        // Does not print "Creating error".
    }
}
```

The supplier itself **is evaluated only when missing**. This avoids wasted work and lets error codes or exception instances carry accurate context at the decision point.

## 10. Combining `or` and `orElseThrow` at Boundaries

A useful pattern is **trying all valid sources**, then **requiring a value** when the business flow truly needs one:

```java
import java.util.Optional;

class RequiredLanguage {
    static Optional<String> userLanguage(String userId) {
        return Optional.empty();
    }

    static Optional<String> organizationLanguage(String orgId) {
        return Optional.of("en");
    }

    static String languageRequired(String userId, String orgId) {
        return userLanguage(userId)
            .or(() -> organizationLanguage(orgId))
            .orElseThrow(
                () -> new IllegalStateException(
                    "No usable language for request"
                )
            );
    }

    public static void main(String[] args) {
        System.out.println(languageRequired("u-1", "org-1")); // en
    }
}
```

Reading left to right:

```text
userLanguage(userId)
     |
     +-- present --> found String
     |
     +-- empty --> organizationLanguage(orgId)
                         |
                         +-- present --> found String
                         |
                         +-- empty --> throw IllegalStateException
```

**Meaning:** if the user source has no setting, try the organization; if the organization also has none, that is a **missing required configuration error** for this use case. If the application also has a fixed default value, `orElse("en-US")` can replace the exception **if policy permits**.

Each step expresses a different decision:

- `or`: **the fallback is still allowed to find nothing**.
- `orElseThrow`: **absence is no longer allowed** at this point.

Placing `orElseThrow` too early, before trying valid backup sources, loses the fallback capability. Placing it too late, after side effects that depend on the required value have occurred, creates hard-to-control failures.

### 10.1. Not Every Fallback Should Become a Default

Suppose a system processes user account IDs. If the target account does not exist, **quietly switching to a default account** can be a severe bug in access control and business correctness.

```java
// Anti-pattern when handling a resource that must match the exact ID:
// Account account = findAccount(requestedId)
//     .orElseGet(this::defaultAccount);
```

If the contract requires the account matching **`requestedId`**, return a "not found" error rather than substituting another account. Use fallbacks only when the sources are **equivalent alternatives** allowed by policy.

## 11. `map`, `flatMap`, `filter`, and `or` in One Pipeline

`Optional` can be viewed as a context holding at most one value:

- `map` transforms a present value with `Function<T,R>` while keeping the Optional context.
- `flatMap` chains a function `T → Optional<R>`, avoiding nested Optionals.
- `filter` drops a value failing `Predicate<T>`, producing empty when the condition is false.
- `or` selects a **fallback Optional** when the entire preceding result is empty.

### 11.1. Starting with Simple Transformations

```java
import java.util.Optional;

class NameMapping {
    public static void main(String[] args) {
        Optional<String> rawName = Optional.of("  An ");

        Optional<Integer> length = rawName
            .map(String::strip)
            .map(String::length);

        System.out.println(length); // Optional[2]
    }
}
```

`map` runs the mapper only when the Optional holds a value. If the mapper returns `null`, `Optional.map` turns the result into `Optional.empty()` per the API contract. Do not rely on this to **silently erase data bugs**, especially when `null` signals the callback broke its contract.

### 11.2. When a Transformation Also Returns Optional, Use `flatMap`

```java
import java.util.Optional;

class ParsePositive {
    static Optional<Integer> parsePositive(String text) {
        if (text == null) return Optional.empty();
        try {
            int parsed = Integer.parseInt(text);
            return parsed > 0
                ? Optional.of(parsed)
                : Optional.empty();
        } catch (NumberFormatException error) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        Optional<String> source = Optional.of("12");

        Optional<Optional<Integer>> nested =
            source.map(ParsePositive::parsePositive);

        Optional<Integer> flat =
            source.flatMap(ParsePositive::parsePositive);

        System.out.println(nested); // Optional[Optional[12]]
        System.out.println(flat);   // Optional[12]
    }
}
```

**Important:** `parsePositive` here has an explicit policy that "unparseable or non-positive" **is represented as absent**. For a form needing to distinguish "malformed" from "missing field", a type like `Result<ParseError,Integer>` is better; do not apply this snippet mechanically to swallow business errors.

### 11.3. Filter Then Try Another Branch

```java
import java.util.Optional;

class ApprovedName {
    static Optional<String> preferredName() {
        return Optional.of("   ");
    }

    static Optional<String> legalName() {
        return Optional.of("Nguyễn An");
    }

    static String displayName() {
        return preferredName()
            .map(String::strip)
            .filter(value -> !value.isEmpty())
            .or(ApprovedName::legalName)
            .orElse("User");
    }
}
```

Walkthrough:

1. `preferredName` is present, though it contains only whitespace.
2. `map(String::strip)` turns the string into `""`.
3. `filter` drops the empty value per **display-name policy**.
4. `or` tries `legalName`, using it if present.
5. `orElse` provides a generic label if neither name is usable.

Design point to decide: filtering with `filter` turns **"present but invalid"** into **"absent"**. This is good design only when the domain **intentionally permits fallback** for blank display names. For identity data, silently turning bad data into absence can hide bugs; use a typed error branch instead of `filter`.

## 12. Java APIs and Versions: Avoiding Overload Confusion

| API | Java version introduced | Result |
| --- | --- | --- |
| `Optional.orElse(T)` | Java 8 | `T` |
| `Optional.orElseGet(Supplier<? extends T>)` | Java 8 | `T` |
| `Optional.orElseThrow(Supplier<? extends X>)` | Java 8 | `T` or throws `X` |
| `Optional.or(Supplier<? extends Optional<? extends T>>)` | Java 9 | `Optional<T>` |
| `Optional.ifPresentOrElse(Consumer, Runnable)` | Java 9 | `void` |
| `Optional.stream()` | Java 9 | `Stream<T>` |
| `Optional.orElseThrow()` | Java 10 | `T` or `NoSuchElementException` |
| `Optional.isEmpty()` | Java 11 | `boolean` |

Tips to avoid confusion:

```java
import java.util.Optional;

Optional<String> opt = Optional.empty();

Optional<String> stillOptional =
    opt.or(() -> Optional.of("fallback"));

String unwrapped =
    opt.orElseGet(() -> "fallback");

String required =
    opt.orElseThrow(() -> new IllegalArgumentException("missing"));
```

The three variables have **crucially different** types: `stillOptional` is an Optional; `unwrapped` and `required` are Strings when the method finishes normally.

`ifPresentOrElse` is **not** a variant of `orElse` that returns a value. It accepts **two actions** (`Consumer` when present, `Runnable` when empty) and returns `void`. Useful for orchestrating effects, not for producing a value to compose further:

```java
Optional.of("vi").ifPresentOrElse(
    value -> System.out.println("Found: " + value),
    () -> System.out.println("Missing")
);
```

In the core data-transformation layer, prefer pipelines returning clear values or error types rather than declaring a mutable variable outside the lambda and assigning it inside `ifPresentOrElse`.

## 13. A Complete Domain Example: Resolving a Valid Notification Template

Suppose a system has three levels of notification templates:

1. User's personal template.
2. Organization's template.
3. Product's default template.

The use case has two independent requirements:

- If a level **has no record**, moving to the next level is allowed.
- If a record **is present but has invalid data**, do not silently fall back to another template; report a configuration error so operators can fix it.

Therefore, we must **distinguish missing from invalid**, instead of applying `filter(valid)::or(fallback)` to everything.

### 13.1. Designing an Immutable Value Object

```java
import java.util.Objects;

record Template(String subject, String body) {
    Template {
        Objects.requireNonNull(subject, "subject");
        Objects.requireNonNull(body, "body");

        subject = subject.strip();
        if (subject.isEmpty() || body.isBlank()) {
            throw new IllegalArgumentException(
                "Template subject/body must not be blank"
            );
        }
    }
}
```

Once a `Template` is successfully created via this constructor, it has a **non-empty subject** and a **non-blank body**. An invalid record cannot become a valid Template. This is an invariant checkable from the object's own data without I/O.

### 13.2. Illustrative In-Memory Repository

```java
import java.util.Map;
import java.util.Optional;

final class TemplateStore {
    private final Map<String, Template> personal;
    private final Map<String, Template> organization;
    private final Optional<Template> global;

    TemplateStore(
        Map<String, Template> personal,
        Map<String, Template> organization,
        Optional<Template> global
    ) {
        this.personal = Map.copyOf(personal);
        this.organization = Map.copyOf(organization);
        this.global = java.util.Objects.requireNonNull(global);
    }

    Optional<Template> forUser(String userId) {
        return Optional.ofNullable(personal.get(userId));
    }

    Optional<Template> forOrganization(String orgId) {
        return Optional.ofNullable(organization.get(orgId));
    }

    Optional<Template> globalDefault() {
        return global;
    }
}
```

This is an **in-memory** source; it is built from valid `Template` instances and uses maps unmodifiable via the result API. In a real program, the database adapter must **decode and validate** data before constructing `Template`; if data is corrupted or the connection fails, it must emit an **error** rather than returning `Optional.empty()`.

### 13.3. Separating Lookup and Required Retrieval

```java
import java.util.Optional;

class TemplateNotFoundException extends RuntimeException {
    TemplateNotFoundException(String userId, String organizationId) {
        super(
            "No template for user " + userId +
            " or organization " + organizationId
        );
    }
}

final class TemplateResolver {
    private TemplateResolver() {}

    static Optional<Template> findTemplate(
        TemplateStore store,
        String userId,
        String organizationId
    ) {
        return store.forUser(userId)
            .or(() -> store.forOrganization(organizationId))
            .or(store::globalDefault);
    }

    static Template requireTemplate(
        TemplateStore store,
        String userId,
        String organizationId
    ) {
        return findTemplate(store, userId, organizationId)
            .orElseThrow(
                () -> new TemplateNotFoundException(
                    userId, organizationId
                )
            );
    }
}
```

`findTemplate` keeps the **present or absent** channel; `requireTemplate` establishes the **required** boundary. Both methods can serve different use cases:

```java
import java.util.Map;
import java.util.Optional;

class TemplateDemo {
    public static void main(String[] args) {
        TemplateStore store = new TemplateStore(
            Map.of("u-1", new Template("Hello", "Personal content")),
            Map.of("org-1", new Template("Org news", "Shared content")),
            Optional.of(new Template("Default", "Default content"))
        );

        Template personal = TemplateResolver.requireTemplate(
            store, "u-1", "org-1"
        );
        System.out.println(personal.subject()); // Hello

        Template organizational = TemplateResolver.requireTemplate(
            store, "u-unknown", "org-1"
        );
        System.out.println(organizational.subject()); // Org news

        Template global = TemplateResolver.requireTemplate(
            store, "u-unknown", "org-unknown"
        );
        System.out.println(global.subject()); // Default
    }
}
```

Snippets 13.1 through 13.3 form **one combined example**; place the classes and records in the same package to compile. There is no real database here: we are focusing on **branch-selection rules**. If I/O is introduced in adapters, the resolution function above is no longer a pure computation overall; effects must be separated or modeled via ports.

### 13.4. When a Source Lacks Data vs When a Source Fails

Suppose a personal record is structurally broken and cannot construct a `Template`. A wrong handling pattern is:

```java
// Anti-pattern: masking a data error as missing template:
// try {
//     return Optional.of(decodeTemplate(rawRecord));
// } catch (Exception any) {
//     return Optional.empty();
// }
```

Because the source returned corrupted data, the system **did find a record** yet **failed to process it**. That is not "no personal template configured". Turning it into `empty` triggers the fallback branch and conceals a data error.

Better design: let the decoder throw a clearly typed exception or return `Result<TemplateDecodeError, Template>`; the orchestration layer classifies the error and stops or alerts operations. Return `Optional.empty()` only when the query succeeded **and no record existed**.

## 14. Do Not Confuse Fallback with Catch-All Error Recovery

Consider a repository operating over the network:

```java
import java.util.Optional;

interface RemoteDirectory {
    Optional<String> findUserLabel(String userId);
}
```

This signature works when the implementation **raises query errors** as exceptions and uses Optional solely for successful search outcomes. Yet readers need an explicit contract:

- If found, return `Optional.of(label)`.
- If the query succeeded and nothing was found, return `Optional.empty()`.
- If timed out, permission denied, or unreachable, **do not return empty by default**; report the error through a separate channel.

### 14.1. Anti-Pattern That Drops Information

```java
// Wrong if ignoring all connection failures:
// Optional<String> findUserLabel(String userId) {
//     try {
//         return remoteApi.lookup(userId);
//     } catch (RuntimeException error) {
//         return Optional.empty();
//     }
// }
```

If called as:

```java
// findUserLabel("u-1")
//     .or(() -> backup.findUserLabel("u-1"))
//     .orElseThrow(...)
```

a primary-source disconnect is interpreted as **not found**. Sometimes that is a deliberately chosen availability policy (*degraded mode*), yet it must be an explicit decision: could backup data be stale, could access permissions differ, and must the app warn that the source is unreliable?

If the domain requires **authoritative data from the primary source**, falling back after a network failure is not automatically safe.

### 14.2. Representing Three Outcomes with a Result Type

To distinguish all three outcomes without exceptions for expected errors, you can define:

```java
import java.util.Optional;

record ReadFailure(String code) {}

sealed interface FetchResult<T>
    permits FetchResult.Success, FetchResult.Failure {

    record Success<T>(Optional<T> value)
        implements FetchResult<T> {}

    record Failure<T>(ReadFailure reason)
        implements FetchResult<T> {}
}
```

Sample results:

```java
FetchResult<String> found =
    new FetchResult.Success<>(Optional.of("vi"));

FetchResult<String> missing =
    new FetchResult.Success<>(Optional.empty());

FetchResult<String> unavailable =
    new FetchResult.Failure<>(
        new ReadFailure("REMOTE_TIMEOUT")
    );
```

Clear contract:

```text
FetchResult<String>
  |
  +-- Success(Optional.of("vi")) --> Data present
  |
  +-- Success(Optional.empty())  --> Succeeded, not found
  |
  +-- Failure(ReadFailure)       --> Failed to read data
```

With this type, we cannot **call `Optional.or` directly on the whole `FetchResult`**, since `or` handles only Optional's empty case. To implement a policy "try source B when source A finds nothing, but report an error if A timed out", we write an orchestration helper that **branches on the result**:

```java
import java.util.function.Supplier;

final class FetchFallback {
    private FetchFallback() {}

    static <T> FetchResult<T> fallbackOnAbsence(
        FetchResult<T> first,
        Supplier<FetchResult<T>> second
    ) {
        java.util.Objects.requireNonNull(first, "first");

        if (first instanceof FetchResult.Failure<?>) {
            return first; // Do not turn errors into missing data.
        }

        if (first instanceof FetchResult.Success<?> success
            && success.value().isPresent()) {
            return first; // Value already present.
        }

        return java.util.Objects.requireNonNull(
            second.get(),
            "fallback result"
        );
    }
}
```

This is a **errors-as-data** design example, not a method that needs to exist on `java.util.Optional`. It shows that **fallback policies must understand error semantics**, whereas `Optional.or` deliberately solves only the "present/absent" dimension.

### 14.3. Not Every Error Should Be Retried

A timeout may be transient; a `403` authorization error usually must not "try another source" to bypass access control. Schema-invalid data may require fixing the source, not infinite retries.

A sound policy distinguishes:

| Case | Action usually worth considering |
| --- | --- |
| Query succeeded, not found | Fallback by priority order if permitted |
| Query succeeded, value present | Use immediately; skip backup sources |
| Transient timeout | Retry/report error/circuit breaker per policy, **do not default to empty** |
| Authorization failure | Stop and enforce security handling |
| Record exists but violates schema | Report data error/investigate, do not treat as absent |
| Required value missing across all sources | `orElseThrow` or return typed error at appropriate boundary |

## 15. Checked Exceptions in `orElseThrow` and Suppliers

Java has two main exception groups in type contracts: checked exceptions requiring declaration/handling and unchecked exceptions such as `RuntimeException`.

The supplier overload of `Optional.orElseThrow` is defined generically:

```java
// Condensed signature:
<X extends Throwable> T orElseThrow(
    Supplier<? extends X> exceptionSupplier
) throws X;
```

Because of `throws X`, this method can throw a **checked exception** if the callback creates one:

```java
import java.io.FileNotFoundException;
import java.util.Map;
import java.util.Optional;

class ConfigurationReader {
    static Optional<String> find(String key) {
        return Optional.ofNullable(
            Map.of("language", "vi").get(key)
        );
    }

    static String required(String key)
        throws FileNotFoundException {

        return find(key).orElseThrow(
            () -> new FileNotFoundException(
                "Missing configuration key: " + key
            )
        );
    }
}
```

This illustrates **the checked-exception type mechanism**; `FileNotFoundException` is domain-appropriate only when expressing a missing file/resource. For in-memory configuration, use a dedicated domain exception rather than misnaming the failure.

### 15.1. Difference Between an Exception-Creating Supplier and an I/O Supplier

In `orElseThrow`, the supplier only needs to **instantiate an exception object**; it does not read files or the network. If a fallback reads a file where the read itself can throw checked `IOException`, a lambda passed directly to `or`/`orElseGet` cannot throw a checked exception beyond `Supplier.get()`'s signature:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

class CheckedFallback {
    static Optional<String> readMaybe(Path path)
        throws IOException {
        if (Files.notExists(path)) return Optional.empty();
        return Optional.of(Files.readString(path));
    }

    static Optional<String> choose(Path primary, Path backup)
        throws IOException {
        Optional<String> first = readMaybe(primary);

        if (first.isPresent()) {
            return first;
        }

        // Direct call so IOException can be declared:
        return readMaybe(backup);
    }
}
```

The snippet intentionally uses `if` instead of `first.or(() -> readMaybe(backup))` because the lambda body can throw checked `IOException`, which `Supplier.get()` does not declare. Other options include adapters converting failures to `Result` or `UncheckedIOException` per design contract, yet **never swallow `IOException` just to make a callback match a signature**.

**Race-condition note:** `Files.notExists(path)` followed by `Files.readString(path)` is not atomic; the file may be deleted or replaced between the two steps. The example primarily illustrates checked exceptions, not a complete solution for separating missing files from I/O errors. Real applications typically attempt to open/read and classify `NoSuchFileException` appropriately.

## 16. Asynchronicity: `Optional.or` Is Not a `CompletableFuture` Method

`Optional.or` is a **synchronous** selection: the supplier is called only when the Optional is empty. If a source returns `CompletableFuture<Optional<T>>`, `or` cannot be invoked directly on `CompletableFuture` without handling the async context.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

class AsyncLookup {
    static CompletableFuture<Optional<String>> primary() {
        return CompletableFuture.completedFuture(Optional.empty());
    }

    static CompletableFuture<Optional<String>> backup() {
        return CompletableFuture.completedFuture(Optional.of("en"));
    }

    static CompletableFuture<Optional<String>> choose() {
        return primary().thenCompose(found ->
            found.isPresent()
                ? CompletableFuture.completedFuture(found)
                : backup()
        );
    }

    public static void main(String[] args) {
        System.out.println(choose().join()); // Optional[en]
    }
}
```

`thenCompose` chains the next async computation without creating `CompletableFuture<CompletableFuture<...>>`. It executes the `backup()` branch **only after** `primary()` completes **normally with Optional.empty()**.

If `primary()` **completes exceptionally**, `thenCompose`'s callback does not run on the success path; the resulting future retains the error state instead of interpreting it as not found. If the application wants to fall back **after specific errors**, use another policy such as `handle`/`exceptionallyCompose` with error classification, noting the risk of stale fallback data.

### 16.1. Requiring a Value After Selection Completes

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> required = AsyncLookup.choose()
    .thenApply(optional -> optional.orElseThrow(
        () -> new IllegalStateException("No language available")
    ));
```

Here an exception thrown inside the stage causes `CompletableFuture` to complete exceptionally. Callers invoking `join()` will receive the corresponding `CompletionException`; async errors must be handled according to application contracts.

**Do not conflate the two concepts:** `Optional.or` branches on **value absence**; `CompletableFuture` represents **a computation that will complete or fail later**. When combining them, define explicit policies for both dimensions.

## 17. Concurrency and Mutable State Across Sources

An `or` chain often expresses "check A, and if absent, check B". If data resides in two sources whose state mutates over time, the outcome is not guaranteed to be a consistent snapshot of the whole system.

Example:

```text
10:00:00.000  Read personal source -> absent
10:00:00.010  User updates personal configuration
10:00:00.020  Read organization source -> "en"

Pipeline result -> "en"
Yet by the time the result returns, personal already holds "vi".
```

This does not violate `Optional.or` semantics: it faithfully reflects **the results returned by each source at each step**. For domains requiring a consistent snapshot, transactions, versioning, or an explicit read-timestamp contract are required.

### 17.1. Fallback and Idempotency

If the fallback branch only **reads**, the main risk is stale or inconsistent data. If the fallback branch **creates and writes** resources, risks also include duplicate creation, double writes, or unwanted side effects when two concurrent requests both observe empty.

```java
// Anti-pattern if two requests both see "not found" and create records:
// Optional<UserConfig> config = findConfig(userId)
//     .or(() -> Optional.of(createAndSaveConfig(userId)));
```

`or` guarantees the supplier does not run **within a single call when the Optional is present**, but it does not synchronize across different requests. If you need "create at most one record per userId", use uniqueness constraints, transactions, conditional upserts, or idempotency at the persistence layer.

### 17.2. Laziness Does Not Mean Side-Effect-Free

A callback `() -> remoteApi.lookup(...)` only **defers I/O**; it does not eliminate I/O. To achieve pure functions where possible, pass **already-read results** into decision functions:

```java
import java.util.Optional;

final class PureChoice {
    static Optional<String> choose(
        Optional<String> personal,
        Optional<String> organization
    ) {
        // Two existing facts: reads no external state.
        return personal.or(() -> organization);
    }
}
```

Given two immutable input Optionals, `choose` yields deterministic results with no repository needed. If you want to skip reading the organization when personal data exists, the orchestration layer can handle **on-demand I/O selection**, while the priority rule remains described by an independently testable function.

## 18. Performance and Readability

You do not need `or` everywhere merely because the API exists. These choices carry different costs and readability:

| Need | Usually reasonable expression | Note |
| --- | --- | --- |
| Default is a cheap literal | `orElse("vi")` | No supplier allocation needed |
| Default requires computation or I/O | `orElseGet(this::createDefault)` | Runs only when missing; control effects |
| Another source may also lack data | `or(this::findBackup)` | Result remains Optional |
| Required after valid sources | `orElseThrow(this::missingError)` | Exception type must match semantics |
| Multi-branch flow with typed errors | `if`/`switch` on `Result`/discriminated type | Often clearer than complex Optional chains |
| Query throws checked exceptions | Explicit `if` or result adapter | `Supplier.get()` declares no checked exceptions |

### 18.1. Do Not Optimize by Guesswork

A lambda/method reference passed to `or` has creation and invocation costs in the execution model, though the compiler/JVM can optimize them. Do not claim `or` is always faster or slower than an `if` without measuring on real workloads. Usually far more important is **reducing unnecessary I/O** and avoiding backup suppliers when the primary value already exists.

### 18.2. Split Expressions If Chains Grow Too Long

A chain across multiple sources interleaving checks, normalization, and error handling can become hard to read:

```java
Optional<String> selected = first()
    .map(String::strip)
    .filter(s -> !s.isBlank())
    .or(() -> second())
    .or(() -> third());
```

You do not have to cram everything into one expression. Naming `normalizedPersonal`, `organizationLanguage`, or extracting a helper `chooseAllowedLanguage` with a clear contract helps readers see **why a fallback exists** and **when an error must be raised**.

### 18.3. Do Not Use `Optional` to Patch Over Unclear Null Contracts

An API such as `Optional<String> load()` that occasionally returns `null` instead of `Optional.empty()` is **breaking its contract**. If callers have to write:

```java
// Anti-pattern: risk of load() returning null
// Optional<String> actual = Optional.ofNullable(load())
//     .flatMap(java.util.function.Function.identity());
```

defensively, fix **the source API itself** or its adapter rather than scattering complex workarounds across layers.

## 19. Testing: Verifying Value, Invoked Branches, and Error Types

With `or` and `orElseThrow`, checking only "the final value is right" is sometimes insufficient: a fallback branch might be invoked mistakenly, causing extra I/O while returning the same value. Test **laziness** and **invocation order**.

### 19.1. Present Value Does Not Invoke Fallback

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class OptionalOrTests {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void presentSkipsFallback() {
        AtomicInteger calls = new AtomicInteger();

        Optional<String> result = Optional.of("vi").or(() -> {
            calls.incrementAndGet();
            return Optional.of("en");
        });

        check(result.orElseThrow().equals("vi"), "Wrong result");
        check(calls.get() == 0, "Fallback must not run");
    }

    static void missingCallsFallbackOnce() {
        AtomicInteger calls = new AtomicInteger();

        Optional<String> result = Optional.<String>empty().or(() -> {
            calls.incrementAndGet();
            return Optional.of("en");
        });

        check(result.orElseThrow().equals("en"), "Wrong fallback");
        check(calls.get() == 1, "Fallback must run once");
    }

    public static void main(String[] args) {
        presentSkipsFallback();
        missingCallsFallbackOnce();
        System.out.println("PASS");
    }
}
```

`AtomicInteger` here is solely a **test tool to record call counts**. The callback has a side effect for observation; that is not a recommendation to put mutable counters inside pure domain logic.

### 19.2. Testing Fallback Branch Order

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

class OrderTests {
    public static void main(String[] args) {
        List<String> called = new ArrayList<>();

        Optional<String> result = Optional.<String>empty()
            .or(() -> {
                called.add("organization");
                return Optional.empty();
            })
            .or(() -> {
                called.add("application");
                return Optional.of("vi");
            })
            .or(() -> {
                called.add("never");
                return Optional.of("unused");
            });

        if (!result.equals(Optional.of("vi"))) {
            throw new AssertionError("Wrong result");
        }
        if (!called.equals(List.of("organization", "application"))) {
            throw new AssertionError("Wrong fallback order: " + called);
        }
    }
}
```

Once the second source returns a value, the third source is not called. With real database/HTTP APIs, this is an important behavioral invariant regarding **priority order and cost**.

### 19.3. Testing That `orElseThrow` Constructs Errors Only When Empty

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class ThrowTests {
    public static void main(String[] args) {
        AtomicInteger errorsConstructed = new AtomicInteger();

        String value = Optional.of("ok").orElseThrow(() -> {
            errorsConstructed.incrementAndGet();
            return new IllegalStateException("missing");
        });

        if (!"ok".equals(value) || errorsConstructed.get() != 0) {
            throw new AssertionError("Error supplier ran too early");
        }

        try {
            Optional.<String>empty().orElseThrow(() -> {
                errorsConstructed.incrementAndGet();
                return new IllegalStateException("missing");
            });
            throw new AssertionError("Expected missing exception");
        } catch (IllegalStateException expected) {
            if (!"missing".equals(expected.getMessage())) {
                throw new AssertionError("Wrong exception");
            }
        }

        if (errorsConstructed.get() != 1) {
            throw new AssertionError("Error supplier must run once");
        }
    }
}
```

### 19.4. State Test Matrix

| Input / scenario | Expected result |
| --- | --- |
| `Optional.of("vi").or(...)` | Keeps `vi`; does not call supplier |
| `Optional.empty().or(() -> Optional.of("en"))` | `Optional[en]` |
| Multiple sources all empty | Result remains empty until caller decides how to handle |
| Supplier of `or` returns `null` | `NullPointerException` when supplier must be evaluated |
| `Optional.of("vi").orElse(expensive())` | `expensive()` **is evaluated** before entering `orElse` |
| `Optional.of("vi").orElseGet(expensiveSupplier)` | Does not call supplier |
| `Optional.empty().orElseGet(...)` | Calls supplier and returns `T` |
| `Optional.of("vi").orElseThrow(...)` | Returns `vi`; does not construct exception |
| `Optional.empty().orElseThrow()` | `NoSuchElementException` |
| `Optional.empty().orElseThrow(() -> new DomainError(...))` | Throws exact `DomainError` type |
| Primary source fails connection | Does not default to entering `or` as an `Optional.empty()` |
| Primary source has record violating schema | Reports data error, does not silently turn into empty |
| Fallback authorized but lacks data | Can try next source or end empty |
| Fallback is a write under contention | Requires transaction/idempotency tests beyond Optional selection |

### 19.5. Unit Tests Do Not Prove I/O Consistency

Unit tests for source-selection logic prove **which branch is taken** for given Optionals. They do not prove the database always supplies consistent snapshots, prevents duplicate creation, or avoids permission leaks. Those properties require integration tests, transaction design, and concurrency testing against real infrastructure.

## 20. Reasoning Laws and Limits of Fallbacks

When callbacks are **pure** and return proper types, `or` can be reasoned about as an operator **taking the first present value**:

```text
firstPresent(a, b) =
    a, if a is present
    b, if a is absent
```

Here `a` and `b` are two existing `Optional<T>` instances; the expression:

```java
import java.util.Optional;

static <T> Optional<T> firstPresent(
    Optional<T> a,
    Optional<T> b
) {
    return a.or(() -> b);
}
```

### 20.1. Empty Optional Acts as the Identity Element for Selection

\[
\mathrm{firstPresent}(\mathrm{empty}, a)=a,
\]

\[
\mathrm{firstPresent}(a,\mathrm{empty})=a.
\]

Reason:

- If the left side is empty, pick the right side.
- If the left side has a value, keep the left side; if it is empty and the right side is also empty, the result is empty.

### 20.2. Selection Is Result-Associative, Not Commutative

For Optionals that are pure values:

\[
(a\mathbin{\triangleright}b)\mathbin{\triangleright}c
=a\mathbin{\triangleright}(b\mathbin{\triangleright}c),
\]

where `a ▷ b` means "pick the first present Optional". Regrouping does not alter **the chosen value** when inputs are fixed.

However:

```java
Optional<String> a = Optional.of("user");
Optional<String> b = Optional.of("organization");

System.out.println(a.or(() -> b)); // Optional[user]
System.out.println(b.or(() -> a)); // Optional[organization]
```

Hence selection is **not commutative**: swapping positions can change the result. Order is the priority policy itself.

### 20.3. Effectful Suppliers Complicate Refactoring

For callbacks querying the network, creating records, or writing logs, do not conclude from an equivalence over **final values** that every regrouping, swap, or pre-evaluation of branches is equivalent in **I/O counts, effect order, and errors**.

Example:

```java
Optional<String> primary = Optional.of("vi");

// Calls backup() only if missing:
// Optional<String> a = primary.or(() -> backup());

// Reads backup() upfront before selecting - can cause wasted I/O:
// Optional<String> alreadyRead = backup();
// Optional<String> b = primary.or(() -> alreadyRead);
```

Both results may equal `Optional[vi]` when the primary source has data, yet the second version **called backup pointlessly**. Conclusion: algebraic laws are useful reasoning tools when separating a **pure core** from an **imperative shell**, but they do not erase the side effects of real suppliers.

## 21. Common Misconceptions and Anti-Patterns

| Misconception / anti-pattern | Accurate understanding |
| --- | --- |
| "`or` returns `T` directly." | `or` returns `Optional<T>`; only `orElse`/`orElseGet`/`orElseThrow` unwrap Optional to `T` on success. |
| "`orElseThrow` tries a fallback source." | It does not look up another source; it terminates with an exception when empty. |
| "`orElse(expensive())` computes `expensive()` only when missing." | Arguments are evaluated before the call; use `orElseGet` for lazy values. |
| "`orElseGet` expects `Optional<T>` like `or`." | `orElseGet`'s supplier produces `T`; `or`'s supplier produces `Optional<T>`. |
| "The supplier of `or` may return `null`." | `or` requires a non-null Optional; return `Optional.empty()` when genuinely absent. |
| "`Optional.empty` covers all repository failures." | It only represents absence; I/O errors, corrupted data, and authorization failures need separate channels. |
| "Having a default means no config validation error is needed." | An invalid or forbidden value must not quietly turn into missing to trigger fallback. |
| "Can fall back to a default account when the requested account is missing." | Fallbacks must be permitted by domain and security policy; do not swap a required resource for another. |
| "`orElseThrow()` and `get()` convey the same intent." | Same result/default exception, yet `orElseThrow()` expresses the required contract explicitly. |
| "`orElseThrow`'s supplier constructs the exception even when present." | It is invoked only when the Optional is empty. |
| "Checked exceptions cannot be used with `orElseThrow`." | The generic `throws X` overload permits checked exceptions if declared/handled by callers. |
| "`or`'s supplier can throw checked `IOException` directly." | `Supplier.get()` declares no checked exceptions; handle at the boundary. |
| "`Optional.or` handles `CompletableFuture` automatically." | No; async contexts must be chained with `thenCompose`/`thenApply` and error policies. |
| "Lazy fallback guarantees duplicate records are never created." | No; concurrency/idempotency belong to the persistence layer. |
| "Trying multiple sources does not depend on priority policy." | `or` picks the **first** present source; order can be a business requirement. |
| "`filter` discarding invalid values is always right." | Only when the domain intentionally treats "invalid" as "unusable, try another source". |
| "A lambda means the logic is pure." | Callbacks can access mutable state, clock, files, network, and exceptions. |
| "Using Optional removes the need for validation." | Optional checks no domain content; `Optional.of("-1")` is still present. |
| "Call `orElseThrow` everywhere to avoid dealing with Optional." | Keep missing state if it is a normal outcome; enforce presence only at the right boundary. |

## 22. Practice Exercises with Answers

### Exercise 1 — Reading Result Types

Given:

```java
Optional<String> a = Optional.empty();
Optional<String> b = a.or(() -> Optional.of("en"));
String c = a.orElse("en");
String d = a.orElseGet(() -> "en");
```

State the type and value of `b`, `c`, and `d`.

**Answer:** `b` is `Optional<String>` holding `"en"`; `c` and `d` are both `String` with value `"en"`. They differ in output type and when the fallback value is computed.

### Exercise 2 — Fallback Order Matters

You have `Optional.of("vi")` from the user and `Optional.of("en")` from the organization. If the user takes priority, how do you write the `or` chain?

**Answer:**

```java
Optional<String> chosen = Optional.of("vi")
    .or(() -> Optional.of("en"));
// Optional[vi]
```

Reversing the order yields `"en"` and violates priority policy.

### Exercise 3 — Difference Between `orElse` and `orElseGet`

```java
Optional<String> present = Optional.of("existing");
String result = present.orElse(expensive());
```

Does `expensive()` run? How do you avoid it?

**Answer:** Yes, because Java evaluates the argument expression before calling `orElse`. Use `present.orElseGet(() -> expensive())` to defer until absent.

### Exercise 4 — Fallback Source Can Also Be Empty

```java
Optional<String> primary = Optional.empty();
Optional<String> backup = Optional.empty();
```

Write an expression trying both while still returning Optional.

**Answer:** `primary.or(() -> backup)` returns `Optional.empty()`, without throwing an exception. Call `orElseThrow` only if the use site requires a mandatory value.

### Exercise 5 — Error from Supplier Returning `null`

Why is `Optional.<String>empty().or(() -> null)` wrong, while `Optional.<String>empty().or(Optional::empty)` is right?

**Answer:** `or` requires the supplier to produce **a non-null Optional object**. `Optional.empty()` is the valid absent state, whereas `null` violates the contract and causes `NullPointerException`.

### Exercise 6 — Replacing Default Error with Domain Error

Given `Optional<User> found`, require a `User` and throw `UserNotFoundException(userId)` if empty.

**Answer:**

```java
User user = found.orElseThrow(
    () -> new UserNotFoundException(userId)
);
```

Assumes `User` and `UserNotFoundException` are declared. The supplier does not run when `found` has a value.

### Exercise 7 — Why Not Use `or` for Network Errors?

Repository A times out; repository B has stale data. Should you catch the timeout as `Optional.empty()` and try B?

**Answer:** Only if a **degraded mode** policy permits it, with stale-data risks understood and errors classified. By default, a timeout means **unknown** whether A has data, unlike A reading successfully and finding nothing. Do not disguise connection failures as missing data.

### Exercise 8 — `map` or `flatMap`?

```java
Optional<String> source = Optional.of("12");
Function<String, Optional<Integer>> parse = MyParser::parse;
```

Assume `MyParser.parse` returns `Optional<Integer>`. What are the types of `source.map(parse)` and `source.flatMap(parse)`?

**Answer:** `map` gives `Optional<Optional<Integer>>`; `flatMap` gives `Optional<Integer>`. To keep a single Optional layer, use `flatMap`.

### Exercise 9 — Can Invalid Values Fall Back?

A user set their display name to `"   "`. Can we write `map(String::strip).filter(s -> !s.isEmpty()).or(this::legalName)`?

**Answer:** Yes, **if** domain policy allows discarding a whitespace-only display name and falling back to the legal name. If "present but invalid" must be reported for correction or auditing, do not silently convert it into `Optional.empty()`.

### Exercise 10 — Checked Exceptions and `Supplier`

A method `readBackup() throws IOException` needs to be called when an Optional is empty. Why does `primary.or(() -> readBackup())` fail to compile without handling the checked exception?

**Answer:** `Supplier.get()` does not declare `throws IOException`. You can write `if (primary.isPresent()) return primary; else return readBackup();` in a method declaring `throws IOException`, or use an explicit typed-error result. Do not write `catch (Exception) { return Optional.empty(); }` just to force compilation.

### Exercise 11 — Asynchronicity

Source A has type `CompletableFuture<Optional<String>>`, and source B has the same type. B is needed only if A completes normally with empty. Which mechanism should you use?

**Answer:** `thenCompose` on future A; inside the callback, if the Optional is present return `completedFuture(found)`, otherwise invoke source B. When A completes exceptionally, handle it via `CompletableFuture`'s error channel rather than treating it as missing.

### Exercise 12 — Designing a Lazy Fallback Test

Write a test for `Optional.of("vi").or(supplier)` ensuring the supplier does not execute.

**Suggested answer:**

```java
AtomicInteger calls = new AtomicInteger();
Optional<String> result = Optional.of("vi").or(() -> {
    calls.incrementAndGet();
    return Optional.of("en");
});

if (!result.equals(Optional.of("vi")) || calls.get() != 0) {
    throw new AssertionError("Fallback evaluated unexpectedly");
}
```

### Exercise 13 — Requiring Configuration After Multiple Sources

An application needs a `signingKey`; valid sources include a service-config key and a secret-manager key. If neither exists, the application **must not proceed with signing**. Write the selection-and-failure expression.

**Suggested answer:**

```java
String signingKey = configKey()
    .or(() -> secretManagerKey())
    .orElseThrow(
        () -> new IllegalStateException(
            "Required signing key is missing"
        )
    );
```

**Important constraint:** this is only an **API sketch**; real config and secret manager sources can suffer I/O or authorization failures. Distinguish those failures from "succeeded in querying and key was absent", never log secret values, and enforce clear security policies. Never substitute a weak default signing key just to avoid an exception.

### Exercise 14 — Avoiding Duplicate Record Creation

Two requests concurrently execute:

```java
findConfig(userId).or(
    () -> Optional.of(createAndSaveConfig(userId))
);
```

Why can duplicates still be created?

**Answer:** Each request can see `empty` before another request writes; `or` only governs invoking the supplier within **each individual execution**. The data layer needs uniqueness constraints, transactions, atomic upserts, or idempotency mechanisms. Do not rely on `Supplier` laziness to solve race conditions.

### Exercise 15 — Redesigning a Method

Original method:

```java
String select(String userId) {
    try {
        return findFromDatabase(userId).get();
    } catch (Exception ignored) {
        return "en";
    }
}
```

Identify at least three problems and how to fix them.

**Answer:**

1. `get()` throws `NoSuchElementException` when absent.
2. `catch (Exception)` swallows network errors, malformed data, and programming bugs, pretending all of them are missing values.
3. It does not specify whether a default language is permitted, and lacks a system error channel.

If the repository contract separates I/O failures through a dedicated channel and **only `Optional.empty()` means no configuration exists**, you can write `return findFromDatabase(userId).orElse("en");`. If the value is mandatory, use `orElseThrow` with an appropriate error; do not supply defaults when the contract forbids it.

## 23. Checklist for Designing Alternative or Failure Branches

1. **Define the exact meaning of empty.** Is "not found" a valid result or a symptom of bad data/infrastructure?
2. **Separate errors from absence.** Do not convert timeouts, authorization failures, decoding errors, or database exceptions into `Optional.empty()` unconditionally.
3. **Pick the result type first:** absence still permitted → `Optional<T>`; immediate value required → `T` or an explicit error type.
4. **Choose `or` when the fallback source may also be empty.** The supplier must return a **non-null** `Optional<? extends T>`.
5. **Choose `orElseGet` when creating a fallback `T` is expensive or side-effecting.** Do not confuse it with a supplier returning Optional.
6. **Choose `orElse` for ready-made, cheap defaults.** Remember the argument expression evaluates before entering the method.
7. **Choose `orElseThrow` when absence is a true error.** Place it at the boundary demanding a required value, after trying valid sources.
8. **Use meaningful exceptions.** Not-found errors, missing-required-config errors, and infrastructure errors do not necessarily share one type.
9. **Preserve priority order.** `or` chooses the first present value; changing order can change business behavior.
10. **Do not create unsafe defaults.** For accounts, permissions, secret keys, or resources requiring an exact ID, fallbacks must never open paths to wrong data.
11. **Distinguish missing from invalid.** `filter` should turn invalid values into empty only when policy **intentionally** allows it.
12. **Compose meaningfully.** Use `map` for normal transformations, `flatMap` for functions returning Optional, and `or` to pick backup sources when empty.
13. **Handle checked exceptions per contract.** `orElseThrow` can throw `X extends Throwable`, whereas `Supplier.get()` cannot throw checked `IOException` on its own.
14. **When using async, handle both contexts.** `CompletableFuture<Optional<T>>` carries both task failure and value absence.
15. **Keep I/O at boundaries when possible.** Lazy lambdas can still have side effects; passing explicit snapshots makes decision functions easier to test.
16. **Do not trust fallbacks to solve concurrency.** Creating/writing data needs uniqueness, transactions, version checks, or domain idempotency.
17. **Test laziness.** When the primary source has a value, fallback suppliers and exception suppliers must not run.
18. **Test all branches.** Present, empty, fallback present/empty, null supplier, exception type, I/O failure, invalid data, and source order.
19. **Do not use Optional to complicate everything.** An explicit `if` can be clearer when classifying multiple errors or coordinating actions.
20. **Keep contracts domain-driven.** "Use default", "try source B", and "report error" are business decisions, not aesthetic preferences among Java methods.

**Conclusion:** `Optional.or` and `orElseThrow` model **two different ways of handling absence**. `or` lets you try another source **while preserving the possibility of not finding anything**; `orElseThrow` marks the point where the program **cannot proceed normally without a value**. `orElse` and `orElseGet` add options for default values, with an important difference in evaluation timing. By designing clear boundaries between **present**, **absent**, **invalid data**, and **system failure**, you can leverage Optional as a clear, testable functional programming tool without hiding errors or side effects.
