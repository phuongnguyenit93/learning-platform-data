# Multiple Resources and Reverse Closing Order in try-with-resources (Java 7+)

> **Topic:** Declaring multiple resource objects in a single `try-with-resources`, understanding the **left-to-right initialization – right-to-left closing** order, even when the `try` body fails, initializing a subsequent resource fails, or `close()` throws an exception. The syntax appeared in Java 7 and continues to be used in Java 17+; the extension using an already-declared external resource variable has existed since Java 9. This lesson focuses on behavior and practices still relevant in modern Java.

## 1. Why Manage Multiple Resources Together?

A task often requires more than one resource to be closed: reading from one source and writing to a destination; opening a file and working with a stream; using two independent connections; or combining a temporary object for collecting data with another for outputting it. Resources can hold file descriptors, sockets, locks, or I/O state that the program must release promptly.

Java provides `try-with-resources` for objects implementing `java.lang.AutoCloseable` (including many classes implementing `java.io.Closeable`). Upon leaving the `try` block normally or via an exception, Java automatically calls `close()` on resources that initialized successfully and are managed by the `try` block.

Structure with two resources:

```java
try (
    FirstResource first = acquireFirst();
    SecondResource second = acquireSecond()
) {
    performWork(first, second);
}
```

This is **illustrative syntax**: the classes/methods above are assumed valid and the resources must implement `AutoCloseable`. `FirstResource` and `SecondResource` are initialized **in the exact order listed**; upon completion, `second.close()` is called **before** `first.close()`.

**Defining characteristic:** the lifecycle of multiple resources follows a **stack (LIFO — Last In, First Out)**. The last managed object is closed first. This is Java language behavior, independent of whether the application runs on JDK 17, 21, or any specific operating system.

## 2. Correct Syntax for a Resource List

Since Java 7, multiple *resource declarations* can be specified, separated by semicolons `;`:

```java
try (
    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(destination)
) {
    // Use input and output.
}
```

This is a **snippet inside a method** with `Path source`, `Path destination`, and imports from `java.io`/`java.nio.file`. The methods `Files.newInputStream` and `Files.newOutputStream` belong to NIO.2 from Java 7 and remain in use.

### 2.1. Basic Rules

- **Separate resources with `;`**, never commas `,`. A trailing `;` at the end of the list is also allowed, though optional.
- Each resource expression must have a type implementing `AutoCloseable` or a suitable subtype. For resources declared in the header, their variables are treated as **final**: they cannot be reassigned in the `try` body.
- Initialization expressions are **evaluated sequentially from left to right**. If an initialization fails, Java does not proceed to initialize subsequent resources.
- Successfully initialized resources are **closed in reverse order**.
- Each resource in the header can be accessed in the `try` body within the declaration's scope; an earlier declared resource can be referenced when initializing a later resource if needed.
- Attached `catch` and `finally` blocks can handle outcomes, but the `try` block's automatic resource closing completes **before** those branches execute.

### 2.2. `AutoCloseable` and `Closeable`

`AutoCloseable` has the method `void close() throws Exception`. `Closeable` (in `java.io`) extends `AutoCloseable`, but its `close()` method declares `throws IOException`. A concrete class may override `close()` with a narrower checked exception type or declare no checked exceptions at all.

Consequently, when using multiple resources, the compiler must check **the checked exceptions that could occur while opening, using, and closing each resource**. If a resource has `close() throws Exception` and this error is uncaught, the method may have to declare `throws Exception`; with `Closeable`, it is typically `IOException`. Using multiple resources does not automatically force every method to declare `throws Exception`—it depends on the static type and `close()` contract of each resource.

## 3. Exact Order: Create A → Create B → Create C; Close C → Close B → Close A

Consider the following complete program. It uses a custom resource that prints events so you can observe the order without depending on a filesystem or network.

Save as `ReverseCloseDemo.java`:

