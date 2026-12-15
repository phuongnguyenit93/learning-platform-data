# Distinguishing an Empty `Optional` from Invalid Data or Processing Failures

## 1. Core Problem and Rule

`java.util.Optional<T>` represents **a value that may or may not be present**. Since Java 10, the no-parameter `Optional.orElseThrow()` retrieves the value if the Optional has data, or throws `NoSuchElementException` if it is empty. This API remains supported in modern Java.

However, do not conflate the following three cases:

1. **Expected absence:** valid input, the lookup completes normally, and no record/result exists. A method designed for searching can use `Optional.empty()` for this case.
2. **Invalid input or data:** for example, an ID of 0 in a system accepting only positive IDs, a record missing a required field, or a string failing to parse under the published format. Report a validation error or explicit error result type; do not silently turn it into empty if callers must distinguish them.
3. **Processing failure:** for example, a dependent service unavailable, a timeout, or a bug. Do not swallow these exceptions and return `Optional.empty()` as though data were simply not found.

Example:

~~~java
// Illustrative snippet inside a method; requires import java.util.Optional.
Optional<String> found = Optional.of("Java");
Optional<String> missing = Optional.empty();

System.out.println(found.orElseThrow()); // Java

// If executed, the following throws NoSuchElementException:
// missing.orElseThrow();
~~~

All that `orElseThrow()` checks is **whether the Optional is present or empty**. It has no way of knowing on its own whether a value is missing because no record exists, input was invalid, the database failed, or application logic filtered the data out. That belongs to the API design at the layer creating the Optional.

This lesson belongs to Java 10, while using only knowledge still applicable today. Complete examples use Java 17+; no-parameter `orElseThrow()` has existed since Java 10, while `orElseThrow(Supplier)` has existed since Java 8.

## 2. States of `Optional` and the Meaning of Empty

At the API level, an `Optional<T>` object has two states:

- **Present:** contains a non-null reference value.
- **Empty:** contains no value.

There are no built-in states like "validation failed," "access denied," "database timeout," or "internal error" inside `Optional<T>` itself.

~~~java
// Java 17+; Optional.isEmpty() was added in Java 11.
var a = Optional.of("JDK");
var b = Optional.<String>empty();

System.out.println(a.isPresent()); // true
System.out.println(a.isEmpty());   // false
System.out.println(b.isEmpty());   // true
~~~

When receiving `Optional.empty()`, the caller **cannot tell the reason** merely by calling `isEmpty()`. The meaning must be defined by **the contract of the method** returning the Optional.

Consider an illustrative method:

~~~java
// Illustrative method inside a class.
static Optional<String> findLabel(int id) {
    if (id <= 0) {
        throw new IllegalArgumentException("id must be positive");
    }
    if (id == 503) {
        throw new IllegalStateException("storage unavailable");
    }
    return id == 1 ? Optional.of("Java") : Optional.empty();
}
~~~

Here:

- `findLabel(1)` returns present, containing `"Java"`.
- `findLabel(2)` returns empty: valid ID, lookup found nothing.
- `findLabel(0)` throws `IllegalArgumentException`: invalid input.
- `findLabel(503)` throws `IllegalStateException`: simulated storage failure example.

These rules are choices of the **sample API**, not Java forcing every repository to use these IDs or exception types. In a real project, design a contract clear enough for callers to know whether to show "not found," ask for corrected input, retry, or investigate an incident.

| Situation | What Happened | Potentially Appropriate Representation |
| --- | --- | --- |
| Valid ID, no record exists | Query completed, result absent | `Optional.empty()` |
| Valid ID, record exists | Result found | `Optional.of(value)` |
| Negative ID in a positive-IDs-only API | Invalid request | Validation exception or error result |
| Record exists yet violates a mandatory invariant | Corrupt/invalid data | Explicit data error, not assumed to be missing |
| Database connection failure | Lookup failed | Processing exception preserving cause/error type |
| No permission to view | Access policy | Result or error per security design |
| Filter excludes a present value | Value fails condition | Distinguish from not-found if business rules require |

## 3. Two Variants of `Optional.orElseThrow`

### 3.1. No-Parameter `orElseThrow()` — Since Java 10

~~~java
// Example snippet inside a method.
var present = Optional.of("Java");
var absent = Optional.<String>empty();

