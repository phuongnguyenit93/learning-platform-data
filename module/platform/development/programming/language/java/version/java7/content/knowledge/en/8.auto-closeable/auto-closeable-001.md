# Designing Types with Clear Resource Lifecycles Using AutoCloseable

**Topic:** Java 7 — `AutoCloseable`  
**Lesson:** Designing types with clear resource lifecycles  
**Practical scope:** Java 17+; presents rules and APIs that **remain valid today**, without using finalizer-dependent cleanup patterns or obsolete technologies.

## 1. Why design a lifecycle instead of just calling close()?

A regular Java object can remain alive until the garbage collector reclaims its memory. However, an object managing an **off-heap resource** may hold a file descriptor, socket, file channel, database cursor/connection, native handle, or a subscription. These must be released under a **deterministic-timing contract**, rather than waiting for the garbage collector.

`AutoCloseable` is a small interface in the standard library:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

The snippet above shows the **API signature**, not a standalone runnable class. A type implementing `AutoCloseable` can be used with `try-with-resources`, allowing the JVM to execute the `close()` logic defined by that type when leaving the `try` scope.

However, implementing `AutoCloseable` is **not enough for an API to have a clear lifecycle**. A good design must also answer:

1. **Who creates and who owns?** Is the resource returned to the caller by a factory, created internally by a helper, or merely a reference borrowed from outside?
2. **Which states permit operations?** Can the object be `OPEN`, `CLOSED`, or in an error state after a failed close?
3. **When is it closed?** Upon completing a scope, when a request ends, when a transaction finishes, or during service shutdown?
4. **Can close be called repeatedly?** Does it need to be idempotent, and if `close()` throws an error, is the object still usable?
5. **Does it own dependent resources?** If the object holds multiple resources, what is the release order and how are exceptions preserved?
6. **Which contract is tested?** How do you test the success path, failure path, double close, use-after-close, and failed open?

> The goal of this lesson is to **design a type** that is easy to use correctly and hard to use wrong. `try-with-resources` is the closing mechanism; *ownership* and the *lifecycle contract* decide where that mechanism is applied.

## 2. Common ownership types

| Relationship | Who is responsible for closing? | API Pattern |
| --- | --- | --- |
| **Owned** — the method opens the resource itself | The method itself, unless explicitly transferred | `read(Path)` opens a reader, uses TWR, returns `String` |
| **Transferred** — factory returns an open object | The caller after receiving it successfully | `ReportSession.open(path)` returns `ReportSession implements AutoCloseable` |
| **Borrowed** — callee only borrows the resource | The original caller/owner | `parse(Reader borrowed)` does not close the reader |
| **Shared/framework-owned** | Framework, pool, or application scope | Helper does not arbitrarily close `System.in` or an external transaction's connection |
| **Composite owner** — an object owns multiple handles | The wrapper object is responsible for closing child handles | `ArchiveSession` owns `InputStream` + `ZipFile`, closes in proper order |

Java **does not have a type-level ownership/borrow checker** like some other languages. Therefore, API documentation, scope, field encapsulation, and tests are essential. Parameter names like `borrowed`/`transferred` can aid code readability, but they **do not replace** a JavaDoc contract.

**Rule:** the owner ends the lifecycle; the borrower does not close arbitrarily. If a method accepts an `AutoCloseable` parameter, that **does not automatically** permit the method to call `close()` on the caller's object.

### 2.1. A less error-prone API direction

- **Factory owns initialization:** `MySession.open(config)` opens the resource and **transfers ownership** to the caller.
- **Instance keeps handles private:** do not expose closable internal resources if the caller is not allowed to close them.
- **Operations check state:** `session.read()`/`session.write()` only work while the session is open.
- **close() has a clear contract:** releases resources and puts the object into an unusable state; documents whether repeated close is harmless and which exceptions may occur.
- **Caller controls scope:** `try (MySession session = MySession.open(...)) { ... }` clearly expresses the termination point.

This design fits resources used within a short scope. For resources living across multiple requests, decide on a **larger-scope owner** (for example, an application context) and do not let a single handler arbitrarily close a shared instance.

