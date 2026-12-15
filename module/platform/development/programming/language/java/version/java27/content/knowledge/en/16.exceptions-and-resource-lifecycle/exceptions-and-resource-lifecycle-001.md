# Exception, RuntimeException, Error, and Choosing How to Handle Them

In Java 27, an exception is a mechanism for passing information about an abnormal situation from the point where it occurs to a place that can decide how to handle it. Java does not have only one kind of exception: types that inherit from `Throwable` are divided into **checked** and **unchecked** groups; among them, `RuntimeException` and `Error` are both unchecked, yet they serve very different purposes.

Understanding the distinction between `Exception`, `RuntimeException`, and `Error` helps you design clear APIs, avoid swallowing errors, preserve root causes, and prevent resource leaks when an operation fails. This lesson belongs to the **Exceptions and Resource Lifecycle** chapter of the **Java 27 and Related Knowledge** module. The examples rely solely on current Java SE syntax and APIs; obsolete error-handling mechanisms are not used.

**Guiding principle:** only catch an exception at a place that has enough information and responsibility to handle it; if recovery is not possible, propagate it or translate it into an exception appropriate for the API boundary while preserving cause information.

## 1. The Throwable Inheritance Tree: Three Easily Confused Names

### 1.1. Basic Structure

Only the branches relevant to this lesson are shown:

~~~text
java.lang.Object
└── java.lang.Throwable
    ├── java.lang.Exception
    │   ├── java.io.IOException
    │   ├── java.sql.SQLException
    │   ├── java.lang.InterruptedException
    │   └── java.lang.RuntimeException
    │       ├── java.lang.IllegalArgumentException
    │       │   └── java.lang.NumberFormatException
    │       ├── java.lang.IllegalStateException
    │       ├── java.lang.NullPointerException
    │       └── java.lang.IndexOutOfBoundsException
    └── java.lang.Error
        ├── java.lang.OutOfMemoryError
        ├── java.lang.StackOverflowError
        ├── java.lang.LinkageError
        └── java.lang.AssertionError
~~~

The diagram lists only a few representative classes; Java has many other exception classes. Every object thrown with `throw` in Java code must be of type `Throwable` or one of its subtypes.

Key points to remember:

- `Exception` is the superclass of many situations that a program may want to handle. **Not every `Exception` is checked**: `RuntimeException` is a subclass of `Exception`.
- `RuntimeException` is a branch of `Exception` representing **unchecked** exceptions that commonly arise when assumptions about program input, state, or operations are not met. However, some runtime exceptions can also originate from conditions external to the program.
- `Error` is a **separate** branch directly under `Throwable`, not under `Exception`. It represents errors from which an ordinary program is not expected to recover.
- `Throwable` itself also belongs to the **checked** group under JLS rules, except for the `RuntimeException` and `Error` branches and their respective subtypes.

### 1.2. Checked and Unchecked Are Determined by the Type Hierarchy

| Type | Checked / unchecked | Does the compiler require `catch` or `throws`? | Typical usage |
|---|---|---|---|
| `IOException` | Checked | Yes, when a method can throw it under exception checking | File reading/writing, I/O streams |
| `SQLException` | Checked | Yes | JDBC interactions |
| `InterruptedException` | Checked | Yes | Certain blocking operations when a thread is interrupted |
| `Exception` | Checked | Yes, if this type is declared/propagated | Broad superclass of exceptions |
| `RuntimeException` | Unchecked | Not required | Invalid input, state, or operation errors |
| `IllegalArgumentException` | Unchecked | Not required | Argument does not satisfy the method contract |
| `NullPointerException` | Unchecked | Not required | Null dereference or APIs rejecting null |
| `Error` | Unchecked | Not required | Error group that application logic normally should not try to recover from |
| `OutOfMemoryError` | Unchecked | Not required | JVM cannot satisfy a memory allocation request |
| `Throwable` | Checked | Yes, if declared/propagated directly | Root class; should not be used as an ordinary business error API |

**Unchecked does not mean minor, and checked does not mean severe.** This is a compile-time checking rule, not a severity ranking.

### 1.3. Classification by Language Rules

According to JLS §11.1.1:

- **Unchecked exception classes:** `RuntimeException` and all of its subtypes; `Error` and all of its subtypes.
- **Checked exception classes:** all remaining exception classes that inherit from `Throwable`.

Therefore, a custom class that directly extends `Exception` is **checked**; if it extends `RuntimeException`, it is **unchecked**. No separate keyword is needed to declare checked or unchecked status.

## 2. What Happens When an Exception Is Thrown?

### 2.1. Transferring Control Out of the Error Point

