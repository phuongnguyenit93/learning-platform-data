# Behavior Before and After `close()` and the Resource Contract of Byte Streams (Java 11+)

## 1. The Core Problem: Data Flow and Resource Lifecycle Are Two Different Things

In Java, `InputStream` supplies bytes to read; `OutputStream` accepts bytes to write. Many streams hold finite resources such as file descriptors, sockets, or buffers. Calling `close()` is the action of **ending resource usage under the stream's contract**, not merely signaling "done reading data".

For example, a file read to the end may still be open; conversely, a stream may be closed before all data is read. These two situations differ in resource state and in the outcome of subsequent operations.

Four questions must be answered when using a stream:

1. **Before `close()`**, what are `read()`, `write()`, and `flush()` allowed to do?
2. **After `close()`**, does the specific API permit further operations, and what errors can occur?
3. **Who owns the stream** and is responsible for calling `close()` at the right time?
4. **If processing or closing the stream fails**, how are data and exceptions managed?

From Java 11 through current Java releases, `try-with-resources`, `InputStream`, `OutputStream`, `Closeable`, and `AutoCloseable` remain central concepts. In particular, Java 11 provides two useful factories for testing closing contracts: `InputStream.nullInputStream()` and `OutputStream.nullOutputStream()`.

## 2. Distinguishing OPEN, EOF, CLOSED, and I/O Errors

Consider the following logical states (not a formal state machine implemented identically by every provider):

~~~text
Stream created
      |
      v
  OPEN / USABLE --------- read() returns -1 ---------> EOF observed
      |                                                   |
      |  read/write/flush when contract permits           |  may still be unclosed
      |                                                   |
      +-------------------- close() ----------------------+
                               |
                               v
                            CLOSED
                   resources should be released
~~~

**Key distinctions:**

- `InputStream.read()` returns **a value from 0 to 255**, or **-1** when end of stream (EOF) is reached. `-1` is not a data byte and **does not imply automatically closing the stream**.
- `readAllBytes()` reads remaining bytes until EOF, yet **has no contract to automatically call `close()`** on the stream; the resource remains managed by its owner.
- `available()` only estimates how many bytes can be read or skipped without blocking; **it is not a way to determine file size or reliably check EOF**.
- `close()` can be called even before reading all data or while write buffers still hold bytes. That typically ends stream usability and releases associated resources.
- `IOException` during read/write is an operation error, **distinct** from EOF; the operation may have processed only partial data. Never convert an I/O error into "no more data" by returning a fake `-1`.

Network streams, file streams, memory streams, filter-wrapped streams, or library-created streams differ in detailed behavior. Therefore, you cannot state a blanket rule like "every method throws `IOException` after `close()`". You must consult the contract **of the specific stream class**.

## 3. Contracts from `AutoCloseable`, `Closeable` to Concrete Streams

### `AutoCloseable`: Protocol Auto-Closed by `try-with-resources`

`AutoCloseable` defines `close() throws Exception`. When a resource is declared in `try (...)`, Java automatically invokes `close()` upon exiting the block, **even if the `try` body throws an exception**. Any resource implementing `AutoCloseable` can participate in this mechanism.

However, `AutoCloseable` **does not require `close()` to be idempotent**: calling it multiple times may have side effects. Authors of custom resources are encouraged to make `close()` safe on repeat calls, though you cannot rely on that promise for every implementation.

### `Closeable`: Narrower Contract Tailored for I/O

`java.io.Closeable` extends `AutoCloseable`, with `close() throws IOException`. The `Closeable` contract specifies that **if the stream is already closed, calling `close()` again has no effect**. Still, this is no license to call `read()` or `write()` after closing: continued usability depends on the specific API.

`InputStream` and `OutputStream` implement `Closeable`. The base classes themselves have default no-op `close()` methods; subclasses that actually hold resources define the required behavior. Therefore:

- Do not infer "`close()` does nothing" merely because a variable has type `InputStream`/`OutputStream`.
- Do not infer "`close()` always makes every subsequent operation fail" merely because a variable has type `Closeable`.
- When working through interfaces, **design for a single-use lifecycle**: finish the work, close, and stop using that variable. Class-specific exceptions should be exploited only with clear justification.

