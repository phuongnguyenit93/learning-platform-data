# Optional.orElseThrow With an Exception Supplier

> **Topic:** Java 8 — Optional. The focus is `Optional<T>.orElseThrow(Supplier<? extends X>)`: returning the value when present, or creating and throwing an appropriate exception when absent. This API was introduced in Java 8 and remains recommended whenever an application needs a meaningful error message or exception type.

## 1. When Should You Use orElseThrow?

Suppose there is a method that finds a user by identifier:

~~~java
Optional<User> findUserById(long id)
~~~

This is an **illustrative signature** of an application method, not a built-in Java method. The result may contain a `User` or be empty if none is found.

In a processing flow:

- **Not finding a user is normal** (such as autocomplete search): the caller can keep the `Optional`, use `ifPresent`, or pick a fallback value.
- **A user is mandatory** to proceed with creating a transaction: the caller needs to stop the branch and report a specific reason. Here `orElseThrow` fits well.

~~~java
User user = findUserById(42L)
        .orElseThrow(() ->
                new NoSuchElementException("User 42 not found"));
~~~

This is an **illustrative snippet** assuming `User` and `findUserById` exist in the application, along with `import java.util.NoSuchElementException;`.

When a `User` is found, `orElseThrow` returns the inner `User` object; the exception-creation expression **does not run**. When the `Optional` is empty, the lambda creates `NoSuchElementException` and the method throws that exception to terminate normal execution.

**Core point:** `orElseThrow` does not look up data for you, does not decide the error type on its own, and does not "turn Optional into a default value". It expresses a business boundary: **at this point, the value must exist; otherwise an error must be reported**.

## 2. Understanding the Generic Signature Correctly

In `java.util.Optional<T>`, the current signature is:

~~~java
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

This is an **API signature**, not a standalone Java program to compile.

| Component | Meaning |
| --- | --- |
| `T` | The type of value held by `Optional<T>`, such as `User`, `String`, or `Order`. |
| `X extends Throwable` | The exception type the empty branch can throw. Includes both checked and unchecked exceptions. |
| `Supplier<? extends X>` | A function taking **no parameters** that, when invoked, returns an exception instance of type `X` (or a subtype of `X`). |
| `throws X` | Declares an exception of type `X`. If `X` is a checked exception, callers must catch it or declare `throws`. |
| Return value `T` | Occurs only when `Optional` has a value. The empty case does not return `null` or `Optional.empty()`; it throws an exception. |

`Supplier<T>` is a functional interface in `java.util.function` with the abstract method `T get()`. Here the Supplier's type parameter is the **exception type**, not the type of the looked-up value.

~~~java
Supplier<IllegalArgumentException> exceptionSupplier =
        () -> new IllegalArgumentException("Invalid identifier");

String value = Optional.of("OK")
        .orElseThrow(exceptionSupplier); // Returns "OK".
~~~

This is an **illustrative snippet** using `java.util.Optional` and `java.util.function.Supplier`. No exception is thrown because the Optional contains `"OK"`. The Supplier is also not invoked.

### 2.1. The Supplier Creates an Exception; It Does Not Throw From Inside the Lambda

Standard form:

~~~java
.orElseThrow(() -> new IllegalStateException("State missing"))
~~~

The lambda **returns an exception object**; `orElseThrow` is responsible for throwing that object. This syntax makes the type `Supplier<IllegalStateException>` explicit.

Do not confuse with:

~~~java
// Wrong for the function shape needed here: a lambda cannot produce a Supplier
// with a throw statement that does not supply an exception value.
.orElseThrow(() -> { throw new IllegalStateException("missing"); })
~~~

**Note:** In Java's type system, a block lambda that always throws without returning *can still compile* in some value-returning functional interface contexts due to value-compatible rules. However, do not write `orElseThrow` that way: it makes the Supplier throw itself instead of returning an exception as intended by the API, hurts readability, and brings no benefit. The standard idiom is `() -> new ...`.

### 2.2. Method Reference Instead of Lambda

If the exception class has a zero-argument constructor, a method reference can be used:

~~~java
String value = Optional.of("Ready")
        .orElseThrow(IllegalStateException::new);
~~~

When a detailed message or business parameters are needed, use a lambda:

~~~java
String value = Optional.of("Ready")
        .orElseThrow(() -> new IllegalStateException("Required state absent"));
~~~

Both snippets are illustrative. The constructor reference `IllegalStateException::new` creates an exception **without a custom message**; the lambda version sets the message `"Required state absent"` when empty.

If you wanted to use a constructor reference taking a string without a lambda, you would still need a mechanism to supply the argument. By itself, `IllegalStateException::new` in a `Supplier<...>` context selects the **no-arg** constructor and cannot guess what message string to pass.

## 3. Lazy Evaluation: Supplier Runs Only When Optional Is Empty

### 3.1. Present Case

~~~java
Optional<String> present = Optional.of("Java");

String value = present.orElseThrow(() -> {
    System.out.println("Creating exception");
    return new IllegalStateException("Missing value");
});

System.out.println(value);
~~~

This is an **illustrative snippet**, with `import java.util.Optional;`. The output prints **only one line**:

~~~text
Java
~~~

The lambda is **not invoked at all**. Hence, `"Creating exception"` does not appear, and no exception is allocated.

### 3.2. Empty Case

~~~java
Optional<String> absent = Optional.empty();

String value = absent.orElseThrow(
        () -> new IllegalStateException("Missing value"));
~~~

This is an illustrative snippet. When `absent` is empty, the Supplier returns the exception and `orElseThrow` throws it. Assignment to `value` does not complete normally; subsequent statements do not run unless handled appropriately.

Example:

~~~java
try {
    Optional.<String>empty()
            .orElseThrow(() -> new IllegalStateException("Missing value"));
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage());
}
~~~

Stdout:

~~~text
Missing value
~~~

### 3.3. What Is Actually "Lazy"?

In the code below, the lambda instance is prepared at the call site, but the **Supplier body** (e.g., `new IllegalStateException(...)`) executes only when the Optional is empty:

~~~java
String value = present.orElseThrow(
        () -> new IllegalStateException(buildMessage()));
~~~

This is an illustrative snippet. If `present` holds a value, `buildMessage()` **does not** run, because it sits **inside the lambda**. This avoids constructing long messages, querying unnecessary metadata, or allocating exceptions when there is no error.

However, this **does not mean every expression outside the lambda is lazy**. For example:

~~~java
String message = buildMessage();  // Evaluated immediately.
String value = present.orElseThrow(
        () -> new IllegalStateException(message));
~~~

Here `buildMessage()` was already called **before** `orElseThrow` ran. If you want the message built only when data is missing, place the message construction inside the Supplier.

> **Do not place required business side effects inside exceptionSupplier**. When the Optional has a value, the Supplier does not run; when empty, the method call terminates with an exception. The Supplier should only **create an exception describing the failure**.

## 4. Comparing orElse, orElseGet, and orElseThrow

All three APIs have existed since Java 8, yet they reflect different decisions:

| API | When present | When empty | Does Supplier run when present? |
| --- | --- | --- | --- |
| `orElse(T other)` | Returns value in Optional | Returns `other` | Takes no Supplier; the expression producing `other` is evaluated by Java before calling the method |
| `orElseGet(Supplier<? extends T>)` | Returns value in Optional | Invokes Supplier for a **replacement value** | No |
| `orElseThrow(Supplier<? extends X>)` | Returns value in Optional | Invokes Supplier for an **exception**, then throws it | No |

### 4.1. orElse May Compute an Unnecessary Fallback

~~~java
static String makeFallback() {
    System.out.println("fallback evaluated");
    return "DEFAULT";
}

// The expression makeFallback() runs before calling orElse:
String result = Optional.of("PRIMARY").orElse(makeFallback());
~~~

This is **illustrative code inside a Java class**, not a standalone program. Even though the Optional contains `"PRIMARY"`, Java still evaluates the `makeFallback()` argument before invoking `orElse`; the method prints `"fallback evaluated"`.

With `orElseGet`:

~~~java
String result = Optional.of("PRIMARY")
        .orElseGet(() -> makeFallback());
~~~

`makeFallback()` does not run, because it is invoked only in the empty branch. Similarly, `orElseThrow(() -> new MyException(...))` builds the exception only when empty.

