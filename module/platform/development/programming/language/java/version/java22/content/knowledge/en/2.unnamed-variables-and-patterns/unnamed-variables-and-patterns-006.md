# Ignoring the Exception Object in `catch` When Exception Details Are Unneeded

In Java, a `catch` clause normally declares a parameter to receive the exception object:

```java
try {
    loadOptionalFeature();
} catch (ClassNotFoundException exception) {
    // Only need to fall back to the mode without the optional feature.
    useBasicMode();
}
```

If the `catch` body only needs to know the exception type to choose how to handle it, without reading the exception object, the name `exception` becomes an unused variable. Starting in Java 22, that variable name can be replaced with `_`:

```java
try {
    loadOptionalFeature();
} catch (ClassNotFoundException _) {
    useBasicMode();
}
```

This is a use case of an **unnamed variable** standardized via JEP 456 in JDK 22. This syntax remains usable in modern Java versions. No preview flag or extra library is needed to use this feature.

## 1. Why Are Unnamed `catch` Parameters Needed?

The `catch` parameter specifies the exception type handled by that clause and, in standard syntax, provides a variable to access the exception object. However, there are situations where the program only needs to react to the error type:

- An optional configuration file does not exist, so the program uses the default configuration.
- A class for an optional integration is not on the classpath, so the program switches to basic functionality.
- Input data cannot be converted to the expected type, so the function returns a result indicating invalid data.
- An operation is interrupted and the method handles it by restoring the interrupt status and returning.

In these cases, contents such as the message, stack trace, or cause of the exception do not participate in the handling decision. Declaring `_` clearly expresses that the program intentionally does not retain a reference to the exception object.

## 2. Syntax and How It Works

Basic syntax:

```java
try {
    // Operation that may throw an exception.
} catch (Exception _) {
    // Handle based on the exception type.
}
```

`_` is the symbol reserved for unnamed variables. It is declared in a position that normally requires a variable name, without creating a name usable inside the block body. Therefore, you cannot read the exception object via `_`, call `_.getMessage()`, or use `_` to rethrow that same object.

An unnamed parameter retains the full role of a `catch` parameter in terms of control flow:

1. The JVM and exception handling mechanism identify the matching `catch` clause by exception type.
2. When the exception matches the type, the `catch` body executes.
3. The program can return, continue with a fallback value, perform a recovery action, or throw a different exception.

Naming the parameter `_` **does not automatically ignore or swallow the exception**. The handling behavior is determined by the statements inside the `catch` body.

### Minimal Example

```java
static int parseOrDefault(String text, int defaultValue) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException _) {
        return defaultValue;
    }
}
```

When `text` does not represent an integer, `Integer.parseInt` throws `NumberFormatException`. The method returns the default value without needing to read the error message or stack trace. The name `_` conveys that exact intent.

## 3. Practical Example: Reading an Optional Configuration File

Suppose an application has a supplemental configuration file. If the file does not exist, the application can continue using the default configuration. Other file-reading errors still need to be propagated to the caller.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

public class OptionalConfig {
    static Optional<String> readConfig(Path path) throws IOException {
        try {
            return Optional.of(Files.readString(path));
        } catch (NoSuchFileException _) {
            return Optional.empty();
        }
    }
}
```

Here, the program only cares that the file does not exist. `NoSuchFileException` is handled with `Optional.empty()`. Other I/O errors remain declared via `throws IOException` and are propagated to the caller. This style keeps the exception handling scope clear: only a missing file is treated as having no configuration.

If you need to log the path, operating system message, or detailed cause, give the parameter a name:

```java
try {
    return Optional.of(Files.readString(path));
} catch (NoSuchFileException exception) {
    logger.debug("Optional config file is missing: {}", exception.getFile());
    return Optional.empty();
}
```

The two forms serve two different needs. Use `_` when the exception object is genuinely unused; use a name like `exception` when you need to access its details.

## 4. Practical Example: Turning Invalid Input into a Default Result

A network port parsing function can return `OptionalInt.empty()` when the string is not numeric or the value falls outside the valid port range:

```java
import java.util.OptionalInt;

