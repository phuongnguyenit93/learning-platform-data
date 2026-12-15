# Distinguishing No-Argument `Optional.orElseThrow()` from `orElseThrow(Supplier)` (Java 10+)

## 1. Objective

`java.util.Optional<T>` represents a value that **may or may not be present**. When you want to retrieve the value and **cannot accept an empty case**, Java provides two overloads with the same name:

~~~java
T orElseThrow()

<X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

They follow the same rule when `Optional` **has a value**: return the contained value `T`. The difference appears when `Optional` is **empty**:

- **No-argument `orElseThrow()`:** automatically throws `NoSuchElementException`. This overload was added in **Java 10**.
- **`orElseThrow(exceptionSupplier)`:** invokes the `Supplier` to create a developer-specified exception and throws that exception. This overload has existed since **Java 8** and is still used in modern Java.

Quick example:

~~~java
Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();

System.out.println(present.orElseThrow()); // Java

// absent.orElseThrow();
// Throws NoSuchElementException.

String value = absent.orElseThrow(
        () -> new IllegalArgumentException("Missing user name"));
// Throws IllegalArgumentException with a specific message.
~~~

The snippet above is **illustrative code inside a method**, requiring `import java.util.Optional`. The final call **intentionally throws an exception** and must be caught or allowed to propagate in real usage; the standalone runnable program in section 7 handles this properly.

**Lesson objectives:** choose the overload matching the API contract, understand when `Supplier` executes, use checked exceptions properly, distinguish from `get()`, `orElse()`, and `orElseGet()`, and avoid masking missing data.

## 2. Quick Decision Table

| State of `Optional<T>` | `orElseThrow()` | `orElseThrow(supplier)` |
| --- | --- | --- |
| Has value `T` | Returns the value `T` itself | Returns the value `T` itself, **does not invoke supplier** |
| Empty | Throws `NoSuchElementException` | Invokes supplier, then throws the exception returned by supplier |
| Want to customize exception type | No | Yes |
| Want error message with ID/context | No custom parameter | Yes, e.g. `() -> new UserNotFoundException(id)` |
| Want to throw a checked exception | Method itself throws unchecked `NoSuchElementException` | Can return a checked exception, following `throws` or `catch` rules |
| Version milestone | Java 10+ | Java 8+ |
| Risk when supplier is `null` | No supplier | When Optional is empty, throws `NullPointerException` |
| Risk when supplier returns `null` | Not applicable | When Optional is empty, result is `NullPointerException` |

`Optional.empty()` does not contain `null` as an ordinary value; it signifies **no value**. `Optional.ofNullable(null)` also produces `Optional.empty()`, so it enters the same exception-throwing branch.

## 3. No-Argument `orElseThrow()`: Concise, Clear, Fixed Exception

Signature:

~~~java
public T orElseThrow()
~~~

Behavior:
1. If a value is present, return the value.
2. If empty, throw `java.util.NoSuchElementException` (*unchecked exception*).

Example:

~~~java
var name = Optional.of("An");
System.out.println(name.orElseThrow()); // An

var missing = Optional.<String>empty();
// missing.orElseThrow(); // Throws NoSuchElementException
~~~

Writing `Optional.<String>empty()` explicitly specifies the generic type of an empty `Optional`. Do not infer that an empty `Optional` holds a `null` value of type `String`; it holds no value at all.

**When is it appropriate?** When absence violates a known precondition of the code, and **the general `NoSuchElementException` is sufficient** to express that. For example, an algorithm has just guaranteed a result via filtering/validation above, and `orElseThrow()` serves as "there must be a result."

~~~java
int max = List.of(3, 8, 2).stream()
        .max(Integer::compareTo)
        .orElseThrow();

System.out.println(max); // 8
~~~

This snippet requires importing `java.util.List`, and `max` has a value because the source is non-empty. If the source is an empty stream, `max` returns `Optional.empty()`, and `orElseThrow()` throws `NoSuchElementException`.

