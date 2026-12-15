# Reading Retained Exceptions with `getSuppressed()` in Java `try-with-resources`

## 1. Why Is `getSuppressed()` Needed?

When working with files, I/O streams, connections, or objects with `close()`, **two errors can happen in a single resource usage**:

1. The `try` body encounters an error while performing its work.
2. The resource then encounters another error when Java automatically calls `close()` to clean up.

If only one exception can propagate outward, how do we **avoid losing the remaining failure details**? Since Java 7, `try-with-resources` integrates a *suppressed exceptions* mechanism: it retains one exception as the **primary** exception and attaches subsequent errors to its **suppressed** list. Developers read that list via **`Throwable.getSuppressed()`**.

This mechanism **retains its full value in modern Java**. The `getSuppressed()` method is not exclusive to `Exception` or `IOException`; it is declared on `java.lang.Throwable`, so it is also present on subclasses like `RuntimeException` and `Error`.

### Lesson Objectives

- Recognize **primary** exceptions, **suppressed** exceptions, and the circumstances under which Java creates the relationship between them.
- Call `getSuppressed()`, iterate over the `Throwable[]` array, and inspect each item's error type, message, and stack trace properly.
- Predict which exception becomes primary when **the `try` body fails**, when **only `close()` fails**, when there are **multiple resources**, or when **resource initialization fails**.
- Distinguish **`getSuppressed()`** from **`getCause()`**; they describe two different relationships and can appear simultaneously.
- Know how to safely handle an **empty list**, **disabled suppression**, or logging/testing requirements.
- Apply **Java 17+ examples that compile and run standalone**; deterministic stdout is separated from compiler/JVM messages that vary by environment.

**Version milestone:** `try-with-resources`, `getSuppressed()`, and `addSuppressed()` appeared in **Java 7** and continue to be specified by [JLS Java SE 26 §14.20.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3) and [Java SE 26 `Throwable` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html). This lesson uses Java 17+-compatible examples to demonstrate current rules, without teaching manual resource management as a default option.

## 2. Primary and Suppressed in `try-with-resources`

Illustrative structure:

~~~java
try (Resource resource = openResource()) {
    doWork(resource);
} catch (Exception ex) {
    System.err.println("Primary: " + ex);
    for (Throwable suppressed : ex.getSuppressed()) {
        System.err.println("Suppressed: " + suppressed);
    }
}
~~~

This is an **illustrative snippet**, assuming `Resource`, `openResource()`, and `doWork(...)` are declared by the application. The code demonstrates **reading suppressed exceptions right at the handler**, not a standalone program.

Basic execution flow:

1. Java initializes the resource inside `try (...)`.
2. The `try` body uses the resource.
3. On exit, Java automatically calls `close()` on successfully initialized resources.
4. If the `try` body throws error **A** and `close()` throws error **B**, error **A** is normally **primary** and propagates outward; error **B** is added via a mechanism equivalent to `A.addSuppressed(B)`.
5. In the enclosing `catch` branch, `ex` refers to the primary exception. `ex.getSuppressed()` returns the exceptions recorded as suppressed on **that exact `ex` object**.

**Not every caught exception has suppressed exceptions.** If there was no second error, if all `close()` calls succeeded, or if suppression was disabled on the primary exception, the returned list may be empty.

### 2.1. Do Not Equate Primary Error with “Most Severe” Error

The term **primary** here refers to **exception propagation priority**, not a severity ranking of failures. If the `try` body fails while reading data and closing the file also fails, primary is normally the read error; suppressed records the close error.

Closing errors may require independent investigation, especially when involving **flushing, commit/rollback, sending data, releasing locks, closing transactions, or resource state** per the API contract. Do not delete, swallow, or dismiss them as “unimportant” merely because they are suppressed.

### 2.2. One Situation, Two Error Sites

~~~text
try (resource) {
    work();             // IOException("work failure")
}
resource.close();       // IOException("close failure") - called automatically

