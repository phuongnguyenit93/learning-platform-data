# Closing Rights for `PrintStream` When Wrapping a Shared Stream — Byte Writing and Resource Lifecycle Management

## 1. Objectives

Starting in Java 14, `java.io.PrintStream` provides a convenient method:

```java
void writeBytes(byte[] buf)
```

This method writes **an entire byte array** to `PrintStream` without requiring the caller to catch checked `IOException`. This API **is still supported** in current JDKs. Yet the convenience of the write operation **does not change resource ownership**: a `PrintStream` typically **wraps an underlying `OutputStream`**, and calling `PrintStream.close()` will **flush and close that `OutputStream` as well**.

If the `OutputStream` is **shared** across multiple components — such as `System.out`, a socket output stream, server output, or a stream passed in by a caller — closing the wrapper can **deprive other components of the ability to write**.

A brief example of the mistake to avoid:

```java
// Do NOT do this if your code does NOT own System.out:
try (PrintStream temporary = new PrintStream(
        System.out, true, StandardCharsets.UTF_8)) {
    temporary.writeBytes("Hello".getBytes(StandardCharsets.UTF_8));
}
// temporary.close() has been called automatically,
// and close() closes the System.out it wraps as well.
```

The snippet above illustrates the hazard; it should not be executed directly in a program that needs to keep using the console. This lesson explains **who has the right to close what**, shows safe resource management patterns, and provides a compiled/runnable Java 17+ program for verification.

**After this lesson, you can:**

- Distinguish **owned** streams (created and owned by your code) from **borrowed/shared** streams (lent or shared).
- Precisely understand the relationship between `PrintStream.close()`, `flush()`, and `OutputStream.close()`.
- Use `writeBytes(byte[])` (since Java 14) without accidentally closing the caller's stream.
- Apply `try-with-resources` to genuinely owned resources and use a **non-closing adapter** when a temporary wrapper is needed around a borrowed stream.
- Recognize the limitations of `checkError()`, `autoFlush`, byte encoding, and concurrent writes.
- Design Java APIs with clear resource ownership contracts, backed by tests proving data can still be written after the wrapper finishes.

## 2. Core Principle: Owning a Stream Differs from Having a Reference to It

A method receiving an `OutputStream` parameter is not by default its owner:

```java
void renderReport(OutputStream destination) {
    // destination may be owned by the caller, server, or framework.
}
```

The API contract must state clearly: does the method **only write/flush**, or is the method **responsible for closing**? This is an application design choice, **not something inferred from the parameter having type `OutputStream`**.

### 2.1. Four Common Ownership Scenarios

| Stream Source | Who Usually Owns It? | Should the Caller Close After Writing? |
| --- | --- | --- |
| `Files.newOutputStream(path)` opened by the method itself | The method that created it | **Yes**, typically via `try-with-resources` |
| `OutputStream` passed into a method as borrowed | Caller / external component | **No**, unless the contract transfers ownership |
| `System.out` or `System.err` | Application/JVM environment, shared | **No** in ordinary libraries/helpers |
| Socket output stream or servlet response output managed by a framework | Socket/response owner or framework | **Follow the official lifecycle**; helpers do not close arbitrarily |

**Practical principle:** the party that **creates or receives transferred ownership** of a resource is responsible for closing it. A party that merely **borrows** the stream should write and (if permitted) flush, without terminating someone else's resource.

This rule is an **application contract**, not a Java runtime property: `PrintStream` has no "borrowed" flag to automatically keep the underlying stream open.

### 2.2. Diagram of One Wrapper and One Shared Stream

```text
                        ┌── Component A ── writes via PrintStream A
Shared OutputStream ────┤
                        └── Component B ── writes directly / PrintStream B

If A calls close():
    PrintStream A.close()
        ├── flush()
        └── sharedOutputStream.close()

Consequence: B may become unable to write further even though B did not request close.
```

When multiple wrappers exist, **closing wrapper A does not close only A**, because by `PrintStream.close()`'s contract it also closes **the underlying stream**. A closed stream may throw `IOException` when B writes, or another `PrintStream`-like wrapper may silently set an internal error flag.

**Exception to remember:** some implementations like `ByteArrayOutputStream.close()` do not disable subsequent writes. Because of this, testing solely with `ByteArrayOutputStream` can **mask ownership bugs**; tests should use an `OutputStream` that genuinely rejects writes after `close()`.

## 3. Current Semantics of `PrintStream.close()`

Per Javadoc, `PrintStream.close()` has the contract:

1. Flushes any buffered output of the print stream.
2. Invokes `close()` on the **underlying output stream**.
3. Ends the wrapper's lifecycle; subsequent write operations are no longer reliable and may cause the error state to be set.

```java
PrintStream view = new PrintStream(shared);
view.close(); // Does NOT close only "view"; also closes shared.
```

The snippet is an abstract example with a `shared` variable of type `OutputStream`. Using `new PrintStream(shared)` requires `import java.io.PrintStream;`. This is documented behavior, **not** an arbitrary JDK implementation detail.

### 3.1. `close()` Differs from `flush()`

| Operation | Effect on Wrapper | Effect on Underlying Stream | Means "End Ownership"? |
| --- | --- | --- | --- |
| `print`/`println`/`writeBytes` | Writes content | Passes bytes down to lower layer | No |
| `flush()` | Pushes pending data | Calls `flush()` on underlying stream | **Does not close** |
| `close()` | Closes wrapper | Flushes **and closes underlying stream** | **Yes**, even if caller is not owner |
| `checkError()` | Reads recorded I/O error | May flush if not closed | Not a close operation |

If you only need to ensure data has been pushed past buffers, `flush()` **is not equivalent to** `close()`. Conversely, `flush()` does not guarantee data has been durably written to storage/devices; that depends on the stream and OS.

### 3.2. `autoFlush=true` Does Not Protect a Shared Stream from `close()`

```java
new PrintStream(shared, true, StandardCharsets.UTF_8)
```

The `autoFlush=true` parameter requests automatic flushing in Javadoc-specified cases: after writing a **byte array**, calling `println`, or writing the corresponding newline character/byte. It **does not** mean the wrapper avoids closing the underlying stream, and **does not** mean every `print` call flushes immediately in all cases.

With `writeBytes(buf)`, `autoFlush=true` also triggers a flush after writing the byte array. Use `flush()` deliberately when needed, rather than confusing `autoFlush` with ownership.

### 3.3. `PrintStream` Methods and Checked `IOException`

`PrintStream` is designed so write operations typically **do not throw checked `IOException`**; I/O errors are usually stored in internal state to be checked via `checkError()`.

Specifically:

- `writeBytes(byte[])`: does not declare `throws IOException`, available since **Java 14**.
- `write(byte[], int, int)`: also does not force the caller to catch `IOException`.
- `write(byte[])`: due to its overridden signature, still **declares `throws IOException`**, even though `PrintStream` Javadoc explains the implementation does not actually throw `IOException` on write and instead sets the error flag; to avoid catching checked exceptions, use `writeBytes(buf)` or `write(buf, 0, buf.length)`.
- `PrintStream.close()` does not force callers to declare `IOException`; if the underlying stream fails on close, the I/O condition may be reflected via the error state.

**Consequence:** a failed write on `PrintStream` does not necessarily cause the program to throw an exception immediately. For writes with strict reliability requirements, check `checkError()` or use `OutputStream`/APIs with explicit error reporting directly.

## 4. `writeBytes(byte[])` in a Shared Output Context

`PrintStream.writeBytes(byte[] buf)` writes **all bytes verbatim**. Per Javadoc, it is equivalent to:

```java
printStream.write(buf, 0, buf.length);
```

Signature of `writeBytes`:

```java
public void writeBytes(byte[] buf)
```

Although the API was added in Java 14, the issue of closing the underlying stream **is not a new feature**: `PrintStream.close()` has always closed the underlying stream. Having a convenient byte-writing method **does not change the wrapper's lifecycle**.

Example writing three ASCII bytes:

```java
byte[] bytes = {65, 66, 67};
printStream.writeBytes(bytes); // Bytes 0x41 0x42 0x43: "ABC" in ASCII.
```

This is an **excerpt** with an existing `printStream` variable. The method **does not append a newline**, unlike `println("ABC")`. Byte content is preserved verbatim; it is not re-encoded according to `PrintStream`'s charset.

### 4.1. Distinguishing `writeBytes` from `print(String)`

```java
byte[] utf8 = "Xin chào".getBytes(StandardCharsets.UTF_8);

stream.writeBytes(utf8); // Writes the already-encoded UTF-8 bytes verbatim.
stream.print("Xin chào"); // Encodes text using PrintStream's charset.
```

The illustrative snippet requires `stream` of type `PrintStream` and importing `StandardCharsets`. Raw byte outcomes can differ in text meaning depending on the destination stream's charset/protocol.

If writing a **binary protocol**, `writeBytes` is typically suited for a properly constructed byte array. If writing **text**, choose an explicit charset, such as `StandardCharsets.UTF_8`, to avoid environment-dependent results. Avoid arbitrarily mixing binary and text on the same shared stream if components have different format assumptions.