```java
public class ReverseCloseDemo {
    static final class Tracked implements AutoCloseable {
        private final String name;

        Tracked(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() {
            System.out.println("close " + name);
        }
    }

    public static void main(String[] args) {
        try (
            Tracked first = new Tracked("A");
            Tracked second = new Tracked("B");
            Tracked third = new Tracked("C")
        ) {
            System.out.println("body");
        }
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 ReverseCloseDemo.java
java ReverseCloseDemo
```

Exact stdout:

```text
open A
open B
open C
body
close C
close B
close A
```

**How to read the timeline:**

1. Java initializes `first`, invoking the `Tracked("A")` constructor → prints `open A`.
2. Initializes `second` → `open B`.
3. Initializes `third` → `open C`.
4. Once all three are ready, the `try` body runs → `body`.
5. Exiting the `try` body, Java closes `third` first (`close C`), then `second` (`close B`), and finally `first` (`close A`).

There is no need to manually call `first.close()`, `second.close()`, or `third.close()` in the `try` body. Reverse closing is guaranteed by `try-with-resources` rules, not by Java “incidentally” iterating backward over an array.

An equivalent mental model is nested `try-with-resources` blocks: the innermost resource terminates before the outer ones. However, use the list syntax when the resources belong to the same operation and share the same lifetime—it is concise and makes resource ownership clear.

## 4. What If Initializing the Second Resource Fails?

One of the most important benefits is **safety during partial initialization**. Suppose A opens successfully, but the expression creating B throws an exception. Before the exception propagates outward:

- A **was initialized successfully**, so Java closes A.
- B **was not created successfully**, so there is no fully registered B object for Java to call `close()` on automatically.
- C **was never initialized**, because evaluation stopped at B.
- The `try` body **is not executed**.

Save as `PartialInitializationDemo.java`:

```java
public class PartialInitializationDemo {
    static final class Tracked implements AutoCloseable {
        private final String name;

        Tracked(String name) {
            this.name = name;
            System.out.println("open=" + name);
        }

        @Override
        public void close() {
            System.out.println("close=" + name);
        }
    }

    static Tracked create(String name, boolean fail) {
        System.out.println("init=" + name);

        if (fail) {
            throw new IllegalArgumentException("cannot open " + name);
        }
        return new Tracked(name);
    }

    public static void main(String[] args) {
        try (
            Tracked first = create("A", false);
            Tracked second = create("B", true);
            Tracked third = create("C", false)
        ) {
            System.out.println("body");
        } catch (IllegalArgumentException error) {
            System.out.println("caught=" + error.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 PartialInitializationDemo.java
java PartialInitializationDemo
```

```text
init=A
open=A
init=B
close=A
caught=cannot open B
```

**Key takeaway:** `init=C` does not appear, the `try` body does not run, yet `close=A` still happens. This is why you should **declare the opening of multiple resources directly in the header** rather than opening them all outside first and then placing them into a `try`.

### 4.1. What If a Constructor Creates a Resource and Throws Mid-Way?

`try-with-resources` only auto-closes **objects that were successfully initialized and registered in the resource list**. If a factory/constructor acquired some internal resource and then threw an exception **before returning the object**, the factory/constructor itself is responsible for releasing that internal part. The `try` header cannot assume ownership of an object that was never returned or successfully assigned.

Practical rule: a factory opening multiple components must have a cleanup strategy for partial opens; whenever possible, structure components as resources declared sequentially in the header to take advantage of closing when a later init fails.

## 5. Closing Resources Even on `return`, `break`, or Exceptions

Not only on normal completion: if the `try` body executes `return` or throws an exception, managed resources are still closed in reverse order **before control leaves the block**.

Save as `EarlyReturnDemo.java`:

```java
public class EarlyReturnDemo {
    static final class Tracked implements AutoCloseable {
        private final String name;

        Tracked(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() {
            System.out.println("close " + name);
        }
    }

    static String getValue() {
        try (
            Tracked first = new Tracked("A");
            Tracked second = new Tracked("B")
        ) {
            System.out.println("inside");
            return "READY";
        }
    }

    public static void main(String[] args) {
        System.out.println("result=" + getValue());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 EarlyReturnDemo.java
java EarlyReturnDemo
```