An exception can be thrown explicitly with `throw` or arise while the JVM or a library executes an operation.

~~~java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}

int value = divide(10, 0); // ArithmeticException
~~~

When integer division with a divisor of 0 raises `ArithmeticException`, the call does not complete normally with a return value. The JVM searches for a matching `catch` in the current execution flow. If there is no handler in the currently running method, the exception continues propagating to the caller and outer calls.

This propagation does not guarantee that all subsequent statements will run. That is why resource-release logic must be placed in `try`-with-resources or, for resources unsuitable for that mechanism, in `finally`.

### 2.2. `throw` vs. `throws`

`throw` is a **statement** that throws an object:

~~~java
static void requirePositive(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
}
~~~

`throws` is part of a **method or constructor declaration**, used to describe the exception types that may propagate to the caller:

~~~java
static String readText(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.readString(path);
}
~~~

Comparison table:

| Syntax | Location | Meaning |
|---|---|---|
| `throw new IllegalArgumentException(...)` | Inside a method body | Actually throws an exception object when that branch executes |
| `throws IOException` | In a method/constructor signature | Declares the possibility that the method completes abruptly with a checked exception |
| `catch (IOException e)` | After a `try` block | Catches a compatible exception to handle it |
| `finally { ... }` | After `try` or `try`-`catch` | Executes final logic when control leaves the block according to Java rules |

Declaring `throws IOException` does not by itself throw an exception. A method can declare `throws IOException` without encountering an I/O error on a particular execution.

### 2.3. Methods Do Not Need to Declare Unchecked Exceptions

Example:

~~~java
static int parseCount(String input) {
    return Integer.parseInt(input);
}
~~~

`Integer.parseInt` can throw `NumberFormatException`, which is a subtype of `IllegalArgumentException` and `RuntimeException`. The compiler does not force `parseCount` to declare `throws NumberFormatException` or catch it.

You can write `throws NumberFormatException` to document the API, but this is not a compile-time requirement. In practice, the error contract can be documented using Javadoc `@throws` and API usage guidelines.

## 3. Checked Exceptions: Forcing the Caller to Consider Failure Paths

### 3.1. Example with `IOException`

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class FileReaderExample {
    static String load(Path path) throws IOException {
        return Files.readString(path);
    }
}
~~~

`Files.readString` can throw `IOException`. If `load` does not catch that exception, `load` declares `throws IOException` so the caller can propagate or handle the error.

A caller can catch it:

~~~java
static void show(java.nio.file.Path path) {
    try {
        String text = java.nio.file.Files.readString(path);
        System.out.println(text);
    } catch (java.io.IOException e) {
        System.err.println("Cannot read data from " + path);
    }
}
~~~

This example illustrates a place that has decided to turn a file-read error into a message. In a real service, if a read failure prevents business processing from continuing, simply printing a message and pretending it succeeded is not enough; you must return a failure state or let the error propagate to the orchestration layer.

### 3.2. Catch or Declare

A method calling an API with a checked exception has these valid compile-time choices:

1. Catch the exception in an appropriate `catch`.
2. Declare `throws` to pass responsibility to the caller.
3. Catch and throw another exception, which may be checked or unchecked, according to the current layer's contract.

Example of catching and translating into a domain-meaningful checked exception:

~~~java
final class ConfigurationLoadException extends Exception {
    ConfigurationLoadException(String message, Throwable cause) {
        super(message, cause);
    }
}

static String loadConfiguration(java.nio.file.Path path)
        throws ConfigurationLoadException {
    try {
        return java.nio.file.Files.readString(path);
    } catch (java.io.IOException e) {
        throw new ConfigurationLoadException(
                "Cannot load configuration: " + path, e);
    }
}
~~~

This wrapping **preserves the cause** (`IOException`) instead of erasing the original error trail.

### 3.3. When Are Checked Exceptions Appropriate?

Checked exceptions are worth considering when:

- The failure is part of the contract that callers can reasonably be required to **be aware of and handle**.
- Callers have a reasonable recovery action: choosing another data source, prompting for re-entry, trying a fallback, or reporting a clear failure result.
- Catching or declaring the error at the API boundary helps avoid overlooking an important outcome branch.

However, you should not create checked exceptions for every error. If many intermediate layers merely add `throws` without making any handling decision, re-evaluate the API boundaries and how errors are modeled. Checked vs. unchecked is a contract-design tool, not a substitute for defining business responsibilities.

## 4. RuntimeException: Unchecked Does Not Mean Ignorable

### 4.1. Argument and State Errors

~~~java
static int percentage(int part, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    if (part < 0 || part > total) {
        throw new IllegalArgumentException("part out of range");
    }
    return (int) (100L * part / total);
}
~~~

