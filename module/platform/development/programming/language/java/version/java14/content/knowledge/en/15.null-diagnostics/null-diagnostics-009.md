# Null Diagnostics: Preserving Stack Traces and Exception Causes When Logging in Java

## 1. Objective: Logging Enough Information to Locate Where `NullPointerException` Occurred

When an object or intermediate value is `null`, Java can throw a `NullPointerException` (NPE). When investigating, the goal is not merely knowing **an NPE happened**, but also answering:

- Which operation was running when the failure occurred: processing a request, calculating a fee, updating a booking, or reading data?
- From **which method and source location** did the error originate?
- Is the observed exception the root error, or a **new wrapper exception** created to add business context?
- If multiple related errors occurred (such as a primary processing error and a resource-closing error), can we still see the **suppressed** errors?

Therefore, during **logging**, preserve **the `Throwable` object**, not just a few words from its message. `Throwable` carries:

1. **`getMessage()`:** textual description; may be `null` and is not guaranteed sufficient for diagnosis.
2. **`getStackTrace()`:** `StackTraceElement` entries describing the call stack when the exception was created/captured; normally includes class, method, and line numbers when compiled with debug info.
3. **`getCause()`:** reference to the underlying exception that caused the current one, forming a **cause chain**.
4. **`getSuppressed()`:** additional suppressed exceptions, typically when `try-with-resources` hits a close failure while handling a primary exception.

**Core rule:** Log **safe business context** together with **the original `Throwable` or a wrapper exception carrying the exact `cause`**; let the logging framework/formatter handle stack traces. Do not convert an exception into a `String` and assume diagnostic details remain intact.

**Version note:** This lesson focuses on APIs and practices **still applicable in Java 17+**. Detailed NPE messages were introduced in **Java 14 (JEP 358)** and enabled by default starting in Java 15 on corresponding HotSpot/Oracle JDKs. The logging and cause-preservation rules below **do not depend** on knowing the JVM's exact NPE message text in advance.

## 2. Common Mistake: Logging Only the Message String

Consider a handling snippet (a snippet inside a method with `logger` and `request`):

```java
try {
    process(request);
} catch (NullPointerException e) {
    logger.severe("Error: " + e.getMessage());
}
```

This snippet converts only partial information into a **character string**. A handler/formatter receiving that string does not automatically obtain the exception object to display where the error occurred, its cause, or suppressed errors. If `getMessage()` returns `null`, the log may simply record `Error: null`.

Even:

```java
logger.severe("Error: " + e);
```

is still not equivalent to logging the `Throwable`. String concatenation here calls `Throwable.toString()`, which typically includes only **exception class name + message**, **without the full stack trace**.

The proper way with the standard `java.util.logging` (JUL) API:

```java
logger.log(
        java.util.logging.Level.SEVERE,
        "Unable to process requestId=R-7",
        e);
```

The method signature is:

```java
void Logger.log(Level level, String msg, Throwable thrown)
```

The third parameter is **`Throwable`**, not a string built from `e.getMessage()`. JUL stores this exception in the `thrown` field of `LogRecord`; formatters/handlers can then render the full stack trace and cause chain per configuration.

> **Distinguishing storage from display:** Passing `e` to the `Throwable` parameter lets `LogRecord` retain the exception reference. Whether the final log is emitted, kept intact, shipped to a centralized system, or how many lines are displayed still depends on **log levels, filters, handlers, formatters, and operational configuration**. Do not assume every logger setup automatically prints full stack traces.

### Quick Comparison Table

| Logging Call | Information Sent to JUL | Conclusion |
| --- | --- | --- |
| `logger.severe(e.getMessage())` | `String` message | Missing Throwable object / stack trace / cause |
| `logger.severe(e.toString())` | `String` with class name + message | Still does not send the Throwable |
| `logger.log(Level.SEVERE, "Error", e)` | Message **and** `Throwable` | Correct for formatters to render stack/cause |
| `logger.log(Level.SEVERE, "Error", e.getCause())` | Only the selected cause | Can lose the **outer exception** and current-layer context |
| `logger.log(Level.SEVERE, e, () -> "Error")` | Throwable and lazy message | Current overload when building the message lazily |

