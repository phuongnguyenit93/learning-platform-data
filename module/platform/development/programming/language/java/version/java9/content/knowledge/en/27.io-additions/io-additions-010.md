# Testing Empty Data, Large Data, and Mid-Operation Errors

When working with I/O streams, a program that works on small, complete files may not handle empty data, very large sources, or errors occurring after partial reading/writing properly. These scenarios must be tested deliberately because they affect data correctness, memory usage, and resource cleanup.

This lesson focuses on `InputStream` and `OutputStream`, using current APIs since Java 9 such as `readAllBytes()` and `transferTo()`. The test example runs standalone on JDK 17 without external libraries; the APIs used have also been available since Java 9.

## 1. Three Categories of Scenarios to Test

| Scenario | What to verify | Commonly missed bugs |
|---|---|---|
| Empty data | Valid empty result, no element access or fabricated data | Confusing EOF with an error; returning `null` instead of an empty array |
| Large data | Processes all data within bounded memory and large enough counters | Loading everything into RAM, `int` counter overflow, missing the trailing tail |
| Mid-operation error | Exception propagates properly, resources are closed, and output state is understood | Assuming no data was written; leaking streams; resuming from an out-of-sync position |

Do not test only the happy path. For I/O, verify byte counts, contents, resource states, and behavior when the operation stops midway.

## 2. Empty Data and the EOF Signal

With `InputStream`, `read()` returns `-1` at the end of the stream. When calling `read(byte[], offset, length)` with `length` greater than `0`, the method may return fewer bytes than requested; if no bytes remain to read, it returns `-1`. A read request of length `0` returns `0`, so do not confuse `0` in that case with EOF.

Java 9 added `InputStream.readAllBytes()`. For an empty stream, the method returns a `byte[]` of length `0`:

```java
try (InputStream input = new ByteArrayInputStream(new byte[0])) {
    byte[] data = input.readAllBytes();
    System.out.println(data.length);
}
```

Output:

```text
0
```

With `transferTo`, an empty stream writes zero bytes and the returned byte count is `0`:

```java
try (InputStream input = new ByteArrayInputStream(new byte[0]);
     ByteArrayOutputStream output = new ByteArrayOutputStream()) {
    long copied = input.transferTo(output);
    System.out.println(copied);
    System.out.println(output.size());
}
```

Output:

```text
0
0
```

Distinguish the following states:

- **Empty stream:** valid source with zero bytes; the read result is empty data.
- **EOF:** all data has been read; `read()` returns `-1` when no bytes remain.
- **Null reference:** no stream object exists; this is a separate input error, typically validated with `Objects.requireNonNull`.
- **I/O failure:** the read operation failed to complete due to `IOException`; do not turn this error into empty data unless business rules explicitly dictate it.

A file of size `0` differs from a nonexistent path or lacking read permission. Write separate tests for those cases when your application API handles paths.

## 3. Do Not Assume One Read Fetches All Data

`InputStream.read(byte[], offset, length)` is allowed to return fewer bytes than `length`, even before the stream reaches EOF. This commonly happens with network streams, pipes, wrapped streams, or sources delivering data in chunks.

Therefore, do not write logic assuming a single `read` fills the entire buffer:

```java
byte[] buffer = new byte[8192];
int count = input.read(buffer);
// count can be less than buffer.length without being EOF.
```

With `readAllBytes()` or `transferTo()`, the read loop is handled by the API. If writing your own loop, keep reading until encountering `-1` and handle any `IOException`:

```java
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    output.write(buffer, 0, count);
}
```

Do not use `count == buffer.length` as a termination condition. A short read does not mean there is no more data.

To test this scenario deterministically, create a fake `InputStream` that returns at most a few bytes per call. You do not need to rely on real networks or hardware to trigger short reads.

## 4. Large Data: Memory Limits and `long` Counters

`readAllBytes()` is convenient when data is moderate in size and can be held entirely in memory. For large or unknown-size data, allocating a `byte[]` holding the entire content can increase heap pressure and lead to `OutOfMemoryError`.

