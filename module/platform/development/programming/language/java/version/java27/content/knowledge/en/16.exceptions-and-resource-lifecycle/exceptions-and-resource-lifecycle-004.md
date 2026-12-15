# Cause, Suppressed Exceptions, and Preserving Error Context

When a Java operation fails, the important information is not merely **"an error occurred"**, but also **where the original error happened, what the direct cause was, and which secondary errors occurred while cleaning up resources**. Throwing a new exception with only a short message can cause the application to lose the information needed to diagnose the incident.

In Java 27, the **Throwable** class provides three central mechanisms:

- **Message**: text indicating which operation failed.
- **Cause**: the exception that led to the current exception, forming an *exception chain*.
- **Suppressed exceptions**: exceptions retained alongside the primary exception, typically errors from closing resources or secondary errors not chosen as the primary error.

This lesson focuses on current Java APIs: **Throwable**, **getCause()**, **getSuppressed()**, **addSuppressed()**, **try-with-resources**, and **AutoCloseable**, as well as how to translate and log exceptions across application layers. The examples use standard Java without preview features or external libraries.

## 1. Distinguishing Primary Error, Cause, and Suppressed Exception

Suppose an application performs these steps:

1. Open a file containing customer data.
2. Read and parse the content.
3. Close the input stream.
4. Report the result to the service layer.

If reading fails and closing the stream then also fails, the application has **two failures related to the same activity**.

- The read failure is the **primary exception**: the main error that caused the activity to fail.
- The stream-closing failure is a **suppressed exception**: an error occurring during cleanup that is preserved rather than masking the primary error.

If the service layer catches the read error and creates a business-meaningful exception, the new exception is the service-layer error, while the read error is attached to it as the **cause**.

Relationship diagram:

~~~mermaid
flowchart TD
    A["ServiceException: failed to load data"]
    B["IOException: failed to read data"]
    C["IOException: failed to close resource B"]
    D["IOException: failed to close resource A"]
    A -->|"getCause()"| B
    B -.->|"getSuppressed()[0]"| C
    B -.->|"getSuppressed()[1]"| D
~~~

| Information | API | Meaning |
|---|---|---|
| Error message | **getMessage()** | Short description of the current error |
| Direct cause | **getCause()** | Exception that led to the current exception, or **null** |
| Retained secondary errors | **getSuppressed()** | Array of secondary exceptions attached to the current exception |
| Stack trace | **getStackTrace()**, **printStackTrace()** | Call trace; typically includes cause and suppressed when printed |
| Attach secondary error | **addSuppressed(Throwable)** | Used when additional independent errors from the same activity must be preserved |

**Cause and suppressed do not replace each other**. Cause expresses "this error happened because of that error." Suppressed expresses "while handling or cleaning up the primary error, other errors also occurred that must not be discarded."

## 2. Throwable and Exception Information Structure

All throwable exceptions and errors in Java are objects of **Throwable** or its subclasses. The two familiar branches are **Exception** and **Error**; **RuntimeException** sits inside the Exception branch.

Key methods:

~~~java
Throwable failure = new IllegalStateException("Cannot process request");

String message = failure.getMessage();
Throwable cause = failure.getCause();
Throwable[] suppressed = failure.getSuppressed();

System.out.println(message);               // Cannot process request
System.out.println(cause);                 // null
System.out.println(suppressed.length);     // 0
~~~

The fact that **getCause()** returns **null** does not prove the operation had no underlying reason; it only means the current `Throwable` object stores no identified cause.

**getSuppressed()** returns an array, not **null**. When there are no secondary errors, the array has length 0. On a `Throwable` using standard suppression mechanics, **addSuppressed** can append multiple entries to that list.

### 2.1. Notes on Stack Traces

A `Throwable` normally records a stack trace when the object is created. The stack trace shows the source call path and typically includes class names, method names, and line numbers (depending on environment, compilation, and configuration).

The stack trace of a new exception does not automatically replace the cause's stack trace. When linked properly, both appear in diagnostic output:

~~~java
try {
    throw new java.io.IOException("Data file cannot be read");
} catch (java.io.IOException original) {
    IllegalStateException wrapped = new IllegalStateException(
        "Cannot load report",
        original
    );

    wrapped.printStackTrace();
}
~~~

When printing the stack trace, Java displays the outermost exception and a **Caused by** section for the original exception. If the exception has suppressed exceptions, the output also shows corresponding **Suppressed** sections.