System.out.println(present.orElseThrow()); // Java

try {
    absent.orElseThrow();
} catch (java.util.NoSuchElementException expected) {
    System.out.println("empty");
}
// Output line after Java: empty
~~~

Per Javadoc, when present, `orElseThrow()` returns the value. When empty, it throws `java.util.NoSuchElementException`. The method does not re-query the repository, generate a default value, or deduce the reason for absence.

Compared to `Optional.get()`: `get()` **still exists** in modern Java and also throws `NoSuchElementException` when empty. Javadoc recommends `orElseThrow()` because the method name explicitly signals the ability to throw; do not claim `get()` was removed from Java.

### 3.2. `orElseThrow(Supplier)` — Choosing a Meaningful Exception

~~~java
var present = Optional.of("Java");
var absent = Optional.<String>empty();

String value = present.orElseThrow(
        () -> new IllegalStateException("required value missing")
);
System.out.println(value); // Java

try {
    absent.orElseThrow(
            () -> new IllegalStateException("required value missing")
    );
} catch (IllegalStateException expected) {
    System.out.println(expected.getMessage()); // required value missing
}
~~~

In this example, `IllegalStateException` simply illustrates passing a supplier. At a business boundary, a domain exception like `ResourceNotFoundException` helps callers accurately distinguish "resource not found" from "invalid application state."

The signature of the supplier overload has the form:

~~~java
// API signature for reading generic types, not to be redeclared in a class.
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier
) throws X
~~~

`X` is the exception type created by the supplier; Java can enforce checked exceptions via `throws`/`catch`. This overload already existed before Java 10. Do not confuse the Java 8 origin of this overload with the Java 10 origin of the no-parameter variant.

### 3.3. The Supplier Is Called Only When `Optional` Is Empty

~~~java
// Java 17+, illustrating lazy evaluation.
var calls = new java.util.concurrent.atomic.AtomicInteger();

String value = Optional.of("Java").orElseThrow(() -> {
    calls.incrementAndGet();
    return new IllegalStateException("missing");
});

System.out.println(value);       // Java
System.out.println(calls.get()); // 0
~~~

When present, the exception-building function does not run. This helps when the error message needs to format an ID or context intended solely for the missing-result branch.

### 3.4. Does Not Automatically Wrap Earlier Exceptions

~~~java
// findLabel(503) throws IllegalStateException immediately when called.
String result = findLabel(503).orElseThrow(
        () -> new IllegalArgumentException("no record")
);
~~~

In Java, `findLabel(503)` must finish evaluating before `orElseThrow` can be invoked. Because `findLabel(503)` threw the simulated infrastructure error, the supplier never runs; `IllegalStateException("storage unavailable")` propagates out.

That is the **desired** behavior when separating processing failures from absence. Do not assume writing `orElseThrow(Supplier)` turns every exception in the entire expression into the supplier's exception.

## 4. When Is `Optional.empty` a Normal Result?

A lookup method often allows "no result":

~~~java
// Illustrative contract:
Optional<String> findNickname(int userId);
~~~

If users **may choose not to set a nickname**, having no value is a valid outcome. The caller can write:

~~~java
// Illustrative if nickname is an existing Optional<String>.
String label = nickname.orElse("Anonymous");
~~~

No exception is needed here, because a fallback is designed as a valid replacement value.

Similarly, a repository's `findById` can return empty when a valid ID query finishes with no matching record. That is normal for a lookup method. Another caller—such as an update operation requiring the record to exist—can **escalate absence into a domain error**:

~~~java
// Inside a class having the corresponding methods/types:
static String requireLabel(int id) {
    return findLabel(id)
            .orElseThrow(() -> new MissingItemException(id));
}
~~~

Here `findLabel(2)` itself is not an error, yet `requireLabel(2)` states that the operation **requires data** and throws a "not found" error.

Note: "Not found" does not mean all applications must throw exceptions. An API may return an explicit result type or an appropriate HTTP status; responsibility lies with the calling layer.

## 5. Invalid Data Must Be Represented Differently from Absence

### 5.1. Input Boundary Validation

Suppose an ID must be greater than 0:

~~~java
static void validateId(int id) {
    if (id <= 0) {
        throw new IllegalArgumentException("id must be positive");
    }
}
~~~

