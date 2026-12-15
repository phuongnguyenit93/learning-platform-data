# Choosing a Default Exception or Domain Exception with `Optional.orElseThrow` (Java 10+)

## 1. Why Choose the Exception Deliberately?

`Optional<T>` represents a value that **may be present or absent**. In modern Java, it is a useful type for a lookup API to state clearly that "no result" is a valid possibility. Yet at some point in the processing flow, the application may **require a value** to continue. At that point, `Optional.orElseThrow` converts an empty state into an exception.

The decision to make is not merely **whether to throw an exception or not**, but **which exception type to throw, at which layer, and with what information**. There are two main forms:

```java
T value = optional.orElseThrow(); // Java 10+: default exception.

T value = optional.orElseThrow(
        () -> new SomeException("reason")); // Caller-chosen exception.
```

These are illustrative signature forms: `T`, `optional`, and `SomeException` must be declared appropriately in a program. Both forms return the same **value of type `T`** when `Optional` has a value; the difference occurs only when `Optional` is empty.

- **No argument passed:** when empty, throws `java.util.NoSuchElementException`. This form was added in **Java 10**.
- **`Supplier<? extends X>` passed:** when empty, invokes the supplier to obtain an exception object `X extends Throwable` and throws that exception. This form has existed since **Java 8** and continues to be used normally in modern Java.

Key point: `orElseThrow` **does not modify the original Optional**, adds no fallback, and has no built-in knowledge of business semantics. The chosen exception type is part of the **contract of the API or layer consuming the value**.

### Lesson Objectives

After this lesson, you can:

1. Accurately distinguish `orElseThrow()` and `orElseThrow(exceptionSupplier)`.
2. Choose `NoSuchElementException` when appropriate and create custom exceptions when missing data carries business meaning.
3. Understand checked and unchecked exceptions when passing a supplier.
4. Explain why the supplier is evaluated only when empty, avoiding unnecessary exception creation.
5. Place the throwing point at the right boundary: repository, service, API/controller, or internal processing.
6. Avoid overusing exceptions when "no value" is actually a normal branch.
7. Write clear, testable Java 10+ code that does not rely on unspecified exception message details.

This lesson focuses on APIs **still supported today**, without relying on obsolete or legacy techniques.

## 2. Two Overloads and Their Compile-Time Contracts

Conceptually, `Optional<T>` provides two forms:

```java
// Java 10+ form:
public T orElseThrow()

// General form, present since Java 8:
public <X extends Throwable> T orElseThrow(
        java.util.function.Supplier<? extends X> exceptionSupplier)
        throws X
```

These are illustrative API signatures, not two methods to copy into your own class.

| Optional State | `orElseThrow()` | `orElseThrow(supplier)` |
| --- | --- | --- |
| Has value | Returns the value `T` itself | Returns the value `T` itself; does not call supplier |
| Empty | Throws `NoSuchElementException` | Calls supplier and throws returned exception |
| Checked exception? | No; `NoSuchElementException` is unchecked | Can be checked or unchecked, depending on type `X` |
| Error information | Default exception type, no business context from caller | Can pass ID, error code, field name, safe context |
| Suitable for | Point where a value is needed and `NoSuchElementException` conveys enough intent | Boundaries needing a custom error contract, clear diagnostics, or specific handling policy |

In both cases, if `Optional` has a value, the method returns **the value**, not a new `Optional<T>`.

The default exception is `java.util.NoSuchElementException`, a subclass of `RuntimeException`, so `throws NoSuchElementException` does not need to be declared in signatures. The supplier form is generic: the compiler infers the exception type produced by the supplier and applies standard **checked exception** rules.

## 3. Using the Default Exception: `orElseThrow()`

Suppose you already have an `Optional<String>`:

```java
var present = java.util.Optional.of("READY");
String state = present.orElseThrow();

System.out.println(state); // READY
```

When a value is present, no exception occurs.

```java
var empty = java.util.Optional.<String>empty();

// empty.orElseThrow(); // At runtime, throws NoSuchElementException.
```

An illustrative handling example:

```java
try {
    java.util.Optional.<String>empty().orElseThrow();
} catch (java.util.NoSuchElementException ex) {
    System.out.println("missing");
}
```