Do not rely on **getMessage()** as the sole source for investigating errors: messages can lack context, whereas cause and suppressed reveal the full failure path.

## 3. Preserving Cause When Translating Errors Across Layers

When translating an error from a technical layer to an application layer, **preserve the cause** via a constructor taking **Throwable**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadConfiguration(Path path) {
    try {
        return Files.readString(path);
    } catch (IOException cause) {
        throw new IllegalStateException(
            "Cannot read configuration at " + path.getFileName(),
            cause
        );
    }
}
~~~

In this example:

- **Files.readString** can throw **IOException**.
- The application layer creates **IllegalStateException** with a message indicating that the high-level operation failed.
- **cause** is passed as the second argument, preserving the original exception and its stack trace.
- The caller receives an application-meaningful exception while still being able to trace the I/O issue.

Comparison:

| Error translation approach | Preserves cause? | Evaluation |
|---|---|---|
| **throw cause;** | Yes, keeps the exact object and exception type | Good when the API can propagate the original error |
| **throw new IllegalStateException("Config load error", cause);** | Yes, via **getCause()** | Good at layer boundaries |
| **throw new IllegalStateException(cause.getMessage());** | **No** | Breaks the cause link and loses the original stack trace |
| **throw new IllegalStateException("Config load error");** | **No** | Leaves only the new message |
| **return null;** after catching | **No** | Easily turns an I/O error into a hard-to-diagnose null bug |

Do not catch and re-wrap every exception in every method. Create a new exception only when you need to change **semantics**, the **API contract**, or add useful context.

### 3.1. Custom Exceptions with Cause-Accepting Constructors

For custom domain exceptions, provide a constructor that preserves the cause:

~~~java
public final class ConfigurationLoadException extends RuntimeException {

    public ConfigurationLoadException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Usage:

~~~java
static String readSettings(Path path) {
    try {
        return Files.readString(path);
    } catch (IOException cause) {
        throw new ConfigurationLoadException(
            "Failed to read settings",
            cause
        );
    }
}
~~~

If the API needs a **checked exception**, declare a subclass of **Exception** and keep the same **super(message, cause)** pattern. Choosing checked or unchecked depends on the contract and caller recoverability; both support causes.

### 3.2. Reading the Cause Chain

When receiving an error at an application boundary, you can traverse its causes:

~~~java
static void showCauseChain(Throwable error) {
    Throwable current = error;
    int level = 0;

    while (current != null) {
        System.out.println(level + ": "
            + current.getClass().getSimpleName()
            + ": " + current.getMessage());

        current = current.getCause();
        level++;
    }
}
~~~

This example assumes exceptions constructed by normal conventions. A general diagnostic system should guard against infinite loops if encountering a custom `Throwable` subclass whose **getCause()** returns an unusual cycle. In real applications, logging the full `Throwable` is usually enough to inspect both causes and suppressed exceptions without writing tree-traversal code manually.

## 4. When to Use initCause?

**Throwable.initCause(Throwable)** lets you attach a cause to a `Throwable` that was created **without** a cause set. This mechanism still exists and works in Java 27, primarily serving exception types that lack a cause-accepting constructor.

~~~java
IOException original = new IOException("File read error");

IllegalStateException wrapper =
    new IllegalStateException("Cannot import data");

wrapper.initCause(original);

System.out.println(wrapper.getCause() == original); // true
~~~

Restrictions:

- **initCause** may be called at most **once** per object.
- A `Throwable` cannot be set as its own cause.
- If a `Throwable` was constructed using a constructor that accepts a cause—even if the cause passed was **null**—you cannot call **initCause** again.
- There is no need to use **initCause** when the exception class already supports **(String, Throwable)** or **(Throwable)**.

In new Java code, **cause constructors** are usually simpler and safer. Do not use **initCause** as an arbitrary mutation step after an exception object has already been exposed.

## 5. What Is a Suppressed Exception?

When Java must keep one exception to throw outward, yet another exception occurs during cleanup, the latter can be attached as **suppressed** on the primary error.

Typical pattern:

1. The **try** block throws **IOException("Failed to read data")**.
2. On exiting **try**, Java calls **close()** on the resource.
3. **close()** also throws **IOException("Failed to close stream")**.
4. The read error remains the exception thrown outward.
5. The closing error is stored in **primary.getSuppressed()**.

~~~java
try {
    // Process data and raise an error.
} finally {
    // If close() also fails and errors are not managed properly,
    // the resource-closing exception can mask the original error.
}
~~~

Instead of writing complex logic in **finally**, use **try-with-resources** for **AutoCloseable** objects. This syntax is supported by Java and remains current in Java 27.

## 6. How try-with-resources Preserves Errors

With a single resource:

~~~java
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    return reader.readLine();
}
~~~

