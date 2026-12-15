# Integrated Practice: Simulating Initialization, Processing, and Resource-Closing Failures in Java

A Java task typically has three sequential phases: **initialize/open resources → process work → close/release resources**. For example: open a file, read data, and close the stream; open a connection, execute a query, and close the connection; open a channel, send data, and close the channel. Errors can occur in **any phase**, including when the program is trying to clean up after an earlier failure.

The critical question is not simply "is `close()` called?", but also **how many resources were opened**, **in what order they are closed**, **which error is reported as the primary cause**, and **whether secondary cleanup errors are lost**.

In Java 17+ and modern Java versions, the default approach for scope-bound resources is **`try-with-resources`** combined with `AutoCloseable` or `Closeable`. This mechanism remains supported and is specified in the Java Language Specification (JLS §14.20.3). This practice **deliberately injects faults across all three phases** to observe exact JVM behavior.

## 1. Lesson Objectives

After completing this lesson, you will be able to:

1. Use `try-with-resources` to ensure **successfully initialized** resources are closed, even when processing throws an exception.
2. Explain why multiple resources **initialize left-to-right** yet **close right-to-left**.
3. Determine which resource needs closing when **initializing the second resource fails** and why the `try` body does not execute.
4. Distinguish the **primary exception** from **suppressed exceptions** when both processing and closing fail.
5. Demonstrate that if one resource's `close()` fails, the remaining resources are still **attempted to be closed**.
6. Write deterministic simulations to test multiple failure scenarios **without accessing real files, databases, or networks**.
7. Apply **ownership** rules and cleanup error handling when building real resources.

## 2. Background: Resource Lifecycle and JVM Guarantees

`AutoCloseable` is an interface with a `close()` method. Any object whose type implements `AutoCloseable` can be declared in the `try (...)` header so Java calls `close()` automatically upon leaving the scope.

Basic example:

```java
try (var input = java.nio.file.Files.newBufferedReader(path)) {
    // Read file via input.
} // Java calls input.close() automatically here.
```

This is an **illustrative snippet**, requiring a `path` variable of type `java.nio.file.Path` to integrate into a real program. When multiple resources need to be opened:

```java
try (Resource a = openA();
     Resource b = openB()) {
    use(a, b);
}
```

The code above is **Java pseudocode illustrating order**, where `Resource`, `openA`, `openB`, and `use` represent application-defined types and functions. Java's execution rules are:

- **Initialize left-to-right**: attempt to open `a` first, then `b`.
- **Enter the `try` body only after all resource declarations complete**.
- **Upon exiting the `try` body**, Java calls `close()` on successfully initialized resources in **reverse order**: `b.close()` then `a.close()`.
- **If `openB()` throws an exception**, the `try` body does not execute; Java still calls `a.close()` because `a` opened successfully. No complete `b` object was bound in the header for Java to call `b.close()`.
- **If a `close()` call throws an exception**, Java still attempts to close preceding resources.
- **If an error already exists** from initialization or processing, an error raised while closing resources is attached to the earlier error via **suppression**; the original error remains primary.
- **If the `try` body succeeds but both close calls fail**, the error from the **first** close (`B.close()` for resources A, B) becomes the primary error; the error from `A.close()` is stored as suppressed.
- A resource whose value is `null` will not have `close()` called on it; using dummy `null` resources is rarely necessary and tends to make code harder to read.
- `catch` and `finally` blocks attached to a `try-with-resources` statement run **after resource-closing attempts**.

These rules are guaranteed by the Java language, regardless of whether you run JDK 17, 21, 25, or other current versions.

### 2.1. "Attempted to close" vs. "successfully released"

`try-with-resources` **guarantees executing the `close()` calls** according to the rules above; it cannot guarantee that a network device fully closed, data flushed successfully, or a commit finished if `close()` throws an exception.

The simulated resource in this lesson sets a `closed` flag before throwing, but that is **behavior programmed into the simulation class**, not a universal guarantee of every library. In real code, `close()` authors should prioritize releasing underlying resources and updating internal state before reporting errors where possible.

