# I/O Errors, Stream State, and Partially Transferred Data

When reading or writing data with Java I/O, a single call does not necessarily process all the bytes the application requested. A source may return fewer bytes than the buffer size; a destination may write only partially; an error may occur after part of the data has already passed through. Therefore, I/O code must track actual byte counts, detect EOF, manage resource lifecycles, and decide how to recover when an operation fails.

This lesson focuses on byte I/O streams (`InputStream`, `OutputStream`) and NIO channels (`ReadableByteChannel`, `WritableByteChannel`). This concerns I/O data transfer state, not `java.util.stream.Stream`.

## 1. States to Distinguish

An I/O stream does not have a universal state API like `isEOF()` or `isFailed()` across all implementations. State is typically determined from read/write results, exceptions, and resource lifecycles.

| State | How to detect | Meaning |
|---|---|---|
| Open | Read/write has not reported a closed error; for channels, `isOpen()` can be checked | Operations can continue per the implementation's contract |
| At EOF | `InputStream.read(...)` returns `-1`; reading a channel returns `-1` | The source has no more data; this is not an I/O error |
| Closed | The application called `close()`; channel returns `isOpen() == false` | The resource has been released; subsequent operations typically fail |
| I/O error | Method throws `IOException` or a subclass | The operation did not complete as requested; state and transferred byte count depend on the API/implementation |
| Interrupted or timed out | May encounter `InterruptedIOException`, `SocketTimeoutException`, `ClosedByInterruptException`, or channel-related exceptions | Timeout, interruption, and progress already made must be handled according to the API type |

EOF only applies to the reading side. An `OutputStream` has no EOF state: the application writes data, flushes, and closes the stream to finish using the resource.

For `InputStream`, a result of `-1` indicates no more data. For `ReadableByteChannel`, `read(ByteBuffer)` returns `-1` when EOF is reached. A channel may still be open while the source has no more data; "open" and "has data remaining" are two distinct concepts.

`InputStream` has no general `isOpen()` method. Whether a stream is closed is usually managed through resource-ownership constructs such as `try-with-resources`. Behavior when reading after closing depends on the implementation; many streams throw `IOException`.

## 2. Partial Reads: Do Not Assume the Buffer Is Always Full

`InputStream.read(byte[], off, len)` attempts to read at most `len` bytes and returns the actual number of bytes read. The result can be smaller than `len`, for example when data arrives in bursts or the source only supplies a portion at the time of the call.

Important rules:

- Positive number: that exact number of bytes was written into the buffer region starting at `off`.
- `-1`: EOF has been reached and no bytes were read in that call.
- `0`: occurs when `len == 0`; when `len > 0`, the normal `InputStream` contract attempts to read at least one byte if not at EOF.
- `IOException`: the read operation failed. For some calls, data may already have been retrieved before the error occurred; the API does not always return that byte count.

The safe way to read is to process exactly the `[0, count)` range returned by the call:

```java
byte[] buffer = new byte[8192];

try (InputStream input = Files.newInputStream(path)) {
    int count;
    while ((count = input.read(buffer)) != -1) {
        process(buffer, 0, count);
    }
}
```

Do not process the entire buffer if `count` is smaller than the array length. Bytes after `count` may be stale data from a previous read or unwritten values.

If you need to read at most a specific number of bytes, Java 9 and later provide `readNBytes`:

```java
byte[] header = input.readNBytes(16);
if (header.length < 16) {
    // The source ended before providing the full header.
}
```

`readNBytes(byte[], off, len)` returns the actual number of bytes read and may return fewer than requested upon hitting EOF. `readAllBytes()` reads the entire remainder of the stream; use it only when data size is reasonable because the entire content must fit in memory. `transferTo(OutputStream)` transfers the remainder to the output and returns the total byte count upon normal completion.

Do not use `InputStream.available()` to decide whether all data has been read or to infer the full size of a file or socket. This method only estimates how many bytes can be read without blocking at the time of the call.