## 3. Minimal lifecycle: OPEN → CLOSED

Many resource types can be modeled as follows:

```text
       created successfully
              |
              v
            OPEN  -- close() --> CLOSED
              |                   |
              | use()/read()      | use()/read()
              v                   v
       valid operation       clear error
```

Some implementations may need states like `NEW`, `OPENING`, `CLOSING`, `FAILED`, `CLOSED`, but **do not add states unless they serve a real contract**. The goal is simple invariants:

- In `OPEN`, business methods can execute.
- Once `close()` begins ending ownership, business methods must not silently continue using released handles.
- After `CLOSED`, methods requiring the resource must **fail fast** with a clear error (typically `IllegalStateException`), unless the API publishes different behavior.
- A closed state should not automatically transition back to open on the **same object** unless the design intentionally supports reopening; creating a new session is usually clearer.
- Clarify what happens when `close()` **fails**: is the object allowed to continue being used? With multiple handles, it is safer to treat the object as no longer usable and propagate the close error to the caller, though the system may need separate cleanup/diagnostics mechanisms.

### 3.1. Runnable example: an AutoCloseable type with a clear contract

Save `LifecycleTypeDemo.java`:

```java
public class LifecycleTypeDemo {
    static final class ReportSession implements AutoCloseable {
        private final String name;
        private boolean closed;

        ReportSession(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        void append(String text) {
            ensureOpen();
            System.out.println("append:" + name + ":" + text);
        }

        boolean isClosed() {
            return closed;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("session closed");
            }
        }

        @Override
        public void close() {
            if (closed) {
                return;
            }
            closed = true;
            System.out.println("close:" + name);
        }
    }

    public static void main(String[] args) {
        ReportSession session = new ReportSession("daily");

        try (session) {
            session.append("ready");
        }

        try {
            session.append("late");
        } catch (IllegalStateException ex) {
            System.out.println("rejected:" + ex.getMessage());
        }

        session.close();
        System.out.println("isClosed=" + session.isClosed());
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 LifecycleTypeDemo.java
java LifecycleTypeDemo
```

**Exact stdout:**

```text
open:daily
append:daily:ready
close:daily
rejected:session closed
isClosed=true
```

**Design analysis:**

1. `ReportSession implements AutoCloseable` signals that the type has a lifecycle termination point. `close()` here does not declare a checked exception because the illustrative closing logic cannot throw one.
2. The `closed` field is `private`; the caller cannot directly modify the state to bypass checks. `ensureOpen()` is called by operations requiring the resource.
3. `close()` transitions to a terminal state and prints `close:daily` **only once**. This is **idempotence chosen by the class author**; the `AutoCloseable` interface does not require every implementation to be idempotent.
4. `try (session)` uses an already declared and effectively final variable, supported since **Java 9**. Use the equivalent Java 7 syntax: `try (ReportSession session = new ReportSession("daily")) { ... }` if an external reference is not needed.
5. After TWR closes the session, `append("late")` is explicitly rejected. Calling `close()` again produces no action in **this implementation**.

**Limitation:** The example uses **a single thread**. `boolean closed` and calling `ensureOpen()` here **do not guarantee thread-safety** if `append` and `close` are called concurrently. Section 11 explains how to incorporate concurrency into the contract.

## 4. AutoCloseable vs. Closeable

`java.io.Closeable` is a subtype of `AutoCloseable`, commonly used in I/O:

| Characteristic | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Method | `close() throws Exception` | `close() throws IOException` |
| Scope | Many kinds of resources needing cleanup | Primarily I/O resources |
| Checked exception | Interface allows `Exception`; implementations may declare narrower or none | Close contract leans toward `IOException` |
| Repeated close | **Not required** to be idempotent; should be designed safe for repeated calls when reasonable | `Closeable.close()` contract specifies that calling on an already closed resource has no effect |
| TWR | Yes | Yes, because `Closeable extends AutoCloseable` |

**Choose the interface by semantics:** a reader that actually performs I/O can implement `Closeable` to report errors via `IOException`. A session not necessarily tied to I/O can implement `AutoCloseable` and narrow the `close()` signature appropriately.

