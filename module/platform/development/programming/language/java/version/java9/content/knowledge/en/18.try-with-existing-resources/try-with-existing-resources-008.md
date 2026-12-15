# Refactoring Resource-Handling Blocks and Verifying Failure Paths

## Objective

When a piece of code opens multiple resources, performs work, and closes them in a finally block, exception handling and closing order can become difficult to control. Try-with-resources consolidates the resource lifecycle into a clear structure: resources are closed automatically, even when the body throws an exception or initializing a subsequent resource fails.

Proper refactoring must preserve business behavior, dependency order between resources, and exception information. After refactoring, verify both the success path and important failure paths.

## 1. Identifying Issues in Manual Closing

An older pattern often declares variables beforehand, assigns resources inside try, and closes them in finally:

~~~java
InputStream input = null;
OutputStream output = null;

try {
    input = Files.newInputStream(source);
    output = Files.newOutputStream(target);
    input.transferTo(output);
} finally {
    if (output != null) {
        output.close();
    }
    if (input != null) {
        input.close();
    }
}
~~~

This code has several error-prone aspects:

- Each resource must be checked for null and closed in the proper order.
- If output.close() throws an exception, input.close() may not be called without additional handling structure.
- If the body already threw an exception and a close() call in finally also throws an exception, the closing exception can mask the original cause.
- As new resources are added, the number of partial initialization and manual cleanup branches grows.

For types implementing AutoCloseable, prefer try-with-resources. This construct manages closing and preserves the relationship between the primary exception and exceptions thrown during closing.

## 2. Refactoring to try-with-resources

Example of copying data between two streams:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileCopier {
    public static void copy(Path source, Path target) throws IOException {
        try (InputStream input = Files.newInputStream(source);
             OutputStream output = Files.newOutputStream(target)) {
            input.transferTo(output);
        }
    }
}
~~~

This structure makes three things clear:

1. Opening resources in the try header.
2. Performing the main operation in the body.
3. Letting Java close the resources automatically when leaving the try block.

InputStream and OutputStream both implement AutoCloseable via Closeable. The transferTo method was introduced in Java 9 and transfers data from the input stream to the destination stream. The example above runs on JDK 17 or later.

When multiple resources are present, Java closes them in the reverse order of declaration. In the example, output is closed before input. This is the appropriate order because the destination stream is flushed/finalized and closed before the source stream is closed.

If one resource depends on another throughout its lifecycle, declare the underlying resource first and the dependent resource second so the dependent resource is closed first. Check this order when refactoring, especially with writers, streams, wrappers, and sessions.

## 3. Partial Initialization and Closing Order

Each resource initializer expression is evaluated from left to right. If the second resource fails to initialize, resources successfully initialized earlier are still closed.

Example:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = openOutput(target)) {
    input.transferTo(output);
}
~~~

If openOutput(target) fails, input was already opened, so Java still calls input.close(). The try body does not execute because not all resources were initialized successfully.

With multiple resources, closing always occurs in reverse order. If one close fails, Java still continues attempting to close the remaining resources. Additional errors thrown during closing are recorded as suppressed exceptions according to try-with-resources rules.

Externally created resources can also be used directly in the resource header since Java 9 if the variable is final or effectively final:

~~~java
InputStream input = Files.newInputStream(source);

try (input) {
    // Process input
}
~~~

Do not manually call close() again in a finally block after putting the same resource into try-with-resources. Doing so can cause duplicate closing and make error behavior unpredictable.

## 4. Understanding Primary and Suppressed Exceptions

Try-with-resources distinguishes errors in the body from errors thrown while closing resources.

| Situation | Propagated Exception |
|---|---|
| Body succeeds, closing resources succeeds | No exception |
| Body throws an exception, closing succeeds | Exception from the body |
| Body succeeds, close() throws an exception | Exception from close() |
| Both body and close() throw exceptions | Exception from the body is primary; closing errors are attached via getSuppressed() |
| Subsequent resource initialization fails | Initialization error is primary; errors when closing already-opened resources are attached as suppressed |

Example of inspecting suppressed exceptions:

~~~java
try (java.io.Closeable resource = () -> {
    throw new java.io.IOException("close failed");
}) {
    throw new java.io.IOException("operation failed");
} catch (java.io.IOException ex) {
    System.out.println(ex.getMessage());
    for (Throwable suppressed : ex.getSuppressed()) {
        System.out.println(suppressed.getMessage());
    }
}
~~~

Output:

~~~text
operation failed
close failed
~~~

Preserving the primary exception tells the caller which business operation failed. Resource-closing exceptions can still be inspected via getSuppressed().

If additional context is needed, wrap the exception while preserving the original cause:

~~~java
try {
    FileCopier.copy(source, target);
} catch (IOException ex) {
    throw new IOException("Cannot copy " + source + " to " + target, ex);
}
~~~

The original exception is preserved in cause. If resource-closing errors were suppressed on the original exception, a handler can inspect the original exception via getCause() and its suppressed exceptions. Avoid creating a new exception and dropping the cause.

## 5. Verifying Failure Paths with Test Resources

A reliable testing technique is to create a test resource implementing AutoCloseable. The resource can record the order of close() calls and deliberately throw IOException. This lets us verify error branches without depending on disk state or external devices.