To copy or process large data, use streams and fixed-size buffers. Java 9 added `InputStream.transferTo(OutputStream)`, which transfers data to the output stream and returns the total bytes transferred as a `long`:

```java
try (InputStream input = Files.newInputStream(sourcePath);
     OutputStream output = Files.newOutputStream(destinationPath)) {
    long bytesCopied = input.transferTo(output);
    System.out.println(bytesCopied);
}
```

`transferTo` does not close the input or output stream. `try-with-resources` in the example above is responsible for closing both on completion or exception.

When writing a manual loop, use `long` for the total byte count because data can exceed the limit of `int`:

```java
byte[] buffer = new byte[8192];
long total = 0L;
int count;

while ((count = input.read(buffer)) != -1) {
    output.write(buffer, 0, count);
    total += count;
}
```

A fixed-size buffer keeps the memory used by the loop from growing with total source size. However, actual memory usage still depends on the output stream and underlying wrappers; for instance, `ByteArrayOutputStream` still accumulates all data in RAM.

### Testing Large Data Without Allocating a Huge Array

You do not need to pre-allocate a 32 MiB or multi-GB array just to test the pipeline. You can build an `InputStream` that generates bytes on demand and an `OutputStream` that only counts, verifies bytes, and discards them. This verifies byte count and content without storing the entire output.

In the complete example later, a fake stream generates 32 MiB of `0x5A` bytes. The output stream verifies every received byte and counts with `long`. If bytes are missing or corrupted, the test fails.

### Boundary Sizes to Include

- `0` bytes: verifies empty data handling.
- `1` byte: verifies the smallest non-empty case.
- One byte smaller than the buffer, equal to the buffer, and one byte larger than the buffer.
- Multiple consecutive buffers, with a remainder in the final buffer.
- Sizes exceeding the `int` limit when the test suite supports generated streams and `long` counters.

Testing boundary sizes catches bugs that only surface when the loop handles the final buffer or when counts exceed numeric limits.

## 5. Mid-Operation Error While Reading

A stream may read several bytes and then throw `IOException`. This scenario needs dedicated testing because the program already has partial data before the operation fails.

For example, a source has eight bytes but is configured to throw an error after emitting five bytes. When using `transferTo`, the first five bytes may already be written to the output before the next read fails.

Things to verify:

1. `IOException` is propagated or handled according to the method contract.
2. Read errors are not turned into EOF or false success.
3. Bytes transferred before the error are treated as partial data.
4. Streams are closed in `finally` or `try-with-resources`.
5. If retry is needed, a strategy exists to determine where to resume reading; do not assume all streams support `mark/reset` or seeking.

Do not rely on real I/O failures for unit testing. A fake `InputStream` can emit exactly N bytes and then throw an `IOException` with a deterministic message, making the test repeatable and stable.

## 6. Mid-Operation Error While Writing

An output stream can also throw `IOException` after accepting partial data. In that case, the destination may already hold partial content.

For example, a fake output stream accepts five bytes and throws an error on the next write. `transferTo` propagates the exception outward; the method does not roll back the five written bytes and does not return a completed byte count because the call exits via exception.

This matters when writing files or sending data over the network:

- Do not assume a failed operation means the destination is still empty.
- Do not blindly append to the same destination without knowing its current state and whether the protocol allows resuming.
- For files that must be published atomically (all or nothing), write to a temporary file; move the temporary file to the target only after writing and closing succeed.
- For network protocols, use request IDs, offsets, or acknowledgments to avoid duplicate or missing data when retrying.

In the test example, the fake output stream tracks how many bytes it accepted before the exception. The test verifies that exactly five bytes were written and the error was not swallowed.

## 7. Resource Management on Failure

`InputStream.readAllBytes()` and `InputStream.transferTo()` do not close streams themselves. The caller remains responsible for managing the lifecycles of input and output.

`try-with-resources` guarantees resources are closed when the block exits normally or via exception:

```java
try (InputStream input = Files.newInputStream(sourcePath);
     OutputStream output = Files.newOutputStream(destinationPath)) {
    input.transferTo(output);
}
```