`IllegalArgumentException` expresses that **the caller violated an input precondition** of the API. Checking inputs early produces a more accurate error message than letting an error happen deep inside the algorithm.

`IllegalStateException` is usually appropriate when the requested operation is **invalid in the current state**:

~~~java
final class SingleUseToken {
    private boolean used;

    void consume() {
        if (used) {
            throw new IllegalStateException("Token already consumed");
        }
        used = true;
    }
}
~~~

Even so, an invalid state may be a normal business outcome. If, for instance, "token already used" is expected to happen frequently in the system, you can also use an explicit result type instead of throwing an exception. The choice depends on the contract, not solely on the exception class name.

### 4.2. Common Runtime Exceptions

| Type | Typical situation | What to do |
|---|---|---|
| `IllegalArgumentException` | Caller passes an invalid value | Define preconditions; validate inputs |
| `NumberFormatException` | String does not represent a syntactically/range-valid number | Catch where user input is converted |
| `IllegalStateException` | Method cannot be used in the current state | Fix operation ordering or state modeling |
| `NullPointerException` | Null access or API actively rejects null | Fix null contract and data origin |
| `IndexOutOfBoundsException` | Index outside valid range | Check bounds and algorithm |
| `UnsupportedOperationException` | API does not support the requested operation | Change operation or collection contract |
| `UncheckedIOException` | Wraps an `IOException` at an unchecked-declaring layer | Inspect the cause and decide how to handle I/O |

**Do not use `catch (RuntimeException e)` to hide all problems.** If there is no recovery action, let the exception propagate so the caller or error-handling layer knows the operation failed.

### 4.3. Distinguishing Invalid Input from Programming Bugs

A user-entered string that cannot be parsed as a number may be an expected situation in an input UI, even though Java represents it with the unchecked `NumberFormatException`.

Example of turning it into an explicit result type:

~~~java
static java.util.OptionalInt parsePort(String text) {
    if (text == null) {
        return java.util.OptionalInt.empty();
    }

    try {
        int port = Integer.parseInt(text);
        return port >= 1 && port <= 65535
                ? java.util.OptionalInt.of(port)
                : java.util.OptionalInt.empty();
    } catch (NumberFormatException e) {
        return java.util.OptionalInt.empty();
    }
}
~~~

Here the caller can check whether a value is present instead of using exceptions as control flow for a routine interactive path. If the application needs to distinguish "not a number" from "number out of range", design a result type with an explicit error code or failure reason rather than relying only on `OptionalInt.empty()`.

## 5. Error: The Unchecked Group Not Meant for Ordinary Business Errors

### 5.1. Error Lies Outside Exception

`Error` is a sibling of `Exception` under `Throwable`. Therefore:

~~~java
try {
    doWork();
} catch (Exception e) {
    // Does not catch objects belonging to the Error branch.
}
~~~

`catch (Exception e)` catches subtypes of `Exception`, including `RuntimeException`, but **does not** catch `Error` or subclasses of `Error`.

### 5.2. Typical Cases

- `OutOfMemoryError`: the runtime environment cannot satisfy an allocation request.
- `StackOverflowError`: the execution thread exceeds stack capacity, usually due to overly deep or infinite recursion.
- `LinkageError` and its subtypes: errors related to class linking or loading.
- `AssertionError`: failure of an enabled assertion or explicitly thrown by code.

These failures are not uniform in origin or behavior, but they all belong to the `Error` branch and are unchecked. Do not treat `Error` as a way to name "more severe errors" for application validation.

### 5.3. Should You Catch `Error` or `Throwable`?

In ordinary business logic: **no**. Catching `Error` or `Throwable` and trying to continue can leave the program running in an unreliable state; even logging or creating a new message may fail when system resources are exhausted.

Some runtimes, containers, or frameworks at **very special boundaries** may observe or catch `Throwable` to record a failure, perform minimal cleanup, or isolate a task, but this requires dedicated design and testing. This does **not** make `catch (Throwable)` a general-purpose exception-handling pattern.

If there is no suitable handler, an uncaught exception is passed to the thread's uncaught exception handling mechanism. Do not assume that **every** uncaught exception immediately terminates the entire JVM; the outcome depends on the thread, entry point, and runtime setup.

## 6. Choosing to Catch, Propagate, Translate, or Return a Result

### 6.1. Decision Matrix

