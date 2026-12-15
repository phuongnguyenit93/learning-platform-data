# Handling Errors During Partial Resource Initialization with try-with-resources in Java

## 1. Why Must Partial Initialization Still Be Cleaned Up?

An operation often requires **multiple resources**: opening a database connection and creating a statement, opening a read source and creating a decoder, or allocating two interdependent resources. If the first resource opens successfully yet creating the second resource fails, the program never enters the `try` body. Even so, the first resource **still needs to be closed**.

Since **Java 7**, `try-with-resources` handles this automatically for resources declared and successfully initialized in the statement header:

~~~java
try (FirstResource first = openFirst();
     SecondResource second = openSecond(first)) {
    use(first, second);
}
~~~

This is **structural illustrative code** only; `FirstResource`, `SecondResource`, `openFirst`, `openSecond`, and `use` are hypothetical names, not a self-compiling program. If `openSecond(first)` throws an exception, Java still calls `first.close()` (if `first` is non-`null`), even though `use(...)` never ran.

This lesson focuses on **handling errors when only part of a resource sequence is initialized**: initialization/closing order, the *primary exception*, *suppressed exceptions*, and the cleanup responsibility boundary when a **factory/constructor** fails mid-way on its own.

**Version scope:** This mechanism remains applicable in modern Java. The examples use **Java 21**, without requiring an old JDK 7, legacy APIs, or preview features.

## 2. Java's Rules When Initializing Multiple Resources

With the syntax:

~~~java
try (Resource a = createA();
     Resource b = createB();
     Resource c = createC()) {
    doWork();
}
~~~

Assume `Resource` implements `AutoCloseable`; method names here are illustrative only. According to Java Language Specification `14.20.3`:

1. **Initialize from left to right.** Java calls `createA()`, then `createB()`, then `createC()`. It proceeds only when the preceding expression completes normally.
2. **Enter the `try` body only after all initialization expressions complete normally.** If `createB()` throws an exception, `createC()` **is not called** and `doWork()` **does not run**.
3. **Previously initialized resources are automatically closed.** If `a` was initialized, it is closed when `b` fails.
4. **Close in reverse order.** If `a` and `b` initialized and then `c` fails, Java calls `b.close()` first, then `a.close()`.
5. **If closing also fails, still attempt to close remaining resources.** A failure in one `close()` does not cause Java to skip all other resources.
6. **The initialization exception is the primary exception.** Exceptions from `close()` after an initialization error are normally attached to the primary exception via `Throwable.addSuppressed(...)`, read via `getSuppressed()`.
7. **Resources with value `null` do not have `close()` called.** If an initializer returns `null` normally, that is not automatically an initialization failure; check the API contract if `null` is invalid.

### Scenario Table

| Event | Does the `try` Body Run? | Resources Closed | Primary Error |
| --- | --- | --- | --- |
| `a`, `b`, `c` all initialize successfully | Yes | `c` → `b` → `a` after the `try` body | None if all operations/closes succeed |
| `createA()` throws an exception | No | No resources finished initialization in the header | Error from `createA()` |
| `a` succeeds, `createB()` throws | No | `a` | Error from `createB()` |
| `a` and `b` succeed, `createC()` throws | No | `b` → `a` | Error from `createC()`; close errors may be suppressed |
| `a` succeeds, `createB()` throws, `a.close()` also throws | No | `a.close()` is called, even though it fails | Error `createB()`; `close()` error is in `getSuppressed()` |

**Terminology distinction:** “Successfully initialized” means the initializer expression in the header **returned normally** (possibly returning `null`). A factory may have allocated internal resources yet **thrown an exception before returning**; those internal allocations do not automatically become resources registered in the header. Section 6 explains the factory's responsibility.

## 3. Why Can Leaks Still Happen If Opened Manually Before `try`?

Consider this unsafe arrangement:

~~~java
InputStream input = Files.newInputStream(path);
OutputStream output = Files.newOutputStream(otherPath);
try (input; output) {
    // Process.
}
~~~