```text
open A
open B
inside
close B
close A
result=READY
```

Even though `getValue()` hits `return "READY"` in the body, the order is still `close B`, `close A`, and only then does the caller print `result=READY`. The same applies to other controlled exits such as `break` and `continue` in loop structures.

**Important exception:** if a `close()` throws an exception while completing a `return`, the pending return may be replaced by that exception. Never treat `return` as always winning regardless of resource-closing errors. Nor should you extrapolate resource-closing guarantees to situations where a process is forcibly killed, the machine shuts down, or the JVM halts abruptly; `try-with-resources` governs normal language execution paths.

## 6. What If the `try` Body and Multiple `close` Calls All Throw Exceptions?

This is the most critical aspect when working with multiple resources. Java must preserve the **primary exception** without losing errors that occur during cleanup. The **suppressed exceptions** mechanism solves this problem.

### 6.1. When the `try` Body Throws an Exception

Suppose:

1. Open A, then open B.
2. The `try` body throws `IllegalStateException("body-failed")`.
3. Java calls `B.close()` first, and `B.close()` throws `IOException("close-B")`.
4. Java **continues** to call `A.close()`; `A.close()` also throws `IOException("close-A")`.
5. The exception from the `try` body remains **primary**; the two close errors from B and A are attached as **suppressed exceptions**.

Read suppressed exceptions via `Throwable.getSuppressed()`. The close order is B then A, so errors from them are typically appended in the order **close-B, close-A**.

### 6.2. When the `try` Body Succeeds but `close` Throws Exceptions

Suppose the `try` body throws nothing, yet both B.close and A.close throw:

1. B is closed first, and the `close-B` error becomes **primary**.
2. Java still closes A; the `close-A` error is attached to `close-B` as **suppressed**.
3. The caller receives the error from B.close, not a successful completion of the `try` statement.

Therefore, you cannot assume “the code in the body finished, so the whole operation succeeded” if completion requires resources to close/flush successfully.

## 7. Runnable Example: Primary and Suppressed in Reverse Closing Order

Save as `SuppressedOrderDemo.java`:

```java
import java.io.IOException;

public class SuppressedOrderDemo {
    static final class FailingClose implements AutoCloseable {
        private final String name;

        FailingClose(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            throw new IOException("close-" + name);
        }
    }

    static void printFailure(Exception error) {
        System.out.println("primary=" + error.getMessage());
        for (Throwable suppressed : error.getSuppressed()) {
            System.out.println("suppressed=" + suppressed.getMessage());
        }
    }

    public static void main(String[] args) {
        try (
            FailingClose a = new FailingClose("A");
            FailingClose b = new FailingClose("B")
        ) {
            System.out.println("body");
            throw new IllegalStateException("body-failed");
        } catch (Exception error) {
            printFailure(error);
        }

        try (
            FailingClose a = new FailingClose("A");
            FailingClose b = new FailingClose("B")
        ) {
            System.out.println("ok");
        } catch (Exception error) {
            printFailure(error);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 SuppressedOrderDemo.java
java SuppressedOrderDemo
```

```text
open A
open B
body
close B
close A
primary=body-failed
suppressed=close-B
suppressed=close-A
open A
open B
ok
close B
close A
primary=close-B
suppressed=close-A
```

**Why does it output this?**

- First case: `IllegalStateException` from the body is primary. B.close and A.close produce two `IOException`s added to the suppressed list. Both close calls are still attempted, even though B.close already failed.
- Second case: the body throws no exception, so the first error during closing (B.close) becomes primary; the remaining A.close error is suppressed.
- `getMessage()` is used here because we created fixed strings. In real applications, use exception type, stack trace, and cause information; do not assume messages are always fixed.