**reader** is closed automatically when leaving the `try` block, even on error or **return**.

Per Java Language Specification 27 (§14.20.3):

- Resources in the header are initialized **from left to right**.
- Successfully initialized resources are closed **in reverse order**.
- If initializing a later resource fails, earlier resources that already succeeded are still closed.
- An error closing one resource does not prevent Java from attempting to close the remaining resources.
- If a primary error already exists, closing errors are stored as **suppressed**.

### 6.1. Four Key Scenarios

| try body | While closing resources | Exception thrown outward |
|---|---|---|
| Succeeds | Close succeeds | No exception |
| Fails with error **A** | Close succeeds | **A** |
| Succeeds | Close throws error **B** | **B** |
| Fails with error **A** | Close throws error **B** | **A**, with **B** suppressed |

The final case explains why you should check **getSuppressed()** too during I/O diagnostics.

### 6.2. Complete Java Example: Two Resources Both Fail to Close

Save as **SuppressedDemo.java**:

~~~java
import java.io.IOException;

public class SuppressedDemo {

    static final class FailingResource implements AutoCloseable {
        private final String name;

        FailingResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            throw new IOException("Failed to close " + name);
        }
    }

    static void process() throws IOException {
        try (
            var first = new FailingResource("A");
            var second = new FailingResource("B")
        ) {
            throw new IOException("Data processing failed");
        }
    }

    public static void main(String[] args) {
        try {
            process();
        } catch (IOException primary) {
            System.out.println("Primary: " + primary.getMessage());

            for (Throwable suppressed : primary.getSuppressed()) {
                System.out.println("Suppressed: " + suppressed.getMessage());
            }
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac SuppressedDemo.java
java SuppressedDemo
~~~

Output:

~~~text
Primary: Data processing failed
Suppressed: Failed to close B
Suppressed: Failed to close A
~~~

Because resources were initialized in order **A → B**, Java calls **close()** in order **B → A**. B's error appears first in the suppressed list, followed by A's error.

Notably, the primary error from the **try** body is not replaced by cleanup errors. All three pieces of information remain preserved for diagnosis.

### 6.3. When the Body Does Not Throw, but close() Throws

If the **try** block finishes normally and closing B throws an error, B's closing exception becomes the primary error. If closing A subsequently also throws, A's closing error is attached as suppressed on B's error.

Thus, the suppressed list does not necessarily belong solely to errors originating alongside a `try`-body failure; it depends on whichever exception became **primary** first.

### 6.4. When Resource Initialization Fails

Consider:

~~~java
try (
    var first = openFirstResource();
    var second = openSecondResource()
) {
    performWork(first, second);
}
~~~

If **openSecondResource()** throws, Java does not run the `try` body. However, **first** was already initialized successfully, so it is closed. If **first.close()** also throws, the close error is suppressed under the exception raised by **openSecondResource()**.

This is another reason to avoid opening multiple resources using complex manual management without safe cleanup.

## 7. getSuppressed() and addSuppressed()

### 7.1. Reading Suppressed Exceptions

Every `Throwable` has this method:

~~~java
Throwable[] details = error.getSuppressed();

for (Throwable detail : details) {
    System.out.println(detail.getClass().getName());
    System.out.println(detail.getMessage());
}
~~~

**getSuppressed()** returns an array of secondary errors stored directly on **error**. Those secondary errors can in turn have their own causes or suppressed exceptions.

**Do not conflate them**:

- **error.getCause()** is the causal relationship.
- **error.getSuppressed()** are the errors retained alongside the one chosen to propagate.

If you wrap an exception that has suppressed exceptions:

~~~java
IOException original = new IOException("Read failed");
original.addSuppressed(new IOException("Close failed"));

RuntimeException wrapper =
    new IllegalStateException("Data load failed", original);
~~~

Then:

~~~java
System.out.println(wrapper.getCause() == original);  // true
System.out.println(wrapper.getSuppressed().length);   // 0
System.out.println(wrapper.getCause().getSuppressed().length); // 1
~~~

**original**'s suppressed exceptions stay on **original**. They are **not automatically copied** into the wrapper's suppressed list. When rendering the full exception chain, both the cause and the cause's suppressed exceptions can still be displayed.

### 7.2. Manually Adding Suppressed Exceptions for Multiple Independent Errors

Beyond **try-with-resources**, sometimes you want to process multiple independent tasks, continue running even if some fail, and then report all failures.

Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static void writeAll(List<Path> paths) throws IOException {
    IOException aggregate = null;

    for (Path path : paths) {
        try {
            Files.writeString(path, "Sample data");
        } catch (IOException error) {
            if (aggregate == null) {
                aggregate = new IOException(
                    "One or more files could not be written", error
                );
            } else {
                aggregate.addSuppressed(error);
            }
        }
    }

    if (aggregate != null) {
        throw aggregate;
    }
}
~~~

Here:

- The first exception is kept as the **cause** of the aggregate exception.
- Subsequent failures are attached via **addSuppressed()**.
- If there are no errors, the method finishes normally.

This aggregation style is only appropriate when operations are **independent**, continuing safely after one error is valid, and the program wants to report multiple failures at once. If one failure leaves state unsafe, stop processing rather than continuing blindly.

### 7.3. Rules of addSuppressed()

**Throwable.addSuppressed(Throwable)** follows these rules:

- Rejects **null**: throws **NullPointerException**.
- Cannot add the `Throwable` object as suppressed on itself: throws **IllegalArgumentException**.
- Supports multiple suppressed exceptions by default.
- Certain special `Throwable` classes can disable suppression via a protected constructor; in that case, **addSuppressed** stores no errors and **getSuppressed()** returns an empty array.

**Do not** misuse **addSuppressed()** in place of **cause** when the true relationship is that one error caused another. For **AutoCloseable** resources, let **try-with-resources** manage closing errors rather than calling `addSuppressed` manually.

## 8. Why Can finally Mask the Original Error?

A **finally** block is always evaluated when leaving a `try` block according to language rules. If a statement in **finally** completes abruptly with a new exception, that new exception can replace the earlier reason the `try` block exited.

Example:

~~~java
static void unsafeCleanup() {
    try {
        throw new IllegalArgumentException("Primary processing error");
    } finally {
        throw new IllegalStateException("Cleanup error");
    }
}
~~~

The exception propagated outward is **IllegalStateException("Cleanup error")**. The **IllegalArgumentException** from the `try` body is not automatically attached as either cause or suppressed.

This is how code can **lose the most important root error**. Likewise, a **return** in `finally` can mask an exception thrown from `try`; avoid that kind of control flow.

### 8.1. Current Solution

For resources such as **InputStream**, **Reader**, **Connection**, or other **AutoCloseable** objects, prefer:

~~~java
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    return reader.readLine();
}
~~~

If you only have non-`AutoCloseable` cleanup tasks, design them to:

1. Minimize failures in cleanup where feasible.
2. If cleanup can throw, decide clearly which error is primary.
3. When a primary error already exists and cleanup also fails, attach the cleanup error using `suppressed` rather than replacing the primary error.
4. Write complex manual logic only when **try-with-resources** cannot cover the scenario.

Do not replace try-with-resources with manual **try/finally** logic just for "more control", as it is easy to miss exception cases during multi-resource initialization or closing.

## 9. How to Log Without Losing Context

In multi-layered applications, exceptions may be caught in data access, service, API, and UI layers. If every layer logs the same stack trace, the result is usually **duplicated information**.

A practical rule:

- In inner layers, **add context and propagate the error upward** when genuinely needed.
- At a single boundary responsible for final error handling, **log the full Throwable**.
- Do not log only **error.getMessage()** if you need to preserve cause and suppressed exceptions.
- Never expose secret keys, tokens, passwords, personal content, or sensitive paths in messages returned to users.

Using Java 27's **java.util.logging.Logger** API:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public class FailureLogger {
    private static final Logger LOG =
        Logger.getLogger(FailureLogger.class.getName());

    static void report(Throwable error, String requestId) {
        LOG.log(
            Level.SEVERE,
            "Request processing failed, requestId=" + requestId,
            error
        );
    }
}
~~~