**Note:** `PrintStream.writeBytes` does not grant closing rights, open/close sockets, hold locks, or synchronize lifecycles. Ownership must be decided **outside the write operation**.

## 5. The `try-with-resources` Mistake on a Borrowed Stream

`PrintStream` is `AutoCloseable`. Therefore:

```java
try (PrintStream view = new PrintStream(
        shared, true, StandardCharsets.UTF_8)) {
    view.writeBytes(bytes);
} // Automatically calls view.close() → closes shared.
```

`try-with-resources` behaves **strictly per the Java specification**: it calls `close()` upon exiting the block. **The bug is not in `try-with-resources`**, but in placing **a wrapper that closes a borrowed resource** inside a lifecycle-managing scope as if it owned the resource.

### 5.1. Owned Case: Using `try-with-resources` Is Right

If a method **opens a file itself** and has full ownership to close it:

```java
Path path = Path.of("report.bin");

try (PrintStream out = new PrintStream(
        Files.newOutputStream(path), false, StandardCharsets.UTF_8)) {
    out.writeBytes(new byte[] {1, 2, 3, 4});
    if (out.checkError()) {
        throw new IllegalStateException("Failed to write report bytes");
    }
} // Closes PrintStream and the file OutputStream created by the method.
```

This is an **excerpt** that must be placed in a method declaring `throws IOException` or handling `IOException` at the `Files.newOutputStream` step, while importing `Path`, `Files`, `PrintStream`, and `StandardCharsets`. The line `new PrintStream(Files.newOutputStream(...))` transfers closing responsibility of the newly created file stream to the wrapper.

**Design remark:** if writing a binary file and wanting `IOException` directly, a simpler way is:

```java
try (OutputStream out = Files.newOutputStream(path)) {
    out.write(new byte[] {1, 2, 3, 4});
}
```

Using `OutputStream` directly is very fitting when `print`/`printf` or `PrintStream.writeBytes` are unnecessary. Depending on the goal, `Files.write(path, bytes)` is even shorter. `PrintStream` has formatting conveniences, yet its error reporting differs and must be understood.

### 5.2. Borrowed Case: Do Not Arbitrarily Close

Example of an API passed a stream from the caller:

```java
static void writeHeader(OutputStream borrowed) throws IOException {
    borrowed.write(new byte[] {0x48, 0x44, 0x52});
    borrowed.flush(); // Flush only if the contract permits.
    // Do not call borrowed.close().
}
```

This is a standalone method in an appropriate class, with `OutputStream` and `IOException` imports. When `PrintStream` is not needed, **using `OutputStream` directly is the cleanest design**: no extra wrapper is created to manage.

If a method **must use `PrintStream`** to print values, safe options are presented next.

## 6. Simplest Solution: Reuse an Existing `PrintStream`

If the caller already provides a `PrintStream`, **do not create another wrapper** unnecessarily:

```java
static void writeStatus(PrintStream borrowed, byte[] bytes) {
    borrowed.writeBytes(bytes);
    borrowed.flush();
    // Caller retains ownership of PrintStream; this method does not close().
}
```

The caller can invoke:

```java
writeStatus(System.out, "Ready".getBytes(StandardCharsets.UTF_8));
```

No `new PrintStream(System.out)`, no `try-with-resources` on a borrowed stream, and closing rights stay with the owner of `System.out`.

**For utility libraries:** accept `PrintStream` directly if the application always uses `PrintStream`, or accept `OutputStream` and write bytes via the `OutputStream` API. Wrapping solely to call `writeBytes` rarely offers benefits commensurate with the risk.

## 7. Solution When a Wrapper Must Close While Keeping the Shared Stream Open: Non-Closing Adapter

If an API needs a **temporary** `PrintStream` because it must use `print`/`printf`/`writeBytes`, we can wrap the borrowed stream with an adapter that **does not forward `close()`**.

Idea:

```text
PrintStream (created by helper, permitted to close)
    |
    v
NonClosingOutputStream (close() only flushes)
    |
    v
Shared OutputStream (owned by caller, stays open)
```

A concise adapter:

```java
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;

final class NonClosingOutputStream extends FilterOutputStream {
    NonClosingOutputStream(OutputStream shared) {
        super(shared);
    }

    @Override
    public void close() throws IOException {
        flush(); // Do NOT call super.close() or out.close().
    }
}
```

Because `FilterOutputStream`'s default `close()` closes the underlying stream, **you must override** `close()` as above. The adapter still lets `flush()` pass down to the shared stream, while **not propagating close**.

Using the adapter:

```java
static void writeWithTemporaryPrintStream(OutputStream shared) {
    try (PrintStream view = new PrintStream(
            new NonClosingOutputStream(shared),
            true, StandardCharsets.UTF_8)) {
        view.writeBytes("payload".getBytes(StandardCharsets.UTF_8));
        if (view.checkError()) {
            throw new IllegalStateException("Could not write payload");
        }
    }
    // view is closed; caller-owned shared remains open.
}
```

This example can live in a class defining `NonClosingOutputStream` with appropriate imports. `PrintStream.close()` still closes **the adapter object** per its contract; the adapter keeps close from reaching **shared**. That makes the helper's ownership contract unambiguous.

### 7.1. The Adapter Does Not Transfer Ownership

**A real owner must** close `shared` when the lifecycle ends. The non-closing adapter only prevents **the borrower from closing prematurely**; it does not replace final cleanup duties.

- In a socket handler, the socket/connection owner manages closing at the end.
- In a web response, the framework manages the output lifecycle.
- For `System.out`, the application/JVM manages it over the process lifetime.
- For a file stream created by the caller, the caller uses `try-with-resources` to close it after all helpers finish writing.

### 7.2. Do Not Accidentally Call `super.close()`

The following is **not** a close shield:

```java
@Override
public void close() throws IOException {
    super.close(); // FilterOutputStream.close() closes underlying.
}
```

To keep the shared stream open, the `close()` implementation **must not** call `super.close()` or `out.close()`. In this lesson's adapter, `flush()` is intentional behavior.

### 7.3. Avoid Creating "No-Op Close" APIs on Real Resources

A non-closing adapter should be used **at the borrowed-resource boundary**, not to turn every stream into "never close." If the owner closes the adapter instead of closing the underlying stream, you risk **leaking file descriptors or sockets**.

The name `NonClosingOutputStream` is meaningful: it is strictly a **view/adapter**, not the primary output resource. The owner must keep a reference to the real stream to call `close()` at the proper time.

## 8. Runnable Java 17+ Program: Demonstrating Ownership, Close Shield, and Write Errors

The example below intentionally builds a `TrackedOutputStream` that **rejects all writes after closing**. This avoids a common misleading test: `ByteArrayOutputStream.close()` does not disable the stream, so testing directly with it alone can create the false impression that `PrintStream.close()` does not close the underlying resource.

The program tests three cases:

1. Directly wrapping a shared stream, then closing `PrintStream` → underlying is closed; further writes are rejected.
2. Wrapping via `NonClosingOutputStream`, closing `PrintStream` → underlying stays open; the owner writes more and finally closes it itself.
3. Underlying stream simulates an `IOException` on write → `PrintStream.writeBytes` does not throw a checked exception, while `checkError()` reports `true`.

Save all code as **`PrintStreamOwnershipDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

public class PrintStreamOwnershipDemo {
    static final class TrackedOutputStream extends OutputStream {
        private final ByteArrayOutputStream data = new ByteArrayOutputStream();
        private boolean closed;

        @Override
        public void write(int b) throws IOException {
            ensureOpen();
            data.write(b);
        }

        @Override
        public void write(byte[] bytes, int off, int len)
                throws IOException {
            ensureOpen();
            data.write(bytes, off, len);
        }

        @Override
        public void flush() throws IOException {
            ensureOpen();
        }

        @Override
        public void close() {
            closed = true;
        }

        private void ensureOpen() throws IOException {
            if (closed) {
                throw new IOException("underlying stream is closed");
            }
        }

        String content() {
            return data.toString(StandardCharsets.UTF_8);
        }

        boolean isClosed() {
            return closed;
        }
    }

    static final class NonClosingOutputStream extends FilterOutputStream {
        NonClosingOutputStream(OutputStream shared) {
            super(shared);
        }

        @Override
        public void close() throws IOException {
            flush(); // Do not close out: ownership stays with caller.
        }
    }

    static final class FailingOutputStream extends OutputStream {
        @Override
        public void write(int b) throws IOException {
            throw new IOException("simulated write failure");
        }
    }

    public static void main(String[] args) throws IOException {
        TrackedOutputStream shared = new TrackedOutputStream();

        try (PrintStream view = new PrintStream(
                shared, true, StandardCharsets.UTF_8)) {
            view.writeBytes("A".getBytes(StandardCharsets.UTF_8));
        }

        boolean writeRejected = false;
        try {
            shared.write('X');
        } catch (IOException expected) {
            writeRejected = true;
        }

        System.out.println("directClosed=" + shared.isClosed());
        System.out.println("directBytes=" + shared.content());
        System.out.println("directWriteRejected=" + writeRejected);

        TrackedOutputStream shared2 = new TrackedOutputStream();

        try (PrintStream view = new PrintStream(
                new NonClosingOutputStream(shared2), true,
                StandardCharsets.UTF_8)) {
            view.writeBytes("B".getBytes(StandardCharsets.UTF_8));
        }

        shared2.write('C');

        System.out.println("shieldClosed=" + shared2.isClosed());
        System.out.println("shieldBytes=" + shared2.content());

        shared2.close();
        System.out.println("ownerClosed=" + shared2.isClosed());

        try (PrintStream failed = new PrintStream(
                new FailingOutputStream(), false,
                StandardCharsets.UTF_8)) {
            failed.writeBytes(new byte[] {65});
            System.out.println("writeErrorFlag=" + failed.checkError());
        }
    }
}
```