An input `id = -3` is not a "valid ID that happens not to exist." Returning empty could cause the caller to show the wrong message to users and overlook an input error.

### 5.2. Data Exists Yet Is Invalid

Suppose a record has a `price` field required to be numeric:

~~~java
// Illustrative parse; invalid input throws NumberFormatException.
int price = Integer.parseInt("not-a-number");
~~~

Do not catch `NumberFormatException` and blindly return `Optional.empty()` when "no record found" differs from "record exists with corrupt data."

Invalid data can be reported via a validation result, contextual exception, or richer result model depending on the application layer.

### 5.3. `Optional.of` and `ofNullable` Have Different Meanings

~~~java
String maybeMissing = null;

// When null is a valid absent state:
Optional<String> a = Optional.ofNullable(maybeMissing);
System.out.println(a.isEmpty()); // true

// When value must be non-null, this is an error:
// Optional.of(maybeMissing); // NullPointerException
~~~

`Optional.ofNullable(null)` **intentionally** turns null into empty. Use it only if the source value's contract permits null to mean "no data." If a method promises non-null yet returns null due to a bug, using `ofNullable` hides the bug and disguises it as absence.

When you want to surface a non-null violation, you can use:

~~~java
// Illustrative: value is required; null is invalid data.
String required = java.util.Objects.requireNonNull(
        maybeMissing, "required field must not be null"
);
~~~

Do not change every `Optional.of` to `Optional.ofNullable` just to avoid exceptions if doing so strips the system of information about corrupt data.

## 6. Processing Failures Must Not Be Swallowed into `Optional.empty`

A common anti-pattern:

~~~java
// Illustrative skeleton where repositoryLookup is application-provided:
static Optional<String> unsafeFind(int id) {
    try {
        return repositoryLookup(id);
    } catch (Exception error) {
        return Optional.empty(); // Hides all processing errors.
    }
}
~~~

This example is illustrative, not standalone runnable: `repositoryLookup` is defined by the application. It can turn timeouts, query errors, parse failures, or bugs into "not found" even though the operation never completed successfully.

Harm caused:

- Users receive "does not exist" instead of a transient error that should be retried.
- Reports and metrics miscount not-found rates.
- Infrastructure faults are hidden, making monitoring slow to detect issues.
- The original `cause` and stack trace never reach the appropriate handling layer.
- Business rules may proceed with artificially missing data.

Better structure:

~~~java
// Illustrative skeleton:
static Optional<String> safeFind(int id) {
    validateId(id);              // Invalid input reports validation error.
    return repositoryLookup(id); // Empty only when no record exists;
                                  // processing errors propagate or wrap with cause.
}
~~~

**There is no single mandatory mapping for every repository.** What matters is that the method clearly declares: when it returns empty, when it throws/returns distinct errors, and who handles retries.

Security policies may intentionally avoid disclosing whether an object exists when the caller lacks permission. Even then, that conflation must be an **explicit decision** with proper observability; it never justifies catching every `Exception` and returning empty.

## 7. `Optional.map`, `filter`, and `flatMap` Can Create Subtle Confusion

### 7.1. `map` Returning `null` Makes the `Optional` Empty

~~~java
var result = Optional.of("Java")
        .map(s -> (String) null);

System.out.println(result.isEmpty()); // true
~~~

By Java's contract, `Optional.map` wraps the mapper result like `Optional.ofNullable`: if the mapper returns null, it produces empty. Hence empty **does not prove** that the input value `"Java"` was absent.

A real-world pitfall:

~~~java
// Illustrative code, when User.getName() may return null.
Optional<String> name = userOptional.map(User::getName);
~~~

If `getName()` returns null, `name` is empty even though `userOptional` held a user. If name is a required field, that may indicate an invariant violation needing separate validation rather than treating the user as "not found."

### 7.2. `filter` Drops a Present Value

~~~java
var age = Optional.of(16);
var adultAge = age.filter(a -> a >= 18);

System.out.println(adultAge.isEmpty()); // true
~~~

A present value **failing the condition** also produces `Optional.empty`. If business logic distinguishes "user not found" from "user underage" or "user locked," do not combine all checks into `filter` and report a blanket "user missing."

Conceptual anti-pattern:

~~~java
// If inactive and not-found must be distinguished, this hides the cause:
findUser(id)
        .filter(User::isActive)
        .orElseThrow(() -> new UserNotFoundException(id));