| Situation | Usually appropriate handling | Reason |
|---|---|---|
| API argument violates precondition | Throw `IllegalArgumentException` or a specific unchecked type | Caller must fix how it uses the API |
| Object state does not allow the operation | Throw `IllegalStateException` or an appropriate domain type | Clear state contract |
| Data read fails and caller can decide | Declare `throws IOException` or a checked exception with current-layer semantics | Forces caller to consider the failure path |
| I/O error occurs in an API that cannot declare checked exceptions | Wrap in `UncheckedIOException` when appropriate | Preserves cause without breaking the API contract |
| Frequent invalid user input | Return a structured result/validation type or catch at the conversion boundary | Avoids using exceptions for normal flow |
| Transient failure calling an external system | Catch specifically, bounded retry if safe and governed by policy | Recovery requires conditions, not retrying everything |
| `InterruptedException` | Propagate; or restore the interrupt flag if not propagating | Respects cancellation/interruption signals |
| `Error` from the JVM | Usually let propagate to the operational boundary | Application typically lacks conditions to recover |
| Unrecoverable exception at current layer | Let propagate, possibly translating at an abstraction boundary | Avoids pretending the operation succeeded |

These are design guidelines, **not compiler-enforced rules**. The same `IOException` might be propagated in a library layer yet translated into an HTTP response, user message, or failed job status in an upper layer.

### 6.2. Simple Decision Tree

~~~mermaid
flowchart TD
    A[Abnormal situation occurs] --> B{Is this an Error from the JVM?}
    B -->|Usually yes| C[Do not catch in business logic]
    B -->|No| D{Is this an expected business outcome?}
    D -->|Yes| E[Prefer an explicit result/validation]
    D -->|No| F{Can the current layer recover properly?}
    F -->|Yes| G[Catch the exact type, recover in a controlled way]
    F -->|No| H{Is there an abstraction boundary needing translation?}
    H -->|Yes| I[Wrap the exception, preserving cause]
    H -->|No| J[Propagate to caller]
~~~

The most important question when writing `catch` is: "**After `catch`, what will the program do to ensure the contract of this operation still holds?**" If the answer is only "log and continue", the handler may be masking a failure.

### 6.3. Propagate: Let the Caller Decide

~~~java
static String readSettings(java.nio.file.Path file)
        throws java.io.IOException {
    return java.nio.file.Files.readString(file);
}
~~~

This is appropriate if `readSettings` only knows how to read, while the caller knows the proper fallback.

### 6.4. Translate: Change Error Type at an Abstraction Boundary

~~~java
static String loadBusinessRules(java.nio.file.Path file) {
    try {
        return java.nio.file.Files.readString(file);
    } catch (java.io.IOException e) {
        throw new java.io.UncheckedIOException(
                "Cannot load business rules from " + file, e);
    }
}
~~~

Standard `UncheckedIOException` wraps an `IOException` as an unchecked exception. Because `e` remains the cause, callers and observability systems can still investigate the root cause.

Do not unconditionally wrap every checked exception in `RuntimeException` just to eliminate `throws`. Translate when the current layer's contract requires a different abstraction and needs to communicate failure clearly.

### 6.5. Recover: Catch and Actually Handle It

~~~java
static String loadOrDefault(java.nio.file.Path path,
                            String defaultValue) {
    try {
        return java.nio.file.Files.readString(path);
    } catch (java.nio.file.NoSuchFileException e) {
        // Business rule: if optional file does not exist, use default.
        return defaultValue;
    } catch (java.io.IOException e) {
        throw new java.io.UncheckedIOException(
                "Failed to read optional configuration", e);
    }
}
~~~

Here only `NoSuchFileException` has a fallback policy. Other I/O errors such as permission denied or disk errors are not conflated with "file does not exist".

If a missing file is actually a critical error, do **not** use this fallback. Business meaning determines the handler, not the exception name alone.

## 7. Catching the Right Types in the Right Order

### 7.1. Catch Subtypes Before Supertypes

`catch` branches are evaluated in source-code order. If a supertype is caught before a subtype, the later branch can never be selected and will be rejected by the compiler.

~~~java
static void handle(java.nio.file.Path file) {
    try {
        java.nio.file.Files.readString(file);
    } catch (java.nio.file.NoSuchFileException e) {
        System.err.println("File does not exist");
    } catch (java.io.IOException e) {
        System.err.println("Other I/O failure");
    }
}
~~~

`NoSuchFileException` is a subclass of `IOException`. Therefore, the subtype is caught first.

Incorrect ordering example:

~~~java
// Invalid: NoSuchFileException branch is shadowed by IOException.
// try {
//     read();
// } catch (IOException e) {
//     ...
// } catch (NoSuchFileException e) {
//     ...
// }
~~~

### 7.2. Multi-catch for Identical Handling