### Reading a Fixed-Size Record

If a protocol requires exactly 16 bytes for a header, reading 7 bytes and hitting EOF is not a valid header. You can use `DataInputStream.readFully`:

```java
byte[] header = new byte[16];

try (DataInputStream data = new DataInputStream(input)) {
    data.readFully(header);
}
```

If the source ends before enough data is read, `readFully` throws `EOFException`. The destination buffer may have been partially filled; do not treat it as a complete header. This is the difference between "reading at most" and "reading an exact amount".

## 3. Partial Writes: OutputStream Does Not Return the Written Byte Count

`OutputStream.write(byte[], off, len)` requests writing the specified bytes but does not return the actual count written. If the method throws `IOException`, part of the data may already have been written to the destination before the error occurred.

This is especially important for files, sockets, and buffered output streams:

- A successful write does not mean the data has been processed by the application on the other side.
- `flush()` pushes buffered data down to the underlying output layer per the stream's contract, but it does not prove the peer received it or that the data is durably stored on the device.
- `close()` ends usage of the stream and usually flushes buffers of buffering wrappers.
- If a write fails midway, there is no universal byte count telling the application exactly which part reached the destination.

For example, if sending a 100-byte message and `write` throws an error after a portion was sent, retrying `write` with all 100 bytes may duplicate the initial part. For network protocols, you need framing, sequence numbers, acknowledgments, or idempotency mechanisms to determine which part was already processed.

For files that must be replaced intact, a safe pattern is to write to a temporary file, flush and close successfully, and only then move the temporary file to the target name. You can use `Files.move` with `StandardCopyOption.ATOMIC_MOVE` when the filesystem supports it; if not supported, define an appropriate fallback strategy. When you need to ensure file data is flushed to the storage device, consider `FileChannel.force(...)`; plain `flush()` does not guarantee that.

## 4. Channels Can Report Exact Per-Call Progress

NIO channels differ from `OutputStream`: `ReadableByteChannel.read(ByteBuffer)` and `WritableByteChannel.write(ByteBuffer)` return the number of bytes read/written in the call.

- Positive number: number of bytes transferred.
- `-1` from a read operation: EOF.
- `0`: no bytes were transferred in that call. This can happen with non-blocking channels; write operations can also return 0 when no more data can be written yet.
- For `ByteBuffer`, the `position` is updated by the number of bytes transferred.

Therefore, when writing a buffer through a channel, you must keep going until `hasRemaining()` is false if the goal is to send all data:

```java
ByteBuffer buffer = ByteBuffer.wrap(payload);

while (buffer.hasRemaining()) {
    int written = channel.write(buffer);
    if (written == 0) {
        // Non-blocking channel: wait for readiness using a Selector
        // and retry; avoid a busy loop.
    }
}
```

The snippet above illustrates the logic. With a normal blocking channel, the call usually waits to make progress or fail. With a non-blocking channel, do not loop continuously when receiving 0; register `OP_WRITE` with a `Selector`, wait until the channel is ready, and continue.

Reading from a channel must also loop if enough data is needed:

```java
ByteBuffer buffer = ByteBuffer.allocate(4096);

while (true) {
    int count = channel.read(buffer);
    if (count == -1) {
        break; // EOF
    }
    if (count == 0) {
        // Non-blocking channel: wait for OP_READ.
        continue;
    }
    // buffer.position() has increased by count.
}
```

In real code, handling `count == 0` must coordinate with the non-blocking channel's readiness mechanism; for example, it must not become a busy loop.

## 5. I/O Exceptions and Partially Transferred Data

`IOException` is the general checked exception class for I/O errors. Catch specific exceptions when the application handles different situations differently; otherwise, let the error propagate up to a layer with sufficient context to decide whether to retry, report the error, or roll back.