~~~

This snippet assumes `User`/`findUser`/the exception exist. An existing yet inactive user will be reported as not found. Find the user first and then check status to emit the appropriate error, unless policy deliberately hides existence.

### 7.3. `flatMap` Rejects a `null`-Returning Mapper

~~~java
// The following throws NullPointerException rather than producing empty.
Optional.of("Java")
        .flatMap(s -> (Optional<String>) null);
~~~

`Optional.flatMap` requires the mapper to return a non-null `Optional`. Unlike `map`, a null mapper result is an error.

### 7.4. Exceptions Inside Mappers/Predicates Propagate

~~~java
// NumberFormatException propagates from the mapper.
Optional.of("bad")
        .map(Integer::parseInt);
~~~

`map` does not catch `NumberFormatException` to create empty. `filter` likewise does not convert predicate exceptions into empty. Only values or conditions within the transformation contract produce empty. Catching errors and returning empty is an application-code choice that should be checked against the contract.

**Takeaway:** whenever you encounter an empty Optional, trace **the path that produced it**. Empty can originate from a valid absent lookup, `ofNullable(null)`, `map` returning null, or `filter` rejecting a value. If business logic must tell these cases apart, a single Optional is not enough.

## 8. `orElse`, `orElseGet`, and `orElseThrow`: Choosing by Business Meaning

| Method | When Present | When Empty | When to Use |
| --- | --- | --- | --- |
| `orElse(value)` | Returns Optional value | Returns default value | Absence has a valid fallback |
| `orElseGet(supplier)` | Returns Optional value, does not call supplier | Computes fallback via supplier | Fallback should be computed lazily |
| `orElseThrow()` | Returns Optional value | `NoSuchElementException` | Mandatory result required, generic error suffices |
| `orElseThrow(exceptionSupplier)` | Returns Optional value | Throws exception created by supplier | Contextual domain error needed |

### Default Values Must Not Mask Mandatory Data Errors

~~~java
var language = Optional.<String>empty()
        .orElse("English");
System.out.println(language); // English
~~~

A fallback makes sense if language is a setting with a default. Do not supply a "dummy" fallback for a transaction ID, price, or security credential **required to exist** when missing data must raise an error.

### `orElse` vs. `orElseGet` on Argument Evaluation

~~~java
var value = Optional.of("Java");
var result = value.orElseGet(() -> "fallback");
System.out.println(result); // Java
~~~

Because `orElseGet` accepts a supplier, it does not evaluate the fallback when present. However, `orElse(expensiveCall())` is an ordinary Java method call: `expensiveCall()` is **evaluated before `orElse` receives its argument**, even when Optional already has a value. If computing the fallback costs resources or has side effects, use `orElseGet`.

### `orElseThrow` Only Converts Absence, Not Exception Handling

If the data-reading step throws `IllegalStateException`, a trailing `orElseThrow(() -> new MissingItemException(...))` will not run. Do not treat it like a `catch` block.

### Checked Exceptions via Supplier

`orElseThrow(Supplier)` uses a generic exception parameter, so it can throw a checked exception as well:

~~~java
// Illustrative inside a method declaring throws java.io.IOException:
String required = Optional.<String>empty().orElseThrow(
        () -> new java.io.IOException("value missing")
);
~~~

The compiler requires declaring `throws` or handling the checked exception per Java rules. Choose the exception based on the caller's contract, not merely for the shortest syntax.

## 9. Complete Java 17+ Example: Present, Missing, Invalid, and Processing Failure

Save the file **`OptionalEmptyVsFailureDemo.java`**. The program simulates a query with a result, a query with no record, an invalid ID, and a storage failure. Alongside both `orElseThrow` variants, it demonstrates mappers/filters and lazy suppliers.