~~~java
static void parseAndRead(String text, java.nio.file.Path file) {
    try {
        int count = Integer.parseInt(text);
        String data = java.nio.file.Files.readString(file);
        System.out.println(data.repeat(count));
    } catch (NumberFormatException | java.io.IOException e) {
        System.err.println("Input or read failure: " + e.getMessage());
    }
}
~~~

The types in a multi-catch must be alternatives without a direct subtype relationship that causes one alternative to subsume another. The catch parameter of a multi-catch is implicitly final and cannot be reassigned.

This example only demonstrates syntax; in production, parse errors and I/O errors usually have different recovery strategies and may need two separate `catch` blocks.

### 7.3. Avoid Broad `catch (Exception)` Deep in the System

~~~java
// Design prone to hiding errors when there is no real policy:
try {
    executeOperation();
} catch (Exception e) {
    System.err.println("Something went wrong");
    // Continues as if the operation succeeded.
}
~~~

`catch (Exception)` can intercept many kinds of programming errors under `RuntimeException`, making bugs hard to detect. At an application boundary (such as a job runner), catching broadly to report a **failure result** and isolate a task can sometimes make sense; however, that is very different from swallowing the error and returning a success result.

You do not need to catch every error at every layer. Libraries usually let exceptions propagate, while entry points or boundaries convert them into appropriate operational responses.

## 8. Preserving Root Cause, Stack Trace, and Context

### 8.1. Do Not Lose the Cause

**Avoid:**

~~~java
try {
    performIo();
} catch (java.io.IOException e) {
    throw new IllegalStateException("Failed");
}
~~~

The original `IOException` is not preserved as a cause, making investigation harder.

**Prefer:**

~~~java
try {
    performIo();
} catch (java.io.IOException e) {
    throw new IllegalStateException("Failed to process input", e);
}
~~~

`Throwable.getCause()` returns the cause if present; the chain can span multiple levels and is displayed in the stack trace.

The two snippets above assume `performIo()` is a method that can throw `IOException`. In real code, only catch checked exceptions that the `try` block can actually throw according to compiler checks.

### 8.2. What Information to Put in the Message

The message should help identify the failed operation and safe context, such as the operation name, data type, request ID, or sanitized resource name.

Avoid embedding passwords, tokens, connection strings containing secrets, or sensitive personal data in exception messages and logs. Stack traces may be sent to monitoring systems or stored long-term.

### 8.3. Log at the Responsible Boundary

If a low-level layer both logs an error and rethrows it, and three higher layers also log the same error, the system can produce duplicate records for a single incident.

A useful guideline:

- Lower layers **add context and preserve the cause** when translating.
- The layer that determines the error cannot be handled further **records the failure result**, possibly logging the stack trace once at the boundary.
- Places that recover successfully log only according to operational policy, without reporting a failure incident if the final outcome is valid.

Do not treat "log once" as an absolute rule for every architecture; metrics/tracing and business logs have different goals. What matters is that every record is meaningful and neither hides nor duplicates error information.

### 8.4. Rethrow and Stack Trace

If you simply need the caller to handle it, you can **not catch it**, or catch it to perform a necessary action and then `throw e;`:

~~~java
static void run(java.nio.file.Path path)
        throws java.io.IOException {
    try {
        java.nio.file.Files.readString(path);
    } catch (java.io.IOException e) {
        // Increment a failure metric here if genuinely needed.
        throw e;
    }
}
~~~

`throw e;` rethrows the caught object without creating a new exception. If you choose to wrap the exception to cross an abstraction layer, pass `e` as the cause rather than taking only `e.getMessage()`.

## 9. Defining Custom Checked and Unchecked Exceptions

### 9.1. Custom Checked Exception

~~~java
final class MissingConfigurationException extends Exception {
    MissingConfigurationException(String key) {
        super("Missing configuration key: " + key);
    }

