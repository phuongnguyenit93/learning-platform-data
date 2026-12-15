# `AutoCloseable` in Java: Avoiding Accidental Closure of Caller-Owned Resources

## 1. The problem: `close()` does not mean "done using it in this method"

In Java, many objects implement `AutoCloseable`, such as `InputStream`, `OutputStream`, `Reader`, `Writer`, JDBC resources, or custom-defined resources. `try-with-resources` automatically calls `close()` when exiting the block. This is a good way to prevent leaks **when the current code owns and is responsible for closing the resource**.

However, if a method **receives a resource created by the caller that still needs to be used after the call**, closing it automatically can break the processing flow.

```java
static void writeReport(OutputStream output) throws IOException {
    try (OutputStream managed = output) {
        managed.write("hello".getBytes(StandardCharsets.UTF_8));
    }
}
```

This is an **illustrative method** inside a class importing `java.io.OutputStream`, `java.io.IOException`, and `java.nio.charset.StandardCharsets`. Writing it this way causes `output.close()` to be called upon leaving the block, because `managed` and `output` refer to **the same object**. If the caller wants to write more after `writeReport`, the resource may no longer be usable.

**The most important rule: whichever party owns a resource is responsible for deciding when to close it, unless the API contract explicitly states ownership has been transferred.** Java has no static *ownership*-checking mechanism for every `AutoCloseable`; API designers must specify and adhere to this.

This lesson focuses on practices still valid for Java 17+ and modern versions. `AutoCloseable` and `try-with-resources` appeared in Java 7; the `try (existingVariable)` form was added in Java 9 and remains supported today.

## 2. Distinguishing "borrowed", "owned", and "ownership transferred" resources

| Relationship | Who creates or manages the lifecycle? | May the receiving method call `close()` itself? |
| --- | --- | --- |
| **Borrowed / caller-owned**: borrowing a resource | The caller retains ownership | **No**, unless the contract states otherwise |
| **Callee-owned**: opened inside the method | The current method | **Yes**, and should be closed via `try-with-resources` |
| **Ownership transferred**: caller hands over ownership | Responsibility explicitly transferred to receiver | **Yes**; the resource is considered no longer usable by the caller after handoff |
| **Shared/framework-managed**: managed by framework, pool, or another component | Owner defined by the API | Close or return only per the framework's **contract**, never guess |

Example:

```java
// Caller opens and still needs the stream after operations:
OutputStream callerOwned = obtainOutput();
appendText(callerOwned, "first");
appendText(callerOwned, "second");
callerOwned.close();  // caller decides when to finish
```

`obtainOutput()` and `appendText(...)` are illustrative APIs. Under a **borrowed** contract, `appendText` must not close `callerOwned`.

Conversely:

```java
// Method creates and owns it itself:
static void save(Path path, byte[] data) throws IOException {
    try (OutputStream output = Files.newOutputStream(path)) {
        output.write(data);
    }
}
```

This is an **illustrative method** importing `java.nio.file.Files`, `java.nio.file.Path`, `java.io.OutputStream`, and `java.io.IOException`. `save` opens the resource itself, so it **must close the resource whether writing succeeds or fails**.

**Do not determine ownership by asking "is the object an `AutoCloseable`?".** `AutoCloseable` says the object *can be closed*; it does not specify **which side is allowed to close it** in a given API.

## 3. Why can `try-with-resources` close a caller's resource?

### 3.1. Mechanics of `try-with-resources`

```java
try (OutputStream managed = providedOutput) {
    managed.write(65);
}
```

When the body finishes, Java calls `managed.close()` if the reference is non-`null`. This closes the **object**, not merely "deleting the variable name `managed`".

The `managed` variable is simply another reference to `providedOutput`. The `try` block does not create an independent copy of the stream. Consequences:

- `providedOutput` still exists in the caller's scope, yet may **already be closed**.
- The caller subsequently calling `write()` or `flush()` may receive an `IOException` or behavior unsupported by the API.
- If `close()` performs a commit, releases a connection, ends a frame, or returns a connection to a pool, the impact can be far greater than "cannot write anymore".
- Whether the `try` body throws an exception or hits `return`, Java still proceeds to close the registered resource per `try-with-resources` semantics.

Each implementation's `close()` has its own contract; do not assume it is harmless or safe to call repeatedly.

### 3.2. Java 9+ writing `try (providedOutput)` will also close it

```java
static void wrong(OutputStream providedOutput) throws IOException {
    try (providedOutput) {  // Java 9+; providedOutput is effectively final
        providedOutput.write(65);
    }
}
```

This form needs no new variable declaration, yet **still registers the caller's own object for automatic closing**. It does not convert a borrowed contract into an owned one.

**Rule:** For a resource passed in, **do not put it directly into the resource specification** of `try-with-resources` unless the method was given closing responsibility.

### 3.3. An exception being thrown does not change ownership

An author might think "just `close()` in `catch` to clean up on error". However, for a borrowed resource, doing so still violates ownership:

```java
// Wrong handling if output is a caller-owned resource:
try {
    output.write(data);
} catch (IOException e) {
    output.close(); // closes even though caller may still need to inspect/retry
    throw e;
}
```

An error condition does not grant closing rights. A method must honor the borrowed contract on **both the success path and the failure path**; closing and retry policies belong to the owner.

## 4. Indirect closing bugs via wrapper classes

It is not only `try (stream)` that poses a risk. Many wrappers also **close the wrapped resource** when the wrapper itself is closed.

Example:

```java
static void accidentallyClose(OutputStream borrowed) throws IOException {
    try (Writer writer = new OutputStreamWriter(
            borrowed, StandardCharsets.UTF_8)) {
        writer.write("Xin chào");
    }
}
```

This is an **illustrative method** importing `java.io.Writer`, `java.io.OutputStreamWriter`, `java.io.OutputStream`, and `java.nio.charset.StandardCharsets`.

What commonly happens:

1. `borrowed` was opened by the caller; ownership stays with the caller.
2. The method creates an `OutputStreamWriter` to encode characters to bytes.
3. `try-with-resources` closes the **writer**.
4. `writer.close()` also leads to closing the **underlying output stream**.
5. The caller unexpectedly receives a closed stream.

For classes like `FilterOutputStream`, the standard Java API explicitly notes that `close()` typically calls `flush()` and then closes the underlying stream. Other wrappers like `BufferedWriter`, `InputStreamReader`, `BufferedReader`, and `Scanner` also require checking **each class's `close()` contract**; never assume only the wrapper gets closed while the underlying object stays open.

An especially avoidable example:

```java
// WARNING: Do not do this if the program still needs System.in afterward.
try (java.util.Scanner scanner = new java.util.Scanner(System.in)) {
    System.out.println(scanner.nextLine());
}
// Scanner.close() may close the underlying input source if that source is Closeable.
```

This is a **risk-illustration example**, not a suggestion to run in an interactive application. `System.in` is normally a process-wide shared input source. You should also avoid closing `System.out` or `System.err` from a utility method that does not own them.

**Key takeaway:** Ownership must be traced **all the way through wrapper chains**, not based solely on the reference appearing directly inside `try (...)`.

## 5. Correct patterns when a method only borrows a resource

### 5.1. Use directly, do not close

When operations are simple and no wrapper owning auxiliary resources is needed:

```java
static void appendText(OutputStream borrowed, String text)
        throws IOException {
    borrowed.write(text.getBytes(StandardCharsets.UTF_8));
    // borrowed.flush(); // only when contract permits/requires flush
    // Do not call borrowed.close().
}
```

This is an **illustrative method** with corresponding Java imports.

- The method writes data without closing the resource.
- If `write` throws `IOException`, the method propagates the error to the caller; **never close** the stream inside `catch` or `finally`.
- `flush()` and `close()` are distinct operations. Even without closing the stream, `flush()` can affect buffering, performance, and protocol boundaries, so clarify the API contract. A utility API may flush on demand or leave control to the caller.
- Do not automatically call `close()` to "make sure data is written" if closing belongs to the caller.