### 8.1. Compile/Run

From the directory containing the file, using JDK 17+:

```bash
javac --release 17 PrintStreamOwnershipDemo.java
java PrintStreamOwnershipDemo
```

**Verified output**:

```text
directClosed=true
directBytes=A
directWriteRejected=true
shieldClosed=false
shieldBytes=BC
ownerClosed=true
writeErrorFlag=true
```

### 8.2. Explaining the Seven Output Lines

| Line | Meaning |
| --- | --- |
| `directClosed=true` | Closing `PrintStream` directly closed the underlying `TrackedOutputStream` |
| `directBytes=A` | Byte `A` written before closing remained in the observable buffer |
| `directWriteRejected=true` | Calling `shared.write('X')` after being closed threw `IOException` |
| `shieldClosed=false` | `NonClosingOutputStream.close()` adapter did not forward close to `shared` |
| `shieldBytes=BC` | Wrapper wrote `B`, closed wrapper; owner still wrote `C` successfully |
| `ownerClosed=true` | The owner itself finally closed the real stream |
| `writeErrorFlag=true` | Underlying write `IOException` was reflected by `PrintStream` via `checkError()` |

**Key point:** differing solely by wrapping with an adapter **that does not close the underlying stream**, `PrintStream` can safely use `try-with-resources` for a temporary wrapper while the owner continues managing the real resource's lifecycle.

### 8.3. Why Must We Use `TrackedOutputStream`?

`ByteArrayOutputStream` is a special case: under its current contract, `ByteArrayOutputStream.close()` **has no effect**, and methods can continue being called after close. Hence an example relying solely on `ByteArrayOutputStream` does not reproduce a closed socket/file and fails to prove a wrapper preserves ownership properly.

`TrackedOutputStream` uses `ByteArrayOutputStream` **only as byte storage**, while adding a `closed` flag and `ensureOpen()` to simulate the "reject writes once closed" semantics of a real stream. When testing multi-wrapper code, testing with a close-tracking stream exposes the real risk accurately.

### 8.4. Why Not Close `System.out` in the Demo?

Closing `System.out` mid-test could prevent the status lines printed at the end of the program **from appearing**. Therefore, the demo uses a simulated stream. In real applications, do not wrap `System.out` with a temporary `PrintStream` and auto-close it; use `System.out` directly or a non-closing adapter if genuinely needed.

## 9. Real-World Scenario: `System.out` and `System.err`

### 9.1. Do Not Close Console Streams in Helpers

**Error-prone approach**:

```java
static void printMessage(String text) {
    try (PrintStream out = new PrintStream(System.out)) {
        out.println(text);
    } // out.close() also closes System.out.
}
```

After calling this, other parts of the program may no longer be able to print to the console. `System.setOut(...)` only swaps the standard reference; it does not revive an underlying stream that was closed.

**Correct, simple approach**:

```java
static void printMessage(String text) {
    System.out.println(text); // Does not close System.out.
}
```

If a method receives a `PrintStream` from the caller:

```java
static void report(PrintStream out, String message) {
    out.println(message);
    out.flush();
    // Do not call out.close().
}
```

`report(System.out, "READY")` does not take ownership of `System.out`.

### 9.2. Considerations When Wrapping Standard Streams to Change Charset

If you genuinely need a `PrintStream` with an explicit charset around `System.out`, you can use a non-closing adapter:

```java
try (PrintStream utf8View = new PrintStream(
        new NonClosingOutputStream(System.out),
        true, StandardCharsets.UTF_8)) {
    utf8View.println("Xin chào");
}
```

The snippet requires `NonClosingOutputStream` from section 7 and appropriate imports. Writing UTF-8 **does not guarantee the terminal will display characters properly** if the console environment interprets encodings differently. Align the charset between application and consumer.