When reaching catch:
  primary   = IOException("work failure")
  suppressed[0] = IOException("close failure")
~~~

This is a **flow diagram**, not Java source code; the `resource.close()` line symbolizes the automatic closing step, **requiring no manual `close()` call from the author**.

## 3. Java 17+ Program: Reading `getSuppressed()` for the First Time

Create the file `SuppressedBasicsDemo.java`:

~~~java
import java.io.IOException;

public class SuppressedBasicsDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close failure");
        }
    }

    public static void main(String[] args) {
        try (Resource r = new Resource()) {
            throw new IOException("work failure");
        } catch (IOException ex) {
            System.out.println("primary=" + ex.getMessage());
            System.out.println("suppressedCount=" + ex.getSuppressed().length);
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed=" + other.getMessage());
            }
            System.out.println("cause=" + ex.getCause());
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 SuppressedBasicsDemo.java
java SuppressedBasicsDemo
~~~

**Exact** stdout:

~~~text
primary=work failure
suppressedCount=1
suppressed=close failure
cause=null
~~~

Analysis:

- `Resource implements AutoCloseable`. Java recognizes this as a valid resource to manage.
- The `try` body throws `IOException("work failure")`. This is the primary exception.
- During closing, `close()` throws `IOException("close failure")`. Java **does not replace** the work error with the close error; instead, it stores the close error in the primary error's suppressed list.
- `ex.getSuppressed().length` equals `1`; the `for (Throwable other : ...)` loop prints the close error message.
- `ex.getCause()` is `null`, because the program **did not set a cause** for `IOException("work failure")`. The presence of a suppressed exception **does not automatically create a cause relationship**.
- The exception is caught after Java has attempted the closing step. That is why the suppressed list can be read **directly inside `catch`** of the same `try-with-resources`.

In real applications, `close()` should not throw errors intentionally; this example generates two exceptions deliberately to reveal the mechanism clearly and produce repeatable stdout.

## 4. Exact Contract of `Throwable.getSuppressed()`

API signature:

~~~java
public final synchronized Throwable[] getSuppressed()
~~~

This is an **API-level signature description**: in practice, `getSuppressed()` is a `final` method on `Throwable`; the `synchronized` keyword and implementation details are not something callers should rely on. Typical usage is simply:

~~~java
Throwable[] suppressed = ex.getSuppressed();
~~~

The line above is an **illustrative snippet** with `ex` of type `Throwable` or a subclass. Per the current API, remember:

| Property | Practical Meaning |
| --- | --- |
| Return type | `Throwable[]`, **not** `Exception[]`, `List<Exception>`, or a message string |
| When there are no suppressed exceptions | Returns an array of **length 0**, never `null` |
| When suppression is disabled | Also returns an array of length 0, even if `addSuppressed()` was attempted |
| Elements | `Throwable` objects; each has its own type, message, stack trace, and potentially its own `getCause()`/suppressed |
| Returned array mutability | Modifying elements in the returned array **does not alter** the exception's internal suppressed list; subsequent calls are unaffected by those edits |
| Concurrency | The method is specified as thread-safe when called from multiple threads; however, that does not turn arbitrary exception updates/traversals into an application synchronization mechanism |
| Source of suppressed exceptions | Commonly added automatically by Java in `try-with-resources`; application or framework code **can also call `addSuppressed()` directly** to retain independent errors |

### 4.1. Safe Reading Pattern

~~~java
Throwable[] others = ex.getSuppressed();
if (others.length == 0) {
    System.out.println("No suppressed exception");
} else {
    for (Throwable other : others) {
        System.out.println(other.getClass().getName()
                + ": " + other.getMessage());
    }
}
~~~

This is a snippet inside a method with variable `ex` of type `Throwable`; not a standalone program.

**Do not** blindly write `ex.getSuppressed()[0]` without checking the length first: if the array is empty, the code throws `ArrayIndexOutOfBoundsException`, obscuring the original issue. Do not rely solely on `getMessage()` to identify the nature of an error: messages can be `null`, duplicated, or changed across libraries/versions. Inspect the **exception type and stack trace** for accurate investigation.

### 4.2. Do Not Mutate the Array to “Clear Errors”

The array returned by `getSuppressed()` is read data. Example:

~~~java
Throwable[] snapshot = ex.getSuppressed();
if (snapshot.length > 0) {
    snapshot[0] = new IllegalStateException("local replacement");
}
~~~

This is an illustrative snippet. Modifying `snapshot[0]` **does not replace** the actual suppressed exception stored inside `ex`. If you need to store inspection results, build a separate report structure rather than trying to sanitize an exception by editing the array.

## 5. Multiple Resources: Suppressed Order Normally Follows Reverse Close Order

Given:

~~~java
try (Resource left = openLeft(); Resource right = openRight()) {
    doWork();
}
~~~

This is an illustrative snippet with undeclared custom methods/classes. Java initializes **left → right**, then closes **right → left**. If the `try` body already threw an exception, errors from subsequent `close()` calls are recorded in that exception's suppressed list as they arise.

Create the file `MultiSuppressedDemo.java`:

~~~java
import java.io.IOException;

public class MultiSuppressedDemo {
    static final class Named implements AutoCloseable {
        final String name;

        Named(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close failed:" + name);
        }
    }

    public static void main(String[] args) {
        try (Named left = new Named("left");
             Named right = new Named("right")) {
            System.out.println("body");
            throw new IllegalArgumentException("body failed");
        } catch (Exception ex) {
            System.out.println("primary=" + ex.getMessage());
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed=" + other.getMessage());
            }
        }
    }
}
~~~