    MissingConfigurationException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

An API requiring callers to decide what to do when configuration is missing can declare:

~~~java
static String requiredSetting(
        java.util.Map<String, String> values, String key)
        throws MissingConfigurationException {

    String value = values.get(key);
    if (value == null) {
        throw new MissingConfigurationException(key);
    }
    return value;
}
~~~

In this example, a missing required key is modeled with a checked exception so the caller must handle or declare it. A specific product might instead treat missing configuration as an unchecked startup error; this is a **contract decision**, not a Java requirement.

### 9.2. Custom Unchecked Exception

~~~java
final class UnsupportedWorkflowStateException
        extends RuntimeException {

    UnsupportedWorkflowStateException(String state) {
        super("Unsupported workflow state: " + state);
    }
}
~~~

A custom unchecked exception is suitable when an API needs to distinguish a specific group of contract/state violations so callers can identify it, without forcing the compiler to require catch/declare.

Do not create separate subclasses just to change the wording of every exception. If an existing class like `IllegalArgumentException` accurately represents the error, using it is usually clearer and lighter.

### 9.3. Do Not Extend `Error` to Signal Business Failures

~~~java
// Do not use Error for validation/insufficient balance:
// class InvalidBalanceError extends Error { }
~~~

A transaction management system should model insufficient balance with a business error or an appropriate result, rather than making it look like a critical platform failure under the `Error` branch.

## 10. `try`, `finally`, and `try`-with-resources

This lesson belongs to the resource lifecycle chapter because exception handling is not just about choosing a handler. When an operation fails, file handles, sockets, streams, or transactions still need to be closed or completed according to contract.

### 10.1. `finally` Is Not the Optimal Resource-Closing Mechanism in Every Case

`finally` executes when control leaves a `try` construct according to language rules, including when an exception occurs or on a normal `return`. However, it is **not** guaranteed to run if the JVM is forcibly halted, the process terminates abnormally, or the execution environment does not continue.

A snippet that can introduce bugs:

~~~java
static int wrong() {
    try {
        return 10;
    } finally {
        return 20; // overrides the previous result
    }
}
~~~

Likewise, an exception thrown from `finally` can mask an exception propagating out of `try`. Therefore, avoid `return` inside `finally`, and do not use `finally` to manually wrap closing an `AutoCloseable` when `try`-with-resources can be used.

### 10.2. `try`-with-resources and `AutoCloseable`

Resources implementing `AutoCloseable` can be declared in the `try` header:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class FirstLineReader {
    static String firstLine(Path path) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            return reader.readLine();
        }
    }
}
~~~

When exiting the `try` block, Java automatically calls `close()`, even when an exception is in flight. Closing occurs in **reverse order** of resource initialization.

With `try`-with-resources, if both the `try` body and `close()` throw an exception, the exception from the `try` body is the **primary** exception; the exception from `close()` is attached as **suppressed**. It can be inspected via `getSuppressed()`.

### 10.3. Standalone Suppressed Exception Example

The example below simulates a resource for easy observation without opening a real file:

~~~java
import java.io.IOException;

public class SuppressedDemo {

    static final class DemoResource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close failed");
        }
    }

    public static void main(String[] args) {
        try (DemoResource ignored = new DemoResource()) {
            throw new IOException("work failed");
        } catch (IOException e) {
            System.out.println(e.getMessage()); // work failed

            for (Throwable suppressed : e.getSuppressed()) {
                System.out.println(suppressed.getMessage());
                // close failed
            }
        }
    }
}
~~~

Here `IOException("work failed")` is the primary exception. When closing the resource, `close()` throws another `IOException` and Java attaches it to the primary exception as suppressed.

**`cause` and `suppressed` are different:**

- `cause` describes the exception that **led to** the current exception (for example, wrapping `IOException` in `UncheckedIOException`).
- `suppressed` records other exceptions that must be retained **alongside** it, such as a resource-closing error when a primary error has already occurred.

### 10.4. Multiple Resources Close in Reverse Order

~~~java
try (
        FirstResource first = openFirst();
        SecondResource second = openSecond()
) {
    use(first, second);
}
~~~

The example above is structural: `FirstResource`, `SecondResource`, `openFirst`, `openSecond`, and `use` are placeholder types/methods. If both resources are created successfully, `second.close()` is called before `first.close()` upon exiting the block.

If initializing the second resource fails, the already-opened first resource is closed according to `try`-with-resources rules. This behavior reduces the risk of leaks when an initialization chain stops halfway.

### 10.5. Existing Resources and Effectively Final

Current Java allows using an existing `final` or *effectively final* variable in the resource specification:

~~~java
java.io.BufferedReader reader =
        java.nio.file.Files.newBufferedReader(path);

try (reader) {
    System.out.println(reader.readLine());
}
~~~

This snippet assumes `path` is a valid `Path` in the same scope and the method handles `IOException`. `reader` is not reassigned after initialization so it remains effectively final. This feature is a stable part of the language, not preview syntax.

### 10.6. Differences Between `AutoCloseable` and `Closeable`

- `AutoCloseable.close()` is declared with `throws Exception`. Individual implementations can narrow the error type.
- `java.io.Closeable` is a subtype of `AutoCloseable` with `close() throws IOException`.

Consequently, a variable with static type `AutoCloseable` can force callers to handle a broader `Exception` than a specific API declaring `Closeable`/`IOException`. When designing a resource interface, choose an appropriate `close` exception type so you do not push an overly broad checked exception onto callers.

## 11. `InterruptedException`: Do Not Lose the Interrupt Signal

### 11.1. Special Meaning