Do not create multiple concurrent wrappers with different charsets writing to the same text output stream; output may become unreadable or interleaved.

## 10. Real-World Scenario: Sockets and Response Output

### 10.1. Sockets Belong to the Connection Owner

Suppose a function receives an `OutputStream` from a socket managed by the transport layer:

```java
static void sendHeader(OutputStream socketOut) throws IOException {
    byte[] header = "HDR".getBytes(StandardCharsets.US_ASCII);
    socketOut.write(header);
    socketOut.flush();
    // Do not close socketOut because the caller manages the connection.
}
```

This is a standalone method in a class with appropriate imports. If a `PrintStream` wraps `socketOut` directly and closes, calling `close()` may terminate the connection's output while the protocol still needs to send further data.

**Caution:** a socket output stream may be tied to the socket's lifetime. Calling `close()` on that stream can close the connection per the specific socket contract. Do not treat this operation as merely "closing a view." Let the connection owner decide when to close or half-close per the protocol/transport API.

### 10.2. Framework-Managed Response Output

For servlet or web framework output streams, the owner is typically **the container/framework**. Serialization helpers should write and return; **do not arbitrarily close** unless the framework contract allows it. A function closing output mid-flight can prevent middleware or downstream code from continuing to send the response.

This situation relates directly to **ownership**, not just `PrintStream`; the same rule applies when using `Writer`, `BufferedOutputStream`, `OutputStreamWriter`, or stream wrappers with close chains.

## 11. Distinct Risks When Multiple Wrappers Share One Stream

Suppose A and B both wrap the same stream:

```java
PrintStream a = new PrintStream(shared, true, StandardCharsets.UTF_8);
PrintStream b = new PrintStream(shared, true, StandardCharsets.UTF_8);
```

This is an **excerpt** with `shared` of type `OutputStream`. The risks:

1. **Close propagation**: `a.close()` closes `shared`, potentially preventing `b` from writing further.
2. **Buffering**: each wrapper has its own buffering state; flushing one wrapper may not flush pending content in another wrapper.
3. **Concurrency**: synchronization on each wrapper object **does not mean** wrappers share a single lock, so output from multiple threads/`PrintStream`s can interleave.
4. **Encoding**: two wrappers with different charsets can make text output inconsistent.
5. **Error detection**: an underlying stream error may be represented by one wrapper via `checkError()`, while callers see only "no exception."

**More resilient design:** establish **a single stream owner**, expose a single data-output API or coordinated writer, and clearly specify when to flush/close. If sharing across threads is needed, use synchronization/queuing appropriate for the protocol rather than assuming individual `PrintStream` instances guarantee whole-message atomicity.

A non-closing adapter **solves close propagation**, yet **does not by itself solve** concurrency, encoding, or memory/backpressure.

## 12. `checkError()` and Error Reporting on Write

Per Javadoc, `PrintStream` typically **does not throw checked `IOException`** from write methods; instead it sets an error state. Test example:

```java
static final class FailingOutputStream extends OutputStream {
    @Override
    public void write(int b) throws IOException {
        throw new IOException("simulated write failure");
    }
}

try (PrintStream ps = new PrintStream(
        new FailingOutputStream(), false, StandardCharsets.UTF_8)) {
    ps.writeBytes(new byte[] {65});
    System.out.println("error=" + ps.checkError()); // true
}
```

This illustrative snippet also appears in the complete program, where its output is `writeErrorFlag=true`.

**Why does this check matter?** If writing logs or responses while `PrintStream` hides checked `IOException` in an error flag, the program will not necessarily throw an exception right at `writeBytes`. For critical data, inspect `checkError()` and decide retry/fail/rollback at the proper application layer.

`checkError()` may flush the stream if it is not closed; this is an observational action with an I/O side effect, not a completely side-effect-free variable read. It reports only **the error state known to `PrintStream`**, not replacing end-to-end confirmation that the peer received/durably persisted the data.

**Do not use `checkError()` to infer ownership:** a stream not yet reporting an error can still be closed by another component moments later; conversely, an I/O error need not stem from closing, as it could be due to disk full, network issues, or an underlying writer.

## 13. Designing APIs So Ownership Is Never Misunderstood

### 13.1. Document the Contract Clearly in Method Docs

Example Javadoc for a borrowing API:

```java
/**
 * Writes a record to the supplied destination.
 * The caller retains ownership of destination;
 * this method does not close it.
 */
static void writeRecord(OutputStream destination, byte[] record)
        throws IOException {
    destination.write(record);
}
```