## 3. Complete Simulation in Java 17+

The following program designs `DemoResource` with all three "fault injection points":

- **`failOnOpen`**: error occurs when requesting to create/open the resource;
- **`failOnWork`**: error occurs during processing;
- **`failOnClose`**: error occurs inside the `close()` method.

Each action prints an event line. Four scenarios reveal the actual order and how Java selects primary vs. suppressed errors.

Save the code verbatim as **`ResourceFailuresDemo.java`**:

```java
import java.io.IOException;

public final class ResourceFailuresDemo {

    static final class DemoResource implements AutoCloseable {
        private final String name;
        private final boolean failOnClose;
        private boolean closed;

        private DemoResource(String name, boolean failOnClose) {
            this.name = name;
            this.failOnClose = failOnClose;
        }

        // Simulates resource initialization / opening phase.
        static DemoResource open(
                String name,
                boolean failOnOpen,
                boolean failOnClose) throws IOException {

            System.out.println("open " + name);
            if (failOnOpen) {
                throw new IOException("open " + name + " failed");
            }
            return new DemoResource(name, failOnClose);
        }

        // Simulates resource usage phase.
        void process(boolean failOnWork) throws IOException {
            System.out.println("work " + name);
            if (failOnWork) {
                throw new IOException("work " + name + " failed");
            }
        }

        // Simulates resource closing phase.
        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }

            closed = true;
            System.out.println("close " + name);

            if (failOnClose) {
                throw new IOException("close " + name + " failed");
            }
        }
    }

    static void scenario(
            String label,
            boolean failOpenB,
            boolean failWork,
            boolean failCloseA,
            boolean failCloseB) {

        System.out.println("== " + label + " ==");

        // A opens before B; on close, B is attempted before A.
        try (DemoResource a =
                     DemoResource.open("A", false, failCloseA);
             DemoResource b =
                     DemoResource.open("B", failOpenB, failCloseB)) {

            a.process(failWork);
            b.process(false);
            System.out.println("body ok");

        } catch (IOException error) {
            System.out.println(
                    "primary: " + error.getMessage());

            // Close errors are not necessarily lost.
            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println(
                        "suppressed: " + suppressed.getMessage());
            }
        }
    }

    public static void main(String[] args) {
        // 1. Open, process, and close all succeed.
        scenario("success", false, false, false, false);

        // 2. B fails to open; A must still be attempted to close.
        //    A.close() is also configured to throw IOException.
        scenario("init B fails", true, false, true, false);

        // 3. Work on A fails; both close(B) and close(A) fail.
        scenario("work fails", false, true, true, true);

        // 4. Work succeeds; close(B) then close(A) both fail.
        scenario("close fails", false, false, true, true);
    }
}
```

**Compile and run:**

```bash
javac -encoding UTF-8 ResourceFailuresDemo.java
java ResourceFailuresDemo
```

The program uses only the Java standard library; no files, network, database, frameworks, or command-line arguments are needed.

### 3.1. Exact stdout output

```text
== success ==
open A
open B
work A
work B
body ok
close B
close A
== init B fails ==
open A
open B
close A
primary: open B failed
suppressed: close A failed
== work fails ==
open A
open B
work A
close B
close A
primary: work A failed
suppressed: close B failed
suppressed: close A failed
== close fails ==
open A
open B
work A
work B
body ok
close B
close A
primary: close B failed
suppressed: close A failed
```

This output is **determined by control flow and simulation flags** in the example, independent of CPU speed, GC, or network. `javac` prints nothing on successful compilation; `java` prints the lines above.

## 4. Scenario-by-Scenario Analysis

### 4.1. Scenario 1 — No Errors

```text
open A -> open B -> work A -> work B
       -> body ok -> close B -> close A
```

Here all resource declarations succeed, so the `try` body runs completely. When the `try` body finishes, Java automatically calls `close()` on B then A. Since no exception occurs, `catch` does not run.

**Key takeaway:** the closing order is **LIFO** (*last in, first out*) for initialized resources. With three resources A, B, C, the normal order is C → B → A.