For methods receiving a `Reader`, `InputStream`, or `Writer`, the borrowed principle is identical: read/write per contract, **never close resources owned by the caller**.

### 5.2. Close only the resources the method genuinely owns

A method can receive a borrowed stream while opening another auxiliary resource itself. In that case, **register only the self-opened resource** in `try-with-resources`:

```java
static void copyWithOwnedInput(Path file, OutputStream borrowedOutput)
        throws IOException {
    try (InputStream input = Files.newInputStream(file)) {
        input.transferTo(borrowedOutput);
    }
    // input was opened by the method: closed.
    // borrowedOutput is owned by the caller: left open.
}
```

This is an **illustrative method for Java 17+** importing `java.nio.file.Files`, `java.nio.file.Path`, `java.io.InputStream`, `java.io.OutputStream`, and `java.io.IOException`. `InputStream.transferTo(OutputStream)` does not close the streams it uses; `try-with-resources` here closes **`input`** opened by the method. The caller decides whether to flush/close `borrowedOutput`.

When copying, **do not confuse management rights over the input file with management rights over the caller's output**.

### 5.3. If intending to take ownership, name and document the contract clearly

```java
static void writeAndClose(OutputStream transferred, byte[] data)
        throws IOException {
    try (OutputStream owned = transferred) {
        owned.write(data);
    }
}
```

This method **actively closes the stream**, so its name/contract must express that responsibility. The caller must not expect to keep using the stream after the method completes.

A "transfer ownership" API should explicitly document:

- Which side closes the resource, including when an exception occurs.
- Whether the caller is allowed to access the resource after transferring ownership.
- If the operation fails, whether ownership reverts or remains the receiver's responsibility to close.
- Whether closing affects underlying resources/connection pools/transactions or other objects.

**Do not rely on the `OutputStream` or `AutoCloseable` type alone and force readers to guess the ownership-transfer contract.**

## 6. When a wrapper is needed: use a controlled "close shield"

Suppose you want to leverage `OutputStreamWriter` for Unicode encoding while keeping the underlying stream open for the caller. One strategy is a **wrapper that blocks closing the underlying stream** (*non-closing wrapper* or *close shield*).

Simple class example:

```java
static final class NonClosingOutputStream extends FilterOutputStream {
    NonClosingOutputStream(OutputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() throws IOException {
        flush(); // proactively flush, DO NOT call super.close()
    }
}
```

The difference from an ordinary `FilterOutputStream` is that `close()` **does not call `super.close()` and does not call `out.close()`**. It only calls `flush()`, so the underlying resource stays open. **Flushing also affects the caller's stream**; use this strategy only when the contract allows flushing when the wrapper finishes.

Usage:

```java
static void appendTextWithWrapper(OutputStream borrowed, String text)
        throws IOException {
    try (Writer writer = new OutputStreamWriter(
            new NonClosingOutputStream(borrowed),
            StandardCharsets.UTF_8)) {
        writer.write(text);
    }
    // writer is closed per its responsibility;
    // NonClosingOutputStream does not close borrowed.
}
```

These are **illustrative component/method snippets**, with complete definitions in the program in the next section.

### Understanding the limits of a close shield

- A close shield prevents **closing the underlying resource** from propagating; it does not undo already read/written data or restore stream position.
- When using buffering wrappers, closing the wrapper may **flush buffered data** to finalize output. You cannot replace closing the wrapper with "do nothing" in every case, because some classes need to finalize encoding/formatting upon close.
- Custom wrappers are appropriate only when thoroughly tested. If a library already provides an officially supported close shield or **leave-open** option, use that API and inspect its contract.
- Some resource classes require real closing behavior to finalize data structures (such as finishing a format with a footer or closing auxiliary resources). **Do not disable `close()` indiscriminately**; block closing only on the **caller-owned delegate**, while allowing upper layers to finish according to their contracts.
- Close shields may need different designs for `InputStream`, `Reader`, `Writer`, or non-stream objects. Do not treat the illustrative `NonClosingOutputStream` class as a "solution for every `AutoCloseable`".