**Do not conclude that `orElse` is always slow or always wrong**: when `other` is a cheap constant like `"UNKNOWN"`, `orElse("UNKNOWN")` is a clear choice. The point is choosing the right business semantics and computation cost.

### 4.2. Distinguishing Fallback From Error

Only need a default name:

~~~java
String displayName = userNameOptional.orElse("Anonymous");
~~~

This is an illustrative snippet; if `userNameOptional` is empty, showing `"Anonymous"` is a valid rule.

Need to fetch a value from a backup source:

~~~java
String displayName = userNameOptional.orElseGet(
        () -> loadFallbackDisplayName());
~~~

This is an illustrative snippet; `loadFallbackDisplayName` is a hypothetical application method.

Data is mandatory, cannot silently proceed:

~~~java
String displayName = userNameOptional.orElseThrow(
        () -> new IllegalStateException("Display name is required"));
~~~

The three snippets are not arbitrarily interchangeable. `orElseThrow` expresses a clear invariant: **without a value, this operation cannot complete successfully**.

### 4.3. Comparison With Manual isPresent() Checks

Verbose style:

~~~java
if (optional.isPresent()) {
    return optional.get();
}
throw new IllegalArgumentException("Missing input");
~~~

This is illustrative code **inside a method with an appropriate return type**, not a standalone program. When a value is required, you can write directly:

~~~java
return optional.orElseThrow(
        () -> new IllegalArgumentException("Missing input"));
~~~

The second form is more concise, avoids separating the check from the retrieval, and expresses the error type inline. **In modern Java, the Javadoc for `Optional.get()` even recommends zero-argument `orElseThrow()` when you want the default `NoSuchElementException`.** For a custom message or exception type, choose the overload taking a Supplier.

## 5. Choosing Exception Types by Business Semantics

`orElseThrow` has no single "standard exception type" for every context. Choose an exception meaningful to the caller:

| Situation | Reasonable exception example | Notes |
| --- | --- | --- |
| A required parameter is invalid or missing | `IllegalArgumentException` | Usually an input/method-contract error |
| Object state does not satisfy preconditions to continue | `IllegalStateException` | Expresses invalid application state |
| Accessing an item by key that does not exist | `NoSuchElementException` | Useful for internal key lookups |
| A resource required to be read by I/O contract is not found | `FileNotFoundException` or an appropriate checked exception | Must consider caller responsibility and `throws` |
| Domain-specific error | Application-defined `OrderNotFoundException`, `UserNotFoundException` | Use only when genuinely meaningful to the domain and handled consistently |

**Do not use `NullPointerException` for every "not found" case.** NPE typically indicates improper dereferencing of a null reference; throwing NPE for a normal domain condition can make error messages confusing.

**Do not throw generic Exception/RuntimeException** if a specific type helps callers handle or explain the failure better.

If this is a web service, translating `UserNotFoundException` into HTTP 404 belongs to the **API/error-handling layer** of the application; `Optional.orElseThrow` does not generate HTTP responses itself. Keep responsibilities separate to avoid coupling Java APIs to a specific framework.

### 5.1. Exception Messages Should Carry Just Enough Information

Example:

~~~java
User user = repository.findById(userId)
        .orElseThrow(() ->
                new UserNotFoundException("User " + userId + " not found"));
~~~

This is **illustrative code**, assuming `repository` and the exception class belong to the application. Messages should aid debugging without leaking passwords, tokens, secrets, sensitive identifiers, or unnecessary user data. When surfacing errors to end users, messages can be sanitized or masked at the UI/API layer.

### 5.2. Constructor Reference or Lambda?

~~~java
optional.orElseThrow(IllegalStateException::new);
optional.orElseThrow(() ->
        new IllegalStateException("Required data missing"));
~~~

Use a constructor reference when no arguments are needed and the exception type itself suffices. Use a lambda when you need a message, error code, cause, or contextual values. Both **lazily construct the exception** only when the Optional is empty.

## 6. Unchecked Exceptions and Checked Exceptions

### 6.1. Unchecked Exceptions

Subclasses of `RuntimeException` (e.g., `IllegalStateException`, `IllegalArgumentException`, `NoSuchElementException`) do not require a `throws` declaration or `catch` block.

