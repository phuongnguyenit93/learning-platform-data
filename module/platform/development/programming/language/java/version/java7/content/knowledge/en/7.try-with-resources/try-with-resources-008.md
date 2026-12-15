# Java 7 — try-with-resources: Body Exceptions and Closing Exceptions

## Lesson Objectives

**Try-with-resources** was introduced in Java 7 and remains the standard way to manage resources implementing `AutoCloseable` on modern JDKs. This feature does more than simply call `close()` automatically. It also clearly defines **which exception is the primary exception** and **which exceptions are recorded as suppressed exceptions** when **both processing and resource closing fail**.

The focus of this lesson is distinguishing:

- **Errors from the `try` body:** reading, writing, computing, or processing data fails while the resource is in use.
- **Errors from `close()`:** the work may have completed or failed, yet closing/flushing/releasing the resource throws another exception.
- **Primary error:** the exception that continues propagating through control flow to `catch`/the caller.
- **Suppressed error:** an additional exception occurring during cleanup that gets attached to the primary error, inspected via `Throwable.getSuppressed()`.
- **Errors during resource initialization:** declaring a second resource may fail before entering the `try` body; earlier resources opened successfully must still be closed.

After this lesson, you will be able to predict which exception reaches the caller, the order of `close()` calls, the count/order of suppressed exceptions, and compile-time checked-exception rules. The examples run standalone on **JDK 17+** using `javac --release 17`; the syntax and mechanisms presented remain valid.

## 1. Big Picture: Closing Resources Is Part of Control Flow

A resource may be a reader, stream, connection, or custom class implementing `AutoCloseable`. Typical syntax:

```java
try (SomeResource resource = acquire()) {
    process(resource);
}
```

This is **illustrative code**, in which `SomeResource`, `acquire`, and `process` must be defined in the application, not a standalone program. When control leaves `try`, Java closes the successfully initialized resources. Closing can also fail.

Think in terms of two activities:

```text
Start
  |
  v
Initialize resource
  |
  +-- fail: close previously opened resources -> propagate exception upward
  |
  v
Execute try body
  |
  +-- completes normally ----------+
  |                                |
  +-- throws body exception -------+
                                   |
                                   v
                              call close()
                                   |
                       +-----------+-----------+
                       |                       |
                   close OK               close() fails
                       |                       |
                       v                       v
            keep current result/error   pick primary/suppressed
                       |                       |
                       +-----------+-----------+
                                   |
                                   v
                           outer catch/finally
                                   |
                                   v
                                 caller
```

With try-with-resources, `close()` runs **before** the `catch`/`finally` attached to that same try-with-resources statement handles the outcome and before the calling method receives the result or exception.

**Do not misunderstand:** `getSuppressed()` does not mean Java “completely swallows” resource-closing errors. It **preserves a record of secondary exceptions** so the primary error is not lost; callers can inspect them alongside the stack trace.

## 2. Decision Table: Which Exception Becomes Primary?

With **a single resource** successfully opened:

| `try` Body | `close()` | Outcome to `catch`/Caller | `getSuppressed()` |
| --- | --- | --- | --- |
| Succeeds | Succeeds | Completes normally, can return value | No exception to inspect |
| Throws `BodyException` | Succeeds | `BodyException` is primary | Empty (if no other secondary exceptions) |
| Succeeds | Throws `CloseException` | `CloseException` is primary | Empty in this simple scenario |
| Throws `BodyException` | Throws `CloseException` | `BodyException` is primary | Contains `CloseException` |
| Initializing first resource fails | No resource created yet to close | Initialization error is primary | No close error generated for an un-opened object |

**Priority order matters greatly:** When the `try` body has already thrown exception `B`, and `close()` then throws `C`, Java preserves `B` as primary and adds `C` to `B`'s suppressed set. This is the core difference from certain manual `finally` patterns that can lose error `B`.

With **multiple resources**, they are closed in **reverse order of declaration/initialization**. If the body already failed, each additional close error is attached to the body error. If the body did not fail yet **multiple `close()` calls throw**, the error from the resource closed first is primary; subsequent close errors become suppressed.

### 2.1. Three Concepts That Must Not Be Equated