### Additional note for input streams

For `BufferedReader` or `BufferedInputStream`, keeping the underlying stream open **does not guarantee** the read position is preserved: the wrapper may *read-ahead*. Document how much data the method consumes and under what conditions the caller can continue reading, rather than merely saying "does not close".

## 7. Complete Java 17+ program: shielded, buggy, and compared

The following program proves **three contracts**:

1. Methods borrowing a stream write data, or close a wrapper with a close shield, without closing the caller's stream.
2. A method with **transferred ownership** closes the stream.
3. An **erroneous** method closing `OutputStreamWriter` on a borrowed stream also closes the caller's stream.

The fake resource `TrackingOutputStream` actively counts close calls and rejects writes after being closed. This is important because **not every concrete `OutputStream` throws an error when written to after `close()`**; for example, some in-memory streams have a no-op close unlike OS resources. Using a stateful test double accurately catches ownership bugs.

Save everything into the file **`CallerOwnedResourceDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;

public final class CallerOwnedResourceDemo {

    static final class TrackingOutputStream extends OutputStream {
        private final ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        private boolean closed;
        private int closeCalls;

        @Override
        public void write(int value) throws IOException {
            if (closed) {
                throw new IOException("already closed");
            }
            buffer.write(value);
        }

        @Override
        public void flush() throws IOException {
            if (closed) {
                throw new IOException("already closed");
            }
            buffer.flush();
        }

        @Override
        public void close() {
            closeCalls++;
            closed = true;
        }

        boolean isClosed() {
            return closed;
        }

        int closeCalls() {
            return closeCalls;
        }

        String text() {
            return buffer.toString(StandardCharsets.UTF_8);
        }
    }

    static final class NonClosingOutputStream extends FilterOutputStream {
        NonClosingOutputStream(OutputStream delegate) {
            super(delegate);
        }

        @Override
        public void close() throws IOException {
            flush(); // DO NOT call super.close() or out.close()
        }
    }

    static final class FailingOutputStream extends OutputStream {
        private boolean closed;

        @Override
        public void write(int value) throws IOException {
            throw new IOException("write failed");
        }

        @Override
        public void close() {
            closed = true;
        }

        boolean isClosed() {
            return closed;
        }
    }

    static void appendBorrowed(OutputStream borrowed, String text)
            throws IOException {
        borrowed.write(text.getBytes(StandardCharsets.UTF_8));
        borrowed.flush(); // Example contract allows flush; does not close.
    }

    static void appendBorrowedWithWrapper(OutputStream borrowed, String text)
            throws IOException {
        try (Writer writer = new OutputStreamWriter(
                new NonClosingOutputStream(borrowed),
                StandardCharsets.UTF_8)) {
            writer.write(text);
        }
    }

    static void writeOwned(OutputStream owned, String text)
            throws IOException {
        try (OutputStream resource = owned) {
            resource.write(text.getBytes(StandardCharsets.UTF_8));
        }
    }

    static void writeWrongly(OutputStream borrowed) throws IOException {
        try (Writer writer = new OutputStreamWriter(
                borrowed, StandardCharsets.UTF_8)) {
            writer.write("Z");
        }
    }

    public static void main(String[] args) throws IOException {
        TrackingOutputStream caller = new TrackingOutputStream();

        appendBorrowed(caller, "A");
        appendBorrowedWithWrapper(caller, "B");

        System.out.println("borrowed.closed=" + caller.isClosed());
        System.out.println("borrowed.data=" + caller.text());

        appendBorrowed(caller, "C"); // Caller can still continue using it.
        System.out.println("after.reuse=" + caller.text());

        caller.close(); // Owner closes it itself.
        System.out.println("caller.closeCalls=" + caller.closeCalls());

        FailingOutputStream failing = new FailingOutputStream();
        try {
            appendBorrowed(failing, "E");
        } catch (IOException e) {
            System.out.println("failure=" + e.getMessage());
        }
        System.out.println("failure.closed=" + failing.isClosed());

        TrackingOutputStream owned = new TrackingOutputStream();
        writeOwned(owned, "X"); // Ownership transferred to function.
        System.out.println("owned.closed=" + owned.isClosed());
        System.out.println("owned.closeCalls=" + owned.closeCalls());

        TrackingOutputStream accidental = new TrackingOutputStream();
        writeWrongly(accidental); // Intentionally illustrates anti-pattern.
        System.out.println("wrong.closed=" + accidental.isClosed());
        System.out.println("wrong.data=" + accidental.text());

        try {
            appendBorrowed(accidental, "!");
        } catch (IOException e) {
            System.out.println("wrong.reuse=" + e.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac CallerOwnedResourceDemo.java
java CallerOwnedResourceDemo
```

