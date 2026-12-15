# Try, Catch, Finally, and Multi-Catch

In a Java application, not every operation succeeds: an input string may fail to parse as a number, a file may not exist, access may be denied, or a network connection may drop. **Exceptions** allow a piece of code to signal a problem and transfer control to a place capable of handling it, instead of mixing valid results with ambiguous error codes.

This lesson belongs to the **Exceptions and Resource Lifecycle** chapter of the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module. The focus is on syntax, execution flow, and design with `try`, `catch`, `finally`, and **multi-catch** in Java SE 27. For resources that must be released, the lesson also explains why `try-with-resources` should be used instead of defaulting to manual resource closing inside `finally`.

All syntax introduced here is supported in Java 27 without enabling preview features. Examples distinguish between **language rules** and **application design conventions**; not every exception should be caught or turned into a default value.

## 1. Setting the Context: What Is an Exception?

An exception is an object of `Throwable` or one of its subclasses. When an operation throws an exception, normal execution is interrupted and Java searches for a matching handler, starting from the relevant `catch` clauses.

Common hierarchy:

```text
Throwable
├── Error
│   └── OutOfMemoryError
└── Exception
    ├── IOException              (checked)
    │   └── FileNotFoundException
    ├── SQLException             (checked)
    └── RuntimeException        (unchecked)
        ├── IllegalArgumentException
        │   └── NumberFormatException
        ├── NullPointerException
        └── ArithmeticException
```

| Group | Examples | Compile-time rule |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException` | Code that can throw the exception must handle or declare it according to Java's exception-checking rules |
| **Unchecked exception (runtime)** | `NumberFormatException`, `IllegalArgumentException` | Not required to `catch` or declare `throws` |
| **Error** | `OutOfMemoryError`, `LinkageError` | Unchecked; ordinary applications should not try to swallow or recover from most of these cases |

Note that `Exception` includes both checked exceptions and `RuntimeException`, whereas `Error` is a separate branch directly under `Throwable`. `catch (Exception e)` catches compatible subtypes of `Exception`, but does not catch `Error`.

### 1.1. `throw` vs. `throws`

- `throw` is a **statement** that actually throws an exception object.
- `throws` is part of a **method/constructor declaration**, describing the checked exceptions that may be propagated to calling code.

```java
import java.io.IOException;

static String requireCode(String code) throws IOException {
    if (code == null || code.isBlank()) {
        throw new IOException("Missing code");
    }
    return code;
}
```

This is only a syntax example; for invalid input data in a typical API, `IllegalArgumentException` may be more appropriate than `IOException`. Choose the exception type based on the meaning of the failure, not just because you want to try `catch`.

## 2. Structure of `try`, `catch`, and `finally`

A standard `try` statement can have one or more `catch` clauses, one `finally` clause, or both:

```java
try {
    // Perform work that may cause an exception
} catch (SpecificException ex) {
    // Handle a specific kind of failure
} catch (AnotherException ex) {
    // Handle another kind of failure
} finally {
    // Work that must run when exiting the try/catch construct
}
```

`SpecificException` and `AnotherException` in the snippet above are illustrative names; in real code, replace them with catchable exception classes.

Valid forms of a standard `try`:

```java
try {
    runTask();
} catch (IllegalStateException ex) {
    recover(ex);
}
```

```java
try {
    runTask();
} finally {
    recordCompletion();
}
```

```java
try {
    runTask();
} catch (IllegalStateException ex) {
    recover(ex);
} finally {
    recordCompletion();
}
```

The methods `runTask`, `recover`, and `recordCompletion` here represent application actions. With a **standard** `try`, you cannot omit both `catch` and `finally`. By contrast, `try-with-resources` has a resource specification and is allowed to have neither `catch` nor `finally`.

### 2.1. Role of Each Block

- **`try`:** scopes the operations that need exception handling and the statements to execute on the normal path.
- **`catch`:** runs only if a matching exception is thrown inside the guarded section, and that block is the first matching handler.
- **`finally`:** runs after the relevant `try` and `catch` sections according to statement completion rules, whether control exits via `return`, `throw`, `break`, or `continue`.

If there is no matching `catch`, the exception continues propagating outward after the associated `finally` completes. `finally` **does not handle** the exception by itself: it is simply a place to run work while leaving the block.

## 3. Execution Flow: Which Block Runs and Which Is Skipped?

Consider this code:

```java
static void process(String raw) {
    try {
        int value = Integer.parseInt(raw);
        System.out.println("Parsed: " + value);
    } catch (NumberFormatException ex) {
        System.out.println("Invalid integer");
    } finally {
        System.out.println("Finished attempt");
    }
}
```

Two calls:

```java
process("27");
// Parsed: 27
// Finished attempt