### 4.2. Scenario 2 — Initialization of B Fails While A Also Fails to Close

```text
open A -> open B (throws IOException)
       -> close A (throws IOException)
       -> primary: open B failed
       -> suppressed: close A failed
```

The `try` body never starts: there is no `work A`, `work B`, or `body ok`. A was created successfully, so Java must attempt to close A. B failed during `open(...)` and never produced a valid resource `b` bound in the header, so **there is no `close B`**.

When `A.close()` also fails, Java **keeps `open B failed` as primary**; `close A failed` is suppressed. This preserves "why the task failed initially" without discarding the cleanup failure.

**Lesson on partial initialization:** `try-with-resources` only auto-closes resources successfully declared/initialized prior to the failure point. If a constructor or factory opens internal resources and throws an exception **before returning the object**, the constructor/factory code must clean up the internal resources it allocated itself. The caller's `try-with-resources` cannot close an object that was never returned.

### 4.3. Scenario 3 — Processing Fails and Both Closes Also Fail

```text
open A -> open B -> work A (throws IOException)
       -> close B (throws IOException)
       -> close A (throws IOException)
       -> primary: work A failed
       -> suppressed: close B failed
       -> suppressed: close A failed
```

This scenario shows the greatest value of `try-with-resources`:

1. `a.process(true)` throws `IOException("work A failed")`.
2. `b.process(false)` and `System.out.println("body ok")` **do not execute**.
3. Exiting `try`, Java invokes `B.close()` first even though the `try` body threw.
4. `B.close()` fails, yet **does not prevent** Java from attempting `A.close()`.
5. `A.close()` also fails.
6. The processing error **remains primary**; the two cleanup errors are retained in `getSuppressed()` in the order they occurred during closing.

If code ignores suppressed exceptions, an operator might only see "work A failed" and remain unaware that **both B and A failed to close normally**.

### 4.4. Scenario 4 — Processing Succeeds, Only Closing Fails

```text
open A -> open B -> work A -> work B -> body ok
       -> close B (throws IOException)
       -> close A (throws IOException)
       -> primary: close B failed
       -> suppressed: close A failed
```

The work completes, but closing resources fails. Since there was no earlier exception, **the first error encountered during closing** (`B.close()`) becomes primary. The error from closing A is added to suppressed.

**Important:** having printed `body ok` does not mean all I/O work definitely succeeded. For some write resources, `close()` itself may flush buffered data or report completion failures; therefore failures inside `close()` must be recorded and handled appropriately. In transactional systems, **`close()` does not replace `commit()`**; separate transaction semantics must be designed.

## 5. Pre-Run Failure Prediction Table

| Situation | Does `try` body run? | Order `close()` is attempted | Primary exception | Suppressed |
| --- | --- | --- | --- | --- |
| A, B, and work all succeed | Yes, completely | B → A | None | None |
| Opening A fails immediately | No | No header resource opened | Error opening A | None from header |
| Opening A succeeds, opening B fails | No | A | Error opening B | `A.close` error if any |
| `try` body fails, closes succeed | Yes, stops at failure point | B → A | Error in body | None |
| `try` body fails, `B.close` and `A.close` fail | Yes, stops at failure point | B → A | Error in body | `B.close`, `A.close` errors |
| `try` body succeeds, `B.close` and `A.close` fail | Yes, completely | B → A | `B.close` error | `A.close` error |
| `try` body succeeds, only `A.close` fails | Yes, completely | B → A | `A.close` error | None |

If a header resource evaluates to `null`, it is not closed. **The table assumes successfully opened resources are always non-`null`.**

## 6. Primary, Suppressed, and Cause: Three Different Concepts

In Java, a `Throwable` object can carry multiple pieces of error information:

- **Primary exception**: the exception object thrown out of `try-with-resources` and caught in `catch`.
- **Suppressed exceptions**: secondary errors raised during resource cleanup when an earlier error was already primary; retrieved via `error.getSuppressed()`.
- **Cause**: an underlying cause attached when wrapping/translating an exception, retrieved via `error.getCause()`. It represents causality, **not the same mechanism** as suppressed.