~~~java
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalEmptyVsFailureDemo {

    static final class MissingItemException extends RuntimeException {
        MissingItemException(int id) {
            super("item " + id + " not found");
        }
    }

    static Optional<String> findLabel(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (id == 503) {
            throw new IllegalStateException("storage unavailable");
        }
        if (id == 1) {
            return Optional.of("Java");
        }
        return Optional.empty();
    }

    static String requireLabel(int id) {
        return findLabel(id)
                .orElseThrow(() -> new MissingItemException(id));
    }

    public static void main(String[] args) {
        System.out.println("found=" + findLabel(1).orElseThrow());
        System.out.println("empty=" + findLabel(2).isEmpty());

        try {
            findLabel(2).orElseThrow();
        } catch (NoSuchElementException expected) {
            System.out.println("emptyException="
                    + expected.getClass().getSimpleName());
        }

        try {
            requireLabel(2);
        } catch (MissingItemException expected) {
            System.out.println("domainException=" + expected.getMessage());
        }

        try {
            requireLabel(0);
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidInput=" + expected.getMessage());
        }

        try {
            requireLabel(503);
        } catch (IllegalStateException expected) {
            System.out.println("processingFailure=" + expected.getMessage());
        }

        var calls = new AtomicInteger();
        var present = findLabel(1).orElseThrow(() -> {
            calls.incrementAndGet();
            return new MissingItemException(1);
        });

        System.out.println("supplierValue=" + present);
        System.out.println("supplierCalls=" + calls.get());

        Optional<String> nullable = Optional.ofNullable(null);
        System.out.println("nullableEmpty=" + nullable.isEmpty());

        Optional<String> mappedNull = Optional.of("Java")
                .map(s -> (String) null);
        System.out.println("mappedNullEmpty=" + mappedNull.isEmpty());

        var filtered = Optional.of(16).filter(age -> age >= 18);
        System.out.println("filteredEmpty=" + filtered.isEmpty());

        try {
            Optional.of("Java").flatMap(s -> (Optional<String>) null);
        } catch (NullPointerException expected) {
            System.out.println("flatMapNullRejected=true");
        }

        try {
            Optional.of((String) null);
        } catch (NullPointerException expected) {
            System.out.println("ofNullRejected=true");
        }

        try {
            Optional.of("bad").map(Integer::parseInt).orElseThrow();
        } catch (NumberFormatException expected) {
            System.out.println("mapperFailurePreserved=true");
        }

        System.out.println("fallback="
                + findLabel(2).orElseGet(() -> "default"));
    }
}
~~~

Compile and run using JDK 17 or later supporting Java 17:

~~~bash
javac --release 17 OptionalEmptyVsFailureDemo.java
java OptionalEmptyVsFailureDemo
~~~

**Exact stdout:**

~~~text
found=Java
empty=true
emptyException=NoSuchElementException
domainException=item 2 not found
invalidInput=id must be positive
processingFailure=storage unavailable
supplierValue=Java
supplierCalls=0
nullableEmpty=true
mappedNullEmpty=true
filteredEmpty=true
flatMapNullRejected=true
ofNullRejected=true
mapperFailurePreserved=true
fallback=default
~~~

### Why Are the Results Like This?

1. `findLabel(1)` returns `Optional.of("Java")` and `orElseThrow()` extracts the value. `findLabel(2)` returns empty because the ID is valid yet no record exists.
2. `findLabel(2).orElseThrow()` throws `NoSuchElementException`. `requireLabel(2)` uses the supplier overload to create `MissingItemException` containing the ID.
3. `requireLabel(0)` throws an input error before returning an Optional; `requireLabel(503)` throws a processing error first. Neither exception is turned into "no record found."
4. The supplier in `findLabel(1).orElseThrow(...)` is not called because the Optional is present; the counter remains `0`.
5. `Optional.ofNullable(null)` creates empty. `Optional.map` also returns empty when the mapper returns null.
6. `filter` turns present value `16` into empty because it fails the age condition, even though the initial value existed.
7. `flatMap` with a null-returning mapper and `Optional.of(null)` both throw `NullPointerException`.
8. `map(Integer::parseInt)` on `"bad"` throws `NumberFormatException` without converting it into an empty Optional.
9. `orElseGet` yields `"default"` for `findLabel(2)` because absence is a valid state. If `findLabel` threw a processing error, the fallback would not execute.

Output does not rely on default JDK message text; the program only prints the `NoSuchElementException` class name. No external libraries are needed. `Optional.isEmpty()` exists since Java 11, so target Java 17 supports it.

## 10. Layered API Design

### Validation and Repository

At the request boundary, validate IDs, formats, and value ranges. If input is invalid, report a specific error before querying.

A repository might have the contract:

~~~java
// Illustrative signature of a repository in an application:
Optional<User> findById(long id);
~~~