~~~bash
javac --release 17 MultiSuppressedDemo.java
java MultiSuppressedDemo
~~~

Exact stdout:

~~~text
open:left
open:right
body
close:right
close:left
primary=body failed
suppressed=close failed:right
suppressed=close failed:left
~~~

**Chronological interpretation:**

1. `left` initializes before `right`.
2. The `try` body prints `body`, then throws `IllegalArgumentException("body failed")`. This exception is **primary**, even though it is not an `IOException`.
3. During cleanup, `right.close()` is called first; `IOException("close failed:right")` is added to the primary.
4. Afterward, `left.close()` is still called even though closing `right` failed; its error is also added to the primary.
5. In `catch`, `getSuppressed()` contains **two elements** in the order added: the close error from `right`, then the close error from `left`.

**Do not conclude from exception names which close error is “more severe”.** Their positions in the list reflect the chronological progression and this statement's suppression mechanism. If a `close()` does not throw, of course it adds no suppressed exception.

## 6. `try` Body Succeeds, `close()` Fails: Primary Is the First Close Error

A common misconception: “Every error from `close()` is always suppressed.” **False.** If **no exception existed** prior to closing, the first closing error becomes **primary**. With multiple resources, because closing proceeds right to left, the error from the **rightmost resource that fails to close** becomes primary. Subsequent closing errors become suppressed.

Create the file `CloseOnlyDemo.java`:

~~~java
import java.io.IOException;

public class CloseOnlyDemo {
    static final class Named implements AutoCloseable {
        final String name;

        Named(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close failed:" + name);
        }
    }

    public static void main(String[] args) {
        try (Named left = new Named("left");
             Named right = new Named("right")) {
            System.out.println("body-ok");
        } catch (IOException ex) {
            System.out.println("primary=" + ex.getMessage());
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed=" + other.getMessage());
            }
        }
    }
}
~~~

~~~bash
javac --release 17 CloseOnlyDemo.java
java CloseOnlyDemo
~~~

Exact stdout:

~~~text
body-ok
close:right
close:left
primary=close failed:right
suppressed=close failed:left
~~~