- **Primary exception:** the object currently propagating as the main reason the statement completed abnormally.
- **Cause:** accessed via `getCause()`, typically the original error attached to a *new* exception when translating/wrapping exceptions.
- **Suppressed:** accessed via `getSuppressed()`, typically a secondary error occurring during resource closing when a primary error already exists.

For example, `throw new ServiceException("failed", e)` creates a new **wrapper** with `cause=e`. Conversely, if processing throws `e` and `close()` throws `c`, try-with-resources preserves `e` as primary and attaches `c` to **`e`'s suppressed** list. Cause and suppressed serve two different relationships and do not replace each other.

## 3. Program A — `try` Body Fails, `close()` Also Fails

This is the most important case. We create a resource whose `close()` **intentionally** throws checked `IOException`. In the `try` body, we throw unchecked `IllegalStateException` to illustrate a business error. In real applications, replace the mock resource with a real resource and **do not** deliberately raise close errors outside testing.

### File `PrimarySuppressedDemo.java`

```java
import java.io.IOException;

public final class PrimarySuppressedDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            System.out.println("resource:close");
            throw new IOException("close failed");
        }
    }

    static void work() throws IOException {
        try (Resource resource = new Resource()) {
            System.out.println("body:work");
            throw new IllegalStateException("work failed");
        }
    }

    public static void main(String[] args) {
        try {
            work();
        } catch (Exception e) {
            System.out.println("primary=" + e.getClass().getSimpleName()
                    + ":" + e.getMessage());
            System.out.println("suppressedCount=" + e.getSuppressed().length);
            for (Throwable extra : e.getSuppressed()) {
                System.out.println("suppressed=" + extra.getClass().getSimpleName()
                        + ":" + extra.getMessage());
            }
        }
    }
}
```

Run in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 PrimarySuppressedDemo.java
java PrimarySuppressedDemo
```

**Exact output:**

```text
body:work
resource:close
primary=IllegalStateException:work failed
suppressedCount=1
suppressed=IOException:close failed
```

### 3.1. Step-by-Step Execution Analysis

1. `new Resource()` initializes successfully. No exception yet.
2. The `try` body prints `body:work`, then throws `IllegalStateException("work failed")`.
3. Java begins closing the resource, calls `Resource.close()`, prints `resource:close`, and then `close()` throws `IOException("close failed")`.
4. The error in the `try` body **remains primary**: `IllegalStateException("work failed")`.
5. The `IOException` from `close()` is attached to the primary's `getSuppressed()`, without replacing the primary in this case.
6. `main` catches the primary exception in `catch (Exception e)` and prints its type, message, and suppressed list.
7. No normal statements after `throw new IllegalStateException(...)` in the `try` body execute.

Diagram:

```text
body: IllegalStateException("work failed")
  |
  |  close() -> IOException("close failed")
  |              |
  |              +-- addSuppressed(...) onto body error
  v
caller catches IllegalStateException
  +-- getSuppressed()[0] == IOException("close failed")
```

**Design note:** `catch (Exception e)` in the demo program is solely to **observe both checked and unchecked errors**. In real applications, pick narrower exception types and handling boundaries; do not catch overly broadly and treat all errors alike.

### 3.2. Why Does `work()` Declare `throws IOException` Even Though This Path Throws `IllegalStateException`?

`Resource.close()` declares `throws IOException`. Under Java's checked-exception analysis, there exists an execution path where the `try` body completes normally and `close()` throws `IOException`. Thus `work()` must **catch or declare** the checked `IOException`, even when the current demo run always throws an unchecked exception from the body.

The `throws` condition is part of the **compile-time contract**, not a conclusion drawn from a single runtime output. The same signature may have multiple execution paths, and the compiler must account for checked exceptions that could escape the entire statement.

## 4. Program B — Processing Succeeds, Closing Fails

In this situation, the work computed a result, yet the closing operation failed to complete. When there is no prior error, the exception from `close()` becomes **primary**, not suppressed.

In particular, a `return` statement inside the `try` body **does not guarantee the caller received the value**, because `close()` must still run before the method actually completes with that value.

### File `CloseOnlyDemo.java`

```java
import java.io.IOException;

public final class CloseOnlyDemo {
    static final class Resource implements AutoCloseable {
        private final boolean fail;

