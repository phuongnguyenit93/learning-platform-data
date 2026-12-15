# Error Flag and Checking via `checkError()` When Writing Bytes with `PrintStream`

## 1. Problem: If Writing Bytes Doesn't Throw `IOException`, How Do You Detect Errors?

`java.io.PrintStream` is a wrapper over `OutputStream` for conveniently **writing bytes and printing value representations**. You commonly encounter it in `System.out`, `System.err`, or when creating an output stream to a file/another device. Starting in **Java 14**, `PrintStream` provides the `writeBytes(byte[])` method for writing an entire byte array **without needing to declare or catch checked `IOException` at the call site**.

This convenience **does not guarantee writes will succeed**. By `PrintStream`'s design, I/O errors it detects are typically **not propagated via `IOException`** from write/flush operations. Instead, the object records an internal error state, and the caller must ask:

~~~java
boolean failed = printStream.checkError();
~~~

This is the objective of **"Error Flag and Checking via `checkError()`"** in the **"Convenient Byte Writing"** group:

- Understand how `PrintStream` uses its error flag (*error flag/trouble flag*).
- Know what `checkError()` returning `true`/`false` means.
- Understand why `checkError()` may **invoke flush**, rather than merely reading a boolean variable.
- Know that the error flag is **sticky**, not automatically resetting to `false` after a subsequent successful write.
- Distinguish `writeBytes(byte[])`, `write(byte[], int, int)`, `write(byte[])`, and `print`/`println`.
- Know when to use `OutputStream`/`Files.write` to receive the `IOException` cause directly instead of only checking a flag.
- Practice with a **complete Java 17+ example**, proactively simulating write and flush failures so results are reproducible.

**Version scope:** `checkError()` is a mechanism that predates Java 14; the new addition tied to Java 14 is `PrintStream.writeBytes(byte[])` introduced in **Java 14**. Both continue to be supported in modern JDKs. This lesson describes only currently applicable behavior and APIs, without using legacy techniques or obsolete JVM flags.

## 2. Two Important Characteristics of `PrintStream`

### 2.1. `PrintStream` Wraps an `OutputStream`

~~~java
import java.io.PrintStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

PrintStream ps = new PrintStream(
        someOutputStream, false, StandardCharsets.UTF_8);
~~~

This is an **illustrative snippet inside a method**; `someOutputStream` is an `OutputStream` object supplied by the application.

`PrintStream` can convert Java values to text via `print`, `println`, `printf`, `format`, or write **pre-existing bytes** via `writeBytes`/`write`. Constructors taking a `Charset` avoid relying on the environment's default charset **when printing characters**, yet `writeBytes` **performs no string encoding**: it passes the bytes in the array directly to the underlying stream.

### 2.2. I/O Errors Are Reflected as State

With an ordinary `OutputStream`, the call:

~~~java
output.write(bytes);
~~~

can declare and throw `IOException`, letting the caller know an error occurred and inspect its cause/message. Conversely:

~~~java
printStream.writeBytes(bytes);
boolean failed = printStream.checkError();
~~~

`PrintStream` catches I/O errors per the class contract and updates its error flag. After a write operation, **no exception** from `writeBytes` does not prove the bytes were written successfully.

In particular, because `checkError()` returns a **summary boolean state**, it does not tell you which specific operation failed, how many bytes reached the destination, or the underlying filesystem/network cause.

## 3. Core API: `checkError()`

Signature:

~~~java
public boolean checkError()
~~~

Per the `PrintStream` Javadoc, this method:

1. **Flushes the stream if it is not closed**. Flushing may perform I/O and can itself fail.
2. **Checks the error state** recorded by `PrintStream`.
3. Returns **`true`** if the stream encountered an `IOException` per contract or `setError()` was called; returns **`false`** if no error state has been recorded.

Quick reference table:

| Value | Practical Meaning | Must Not Conclude |
|---|---|---|
| `false` | No corresponding I/O error has been recorded by `PrintStream` at the time of inspection | All bytes are guaranteed synced to disk or acknowledged by the remote system |
| `true` | The stream is in an error state, due to I/O or `setError()` | All bytes were lost, or know exactly which call/error type occurred |

**`checkError()` does not clear the error.** It is not "read and reset" or "clear for next time." Nor is there an automatic reset after a successful write; the flag can remain `true` until `clearError()` is called in a subclass.

### How Is the Error Flag Formed?

~~~text
Application
   |
   +--- ps.writeBytes(data)
   |        |
   |        v
   |   Underlying OutputStream
   |        |
   |   +----+-----------+
   |   |                |
   |  Write succeeds  IOException
   |   |                |
   |   |                v
   |   |         PrintStream saves error
   |   |                |
   +---+----------------+
   |
   v
ps.checkError()
   |
   +-- flush if not closed
   |         |
   |         +-- flush error? => update flag
   |
   v
true or false
~~~

The diagram illustrates the conceptual flow. In Java 17, `InterruptedIOException` has special handling discussed later; do not equate all kinds of interruption with an ordinary `IOException`.

## 4. The "Sticky" Error Flag: Once Failed, Later Checks Still See the Error

Suppose the underlying `OutputStream` fails only on **the first write**, then succeeds on the next. On a `PrintStream` with the same lifecycle:

~~~java
ps.writeBytes(firstBatch);   // First attempt makes OutputStream throw IOException.
boolean a = ps.checkError(); // true

ps.writeBytes(secondBatch);  // Next attempt succeeds.
boolean b = ps.checkError(); // still true
~~~

This is an **illustrative code fragment**, with `ps` and both byte arrays initialized elsewhere. `b` remains `true` because `checkError()` reflects **uncleared error history**, not just the status of the immediately preceding `writeBytes` call.

**Consequences:**

- If processing multiple records with the same `PrintStream`, you cannot call `checkError()` after each record and treat `true`/`false` as **an isolated result per record** once the flag has turned `true`.
- When an error occurs, the application must decide how to handle it: stop writing, report the error, recreate the output stream, perform controlled retries, or switch to an API with exceptions/causes.
- **Do not try to "fix" an I/O condition by clearing the flag.** The error flag is observational data; it does not fix a full disk, permissions, or a broken network connection.

### `setError()` and `clearError()` Are `protected`

`PrintStream` has:

~~~java
protected void setError()
protected void clearError()
~~~

They **are not public APIs** for arbitrary clients to alter the error flag of `System.out` or an active `PrintStream`. A **subclass** can call `setError()` to record an error and `clearError()` to clear the flag.

`clearError()` allows a subsequent `checkError()` call to return `false` **if no new error arises**. However, if the underlying `OutputStream` is still broken or `flush()` fails, `checkError()` can immediately return `true` again. Therefore, do not use `clearError()` as a trick to pretend an error was resolved.

## 5. `checkError()` Can Flush: Why Does This Matter?

Suppose `PrintStream` was created with `autoFlush=false`. In that case:

~~~java
ps.writeBytes(new byte[] { 1, 2, 3 });
boolean failed = ps.checkError();
~~~

Even without calling `ps.flush()` directly, `checkError()` **invokes flush when the stream is not closed**. If the underlying layer only detects failure during flush, the error flag can become `true` **right inside the check call**.

This has two consequences:

1. **`checkError()` is not a pure boolean getter.** It may perform I/O (and may take time, block, or encounter errors).
2. Checking only after write without considering flush behaves differently from a direct `OutputStream` throwing an exception inside `flush()`.

### `autoFlush=true` Does Not Mean All Bytes Are on Disk

With `new PrintStream(out, true, charset)`, per Javadoc, `PrintStream` may auto-flush after **a byte array write**, after `println`, or after writing a newline character/byte `'\n'` depending on the overload. That differs from **durable synchronization to storage devices**.