process("abc");
// Invalid integer
// Finished attempt
```

Diagram:

```text
                  Enter try
                      |
                      v
             Exception thrown?
                /         \
              no          yes
               |           |
               |     Find first matching
               |           | catch
               |         /   \
               |      yes    no
               |       |       |
               |     catch   Propagate
               |       |       |
               +-------+-------+
                       |
                       v
                    finally
                       |
                       v
              Complete / return / throw
```

If an exception occurs between statements inside `try`, statements **after the throw point** along the same execution path do not run:

```java
try {
    int n = Integer.parseInt("wrong"); // Throws NumberFormatException
    System.out.println(n);             // Does not run
} catch (NumberFormatException ex) {
    System.out.println("Cannot parse");
}
```

If a `catch` block itself throws another exception, the remaining `catch` blocks **of the same `try` statement** do not automatically catch that new exception. It propagates to an outer handler after the current statement's `finally` executes according to the rules.

## 4. `catch` Selection by Runtime Type and Order

Java evaluates `catch` clauses **from top to bottom** and selects the first handler whose declared type is compatible with the runtime exception type.

```java
static void parse(String input) {
    try {
        Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        System.out.println("Invalid number format");
    } catch (IllegalArgumentException ex) {
        System.out.println("Other invalid argument");
    }
}
```

`NumberFormatException` is a subclass of `IllegalArgumentException`. Therefore, the more specific handler must come first.

### 4.1. Error: Ordering `catch` from Broad to Narrow

The following snippet **does not compile**:

```java
try {
    Integer.parseInt("oops");
} catch (IllegalArgumentException ex) {
    System.out.println("Illegal argument");
} catch (NumberFormatException ex) { // Compile error: already caught above
    System.out.println("Number format");
}
```

With `catch (IllegalArgumentException ex)` first, every `NumberFormatException` is already caught by that handler. The subsequent `NumberFormatException` handler becomes unreachable.

Therefore:

1. Handle specific subtypes before handling superclasses.
2. Place handlers for meaningfully recoverable errors before general handlers.
3. Do not add `catch (Exception ex)` as a default "safety net" if the code lacks an appropriate handling strategy.

### 4.2. Choosing Handlers According to Contract

A good `catch` typically does one of the following: converts the failure into a specified business outcome, retries where sufficient information and retry limits exist, wraps the exception to cross an abstraction boundary, or records useful information and propagates the error to the responsible layer.

For example, missing an **optional** configuration file may lead to using default values. However, missing a **required** configuration file should not be turned into "no data", because doing so hides an operational failure.

## 5. Multi-Catch: Multiple Exception Types, One Handling Branch

When two or more exceptions need **the same** handling, Java lets you declare a single `catch` containing types separated by `|`:

```java
static int divide(String numerator, String denominator) {
    try {
        int a = Integer.parseInt(numerator);
        int b = Integer.parseInt(denominator);
        return a / b;
    } catch (NumberFormatException | ArithmeticException ex) {
        System.out.println("Input or divisor invalid: " + ex.getMessage());
        return 0; // Fallback value for illustration only
    }
}
```

`NumberFormatException` occurs when an integer cannot be parsed; `ArithmeticException` occurs on integer division by zero. Both are unchecked exceptions with **no direct parent–child relationship between them**, so they can appear together in a multi-catch.

In this example, `0` is only an **illustrative policy**, not a general recommendation: if 0 is also a valid result, the caller will not know the division failed. A real API should choose a clear error contract, such as rethrowing the exception, returning a result type distinguishing success from failure, or handling it at an appropriate boundary.

### 5.1. Avoiding Duplicate Logic Across Multiple `catch` Blocks

If you write two blocks with identical bodies:

```java
try {
    perform();
} catch (NumberFormatException ex) {
    reportInvalidInput(ex);
} catch (ArithmeticException ex) {
    reportInvalidInput(ex);
}
```

You can replace them with:

```java
try {
    perform();
} catch (NumberFormatException | ArithmeticException ex) {
    reportInvalidInput(ex);
}
```

`perform` and `reportInvalidInput` represent application code; the point is to show that **identical handling behavior** can be written once.

### 5.2. Multi-Catch with Checked Exceptions

Multi-catch is not only for unchecked exceptions. Two independent checked types such as `IOException` and `SQLException` can also share one handler:

```java
import java.io.IOException;
import java.sql.SQLException;