This is useful when **the call already carries the semantics of requiring the element to exist** and absence is an error that should not be handled with an arbitrary fallback.

### When Is the Default Exception Clear Enough?

For instance, an internal step confirms at least one element satisfies a condition and transitions from `Optional` to a required value:

```java
var firstPositive = java.util.stream.Stream.of(3, 5, 8)
        .filter(value -> value > 0)
        .findFirst()
        .orElseThrow();

System.out.println(firstPositive); // 3
```

If the stream is empty or no element matches, the missing value can be represented by `NoSuchElementException`. This choice is reasonable **if the code contract permits that exact exception type**.

However, a public API like `requireCustomer(42)` typically needs to convey **"customer not found"** rather than an overly generic exception. In that case, consider a domain exception type.

### Do Not Rely on the Default Message String

When running on a specific JDK, `NoSuchElementException.getMessage()` may be `"No value present"`. Yet what defines the contract is the **exception type**; do not build business logic on a JDK-generated message string. If you want a stable error code or message, choose an exception controlled by the application.

## 4. Domain Exceptions: `orElseThrow(() -> new ...)`

Suppose the persistence layer returns `Optional<Customer>` when looking up a customer by ID. For an API requiring the customer to exist, the service can turn an empty result into a custom exception:

```java
static Customer requireCustomer(long id) {
    return findCustomer(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

This is an **illustrative snippet requiring a `Customer` class, `findCustomer` method, and `CustomerNotFoundException`**; the complete program appears in section 11.

Custom exception type:

```java
static final class CustomerNotFoundException extends RuntimeException {
    final long customerId;

    CustomerNotFoundException(long customerId) {
        super("CUSTOMER_NOT_FOUND: id=" + customerId);
        this.customerId = customerId;
    }
}
```

When the customer is found:

- `orElseThrow` returns the `Customer` value.
- `CustomerNotFoundException` is not constructed.
- No work inside the supplier is executed.

When not found:

- `Optional.empty()` triggers the supplier.
- The supplier creates `CustomerNotFoundException(id)`.
- The exception is thrown and can be caught at the appropriate error-handling layer.

### Benefits of Custom Exceptions

1. **Expresses cause**: `CustomerNotFoundException` is clearer than generic `NoSuchElementException`.
2. **Carries handling data**: can store the customer ID, structured error code, or cause when appropriate.
3. **Boundary classification**: REST/controllers can be designed to map this error type to HTTP 404; HTTP handling is the responsibility **of the HTTP layer**, not something that happens automatically from throwing a Java exception.
4. **Clear tests**: tests assert the **error type** and relevant properties rather than relying on JDK messages.
5. **Separation of concerns**: the repository can continue returning `Optional.empty()` per its query contract, while the service enforces the "must be found" rule.

Domain exceptions should be meaningfully named, avoiding creating excessive classes that offer no diagnostic or handling value.

## 5. Placing the Throw Decision at the Right Layer

A common design has two API levels:

```java
// Query layer: not found is a valid outcome.
Optional<Customer> findCustomer(long id);

// Business layer: not found here is an error.
Customer requireCustomer(long id);
```

At the repository layer, `Optional.empty()` lets callers decide: display "no data yet," apply a fallback, or report an error.

At the business layer, `requireCustomer` guarantees returning `Customer` on success; if missing, it throws `CustomerNotFoundException`. The method name and contract state the intent clearly.

Example inside a service:

```java
Customer customer = repository.findCustomer(id)
        .orElseThrow(() -> new CustomerNotFoundException(id));