| Exception | Common situation | How to reason when handling |
|---|---|---|
| `EOFException` | Reading a full record but source ends early | The record is incomplete; do not use missing data as valid data |
| `NoSuchFileException` | Path does not exist in NIO | Check path, filename, and when the file is created |
| `AccessDeniedException` | Insufficient permissions | Check permissions and environment configuration; do not retry endlessly |
| `ClosedChannelException` | Operation on a closed channel | Check ownership and channel lifecycle |
| `SocketTimeoutException` | Socket timed out; subclass of `InterruptedIOException` | Decide whether timeout is a transient error or business deadline; do not assume no data was sent |
| `InterruptedIOException` | I/O was interrupted | The `bytesTransferred` field may indicate how many bytes were transferred before interruption |

Not every `IOException` carries progress information. `InterruptedIOException.bytesTransferred` is only meaningful for that exception type and relevant implementations; you cannot infer the transferred byte count for arbitrary I/O errors.

An error also does not automatically mean the stream is closed or can still be safely used. Read the contract of the specific API. For sockets, a read timeout generally does not prove the peer closed the connection; a write timeout also does not prove the peer did not receive the data. For files, a failure mid-write can leave the destination file incomplete.

### Retries Must Be Based on Determinable Progress

Do not blindly retry an entire operation after an error:

- With channels, use the returned byte count and `ByteBuffer` position to continue with the remainder when the channel is still in a valid state.
- With `OutputStream`, if `write` throws an error, the API does not return the written byte count. You need an application-level strategy or to discard the current output and start a new transaction/file.
- With network protocols, use message IDs, offsets, checksums, and acknowledgments if recovery after a dropped connection is needed.
- With file updates, write to a temporary file and only publish the new file after the entire content has been written successfully.
- Do not retry a non-idempotent operation without knowing how much the previous attempt performed.

## 6. Lifecycle Management and try-with-resources

I/O resources often hold file descriptors, sockets, or buffers. Clearly define which component owns a resource and close it exactly once when finished.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {

    input.transferTo(output);
    output.flush();
}
```

`try-with-resources` closes resources automatically when exiting the block, even if the block body throws an exception. If both the body and `close()` throw errors, the exception from the body is the primary exception; the error from closing is attached to the suppressed exceptions list and can be inspected with `getSuppressed()`.

A few notes:

- Close a stream at the layer that owns it; do not close a shared stream while another component still needs to use it.
- Do not continue reading/writing after closing a resource.
- Do not ignore errors from `flush()` or `close()` if data integrity matters.
- Do not use `available()` instead of EOF and do not assume a single `read` fills the buffer.
- For `BufferedInputStream`, `BufferedOutputStream`, and other wrappers, remember that data may remain in the buffer until read/flushed/closed.

## 7. Runnable Java Example: Partial Reads, Write Failures, and Partial Channel Writes

The following program simulates three scenarios that can occur: an input returning at most 3 bytes per read; an output failing after writing a prefix; and a channel accepting at most 2 bytes per write.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedChannelException;
import java.nio.channels.WritableByteChannel;
import java.nio.charset.StandardCharsets;

public class Main {
    static final class ChunkedInputStream extends ByteArrayInputStream {
        ChunkedInputStream(byte[] data) {
            super(data);
        }

        @Override
        public synchronized int read(byte[] buffer, int offset, int length) {
            return super.read(buffer, offset, Math.min(length, 3));
        }
    }

    static final class FailingOutputStream extends OutputStream {
        private final ByteArrayOutputStream sink = new ByteArrayOutputStream();
        private final int failAfter;

        FailingOutputStream(int failAfter) {
            this.failAfter = failAfter;
        }

        @Override
        public void write(int value) throws IOException {
            if (sink.size() == failAfter) {
                throw new IOException("simulated output failure");
            }
            sink.write(value);
        }

        byte[] writtenBytes() {
            return sink.toByteArray();
        }
    }

    static final class ChunkedChannel implements WritableByteChannel {
        private final ByteArrayOutputStream sink = new ByteArrayOutputStream();
        private boolean open = true;

        @Override
        public int write(ByteBuffer source) throws IOException {
            if (!open) {
                throw new ClosedChannelException();
            }
            int count = Math.min(source.remaining(), 2);
            for (int i = 0; i < count; i++) {
                sink.write(source.get());
            }
            return count;
        }

        @Override
        public boolean isOpen() {
            return open;
        }

        @Override
        public void close() {
            open = false;
        }

        byte[] writtenBytes() {
            return sink.toByteArray();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] source = "ABCDEFGHIJ".getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream copied = new ByteArrayOutputStream();
        int readCalls = 0;

        try (InputStream input = new ChunkedInputStream(source)) {
            byte[] buffer = new byte[8];
            int count;
            while ((count = input.read(buffer)) != -1) {
                readCalls++;
                copied.write(buffer, 0, count);
            }
        }
        System.out.println("Copied: " + copied.toString(StandardCharsets.UTF_8));
        System.out.println("Read calls: " + readCalls);

        FailingOutputStream failing = new FailingOutputStream(5);
        try {
            failing.write(source);
        } catch (IOException exception) {
            System.out.println("Output failed after stored bytes: "
                    + failing.writtenBytes().length);
            System.out.println("Stored prefix: "
                    + new String(failing.writtenBytes(), StandardCharsets.UTF_8));
        }

        ChunkedChannel channel = new ChunkedChannel();
        ByteBuffer buffer = ByteBuffer.wrap(source);
        int writeCalls = 0;

        try (channel) {
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IllegalStateException(
                            "No progress; a non-blocking channel needs readiness handling");
                }
                writeCalls++;
            }
        }
        System.out.println("Channel output: "
                + new String(channel.writtenBytes(), StandardCharsets.UTF_8));
        System.out.println("Channel write calls: " + writeCalls);
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
Copied: ABCDEFGHIJ
Read calls: 4
Output failed after stored bytes: 5
Stored prefix: ABCDE
Channel output: ABCDEFGHIJ
Channel write calls: 5
```