~~~java
String requireCode(Optional<String> code) {
    return code.orElseThrow(
            () -> new IllegalArgumentException("Code required"));
}
~~~

This is an **illustrative method** inside a class. The compiler allows omitting `throws IllegalArgumentException`, even though the exception may occur at runtime.

### 6.2. Checked Exceptions: Type X Is Checked by the Compiler

For checked exceptions like `IOException`, the generic `X extends Throwable` allows `orElseThrow` to throw that checked exception directly:

~~~java
import java.io.IOException;
import java.util.Optional;

class Config {
    static String requireEndpoint(String raw) throws IOException {
        return Optional.ofNullable(raw)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .orElseThrow(() ->
                        new IOException("Endpoint configuration is missing"));
    }
}
~~~

This is an **example class that compiles standalone**, though it has no `main` method to run. The value type is `String`, and the exception type `X` is inferred as `IOException`. Since `IOException` is a checked exception, `requireEndpoint` declares `throws IOException`.

A caller can:

- Call it inside a method that also declares `throws IOException`.
- Or catch `IOException` with `try/catch` to handle or translate it into a higher-level error.

**Common misconception:** `Supplier.get()` itself does not declare `throws IOException`. The lambda `() -> new IOException(...)` merely **constructs** the exception object; `orElseThrow` itself is what **throws** it. Hence the pattern is valid and the compiler still enforces checked-exception rules at the call site.

### 6.3. Must Compile With the Concrete Checked Exception Type

The snippet below **will not compile** if the enclosing method neither catches nor declares `IOException`:

~~~java
String endpoint = Optional.<String>empty()
        .orElseThrow(() -> new IOException("missing endpoint"));
~~~

This is an **anti-example**: the compiler requires handling the checked exception. Fix it by adding `throws IOException`, `try/catch`, or choosing an unchecked exception that fits the **API contract**.

**Do not** change a checked exception to unchecked solely to silence the compiler without considering whether callers need to handle a recoverable error.

### 6.4. Catch Specific Exceptions, Do Not Catch Throwable

`X extends Throwable` is a generic bound in the Java API. It **does not mean** applications should arbitrarily create subclasses of `Error` or write `catch (Throwable)` to handle every issue. In practice, choose subclasses of `Exception` or `RuntimeException` appropriate to the situation.

## 7. Complete, Runnable Java Program

Save as **OptionalOrElseThrowDemo.java**. The example verifies: a present value does not invoke the Supplier, an empty value constructs an unchecked exception, constructor reference usage, object lookup, `map`/`filter` chaining, and checked exceptions.

~~~java
import java.io.IOException;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class OptionalOrElseThrowDemo {

    static final class User {
        private final long id;
        private final String name;

        User(long id, String name) {
            this.id = id;
            this.name = name;
        }

        String getName() {
            return name;
        }
    }

    static Optional<User> findUserById(long id) {
        if (id == 7L) {
            return Optional.of(new User(7L, "Lan"));
        }
        return Optional.empty();
    }

    static String requireEndpoint(String raw) throws IOException {
        return Optional.ofNullable(raw)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .orElseThrow(() ->
                        new IOException("Endpoint configuration is missing"));
    }

    public static void main(String[] args) throws IOException {
        AtomicInteger supplierCalls = new AtomicInteger();

        Supplier<IllegalArgumentException> missingCode = () -> {
            supplierCalls.incrementAndGet();
            return new IllegalArgumentException("Code is required");
        };

        String present = Optional.of("READY")
                .orElseThrow(missingCode);
        System.out.println("present = " + present);
        System.out.println("supplier calls after present = "
                + supplierCalls.get());

        try {
            Optional.<String>empty().orElseThrow(missingCode);
        } catch (IllegalArgumentException ex) {
            System.out.println("empty exception = " + ex.getMessage());
        }
        System.out.println("supplier calls after empty = "
                + supplierCalls.get());

        User user = findUserById(7L)
                .orElseThrow(() ->
                        new NoSuchElementException("User 7 not found"));
        System.out.println("found user = " + user.getName());

        try {
            findUserById(8L).orElseThrow(() ->
                    new NoSuchElementException("User 8 not found"));
        } catch (NoSuchElementException ex) {
            System.out.println("lookup exception = " + ex.getMessage());
        }

        String normalized = Optional.of("  java  ")
                .map(String::trim)
                .filter(s -> s.length() >= 3)
                .orElseThrow(() ->
                        new IllegalStateException("Invalid normalized value"));
        System.out.println("normalized = " + normalized);

        try {
            Optional.<String>empty()
                    .orElseThrow(IllegalStateException::new);
        } catch (IllegalStateException ex) {
            System.out.println("constructor reference = "
                    + ex.getClass().getSimpleName());
        }

        System.out.println("endpoint = "
                + requireEndpoint("  https://example.test  "));

        try {
            requireEndpoint("   ");
        } catch (IOException ex) {
            System.out.println("checked exception = " + ex.getMessage());
        }
    }
}
~~~