The **Logger.log(Level, String, Throwable)** overload attaches the error to the log record. An appropriate handler/formatter can display the full cause and suppressed chains.

Do not replace this with:

~~~java
// Insufficient for diagnostics:
System.err.println(error.getMessage());
~~~

In examples or small CLI programs, **error.printStackTrace(System.err)** is useful for observing errors. In production systems, prefer structured loggers with proper retention, access control, and data-protection policies.

## 10. Integrated Example: Preserving Cause and Suppressed Across Service Layers

The example below connects all three layers of information in a standalone runnable program.

Save to **ErrorContextDemo.java**:

~~~java
import java.io.IOException;

public class ErrorContextDemo {

    static final class Resource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("Failed to close data source");
        }
    }

    static final class DataServiceException extends RuntimeException {
        DataServiceException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static void readSource() throws IOException {
        try (var resource = new Resource()) {
            throw new IOException("Failed to read data source");
        }
    }

    static void loadReport() {
        try {
            readSource();
        } catch (IOException original) {
            throw new DataServiceException(
                "Cannot generate summary report", original
            );
        }
    }

    public static void main(String[] args) {
        try {
            loadReport();
        } catch (DataServiceException error) {
            System.out.println("Service: " + error.getMessage());

            Throwable cause = error.getCause();
            System.out.println("Cause: " + cause.getMessage());

            for (Throwable suppressed : cause.getSuppressed()) {
                System.out.println(
                    "Suppressed: " + suppressed.getMessage()
                );
            }
        }
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac ErrorContextDemo.java
java ErrorContextDemo
~~~

Output:

~~~text
Service: Cannot generate summary report
Cause: Failed to read data source
Suppressed: Failed to close data source
~~~

Error flow:

~~~mermaid
flowchart TD
    A["readSource(): IOException on read"]
    B["close(): IOException on close"]
    C["Primary IOException"]
    D["loadReport(): DataServiceException"]
    E["main(): reads cause and suppressed"]
    A --> C
    B -.->|"auto add suppressed"| C
    C -->|"new DataServiceException(..., original)"| D
    D --> E
~~~

This is an important pattern in real applications: **each layer adds meaningful context without losing the original error or cleanup errors**.

## 11. Distinguishing Checked, Unchecked, and Error

Cause/suppressed mechanisms apply to the entire `Throwable` family, but how an application **catches and handles** them must match the error kind.

| Kind | Examples | Handling direction |
|---|---|---|
| Checked exception | **IOException**, **SQLException** | Declare/propagate via **throws**, or handle/wrap at an appropriate boundary |
| Unchecked exception | **IllegalArgumentException**, **IllegalStateException** | Fix conditions, contract, or handle at the responsible layer |
| **Error** | **OutOfMemoryError**, **StackOverflowError** | Usually do not recover with a generic catch; inspect runtime health |

Do not use **catch (Throwable e)** to "handle all errors" in normal business flow. It also catches **Error**, which can mask severe runtime-environment problems.

Also avoid catching **Exception** and returning a default value without clear rules, as critical failures can silently vanish.

### 11.1. Do Not Lose the Thread Interrupt Signal

When code catches **InterruptedException**, extra care is needed. The interrupt status is a task-coordination signal and must not be swallowed.

If the method can declare **throws InterruptedException**, letting the exception propagate upward is usually best.

If caught at a boundary that cannot declare it, restore the interrupt status and preserve the cause when translating the error:

~~~java
static void waitForWork() {
    try {
        Thread.sleep(1000);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();

        throw new IllegalStateException(
            "Task was requested to stop", interrupted
        );
    }
}
~~~

**Thread.currentThread().interrupt()** restores the interrupt flag cleared when **InterruptedException** was thrown. This example uses an unchecked error for illustration; in systems with custom task-cancellation rules, follow that API's contract instead of always wrapping in **IllegalStateException**.

## 12. Verifying Cause and Suppressed in Tests

When code must preserve context, test the `Throwable` structure itself rather than comparing only messages.

Example check with basic Java statements:

~~~java
IOException original = new IOException("Read error");
IOException closeFailure = new IOException("Close error");

original.addSuppressed(closeFailure);

IllegalStateException wrapper =
    new IllegalStateException("Report error", original);

if (wrapper.getCause() != original) {
    throw new AssertionError("Cause was not preserved");
}

Throwable[] suppressed = wrapper.getCause().getSuppressed();

if (suppressed.length != 1 || suppressed[0] != closeFailure) {
    throw new AssertionError("Suppressed was not preserved");
}
~~~

Additional scenarios to test:

1. `try` body fails while `close` succeeds.
2. `try` body succeeds while `close` fails.
3. Both `try` body and `close` fail.
4. Multiple resources fail on `close`, verifying suppressed ordering.
5. Error initializing a later resource; earlier resource is still closed.
6. Translating errors across service layers while preserving cause and suppressed from the origin layer.

In projects using a testing framework, use the framework's assertions; no changes to the `Throwable` design are needed.

## 13. Common Mistakes to Avoid

| Mistake | Consequence | Correct approach |
|---|---|---|
| **throw new RuntimeException(e.getMessage())** | Loses cause and original stack trace | Use a **(message, cause)** constructor |
| Printing only **getMessage()** | Hides cause/suppressed chains | Log or print the `Throwable` object |
| Calling **initCause()** multiple times | **IllegalStateException** | Set cause through constructor from the start |
| Calling **initCause()** after a cause-taking constructor | Invalid even if initial cause was **null** | Do not set cause a second time |
| Closing resources manually in `finally` with throwing code | Can mask the original error | Prefer **try-with-resources** |
| Believing **getSuppressed()** holds the entire cause chain | Confuses two different relationships | Traverse cause and suppressed according to structure |
| Wrapping a `Throwable` and expecting suppressed to copy onto wrapper | Misses secondary errors if checking only wrapper | Inspect **wrapper.getCause().getSuppressed()** |
| Calling **addSuppressed(null)** or adding the `Throwable` to itself | Throws an exception when adding | Add only valid secondary errors distinct from primary |
| Catching and ignoring exceptions | Loses failure information | Actually handle, or propagate/wrap with cause |
| Logging at every layer before rethrowing | Duplicate stack traces | Log once at a responsible boundary |
| Putting full input payloads into error messages | Can leak sensitive information | Keep only error codes, correlation IDs, and safe context |
| Catching **InterruptedException** and ignoring it | Loses cancellation/interrupt signal | Propagate or restore interrupt |
| Catching broad **Throwable** in business logic | Masks critical **Error** conditions | Catch handleable exception types |
| Treating suppressed as "unimportant errors" | Overlooks signs of unreleased resources | Diagnose and handle cleanup failures |

## 14. Error Context Preservation Checklist

When writing code that can throw exceptions, check:

- [ ] Does the new message state **which operation** failed rather than just "an error occurred"?
- [ ] If wrapping an error, does the constructor accept the original **cause**?
- [ ] If using **AutoCloseable** resources, is **try-with-resources** preferred?
- [ ] Are there no **return** statements or new exceptions in `finally` masking the primary error?
- [ ] If multiple independent errors occur, are primary and suppressed chosen deliberately?
- [ ] When diagnosing, are both **getCause()** and **getSuppressed()** checked?
- [ ] Is there one place logging the full `Throwable`, avoiding duplicate logs?
- [ ] Do external messages avoid revealing passwords, tokens, or sensitive data?
- [ ] Are **InterruptedException** and other critical errors not swallowed?
- [ ] Do tests verify cause and suppressed structure, not only message equality?

## 15. Takeaways

- **Cause** answers "why did the current exception occur?" and is accessed via **getCause()**.
- **Suppressed exceptions** preserve secondary errors sidelined when another error is chosen as primary, accessed via **getSuppressed()**.
- Use **new SomeException(message, cause)** to pass errors across application-layer boundaries without losing root causes.
- **try-with-resources** manages closing **AutoCloseable** objects automatically and keeps closing errors as suppressed exceptions.
- Multiple resources are initialized **left-to-right** and closed **right-to-left**.
- A wrapped exception does not automatically receive a copy of its cause's suppressed exceptions; they remain on the cause object.
- **initCause()** should only be used when no cause constructor exists, and it can only be set once.
- **addSuppressed()** is useful for aggregating multiple independent errors, not as a general substitute for cause.
- Never let cleanup, logging, or conversion errors erase the original stack trace.
- Logging, error responses, and failure tracking must align with each layer's responsibility boundary.

## References

- [Java SE 27 API — Throwable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html)
- [Java SE 27 API — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java Language Specification 27 — §14.20.3 try-with-resources](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.20.3)
- [Java SE 27 API — IOException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/IOException.html)
- [Java SE 27 API — Logger](https://docs.oracle.com/en/java/javase/27/docs/api/java.logging/java/util/logging/Logger.html)
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