Here the body **threw no exception**. When closing `right`, the first error occurs, so **`right`'s close error is primary**, and `left`'s error becomes suppressed. If there is only a single resource whose body succeeds yet `close()` fails, that close exception propagates directly and normally **has no suppressed exceptions**.

This point is especially important when writing tests: do not hardcode an assertion like “every `close` error must be in `getSuppressed()`” without checking **which step failed first**.

## 7. Second Resource Fails to Initialize: Earlier Resource's Close Error Is Still Preserved

`try-with-resources` initializes multiple resources **from left to right**. If initializing the second resource fails, the `try` body does not run, yet Java still attempts to close the first resource that initialized successfully.

If closing that first resource also fails, the **initialization** error remains primary; the **error closing the earlier resource** resides in the suppressed list.

Create the file `InitSuppressedDemo.java`:

~~~java
import java.io.IOException;

public class InitSuppressedDemo {
    static final class Named implements AutoCloseable {
        final String name;

        Named(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close failed:" + name);
        }
    }

    static Named open(String name, boolean fail) throws IOException {
        System.out.println("init:" + name);
        if (fail) {
            throw new IOException("init failed:" + name);
        }
        return new Named(name);
    }

    public static void main(String[] args) {
        try (Named left = open("left", false);
             Named right = open("right", true)) {
            System.out.println("body");
        } catch (IOException ex) {
            System.out.println("primary=" + ex.getMessage());
            for (Throwable other : ex.getSuppressed()) {
                System.out.println("suppressed=" + other.getMessage());
            }
        }
    }
}
~~~

~~~bash
javac --release 17 InitSuppressedDemo.java
java InitSuppressedDemo
~~~

Exact stdout:

~~~text
init:left
init:right
close:left
primary=init failed:right
suppressed=close failed:left
~~~

Four things to remember:

- `open("right", true)` throws an error, so `body` is **not** printed.
- `left` had already initialized successfully, so Java closes it when initialization to the right fails.
- `right` never finished creating an object, so there is no registered `right` object to close.
- The close exception from `left` is suppressed onto `right`'s initialization error.

Design warning: if a resource-opening function **allocates internal resources and throws before returning an object**, it must still clean up its partial open according to its own contract. `try-with-resources` cannot close an object that was never returned and never recorded as a successfully initialized resource.

## 8. How Does `getSuppressed()` Differ from `getCause()`?

Both APIs live on `Throwable`, yet they express **two distinct kinds of relationships**:

| Question | `getCause()` | `getSuppressed()` |
| --- | --- | --- |
| Relationship | Which exception **led to** the current exception (causal chain) | Which other exceptions **were retained alongside** the primary exception |
| Return type | A single `Throwable` or `null` | `Throwable[]` array, possibly empty |
| Example | Wrapping `IOException` into `IllegalStateException("operation failed", io)` | `try` body fails, `close()` also fails so the close error is suppressed |
| Direct multiplicity | At most one direct cause, which may have a cause of its own | Not limited to one error; multiple resources can produce multiple suppressed errors |
| Added automatically by JVM when `try-with-resources` close fails? | **No**, never sets cause just because close failed | **Yes**, per suppression rules |
| When there is no relationship | `null` | Empty array |

An exception can **simultaneously** have a cause and suppressed exceptions. That is no contradiction: cause explains origin along a chain; suppressed preserves parallel errors that occurred during processing/cleanup.

Example file `CauseVsSuppressedDemo.java`:

~~~java
import java.io.IOException;

public class CauseVsSuppressedDemo {
    public static void main(String[] args) {
        IOException underlying = new IOException("disk");
        IllegalStateException ex =
                new IllegalStateException("operation failed", underlying);

        ex.addSuppressed(new IOException("cleanup"));

        System.out.println("message=" + ex.getMessage());
        System.out.println("cause=" + ex.getCause().getMessage());
        System.out.println("suppressed=" + ex.getSuppressed()[0].getMessage());
    }
}
~~~