**Why this is good:** the caller knows the method **does not close** the stream. If flushing is desired, document the flush contract clearly because flushing a shared stream can affect another caller's data.

Ownership-transferring APIs should be named/documented explicitly:

```java
/**
 * Writes records and closes the stream supplied to this method.
 * Ownership is transferred for the duration of this call.
 */
static void writeAndCloseOwned(OutputStream owned, byte[] record)
        throws IOException {
    try (OutputStream output = owned) {
        output.write(record);
    }
}
```

This is an illustrative API that **actually closes the parameter**. Do not use this pattern if `owned` is `System.out` or a stream the caller still needs.

### 13.2. Assign Helper Responsibilities by Layer

A helper that **formats bytes** need not decide to close connections. A layer managing **connection/file lifetime** should own closing. Separation of duties:

```text
Owner:
  - Creates OutputStream
  - Defines lifecycle
  - Closes OutputStream at the end

Helper:
  - Receives borrowed OutputStream or PrintStream
  - Writes assigned portion
  - Flushes when contract permits
  - Does not close underlying resource

Optional adapter:
  - Prevents helper/wrapper from closing shared prematurely
  - Owner keeps reference to real resource
```

This structure reduces bugs when swapping transports (file, socket, HTTP response, console) without rewriting every helper.

## 14. Common Mistakes and Fixes

| Mistake | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| `try (PrintStream ps = new PrintStream(System.out))` | Closing wrapper closes shared output | Use `System.out` directly; do not close |
| Helper receives `OutputStream` and arbitrarily creates/closes `PrintStream` | Helper seizes ownership without contract | Avoid wrapper; or use non-closing adapter |
| Adapter calls `super.close()` | `FilterOutputStream.close()` closes underlying | Override `close()` to flush only per design |
| Testing only with `ByteArrayOutputStream` | Its `close()` does not disable writes | Use a tracked stream that actually rejects after close |
| Skipping `checkError()` for critical streams | `PrintStream` may only set error flag | Check errors; consider `OutputStream` API |
| Interpreting `autoFlush=true` as "no need to manage close" | `autoFlush` only controls flushing | Ownership must still be defined |
| Using `print(String)` for binary payloads | Charset transforms text into bytes | Use `writeBytes` with proper `byte[]` |
| Using `writeBytes` for text without considering charset | Raw bytes may mismatch consumer | Align on encoding/protocol |
| Multiple wrappers writing concurrently and closing arbitrarily | Close propagation, interleaving, and separate buffering | Single owner, coordinate writes and close |
| Never closing shared streams out of fear of closing early | Risk of file/socket leaks | Owner closes at end of valid lifecycle |
| Catching `IOException` around `writeBytes` as if it throws checked | API does not declare checked `IOException` | Use `checkError()` or another error-reporting API |
| Treating `close()` as a harmless flush | It also closes underlying | Call `flush()` if you only want to push buffers |

### 14.1. A Bug Easily Masked by the Test Environment

If you write:

```java
ByteArrayOutputStream bytes = new ByteArrayOutputStream();
PrintStream ps = new PrintStream(bytes);
ps.close();
bytes.write(42); // ByteArrayOutputStream still allows writes.
```

This **does not prove `ps.close()` did not call `bytes.close()`**. `ByteArrayOutputStream` is designed to keep functioning after `close()`. Do not take this special case as a general contract for files, sockets, and other streams.

### 14.2. A Bug Easily Masked by the `PrintStream` Type

If a method is called on a closed `PrintStream`:

```java
ps.writeBytes(new byte[] {1, 2, 3});
```

Seeing no checked exception **does not prove the bytes were written successfully**. When investigating, inspect `ps.checkError()` and the underlying stream state. However, you should not try to keep using a closed wrapper as normal workflow.

## 15. Scenario Exercises

**Exercise 1.** A library receives `System.out` and runs:

```java
try (PrintStream p = new PrintStream(System.out)) {
    p.println("done");
}
```

**Question:** Why might `System.out.println("next")` elsewhere stop working?

**Answer:** `PrintStream.close()` is called upon leaving `try`, and it closes the underlying stream — which is `System.out` wrapped by the wrapper.

**Exercise 2.** A caller opens a file with `Files.newOutputStream` and passes that stream to a helper. Should the helper close it?

**Answer:** If the helper only **borrows** it, no. The caller closes the file at the end of its lifecycle. Only if the contract specifies **ownership transfer** is the helper responsible for closing.

**Exercise 3.** Does `autoFlush=true` prevent `PrintStream.close()` from closing a shared stream?

**Answer:** No. `autoFlush` controls flushing when writing byte arrays/newlines/`println`; it does not interfere with close propagation.