        Resource(boolean fail) {
            this.fail = fail;
        }

        @Override
        public void close() throws IOException {
            System.out.println(fail ? "close:fail" : "close:ok");
            if (fail) {
                throw new IOException("close failed");
            }
        }
    }

    static String work(boolean failClose) throws IOException {
        try (Resource resource = new Resource(failClose)) {
            System.out.println("body:success");
            return "READY";
        }
    }

    public static void main(String[] args) {
        for (boolean failClose : new boolean[]{false, true}) {
            System.out.println(failClose ? "case:close-fail" : "case:ok");
            try {
                System.out.println("caller:value=" + work(failClose));
            } catch (IOException e) {
                System.out.println("caller:primary=" + e.getClass().getSimpleName()
                        + ":" + e.getMessage());
                System.out.println("caller:suppressed=" + e.getSuppressed().length);
            }
        }
    }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 CloseOnlyDemo.java
java CloseOnlyDemo
```

Output:

```text
case:ok
body:success
close:ok
caller:value=READY
case:close-fail
body:success
close:fail
caller:primary=IOException:close failed
caller:suppressed=0
```

### 4.1. Why Is `caller:value=READY` Absent in the Close-Fail Case?

- Java evaluates `return "READY"` and prepares to exit the `try` body.
- Before the value is delivered to the caller, try-with-resources calls `close()`.
- `close()` throws `IOException`; the `work` method **completes abnormally** instead of returning `READY`.
- Because no other error was propagating at that moment, `IOException` itself is primary and `getSuppressed()` is empty.

Do not equate `body:success` with **the entire operation succeeding**. For some resources, `close()` may flush/commit buffered data or perform an important finalization step; failing there can invalidate the result even if the body printed “success”.

However, **not every resource flushes/commits on close**. Exact behavior must be read from the contract of the implementation in use; do not assume a close failure always corrupts data or never matters. This is why callers need a deliberate policy for close failures.

### 4.2. When Is Returning a Result Before Closing Dangerous?

If a method returns an `InputStream` that was just created **and immediately closed in try-with-resources**, the caller receives an already-closed stream. Conversely, if you want the caller to use the stream after returning, the caller should normally be the owner responsible for closing the stream; the method should not close it before handing it over.

This lesson does not advocate transferring resource ownership arbitrarily. It emphasizes that **resource ownership** must be explicit: who opens, who closes, which objects remain usable after return, and whether closing can throw exceptions.

## 5. Program C — Multiple Resources: Reverse Close Order and Suppressed Order

When declaring multiple resources:

```java
try (Resource first = new Resource("first");
        Resource second = new Resource("second")) {
    // Processing body.
}
```

This is an illustrative syntax snippet inside a method with an appropriate `Resource` class. Java initializes **from left to right**: `first`, then `second`. Upon leaving `try`, Java closes **from right to left**: `second.close()`, then `first.close()`.

This matters when resources have dependency relationships (for example, a wrapper around an underlying stream). Closing order is part of the language semantics and declarations should not be arbitrarily reordered.

### File `MultiResourceDemo.java`

```java
import java.io.IOException;

public final class MultiResourceDemo {
    static final class Resource implements AutoCloseable {
        private final String name;

        Resource(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close " + name + " failed");
        }
    }

    static void work(boolean failBody) throws IOException {
        try (Resource first = new Resource("first");
                Resource second = new Resource("second")) {
            System.out.println(failBody ? "body:fail" : "body:ok");
            if (failBody) {
                throw new IllegalArgumentException("body failed");
            }
        }
    }

