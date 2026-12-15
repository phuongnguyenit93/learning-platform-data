# Preserving the Suppressed Exception Mechanism in Java

## Objective

In Java, an operation can throw multiple exceptions related to a single resource-handling step. For example, the `try` body encounters an error while reading data, and then the resource's `close()` also fails. Both pieces of information must be preserved for diagnostics: the error in the body is the primary exception, while the error while closing the resource is recorded as a *suppressed exception*.

This mechanism is built into `try-with-resources` and remains the standard way to manage resources in current Java versions. The APIs to know are `Throwable.addSuppressed(Throwable)` and `Throwable.getSuppressed()`.

## What Is a Suppressed Exception?

A `Throwable` can hold:

- **Cause**: the underlying cause that the current exception wraps, accessed via `getCause()`.
- **Suppressed exceptions**: secondary errors thrown during processing or cleanup, attached to the primary exception and accessed via `getSuppressed()`.

These two relationships are different. A suppressed exception does not automatically become a cause. When reading logs or handling exceptions, examine the primary exception, the cause, and the suppressed list if the situation can produce multiple errors.

## How `try-with-resources` Preserves Errors When Closing Resources

`try-with-resources` automatically calls `close()` for each resource after the `try` body finishes. Resources declared later are closed first.

Behavior depends on whether the `try` body throws an exception or not:

1. **The `try` body throws an exception and `close()` also throws an exception:** the exception from the body is kept as the primary exception. Exceptions thrown during each `close()` call are added to the primary exception's suppressed list.
2. **The `try` body finishes normally but `close()` throws an exception:** the first exception thrown when closing a resource becomes the primary exception. If subsequent closes also fail, those later errors are added to that primary exception's suppressed list.
3. **Multiple resources exist:** Java closes them in the reverse order of declaration. Therefore, the order of suppressed exceptions reflects the order in which errors occurred during closing.

This mechanism also applies when initializing a later resource fails: resources successfully initialized earlier are still closed, and any errors during closing are preserved alongside the exception that caused initialization to fail.

## Using Existing Resource Variables Since Java 9

Since Java 9, `try-with-resources` allows referencing an externally declared resource variable, provided that the variable is `final` or *effectively final* (not reassigned after initialization):

```java
DemoResource resource = new DemoResource("existing");

try (resource) {
    // Use resource within this scope.
}
```

Java still calls `close()` automatically when leaving the block. The rules for keeping the primary exception and attaching resource-closing errors to `getSuppressed()` do not change.

## Runnable Example

The example below creates two resources. The `try` body throws an `IOException`; both `close()` calls also throw `IOException`. The program prints the primary exception and the suppressed exceptions to clearly show their order.

**File `SuppressedExceptionDemo.java`:**

```java
import java.io.IOException;

public class SuppressedExceptionDemo {
    private static final class DemoResource implements AutoCloseable {
        private final String name;

        private DemoResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            throw new IOException("close " + name);
        }
    }

    public static void main(String[] args) {
        try (DemoResource first = new DemoResource("first");
             DemoResource second = new DemoResource("second")) {
            System.out.println("body");
            throw new IOException("body failed");
        } catch (IOException primary) {
            System.out.println("primary: " + primary.getMessage());

            for (Throwable suppressed : primary.getSuppressed()) {
                System.out.println("suppressed: " + suppressed.getMessage());
            }
        }
    }
}
```

Compile and run with Java 17 or later:

```bash
javac SuppressedExceptionDemo.java
java SuppressedExceptionDemo
```

**Expected output:**

```text
body
close second
close first
primary: body failed
suppressed: close second
suppressed: close first
```

`second` is declared later so it is closed first. The `body failed` error remains the primary exception; the two errors from `close()` are preserved in the order they occurred in the suppressed list. No error silently replaces the original error.

## Reading and Handling Suppressed Exceptions

Use `getSuppressed()` on the primary exception to retrieve secondary errors:

```java
try {
    process();
} catch (Exception primary) {
    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Cleanup error: " + suppressed);
    }
    throw primary;
}
```

The snippet above demonstrates how to observe suppressed exceptions; in application code, catch exceptions only when appropriate handling is performed. If you only need to log, you can pass the full exception to the logger or print the stack trace. Stack traces generated by `Throwable.printStackTrace()` display suppressed exceptions with a `Suppressed:` line.

`getSuppressed()` returns an array of exceptions attached to the current exception. It does not automatically traverse into the cause. If an exception is wrapped inside another exception, inspect the corresponding cause:

```java
Throwable original = wrapper.getCause();

if (original != null) {
    for (Throwable suppressed : original.getSuppressed()) {
        System.err.println("Secondary error: " + suppressed);
    }
}
```

## Preserving Suppressed Exceptions When Wrapping Exceptions

When translating an exception into another exception type, keep the original exception as the cause:

```java
final class DataAccessException extends RuntimeException {
    DataAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}

DataAccessException translate(IOException original) {
    return new DataAccessException("Unable to access data", original);
}
```

If `original` has suppressed exceptions, they remain on `original` and can be accessed via `translated.getCause().getSuppressed()`. They do not automatically move onto `translated.getSuppressed()` because cause and suppressed are two separate lists.

Do not create a new exception with only a message when you need to preserve error details. That loses the link to the original exception and its suppressed exceptions. If the original exception can be propagated directly, rethrow that exception; if type conversion is needed, pass it into the constructor as the cause.

## Notes on Custom Exceptions

Common constructors such as `Exception(String, Throwable)` and `RuntimeException(String, Throwable)` enable suppression by default. `Throwable` also has a protected constructor that lets subclasses explicitly configure suppression and stack traces.

If a custom exception class disables suppression, secondary errors are not recorded as expected. Therefore, exceptions used as primary exceptions in resource-management flows should keep suppression enabled unless there is a specific design reason to disable it.

`addSuppressed()` is used to manually attach a secondary error when building custom error aggregation. With `try-with-resources`, Java already performs this automatically; extra calls are usually unnecessary. Do not pass `null` and do not add an exception to itself, because self-suppression throws an `IllegalArgumentException`.

## Best Practices

- Use `try-with-resources` for objects implementing `AutoCloseable`; let Java manage closing and error recording.
- Declare resources in the same `try` statement when they belong to the same usage scope. Java will close them in reverse order upon leaving the block.
- Let `close()` report meaningful errors when releasing a resource fails; avoid swallowing exceptions so cleanup information does not disappear.
- When catching and translating an exception to another type, always preserve the original exception as the cause.
- When investigating errors, check `getSuppressed()` on the primary exception and on relevant causes. Reading only `getMessage()` can miss critical details.
- Write tests for cases where both the body and `close()` fail, and verify that the primary exception and suppressed list are in the correct order.

## Key Takeaways

Suppressed exceptions allow Java to retain errors thrown while closing resources without losing the exception that caused the primary operation to fail. With `try-with-resources`, let the language mechanism perform reverse-order closing and attach secondary errors. When catching or wrapping exceptions, preserve the original exception so all suppressed information remains accessible.