static void runIntegration() {
    try {
        readRemoteFile();    // throws IOException
        updateDatabase();    // throws SQLException
    } catch (IOException | SQLException ex) {
        throw new IllegalStateException("Integration failed", ex);
    }
}
```

The calls `readRemoteFile` and `updateDatabase` are illustrative methods with corresponding `throws` declarations. Here `IllegalStateException` preserves the original exception as its **cause**; in a real system, choose a more suitable business/abstraction exception when needed.

There is no implicit priority among types separated by `|`. An exception is caught if its runtime type is compatible with **any of the alternatives**.

## 6. Constraints When Writing Multi-Catch

### 6.1. Alternatives Must Not Have a Subtype Relationship

This is an **invalid** example:

```java
// Invalid example, commented out to prevent accidental use:
// try {
//     Integer.parseInt("invalid");
// } catch (NumberFormatException | IllegalArgumentException ex) {
//     System.out.println(ex.getMessage());
// }
```

`NumberFormatException extends IllegalArgumentException`, so the two types cannot appear together in a union type in `catch`. Instead, catch `IllegalArgumentException` if you genuinely want to handle all of its subtypes uniformly, or use `NumberFormatException` if you only care about parse errors.

Similarly, `catch (IOException | Exception ex)` is invalid because `IOException` is a subtype of `Exception`.

### 6.2. Each Alternative Must Be a Catchable Exception Type

The alternatives are class types belonging to `Throwable` or its subclasses. You cannot write `catch (String | IOException ex)`. Nor can you use a type variable `T extends Throwable` directly as a catch type.

The types used must match the exceptions that the `try` body can throw according to compile-time analysis rules. For example, the compiler reports an error when catching a **specific checked exception that cannot be thrown** by the guarded code. For unchecked exceptions, the compiler does not require proving throwability in the same way.

### 6.3. The Multi-Catch Parameter Is Implicitly `final`

`ex` in a multi-catch **cannot be reassigned**:

```java
try {
    Integer.parseInt("oops");
} catch (NumberFormatException | ArithmeticException ex) {
    System.out.println(ex.getMessage());
    // ex = new IllegalArgumentException("other"); // Compile error
}
```

The compiler treats a multi-catch parameter as `implicitly final`, even without writing the `final` keyword. This preserves the reference to the exception the handler is processing and relates to **precise rethrow** in section 7.

### 6.4. The Declared Type of the Parameter Is a Common Supertype

With `catch (IOException | SQLException ex)`, the body cannot arbitrarily call methods specific only to `SQLException`. The compiler determines a suitable common type (the *least upper bound* of the alternatives); for these two types, common methods from `Exception`/`Throwable`, such as `getMessage()` or `getCause()`, can be called.

```java
try {
    runRemoteOperation(); // Can throw IOException or SQLException
} catch (IOException | SQLException ex) {
    System.err.println(ex.getMessage());
    // ex.getSQLState(); // Cannot be called directly on the common type
}
```

If handling genuinely differs, use **two separate catch blocks** rather than forcing them into one branch and resorting to complex `instanceof` checks.

## 7. Rethrowing Exceptions and Precise Rethrow

Sometimes a handler only adds information and then rethrows the exception for the calling layer to handle. Java supports **precise rethrow** for certain exception parameters.

```java
import java.io.IOException;
import java.sql.SQLException;