Independent example, used when a layer wants to preserve business context:

```java
try {
    // Operation that may throw IOException.
} catch (java.io.IOException cause) {
    throw new IllegalStateException(
            "Unable to complete read/write operation", cause);
}
```

This is an **illustrative snippet** inside a method with an actual body. Creating a new exception with `cause` states business context without losing the original stack trace. If the original error carried suppressed exceptions, they stay on `cause`; inspection must check cause and suppressed at the right level.

When full logging is needed, `Throwable.printStackTrace()` or a standard logging framework typically displays both **cause** and **suppressed**. For this exercise, we print `getMessage()` and `getSuppressed()` directly for easy verification. Never log only `error.getMessage()` in production while dropping the stack trace and suppressed errors.

### 6.1. Order inside `getSuppressed()`

When the `try` body already produced a primary exception and closing B then A sequentially fail, `getSuppressed()` typically contains **`B.close` first, then `A.close`**, matching the lesson's stdout. This helps deduce closing order and error origin.

Note that the suppressed array **does not replace** handling each error. Do not concatenate messages into a new exception while discarding the original `Throwable` objects, unless there is a clearly designed exception-translation strategy.

### 6.2. Why handwritten `finally` is error-prone?

The following snippet is **not the recommended way** to manage `AutoCloseable` resources:

```java
DemoResource a = DemoResource.open("A", false, false);
DemoResource b = DemoResource.open("B", false, true);
try {
    a.process(true);
} finally {
    b.close(); // If this line throws, a.close() is skipped.
    a.close();
}
```

This snippet **only illustrates a design flaw** and requires the context of `ResourceFailuresDemo` declaring `DemoResource`. It also fails to protect A if opening B fails before entering `try`. When `b.close()` throws inside `finally`, the subsequent `a.close()` call never runs; the cleanup error can even mask the original processing error.

For scoped resources, replace it with:

```java
try (DemoResource a = DemoResource.open("A", false, false);
     DemoResource b = DemoResource.open("B", false, true)) {
    a.process(true);
}
```

This is also an **illustrative snippet inside the demo class** and may need to declare or propagate `IOException` in its enclosing method signature. `try-with-resources` ensures closing attempts and records related errors per specification.

## 7. Designing `AutoCloseable` Correctly and Safely

In this lesson, `DemoResource.close()` is written deliberately:

```java
@Override
public void close() throws IOException {
    if (closed) {
        return;
    }
    closed = true;
    System.out.println("close " + name);
    if (failOnClose) {
        throw new IOException("close " + name + " failed");
    }
}
```

This is an **illustrative method** inside `DemoResource`, not a standalone runnable program. Key principles:

1. **Declare specific exceptions.** `AutoCloseable.close()` permits throwing `Exception`, but custom designs should declare a specific type such as `IOException`, or throw no checked exception if unnecessary. `java.io.Closeable` extends `AutoCloseable` and declares `close() throws IOException`.
2. **Define clear ownership.** Whoever owns the resource is responsible for closing it. Two places calling `close()` on a shared connection or wrapper stream can cause unintended behavior.
3. **Guard post-close state.** The simulation uses a `closed` flag to avoid re-execution. Under `AutoCloseable`, not every implementation is required to be idempotent; do not rely on repeated `close()` calls unless the API documentation promises it.
4. **Prioritize cleanup before throwing.** Where possible, release underlying resources and mark closed state before throwing an error. The demo code only simulates this behavior; in practice, OS-level errors may leave connection state uncertain.
5. **Do not casually throw `InterruptedException` from `close()`.** `AutoCloseable` documentation warns this can interact poorly with interrupt status when exceptions get suppressed. Design cancellation/interruption handling explicitly.
6. **Never swallow close errors with an empty catch.** When cleaning up multiple resources or performing recovery steps, preserve every error needing investigation.
7. **For dependent resources**, order declarations properly so reverse closing matches dependencies. For instance, a wrapper built over an underlying stream normally must close first; if `wrapper.close()` already owns and closes the underlying stream, avoid unintentionally registering/closing it twice.