~~~bash
javac --release 17 CauseVsSuppressedDemo.java
java CauseVsSuppressedDemo
~~~

Exact stdout:

~~~text
message=operation failed
cause=disk
suppressed=cleanup
~~~

Here `getCause()` returns `IOException("disk")`, set by the `IllegalStateException(..., underlying)` constructor. Meanwhile `getSuppressed()[0]` returns `IOException("cleanup")`, added **explicitly** by code calling `addSuppressed()`. This illustrates that suppression is not only for the compiler; libraries can use it to retain **independent** errors when only one exception can be thrown.

**Do not replace every `getSuppressed()` with `getCause()`**, and do not set all resource-closing errors as causes: doing so destroys the semantic distinction between the two APIs.

## 9. When `getSuppressed()` Returns an Empty Array

### 9.1. There Was No Closing Error

Example `NothingSuppressedDemo.java`:

~~~java
import java.io.IOException;

public class NothingSuppressedDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            // Closes cleanly.
        }
    }

    public static void main(String[] args) {
        try (Resource r = new Resource()) {
            throw new IOException("body only");
        } catch (IOException ex) {
            System.out.println("primary=" + ex.getMessage());
            System.out.println("count=" + ex.getSuppressed().length);
        }
    }
}
~~~

~~~bash
javac --release 17 NothingSuppressedDemo.java
java NothingSuppressedDemo
~~~

Exact stdout:

~~~text
primary=body only
count=0
~~~

There is a primary exception from the `try` body, yet the resource closed cleanly. Since there is no secondary error to retain, `getSuppressed()` returns an empty array. **An empty array does not mean no primary error occurred.**

### 9.2. Suppression Was Disabled on the Primary Exception

`Throwable` has a protected constructor allowing suppression to be enabled or disabled. If a `Throwable` is created with `enableSuppression=false`, `addSuppressed(...)` does not retain added exceptions; `getSuppressed()` returns an empty array. This is a **capability present in the current API**, not a default choice to apply for hiding errors.

File `SuppressionDisabledDemo.java`:

~~~java
import java.io.IOException;

public class SuppressionDisabledDemo {
    static final class Disabled extends Exception {
        Disabled(String message) {
            super(message, null, false, true);
        }
    }

    public static void main(String[] args) {
        Disabled ex = new Disabled("primary");
        ex.addSuppressed(new IOException("cleanup"));

        System.out.println("primary=" + ex.getMessage());
        System.out.println("count=" + ex.getSuppressed().length);
    }
}
~~~

~~~bash
javac --release 17 SuppressionDisabledDemo.java
java SuppressionDisabledDemo
~~~

Exact stdout:

~~~text
primary=primary
count=0
~~~

Explanation: the third parameter of `Throwable(String, Throwable, boolean, boolean)` determines whether suppression is enabled. Here it is `false`, so calling `addSuppressed(...)` does not modify the list. This example is meant **to recognize boundary conditions**; avoid disabling suppression in custom exceptions when the application needs to retain cleanup errors. With `try-with-resources`, if the primary has suppression disabled, close failure information **will not appear** in `getSuppressed()` even though closing failed.

### 9.3. Checking `getSuppressed()` on the Wrong Exception Object

If code creates a new wrapper exception after catching:

~~~java
try {
    operation();
} catch (IOException original) {
    throw new IllegalStateException("Cannot proceed", original);
}
~~~

This is an illustrative snippet inside a method, with `operation()` defined by the application. After wrapping this way:

- `wrapper.getCause()` is `original`.
- `wrapper.getSuppressed()` is usually **empty**, unless suppressed exceptions were explicitly added to the wrapper.
- If `original` had suppressed exceptions, access them via `wrapper.getCause().getSuppressed()` (after checking that cause is non-`null`), or use a logging tool that traverses both cause and suppressed.