**Do not rely on the exact wording of the default exception message** as a business contract. Only the `NoSuchElementException` type is guaranteed. When the application needs a message with a query key or specific reason, choose the `Supplier` overload.

### Relationship to `Optional.get()`

`Optional.get()` (present since Java 8) also returns the value or throws `NoSuchElementException` when empty. In modern API documentation, **`orElseThrow()` expresses intent more clearly than `get()`**: reading the code immediately reveals "if missing, throw an exception."

~~~java
var title = Optional.of("Guide");
String a = title.get();          // Valid, still exists
String b = title.orElseThrow();  // Valid, expresses intent clearly
~~~

It is not that `get()` has vanished from the JDK; what to avoid is calling `get()` **without considering the empty state** or assuming it will return `null`.

## 4. `orElseThrow(Supplier)`: Choosing a Business-Appropriate Exception

General signature:

~~~java
public <X extends Throwable> T orElseThrow(
        Supplier<? extends X> exceptionSupplier) throws X
~~~

`Supplier` resides in `java.util.function`. It represents a function **taking no arguments** and **returning an object**; here the object must be a throwable `Throwable`.

Usage with a lambda:

~~~java
Optional<String> result = Optional.empty();

String name = result.orElseThrow(
        () -> new IllegalArgumentException("Name not found"));
~~~

Usage with a constructor reference:

~~~java
String name = result.orElseThrow(IllegalStateException::new);
~~~

Both snippets **intentionally throw an exception** when `result` is empty; they are not complete programs that handle errors.

Differences in expressiveness:
- `IllegalStateException::new` fits when only the exception type is needed, without custom message content.
- `() -> new IllegalArgumentException("Name not found")` fits when a specific message is needed.
- `() -> new UserNotFoundException(userId)` fits when the system has a dedicated business exception, allowing higher layers to handle the exact error type.

Example in a user lookup method:

~~~java
static User requireUser(String userId) {
    return findUser(userId)
            .orElseThrow(() ->
                    new UserNotFoundException("User " + userId + " not found"));
}
~~~

This is an illustrative snippet: the application needs to define `User`, `UserNotFoundException`, and `findUser(...)`. The complete program in section 7 provides a version with all types and methods.

**Advantage:** the exception can carry an ID, business code, or useful context for handling. Avoid accidentally placing passwords, secret tokens, or sensitive personal data into error messages.

## 5. When Is the `Supplier` Actually Invoked?

**Only when `Optional` is empty.**

Example:

~~~java
AtomicInteger created = new AtomicInteger();

String name = Optional.of("An").orElseThrow(() -> {
    created.incrementAndGet();
    return new IllegalArgumentException("Missing");
});

System.out.println(name);          // An
System.out.println(created.get()); // 0
~~~

`AtomicInteger` is imported from `java.util.concurrent.atomic`; the illustrative snippet requires importing `Optional`.

Next:

~~~java
try {
    Optional.<String>empty().orElseThrow(() -> {
        created.incrementAndGet();
        return new IllegalArgumentException("Missing");
    });
} catch (IllegalArgumentException ex) {
    System.out.println(ex.getMessage()); // Missing
}

System.out.println(created.get()); // 1
~~~

`Supplier` **is passed as a function**. When Optional has a value, Java **does not execute the lambda body**, thus avoiding creating the exception object and running message-building computations inside the lambda.

### Do Not Pre-Build the Exception and Assume It Is Lazy

Correct usage:

~~~java
String user = lookupUserName(id).orElseThrow(
        () -> new IllegalArgumentException("Unknown user: " + id));
~~~

This snippet requires declaring `lookupUserName(String)` and `id`; it merely illustrates the idea.

Do not write:

~~~java
// String user = lookupUserName(id).orElseThrow(
//         new IllegalArgumentException("Unknown user"));
// Compile-time error: requires a Supplier, not an exception object.
~~~

If you perform an expensive operation **before** creating the lambda, that work still runs eagerly:

~~~java
String detailedMessage = buildLargeErrorMessage(id);
String user = lookupUserName(id).orElseThrow(
        () -> new IllegalArgumentException(detailedMessage));
