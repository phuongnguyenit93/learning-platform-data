# Resource Ownership and Lifetime Boundaries with try-with-resources

**Topic:** Java 7 — `try-with-resources`  
**Lesson:** Resource ownership and termination timing  
**Practice version:** Java 17+ (the core rules of `try-with-resources` have existed since Java 7; the `try (existingVariable)` syntax has existed since Java 9).

## 1. The Problem to Solve

Reading files, opening sockets, processing ZIP archives, working with JDBC, or processing a file-backed stream all use **resources with a lifecycle**. Beyond performing the operation itself, a program must know:

1. **Who is responsible for closing?** The object may be created by the current method, borrowed from a caller, or managed by a framework/pool.
2. **When should it be closed?** After a normal operation, on an early `return`, when an exception occurs, or when initializing a subsequent resource fails.
3. **What happens if closing fails?** The original exception must not be lost, and releasing a resource must not be treated as equivalent to committing data.

`try-with-resources` (TWR) automatically calls `close()` for resources registered in the `try (...)` header. However, **TWR determines when to close by scope; it does not automatically decide who actually owns the resource**. Before writing TWR, you must establish the ownership contract.

## 2. Three Ownership States to Distinguish

| State | Meaning | Closing Rule |
| --- | --- | --- |
| **Owned** | The current scope/method creates or assumes responsibility for managing the resource | Close with TWR after use, or transfer ownership explicitly |
| **Borrowed** | The method is allowed to use a resource owned by the caller without taking responsibility for ending its lifecycle | Do not close; the caller still manages when it is closed |
| **Transferred** | The caller/factory hands over closing responsibility to the recipient | The recipient closes it; the giver no longer uses the resource as if it were still valid |

Examples:

- `Files.newBufferedReader(path)` opened inside a method to return a `String`: that method is the **owner** of the reader, so it closes the reader before returning the data.
- `parse(BufferedReader reader)` receives a reader from the caller to read from: if the contract states it only **borrows** it, it does not close the reader itself.
- `openStream(Path path)` returns an open `InputStream`: the factory transfers ownership to the **caller**, and must clearly document that the caller must `close()` it.
- `System.in` is managed by the process and still used elsewhere: a helper only **borrows** it and must not close it just because the helper finished processing.
- A `Connection` checked out from a pool: code may own a **checkout/lease** and need to call `close()` to return the connection to the pool, while not owning the entire pool.

**Rule:** *The owner closes; the borrower does not close on its own.* Having a `close()` method in an API does not automatically grant permission for every holder of a reference to call it. Closing authority must come from the API's design and documentation.

### 2.1. A Short Scope Is an Easily Verifiable Contract

Opening near the point of use and closing immediately after processing helps prevent leaks and reduces the time file handles, connections, or locks are held. For data that can be materialized in memory, it is usually better to **return the read result** rather than returning a live resource.

If you must return an open resource, state clearly in the JavaDoc or method contract that **the caller must close it**. Never both place a resource in TWR and return that same resource; it will be closed **before the caller uses it**.

## 3. How Does TWR Manage the Lifecycle?

Illustrative syntax (class/function names must be defined in the application):

```java
try (Reader reader = openReader()) {
    use(reader);
}
```

`Reader` implements `Closeable`, which is a subtype of `AutoCloseable`. The TWR sequence is:

1. Evaluate the resource initialization expression.
2. If initialization succeeds, execute the `try` body.
3. Upon exiting the `try` body, **call `close()`** before moving on to subsequent processing.
4. Closing happens even if the `try` body throws an exception, executes `return`, `break`, or `continue`.
5. If TWR has `catch`/`finally` blocks, resource closing has already taken place **before** those blocks run.

TWR does not need to wait for the garbage collector. Losing references to a resource or having a Java object reclaimed **is not a handle-closing strategy**.

### 3.1. Multiple Resources

When there are multiple resources:

```java
try (Connection connection = openConnection();
     Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery("SELECT 1")) {
    // Use rows.
}
```

This is **illustrative JDBC code**; it cannot run standalone without a DB connection and imports. The **initialization order is left-to-right**: `connection` → `statement` → `rows`. The **closing order is right-to-left**: `rows` → `statement` → `connection`.