**Do not confuse one exception's list with the entire error graph.** `getSuppressed()` returns only the list attached directly to the object it is called on.

## 10. Logging and Investigation: Do Not Print Only `ex.getMessage()`

A statement such as:

~~~java
logger.log(Level.SEVERE, "Failed while processing resource", ex);
~~~

is an **illustrative snippet** using `java.util.logging.Logger` and `java.util.logging.Level`; `logger` must be declared. Passing the **original exception object** to the logger gives formatters/handlers the opportunity to record the stack trace along with causes and suppressed exceptions. Exact formatting depends on the actual logging system; there is no guarantee every backend renders them automatically if a formatter configuration strips throwable details.

For libraries that do not display suppressed exceptions automatically, you can iterate explicitly:

~~~java
static void logSuppressed(Throwable primary, java.util.logging.Logger logger) {
    logger.log(java.util.logging.Level.SEVERE, "Primary failure", primary);
    for (Throwable other : primary.getSuppressed()) {
        logger.log(java.util.logging.Level.WARNING, "Suppressed failure", other);
    }
}
~~~

This is an **illustrative method placed inside a class**, not a standalone Java file. Logging each `Throwable` via the throwable parameter rather than concatenating `getMessage()` preserves stack traces. Be mindful to avoid **duplicate logging of the same exception** if the framework already prints suppressed entries; depending on application policy, a single log containing the full exception tree may be preferred.

### 10.1. `printStackTrace()` Helps Observe Suppressed Exceptions

The JDK's `Throwable.printStackTrace()` prints both `Caused by:` causes and `Suppressed:` lines. This is handy during ad-hoc runs:

~~~java
ex.printStackTrace();
~~~

This is an illustrative snippet inside a handler. **Do not treat a full stack trace as fixed stdout**: file names, line numbers, class loaders, and line formatting vary by environment. In server applications, use a configured logger instead of printing errors directly to the console uncontrollably.

### 10.2. Asserting Suppressed Exceptions in Tests

In cleanup-failure tests, assert **both the primary and the list**:

~~~java
Throwable[] others = ex.getSuppressed();
if (others.length != 2) {
    throw new AssertionError("Expected two suppressed failures");
}
if (!"close failed:right".equals(others[0].getMessage())) {
    throw new AssertionError("Unexpected first close failure");
}
~~~

This is a **snippet inside a test/method** where `ex` references the primary exception. In real tests, use your test framework's assertions and/or check the exception **type**. Check the count before indexing so test failures clearly pinpoint the issue. Do not assert exact error message strings of third-party libraries if those messages are not part of their stable contract.

### 10.3. When There Are Multiple Levels of Cause and Suppressed

An exception can hold:

- A `getCause()`; that cause may itself have a further cause.
- Multiple `getSuppressed()`; a suppressed exception may also have its own cause or suppressed exceptions.

If writing a utility to traverse an entire exception graph, track visited objects (for instance using an **identity**-based set), because exception structures stitched together by custom code/frameworks should not be assumed to always form a strict tree. For normal application logging, rely on trusted formatters/handlers that natively support `Throwable` graphs rather than writing unbounded recursive traversal functions.

## 11. Misconceptions to Avoid