Compile with **JDK 17+** while requesting Java 8 language/API compatibility:

~~~bash
javac --release 8 OptionalOrElseThrowDemo.java
java OptionalOrElseThrowDemo
~~~

**Exact stdout:**

~~~text
present = READY
supplier calls after present = 0
empty exception = Code is required
supplier calls after empty = 1
found user = Lan
lookup exception = User 8 not found
normalized = java
constructor reference = IllegalStateException
endpoint = https://example.test
checked exception = Endpoint configuration is missing
~~~

### Step-by-Step Result Verification

1. `Optional.of("READY")` has a value, so `orElseThrow(missingCode)` returns `"READY"` **without invoking** the Supplier. `supplierCalls` is `0`.
2. `Optional.empty()` causes the Supplier to run, incrementing the counter to `1` and creating `IllegalArgumentException`. `catch` catches the exception and prints the message; no default string is returned.
3. Looking up id `7` returns `User` named `Lan`; id `8` returns `Optional.empty()`, so the exception has the exact message `User 8 not found`.
4. `map(String::trim)` turns `"  java  "` into `"java"`; `filter` keeps it since length `4 >= 3`. Thus the Supplier in `orElseThrow` does not run.
5. `IllegalStateException::new` is a Supplier creating an exception via the zero-argument constructor. The class name is printed instead of a stack trace to keep stdout deterministic.
6. `requireEndpoint` receives content after `trim`, so it returns the URL. When the string is whitespace-only, `filter` produces an empty Optional and `orElseThrow` throws `IOException`.
7. All printed messages are code-determined; output does not depend on time, locale, network access, or the `Optional` implementation version.

## 8. optional.map/filter/flatMap Can Lead to the Throw Branch

`orElseThrow` often sits **at the end of an Optional processing chain**. An "empty" condition does not arise only from the initial source:

- `Optional.empty()`: empty from the start.
- `Optional.ofNullable(null)`: turns null into an empty Optional.
- `optional.filter(predicate)`: if a value is present and the predicate returns `false`, the result becomes empty.
- `optional.map(mapper)`: if a value is present and the mapper returns `null`, `map` yields an empty Optional by contract.
- `optional.flatMap(mapper)`: a mapper returning `Optional.empty()` also makes the result empty.

Example:

~~~java
String code = Optional.ofNullable(rawCode)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .orElseThrow(() ->
                new IllegalArgumentException("Code must not be blank"));
~~~

This is an **illustrative snippet** assuming `rawCode` is a `String` or `null`. The error `"Code must not be blank"` occurs not only when `rawCode` is null, but also when the input contains only whitespace.

If you need to distinguish causes (null, blank, not found, insufficient permission), do not funnel all of them into one empty Optional and try to guess the cause at `orElseThrow`. Instead, place validation in the right layer, craft suitable messages, or use a richer result type when necessary.

### 8.1. Optional.of(null) Differs From ofNullable(null)

~~~java
Optional<String> safe = Optional.ofNullable(null); // Optional.empty()
Optional<String> invalid = Optional.of(null);      // NPE immediately at of(...)
~~~

This is an **illustrative snippet**. On the second line, the exception is thrown **before `orElseThrow` is ever reached**. Do not mistakenly think every null case is handled by the Supplier; the Supplier is consulted only when there is a **valid Optional instance in the empty state**.

### 8.2. An Optional Variable Must Never Be Null Itself

Do not write:

~~~java
Optional<String> broken = null;
broken.orElseThrow(IllegalStateException::new); // NPE at method call.
~~~