static void loadData() throws IOException, SQLException {
    try {
        readRemoteFile(); // throws IOException
        updateDatabase(); // throws SQLException
    } catch (Exception ex) {
        System.err.println("Data operation failed: " + ex.getMessage());
        throw ex;
    }
}
```

In this example, `ex` is never reassigned, so it is **effectively final**. The compiler can analyze which checked exceptions can actually escape the `try` block, allowing `throws IOException, SQLException` instead of forcing the signature to widen to `throws Exception`.

With multi-catch, the parameter `ex` is already **implicitly final**, so it can also be rethrown precisely:

```java
static void loadData() throws IOException, SQLException {
    try {
        readRemoteFile();
        updateDatabase();
    } catch (IOException | SQLException ex) {
        throw ex;
    }
}
```

`readRemoteFile` and `updateDatabase` are assumed to declare the checked exceptions shown above; the two `loadData` snippets are **two alternative implementations**, not meant to coexist in one class with the same signature.

Precise rethrow does not mean Java guesses an exception's type from any arbitrary variable. It relies on `try` exception-analysis rules and the `final`/`effectively final` status of the **catch parameter**; if you reassign a uni-catch parameter, this precise inference benefit no longer applies.

## 8. When Does `finally` Actually Run?

`finally` runs after `try` completes normally or abruptly, and after `catch` if a handler is selected. This includes situations such as throwing an exception, `return`, `break`, and `continue`.

### 8.1. `finally` Still Runs Before Returning a Value

```java
static int parsePositive(String raw) {
    try {
        int value = Integer.parseInt(raw);
        if (value <= 0) {
            return 0;
        }
        return value;
    } catch (NumberFormatException ex) {
        return 0;
    } finally {
        System.out.println("Parse attempt complete");
    }
}
```

`finally` runs before the method actually returns the chosen result. If the input is valid, the `catch` handler is skipped, but `finally` still executes.

### 8.2. `finally` Runs Even Without a Matching `catch`

```java
static void fail() {
    try {
        throw new IllegalStateException("Failed");
    } finally {
        System.out.println("Cleanup notification");
    }
}
```

Calling `fail()` prints `Cleanup notification`, and then `IllegalStateException` continues propagating to the caller. `finally` does not "swallow" the exception when `finally` itself completes normally.

### 8.3. Why Should We Not Say `finally` "Always" Runs in an Absolute Sense?

`finally` offers strong guarantees **within normal Java control flow**, but it is not an absolute guarantee if the process or JVM stops executing. For example, if `Runtime.getRuntime().halt(...)` is called or the JVM is terminated abruptly, the `finally` block might not execute. Do not rely on `finally` as the sole mechanism guaranteeing mandatory business execution before process-loss events.

Likewise, if a thread gets stuck indefinitely inside `try` and never leaves it, it will not reach `finally` either.

## 9. Pitfall: `return` or `throw` Inside `finally`

A `finally` block that completes **abruptly** can discard the prior completion reason of `try` or `catch`. This is an important point in JLS 14.20.2.

### 9.1. `return` in `finally` Overrides the Result

```java
static int surprising() {
    try {
        return 1;
    } finally {
        return 2;
    }
}