**Especially with multiple resources:** this mechanism prevents the last closing error from completely overwriting the original error. However, “suppressed” **does not mean harmless or safe to ignore**: file close/flush/commit errors can be critical. When diagnosing, inspect both the primary exception and the suppressed list. Standard logging functions that print a `Throwable`'s stack trace usually display suppressed entries; when translating exceptions across layers, do not strip away this data.

### 7.1. What If Init B Fails and A.close Also Fails?

The same principle applies to errors in **initialization expressions**. If initializing B throws an exception after A has already initialized successfully, Java closes A. If A.close also throws an error, the exception from **initializing B** is normally primary, while A's close error is suppressed.

This is a direct extension of `PartialInitializationDemo` (where A.close did not throw). No manual `finally` is required to preserve both errors.

### 7.2. Do Not Actively Swallow or Replace All Exceptions

Poor handling code:

```java
try (MyResource a = acquireA(); MyResource b = acquireB()) {
    use(a, b);
} catch (Exception error) {
    System.out.println("Failed");
    // Actively swallowing the error completely: caller may think the task succeeded.
}
```

This is **Java pseudocode**; `MyResource` and helpers are illustrative names only. If business logic requires reporting failure, rethrow or translate to an exception at the appropriate layer, preserving `cause`. Do not call `getSuppressed()` and simply “mark as handled” if the program still needs to surface resource-closing failures for operations.

## 8. Order of `close` Relative to `catch` and `finally`

`catch` and `finally` on the same `try-with-resources` statement run **after Java has attempted to close the managed resources**.

Execution flow diagram:

```text
Init A → Init B → Run body
                     ↓
              close B → close A
                     ↓
         matching catch (if any error)
                     ↓
           finally (if present)
                     ↓
          Statement after try
```

If the body throws an exception, closing occurs before catching the error in `catch`. If only `close` fails, `catch` can still receive that exception. If `catch` throws a new exception, `finally` still runs according to Java exception-handling rules; `finally` can also produce its own errors, so do not arbitrarily place error-prone cleanup operations in `finally` when `AutoCloseable` is available.

Snippet illustrating the order:

```java
try (Tracked a = new Tracked("A"); Tracked b = new Tracked("B")) {
    throw new IllegalStateException("failed");
} catch (IllegalStateException error) {
    System.out.println("catch");
} finally {
    System.out.println("finally");
}
```

This snippet reuses the `Tracked` class with a non-throwing `close()` from section 3. The resulting order after both open is: `close B`, `close A`, `catch`, `finally`. The `catch` body does not start until both resources have finished closing.

**Note:** a `catch (IOException e)` or `catch (Exception e)` must be chosen based on **the exceptions that can actually be thrown by the body, initialization, and resource closing**—do not assume they all originate solely from the body.

## 9. Practical Example: Reading and Writing a File with Two Resources

A typical file-copy task needs an `InputStream` to read from the source and an `OutputStream` to write to the destination. Declaring input before output ensures that if opening output fails, the already-opened input is closed; upon completion, output closes before input.

Save as `TwoStreamCopyDemo.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TwoStreamCopyDemo {
    static long copy(Path source, Path destination) throws IOException {
        try (
            InputStream input = Files.newInputStream(source);
            OutputStream output = Files.newOutputStream(destination)
        ) {
            byte[] buffer = new byte[8192];
            long bytesCopied = 0;
            int length;

            while ((length = input.read(buffer)) != -1) {
                output.write(buffer, 0, length);
                bytesCopied += length;
            }
            return bytesCopied;
        }
    }

    public static void main(String[] args) throws IOException {
        Path source = Files.createTempFile("copy-source-", ".txt");
        Path destination = Files.createTempFile("copy-target-", ".txt");

        try {
            Files.writeString(source, "Java 7", StandardCharsets.UTF_8);

            System.out.println("bytes=" + copy(source, destination));
            System.out.println(
                "text=" + Files.readString(destination, StandardCharsets.UTF_8)
            );
        } finally {
            Files.deleteIfExists(destination);
            Files.deleteIfExists(source);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TwoStreamCopyDemo.java
java TwoStreamCopyDemo
```