**Exact stdout:**

```text
borrowed.closed=false
borrowed.data=AB
after.reuse=ABC
caller.closeCalls=1
failure=write failed
failure.closed=false
owned.closed=true
owned.closeCalls=1
wrong.closed=true
wrong.data=Z
wrong.reuse=already closed
```

### 7.1. Reading the output by ownership responsibility

- `borrowed.closed=false`: after the borrowed method and close-shielded wrapper finish, the caller's stream is **not closed**.
- `borrowed.data=AB`: both direct writes and writes via `OutputStreamWriter` produced data.
- `after.reuse=ABC`: the caller successfully wrote C afterward, proving stream usage rights were not terminated by the helper method.
- `caller.closeCalls=1`: the caller decides when to close; in this test only one close occurred.
- `failure=write failed` and `failure.closed=false`: when the stream-borrowing operation throws an error, the method **propagates the error without closing the caller's stream**.
- `owned.closed=true` and `owned.closeCalls=1`: proper behavior when the function actually received ownership.
- `wrong.closed=true`: closing `OutputStreamWriter` without a close shield also closed the borrowed stream.
- `wrong.reuse=already closed`: the test double rejects reuse after accidental closure. This message is **behavior defined by `TrackingOutputStream` itself**, not a required message for every `OutputStream` implementation.

The crucial point is that the demo suite verifies **both the success path and the failure path**, rather than just seeing the right data string.

## 8. Testing ownership contracts in projects

### 8.1. Checks to include

| Scenario | If API receives a borrowed resource | If API owns the resource |
| --- | --- | --- |
| Success | Resource remains open; caller can still use it | Resource is closed per contract |
| Method throws error | Does not close caller's resource | Opened resources are cleaned up, exception preserved accurately |
| With wrapper | Closing wrapper **does not close borrowed delegate** | Closes wrapper and delegate if wrapper owns delegate |
| Called multiple times | Does not leave caller's resource closed between calls | Each transferred resource is closed properly |
| With buffer | Flushes per contract, does not decide to close | Flushes/closes per resource contract |
| Caller closes at the end | Exactly one place responsible for terminating use | Caller does not attempt to reuse transferred resource |

In unit tests, a mock object with `closeCalls`, `isClosed`, and exception-simulation capability helps prove behavior. Also assert **non-closure** when receiving borrowed resources; omitting this assertion is a common flaw in tests that only inspect return values.

Illustrative assertions example:

```java
TrackingOutputStream source = new TrackingOutputStream();
appendBorrowed(source, "hello");

if (source.closeCalls() != 0 || source.isClosed()) {
    throw new AssertionError("Borrowed resource was closed");
}

source.write('!');
source.close();
if (source.closeCalls() != 1) {
    throw new AssertionError("Caller should close once");
}
```

This is an **illustrative snippet within the scope of class `CallerOwnedResourceDemo`**, not a standalone program. In projects with JUnit Jupiter, you can use `assertEquals(0, source.closeCalls())`, `assertFalse(source.isClosed())`, `assertDoesNotThrow(...)`, and then verify caller-side closing. You should also test **the failure path of borrowed resources**, because cleanup code in `catch`/`finally` easily violates ownership by accident.