This is an **illustrative snippet**, requiring `Path path`, `Path otherPath`, and appropriate imports. The syntax using pre-declared variables in the header `try (input; output)` has been supported since **Java 9**, provided the variables are `final` or *effectively final*.

**Risk:** if `Files.newOutputStream(...)` fails, the program **has not yet reached the `try` statement**; the previously opened `input` resource is not managed by this header to be closed. Placing the resource-creation calls **directly inside the header** is safer:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(otherPath)) {
    // Process.
}
~~~

In the second form, if opening `output` fails, `input` is already registered and automatically closed.

Note: the example is meant to highlight **where lifecycle management begins**. It does not say that every variable declared before `try` is wrong; if a resource was already opened earlier and has a broader lifecycle, you must clearly design ownership and ensure cleanup from the allocation point.

## 4. Complete Java Example: Four Scenarios and Close Order

The example uses a `Tracked` class implementing `AutoCloseable`. Calls to `open(...)` print the initialization step and can intentionally throw `IOException`; `close()` likewise prints information and can intentionally fail. This makes every path **deterministic**, independent of files, databases, networks, or timing.

Create the file `src/main/java/demo/PartialResourceInitExample.java`:

~~~java
package demo;

import java.io.IOException;

public final class PartialResourceInitExample {
    private PartialResourceInitExample() {
    }

    static final class Tracked implements AutoCloseable {
        private final String name;
        private final boolean failClose;

        private Tracked(String name, boolean failClose) {
            this.name = name;
            this.failClose = failClose;
        }

        static Tracked open(String name, boolean failInit, boolean failClose)
                throws IOException {
            System.out.println("init:" + name);
            if (failInit) {
                throw new IOException("init:" + name);
            }
            return new Tracked(name, failClose);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            if (failClose) {
                throw new IOException("close:" + name);
            }
        }
    }

    static void runCase(
            String label, boolean failFirst, boolean failSecond, boolean failFirstClose) {
        System.out.println("CASE:" + label);
        try (Tracked first = Tracked.open("first", failFirst, failFirstClose);
             Tracked second = Tracked.open("second", failSecond, false)) {
            System.out.println("body:" + first.name + "+" + second.name);
        } catch (IOException ex) {
            System.out.println("error=" + ex.getMessage());
            for (Throwable suppressed : ex.getSuppressed()) {
                System.out.println("suppressed=" + suppressed.getMessage());
            }
        }
    }

    public static void main(String[] args) {
        runCase("success", false, false, false);
        runCase("first-init-fail", true, false, false);
        runCase("second-init-fail", false, true, false);
        runCase("second-init-and-close-fail", false, true, true);
    }
}
~~~

In the directory containing `src/`, use a JDK capable of compiling at the Java 21 level:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/PartialResourceInitExample.java
java -cp out demo.PartialResourceInitExample
~~~

**Exact stdout**:

~~~text
CASE:success
init:first
init:second
body:first+second
close:second
close:first
CASE:first-init-fail
init:first
error=init:first
CASE:second-init-fail
init:first
init:second
close:first
error=init:second
CASE:second-init-and-close-fail
init:first
init:second
close:first
error=init:second
suppressed=close:first
~~~

### Reading Output Scenario by Scenario

**A. Successful initialization (`success`)**

- `first` and `second` are initialized in the exact order declared.
- Only after both succeed does the program print `body:first+second`.
- Upon leaving the `try` body, Java automatically calls `second.close()` before `first.close()`. No manual `finally` closing each resource is required.

**B. First resource fails to initialize (`first-init-fail`)**

- `init:first` appears, then `open("first", true, ...)` throws `IOException("init:first")`.
- No resource has been completely initialized by the header yet; `second` is not attempted and the `try` body does not run.
- `close:first` does not appear because `Tracked.open(...)` never returned a `Tracked` reference for the header to manage.