```text
open A -> open B -> body -> close B -> close A -> continue
```

**Design rationale:** a dependent resource should be terminated before the underlying resource it relies on. TWR handles the order properly for resources declared in the same statement.

### 3.2. Full Example: Reverse Closing and Closing Before Return

Create `ResourceOrderDemo.java`:

```java
public class ResourceOrderDemo {
    static final class Tracked implements AutoCloseable {
        private final String name;

        Tracked(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        @Override
        public void close() {
            System.out.println("close:" + name);
        }
    }

    static int calculate() {
        try (Tracked early = new Tracked("early")) {
            System.out.println("returning");
            return 7;
        }
    }

    public static void main(String[] args) {
        try (Tracked first = new Tracked("first");
             Tracked second = new Tracked("second")) {
            System.out.println("body");
        }

        System.out.println("after");
        System.out.println("result=" + calculate());
    }
}
```

```bash
javac -encoding UTF-8 ResourceOrderDemo.java
java ResourceOrderDemo
```

**Exact stdout:**

```text
open:first
open:second
body
close:second
close:first
after
open:early
returning
close:early
result=7
```

Notice `calculate()`: the `return 7` expression has already been evaluated, yet `early.close()` runs **before** the caller receives the result `7`. Therefore `close:early` appears before `result=7`. If `close()` throws an exception, the pending return can be replaced by throwing that exception: you cannot assume that having a `return` completely skips closing failures.

In this example, the resources are created **solely to log the close order**, so no business methods need to be called on them inside the `try` body. When enabling all options with `javac -Xlint:all`, the compiler may emit a `[try]` warning that the resource variable is not referenced in the body; this warning **does not mean TWR fails to close the resource**. It is an intentional choice to measure the lifecycle.

## 4. What If Resource Initialization Is Incomplete?

TWR only assumes ownership for **resources that have been successfully initialized** in the resource list. If initializing the second resource fails, the first resource is still closed, while the second resource was never registered and therefore has no `close()` called on it.

Create `AcquisitionFailureDemo.java`:

```java
public class AcquisitionFailureDemo {
    static final class Tracked implements AutoCloseable {
        private final String name;

        Tracked(String name) {
            this.name = name;
        }

        @Override
        public void close() {
            System.out.println("close:" + name);
        }
    }

    static Tracked open(String name, boolean fail) {
        System.out.println("open:" + name);
        if (fail) {
            throw new IllegalArgumentException("failed:" + name);
        }
        return new Tracked(name);
    }

    public static void main(String[] args) {
        try (Tracked first = open("first", false);
             Tracked second = open("second", true)) {
            System.out.println("not-reached");
        } catch (IllegalArgumentException ex) {
            System.out.println("caught=" + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 AcquisitionFailureDemo.java
java AcquisitionFailureDemo
```

```text
open:first
open:second
close:first
caught=failed:second
```

Because the call `open("second", true)` throws an error before returning a `Tracked`, there is no `close:second`. However, `first` had already been opened successfully, so it is still closed before `catch`.

**Distinguishing partial opening inside a factory:** if `openResource()` opens multiple internal handles on its own and then throws an exception before returning an object to the outside, the outer TWR **knows nothing** about those unhanded-over handles. The factory must clean up its partial initialization itself, or use TWR **inside the factory** to guarantee no leaks. This is an often-overlooked responsibility boundary.

## 5. Owned and Borrowed When Passing a Reader Between Functions

Here is an easy-to-follow API convention:

- `readFile(Path path)`: the method **opens** the reader and is responsible for closing it.
- `parse(BufferedReader borrowed)`: the method **only uses** the reader; the caller is responsible for closing it.
- `consumeTransferred(BufferedReader transferred)`: the method takes over management authority and **closes the reader**; the caller should not continue using it.