Java cannot invoke a method on a null reference. `orElseThrow` does not fix the design bug "Optional variable = null". The Optional API is primarily designed as a **return type** when having no result is possible; application code should return `Optional.empty()` rather than `null` for the `Optional` object itself.

### 8.3. Can an Optional Hold a Null Value?

`Optional.of(null)` throws NPE, and `Optional.ofNullable(null)` is empty. Therefore, a valid `Optional<T>` can only contain a **non-null value** or be in the empty state; `orElseThrow` succeeding when present returns a non-null value.

## 9. When the Supplier Is Null or Returns Null

These are two distinct Supplier configuration bugs. With an **empty Optional**:

~~~java
Optional.<String>empty().orElseThrow(null);
~~~

Throws `NullPointerException` because the Supplier is required but `null`.

Similarly:

~~~java
Optional.<String>empty().orElseThrow(() -> null);
~~~

The Supplier is invoked yet **fails to supply a valid exception**. On current JDKs, `orElseThrow` throws `NullPointerException` when the Supplier returns null.

**Timing note:** If the Optional has a value, the Supplier is not invoked; passing a null Supplier to `orElseThrow` is not accessed on the success branch either. However, **never intentionally pass a null Supplier**: the Optional's value can vary across call paths and the code becomes fragile and hard to maintain.

### 9.1. Do Not Reuse a Single Global Exception Instance

Example to avoid:

~~~java
private static final IllegalStateException SHARED =
        new IllegalStateException("Data missing");

// Discouraged: returning the same Exception instance for every failure.
String value = optional.orElseThrow(() -> SHARED);
~~~

This is an **abbreviated illustrative snippet in a class containing `optional`**. Exceptions should generally be freshly created per failure, because an instance carries state such as a stack trace and may carry cause/suppressed information. Using a Supplier that constructs a new instance `() -> new ...` gives accurate error context and origin location, reducing confusion across failures.

### 9.2. Do Not Put Unusually Expensive Operations Inside the Supplier

Although the Supplier runs lazily, the missing-data branch may still occur frequently. Do not make a network call or DB query just to **build an exception message** unless genuinely required. When the error path has high frequency, stack-trace creation and logging costs can be significant; re-evaluate your error-handling policy or model "no result" explicitly if it is a normal case.

## 10. Java 8 Compatibility and Modern Java APIs

Common confusion due to identical method names:

| API | Starting Java version | Meaning |
| --- | --- | --- |
| `Optional<T>.orElseThrow(Supplier<? extends X>)` | **Java 8** | Chooses exception type/instance and message when Optional is empty. |
| `Optional<T>.orElseThrow()` | **Java 10** | Takes no Supplier; throws `NoSuchElementException` when empty. |
| `Optional<T>.get()` | Java 8 | Returns value if present, throws `NoSuchElementException` if empty; modern Javadoc prefers `orElseThrow()` for this case. |
| `Optional<T>.orElseGet(Supplier<? extends T>)` | Java 8 | Chooses a fallback value, **does not** throw via the orElseThrow mechanism. |
| `Optional<T>.isEmpty()` | **Java 11** | Checks for no value; **not** Java 8. |
| `Optional<T>.stream()` | **Java 9** | Turns Optional into a 0- or 1-element stream; **not** Java 8. |

Because this lesson sits in the **Java 8** module, runnable examples use **`orElseThrow(Supplier)`**, `Optional.of/ofNullable`, `map`, and `filter`, all available since Java 8. When a codebase requires Java 8 compatibility, do not use zero-argument `orElseThrow()`, `isEmpty()`, or `Optional.stream()`.

In Java 17/21/25/26 projects, zero-argument `Optional.orElseThrow()` is a good choice when only the default `NoSuchElementException` is needed. When a custom message or exception is required, the **Supplier overload remains the current API** and is not legacy.

### 10.1. OptionalInt, OptionalLong, OptionalDouble

The primitive Optional types (`OptionalInt`, `OptionalLong`, and `OptionalDouble`) have also had an exception-Supplier overload since Java 8. Example:

~~~java
int port = OptionalInt.empty()
        .orElseThrow(() -> new IllegalStateException("Port missing"));
~~~