### 8.2. With real streams, assert only what the API guarantees

Do not use plain `ByteArrayOutputStream` to prove a resource **was not closed**: by class contract, its `close()` does not affect subsequent method calls. A test that merely tries writing again to `ByteArrayOutputStream` may fail to detect an unintended `close()` call.

Use a test double that actively records `close()`, or verify states published by the real API. When integration testing with files, sockets, or connections, avoid depending on user files, arbitrary timing, or implementation details not guaranteed by the contract.

### 8.3. Do not close a second time "just to be sure"

`AutoCloseable.close()` does not require every implementation to be idempotent. To prove the caller has closing rights, simply verify the resource is still open and **the caller can perform valid operations**, then close once per contract. Calling `close()` in both callee and caller is not a safe default practice.

## 9. Special cases needing clear ownership decisions

### 9.1. Shared resources

A connection, standard input stream, logger, or pooled resource may be used by multiple components. A utility method should not automatically call `close()` merely because it knows the object implements `AutoCloseable`.

With pooled connections, `close()` may mean **returning the connection to the pool**, rather than closing the physical socket. Even so, that action can make the resource **no longer usable from the caller's reference**. Follow the library's ownership and lease/return contract instead of applying one uniform rule to all objects.

### 9.2. Streams supplied by a framework to callbacks

In web callbacks, jobs, or pipelines, the framework may own the request/response stream. If a helper is passed a framework's `OutputStream`, the helper should normally treat it as **borrowed** unless the framework specifies otherwise. Closing the stream prematurely can terminate the response early, corrupt protocol framing, or prevent other components from writing further.

Similarly, never automatically register `System.in`, `System.out`, or `System.err` in `try-with-resources` inside helpers invoked mid-program lifecycle.

### 9.3. Ownership transfer is part of API design

An API may state "after a successful call, this object belongs to the library", yet must also describe **failure cases**: if the call throws an exception before accepting ownership, which side closes? Without clear rules, both sides might skip closing (leak) or both close (double close). Ownership transfer should have one clear milestone and testable consequences.

### 9.4. `flush()` does not replace `close()` and is not harmless either

For output streams, `flush()` typically pushes buffered data to lower layers, but does not necessarily mean data is durable on disk. `close()` may perform additional cleanup and terminate usage rights. A borrowed method may flush if the contract allows, but should not habitually call flush/close everywhere.

If a wrapper has an encoder or formatter, the wrapper's `close()` may finalize the wrapper's internal state. When designing a close shield, **close the wrapper properly** and block closing only on the **caller's delegate**, without disabling all finishing work of the wrapper class.

## 10. Common mistakes and fixes

| Wrong pattern or assumption | Problem | Right approach |
| --- | --- | --- |
| `try (OutputStream s = borrowed)` in a helper | Registers borrowed resource for auto-close | Only use `try` on resources owned by the helper |
| `try (borrowed)` on Java 9+ | Also closes the caller's same object | Do not put borrowed resources into resource specifications |
| `try (Writer w = new OutputStreamWriter(borrowed, UTF_8))` | Writer's `close()` closes underlying stream | Use a close shield or appropriate leave-open API |
| `catch (IOException e) { borrowed.close(); throw e; }` | Error does not transfer ownership | Propagate error and let caller handle the resource |
| `finally { borrowed.close(); }` | Closes on both success and failure | Close only when helper owns/received transfer |
| "Implementing `AutoCloseable` means helper has closing rights" | Interface does not express ownership | Define an explicit, separate contract |
| "Closing a wrapper never closes the delegate" | Many wrappers cascade close | Check each class's `close()` documentation |
| "Closing the same stream twice is always safe" | No universal idempotence guarantee | One owner, one closing responsibility |
| "Calling `flush()` is equivalent to `close()`" | Different lifecycle meanings | Flush and close per individual contracts |
| "Testing further writes on `ByteArrayOutputStream` is enough" | That class has a largely no-op `close()` | Use a test double tracking close calls |
| "After transferring ownership, caller still has reuse rights" | Transfer contract changed ownership | Caller does not reuse, unless API allows |