### When a constructor fails after internal allocations

Suppose a real-world factory performs two steps:

```text
1. Open socket successfully.
2. Construct parser using socket -> throws exception.
3. Factory fails to return parser resource to caller.
```

The **caller's** `try-with-resources` has not received the parser and cannot call `parser.close()`. The factory itself must protect resources created during construction. A simple pattern (an independent stream-opening example) is:

```java
static java.io.BufferedReader openReader(
        java.nio.file.Path path) throws java.io.IOException {
    // newBufferedReader owns its own opening step;
    // the caller will own the returned BufferedReader.
    return java.nio.file.Files.newBufferedReader(path);
}
```

When a factory needs **multi-step allocations**, keep an internal `try-with-resources` scope for opened resources and transfer ownership only after initialization succeeds completely. If transferring ownership from a temporary holder to the returned object, design it so the internal scope does not close it prior to return; that pattern must be verified carefully against library contracts.

## 8. Handling Real Resources: File-Reading Example

The simulation program is the lesson's centerpiece because its output is completely deterministic. In real applications, `try-with-resources` applies directly to a reader:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadFirstLine {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("data.txt");

        try (BufferedReader reader =
                     Files.newBufferedReader(path)) {
            String firstLine = reader.readLine();
            System.out.println(firstLine);
        }
    }
}
```

**Save as `ReadFirstLine.java`** if you want to test on an existing file; the contents and path of `data.txt` are supplied by the learner, so stdout **cannot be claimed as fixed**. `Files.newBufferedReader(path)` may throw `IOException` on open; `readLine()` may throw `IOException` while reading; `close()` may also throw `IOException`. If reading fails, `try-with-resources` still attempts to close the reader, and any close error is suppressed onto the read error if both occur.

Run after preparing the file:

```bash
javac -encoding UTF-8 ReadFirstLine.java
java ReadFirstLine
```

**Data and transaction note:** do not assume `close()` implies successful flush, disk durability, or committed transaction. For file writing, networking, JDBC, and transactions, consult each API contract to determine when `flush()`, `commit()`, rollback, or safe temporary-file renaming is needed. `try-with-resources` manages resource lifecycles, **not business-level atomicity**.

## 9. Self-Guided Extension Exercises

### Exercise A — Opening A fails immediately

Modify `scenario(...)` to take an additional `failOpenA` flag and pass it to `DemoResource.open("A", ...)`.

**Prediction:** stdout for this case has only `open A`, followed by the primary line for opening A failed. Since no resource initialized successfully in the header, neither `close A` nor `close B` occurs. There are no suppressed errors from header closing.

### Exercise B — Only A.close fails

Call:

```java
scenario("close A only", false, false, true, false);
```

This is an **additional call line** inside `main` of the provided program, not a standalone file.

**Prediction:** opens A/B, processes A/B, prints `body ok`, closes B successfully, closing A throws. Primary is `close A failed` and `getSuppressed()` is empty.

### Exercise C — Only processing fails

Call:

```java
scenario("work only", false, true, false, false);
```

**Prediction:** `open A`, `open B`, `work A`; Java then closes B and A normally. Primary is `work A failed` with no suppressed errors. This demonstrates `try-with-resources` works cleanly even when cleanup succeeds.

### Exercise D — B fails to close, A closes cleanly

Call:

```java
scenario("close B only", false, false, false, true);
```

**Prediction:** processing succeeds. `close B` throws and `close A` is still called; primary is `close B failed` with no suppressed errors.

### Exercise E — Trying three resources

Add resource C to the header:

```java
try (DemoResource a = DemoResource.open("A", false, false);
     DemoResource b = DemoResource.open("B", false, true);
     DemoResource c = DemoResource.open("C", false, true)) {
    System.out.println("body ok");
}
```

This snippet is an **integration exercise**, requiring `IOException` handling in its enclosing method.

**Prediction:** opens A → B → C; after `body ok`, closes C → B → A. `close C failed` becomes primary; `close B failed` is suppressed; A still closes.

### Exercise F — Asserting correctness with tests

Beyond visually inspecting stdout, for automated testing you can:

1. Use a `List<String>` to record open/work/close events instead of printing directly.
2. Assert that in the success case the order is `open A, open B, work A, work B, body ok, close B, close A`.
3. For failure opening B, assert that **neither `work A` nor `close B`** appears in the list, while `close A` is present.
4. For failure during processing plus close failures, assert the primary exception message is `work A failed`; `getSuppressed().length == 2` containing the close errors of B then A.
5. Assert that the first resource failing to close **does not stop** the remaining resource from being attempted to close.

JUnit can be used in a real project, while the main exercise runs with **plain JDK** and needs no testing framework.

## 10. Common Programming Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Opening two resources before `try` starts | If opening the second fails, the first may leak | Put both inside the `try (...)` header |
| Chaining `close()` calls in an unprotected `finally` | First close error can skip later closes | Use `try-with-resources` |
| Inspecting only `getMessage()` of the primary exception | Loses secondary close-error details | Log stack trace and suppressed errors |
| Confusing `getCause()` with `getSuppressed()` | Misdiagnoses error relationships | Use cause for exception wrapping; suppressed for secondary cleanup errors |
| Assuming failure opening B triggers auto-close of B | B never initialized into a valid resource | Only successfully initialized resources auto-close |
| Assuming processing error halts all cleanup | Could lead to leaked resources | TWR still attempts closing all opened resources |
| Assuming `body ok` means I/O finished cleanly | `close()` can detect write/flush errors | Handle close exceptions per resource contract |
| Calling `close()` manually in `try` and letting TWR close again | Can cause unintended duplicate close | Clarify ownership; let TWR close once per scope |
| Judging success solely by zero exceptions | External systems may have separate transactions/side effects | Enforce commit, rollback, retry rules separately |
| Writing `catch (Exception ignored) {}` | Hides critical failures, hinders recovery | Handle, log, or propagate exceptions with context |

## 11. End-of-Lesson QA Checklist

Before considering resource management safe, answer for yourself:

- [ ] Does each resource have clear ownership and lifetime scope?
- [ ] Is the resource placed in `try-with-resources` as soon as the caller acquires ownership?
- [ ] Are multiple resources initialized in an order matching reverse closing?
- [ ] Have you tested initializing the second resource failing and verified the first still closes?
- [ ] When processing fails, are all opened resources attempted to close?
- [ ] Is `getSuppressed()` observed/recorded if both body and close throw?
- [ ] When processing succeeds but `close()` fails, is the cleanup error reported?
- [ ] Do factories/constructors clean up internal allocations if they fail before returning a resource?
- [ ] Does `close()` account for mid-step failures and post-failure state?
- [ ] Do you distinguish "resource closed" from "transaction committed / data durable"?
- [ ] Are exception-handling tests independent of timing, thread scheduling, or external system state?
- [ ] Have you read the current API contract of real resources rather than assuming all `close()` implementations behave identically?

## Conclusion

When simulating failures in **initialization**, **processing**, and **closing**, `try-with-resources` demonstrates three vital guarantees of modern Java: **only successfully initialized resources are auto-closed; multiple resources are attempted in reverse order; and cleanup errors do not discard the primary error, instead being preserved as suppressed exceptions**. If errors occur only during closing, the first close failure becomes primary. The most important principle when applying this to files, sockets, JDBC, or custom resources is **designing clear ownership, never ignoring close errors, and handling transaction/durability semantics through dedicated contracts**.

## Current References

- [Java Language Specification SE 25 — §14.20.3, try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3): rules for left-to-right initialization, reverse closing, initializer/body/close exceptions, and suppression.
- [AutoCloseable — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract, resource design notes, and exception types.
- [Throwable — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `addSuppressed()`, `getCause()`, and `printStackTrace()`.
- [Files — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): opening `BufferedReader` in modern file-reading applications.