This is an **illustrative snippet** with `import java.util.OptionalInt;`. When OptionalInt is empty, the exception is thrown. Java 8 lacked the zero-argument `OptionalInt.orElseThrow()` present in later releases; check your target Java level when using newer overloads.

### 10.2. One Lookup, One Clear Result

Do not do:

~~~java
// Not good: performs two lookups.
if (!repository.findById(id).isPresent()) {
    throw new NoSuchElementException("Missing");
}
User user = repository.findById(id).get();
~~~

This is **illustrative code**; `repository` and `User` belong to the application. Repeated lookups can be expensive and return inconsistent results if data changes between calls. Write:

~~~java
User user = repository.findById(id)
        .orElseThrow(() -> new NoSuchElementException("Missing"));
~~~

This version uses the result of **a single lookup**, with no separate check/extract step.

## 11. Common Mistakes and How to Fix Them

### Mistake 1 — Using orElseThrow Even When Missing Data Is Normal

If having no result is a valid outcome, return `Optional` to the caller or use an appropriate fallback. Throwing exceptions on common execution paths can obscure control flow and incur overhead.

### Mistake 2 — Assuming the Supplier Runs Immediately When Passed

The lambda `() -> new MyException(...)` is supplied to the API; the **exception construction** runs only if the Optional is empty. Do not expect it to run when present.

### Mistake 3 — Computing the Message Before the Lambda

~~~java
String message = expensiveMessageBuilder();
String result = optional.orElseThrow(
        () -> new IllegalStateException(message));
~~~

**Fails to take advantage of lazy evaluation** for the message. Move `expensiveMessageBuilder()` inside the lambda body if its result is needed only on failure and the function is safe to invoke there.

### Mistake 4 — Passing an Exception Instance Instead of a Supplier

~~~java
// Wrong parameter type:
optional.orElseThrow(new IllegalStateException("missing"));
~~~

`orElseThrow` requires `Supplier<? extends Throwable>`, not a direct exception object. Correct:

~~~java
optional.orElseThrow(() -> new IllegalStateException("missing"));
~~~

### Mistake 5 — Trying to Use a Checked Exception Without Declaring or Catching It

If the Supplier returns `IOException`, Java requires handling the checked exception at the caller or enclosing method. Choose the exception type per the application contract.

### Mistake 6 — Choosing an Overly Generic Exception

`new RuntimeException("not found")` is less informative than `NoSuchElementException` or a named business exception. Pick a helpful type and message without exposing sensitive data.

### Mistake 7 — Using Null to Represent an Empty Optional

`Optional<String> opt = null` is not `Optional.empty()`. Calling `opt.orElseThrow(...)` on null throws NPE **before the Supplier has a chance to run**.

### Mistake 8 — Calling get() and Throwing Elsewhere

`get()` on an empty Optional already throws `NoSuchElementException`, which is hard to customize with a message. When a specific exception is required, use `orElseThrow(Supplier)` directly. On JDK 10+, if only the default exception is needed, `orElseThrow()` is the expressive API.

### Mistake 9 — Catching the Exception and Returning Null Without a Contract

~~~java
try {
    return optional.orElseThrow(
            () -> new IllegalStateException("missing"));
} catch (IllegalStateException ex) {
    return null; // Contradicts the "must have a value" goal.
}
~~~

This is an **illustrative snippet in a method returning a reference type**. If callers are not permitted to receive null, catching and swallowing the error can mask domain failures. Catch only when you have a proper recovery, error-translation, or reporting strategy.

### Mistake 10 — Failing to Distinguish Reasons for Optional.empty()

A chain like `find(...).map(...).filter(...).orElseThrow(...)` can become empty at several steps. If an exact failure reason must be reported, do not guess the cause from the final empty state alone; design separate validation/exception steps.

### Mistake 11 — Overusing Optional for Every Field or Parameter

Optional is designed primarily for potentially absent **return values**. You do not need to place Optional in every field, setter, constructor parameter, or serializer; evaluate the public API contract, validation, and how frameworks handle Optional.

### Mistake 12 — Expecting the Supplier to Return an Exception While Returning Null

`() -> null` provides no valid exception; when the Optional is empty, the outcome is `NullPointerException`. Always construct a meaningful exception instance.

## 12. Quick Selection Rules