~~~

Even when `Optional` has a value, the preceding `buildLargeErrorMessage(id)` call **has already executed**. To be genuinely lazy, move the message construction inside the lambda:

~~~java
String user = lookupUserName(id).orElseThrow(
        () -> new IllegalArgumentException(buildLargeErrorMessage(id)));
~~~

**Conclusion:** laziness guarantees only that work **inside the `Supplier`** does not run when Optional has a value. Expressions prepared outside are still evaluated normally.

## 6. Checked Exceptions: The Most Important Difference When Choosing an Overload

`NoSuchElementException`, `IllegalArgumentException`, and `IllegalStateException` all belong to the **unchecked** (`RuntimeException`) group and do not require a `throws` declaration.

By contrast, the `Supplier` overload has type parameter **`X extends Throwable`** and declares **`throws X`**, so it can throw a checked exception:

~~~java
static String requireConfigValue(String key) throws IOException {
    Optional<String> value = readConfig(key);
    return value.orElseThrow(
            () -> new IOException("Missing configuration: " + key));
}
~~~

This is an illustrative snippet, requiring `readConfig(String)` returning `Optional<String>` and `import java.io.IOException`.

In this example:
- If `readConfig(key)` returns a value, the method returns that value.
- If empty, the supplier creates an `IOException`, and `orElseThrow` throws it.
- Because `IOException` is a checked exception, `requireConfigValue` must **declare `throws IOException`** or catch it internally.

Handling snippet at a call site:

~~~java
try {
    String config = requireConfigValue("timeout");
    System.out.println(config);
} catch (IOException ex) {
    System.out.println("Config error: " + ex.getMessage());
}
~~~

This is illustrative code inside a method, not a full application.

**Compilation rule:** the generic method infers exception type `X` from the lambda/constructor reference. If the supplier creates a checked exception, Java enforces `catch`/`throws` obligations at the call site. You cannot "bypass" checked exceptions by using `var` or `Optional`.

Do not pick an exception type based purely on preference:
- `NoSuchElementException`: missing value as the minimal precondition of a read operation.
- `IllegalArgumentException`: invalid argument/identifier according to contract.
- `IllegalStateException`: current state fails a precondition.
- `IOException` or business exception: appropriate when the caller must handle missing data under an explicit contract.

What matters is **the meaning of the error in the API**, not always using the most specific exception possible.

## 7. Complete Java 17+ Program: Both Overloads and Laziness

Create the file **OptionalOrElseThrowDemo.java**:

~~~java
import java.io.IOException;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalOrElseThrowDemo {

    record User(String id, String name) {}

    static Optional<User> findUser(String id) {
        if ("u-1".equals(id)) {
            return Optional.of(new User("u-1", "An"));
        }
        return Optional.empty();
    }

    static User requireUser(String id) {
        return findUser(id).orElseThrow(
                () -> new IllegalArgumentException("Missing user: " + id));
    }

    static String findRequiredName(String id) throws IOException {
        return findUser(id)
                .map(User::name)
                .orElseThrow(
                        () -> new IOException("Name not found for " + id));
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("Java");
        Optional<String> absent = Optional.empty();

        // Java 10+: no-arg, value is present.
        System.out.println("no-arg present = " + present.orElseThrow());

        // Empty: no-arg throws NoSuchElementException.
        try {
            absent.orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("no-arg empty = "
                    + ex.getClass().getSimpleName());
        }

        // Supplier does not run if Optional has a value.
        var supplierCalls = new AtomicInteger();

        String value = present.orElseThrow(() -> {
            supplierCalls.incrementAndGet();
            return new IllegalStateException("unused");
        });
        System.out.println("custom present = " + value);
        System.out.println("supplier calls with value = "
                + supplierCalls.get());

        // When empty, Supplier runs and creates custom exception.
        try {
            absent.orElseThrow(() -> {
                supplierCalls.incrementAndGet();
                return new IllegalArgumentException("Name is required");
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("custom empty = " + ex.getMessage());
        }

        System.out.println("supplier calls after empty = "
                + supplierCalls.get());

        // Constructor reference is also a Supplier.
        try {
            absent.orElseThrow(IllegalStateException::new);
        } catch (IllegalStateException ex) {
            System.out.println("constructor reference = "
                    + ex.getClass().getSimpleName());
        }

        // Check business error with ID context.
        System.out.println("user present = " + requireUser("u-1").name());

        try {
            requireUser("u-2");
        } catch (IllegalArgumentException ex) {
            System.out.println("user missing = " + ex.getMessage());
        }

        // Checked exception created by Supplier.
        try {
            findRequiredName("u-2");
        } catch (IOException ex) {
            System.out.println("checked exception = " + ex.getMessage());
        }

        // ofNullable converts null into an empty Optional.
        String maybeNull = null;
        try {
            Optional.ofNullable(maybeNull).orElseThrow();
        } catch (NoSuchElementException ex) {
            System.out.println("ofNullable null = NoSuchElementException");
        }

        // A null Supplier is only an issue when Optional is empty.
        System.out.println("null supplier present = "
                + present.orElseThrow(null));

        try {
            absent.orElseThrow(null);
        } catch (NullPointerException ex) {
            System.out.println("null supplier empty = NullPointerException");
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac OptionalOrElseThrowDemo.java
java OptionalOrElseThrowDemo
~~~

**Exact output:**

~~~text
no-arg present = Java
no-arg empty = NoSuchElementException
custom present = Java
supplier calls with value = 0
custom empty = Name is required
supplier calls after empty = 1
constructor reference = IllegalStateException
user present = An
user missing = Missing user: u-2
checked exception = Name not found for u-2
ofNullable null = NoSuchElementException
null supplier present = Java
null supplier empty = NullPointerException
~~~

### Output Analysis

1. **Both with value:** `present.orElseThrow()` and `present.orElseThrow(supplier)` both return `"Java"`.
2. **No-arg with empty:** Java throws `NoSuchElementException`; we print the exception class name instead of relying on an internal JDK message.
3. **Supplier with value:** the counter stays `0`, proving the lambda body was not called.
4. **Supplier with empty:** the counter increments to `1`, and the custom `IllegalArgumentException` contains the message `Name is required`.
5. **Constructor reference:** `IllegalStateException::new` provides a supplier that creates an exception without a message.
6. **Business scenario:** `requireUser("u-1")` retrieves the user; `requireUser("u-2")` throws an exception carrying a clear ID.
7. **Checked exception:** `findRequiredName("u-2")` declares `throws IOException`; the caller catches it and prints the message.
8. **`ofNullable(null)`:** creates an empty Optional, so no-arg throws `NoSuchElementException`.
9. **`null` supplier:** when a value is present, the supplier is not called and `"Java"` is still returned. When empty, Java must invoke the supplier, so it throws `NullPointerException`.

The program requires no external libraries. `record User` is standard syntax in JDK 17; the two `orElseThrow` overloads themselves follow rules present since Java 8/10.

## 8. Edge Cases and Exceptions to Understand Properly

### 8.1. Supplier Returns `null`

~~~java
Optional<String> absent = Optional.empty();

try {
    absent.orElseThrow(() -> null);
} catch (NullPointerException ex) {
    System.out.println("supplier returned null");
}
~~~

This snippet runs when placed inside a method with `Optional` imported. The supplier **did execute** but returned `null` instead of a `Throwable`; Java cannot throw a valid exception object, so the result is `NullPointerException`.

**Recommendation:** always return a non-`null` exception object. Never use `null` to indicate "no error" inside the supplier: this branch runs only when Optional is already empty and an error must be thrown.

### 8.2. Supplier Itself Throws a Runtime Exception

~~~java
Optional.<String>empty().orElseThrow(() -> {
    throw new IllegalStateException("supplier itself failed");
});
~~~

This is an illustrative snippet that **intentionally throws an exception**. `Supplier.get()` may throw an unchecked exception while executing, causing the `orElseThrow` call to terminate with that exception. This differs from the supplier **returning an exception** and `orElseThrow` throwing it.

In practice, keep the supplier simple (e.g., `() -> new NotFoundException(id)`) so error analysis is easier, avoiding I/O or side effects while building the exception.

### 8.3. Supplier Computing an Expensive Error Message

~~~java
String result = optional.orElseThrow(() ->
        new IllegalArgumentException(
                "Invalid request: " + buildDiagnosticContext()));
~~~

If `optional` has a value, `buildDiagnosticContext()` **does not run** because it is inside the lambda. If `optional` is empty, the message-building code executes; that computation can take time, and the process itself might raise another error.

This is why you should place **the exact work that should be lazy** inside the supplier, rather than computing everything outside before passing the lambda.

### 8.4. `Optional` Is Not an Exception-Catching Mechanism

~~~java
Optional<String> value = findValue();

// value.orElseThrow() does not catch IOException or other errors
// that occurred earlier inside findValue().
~~~

`Optional` represents the presence/absence **of a value already returned by a method**. It does not mean every failure of the called method becomes "Optional empty." If data retrieval hits a network error, permission error, or corrupted data, decide clearly which errors should be thrown directly and which cases represent **normal "data not found."**

### 8.5. Difference Between `Optional.of(null)` and `Optional.ofNullable(null)`

~~~java
// Optional.of(null); // Throws NullPointerException immediately when creating Optional.

Optional<String> value = Optional.ofNullable(null);
// value is empty; value.orElseThrow() then throws NoSuchElementException.
~~~

You cannot use `Optional.of(null)` to test the empty `orElseThrow` branch, because the program fails before a valid Optional even exists.

### 8.6. Not Every Empty State Is an Error

If an empty Optional is a **valid** case, unconditionally calling `orElseThrow` turns it into an exception. It may be more suitable to use a default value, an optional branch, or return `Optional` directly to the caller.

For example, a nickname lookup might not need to throw when a user has not set a nickname, whereas a mandatory account-verification step might need a business error when a profile is missing.

## 9. Comparison with Related `Optional` Methods

| Method | Optional Has Value | Optional Is Empty | When to Use |
| --- | --- | --- | --- |
| `get()` | Returns value | Throws `NoSuchElementException` | Still valid; `orElseThrow()` usually expresses intent more clearly |
| `orElseThrow()` | Returns value | Throws `NoSuchElementException` | Missing value is an error and the generic exception suffices |
| `orElseThrow(() -> new E(...))` | Returns value, does not call supplier | Throws `E` created by supplier | Custom exception type or message is needed |
| `orElse(defaultValue)` | Returns value | Returns `defaultValue` | Missing value is normal and has a replacement value |
| `orElseGet(() -> defaultValue())` | Returns value, does not call supplier | Calls supplier to create **replacement value** | Default value is expensive and should only be created when empty |
| `ifPresent(consumer)` | Performs action | Does nothing | No need to extract `T` to continue computing |
| `map(mapper)` | Transforms value, returns new Optional | Returns empty Optional | Still processing an optional result instead of forcing presence |
| `filter(predicate)` | Keeps or drops value by condition | Stays empty | Business condition expressed before deciding to throw |

**Core difference between the two Supplier types:**
- `orElseGet(Supplier<? extends T>)` requires a supplier producing **a value `T` to return**.
- `orElseThrow(Supplier<? extends X>)` requires a supplier producing **an exception `X` to throw**.

Do not confuse the names `orElseGet` and `orElseThrow`. Both have lazy branches, but **their purpose and produced object types differ**.

### Note on `orElse` and Eagerness

~~~java
String result = Optional.of("exists")
        .orElse(expensiveFallback());
~~~

`expensiveFallback()` is called **before** `orElse(...)` receives its argument under Java expression evaluation rules, even when the Optional already has a value. If you want to create the fallback only when empty:

~~~java
String result = Optional.of("exists")
        .orElseGet(() -> expensiveFallback());
~~~

If you want to **throw an error** when empty, use `orElseThrow` rather than producing a default value.

These snippets are illustrative code requiring a method definition for `expensiveFallback()`, not standalone programs.

## 10. Choosing an Overload in Real-World APIs

### Scenario A — Result Must Exist Under Guaranteed Preconditions

For example, an algorithm operating on a non-empty collection of numbers:

~~~java
int largest = numbers.stream()
        .max(Integer::compareTo)
        .orElseThrow();
~~~

If the contract already requires `numbers` to be non-empty, `NoSuchElementException` is a concise indicator when the precondition is violated. This is an illustrative snippet requiring `numbers` to be declared as an `Integer` collection.

### Scenario B — Missing Resource Needs to Report a Specific Business Error

~~~java
User user = repository.findById(userId)
        .orElseThrow(() ->
                new UserNotFoundException("User " + userId + " not found"));
~~~

The types `UserNotFoundException` and `repository` depend on the application. This approach fits if the calling layer needs to distinguish "user not found" from other error types.

Do not use generic `NoSuchElementException` everywhere when the application has specific error contracts (such as HTTP 404, validation errors, or resource states), because that loses meaning at higher layers.

### Scenario C — Checked Exception Required by the Caller's Interface

~~~java
static String requireSetting(String key) throws IOException {
    return findSetting(key)
            .orElseThrow(() -> new IOException("No setting: " + key));
}
~~~

This snippet requires defining `findSetting(String)` returning `Optional<String>`. The caller must catch or declare `IOException`, following Java's checked exception contract.

### Scenario D — Missing Data Is Normal, Should Not Throw

~~~java
String nickname = findNickname(userId).orElse("Guest");
~~~

If a nickname is purely optional information, the replacement `"Guest"` may be better than an exception. Do not use `orElseThrow` solely to strip `Optional` off a return variable.

### Scenario E — Data Exists but Is Invalid

~~~java
String validCode = maybeCode
        .filter(code -> code.length() == 6)
        .orElseThrow(() ->
                new IllegalArgumentException("Code must have 6 characters"));
~~~

`filter` can turn an already-present Optional into empty if the condition fails. `orElseThrow` then sees empty and throws the chosen error. The illustrative snippet requires declaring `maybeCode` as `Optional<String>`.

Note that this style merges "missing code" and "wrong code length" into the same exception type. If the API needs to distinguish them, use separate checks or messages.

## 11. Common Mistakes and Misconceptions

**Misconception 1 — "The two `orElseThrow` overloads are completely identical."**  
No. The present branch is identical, while the empty branch differs in exception type and creation. No-arg always throws `NoSuchElementException`; with a supplier, it throws whatever exception the supplier provides.

**Misconception 2 — "`orElseThrow()` started in Java 8 because `Optional` started in Java 8."**  
No. `Optional` and `orElseThrow(Supplier)` date from Java 8; the **no-argument** overload dates from Java 10. In projects targeting Java 8/9, you cannot call the no-argument `orElseThrow()`.

**Misconception 3 — "The Supplier always runs even if Optional has a value."**  
No. When a value is present, the supplier is not called. Only expressions **outside** the lambda execute normally before the call.

**Misconception 4 — "Just pass an exception object directly into `orElseThrow`."**  
No. The method requires a `Supplier`; write `() -> new IllegalArgumentException(...)` or `IllegalArgumentException::new`.

**Misconception 5 — "The Supplier receives the missing value as an argument."**  
No. `Supplier.get()` **takes no parameters**. If you need an ID or key to build a message, the lambda can **capture** variables from the enclosing scope (local variables must be final or effectively final).

**Misconception 6 — "The Supplier can return `null` to skip the error."**  
No. When empty, a supplier returning `null` causes `NullPointerException`; it does not produce a default value.

**Misconception 7 — "Using a checked exception in the supplier avoids needing `throws`."**  
No. The generic signature `throws X` allows checked exceptions, but still requires catching or declaring them at appropriate call sites.

**Misconception 8 — "`orElseThrow` prevents all `NullPointerException`s."**  
No. `Optional.of(null)` still fails upon creation. A `null` supplier when Optional is empty also causes `NullPointerException`. Null errors in data-creation code or inside the lambda do not turn into `NoSuchElementException`.

**Misconception 9 — "You can check if Optional is empty with `get()` first before choosing `orElseThrow`."**  
Unnecessary. Use `orElseThrow` directly when the contract mandates a value. If you want to handle present/absent branches, consider `ifPresentOrElse`, `map`, `orElse`, or returning `Optional` rather than calling `get` to check.

**Misconception 10 — "You should always throw an error when Optional is empty."**  
No. `Optional.empty()` is a valid state in many search APIs. Choose to throw at **business boundaries requiring a mandatory value**, rather than automatically turning every not-found case into an exception.

## 12. Self-Check Knowledge Quiz

**Question 1.** What does `Optional.of("A").orElseThrow()` return?  
**Answer:** `"A"`, because the Optional has a value.

**Question 2.** What exception does `Optional.<String>empty().orElseThrow()` throw?  
**Answer:** `NoSuchElementException`, an unchecked exception.

**Question 3.** When empty, does `Optional.empty().orElseThrow(() -> new IllegalStateException("bad"))` throw `NoSuchElementException`?  
**Answer:** No. It throws `IllegalStateException` from the supplier with message `"bad"`.

**Question 4.** Is the supplier in `Optional.of("A").orElseThrow(() -> new RuntimeException())` invoked?  
**Answer:** No. Since a value is present, Java returns the value without calling the supplier.

**Question 5.** Is passing `new IOException("missing")` directly as the argument valid?  
**Answer:** No. The argument must be a `Supplier`, e.g., `() -> new IOException("missing")`. The caller must also satisfy `throws IOException` or `catch`.

**Question 6.** Why can `Optional.empty().orElseThrow(null)` throw `NullPointerException`?  
**Answer:** When empty, `orElseThrow` must call `Supplier.get()`; a `null` supplier cannot be invoked.

**Question 7.** How does `orElseGet(() -> "Guest")` differ from `orElseThrow(() -> new IllegalStateException())`?  
**Answer:** Both invoke their supplier only when Optional is empty, but the first **returns a replacement value**, whereas the second **throws an exception**.

**Question 8.** If `Optional.ofNullable(null)` is passed to no-arg `orElseThrow()`, what happens?  
**Answer:** `ofNullable(null)` creates an empty Optional; `orElseThrow()` then throws `NoSuchElementException`.

**Question 9.** Can `orElseThrow(Supplier)` be used to throw a checked exception in Java 10+?  
**Answer:** Yes. That overload accepts a supplier producing a specific `Throwable` and declares generic `throws X`, so Java requires catching or declaring the corresponding checked exception.

**Question 10.** When should you prefer the no-argument overload over the supplier overload?  
**Answer:** When the value is required and `NoSuchElementException` is clear enough, with no need for a custom message or domain exception type.

## 13. Lesson Summary

1. **`orElseThrow()` (Java 10+):** returns the value if present; if empty, throws **`NoSuchElementException`**.
2. **`orElseThrow(Supplier)` (Java 8+):** returns the value if present; if empty, **calls the supplier and throws the created exception**.
3. **Lazy supplier:** invoked only when empty. Put message construction and exception creation inside the lambda to avoid wasted work.
4. **Checked exceptions are supported** by the supplier overload, while still obeying Java's `throws`/`catch` rules.
5. `Optional.get()` still exists, though `orElseThrow()` generally expresses "must have a value" intent more clearly in modern code.
6. When absence is a normal outcome, use `orElse`, `orElseGet`, branch handling, or keep `Optional`—**do not throw exceptions out of habit**.

**Applicable Oracle Documentation:**
- [Java SE 10 — Optional and the two orElseThrow overloads](https://docs.oracle.com/javase/10/docs/api/java/util/Optional.html).
- [Java SE 17 — Optional API, orElseThrow(), orElseThrow(Supplier)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html).
- [Java SE 17 — Supplier functional interface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Supplier.html).
- [Java SE 17 — NoSuchElementException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/NoSuchElementException.html).