The last row uses the overload with signature `log(Level, Throwable, Supplier<String>)`; the `Supplier` is invoked only if the log level is active. For typical code, `log(Level, String, Throwable)` is clear and sufficient.

## 3. Preserving the Cause When Translating Exceptions Across Layers

Suppose a lower processing layer hits `NullPointerException`, while the service layer wants to provide business context using `ProcessingException`.

**Do not create a new exception and discard the original error:**

```java
try {
    extractEmail(request);
} catch (NullPointerException e) {
    throw new ProcessingException("Unable to process request");
}
```

If `ProcessingException`'s constructor only accepts `String`, the newly constructed exception has a **stack trace at the wrapping point**, yet **no cause referencing the original NPE**. Outer logs only see the failure at the service layer and struggle to trace back to the null-producing expression.

**Better: pass the cause into the constructor:**

```java
static class ProcessingException extends RuntimeException {
    ProcessingException(String message, Throwable cause) {
        super(message, cause);
    }
}

// Illustration inside a processing method:
try {
    extractEmail(request);
} catch (NullPointerException cause) {
    throw new ProcessingException(
            "Unable to process request R-7", cause);
}
```

These are **illustrative snippets**, not a standalone Java file; see the complete program in the next section. Calling `super(message, cause)` preserves **the reference to the original exception**, including its stack trace. The new exception has its own stack trace at the wrapping point; `getCause()` lets you follow back to the original stack trace.

The diagnostic chain has the shape:

```text
ProcessingException: Unable to process request R-7
    at Service.process(...)
Caused by: NullPointerException: ...
    at Service.extractEmail(...)
```

This is only a **structural illustration**, not fixed verbatim output of a specific JVM or formatter. Class names, methods, files, line numbers, NPE messages, and `Caused by` formatting can vary across environments.

### Keeping Both Context Levels

- **Outer exception:** describes the failed business-level operation and the code location where the error was translated.
- **Cause:** preserves the original technical error, such as the NPE in `extractEmail`, and the stack pointing to the `null` dereference.
- **Logger at the handling boundary:** logs the outer exception **once**, with its cause intact; no need to log an independent error at every layer.

When you need to propagate the exact same exception up to the caller without adding a message or changing type, you can **`throw e;`**. In Java, this rethrows **the same exception object**, without creating a new one. Distinguish this from `throw new RuntimeException(...)`: a new exception gets a stack trace at the creation site and loses the cause unless `e` is passed.

**Do not call `fillInStackTrace()` arbitrarily just to log**, because it can overwrite the current stack information in the exception. Normally, simply preserve the `Throwable` and pass it to the logger.

## 4. Complete Java 17+ Example: Logger Receives Throwable, Preserves Original NPE and Suppressed Errors

