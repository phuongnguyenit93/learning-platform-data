# `Reader.transferTo`: `IOException` and Potentially Partially Transferred Data

> **Java 10 — `java.io.Reader.transferTo(Writer)`.** When character-stream transfer fails, do not assume the destination is untouched, the source remains at its initial position, or `transferTo` can be safely called again. The method was added in Java 10 and **remains supported on modern JDKs**. This lesson focuses on scenarios where `IOException` occurs *after partial reading/writing*; installing or deploying on end-of-life JDK 10 is not recommended.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Read the contract of `Reader.transferTo(Writer)` accurately, distinguishing a **`long` value on success** from **`IOException` on failure**.
2. Explain how **Reader errors** and **Writer errors** can happen after successful reads/writes, leaving source/destination in an uncertain state.
3. Distinguish Java characters (`char`, UTF-16 code units) from bytes and Unicode code points; avoid misinferring byte counts from the return value.
4. Write a reproducible example showing a read failure **after 5 characters are written** and a write failure **after 3 characters are accepted**, without relying on real disks or networks.
5. Recognize why `transferTo` **does not rollback**, **does not auto-flush/close**, and does not return a reliable total character count when throwing an error.
6. Choose safe strategies: staging to a temporary file, publishing only after writing/closing succeed, or using transactions/idempotency/acknowledgments when writing to DBs, services, or endpoints.
7. Build fault-injection tests and error-handling checklists for character pipelines without assuming exception messages or stream state after failure.

## 2. API Contract to Read Before Writing Code

Signature:

```java
public long transferTo(Writer out) throws IOException
```

This is a method of `java.io.Reader`; calling e.g. `reader.transferTo(writer)` reads **all remaining characters** from the reader and writes them to the writer in the order read. The Java SE 25 Javadoc states: **if it returns normally**, the reader is at end of stream and the `long` result is the number of **characters** transferred; the method **does not close** the reader or writer. `Reader.transferTo` has been available since **Java 10**.

In-memory-only example:

```java
try (var reader = new java.io.StringReader("Java");
     var writer = new java.io.StringWriter()) {
    long count = reader.transferTo(writer);
    System.out.println(count);             // 4
    System.out.println(writer.toString()); // Java
}
```

Both input and output are character streams; `transferTo` itself does not specify charsets, create files, commit transactions, or normalize content.

### Behavior Matrix

| Scenario | Behavior you can rely on | What must **not** be inferred |
| --- | --- | --- |
| Transfer completes normally | Returns `long` count of transferred characters; reader is at EOF | Writer has been flushed/closed, data is fsynced to disk, or remote recipient committed |
| `out == null` | Throws `NullPointerException` | That this is an I/O failure or has a valid count |
| Reader encounters `IOException` | Error is propagated to caller per contract; data may have been transferred earlier | Writer received nothing, or Reader is definitely positioned for retry |
| Writer encounters `IOException` | Error is propagated to caller if writer reports errors via exceptions | Write was atomic, or writer could not have accepted a partial buffer |
| Buffered Writer | `transferTo` calls writer's character-write API | Data is on disk before flush/close |
| Reader/Writer asynchronously closed or thread interrupted | Behavior depends on concrete implementation | Always stops immediately, rolls back, or throws one specific exception type |
| Transferring huge character counts | Return value saturates at `Long.MAX_VALUE` per Javadoc | Returned value can be used as byte count or code point length |

### Counting characters is not counting bytes

`Reader` and `Writer` operate on **Java `char` units**, essentially UTF-16 code units. For instance, `"A💡B"` has **4 `char`s**: `A` (1), symbol `💡` (2 surrogate code units), `B` (1), despite having **3 Unicode code points**. When encoded in UTF-8, byte count differs again. Therefore **do not use `long transferred` as byte file size, network byte progress, or a resume offset in a UTF-8 file**.

When using `Files.newBufferedReader` / `Files.newBufferedWriter`, specify `StandardCharsets.UTF_8` explicitly if that is the data format. Any encoding/decoding, flush, or close errors must be handled as steps that can fail individually; `transferTo` does not replace a charset policy.

## 3. Core Problem: Errors Can Arrive **After Partial Transfer**

The `Reader.transferTo` Javadoc states that if an I/O error occurs while reading or writing, it **may occur after some characters have been read or written**. Hence the Reader may not be at EOF, and one or both streams **may be in an inconsistent state**. The Javadoc strongly recommends closing both streams promptly when an I/O error occurs.

One way to visualize:

```text
Source Reader                        Destination Writer
    |                                   |
    |-- read "ABCD" ------------------> |-- accepted "ABCD" successfully
    |                                   |
    |-- read next --------------------> | 
    X IOException                        (still contains "ABCD")
    
=> transferTo THROWS exception, DOES NOT return total characters.
=> Destination DOES NOT automatically revert to pre-call state.
```

For write errors:

```text
Source Reader                        Destination Writer
    |                                   |
    |-- read "HELLO!" ----------------> |-- accepted "HEL"
    |                                   X IOException inside write(...)
    |
    | Reader may have consumed          |
    | more than destination accepted.   |

=> Source and destination may NO LONGER be at the same logical position.
=> Cannot retrieve "how many characters were written" from standard exceptions.
```

This is **not** a promise that every error occurs after transferring characters; errors can also happen right at the start. The right takeaway is **there is no all-or-nothing guarantee**. Business code must not treat `IOException` as a signal that "nothing was affected."

### 3.1. When errors occur in the Reader

One `read(...)` call can return characters, and a later read call throws `IOException`. Previous characters may already have passed to the Writer. Examples: reading the beginning of a large file before disk failure, decoding stream failure, dropped connection, or failing input device. An exception cannot prove the reader read nothing.

In the lab example, we create a Reader that **intentionally returns `ABCDE` first and then throws an error**, making it visible that the Writer kept `ABCDE` despite the transfer failing.

### 3.2. When errors occur in the Writer

A Writer may accept part of the data during a `write(char[],off,len)` call before reporting an error. With file writers, some bytes may have been sent to the OS; with socket writers, the peer may have received some chunks; with buffered Writers, data might even sit in an application buffer.

This matters because the Reader **may have already read ahead** a block of characters before calling `writer.write`. When `write` throws, the source position need not equal the number of characters the destination actually persisted. Do not treat "where the reader is" as a reliable retry offset without a separate checkpoint contract.

In the lab, a mock Writer **accepts exactly three characters** of `HELLO!` and then throws `IOException`. Keeping the `HEL` prefix in the destination is valid behavior under the I/O failure model.

### 3.3. Failure after a `write` call is not Writer commit

`transferTo` does not automatically call `flush()` and `close()`. With `BufferedWriter` or stateful writers, `transferTo` returning normally **does not yet mean data left buffers**, finished encoding, wrote to hardware, or reached a remote service. `flush()/close()` are steps to consider and **can also throw `IOException`**.

For files requiring extra-high durability (e.g., transactional data), flushing or closing a Java Writer still does not automatically equal durable `fsync` across power loss. Required durability must be engineered per filesystem, channel, protocol, and business requirements.

## 4. Why Can't You Retrieve the Returned Character Count on Failure?

An easy mistake:

```java
long transferred = reader.transferTo(writer);
System.out.println(transferred);
```

If `transferTo` throws `IOException`, the assignment to `transferred` **does not complete**; the print statement will not execute. There is no "partial return value" accompanying the exception in this contract.

Write two branches with distinct meanings:

```java
try {
    long chars = reader.transferTo(writer);
    // transferTo step succeeded; still need to check flush/close
    // and publish steps, if the pipeline has them.
    System.out.println("chars transferred: " + chars);
} catch (java.io.IOException failure) {
    // Do not infer how many characters reached destination from the exception.
    // Destination may have been modified and source may not be at start.
    System.err.println("Transfer failed: " + failure);
    throw failure;
}
```

**This is an illustrative snippet inside a method where `reader` and `writer` are already declared**, not a standalone program. When the caller owns reader/writer, use `try-with-resources` so resources close even on failure. Never write a handler that proceeds pretending "success" merely because partial data appeared at the destination.

A manual counter inside a `read/write` loop also **does not solve** this problem by itself: if `Writer.write(...)` accepts a portion and throws, code after `write` does not run, and you still do not know exactly how many characters actually reached the destination unless the Writer/protocol has an explicit acknowledgment mechanism.

## 5. Java Lab: Reproducing Success, Read Failure, and Partial Write Failure

The lab's goal is to test **reproducible** behavior without corrupting real files or disconnecting networks. It uses mock `Reader` / `Writer` classes to inject faults at known points.

### 5.1. Preparation

Use a JDK **still supported with security updates by its vendor**, such as a JDK 21 or 25 LTS distribution suited to your environment. The primary method `Reader.transferTo` was added in Java 10 and still exists on modern JDKs.

```bash
java -version
javac -version
```

Save the following code to **`PartialTransferLab.java`**:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.util.Objects;

public class PartialTransferLab {
    /**
     * Returns all of "text" via read(...), then fails on the next
     * read instead of returning -1. Does not override transferTo.
     */
    static final class FailAfterContentReader extends Reader {
        private final String text;
        private int pos;
        private boolean closed;

        FailAfterContentReader(String text) {
            this.text = text;
        }