The `try-with-resources` syntax accepts any type implementing `AutoCloseable`. Do not force every `close()` to throw `Exception` if the implementation knows the exact error type; a narrower signature makes handling easier for callers.

Example:

```java
final class LocalScope implements AutoCloseable {
    @Override
    public void close() {
        // Cleanup produces no checked exception.
    }
}
```

This snippet is an **illustrative class**, not a standalone `main` program. If the variable is held as the concrete type `LocalScope`, `close()` does not require catching a checked exception. If held only as an `AutoCloseable` reference, the visible interface signature remains `throws Exception` and calling/TWR code must handle it accordingly.

## 5. Ownership across method boundaries: borrowed and transferred

A callee can use a resource **without owning** it. The difference lies not in the Java type, but in the method's contract.

Save `OwnershipApiDemo.java`:

```java
public class OwnershipApiDemo {
    static final class SampleSource implements AutoCloseable {
        private final String name;
        private final int[] values;
        private int cursor;
        private boolean closed;

        SampleSource(String name, int... values) {
            this.name = name;
            this.values = values;
            System.out.println("open:" + name);
        }

        int next() {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            return values[cursor++];
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close:" + name);
            }
        }
    }

    // Borrowed: does not close the caller's data source.
    static int sumTwo(SampleSource borrowed) {
        return borrowed.next() + borrowed.next();
    }

    // Ownership transferred: the method is permitted to close the resource.
    static int consumeOwned(SampleSource transferred) {
        try (transferred) {
            return transferred.next();
        }
    }

    public static void main(String[] args) {
        try (SampleSource caller =
                     new SampleSource("caller", 2, 3, 5)) {
            System.out.println("sum=" + sumTwo(caller));
            System.out.println("remaining=" + caller.next());
        }

        SampleSource passed = new SampleSource("passed", 7);
        System.out.println("consumed=" + consumeOwned(passed));

        try {
            passed.next();
        } catch (IllegalStateException ex) {
            System.out.println("after-transfer:" + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 OwnershipApiDemo.java
java OwnershipApiDemo
```

```text
open:caller
sum=5
remaining=5
close:caller
open:passed
close:passed
consumed=7
after-transfer:closed
```

**Reading the design correctly:**

- `sumTwo` only **borrows** `SampleSource`. The caller can still read the next value, and the caller's TWR is responsible for `close()`.
- `consumeOwned` receives ownership **by contract**, uses `try (transferred)`, and closes it before returning the value. After the call, the caller must not treat `passed` as an open resource.
- Compiling `try (transferred)` does not verify correct ownership: if a method names a parameter `borrowed` yet still uses `try (borrowed)`, that can be a serious API bug.
- Because this is a teaching example, it prints logs on open/close. Production code should use appropriate logging/metrics and avoid exposing sensitive data in logs.

**Real APIs should have JavaDoc:**

```java
/**
 * Reads two values without taking ownership.
 * The caller remains responsible for closing the source.
 */
static int sumTwo(SampleSource borrowed) {
    return borrowed.next() + borrowed.next();
}
```

The snippet above presents the contract, not a standalone program. For a method that **transfers ownership**, it should also explicitly document that the callee will close the resource on both success and failure.

## 6. Factory design: do not leak half-opened resources

A class wrapping multiple handles may fail during initialization. If handle A is opened but opening B throws an exception, the caller **has not yet received the wrapper object**, so they cannot close A through the wrapper. The factory/constructor itself must handle cleaning up what was already opened.

### 6.1. Factory safe against partial initialization

Save `SafeFactoryDemo.java`:

```java
public class SafeFactoryDemo {
    static final class Handle implements AutoCloseable {
        private final String name;
        private boolean closed;

        Handle(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        String name() {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            return name;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close:" + name);
            }
        }
    }

    static final class Pair implements AutoCloseable {
        private final Handle left;
        private final Handle right;
        private boolean closed;

        private Pair(Handle left, Handle right) {
            this.left = left;
            this.right = right;
        }

        static Pair open(boolean failSecond) {
            Handle left = new Handle("left");
            try {
                if (failSecond) {
                    System.out.println("attempt:right");
                    throw new IllegalStateException(
                            "cannot-open-right");
                }
                Handle right = new Handle("right");
                return new Pair(left, right);
            } catch (RuntimeException | Error ex) {
                left.close();
                throw ex;
            }
        }

        void work() {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            System.out.println(
                    "use:" + left.name() + "+" + right.name());
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                right.close();
                left.close();
            }
        }
    }

    public static void main(String[] args) {
        try (Pair ok = Pair.open(false)) {
            ok.work();
        }

        try (Pair failing = Pair.open(true)) {
            failing.work();
        } catch (IllegalStateException ex) {
            System.out.println("caught:" + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 SafeFactoryDemo.java
java SafeFactoryDemo
```

```text
open:left
open:right
use:left+right
close:right
close:left
open:left
attempt:right
close:left
caught:cannot-open-right
```

**What to observe:**

1. On the success path, `Pair` is the **sole owner** of both handles. The caller places `Pair` in TWR; `Pair.close()` closes the dependent handle `right` first, then `left`.
2. On the failure path, `right` is not allocated so `Pair` is not created; `left` is still closed **right inside the factory**.
3. `Pair` keeps its constructor `private` to prevent careless callers from creating a wrapper out of two resources owned elsewhere.
4. `Pair.close()` in this example calls the two `Handle.close()` methods directly because the `Handle` implementation **has no exception-throwing path**. With real resources that can fail on close, you need a strategy to attempt closing all and preserve errors per Section 7; do not copy this consecutive-call pattern into a class wrapping arbitrary `AutoCloseable`s.

**Error boundary in the factory:** if `left.close()` can also throw an exception, cleanup errors must not mask the error from opening `right`. You can catch the cleanup error, attach it to the primary cause via `ex.addSuppressed(closeEx)`, and rethrow the primary cause. For APIs using checked exceptions, the factory signature must declare/transform that exact error type and preserve the cause.

## 7. When a class owns multiple resources: close all and preserve errors

An `AutoCloseable` type may contain multiple components, each with a `close()` that can fail. If you only write:

```java
first.close();
second.close();
```

and `first.close()` throws an exception, `second.close()` **might not run**, causing a leak. Therefore, a composite owner should have a policy to release **all components** and return full error information.

A sensible strategy:

1. Transition the wrapper object to a state where **it can no longer be used**.
2. Close components in the reverse dependency order of opening.
3. Save the first exception as the **primary close exception**.
4. Add subsequent close errors to `primary.addSuppressed(...)`.
5. Rethrow primary after attempting to close everything.
6. Do not allow reusing the object after close even if close partially failed.

### 7.1. Runnable example: composite close and suppressed exceptions

Save `CompositeErrorsDemo.java`:

```java
import java.io.IOException;

public class CompositeErrorsDemo {
    static final class Fragile implements AutoCloseable {
        private final String name;
        private final boolean failOnClose;
        private boolean closed;

        Fragile(String name, boolean failOnClose) {
            this.name = name;
            this.failOnClose = failOnClose;
            System.out.println("open:" + name);
        }

        void use() {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            System.out.println("use:" + name);
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;
            System.out.println("close:" + name);
            if (failOnClose) {
                throw new IOException("close-" + name);
            }
        }
    }

    static final class Owner implements AutoCloseable {
        private final Fragile first;
        private final Fragile second;
        private boolean closed;

        Owner(Fragile first, Fragile second) {
            this.first = first;
            this.second = second;
        }

        void work() {
            if (closed) {
                throw new IllegalStateException("owner closed");
            }
            first.use();
            second.use();
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;

            IOException primary = null;
            try {
                second.close();
            } catch (IOException ex) {
                primary = ex;
            }
            try {
                first.close();
            } catch (IOException ex) {
                if (primary == null) {
                    primary = ex;
                } else {
                    primary.addSuppressed(ex);
                }
            }
            if (primary != null) {
                throw primary;
            }
        }
    }

    public static void main(String[] args) {
        try (Owner owner = new Owner(
                new Fragile("one", true),
                new Fragile("two", true))) {
            owner.work();
        } catch (IOException ex) {
            System.out.println("primary:" + ex.getMessage());
            for (Throwable suppressed : ex.getSuppressed()) {
                System.out.println(
                        "suppressed:" + suppressed.getMessage());
            }
        }

        try (Fragile resource = new Fragile(
                "body-resource", true)) {
            resource.use();
            throw new IllegalStateException("body-failed");
        } catch (Exception ex) {
            System.out.println(
                    "body-primary:" + ex.getMessage());
            System.out.println(
                    "body-suppressed:" + ex.getSuppressed().length);
        }
    }
}
```