Create the following **`NullLoggingDemo.java`** file. The example uses **Java Util Logging** built into the JDK, requiring no external libraries. To test reliably without depending on timestamps or console log formatting, the program uses a small `Handler` to capture `LogRecord` objects in memory, then inspects the `thrown` field.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class NullLoggingDemo {
    record Customer(String email) {}
    record Request(String id, Customer customer) {}

    static class ProcessingException extends RuntimeException {
        ProcessingException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class CaptureHandler extends Handler {
        final List<LogRecord> records = new ArrayList<>();

        @Override public void publish(LogRecord record) {
            if (isLoggable(record)) {
                records.add(record);
            }
        }

        @Override public void flush() {}
        @Override public void close() {}
    }

    static final class FailClose implements AutoCloseable {
        @Override public void close() {
            throw new IllegalStateException("close-failed");
        }
    }

    static String extractEmail(Request request) {
        return request.customer().email().strip();
    }

    static void process(Request request) {
        try {
            extractEmail(request);
        } catch (NullPointerException cause) {
            throw new ProcessingException(
                    "Cannot process request " + request.id(), cause);
        }
    }

    static void resourceFailure() {
        try (FailClose resource = new FailClose()) {
            throw new IllegalStateException("primary-failed");
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Logger logger = Logger.getLogger("lesson.null.logging.demo");
        logger.setUseParentHandlers(false);
        logger.setLevel(Level.ALL);

        CaptureHandler handler = new CaptureHandler();
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);

        try {
            try {
                process(new Request("R-7", null));
                throw new AssertionError("Expected ProcessingException");
            } catch (ProcessingException exception) {
                logger.log(Level.SEVERE,
                        "requestId=R-7 processing failed", exception);

                LogRecord logged = handler.records.get(0);
                Throwable root = exception.getCause();
                check(logged.getThrown() == exception, "lost wrapper");
                check(root instanceof NullPointerException, "lost cause");
                check(root.getStackTrace().length > 0, "missing stack");
                check(root.getStackTrace()[0].getMethodName()
                        .equals("extractEmail"), "wrong root frame");

                System.out.println("level=" + logged.getLevel());
                System.out.println("attachedThrowable="
                        + (logged.getThrown() == exception));
                System.out.println("causeType="
                        + root.getClass().getSimpleName());
                System.out.println("causeAt="
                        + root.getStackTrace()[0].getMethodName());
                System.out.println("chainPreserved="
                        + (exception.getCause() == root));
                System.out.println("context=" + logged.getMessage());
            }

            try {
                resourceFailure();
                throw new AssertionError("Expected IllegalStateException");
            } catch (IllegalStateException exception) {
                logger.log(Level.WARNING, "resource failure", exception);

                LogRecord logged = handler.records.get(1);
                check(logged.getThrown() == exception, "lost suppression");
                check(exception.getSuppressed().length == 1,
                        "missing suppressed");

                System.out.println("suppressedCount="
                        + exception.getSuppressed().length);
                System.out.println("suppressedCause="
                        + exception.getSuppressed()[0].getMessage());
                System.out.println("loggedSuppressed="
                        + (logged.getThrown() == exception));
            }
        } finally {
            logger.removeHandler(handler);
            handler.close();
        }
    }
}
```

**Compile and run** on JDK 17+:

```bash
javac --release 17 -encoding UTF-8 NullLoggingDemo.java
java NullLoggingDemo
```

**Verified standard output:**

```text
level=SEVERE
attachedThrowable=true
causeType=NullPointerException
causeAt=extractEmail
chainPreserved=true
context=requestId=R-7 processing failed
suppressedCount=1
suppressedCause=close-failed
loggedSuppressed=true
```

**Note about output:** These `System.out.println` lines inspect the **`LogRecord` object**, **not a console log format template**. In the example, `setUseParentHandlers(false)` stops logs from propagating to parent handlers, and `CaptureHandler` does not print to the console. As a result, there are no varying timestamps or dozens of stack trace lines making output unstable. With real handlers/formatters, exception logs can be written to console, files, or logging systems per configuration.

### 4.1. Path of the NPE and Cause

The statement:

```java
process(new Request("R-7", null));
```

creates a `Request` whose `customer` is `null`. Inside `extractEmail`, the program executes:

```java
return request.customer().email().strip();
```

After `customer()` returns `null`, calling `email()` on `null` throws an NPE. `process` catches that exact NPE and constructs a `ProcessingException` with the original `cause`.

At the outer layer, the logger receives **the outer `exception`**:

```java
logger.log(Level.SEVERE,
        "requestId=R-7 processing failed", exception);
```

`LogRecord.getThrown()` returns **the exact same outer object reference**, so:

- `attachedThrowable=true`: the log record actually carries a `Throwable`, not just a message.
- `causeType=NullPointerException`: the cause remains the original NPE.
- `causeAt=extractEmail`: the first stack trace element of the cause points to the method that threw the error in the **tested JVM environment**.
- `chainPreserved=true`: `ProcessingException` points to the same original cause.
- `context=requestId=R-7 processing failed`: the record also carries task context, separate from the exception text.

**Do not assert fixed stack trace line numbers** or compare JVM NPE messages verbatim across JVM versions. Compilers, optimization levels, and formatter stack rendering can differ. In real applications, prefer testing **cause type and presence/accuracy of the cause chain**, plus checking critical frames when the test environment guarantees them.

### 4.2. Suppressed Errors When Closing Resources

`resourceFailure()` intentionally throws `IllegalStateException("primary-failed")` in the body of `try-with-resources`. When exiting `try`, `FailClose.close()` also throws `IllegalStateException("close-failed")`.

In Java, **the primary error** remains `primary-failed`; the error during resource cleanup is **attached as a suppressed exception** on the primary error. Thus:

```java
exception.getSuppressed().length == 1
exception.getSuppressed()[0].getMessage().equals("close-failed")
```

This is an **illustrative condition** inside a catch block. When logging:

```java
logger.log(Level.WARNING, "resource failure", exception);
```

the record retains **the exact Throwable carrying the suppressed list**. An appropriate formatter can display `Suppressed: ...` beneath the stack trace. Logging only `exception.getMessage()` drops the resource-closing failure from this log data.

### 4.3. Why Use a Custom `Handler` in the Demo?

`java.util.logging` allows various `Handler` and `Formatter` configurations. Relying on actual output printed to `System.err` would include timestamps, class/method names, and stack trace lines that vary by environment.

In this program, `CaptureHandler` simply collects `LogRecord` entries. It proves two key properties without depending on text formatting:

1. **Which exception object JUL received** in `getThrown()`.
2. **That the cause chain and suppressed exceptions** remain intact when inspecting that object.

This is a simple `Handler` intended for **single-threaded tests**. In production, handlers must meet concurrency, lifecycle, and security requirements of the logging system; do not use this unsynchronized `ArrayList` verbatim as a multi-threaded log collector.

## 5. Helpful NullPointerExceptions in Current Java

Java 14 added *Helpful NullPointerExceptions* (JEP 358). For NPEs detected by the JVM when executing bytecode operations on `null`, the JVM can produce a more detailed message showing **which expression was `null`**.

Example:

```java
// Place inside a method with an appropriate Request object or record.
String email = request.customer().email().strip();
```

If `request.customer()` returns `null`, a modern supporting JVM can produce a message stating `email()` could not be called because the result of `customer()` is `null`. Exact text depends on bytecode/JVM/configuration, so **do not hardcode verbatim messages as test conditions**.

**Two important limitations:**

- If the program **explicitly constructs and throws** an NPE, such as `throw new NullPointerException("customer required")` or `Objects.requireNonNull(customer, "customer")`, the message comes from **the exception-creating code**, not Helpful NPE's dereference analysis.
- Not every NPE has a detailed message. That can happen due to runtime configuration, environment, exception origin, or missing execution metadata. **Even when a message is richly detailed, you must still log the Throwable** to preserve the stack trace and cause.

Helpful NPE is enabled by default in modern JDKs following the Java 15 change; however, it is an investigation aid—**it does not replace validation**, **does not guarantee every NPE is self-explanatory**, and raw technical messages should not be exposed to end users.

### Do Not Let NPE Messages Leak Sensitive Information

Helpful NPE messages can contain **field names or code data-access paths**, sometimes giving clues about internal structure. Therefore:

- Technical logs must have proper access controls/retention and avoid logging passwords, tokens, personal data, or unnecessary customer data.
- HTTP/UI responses to users normally only need an error code and safe message, while technical details stay in access-controlled logging systems.
- Do not expose `e.getMessage()` of an NPE in public API responses by default.
- Avoid stuffing entire request objects or raw data into logs because an object's `toString()` can write sensitive data into log records.

**Note:** Full exception logging can include messages, class names, method names, and stack frames; that is precisely why you need proper log security policies, not why you should strip traces needed for diagnosis.

## 6. The Right Place: Log Once at the Handling Boundary

A multi-layered system, such as `Controller → Service → Repository`. If every layer does:

```java
catch (RuntimeException e) {
    logger.log(Level.SEVERE, "failed", e);
    throw e;
}
```

then **the same error can be logged multiple times**, making monitoring dashboards noisy, skewing error counts, and increasing storage costs. This snippet is not wrong about keeping the trace, yet is usually **a poor logging strategy** when layers merely forward the same error.

Practical convention:

1. **Lower layers** detect the error and may add context via exception chaining, if genuinely needed.
2. **Intermediate layers** catch only when they can recover, intentionally translate the error, or enrich it; otherwise let the error propagate.
3. **Boundary layers** (worker consumers, scheduled jobs, request handlers, message listeners) log once with **the full `Throwable`** and safe context identifiers like `requestId` or `correlationId`.
4. **Response handlers** return a safe message to the client; never return stack traces externally just because the logs contain them.
5. **Logging configuration** controls levels, destinations, retention, and sampling if needed.

**Do not catch all NPEs mechanically** just to convert them into business errors: an NPE usually signals a programming bug or data contract violation. For inputs allowed to be absent, check with `Objects.requireNonNull`, domain checks, or validation APIs at the proper boundary. The demo intentionally catches NPE to illustrate **how to preserve the cause**, not to suggest every service should catch `NullPointerException`.

### Distinguishing Business Scenarios

| Scenario | Usually Appropriate Handling |
| --- | --- |
| Required input is `null` | Validate at boundary, return clear input error; log at appropriate level |
| Unexpected NPE in code | Preserve stack trace and cause, log with context; fix the root cause |
| Low-level exception needs representation as a domain error | Construct a new exception with `(message, cause)` |
| Exception recoverable on the spot | Handle and log if needed; avoid `SEVERE` for normal conditions |
| Error propagates across layers without changing meaning | Let it propagate; avoid duplicate logging |
| Errors occur simultaneously in `try` body and resource close | Preserve both primary error and `getSuppressed()` |
| Error logged to system log does not appear | Check logger/handler levels, filters, formatters, and operational config before concluding no exception occurred |

## 7. Testing Exceptions in Logs Instead of Only Checking Strings

When using JUL, the right verification unit is `LogRecord`, specifically:

```java
LogRecord record = ...; // Obtained from a test Handler.
Throwable exception = record.getThrown();
```

This is a **snippet**, not a standalone program. With a capturing handler like in the main example, you can assert:

```java
// Variables record and expectedException must be declared in the test.
if (record.getThrown() != expectedException) {
    throw new AssertionError("Did not log the expected Throwable");
}
```

Checking `Throwable` identity via `==` is especially useful in tests: it confirms logging did not just format a string or instantiate an unrelated exception.

### Properties to Test

| Property | What Tests Should Check | Reason |
| --- | --- | --- |
| Log level | `record.getLevel() == Level.SEVERE` or expected level | Monitoring layers classify severity accurately |
| Context message | `record.getMessage()` contains safe request/job ID | Identifies the failing operation |
| Throwable | `record.getThrown() == exception` | Prevents dropping the exception object |
| Cause | `record.getThrown().getCause() == root` | Proves original cause is not lost when wrapping |
| Cause type | `root instanceof NullPointerException` | Distinguishes NPE from higher-layer translation errors |
| Stack trace | Contains relevant frame in `root.getStackTrace()` (if guaranteed by environment) | Confirms path back to the failing method |
| Suppressed | Check `getSuppressed()` when using `try-with-resources` | Does not lose accompanying secondary errors |
| Content safety | Message contains no passwords/tokens/sensitive data | Complies with logging policy |

**Do not** assert that an entire stack trace string matches a snapshot identically across all JDKs: class names, line numbers, paths, formatting, and frame counts can change. Tests are much more stable when checking **throwable identity, cause type, and cause chain structure**, combined with frame checks in controlled environments.

### Testing the Formatter When Text Log Output Is Required

With standard Java logging, `SimpleFormatter` or a configured formatter determines the text format. If system requirements mandate `Caused by`/`Suppressed` lines in text logs, write an **integration test** for the actual handler + formatter in use, rather than checking `getThrown()` alone.

`Throwable.printStackTrace(PrintWriter)` can render a textual stack trace when manual formatting is genuinely needed. However, in ordinary logging, avoid manually rendering `printStackTrace` into a `String` and passing it back to a logger: it risks duplicate formatting, byte/encoding mix-ups, and removes the structured Throwable field that monitoring systems extract.

## 8. Do Not Lose Information When Rethrowing or Wrapping

Four cases worth distinguishing:

### 8.1. Simply Rethrowing

```java
catch (RuntimeException e) {
    throw e;
}
```

The exact same exception object continues to propagate. **No new exception is created**. If no handling is needed, you can remove the catch block altogether to keep code concise.

### 8.2. Wrapping and Preserving the Cause

```java
catch (RuntimeException e) {
    throw new IllegalStateException(
            "Cannot complete processing R-7", e);
}
```

Creates a new exception at the wrapping point, while `getCause()` retains `e` and its trace. This is the right option when a business layer needs to change the exception type or add context.

### 8.3. Wrapping While Losing the Cause

```java
catch (RuntimeException e) {
    // Avoid if you need to preserve the root cause:
    throw new IllegalStateException(
            "Cannot complete processing R-7");
}
```

The new exception has no link to `e`. If only the new exception is logged afterward, the original stack trace where the NPE occurred becomes hard to find in logs.

### 8.4. Logging Only the Message and Hiding the Error

```java
catch (NullPointerException e) {
    logger.warning("Missing data: " + e.getMessage());
    return "";
}
```

This can drop the stack trace, hide a programming bug, and make the function return an empty string as a fake valid result. Only continue processing when it is a **deliberately designed error contract**, with a clear recovery/fallback strategy and thorough tests.

## 9. Deeper Look at Cause and Suppressed

**Cause** and **suppressed** are not the same:

- **Cause:** an underlying exception explaining *why* the current exception exists. The chain can have multiple levels: `ProcessingException → DataAccessException → NullPointerException`.
- **Suppressed:** one or more additional exceptions recorded *alongside* the primary exception without replacing it; commonly from resource cleanup in `try-with-resources`.
- **Stack trace:** frames associated with **each individual Throwable**, not an automatically merged single frame list.

Diagram example:

```text
ProcessingException
    stack trace: process(...), handler(...)
    cause  ──> NullPointerException
                   stack trace: extractEmail(...), process(...), ...
    suppressed: (if this exception itself has any)

IllegalStateException("primary-failed")
    stack trace: resourceFailure(...), ...
    suppressed ──> IllegalStateException("close-failed")
                      stack trace: FailClose.close(...), ...
```

A logger receiving **the proper original or outer exception** can supply data so formatters render both relationships. Logging only the message or picking only the first element of `getStackTrace()` loses the rest.

**Do not write "extract the deepest root cause and log only that" as a default.** The root cause is useful, yet **the outer exception** may hold crucial business context. Log the full exception; analysis tools can traverse the cause chain from that object.

## 10. Notes on Log Levels, Feature Toggles, and Operational Data

- **`Level.SEVERE`** is for severe failures; do not use it by default for every anticipated error. If one request fails while the system continues running, pick the level according to operational policy and event impact.
- **`Level.WARNING`** can fit notable issues that do not halt operations, such as recoverable cleanup errors. Exact levels depend on system policy.
- **Handler filters and levels:** calling `Logger.log(...)` does not guarantee a line is written to disk; handlers may filter it out.
- **Concurrency and async:** in multi-threaded systems, logging may be dispatched to queues/other handlers. Avoid relying on a homegrown non-thread-safe handler in production.
- **Log context:** prefer safe correlatable IDs (`requestId`, `traceId`, `jobId`), event type, and failing operation; avoid logging full request payloads.
- **PII and secrets:** do not log passwords, tokens, API keys, or sensitive personal information. Restrict read access, retention, and export to third-party systems.
- **Structured formats:** applications may use other loggers/frameworks or JSON logs; the principle remains **preserving exception/stack/cause in logger-supported structured fields**, rather than flattening everything into a single `getMessage()` string.

If your project uses a logging library other than JUL, use **the overload accepting an exception/throwable per that library's API**. Pay special attention to the difference between parameters used for *message formatting* and the exception parameter used to *attach the stack trace*. Do not assume every overload uses the same parameter order.

## 11. Common Mistakes and Fixes

| Mistake | Consequence | Proper Fix |
| --- | --- | --- |
| Logging only `e.getMessage()` | Does not attach Throwable; loses stack/cause in log record | `logger.log(Level.SEVERE, context, e)` |
| Logging only `e.toString()` | Only exception name + message, no stack frames | Pass the Throwable directly |
| Wrapping in a new exception without `cause` | Loses path to original NPE site | `new DomainException(message, e)` |
| Logging at every layer then rethrowing the same exception | Duplicate logs, noisy monitoring | Log at the boundary responsible for handling |
| Logging only `e.getCause()` | Can lose wrapper's stack and context | Log the wrapper with full cause chain |
| Hardcoding exact Helpful NPE message text in tests | Fragile tests across JDKs/configs | Test cause type, conditions, and key frames |
| Assuming `getMessage()` is always non-`null` | Logs can print `null` or minimal info | Do not rely solely on message text |
| Catching `NullPointerException` to return defaults on unexpected bugs | Hides bugs and makes state hard to trace | Validate input; recover only per contract |
| Calling `fillInStackTrace()` before logging | Can alter the exception's trace | Preserve the original Throwable |
| Checking only `getCause()`, ignoring `getSuppressed()` | Can miss accompanying cleanup errors | Log the full Throwable |
| Writing tests tied to trace line numbers/timestamps | Environment-dependent tests | Assert `LogRecord.getThrown()` and cause chain |
| Logging customer data or secrets with exceptions | Information leaks in logs | Log only safe IDs/context; protect logs |

## 12. Practical Pre-Production Checklist

1. **Identify the failure point:** is it an unexpected NPE or invalid input needing validation?
2. **Never drop the cause:** when wrapping an exception, call the `(message, cause)` constructor; when forwarding, rethrow the same object or omit the catch.
3. **Log at the right boundary**, avoiding duplicate logging across every layer.
4. **Use the `Throwable` overload**, such as JUL `logger.log(Level.SEVERE, message, e)`.
5. **Include safe operational context**: non-sensitive request/job/correlation ID and the action being performed.
6. **Verify log levels and handlers**: is the logger enabled, do level/filters allow it, and does the formatter render Throwables?
7. **Test the cause chain:** does the wrapper have the right `getCause()`, and does the cause still retain its original stack frames?
8. **Test suppressed exceptions:** when using `try-with-resources`, verify cleanup failures are preserved.
9. **Do not hardcode Helpful NPE messages:** wording can change; test logic and exception objects instead of detailed message strings.
10. **Protect secrets and control log access:** avoid unnecessary personal data and internal info.

### Self-Check Questions

**1.** Why is `logger.severe(e.getMessage())` insufficient for debugging an NPE?

Because it only passes a **String message**; the logger has no `Throwable` object to access the stack trace, cause, or suppressed exceptions.

**2.** When converting a `NullPointerException` into a `ProcessingException`, what should you write?

Use a constructor accepting **`(message, cause)`**, such as `new ProcessingException("Processing failed", npe)`, so the new exception keeps a reference to the original NPE.

**3.** Does `throw e;` create a new exception?

No. It rethrows the exact same object `e`. If no handling is needed in an intermediate layer, you can let the exception propagate directly.

**4.** Why should you avoid logging only `exception.getCause()`?

Because the cause may lack the added business context and stack trace of the **wrapper**. Logging the outer exception with its cause chain intact is much more informative.

**5.** When `try-with-resources` hits both a primary error and a `close()` error, where is the `close()` error?

Normally it is attached to **`getSuppressed()` of the primary exception**. Logging the proper Throwable object preserves that information.

**6.** Do Helpful NPEs replace stack traces?

No. Detailed messages only help explain the null-producing expression; you still need stack traces, causes, and context to investigate.

## 13. Applicable Official Sources

- [Oracle Java 25 API — `java.util.logging.Logger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/Logger.html): `log(Level, String, Throwable)` overload and `LogRecord` creation.
- [Oracle Java 25 API — `java.util.logging.LogRecord`](https://docs.oracle.com/en/java/javase/25/docs/api/java.logging/java/util/logging/LogRecord.html): `getThrown()` field, level, and message.
- [Oracle Java 25 API — `java.lang.Throwable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Throwable.html): `getCause()`, `getStackTrace()`, `getSuppressed()`, `printStackTrace()`.
- [OpenJDK JEP 358 — Helpful NullPointerExceptions](https://openjdk.org/jeps/358): detailed NPE message mechanism from Java 14.
- [Oracle JDK 15 Release Notes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html): Helpful NPE enabled by default in JDK 15.

**Key takeaway:** To avoid losing null-diagnostic clues, **preserve `Throwable` in logs**, **preserve the cause when wrapping errors**, and **do not hide stack traces by logging only the message**. NPE messages can be helpful, yet **stack trace + cause + safe business context** are what let you find the root cause and fix the bug reliably.