### `close()` Can Throw Exceptions

For streams backed by real resources, `close()` can throw `IOException`. Some cleanup steps may have completed before the exception was raised; **do not assume the stream remains open or no data was written**. Treat the outcome as uncertain per contract and handle it at the business boundary.

A custom resource should strive to release underlying resources and mark itself closed even when `close()` fails. Never ignore a `close()` error that might carry information about incomplete writes.

## 4. Concrete Behavior Before and After `close()`

| Stream class / type | Before `close()` | After `close()` | What to remember |
| --- | --- | --- | --- |
| `FileInputStream` or file input via `Files.newInputStream` | Reads bytes from file, may reach EOF | Further reads usually throw `IOException` | EOF does not automatically release the file handle |
| `FileOutputStream` or file output via `Files.newOutputStream` | Writes bytes to file | Further writes usually throw `IOException` | Once closed, cannot "reopen" the same object |
| `BufferedInputStream` | Reads via buffer over source stream | Reading after closing usually fails | Closing the wrapper usually closes the underlying source |
| `BufferedOutputStream` | May hold buffered bytes waiting to be written to target stream | Must not keep writing through closed wrapper | `close()` inherits flush + close downstream |
| `ByteArrayInputStream` | Reads from in-memory byte array | **Still readable**; `close()` has no effect | Exception explicitly noted in this class's API docs |
| `ByteArrayOutputStream` | Writes to in-memory byte buffer | **Buffer still writable/readable**; `close()` has no effect | Do not generalize this exception to all output streams |
| `InputStream.nullInputStream()` (Java 11+) | `read()` returns `-1` because no data exists | `read()` throws `IOException` | EOF while open differs from closed state |
| `OutputStream.nullOutputStream()` (Java 11+) | Accepts and discards bytes | `write(...)` throws `IOException` | Discard stream still has a strict lifecycle |
| Library/provider resources | Per provider API | Per provider API | Read docs and ownership conventions before use |

Statements in the table about files and wrappers represent **practical usage rules to follow**; custom implementations may specify different details. Saying "usually throws" avoids turning standard file stream behavior into a false claim about *every* `InputStream`/`OutputStream`.

### Special Exception for In-Memory Streams

Per official API documentation:

~~~java
ByteArrayInputStream in = new ByteArrayInputStream(new byte[] {65});
in.close();
System.out.println(in.read()); // 65: close has no effect.

ByteArrayOutputStream out = new ByteArrayOutputStream();
out.close();
out.write(66);
System.out.println(out.toString("UTF-8")); // B
~~~

This is an **illustrative snippet** (requires `import java.io.*;` and a method declaring/handling `IOException`). With these memory classes, `close()` has no effect; still, avoid abusing post-close operations if code should stay easy to swap for file/network streams later.

### Java 11's Two `null...Stream()` Factories

~~~java
InputStream empty = InputStream.nullInputStream();
System.out.println(empty.read()); // -1: EOF before close.
empty.close();
// empty.read() -> IOException.

OutputStream sink = OutputStream.nullOutputStream();
sink.write(65); // Byte is discarded.
sink.close();
// sink.write(66) -> IOException.
~~~

This is also **illustrative code**; the commented error lines will fail at runtime unless wrapped in `try/catch` or `throws`. `nullInputStream()` and `nullOutputStream()` remain useful in tests when you want an empty source or a discard sink without temporary files.

## 5. Complete Java 11+ Example: EOF, Close, Memory, Null Streams, and Files