```bash
javac -encoding UTF-8 CompositeErrorsDemo.java
java CompositeErrorsDemo
```

```text
open:one
open:two
use:one
use:two
close:two
close:one
primary:close-two
suppressed:close-one
open:body-resource
use:body-resource
close:body-resource
body-primary:body-failed
body-suppressed:1
```

**There are two distinct layers of error handling:**

- `Owner.close()` actively aggregates errors when closing the components that **Owner owns**. If `second.close()` throws an error, it still attempts `first.close()`, storing the second error as suppressed. This is logic that the **class author** must write because `AutoCloseable` does not automatically clean up all fields of an object.
- `try (Owner owner = ...)` automatically calls `owner.close()` **once** when leaving scope. If that close throws an exception, the caller receives the exception constructed by `Owner`.
- In the second block, the try body throws `IllegalStateException("body-failed")` and `Fragile.close()` also throws `IOException`. TWR sets the **body error** as primary and the close error as suppressed; it does not lose the initial cause.

**Note on the exception contract:** `Owner.close()` in the example only catches `IOException` because both fields are `Fragile`, whose `Fragile.close()` narrowed its signature to `throws IOException`. If fields only have the general type `AutoCloseable`, the compiler must account for `throws Exception` and possible unchecked `RuntimeException`/`Error`. Production designs need a policy for **all of those error types**, rather than mechanically copying `catch (IOException)` to every composite resource.

**Another limitation:** the example creates two `Fragile` instances via a constructor that does not throw exceptions, so there is no partial initialization step. If replaced with a factory opening files/network resources that can fail mid-way, combine this with the partial-initialization cleanup technique in Section 6.

## 8. Practical example: a file-reading type with clear ownership

A good API can wrap `BufferedReader` into a small class providing business methods, while **not giving the caller direct access to the underlying handle to close arbitrarily**. The factory accepts a `Path`, opens the reader, and transfers closing responsibility to the object; the caller uses TWR on this object.