Create `OwnershipDemo.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class OwnershipDemo {
    static int countNonBlank(BufferedReader borrowed)
            throws IOException {
        int count = 0;
        String line;
        while ((line = borrowed.readLine()) != null) {
            if (!line.isBlank()) {
                count++;
            }
        }
        return count;
    }

    static String readFileFirstLine(Path path)
            throws IOException {
        try (BufferedReader owned = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            return owned.readLine();
        }
    }

    static String consumeTransferred(BufferedReader transferred)
            throws IOException {
        try (transferred) {
            return transferred.readLine();
        }
    }

    public static void main(String[] args) throws IOException {
        try (BufferedReader callerOwned = new BufferedReader(
                new StringReader("one\n \ntwo\n"))) {
            System.out.println(
                "borrowed-count=" + countNonBlank(callerOwned));
            System.out.println(
                "caller-can-still-read="
                + (callerOwned.readLine() == null));
        }

        BufferedReader transferred = new BufferedReader(
                new StringReader("sent\n"));
        System.out.println(
            "transferred-first=" + consumeTransferred(transferred));
        try {
            transferred.readLine();
        } catch (IOException ex) {
            System.out.println(
                "transferred-closed="
                + ex.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 OwnershipDemo.java
java OwnershipDemo
```

```text
borrowed-count=2
caller-can-still-read=true
transferred-first=sent
transferred-closed=IOException
```

**Ownership breakdown:**

- The caller opens `callerOwned` in its own TWR, then **lends it to `countNonBlank`**. The helper reads to EOF without closing it. The caller can still call `readLine()` (receiving `null` at EOF, with no exception), and then the caller's own TWR closes it.
- `readFileFirstLine` (illustrating real-world usage; no file is needed to run `main`) opens a reader from `Path` and returns the **read `String`** rather than returning a handle; the method's TWR closes the reader at the right time.
- `consumeTransferred` uses the `try (transferred)` syntax, allowed since **Java 9** when the reference variable is declared **final or effectively final**. The method **receives closing authority under the transfer-of-ownership contract**, so the reader is closed before the method returns `"sent"`. The caller cannot keep reading from it.

If you changed `countNonBlank` to use `try (borrowed)`, the helper would accidentally **close a resource belonging to the caller**, even though the variable name and contract state it is only borrowed. The code might still compile, yet have an incorrect lifecycle. Do not use TWR simply because an IDE suggests “resource has close()”; confirm the owner first.

`String.isBlank()` is used in the code to skip whitespace-only lines and has been available since Java 11; the example runs on Java 17+ as stated.

### 5.1. Returning an Open Resource to the Caller

A factory may intentionally return an `InputStream` for the caller to process on its own:

```java
static java.io.InputStream openOwnedStream(
        java.nio.file.Path path) throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

This is an **illustrative method** placed inside a class. Because the method **transfers ownership to the caller**, it does not wrap the returned stream in its own TWR. The caller must write:

```java
try (java.io.InputStream owned = openOwnedStream(path)) {
    // Read from owned...
}
```

This is a snippet, so `path` must be declared beforehand. If you write `try (InputStream stream = ...){ return stream; }`, the stream will be **closed before the caller has a chance to read it**. Do not confuse returning a reference with successfully transferring ownership: an already-closed object does not reopen simply because there is a new caller.

## 6. Which Objects Does TWR Close?

A resource in TWR must have a type implementing `AutoCloseable` or a subtype. `Closeable` is a subtype of `AutoCloseable` with the contract `close() throws IOException`; whereas `AutoCloseable.close()` declares `throws Exception`, and implementations may narrow the exception type or throw no checked exception.

| Common Type | Owner Scope | Notes |
| --- | --- | --- |
| `InputStream`, `OutputStream`, `Reader`, `Writer` | Corresponding I/O processing scope | Closing may release a handle, flush a buffer, or throw `IOException`. |
| `BufferedReader`/`BufferedWriter` | Wrapper-owning scope | Closing a standard wrapper usually **chains down to close the wrapped source**. |
| `FileChannel`, `ZipFile` | File/ZIP operation scope | Do not rely on GC to release handles. |
| `Connection`, `PreparedStatement`, `ResultSet` | JDBC lease/usage scope | Check ownership of the connection and transaction. |
| `Stream<String>` returned by `Files.lines(path)` | File-backed stream processing scope | Close the stream to release the pipeline's I/O resources. |
| `StringReader` | Scope if the caller genuinely owns it | May not hold an OS handle, but closing authority is still determined by contract. |

### 6.1. Wrapper Resources and Chained Closing Effects

A `BufferedReader` may wrap an `InputStreamReader`, which in turn wraps an `InputStream`. With standard I/O wrappers, closing the outer wrapper **typically closes the underlying stream as well**. If a method only **borrows** an `InputStream` yet constructs a wrapper and closes that wrapper, it can end up closing the caller's stream too.

A pattern only appropriate when the method owns the entire pipeline:

```java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
            Files.newInputStream(path),
            StandardCharsets.UTF_8))) {
    // Process reader.
}
```

This is an **illustrative snippet** inside a method, requiring imports and `IOException` handling. Closing `reader` will result in closing the standard wrapped layers underneath. If wrapper construction can fail **after the source stream has already opened**, you need a design that avoids leaking a half-opened stream; however, you should not arbitrarily register both the wrapper and the underlying stream as two independent owners unless the API guarantees multiple closes are safe.

**Do not assume `close()` is idempotent for every `AutoCloseable`.** The interface does not mandate safe behavior on repeated close calls; some implementations may throw an error or trigger side effects.

### 6.2. `System.in`, `System.out`, and Shared Resources

Standard streams usually belong to the process lifecycle. A temporary helper reading from `System.in` **should not** use TWR in a way that closes the standard stream while the application still needs it. `BufferedReader.close()` can also close the underlying `System.in` if the wrapper contains that stream.

For `System.out`/`System.err`, do not close them from a helper as a substitute for `flush()`. If flushing is needed, use the API appropriate to the stream's contract, while ending the lifecycle of shared sources belongs to the application scope.

## 7. File-Backed Streams Must Be Closed After Terminal Operations

`Files.lines(path, UTF_8)` returns a file-backed `Stream<String>`. Calling `count()`/`forEach()` **does not mean** you can skip closing; the handle must be released once the pipeline finishes.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

// Illustrative snippet as a member of a class:
static long countNonBlankLines(Path path) throws IOException {
    try (Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

The method **returns a `long`**, not an already-closed `Stream`. If you need to return an open stream, the factory must return an **unclosed** stream and document that the caller will close it. For straightforward tasks, returning the computed data within the scope is a lower-risk design.

**Important:** not every Java stream holds an OS handle. `Stream.of(...)` or `list.stream()` normally do not require closing to release system resources; `Files.lines`, however, carries a contract to release I/O resources. Do not mechanically wrap every stream in TWR, but do not omit TWR for file-backed streams.

## 8. Primary Exceptions and Suppressed Exceptions

Suppose the body throws an error and `close()` also throws an error. If cleanup is written clumsily in `finally`, the cleanup exception can **mask** the original error. TWR is designed to preserve both:

- **Primary exception**: the error thrown from the body or the relevant execution step.
- **Suppressed exception**: a `close()` error when a primary error already exists; accessed via `Throwable.getSuppressed()`.
- If the body succeeds but multiple resources fail while closing, the exception from the resource **closed first** (in reverse order) can be primary, and errors from subsequent closes are suppressed.

Create the file `CloseFailureDemo.java`:

```java
import java.io.IOException;

public class CloseFailureDemo {
    static final class Noisy implements AutoCloseable {
        private final String name;

        Noisy(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close:" + name);
            throw new IOException("close-" + name);
        }
    }