Create file **ByteStreamCloseDemo.java**:

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class ByteStreamCloseDemo {
    public static void main(String[] args) throws IOException {
        byte[] abc = "ABC".getBytes(StandardCharsets.UTF_8);
        try (InputStream in = new ByteArrayInputStream(abc)) {
            System.out.println("firstByte=" + in.read());
            System.out.println("remaining=" +
                    new String(in.readAllBytes(), StandardCharsets.UTF_8));
            System.out.println("eof=" + in.read());
        }
        ByteArrayInputStream memIn = new ByteArrayInputStream(abc);
        memIn.close();
        System.out.println("memoryInputAfterClose=" + memIn.read());

        ByteArrayOutputStream memOut = new ByteArrayOutputStream();
        memOut.write('A');
        memOut.close();
        memOut.write('B');
        System.out.println("memoryOutputAfterClose=" +
                memOut.toString(StandardCharsets.UTF_8));

        try (InputStream empty = InputStream.nullInputStream()) {
            System.out.println("nullInputEOF=" + empty.read());
        }
        InputStream closedEmpty = InputStream.nullInputStream();
        closedEmpty.close();
        boolean closedNullInputThrows = false;
        try {
            closedEmpty.read();
        } catch (IOException expected) {
            closedNullInputThrows = true;
        }
        System.out.println("closedNullInputThrows=" + closedNullInputThrows);

        OutputStream closedSink = OutputStream.nullOutputStream();
        closedSink.write(65);
        closedSink.close();
        boolean closedNullOutputThrows = false;
        try {
            closedSink.write(66);
        } catch (IOException expected) {
            closedNullOutputThrows = true;
        }
        System.out.println("closedNullOutputThrows=" + closedNullOutputThrows);

        Path temp = Files.createTempFile("byte-stream-close-", ".dat");
        try {
            try (OutputStream out =
                    new BufferedOutputStream(Files.newOutputStream(temp))) {
                out.write(abc);
            }
            try (InputStream fileInput = Files.newInputStream(temp)) {
                System.out.println("fileContents=" +
                        new String(fileInput.readAllBytes(),
                                StandardCharsets.UTF_8));
            }

            InputStream closedFile = Files.newInputStream(temp);
            closedFile.close();
            boolean closedFileThrows = false;
            try {
                closedFile.read();
            } catch (IOException expected) {
                closedFileThrows = true;
            }
            System.out.println("closedFileThrows=" + closedFileThrows);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Compile and run with **JDK 11 or later** (if using a newer JDK, `--release 11` verifies Java 11 syntax and APIs):

~~~bash
javac --release 11 ByteStreamCloseDemo.java
java ByteStreamCloseDemo
~~~

**Exact stdout** on a full JDK with permission to create/delete temporary files:

~~~text
firstByte=65
remaining=BC
eof=-1
memoryInputAfterClose=65
memoryOutputAfterClose=AB
nullInputEOF=-1
closedNullInputThrows=true
closedNullOutputThrows=true
fileContents=ABC
closedFileThrows=true
~~~

**Breakdown of each output group:**

1. `firstByte=65` because the first byte of the UTF-8 string `"ABC"` is ASCII `A` (65). `readAllBytes()` returns the remaining `BC`; the next `read()` returns `-1`. Even at EOF, `try-with-resources` still calls `close()` upon leaving the block.
2. `memoryInputAfterClose=65` and `memoryOutputAfterClose=AB` are **specifically documented behaviors** of `ByteArrayInputStream`/`ByteArrayOutputStream`: `close()` has no effect on these classes.
3. `nullInputEOF=-1` happens while `nullInputStream` is **still open**. After closing, `read()` throws `IOException`, so `closedNullInputThrows` is `true`.
4. `nullOutputStream` discards bytes before closing, yet throws `IOException` when asked to `write(66)` after closing; hence `closedNullOutputThrows=true`.
5. `Files.createTempFile` creates a dedicated file for the run; `BufferedOutputStream` receives the three bytes `ABC`, and the **wrapper's `close()`** flushes them to the file and closes the underlying stream per the filter contract. Reading the file afterward prints `fileContents=ABC`.
6. The file stream from `Files.newInputStream(temp)` rejects reading after `close()`; `closedFileThrows=true`. The `finally` block cleans up only the temporary file the example created. If an earlier I/O operation fails, the program still surfaces/handles the exception.

The example runs standalone, requires no libraries outside the JDK, and creates files only in the environment's temp directory. Output was verified by running on a modern JDK with `javac --release 11`.

## 6. How Does `flush()` Differ from `close()`?

On a buffered `OutputStream`:

- `write(bytes)` may only copy data into **Java's internal buffer**, not yet forwarding everything to the target stream.
- `flush()` requests transferring buffered data toward the destination per the output stream's contract; **it does not close the stream**.
- `close()` ends stream usage and releases resources; wrappers such as `FilterOutputStream` perform `flush` and then invoke `close()` on the underlying stream.
- **`flush()` and `close()` do not guarantee "data is safely committed to physical storage hardware"**. For files, `flush()` may merely push data to the operating system; storage durability requires separate mechanisms such as `FileChannel.force(...)` and crash-safe design.

Example showing the intended order:

~~~java
try (OutputStream out =
        new BufferedOutputStream(Files.newOutputStream(path))) {
    out.write(payload);
    out.flush(); // When the receiver needs to see data before closing.
    // Can continue write(...) inside this block.
} // Automatically calls close(); do not use 'out' after leaving the block.
~~~

This is an **illustrative snippet**, not a standalone program (`path`/`payload` are supplied by the caller). In many cases you simply finish writing and close; manually calling `flush()` right before `BufferedOutputStream`'s `close()` is unnecessary.

**Do not infer** that every `OutputStream` must flush data the same way: the base `OutputStream.flush()` is a no-op by default; each subclass/wrapper defines specific behavior. Even after calling `flush()`, `close()` is still required to release resources.

## 7. Ownership Rules: Who Opens the Stream and Who Is Responsible for Closing It?

There is no mechanical rule saying "whichever method calls `read()` must call `close()`". The **ownership contract** determines closing:

| Situation | Who should close? | Why |
| --- | --- | --- |
| Method calls `Files.newInputStream(path)` itself | The method itself, using `try-with-resources` | The method created the resource and owns its lifecycle |
| Method receives caller's `InputStream` to read | Usually the caller, **unless API contract transfers ownership** | Closing inside the function can break the caller's flow |
| Method receives `OutputStream` to write data | Usually the caller; may `flush()` if contract requests | Caller may need to write additional data |
| Method wraps an owned stream with `BufferedOutputStream` | Close the outermost wrapper | Wrapper normally closes the inner stream |
| Framework supplies response/body stream | Per framework contract | Closing early yourself may truncate the response |
| Shared `System.in`, `System.out` | Normally **never close from helper utilities** | Can disable I/O for the rest of the application |
| `ByteArrayOutputStream` created by the method itself | May omit close since it holds no OS handle | This class defines close as a no-op |

### Case Where the Caller Lends a Stream

Example of a method that only **borrows** `InputStream` and `OutputStream` to copy:

~~~java
static long copyBorrowed(InputStream src, OutputStream dst)
        throws IOException {
    // Do not close src/dst: caller still owns both.
    return src.transferTo(dst);
}
~~~

`InputStream.transferTo(OutputStream)` (since Java 9, works great in Java 11+) reads and transfers bytes to the destination; **it closes neither input nor output**. It may block, or partially complete and then throw `IOException`. The caller must close both resources according to its policy.

Usage with clear ownership:

~~~java
try (InputStream src = Files.newInputStream(sourcePath);
     OutputStream dst = Files.newOutputStream(targetPath)) {
    copyBorrowed(src, dst);
}
~~~

Both snippets are **non-standalone illustrative code**; `sourcePath` and `targetPath` must be created/configured, and writing to the target file must account for overwrite policies. When both streams are declared in `try-with-resources`, Java closes **`dst` then `src`** in reverse declaration order.

### Closing Wrappers and Underlying Streams

For `BufferedOutputStream`, `DataOutputStream`, or many filter streams, closing the wrapper normally **propagates `close()`** down to the wrapped stream. Thus the usual pattern is **closing the outermost wrapper**, avoiding closing the underlying stream before the wrapper flushes.

~~~java
try (OutputStream out =
        new BufferedOutputStream(Files.newOutputStream(path))) {
    out.write(data);
}
~~~

If the underlying stream is a shared resource or **merely borrowed from a caller**, never casually wrap and close a wrapper that will close the underlying stream too. Define clearly: "this function **owns and closes** the stream" or "this function **only borrows, never closes** the stream", and pick a wrapper design to match. Never rely solely on the wrapper's class name; read its `close()` contract.

## 8. `try-with-resources`: Closing at the Right Time, in the Right Order

For streams opened by a method, the standard safe pattern is:

~~~java
try (InputStream in = Files.newInputStream(path)) {
    byte[] data = in.readAllBytes();
    // Process data.
} // Whether try succeeds or throws, close() is still invoked.
~~~

This is **illustrative code**, requiring `path` and `IOException` handling; for very large files, do not use `readAllBytes()` to load everything into memory. Advantages of `try-with-resources`:

1. Resources are closed **upon leaving scope**, even on `return` or exceptions.
2. Multiple resources close in **reverse order** of declaration.
3. An exception from the `try` body is kept as the **primary exception**, while an exception from `close()` becomes a **suppressed exception**, preventing loss of the root cause.
4. If the `try` body completes normally yet `close()` throws, the close error **is not ignored**: it propagates outward per Java's exception rules.

Note: `try-with-resources` guarantees Java **calls** `close()`, not that every hardware device/network/provider will close cleanly or finish writing all data. Inspect exceptions and recover according to business rules.

### Second Example: Primary Exception and Closing Order

Create file **ResourceContractDemo.java**:

~~~java
import java.io.IOException;

public class ResourceContractDemo {
    static class FailingClose implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close failed");
        }
    }
    public static void main(String[] args) throws Exception {
        try (FailingClose resource = new FailingClose()) {
            throw new IllegalStateException("work failed");
        } catch (IllegalStateException e) {
            System.out.println("primary=" + e.getMessage());
            System.out.println("suppressed=" + e.getSuppressed().length);
            System.out.println("suppressedMessage=" +
                    e.getSuppressed()[0].getMessage());
        }

        try (AutoCloseable first = () -> System.out.println("close first");
             AutoCloseable second = () -> System.out.println("close second")) {
            System.out.println("body");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 ResourceContractDemo.java
java ResourceContractDemo
~~~

**Exact stdout:**

~~~text
primary=work failed
suppressed=1
suppressedMessage=close failed
body
close second
close first
~~~

In the first part, `IllegalStateException("work failed")` from the block body is the primary exception; `IOException("close failed")` from the resource is retained in `e.getSuppressed()`. The second part proves Java closes `second` before `first`.

**Limitation of the example:** `FailingClose` only simulates a close failure; it manages no real OS resource. For a custom resource written in an application, release underlying resources and update internal closed state even if an error occurs while closing, per `AutoCloseable` guidance.

## 9. Error Handling, Early Closing, and Reusing Objects

### Mid-Operation Read/Write Failures

A byte read or write operation may process **part** of the data before reporting `IOException`. For example, `transferTo` may already have copied some data to the destination; `write` may already have written partial content. Never assume the target remains untouched. When transactional file writes are needed, write to a temporary location, validate, replace using an appropriate filesystem mechanism, and handle cleanup; `close()` does not turn writes into a transaction.

Error-catching pattern:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(destination)) {
    in.transferTo(out);
} catch (IOException e) {
    // Log safely, report failure to caller, handle potentially partial destination data.
    throw e;
}
~~~

This snippet is **illustrative code**, requiring `source` and `destination`. Errors thrown in the body or during close both enter `catch`. When investigating incidents, check `getSuppressed()` if present; do not read only the primary exception's message.

### Do Not Close a Stream While Another Thread Is Using It

When one thread closes a stream while another thread is calling `read()` or `write()`, behavior across implementations can vary: the active operation may fail or finish per provider mechanics. Never write algorithms depending on behavior not guaranteed by contract. If sharing a stream, manage ownership, synchronization, and I/O cancellation timing explicitly.

### Do Not Reopen a Closed Stream

For standard file/socket resources, a closed object has no general `reopen()` mechanism. To read a file again from the start, **open a new stream** using `Files.newInputStream(path)` or a suitable API. On `ByteArrayInputStream`, `reset()` can move the read position per its own contract, yet that is **not** a mechanism for reopening a closed file stream.

### Should `close()` Be Called Twice?

For `Closeable`, calling `close()` again once closed has no effect by contract. However, avoid writing code that relies on multiple components independently closing the same resource; that blurs ownership and hides design flaws. For resources implementing only `AutoCloseable` and not `Closeable`, idempotence **is not required**. The default pattern should be **one owner, one closing scope**.

## 10. Common Misconceptions

| Misconception | Reality to remember |
| --- | --- |
| "`read() == -1` means the stream is closed." | EOF means no more readable data; `close()` is still required if the resource demands it |
| "`readAllBytes()` automatically closes the stream." | It reads remaining bytes, without assuming ownership to close the stream |
| "Every stream throws `IOException` after close." | False for `ByteArrayInputStream`/`ByteArrayOutputStream` |
| "Since `ByteArrayOutputStream` still writes after close, `FileOutputStream` does too." | No; behavior depends on the specific class and underlying resource |
| "`flush()` is enough to release the file handle." | No; flush does not replace close |
| "Closing guarantees data reached the physical disk." | No; also depends on provider, OS, and durability requirements |
| "Any function receiving a stream should close it." | Wrong for borrowed streams; define ownership explicitly |
| "Closing a wrapper does not affect the underlying stream." | Many filters/wrappers also close the underlying delegate |
| "`try-with-resources` loses body exceptions if close fails." | The body exception stays primary; the close error is suppressed |
| "`AutoCloseable` guarantees repeated close is harmless." | `AutoCloseable` does not mandate idempotence; `Closeable` has a different requirement |
| "`available() == 0` means EOF and safe to close." | `available` only estimates non-blocking readable bytes; does not confirm EOF |
| "`transferTo` automatically closes both streams." | `InputStream.transferTo` closes neither input nor output |
| "No exception means all data was written intact." | Content verification and partial-write handling may still be necessary |

## 11. Checklist When Reviewing Byte-Stream Code

When reviewing Java code using `InputStream` or `OutputStream`, verify in order:

1. **Where does the stream come from?** Opened by this method, passed by caller, or owned by a framework?
2. **What is the closing contract?** Does the method take ownership or merely borrow? If wrapped, does the wrapper close its delegate?
3. **Is `try-with-resources` used for owned resources?** Is the scope tight enough with no unintended reference escape?
4. **Are EOF and close confused?** `-1` marks end of readable data, not proof that resources were released.
5. **Is there any reading/writing after close?** If so, that is a lifecycle bug unless the concrete class contract explicitly permits it and it is intentional.
6. **If output is buffered, is flushing timed appropriately?** Must data become visible before closing? Do not confuse flush with durability.
7. **Are errors considered both in the body and during close?** Check suppressed exceptions when needed.
8. **Is partial data accounted for?** If copy/write fails, should temporary artifacts be aborted, deleted, or reported?
9. **Is an API loading everything into RAM used?** `readAllBytes()` is appropriate only when size is bounded/acceptable.
10. **Are shared streams left open?** Avoid closing `System.in`, `System.out`, or caller/framework-managed streams unless granted ownership.
11. **Does code rely on ByteArray/null-stream quirks where implementations might swap?** Code against the general contract when swappability is a goal.
12. **Are error paths tested?** Test EOF, post-close calls, close failures, close order, and partial reads/writes.

**Takeaway:** `EOF` indicates **data** state, whereas `close()` governs **resource** lifecycle. `try-with-resources` enforces scope-based closing, yet **ownership** must be clarified; post-close read/write behavior depends on the **concrete stream class**, as cases like `ByteArrayInputStream` and `ByteArrayOutputStream` allow continued operations.

## Standard References Still Applicable

- [Oracle Java SE 25 — `InputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html): `read()`, `readAllBytes()`, `transferTo()`, `nullInputStream()`, and `close()`.
- [Oracle Java SE 25 — `OutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html): `write`, `flush`, `close`, `nullOutputStream()`.
- [Oracle Java SE 25 — `Closeable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Closeable.html): idempotent close contract and `IOException`.
- [Oracle Java SE 25 — `AutoCloseable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html): use in `try-with-resources`, idempotence, and close failures.
- [Oracle Java SE 25 — `ByteArrayInputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ByteArrayInputStream.html): `close()` has no effect.
- [Oracle Java SE 25 — `ByteArrayOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/ByteArrayOutputStream.html): remains usable after `close()`.
- [Oracle Java SE 25 — `FilterOutputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FilterOutputStream.html): `flush` and closing the underlying stream.
- [Oracle Java Tutorials — The try-with-resources Statement](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html): scoped closing and suppressed exceptions.

This lesson uses only concepts, contracts, and APIs still supported in Java 11+; differing post-`close()` behaviors are stated according to concrete class documentation to avoid generalizing from legacy patterns or a single implementation.