Save `FileReaderTypeDemo.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileReaderTypeDemo {
    static final class Lines implements AutoCloseable {
        private final BufferedReader reader;
        private boolean closed;

        private Lines(BufferedReader reader) {
            this.reader = reader;
        }

        static Lines open(Path path) throws IOException {
            return new Lines(Files.newBufferedReader(
                    path, StandardCharsets.UTF_8));
        }

        String next() throws IOException {
            if (closed) {
                throw new IllegalStateException("closed");
            }
            return reader.readLine();
        }

        @Override
        public void close() throws IOException {
            if (!closed) {
                closed = true;
                reader.close();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path path = Files.createTempFile(
                "auto-closeable-demo-", ".txt");
        try {
            Files.writeString(
                    path, "alpha\nbeta\n",
                    StandardCharsets.UTF_8);

            Lines lines = Lines.open(path);
            try (lines) {
                System.out.println(lines.next());
                System.out.println(lines.next());
            }

            try {
                lines.next();
            } catch (IllegalStateException ex) {
                System.out.println(
                        "rejected:" + ex.getMessage());
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

```bash
javac -encoding UTF-8 FileReaderTypeDemo.java
java FileReaderTypeDemo
```

```text
alpha
beta
rejected:closed
```

Here `Lines.open(path)` returns an object responsible for closing the reader. The caller uses TWR on `Lines`; upon exiting scope, `Lines.close()` closes `BufferedReader`. Attempting to call `next()` afterward is rejected **before accessing the closed handle**.

- `reader` is a `private final` field: the caller has no right to replace the reader or call `close()` on it directly.
- `closed` is marked **before** calling `reader.close()`: after attempting to close, the object does not allow reading again, even if close throws an error.
- `Files.newBufferedReader` declares `IOException`; therefore `Lines.open` reports the exact open error type.
- `Lines.close() throws IOException` narrows the exception contract to match `BufferedReader`.
- The file is created with `Files.createTempFile` and deleted with `Files.deleteIfExists` in `finally`, **outside** the reader's resource scope; the temp file is just for demonstration testing.

In real applications, you can **read all data or materialize the result** and return immutable data instead of returning a resource object to the caller, if the API only performs a short query. It is not always necessary to write an `AutoCloseable` wrapper for every task; using the standard library directly with TWR can be simpler.

## 9. Designing APIs by owner, not by habit

Compare the signatures:

| Signature | Who closes? | What should be documented in the contract |
| --- | --- | --- |
| `List<String> load(Path path)` | Method, because it opens the resource internally | When the method returns, the resource is closed; the result is independent of the handle |
| `Lines open(Path path)` | Caller | Caller receives ownership of `Lines`; must close via TWR |
| `void process(InputStream borrowed)` | Caller | Method only uses, does not close; does not retain reference after return unless contract allows |
| `Result consume(InputStream transferred)` | Callee | Caller hands over closing rights; method will close on both success and failure |
| `void withConnection(Connection supplied)` | Depends on transaction owner | If framework/caller manages the connection, the method must not close or commit arbitrarily |

**Relationships cannot be safely inferred from Java signatures alone**. Use naming, JavaDoc, and tests. With JDBC, a `Connection.close()` call on a pooled connection typically **returns the connection to the pool** per the pool's contract, rather than closing the entire pool; transaction commit/rollback remains a separate responsibility.

With standard streams like `System.in`/`System.out`, helpers should not close shared sources just because they implement interfaces with `close()`. Also note that wrappers like `BufferedReader` typically **close the underlying stream/reader** when the wrapper is closed. If the underlying resource is borrowed, closing the wrapper may violate ownership.

### 9.1. When is a custom AutoCloseable unnecessary?

Not every type needs a lifecycle:

- Immutable DTOs/records containing only materialized data usually **do not need** `AutoCloseable`.
- `StringReader` or purely in-memory streams may have `close()`, but releasing an OS handle is not always the reason to use them; ownership must still be clear.
- `Stream.of(...)`/`collection.stream()` generally do not hold system resources. Meanwhile `Files.lines(path)` has a file-backed resource and needs the stream closed when done.
- A factory for a one-off operation can often return the final result instead of granting handle ownership to the caller.

**Do not make the API more complex than necessary.** Create a custom `AutoCloseable` type when you genuinely need to represent a session/lease/lifecycle and bind operations to that scope.

## 10. Design mistakes to avoid

### 10.1. Returning a resource from an already closed scope

```java
// Wrong lifecycle; illustrative snippet, not a standalone runnable function:
// static Lines openWrong(Path path) throws IOException {
//     try (Lines result = Lines.open(path)) {
//         return result; // caller receives an already closed object!
//     }
// }
```

If a factory transfers ownership, the factory **must not** close the resource before the caller receives it. Return `Lines.open(path)` directly and document the caller's obligation to close.

### 10.2. Exposing a private handle so both sides think they are the owner

`getReader()` returning an internal reader to the caller so that both the wrapper and the caller can close the reader is a sign of ambiguous ownership. Consider exposing only business operations on the wrapper, or clearly documenting that a **borrowed view**/ownership transfer is returned. Do not assume calling close multiple times is safe.

### 10.3. Relying on finalize or the garbage collector to close

Do not design new resources hoping `finalize()` will be called. Finalization has been **deprecated for removal** and does not guarantee timely cleanup. A `Cleaner`, if used as a last line of defense, **does not replace** explicit close and does not mean closing immediately when business work finishes.

The standard way for scope-owned resources remains `try-with-resources`.

### 10.4. Swallowing close errors or masking business errors

If both body and cleanup fail, do not replace the root cause with a new close error that drops the cause. TWR attaches suppressed exceptions automatically. When writing a composite `close()` manually, aggregate errors and ensure subsequent resources are still attempted to close. If an exception is logged, do not log only `getMessage()` while dropping the stack trace, cause, and suppressed exceptions.

### 10.5. Closing in a helper just because the type implements AutoCloseable

A helper that merely **borrows** a `Reader`/`Connection`/`InputStream` must not create `try (borrowed)` without permission to close. The Java syntax may be valid, but the API contract is wrong. Similarly, closing an underlying resource from a wrapper can indirectly close a borrowed resource.

### 10.6. Allowing operations to use a resource after close without a policy

If most operations rely on a closed handle, check `OPEN` before operating and throw a clear exception. Do not let obscure low-level errors appear far from where the object was closed. Some metadata query methods like `isClosed()` can remain usable after close, provided the contract explicitly defines it.

### 10.7. Assuming close means commit/durability

`close()` does not automatically guarantee a database transaction is committed, data is durably fsynced, or a network peer has received the payload. Do not conflate cleanup with transaction policy without explicit documentation. If commit/rollback exists, separate those concerns and test every failure path.

## 11. Concurrency: can use() and close() run concurrently?

The examples above are intentionally **single-threaded**. For a class shared across multiple threads, this is an API decision that must be published:

- **Thread-confined:** an instance is used from only one thread/scope; simple, often suitable for file readers or short sessions.
- **Externally synchronized:** the caller must ensure operations and `close()` are not called concurrently.
- **Internally synchronized:** the object locks around both operations and close, ensuring an in-progress call does not have its handle closed mid-way.
- **Asynchronous close/cancellation:** requires a separate contract for in-flight operations, wait timeouts, cancellation, waking waiters, and close outcomes.

An *illustrative* example if a `Session` must ensure `read` and `close` do not interleave:

```java
// These methods belong to the same class managing the handle.
// Not a standalone program.
public synchronized String read() throws java.io.IOException {
    ensureOpen();
    return reader.readLine();
}