1. **Data may be absent and the caller should decide:** return `Optional<T>` as-is.
2. **Data may be absent with a fixed fallback value:** `orElse(defaultValue)`.
3. **Fallback value must be computed lazily:** `orElseGet(() -> computeFallback())`.
4. **Absence is a business error needing a custom exception:** `orElseThrow(() -> new DomainException(...))`.
5. **Need a checked exception:** `orElseThrow(() -> new IOException(...))` and declare/catch it per contract.
6. **Only need the default NoSuchElementException on Java 10+:** zero-argument `orElseThrow()`.
7. **Code must run on Java 8:** use the Supplier overload; do not use the zero-argument overload.

## 13. Self-Check Questions

**Question 1.** What does `Optional.of("A").orElseThrow(() -> new IllegalStateException("missing"))` return and does the Supplier run?

**Answer:** Returns `"A"`. The Supplier is not called, so no exception is constructed.

**Question 2.** What does `Optional.<String>empty().orElseThrow(() -> new IllegalArgumentException("bad"))` do?

**Answer:** Calls the Supplier to create `IllegalArgumentException("bad")`, then throws that exception. Does not return `null`.

**Question 3.** How does `orElseThrow(IllegalStateException::new)` differ from `orElseThrow(() -> new IllegalStateException("bad"))`?

**Answer:** Both are Suppliers, but the zero-arg constructor reference attaches no custom message; the lambda creates an exception with the message `"bad"`.

**Question 4.** Why can `orElse(expensiveFallback())` execute `expensiveFallback` even when the Optional holds a value?

**Answer:** Java evaluates method arguments before calling `orElse`. If you need a lazy fallback, use `orElseGet(() -> expensiveFallback())`.

**Question 5.** Can `IOException` be used with `orElseThrow` since Java 8?

**Answer:** Yes. The generic `X extends Throwable` allows checked exceptions, though the compiler requires `catch` or `throws IOException` at appropriate call sites.

**Question 6.** What happens when an empty `Optional<String>` receives `orElseThrow(() -> null)`?

**Answer:** Throws `NullPointerException` because the Supplier did not provide a valid exception.

**Question 7.** Was the zero-argument `Optional.orElseThrow()` available in Java 8?

**Answer:** No. It was added in Java 10. On Java 8, use `orElseThrow(Supplier)`.

**Question 8.** When `Optional.ofNullable(raw).map(String::trim).filter(s -> !s.isEmpty())` is empty, was `raw` definitely null?

**Answer:** No. `raw` could have been null or a string containing only whitespace after trimming. Both lead to an empty Optional.

**Question 9.** When should `orElseThrow` be used instead of `orElseGet`?

**Answer:** When **having no value is an error preventing the operation from completing successfully**, rather than there being a valid way to supply a fallback value.

## 14. Summary

- **`Optional<T>.orElseThrow(Supplier<? extends X>)`** returns `T` when present; when empty, invokes the Supplier to create **`X extends Throwable`** and throws that exception.
- The Supplier **is invoked only on the empty branch**. Put exception and message construction inside the lambda if you want it lazy.
- **Checked exceptions** are supported; they must be handled according to Java's `throws`/`catch` rules.
- **Do not confuse `orElse` (eagerly evaluated fallback), `orElseGet` (lazy fallback value), and `orElseThrow` (lazy exception).**
- **Choose meaningful exceptions** with helpful messages that do not leak sensitive data; do not use exceptions as a fallback for normal absence.
- `Optional.empty()` is not a null `Optional` reference. `Optional.of(null)` throws NPE before `orElseThrow` is called.
- **The Supplier overload has existed since Java 8 and remains current.** The zero-argument overload was added in Java 10, fitting cases where only the default `NoSuchElementException` is needed.

### Official Documentation

- [Oracle Java SE 8 — Optional, orElseThrow(Supplier)](https://docs.oracle.com/javase/8/docs/api/java/util/Optional.html)
- [Oracle Java SE 26 — Optional (both orElseThrow overloads and get API Note)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 8 — Supplier](https://docs.oracle.com/javase/8/docs/api/java/util/function/Supplier.html)
- [Oracle Java SE 8 — IOException](https://docs.oracle.com/javase/8/docs/api/java/io/IOException.html)