| Misconception | Correct Rule |
| --- | --- |
| “`getSuppressed()` is only for `IOException`” | The method belongs to `Throwable`, applying to all subclasses and custom app exceptions |
| “If the `try` body fails, a `close()` error replaces it” | With `try-with-resources`, the body error is normally primary and the close error is suppressed |
| “Every `close()` error is suppressed” | If the body succeeds, the first close error can become primary |
| “With two resources, the earlier-declared resource's close error appears first” | Closes in reverse order; if both fail, the rightmost resource normally appears first |
| “If the second initializer fails, the first resource is not closed” | Java still attempts to close the successfully initialized resource on the left; its close error can be suppressed onto the initializer error |
| “`getSuppressed()` returns `null` when empty” | Returns an empty `Throwable[]` array |
| “Reading `getSuppressed()[0]` is always safe” | Always check `length` first |
| “`getSuppressed()` is the same as `getCause()`” | Cause describes a causal relationship; suppressed holds secondary errors alongside the primary |
| “If `ex.getCause() == null`, there are no suppressed exceptions” | The two relationships are independent; the first example shows `cause=null` with 1 suppressed element |
| “A new wrapper exception automatically copies its cause's suppressed exceptions” | Does not copy automatically; suppressed exceptions attach to individual exception objects |
| “Only the compiler can call `addSuppressed()`” | It is a public API for code to call; keep its meaning as independent errors, not a causal chain |
| “Modifying the `getSuppressed()` array removes errors” | No; the returned array does not mutate the internal list |
| “Suppression is always enabled on every `Throwable`” | A `Throwable` constructor allows disabling it; `getSuppressed()` then returns empty |
| “No `Suppressed:` in logs means no close error happened” | A formatter may have stripped it or suppression may be disabled; check API and configuration |
| “Catching an error and printing only its message is enough for investigation” | Inspect exception type, stack trace, cause, and suppressed to avoid losing diagnostics |

## 12. Behavior Prediction Table Before Running

Assume all resources follow `AutoCloseable` and suppression is enabled on the relevant exceptions:

| Scenario | Primary Propagating Out | `getSuppressed()` on Primary |
| --- | --- | --- |
| `try` body fails with A, closing one resource fails with B | A | Contains B |
| `try` body fails with A, all resources close cleanly | A | Empty |
| `try` body succeeds, closing one resource fails with B | B | Normally empty |
| `try` body succeeds, closing right fails with B then left fails with C | B | Contains C |
| `try` body fails with A, closing right fails with B and left fails with C | A | Contains B, then C |
| Initializing later resource fails with A, closing earlier resource fails with B | A | Contains B |
| No errors in body, initialization, or closing | No exception | No primary to call the method on |
| Primary has suppression disabled | Primary per normal flow | Empty array even if closing failed |

**Table limitations:** This models illustrative scenarios, not a guarantee that every `close()` call throws an independent exception or that every wrapper lacks internal handling. A custom API may generate suppressed exceptions itself, attach a cause, or have its own cleanup policy. When diagnosing real failures, inspect the resource contract, operation order, and actual exceptions thrown.

## 13. Troubleshooting `try-with-resources` Incidents in Real Projects

1. **Identify where failure occurred:** did the primary exception come from opening a resource, the processing body, or `close()`? Inspect the primary's type, message, and stack trace.
2. **Read suppressed exceptions:** call `getSuppressed()` on **the exact primary being handled**; if multiple items exist, examine them in recorded order.
3. **Read the cause:** inspect `getCause()` separately, especially if the exception was wrapped by a framework.
4. **Reconstruct resource order:** declared left → right, closed right → left. Identify which resources opened successfully if the error came from an initializer.
5. **Check the `close()` contract:** does the resource flush/write data on close? Which checked exceptions can it throw? Does a wrapper close its underlying resource?
6. **Preserve evidence:** do not replace or swallow the primary; when translating to a higher-level error, use a constructor taking a cause. Do not arbitrarily assign cleanup errors as causes.
7. **Log full structure:** pass the throwable object to the logger; ensure formatters display causes and suppressed exceptions; avoid logging sensitive data from exception messages.
8. **Add regression tests:** simulate body failure, single-resource close failure, multi-resource close failure, and initialization failure, asserting type, order, and count of suppressed exceptions.
9. **Never “fix” by disabling suppression:** that merely erases diagnostic evidence. Fix the root cause of the close failure and protect data/resource state.
10. **Modern code practice:** keep using `try-with-resources` for `AutoCloseable` objects; do not add duplicate `finally { resource.close(); }` when resources are already properly managed. Handle API-specific edge cases per contract without assuming cleanup is completely risk-free or never fails.