`User` is an application-defined domain type. A sound contract is: return present when found; empty when the query succeeded with no record; throw a query exception if infrastructure failed.

### Service Decides When Absence Is an Error

~~~java
// Example application service context:
User user = repository.findById(id)
        .orElseThrow(() -> new UserNotFoundException(id));
~~~

`UserNotFoundException` is a hypothetical domain type; this is a non-standalone snippet. If the service performs an operation requiring the user, absence must be reported explicitly. If merely checking presence, the service can keep `Optional<User>` without throwing an exception.

### API Adapter Selects Return Codes

In a typical REST API, you might map:

- Invalid ID to HTTP 400.
- Valid resource not found to HTTP 404.
- Internal errors to HTTP 500, or transient dependency failures to HTTP 503 when matching policy.
- Insufficient permissions according to the corresponding security policy.

This is an **application choice**, not automatic behavior of `Optional`. Do not write a blanket `catch (Exception)` and always return 404.

### When More Than Two States Are Needed

`Optional<T>` only represents present/empty. If callers need to separate "does not exist," "disabled," "invalid data," and "retry needed," use a multi-case result type.

For instance, Java 17+ has **sealed interfaces**:

~~~java
// Illustrative declarations inside a class.
sealed interface LookupResult permits Found, Missing, Invalid {
}

record Found(String value) implements LookupResult {}
record Missing(int id) implements LookupResult {}
record Invalid(String reason) implements LookupResult {}
~~~

Calling code can branch on the result type and avoid cramming every state into `Optional.empty`. This is just one possible pattern; if domain exceptions are the application's convention, a sealed interface is not mandatory.

## 11. Proper Testing: Verify Error Types Instead of Only Checking `Optional.isEmpty`

Minimum test cases to include:

| Input / Branch | Expected Outcome to Verify |
| --- | --- |
| Lookup finds record | Optional present; `orElseThrow` returns exact value |
| Valid lookup finds no record | Optional empty, not treated as a processing failure |
| Record required yet missing | `orElseThrow` throws exact domain exception |
| Out-of-range ID | Validation error, not `Optional.empty` |
| Repository throws processing exception | Error preserved/wrapped with cause, not turned into absence |
| Mapper returns null violating contract | Not hidden when data bugs must be detected |
| Filter fails | Distinguishable from non-existence |
| Exception supplier when Optional present | Not invoked |
| `Optional.of(null)` or `flatMap` returning null | Throws `NullPointerException` per Javadoc |
| Parser inside mapper throws exception | Exception propagates, not turned into empty |

**Do not over-rely on default message wording of `NoSuchElementException`.** In unit tests, check the **exception type**, while stable user-facing messages should be designed in domain exceptions.

With JUnit, you can check `assertThrows` for specific errors, though the complete example requires no test library.

### Logging and Monitoring

- **Valid absence:** can be measured as not-found lookup counts, without necessarily treating it as a system error.
- **Validation failure:** should identify the offending field and rule without logging unnecessary sensitive data.
- **Processing failure:** should preserve cause, error type, and enough context to distinguish retryable issues, code bugs, or data corruption.
- **Do not hide errors:** if catching an exception to wrap it, preserve the cause and throw/return a clear new error type; avoid returning `Optional.empty()` without a deliberate policy for doing so.

## 12. Common Mistakes and Checklist

| Anti-Pattern | Problem | Fix |
| --- | --- | --- |
| `catch (Exception ex) { return Optional.empty(); }` | Masks all errors as "not found" | Separate processing exceptions from valid absence |
| `ofNullable(requiredValue)` under a non-null contract | Turns null bug into empty | Enforce invariant with `Objects.requireNonNull` |
| `optional.map(x -> null)` then concluding the record doesn't exist | `map` converts null result into empty | Inspect mapper and data contract |
| `findUser(id).filter(User::active)` then throwing NotFound | Inactive user treated as missing | Separate lookup from status check |
| `orElse("fake")` for mandatory data | Fallback masks missing-value error | Use `orElseThrow` or an explicit error result |
| `orElse(expensiveDefault())` assuming laziness | Argument is evaluated eagerly | Use `orElseGet` |
| Catching `NoSuchElementException` over too wide a scope | Exception can originate from other code | Use a domain exception type or catch tightly around the call |
| Assuming `orElseThrow(Supplier)` catches repository errors | Errors before Optional exists propagate | Keep validation/processing error handling separate |
| Returning null from a method declaring `Optional<T>` | Callers crash invoking methods on null | Always return non-null Optional per contract |
| Using `==` to test whether two `Optional.empty` instances are equal | Optional is a value-based class; identity has no guarantee | Use `isEmpty`/`isPresent` |