## 11. Exercises and answers

**Question 1.** A method receives the caller's `OutputStream out`, and the caller needs to keep writing after the method returns. Should you write `try (out)`?  
**Answer:** No. `try (out)` (Java 9+) calls `out.close()` when exiting the block, violating the borrowed contract.

**Question 2.** Does writing `try (OutputStream local = out)` solve this?  
**Answer:** No. `local` and `out` point to the exact same object, so closing `local` still closes the caller's resource.

**Question 3.** Can closing `OutputStreamWriter` affect the underlying `OutputStream`?  
**Answer:** Yes. Closing the writer typically closes the underlying stream. To keep the caller's stream open, design a wrapper or an API with a leave-open contract.

**Question 4.** If a helper calls `Files.newOutputStream(path)` itself, who is responsible for closing?  
**Answer:** The helper, because it opened and manages that resource's lifecycle itself, unless ownership is explicitly transferred to another component.

**Question 5.** Why test a borrowed helper even when `write()` throws `IOException`?  
**Answer:** Because `catch`/`finally` might contain cleanup code that accidentally closes the caller's resource. An exception does not alter the ownership contract.

**Question 6.** Is a non-closing wrapper always the right solution for every `AutoCloseable`?  
**Answer:** No. You need to understand `close()`'s effect on both wrapper and delegate; some resources require close to finalize formatting, transactions, or internal cleanup. Only block closing the delegate when the contract allows.

**Question 7.** If a borrowed resource was already closed by other code, does the helper guarantee it remains usable?  
**Answer:** No. Guaranteeing "the helper will not close it" **does not replace** the caller's and other components' responsibility to manage lifecycles, synchronize usage, and avoid closing while tasks are still running.

## 12. API review checklist

- [ ] Clearly identified whether each resource is borrowed, owned, or transferred.
- [ ] Method names/docs state who closes the resource and when.
- [ ] Non-owners **never** call `close()` directly, in `catch`, or in `finally`.
- [ ] Borrowed resources are never placed in `try-with-resources`, even via alias variables.
- [ ] Checked `close()` cascading through all constructed wrappers.
- [ ] If a close shield is needed, flush policy and delegate-closing responsibility are clearly decided.
- [ ] Tested the success path: caller can still use the borrowed resource.
- [ ] Tested the failure path: borrowed resource remains unclosed by the helper.
- [ ] Tested ownership-transfer cases: resource is properly cleaned up.
- [ ] Avoided misleading tests on APIs with unobservable `close()` behavior.
- [ ] Documented behavior for shared/framework/connection-pool streams.
- [ ] No duplicate closing or loss of diagnostic exceptions.

## 13. Conclusion and official documentation

**Remember:** `AutoCloseable` and `try-with-resources` are tools for managing resource lifecycles, **not a license for any method to close every resource it receives**. Close resources you own; close a caller's resource only when an **ownership-transfer contract** explicitly says so. Check the entire wrapper chain because a wrapper's `close()` can close its delegate, and test **both success and failure cases** to ensure helpers never accidentally invalidate caller-owned resources.

Standard sources still in use:

- [Java Language Specification 17, §14.20.3 — `try`-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): rules for automatic resource closing and timing.
- [Java SE 17 API — `AutoCloseable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): close contract, exceptions, and lack of idempotence guarantee.
- [Java SE 17 API — `FilterOutputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/FilterOutputStream.html): default `close()` flushes and closes the underlying stream.
- [Java SE 17 API — `OutputStreamWriter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStreamWriter.html): wrapper converting characters to bytes; closing can affect the underlying stream.
- [Java SE 17 API — `InputStream.transferTo(OutputStream)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html#transferTo(java.io.OutputStream)): copy method and rule that it does not close the streams it uses.