## 14. Self-Check Questions

**Question 1.** The `try` body throws `IOException("read")`, and the resource's `close()` throws `IOException("close")`. What exception propagates out?  
**Answer:** `IOException("read")` is primary; its `getSuppressed()` contains `IOException("close")`, barring special conditions such as disabled suppression.

**Question 2.** The `try` body finishes normally, and the sole resource fails to close. Must `getSuppressed()` contain the close error?  
**Answer:** No. The close error is **primary** because there was no prior exception; the suppressed list is normally empty.

**Question 3.** `try (A a = ...; B b = ...)`, the body throws an error, and both `close()` calls fail. In what order are suppressed exceptions read?  
**Answer:** Normally `b.close()`'s error first, then `a.close()`'s error, because Java closes in reverse declaration order.

**Question 4.** If `getCause()` returns `null`, is `getSuppressed()` guaranteed to be empty?  
**Answer:** No. Cause and suppressed are two independent relationships; `SuppressedBasicsDemo` has `cause=null` yet one suppressed exception.

**Question 5.** When initializing the second resource fails, why can there still be a suppressed exception?  
**Answer:** Because the first resource that had already opened can fail when Java attempts to close it; that close error is added to the second initialization exception.

**Question 6.** Can you modify `ex.getSuppressed()[0]` to fix the error inside the exception?  
**Answer:** No. Replacing an element in the returned array does not alter the internal suppressed list inside `ex`.

**Question 7.** `getSuppressed()` returns an empty array; does that guarantee no resource error occurred?  
**Answer:** No. There may have been no second error, the close error itself may be the primary, suppression may be disabled, or you may be inspecting a wrapper rather than the original exception.

**Question 8.** Should `getSuppressed()` be used instead of `getCause()` when wrapping `IOException` into `IllegalStateException`?  
**Answer:** No. Reserve cause for causal relationships; suppressed is only for retaining other independent errors alongside a primary.

**Question 9.** Do all suppressed exceptions originate from `close()`?  
**Answer:** No. Code can also explicitly call `addSuppressed()` to store independent errors; in `try-with-resources`, automatic close errors are a very common source.

**Question 10.** To observe resource errors in production, is logging only `ex.getMessage()` sufficient?  
**Answer:** No. Log the `Throwable` itself, inspect the stack trace, cause, and suppressed exceptions, and verify the formatter does not strip them.

## 15. Official Documentation

- [Java SE 26 JLS §14.20.3 — try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3): rules for initialization, reverse closing, and retaining suppressed exceptions, including initializer errors.
- [Java SE 26 JLS §14.20.3.1 — Basic try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3.1): primary/suppressed semantics and structural desugaring into `try/catch/finally` to determine which errors are preserved.
- [Java SE 26 API — `Throwable.getSuppressed()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html#getSuppressed()): `Throwable[]` type, empty array, and independence of the returned array.
- [Java SE 26 API — `Throwable.addSuppressed(Throwable)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html#addSuppressed(java.lang.Throwable)): how suppressed errors are registered and argument constraints.
- [Java SE 26 API — `Throwable.getCause()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html#getCause()): cause relationship distinct from suppressed.
- [Java SE 26 API — `AutoCloseable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): contract for automatically closed resources.
- [Java SE 7 JLS §14.20.3](https://docs.oracle.com/javase/specs/jls/se7/html/jls-14.html#jls-14.20.3): historical source confirming the core semantics have existed since Java 7; when writing modern Java, prefer the current specifications linked above.

**Remember:** `getSuppressed()` is the tool for **not losing cleanup failure trails**. Identify **which exception happened first, which resource closed first, whether a cause exists, and whether suppression is enabled**. When the `try` body fails, `close()` errors are normally retained on the primary; when the body succeeds yet `close()` fails, the first close error can itself be primary.