    public static void main(String[] args) {
        for (boolean failBody : new boolean[]{true, false}) {
            System.out.println(failBody ? "case:body-fail" : "case:close-only");
            try {
                work(failBody);
            } catch (Exception e) {
                System.out.println("primary=" + e.getClass().getSimpleName()
                        + ":" + e.getMessage());
                for (Throwable suppressed : e.getSuppressed()) {
                    System.out.println("suppressed="
                            + suppressed.getClass().getSimpleName()
                            + ":" + suppressed.getMessage());
                }
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MultiResourceDemo.java
java MultiResourceDemo
```

Exact output:

```text
case:body-fail
open:first
open:second
body:fail
close:second
close:first
primary=IllegalArgumentException:body failed
suppressed=IOException:close second failed
suppressed=IOException:close first failed
case:close-only
open:first
open:second
body:ok
close:second
close:first
primary=IOException:close second failed
suppressed=IOException:close first failed
```

### 5.1. First Case: Body Fails and Both Closes Fail

- `first` and `second` are created in declaration order.
- The body throws `IllegalArgumentException("body failed")`.
- `second.close()` runs first, throwing `IOException("close second failed")`; this exception is suppressed onto the body error.
- `first.close()` runs next, throwing `IOException("close first failed")`; this exception is also suppressed onto the body error.
- The caller receives `IllegalArgumentException("body failed")` as primary with **two suppressed exceptions**, in the order added: `second` then `first`.

Here, the “two close errors” do not lose the body error. You should not print only `e.getMessage()` and conclude you have seen the entire failure story; the suppressed list provides critical additional evidence.

### 5.2. Second Case: Body Succeeds, Both Closes Fail

- The body prints `body:ok` and finishes normally.
- `second.close()` runs **first** in the close sequence and throws `IOException("close second failed")`. Since there was no prior error, this exception becomes **primary**.
- Java still attempts to call `first.close()`. The exception from `first` becomes **suppressed** onto `second`'s primary.
- The caller receives `IOException("close second failed")` and one suppressed `IOException("close first failed")`.

Java never skips closing `first` just because `second.close()` threw an error. Try-with-resources still enforces the rule of closing all successfully initialized resources.

### 5.3. Reasoning Rule for N Resources

With `r1, r2, ..., rN`, the close order is `rN, ..., r2, r1`. If the body already threw an error, the body error is primary; additional `close()` errors along the closing path are attached to the primary. If the body completed normally, **the first close error occurring in the close execution order** is primary; subsequent close errors are suppressed onto that primary.

Therefore, the claim “the error of the first-declared resource is always primary” is **false**. You must trace the **actual execution path**, not rely on declaration position while ignoring close order.

## 6. Program D — Second Resource Fails to Initialize

An exception can happen **before execution enters the `try` body**: the constructor/factory creating the second resource can fail. Java still closes earlier declared resources **that initialized successfully**.

### File `InitFailureDemo.java`

```java
import java.io.IOException;

public final class InitFailureDemo {
    static final class Resource implements AutoCloseable {
        private final String name;

        Resource(String name, boolean failOpen) throws IOException {
            this.name = name;
            System.out.println("open:" + name);
            if (failOpen) {
                throw new IOException("open " + name + " failed");
            }
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close " + name + " failed");
        }
    }

    static void work() throws IOException {
        try (Resource first = new Resource("first", false);
                Resource second = new Resource("second", true)) {
            System.out.println("body:unreachable");
        }
    }

    public static void main(String[] args) {
        try {
            work();
        } catch (IOException e) {
            System.out.println("primary=" + e.getClass().getSimpleName()
                    + ":" + e.getMessage());
            for (Throwable extra : e.getSuppressed()) {
                System.out.println("suppressed="
                        + extra.getClass().getSimpleName()
                        + ":" + extra.getMessage());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InitFailureDemo.java
java InitFailureDemo
```

Output:

```text
open:first
open:second
close:first
primary=IOException:open second failed
suppressed=IOException:close first failed
```

### 6.1. What Happened?

1. `first`'s constructor completed, so `first` is a valid resource that must be closed.
2. `second`'s constructor printed `open:second` and then threw `IOException("open second failed")`. There is no successfully initialized `second` for try-with-resources to call `close()` on.
3. The `try` body never starts, so `body:unreachable` is not printed.
4. Java closes `first`. That close throws `IOException("close first failed")`.
5. The initialization exception of `second` remains **primary**, while `first`'s close error is recorded as **suppressed**.

This is a case worth testing when an operation initializes a chain of resources, such as file + decoder + database stream. Never assume that because execution never entered the `try` body, nothing needs cleanup.

**Boundary of responsibility:** If `second`'s constructor/factory allocated internal resources and then threw an exception **before returning a valid object**, try-with-resources cannot call `close()` on an object that was never successfully constructed. The constructor/factory itself must manage internal resources acquired during a failed initialization.

## 7. `try-with-resources` Compared to Manual `try/finally`

Before `try-with-resources`, `close()` had to be called manually inside `finally`. Manual code very easily loses important exceptions:

```java
try {
    throw new IllegalStateException("work failed");
} finally {
    throw new java.io.IOException("close failed");
}
```

This is **illustrative code with an intentionally bad handling policy**, not a standalone class. When `finally` throws `IOException` itself, it can replace the `IllegalStateException` that was propagating. The body error is hidden unless extra code preserves it.

With try-with-resources, Java defines primary/suppressed rules to avoid losing body errors when resource closing fails:

```java
try (Resource resource = acquire()) {
    doWork(resource);
}
```

This snippet does not compile standalone because `Resource`, `acquire`, and `doWork` need definitions, yet it depicts the mechanism used. In real code, **prefer `try-with-resources`** when you own a resource implementing `AutoCloseable` and want to close it within a defined scope.

**Note:** `finally` has not been removed from Java and remains useful for non-resource cleanup or corresponding control logic. The point here is **avoiding manual `close()` calls that alter exception paths**, not claiming every `finally` is wrong.

### 7.1. Where Do `catch` and `finally` Fit Relative to `close()`?

```java
try (Resource resource = acquire()) {
    doWork(resource);
} catch (IOException e) {
    handleIo(e);
} finally {
    afterAttempt();
}
```

This is an illustrative snippet requiring application-defined functions/classes, not a standalone program. In this structure:

1. The `try` body runs or fails.
2. Java calls `close()` on validly opened resources.
3. Afterward, the `catch` handler of that try-with-resources statement (if present and matching) receives **the primary exception after closing**; it can inspect `getSuppressed()`.
4. `finally` attached to the statement also executes per control-flow rules.
5. The caller receives the result or any exception that continues propagating.

Do not assume `catch` runs *before resources are closed*. That leads to inaccurate debugging: `catch` already receives an exception with the suppressed list fully populated.

### 7.2. Should You Call `close()` Again in `finally`?

Do not call `close()` a second time out of forgetting that try-with-resources **already closed** the resource. Not all `AutoCloseable` implementations guarantee that repeated `close()` calls have the same effect. Duplicate closing can throw errors, pollute logs, or violate the resource's contract.

Do not confuse “a closeable resource” with “every object must close immediately when leaving a method”. Clarify **ownership and lifetime** before placing a resource in a try-with-resources header.

## 8. Checked Exceptions and the `AutoCloseable.close()` Contract

A common scenario: the `try` body throws no checked exceptions, yet `close()` can throw one. The compiler still treats the closing call as a **source of checked exceptions**.

```java
static final class Resource implements AutoCloseable {
    @Override
    public void close() throws java.io.IOException {
        throw new java.io.IOException("close failed");
    }
}
```

The snippet above is an **illustrative nested class** that can be placed inside another Java class. If you write a method:

```java
static void work() {
    try (Resource resource = new Resource()) {
        System.out.println("body ok");
    }
}
```

that is an **example intentionally missing exception handling**, which will not compile because `Resource.close()` declares checked `IOException` while `work()` neither catches nor declares `throws IOException`.

Two valid approaches if the API contract permits:

```java
// Approach A: let the checked exception propagate to the caller.
static void work() throws java.io.IOException {
    try (Resource resource = new Resource()) {
        System.out.println("body ok");
    }
}
```

```java
// Approach B: handle it at the current boundary.
static void work() {
    try (Resource resource = new Resource()) {
        System.out.println("body ok");
    } catch (java.io.IOException e) {
        System.out.println("close or body failed: " + e.getMessage());
    }
}
```

These snippets are **illustrative methods placed in a class with `Resource` above**; they are two alternatives, not two `work()` methods with the same signature in one class.

- `AutoCloseable.close()` in the base interface declares `throws Exception`. Many concrete classes narrow the checked exception type; for instance, `java.io.Closeable.close()` declares `throws IOException`.
- The compiler checks the **static type and `close()` signature** of the resource when checking checked exceptions.
- A method does not become valid merely because an actual runtime execution does not make `close()` fail.
- When there are two resources with different checked exceptions, the `throws` signature or `catch` strategy must account for **all closing paths**, alongside exceptions from the body and initialization.
- If code translates the exception into a domain exception, do not hide an inappropriate close failure; the wrapper should preserve the primary as its cause, and suppressed exceptions remain on that primary.

### 8.1. Three Negative Compile Tests Worth Trying

Create separate minimal files to observe compiler rejections:

1. **Omit `throws IOException`** when `close()` can throw checked `IOException` and there is no matching catch — `javac` reports an unreported exception.
2. **Use a `String` as a resource**: `try (String s = "x") { ... }` — invalid because `String` does not implement `AutoCloseable`.
3. **Catch only `IllegalStateException`** while `close()` can throw checked `IOException` — insufficient to handle the checked failure of `close()`.

You can save the following minimal standalone example as `BadCloseContract.java`:

```java
import java.io.IOException;

public final class BadCloseContract {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close failed");
        }
    }

    static void run() {
        try (Resource resource = new Resource()) {
            System.out.println("body done");
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BadCloseContract.java
```

**Expected:** the compiler fails; `run()` neither catches nor declares `IOException` from `close()`. This is an **intentionally invalid test**, not production code. Fix it by declaring `static void run() throws IOException` or catching/translating per actual policy.

## 9. How to Diagnose: Inspect Primary, Cause, and Suppressed in the Right Order

To debug a resource-related failure, you can safely inspect information at a boundary:

```java
static void report(Throwable failure) {
    System.out.println("primary=" + failure.getClass().getSimpleName());
    System.out.println("message=" + failure.getMessage());

    if (failure.getCause() != null) {
        System.out.println("cause=" + failure.getCause().getClass().getSimpleName());
    }

    for (Throwable extra : failure.getSuppressed()) {
        System.out.println("suppressed=" + extra.getClass().getSimpleName()
                + ":" + extra.getMessage());
    }
}
```

This is an **illustrative method** to put inside a Java class, not a standalone program. The snippet above only prints brief details for learning. Real systems should use controlled logging/tracing consistent with data-protection rules and avoid logging the same error redundantly across layers.

### 9.1. In What Order Should You Inspect?

1. **Primary exception type** (`getClass()`): is it a processing error or a closing error?
2. **Message and stack trace** of the primary: did the failure occur in the body, constructor, or close?
3. **Cause chain** (`getCause()`): is the primary a domain wrapper around another error?
4. **Suppressed exceptions** (`getSuppressed()`): did closing resources or extra cleanup steps fail? In what order?
5. **Operation status**: did the body complete normally yet close failed? Did any side effects occur before the exception reached the caller?
6. **API contract**: does the caller need to retry, report an input error, roll back, or transition state?
7. **Logging boundary**: avoid redundantly logging the same primary/cause/suppressed across multiple layers.

When using a logger method or `Throwable.printStackTrace()`, Java normally shows suppressed information in the stack trace. However, a custom log system that records only `e.getMessage()` may omit them; if operations require diagnosis, verify the logger actually captures the full exception structure.

### 9.2. What Happens When Wrapping the Primary?

Example:

```java
catch (java.io.IOException e) {
    throw new IllegalStateException("cannot finish operation", e);
}
```

This is an illustrative snippet placed after a `try` and needs appropriate context. If `e` is a primary exception carrying suppressed exceptions from closing resources, the new wrapper has `cause=e`. The caller must examine both the **wrapper cause chain** and `e.getSuppressed()`; do not assume suppressed exceptions automatically move onto the wrapper's suppressed array.

Do not actively strip cause/suppressed just for a shorter message. Nor should you return full stack traces directly to public APIs, as that can leak paths or system structure.

## 10. Practical Scenarios and Decision Making

### 10.1. Reading Files with `Files.newBufferedReader`

When reading a file, modern pattern:

```java
try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
    String firstLine = reader.readLine();
    process(firstLine);
}
```

This is **illustrative code** requiring a `path` variable of type `Path` and a defined `process` function. The `BufferedReader` resource is closed automatically after the `try` body ends, even if `readLine()` or `process()` throws an error. If an I/O error occurs during closing, it is handled according to try-with-resources primary/suppressed rules.

The caller contract should be clear: if the body fails parsing data and closing also fails, does the caller need both pieces of information? In most cases, keep the parse/body error as primary while not losing the close failure for diagnostics.

### 10.2. Writing Files or Buffered Data

With buffered resources, `close()` can involve flushing data, so a failed `close()` can be a major failure. When the body has “finished writing” yet close fails, do not automatically consider the transaction successful. Exact semantics, however, depend on the implementation, filesystem, or protocol. Test with real resources/adapters and write-guarantee contracts.

### 10.3. Connections or Transactions

Do not equate `close()` with `commit()`. Many transaction-managing APIs have separate commit/rollback rules. Use try-with-resources to manage the resource lifecycle, while commit/rollback decisions must follow the transaction API's contract. An exception from close does not automatically confirm data was rolled back; a consistent data-layer policy is required.

### 10.4. Resources Owned by the Caller

If a method receives a stream opened by the caller and the caller still needs to use it after the call, do not arbitrarily put that stream into the callee's try-with-resources and close it before returning control. Clarify who owns it and who is responsible for closing. This lesson focuses on **exceptions arising when closing resources owned by the `try` block**.

## 11. Common Mistakes

### 11.1. Printing Only the Primary Exception, Ignoring Suppressed

```java
catch (Exception e) {
    System.out.println(e.getMessage());
}
```

When both body and close fail, the line above shows only the primary message. The close error remains in `getSuppressed()` yet goes unreported. For complete diagnostics, use logging with stack traces or inspect the suppressed list.

### 11.2. Assuming `close()` Errors Are Always Suppressed

False. If the body succeeds and `close()` fails, **the close error is primary**. If multiple closes fail while the body succeeds, **the first close error occurring when closing in reverse order** is primary and later errors can become suppressed. Consult the decision table rather than applying one blanket rule to all cases.

### 11.3. Assuming Body Errors Make Java Skip Closing

False. Try-with-resources still closes successfully initialized resources even when the body throws an error. That is a primary benefit of the mechanism. With multiple resources, they are closed in reverse order.

### 11.4. Forgetting the Case Where the Second Constructor Fails

The body not running does not mean cleanup is unnecessary. The first resource already opened is still closed. At the same time, a resource whose constructor fails before returning **is not considered successfully initialized** for try-with-resources to call `close()` automatically.

### 11.5. Catching Broadly and Returning Fake Success

```java
catch (Exception e) {
    return "SUCCESS";
}
```

If body or close fails under an important contract, returning success can mask unwritten data or incomplete resources. Treat failures as recoverable only when business rules allow and verification is in place.

### 11.6. Closing the Resource Manually Again

Putting a resource in try-with-resources and calling `close()` again from `finally` is not a “safer” measure. Idempotence of `close` depends on the implementation; duplicate closing can generate extra exceptions or ambiguous state.

### 11.7. Conflating Cause and Suppressed

`getCause()` represents a causal relationship, usually from wrapping; `getSuppressed()` represents secondary exceptions retained alongside a primary. An exception can have both a cause and suppressed exceptions. Never inspect only one and assume you have seen everything.

### 11.8. Ignoring Checked Exceptions from `close()`

`AutoCloseable.close()` or its implementations can declare checked exceptions. When `try`/`close` can let that error escape, the method must **catch or declare** it. A method whose body is just `println` can still require `throws IOException` if `close()` declares that type.

### 11.9. Assuming Suppressed Exceptions Guarantee Cleanup Succeeded

Seeing a suppressed exception means at least one cleanup step **failed**. Java continuing to call `close()` on other resources does not mean every resource was cleanly released. Check each resource's actual contract, monitor it, and have an operational plan.

### 11.10. Over-Logging or Exposing Sensitive Data

Do not log messages/stack traces at every layer, and do not dump raw error details to end users. Choose a boundary responsible for observing an incident, retaining primary/cause/suppressed evidence for diagnostics under security policy.

## 12. Reusable Test Matrix

The lesson's four programs use mock resources with deterministic outputs. Verify with `javac --release 17` and observe against the following matrix:

| Program / Path | Processing Body | Resource Closing | Primary | Suppressed |
| --- | --- | --- | --- | --- |
| `PrimarySuppressedDemo` | `IllegalStateException("work failed")` | `IOException("close failed")` | `IllegalStateException` | One `IOException` |
| `CloseOnlyDemo` / `case:ok` | `return "READY"` | Closes cleanly | None | Not applicable |
| `CloseOnlyDemo` / `case:close-fail` | `return "READY"` prepared | Close throws `IOException` | `IOException` | Empty |
| `MultiResourceDemo` / `body-fail` | `IllegalArgumentException("body failed")` | `second` then `first` both fail | `IllegalArgumentException` | Two `IOException`s in order `second`, `first` |
| `MultiResourceDemo` / `close-only` | Normal | `second` then `first` both fail | `IOException("close second failed")` | `IOException("close first failed")` |
| `InitFailureDemo` | Does not run | Only `first` closed and close fails | `IOException("open second failed")` | `IOException("close first failed")` |

### 12.1. Test Checklist When Adding to a Codebase

- [ ] Test path where body succeeds and close succeeds.
- [ ] Test body failure with close succeeding.
- [ ] Test body succeeding yet close failing.
- [ ] Test simultaneous body failure and close failure, asserting exact primary and suppressed.
- [ ] With multiple resources: verify open order, close order, and suppressed order.
- [ ] Test later resource initialization failing after an earlier resource opened.
- [ ] Check `throws`/checked-exception signatures of constructors, body, and `close()`.
- [ ] Verify return values are not delivered to callers if close forces the method to complete abnormally.
- [ ] Verify response/rollback/logging conforms to contract when close errors occur.
- [ ] For stateful resources or real side effects: test with real implementations or test doubles matching the contract.

### 12.2. Practice Exercises

**Exercise 1 — Predict output:** In `PrimarySuppressedDemo`, make the `try` body finish normally while keeping `close()` failing. What will the primary exception type and `getSuppressed()` length be? Compare with `CloseOnlyDemo`.

**Exercise 2 — Reverse resource order:** In `MultiResourceDemo`, swap `first` and `second` in the declaration (keeping their names and construction). How do the printed `close:...` order and suppressed order change? Keep body logic unchanged when comparing.

**Exercise 3 — Remove body error:** With `MultiResourceDemo`, use `failBody=false`. Why is `IOException("close second failed")` primary while `first`'s close error is suppressed?

**Exercise 4 — Initialization failure:** Modify `InitFailureDemo` so `first`'s constructor fails immediately. Predict whether `close:first` is printed. Distinguish cleanup performed by try-with-resources from internal cleanup that a constructor must manage itself.

**Exercise 5 — Compile-time contract:** Create `BadCloseContract.java` and observe the compiler error. Fix it in two ways: `throws IOException` or `catch IOException`. When do you choose each based on caller contract?

**Exercise 6 — Cause and suppressed:** Catch `IOException` from close and create a wrapper `new IllegalStateException("failed", e)`. Verify `wrapper.getCause() == e` and `e.getSuppressed()`. Should you expect `wrapper.getSuppressed()` to automatically contain `e`'s list?

**Exercise 7 — Flow audit:** Design a file reader that can throw both parsing errors and closing errors. Identify which error is primary, which is suppressed, what information the API reports, and which layer is responsible for logging.

## Official Reference Documentation (Still Current)

- [Java Language Specification 17 — `14.20.3 Try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization, closing, ordering, and suppressed exception semantics.
- [Java Language Specification 17 — `14.20 Try Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): interaction with `catch` and `finally`, abrupt completion.
- [Java SE 17 — `AutoCloseable` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract.
- [Java SE 17 — `Throwable` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `addSuppressed()`, `getCause()`.
- [Java SE 17 — `Closeable` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Closeable.html): `AutoCloseable` subtype with the I/O group's close signature.

**Remember:** When both the body and `close()` fail, try-with-resources normally keeps **the body error as primary** and attaches **close errors to suppressed**. When the body is normal, **the close error becomes primary**. With multiple resources, closing goes **right to left**; on initialization failure, previously opened resources are still closed. To handle errors properly, inspect the **actual execution path, checked-exception signatures, primary, cause, and suppressed**, not just the first log line.