**Do not confuse `flush()` with `fsync`, `FileChannel.force(...)`, server acknowledgment, or atomic commit.** `flush()` handles buffering per the stream contract; it does not guarantee an application transaction succeeded durably.

### `close()` and `checkError()`

`PrintStream.close()` may attempt to flush/close the underlying layer. If the underlying layer throws `IOException` and `PrintStream` captures it, the error state can become `true`. Calling `checkError()` when the stream is closed **does not keep attempting to flush an already-closed stream**, yet can still read the recorded error state.

Calling `writeBytes` **after closing `PrintStream`** is not a valid write operation; `PrintStream` may set the error flag and `checkError()` reports `true`, as demonstrated in the runnable example.

**Note:** closing a `PrintStream` wrapping `System.out` or `System.err` can close the console stream for the entire process. Do not use `try-with-resources` to close these global streams in ordinary applications.

## 6. Writing Bytes with `writeBytes` Since Java 14

### 6.1. Three Easily Confused Overloads

| API | Capability | Checked `IOException` in Signature | Use When |
|---|---|---|---|
| `PrintStream.writeBytes(byte[])` | Writes entire byte array | **No** | You want concise byte writing with `PrintStream`'s error flag mechanism |
| `PrintStream.write(byte[],int,int)` | Writes an array slice by offset/length | **No** | You want a subrange of bytes without `catch IOException` |
| `PrintStream.write(byte[])` | Writes all bytes, but inherits signature declaring `throws IOException` | **Yes** in signature; `PrintStream` implementation does not throw that I/O `IOException` | API/overload compatibility is required, though call site must still handle checked exception |
| `OutputStream.write(byte[])` | Writes all bytes to a regular stream | **Yes** | Direct I/O exceptions and failure causes are needed |

`PrintStream.writeBytes(byte[])` (since Java 14) has **equivalent semantics** to:

~~~java
ps.write(buf, 0, buf.length);
~~~

On `PrintStream`, neither requires `catch IOException`. Using `writeBytes` makes the intent "write the whole array" clear, avoiding `write(byte[])`'s `throws IOException` signature forcing call sites to handle a checked exception even though `PrintStream`'s implementation catches I/O errors.

### 6.2. Writing Raw Bytes Is Not Printing Text

~~~java
byte[] payload = { 0x41, 0x00, (byte) 0xff };
ps.writeBytes(payload);
~~~

Bytes in the array are passed as raw data. When using `print("A")` or `println("Xin chào")`, characters are converted to bytes using the configured charset. Keep both purposes separate:

- **Binary data:** `writeBytes` or `OutputStream.write`.
- **Text:** `print`/`println` with an explicit charset, or `Writer`/`PrintWriter` when primarily handling characters.

`writeBytes` does not append newlines, encode UTF-8 automatically, attach record lengths, or checksum payloads.

### 6.3. Watch Out for Non-I/O Argument Errors

A null `byte[]` can trigger `NullPointerException` when evaluating `buf.length`. An invalid byte range in `write(buf,off,len)` can trigger `IndexOutOfBoundsException`. These are **unchecked exceptions** caused by invalid calls, **not I/O error states to observe solely via `checkError()`**.

**Do not write code assuming all errors, including programming bugs, turn into `checkError()==true`.** `PrintStream` primarily hides output **I/O** errors; argument/call-site bugs must still be handled properly.

## 7. Complete Java 17+ Program: Success, Write Failure, Flush Failure, and Sticky Flag

The hands-on example below **requires no real file permissions or real network access**. We construct mock `OutputStream` implementations to control failures deterministically, then wrap them with `PrintStream`. This avoids dependencies on OS, file paths, disk space, or network connectivity.

Save as **`PrintStreamCheckErrorDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public final class PrintStreamCheckErrorDemo {
    private static final class FailOnce extends OutputStream {
        int attempts;

        @Override
        public void write(int b) throws IOException {
            if (++attempts == 1) {
                throw new IOException("simulated write failure");
            }
        }
    }

    private static final class FailsOnFlush extends OutputStream {
        int flushCalls;

        @Override
        public void write(int b) { }

        @Override
        public void flush() throws IOException {
            flushCalls++;
            throw new IOException("simulated flush failure");
        }
    }

    private static final class Controllable extends PrintStream {
        Controllable(OutputStream out) {
            super(out, false, StandardCharsets.UTF_8);
        }

        void mark() { setError(); }
        void resetFlag() { clearError(); }
    }

    public static void main(String[] args) {
        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        try (PrintStream ps =
                new PrintStream(sink, false, StandardCharsets.UTF_8)) {
            ps.writeBytes(new byte[] { 0x41, 0x00, (byte) 0xff });
            System.out.println("ok.error=" + ps.checkError());
        }
        System.out.println("ok.hex=" +
                HexFormat.of().formatHex(sink.toByteArray()));

        FailOnce broken = new FailOnce();
        try (PrintStream ps =
                new PrintStream(broken, false, StandardCharsets.UTF_8)) {
            ps.writeBytes(new byte[] { 1 });
            System.out.println("write.error=" + ps.checkError());
            ps.writeBytes(new byte[] { 2 });
            System.out.println("write.sticky=" + ps.checkError());
            System.out.println("write.attempts=" + broken.attempts);
        }

        FailsOnFlush flushOnly = new FailsOnFlush();
        try (PrintStream ps =
                new PrintStream(flushOnly, false, StandardCharsets.UTF_8)) {
            ps.writeBytes(new byte[] { 7 });
            System.out.println("flush.error=" + ps.checkError());
            System.out.println("flush.calls=" + flushOnly.flushCalls);
        }

        try (Controllable ps =
                new Controllable(new ByteArrayOutputStream())) {
            ps.mark();
            System.out.println("marked.error=" + ps.checkError());
            ps.resetFlag();
            System.out.println("cleared.error=" + ps.checkError());
        }

        PrintStream closed = new PrintStream(
                new ByteArrayOutputStream(),
                false, StandardCharsets.UTF_8);
        closed.close();
        closed.writeBytes(new byte[] { 5 });
        System.out.println("closedWrite.error=" + closed.checkError());
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 PrintStreamCheckErrorDemo.java
java PrintStreamCheckErrorDemo
~~~

**Compiled and actually executed standard output:**

~~~text
ok.error=false
ok.hex=4100ff
write.error=true
write.sticky=true
write.attempts=2
flush.error=true
flush.calls=1
marked.error=true
cleared.error=false
closedWrite.error=true
~~~

`HexFormat` is a standard Java 17 API; `HexFormat.of().formatHex(...)` lets us inspect bytes in hex instead of converting binary bytes into a `String` with an unspecified charset.

### Analyzing the Success Part

~~~java
ByteArrayOutputStream sink = new ByteArrayOutputStream();
try (PrintStream ps =
        new PrintStream(sink, false, StandardCharsets.UTF_8)) {
    ps.writeBytes(new byte[] { 0x41, 0x00, (byte) 0xff });
    System.out.println("ok.error=" + ps.checkError());
}
~~~

`ByteArrayOutputStream` holds bytes in memory and does not throw I/O errors under normal circumstances; `checkError()==false`. The original bytes are `0x41`, `0x00`, `0xFF`, so hex is `4100ff`. The byte `0xFF` is not replaced or turned into another character because `writeBytes` does not perform text encoding.

### Analyzing the Write Error

~~~java
@Override
public void write(int b) throws IOException {
    if (++attempts == 1) {
        throw new IOException("simulated write failure");
    }
}
~~~

`FailOnce` intentionally fails on **the first write**, then succeeds on the second. `PrintStream.writeBytes` does not surface `IOException` to the caller and sets the error flag. The next write succeeds, yet `write.sticky=true` — direct evidence of **sticky** behavior. `attempts=2` shows the underlying stream received both write attempts.

**Do not conclude "the second write also failed" just because the flag stays true.** It may simply reflect the earlier error. If you need to distinguish per-record outcomes reliably, choose a different design rather than a single error flag spanning the stream's lifetime.

### Analyzing the Flush Error

`FailsOnFlush` accepts `write(int)` but throws `IOException` in `flush()`. Because we used `autoFlush=false`, `writeBytes(new byte[]{7})` does not auto-flush, and `checkError()` triggers the flush. Hence:

~~~text
flush.error=true
flush.calls=1
~~~

`flush.calls=1` is printed **before the try block closes the stream**; closing the stream may add a subsequent flush/close operation afterward, without changing the already printed output line. This confirms `checkError()` is **an operation capable of causing I/O**, not a side-effect-free getter.

### Analyzing `setError` / `clearError`

`Controllable` is a subclass intended strictly for testing. It can invoke both `protected` methods:

~~~java
void mark() { setError(); }
void resetFlag() { clearError(); }
~~~

After `mark()`, `checkError()` returns `true`; after `resetFlag()`, with a healthy `ByteArrayOutputStream`, `checkError()` returns `false`. **That does not mean you should clear the flag to ignore real I/O errors.** In the example, the error was set artificially to demonstrate `protected` access.

### Analyzing Writing After Close

After `closed.close()`, calling `closed.writeBytes(...)` is handled by `PrintStream` as an operation on a closed stream, and the example produces `closedWrite.error=true`. Closed streams must not be used to send new payloads. Use `try-with-resources` lifecycles for streams your application owns.

## 8. `checkError()` Is Not an Absolute Byte-Delivery Guarantee

Several limitations must be understood when working with files, sockets, or asynchronous systems:

1. **No detailed cause:** `checkError()` returns a boolean, without returning the original `IOException` to inspect file paths, OS error codes, or connection failures.
2. **No count of succeeded bytes:** especially with streams capable of partial writes, the error flag does not report how many bytes reached the destination.
3. **No durability guarantee:** underlying layers may still be buffering; flushing can move data down to lower layers without equaling a durable commit or remote acknowledgment.
4. **Cannot catch failures occurring later:** an asynchronous receiving system can fail after the current `checkError` call has returned `false`.
5. **Cannot detect errors hidden by lower layers:** if another `OutputStream` wrapper swallows errors silently without reporting them, `PrintStream` cannot know what it never received.
6. **Cumulative flag:** `true` may reflect an earlier write, not necessarily the batch currently being checked.
7. **Flushing can block:** avoid calling `checkError()` inside ultra-high-frequency hot loops without considering I/O cost.
8. **Does not replace data integrity checks:** to ensure a payload is intact at the destination, use an appropriate protocol, hash, checksum, transaction, or acknowledgment for your application.

**Practical conclusion:** `PrintStream.checkError` is useful for logging, console, and simple output. For transactions or records that must not be lost, prefer APIs that allow handling `IOException` directly alongside proper durability verification.

## 9. When Should You Use `OutputStream` or `Files` Instead of `PrintStream`?

Comparison:

| Need | Suitable API | Reason |
|---|---|---|
| Printing text to console | `System.out.println(...)` and optionally `System.out.checkError()` | Convenient, available by default |
| Writing a byte array to console | `System.out.writeBytes(bytes)`, then `checkError()` if needed | No checked `IOException` needed, raw byte data |
| Writing a few bytes into `ByteArrayOutputStream` | `writeBytes` or `write` | Simple in-memory task |
| Writing files requiring detailed I/O failure detection | `Files.write(...)` or `Files.newOutputStream(...)` | Provides original `IOException` and stack trace/cause |
| Sending over socket or protocol needing acknowledgment | Appropriate `OutputStream`, plus ACK protocol | Must not treat `checkError()==false` as an ACK |
| Formatting text | `Writer` or `PrintWriter` with explicit `Charset` | Character-oriented API; `PrintWriter` has its own error mechanism |
| Needing file durability | `FileChannel.force(...)` or equivalent storage mechanism | `flush()` does not replace flushing to storage like `force` |

### Direct Error-Reporting `OutputStream` Example

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("output.bin");
byte[] payload = { 1, 2, 3 };

try (OutputStream output = Files.newOutputStream(path)) {
    output.write(payload);
    output.flush();
} catch (IOException ex) {
    System.err.println("Không ghi được output.bin: " + ex.getMessage());
    // Application decides to retry, rollback, or stop work.
}
~~~

This is an **illustrative Java snippet**, run inside a method. `Files.newOutputStream` may throw `IOException` on open; `write`, `flush`, and `close` may also throw `IOException`, so `try-with-resources` surfaces I/O errors across the stream lifecycle. It does not automatically guarantee `fsync`, atomic replace, or peer receipt.

**Advantage:** exceptions carry specific causes, useful for logging, diagnostics, and retry coordination. **Not every `OutputStream` always succeeds or shares identical semantics**, yet the caller has a clear error-handling path.

### Example Still Using `PrintStream` While Enforcing Flag Checks

~~~java
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;

try (PrintStream ps = new PrintStream(
        targetOutputStream, false, StandardCharsets.UTF_8)) {
    ps.writeBytes(payload);

    if (ps.checkError()) {
        throw new IOException("PrintStream đã ghi nhận lỗi I/O");
    }
}
~~~

This is an **illustrative snippet**, with `targetOutputStream` and `payload` already created. It reports when `write` or `flush` fails **before close**, though it does not check errors occurring solely **during close** because the try block closes after exiting its body. For strict requirements, design post-close checking and consider using `OutputStream` directly.

### Note on Checking After Close

If the application owns the stream, you can keep a reference and inspect status after closing:

~~~java
PrintStream ps = new PrintStream(
        targetOutputStream, false, StandardCharsets.UTF_8);
try {
    ps.writeBytes(payload);
} finally {
    ps.close();
}
if (ps.checkError()) {
    throw new IOException("Lỗi ghi hoặc đóng PrintStream");
}
~~~

`targetOutputStream` and `payload` are illustrative variables; the constructor takes an `OutputStream` and appropriate `Charset`. This pattern enables checking the flag after the close lifecycle, though **it still yields only a boolean**, not replacing the original exception like `OutputStream.close()`. And for streams wrapping multiple layers whose underlying logic hides errors, results still depend on what `PrintStream` can observe.

## 10. `System.out`, `System.err`, and Operational Pitfalls

`System.out` and `System.err` are `PrintStream`s. You can write:

~~~java
System.out.println("Hello");
if (System.out.checkError()) {
    // PrintStream recorded an I/O issue on console output.
}
~~~

**This does not force the console to respond to the user.** It merely queries the output stream's state via Java's mechanism. If stdout is piped to another command and the reader closes early, console writes may fail without throwing checked `IOException`; checking `checkError` helps detect recorded failures.

However, there are operational limits:

- **Do not close `System.out`/`System.err`** inside a library method; they are shared process resources.
- If `System.out.checkError()==true`, printing follow-up error messages to **`System.out` itself** may also fail. Consider `System.err` or an independent diagnostic channel, while still handling cases where that channel fails.
- A critical CLI application may need to set a **non-zero exit status** when output errors are detected; `PrintStream` alone does not change the exit code for you.
- If the stream is replaced via `System.setOut(...)`, underlying behavior depends on the new stream; avoid assuming it is always a physical console.
- Do not call `System.out.checkError()` as a substitute for checking outcomes unrelated to I/O.

### How Does `PrintWriter` Differ from `PrintStream`?

`java.io.PrintWriter` also has `checkError()` and error-recording mechanics, but it is a **character-writing** API. It **does not provide `writeBytes(byte[])`**, and `PrintWriter`'s autoFlush rules differ: it typically flushes when calling `println`, `printf`, or `format` as configured, not automatically upon writing a regular newline character.

**Choose by data type:** raw bytes → `PrintStream`/`OutputStream`; text → `Writer`/`PrintWriter`. If direct exceptions are required, use a writer/stream whose write methods declare `IOException`, rather than assuming `PrintWriter` throws I/O errors from every `print`.

## 11. Exceptions and Edge Cases

### 11.1. I/O Errors vs. Programming Errors

`checkError()` is a channel for detecting **I/O errors recorded by `PrintStream`**. It does not replace all exceptions:

- `writeBytes(null)` can throw `NullPointerException`.
- `write(buf, off, len)` with out-of-bounds `off/len` can throw `IndexOutOfBoundsException`.
- `String.format`/`printf` with a malformed format string can throw `IllegalFormatException`.
- Serious runtime errors outside I/O handling can still happen; do not catch `Throwable` and assume everything reduces to the flag.

### 11.2. `InterruptedIOException` Has JDK-Specific Notes

**Java 17** `PrintStream` Javadoc describes that `InterruptedIOException` is handled by **setting the thread's interrupt status** (or equivalent), distinct from marking trouble for ordinary `IOException`s. Java 26 Javadoc describes the `IOException` scope more concisely. Consequently, when handling cancellation/interruption, **do not look only at `checkError()` and treat it as a complete signal for interrupts**; follow the interrupt contract of your running API/JDK.

For instance, handling an interruptible task must check `Thread.currentThread().isInterrupted()` at appropriate boundaries, and avoid clearing the interrupt status arbitrarily. Do not rely on a single simulated `InterruptedIOException` scenario to assume all vendors/JDKs behave identically.

### 11.3. State Across Multiple Output Layers

When a `PrintStream` wraps multiple `OutputStream`/buffer layers, what `checkError` detects depends on errors the lower layers **actually propagate upward**. If an underlying layer swallows exceptions, writes asynchronously, or merely confirms enqueuing, `PrintStream` lacks information to prove bytes were durably consumed.

If the API/architecture requires high reliability, choose an **acknowledgment protocol**, write + fsync/atomic replacement, or domain-level transactions. A boolean error flag does not substitute for those guarantees.

## 12. Checklist for Applying `checkError()`

- [ ] Are you genuinely using `PrintStream`, or `OutputStream`/`PrintWriter`?
- [ ] Do you want to write raw bytes with `writeBytes` or text with `print`/`println`?
- [ ] If using `writeBytes(byte[])`, are you aware it is a Java 14+ API?
- [ ] Is the byte array non-null and are offset/length (if any) valid?
- [ ] Is an explicit charset configured for character-printing portions?
- [ ] Do you understand `checkError()` **can flush**, and thus may block or trigger new errors?
- [ ] Are you checking errors at appropriate boundaries rather than after every byte?
- [ ] Are you avoiding treating `false` as proof of fsync/remote acknowledgment?
- [ ] Are you avoiding treating `true` as failure of **solely** the most recent write?
- [ ] Do you know the flag is sticky and `clearError()` is protected, not to be used to hide errors?
- [ ] Have you accounted for errors occurring only at `close()`?
- [ ] When errors are detected, do you halt/log/set exit status/retry per policy?
- [ ] Are you avoiding closing `System.out`/`System.err` from shared helpers?
- [ ] If the I/O cause is needed, have you considered `OutputStream` or `Files.write`?
- [ ] If running across multiple JDKs, have you considered interruption handling contracts?
- [ ] For critical file/remote output, do you have separate integrity or durability checks?

## 13. Self-Check Questions

**Q1.** Starting in which Java version was `PrintStream.writeBytes(byte[])` supported?

**Answer:** Java 14. The `PrintStream.checkError()` mechanism existed prior to that and continues to be used to inspect the I/O error flag.

**Q2.** Calling `ps.writeBytes(data)` did not throw `IOException`, so is it certain all data was written?

**Answer:** No. `PrintStream` may catch I/O errors and set the flag; inspect `checkError()`, though a `false` result still does not guarantee fsync or remote acknowledgment.

**Q3.** Does `checkError()` only read a boolean or does it do anything else?

**Answer:** If the stream is not closed, it **flushes** and then checks the error state. Thus the check itself can encounter a flush error.

**Q4.** After an error, a subsequent write succeeds. Does `checkError()` automatically return to `false`?

**Answer:** No. The flag is sticky, staying `true` until cleared by a subclass or managed per API; a successful write does not reset it.

**Q5.** Why is `writeBytes(data)` more convenient than `write(data)` when a variable has type `PrintStream`?

**Answer:** `write(byte[])` inherits a signature declaring `throws IOException`, forcing call sites to handle a checked exception. `writeBytes(byte[])` and `write(byte[],0,len)` do not declare checked `IOException` on `PrintStream`, while still reporting writes via the error-flag mechanism.

**Q6.** Does `writeBytes` use the constructor's charset to convert bytes?

**Answer:** No. It writes the exact bytes from the array. The charset is used when `PrintStream` converts **characters** to bytes via `print`/`println`.

**Q7.** Are `setError()` and `clearError()` public?

**Answer:** No, they are **`protected`**. Only Java contexts with appropriate access (such as subclasses) can call them. `clearError` does not automatically repair a broken stream.

**Q8.** If `System.out.checkError()==true`, is printing additional errors to `System.out` reliable?

**Answer:** No. The same output channel may still be broken. Another diagnostic channel or appropriate error-reporting/exit-status mechanism is needed.

**Q9.** Why is `HexFormat` suitable for viewing the `0xFF` byte in the demo?

**Answer:** It displays byte data deterministically as hex, avoiding assuming arbitrary binary bytes are valid text in some charset.

**Q10.** When writing files and needing to know the exact failure cause, what should you choose?

**Answer:** `OutputStream`/`Files.newOutputStream` or `Files.write` with `IOException` handling, because `checkError` returns only a boolean.

**Q11.** Does `checkError()==false` after flush mean the file is safe against power loss?

**Answer:** No. Stream flushing does not mean durable flushing to storage devices. Separate durability techniques are needed per requirements.

**Q12.** In the demo, why is `flush.calls=1` even though `ps.flush()` was not called manually?

**Answer:** `ps.checkError()` invokes flush on an open stream. The test prints the flush count **before `try-with-resources` closes the stream**, observing exactly one call at the time of printing.

## 14. Applicable References

- [Oracle Java SE 17 — PrintStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintStream.html): `writeBytes(byte[])` (Since 14), `checkError()`, `setError()`, `clearError()`, `write(...)`, autoFlush, and I/O error handling.
- [Oracle Java SE 26 — PrintStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html): comparison with modern API; notes Javadoc wording differences on `checkError` and interruption.
- [Oracle Java SE 17 — OutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStream.html): byte writing and `IOException` contract of output streams.
- [Oracle Java SE 17 — PrintWriter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintWriter.html): `checkError` method when writing characters and autoFlush differences.
- [Oracle Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): writing files, opening output streams, and exceptions on failure.
- [Oracle Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): standard hex byte formatting, used in Java 17+ programs.
- [Oracle Java SE 17 — ByteArrayOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ByteArrayOutputStream.html): in-memory byte stream for testing.

**Takeaway:** `PrintStream.writeBytes(byte[])` is a convenient raw-byte writing utility since Java 14, yet it **does not throw `IOException` when underlying output encounters I/O errors per `PrintStream`'s design**. To observe errors, use `checkError()`, knowing it **can flush** and returns a **sticky error state**, not a durability confirmation or an isolated per-write result. For critical data needing error causes and reliable handling, prefer `OutputStream`/`Files` along with appropriate integrity and durability checks.