@Override
public synchronized void close() throws java.io.IOException {
    if (!closed) {
        closed = true;
        reader.close();
    }
}
```

Locking around the **entire operation** (not just the `closed` field) prevents the scenario where thread A checks `!closed` and thread B closes the reader right before A reads. However, synchronization can affect throughput or block callers for a long time when I/O hangs; choose a strategy based on real requirements. **Merely adding `volatile boolean` or `AtomicBoolean` for state does not automatically protect a long operation against concurrent close.**

For resources where a framework manages concurrency, follow the framework's contract instead of applying arbitrary locks.

## 12. Testing lifecycle as a contract

An `AutoCloseable` class should be tested for *state transitions* and exception paths, not just business results:

| Test | Setup | Expected result |
| --- | --- | --- |
| Successful open | Factory creates resource | `OPEN` state, valid operations |
| Normal close | Exit TWR | close executed, handle released, `CLOSED` state |
| Use after close | Call operation after TWR | Clear error, typically `IllegalStateException` |
| Repeated close | Call `close()` a second time | Per implementation contract; if idempotent by choice, no repeated side effects |
| Body throws exception | Operation fails mid-way | TWR still calls close; body cause preserved |
| Close throws exception | Handle reports cleanup error | Exception propagates per signature; observable by caller |
| Body + close both fail | Two concurrent error sources | Body error primary, close error suppressed |
| Second resource open fails | Factory already opened first resource | First resource closed, no leak |
| Multiple components fail on close | Composite owner has two closes throwing | Still attempts closing both, primary/suppressed preserved |
| Borrowed input | Caller passes resource to borrowing helper | Helper does not close, caller can continue using |
| Ownership transfer | Callee receives full rights | Caller does not reuse, callee closes accurately per contract |
| Close concurrent with operation | Two threads | Behavior matches published thread-safety contract |

In automated tests, you can use a fake resource that records the `close()` call count and event order, such as an event list; when needed, configure the fake to proactively throw `IOException` to verify suppressed exceptions. Do not rely on GC or sleeping timeouts to "guess" whether a resource was closed.

**Measuring resource leaks in real environments:** beyond unit tests, monitor file descriptor counts, active connections, open cursors, heap/OS metrics, and timeouts under load. These metrics help verify lifecycle behavior but do not replace source-level contracts.

## 13. Guidelines for writing JavaDoc for AutoCloseable types

For a file-handling or session class, JavaDoc should tell users:

```java
/**
 * A single-owner reader session.
 *
 * <p>The caller owns each session returned by open(Path) and
 * must close it, preferably with try-with-resources.
 * Operations other than isClosed() are invalid after close().
 * close() may throw IOException and does not reopen the session.
 *
 * <p>Instances are not thread-safe; do not call read()
 * concurrently with close().
 */