    public static void main(String[] args) {
        try (Noisy a = new Noisy("A");
             Noisy b = new Noisy("B")) {
            System.out.println("body-fails");
            throw new IllegalStateException("body");
        } catch (Exception ex) {
            System.out.println(
                "primary=" + ex.getClass().getSimpleName()
                + ":" + ex.getMessage());
            System.out.println(
                "suppressed=" + ex.getSuppressed().length);
            for (Throwable failure : ex.getSuppressed()) {
                System.out.println(
                    "suppressed="
                    + failure.getClass().getSimpleName()
                    + ":" + failure.getMessage());
            }
        }

        try (Noisy c = new Noisy("C");
             Noisy d = new Noisy("D")) {
            System.out.println("body-ok");
        } catch (IOException ex) {
            System.out.println(
                "primary-close=" + ex.getMessage());
            System.out.println(
                "secondary-close="
                + ex.getSuppressed()[0].getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 CloseFailureDemo.java
java CloseFailureDemo
```

```text
open:A
open:B
body-fails
close:B
close:A
primary=IllegalStateException:body
suppressed=2
suppressed=IOException:close-B
suppressed=IOException:close-A
open:C
open:D
body-ok
close:D
close:C
primary-close=close-D
secondary-close=close-C
```

In the first case, `IllegalStateException("body")` is primary and the two close errors are attached to it in the order `B` then `A`. In the second case, the body succeeds, `D.close()` throws the primary exception, and the error from `C.close()` is attached as suppressed. **TWR still attempts to close the remaining resources** even after one `close()` fails.

Production code needs logging that preserves the stack trace, cause, and suppressed exceptions when diagnosis is required. Do not swallow `IOException` in an empty `catch` block just because “the body finished”.

### 8.1. TWR with `catch` and `finally`

`catch` and `finally` can still appear alongside TWR. **Resources have already been closed (or attempted to be closed) before those `catch`/`finally` blocks run.** `finally` is used for other work such as setting status or emitting metrics, not as a place to repeat closing a resource already managed by TWR.

A new exception thrown from `finally` can mask an exception currently propagating if the code is written poorly. TWR makes cleanup clear; do not recreate the problem by closing the same object in multiple places.

## 9. Closing Timing and Authority in JDBC

In a scope that **acquires a lease** on a connection from a pool:

```java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps =
            conn.prepareStatement("SELECT name FROM users");
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        System.out.println(rs.getString("name"));
    }
}
```

This is **illustrative JDBC code**, requiring an actual `dataSource`/schema/imports. The close order is `rs` → `ps` → `conn`. With a pooled connection, `conn.close()` usually signifies **returning the connection to the pool**, not shutting down the entire pool.

**TWR does not mean transaction management:** if using `setAutoCommit(false)`, business logic must still decide to `commit()` on success and `rollback()` on failure. Do not infer “it closed, therefore the data is committed.” If a helper only **borrows a connection** belonging to the caller's transaction, the helper must not arbitrarily close the connection and end the scope unexpectedly.

With a connection pool, transaction boundaries and resource scope may be managed by a framework; read the framework contract before adding TWR yourself to a connection injected from another layer.

## 10. Java 9+ Allows Referencing Already-Declared Resource Variables

Java 7 syntax looks like:

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
```

Since Java 9, you can write:

```java
BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8);
try (reader) {
    System.out.println(reader.readLine());
}
```

Both are **illustrative snippets** inside a method with imports and `IOException` handling. In the second form, `reader` is a **final or effectively final** variable (not reassigned). TWR still closes the object **before** the statement finishes, even though the variable name `reader` remains in the method's scope.

A notable point to remember: **valid syntax does not change ownership**. If `reader` is a parameter that the method merely borrows from the caller, placing it in `try (reader)` will close a resource **not owned by the method**.

## 11. Closing Timing Summary Table

| What happens | When are resources closed? | What to verify |
| --- | --- | --- |
| `try` body succeeds | Immediately upon leaving the body, before the next statement | A close error can still cause TWR to end with an exception |
| `return` inside the body | Before the caller receives the return value | A close error can prevent the return from completing |
| Body throws an exception | Closed in reverse order before propagating the error | Body exception is primary; close errors are suppressed |
| Second resource fails to initialize | The first already-opened resource is closed | Factories must clean up unhanded-over internal handles |
| Multiple resources fail during close | Still attempts to close all in reverse order | The first close error can be primary; remaining ones are suppressed |
| Method only borrows a resource | Must not close it | The external owner decides when to close |
| Factory returns an open resource | Caller closes it after use | Do not return a resource from a TWR scope that has already closed it |

**`null` resource reference:** TWR does not call `close()` on a `null` resource. However, do not rely on this to construct ambiguous ownership contracts; failure to open needs its own policy.

**Do not assume close can be called multiple times:** `AutoCloseable` does not require idempotence, so having a single owner and a single responsible closing point is a more predictable design.

**Do not treat close as a durability guarantee:** `close()`/flush and `fsync`/transaction commit/protocol acknowledgement are different levels of guarantee depending on the resource type.

## 12. Code Review Checklist

1. **Find the owner:** who opens the resource? Caller, callee, or framework/pool? Is ownership transferred?
2. **Keep scopes short:** can you return computed data instead of returning an open handle?
3. **Check success and failure paths:** does close run on `return`, exceptions, and failure of subsequent resource initialization?
4. **Check dependency order:** which resource needs to be closed before which other resource?
5. **Look for leaks in factories:** does it open partially and throw an exception before returning an object?
6. **Do not close borrowed resources:** especially `System.in`, a connection of an outer transaction, or a stream the caller still uses.
7. **Check wrappers:** does closing the wrapper close the underlying resource, and who owns the underlying resource?
8. **Do not return already-closed objects:** avoid `return reader`/`return stream` from within their own TWR scope.
9. **Watch suppressed exceptions:** logging must preserve cause, stack trace, and suppressed exceptions when cleanup fails.
10. **Do not confuse close with commit/durability:** define separate business steps for commit, rollback, or durable flush.
11. **Check the right version:** `try (variable)` requires Java 9+, `String.isBlank()` requires Java 11+, and the programs here run on Java 17+.
12. **Ensure tests do not only check the happy path:** simulate close failure, open failure, body failure, and close order.

## 13. Practice Exercises

**Exercise 1 — Measure the lifecycle.** Run `ResourceOrderDemo`, predict the `open`/`close` order and the position of the `result=7` line before looking at the output. Explain why `return` does not skip close.

**Exercise 2 — Initialization failure.** Run `AcquisitionFailureDemo`, and try making the error occur on the first resource instead of the second. Which resource is registered with TWR, and which resource is closed?

**Exercise 3 — Borrowed and transferred.** Run `OwnershipDemo`. Why does `countNonBlank` not close the reader? Why is `consumeTransferred` allowed to close it? Describe what goes wrong if the caller still needs to keep reading after calling `consumeTransferred`.

**Exercise 4 — Failure on close.** Run `CloseFailureDemo`, and identify the primary and each suppressed exception. Change one resource so it no longer throws an error on close and compare the output.

**Exercise 5 — File-backed Stream.** Write a method that counts lines containing text using `Files.lines(path, UTF_8)`. Put the terminal operation inside TWR and return only `long`. Explain why you should not return the stream directly from TWR.

**Exercise 6 — JDBC.** Draw an ownership and close-order diagram for `Connection`/`PreparedStatement`/`ResultSet`. If the transaction belongs to the caller, does a helper have the right to close the connection? Write the commit/rollback steps separately.

**Exercise 7 — Contract.** Write JavaDoc for an API taking `InputStream borrowed` and an API returning `InputStream` to the caller. Clearly document the owner, closing obligation, and exception handling. Design a test to detect a helper accidentally closing a borrowed stream.

## 14. Summary

- **Ownership answers “who closes”; TWR answers “when to close”.**
- Every resource in a TWR scope is closed when leaving the scope, **across normal paths, `return`, and exceptions**.
- Multiple resources are initialized left → right; successfully initialized resources are closed **right → left**.
- **Borrowed resources must not be closed by the borrower; transferred resources require a clear contract.** A factory does not close a resource whose ownership it transfers to the caller.
- **Do not return a resource already closed by TWR**, and do not arbitrarily close shared streams or wrappers containing a borrowed stream.
- **Close can throw an error.** When the body fails, close errors typically appear in `getSuppressed()`; when the body succeeds, a close error can become primary.
- **Close does not replace commit/rollback or durability guarantees.**
- `try-with-resources` is a Java 7 technique that **remains current**; Java 9+ allows `try (existingVariable)` when final/effectively final, and modern JDK APIs should be used according to their ownership contracts.

## Official Documentation

- [JLS `14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): initialization order, close, exceptions/suppressed, resource variables.
- [AutoCloseable JavaDoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract, exceptions, and idempotence.
- [Files JavaDoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): file-backed streams and resource lifecycle.