### Pre-Publish API Checklist

1. Is what `Optional.empty()` means clearly defined?
2. Are any validation errors mistakenly lumped into empty?
3. Are any processing exceptions caught and ignored?
4. Do any mappers or `ofNullable` calls turn contract-violating nulls into absence?
5. Does `filter` collapse two distinct business states into a single empty?
6. Should callers use a fallback or mandate a result?
7. If an exception is needed, have you picked the right `orElseThrow` overload and exception type?
8. Is a multi-state model like a sealed result type needed?
9. Do tests separate present, empty, invalid, processing failure, and mapper errors?
10. Are all APIs valid on the target Java version? `orElseThrow()` since 10, `isEmpty()` since 11, Java 17+ covers all.

### Self-Assessment

**Question 1.** What exception does `Optional.empty().orElseThrow()` throw?

**Answer:** `NoSuchElementException`; it does not explain why the Optional was empty.

**Question 2.** If a valid ID has no record, is returning `Optional.empty()` wrong?

**Answer:** No, if the contract treats absence as a normal outcome.

**Question 3.** Should a timed-out query be caught and turned into empty?

**Answer:** Usually no. That is a processing failure that should be preserved/reported separately, unless an explicit policy dictates otherwise.

**Question 4.** Are `Optional.ofNullable(null)` and `Optional.of(null)` the same?

**Answer:** No. `ofNullable(null)` returns empty; `of(null)` throws `NullPointerException`.

**Question 5.** What does `Optional.of("Java").map(s -> (String)null)` return?

**Answer:** Empty. `map` wraps the result using rules equivalent to `ofNullable`.

**Question 6.** Does `Optional.of(16).filter(a -> a>=18)` being empty mean the user does not exist?

**Answer:** No. The value `16` was present but failed the predicate.

**Question 7.** With a present Optional, is `orElseThrow(Supplier)`'s exception supplier called?

**Answer:** No, because the supplier is called only when empty.

**Question 8.** Is `findLabel(503).orElseThrow(() -> new MissingItemException(503))` guaranteed to throw `MissingItemException`?

**Answer:** No. If `findLabel` throws a processing error before returning an Optional, that error propagates first; the supplier does not run.

**Question 9.** Does `Optional.get()` still exist in Java 17+?

**Answer:** Yes. Javadoc recommends `orElseThrow()` instead of `get()` to make the potential exception explicit.

**Question 10.** Is a single Optional enough to express "not found," "invalid data," "locked," and "backend failure" at the same time?

**Answer:** No. Optional only has present/empty; you need clearly categorized exceptions or a multi-branch result type.

## 13. Official Documentation Still Applicable

- [Oracle Java SE 26 — Optional](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html): contracts for `empty`/`present`, `orElseThrow()`, `orElseThrow(Supplier)`, `ofNullable`, `map`, `filter`, `flatMap`, and `isEmpty`.
- [Oracle Java SE 17 — Optional](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html): API matching Java 17+ programs.
- [Oracle Java SE 10 — Optional](https://docs.oracle.com/javase/10/docs/api/java/util/Optional.html): confirms no-parameter `orElseThrow()` has existed since Java 10.
- [Dev.java — Using Optionals](https://dev.java/learn/api/streams/optionals/): guide to using `Optional`, choosing `orElseThrow`, `orElseGet`, and handling empty.
- [Oracle Java SE 17 — NoSuchElementException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/NoSuchElementException.html): exception type thrown by no-parameter `orElseThrow()` when empty.
- [Oracle Java SE 17 — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)): null check when a value is contractually required to be non-null.

**Takeaway:** `Optional.empty()` only says **no value is present**—it does not automatically record the reason. `Optional.orElseThrow()` (Java 10+) throws `NoSuchElementException` when empty; the `Supplier` overload allows a business-appropriate exception. For reliable systems, distinguish **expected absence**, **invalid input/data**, and **processing failures** at the point where they arise; never silently convert everything into empty.