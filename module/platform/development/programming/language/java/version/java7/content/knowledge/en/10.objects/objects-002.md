# Input Validation with `Objects.requireNonNull` (Java 7+)

> **Context:** `java.util.Objects` is a utility class introduced in Java 7. `Objects.requireNonNull(...)` is primarily designed to verify that **a required reference is not `null`** at the boundary of methods, constructors, and data-holding objects. When a contract does not accept `null`, the method reports the error **right where the parameter is received**, rather than letting a confusing `NullPointerException` arise many steps later. The two basic overloads from Java 7 are still used in Java 17+; the overload taking `Supplier<String>` has been available since Java 8. This is current practice, not a legacy approach.

## 1. The problem: detect `null` at the boundary instead of letting errors propagate far

Suppose a method receives a required username:

```java
static String greet(String username) {
    return "Hello, " + username.trim();
}
```

This is a **snippet placed inside a Java class**, not a standalone program. If `username == null`, the call to `trim()` can produce a `NullPointerException` in the middle of the logic. The caller will have to trace the stack trace to figure out which parameter was supposed to be non-null.

Move the condition to the beginning of the method:

```java
import java.util.Objects;

static String greet(String username) {
    Objects.requireNonNull(username, "username must not be null");
    return "Hello, " + username.trim();
}
```

This is still a **snippet inside a class**. If the parameter is null, the method throws `NullPointerException` with a clear message at the check step. If non-null, the code proceeds as normal. It does not modify the username value, does not replace `trim()`, and does not automatically check for an empty name.

**Fail-fast** here means: when the caller violates a "no-null accepted" contract, the system detects it early and clearly. It does **not** mean every business error should be represented by `NullPointerException`, nor does it mean every Java expression must be wrapped with `requireNonNull`.

## 2. Core API and exact return behavior

Signatures to know:

```java
public static <T> T requireNonNull(T obj);
public static <T> T requireNonNull(T obj, String message);
public static <T> T requireNonNull(T obj, Supplier<String> messageSupplier);
```

These are **abbreviated signatures for learning the API** from `java.util.Objects`, not three methods to redeclare in your project. `Supplier` is `java.util.function.Supplier`.

| Overload | Available since | When `obj != null` | When `obj == null` |
| --- | --- | --- | --- |
| `requireNonNull(obj)` | Java 7 | Returns `obj` itself | Throws `NullPointerException` |
| `requireNonNull(obj, "message")` | Java 7 | Returns `obj` itself | Throws `NullPointerException` with the provided message |
| `requireNonNull(obj, () -> "message")` | Java 8 | Returns `obj` itself, does not invoke supplier for message | Invokes supplier to get message, then throws `NullPointerException` |

**Three important points:**

1. This is a **generic method**: the type parameter is `T` and the return value is also `T`. When the input is valid, no manual cast is needed.
2. It **returns the exact object received**, without cloning, converting data, or mutating the object's state.
3. For `null` input, it **throws an exception**; it does not return `null` and does not return a default value.

### 2.1. `requireNonNull` differs from `Objects.nonNull`

`Objects.nonNull(x)` returns a `boolean` for condition checking (Java 8+); `Objects.requireNonNull(x)` either returns `x` or **throws an error**. The two APIs serve different goals:

```java
if (Objects.nonNull(value)) {
    // Handle when value is non-null.
}

String required = Objects.requireNonNull(value, "value required");
```

This is a **snippet** with `String value` already declared. Use `nonNull` when an optional branch is valid. Use `requireNonNull` when `null` is a **contract violation of the method/constructor**.

`Objects.isNull(x)` similarly returns the inverse boolean, often useful as a method reference in streams. Do not choose them over `requireNonNull` if the goal is **requiring a value to be present**.

## 3. Complete example: required parameters and constructors

Save as `RequireNonNullBasicsDemo.java`:

```java
import java.util.Objects;

public class RequireNonNullBasicsDemo {
    static final class UserProfile {
        private final String username;

        UserProfile(String username) {
            this.username = Objects.requireNonNull(
                    username, "username must not be null");
        }

        String greet() {
            return "Hello, " + username;
        }
    }

    static String normalize(String input) {
        String checked = Objects.requireNonNull(input, "input required");
        return checked.trim();
    }

    public static void main(String[] args) {
        String text = " java ";
        String same = Objects.requireNonNull(text, "text required");
        System.out.println("sameReference=" + (same == text));
        System.out.println("normalized=" + normalize(text));
        System.out.println(new UserProfile("Lan").greet());

        try {
            new UserProfile(null);
        } catch (NullPointerException error) {
            System.out.println("error=" + error.getMessage());
        }
    }
}
```