**Exercise 4.** Why can `new PrintStream(new NonClosingOutputStream(shared))` use `try-with-resources` while keeping `shared` open?

**Answer:** `PrintStream.close()` invokes the adapter's `close()`, but the adapter overrides it to only flush and **does not call `shared.close()`**. The owner retains closing rights over `shared`.

**Exercise 5.** If the wrapper fails to write because the underlying throws `IOException`, does `writeBytes` force the caller to catch `IOException`?

**Answer:** No. The `writeBytes(byte[])` method does not declare checked `IOException`. Check errors via `checkError()` or use an `OutputStream` API directly as appropriate.

**Exercise 6.** Why can testing ownership with `ByteArrayOutputStream` give the impression that "everything is fine"?

**Answer:** `ByteArrayOutputStream.close()` is a no-op; tests should use a tracked stream with a close flag that rejects writes after closing.

**Exercise 7.** Two `PrintStream`s wrap the same socket output; can each stream close independently while keeping the socket alive?

**Answer:** Not by default. Closing one wrapper closes the underlying stream, which may prevent the connection from writing further. A clear owner and closing rules, or an appropriate non-closing adapter, are needed.

**Exercise 8.** When writing a UTF-8 text message, should you use an encoded byte array or `print(String)`?

**Answer:** Both can work if **charset/protocol agree**. `writeBytes` writes pre-prepared UTF-8 raw bytes, while `print` encodes using `PrintStream`'s configured charset. Do not mix the two without encoding control.

**Exercise 9.** An owned-stream API closed a wrapper, yet the next method sees only `checkError() == false`. What does that prove?

**Answer:** It does not prove the caller is still allowed to write; ownership/lifecycle has still ended. `checkError` reflects error state, not replacing lifecycle contracts.

**Exercise 10.** When should you skip `PrintStream` and use `OutputStream` directly?

**Answer:** When the job is solely writing raw bytes and you want `IOException` reported directly, or when `print`/`println`/`printf` conveniences are not needed.

## 16. Checklist Before Wrapping a Shared Stream

- [ ] Identify whether the resource is **owned** or **borrowed** and state it clearly in API docs.
- [ ] Avoid `try-with-resources` directly on a wrapper that closes a borrowed/shared stream.
- [ ] Know that `PrintStream.close()` will flush **and** close the underlying output stream.
- [ ] For `System.out`/`System.err`, use directly if possible; do not close in helpers.
- [ ] If forced to create a temporary `PrintStream`, use a **non-closing adapter** and test `close()` behavior.
- [ ] Do not forget **the real owner** must close the real resource at the end of its lifecycle.
- [ ] Use `PrintStream.writeBytes(byte[])` for raw bytes; remember the API exists since Java 14 and remains usable.
- [ ] For text, pick an appropriate charset; for binary, do not re-encode automatically.
- [ ] Distinguish `flush()`, `autoFlush`, and `close()`; the first does not substitute for closing ownership.
- [ ] If reliable error reporting is required, check `checkError()` and consider `OutputStream`/`Files` APIs.
- [ ] Test with a stream that tracks `close()` and rejects writes after close, not solely `ByteArrayOutputStream`.
- [ ] If multiple wrappers/threads exist, coordinate write and close ordering; an adapter does not guarantee concurrency by itself.
- [ ] Do not call `super.close()` in a close-shield adapter if you want to keep `shared` open.
- [ ] For socket/framework output, follow the connection/container ownership/lifecycle.
- [ ] Ensure you do not keep a closed wrapper and reuse it in other execution branches.

## 17. Official Documentation and Version Scope

1. [Oracle Java SE 26 — PrintStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html): `writeBytes(byte[])` (since Java 14), `close()` closes underlying, `flush()`, `autoFlush`, and `checkError()`.
2. [Oracle Java SE 21 — PrintStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/PrintStream.html): confirms behavior on LTS JDK and retention of `writeBytes`.
3. [Oracle Java SE 17 — FilterOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/FilterOutputStream.html): default `close()` closes underlying, why non-closing adapters must override.
4. [Oracle Java SE 17 — ByteArrayOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ByteArrayOutputStream.html): `close()` has no effect on methods, avoid using as proof for close propagation.
5. [Oracle Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): lifecycle and automatic `close()` rules.
6. [Oracle Java SE 17 — OutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStream.html): `write`, `flush`, `close`, and `IOException` behavior.
7. [Oracle Java SE 17 — ProcessBuilder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ProcessBuilder.html): building argument lists instead of concatenating shell commands when launching external tools.