```

This snippet is an **illustrative JavaDoc**, not a standalone Java file. Clearly state *owner*, *lifecycle*, *exceptions*, and *thread-safety*. If the class has an idempotent close policy or a failed close still leaves the object terminal, document that in JavaDoc as well.

Avoid overly vague statements like "Caller should manage resources appropriately". A good contract directly answers: **who closes, when it must be closed, what remains usable afterward, and what close failure means**.

## 14. Exercises

**Exercise 1 — Reading the state machine:** Run `LifecycleTypeDemo`. Point out when the state transitions to CLOSED; explain why calling `append` after TWR is blocked while `isClosed()` still works. Try removing `ensureOpen()` and state the risk.

**Exercise 2 — Ownership:** Run `OwnershipApiDemo`. Sketch caller/callee responsibilities for `sumTwo` and `consumeOwned`. Try adding TWR inside `sumTwo` and observe whether the code still has the right to read the third element.

**Exercise 3 — Initialization failure:** Run `SafeFactoryDemo`. Make `Pair.open` fail when opening the first handle and when opening the second handle. Identify who can close the handles that were already initialized successfully.

**Exercise 4 — Close failure:** Run `CompositeErrorsDemo`. Why does `Owner.close()` still close `first` even though `second.close()` throws an exception? Which error is primary and which is suppressed? Compare this with the body exception handled by TWR.

**Exercise 5 — File-reading type:** Run `FileReaderTypeDemo`. Change `Lines.next()` to return `Optional<String>` if you want the API to clearly separate EOF from "no line". Keep the close contract intact, and test the use-after-close path.

**Exercise 6 — API documentation:** Write JavaDoc for a method accepting `InputStream borrowed` and a factory `openOwned(Path)`. Clearly describe ownership, scope, exceptions, and whether concurrent use/close is supported.

**Exercise 7 — Testing:** Create a fake `AutoCloseable` that tracks `closeCount`. Write tests verifying single close per the class contract, error on use-after-close, and reverse close order for two resources.

## 15. Final checklist

- A type **only implements AutoCloseable when it genuinely has a resource/lifecycle** needing scoped closure.
- Factory/open methods must clarify who receives ownership; borrowed resources are **not closed by helpers**.
- Internal resources should be **encapsulated as private**; operations check `OPEN` and fail fast after `CLOSED`.
- `close()` releases owned resources in proper dependency order and **preserves errors** when multiple components fail.
- Whether repeated close is safe is an **implementation contract**; do not assume `AutoCloseable` guarantees idempotence.
- When opening multiple resources, **clean up opened parts if a later step fails**, directly inside the factory before returning the object.
- Use caller-side TWR for ownership-transferred resources, avoiding returning resources from a closed TWR.
- The `close()` signature should narrow exceptions where possible; `Closeable` suits I/O resources.
- Thread safety of `use` and `close` must be defined; checking a closed field is insufficient to protect in-flight work.
- Do not rely on `finalize()`, garbage collection, duplicate closes, or the belief that "close equals commit" in place of an explicit lifecycle.

## Official documentation

- [AutoCloseable — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html): `close()` signature, idempotence, and TWR.
- [Closeable — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Closeable.html): contract for I/O resources.
- [JLS §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): how close is invoked and suppressed exceptions.
- [Files — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): opening readers, handling `Path`, and file resources.