```text
bytes=6
text=Java 7
```

**Notes:**

- `Files.newInputStream` and `Files.newOutputStream` are NIO.2 APIs from **Java 7**. Both `InputStream` and `OutputStream` implement `Closeable`, so they are compatible with `try-with-resources`.
- Input is opened **before** output. If initializing output throws an exception, the already-opened input is automatically closed.
- The `return bytesCopied` statement in the `try` body does not skip cleanup: output closes, then input closes before the caller receives the value.
- `Files.writeString` and `Files.readString` were added in **Java 11**; they are used in the data setup/verification part of the demo on JDK 17+. The resource-management mechanism remains a Java 7 feature.
- The example creates two separate temporary files and attempts to delete them in `finally`. Without permission to create temporary files, the program may encounter real I/O errors; the stdout above is the expected result in an environment permitting file operations.
- In real applications, **do not copy a source onto itself as the destination** without safeguards: opening output can alter or truncate the destination file's data. Correct closing rules do not automatically solve data-preservation logic.
- `Files.copy(...)` exists if the goal is solely to copy a file without manually handling byte streams. The example here uses two resources to clearly illustrate close order.

## 10. Dependent Resources: What Does Reverse Closing Mean?

One resource may **wrap** another resource, such as `BufferedReader` wrapping a `Reader` or `BufferedOutputStream` wrapping an `OutputStream`. In that case, closing the outer layer first is often necessary to **flush buffers and close/finalize inner state** before the final underlying source is released.

Example:

```java
try (
    InputStream raw = Files.newInputStream(path);
    BufferedInputStream buffered = new BufferedInputStream(raw)
) {
    int value = buffered.read();
    // ...
}
```

This is a **snippet inside a method** with `Path path` and appropriate imports. Java will close `buffered` first, then `raw`. However, `BufferedInputStream.close()` may have already closed `raw` which it wraps; closing `raw` again is a **duplicate close**. Many JDK implementations tolerate repeated close calls, yet **you must not infer that every `AutoCloseable` is idempotent**.

When the outer layer **owns** and is responsible for closing the inner layer, a cleaner approach is usually to register only the **outermost resource**:

```java
try (
    BufferedInputStream buffered =
        new BufferedInputStream(Files.newInputStream(path))
) {
    int value = buffered.read();
    // ...
}
```

`BufferedInputStream` owns the stream passed into it, and closing the wrapper closes the underlying stream per that class's contract. For other wrappers, always check ownership documentation: some wrappers **should not** close a source at a certain layer, or require flushing/committing before close.

**Important rule:** “reverse closing” is a guarantee about `close()` call order, **not** a license to close an object multiple times without consequence. Identify precisely who owns each resource and which resources need to be registered in the header.

## 11. Java 9+: Previously Declared Resource Variables Can Be Used

The original Java 7 syntax declares resources directly in the header. Since **Java 9**, if a resource variable already exists and is `final` or **effectively final**, you can place that variable into the header without redeclaring it:

```java
BufferedReader reader = Files.newBufferedReader(path);
try (reader) {
    System.out.println(reader.readLine());
}
```

This is a snippet with `BufferedReader`, `Files`, `Path` imports and an enclosing method. `reader` is not reassigned after initialization, so it satisfies the *effectively final* requirement. The `try (reader)` syntax **does not compile with `--release 8`**, but compiles on Java 9+.

### 11.1. Using Multiple Existing Variables

```java
Tracked first = new Tracked("A");
Tracked second = new Tracked("B");

try (first; second) {
    System.out.println("body");
}
```

This snippet uses `Tracked` from section 3; on Java 17+ it also closes `second` before `first`. However, it has a crucial difference **in safety boundaries during initialization** compared to declaring resources directly in the header.

### 11.2. Pitfall When Opening Resources Outside the Header

Consider:

```java
Tracked first = openFirst();    // Opening A succeeds.
Tracked second = openSecond();  // If this throws, we haven't entered try yet!

try (first; second) {
    performWork(first, second);
}
```

This is illustrative code with hypothetical helpers. If `openSecond()` throws an exception, execution **has not yet entered** `try (first; second)`, so this block's resource-closing mechanism **will not automatically close `first`**. This is a very easy pitfall to miss when refactoring declarations out of the header.

To ensure A is closed even if opening B fails, prefer:

```java
try (
    Tracked first = openFirst();
    Tracked second = openSecond()
) {
    performWork(first, second);
}
```

The latter syntax has existed since Java 7 and fixes this exact gap. Only use external variables when the variable lifecycle genuinely requires it, and ensure the initialization code before `try` has proper cleanup.

## 12. Common Mistakes When Using Multiple Resources

| Mistake | Impact | Fix |
| --- | --- | --- |
| Assuming resources close in declaration order A → B → C | Misdesigned dependencies or debugging order errors | Remember **forward init, reverse close** |
| Opening A and B outside, entering `try (a; b)` only after both are ready | If opening B fails, A can leak | Move opening operations into the `try` header |
| Calling `close()` manually in the `try` body and letting Java auto-close again | Can double-close and cause state errors | Keep one place responsible for ownership/closing |
| Thinking that if B.close throws an exception, Java skips A.close | Misunderstands cleanup and error handling | Java still attempts to close remaining resources in reverse order |
| Ignoring `getSuppressed()` when both body and close fail | Loses close/flush error information | Inspect both primary and suppressed exceptions |
| Treating `return` in the body as skipping resource closing | Misjudges lifecycle | Closing happens before returning; close can throw |
| Using `catch (Exception e)` and swallowing all errors | Hides the cause; caller struggles to diagnose | Handle or propagate errors per contract, keeping cause |
| Registering both a wrapper and the source the wrapper already closes | Duplicate closes, depending on idempotence | Clarify ownership and register only necessary resources |
| Assuming every `AutoCloseable` only throws `IOException` | Wrong checked-exception contract | Check `close()` declaration on the static type |
| Using `try (existingVariable)` when compiling for Java 8 | Syntax error since the feature is from Java 9 | Use resource declarations inside the header |
| Using commas instead of semicolons between resource declarations | Syntax error | Use `;` |
| Forgetting to check close errors before confirming overall operation success | May report success even when flush/close failed | Allow exceptions from close to be handled properly |

### 12.1. Do Not Merge Primary and Close Errors into a Lossy Message

When logging in production, print or record the exception structure properly instead of just `error.getMessage()`. For instance, record the exception type, cause chain, and suppressed exceptions; do not put sensitive data into logs. When translating an exception into a new business error, use a constructor accepting `cause` whenever possible. `Throwable.addSuppressed(...)`/`getSuppressed()` are Java 7 APIs that remain valid; do not build a custom suppression mechanism to replace try-with-resources.

### 12.2. Resource Type Affects the Invoked Close Contract

If a variable has static type `AutoCloseable`, the compiler sees the interface's `close() throws Exception`. If using `Closeable` or a class with a narrower override, the compiler can compute a more specific checked-exception set. Close order **does not change** simply because of static type, though `catch`/`throws` requirements can change.

### 12.3. “Closed” Does Not Automatically Mean Transaction Succeeded

For resources with separate transaction/commit semantics, merely calling `close()` does not necessarily equate to `commit`. A database connection may require explicit commit/rollback under its contract; an output stream may need flushing and verification of write errors. Use try-with-resources to manage lifetime while designing business logic properly for the API in use.

## 13. Practice Exercises with Answers

**Exercise 1 — Predict the order.**  
In `try (Resource a = ...; Resource b = ...; Resource c = ...) { body(); }`, if everything succeeds, what are the open and close orders?

**Answer:** Initialize A, B, C; run body; close C, B, A. Not A, B, C.

**Exercise 2 — Initialization failure.**  
A opened, the expression creating B throws an exception, and C follows B. What does Java do?