Run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 RequireNonNullBasicsDemo.java
java RequireNonNullBasicsDemo
```

Stdout **verified by compiling and running**:

```text
sameReference=true
normalized=java
Hello, Lan
error=username must not be null
```

Explanation:

- `Objects.requireNonNull(text, ...)` returns **the same reference**, so `same == text` is `true`.
- `normalize` checks first and then calls `trim()`. The trim operation alters the resulting string, **not** `requireNonNull`.
- `UserProfile` uses `Objects.requireNonNull` directly when assigning the `final` field. Therefore, a successfully constructed instance always has a non-null `username` field, provided other invariants are not broken through external mechanisms.
- Passing `null` to the constructor throws a `NullPointerException` with the programmer-supplied message. Including the parameter name in the message helps callers identify the exact violated contract.
- `try/catch` in `main` is only meant to **illustrate the output of the error case**; in a real application, an API might let this error propagate to an appropriate handling layer instead of catching it and continuing as if nothing happened.

**Two places where it fits best:** at the very start of a public method with required parameters, and when creating an immutable object whose fields do not accept null.

## 4. Concise syntax using the return value

Because the method returns the input reference itself when valid, both of the following forms are valid:

```java
Objects.requireNonNull(name, "name required");
this.name = name;
```

and:

```java
this.name = Objects.requireNonNull(name, "name required");
```

These are **two alternative snippets** in a constructor with a `name` field. The second form expresses the constraint directly at assignment, avoiding an extra line when unnecessary.

### 4.1. Generics preserve the exact type

```java
static <T> T requireValue(T input) {
    return Objects.requireNonNull(input, "input required");
}
```

This is a snippet requiring `import java.util.Objects`. When called with `Integer`, it returns `Integer`; with `Customer`, it returns `Customer`. There is no need to widen to `Object` and cast back.

However, preserving the type **does not prove that the object inside is valid in every respect**. A non-null `List<String>` can still contain null elements if the list implementation allows them. A non-null `User` can still have an `address == null` field if the class allows it. `requireNonNull` checks **only the direct reference passed in**; it does not perform deep validation.

### 4.2. When is a temporary variable needed?

```java
String checkedName = Objects.requireNonNull(name, "name required");
String normalized = checkedName.strip();
```

This is a Java 11+ snippet because `String.strip()` was added in Java 11. The variable `checkedName` can be useful when separating validation and transformation steps improves clarity. You do not have to create a temporary variable for every `requireNonNull`.

### 4.3. Multi-parameter constructors

```java
public Customer(String id, String email, Address address) {
    this.id = Objects.requireNonNull(id, "id required");
    this.email = Objects.requireNonNull(email, "email required");
    this.address = Objects.requireNonNull(address, "address required");
}
```

This is a **snippet** inside a `Customer` class with appropriate fields and `Address` class. Each message identifies a specific parameter. When a constructor has multiple parameters of the same type, messages containing the parameter name make diagnosis easier; avoid putting personal/secret parameter data into log messages.

**Order note:** Java evaluates expressions in execution order. The constructor stops at the first check that fails. If there were side effects before the checks, they may have already occurred. Therefore, validate required parameters **before operations with major effects** such as writing files, calling APIs, or updating a database.

## 5. The message-string overload: advantages and limits

The most common form in modern API code:

```java
Objects.requireNonNull(repository, "repository must not be null");
```

- If `repository` is non-null, the check succeeds and the object is returned.
- If null, `NullPointerException.getMessage()` receives the string supplied by the caller.
- `message` is used for diagnosing API errors; it **does not automatically become a JSON response**, HTTP status, or UI validation mechanism.
- If using the overload **without a message**, you should not write tests relying on a fixed message. Message details of other `NullPointerException` instances can depend on the context and JDK; providing an explicit message is a good choice when documenting a contract.

Messages should be **short, naming the parameter and condition**:

```text
customerId must not be null
repository is required
request must not be null
```

Avoid putting raw tokens, passwords, health data, or private information into the message solely for debugging. Logging systems may expose exception messages to many parties.

### 5.1. The message does not change the exception type

Even if the message is `"bad request"` or `"user input invalid"`, the thrown exception type is still `NullPointerException`. If the API contract requires returning `IllegalArgumentException` for a negative quantity, or a custom validation error for customer data, you must **check that condition with an appropriate mechanism**. You cannot change the exception type of `requireNonNull` by passing a different message.

## 6. Java 8+: generating messages on demand with `Supplier<String>`

The overload:

```java
Objects.requireNonNull(value, () -> "value must not be null");
```

uses a `Supplier<String>`. Java **only invokes `supplier.get()` when the input reference is null**, so building the message can be deferred until an error actually occurs.

Save as `RequireNonNullLazyDemo.java`:

```java
import java.util.Objects;
import java.util.function.Supplier;