**C. Second resource fails to initialize (`second-init-fail`)**

- `first` was already created, so after `init:second` fails, Java calls `first.close()`.
- There is no `body:...` or `close:second` line. `second` was not finished being created and did not become an initialized resource of the header.
- `catch (IOException ex)` executes **after closing registered resources**; it prints the second initialization error as the primary error.

**D. Second initialization fails, first close also fails (`second-init-and-close-fail`)**

- `second` throws `init:second`.
- Java still attempts to close `first`, yet `close()` throws an additional `IOException("close:first")`.
- `init:second` **retains the role of primary error**; `close:first` is stored in `ex.getSuppressed()`, so stdout has both `error=...` and `suppressed=...` lines.
- Encountering a close failure does not turn the close error into the initialization cause; the two failures must be recorded **distinctly**.

In this example, `Tracked` only illustrates lifecycle behavior. With real resources such as streams, channels, or connections, `close()` methods may release OS resources, tear down sessions, or perform I/O operations and thus can also throw errors.

## 5. Primary Exception and Suppressed Exceptions

When the second resource's initializer throws, that error is the **primary exception** of the failed operation. If a previously opened resource throws when closing, Java should not mask the initial initialization error. Instead, the close error is attached as a **suppressed exception**:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond()) {
    use(first, second);
} catch (Exception ex) {
    System.err.println("Primary: " + ex);
    for (Throwable closeError : ex.getSuppressed()) {
        System.err.println("Suppressed during cleanup: " + closeError);
    }
}
~~~

This is **structural illustrative code** with hypothetical types/method names, not a complete Java file.

### Distinguishing Three Easily Confused Concepts

| Component | Meaning | On Partial Initialization Failure |
| --- | --- | --- |
| Primary exception (`ex` in `catch`) | Error currently propagating out of execution | Usually the exception from the failed initializer |
| `ex.getSuppressed()` | Secondary exceptions attached to the primary error when cleanup also throws | May contain one or more `close()` errors from registered resources |
| `ex.getCause()` | Underlying cause explicitly declared by the exception creator via constructor/`initCause` | **Not synonymous** with the `close()` error list; may be `null` |

**Important details:**

- If an initializer fails and then one or more `close()` calls also fail, the close errors are suppressed rather than losing the initializer error; the program continues attempting to close other resources.
- If there are no initialization or `try`-body errors, yet `close()` fails, the closing error **may itself be the exception thrown**. When multiple `close()` calls fail, the first closing error encountered in reverse closing order may be primary; subsequent close errors are suppressed.
- `Throwable.getSuppressed()` returns an array, which may be empty. Do not assume at most one suppressed error when managing multiple resources.
- Do not log only `ex.getMessage()` and drop `getSuppressed()` when investigating resource-closing failures. Loggers that render a `Throwable`'s stack trace normally show suppressed errors; ensure your logging configuration does not discard them.
- `try-with-resources` does not automatically recover from I/O errors or guarantee business operations were rolled back. It only defines the resource-closing lifecycle and the order in which exceptions propagate.

## 6. Critical Limitation: Errors **Inside a Factory/Constructor** Are Not Automatically Cleaned Up by the Header

This is the most frequently misunderstood part of “partial resource initialization”.

Suppose `openSecond()` opened an internal socket or stream, and then a subsequent configuration/validation step failed **before the method returned**. From the header's perspective:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond()) {
    use(first, second);
}
~~~

Java still closes `first`, which completed initialization. **However**, the secondary resource that `openSecond()` opened internally and never returned **is not automatically known to or closed by the header**. A factory/constructor must have its own cleanup mechanism for its *acquire → configure → publish* steps.

### Example Helper Performing Its Own Cleanup When Not Yet Returning the Resource to the Caller

The following method uses modern APIs and compiles when placed inside a class with sufficient `import`s. It illustrates opening a stream first, checking a subsequent step, and **transferring ownership to the caller only on success**:

~~~java
static InputStream openValidated(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    try {
        if (Files.size(path) == 0L) {
            throw new IOException("empty file");
        }
        return input; // Success: caller takes over responsibility for closing the stream.
    } catch (IOException | RuntimeException | Error ex) {
        try {
            input.close();
        } catch (IOException closeEx) {
            ex.addSuppressed(closeEx);
        }
        throw ex;
    }
}
~~~

The corresponding `import`s are `java.io.InputStream`, `java.io.IOException`, `java.nio.file.Path`, and `java.nio.file.Files`. This method is **not a standalone program**; it was verified separately with `javac --release 21`.

- If `Files.newInputStream(path)` fails, there is no `input` to clean up in this method yet.
- If the stream opened, yet `Files.size(path)` or a validation rule throws, the `catch` branch attempts to close `input` before rethrowing the error.
- If closing `input` also causes an `IOException`, the close error is attached to the original error via `addSuppressed`.
- If the function returns normally, **the caller must place the returned resource inside `try-with-resources`** or transfer ownership explicitly.
- Checking `Files.size(...)` is merely an example of **a step that can fail after acquiring**; it does not replace validating file contents or guaranteeing the file is not concurrently modified.

Call-site example (requires declaring `path` and appropriate business variables):

~~~java
try (InputStream input = openValidated(path)) {
    // Read and process input.
}
~~~

In production code, prefer factories with a contract to **either return a ready resource for the caller to manage, or close everything acquired if it fails**. Avoid constructors that open multiple handles and throw mid-way without cleanup.

## 7. Designing Practical Resource Initialization

### 7.1. Place Related Acquisition Operations in the Same Header

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    // Execute query using statement.
} catch (SQLException ex) {
    // Handle or report database access error.
}
~~~

This is **illustrative code**, requiring `dataSource`, `sql`, `java.sql.Connection`, `java.sql.PreparedStatement`, `java.sql.SQLException`. If `prepareStatement(...)` fails after `connection` has already been returned successfully, Java will close `connection`.

**Do not infer that closing a connection automatically rolls back all changes:** transaction state, auto-commit, and rollback must follow the JDBC/datasource contract. `try-with-resources` manages closing resources; it does not replace transaction policy.

### 7.2. Order According to Dependencies

If resource `b` needs `a` to initialize, normally open `a` first and `b` second. Java closes `b` before `a`, matching “a dependent resource must close before the underlying resource”.

When resources are not independent, clearly understand **ownership**: a wrapper may close the underlying resource automatically when it closes itself. Putting both the wrapper and the underlying resource in the header can cause double closing if the API does not allow it or is not designed to be idempotent. Read each API's `close()` contract and choose one clear point of responsibility.

### 7.3. The `try` Scope Must Cover the Actual Usage Period

A resource initialized in the header will be closed **when the `try-with-resources` statement completes**, whether the `try` body finishes normally, executes an early `return`, or raises an exception. Do not return an object that still depends on a closed stream/connection unless the API explicitly guarantees the data has been copied independently.

### 7.4. Do Not Automatically Swallow or Replace Initialization Exceptions

When an initializer fails, do not try to “recover” by proceeding as though all resources were ready. Separate setup failures, business errors, and cleanup errors; return an error result / throw an exception appropriate to the API. If a retry is needed, perform a **fresh acquisition attempt** and ensure the previous attempt was cleaned up.

### 7.5. When an Initializer Returns `null`

~~~java
try (AutoCloseable handle = possiblyNullResource()) {
    // handle may be null if the API allows it.
}
~~~

This is an illustrative snippet. The syntax allows a resource to be initialized to `null`; Java does not call `close()` on that value. However, if the `try` body uses `handle` without checking for null, a `NullPointerException` can still occur. For APIs that strictly require a valid handle, it is better for the factory to return a valid resource or throw a clear exception rather than using `null` as an ambiguous error signal.