If reading or writing throws an exception, Java still calls `close()` on opened resources. If closing also throws an exception while a primary exception is propagating, the closing error is recorded as a suppressed exception.

Mid-operation error tests should use fake streams with a `closed` flag to verify `close()` was called. Checking only that an exception was thrown is not enough; verify that resources do not leak.

## 8. Complete Test Program with Java 17

The following program requires no JUnit or external libraries. It tests an empty stream, short reads, transferring 32 MiB with bounded memory, read failure, and write failure. Fake streams are constructed inline so failures occur at exact positions.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public class Main {
    public static void main(String[] args) throws Exception {
        testEmptyInput();
        testPartialReads();
        testLargeTransfer();
        testReadFailure();
        testWriteFailure();
    }

    private static void testEmptyInput() throws IOException {
        try (InputStream input = new ByteArrayInputStream(new byte[0])) {
            check(input.readAllBytes().length == 0, "empty readAllBytes");
        }

        try (InputStream input = new ByteArrayInputStream(new byte[0]);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            check(input.transferTo(output) == 0L, "empty transfer count");
            check(output.size() == 0, "empty transfer output");
        }
        System.out.println("empty input: 0 bytes");
    }

    private static void testPartialReads() throws IOException {
        byte[] expected = "partial reads are normal".getBytes(StandardCharsets.US_ASCII);
        try (InputStream input = new ChunkedInputStream(expected, 2)) {
            byte[] actual = input.readAllBytes();
            check(Arrays.equals(expected, actual), "partial read content");
        }
        System.out.println("short reads: content preserved");
    }

    private static void testLargeTransfer() throws IOException {
        long expectedSize = 32L * 1024L * 1024L;
        try (InputStream input = new GeneratedInputStream(expectedSize, (byte) 0x5A);
             CountingOutputStream output = new CountingOutputStream((byte) 0x5A)) {
            long transferred = input.transferTo(output);
            check(transferred == expectedSize, "large transfer return count");
            check(output.count == expectedSize, "large transfer output count");
        }
        System.out.println("large transfer: 33554432 bytes verified with bounded memory");
    }

    private static void testReadFailure() throws IOException {
        FailingInputStream input = new FailingInputStream(
            "abcdefgh".getBytes(StandardCharsets.US_ASCII), 5);
        TrackingByteArrayOutputStream output = new TrackingByteArrayOutputStream();
        boolean failed = false;

        try (input; output) {
            input.transferTo(output);
        } catch (IOException ex) {
            failed = "simulated read failure".equals(ex.getMessage());
        }

        check(failed, "read failure propagated");
        check("abcde".equals(new String(output.toByteArray(), StandardCharsets.US_ASCII)),
            "read failure partial output");
        check(input.closed, "read-failing source closed");
        check(output.closed, "read-failing destination closed");
        System.out.println("read failure: propagated after 5 bytes; partial output retained; resources closed");
    }

    private static void testWriteFailure() throws IOException {
        TrackingByteArrayInputStream input = new TrackingByteArrayInputStream(
            "abcdefgh".getBytes(StandardCharsets.US_ASCII));
        FailingOutputStream output = new FailingOutputStream(5);
        boolean failed = false;

        try (input; output) {
            input.transferTo(output);
        } catch (IOException ex) {
            failed = "simulated write failure".equals(ex.getMessage());
        }

        check(failed, "write failure propagated");
        check(output.accepted == 5, "write failure partial output");
        check(input.closed, "write-failing source closed");
        check(output.closed, "write-failing destination closed");
        System.out.println("write failure: propagated after 5 bytes; partial output retained; resources closed");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static final class ChunkedInputStream extends ByteArrayInputStream {
        private final int maxChunk;

        ChunkedInputStream(byte[] data, int maxChunk) {
            super(data);
            this.maxChunk = maxChunk;
        }

        @Override
        public synchronized int read(byte[] buffer, int offset, int length) {
            return super.read(buffer, offset, Math.min(length, maxChunk));
        }
    }

    private static final class GeneratedInputStream extends InputStream {
        private long remaining;
        private final byte value;

        GeneratedInputStream(long size, byte value) {
            this.remaining = size;
            this.value = value;
        }

        @Override
        public int read() {
            if (remaining == 0L) {
                return -1;
            }
            remaining--;
            return value & 0xFF;
        }

        @Override
        public int read(byte[] buffer, int offset, int length) {
            Objects.checkFromIndexSize(offset, length, buffer.length);
            if (length == 0) {
                return 0;
            }
            if (remaining == 0L) {
                return -1;
            }
            int count = (int) Math.min((long) length, remaining);
            Arrays.fill(buffer, offset, offset + count, value);
            remaining -= count;
            return count;
        }
    }

    private static final class CountingOutputStream extends OutputStream {
        private final byte expected;
        private long count;

        CountingOutputStream(byte expected) {
            this.expected = expected;
        }

        @Override
        public void write(int value) throws IOException {
            if ((byte) value != expected) {
                throw new IOException("unexpected byte");
            }
            count++;
        }

        @Override
        public void write(byte[] buffer, int offset, int length) throws IOException {
            Objects.checkFromIndexSize(offset, length, buffer.length);
            for (int i = offset; i < offset + length; i++) {
                if (buffer[i] != expected) {
                    throw new IOException("unexpected byte");
                }
            }
            count += length;
        }
    }

    private static final class FailingInputStream extends InputStream {
        private final byte[] data;
        private final int failAfter;
        private int position;
        private boolean closed;

        FailingInputStream(byte[] data, int failAfter) {
            this.data = data;
            this.failAfter = failAfter;
        }

        @Override
        public int read() throws IOException {
            if (position >= failAfter) {
                throw new IOException("simulated read failure");
            }
            if (position >= data.length) {
                return -1;
            }
            return data[position++] & 0xFF;
        }

        @Override
        public int read(byte[] buffer, int offset, int length) throws IOException {
            Objects.checkFromIndexSize(offset, length, buffer.length);
            if (length == 0) {
                return 0;
            }
            if (position >= failAfter) {
                throw new IOException("simulated read failure");
            }
            if (position >= data.length) {
                return -1;
            }
            int count = Math.min(length, Math.min(failAfter - position, data.length - position));
            System.arraycopy(data, position, buffer, offset, count);
            position += count;
            return count;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    private static final class TrackingByteArrayOutputStream extends ByteArrayOutputStream {
        private boolean closed;

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    private static final class TrackingByteArrayInputStream extends ByteArrayInputStream {
        private boolean closed;

        TrackingByteArrayInputStream(byte[] data) {
            super(data);
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    private static final class FailingOutputStream extends OutputStream {
        private final int failAfter;
        private int accepted;
        private boolean closed;

        FailingOutputStream(int failAfter) {
            this.failAfter = failAfter;
        }

        @Override
        public void write(int value) throws IOException {
            if (accepted >= failAfter) {
                throw new IOException("simulated write failure");
            }
            accepted++;
        }

        @Override
        public void write(byte[] buffer, int offset, int length) throws IOException {
            Objects.checkFromIndexSize(offset, length, buffer.length);
            for (int i = 0; i < length; i++) {
                write(buffer[offset + i]);
            }
        }

        @Override
        public void close() {
            closed = true;
        }
    }
}
```

Save the code as `Main.java`, compile, and run:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
empty input: 0 bytes
short reads: content preserved
large transfer: 33554432 bytes verified with bounded memory
read failure: propagated after 5 bytes; partial output retained; resources closed
write failure: propagated after 5 bytes; partial output retained; resources closed
```

The program does not store 32 MiB in a single array or `ByteArrayOutputStream`. `GeneratedInputStream` generates one buffer at a time as read, while `CountingOutputStream` verifies bytes and keeps only a `long` counter.

## 9. Testing Real Files and Text Content

Fake streams give exact control over when a short read or exception happens. Afterward, add integration tests with temporary files to verify how the application opens, reads, writes, and cleans up files.

For important output files, a safe workflow is typically:

1. Create a temporary file on the same filesystem as the target file.
2. Stream data into the temporary file and verify the byte count or checksum if the contract requires it.
3. Close the output stream successfully.
4. Only after the entire operation succeeds, move the temporary file to the target name.
5. If an error occurs, delete the temporary file and maintain the target file's state according to application policy.

`Files.move` with `StandardCopyOption.ATOMIC_MOVE` can be used when the filesystem supports atomic moves; the application must define how to handle filesystems that do not support it. Never claim a direct write to a target file is an atomic transaction.

For text data, distinguish bytes from characters. UTF-8 can use multiple bytes for a single character; byte count read does not equal character count. Use `InputStreamReader`/`OutputStreamWriter` with `StandardCharsets.UTF_8` or the protocol-defined charset, not the machine's default charset.

Text tests should include ASCII characters, multi-byte characters, characters at buffer boundaries, and empty data. If a byte stream is cut in the middle of an encoded sequence, the decoder may report an error or handle it according to `CodingErrorAction`; this behavior must match the data contract.

## 10. Structuring the Test Suite

A practical I/O test suite should separate groups clearly:

| Group | Data/condition | Expectation |
|---|---|---|
| Empty | 0 bytes, empty file | Empty result, no fabricated data |
| Small | 1 byte and a few bytes | Exact content match |
| Short read | Returns at most 1–3 bytes per call | Loop still reads completely until EOF |
| Buffer boundary | `bufferSize - 1`, `bufferSize`, `bufferSize + 1` | No lost or duplicated bytes at buffer boundaries |
| Large | Multiple buffers, `long` counter | Full byte count, memory does not grow with total source |
| Read failure | Throws `IOException` after N bytes | Exception propagated; partial output recognized |
| Write failure | Rejects writes after N bytes | Exception propagated; destination not assumed empty |
| Resource | Success and failure | All resources closed |
| Text encoding | ASCII and multi-byte UTF-8 characters | Decoded content matches charset |

For large data, verify both byte count and content integrity. Counters only catch missing/extra bytes; checksums or sample content comparisons also catch out-of-order or altered data.

## 11. Common Mistakes

1. **Treating an empty stream as an error.** An empty stream is valid and typically returns an empty array or a transferred byte count of `0`.
2. **Treating a short read as EOF.** Only `-1` indicates EOF for a read requesting a length greater than `0`.
3. **Using `readAllBytes()` for unbounded data.** The method holds the entire result in memory; use buffered processing or `transferTo` with a suitable destination.
4. **Using `int` for total bytes.** Large streams can exceed `int` limits; use `long` for total byte counts.
5. **Swallowing `IOException` and returning success.** If the error affects data, propagate the error or represent failure according to the contract.
6. **Assuming a write error rolls back written data.** The output may have already received partial content before the exception occurred.
7. **Assuming `transferTo` closes streams automatically.** The caller must manage lifecycles with `try-with-resources` or an equivalent mechanism.
8. **Testing failures by disconnecting the network or unplugging devices in automated tests.** Use fake streams to trigger deterministic errors; real device testing belongs to a separate integration layer.
9. **Checking only the byte count.** Data of the right length can still have wrong contents; compare bytes or verify checksums.
10. **Comparing byte count with character count.** With UTF-8, one character can occupy multiple bytes; test using the API's actual unit.
11. **Resuming writes into a target file after a failure without verifying state.** Use a temporary file and publish only after writing completes if integrity is required.

## 12. Key Takeaways

1. An empty stream is valid data; `readAllBytes()` returns an empty array and `transferTo()` returns `0`.
2. A single read can return fewer bytes than the buffer; only `-1` signals EOF.
3. Large data should be processed using buffers, counted with `long`, and kept out of RAM as a whole.
4. Java 9 provides `readAllBytes()` and `transferTo()`; these methods do not close streams themselves.
5. Mid-operation errors can leave partial output data; exceptions do not undo already-written bytes.
6. Use fake streams to test short reads, read failures, and write failures at deterministic positions.
7. Use `try-with-resources` to close resources even when exceptions occur.
8. Verify content, byte counts, resource close states, and temporary file cleanup.