```

This snippet assumes `repository` has a `findCustomer` method returning `Optional<Customer>`. There is no need to force the repository to throw exceptions for every empty query.

### Classifying Common Situations

| Situation | Usually Appropriate Choice | Why |
| --- | --- | --- |
| Absent data is a normal case | Keep using `Optional`, or a valid fallback | Do not turn a normal branch into an error |
| Internal step requires at least one element; missing violates a premise | `orElseThrow()` | `NoSuchElementException` may be clear enough |
| Entity is strictly required to exist by business rules | `orElseThrow(() -> new EntityNotFoundException(id))` | Has an explicit error type and context |
| Required configuration is missing | Custom configuration exception or `IllegalStateException` if it is a failed invariant | Distinguishes config error from "not found" |
| Caller must handle missing data by contract | Custom checked exception | Compiler forces declaration or handling |
| Need a valid default value | `orElse` / `orElseGet` | No reason to throw |
| Function is purely a search query | Keep `Optional<T>` | Lets the caller choose the policy |

**There is no universal "always use a custom exception" or "always use the default" rule for every system.** What matters is that the exception type accurately reflects **the contract at the point where Optional transitions into a mandatory value**.

## 6. Checked Exception or Unchecked Exception?

The supplier overload allows creating exceptions of type `X extends Throwable`, including **checked exceptions**.

### 6.1. Unchecked: Business Errors with Centralized Handlers

```java
static Customer requireCustomer(long id) {
    return findCustomer(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

Because `CustomerNotFoundException extends RuntimeException`, the method is not forced to declare `throws CustomerNotFoundException`. An API can still document this exception in Javadoc, especially if callers need to classify errors.

Unchecked exceptions fit when the application already has an error-handling policy at a boundary, or when missing data here violates the operation's contract.

### 6.2. Checked: Caller Must Confront the Possibility of Missing Data

Suppose configuration requires a key to exist:

```java
static final class MissingSettingException extends Exception {
    MissingSettingException(String setting) {
        super("Missing setting: " + setting);
    }
}

static String requireSetting(
        java.util.Map<String, String> settings,
        String key) throws MissingSettingException {

    return java.util.Optional.ofNullable(settings.get(key))
            .orElseThrow(() -> new MissingSettingException(key));
}
```

This snippet consists of members of a class, not a standalone Java file.

`MissingSettingException` is a checked exception because it extends `Exception` without extending `RuntimeException`. At the call site, Java requires either:

- **Catching** the exception with `try/catch`; or
- **Declaring** `throws MissingSettingException` on the calling method.

This is not a quirk of `Optional`, but Java's standard checked-exception rules applied through `orElseThrow`'s generic `throws X` signature.

Do not mechanically "switch to unchecked just to avoid writing `throws`." Choose checked or unchecked based on the API contract, recoverability, and the system's error-handling policy.

### 6.3. No Automatic Exception Wrapping

When the supplier creates `MissingSettingException`, `orElseThrow` throws **that exact exception instance**—it does not convert it into `NoSuchElementException` or `RuntimeException`. If code needs to preserve an original cause, create an appropriate exception with a constructor accepting a cause and provide the cause intentionally.

## 7. The Supplier Is Lazy: Only Creates the Exception When Optional Is Empty

With the parameterized overload:

```java
String result = optional.orElseThrow(
        () -> new CustomerNotFoundException(id));
```

The lambda serves to **supply the exception** rather than executing immediately when the expression is constructed. If `optional` has a value, the supplier **is not called**.

Example:

```java
var calls = new java.util.concurrent.atomic.AtomicInteger();

var value = java.util.Optional.of("cached")
        .orElseThrow(() -> {
            calls.incrementAndGet();
            return new IllegalStateException("missing");
        });

System.out.println(value);       // cached
System.out.println(calls.get()); // 0
```

Why does this matter?

- No exception object or stack trace is created on the success path.
- No queries or computations used only to build error messages are executed.
- No side effects inside the supplier occur when a value already exists.

When `Optional.empty()`, the supplier is invoked to create the exception:

```java
try {
    java.util.Optional.<String>empty().orElseThrow(
            () -> new IllegalStateException("required value missing"));
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage()); // required value missing
}
```

### Supplier Must Return an Exception, Not a Fallback Value

Correct syntax:

```java
optional.orElseThrow(() -> new IllegalStateException("missing"));
```

Incorrect syntax:

```java
// optional.orElseThrow(new IllegalStateException("missing"));
// Wrong parameter type: the method expects a Supplier, not an Exception directly.
```

Do not write code with major side effects inside the supplier just to take advantage of laziness. An exception supplier should stay simple: construct the message, create the right exception type, and return it.

A method reference to a no-arg constructor is also valid:

```java
var value = java.util.Optional.of("ok")
        .orElseThrow(IllegalStateException::new);
```

However, when you need to include an `id` or context in the message, a lambda is usually clearer:

```java
.orElseThrow(() -> new CustomerNotFoundException(id))
```

This line is **the tail of an expression**, not a standalone Java statement.

## 8. Commonly Confused Options: `orElse`, `orElseGet`, and `orElseThrow`

Three groups of methods have distinct contracts:

| Method | When Optional Has Value | When Optional Is Empty | Scenario |
| --- | --- | --- | --- |
| `orElse(T other)` | Returns value in Optional | Returns `other` | Have an acceptable ready-made fallback |
| `orElseGet(Supplier<? extends T>)` | Returns value in Optional | Calls supplier to **produce value T** | Fallback needs to be computed only when missing |
| `orElseThrow()` | Returns value in Optional | Throws `NoSuchElementException` | Missing value is a generic error |
| `orElseThrow(Supplier<? extends X>)` | Returns value in Optional | Calls supplier to **create exception X**, then throws | Need a clear domain error |

Examples of valid fallback values:

```java
String displayName = optionalName.orElse("Anonymous");
String generatedName = optionalName.orElseGet(
        () -> generateDisplayName());
```

This snippet assumes `optionalName` of type `Optional<String>` and a `generateDisplayName()` method exist.

If an empty `optionalName` **is not an error**, using `orElseThrow` can add unnecessary complexity to control flow.

### Eager vs. Lazy Difference in Fallbacks

```java
var name = optionalName.orElse(expensiveDefault());
```

With `orElse`, the argument expression `expensiveDefault()` is evaluated by Java when calling the method, **even if the Optional already has a value**. With `orElseGet(() -> expensiveDefault())`, the fallback is computed only when empty.

`orElseThrow(() -> new SomeException())` is also lazy, but its supplier must return **an exception**, not a fallback value. Do not replace `orElseGet` with `orElseThrow` when missing data can genuinely be recovered.

## 9. `Optional` Chains: Errors Belong to the Final Empty Condition

Many code paths use `map`, `filter`, or `flatMap` before calling `orElseThrow`:

```java
String normalized = findCustomer(id)
        .map(customer -> customer.name)
        .filter(name -> !name.isBlank())
        .orElseThrow(() -> new IllegalStateException(
                "Customer name is missing or blank"));
```

This is illustrative code using `Customer.name` and `findCustomer` from the complete program.

Be aware: after a pipeline, `Optional.empty()` **can stem from multiple causes**:

1. `findCustomer(id)` did not find the customer.
2. The customer's name was empty or whitespace-only, so `filter` removed the element.
3. A `map` returning `null` turned the result into an empty Optional per `Optional.map` rules.

When causes must be distinguished by different error codes, **do not collapse all causes into a single trailing `orElseThrow`**.

Clear separation:

```java
Customer customer = findCustomer(id)
        .orElseThrow(() -> new CustomerNotFoundException(id));

String name = java.util.Optional.ofNullable(customer.name)
        .filter(text -> !text.isBlank())
        .orElseThrow(() -> new IllegalStateException(
                "Customer name is missing or blank"));
```

Now a missing customer is classified differently from invalid customer data. Where `orElseThrow` is placed determines the meaning of the thrown exception.

### An Empty `Optional` Cannot Tell You the Reason

`Optional.empty()` only says **there is no value**; it carries no built-in reason code. If an API must distinguish "does not exist," "unauthorized," "temporarily unavailable," and "system error," do not stuff all of them into `Optional.empty()` and try to guess at the caller. Design another contract (a result type with status, categorized exceptions, or separate operations) when the reason is needed.

## 10. Choose Exceptions by API Contract, Not Automatically by HTTP or Framework

Several sound patterns:

**Optional query:**

```java
Optional<Customer> findCustomer(long id);
```

The caller can use `ifPresent`, `map`, a fallback, or intentionally throw.

**Mandatory data retrieval:**

```java
Customer requireCustomer(long id);
```

This signature can document that not finding the customer throws `CustomerNotFoundException`. In the service layer, use `orElseThrow(() -> ...)` to enforce the contract.

**Query with specific business failure reasons:**

```java
Customer requireActiveCustomer(long id);
```

If you need to distinguish *does not exist* from *deactivated*, check at the corresponding steps and throw exception types reflecting each reason. Do not use the same `NoSuchElementException` for every cause if callers must handle them differently.

**REST controller:** a domain exception can be **mapped** by the HTTP layer to 404/409/422 depending on design. `orElseThrow` itself has no HTTP awareness and **does not automatically return a status**. HTTP status codes, logging, and client-facing messages belong to the application's boundary handling.

**Internal integration:** when a missing value is a configuration error, `IllegalStateException` or a dedicated configuration exception may be more accurate than `CustomerNotFoundException`.

API errors should carry enough context to aid diagnosis, yet **never automatically dump sensitive data, secrets, tokens, or entire objects into exception messages**. Pick loggable IDs/codes and separate internal messages from end-user messages when needed.

## 11. Complete Java 10+ Program, Compiled and Executed

Create the file **`OptionalOrElseThrowDemo.java`**:

```java
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public final class OptionalOrElseThrowDemo {
    static final class Customer {
        final long id;
        final String name;

        Customer(long id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    static final class CustomerNotFoundException extends RuntimeException {
        final long customerId;

        CustomerNotFoundException(long customerId) {
            super("CUSTOMER_NOT_FOUND: id=" + customerId);
            this.customerId = customerId;
        }
    }

    static final class MissingSettingException extends Exception {
        MissingSettingException(String setting) {
            super("Missing setting: " + setting);
        }
    }

    private static final Map<Long, Customer> CUSTOMERS =
            Map.of(1L, new Customer(1L, "Ada"));

    static Optional<Customer> findCustomer(long id) {
        return Optional.ofNullable(CUSTOMERS.get(id));
    }

    static Customer requireCustomer(long id) {
        return findCustomer(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }

    static String requireSetting(Map<String, String> settings, String key)
            throws MissingSettingException {
        return Optional.ofNullable(settings.get(key))
                .orElseThrow(() -> new MissingSettingException(key));
    }

    public static void main(String[] args) throws MissingSettingException {
        System.out.println("default present=" +
                Optional.of("ready").orElseThrow());

        try {
            Optional.<String>empty().orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("default missing=" +
                    ex.getClass().getSimpleName() + ": " + ex.getMessage());
        }

        System.out.println("customer=" + requireCustomer(1L).name);

        try {
            requireCustomer(9L);
        } catch (CustomerNotFoundException ex) {
            System.out.println("domain missing=" + ex.getMessage());
        }

        var supplierCalls = new AtomicInteger();
        var existing = Optional.of("cached").orElseThrow(() -> {
            supplierCalls.incrementAndGet();
            return new IllegalStateException("no cache");
        });
        System.out.println("supplier after present=" +
                supplierCalls.get() + ", value=" + existing);

        try {
            Optional.<String>empty().orElseThrow(() -> {
                supplierCalls.incrementAndGet();
                return new IllegalStateException("no cache");
            });
        } catch (IllegalStateException ex) {
            System.out.println("supplier after empty=" +
                    supplierCalls.get() + ", exception=" + ex.getMessage());
        }

        System.out.println("setting=" +
                requireSetting(Map.of("mode", "safe"), "mode"));

        try {
            requireSetting(Map.of(), "mode");
        } catch (MissingSettingException ex) {
            System.out.println("checked missing=" + ex.getMessage());
        }

        try {
            Optional.<String>empty().orElseThrow(() -> null);
        } catch (NullPointerException ex) {
            System.out.println("null exception=" +
                    ex.getClass().getSimpleName());
        }
    }
}
```

Compile with a JDK supporting `--release 10` and run:

```bash
javac --release 10 OptionalOrElseThrowDemo.java
java OptionalOrElseThrowDemo
```

**Exact stdout during verification:**

```text
default present=ready
default missing=NoSuchElementException: No value present
customer=Ada
domain missing=CUSTOMER_NOT_FOUND: id=9
supplier after present=0, value=cached
supplier after empty=1, exception=no cache
setting=safe
checked missing=Missing setting: mode
null exception=NullPointerException
```

How to read the output:

1. `default present=ready`: `orElseThrow()` returns the present value without throwing.
2. `default missing=NoSuchElementException: No value present`: an empty Optional causes the default exception. The message string was captured from this run; in API design, rely on the **exception type**, not treating the JDK message as a business contract.
3. `customer=Ada`: customer found, returns the object normally.
4. `domain missing=CUSTOMER_NOT_FOUND: id=9`: when not found, throws the custom domain exception with the requested ID.
5. `supplier after present=0`: supplier does not run when a value is present. `supplier after empty=1`: supplier runs when empty and creates `IllegalStateException`.
6. `setting=safe` and `checked missing=...`: the checked-exception method succeeds or throws the right exception type when a setting is missing.
7. `null exception=NullPointerException`: a supplier returning `null` is not a valid way to express "no exception." When Optional is empty, there is no exception to throw, so Java throws `NullPointerException`. This is an **intentional error-demonstration case**, not a recommended design pattern.

The entire program uses only Java SE and constructs compilable at the **Java 10** language level, modular-friendly, while also running on current JDKs.

## 12. Edge Cases and False Assumptions

### 12.1. Supplier Returns `null`

```java
var present = Optional.of("value");
var result = present.orElseThrow(() -> null); // Returns "value".

// Optional.<String>empty().orElseThrow(() -> null);
// When empty: NullPointerException.
```

With a present Optional, the supplier is not invoked so it creates no exception. With an empty Optional, a supplier returning `null` causes `NullPointerException`. Neither a null-returning supplier nor a `null` supplier object is a useful error configuration. In applications, ensure the supplier actually supplies an exception.

### 12.2. Wrong Parameter Form

```java
// WRONG: orElseThrow does not accept an Exception instance directly.
// optional.orElseThrow(new IllegalStateException("missing"));

// RIGHT: pass a Supplier creating the Exception.
optional.orElseThrow(() -> new IllegalStateException("missing"));
```

The snippet requires a valid `optional` variable of type `Optional<T>`. Another mistake is producing a **fallback value** instead of an exception:

```java
// WRONG: Supplier<String> is not Supplier<? extends Throwable>.
// optional.orElseThrow(() -> "fallback");
```

`orElseThrow` requires a supplier producing a suitable `Throwable` subtype.

### 12.3. Checked Exception but Forgot `throws`

```java
static String requireName(Optional<String> name)
        throws java.io.IOException {
    return name.orElseThrow(
            () -> new java.io.IOException("Name unavailable"));
}
```

If `throws IOException` is omitted from the signature and the checked exception is not handled validly, the compiler reports an error. `orElseThrow` does not turn a checked exception into an unchecked one. This is a Java type-system requirement, not a runtime bug.

### 12.4. Constructing an Exception Unrelated to the Cause

A call such as:

```java
findCustomer(id).orElseThrow(
        () -> new IllegalArgumentException("bad request"));
```

can obscure meaning: not finding a record does not necessarily mean the request had invalid syntax or arguments. Choose `CustomerNotFoundException(id)` or an error type reflecting the true business contract.

Likewise, do not use `NoSuchElementException` as the sole stand-in for access denied, network failures, authorization errors, or data validation failures when callers need to distinguish and handle those cases.

### 12.5. Overly Verbose or Leaky Exceptions

Do not stuff sensitive data or security credentials into exception messages for "easier debugging." When diagnostics are needed, use stable error codes, correlation IDs, and controlled logging per system policy. A domain exception can carry structured fields so handlers decide what message may be exposed externally.

### 12.6. Using `Optional.empty()` as a Catch-All Signal for Every Error

`Optional.empty()` describes only **no result**, without distinguishing why. Do not catch every I/O or database exception, convert it to `Optional.empty()`, and then let `orElseThrow()` report `NoSuchElementException`; that loses the true cause and hampers operations. Data-source failures should remain appropriate errors; only "does not exist" is naturally an empty Optional.

### 12.7. Using `orElseThrow` When a Valid Fallback Exists

If the product allows anonymous users, default settings, or treating "not found" as a normal branch, throwing an exception only introduces unnecessary control flow. Use `Optional` at the call site, `orElse`, or `orElseGet` as needed.

### 12.8. Calling `orElseThrow()` and Immediately Catching It to Continue Normally

```java
// Code to reconsider if "missing" is a frequent occurrence:
try {
    return maybe.orElseThrow();
} catch (NoSuchElementException ex) {
    return defaultValue;
}
```

This is illustrative code inside a method body having `maybe` and `defaultValue`. If missing data is normal, writing `return maybe.orElse(defaultValue);` or `return maybe.orElseGet(...);` is more direct and avoids using exceptions for ordinary business branching.

## 13. Choosing Throw Points for Consistent Errors

### 13.1. The Service Owns the "Mandatory" Meaning

Example:

```java
Customer requireCustomer(long id) {
    return repository.findCustomer(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

The repository owns the query contract; the service owns mandatory existence. This exception is part of `requireCustomer`'s contract.

### 13.2. Do Not Throw Too Early When the Caller Can Handle Absence

For instance, a screen can show a prompt instead of an error:

```java
String label = repository.findCustomer(id)
        .map(customer -> customer.name)
        .orElse("Customer not found");
```

In that case, throwing in the repository forces the UI layer to catch an exception just to render a normal branch. Returning `Optional` is cleaner.

### 13.3. Do Not Throw Too Late and Lose the Cause

If a pipeline filters out an element for being invalid yet only throws `NoSuchElementException` at the end, the caller cannot tell "does not exist" from "did not satisfy condition." Place `orElseThrow` at each meaningful boundary when separate classification is needed.

### 13.4. Documenting the Contract

In the Javadoc of a mandatory API:

```java
/**
 * Returns a required customer.
 *
 * @throws CustomerNotFoundException if no customer exists for id
 */
static Customer requireCustomer(long id) {
    return findCustomer(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
```

This is a member snippet in an example class, not standalone runnable code. Javadoc clarifies what error callers should expect, even when the exception is unchecked and the signature does not require `throws`.

## 14. Testing Both Behavioral Branches Properly

The most valuable tests verify not merely that statements compile, but the **branches** of the contract.

| Test Case | Expectation |
| --- | --- |
| `Optional.of(value).orElseThrow()` | Returns exact value |
| `Optional.empty().orElseThrow()` | Throws `NoSuchElementException` |
| `Optional.of(value).orElseThrow(supplier)` | Returns value and **does not call supplier** |
| `Optional.empty().orElseThrow(supplier)` | Calls supplier and throws exact exception type |
| Service `requireCustomer(foundId)` | Returns exact customer |
| Service `requireCustomer(missingId)` | Throws `CustomerNotFoundException` with matching ID |
| Checked exception `requireSetting(...)` missing key | Throws `MissingSettingException`; caller must catch/declare |
| Supplier returns null when Optional is empty | `NullPointerException`; this is a supplier bug |

If using a test framework, assert the exception type and structured fields rather than arbitrarily matching JDK message strings. For business exceptions you designed, you can test specific error codes, IDs, or domain properties.

Also test null input when creating the Optional:

```java
String maybeNull = null;
var optional = java.util.Optional.ofNullable(maybeNull);

System.out.println(optional.isEmpty()); // true (Java 11+)
```

The snippet above illustrates `isEmpty()`, which was added in **Java 11**. In a project strictly targeting Java 10, you can use `!optional.isPresent()` or call `orElseThrow` to verify the empty scenario; the core point is using `Optional.ofNullable` if the source may be null. `Optional.of(null)` itself throws `NullPointerException` upon creation, before `orElseThrow` can even be called.

**Do not misunderstand:** `Optional.orElseThrow` can only be called on an actual Optional object. If the Optional variable itself is `null`, attempting to invoke the method causes `NullPointerException`, not `NoSuchElementException` or the supplier-provided exception.

## 15. Code Review Checklist Before Using `orElseThrow`

- [ ] **Is a missing value here truly an error?** If not, keep `Optional` or use a fallback.
- [ ] **Is the default `NoSuchElementException` clear enough for callers?** If not, create a domain exception.
- [ ] **Is the exception thrown at the right layer?** Repositories can return `Optional.empty()`; services/boundaries decide the mandatory contract.
- [ ] **Does emptiness have one meaning or multiple meanings?** If multiple causes need distinct classification, split the pipeline or use an appropriate result model.
- [ ] **Does the supplier return a non-null exception?** Do not pass an exception instance or fallback value directly to the Supplier overload.
- [ ] **Is there a checked exception?** Is it properly caught with `catch` or declared with `throws`?
- [ ] **Does the exception have safe and sufficient context?** Loggable IDs/codes; do not put secrets into messages.
- [ ] **Does code depend on JDK default messages?** Tests should rely on exception type, not mutable strings.
- [ ] **Does the supplier contain only error-creation work?** Do not rely on supplier side effects on the present branch.
- [ ] **Would `orElse` or `orElseGet` be better?** Especially when missing data is a normal state.
- [ ] **Are API errors documented?** Callers know when a specific exception may occur.
- [ ] **Are both present and empty tested?** Including exception type, checked/unchecked, and laziness.

## 16. Self-Check Questions with Answers

**Question 1.** What exception type does `Optional.empty().orElseThrow()` throw?

**Answer:** `NoSuchElementException`, an unchecked exception in `java.util`. The no-parameter form exists since Java 10.

**Question 2.** With `Optional.of("A").orElseThrow(() -> new IllegalStateException("missing"))`, is the exception created?

**Answer:** No. Because the Optional has a value, `orElseThrow` returns `"A"` without calling the supplier.

**Question 3.** Why is `() -> new CustomerNotFoundException(id)` required instead of passing `new CustomerNotFoundException(id)` directly?

**Answer:** The overload takes `Supplier<? extends X>`. A lambda supplies the exception **when missing**, matches the signature, and avoids allocating an exception object on the present branch.

**Question 4.** When a lookup API allows "not found," should it return `Optional.empty()` or always throw an exception?

**Answer:** Usually it should return `Optional.empty()` per its query contract. Callers/services can choose a fallback or `orElseThrow` where the value becomes mandatory.

**Question 5.** Business contract requires reporting "customer with ID 9 not found." How do `orElseThrow()` and `orElseThrow(() -> new CustomerNotFoundException(9))` differ?

**Answer:** The default form throws `NoSuchElementException` without specific domain semantics. The second throws `CustomerNotFoundException` carrying the ID, which error-handling layers can classify clearly.

**Question 6.** If the supplier creates `IOException`, does the method need `throws IOException`?

**Answer:** Yes, or the checked exception must be handled with `try/catch`. The generic overload has `throws X`, and Java applies checked-exception checking according to type `X`.

**Question 7.** How does `orElseThrow(() -> null)` behave?

**Answer:** If Optional has a value, the supplier is not called, so it returns the value normally. If empty, the supplier returns `null`, causing `NullPointerException`; this is bad code to avoid.

**Question 8.** Does `orElseThrow` automatically turn `CustomerNotFoundException` into HTTP 404?

**Answer:** No. HTTP status codes must be mapped in the controller/exception handler according to API policy; Java `Optional` has no tie to HTTP.

**Question 9.** A pipeline `findCustomer(id).filter(c -> c.active).orElseThrow(...)` produces no value. Can you conclude the customer does not exist?

**Answer:** No. Either the customer was not found, or the customer exists but failed `filter`. If separate "not found" and "inactive" errors are needed, split the steps and create exceptions at each point.

**Question 10.** Do `orElse("Anonymous")` and `orElseThrow()` serve equivalent roles?

**Answer:** No. `orElse` provides a replacement value when empty; `orElseThrow` treats empty as an error. Choose based on the business contract.

**Question 11.** Should production code compare against the exception message `"No value present"` to identify the error?

**Answer:** No. Use an exception type or error code controlled by the application, avoiding reliance on default JDK text.

**Question 12.** Can a single empty Optional convey multiple distinct error causes?

**Answer:** No. `Optional.empty()` only expresses absence. If multiple causes need classification, use an appropriate result/exception design or separate validation points.

## 17. Official References Still Valid

- [Java SE — `Optional.orElseThrow()` and `orElseThrow(Supplier)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): contracts of both overloads, `NoSuchElementException`, and exception suppliers.
- [Java SE — `NoSuchElementException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html): Java Collections unchecked exception type.
- [Java SE — `Supplier<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Supplier.html): functional interface used to create an exception when needed.
- [Java SE — `RuntimeException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/RuntimeException.html): foundation for unchecked business exceptions.
- [Java Language Specification — Chapter 11, Exceptions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-11.html): checked/unchecked exception system and handling/declaration rules.
- [Java SE — `Optional.orElse` and `orElseGet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): distinguishing fallbacks from throwing exceptions.

**Conclusion:** `orElseThrow()` is a clear way to say "the value must exist, and the default exception suffices." `orElseThrow(() -> new DomainException(context))` is the way to say "the value must exist **under a specific business contract**." Choose based on API semantics, handling layer, and caller requirements—not syntax brevity.