public class RequireNonNullLazyDemo {
    public static void main(String[] args) {
        int[] evaluations = {0};
        Supplier<String> message = () -> {
            evaluations[0]++;
            return "name must not be null";
        };

        String name = Objects.requireNonNull("Lan", message);
        System.out.println("name=" + name);
        System.out.println("afterValid=" + evaluations[0]);

        try {
            Objects.requireNonNull(null, message);
        } catch (NullPointerException error) {
            System.out.println("error=" + error.getMessage());
        }
        System.out.println("afterNull=" + evaluations[0]);
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RequireNonNullLazyDemo.java
java RequireNonNullLazyDemo
```

Verified stdout:

```text
name=Lan
afterValid=0
error=name must not be null
afterNull=1
```

This demonstrates:

1. Input `"Lan"` is non-null, so the message supplier is **not called**, and `evaluations[0] == 0`.
2. For null input, the supplier is called to create the message before throwing NPE, so the counter increments to 1.
3. No rule allows replacing input validation by **merely calling a supplier**: the supplier is only a mechanism for creating error details.

### 6.1. When should you use a Supplier?

If the message is expensive to compute or only makes sense when an error happens, a lazy message can be reasonable:

```java
Objects.requireNonNull(data, () -> "Missing data in stage " + stage);
```

This is a snippet with `data` and `stage` already in scope; the string-building expression lives inside the lambda and executes only on null. If the message is a short constant like `"data required"`, the `String` overload is usually simpler.

**The cost is not zero:** creating a lambda/supplier can also have a cost; the `Objects` documentation advises weighing the cost of creating the supplier against creating the string directly. Do not assume `Supplier` is always faster. Use a profiler when performance is genuinely an issue.

### 6.2. Do not put important side effects in the message supplier

If the supplier emits an event or mutates data, that side effect **only happens on the null branch**. This easily causes program bugs if you expect it to always run. Keep the supplier essentially pure: only build the descriptive string. If the supplier itself throws an exception, that exception may surface instead of the expected NPE — avoid making error messages depend on operations that can fail, such as database queries.

### 6.3. Do not confuse `Supplier` creation time with execution time

Java still has to **evaluate the argument expression** to pass a supplier into the method. However, the lambda body is deferred until `get()` is called. Saying "anything involving a lambda has zero cost when the input is valid" is inaccurate. What is deferred is **the message computation inside the supplier**.

## 7. `requireNonNull` does not replace business validation

Null is only one form of invalid input. The following conditions are **not guaranteed** by `Objects.requireNonNull`:

| Data type | Null check | Additional checks often needed |
| --- | --- | --- |
| `String` | Reference must exist | Non-empty, non-blank, length, pattern, normalization |
| `Integer` | Wrapper non-null | Positive value, range, relation to other parameters |
| `Collection` | Collection non-null | Non-empty, valid elements, no null elements if contract forbids them |
| `List<Customer>` | List itself non-null | Each customer non-null, valid IDs |
| `Path` | Path object non-null | Permissions, existence, valid path per application |
| DTO/request | Object non-null | Fields, cross-field constraints, business rules |

If null is a programming error by the caller, using `requireNonNull` is natural. If a user request needs to aggregate multiple error messages, use a structured validation mechanism to return the proper status, rather than catching NPE and returning raw messages/stack traces to the user.

### 7.1. Complete example: null, quantity, and blank string are three different things

Save as `RequireNonNullValidationDemo.java`:

```java
import java.util.Objects;

public class RequireNonNullValidationDemo {
    static int validatedQuantity(Integer quantity) {
        int value = Objects.requireNonNull(
                quantity, "quantity must not be null");
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return value;
    }

    static String validatedSku(String sku) {
        Objects.requireNonNull(sku, "sku must not be null");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        return sku;
    }

    public static void main(String[] args) {
        System.out.println("quantity=" + validatedQuantity(3));
        System.out.println("sku=" + validatedSku("SKU-7"));

        try {
            validatedQuantity(null);
        } catch (NullPointerException error) {
            System.out.println("quantityNull=" + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }

        try {
            validatedQuantity(0);
        } catch (IllegalArgumentException error) {
            System.out.println("quantityRange=" + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }

        try {
            validatedSku(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("skuBlank=" + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RequireNonNullValidationDemo.java
java RequireNonNullValidationDemo
```

Confirmed stdout:

```text
quantity=3
sku=SKU-7
quantityNull=NullPointerException: quantity must not be null
quantityRange=IllegalArgumentException: quantity must be positive
skuBlank=IllegalArgumentException: sku must not be blank
```

**Key points:**

- `quantity` is an `Integer`, which can be null. Before unboxing to `int`, `Objects.requireNonNull` ensures it is non-null; if null, the message is clear.
- For `quantity == 0`, the reference is **non-null** but the value is **invalid**; hence the `value <= 0` check and `IllegalArgumentException` for range violation.
- For `sku == " "`, the string is **non-null** but contains no non-whitespace characters; `String.isBlank()` (Java 11+) detects this.
- `requireNonNull` has existed since Java 7, whereas `String.isBlank` is only from Java 11. This example uses Java 17+ to combine current APIs.
- The `try/catch` blocks in `main` isolate each error solely to demonstrate the exact outputs; production applications are not recommended to catch every `NullPointerException`.

### 7.2. Note on autounboxing with primitive types

`int`, `long`, and `boolean` are primitives and **cannot hold null**. `Objects.requireNonNull` is designed for object references; with primitives, boxing only makes code harder to read and provides no real null-checking benefit.

An important scenario:

```java
static void process(int value) {
    // ...
}

Integer nullable = null;
process(nullable); // NullPointerException due to unboxing at the call site.
```

This is an illustrative snippet: the `process` method accepts a primitive. If `nullable` is null, Java must unbox `Integer` to `int` before calling; therefore the error happens **before the `process` body runs**. To check for null with a message you control, validate the `Integer` wrapper **before converting to primitive**, as in `validatedQuantity(Integer)`.

## 8. When fields belong to an immutable object, protect invariants in the constructor

A successfully constructed object should have valid required fields according to its contract. With a constructor:

```java
final class EmailMessage {
    private final String recipient;
    private final String subject;

    EmailMessage(String recipient, String subject) {
        this.recipient = Objects.requireNonNull(recipient, "recipient required");
        this.subject = Objects.requireNonNull(subject, "subject required");
    }
}
```

This is a valid class snippet when `java.util.Objects` is imported. It guarantees **both fields are non-null** after construction. However, `recipient` could still be `""` or a syntactically invalid email string; `subject` could be a blank string. If the application requires a valid email format, another validation step is needed.

### 8.1. Records in modern Java

Java records became an official feature in Java 16. Invariants can be placed in a compact constructor:

```java
record CustomerKey(String region, String id) {
    CustomerKey {
        Objects.requireNonNull(region, "region required");
        Objects.requireNonNull(id, "id required");
    }
}
```

This is a Java 16+ snippet; use JDK 17 or higher. With a record compact constructor, Java assigns the component parameters to the corresponding fields after the constructor body according to record semantics. This check does not normalize values or enforce other business rules. You do not need to use records to benefit from `requireNonNull` — regular classes remain a valid choice.

### 8.2. Do not rely on constructor checks if the object is still mutable

If a field has a setter allowing null reassignment after construction, the constructor's invariant can be broken. Validate at every appropriate **state-mutating** boundary:

```java
void setDisplayName(String displayName) {
    this.displayName =
        Objects.requireNonNull(displayName, "displayName required");
}
```

This is a snippet inside a class with a `displayName` field. Put validation in the update method rather than expecting the constructor to guard future updates.

## 9. Where in the call chain should it be placed?

A layered application may have controllers, services, and repositories. Not every layer needs to repeat the same `requireNonNull` message for the same data, yet every public contract should make its **preconditions** clear.

Example:

```java
public InvoiceService(InvoiceRepository repository) {
    this.repository = Objects.requireNonNull(repository, "repository required");
}

public Invoice createInvoice(CreateInvoiceCommand command) {
    Objects.requireNonNull(command, "command required");
    // Validate command contents then execute business logic.
}
```

This is a snippet with hypothetical application classes, not a standalone runnable program.

- **Constructor dependency:** detects a missing repository **right at object wiring**, instead of surfacing a hard-to-trace NPE only when a user invokes the feature.
- **Public service method:** may require a non-null command, though the command's fields must still be validated via an appropriate validation/constructor structure.
- **Repository/database:** SQL errors, connection issues, or missing records do not automatically mean "null parameter"; do not turn every error in this layer into an NPE.
- **Boundary with user data:** decide between a validation result (such as HTTP 400 with per-field details) and an exception based on the API contract. Do not send stack traces or raw system errors to the client.

### 9.1. Why "putting `requireNonNull` everywhere" is not good design

Checking at **boundary-enforcing points** is usually more worthwhile than inserting a check every time a field is read. If an immutable object has already been validated in its constructor and cannot be reassigned, repeating `requireNonNull` in every getter adds little value.

Focus on:
- Public method/constructor parameters documented as required.
- Injected dependencies stored in fields.
- Results from external APIs when the caller contract **does not accept null**.
- Data passed across boundaries between modules with different nullability contracts.

Do not use `requireNonNull` to mask an inconsistent nullability design.

## 10. Return values from external APIs and pitfalls when handling Maps

Sometimes an API is allowed to return null when data is not found. For example, `Map.get(key)` can return null when the key does not exist **or** when the key maps to null (if the implementation permits null values).

```java
String displayName =
    Objects.requireNonNull(namesById.get(userId), "displayName missing");
```

This is a snippet with `Map` `namesById` and `userId` already in scope. If the value from `get` is null, this throws NPE; it **does not distinguish** "key absent" from "key present with null value". If the application needs those two cases separated, use an explicit API/check like `containsKey` according to the map's contract.

**Important:** if "no data" is a **valid** state, do not casually call `requireNonNull`. You can use `Optional`, a status-bearing result, or handle the not-found branch:

```java
Optional<String> maybeName = Optional.ofNullable(namesById.get(userId));
```

This is a Java 8+ snippet importing `java.util.Optional`. It expresses **possible absence**, whereas `requireNonNull` expresses **mandatory presence**. Not every null is a programming bug.

### 10.1. A non-null List is not enough

```java
Objects.requireNonNull(items, "items required");
for (String item : items) {
    Objects.requireNonNull(item, "items must not contain null");
}
```

This is a snippet inside a method with `Collection<String> items`. The first check protects the **collection**; the loop protects **each element**. A non-null list can still contain null. If null elements are disallowed, you can consider an appropriate **immutable collection** or validate each element upon receipt.

**Example with modern APIs:** `List.of(...)` (Java 9) does not accept null elements. But that does **not** mean every `List` created in other ways also rejects null. Follow the contract of the actual implementation.

### 10.2. Streams and method references

```java
List<String> checked = items.stream()
        .map(Objects::requireNonNull)
        .toList();
```

This is a Java 16+ snippet due to `Stream.toList()`, assuming `items` is an existing list and required imports are present. `map(Objects::requireNonNull)` applies the check to each element **when the stream is consumed**, not when the pipeline is constructed. If you need to identify the exact invalid index/element, a loop with an index and specific message is often better. Using a stream solely because it is "short" does not make it easier to debug.

## 11. Java 9+: when null is valid and a fallback is needed, use a different API

`Objects.requireNonNull` has a **reject-null** policy. If null is valid and the application wants a **non-null** default value, Java 9 added:

```java
Objects.requireNonNullElse(obj, defaultObj);
Objects.requireNonNullElseGet(obj, supplier);
```

These are illustrative usage signatures:

- `requireNonNullElse` returns `obj` if non-null; if null, uses `defaultObj` and requires the fallback to be non-null.
- `requireNonNullElseGet` returns `obj` if non-null; if null, invokes the supplier to generate the fallback and requires the result to be non-null.
- Neither method **exists in Java 7 or Java 8**; use them when the project runs on Java 9+.
- If both the input and the fallback are null, they throw `NullPointerException` instead of returning null.

### 11.1. Complete example distinguishing fail-fast from fallback

Save as `RequireNonNullElseDemo.java`:

```java
import java.util.Objects;
import java.util.function.Supplier;

public class RequireNonNullElseDemo {
    public static void main(String[] args) {
        String first = Objects.requireNonNullElse("Lan", "Guest");
        String second = Objects.requireNonNullElse(null, "Guest");

        int[] fallbackCalls = {0};
        Supplier<String> fallback = () -> {
            fallbackCalls[0]++;
            return "Guest";
        };

        String supplied = Objects.requireNonNullElseGet(null, fallback);
        String retained = Objects.requireNonNullElseGet("Mai", fallback);

        System.out.println("first=" + first);
        System.out.println("second=" + second);
        System.out.println("supplied=" + supplied);
        System.out.println("retained=" + retained);
        System.out.println("fallbackCalls=" + fallbackCalls[0]);

        try {
            Objects.requireNonNullElse(null, null);
        } catch (NullPointerException error) {
            System.out.println("bothNull=" + error.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RequireNonNullElseDemo.java
java RequireNonNullElseDemo
```

Verified stdout:

```text
first=Lan
second=Guest
supplied=Guest
retained=Mai
fallbackCalls=1
bothNull=NullPointerException
```

**Analysis:**

- `first` uses the first object because it is non-null; `second` uses the fallback `"Guest"`.
- `requireNonNullElseGet(null, fallback)` invokes the supplier, incrementing the counter.
- `requireNonNullElseGet("Mai", fallback)` does not invoke the supplier, because the primary object is already valid.
- `requireNonNullElse(null, null)` throws NPE; the API requires a non-null fallback result.

**Choose by contract, not syntax preference:** if a missing `userId` is a caller error, use `requireNonNull(userId)`. If a missing `displayName` is allowed and needs a default display value, `requireNonNullElse(displayName, "Guest")` can make sense. Returning a fallback when an error should be reported as a bug easily hides bad data.

### 11.2. Eager vs. lazy fallback

With:

```java
Objects.requireNonNullElse(value, computeDefault());
```

Java must **evaluate `computeDefault()` before calling the method**, even if `value` is non-null. If the default is expensive and should only be computed when missing, choose:

```java
Objects.requireNonNullElseGet(value, () -> computeDefault());
```

This is a snippet with `value` and `computeDefault()` of compatible types. `Supplier` is only invoked when a fallback is needed. This parallels the lazy message supplier idea of `requireNonNull`, but **the purpose is different**: one generates an error message, while the other generates a default value.

## 12. Common pitfalls when using `requireNonNull`

### 12.1. Only replacing a natural NPE with an NPE with a message does not make data valid

`requireNonNull(x)` is a precondition check for a reference. It does not change the type, content, or value range, nor guarantee other dependencies. After checking a `String`, the string can still be blank or contain invalid characters.

### 12.2. Throwing the wrong error type from user data

At the Java API layer, an NPE can be reasonable when a caller passes null into a parameter documented as non-null. But in a web application, a missing JSON field may need a **structured** error response rather than returning a raw NPE stack trace. Choose the right API boundary and do not wrap entire business logic blocks in `catch (NullPointerException e)` to guess which field failed.

### 12.3. Checking after already dereferencing

```java
int length = input.length();
Objects.requireNonNull(input, "input required");
```

This is a **snippet with an incorrect check placement**: if `input` is null, `length()` already throws before you provide your message. Place the precondition **before the first use**.

### 12.4. Checking a reference and then reusing a mutable field that can change

In multithreaded code, if a field `currentConfig` can be reassigned, checking and then re-reading the field does not necessarily guarantee the same reference.

```java
Config local = Objects.requireNonNull(currentConfig, "config required");
local.apply();
```

This is a snippet with a hypothetical `Config` type and members. Saving the reference into a local variable ensures both operations use **the same checked object**; it does not magically create thread safety for the object's internal contents or other mutable state. Use proper synchronization mechanisms when needed.

### 12.5. Overload ambiguity when passing an untyped null argument

Since Java 8, both `(T, String)` and `(T, Supplier<String>)` overloads exist. An expression:

```java
Objects.requireNonNull(value, null);
```

can become **ambiguous for overload resolution** because Java does not know whether the second `null` is meant as a `String` or a `Supplier<String>`. This is an **intentional example for recognizing a compile-time error**. In real code, provide an explicit message or clear lambda; there is no reason to pass null as the message.

### 12.6. Checking null where null has a valid meaning

For example, a filter with an optional `query` parameter. If `null` means "do not filter", calling `requireNonNull(query)` alters the contract. Distinguish **required** from **optional** in API design before choosing a check.

### 12.7. Using Supplier purely out of premature optimization

For a constant message, `"parameter required"` is not necessarily more expensive than a lambda. A Supplier can help when message construction is complex, but consider code clarity and how often the error path runs before optimizing. Do not put slow operations or side effects inside the supplier unless that is intentional behavior.

### 12.8. Primitives, boxed types, and nullability

`int` cannot be null, `Integer` can; if unboxing happens before a method receives the primitive, an NPE occurs at the caller. Validate the wrapper parameter as soon as it enters the boundary requiring non-null.

## 13. Designing tests for `requireNonNull`

A useful test suite should verify:

1. **Valid input:** the return value is the original object itself. For immutable objects or constructors, relevant invariants are preserved.
2. **Null input:** the exception type is specifically `NullPointerException`.
3. **Message with String overload:** `getMessage()` matches the **application-supplied** message, not a system-dependent one.
4. **Supplier overload:** the supplier is not called when the object is non-null; it is called when the object is null.
5. **Other validations:** non-null values that fail range/blank rules are still rejected by their own checks.
6. **No side effects before preconditions:** operations that should not happen when data is null are placed after validation.
7. **Fallback results:** if using Java 9+ APIs, test non-null primary, null primary with valid fallback, and null fallback.

### 13.1. JUnit 5 when the project has a test framework

In a project using JUnit 5, you can write:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Objects;
import org.junit.jupiter.api.Test;

class RequiredArgumentTest {
    @Test
    void rejectsNull() {
        NullPointerException error = assertThrows(
                NullPointerException.class,
                () -> Objects.requireNonNull(null, "name required")
        );
        assertEquals("name required", error.getMessage());
    }
}
```

This is a **unit test using a library outside the JDK**; it requires configuring JUnit 5 in Maven/Gradle or a test runner. Do not present it as a standalone program runnable with plain `javac` alone. Its advantage is verifying the contract and running automatically in CI.

### 13.2. Testing without external libraries

A simple way using only the JDK:

```java
try {
    Objects.requireNonNull(null, "id required");
    throw new AssertionError("Expected NullPointerException");
} catch (NullPointerException error) {
    if (!"id required".equals(error.getMessage())) {
        throw new AssertionError("Wrong error message");
    }
}
```

This is a snippet inside a method; the code uses explicit `AssertionError` so it does not depend on Java's `-ea` flag. In real projects, assertion frameworks make error reporting and test organization easier. Do not treat **merely printing a message** as equivalent to an assertion.

## 14. API selection table by scenario

| Scenario | Typically appropriate approach | Note |
| --- | --- | --- |
| Required non-null parameter | `Objects.requireNonNull(arg, "arg required")` | Fail-fast with NPE |
| Storing dependency in constructor field | `this.repo = Objects.requireNonNull(repo, "repo required")` | Preserves invariant when object is constructed |
| Error message built only on null | `Objects.requireNonNull(arg, () -> expensiveMessage())` | Java 8+ Supplier overload; keep message pure |
| Null is an optional state | `if (arg == null) ...` or `Optional.ofNullable(arg)` | Do not turn a valid state into an exception |
| Need a non-null default | `Objects.requireNonNullElse(arg, fallback)` | Java 9+ |
| Expensive fallback, created only on null | `Objects.requireNonNullElseGet(arg, supplier)` | Java 9+ |
| Want to check for blank string | `String.isBlank()` combined with non-null check | `isBlank` since Java 11; cannot be replaced by null check |
| Want to check number within range | Separate condition/validation | `requireNonNull` only checks wrapper reference |
| Need multi-field user error reporting | Structured validation/error result | Avoid exposing raw NPE/stack trace |
| Collection must not contain null elements | Validate each element or use suitable construction API | `requireNonNull(list)` only checks the list |
| Need a predicate in a stream | `Objects::nonNull` | Returns boolean; not fail-fast `requireNonNull` |

## 15. Code review checklist

- Which parameters are truly **required non-null**, and which are **nullable** per the API contract?
- Is `requireNonNull` placed **before the first operation using** the parameter?
- Does the error message name the parameter and avoid containing sensitive data?
- Is the return value `T` used properly to assign a field or save a needed variable?
- For `String`, numeric wrappers, collections, and DTOs, is there additional validation for **content** rather than just null?
- Could `Integer`→`int` unboxing occur **before** the check?
- Is there a real benefit to `Supplier<String>`, or is a constant String simpler?
- Could null be a valid / "not found" state? If so, should Optional/default/another result be used?
- For mutable fields or multithreading, does the code use **the exact checked reference** rather than re-reading the field?
- Do tests cover valid objects, null, and other invalid-condition cases?
- Are APIs from Java 8/9/11/16 used? If so, are the version and build target clearly specified?

## 16. Self-check exercises with answers

**Question 1.** What does `Objects.requireNonNull("abc")` return?  
**Answer:** Returns the `"abc"` reference itself; no copying, no string transformation.

**Question 2.** Does `Objects.requireNonNull(null, "id required")` return null or throw an exception?  
**Answer:** Throws `NullPointerException` with the message `"id required"`.

**Question 3.** Why is placing `requireNonNull` at the start of a constructor usually better than waiting for another method to call `field.trim()`?  
**Answer:** It detects invariant violations early and identifies the missing parameter; it avoids creating an object with an invalid field that fails later at a hard-to-trace point.

**Question 4.** Does `Objects.requireNonNull("")` throw an exception?  
**Answer:** No, because an empty string is still a non-null object. You need to check `isEmpty`, `isBlank`, or other business conditions.

**Question 5.** Will a non-null `List<String>` containing a null element be caught by `requireNonNull(list)`?  
**Answer:** No. The API only inspects the list reference. Check elements individually if the contract forbids them from being null.

**Question 6.** Why can `Objects.requireNonNull(value, () -> message())` avoid building the message when `value` is valid?  
**Answer:** The supplier body is only called if `value` is null. Creating the supplier/lambda itself still carries its own cost.

**Question 7.** Which Java version introduced the `requireNonNull(T, Supplier<String>)` overload?  
**Answer:** Java 8 and later. The single-parameter overload and the `String message` overload have existed since Java 7.

**Question 8.** If a null `Integer` is passed to a method taking `int`, can the method call `requireNonNull` inside to check the wrapper?  
**Answer:** No; null already caused an NPE during unboxing on the caller side before the method body ran. Validate at the boundary that receives `Integer`.

**Question 9.** When null is an allowed state and a default value is desired, which API from Java 9 should be used?  
**Answer:** `requireNonNullElse` or `requireNonNullElseGet`. Do not use `requireNonNull` if the goal is a fallback.

**Question 10.** Does `Objects.requireNonNullElse(null, null)` return null?  
**Answer:** No; it throws `NullPointerException` because it requires the returned value to be non-null.

**Question 11.** Why can `Objects.requireNonNull(value, null)` fail to compile on Java 8+?  
**Answer:** The second `null` argument is insufficient to disambiguate the `String` and `Supplier<String>` overloads. Pass an explicitly typed message or supplier.

**Question 12.** Should you wrap an entire service in `catch (NullPointerException)` and treat every NPE as an input error?  
**Answer:** No. An NPE can originate from a programming bug elsewhere. Use validation at the proper boundaries and intentional error mapping.

**Practice Exercise A — Constructor:** Extend `UserProfile` with `email`, check both parameters separately, and try passing null in each position one by one to verify the messages.

**Practice Exercise B — Supplier:** Run `RequireNonNullLazyDemo`, replace the message with a simulated expensive calculation measured by a counter, and compare how many times the supplier runs for valid vs. null inputs. `Thread.sleep` is not needed to demonstrate lazy evaluation.

**Practice Exercise C — Quantity:** Use `RequireNonNullValidationDemo` and add a maximum limit of 1,000. Distinguish null, 0, 1, 1,000, and 1,001 and verify the correct error types.

**Practice Exercise D — Fallback:** Run `RequireNonNullElseDemo` and change the default supplier to return null. Observe the result and explain why `requireNonNullElseGet` rejects a null fallback.

**Practice Exercise E — Collection:** Write a method accepting a non-null `List<String>` that forbids null elements. Write a test creating a list with `Arrays.asList("A", null, "C")`, then verify the error at the second element's position.

**Practice Exercise F — Map:** Create a `Map<String,String>` with a missing key, then use `get` and `requireNonNull` to observe the error. Compare this policy with `containsKey` and `Optional.ofNullable` when missing data is normal.

## 17. Official documentation

- [Oracle Java SE 17 — java.util.Objects](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): `requireNonNull` overloads, return value descriptions, NPE, and `Since` versions.
- [Oracle Java SE 17 — java.util.function.Supplier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Supplier.html): function for generating values on demand.
- [Oracle Java SE 17 — NullPointerException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NullPointerException.html): exception type used for null references.
- [Oracle Java SE 17 — Optional](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html): representing potentially absent values instead of forcing every null into an error.
- [Oracle Java SE 17 — String](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `isBlank()`, `strip()`, and string content checks.

**Summary:** Use `Objects.requireNonNull` at boundaries with a **required non-null reference** contract. It returns the valid object itself or throws a clear `NullPointerException`; the `String` overload from Java 7 and `Supplier<String>` overload from Java 8 remain appropriate in modern Java. Do not confuse null checks with full data validation, and do not use fail-fast if null is a valid optional state.