`InterruptedException` is a checked exception thrown by certain blocking operations when a thread is interrupted, such as `Thread.sleep`. It is typically a coordination signal for task cancellation/interruption, not merely a technical error to ignore.

Certain blocking methods clear the interrupted status when throwing `InterruptedException`. Therefore, if code catches it and continues without propagating that information, the interrupt signal can be lost.

### 11.2. Preferred Approach: Propagate When the Contract Allows

~~~java
static void waitBriefly() throws InterruptedException {
    Thread.sleep(100);
}
~~~

If the current layer can declare `throws InterruptedException`, propagating it lets the caller decide the task-cancellation policy.

### 11.3. If Unable to Propagate: Restore the Interrupt Flag

~~~java
static void waitWithoutCheckedThrow() {
    try {
        Thread.sleep(100);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return;
    }
}
~~~

`Thread.currentThread().interrupt()` restores the interrupt state. The method then exits instead of inadvertently continuing work that the system wants stopped.

If the API must throw another exception type, consider **both restoring the interrupt flag and preserving the cause**, then following the appropriate termination policy:

~~~java
static void waitOrFail() {
    try {
        Thread.sleep(100);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Operation interrupted", e);
    }
}
~~~

Do not write an empty `catch (InterruptedException e)`. Avoid calling `Thread.interrupted()` merely to "check" the signal inside a handler without realizing that this static method **clears** the current thread's interrupt status.

## 12. Complete Example: Checked and Unchecked Contracts

Create a file named `ExceptionDecisionsDemo.java`. This example does not require files, networking, a database, or external frameworks; it runs on current Java SE.

~~~java
import java.util.List;
import java.util.Map;

public final class ExceptionDecisionsDemo {

    static final class MissingSettingException extends Exception {
        MissingSettingException(String key) {
            super("Missing setting: " + key);
        }
    }

    static String required(Map<String, String> settings, String key)
            throws MissingSettingException {

        String value = settings.get(key);
        if (value == null) {
            throw new MissingSettingException(key);
        }
        return value;
    }

    static int parsePositiveLimit(String text) {
        final int result;

        try {
            result = Integer.parseInt(text);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(
                    "limit must be a decimal integer", e);
        }

        if (result <= 0) {
            throw new IllegalArgumentException(
                    "limit must be greater than zero");
        }

        return result;
    }

    static void run(Map<String, String> settings)
            throws MissingSettingException {

        String rawLimit = required(settings, "limit");
        int limit = parsePositiveLimit(rawLimit);

        System.out.println("Accepted limit: " + limit);
    }