Explanation:

1. `ChunkedInputStream` limits each read to at most 3 bytes. The buffer is 8 bytes, yet the program must still loop until receiving `-1`; hence four reads are required to collect all 10 bytes and confirm EOF.
2. The loop writes only `count` bytes into `ByteArrayOutputStream`. It does not write all 8 bytes of the buffer on each iteration.
3. `FailingOutputStream` simulates an output accepting 5 bytes and then throwing `IOException`. The example knows the prefix is 5 bytes long because the simulated implementation records the byte count itself; `OutputStream` in general does not report how many bytes were written when `write` throws an error.
4. `ChunkedChannel` accepts at most 2 bytes per call. `WritableByteChannel.write` returns the actual byte count and updates `ByteBuffer.position`, so the loop can continue until the buffer is exhausted.
5. This example channel always makes progress. With a real non-blocking channel, if `write` returns 0, you must wait for readiness, typically via a `Selector`, instead of busy-looping.

## 8. I/O Error Handling Checklist

- Does the read loop handle both the actual byte count and EOF `-1`?
- Is `available()` being misused to determine EOF or data size?
- When reading fixed records, do you check for the full byte count before using the data?
- After a write error, does the application know its progress, or could it accidentally send duplicate data?
- For channels, does the loop check `ByteBuffer.hasRemaining()` and handle the `0` return case?
- When encountering a timeout or interrupt, do you distinguish transient errors from connection/resource state?
- Are resources closed with `try-with-resources` and are `close()` errors preserved?
- If data must remain intact, are appropriate temporary files, checksums, acknowledgments, or transactions in place?

I/O is a process that can make partial progress. Reading must rely on actual byte counts and EOF; writing must account for the possibility that the destination already received a prefix before an error occurred; channels need to loop based on the returned byte count; and recovery must rely on the API contract and determinable progress. Managing these states properly helps prevent data loss, duplicate processing, and mistimed resource closing.