System.out.println(surprising()); // 2
```

This is syntactically valid code, yet **should not be used**. `return 2` causes the pending `return 1` result to be replaced.

### 9.2. Throwing a New Error from `finally` Can Mask the Original Error

```java
static void risky() {
    try {
        throw new IllegalArgumentException("Original problem");
    } finally {
        throw new IllegalStateException("Failure in cleanup");
    }
}
```

The exception propagated out of `risky()` is `IllegalStateException`. The original `IllegalArgumentException` is **not automatically added** to `getSuppressed()` merely because manual `finally` is used.

When logic in `finally` can fail, design carefully to avoid masking important business errors. For `AutoCloseable` resources, **`try-with-resources`** handles errors from both the body and `close()` in a safer, standardized way.

### 9.3. Modern Recommendations for Using `finally`

Use `finally` for tasks that must run when leaving a scope **other than closing `AutoCloseable` resources that can move to `try-with-resources`**, such as updating a metric or signaling the end of an attempt. Even then, consider exception potential and side effects.

Avoid `return`, `throw`, and failure-prone critical business logic inside `finally`. Do not treat `finally` as a place to "fix up the result" after a method has already decided success or failure.

## 10. `try-with-resources`: The Preferred Way to Manage Resources

The chapter title includes **resource lifecycle**. In Java 27, the standard way to release file handles, streams, readers, or `AutoCloseable` objects is **`try-with-resources`**, not manually writing a `close()` sequence in `finally`.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Here:

1. `Files.newBufferedReader` creates the resource.
2. The body reads the first line; `readLine()` may return `null` if the file is empty.
3. The resource is automatically closed via `close()` when leaving `try`, even if the body throws an exception or executes `return`.
4. If there are multiple resources, they are closed **in reverse order of declaration**.

This is a stable mechanism in modern Java that reduces forgotten-close bugs and avoids manually juggling two simultaneous exceptions.

### 10.1. Combining with `catch` and `finally`

```java
static String readHeader(Path path) {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    } catch (IOException ex) {
        throw new java.io.UncheckedIOException("Cannot read header", ex);
    } finally {
        System.out.println("Read attempt finished");
    }
}
```

With `try-with-resources` as shown above, resources are closed **before any `catch` or `finally` clauses attached to that statement execute**. `catch (IOException ex)` can catch errors raised when opening, reading, or closing the reader according to the respective rules.

If you only need to read the entire contents of a file once, `Files.readString(path)` handles opening and closing resources internally; the caller does not need an extra `finally` to close resources it does not directly own.

### 10.2. Effectively Final Resource References

Current Java also allows using a previously declared resource variable if that variable is `final` or **effectively final**:

```java
BufferedReader reader = Files.newBufferedReader(path);
try (reader) {
    System.out.println(reader.readLine());
}
```

This example still needs to reside inside a method that declares or appropriately handles `IOException`. This syntax is stable and does not need to be rewritten using manual cleanup patterns for Java 27 compatibility.

## 11. Suppressed Exceptions: Different from `cause`

With `try-with-resources`, a situation can occur where **the body throws an exception** and **`close()` also throws an exception**. Java keeps the body's exception as the primary exception and attaches the closing error to the **suppressed exceptions** list.

```java
import java.io.IOException;

static final class BrokenResource implements AutoCloseable {
    @Override
    public void close() throws IOException {
        throw new IOException("Failure while closing");
    }
}