**Answer:** Does not initialize C, does not run body, and attempts to close A before propagating the exception outward. B never finished initializing successfully so it is not registered for automatic closing.

**Exercise 3 — Early return.**  
A method executes `return` directly inside a `try` body managing A and B. Does the caller see the result before B and A close?

**Answer:** No. `close(B)` then `close(A)` occur before the caller receives the result, if both closes succeed. If close throws an exception, the return can be replaced by the error.

**Exercise 4 — Both body and close fail.**  
The body throws `IllegalStateException`; both B.close and A.close throw `IOException`. Which exception is primary, and what is the order of suppressed exceptions?

**Answer:** The body exception is primary. Suppressed exceptions are in order: the error from B.close, then A.close.

**Exercise 5 — Only close fails.**  
The body finishes normally; both B.close and A.close fail. Which exception does the caller receive?

**Answer:** The first error encountered during closing, namely B.close, is primary; A.close is in B's suppressed list.

**Exercise 6 — Using a wrapper.**  
`BufferedInputStream buffered` wraps `InputStream raw`; why is it usually unnecessary to register both raw and buffered in the header?

**Answer:** Closing `buffered` already closes the underlying `raw` source by contract. Registering both can cause `raw` to be closed a second time. Determine who owns the source and whether multiple closes are safe.

**Exercise 7 — Java 9 syntax.**  
Can you write `Tracked a = ...; Tracked b = ...; try (a; b) { ... }` on JDK 17? Does it protect A if the statement creating B throws an error before entering `try`?

**Answer:** Yes, if `a` and `b` are final/effectively final. However, no: if creating B throws before the `try` statement, A is not yet within `try`'s automatic cleanup scope.

**Exercise 8 — Compilation check.**  
Try replacing `;` in a resource list with `,`, and try reassigning a resource variable declared in the header. Explain the compiler messages.

**Answer:** `,` is not a separator for resource declarations; a resource variable cannot be reassigned in the body because it is managed as a final variable.

**Exercise 9 — Coding.**  
Write a program with three custom `AutoCloseable` objects printing open/close timestamps; modify one resource to throw in `close()`. Run the scenarios sequentially: body succeeds; body throws; second resource initialization fails. Print `getSuppressed()`.

**Exercise 10 — Practical application.**  
Open an `InputStream` and `OutputStream` in a single `try` and copy data; simulate an error opening output to confirm input still closes. Then evaluate duplicate closing if replacing input with a wrapper that owns the inner stream.

## 14. Quick Summary

- Multiple resources are separated by `;` in the `try-with-resources` header.
- **Initialized in declaration order from left to right.**
- **Closed in reverse order from right to left.**
- If a resource fails to initialize, previously opened resources are still closed; subsequent resources are not opened.
- Closing happens before `catch` and `finally` of the same statement run and before the caller receives a `return` value.
- If the body fails, errors from `close` are usually stored in `getSuppressed()`. If the body has no errors, the first close error in reverse order can be primary; subsequent close errors are suppressed.
- Since Java 9, previously declared final/effectively final variables can be passed into `try (...)`, but you must protect error paths **during initialization outside the header** yourself.
- Clarify **ownership** when one resource wraps another; avoid duplicate closes or confusing `close` with `commit`.

## 15. Standard References

- [Java Language Specification 17 — `14.20.3: try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization, reverse closing, completion, and suppressed exceptions.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract and notes on idempotence.
- [Java SE 17 — Closeable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Closeable.html): I/O resources with `close() throws IOException`.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `addSuppressed()`, and error causes.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): APIs for opening streams with `Path`.

**Key takeaway:** Read `try (A a = ...; B b = ...; C c = ...)` as a lifecycle stack: **open A → B → C, close C → B → A**. Error cases do not reverse this rule; Java continues attempting to close initialized resources and preserves error details via the primary/suppressed mechanism. This is why multi-resource try-with-resources remains the standard choice in modern Java.