## 8. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “If the second initializer fails, Java hasn't entered `try`, so the first resource will leak.” | Resources whose initializers already completed in the **header** are still automatically closed |
| “Java initializes all resources before evaluating errors.” | Initialized **left → right**, stopping as soon as one initializer throws |
| “The `try` body still runs to do cleanup.” | The body does not run if the header fails; cleanup is performed by the `try-with-resources` mechanism |
| “A `close()` error replaces the initialization error.” | When a prior initialization error exists, close errors are normally **suppressed** onto the primary error |
| “A partially opened second resource is definitely closed by Java.” | The header only manages resources that finished initialization; factories must clean up internal acquisitions if not returned |
| “Checking `getCause()` alone reveals all close errors.” | Suppressed close errors are read from **`getSuppressed()`** |
| “Resource order does not matter.” | Closes in reverse order of opening; order matters for dependent resources |
| “Opening resources manually beforehand and then `try (resource)` is still safe if another initialization fails.” | A leak risk exists in the interval **before entering the header**; put related acquisition steps in the header |
| “`try-with-resources` guarantees transaction rollback or that files won't be corrupted.” | It guarantees closing/attempting-to-close rules and exception handling, not transaction/atomicity semantics |

## 9. Self-Check Exercises

**Exercise 1 — First resource fails.** Given `try (A a = openA(); B b = openB())`, `openA()` throws an exception right before returning a reference. Do `openB()` and the `try` body run, and is `a.close()` called?

**Answer:** No. Because `a` never finished its initializer, the header does not yet manage a reference `a` to close; subsequent steps do not run. If `openA()` allocated internal handles before throwing, it must clean up those handles itself.

**Exercise 2 — Third resource fails.** `a` and `b` initialized; `c` throws during initialization. What is the `close()` order?

**Answer:** `b.close()` then `a.close()`. The `try` body does not run.

**Exercise 3 — Two simultaneous errors.** `openB()` throws `IOException("openB")`, while `a.close()` throws `IOException("closeA")`. Which exception is primary?

**Answer:** `openB` is primary. The `closeA` exception is attached as suppressed and accessed via `getSuppressed()`, barring exceptional cases outside the assumptions (such as a system error rather than a normal exception).

**Exercise 4 — Failure inside a factory.** `openB()` opens an internal stream on its own, a configuration step fails before it returns, while `a` already opened successfully in the header. Who closes what?

**Answer:** The header closes `a`. `openB()` must close the internal stream it acquired without transferring ownership; the header has no reference to that stream.

**Exercise 5 — Using existing variables.** Can `InputStream a = openA(); OutputStream b = openB(); try (a; b) { ... }` leak `a` if `openB()` throws?

**Answer:** Yes, unless another cleanup mechanism exists. `a` was opened **before** execution reached the `try` statement; writing `try (a; b)` does not protect the external allocation steps.

## 10. Pre-Production Checklist

- [ ] Related resource allocation calls are placed in the `try-with-resources` header when appropriate.
- [ ] Left-to-right initialization and right-to-left closing order are understood.
- [ ] If a later initializer throws, **previously initialized** resources are automatically closed; the `try` body does not run.
- [ ] If `close()` fails after an initialization error, `getSuppressed()` is checked and the primary exception is not lost.
- [ ] Factories/constructors clean up internally acquired handles whose ownership has not yet been transferred when initialization fails.
- [ ] Clarify which resource owns dependent wrappers/streams/connections; avoid unsafe double-closing.
- [ ] Do not confuse resource closing with rollback, atomicity, or recovery.
- [ ] Sample code compiles/runs on a supported JDK; happy paths and failures at each initializer position are tested.

**Official documentation:**

- [JLS SE 21 `14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): initialization/closing order, handling failing initializers, and suppressed exceptions.
- [Java 21 Javadoc — AutoCloseable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html): `close()` method contract.
- [Java 21 Javadoc — Throwable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `addSuppressed(...)`, and `getCause()`.

The rules above remain applicable in modern Java; the practical examples do not rely on legacy APIs.