    public static void main(String[] args) {
        List<Map<String, String>> cases = List.of(
                Map.of("limit", "5"),
                Map.of("limit", "-2"),
                Map.of("limit", "not-a-number"),
                Map.of()
        );

        for (Map<String, String> settings : cases) {
            try {
                run(settings);
            } catch (MissingSettingException e) {
                System.out.println("Config missing: " + e.getMessage());
            } catch (IllegalArgumentException e) {
                System.out.println("Invalid config: " + e.getMessage());
                if (e.getCause() != null) {
                    System.out.println("Cause: "
                            + e.getCause().getClass().getSimpleName());
                }
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac ExceptionDecisionsDemo.java
java ExceptionDecisionsDemo
~~~

Explanation:

1. The configuration `limit=5` is processed successfully.
2. `limit=-2` is a numeric value but violates the business precondition; `parsePositiveLimit` throws `IllegalArgumentException`.
3. `limit=not-a-number` causes `Integer.parseInt` to throw `NumberFormatException`; the method wraps it in `IllegalArgumentException` and preserves the cause.
4. A configuration missing `limit` produces `MissingSettingException` (checked) so the caller handles it explicitly.
5. `main` sits at the demo execution boundary, so it decides how to display the failure types. In a production system, console printing could be replaced by a task status, HTTP response, or structured log.

The goal of this example is to illustrate **different contract designs**, not to claim that "missing configuration" must always be a checked exception in every system.

## 13. Common Design Mistakes

| Mistake | Harm | Improvement |
|---|---|---|
| `catch (Exception e) { }` | Swallows failure; operation looks successful | Catch only when there is real handling; otherwise propagate |
| `catch (Throwable e)` in business logic | Can intercept `Error`, continuing work in a dangerous state | Catch specific exceptions |
| Wrapping with `new RuntimeException(e.getMessage())` | Loses original cause and stack trace | Use a constructor that accepts `cause` |
| Catching `IOException` and always returning an empty string | Cannot distinguish empty data from read failure | Use a stateful result or rethrow |
| Retrying every kind of error | Repeats unrecoverable errors, duplicates side effects | Retry only transient errors, bound attempts, and ensure safety |
| `return` in `finally` | Masks result or exception from `try` | Avoid `return` inside `finally` |
| Closing resources manually while ignoring errors from `close` | Prone to leaks or losing the primary error | Use `try`-with-resources |
| Logging and throwing the same error at multiple layers | Duplicate logs, investigation noise | Let the responsible boundary record the failure |
| Using `Error` for invalid data | Breaks semantics of the `Throwable` hierarchy | Use a result or an appropriate exception |
| Catching `InterruptedException` and ignoring it | Loses the interrupt signal | Rethrow or restore the interrupt flag |
| Assuming unchecked means harmless | Errors can propagate far or fail tasks | Establish contracts, observability, and failure-path tests |
| Catching all runtime exceptions to report "bad input" | Hides application bugs as user errors | Translate only identified input errors |
| Returning success after a required step fails | Violates business contract | Propagate or return an explicit failure |

## 14. Checklist When Designing an Error-Handling Path

Before finalizing an API:

1. **Identify the origin:** invalid input, invalid state, external environment, cancellation/interruption, or platform error?
2. **Define the contract:** which failure types does the caller need to distinguish in order to act?
3. **Choose checked/unchecked consistently:** base the decision on caller responsibility and recoverability, not severity alone.
4. **Catch narrowly enough:** prefer specific classes and only at points with a handling policy.
5. **Preserve the cause:** when translating errors, use a constructor that takes `Throwable`/cause.
6. **Do not hide errors:** avoid fake success results, empty catches, and overusing fallbacks.
7. **Manage resources:** use `try`-with-resources for `AutoCloseable` and check suppressed exceptions when investigating close errors.
8. **Respect cancellation:** do not swallow `InterruptedException`.
9. **Handle at the boundary:** convert errors into an appropriate response status, job event, log, or metric.
10. **Test failure paths:** verify exception type, key message/cause, cleanup, and system state after failure.

## 15. Self-Check Questions

1. Why is `RuntimeException` a subtype of `Exception` yet the compiler does not require catching or declaring it?
2. Does `catch (Exception e)` catch `OutOfMemoryError`? Why?
3. Do `IOException` and `IllegalArgumentException` follow the same compile-time checking rules?
4. What is the difference between `throw` and `throws`?
5. When does propagating `IOException` make more sense than wrapping it in `UncheckedIOException`?
6. Why can throwing `new RuntimeException(e.getMessage())` lose critical information?
7. Why should `NoSuchFileException` come before `IOException` in a `catch` chain?
8. Should a malformed numeric value entered by a user always be thrown as an exception out of the UI layer?
9. Why is `Error` unsuitable for representing "insufficient balance"?
10. If both the `try` body and `close` throw exceptions in `try`-with-resources, which exception is primary and where do you find the other one?
11. Why is `return` inside `finally` a risk?
12. When catching `InterruptedException` without being able to `throws` it onward, what must you do to avoid losing the interrupt signal?
13. After a `catch`, what factors determine whether to recover, rethrow, or return a failure result?
14. In `ExceptionDecisionsDemo`, why is a missing `limit` a checked exception whereas `limit=-2` is unchecked? Is that a mandatory rule for all programs?

## 16. Official References

- [Java Language Specification, Java SE 27 — Chapter 11: Exceptions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html): exception classification, checked/unchecked, compile-time checking, and runtime handling.
- [JLS §11.1.1 — The Kinds of Exceptions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html#jls-11.1.1): `Throwable`, `Exception`, `RuntimeException`, `Error`, and checked/unchecked classification.
- [JLS §11.2 — Compile-Time Checking of Exceptions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html#jls-11.2): catch/declare rules.
- [JLS §14.18 — The throw Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.18): the `throw` statement.
- [JLS §14.20 — The try Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20): `try`, `catch`, and `finally`.
- [JLS §14.20.3 — try-with-resources](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20.3): resource closing, closing order, and suppressed exceptions.
- [Java SE 27 API — Throwable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html): message, cause, stack trace, and suppressed exceptions.
- [Java SE 27 API — Exception](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Exception.html): superclass for exceptions an application might want to catch.
- [Java SE 27 API — RuntimeException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/RuntimeException.html): superclass of runtime exceptions.
- [Java SE 27 API — Error](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Error.html): semantics of the `Error` branch.
- [Java SE 27 API — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract and `try`-with-resources.
- [Java SE 27 API — UncheckedIOException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/UncheckedIOException.html): wrapping `IOException` as an unchecked exception with cause.
- [Java SE 27 API — InterruptedException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html): propagating the exception or restoring the interrupt flag.