        @Override
        public int read(char[] dst, int off, int len)
                throws IOException {
            Objects.checkFromIndexSize(off, len, dst.length);
            if (closed) {
                throw new IOException("closed");
            }
            if (len == 0) {
                return 0;
            }
            if (pos == text.length()) {
                throw new IOException("injected");
            }

            int n = Math.min(len, text.length() - pos);
            text.getChars(pos, pos + n, dst, off);
            pos += n;
            return n;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    /**
     * Accepts at most "limit" characters; may write a prefix
     * of char[] before throwing IOException.
     */
    static final class CappedWriter extends Writer {
        private final int limit;
        private final StringBuilder accepted = new StringBuilder();

        CappedWriter(int limit) {
            this.limit = limit;
        }

        @Override
        public void write(char[] chars, int off, int len)
                throws IOException {
            Objects.checkFromIndexSize(off, len, chars.length);
            int canWrite = Math.min(len,
                    Math.max(0, limit - accepted.length()));
            accepted.append(chars, off, canWrite);

            if (canWrite < len) {
                throw new IOException("injected");
            }
        }

        @Override public void flush() { }
        @Override public void close() { }

        String acceptedText() {
            return accepted.toString();
        }
    }

    /**
     * Tracks whether transferTo auto-flushes/closes the Writer.
     */
    static final class TrackingWriter extends Writer {
        final StringBuilder text = new StringBuilder();
        boolean flushed;
        boolean closed;

        @Override
        public void write(char[] chars, int off, int len) {
            text.append(chars, off, len);
        }

        @Override
        public void flush() {
            flushed = true;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    public static void main(String[] args) throws IOException {
        // Normal: counts UTF-16 chars, not code points.
        try (var in = new StringReader("A\uD83D\uDCA1B");
             var out = new StringWriter()) {
            long count = in.transferTo(out);
            System.out.println(
                    "success UTF-16 chars: " + count);
            System.out.println(
                    "success text matches: "
                            + out.toString().equals(
                                    "A\uD83D\uDCA1B"));
        }

        try (var in = new StringReader("");
             var out = new StringWriter()) {
            System.out.println(
                    "empty chars: " + in.transferTo(out));
        }

        // Read failure after Writer already received "ABCDE".
        var readTarget = new StringWriter();
        try (var in = new FailAfterContentReader("ABCDE")) {
            in.transferTo(readTarget);
        } catch (IOException ex) {
            System.out.println(
                    "read failure: " + ex.getMessage());
        }
        System.out.println("read partial: " + readTarget);

        // Write failure after Writer accepted "HEL".
        var writeTarget = new CappedWriter(3);
        try (var in = new StringReader("HELLO!")) {
            in.transferTo(writeTarget);
        } catch (IOException ex) {
            System.out.println(
                    "write failure: " + ex.getMessage());
        }
        System.out.println(
                "write partial: " + writeTarget.acceptedText());

        // transferTo itself neither flushes nor closes the Writer.
        var writer = new TrackingWriter();
        var input = new StringReader("Hi");
        long n = input.transferTo(writer);

        System.out.println("tracking chars: " + n);
        System.out.println(
                "transfer auto flush: " + writer.flushed);
        System.out.println(
                "transfer auto close: " + writer.closed);

        writer.write('!');
        System.out.println(
                "writer after transfer: " + writer.text);

        // In real code, resources must be managed by their owner.
        writer.close();
        input.close();
        readTarget.close();
        writeTarget.close();
    }
}
```

Compile and run:

```bash
javac PartialTransferLab.java
java PartialTransferLab
```

### 5.2. Expected stdout (deterministic, independent of console encoding)

```text
success UTF-16 chars: 4
success text matches: true
empty chars: 0
read failure: injected
read partial: ABCDE
write failure: injected
write partial: HEL
tracking chars: 2
transfer auto flush: false
transfer auto close: false
writer after transfer: Hi!
```

The test harness uses the string `"injected"` thrown by the **mock classes themselves**, so exact messages can be printed in the lab. In production code, **do not** depend on OS/JDK-supplied messages to classify error types.

### 5.3. Key points in the output

1. **`success UTF-16 chars: 4`**: the string contains one non-BMP code point represented by **two `char`s**; 4 is neither Unicode code points nor UTF-8 bytes.
2. **`success text matches: true`**: source and destination data are equal on successful transfer; no need to print Unicode symbols directly to the console.
3. **`empty chars: 0`**: a reader with no characters remaining transfers 0 characters successfully.
4. **`read failure: injected`** and **`read partial: ABCDE`**: a Reader can read/write partially before the next `read` throws `IOException`. `transferTo` **has no `long` success value** in this branch.
5. **`write failure: injected`** and **`write partial: HEL`**: the mock Writer accepts three characters and then fails while writing; it does not roll back the accepted part. Do not guess how much the Reader consumed solely from the length of `HEL`.
6. **`tracking chars: 2`**: the success case transfers two `char`s from `Hi`. Both **`transfer auto flush/close: false`** flags confirm `transferTo` itself did not call `flush` or `close` on the Writer in the lab.
7. **`writer after transfer: Hi!`**: the Writer stays usable because `transferTo` did not auto-close it. Manual `close()` calls at the end illustrate owner responsibility.

### 5.4. How do simulated faults differ from real errors?

`FailAfterContentReader` deliberately returns data first and then fails, while `CappedWriter` deliberately accepts a prefix before throwing. This **proves partial transfer can happen** and trains contract-based testing.

In real applications, failures can occur at:
- The very first `Reader.read` (destination has not been written by Writer yet).
- Subsequent reads after transferring several chunks.
- The first `Writer.write` or mid-write.
- `Writer.flush` or `Writer.close` after `transferTo` finished.
- Network channel, disk, decoder, or encoder inside Reader/Writer wrappers.

Do not deduce how many physical characters reached the destination from a mock's prefix length if a real Writer buffers, encodes, or sends to a remote recipient. That is why systems need dedicated **commit/recovery** per destination type.

## 6. Handling `IOException` with try-with-resources

### 6.1. Closing resources on error

A minimal pattern when a method **owns** both streams:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DirectTextCopy {
    public static long copyDirect(Path source, Path target)
            throws IOException {
        try (Reader in = Files.newBufferedReader(
                     source, StandardCharsets.UTF_8);
             Writer out = Files.newBufferedWriter(
                     target, StandardCharsets.UTF_8)) {
            return in.transferTo(out);
        }
    }
}
```

This is a **standalone class** yet only illustrates resource management, **without guaranteeing atomicity**. `Files.newBufferedWriter(target, UTF_8)` with default options can create/truncate the target file. Thus if `transferTo` or `close` fails, the target file may be **truncated or contain only partial data**. Do not use this pattern to overwrite important data when preserving the prior target version on failure is required.

`try-with-resources` guarantees **attempting to call `close`** on streams upon exiting scope, even on error. For buffered Writers, `close` normally flushes buffered data and can throw `IOException`. Hence the destination file can still change **during closing**, even after an earlier error already occurred.

If `transferTo` throws an exception and `close` also throws, Java records the close exception as a **suppressed exception** on the primary error. When investigating incidents, log both the primary exception and suppressed exceptions rather than keeping only the first message.

### 6.2. Whoever opens is responsible for closing?

`transferTo` does not close Reader/Writer. If a helper receives caller-managed Reader/Writer, define **ownership** in the API: will the helper close both, or will the caller close them? Never arbitrarily close a Writer shared by multiple components.

The `transferTo` API contract recommends **closing both streams promptly** after an I/O error because state may be inconsistent. At the application layer, if a helper does not own them, report the error clearly so the caller closes/disposes them and **do not keep using failed streams normally**.

### 6.3. Do not swallow exceptions

Dangerous pattern:

```java
try {
    reader.transferTo(writer);
} catch (IOException ex) {
    System.err.println("ignored");
}
// Afterward the application still publishes the result as if it succeeded.
```

This is a **bad illustrative snippet**. On error, the output may consist of only a prefix of the data. If the application still signals success, corrupted data can become official state and be hard to recover from.

Instead of ignoring errors: classify the failure, mark the result incomplete, clean up staging if any, release resources, and **return an error or structured failure result** so upper layers decide whether to retry. Only when business policy accepts partial results and provides transparent display/traceability may partial data be published.

## 7. Safe Strategies When Writing to **Important Files**

### 7.1. Why writing straight to the destination file is risky

If using a writer opened with `CREATE`/`TRUNCATE_EXISTING`, the destination file can be truncated **immediately upon opening**, before even reading the first character. During transfer, data is written incrementally. A mid-way error leaves the destination neither reliably the old content nor the complete new content.

Recommended pattern when atomic-style per-run publishing is needed:

```text
Source file → Reader
                |
                v
       write to separate TEMP FILE
                |
            transferTo
                |
        close Writer successfully
                |
            verify content
                |
         atomic move (if supported)
                |
                v
       Official destination file
```

If an error happens before publishing, only the temp file may hold incomplete data; close and delete the temp file per policy. The official destination file is not overwritten character by character during `transferTo`.

### 7.2. Staging helper example using JDK NIO

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

public final class StagedTextCopy {
    /**
     * Example for a new file target; if target already exists,
     * overwrite/permission policy must be decided explicitly per filesystem.
     */
    public static long copyAndPublish(Path source, Path target)
            throws IOException {
        Path destination = target.toAbsolutePath();
        Path directory = destination.getParent();
        Path temporary = Files.createTempFile(
                directory, ".text-transfer-", ".tmp");
        boolean published = false;

        try {
            long characters;
            try (Reader in = Files.newBufferedReader(
                         source, StandardCharsets.UTF_8);
                 Writer out = Files.newBufferedWriter(
                         temporary, StandardCharsets.UTF_8,
                         StandardOpenOption.WRITE,
                         StandardOpenOption.TRUNCATE_EXISTING)) {
                characters = in.transferTo(out);
            }

            // Move temp file to destination only after transfer
            // and Writer close both succeed.
            Files.move(temporary, destination,
                    StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return characters;
        } finally {
            if (!published) {
                Files.deleteIfExists(temporary);
            }
        }
    }
}
```

**Important limitations:**

- This is a standalone class compilable on modern JDKs, yet succeeds only when paths, permissions, charset, and filesystem are compatible. It is not a cross-system distributed transaction.
- `ATOMIC_MOVE` requires filesystem/provider support. If unsupported, `Files.move` throws `AtomicMoveNotSupportedException`. The code **does not silently fall back** to a regular move because atomicity guarantees must be decided by the application owner, not silently downgraded.
- Per the `Files.move` Javadoc, if the **destination file already exists** and `ATOMIC_MOVE` is requested, whether it replaces or fails has **implementation-dependent** details. Do not treat this snippet as a "guaranteed non-overwriting" policy; resolve existing targets and concurrent writers at a higher layer.
- The temp file is created in the **destination directory** to increase the chance of moving within the same file store, though that still does not guarantee every system supports atomic moves.
- After `transferTo` returns normally, `close` can still throw `IOException`. Because the move occurs **after** `try-with-resources`, a close failure prevents publishing.
- If checksum verification, schema checks, byte length, content validation, or power-loss durability are required, add appropriate steps **before/after the move**. `long characters` is neither a byte checksum nor an fsync guarantee.
- Handle edge cases for symbolic links, source path equaling destination path, permissions, disk quotas, and filesystems in production deployments.
- `finally` deletes the temp file when unpublished; a cleanup error can raise an additional `IOException`. In critical systems, log both the original cause and cleanup errors to avoid losing root-cause details.

### 7.3. For small outputs, staging in memory is possible

If data is guaranteed small and memory cost is acceptable, you can `transferTo` into a `StringWriter` (staging) first, verify the complete result, and only then write to the real destination. This prevents **source read errors** from modifying the destination during staging. However, the final write from `StringWriter` to the real Writer/file **can still fail partially**; `StringWriter` does not make an external destination transactional.

Do not use `StringWriter` for inputs of uncontrolled size because it holds all data in RAM. Temporary files or size-bounded pipelines are generally better suited for large data.

## 8. Retrying After Failure: Why **Re-calling** Is Usually Unsafe

Suppose a Writer accepted `"ABC"` of `"ABCDEFG"`, then threw an exception. If you merely call again:

```java
reader.transferTo(writer); // Not a safe retry method after error.
```

these problems can arise:

- The Reader may have advanced beyond `ABC`: remaining data read afterward **does not start at the right position** to write.
- The Writer still holds `ABC` and a retry appends again or shifts prefixes: content can be **duplicated**.
- The Writer may already be closed or in an error state: further operations may continue failing.
- With buffered Writers, some characters sit only in a buffer, so you **do not know the durable storage state** of the destination.
- If the error came from a network connection, the recipient may have committed part or all of the request before the client received the failure signal.

**Retry offsets cannot be inferred from a standard `IOException`.** The Javadoc provides no "charactersSuccessfullyCommitted" field on exceptions from `Reader.transferTo`.

### 8.1. Retry from the beginning with *fresh* source/destination

For immutable input files that can be re-read, the simpler way is to **open a new Reader from the start** and write into a **new/empty staging file** for each attempt; publish only if all required steps succeed.

Conditions:
- The source **can truly be re-read** and does not mutate between attempts; for network responses/queues, do not assume this.
- Each retry's staging destination must be independent; do not append onto an unverified old temp file.
- Publishing must have explicit policies for updates/overwrites and concurrency.
- Retries should have a maximum attempt count, appropriate backoff, and classification between recoverable vs. permanent data errors.

Not every `IOException` should be retried. For instance, bytes undecodable under the required charset indicate a data error, not a transient failure. Permission errors or full filesystems require fixing the root cause rather than looping endlessly.

### 8.2. **Resuming from the middle** requires a dedicated protocol

To resume from a checkpoint rather than restarting from scratch, you need an explicit mechanism to know **up to what offset data has been durably written/accepted**. Examples include sequence numbers, chunk IDs, checksums, acknowledgments, and valid truncate/seek support.

`Reader.transferTo` exposes no checkpoints to guarantee resumption. You must design additionally:
- A source re-readable at deterministic offsets.
- Recipient acknowledgment/commit per chunk or transaction.
- A way to detect already-applied chunks (idempotency/deduplication).
- Mapping between **UTF-16 character** offsets and **encoded byte** offsets if working with byte files/streams; those two offsets cannot be assumed equal.
- Crash/restart recovery and handling lost ACKs.

If resumption is unnecessary and only an intact final result is needed, per-attempt staging + publish is usually simpler and less error-prone.

### 8.3. When the Writer targets a DB, HTTP, or queue

A Writer wrapper might send text to another service. Upon `IOException`, the recipient may have received and processed part of it; retrying risks duplicate writes. Use real backend-supported transactions, idempotency keys, message IDs, checksums, acknowledged sequences, or write to a temporary object and commit via service API.

Do not treat the `long` returned by `transferTo` as a **business confirmation** that a DB/network committed. It only confirms characters passed through a normal transfer per the Reader/Writer contract.

## 9. `flush`, `close`, `PrintWriter`, and Diagnostic Pitfalls

### 9.1. `transferTo` does not flush

If a Writer is wrapped in `BufferedWriter`, data may sit in the buffer after `transferTo`. `flush` pushes the buffer to the underlying Writer; `close` normally flushes and releases resources. Both can throw errors.

Completion reporting order should be:

```text
transferTo succeeds
  -> handle flush/close successfully per Writer contract
  -> verify / publish / commit succeeds
  -> only then report SUCCESS at business level
```

Do not log "file saved" merely because `transferTo` returned a character count while the Writer is not yet closed or publishing has not completed.

### 9.2. `PrintWriter` has special error handling

`java.io.PrintWriter` has an API that **does not throw I/O exceptions from ordinary write methods**, instead recording an error flag for the caller to inspect via `checkError()`. If passing a `PrintWriter` to `reader.transferTo(...)`, do not assume every underlying I/O error will cause `transferTo` to throw an exception.

```java
// Inside a method, printWriter is a caller-managed PrintWriter:
long count = reader.transferTo(printWriter);
if (printWriter.checkError()) {
    throw new java.io.IOException(
            "PrintWriter reported an output error");
}
```

`checkError()` checks status (including flushing when appropriate). When designing pipelines requiring I/O error detection via exceptions, prefer `BufferedWriter`/`OutputStreamWriter` with explicit charset and exception propagation rather than relying on `PrintWriter` without checking errors. **Not every Writer propagates underlying errors the same way.**

### 9.3. Primary exception and suppressed exceptions

In try-with-resources, if transferring throws `IOException` and closing a stream also fails, the close exception is usually attached to the primary error as suppressed. Avoid using a `finally` block that throws a new exception and masks the first cause.

When diagnosing, log:
- Type and message of the primary exception.
- The `getSuppressed()` list.
- Non-sensitive metadata: reader/writer types, task name, transfer ID, logical source/destination, staging/publish status.
- **Confirmed** character count if the application has a mechanism for it; otherwise record **"unknown"** rather than a guessed number.

Do not log full read/written contents if data may contain secrets, PII, or large payloads.

### 9.4. Should you catch every `IOException` around `transferTo`?

Handle at the appropriate boundary: helpers handle closing and cleanup, while business layers decide retries/reporting. Do not swallow errors at low levels. Besides `IOException`, there can be `NullPointerException` when `out` is null, or other programming/data errors; do not use `catch (Exception)` and report a generic "transfer partially succeeded" that hides bugs.

`Reader.transferTo` can **block indefinitely** depending on Reader/Writer. For network reading/writing, configure timeouts and cancellation on the appropriate components and test per their contract; merely interrupting a thread does not guarantee a consistent recovery state.

## 10. Testing Partial Failures with Fault Injection

You do not need to corrupt real files to verify your code handles partial transfers. Use **test doubles** like `FailAfterContentReader` and `CappedWriter` from the lab to inject errors at deterministic points.

### 10.1. Recommended test case matrix

| Case | Setup | What to assert |
| --- | --- | --- |
| Empty file/string | Empty Reader, normal Writer | Returns `0`, no unexpected characters produced |
| Successful transfer | Reader `"HELLO"`, normal Writer | Returns `5` and destination contains `HELLO` |
| Read failure on first read | Reader throws `IOException` before any data | Handler reports failure, does not assume success |
| Read failure after prefix | Reader returns `ABCDE`, then throws | Writer may have received `ABCDE`; method still throws |
| Write failure mid-buffer | Writer accepts up to 3 chars then throws | Writer holds `HEL` prefix; no `long` returned |
| Failure in `close` after successful transfer | Mock Writer throws on close | Entire pipeline must treat completion step as failed |
| Buffered `Writer` | Delayed flush | Do not assert data persisted before flush/close |
| Input with non-BMP characters | String `A💡B` | Returns 4 Java `char`s, not 3 Unicode code points |
| Externally managed Reader/Writer | Helper does not own streams | Not closed during call; caller must still handle |
| Retry after error | Failing Reader/Writer; reopen fresh from start | Does not append onto unverified old result |
| `PrintWriter` swallowing errors | Underlying writer throws `IOException` | `checkError()` or error policy detects failure beyond `long` |
| Staging file | Failure during read/write/close before publish | Incomplete temp file is never published |

### 10.2. Assertions to include

- `assertThrows(IOException.class, ... )` for the injected error type; do not hardcode real OS error messages.
- With a mock capturing characters, check after failure that **destination may already have changed**, not just that an exception was thrown.
- With staging workflows, verify the **official destination** was untouched when transfer/close fails prior to publish; verify temp file handling follows policy.
- On success, verify both `count` and **output content**; not just count.
- If using a specific Reader/Writer with its own positioning contract, test it separately; do not generalize its behavior into a guarantee for all `Reader.transferTo`.
- Never use production config files as test fixtures. Run in test/temporary directories owned by the test and clean up afterward.

### 10.3. Should you hand-write a `read/write` loop instead of `transferTo`?

`Reader.transferTo` is convenient when the requirement is "transfer all remaining characters" with no per-chunk intervention. When you need to:
- enforce chunk-size limits,
- inspect/transform data line by line,
- compute checksums incrementally,
- record checkpoints and receive protocol ACKs,
- control cancellation/timeouts via I/O-layer mechanisms,
- or implement acknowledged retry/resume,

a manual loop or another appropriate API may make more sense.

However, **a manual loop does not automatically make writes atomic**. A single `writer.write(chars,off,len)` call can still accept a slice and fail; a "written" counter is trustworthy only when the protocol/Writer itself explicitly confirms what was committed.

## 11. Common Mistakes and How to Fix Them

| Mistake | Risk | Remedy |
| --- | --- | --- |
| Catch `IOException` and log "0 chars transferred" | Destination may already hold partial content | Log **UNKNOWN/PARTIAL POSSIBLE**, never fabricate numbers |
| Assume failure occurred before Writer was invoked | Several successful `write`s may have occurred | Clean up/mark staging result incomplete |
| Call `transferTo` again on same Reader and Writer after error | Skipped or duplicated content | Open fresh source and fresh staging target; retry per policy |
| Rely on `reader.ready()` to confirm completion | `ready` is neither an EOF test nor data integrity check | Rely on reading successfully to EOF and proper protocol/checksums |
| Use `long` value as UTF-8 byte count | Wrong count for multi-byte/UTF-16 surrogate characters | Count bytes at encoder/output stream layer if business logic needs it |
| Write directly with `newBufferedWriter` to critical file | Can truncate/leave partial file on error | Stage temp file, close/verify, then publish |
| Report success before `close` | `close`/flush may throw | Publish only after all required completion steps |
| Close only Reader on error | Writer may also be in an inconsistent state | Promptly close both according to ownership |
| Trust `PrintWriter` always throws `IOException` | It can record errors internally instead | Check `checkError()` or use a Writer propagating errors directly |
| Retry-write into a Writer holding a partial prefix | Duplicate payload or wrong offset | Reset staging from scratch or use ACK-based resume protocol |
| Assume source is at EOF on `IOException` | Reader may not be at EOF or read ahead | Mark position unreliable; do not reuse failed streams |
| Flatten transfer error and close error into one string | Loses root-cause trail | Log primary exception and `getSuppressed()` |
| Assume `ATOMIC_MOVE` exists on every filesystem | Can throw `AtomicMoveNotSupportedException` | Verify support; choose fallback policy intentionally |
| Assume `Reader.transferTo` rolls back network/database | Remote destination may have partially committed | Use transaction/idempotency/ACK per target system |

## 12. Applied Exercises (with Answers)

### Exercise 1 — Return value on success

```java
var reader = new java.io.StringReader("abc");
var writer = new java.io.StringWriter();
long n = reader.transferTo(writer);
```

**Answer:** `n == 3`; `writer.toString().equals("abc")`. The Reader is at EOF when the method returns normally. `transferTo` does not auto-close either stream; the caller must manage resources.

### Exercise 2 — Error after writing a prefix

A custom Reader returns `"OK"`, then throws `IOException` on the next `read`. What might the destination contain?

**Answer:** It may already contain `"OK"`. `transferTo` throws an error and returns no `long` result. Do not assume the Writer is empty or rolled back. In error handling, the result is incomplete and must not be published as complete data.

### Exercise 3 — Writer accepted part of a char array

A Writer accepts the first three characters of `"HELLO!"`, then throws `IOException`. Can you retry from the fourth character by continuing with the same Reader?

**Answer:** Not safe under the general contract. The Reader may have already consumed the entire `"HELLO!"` buffer before the Writer failed. To retry, use a re-readable source and a fresh staging destination or an offset-acknowledged resume protocol.

### Exercise 4 — Counting character units

How many `char` units are transferred for `"A💡B"` from `StringReader` via `transferTo` without error?

**Answer:** `4`. That is the UTF-16 code unit count (A=1, icon=2, B=1), not Unicode code points or UTF-8 bytes. `String.codePointCount(...)` and `getBytes(UTF_8).length` have different meanings.

### Exercise 5 — `try-with-resources` trap

Code calls `reader.transferTo(writer)` and it succeeds, yet `writer.close()` throws `IOException`. Is it permissible to report "file written successfully"?

**Answer:** Not yet. `try-with-resources` can propagate the close error. Distinguish completing character transfer from completing writing/publishing data. When staging, do not move the temp file if closing failed.

### Exercise 6 — Partial write in destination file

An app opens an existing file with `Files.newBufferedWriter(path, UTF_8)`, executes `transferTo`, and fails. Can the prior content be preserved?

**Answer:** No. Depending on open options, the file can be truncated upon opening, and new data may be partially written. If preserving the old version until the new version is complete is required, use staging + publish or filesystem/system-supported transactions.

### Exercise 7 — Should you switch to a manual loop?

You replace `transferTo` with a loop: call `read`, then `writer.write`, and increment the counter only after `write` returns. Does that guarantee knowing every character written successfully in failure cases?

**Answer:** Not yet. If `writer.write` writes partially and throws, the counter did not increment yet the destination already changed. You need a writer/protocol mechanism confirming commit scope or staged publishing; a loop merely gives finer intervention points.

### Exercise 8 — `PrintWriter` and detecting I/O errors

Why might `reader.transferTo(printWriter)` return normally even when the underlying writer hits an error?

**Answer:** `PrintWriter` can **record an error flag instead of throwing IOException** from normal write methods. The caller needs to check `printWriter.checkError()`, or pick a Writer that propagates errors via exceptions if using `try/catch(IOException)` as the main detection mechanism.

### Exercise 9 — Handling read failure after sending to a service

A Writer sends content to a remote service. When the client gets `IOException`, should it immediately resend everything without an ID?

**Answer:** Not necessarily. The service may have received/committed part or all while the client missed the acknowledgment. Use an idempotency key, transaction/commit protocol, or chunk acknowledgment as appropriate. `transferTo` provides no exactly-once guarantee.

### Exercise 10 — Does `Reader.transferTo` close resources?

Why can the lab call `writer.write('!')` after `transferTo` finishes?

**Answer:** `transferTo` does not close Reader or Writer; the Writer stays open in the lab. The owner must still close resources. On error, the Javadoc especially recommends closing both streams promptly because state may be inconsistent.

### Exercise 11 — Atomic target, yet filesystem lacks support

A pipeline allows publishing only if renaming the temp file is atomic. `Files.move(temp, dest, ATOMIC_MOVE)` throws `AtomicMoveNotSupportedException`. Should it silently fall back to a normal move?

**Answer:** No if business requirements strictly mandate atomicity. Treat publishing as failed, clean up/keep staging per policy, and alert operations. Only use a non-atomic fallback if the contract allows it and risks were evaluated. If `dest` already exists, an additional filesystem-dependent handling policy is needed.

### Exercise 12 — Writing focused test assertions

Is a test that only does `assertThrows(IOException.class, () -> reader.transferTo(writer))` enough to verify "no partial transfer occurred"?

**Answer:** No. It only verifies the exception. Tests must inspect the destination Writer's state after failure, and if atomic publishing is required, verify the **official destination** remained unchanged before publish. Post-failure input tests should also not assume the Reader can continue from a fixed offset.

## 13. Code Review Checklist for Text Transfers

- [ ] Use `Reader.transferTo` when truly needing to transfer all remaining characters from Reader to Writer.
- [ ] Explicitly state `Charset` whenever Reader/Writer convert across byte streams.
- [ ] Distinguish returned `char` count from bytes, Unicode code points, and business unit counts.
- [ ] Do not treat `IOException` as "nothing written"; treat partial transfer as a real possibility.
- [ ] Do not obtain `long transferred` from a failed call; never fabricate a "written" count from an exception.
- [ ] Do not immediately retry on the same Reader/Writer whose post-error state is unguaranteed.
- [ ] Identify **who owns resources** and closing responsibility on both success and failure.
- [ ] Account for `flush/close` failures after `transferTo` itself has completed.
- [ ] Distinguish Reader failures, Writer failures, encoding errors, and publish errors in logs/metrics.
- [ ] Important destinations are written via staging or real transactions, not updated in place expecting rollback.
- [ ] If resumption is needed, have clear checkpoints, byte/char mapping, and ACK/idempotency.
- [ ] When using `PrintWriter`, check `checkError()`.
- [ ] Do not depend on exception messages or post-error stream positions.
- [ ] With filesystems, require `ATOMIC_MOVE` only after defining policies for unsupported filesystems or existing destinations.
- [ ] Include fault-injection tests for failures at start/middle/end, failures during close, and staging cleanup.
- [ ] Run `PartialTransferLab.java` and verify all **11 stdout lines**.

## 14. Takeaways

**`Reader.transferTo(Writer)` is a character-stream transfer operation, not a transaction.** If `IOException` occurs during reading or writing, some characters may have passed to the Writer; Reader/Writer may no longer be in a consistent state, and the method returns no reliable character count for the failed attempt. `transferTo` also does not auto-flush or close. Therefore treat the result as **incomplete**, close/clean up resources per ownership, and publish only after the entire write, close, verification, and commit workflow succeeds.

When designed properly, `transferTo` can be used conveniently for text transfer on modern JDKs while separately controlling failure semantics, retries, and data integrity.

## Official Documentation

- [Oracle Java SE 25 — Reader.transferTo(Writer)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): clearly describes partial transfer, `IOException`, returned character count, no close, and recommendation to close both streams after error. **Since: 10**.
- [Oracle Java SE 25 — Writer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Writer.html): `write`, `flush`, `close`, and I/O exceptions.
- [Oracle Java SE 25 — BufferedWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedWriter.html): buffering, `flush`, and `close` potentially throwing `IOException`.
- [Oracle Java SE 25 — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, `newBufferedWriter`, `move`, and `ATOMIC_MOVE`.
- [Oracle Java SE 25 — StandardCopyOption](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardCopyOption.html): meaning of `ATOMIC_MOVE`.
- [Oracle Java SE 25 — PrintWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintWriter.html): I/O error handling and `checkError()`.