public class PortParser {
    static OptionalInt parsePort(String text) {
        try {
            int port = Integer.parseInt(text);
            if (port < 1 || port > 65_535) {
                return OptionalInt.empty();
            }
            return OptionalInt.of(port);
        } catch (NumberFormatException _) {
            return OptionalInt.empty();
        }
    }
}
```

The method does not need specific details about the malformed string. It simply turns an unparseable case into an empty result. The range check `1..65_535` is still performed separately after successful conversion.

Do not apply this approach if the caller needs to distinguish causes such as an empty string, invalid characters, or out-of-range values. When detailed classification is required, return an appropriate result type or keep the exception parameter to inspect the needed details.

## 5. Combining Multiple Exception Types

Unnamed parameters can also be used in multi-catch clauses:

```java
try {
    performOptionalOperation();
} catch (IOException | ReflectiveOperationException _) {
    useFallback();
}
```

The example above combines two error types that share the same recovery path into one clause. Standard multi-catch rules still apply: the exception types in the list must satisfy Java's conditions and must not have an inheritance relationship where one type subsumes the other. If the two exception types require different handling, separate them into distinct `catch` clauses.

## 6. Case Requiring Special Care: `InterruptedException`

Not every exception whose message is unneeded can have its effect ignored. `InterruptedException` indicates that a waiting operation has been requested to interrupt. When certain waiting methods such as `Thread.sleep` throw this exception, the thread's interrupt status is cleared before the exception is thrown.

If the method does not propagate `InterruptedException` to the caller and instead finishes on its own, it usually must restore the interrupt status:

```java
static boolean waitBriefly() {
    try {
        Thread.sleep(1_000);
        return true;
    } catch (InterruptedException _) {
        Thread.currentThread().interrupt();
        return false;
    }
}
```

In this example, the exception object is not needed to restore the status. Still, the program handles the interrupt signal with `Thread.currentThread().interrupt()` and reports the outcome to the caller.

If the method signature allows propagating the interrupt signal upward, a simpler option may be to declare `throws InterruptedException` and not catch the exception here:

```java
static void waitForWork() throws InterruptedException {
    Thread.sleep(1_000);
}
```

Do not write an empty `catch (InterruptedException _)` clause just to keep the program running. Doing so may prevent calling components from recognizing the request to stop or cancel the task.

## 7. When to Use `_` and When to Keep a Variable Name?

| Situation | Appropriate Form | Reason |
| --- | --- | --- |
| Only need to handle by exception type and return a fallback value | `catch (NumberFormatException _)` | Object details are unnecessary. |
| Optional file missing, use default configuration | `catch (NoSuchFileException _)` | Only need to identify the specific error type. |
| Need to log message, stack trace, or cause | `catch (IOException exception)` | Need to access the exception object. |
| Need to rethrow the same exception or wrap it as a cause | `catch (Exception exception)` | Need a reference to the object to pass along. |
| Need to restore interrupt without needing error details | `catch (InterruptedException _)` and call `interrupt()` | Can handle the signal properly without holding a reference. |
| Unsure how to handle, intending to catch all errors to ignore them | Do not use `catch (Exception _)` indiscriminately | May hide programming errors or system errors. |

A helpful rule of thumb is: only use an unnamed variable after confirming that the exception object does not participate in logging, diagnostics, recovery decisions, propagation, or testing. If any of those needs remain, keep a variable name.

## 8. Rules to Remember

### `_` Is Not an Ordinary Variable Name

The symbol `_` has been reserved in Java since Java 9, so it cannot be used as an ordinary variable name such as `String _ = "value";`. Java 22 permits `_` in unnamed variable declaration positions specified by the language, including `catch` parameters.

Valid example in Java 22 and later:

```java
try {
    connect();
} catch (IOException _) {
    reconnectWithDefaultEndpoint();
}
```

You cannot reference `_` in the block body. If you need to call `exception.getMessage()`, read `exception.getCause()`, or rethrow that object, you must declare a normal variable name.

### Exception Type Still Matters

An unnamed parameter does not alter `catch` clause selection rules. Java still evaluates exception types, inheritance relationships, and clause ordering. Catch specific types that the method can handle intentionally; avoid catching `Exception` or `Throwable` just to ignore all errors.

### Do Not Turn `catch` Clauses into Unintentional Empty Blocks

`catch (SomeException _) { }` is still a way of handling an exception, yet an empty block body can cause errors to vanish without a trace. Only use it when ignoring the error is clearly specified by the feature's contract and appropriately documented. In systems requiring operational observability, log or emit metrics appropriately rather than silently ignoring errors.

### Do Not Use `_` When Causes Must Be Distinguished

If the logic needs to inspect the message, error code, path, root cause, or data attached to the exception, the parameter must be named. Using `_` removes direct access to the object in the `catch` body.

## 9. Java Versions and Current Applicability

Unnamed Variables & Patterns was first introduced as a preview in JDK 21 via JEP 443. JEP 456 finalized the feature and made it official in JDK 22. Therefore, when using the `catch (SomeException _)` syntax in modern Java code, take JDK 22 or later as the baseline.

Examples can be compiled with JDK 22 or later without enabling preview:

```bash
javac --release 22 -d out src/PortParser.java
```

If a project sets source/release lower than 22, this unnamed variable syntax is not part of that baseline language. Check the project's compiler configuration before adopting it. No external dependency is required because this is a Java language feature.

## 10. Summary

- Use `catch (SomeException _)` when you need to handle by exception type without needing a reference to the exception object.
- `_` makes clear that not using the object is intentional; the `catch` body must still carry out appropriate handling.
- If you need to log details, read the cause, classify by exception data, or rethrow the same object, keep a parameter name.
- Do not silently ignore `InterruptedException`; propagate the exception or restore the interrupt status when handling it locally.
- This syntax has been an official feature since Java 22 under JEP 456 and continues to apply in modern Java.

## References

- [JEP 456: Unnamed Variables & Patterns](https://openjdk.org/jeps/456) — specification of the official feature in JDK 22, including using unnamed variables in supported declaration positions.
- [JEP 443: Unnamed Patterns and Variables (Preview)](https://openjdk.org/jeps/443) — initial preview milestone in JDK 21, for historical development reference.
- [Java Language Specification, Java SE 22 — The `try` statement](https://docs.oracle.com/javase/specs/jls/se22/html/jls-14.html#jls-14.20) — rules for `try`, `catch`, and exception parameters.