File ResourceFailurePaths.java:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class ResourceFailurePaths {
    public static void main(String[] args) throws IOException {
        verifySuccessfulPath();
        verifyBodyAndCloseFailure();
        verifyCloseFailureOnly();
        verifyInitializationFailure();
        System.out.println("All resource-path checks passed.");
    }

    private static void verifySuccessfulPath() throws IOException {
        List<String> events = new ArrayList<>();

        try (TestResource first =
                     new TestResource("first", events, false);
             TestResource second =
                     new TestResource("second", events, false)) {
            events.add("body");
        }

        assertEquals(
                List.of("body", "close second", "close first"),
                events,
                "reverse close order"
        );
        System.out.println("success events: " + events);
    }

    private static void verifyBodyAndCloseFailure() {
        List<String> events = new ArrayList<>();
        IOException primary = null;

        try (TestResource resource =
                     new TestResource("resource", events, true)) {
            events.add("body");
            throw new IOException("operation failed");
        } catch (IOException ex) {
            primary = ex;
        }

        if (primary == null) {
            throw new AssertionError("Expected operation failure");
        }

        assertEquals("operation failed", primary.getMessage(),
                "primary exception");
        assertEquals(1, primary.getSuppressed().length,
                "suppressed exception count");
        assertEquals("close failed: resource",
                primary.getSuppressed()[0].getMessage(),
                "suppressed exception message");

        System.out.println("body failure: primary="
                + primary.getMessage()
                + "; suppressed="
                + primary.getSuppressed()[0].getMessage());
    }

    private static void verifyCloseFailureOnly() {
        List<String> events = new ArrayList<>();
        IOException primary = null;

        try (TestResource resource =
                     new TestResource("resource", events, true)) {
            events.add("body");
        } catch (IOException ex) {
            primary = ex;
        }

        if (primary == null) {
            throw new AssertionError("Expected close failure");
        }

        assertEquals("close failed: resource", primary.getMessage(),
                "close exception");
        assertEquals(0, primary.getSuppressed().length,
                "suppressed exception count");

        System.out.println("close failure: primary=" + primary.getMessage());
    }

    private static void verifyInitializationFailure() {
        List<String> events = new ArrayList<>();
        IOException primary = null;

        try (TestResource first =
                     new TestResource("first", events, false);
             TestResource second = failToOpenSecond(events)) {
            events.add("body");
        } catch (IOException ex) {
            primary = ex;
        }

        if (primary == null) {
            throw new AssertionError("Expected initialization failure");
        }

        assertEquals("open failed: second", primary.getMessage(),
                "initialization exception");
        assertEquals(List.of("open second", "close first"),
                events,
                "cleanup after partial initialization");

        System.out.println("initialization failure: primary="
                + primary.getMessage() + "; events=" + events);
    }

    private static TestResource failToOpenSecond(List<String> events)
            throws IOException {
        events.add("open second");
        throw new IOException("open failed: second");
    }

    private static void assertEquals(
            Object expected, Object actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + ": expected " + expected + ", got " + actual);
        }
    }

    private static final class TestResource implements AutoCloseable {
        private final String name;
        private final List<String> events;
        private final boolean failOnClose;

        private TestResource(
                String name, List<String> events, boolean failOnClose) {
            this.name = name;
            this.events = events;
            this.failOnClose = failOnClose;
        }

        @Override
        public void close() throws IOException {
            events.add("close " + name);
            if (failOnClose) {
                throw new IOException("close failed: " + name);
            }
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 ResourceFailurePaths.java
java ResourceFailurePaths
~~~

Expected output:

~~~text
success events: [body, close second, close first]
body failure: primary=operation failed; suppressed=close failed: resource
close failure: primary=close failed: resource
initialization failure: primary=open failed: second; events=[open second, close first]
All resource-path checks passed.
~~~

The program verifies four cases:

1. **Success:** the body runs first; the second resource closes before the first resource.
2. **Error in the body and error during closing:** the operation error remains the primary exception; the closing error appears in getSuppressed().
3. **Error only during closing:** the exception from close() is propagated outward.
4. **Partial initialization:** when the second resource fails during initialization, the first resource is still closed and the body does not run.

This test double verifies the control rules of try-with-resources. For code using real files, sockets, or connections, separate integration tests should still cover opening, reading/writing, permissions, and system state.

## 6. Refactoring and Review Checklist

Before completing changes, verify:

- Every resource requiring automatic closing implements AutoCloseable or an appropriate subtype.
- Resource opening occurs inside the try header so initialization failures are also managed.
- Declaration order accurately reflects dependency relationships and the desired closing order.
- No manual close() calls remain for resources already managed by try-with-resources.
- The primary exception is preserved; errors are not swallowed and causes are not lost when wrapping exceptions.
- Tests exist for the success path, body failure, close failure, and partial initialization failure.
- Tests assert closing order and suppressed exception contents when those branches occur.
- Test code does not depend on nondeterministic ordering, arbitrary sleep durations, or external environment state.

## 7. Implementation Notes

Try-with-resources is suitable for resources with a finite lifecycle and an explicit closing operation. It does not replace designing timeouts, task cancellation, access synchronization, or connection state handling in an application.

AutoCloseable allows close() to declare a broader exception; Closeable typically uses IOException for I/O resources. When designing custom resource classes, declare a specific exception type and keep the close() operation predictable.

If the body can fail, treat the primary exception as the most important information about the operation. Use getSuppressed() when investigating cleanup errors. Good refactoring both clarifies resource lifecycles and preserves the evidence needed to diagnose failure paths.