static void demonstrateSuppression() {
    try (BrokenResource resource = new BrokenResource()) {
        throw new IllegalStateException("Failure in body");
    } catch (IllegalStateException ex) {
        System.out.println(ex.getMessage());           // Failure in body
        System.out.println(ex.getSuppressed().length);  // 1
        System.out.println(ex.getSuppressed()[0].getMessage());
        // Failure while closing
    } catch (IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
}
```

Comparison:

| Mechanism | Used when | How to inspect |
| --- | --- | --- |
| **Cause** | One exception happens **because of** another exception and is wrapped/translated across layers | `ex.getCause()` |
| **Suppressed** | Multiple exceptions occur during processing, but only one is propagated as the primary error (especially when closing resources) | `ex.getSuppressed()` |

`Throwable` supports `initCause`/cause-accepting constructors and `addSuppressed`/`getSuppressed`. Normally, let `try-with-resources` manage suppressed exceptions automatically; do not add suppressed exceptions arbitrarily.

If **the body completes normally** but `close()` fails, the closing exception can become the primary exception. Suppression does not mean `close()` errors are always hidden.

## 12. Combining Multi-Catch with `finally` and `try-with-resources`

A file-reading API can distinguish certain **unable-to-open-file** cases from remaining I/O errors:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static String readRequiredTitle(Path path) {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        String title = reader.readLine();
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title missing");
        }
        return title;
    } catch (NoSuchFileException | AccessDeniedException ex) {
        // Both errors share the same policy: required file cannot be opened.
        throw new UncheckedIOException("Required file unavailable", ex);
    } catch (IOException ex) {
        // Other I/O errors, such as reading data or closing the resource failing.
        throw new UncheckedIOException("Unable to read title", ex);
    } finally {
        // Example completion notice; do not use this to close reader.
        System.out.println("Read attempt complete");
    }
}
```

In this example:

- `NoSuchFileException` and `AccessDeniedException` are independent exception classes under the `IOException` hierarchy, so they can share a multi-catch.
- The broader `IOException` handler must come **after** the specific handler.
- The business-data error `IllegalArgumentException` is not swallowed by `catch (IOException)`.
- `UncheckedIOException` preserves the `IOException` cause; the caller can decide on further handling or convert it into an appropriate error response at the boundary layer.
- The resource is closed before these handlers and `finally` run.

The message in `finally` is solely to illustrate execution flow. In production applications, logging/metrics should use appropriate responsibility and levels; avoid printing paths or sensitive details directly to uncontrolled outputs.

## 13. Choosing Exception Handling at API Boundaries

### 13.1. When to Catch and Handle Locally?

Catch locally when the method **truly knows** how to handle the situation:

- There is a default value allowed by the business contract, such as a missing optional configuration file.
- There is a clear recovery path, such as using a verified backup.
- A technical exception must be translated into an API-layer exception while preserving cause.
- A defined extra action must run before rethrowing.

If there is no recovery strategy, you can let the exception propagate via `throws` instead of catching and ignoring it.

### 13.2. Preserving Cause Across Layers

Example:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadText(Path path) {
    try {
        return Files.readString(path);
    } catch (IOException ex) {
        throw new UncheckedIOException("Unable to load document", ex);
    }
}
```

Do not replace this with `throw new IllegalStateException("Unable to load document");` if losing the cause prevents operators from finding the root failure. Avoid logging stack traces at every layer while rethrowing, as that typically causes duplicate logs and complicates analysis.

### 13.3. `catch (Exception)`, `catch (RuntimeException)`, and `catch (Throwable)`

`catch (Exception)` can make sense at an **orchestration boundary** (such as processing one task without letting other tasks stop), provided there is a concrete error policy. However, it should not be the reflexive default for every `try`.

`catch (RuntimeException)` mainly catches unchecked errors in that branch. It does not include checked exceptions like `IOException` and does not include `Error`.

`catch (Throwable)` also catches `Error`, which easily leads to trying to continue when runtime state is no longer reliable. Avoid it in ordinary business handling, except in special cases carefully designed by frameworks/runtimes.

## 14. Common Implementation Mistakes

| Practice | Issue | Reasonable alternative |
| --- | --- | --- |
| `catch (Exception ex) {}` | Swallows the error, leaving no trace of failure | Catch only with a handling policy; preserve cause/rethrow when needed |
| `catch (Exception)` before `catch (IOException)` | Later handler may become unreachable | Place specific handlers before broad handlers |
| `catch (NumberFormatException \| IllegalArgumentException ex)` | Alternatives have a subtype relationship | Pick the appropriate type or split logic purposefully |
| Reassigning `ex` in multi-catch | Parameter is implicitly final | Keep the original exception intact |
| `return` in `finally` | Overrides pending return/exception | Complete result-deciding logic inside `try` or `catch` |
| New `throw` in `finally` | Can mask original error without automatic suppression | Use `try-with-resources` for `AutoCloseable` |
| Manually closing reader in `finally` | Easy to miss and awkward when `close()` also throws | `try (var reader = ... )` |
| Catching and unconditionally returning `null` | Caller cannot distinguish errors from empty data | Use a clear error contract or result type |
| Logging and rethrowing at every layer | Duplicate stack traces, monitoring noise | Log with context at the responsible boundary |
| Dropping cause when wrapping exceptions | Loses origin of the incident | Pass cause to the appropriate constructor |
| Using exceptions for normal business branches | Hard to read, costly, creates false errors | Check conditions directly when appropriate |
| Trying to catch `Error` to continue | Can hide critical JVM errors | Let runtime handle it, except in specialized designs |
| Assuming `finally` definitely runs if the process is killed | No guarantee during abnormal termination | Design external recovery/durable state outside the process |

## 15. Self-Contained Comprehensive Example: `try`, Multi-Catch, `return`, and `finally`

Put the code below in `Demo.java`. The example intentionally accesses no files or databases, so its output is deterministic and runs with just JDK 27:

```java
public class Demo {
    static int divide(String left, String right) {
        try {
            System.out.println("Starting calculation");
            int a = Integer.parseInt(left);
            int b = Integer.parseInt(right);
            return a / b;
        } catch (NumberFormatException | ArithmeticException ex) {
            System.out.println(
                    "Cannot calculate: " + ex.getClass().getSimpleName());
            return -1; // Convention for illustration only
        } finally {
            System.out.println("Calculation attempt finished");
        }
    }

    public static void main(String[] args) {
        System.out.println("Result: " + divide("20", "4"));
        System.out.println("---");

        System.out.println("Result: " + divide("wrong", "4"));
        System.out.println("---");

        System.out.println("Result: " + divide("20", "0"));
    }
}
```

Run:

```shell
javac Demo.java
java Demo
```

Output:

```text
Starting calculation
Calculation attempt finished
Result: 5
---
Starting calculation
Cannot calculate: NumberFormatException
Calculation attempt finished
Result: -1
---
Starting calculation
Cannot calculate: ArithmeticException
Calculation attempt finished
Result: -1
```

Key observations:

1. When the division is valid, no `catch` runs.
2. When the input is `"wrong"`, `Integer.parseInt` throws `NumberFormatException`; the division is not executed.
3. When the divisor is `"0"`, integer division throws `ArithmeticException`.
4. Both errors are handled in **a single multi-catch** because they share the same illustrative policy.
5. `finally` runs before the method completes its `return` in all three branches.

In a real API, `-1` could be a valid result; avoid using a "special" integer to signal errors if the contract cannot distinguish failure from success.

## 16. Review and Testing Checklist

When reviewing code with exception handling in Java 27:

1. **Does `try` surround only the operations that need protection?** Avoid overly wide blocks where readers cannot tell which statement actually throws.
2. **Are checked exceptions caught or declared properly?** Do not turn everything into unchecked just to reduce keywords.
3. **Are `catch` clauses ordered from specific to general?** Ensure no handler is shadowed.
4. **Is multi-catch used for identical handling policies?** Do not merge fundamentally different failures just to save lines.
5. **Do alternatives have a subtype relationship?** If so, a union catch is invalid.
6. **Do handlers drop causes or suppressed exceptions?** Preserve context when crossing layers.
7. **Does `finally` contain `return` or `throw`?** Check for risks of masking original results or errors.
8. **Do `AutoCloseable` resources use `try-with-resources`?** Consider `close()` errors and closing order.
9. **Could handlers accidentally swallow exceptions?** Especially when returning `null`, `0`, or empty collections.
10. **Do logs have sufficient context without exposing secrets?** Avoid duplicate logging across multiple layers.
11. **Have both success and failure paths been tested?** Include missing files, permission errors, parse errors, resource-closing errors, `return` in `try`, and errors inside `catch`.
12. **Does data durability depend on `finally`?** Separately consider abrupt process termination.

## 17. Summary

`try` defines the scope of code to protect; `catch` selects the first handler compatible with the **actual exception type**; `finally` performs work upon leaving the `try` construct according to Java's completion rules. When multiple exceptions share the same handling policy, **multi-catch** allows a single `catch (A | B ex)` branch, provided the alternative types have no subtype relationship and the exception parameter is not reassigned.

Two error-prone points to remember: **`finally` still runs on `return`/`throw`**, yet a `return` or `throw` inside `finally` can **override** the original result or exception; and **`catch` does not automatically mean recovery** — catching an error without a handling policy usually only hides the failure.

In Java 27, for streams, readers, sockets, or `AutoCloseable` resources, **prefer `try-with-resources`**. This mechanism closes resources according to clear rules and stores closing failures as suppressed exceptions when needed. Effective exception-handling design is not about writing the most `catch` blocks, but about keeping clean responsibility boundaries, preserving error details, and making the caller's contract explicit.

## References

- [Java Language Specification, Java SE 27 — §11 Exceptions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html) — checked/unchecked classification, exception checking rules, and propagation.
- [Java Language Specification, Java SE 27 — §14.20 The try Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20) — syntax of `try`, `catch`, `finally`, and multi-catch.
- [Java Language Specification, Java SE 27 — §14.20.1 Execution of try-catch](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20.1) — handler selection by order and exception type.
- [Java Language Specification, Java SE 27 — §14.20.2 Execution of try-finally](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20.2) — abrupt completion rules and effects of `finally`.
- [Java Language Specification, Java SE 27 — §14.20.3 Try-with-resources](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20.3) — resource management, closing order, and suppression.
- [Java Language Specification, Java SE 27 — §11.2.2 Exception Analysis of Statements](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-11.html#jls-11.2.2) — checked exception checking and precise rethrow.
- [Throwable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html) — `getCause()`, `getSuppressed()`, `addSuppressed()`.
- [AutoCloseable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html) — `close()` contract and `try-with-resources`.
- [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — `newBufferedReader` and `readString`.
